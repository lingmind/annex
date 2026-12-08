---
name: lingmind-business-query
description: Query LingMind business records, details, counts, statistics, and safe runtime summaries by target ID, in the user default or explicit project, or across explicitly requested accessible projects.
---

# LingMind business query

Read [CapabilityRegistry usage](../../references/capability-registry.md) and
[business-domain routing](../../references/business-domains.md). Select tools from runtime discovery rather than
memorizing a complete tool list.

When an ordinary request exposes a discovery or contract gap, use
[capability feedback](../../references/capability-feedback.md) to preserve a reproducible case and verify recovery.

## Workflow

1. Verify the authenticated connection through `lingmind-environment-context`, then apply `lingmind-project-context`: query a supplied
   target data ID without project filtering; otherwise use the explicit project, the user default, or an explicitly
   requested all-project read set. Do not ask for a project merely because several are accessible.
2. Discover the owner's query tool on the selected connection and read its input schema.
3. Call the returned tool with the declared filters, pagination and time range.
4. For a collection count, request the smallest allowed page (normally `page=1`, `pageSize=1`) and use the returned
   `pagination.total`; never fetch or paginate every record merely to count it. For an all-project read, invoke the
   same capability independently for every project, in parallel when the Host supports it, then sum only verified
   per-project totals and report any project that failed.
5. Distinguish persisted records, live status and historical evidence using the runtime tool descriptions; do not
   infer one kind of state from another.
6. Preserve returned document IDs, timestamps, project identity, and pagination metadata for follow-up calls.
7. Separate returned facts from interpretation and state when a bounded result was truncated or incomplete.

## Users, projects, roles, and permissions

- Discover the owner's project read when project resolution is required. Follow its declared pagination and retain the current account and environment.
- Use the owner's published user, role or permission query. Apply the selected project and report the account's actual scope.
- Report an empty page, a missing tool and an explicit permission denial separately. Never
  bypass it with a service credential, direct API, shell, or a different environment connection.

Every result inherits the logged-in user's token, accessible projects,
and current Access Policy; the plugin cannot expand that authority.

If environment verification, capability discovery, or a business tool omits data required by its declared output, stop with a concise
contract error. Do not inspect local memory, Skill directories, source repositories, kubeconfigs, shell, CLI, or direct
APIs to reconstruct MCP results, and do not retry the same failed discovery with guessed capability or project IDs.

This Skill is read-oriented. Route requested changes to `lingmind-business-write`, asynchronous work to
`lingmind-async-job`, and destructive or physical actions to `lingmind-business-confirmation`. Never turn a query
into a mutation without a separate explicit request. Never accept or synthesize a token, credential, URL, path, or
generic downstream request.

Read each tool's outputSchema before interpreting structuredContent. For an object response, use the native fields directly. When the schema declares the value envelope, use structuredContent.value, preserving arrays, scalars and null. For images and downloads, use the MCP content and its media type. On a tool error, record details.httpStatus and details.ownerCode when supplied. A business denial applies to this account and resource. Do not treat it as a request to log in again.
