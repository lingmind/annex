---
name: lingmind-environment-context
description: Select, verify, and switch the exact LingMind business environment when a request names an environment or multiple Phoenix MCP connections are available.
---

# LingMind environment context

<!-- LINGMIND_CONFIGURED_ENVIRONMENTS -->

Select the current user's authenticated connection for the requested environment using the [environment selection rules](../../references/environment-context.md). Keep the same host account for discovery, reads and writes. Two connections with the same display name can represent different users; retain the selected account ID through the workflow.

Discover the task tools published by the registered Connect. Use the connection profile to verify the environment and the owner's authenticated identity read when the username matters. A successful owner read verifies access to the returned object. For project selection use `lingmind-project-context`. For a new account use `lingmind-setup`.
