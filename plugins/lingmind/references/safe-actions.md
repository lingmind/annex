# Business action safety

## Direct writes

- Require an explicit user request and an unambiguous environment and target. Apply
  [project context](project-context.md) for target-ID addressing or explicit/default user project selection.
- Read current state first when the runtime schema or description requires a version value.
- Generate an idempotency key only when the input schema declares one. Reuse it solely for the same logical request.
- Send only fields accepted by the runtime schema; never add credentials, URLs, paths, manifests or commands.
- Let the owner interpret business fields, validate object ownership and determine success.

## Confirmed actions

Present the current objects, intended change and impact in chat. Obtain confirmation for that exact scope. Re-read mutable state and supply native revision checks where supported. Submit the owner's normal operation as the current user and verify the resulting business state. For interrupted delivery, read the target before retrying.
