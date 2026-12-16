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
  "requested_capabilities":["status","usb_inventory"]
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

The response returns a random device token once. It expires after 30 days. Store it in the device OS credential store; do not put it in source code, logs, URLs, or the shared VERSAL service-token slot. The owner must approve a new pairing after expiry.

5. The paired device can check its limited identity:

```http
GET /v1/device-registry/agent/status
Authorization: Bearer <device_token>
```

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
- A device can receive only capabilities it requested; the only currently implemented device capability is `status`; USB inventory remains local-only until a separately authenticated agent data endpoint is implemented.
- Account operations require a user account token; the shared service token cannot create or manage personal device pairings.
- The device endpoint exposes identity/capability status only. Remote commands, firmware writes, software installation, cloud sync, and background device control are not implemented.

## Important deployment note

This API foundation does not yet create a network connection from Local Companion to the hosted API and does not install or configure device credentials automatically. A subsequent client release must store the one-time device token in the operating system's protected credential store and use TLS for outbound API requests. Never expose the local loopback companion port to the public internet.
