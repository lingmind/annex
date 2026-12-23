"""Deployment artifact verification for a coordinated main release."""

import argparse
import hashlib
import json
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import daily

IMAGES = {
    "vertex": [
        "vertex-gateway",
        "vertex-media",
        "vertex-mqtt-operator",
        "vertex-mqtt-client",
    ],
    "cortex": ["cortex-infer"],
}
REGISTRY = "harbor.lingmind.cn/lingmind/"
client = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), daily.NoRedirect()
)


def manifest(repository, tag):
    url = f"https://harbor.lingmind.cn/v2/lingmind/{repository}/manifests/{tag}"
    headers = {
        "Accept": "application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.manifest.v1+json"
    }
    try:
        response = client.open(urllib.request.Request(url, headers=headers), timeout=30)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise
        auth = dict(re.findall(r'(\w+)="([^"]*)"', exc.headers["WWW-Authenticate"]))
        realm = auth.pop("realm")
        if realm not in (
            "https://harbor.lingmind.cn:8443/service/token",
            "https://harbor.lingmind.cn/service/token",
        ):
            raise RuntimeError("unexpected registry authentication realm")
        with client.open(
            realm + "?" + urllib.parse.urlencode(auth), timeout=30
        ) as token_response:
            token = json.load(token_response)["token"]
        headers["Authorization"] = "Bearer " + token
        response = client.open(urllib.request.Request(url, headers=headers), timeout=30)
    with response:
        body = response.read()
        digest = response.headers["Docker-Content-Digest"]
    if digest != "sha256:" + hashlib.sha256(body).hexdigest():
        raise RuntimeError(f"registry digest mismatch for {repository}:{tag}")
    return {
        "repository": f"harbor.lingmind.cn/lingmind/{repository}",
        "imageTag": tag,
        "registryManifestDigest": digest,
    }


def require(condition, label):
    if not condition:
        raise ValueError(label)


def validate(commits, services):
    require(set(commits) == set(services) == set(daily.SERVICES), "service set")
    for s, sha in commits.items():
        b = services[s]
        require(
            re.fullmatch("[a-f0-9]{40}", sha)
            and b["gitCommit"] == sha
            and re.fullmatch(r"2[.]2-b[1-9][0-9]*", b["imageTag"]),
            s,
        )
        expected = {REGISTRY + r for r in IMAGES.get(s, [s])}
        images = b["registryImages"]
        require(
            len(images) == len(expected)
            and {i["repository"] for i in images} == expected,
            s + " repositories",
        )
        require(
            all(
                i["imageTag"] == b["imageTag"]
                and re.fullmatch("sha256:[0-9a-f]{64}", i["registryManifestDigest"])
                for i in images
            ),
            s + " digest",
        )
    return hashlib.sha256(
        json.dumps([commits, services], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def remote(s):
    repo = daily.ROOT / s

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(repo), *args],
            text=True,
            timeout=60,
            stderr=subprocess.DEVNULL,
        ).strip()

    require(
        git("remote", "get-url", "origin")
        in [f"git@github.com:lingmind/{s}.git", f"https://github.com/lingmind/{s}.git"],
        s + " origin",
    )
    sha, ref = git("ls-remote", "--exit-code", "origin", "refs/heads/main").split()
    require(ref == "refs/heads/main" and re.fullmatch("[a-f0-9]{40}", sha), s + " ref")
    return sha


def snapshot(pool):
    return dict(zip(daily.SERVICES, pool.map(remote, daily.SERVICES)))


def run(mode, root, artifacts=None):
    require(mode in ("lock", "verify"), "invalid mode")
    if mode == "lock":
        require(artifacts is not None, "verified artifact manifest required")
        services = json.loads(artifacts.read_text())["services"]
        commits = {name: entry["gitCommit"] for name, entry in services.items()}
    else:
        commits = json.loads((root / "source-lock.json").read_text())["commits"]
        release = json.loads((root / "release-lock.json").read_text())
        services = release["services"]
    fingerprint = validate(commits, services)
    if mode == "verify":
        require(release["batch"] == fingerprint, "lock changed")

    def inspect(i):
        require(
            manifest(i["repository"].split("/")[-1], i["imageTag"]) == i,
            "registry drift",
        )

    with ThreadPoolExecutor(4) as pool:
        require(snapshot(pool) == commits, "main drift")
        images = [i for b in services.values() for i in b["registryImages"]]
        list(pool.map(inspect, images))
        if mode == "lock":
            require(snapshot(pool) == commits, "main drift")
            root.mkdir(mode=0o700, parents=True, exist_ok=False)
            for filename, data in [
                ("source-lock.json", dict(commits=commits)),
                (
                    "release-lock.json",
                    dict(
                        services=services,
                        batch=fingerprint,
                        createdAt=datetime.now(timezone.utc).isoformat(),
                    ),
                ),
            ]:
                with (root / filename).open("x") as f:
                    json.dump(data, f, indent=2)
    print(
        json.dumps(
            dict(batch=fingerprint, tags={s: b["imageTag"] for s, b in services.items()})
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["lock", "verify"])
    p.add_argument("directory", type=Path)
    p.add_argument("--artifacts", type=Path)
    a = p.parse_args()
    try:
        run(a.mode, a.directory, a.artifacts)
    except Exception as e:
        raise SystemExit(
            str(e)
            if type(e) == ValueError
            else "Verification blocked: " + type(e).__name__
        ) from None
