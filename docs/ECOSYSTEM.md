# VERSAL AI — Unified Ecosystem

## Control plane

The hosted VERSAL API is the control plane. The PWA is the browser client. Feature routers expose separately authenticated capabilities. The capability registry reports route registration and provider/CI evidence; it does not claim that a configured provider is reachable or that a module has human-like consciousness.

The unified status endpoint is `GET /v1/ecosystem/status` (Bearer-authenticated). It combines the live capability registry with a platform readiness matrix and explicit integration gaps.

## Existing capability families

The repository already contains conversation, account authentication, memory/history, feedback adaptation, voice, image and document workflows, vision, research/knowledge, Mind Forge, scientific and mathematical tools, cognitive workflows, world-model observations, controlled learning/evolution proposals, code review/patch proposals, project workspaces, Omni-Intelligence, Meta-Observer, and Universal Device Fabric. Their exact availability is reported by the live capability registry, not inferred from this list.

## Device architecture

- Windows/macOS/Linux: Local Companion currently offers authenticated, loopback-only, read-only USB inventory.
- Android: future signed app; USB debugging/ADB only with device-owner approval.
- iOS/iPadOS: PWA/native app within Apple sandbox and distribution rules; no persistent arbitrary USB daemon.
- watchOS/tvOS: official paired/native app model.
- Android TV/webOS/Tizen: vendor-approved app or SDK, model-dependent.

USB is a transport, not a universal installation or firmware mechanism. Firmware updates must use vendor-signed images for the exact hardware revision.

## Security invariants

1. Per-device identity and scoped credentials; never reuse the owner's master API token in a device agent.
2. Pairing code/QR with short expiry, one-time nonce, TLS, anti-replay, rate limits and revocation.
3. Explicit capability grants per device and per operation.
4. No arbitrary remote shell, silent installation, privilege escalation or security bypass.
5. High-impact actions require confirmation and an audit record.
6. Self-improvement produces proposals; tests and human approval precede release.

## Current release boundary

The local desktop companion is not yet paired to the cloud. There are no signed installers or native Android/watch/TV packages in this release. Cross-device sync, device revocation and remote control are not implemented. The status endpoint intentionally reports these gaps rather than presenting planned work as working software.

## Delivery sequence

1. Device identity, one-time pairing and revocation API.
2. Outbound TLS connection from the local agent using narrowly scoped device credentials.
3. Desktop signed installers and safe uninstall/rollback.
4. Android companion and platform-specific TV/watch adapters.
5. End-to-end tests, deployment health checks and PWA integration.
