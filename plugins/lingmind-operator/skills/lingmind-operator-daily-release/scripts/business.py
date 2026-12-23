"""Authenticated read-only smoke checks. Only return counts and response shape."""

import concurrent.futures
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from daily import NoRedirect

HOSTS = {
    "alpha": "phoenix.alpha.lingmind.cn",
    "beta": "phoenix.beta.lingmind.cn",
    "wf3b": "phoenix.ztejwf3b.lingmind.cn:8443",
    "scac": "phoenix.scac.lingmind.cn",
    "180": "phoenix.lingmind.cn",
}


def login_session(client, origin):
    login = urllib.request.Request(
        origin + "/api/auth/login",
        data=json.dumps(
            {
                "username": os.environ["LM_USERNAME"],
                "password": os.environ["LM_PASSWORD"],
            }
        ).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with client.open(login, timeout=18) as resp:
        return json.load(resp)


def test(code):
    origin = "https://" + HOSTS[code]
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    body = login_session(client, origin)
    project = body["user"]["project"]["documentId"]
    if not project or not body.get("access_token"):
        raise ValueError("missing session")
    headers = {
        "Authorization": "Bearer " + body["access_token"],
        "X-Requested-Project": project,
        "Accept": "application/json",
    }

    def fetch(service, path, params=None):
        url = origin + "/proxy/" + service + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=headers)
        try:
            with client.open(req, timeout=15) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            return exc.code, None
        except (urllib.error.URLError, TimeoutError, ValueError):
            return 0, None

    def data_list(data):
        return data.get("data") if isinstance(data, dict) else data

    def proof(name, service, path, params, kind="list"):
        status, data = fetch(service, path, params)
        value = data_list(data)
        ok = isinstance(value, list)
        if kind == "stats":
            ok = (
                isinstance(data, dict)
                and isinstance(data.get("totals", {}).get("missions"), int)
                and isinstance(data.get("range"), dict)
            )
        return {
            "name": name,
            "http": status,
            "shapePassed": ok,
            "sampleCount": len(value) if isinstance(value, list) else None,
        }

    one = {"pagination[pageSize]": 1}
    history = {
        **one,
        "filters[$or][0][airborneExecutions][documentId][$null]": "true",
        "filters[$or][1][flightId][$contains]": "-WL-",
        "fields[0]": "documentId",
        "sort[0]": "documentId:asc",
    }
    checks = [
        ("projects", "radix", "/api/projects", one),
        ("permissions", "radix", "/api/permissions", one),
        ("devices", "radix", "/api/devices", one),
        ("missions", "radix", "/api/missions", one),
        ("waylines", "radix", "/api/waylines", one),
        ("streams", "radix", "/api/streams", one),
        ("report-types", "crux", "/api/reports/types", None),
        ("reports", "crux", "/api/reports", {"projectId": project, "pageSize": 1}),
        ("airborne-execution-history", "radix", "/api/missions", history),
        (
            "mission-statistics",
            "radix",
            "/api/missions/stats",
            {"range": "week", "projectIds": project, "tzOffsetMinutes": 480},
            "stats",
        ),
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        result = list(pool.map(lambda args: proof(*args), checks))
    status, data = fetch("radix", "/api/streams", one)
    rows = data_list(data)
    if status == 200 and rows and isinstance(rows, list) and rows[0].get("documentId"):
        stream = urllib.parse.quote(rows[0]["documentId"], safe="")
        status, data = fetch("vertex", f"/api/v1/streams/{stream}/status")
        result.append(
            {
                "name": "vertex-stream-state",
                "http": status,
                "shapePassed": isinstance(data, dict),
            }
        )
    else:
        result.append(
            dict(
                name="vertex-stream-state",
                http=status,
                shapePassed=False,
                skipped="no stream sample",
            )
        )
    return result


def passed(checks):
    return len(checks) == 11 and all(
        c["http"] == 200 and c["shapePassed"] for c in checks
    )


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in HOSTS:
        raise SystemExit("Select one supported environment")
    try:
        checks = test(sys.argv[1])
    except Exception as e:
        raise SystemExit("Login or read blocked: " + type(e).__name__) from None
    print(
        json.dumps(dict(environment=sys.argv[1], passed=passed(checks), checks=checks))
    )
    if not passed(checks):
        raise SystemExit(2)
