---
name: lingmind-mission-wayline-operations
description: Find flight missions, read recorded evidence, and generate, edit, or simulate a LingMind wayline.
---

# Work with missions and waylines

- Past flight: use its mission ID, or search by the requested device, project, and time window. Read replay only for evidence the record does not provide.
- Route planning: use the published preview, generate, edit, or simulation tool matching the task. Use a saved wayline ID for readback. Keep takeoff safety height, return-to-home height, and waypoint altitude distinct. Follow the tool's units and altitude reference.
- Field execution: check whether the active release publishes the exact action. Verify the target, state, and [prerequisites](../../references/safe-actions.md), then obtain the host's confirmation. Read the actual receipt and persisted state before any retry.

Reuse the verified environment and project. If the selected release lacks a needed operation, report that operation. See [sensitive input handling](../../references/sensitive-input-boundary.md) for device or media inputs.
