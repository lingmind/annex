---
name: lingmind-media-device-operations
description: Query and safely operate LingMind streams, recordings, cameras, PTZ, UAV, NVR, robots, displays, speakers, and other project-owned devices.
---

# LingMind media and device operations

Verify the environment with `lingmind-environment-context`, then apply `lingmind-project-context` and read the concrete device,
stream, capability, runtime state, and current version on that same connection before an operation. Use
[business action safety](../../references/safe-actions.md) for direct writes and chat-confirmed operations.

## Workflow

1. Distinguish persisted identity, live state and historical evidence using owner-declared descriptions.
2. Select the narrowest capability for the requested device or media concept and send only declared inputs.
3. Read prerequisites and live capability state when required by the selected operation.
4. Use the native operation and follow any returned business job to completion.
5. For a console-confirmed field action, the operator acts in the existing console. Check the existing operation log and the device state for the selected account, project and device. Report a simulated result, command acceptance, device acknowledgement and physical observation according to the evidence available. End the Agent workflow at readback.

Never submit a token, credential, connection URL, local or remote path, manifest, environment variable, shell command,
or arbitrary transport payload. The server resolves routing and managed credentials. Treat returned locations
according to their owner-declared lifetime and result semantics.
