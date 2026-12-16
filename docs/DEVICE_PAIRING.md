# VERSAL Device Pairing and Registry

This release adds account-owned, approval-gated device identity. It is a control-plane foundation, not a remote-control or installation agent.

## Pair a device

All owner operations require an account access token (not the legacy shared service token).

1. Create a one-time pairing code:

```http
POST /v1/device-registry/pairings
Authorization: Bearer <account_access_token>
Content-Type: application/json

{"label":"My desktop"}
```

The response contains `pairing_code` once. It expires after 10 minutes. Share it only with the device you intend to pair.

2. The device submits the code and its public metadata:

```http
POST /v1/device-registry/pairings/claim
Content-Type: application/json

{
  "pairing_code":"<one_time_code>",
  "device_label":"My Windows PC",
  "platform":"windows",
  "requested_capabilities":["status"]
}
```

The claim creates a **pending** device. It does not issue a credential or grant access.

3. The owner reviews pending devices:

```http
GET /v1/device-registry/devices
Authorization: Bearer <account_access_token>
```

4. The owner approves only the requested capabilities:

```http
POST /v1/device-registry/devices/<device_id>/approve
Authorization: Bearer <account_access_token>
Content-Type: application/json

{"granted_capabilities":["status"]}
```

The response returns a random device token once. It expires after 30 days. Store it in a protected local file with owner-only permissions (POSIX mode 0600) until native OS credential-store integration is available. Do not put it in source code, logs, URLs, or the shared VERSAL service-token slot.

5. Optional outbound status agent:

```bash
python scripts/versal_cloud_agent.py \
  --api-url https://nexus-ai-api-5zcj.onrender.com \
  --device-token-file ~/.versal/device-token --once
```

For periodic status checks, omit `--once` (default interval: 300 seconds; allowed range: 60–86400). The agent initiates outbound HTTPS GET requests only. It refuses plain HTTP, redirects, and non-origin URLs; certificate verification uses Python's default TLS validation. It does not open a listening port, upload USB inventory, sync files, execute commands, or write firmware.

6. Revoke a device at any time:

```http
DELETE /v1/device-registry/devices/<device_id>
Authorization: Bearer <account_access_token>
```

Revocation deletes the stored token hash and immediately invalidates the device credential.

## Security properties

- Pairing codes use OS cryptographic randomness, are stored only as SHA-256 hashes, expire after 10 minutes, and are single-use.
- A claim remains pending until the account owner explicitly approves it.
- Device credentials are random, scoped to one device, stored only as hashes, returned only once, and expire after 30 days.
- Owners can list, approve, and revoke only their own devices.
- A device can receive only capabilities it requested; the only currently implemented remote capability is `status`. USB inventory remains local-only.
- Account operations require a user account token; the shared service token cannot create or manage personal device pairings.
- The device endpoint exposes identity/capability status only. Remote commands, firmware writes, software installation, cloud sync, and background device control are not implemented.
- The cloud agent is outbound-only and read-only; it never exposes the local Companion HTTP port.

## Remaining work

- Integrate the cloud agent into the desktop Companion lifecycle.
- Replace the interim 0600 token file with Windows Credential Manager, macOS Keychain, or Linux Secret Service storage.
- Add a signed installer and platform-specific native agents.
- Add a separately reviewed, explicitly approved USB-inventory transfer capability only after device identity and privacy controls are complete.
