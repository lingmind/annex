---
name: lingmind-operator-incident-analysis
description: Diagnose a LingMind environment incident, including suspected node reboots, resource pressure, or simultaneous telemetry gaps, using the current Operator catalog for environment, capability, workload, pod, event, bounded-log, and rollout evidence.
---

# LingMind Operator incident analysis

Resolve the environment first and read [Operator Agent binding](../../references/agent-binding.md) plus
[incident evidence](../../references/incident-evidence.md) before drawing a root-cause conclusion.

When diagnosis exposes a capability gap, follow [capability feedback](../../references/capability-feedback.md) to retain
the minimal failure, route an authorized repair to its owner and verify the original operational request after release.

## Workflow

1. Define the affected service, symptom, time window, and expected behavior.
2. Verify the runtime target identity before interpreting a failed service call: configuration service, namespace,
   Deployment, and container may have different names. Do not classify `request_failed` as Agent unavailability until
   the namespace and workload are independently verified.
3. Collect environment, Agent capability, service status/diagnostics, workload, safe resource, pod, event,
   bounded-log, and rollout evidence in order.
   For simultaneous telemetry gaps, cross-service restarts, or suspected node failure, check
   [node diagnostics](../../references/incident-evidence.md#node-diagnostics) via the first unfiltered
   `k8s_events_list` page in `default`. Compare `snapshot.startedAt` with the last successful reports, container
   terminations, kubelet events, and first successful reports after recovery. Separate failures that predate the
   reboot from the recovery interval. Verify resumed data delivery independently of Pod readiness.
4. Correlate evidence by workload identity, request ID, and timestamp. For a supplied failure time or trace, query
   logs with a narrow timezone-qualified `sinceTime`/`untilTime` and `traceId`/`requestId` before asking for more
   identifiers. Search the verified gateway and MQTT client separately. Distinguish `scanTruncated` from
   `resultTruncated`; report scanned coverage even when there are no matching lines.
5. State the supported cause, alternatives ruled out, uncertainty, and smallest useful next action.
6. Route an explicitly requested repair to the matching maintenance, service-deploy, or backup/restore Skill; do not
   invent a mutation from diagnosis.
7. After a change, repeat the concrete checks that originally proved the incident.

Do not mutate a target merely because diagnosis found a likely repair.
