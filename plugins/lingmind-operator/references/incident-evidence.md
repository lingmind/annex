# Incident evidence model

Read [Operator Agent binding](./agent-binding.md) before collecting target evidence.

Build an incident conclusion from current, bounded evidence returned by Operator tools.

## Evidence order

1. Environment and its freshly resolved Agent binding and availability.
2. Operator capability availability for the selected environment.
3. Verified runtime identity: configuration service, namespace, Deployment, and container.
4. Named-service status and bounded service diagnostics returned through the target Agent.
5. Current service CPU and memory usage, requests, limits, sample coverage, and timestamp when resource pressure is part
   of the symptom.
6. Workload readiness, images, replicas, restarts, and rollout state.
7. Pod conditions, recent namespace events, and safe resource inspection.
8. Narrow bounded container logs.

Correlate all evidence by environment, namespace, service, request ID, workload identity, and time window. Separate:

- observed symptoms;
- supported root cause;
- remaining uncertainty;
- proposed next action;
- verification that would prove recovery.

When a call returns a generic request failure, first prove the namespace and workload identity independently. A
healthy Agent plus successful calls for a verified target rules out general Agent unavailability; a failure for an
assumed namespace or Deployment does not. Report unresolved target identity separately from connectivity, capability,
authorization, and workload failures.

`target_not_found` means the selected Agent could not find the named Kubernetes target. Recheck the namespace and
Deployment or Pod name using owner-published metadata and a namespace-scoped workload or pod listing. Do not describe
this result as an Agent connection failure.

For log incidents, use RFC3339 `sinceTime`/`untilTime` around the reported time (include timezone),
then `traceId` or `requestId` for exact top-level JSON field matching. `contains` is a literal filter on redacted
text, useful for device SN or a stage name. Filtering happens before the matched tail is selected, so successful
traffic after the incident cannot push the incident out of a Kubernetes tail. `sinceSeconds` and `sinceTime` are
mutually exclusive; `untilTime` requires a positive window of at most 24 hours. Without a start, lookback is one hour.
Use `previous=true` only for the last terminated instance of the verified container.

Read `firstScannedTime`/`lastScannedTime`, `firstReturnedTime`/`lastReturnedTime`, and the line counts.
`scanTruncated` means the 16 MiB scan budget was reached: an empty match does not prove absence, and the reported
window is incomplete. Narrow the time window, starting near the failure. `resultTruncated` means more matches were
found than the requested tail or the 4 MiB output budget can return; increase `tailLines` (1–10000) or narrow the
filters/window. Limits are validated explicitly, never silently reset to 500. Queries only access Kubernetes-retained
logs; they cannot recover rotated logs or previous Pod instances. There is no archive or pagination cursor.

Ask for a narrower time range or target when a result is truncated. Do not claim recovery from an aggregate status
alone when concrete workload, pod, event, log, diagnostic, resource-usage, or rollout evidence is available. A current
resource-usage snapshot is not a historical time series and does not expose CPU throttling; report that gap rather than
inventing evidence. Arbitrary endpoint probes and unbounded historical logs are not part of the current Operator catalog.

An aggregate Prometheus status is monitoring context. If it disagrees with the selected Environment's Agent-backed
named-service evidence, report the Prometheus binding or label mismatch and use the Agent result for service truth.

## Node diagnostics

After resolving the active environment and verifying `k8s.events.list`, call `k8s_events_list` with only
`environmentId` and `namespace="default"`. This namespace holds node events. A supporting Agent includes
`nodeDiagnostics` on the first page without a label selector or continuation token. No extra tool is needed.
Follow event pagination separately. If the field is absent, retain the events and report unavailable node
evidence. Older Agents and namespace-restricted policies may omit it.

Check `nodeDiagnostics.status` and `nodeDiagnostics.truncated` independently of event coverage. The Agent checks
up to four nodes within a shared four-second budget. Match each entry in `nodes` to the affected workload's
node before attributing a restart. If placement is unknown, report that uncertainty.

- Read `conditions` for readiness, network availability, and memory, disk and PID pressure. A condition's
  `changedAt` records a transition. Use `snapshot.startedAt` for the node start time. Distinguish it from
  kubelet startup and container restart times. Align all evidence in the same timezone.
- For a successful `snapshot`, report current CPU (`UsageNanoCores` divided by 1e9 gives cores), memory and
  filesystem samples with their own timestamps and units. Missing values are unknown. Current readings cannot
  rule out earlier resource exhaustion.
- Check `currentBoot` and `previousBoot` separately. Each samples up to 300 lines and 256 KiB across kubelet,
  containerd and systemd-logind. When status is `sampled`, report `lines`, `signalCounts` and `lastMatchUTC`.
  Short timestamps omit the year. Counts represent keyword matches and may repeat a single event.
- `html_instead_of_journal` means the endpoint returned a web page. `empty`, `journal_not_found`,
  `boot_not_found` and `no_parseable_records` provide no usable records. Report `denied`, `not_found`,
  `size_limit` and `unavailable` as coverage gaps for the affected source. Do not retry through other access paths.

Distinguish a confirmed reboot from its trigger. A missing shutdown signal, exit code 255, or a new start time
alone cannot identify power loss, a kernel crash, or a manual reset. This summary excludes complete kernel
logs, power-controller records, and historical resource curves. Keep diagnosis read-only.
