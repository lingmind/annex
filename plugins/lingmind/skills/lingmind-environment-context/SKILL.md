---
name: lingmind-environment-context
description: Select or switch a LingMind connection when the request names an environment, account, or connection.
---

# Select a LingMind connection

<!-- LINGMIND_CONFIGURED_ENVIRONMENTS -->

Reuse the verified environment and account throughout the current workflow. Verify again after a switch, reauthorization, or conflicting identity evidence.

Match an explicit environment against the current user's connected accounts. With no selector, use the sole connection. Ask for the exact choice only when it remains ambiguous. For Connect, use the connection profile to verify the environment. Read the authenticated identity only when the username matters. For direct Phoenix, verify the authenticated resource binding.

For ambiguous connections, missing credentials, or identity mismatches, follow the [selection rules](../../references/environment-context.md). Use `lingmind-setup` to connect an account. Never substitute another account after an access denial.
