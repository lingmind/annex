---
name: lingmind-media-device-operations
description: Check live stream or robot state, find recorded footage, and open or close a playback session.
---

# Check devices or play recordings

- Live state: use the known stream ID or robot ID and read the matching runtime status. Request a frame only when needed. Resolve the device or stream only if its ID is missing.
- Recordings: query the selected stream over the requested time window. Open a session for the selected recording only when playback is requested. Retain its ID for stop and its expiry for handoff.
- Device commands: verify the task is published, its target and required state, and obtain the confirmation described in [business action safety](../../references/safe-actions.md). Treat command acceptance, acknowledgement, and physical outcome as separate evidence. Read back before retrying uncertain delivery.

Reuse the selected connection and project. Pass only declared arguments. The owner resolves managed credentials, and returned playback links may be temporary.
