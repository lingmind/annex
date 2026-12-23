"""Read-only Vertex validation for an Apex configuration release."""

import argparse
import json
import os
from pathlib import Path
import re
import time

import daily
import release

ENVIRONMENTS = ("alpha", "beta", "wf3b", "scac", "180")
PARENT = "vertex-mqtt-operator"
CLIENT = "vertex-mqtt-client"
FIXED = {"vertex-gateway": "gateway", "vertex-media": "media", PARENT: "mqtt-operator"}
BROKER_LABEL = "mqttbroker.iot.lingmind.cn"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def evidence(root, code, action):
    path = root / f"vertex-{code}-{action}-evidence.json"
    samples = json.loads(path.read_text())
    require(len(samples) == (2 if action == "verify" else 1), "invalid sample count")
    for row in samples:
        require(
            row["code"] == code and 0 <= time.time() - row["at"] <= 300,
            "stale or foreign evidence",
        )
    if action == "verify":
        require(samples[1]["at"] - samples[0]["at"] >= 62, "short stability window")

    def bind(env_id, invoke):
        binding = invoke(
            "service_diagnostics_get",
            dict(environmentId=env_id, namespace="vertex", service=PARENT),
        )["status"]["workload"]
        snapshots = []
        for row in samples:
            deps = row["deployments"]
            meta = deps[PARENT]["metadata"]
            require(
                binding["name"] == PARENT
                and binding["namespace"] == "vertex"
                and binding["resourceVersion"] == meta["resourceVersion"]
                and binding["generation"] == meta["generation"],
                "environment mismatch or controller drift",
            )
            snapshots.append((env_id, deps, row["brokers"], row["pods"]))
        return snapshots

    return daily.operator(code, batch_check=bind)


def inventory(deps, brokers):
    clients = {}
    for cr in brokers:
        meta, spec = cr["metadata"], cr["spec"]
        require(not meta.get("deletionTimestamp"), "broker being removed")
        if spec["mode"] == "project":
            name = "mqtt-client-" + spec["brokerId"]
        elif spec["mode"] == "discovery":
            name = "mqtt-discovery-" + spec["endpointId"]
        else:
            raise ValueError("unknown broker mode")
        require(name not in clients, "duplicate client")
        clients[name] = meta["name"]
    actual = {
        name
        for name, dep in deps.items()
        if name.startswith(("mqtt-client-", "mqtt-discovery-"))
        or dep["metadata"].get("labels", {}).get("app") == "mqtt-client"
    }
    require(set(clients) == actual, "missing or unexpected MQTT deployments")
    for name, broker in clients.items():
        meta = deps[name]["metadata"]
        require(
            meta["labels"][BROKER_LABEL] == broker
            and any(
                owner["kind"] == "MQTTBroker"
                and owner["name"] == broker
                and owner.get("controller")
                for owner in meta["ownerReferences"]
            ),
            name + " owner mismatch",
        )
    return clients


def named(items, name):
    (item,) = [x for x in items if x["name"] == name]
    return item


def verify(snapshot, images, before):
    env, deps, brokers, pods = snapshot
    clients = inventory(deps, brokers)
    require(
        env == before["environmentId"] and clients == before["clients"],
        "environment or client set changed",
    )
    refs = {x["repository"].split("/")[-1]: x for x in images}
    require(
        set(refs) == set(release.IMAGES["vertex"]) and len(images) == 4,
        "incomplete Vertex images",
    )
    tag = refs[PARENT]["imageTag"]
    require(
        all(
            x["imageTag"] == tag
            and x["repository"] == release.REGISTRY + k
            and re.fullmatch("sha256:[a-f0-9]{64}", x["registryManifestDigest"])
            for k, x in refs.items()
        ),
        "invalid Vertex image set",
    )

    def image(key):
        return refs[key]["repository"] + ":" + tag

    for cr in brokers:
        require(cr["spec"]["image"] == image(CLIENT), "stale MQTTBroker image")
    for pod in pods:
        labels = pod["metadata"].get("labels", {})
        if labels.get("app") == "mqtt-client":
            require(labels.get(BROKER_LABEL) in clients.values(), "orphan MQTT pod")
    workloads = {}
    for name, container in {**FIXED, **dict.fromkeys(clients, "mqtt-client")}.items():
        dep = deps[name]
        meta, spec, status = dep["metadata"], dep["spec"], dep["status"]
        count = spec["replicas"]
        require(
            not meta.get("deletionTimestamp")
            and count > 0
            and status["observedGeneration"] == meta["generation"]
            and all(
                status.get(k) == count
                for k in (
                    "replicas",
                    "updatedReplicas",
                    "readyReplicas",
                    "availableReplicas",
                )
            )
            and not status.get("unavailableReplicas"),
            name + " rollout pending",
        )
        key = CLIENT if name in clients else name
        target = named(spec["template"]["spec"]["containers"], container)
        require(target["image"] == image(key), name + " template mismatch")
        if name == PARENT:
            for field, value in [
                ("IMAGE_TAG", tag),
                ("IMAGE_REPOSITORY", release.REGISTRY.rstrip("/")),
            ]:
                require(
                    named(target["env"], field).get("value") == value,
                    "controller " + field + " mismatch",
                )
        labels = spec["selector"]["matchLabels"]
        require(
            labels and not spec["selector"].get("matchExpressions"),
            "unsupported selector",
        )
        evidence = {}
        for pod in pods:
            pm = pod["metadata"]
            if not all(pm.get("labels", {}).get(k) == v for k, v in labels.items()):
                continue
            ps = pod["status"]
            require(
                not pm.get("deletionTimestamp")
                and ps["phase"] == "Running"
                and any(
                    c["type"] == "Ready" and c["status"] == "True"
                    for c in ps["conditions"]
                ),
                name + " pod not ready",
            )
            running = named(ps["containerStatuses"], container)
            require(
                running["ready"]
                and "running" in running["state"]
                and named(pod["spec"]["containers"], container)["image"] == image(key)
                and running["imageID"].split("@")[-1]
                == refs[key]["registryManifestDigest"],
                name + " runtime digest mismatch",
            )
            evidence[pm["uid"]] = running["restartCount"]
        require(len(evidence) == count, name + " pod count mismatch")
        workloads[name] = dict(
            generation=meta["generation"],
            pods=evidence,
            digest=refs[key]["registryManifestDigest"],
        )
    return dict(
        environmentId=env,
        tag=tag,
        clients=clients,
        workloads=workloads,
        clientStatus="verified" if clients else "no_managed_clients",
        mqttClientsVerified=bool(clients),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["before", "verify", "inspect"])
    parser.add_argument("code", choices=ENVIRONMENTS)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    snapshots = evidence(args.directory, args.code, args.action)
    if args.action == "inspect":
        env, deps, brokers, pods = snap = snapshots[0]
        tag = named(
            deps[PARENT]["spec"]["template"]["spec"]["containers"], "mqtt-operator"
        )["image"].split(":")[-1]
        require(re.fullmatch(r"2\.2-b[0-9]+", tag), "invalid live tag")
        images = [release.manifest(repo, tag) for repo in release.IMAGES["vertex"]]
        return dict(
            verify(
                snap, images, dict(environmentId=env, clients=inventory(deps, brokers))
            ),
            mode="inspection_only",
        )
    root = args.directory
    lock = json.loads((root / "release-lock.json").read_text())
    source = json.loads((root / "source-lock.json").read_text())
    batch = release.validate(source["commits"], lock["services"])
    require(batch == lock["batch"], "release lock changed")
    file = root / ("vertex-" + args.code + "-before.json")
    if args.action == "before":
        env, deps, brokers, _ = snapshots[0]
        record = dict(
            batch=batch,
            code=args.code,
            environmentId=env,
            clients=inventory(deps, brokers),
        )
        with file.open("x") as out:
            json.dump(record, out)
        return record
    before = json.loads(file.read_text())
    require(before["batch"] == batch and before["code"] == args.code, "wrong baseline")
    images = lock["services"]["vertex"]["registryImages"]
    proof = root / ("vertex-" + args.code + "-verified.json")
    proof.unlink(missing_ok=True)
    first = verify(snapshots[0], images, before)
    require(
        first == verify(snapshots[1], images, before),
        "rollout or restarts changed in stability window",
    )
    report = dict(first, batch=batch, code=args.code, verified=True, stableSeconds=62)
    proof.write_text(json.dumps(report))
    return report


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(json.dumps(main()))
    except Exception as exc:
        raise SystemExit(
            str(exc)
            if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError)
            else "Vertex verification incomplete: " + type(exc).__name__
        ) from None
