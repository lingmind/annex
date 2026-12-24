"""Shared release identity for all Annex Agent distributions."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def release():
    value = json.loads((ROOT / "plugins/release.json").read_text())
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value["version"]):
        raise ValueError("Agent release requires a stable semantic version")
    if value["plugins"] != ["lingmind", "lingmind-operator"]:
        raise ValueError("Agent release must contain the two canonical products")
    return value


def app_source(plugin):
    return plugin.parent / "apps/lingmind" if plugin.name == "lingmind" else plugin


def sync_manifests(*, check=False):
    metadata = release()
    paths = [(name, app_source(ROOT / "plugins" / name) / "plugin.json") for name in metadata["plugins"]]
    paths.append(("lingmind-annex", ROOT / "package.json"))
    for name, path in paths:
        manifest = json.loads(path.read_text())
        if manifest["name"] != name:
            raise ValueError(f"Plugin identity mismatch: {path}")
        if check and manifest["version"] != metadata["version"]:
            raise ValueError(f"Manifest version drift: {path}; run make render-agent-plugins")
        if not check:
            manifest["version"] = metadata["version"]
            path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    # GitHub installs the native manifest directly. Keep presentation and skills
    # identical to the account package, with no App dependency in the checkout.
    plugin = ROOT / "plugins/lingmind"
    native = json.loads((app_source(plugin) / "plugin.json").read_text())
    del native["$schema"]
    host = native.pop("extensions")["com.openai"]
    native["interface"] = host["interface"]
    native["extensions"] = {"com.openai": {"onboardingSkill": host["onboardingSkill"]}}
    native["skills"] = "./skills"
    native["mcpServers"] = "./.mcp.json"
    target = plugin / ".codex-plugin/plugin.json"
    rendered = json.dumps(native, ensure_ascii=False, indent=2) + "\n"
    if check:
        if target.read_text() != rendered:
            raise ValueError("Codex manifest drift: run make render-agent-plugins")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered)

    version = metadata["version"]
    lock_path = ROOT / "package-lock.json"
    lock = json.loads(lock_path.read_text())
    for package in (lock, lock["packages"][""]):
        if check and package["version"] != version:
            raise ValueError("Version drift in package-lock.json")
        package["version"] = version
    if not check:
        lock_path.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n")

    for filename in ("README.md", "docs/agent-distribution.md", "docs/dsh-quick-start.md",
                     "plugins/lingmind/README.md"):
        path = ROOT / filename
        original = path.read_text()
        rendered = re.sub(
            r"(github:lingmind/annex#v|annex/releases/tag/v|LingMind Agent |lingmind-annex-|包标识是否为 `v)\d+\.\d+\.\d+",
            lambda match: match[1] + version, original,
        )
        if check and rendered != original:
            raise ValueError(f"Installation version drift: {filename}")
        if not check:
            path.write_text(rendered)
