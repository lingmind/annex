# Environment context

One LingMind business plugin supports each authenticated user's own set of environment connections. A connection has
a stable environment code, a verified environment name, and an independent Keycloak issuer, OAuth audience and token
set. Host namespaces may use `lingmind-<environment-code>`; a namespace is not proof of identity or authorization.

`configured-environments.json` describes build-time connection slots. It is not the user's connected-environment list,
and `defaultEnvironmentCode` is not a global runtime default. Beta and sandbox are examples, not a fixed global tenant
catalog. Different users may connect completely different environments. Discovery and selection must use an authoritative
inventory scoped to the current authenticated principal; inventory and credentials must never be shared by username,
email, browser profile, plugin package, or another user's earlier session.

## Selection

1. Reuse the verified connection while environment and account are unchanged. When selecting or switching, use the current user's authenticated connection inventory. If unavailable, return `environment_connections_unavailable`.
2. Resolve an explicit code exactly within that inventory. Resolve a name to a code only for one unique match;
   ambiguous names require the user to give a code. A missing or unauthorized code returns `environment_not_connected`.
3. With no selector, use the sole connected environment automatically. With multiple connections, ask for a code;
   with none, report that an environment must be connected. Never use a build profile to choose among users' environments.
4. For Connect, read the authenticated connection profile and match the exact environment code to the requested account. For direct Phoenix, verify the host's authenticated MCP resource binding to the selected environment. If that binding cannot be verified, report the missing evidence.
5. Use the task tools already surfaced for this connection. Discover more when the required tool is missing. Send the selected environment code when the schema declares it. Recheck identity and project scope when switching accounts or environments. A listed task may be unavailable in an environment running a different release.
6. If the connection reports an environment identity mismatch or cannot validate its upstream environment, stop and report the connection error. Never substitute an account with the same display name, a local credential or a direct API.
