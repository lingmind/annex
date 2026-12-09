---
name: lingmind-business-query
description: Find LingMind records, read details by ID, count matching records, or check live device and job state.
---

# Query LingMind

1. Reuse the verified connection and project. Apply [project scope](../../references/project-context.md) if the request changes scope or a required selector is missing.
2. Choose the published tool by intent. Use search to find an unknown ID, detail when the ID is known or when search omitted required fields, and a statistics or runtime tool when the question calls for that result. Start with the published schema already shown by the host.
3. Supply only needed filters, time bounds, and pagination. For a count, use statistics or the smallest page with a total. For all-project queries, run independent reads in parallel where supported and report partial totals as partial.
4. Reuse completed results and stable IDs. Read the declared shape from `structuredContent`, including `value` when the schema declares that envelope. Use MCP media content for images or files. Distinguish live state from stored records and report the covered period and any truncation.

Report empty results, access denials, and missing capabilities separately. Retain `details.httpStatus` and `details.ownerCode` when provided. For an absent tool or contract gap, use [discovery](../../references/capability-registry.md) and [capability feedback](../../references/capability-feedback.md). Stay on the selected connection and use published tools.
