# Discover business tasks

Verify the selected plugin connection and its environment. The registered Connect serves the release's task tools through MCP discovery. Read all returned pages needed for the request. The catalog describes what the release can do. The selected account and environment determine where the call runs, which tasks are available there and which records the owner authorizes.

Choose a tool by the outcome the user requested and inspect its input and output schemas. A task can return several related facts together, such as a record's identity and its current state. Use those facts before issuing another read. Use a write tool for an explicitly requested change, then verify the owner's persisted result with a read. Respect the declared scope, pagination, concurrency and idempotency behavior.

Invoke the discovered name directly with the declared arguments. If the host lacks a task tool, record the missing capability and affected workflow. If a selected environment declines a published tool, retain that environment and report its response. A permission denial or an empty result is a separate outcome.
