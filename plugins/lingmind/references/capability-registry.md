# Discover business operations

Verify the environment with the selected plugin account. Use the host's discovery for that connection (MCP `tools/list`). Follow `nextCursor` until the required operation is found or the catalog ends. Invoke the discovered tool directly (`tools/call`). Each published business tool identifies an owner and an operation on its user-facing API. Use the exact returned tool name and schema. The owner verifies project, object and operation permissions for every call.

Choose the operation by its description. Supply only its declared path parameters, query parameters, headers and body. The connection owns the destination and authentication. Respect pagination, concurrency and any declared idempotency behavior. If discovery is incomplete, report the missing operation and affected workflow.
