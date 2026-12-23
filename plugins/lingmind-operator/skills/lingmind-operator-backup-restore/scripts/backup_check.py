"""Check backup prerequisites through the local Codex Operator connection without creating a plan."""
import argparse
import json
import subprocess

SERVER = "lingmind-operator"


def backup_check(environment_id, service, tools, invoke):
    target = {"environmentId": environment_id}
    env = invoke("environment_get", target)
    if env.get("id") != environment_id or env.get("isActive") is not True:
        raise RuntimeError("Target environment unavailable")
    props = tools["operator_capabilities_list"]["inputSchema"]["properties"]
    live = "environmentId" in props
    caps = invoke("operator_capabilities_list", target if live else {})
    report = {"liveCatalog": live, "planTool": "backup_run_plan" in tools,
              "backupAvailable": None, "runnerReady": None, "runnerConfig": None,
              "targetCount": None}
    if live:
        report["backupAvailable"] = any(c["name"] == "backup.run" and c["available"] is True for c in caps)
        if not report["backupAvailable"]:
            return report
    if "backup_targets_list" in tools:
        targets = invoke("backup_targets_list", target)
        report["targetCount"] = sum(t["service"] == service for t in targets)
    runner = "matrix-backup-runner"
    if "service_deploy_configs_list" in tools:
        configs = invoke("service_deploy_configs_list", dict(target, service=runner))
        report["runnerConfig"] = any(c["service"] == runner and bool(c.get("revision")) for c in configs)

    def pages(tool, **kwargs):
        seen = set()
        while True:
            page = invoke(tool, dict(target, **kwargs))
            yield page
            cursor = page.get("continue")
            if not cursor:
                if page.get("truncated"):
                    raise RuntimeError("Incomplete inventory")
                break
            if cursor in seen:
                raise RuntimeError("Repeated inventory cursor")
            seen.add(cursor)
            kwargs["continue"] = cursor

    if "k8s_namespaces_list" in tools:
        inventory = list(pages("k8s_namespaces_list"))
        if any(n["name"] == "matrix" for page in inventory for n in page["items"]):
            if "k8s_workloads_list" in tools:
                workloads = list(pages("k8s_workloads_list", namespace="matrix"))
                report["runnerReady"] = any(
                    w["kind"] == "Deployment" and w["name"] == runner and w.get("availableReplicas", 0) > 0
                    for page in workloads for w in page["items"])
        elif all(page.get("coverage") == "cluster_namespaces" for page in inventory):
            report["runnerReady"] = False
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environmentId", required=True)
    parser.add_argument("--service", required=True)
    args = parser.parse_args()
    with subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True) as proc:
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
                    raise RuntimeError(f"{method} failed. Check the Operator connection and authorization.")
                return response["result"]
            raise RuntimeError("Codex host disconnected")

        try:
            rpc("initialize", dict(clientInfo=dict(name="operator_backup_check", version="1.0.0"),
                                   capabilities=dict(experimentalApi=True)))
            rpc("initialized", {}, True)
            thread = rpc("thread/start", dict(ephemeral=True, sandbox="read-only"))["thread"]["id"]
            inventory = rpc("mcpServerStatus/list", dict(threadId=thread, serverName=SERVER))
            tools = next((s["tools"] for s in inventory["data"] if s["name"] == SERVER), {})
            required = {"environment_get", "operator_capabilities_list"}
            if not required.issubset(tools):
                raise RuntimeError("Required Operator tools unavailable in this host")

            def invoke(tool, arguments):
                if tool not in tools or tool not in {"environment_get", "operator_capabilities_list",
                        "service_deploy_configs_list", "backup_targets_list", "k8s_namespaces_list",
                        "k8s_workloads_list"}:
                    raise RuntimeError("Required read-only tool unavailable")
                reply = rpc("mcpServer/tool/call", dict(threadId=thread, server=SERVER,
                                                       tool=tool, arguments=arguments))
                if reply.get("isError"):
                    raise RuntimeError(f"Operator rejected {tool}. Check authorization and target.")
                data = reply.get("structuredContent") or json.loads(reply["content"][0]["text"])
                return data["result"]

            result = backup_check(args.environmentId, args.service, tools, invoke)
            print(json.dumps(result, ensure_ascii=False))
        finally:
            proc.terminate()


if __name__ == "__main__":
    main()
