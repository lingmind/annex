---
name: lingmind-project-context
description: Resolve project scope for LingMind reads and writes, including ID lookups, the user default, and explicit cross-project queries.
---

# Select project scope

- Use the exact project already named and verified in this workflow. If a tool requires its document ID, reuse the earlier result or resolve the project once.
- With a record ID, use the detail tool directly. Omit optional project parameters unless the user explicitly scoped the request. If a project parameter is required, use the known owner, explicit project, or authenticated default as allowed by the tool. Ask only if the required project is unresolved.
- With neither a project nor a record ID, use the user's default. Let the server resolve it when the selector is optional.
- For an explicit all-project read, enumerate accessible projects once, follow the cursors, and query only that set. Preserve each project's outcome.

Keep the same verified connection. Treat permission denial as final for that request scope. See [project context](../../references/project-context.md) for ambiguous names, related IDs, and default-project errors.
