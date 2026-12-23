"""Read-only CI and registry evidence for a coordinated main release."""

import argparse
import base64
import hashlib
import json
import os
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


def collect(pair):
    s, sha = pair
    job = s + "-" + daily.VERSION
    state = daily.job_state(job)
    auth = base64.b64encode(
        (os.environ["JENKINS_USER"] + ":" + os.environ["JENKINS_API_TOKEN"]).encode()
    ).decode()
    for item in state["builds"]:
        if item["building"]:
            continue
        n = int(item["number"])
        url = os.environ["JENKINS_URL"].rstrip("/") + f"/job/{job}/{n}/api/json"
        with client.open(
            urllib.request.Request(url, headers={"Authorization": "Basic " + auth}),
            timeout=20,
        ) as r:
            raw = json.load(r)
        refs = [
            a["lastBuiltRevision"]
            for a in raw["actions"]
            if a.get("lastBuiltRevision") and a.get("_class", "").endswith(".BuildData")
        ]
        if not refs or refs[-1]["SHA1"] != sha:
            continue
        params = {
            a["name"]: a["value"]
            for item in raw["actions"]
            for a in item.get("parameters", [])
            if a["name"]
            in (
                "BRANCH",
                "COMPONENT",
                "RELEASE_VERSION",
                "DEPLOY",
                "APEX_ENV_IDS",
                "IMAGE_TAG",
            )
        }
        tag = f"{daily.VERSION}-b{n}"
        b = dict(
            gitCommit=sha,
            checkoutRefs=[a["name"] for a in refs[-1]["branch"]],
            parameters=params,
            buildNumber=n,
            building=raw["building"],
            result=raw["result"],
            imageTag=tag,
        )
        if (
            not daily.matches(b, sha, s)
            or "refs/remotes/origin/main" not in b["checkoutRefs"]
        ):
            continue
        if not re.search(
            r"(?<![\w.-])" + re.escape(tag) + r"(?![\w.-])",
            raw.get("description") or "",
        ):
            continue
        b["registryImages"] = [manifest(r, tag) for r in IMAGES.get(s, [s])]
        return b
    return None


def validate(commits, builds):
    require(set(commits) == set(builds) == set(daily.SERVICES), "service set")
    for s, sha in commits.items():
        b = builds[s]
        require(
            re.fullmatch("[a-f0-9]{40}", sha)
            and daily.matches(b, sha, s)
            and "refs/remotes/origin/main" in b["checkoutRefs"],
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
        json.dumps([commits, builds], sort_keys=True, separators=(",", ":")).encode()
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


def run(mode, root):
    if mode == "verify":
        commits = json.loads((root / "source-lock.json").read_text())["commits"]
        release = json.loads((root / "release-lock.json").read_text())
        builds = release["services"]
        fingerprint = validate(commits, builds)
        require(release["batch"] == fingerprint, "lock changed")
    with ThreadPoolExecutor(4) as pool:
        latest = snapshot(pool)
        if mode == "lock":
            commits = latest
            builds = dict(zip(commits, pool.map(collect, commits.items())))
            missing = [s for s, b in builds.items() if not b]
            if missing:
                raise ValueError("No verified main build: " + ",".join(missing))
            fingerprint = validate(commits, builds)
            require(commits == snapshot(pool), "main drift")
            root.mkdir(mode=0o700, parents=True, exist_ok=False)
            for filename, data in [
                ("source-lock.json", dict(commits=commits)),
                (
                    "release-lock.json",
                    dict(
                        services=builds,
                        batch=fingerprint,
                        createdAt=datetime.now(timezone.utc).isoformat(),
                    ),
                ),
            ]:
                with (root / filename).open("x") as f:
                    json.dump(data, f, indent=2)
        else:
            require(latest == commits, "main drift")

            def inspect(i):
                require(
                    manifest(i["repository"].split("/")[-1], i["imageTag"]) == i,
                    "registry drift",
                )

            list(
                pool.map(
                    inspect, [i for b in builds.values() for i in b["registryImages"]]
                )
            )
    print(
        json.dumps(
            dict(batch=fingerprint, tags={s: b["imageTag"] for s, b in builds.items()})
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["lock", "verify"])
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    try:
        run(a.mode, a.directory)
    except Exception as e:
        raise SystemExit(
            str(e)
            if type(e) == ValueError
            else "Verification blocked: " + type(e).__name__
        ) from None
