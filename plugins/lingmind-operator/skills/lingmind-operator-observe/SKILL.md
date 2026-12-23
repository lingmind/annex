---
name: lingmind-operator-observe
description: Inspect active LingMind environments, Agent capabilities, safe resources, service status, current resource usage, diagnostics, workloads, pods, events, node boot time, node pressure, bounded logs, and rollouts.
---

# LingMind Operator observe

Read [environment selection](../../references/environment-access.md) whenever the target environment is not already
identified by a stable ID, and always read [Operator Agent binding](../../references/agent-binding.md).

## Workflow

1. Use discovery tools as needed, then resolve one authorized `environmentId` and pass it to every target-specific call.
2. Read the Environment and let Apex resolve its current `agentConfig.endpoint`; then read Agent availability plus
   advertised Operator capabilities before workload details. Never reuse an Agent binding from another environment.
3. Resolve the exact runtime workload identity before a named-service call. A configuration service name is not
   necessarily its namespace, Deployment, or container name. Use owner-published runtime identity or verified safe
   workload evidence; never guess a generic namespace or reuse the logical service name as the Deployment name.
   If the user supplies only a logical service name, check its published service metadata for the namespace and
   Deployment manifest for the workload name before invoking a namespace-scoped Operator tool.
4. For that verified namespace and Deployment, prefer `service_status_get` and `service_diagnostics_get`; use
   `k8s_resource_inspect` for one safe Deployment or Pod when a narrower current snapshot is needed.
5. For CPU or memory symptoms, call `service_resource_usage_get` for the verified Deployment and report the current
   per-container usage, requests, limits, percentages, sample coverage, and timestamp. Do not turn one snapshot into a
   historical trend or a CPU-throttling conclusion.
   Distinguish a forbidden metrics read, an unavailable Metrics API, and an empty or partial sample. Missing usage is
   unknown, not zero; partial summary usage includes sampled containers only. This tool covers Deployment pods, not
   static pods, other workload kinds, or node metrics.
6. When namespace discovery is needed, use the runtime namespace-list capability for the selected environment.
   Report its policy/cluster coverage and follow continuation until complete. Namespace discovery does not prove
   permission to read pods in every namespace. If denied or unavailable, report that limit; do not infer a complete
   cluster inventory from guessed namespace names or retry through another access path.
   Narrow workload, pod, and event lists by namespace, follow continuation, and report any truncation and denied reads.
   Use container current state and last termination state (including init and ephemeral containers) as restart evidence.
   `restartCount` is cumulative; a previous termination finish and current running start are evidence timestamps,
   not a complete restart history. An unknown last termination state does not prove there were no restarts.
7. For node health, reboot checks, or simultaneous restarts across workloads, verify `k8s.events.list` and call
   `k8s_events_list` with the selected `environmentId` and `namespace="default"` on the first page. Omit
   `labelSelector` and `continue`. Read the optional `nodeDiagnostics` using the
   [node evidence guide](../../references/incident-evidence.md#node-diagnostics). Keep service events scoped to
   their verified namespaces. Report missing node evidence explicitly.
8. Use an explicit pod, optional container, bounded log size, and bounded time window for log requests. Prefer
   `sinceTime`/`untilTime` for historical incidents and `traceId`/`requestId` for correlation; use `previous` for
   the last terminated container. Report scanned and returned timestamps and both scan/result truncation flags.
9. Summarize observed state, anomalies, truncation, and request IDs without exposing sensitive values. When aggregate
   Prometheus state conflicts with a named-service Agent result, report the monitoring mismatch and use the Agent result
   as service truth.

This Skill is observational. Route root-cause work to `lingmind-operator-incident-analysis` and requested restart or
scale changes to `lingmind-operator-service-maintenance`, service deployment to `lingmind-operator-service-deploy`, and
backup/restore to `lingmind-operator-backup-restore`. Report historical metrics, CPU throttling, arbitrary endpoint
checks, and any action absent from the runtime catalog as unavailable.
