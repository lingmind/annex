---
name: lingmind-setup
description: Connect a LingMind business environment in the current Agent through its supported App or MCP OAuth setup. Never collect passwords or tokens in chat.
---

# Connect LingMind

Installation and environment authorization are separate. Ask for the exact environment code if missing;
never assume beta or sandbox. Use the installed host adapter's connection flow:

- Codex GitHub plugin (`lingmind@lingmind-annex`): use Codex's native OAuth login for the
  plugin server `lingmind` (`codex mcp login lingmind`). For an additional environment,
  first inspect configured names with `codex mcp list`. Have the user authorize a new, unused
  server with `codex mcp add lingmind-<code> --url https://connect.lingmind.cn/mcp`.
  Use only a simple alphanumeric or hyphenated alias. Never overwrite a name or reauthorize a
  different environment's connection. Enter the exact code in the browser and verify the returned
  profile before using that server. Never request callback URLs or credentials in chat.
- Codex / ChatGPT account App: use the existing LingMind App Connect/Add account interface. Enter the code at
  `https://connect.lingmind.cn`, then complete that environment's independent browser login and consent.
  Keep this account App separate from the GitHub installation.
- WorkBuddy: use the installed `lingmind-<code>` remote MCP connection and the host OAuth interface.
  A missing connection requires the documented Annex installation command with the code.
- Doubao: register the installer-provided HTTP connector fields through the supported custom-connector UI,
  leave custom headers empty, and complete host-managed OAuth. Local Skills do not publish a cloud partner.
- DSH: use the installed native **LingMind** component's `connections` setting. Retain existing accounts
  and add a distinct local account name for every independent environment grant. Enabling or reloading
  the component prepares its OAuth runtime and opens browser consent for accounts without a grant.
  Credentials stay in the OS keychain. The default account uses `lingmind`; named accounts use
  `lingmind-<account>` MCP namespaces. Verify each with its authenticated connection profile;
  an account label is not proof of its environment. To reauthorize or revoke one account, use the
  documented LingMind GitHub CLI with `--agent dsh --product lingmind --connection <account>` and
  `--login` or `--logout`, then reload the component. Never replace another account's grant.
- Other hosts: follow their installed Annex adapter's setup instructions. Do not infer an authentication
  mechanism from generic MCP support or invent a connection URL.

Inspect only the current user's host connections. Configured server names are candidates, not proof of access.
Apply the [environment selection rules](../../references/environment-context.md), then verify a read on that account.
Use the sole verified connection when no code was supplied; with multiple connections ask for the code.
Never infer permission from packaged examples, a prior chat, matching usernames or a different environment.

Each environment requires independent authorization. Let the user finish login in the browser; do not request
passwords, tokens or callback codes in chat. Reload or start a fresh chat as required by the host and verify a
real authorized request. If the connection is absent, expired or unavailable, stop and report the host setup
step. Do not perform business work through shell, REST, copied credentials or a different environment.

Switch by selecting and verifying the target connection, then discard prior project IDs and
idempotency keys. `envCode` checks the selected connection where its published schema provides the field;
it does not retarget credentials. Disconnect through the host's supported connection lifecycle.
