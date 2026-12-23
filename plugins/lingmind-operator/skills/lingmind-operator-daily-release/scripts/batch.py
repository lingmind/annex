"""Prepare offline plan inputs and check all release receipts. No mutation API."""

import argparse
import json
from pathlib import Path

import daily
import release
import vertex_verify

# Verified alpha identities. Other environments need an independent runtime inventory.
ALPHA = {
    "crux": [("crux-app", "crux-app", "crux")],
    "radix": [("radix-app", "radix-app", "radix")],
    "phoenix": [("phoenix", "phoenix", "phoenix")],
    "flux": [("flux", "flux", "flux")],
    "onyx": [
        ("onyx", "api", "onyx"),
        ("onyx-beat", "beat", "onyx"),
        ("onyx-worker", "worker", "onyx"),
    ],
    "cortex": [("cortex-infer", "cortex-infer", "cortex-infer")],
}


def targets(commits, services):
    batch = release.validate(commits, services)
    out = {}
    for s, items in ALPHA.items():
        row = services[s]
        digests = {
            r["repository"].split("/")[-1]: r["registryManifestDigest"]
            for r in row["registryImages"]
        }
        for name, container, image in items:
            t = dict(
                namespace="cortex-infer" if s == "cortex" else s,
                service=name,
                imageTag=row["imageTag"],
                imageDigest=digests[image],
            )
            out[name] = dict(configService=s, container=container, params=t)
    return dict(
        batch=batch,
        targets=out,
        vertex=dict(
            method="apex-service-install",
            configService="vertex",
            imageTag=services["vertex"]["imageTag"],
            images=services["vertex"]["registryImages"],
        ),
    )


def audit(env, work, receipts, invoke, vertex):
    release.require(
        vertex["batch"] == work["batch"]
        and vertex["code"] == "alpha"
        and vertex["environmentId"] == env
        and vertex["verified"] is True
        and vertex["stableSeconds"] >= 60
        and vertex["tag"] == work["vertex"]["imageTag"],
        "missing or mismatched Vertex verification",
    )
    clients = vertex["clients"]
    release.require(
        vertex["mqttClientsVerified"] is bool(clients)
        and vertex["clientStatus"] == ("verified" if clients else "no_managed_clients")
        and set(vertex["workloads"]) == set(vertex_verify.FIXED) | set(clients),
        "MQTT inventory mismatch",
    )
    digests = {
        x["repository"].split("/")[-1]: x["registryManifestDigest"]
        for x in work["vertex"]["images"]
    }
    for name, row in vertex["workloads"].items():
        key = vertex_verify.CLIENT if name in clients else name
        release.require(
            row["pods"] and row["digest"] == digests[key],
            "Vertex proof mismatch: " + name,
        )
    release.require(
        set(receipts) == set(work["targets"])
        and len(set(receipts.values())) == len(receipts),
        "missing or duplicated receipts",
    )
    reports = {}
    for name, entry in work["targets"].items():
        t = entry["params"]
        pid = receipts[name]
        r = daily.verify_plan(env, pid, t["imageTag"], t["imageDigest"], invoke)
        release.require(
            r["verified"]
            and r["deployment"] == name
            and r["namespace"] == t["namespace"]
            and r["container"] == entry["container"]
            and r["configService"] == entry["configService"],
            "deployment mismatch: " + name,
        )
        reports[name] = r
    reports.update(vertex["workloads"])
    return dict(
        batch=work["batch"],
        verified=True,
        deployments=reports,
        clientStatus=vertex["clientStatus"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--receipts", type=Path)
    a = p.parse_args()
    root = a.directory
    source = json.loads((root / "source-lock.json").read_text())
    locked = json.loads((root / "release-lock.json").read_text())
    work = targets(source["commits"], locked["services"])
    release.require(work["batch"] == locked["batch"], "lock changed")
    if a.receipts:
        data = json.loads(a.receipts.read_text())
        release.require(data["batch"] == work["batch"], "batch mismatch")
        vertex = json.loads((root / "vertex-alpha-verified.json").read_text())
        baseline = json.loads((root / "vertex-alpha-before.json").read_text())
        release.require(
            all(
                baseline[k] == vertex[k]
                for k in ("clients", "environmentId", "batch", "code")
            ),
            "Vertex baseline changed",
        )
        work = daily.operator(
            "alpha",
            batch_check=lambda env, invoke: audit(
                env, work, data["plans"], invoke, vertex
            ),
        )
    print(json.dumps(work, indent=2))
