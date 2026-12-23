"""Check alpha named workloads without saving response bodies or inferring live images."""

import json

import batch
import daily


def baseline(env_id, invoke):
    result = {}
    for service, items in batch.ALPHA.items():
        namespace = "cortex-infer" if service == "cortex" else service
        for name, container, _ in items:
            diag = invoke(
                "service_diagnostics_get",
                {"environmentId": env_id, "namespace": namespace, "service": name},
            )
            status = diag["status"]
            work = status["workload"]
            pods = diag["pods"]
            if work["namespace"] != namespace or work["name"] != name:
                raise ValueError("Unexpected workload identity")
            result[name] = {
                "generation": work["generation"],
                "ready": work["readyReplicas"],
                "desired": work["replicas"],
                "healthy": bool(
                    status["ready"]
                    and not diag["podsTruncated"]
                    and work["generation"] == work["observedGeneration"]
                    and len(pods) == work["replicas"] == work["readyReplicas"] > 0
                    and all(
                        p["phase"] == "Running"
                        and any(c["name"] == container for c in p["containers"])
                        and all(c["ready"] for c in p["containers"])
                        for p in pods
                    )
                ),
                "restarts": {
                    p["name"]: sum(c["restartCount"] for c in p["containers"])
                    for p in pods
                },
                "warnings": sorted(
                    {e["reason"] for e in diag["events"] if e["type"] == "Warning"}
                ),
                "truncated": diag["eventsTruncated"] or diag["podsTruncated"],
            }
    return {"environmentId": env_id, "workloads": result}


if __name__ == "__main__":
    print(json.dumps(daily.operator("alpha", batch_check=baseline)))
