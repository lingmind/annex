"""Prepare only a locked alpha upgrade preview. Execution is not part of this command."""

import json
import os
import sys
from pathlib import Path

import batch
import daily
from release import require


def prepare(env_id, read, request, plan):
    root, name, *backup = request
    require(
        not backup or (name == "radix-app" and len(backup) == 1 and backup[0]),
        "unexpected backup",
    )

    lock = json.loads((root / "release-lock.json").read_text())
    work = batch.targets(
        json.loads((root / "source-lock.json").read_text())["commits"], lock["services"]
    )
    require(work["batch"] == lock["batch"], "changed release lock")
    baseline = json.loads((root / "health.json").read_text())
    require(env_id == baseline["environmentId"], "unexpected environment")
    entry = work["targets"][name]
    t = entry["params"]
    args = {"environmentId": env_id}
    if backup:
        t["radixMigration"] = True
        if backup[0] != "--migrate":
            t["radixBackupPlanId"] = backup[0]
    caps = read("operator_capabilities_list", args)
    require(
        any(c["name"] == "service.workload.upgrade" and c["available"] for c in caps),
        "upgrade unavailable",
    )
    (config,) = [
        c
        for c in read("service_deploy_configs_list", args)
        if c["service"] == entry["configService"]
    ]
    require(config["revision"] == "1.0.0", "config revision changed")
    d = read(
        "service_diagnostics_get", dict(**args, namespace=t["namespace"], service=name)
    )
    w = d["status"]["workload"]
    require(
        d["status"]["ready"]
        and w["name"] == name
        and w["namespace"] == t["namespace"]
        and w["generation"]
        == baseline["workloads"][name]["generation"]
        == w["observedGeneration"]
        and len(d["pods"]) == w["replicas"] > 0
        and not d["podsTruncated"]
        and all(
            any(c["name"] == entry["container"] and c["ready"] for c in p["containers"])
            for p in d["pods"]
        ),
        "runtime changed",
    )
    path = root / ("preview-" + name + ".json")
    require(not root.stat().st_mode & 0o077, "private directory required")
    with path.open("x") as f:
        result = plan(dict(**args, **t, configRevision=config["revision"]))
        json.dump(result, f)
        params = result["plan"]["parameters"]
        require(
            params.get("radixBackupPlanId") == t.get("radixBackupPlanId")
            and params.get("radixMigration", False) is bool(backup),
            "migration request mismatch",
        )
    return result


if __name__ == "__main__":
    os.umask(0o077)
    result = daily.operator("alpha", alpha_preview=(Path(sys.argv[1]), *sys.argv[2:]))
    result = result["plan"]
    print(
        {
            k: result.get(k)
            for k in ("state", "expiresAt", "risk", "requiresAgentUpgrade")
        }
    )
    print(result["parameters"].get("requiresAgentUpgrade", False))
