# Business action safety

Require a user-requested action and a verified environment, project and target. Read current state when the owner needs a revision or when business safety depends on it. Supply only fields accepted by the runtime schema. Use a stable idempotency key for the same logical request when the tool declares one.

When confirmation is required, present the actual environment, objects, current state, proposed change and impact. Use a host approval that shows and records that exact action, otherwise obtain the needed confirmation in chat. Generic host access is insufficient. Recheck mutable preconditions. A material change to the target, revision or effect needs renewed confirmation.

For console-confirmed physical actions, the operator acts in the console. Inspect the ordinary operation log and device state and report protocol acknowledgement separately from the observed outcome. For an interrupted action or stale revision, reconcile existing state before retrying. Return the actual business outcome for each target.
