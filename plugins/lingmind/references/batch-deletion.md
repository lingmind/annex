# Delete a selected collection

Use the verified environment's current capability search and contract. This workflow applies when the owner publishes
batch deletion; its runtime schema, permissions and lifecycle remain authoritative.

1. Establish the project scope. For an explicit environment-wide request, enumerate the accessible projects from
   the owner’s project read on this connection and report any scope you cannot inspect. A project default never means the entire environment.
2. Select the requested incident `type` from the current schema. Category is a business argument, not a fixed
   `ai_incident` assumption. If the user explicitly requests every category, inventory each declared type separately.
   Preserve each record's category and `updatedAt` alongside `documentId`.
3. Read every page before mutating that collection. Deleting while advancing page offsets can skip records. Do not
   interpret a contract error or an incomplete page as an empty collection.
4. Group explicit IDs and current revisions by project and category. Present the exact target set and impact in chat. Obtain confirmation and recheck the selected revisions.
5. Use the owner's published deletion tool within its batch limit. Record each outcome. Inspect remaining object state before retrying an interrupted call.
6. When deleting incidents and rule hits together, delete the selected incidents first. Batch deletion retains
   observations and raw media. Respect owner lifecycle protections for monitoring and disposition history; a protected
   record is a concrete blocker, not permission to use a database or Operator workaround.
7. Requery every selected project/category and rule-hit collection. Compare confirmed IDs with deletion results and
   report remaining records or newly arrived records separately. Concurrent producers can prevent a collection from
   staying empty; stopping a producer requires its own authorized action.

If the required owner capability is missing, retain the original business outcome and follow
[capability feedback](capability-feedback.md). Operator diagnoses or deploys an authorized owner repair; it does not
perform business deletions through arbitrary commands, SQL or a new credential.
