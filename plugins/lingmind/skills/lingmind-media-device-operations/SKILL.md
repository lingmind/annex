---
name: lingmind-media-device-operations
description: Inspect stream and robot status, find recorded footage and manage authorized media playback using the selected project and device.
---

# LingMind media and device operations

Verify the environment with `lingmind-environment-context`, then apply `lingmind-project-context` and read the concrete device,
stream, capability, runtime state, and current version on that same connection before an operation. Use
[business action safety](../../references/safe-actions.md) for direct writes and chat-confirmed operations.

## Workflow

1. Identify the device and stream using project records. For a live question, read stream runtime status or the robot cockpit snapshot according to the user’s request.
2. For recorded footage, query the stream and time interval. Open a playback session only for the selected recording. Keep its identifier so the caller can close the session.
3. For a requested device command, first check whether the release publishes that task and whether the component allows it on this object. Report unavailable tasks explicitly. For an authorized operation, distinguish command acceptance, device acknowledgement and physical observation. Read back the resulting state before retrying an uncertain delivery.

Never submit a token, credential, connection URL, local or remote path, manifest, environment variable, shell command,
or arbitrary transport payload. The server resolves routing and managed credentials. Treat returned locations
according to their owner-declared lifetime and result semantics.
