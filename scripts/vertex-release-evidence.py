"""Collect only non-secret image and readiness fields for local weekday release checks."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time


def require(ok, message):
    if not ok:
        raise ValueError(message)


def get(code, resource):
    cfg = Path.home() / ".kube" / ("config-" + ("lm" if code == "180" else code))
    proc = subprocess.run(
        [
            "kubectl",
            "--kubeconfig",
            str(cfg),
            "--request-timeout=15s",
            "-n",
            "vertex",
            "get",
            resource,
            "-o",
            "json",
        ],
        capture_output=True,
        timeout=35,
        check=True,
    )
    result = json.loads(proc.stdout)
    require(not result.get("metadata", {}).get("continue"), "partial " + resource)
    return result["items"]


def select(obj, keys):
    return {key: obj[key] for key in keys.split() if key in obj}


def containers(spec):
    result = []
    for c in spec["containers"]:
        item = select(c, "name image")
        if c["name"] == "mqtt-operator":
            item["env"] = [
                select(x, "name value")
                for x in c.get("env", [])
                if x["name"] in ("IMAGE_TAG", "IMAGE_REPOSITORY")
            ]
        result.append(item)
    return result


def metadata(obj):
    meta = select(
        obj["metadata"], "name uid generation resourceVersion deletionTimestamp labels"
    )
    meta["ownerReferences"] = [
        select(o, "kind name controller")
        for o in obj["metadata"].get("ownerReferences", [])
    ]
    return meta


def relevant(obj):
    meta = obj["metadata"]
    return (
        meta["name"].startswith(
            (
                "vertex-gateway",
                "vertex-media",
                "vertex-mqtt-operator",
                "mqtt-client-",
                "mqtt-discovery-",
            )
        )
        or meta.get("labels", {}).get("app") == "mqtt-client"
    )


def sample(code):
    deps = {}
    for dep in get(code, "deployments"):
        if not relevant(dep):
            continue
        spec = select(dep["spec"], "replicas selector")
        spec["template"] = {
            "spec": {"containers": containers(dep["spec"]["template"]["spec"])}
        }
        deps[dep["metadata"]["name"]] = dict(
            metadata=metadata(dep),
            spec=spec,
            status=select(
                dep.get("status", {}),
                "observedGeneration replicas updatedReplicas availableReplicas readyReplicas unavailableReplicas",
            ),
        )
    brokers = [
        dict(
            metadata=select(cr["metadata"], "name deletionTimestamp"),
            spec=select(cr["spec"], "mode brokerId endpointId image"),
        )
        for cr in get(code, "mqttbrokers.iot.lingmind.cn")
    ]
    pods = []
    for pod in get(code, "pods"):
        if not relevant(pod):
            continue
        raw = pod.get("status", {})
        status = dict(
            phase=raw.get("phase"),
            conditions=[select(c, "type status") for c in raw.get("conditions", [])],
            containerStatuses=[
                dict(
                    select(c, "name imageID ready restartCount"),
                    state=list(c.get("state", {})),
                )
                for c in raw.get("containerStatuses", [])
            ],
        )
        pods.append(
            dict(
                metadata=metadata(pod),
                spec=dict(containers=containers(pod["spec"])),
                status=status,
            )
        )
    return dict(code=code, at=time.time(), deployments=deps, brokers=brokers, pods=pods)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["before", "verify", "inspect"])
    parser.add_argument("code", choices=["alpha", "beta", "wf3b", "scac", "180"])
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    dest = args.directory / f"vertex-{args.code}-{args.action}-evidence.json"
    if dest.exists() and args.action == "before":
        raise SystemExit("Preserve the original baseline")
    for name in [dest, args.directory / f"vertex-{args.code}-verified.json"]:
        if args.action == "verify":
            name.unlink(missing_ok=True)
    snapshots = [sample(args.code)]
    if args.action == "verify":
        time.sleep(62)
        snapshots.append(sample(args.code))
    with dest.open("w" if args.action == "inspect" else "x") as f:
        json.dump(snapshots, f)
    print(dest)
