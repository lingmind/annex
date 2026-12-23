"""Operator deployment checks."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import urllib.request as http

SERVICES = ("crux", "radix", "phoenix", "vertex", "flux", "onyx", "cortex")
ROOT = Path.home() / "lingmind" / "github"
CLI = ROOT / "matrix/scripts/lm_devops.py"


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def verify_plan(env_id, plan_id, tag, digest, invoke):
    plan = invoke("service_upgrade_status", {"planId": plan_id})
    if (
        plan.get("planId") != plan_id
        or plan.get("environmentId") != env_id
        or plan.get("action") != "service.workload.upgrade"
    ):
        raise ValueError("Unexpected plan binding")
    params = plan["parameters"]
    if params["imageTag"] != tag or (params.get("imageDigest") or "") != digest:
        raise ValueError("Unexpected target tag or digest")
    report = dict(
        state=plan["state"],
        verified=False,
        requiresAgentUpgrade=params.get("requiresAgentUpgrade", False),
        imageTag=tag,
        namespace=params["namespace"],
        deployment=params["service"],
        container=params["container"],
        configService=params.get("configService"),
    )
    if plan["state"] != "succeeded" or report["requiresAgentUpgrade"]:
        return report
    result = plan["resultSummary"]
    if params.get("radixMigration") or params.get("radixBackupPlanId"):
        report["migrationVerified"] = (
            result.get("radixPreVerified") is True
            and result.get("radixPostVerified") is True
        )
        if not report["migrationVerified"]:
            return report
    image, workload = result["image"], result["workload"]
    expected = image["repository"] + ":" + tag + ("@" + digest if digest else "")
    report["imageVerified"] = (
        all(
            result.get(k) is True
            for k in ("workloadVerified", "imageVerified", "rolloutVerified")
        )
        and image["image"] == expected
        and image["container"] == params["container"]
        and result["configRevision"] == params["configRevision"]
        and workload["kind"] == "Deployment"
        and workload["name"] == params["service"]
        and workload["namespace"] == params["namespace"]
    )
    diag = invoke(
        "service_diagnostics_get",
        dict(
            environmentId=env_id,
            namespace=params["namespace"],
            service=params["service"],
        ),
    )
    live = diag["status"]["workload"]
    count = live["replicas"]
    pods = diag["pods"]
    report.update(
        ready=live["readyReplicas"],
        desired=count,
        warnings=sorted(
            {e["reason"] for e in diag["events"] if e["type"] == "Warning"}
        ),
        partial=diag["podsTruncated"] or diag["eventsTruncated"],
        restarts={
            p["name"]: sum(c["restartCount"] for c in p["containers"]) for p in pods
        },
    )
    report["verified"] = (
        report["imageVerified"]
        and not report["partial"]
        and diag["status"]["ready"] is True
        and live["namespace"] == params["namespace"]
        and live["name"] == params["service"]
        and live["generation"] == live["observedGeneration"] == workload["generation"]
        and count > 0
        and count
        == len(pods)
        == live["availableReplicas"]
        == live["readyReplicas"]
        == live["updatedReplicas"]
        and all(
            p["phase"] == "Running"
            and any(c["name"] == params["container"] for c in p["containers"])
            and all(c["ready"] for c in p["containers"])
            for p in pods
        )
    )
    if params["service"] == "vertex-mqtt-operator":
        digest = params.get("mqttClientDigest", "")
        names = params.get("mqttClients", "")
        repo = image["repository"]
        expected_client = (
            repo.rsplit("/", 1)[0] + "/vertex-mqtt-client:" + tag + "@" + digest
        )
        report.update(
            mqttClientDigest=digest,
            mqttClientsVerified=bool(
                re.fullmatch("sha256:[0-9a-f]{64}", digest)
                and repo.endswith("/vertex-mqtt-operator")
                and isinstance(names, str)
                and names
                and names.split(",") == sorted(set(names.split(",")))
                and all(
                    re.fullmatch(r"mqtt-(client|discovery)-[a-z0-9][a-z0-9.-]*", n)
                    for n in names.split(",")
                )
                and names == result.get("mqttClients")
                and result.get("mqttClientImage") == expected_client
            ),
        )
        report["verified"] = report["verified"] and report["mqttClientsVerified"]
    return report


def preflight(code, tools, invoke, verify=None, batch_check=None):
    targets = invoke("environments_list", {})
    if isinstance(targets, dict):
        if targets.get("continue") or targets.get("truncated"):
            raise ValueError("Incomplete environment catalog")
        targets = targets["items"]
    matches = [e for e in targets if e.get("code") == code]
    if len(matches) != 1 or code not in ("alpha", "beta", "wf3b", "scac", "180"):
        raise ValueError("Ambiguous or excluded target")
    args = dict(environmentId=matches[0]["id"])
    env = invoke("environment_get", args)
    if (
        env["id"] != args["environmentId"]
        or env["code"] != code
        or env["isActive"] is not True
        or (code == "180" and env["name"] != "LingMind")
    ):
        raise ValueError("Target mismatch")
    live = (
        "environmentId"
        in tools["operator_capabilities_list"]["inputSchema"]["properties"]
    )
    caps = invoke("operator_capabilities_list", args if live else {})
    if batch_check is not None:
        return batch_check(env["id"], invoke)
    if verify is not None:
        return verify_plan(env["id"], verify.plan_id, verify.tag, verify.digest, invoke)
    required = {
        "operator_plan_cancel",
        "service_upgrade_plan",
        "service_upgrade_execute",
        "service_upgrade_status",
        "service_status_get",
        "service_diagnostics_get",
        "k8s_pods_list",
        "k8s_logs_read",
    }
    result = dict(
        code=code,
        name=env["name"],
        missingTools=sorted(required - set(tools)),
        radixMigrationSchema="radixMigration"
        in tools.get("service_upgrade_plan", {})
        .get("inputSchema", {})
        .get("properties", {}),
        digestPlanSchema="imageDigest"
        in tools.get("service_upgrade_plan", {})
        .get("inputSchema", {})
        .get("properties", {}),
        agentUpgrade=any(
            c["name"] == "service.workload.upgrade" and c["available"] is True
            for c in caps
        )
        if live
        else None,
    )
    configs = invoke("service_deploy_configs_list", args)
    result["configRevisions"] = {
        s: [c["revision"] for c in configs if c["service"] == s] for s in SERVICES
    }
    namespaces = invoke("k8s_namespaces_list", args)
    result["namespaceRead"] = True
    result["namespaceCoverage"] = namespaces.get("coverage")
    result["partial"] = bool(namespaces.get("continue") or namespaces.get("truncated"))
    # Informational only. Vertex is installed from Apex configuration.
    result["vertexReleaseMode"] = "apex-service-install"
    result["mqttPlanSchema"] = "mqttClientDigest" in (
        tools.get("service_upgrade_plan", {})
        .get("inputSchema", {})
        .get("properties", {})
    )
    return result


def operator(
    code, verify=None, batch_check=None, *, alpha_preview=None, release_review=None
):
    SERVER = "lingmind-operator"
    with subprocess.Popen(
        ["codex", "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as proc:
        seq = 0

        def rpc(method, params, notify=False):
            nonlocal seq
            seq += 1
            request = dict(jsonrpc="2.0", method=method, params=params)
            if not notify:
                request["id"] = seq
            print(json.dumps(request), file=proc.stdin, flush=True)
            if notify:
                return
            for line in proc.stdout:
                response = json.loads(line)
                if "method" in response or response.get("id") != seq:
                    continue
                if "error" in response:
                    raise RuntimeError(
                        f"{method} failed. Check the Operator connection and authorization."
                    )
                return response["result"]
            raise RuntimeError("Codex host disconnected")

        try:
            rpc(
                "initialize",
                dict(
                    clientInfo=dict(name="operator_release_check", version="1.0.0"),
                    capabilities=dict(experimentalApi=True),
                ),
            )
            rpc("initialized", {}, True)
            thread = rpc("thread/start", dict(ephemeral=True, sandbox="read-only"))[
                "thread"
            ]["id"]
            inventory = rpc(
                "mcpServerStatus/list", dict(threadId=thread, serverName=SERVER)
            )
            tools = next(
                (s["tools"] for s in inventory["data"] if s["name"] == SERVER), {}
            )
            required = {"environment_get", "operator_capabilities_list"}
            if not required.issubset(tools):
                raise RuntimeError("Required Operator tools unavailable in this host")

            def invoke(tool, arguments):
                if tool not in tools or tool not in {
                    "environment_get",
                    "operator_capabilities_list",
                    "service_deploy_configs_list",
                    "environments_list",
                    "k8s_namespaces_list",
                    "k8s_workloads_list",
                    "service_upgrade_status",
                    "service_diagnostics_get",
                }:
                    raise RuntimeError("Required read-only tool unavailable")
                return dispatch(tool, arguments)

            def dispatch(tool, arguments):
                reply = rpc(
                    "mcpServer/tool/call",
                    dict(
                        threadId=thread, server=SERVER, tool=tool, arguments=arguments
                    ),
                )
                if reply.get("isError"):
                    raise RuntimeError(
                        f"Operator rejected {tool}. Check authorization and target."
                    )
                data = reply.get("structuredContent") or json.loads(
                    reply["content"][0]["text"]
                )
                return data["result"]

            if release_review is not None:
                if (
                    code != "alpha"
                    or verify
                    or batch_check
                    or alpha_preview
                    or "service_upgrade_execute" not in tools
                ):
                    raise ValueError("Expected dedicated Alpha review")
                import gates

                def review(env_id, read):
                    return gates.run(
                        release_review,
                        env_id,
                        read,
                        lambda args: dispatch("service_upgrade_execute", args),
                    )

                batch_check = review
            if alpha_preview is not None:
                if (
                    code != "alpha"
                    or verify
                    or batch_check
                    or "service_upgrade_plan" not in tools
                ):
                    raise ValueError("Expected dedicated alpha preview")
                import alpha_preview as preview

                def prepare(env_id, read):
                    return preview.prepare(
                        env_id,
                        read,
                        alpha_preview,
                        lambda args: dispatch("service_upgrade_plan", args),
                    )

                batch_check = prepare
            return preflight(code, tools, invoke, verify, batch_check)
        finally:
            proc.terminate()


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check").add_argument(
        "code", choices=["alpha", "beta", "wf3b", "scac", "180"]
    )
    verify = sub.add_parser("verify")
    verify.add_argument("code", choices=["alpha", "beta", "wf3b", "scac", "180"])
    verify.add_argument("--plan-id", required=True)
    verify.add_argument("--tag", required=True)
    verify.add_argument("--digest", default="")
    args = parser.parse_args()
    try:
        if args.action == "check":
            out = operator(args.code)
        elif args.action == "verify":
            out = operator(args.code, args)
            if not out["verified"]:
                print(json.dumps(out, ensure_ascii=False))
                raise SystemExit(2)
        print(json.dumps(out, ensure_ascii=False))
    except Exception as error:
        raise SystemExit(
            f"{args.action} stopped ({type(error).__name__}). Verify access and target."
        ) from None


if __name__ == "__main__":
    main()
