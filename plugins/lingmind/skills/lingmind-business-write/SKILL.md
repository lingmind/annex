---
name: lingmind-business-write
description: Create or update a LingMind business record with the published domain tool, including exact target, version, and idempotent retry.
---

# Change a LingMind record

Reuse the verified connection and [project scope](../../references/project-context.md). Use the tool whose documented change matches the user's request.

Read only unresolved references and required preconditions, such as an expected revision. Reuse a current result from this workflow. Send declared arguments only, and keep a declared idempotency key stable across an exact retry. Escalate changes that require confirmation to `lingmind-business-confirmation`.

If the response proves the persisted state, return its ID and state. Read the affected record when the response is a receipt, partial, or uncertain. On conflict, re-read before deciding whether the intended update still applies. On interrupted delivery, reconcile through the owner's status or idempotency mechanism before resubmitting. See [write safety](../../references/safe-actions.md) when the action has external effects.
