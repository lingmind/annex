---
name: lingmind-async-job
description: Start, resume, or check LingMind reports, data exports, calculations, and processing runs, then retrieve their outputs.
---

# Track an asynchronous business job

For an existing job ID, start with its declared status tool. For a new job, resolve only required inputs, submit once with the declared request key when supported, and retain the returned business ID.

- Reports: generate once, check the report details and status by its ID, then request the file when generated.
- Raw data exports: retain the export job ID, check that job, then request its archive after success.
- Calculations, processing, and scheduled runs: use the returned run or record ID and the owner's status and result tools.

Reuse the same connection and scope. If the first response already proves success, retrieve the output directly. Otherwise follow server retry guidance, poll with bounded backoff, and stop on a terminal state or the requested deadline. If still running, return the ID and last verified state. After a timeout or unclear submission, recover by status or the same request key. Cancellation requires its own request. See [job rules](../../references/async-jobs.md) for recovery.
