#!/usr/bin/env python3
"""Exercise self-contained releases, DSH configuration and credential boundaries."""

import importlib.util
import io
import hashlib
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tarfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile
from urllib.parse import urlencode

from agent_release import ROOT, release, sync_manifests


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


SETUP, OAUTH, RELEASE = module("setup-agent"), module("agent-oauth"), module("release-agent-plugins")


class AgentDistributionTests(unittest.TestCase):
    def test_release_detects_and_repairs_lock_and_installation_drift(self):
        with tempfile.TemporaryDirectory() as tmp, patch("agent_release.ROOT", Path(tmp)):
            for filename in ("plugins/release.json", "plugins/apps/lingmind/plugin.json", "plugins/lingmind/.codex-plugin/plugin.json",
                             "plugins/lingmind-operator/plugin.json", "package.json", "package-lock.json",
                             "README.md", "docs/agent-distribution.md", "docs/dsh-quick-start.md",
                             "plugins/lingmind/README.md"):
                target = Path(tmp) / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / filename, target)
            for filename in ("package-lock.json", "docs/dsh-quick-start.md"):
                path = Path(tmp) / filename
                path.write_text(path.read_text().replace(release()["version"], "0.0.0", 1))
                with self.assertRaisesRegex(ValueError, "drift"):
                    sync_manifests(check=True)
                sync_manifests()
                sync_manifests(check=True)
                self.assertEqual(path.read_bytes(), (ROOT / filename).read_bytes())

    def test_app_package_preserves_identity_assets_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "lingmind"
            shutil.copytree(ROOT / "plugins/lingmind", source, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            binding = root / "apps/lingmind"
            shutil.copytree(ROOT / "plugins/apps/lingmind", binding)
            target = RELEASE.package_plugin(source, root / "output")
            with ZipFile(target) as archive:
                self.assertEqual(archive.read("plugin.json"), (binding / "plugin.json").read_bytes())
                self.assertEqual(archive.read(".app.json"), (binding / ".app.json").read_bytes())
                self.assertNotIn(".mcp.json", archive.namelist())
                self.assertNotIn(".codex-plugin/plugin.json", archive.namelist())
                for path in (source / "skills").rglob("*"):
                    if path.is_file():
                        self.assertEqual(archive.read(path.relative_to(source).as_posix()), path.read_bytes())
            (source / "assets/link").symlink_to(source / "assets/lingmind-logo.png")
            with self.assertRaisesRegex(ValueError, "symlinks"):
                RELEASE.package_plugin(source, root / "output")

    def test_release_is_reproducible_and_standalone(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first, second = RELEASE.build(root / "first"), RELEASE.build(root / "second")
            metadata = json.loads((first / "release.json").read_text())
            self.assertEqual(len(metadata["artifacts"]), 3)
            self.assertEqual(metadata["version"], release()["version"])
            self.assertIsNone(metadata["sourceCommit"])
            files = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in first.iterdir() if path.name != "SHA256SUMS"}
            self.assertEqual(len(files), 4)
            self.assertEqual((first / "SHA256SUMS").read_text(),
                             "".join(f"{files[name]}  {name}\n" for name in sorted(files)))
            self.assertEqual({entry["agent"] for entry in metadata["artifacts"]}, {"codex", "github"})
            self.assertEqual((first / "SHA256SUMS").read_bytes(), (second / "SHA256SUMS").read_bytes())
            for entry in metadata["artifacts"]:
                artifact = first / entry["path"]
                self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), entry["sha256"])
                if entry["agent"] == "codex":
                    with ZipFile(artifact) as archive:
                        self.assertIn(".app.json", archive.namelist())
                        self.assertIn("plugin.json", archive.namelist())
                        self.assertNotIn("mcp.json", archive.namelist())
                else:
                    with tarfile.open(artifact) as archive:
                        names = archive.getnames()
                        self.assertFalse(any(".local/" in name or "__pycache__" in name for name in names))
                        self.assertNotIn("package/plugins/lingmind/.app.json", names)
                        self.assertIn("package/cordis.patch.yml", names)
                        self.assertIn("package/scripts/agent-cli.mjs", names)
                        self.assertIn("package/scripts/dsh-operator-plugin.mjs", names)
                        self.assertIn("package/locale/en.json", names)
                        self.assertIn("package/operator-locale/en.json", names)
                        self.assertTrue(any(name.startswith("package/plugins/lingmind-operator/skills/") for name in names))
                        unpacked = root / "github"
                        archive.extractall(unpacked, filter="data")
                    subprocess.run(["node", str(unpacked / "package/scripts/agent-cli.mjs"), "--help"], check=True, capture_output=True)
            with self.assertRaisesRegex(ValueError, "already exists"):
                RELEASE.build(root / "first")

    def test_common_entry_preserves_host_specific_environment_options(self):
        args = ["setup-agent.py", "--agent", "workbuddy", "--environment", "alpha", "https://phoenix.alpha.example/mcp", "--workbuddy-home", "/test/workbuddy"]
        with patch("sys.argv", args), patch.object(SETUP.subprocess, "run", return_value=Mock(returncode=0)) as run:
            self.assertEqual(SETUP.main(), 0)
        self.assertEqual(run.call_args.args[0][2:], args[3:])

    def test_native_dsh_connect_reuses_existing_grant_without_opening_browser(self):
        backend = Mock()
        backend.get_password.return_value = "existing grant"
        from contextlib import nullcontext
        with patch("sys.argv", ["agent-oauth.py", "--connect"]), patch.object(OAUTH, "keychain", return_value=backend), patch.object(OAUTH, "grant_lock", return_value=nullcontext()), patch.object(OAUTH, "refresh_grant") as refresh, patch.object(OAUTH, "login") as login:
            self.assertEqual(OAUTH.main(), 0)
        refresh.assert_called_once_with(backend, "lingmind", OAUTH.BUSINESS)
        login.assert_not_called()

    def test_native_dsh_connect_requests_browser_consent_only_when_unconnected(self):
        backend = Mock()
        backend.get_password.return_value = None
        from contextlib import nullcontext
        with patch("sys.argv", ["agent-oauth.py", "--connect"]), patch.object(OAUTH, "keychain", return_value=backend), patch.object(OAUTH, "grant_lock", return_value=nullcontext()), patch.object(OAUTH, "refresh_grant") as refresh, patch.object(OAUTH, "login") as login:
            self.assertEqual(OAUTH.main(), 0)
        login.assert_called_once_with(backend, "lingmind", OAUTH.BUSINESS)
        refresh.assert_not_called()

    def test_operator_grants_callbacks_and_discovery_are_separate(self):
        backend = Mock()
        grant = OAUTH.save_grant(backend, "lingmind", {"access_token": "access", "refresh_token": "refresh", "token_type": "Bearer", "expires_in": 300}, connection=OAUTH.OPERATOR)
        self.assertEqual(backend.set_password.call_args.args[0], OAUTH.OPERATOR.service)
        self.assertNotEqual(OAUTH.OPERATOR.service, OAUTH.BUSINESS.service)
        self.assertEqual(OAUTH.BUSINESS.service, "cn.lingmind.agent.dsh")
        backend.get_password.return_value = json.dumps(grant)
        self.assertEqual(OAUTH.load_grant(backend, "lingmind", OAUTH.OPERATOR)["resource"], OAUTH.OPERATOR.resource)
        with self.assertRaisesRegex(ValueError, "resource or client mismatch"):
            OAUTH.load_grant(backend, "lingmind", OAUTH.BUSINESS)
        path = "/callback?" + urlencode({"state": "state", "iss": OAUTH.OPERATOR.issuer, "code": "code"})
        self.assertEqual(OAUTH.callback_code(path, "127.0.0.1:17642", "state", OAUTH.OPERATOR), "code")
        self.assertIsNone(OAUTH.callback_code(path, "127.0.0.1:17641", "state", OAUTH.OPERATOR))
        metadata = {"issuer": OAUTH.OPERATOR.issuer, "code_challenge_methods_supported": ["S256"]}
        metadata.update({name: OAUTH.OPERATOR.issuer + "/protocol/openid-connect/" + name for name in ("authorization_endpoint", "token_endpoint", "revocation_endpoint")})
        resource = {"resource": OAUTH.OPERATOR.resource, "authorization_servers": [OAUTH.OPERATOR.issuer]}
        with patch.object(OAUTH, "request_json", side_effect=[resource, metadata]) as request:
            self.assertEqual(OAUTH.discovery(OAUTH.OPERATOR), metadata)
        self.assertEqual(request.call_args_list[0].args[0], "https://apex.lingmind.cn/.well-known/oauth-protected-resource/mcp/operator")
        self.assertEqual(request.call_args_list[1].args[0], OAUTH.OPERATOR.issuer + "/.well-known/openid-configuration")

    def test_operator_connect_and_refresh_use_operator_identity(self):
        backend = Mock()
        backend.get_password.return_value = json.dumps({"resource": OAUTH.OPERATOR.resource, "client": OAUTH.OPERATOR.client, "expires_at": time.time() - 1, "refresh_token": "old"})
        with patch.object(OAUTH, "discovery", return_value={"token_endpoint": OAUTH.OPERATOR.issuer + "/token"}), patch.object(OAUTH, "request_json", return_value={"access_token": "new", "refresh_token": "rotated", "token_type": "Bearer", "expires_in": 300}) as request:
            OAUTH.refresh_grant(backend, "lingmind", OAUTH.OPERATOR)
        self.assertEqual(request.call_args.args[1]["client_id"], "lingmind-operator-dsh")
        self.assertEqual(request.call_args.args[1]["resource"], OAUTH.OPERATOR.resource)
        from contextlib import nullcontext
        with patch("sys.argv", ["agent-oauth.py", "--connect", "--product", "lingmind-operator"]), patch.object(OAUTH, "keychain", return_value=backend), patch.object(OAUTH, "grant_lock", return_value=nullcontext()), patch.object(OAUTH, "refresh_grant") as refresh:
            self.assertEqual(OAUTH.main(), 0)
        refresh.assert_called_once_with(backend, "lingmind", OAUTH.OPERATOR)

    def test_operator_logout_accepts_empty_success_and_retains_grant_on_failure(self):
        backend = Mock()
        backend.get_password.return_value = json.dumps({"resource": OAUTH.OPERATOR.resource, "client": OAUTH.OPERATOR.client, "refresh_token": "refresh"})
        response = Mock()
        response.read.return_value = b""
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch.object(OAUTH, "discovery", return_value={"revocation_endpoint": OAUTH.OPERATOR.issuer + "/revoke"}), patch.object(OAUTH, "open_request", return_value=response):
            OAUTH.logout(backend, "operator", OAUTH.OPERATOR)
        backend.delete_password.assert_called_once_with(OAUTH.OPERATOR.service, "operator")
        backend.delete_password.reset_mock()
        with patch.object(OAUTH, "discovery", return_value={"revocation_endpoint": OAUTH.OPERATOR.issuer + "/revoke"}), patch.object(OAUTH, "open_request", side_effect=OSError("unavailable")):
            with self.assertRaises(OSError):
                OAUTH.logout(backend, "operator", OAUTH.OPERATOR)
        backend.delete_password.assert_not_called()

    def test_tokens_are_keychain_only_and_bound_to_resource(self):
        backend = Mock()
        grant = OAUTH.save_grant(backend, "account-a", {"access_token": "access", "refresh_token": "refresh", "token_type": "Bearer", "expires_in": 300})
        backend.get_password.return_value = json.dumps(grant)
        self.assertEqual(OAUTH.load_grant(backend, "account-a")["resource"], OAUTH.BUSINESS.resource)
        grant["resource"] = "https://other.example/mcp"
        backend.get_password.return_value = json.dumps(grant)
        with self.assertRaisesRegex(ValueError, "resource or client mismatch"):
            OAUTH.load_grant(backend, "account-a")

    def test_refresh_remains_bound_to_original_resource_and_client(self):
        backend = Mock()
        backend.get_password.return_value = json.dumps({"resource": OAUTH.BUSINESS.resource, "client": OAUTH.BUSINESS.client, "expires_at": time.time() - 1, "refresh_token": "old"})
        with patch.object(OAUTH, "discovery", return_value={"token_endpoint": OAUTH.BUSINESS.issuer + "/oauth/token"}), patch.object(OAUTH, "request_json", return_value={"access_token": "new", "refresh_token": "rotated", "token_type": "Bearer", "expires_in": 300}) as request:
            OAUTH.refresh_grant(backend, "account-a")
        self.assertEqual(request.call_args.args[1]["client_id"], OAUTH.BUSINESS.client)
        self.assertEqual(request.call_args.args[1]["resource"], OAUTH.BUSINESS.resource)
        self.assertIn("rotated", backend.set_password.call_args.args[2])

    def test_revoked_refresh_grant_requires_new_consent(self):
        backend = Mock()
        backend.get_password.return_value = json.dumps({"resource": OAUTH.BUSINESS.resource, "client": OAUTH.BUSINESS.client, "expires_at": time.time() - 1, "refresh_token": "revoked"})
        token_endpoint = {"token_endpoint": OAUTH.BUSINESS.issuer + "/oauth/token"}
        with patch.object(OAUTH, "discovery", return_value=token_endpoint), patch.object(OAUTH, "request_json", side_effect=OAUTH.OAuthError("invalid_grant")):
            with self.assertRaises(OAUTH.ReauthorizationRequired):
                OAUTH.refresh_grant(backend, "account-a")
        with patch.object(OAUTH, "discovery", return_value=token_endpoint), patch.object(OAUTH, "request_json", side_effect=OAUTH.OAuthError("invalid_client")):
            with self.assertRaises(OAUTH.OAuthError):
                OAUTH.refresh_grant(backend, "account-a")

    def test_connect_opens_consent_when_the_grant_was_revoked(self):
        backend = Mock()
        backend.get_password.return_value = "stored grant"
        from contextlib import nullcontext
        with patch("sys.argv", ["agent-oauth.py", "--connect"]), patch.object(OAUTH, "keychain", return_value=backend), patch.object(OAUTH, "grant_lock", return_value=nullcontext()), patch.object(OAUTH, "refresh_grant", side_effect=OAUTH.ReauthorizationRequired()), patch.object(OAUTH, "login") as login:
            self.assertEqual(OAUTH.main(), 0)
        login.assert_called_once_with(backend, "lingmind", OAUTH.BUSINESS)

    def test_token_endpoint_error_body_becomes_an_oauth_error(self):
        response = Mock()
        response.read.return_value = b'{"error": "invalid_grant", "error_description": "expired"}'
        error = OAUTH.HTTPError("https://connect.lingmind.cn/oauth/token", 400, "Bad Request", {}, response)
        with patch.object(OAUTH, "open_request", side_effect=error):
            with self.assertRaises(OAUTH.OAuthError) as caught:
                OAUTH.request_json("https://connect.lingmind.cn/oauth/token", {"grant_type": "refresh_token"})
        self.assertEqual(caught.exception.code, "invalid_grant")
        self.assertNotIn("refresh_token", str(caught.exception))

    def test_unclassified_http_errors_are_not_rewritten(self):
        response = Mock()
        response.read.return_value = b"upstream unavailable"
        error = OAUTH.HTTPError("https://connect.lingmind.cn/oauth/token", 502, "Bad Gateway", {}, response)
        with patch.object(OAUTH, "open_request", side_effect=error):
            with self.assertRaises(OAUTH.HTTPError):
                OAUTH.request_json("https://connect.lingmind.cn/oauth/token")

    def test_callback_requires_state_issuer_code_and_exact_loopback_host(self):
        query = {"state": "expected", "iss": OAUTH.BUSINESS.issuer, "code": "authorization-code"}
        path = "/callback?" + urlencode(query)
        self.assertEqual(OAUTH.callback_code(path, "127.0.0.1:17641", "expected"), "authorization-code")
        self.assertIsNone(OAUTH.callback_code(path, "attacker.example", "expected"))
        self.assertIsNone(OAUTH.callback_code(path, "127.0.0.1:17641", "wrong"))
        for change in ({"iss": "https://other.example"}, {"code": ""}, {"error": "access_denied"}):
            modified = "/callback?" + urlencode(dict(query, **change))
            self.assertIsNone(OAUTH.callback_code(modified, "127.0.0.1:17641", "expected"))
        self.assertIsNone(OAUTH.callback_code(path + "&code=another", "127.0.0.1:17641", "expected"))

    def test_rejects_file_keyring_backend(self):
        backend = type("PlaintextKeyring", (), {"__module__": "keyrings.alt.file"})()
        with patch.dict(sys.modules, {"keyring": Mock(get_keyring=Mock(return_value=backend))}):
            with self.assertRaisesRegex(ValueError, "OS keychain backend"):
                OAUTH.keychain()

    def test_issuer_endpoint_cannot_redirect_credentials(self):
        resource = {"resource": OAUTH.BUSINESS.resource, "authorization_servers": [OAUTH.BUSINESS.issuer]}
        metadata = {"issuer": OAUTH.BUSINESS.issuer, "code_challenge_methods_supported": ["S256"], "token_endpoint": "https://attacker.example/token", "authorization_endpoint": OAUTH.BUSINESS.issuer + "/oauth/authorize", "revocation_endpoint": OAUTH.BUSINESS.issuer + "/oauth/revoke"}
        with patch.object(OAUTH, "request_json", side_effect=[resource, metadata]):
            with self.assertRaisesRegex(ValueError, "belong to the configured LingMind"):
                OAUTH.discovery()
        self.assertIsNone(OAUTH.NoRedirect().redirect_request(None, None, 302, "", {}, "https://attacker.example"))

    def test_stdio_preserves_protocol_and_does_not_replay_failures(self):
        response = Mock()
        response.status = 200
        response.headers = {"Content-Type": "application/json", "Mcp-Session-Id": "session"}
        response.read.return_value = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-03-26"}}).encode()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        source = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"initialize"}\n{"jsonrpc":"2.0","id":2,"method":"tools/call"}\n')
        output = io.StringIO()
        with patch.object(OAUTH, "access_grant", return_value={"access_token": "private"}), patch.object(OAUTH, "open_request", side_effect=[response, OSError("upstream failed")]) as request:
            with self.assertRaises(OSError):
                OAUTH.proxy(Mock(), "account-a", source, output)
        self.assertEqual(request.call_count, 2)
        headers = {k.lower(): v for k, v in request.call_args.args[0].header_items()}
        self.assertEqual(headers["mcp-protocol-version"], "2025-03-26")
        self.assertEqual(headers["mcp-session-id"], "session")
        self.assertNotIn("private", output.getvalue())


if __name__ == "__main__":
    unittest.main()
