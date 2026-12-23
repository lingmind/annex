"""Review an exact Alpha plan set. Apex owns permissions, expiry and single-use claims."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import batch
import daily
from release import require

ORDER = (
    "crux-app",
    "phoenix",
    "cortex-infer",
    "radix-app",
    "onyx",
    "onyx-beat",
    "onyx-worker",
    "flux",
)
DEPENDENT = {"radix-app", "onyx", "onyx-beat", "onyx-worker"}


def load(root, name):
    return json.loads((root / name).read_text())


def locked(root, *, historical=False):
    lock = load(root, "release-lock.json")
    work = batch.targets(load(root, "source-lock.json")["commits"], lock["services"])
    if not historical or "batch" in lock:
        require(work["batch"] == lock["batch"], "changed release lock")
    return work, lock["services"]["radix"]["gitCommit"]


def migrations(repo, old, new):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    require(
        all(re.fullmatch("[0-9a-f]{40}", s) for s in (old, new)), "invalid revisions"
    )
    git("merge-base", "--is-ancestor", old, new)
    result = {}
    for phase in ("migrations", "post-schema-migrations"):
        folder = "database/" + phase
        paths = git("diff", "--no-renames", "--name-only", "-z", old, new, "--", folder)
        for raw in paths.split(b"\0"):
            if not raw:
                continue
            path = raw.decode()
            if not path.endswith((".sql", ".mjs")):
                continue
            require(
                re.fullmatch(folder + r"/[0-9]+[A-Za-z0-9_.-]*\.(sql|mjs)", path)
                and not git("ls-tree", old, "--", path)
                and git("ls-tree", new, "--", path).startswith(b"100644 blob "),
                "changed, deleted or invalid migration",
            )
            result[path] = hashlib.sha256(git("show", new + ":" + path)).hexdigest()
    return result


def check_plan(plan, env, entry, backup):
    p = plan["parameters"]
    require(
        plan["environmentId"] == env
        and plan["action"] == "service.workload.upgrade"
        and plan["state"] == "prepared"
        and plan["requiredPermission"] == "service.deploy"
        and plan["planHash"]
        and plan["planId"]
        and plan["preconditions"]["resourceVersion"]
        and not p.get("requiresAgentUpgrade")
        and not plan.get("requiresAgentUpgrade")
        and all(p[k] == v for k, v in entry["params"].items())
        and p["configService"] == entry["configService"]
        and p["container"] == entry["container"]
        and p.get("radixBackupPlanId") == backup,
        "unexecutable or mismatched plan",
    )
    expiry = datetime.fromisoformat(
        re.sub(r"(\.\d{6})\d+", r"\1", plan["expiresAt"]).replace("Z", "+00:00")
    )
    require(expiry > datetime.now(timezone.utc), "expired plan")


def review(root, previous, repo, env, read, independent=False):
    require(not root.stat().st_mode & 0o077, "private batch directory required")
    work, new = locked(root)
    names = [n for n in ORDER if not independent or n not in DEPENDENT]
    items = []
    changes = {}
    if not independent:
        before, old = locked(previous, historical=True)
        changes = migrations(repo, old, new)
    for name in names:
        local = load(root, "preview-" + name + ".json")["plan"]
        plan = read("service_upgrade_status", {"planId": local["planId"]})
        require(
            all(
                plan[k] == local[k]
                for k in (
                    "planHash",
                    "planId",
                    "parameters",
                    "preconditions",
                    "expiresAt",
                )
            ),
            "plan drift",
        )
        backup = None
        if name == "radix-app":
            prior = before["targets"][name]["params"]
            image = plan["preconditions"]["currentImage"]
            base = "harbor.lingmind.cn/lingmind/radix:" + prior["imageTag"]
            require(
                image in (base, base + "@" + prior["imageDigest"]),
                "wrong Radix baseline",
            )
            if changes:
                backup = plan["parameters"].get("radixBackupPlanId")
                require(
                    backup,
                    "migration requires verified Radix backup and migration-capable plan",
                )
        check_plan(plan, env, work["targets"][name], backup)
        params = plan["parameters"]
        image = plan["preconditions"]["currentImage"]
        if image.split("@")[0].endswith(":" + params["imageTag"]):
            require(
                image.endswith("@" + params["imageDigest"]) and not backup,
                "same tag requires independent digest verification",
            )
        items.append(
            {
                k: plan[k]
                for k in (
                    "planId",
                    "planHash",
                    "risk",
                    "impact",
                    "expiresAt",
                    "parameters",
                    "preconditions",
                )
            }
        )
    require(len({p["planId"] for p in items}) == len(names), "duplicate plan")
    result = {
        "environmentId": env,
        "batch": work["batch"],
        "vertex": work["vertex"],
        "migrations": changes,
        "plans": items,
    }
    result["reviewId"] = hashlib.sha256(
        json.dumps(result, sort_keys=True).encode()
    ).hexdigest()
    return result


def execute(root, reviewed, approval, read, send):
    require(approval == reviewed["reviewId"], "approval mismatch")
    env = reviewed["environmentId"]
    work, _ = locked(root)
    require(work["batch"] == reviewed["batch"], "batch drift")
    receipts = {}
    for item in reviewed["plans"]:
        name = item["parameters"]["service"]
        pid = item["planId"]
        status = read("service_upgrade_status", {"planId": pid})
        require(
            status["planHash"] == item["planHash"] and status["planId"] == pid,
            "changed plan",
        )
        backup = item["parameters"].get("radixBackupPlanId")
        check_plan(status, env, work["targets"][name], backup)
        image = status["preconditions"]["currentImage"]
        if image.split("@")[0].endswith(":" + item["parameters"]["imageTag"]):
            require(
                image.endswith("@" + item["parameters"]["imageDigest"]) and not backup,
                "same tag requires independent digest verification",
            )
            continue
        token = load(root, "preview-" + name + ".json")["confirmationToken"]
        with (root / ("submitted-" + name + ".json")).open("x") as f:
            json.dump({"planId": pid, "batch": work["batch"]}, f)
        send({"planId": pid, "planHash": item["planHash"], "confirmationToken": token})
        deadline = time.monotonic() + (1400 if backup else 150)
        while True:
            status = read("service_upgrade_status", {"planId": pid})
            require(
                status["planId"] == pid
                and status["environmentId"] == env
                and status["planHash"] == item["planHash"],
                "status mismatch",
            )
            if status["state"] == "succeeded":
                break
            require(
                status["state"] == "executing" and time.monotonic() < deadline,
                "stop and reconcile original operation",
            )
            time.sleep(4)
        p = item["parameters"]
        proof = daily.verify_plan(env, pid, p["imageTag"], p["imageDigest"], read)
        require(
            proof["verified"] and proof["deployment"] == name and not proof["warnings"],
            "rollout failed checks",
        )
        receipts[name] = pid
        with (root / ("verified-" + name + ".json")).open("x") as f:
            json.dump({"batch": work["batch"], "planId": pid, "proof": proof}, f)
    result = {"batch": work["batch"], "plans": receipts}
    with (root / "receipts.json").open("x") as f:
        json.dump(result, f)
    return result


def acceptance(root, env, read):
    work, _ = locked(root)
    data = load(root, "receipts.json")
    require(data["batch"] == work["batch"], "receipt drift")
    vertex = load(root, "vertex-alpha-verified.json")
    before = load(root, "vertex-alpha-before.json")
    require(
        all(
            before[k] == vertex[k]
            for k in ("clients", "environmentId", "batch", "code")
        ),
        "Vertex baseline drift",
    )

    def sample():
        report = batch.audit(env, work, data["plans"], read, vertex)
        rows = report["deployments"]
        require(all(not rows[n]["warnings"] for n in work["targets"]), "warning events")
        return {n: rows[n]["restarts"] for n in work["targets"]}

    first = sample()
    time.sleep(62)
    require(sample() == first, "pod replacement or restart")
    checks = json.loads(
        subprocess.check_output(
            ["bash", str(Path(__file__).with_name("business.sh")), "alpha"], timeout=180
        )
    )
    import business

    require(
        checks["environment"] == "alpha" and business.passed(checks["checks"]),
        "business checks failed",
    )
    return {
        "batch": work["batch"],
        "rolloutsStable": True,
        "clientStatus": vertex["clientStatus"],
        "businessChecksPassed": 11,
        "inference": "requires independent Onyx to Infer test",
        "promotionApproved": False,
    }


def run(args, env, read, send):
    if args.accept:
        return acceptance(args.directory, env, read)
    result = review(
        args.directory, args.previous, args.repo, env, read, args.independent
    )
    if args.approved_review:
        return execute(args.directory, result, args.approved_review, read, send)
    return result


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--independent", action="store_true")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--approved-review")
    actions.add_argument("--accept", action="store_true")
    actions.add_argument("--prepare", action="store_true")
    parser.add_argument("--backup-plan")
    args = parser.parse_args()
    if not args.accept and not args.independent and not (args.previous and args.repo):
        parser.error("provide previous deployed lock directory and Radix repository")
    if args.backup_plan and (not args.prepare or args.independent):
        parser.error("backup requires full preparation")
    if args.approved_review or args.prepare:
        subprocess.run(
            [
                "bash",
                str(Path(__file__).with_name("ci.sh")),
                "verify-lock",
                str(args.directory),
            ],
            check=True,
        )
    if args.prepare:
        import alpha_preflight

        root = args.directory
        require(not root.stat().st_mode & 0o077, "private directory required")
        if not args.independent:
            _, old = locked(args.previous, historical=True)
            _, new = locked(root)
            changed = migrations(args.repo, old, new)
            require(
                bool(changed) == bool(args.backup_plan),
                "check Radix diff and verified backup first",
            )
            if changed:
                require(
                    daily.operator("alpha")["radixMigrationSchema"],
                    "migration API unavailable",
                )
        health = daily.operator("alpha", batch_check=alpha_preflight.baseline)
        names = [n for n in ORDER if not args.independent or n not in DEPENDENT]
        require(
            all(
                health["workloads"][n]["healthy"]
                and not health["workloads"][n]["truncated"]
                for n in names
            ),
            "unhealthy baseline",
        )
        with (root / "health.json").open("x") as f:
            json.dump(health, f)
        for name in names:
            extra = (
                [args.backup_plan] if name == "radix-app" and args.backup_plan else []
            )
            daily.operator("alpha", alpha_preview=(root, name, *extra))
    output = daily.operator("alpha", release_review=args)
    if "reviewId" in output:
        for entry in output["plans"]:
            entry.pop("planHash")
    print(json.dumps(output, indent=2))
