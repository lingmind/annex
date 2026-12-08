---
name: lingmind-mission-wayline-operations
description: Find inspection missions, inspect recorded flight replay, and generate or simulate project waylines through published LingMind tasks.
---

# LingMind mission and wayline operations

Verify the environment with `lingmind-environment-context` and apply `lingmind-project-context` on that same connection,
then select the exact mission, wayline, gateway, and device records with read tools. Read
[business action safety](../../references/safe-actions.md) and the
[sensitive input boundary](../../references/sensitive-input-boundary.md).

## Workflow

1. For a past flight, find the mission in the requested project and time range. Use its ID to retrieve the replay and report the recorded time span and available evidence.
2. For a planned flight, use the wayline generation task with the declared geometry and mission constraints. Preserve the returned wayline identity and any validation messages. For simulation, use the saved wayline and report the simulation result.
3. Check the discovered catalog before offering an edit or field action. If the action is absent, identify the missing task. For an available field action, follow the owner's prerequisites and the host's approval for the specific target, then read back the recorded state.

## Wayline flight-height semantics

“安全起飞高度”“返航高度/全局返航高度”和“航点执行高度”是不同业务概念。Use the owner-published tool
description, aliases and output schema to locate and explain them; never encode or guess their field paths, fallback
order or unit in this Skill. If the active capability does not expose the requested concept, report the contract gap
instead of inspecting unrelated fields.

Never submit a token, credential, URL, filesystem path, manifest, environment variable, or command.
