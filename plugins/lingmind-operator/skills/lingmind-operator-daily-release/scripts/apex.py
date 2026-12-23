"""Matrix gateway session for the local weekday Vertex release only."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import urllib.request as http

import business
import daily

ORIGIN = "https://apex.lingmind.cn"
LOGIN = "https://phoenix.lingmind.cn"


def matrix_client():
    spec = importlib.util.spec_from_file_location("lm_devops", daily.CLI)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_change(current, target):
    import yaml

    original, desired = yaml.safe_load(current), yaml.safe_load(target)
    keys = ["gateway", "media", "mqttOperator"]
    if "tag" in original["components"].get("mqttClient", {}).get("image", {}):
        keys.append("mqttClient")
    if any(key not in desired["components"] for key in keys):
        raise ValueError("missing component")
    tag = desired["components"]["gateway"]["image"]["tag"]
    if not re.fullmatch(r"2\.2-b[0-9]+", tag):
        raise ValueError("unexpected tag")
    if original == desired:
        raise ValueError("already current")
    for key in keys:
        original["components"][key]["image"]["tag"] = tag
    if original != desired:
        raise ValueError("only coordinated Vertex tag changes are allowed")


def run(code, env_id, action, path=None):
    if not re.fullmatch("[a-f0-9]{24}", env_id):
        raise ValueError("invalid environment")
    client = http.build_opener(http.ProxyHandler({}), daily.NoRedirect())
    token = business.login_session(client, LOGIN)["access_token"]
    if not token or not isinstance(token, str):
        raise ValueError("no platform session")
    matrix = matrix_client()
    base = matrix.apex_gateway_base(ORIGIN)

    def request(method, route, data=None):
        status, _, _, body = matrix.http_json(
            method,
            base + route,
            headers={"Authorization": "Bearer " + token},
            payload=data,
            opener=client,
            timeout_sec=120 if method == "POST" else 25,
        )
        if status // 100 != 2:
            raise SystemExit(f"Apex {method} HTTP {status}. No retry.")
        return body

    env = request("GET", "/environments/" + env_id)
    if env["id"] != env_id or env["isActive"] is not True:
        raise ValueError("environment mismatch")
    result = dict(code=code, environmentId=env_id, authenticated=True)
    if action == "apex-env-get":
        return result
    config = "/services/vertex/configs/" + env_id
    service = "/environments/" + env_id + "/services/vertex"
    if action in ("check", "apex-service-status"):
        status = request("GET", service + "/status")
        if status["serviceName"] != "vertex" or status["namespace"] != "vertex":
            raise ValueError("unexpected workload")
        result.update(status=status["status"], version=status.get("version"))
        fields = (
            "name",
            "version",
            "desiredReplicas",
            "readyReplicas",
            "updatedReplicas",
            "availableReplicas",
        )
        result["components"] = [
            {k: row.get(k) for k in fields}
            for row in status.get("resources", {}).get("components", [])
        ]
    if action in ("check", "apex-service-config-get", "apex-service-config-set"):
        data = request("GET", config)
        if (
            data["environmentId"] != env_id
            or data["serviceName"] != "vertex"
            or not data["configYaml"].strip()
        ):
            raise ValueError("configuration mismatch")
        result.update(configVersion=data["version"], configUpdatedAt=data["updatedAt"])
        if action == "apex-service-config-get" and path:
            if path.parent.stat().st_mode & 0o077:
                raise ValueError("private directory required")
            with path.open("x", encoding="utf-8") as out:
                out.write(data["configYaml"])
    if action == "apex-service-config-set":
        content = path.read_text()
        validate_change(data["configYaml"], content)
        request("PUT", config, {"configYaml": content})
        result["submitted"] = action
    if action == "apex-service-install":
        request("POST", service + "/install")
        result["submitted"] = action
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("code", choices=["alpha", "beta", "wf3b", "scac", "180"])
    parser.add_argument(
        "action",
        choices=[
            "check",
            "apex-env-get",
            "apex-service-status",
            "apex-service-config-get",
            "apex-service-config-set",
            "apex-service-install",
        ],
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument("--config-yaml-file", type=Path)
    args = parser.parse_args()
    if (args.out and args.action != "apex-service-config-get") or (
        bool(args.config_yaml_file) != (args.action == "apex-service-config-set")
    ):
        parser.error("file argument does not match action")

    def selected(env_id, invoke):
        if args.action in ("apex-service-config-set", "apex-service-install"):
            caps = invoke("operator_capabilities_list", dict(environmentId=env_id))
            if not any(
                c["name"] == "service.workload.upgrade" and c["available"] is True
                for c in caps
            ):
                raise PermissionError("deployment unavailable")
        return run(args.code, env_id, args.action, args.out or args.config_yaml_file)

    print(
        json.dumps(daily.operator(args.code, batch_check=selected), ensure_ascii=False)
    )


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except Exception as error:
        raise SystemExit(
            f"Vertex Apex stopped ({type(error).__name__}). Check login and original operation. No retry."
        ) from None
