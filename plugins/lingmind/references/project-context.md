# Project context

Verify the environment first. Project selection narrows a request; the backend remains responsible for record
ownership and the logged-in user's access permissions.

## Selection

1. **Target data ID supplied:** address the record directly. Omit optional project filters when the user has not
   scoped the request. When the schema requires a project, reuse the verified owner, explicit project, or authenticated
   default as permitted by the tool. If the user names a project, apply the tool's selector or verify returned
   ownership when the tool has no selector. A relation ID used to create a new record gives no scope for that creation.
2. **Explicit project without a target data ID:** resolve the exact project ID, code, or name against the verified
   owner-published project read for this account, and pass the selector accepted by the capability.
3. **Explicit all-project read:** use the complete accessible project set for bounded aggregation. Do not use this
   mode for writes, physical actions, or destructive actions.
4. **No project specified:** use the current user's default project. When the authenticated context exposes the
   default, validate it against accessible projects and use it. When the backend resolves the default from the
   authenticated user on an omitted selector, omit the selector. Do not substitute the first project, a remembered
   project, or an arbitrary project, and do not ask solely because multiple projects are accessible.

## Contract and authorization

- Follow the exact runtime input schema. Resolve an unknown required project once from the available owner or profile
  result. Ask the user if the schema requires a project and the owner, explicit project, and default remain unresolved.
- Project resolution is stateless; there is no separate `projects_list` or `project_context_set` facade tool.
- Use project identities and defaults only within the same verified environment and authenticated user.
- Preserve returned record ownership for related operations that genuinely require project context.
- ID addressing changes request filtering, not authorization or mutation consent. Keep the existing action lifecycle,
  version checks and confirmation requirements.
- On project or permission errors, report the server result; do not retry under another project, enumerate projects
  to evade denial, or switch credentials, connections, shell, CLI, or direct APIs.
