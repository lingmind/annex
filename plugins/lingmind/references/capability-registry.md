# Discover business tasks

Reuse the verified connection. Start with the tools already exposed to the current task by the host. If the needed tool is absent and the host exposes discovery, search by the business outcome and follow cursors only until the task is found or discovery is exhausted.

Use the selected tool's input and output schemas. Reuse facts returned together, such as a record identity and current state. After a write, read back only when the response is a receipt, does not establish the final state, or the workflow calls for a separate verification. Respect the declared scope, pagination, concurrency, and idempotency behavior.

Invoke the discovered name directly with the declared arguments. If the host lacks a task tool, record the missing capability and affected workflow. If a selected environment declines a published tool, retain that environment and report its response. A permission denial or an empty result is a separate outcome.

| Request | Use the published operations in this order when available |
| --- | --- |
| Find and inspect an event | `events_search`, then `events_get` if the search result lacks requested evidence. With an ID, start at detail. |
| Read the AI review queue | `rule_hits_list_review_queue` with a bounded page. Claim only if requested. Read the selected hit before submitting a verdict. |
| Generate a report or export | Submit, retain the business ID, check its status, and download after success. An existing ID skips submission. |
| Seal a dataset version | Read its current state and revision, confirm the exact version, and call its seal operation with the declared ETag. Retain the resulting version for training. |
| Calculate and publish displacement | Read measurement readiness, start the run once, then read its result. Publish only the reviewed result with the required identifiers and confirmation. |
