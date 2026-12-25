---
name: lingmind-operator-service-maintenance
description: Prepare, confirm, cancel, execute, reconcile, and prove authorized LingMind restart, scaling or historical Failed Pod cleanup (清理历史失败 Pod) through persisted Apex plans.
---

# LingMind Operator service maintenance

Use only maintenance plan/execute tools published for the exact authorized environment and target.
Read [Operator Agent binding](../../references/agent-binding.md) and
[the plan protocol](../../references/plan-protocol.md) before creating a modifying plan.

## Workflow

1. Re-read the Environment, let Apex resolve its current `agentConfig.endpoint`, and read the current target state and
   evidence required by the selected tool.
2. Create the matching maintenance plan with the explicit environment identifier and target.
3. Present impact, risk, preconditions, expiry, and expected availability from the persisted plan without exposing
   confirmation material.
4. Cancel the plan when the user declines or target state drifts; otherwise execute once only after confirmation.
5. Query the persisted operation. Treat reconciled outcome-unknown state as unresolved and do not dispatch a new plan.
6. Verify the owner-declared postconditions through Agent-backed tools.

Stop on drift, expiry, revoked authorization, unavailable target Agent, or missing proof. Never substitute a different
target or infer server retention behavior.


## Historical Failed Pods

1. Check the selected environment's live capability `k8s.pods.cleanup_failed` and the two maintenance tools below.
   On older Agents report the missing capability. Never use restart, scaling or a direct cluster command as a substitute.
2. List workloads and Pods in the requested namespaces, following pagination. Select only the requested Failed Pods
   under a healthy Deployment. Use a separate plan per environment, namespace and Deployment. Never infer ownership
   from a Pod name alone. Apex checks the Pod, ReplicaSet and Deployment controller UIDs during preview.
3. Call `k8s_failed_pods_cleanup_plan` with `environmentId`, `namespace`, `deployment` and 1–20 unique explicit
   `podNames`. A new batch requires its own preview. If none qualify, report zero and stop. Preserve relevant
   failure reasons before deletion. Show the exact targets, healthy replica count, loss of diagnostic history,
   risk and expiry. Do not expose the token.
4. After explicit confirmation of the plan, call `k8s_failed_pods_cleanup_execute` once with the returned
   `planId`, `planHash` and `confirmationToken`. Follow `operator_operation_get` and report deleted, skipped
   and unverified names separately. On partial or uncertain results stop and re-read the targets. Never replay a
   batch or include newly failed Pods without a fresh plan and confirmation.
5. Recheck the Deployment and Pod list. Report remaining failed Pods and ready replicas. Cleanup does not repair
   the original fault.
