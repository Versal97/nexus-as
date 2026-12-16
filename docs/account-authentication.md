# VERSAL account authentication and session isolation

## Endpoints

- `POST /v1/auth/register` — create an account with an email address and a password of at least 12 characters.
- `POST /v1/auth/login` — verify credentials and issue a 12-hour access token.
- `POST /v1/auth/session` — issue a server-signed conversation session. An optional `client_session_id` lets the iPhone app preserve a chat identifier while the server signs it.
- `GET /v1/auth/me` — return the authenticated account profile.
- `POST /v1/auth/logout` — revoke the current access token server-side.

## Isolation model

Account access tokens are signed JWTs. Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes; plaintext passwords are never stored.

Every API route whose FastAPI signature declares a `session_id` query parameter or a request model containing `session_id` requires a signed session ID when called with an account token. The signature binds that session to one immutable account ID. Copying another account's session ID therefore does not grant access.

The iPhone app keeps a distinct signed session for each conversation and a stable account-specific signed profile session for permanent memory. Chat memory retrieval includes only the active conversation and that account's profile session. Feedback-derived answer preferences are aggregated only across that account's signed sessions.

Logout revokes the access token in the database. Expired revocation records are pruned during identity database initialization.

## Privileged service access

The existing service credential remains supported for scheduled automation and owner-only operations. Server administration, the scheduled global learning runner, and global project evolution history remain service-only. Do not distribute the service credential to ordinary account users.

The optional `VERSAL_AUTH_SECRET` environment variable is the preferred signing secret and must contain at least 32 characters. If it is not configured, the existing service credential is used as a backwards-compatible signing secret. Rotating that fallback invalidates existing account tokens and signed sessions.

Set `VERSAL_REGISTRATION_ENABLED=false` to disable new registrations without disabling existing account login.

## Current release limitations

- Email ownership verification is not implemented yet.
- Authentication rate limiting and account recovery/password reset are not implemented yet.
- Access tokens expire after 12 hours; users must sign in again after expiry.
- Existing legacy records under the shared `profile` session are not automatically copied into a new account. This is intentional: automatic copying could disclose one shared profile to every newly registered account. A deliberate owner-approved migration is required if those records should move.

These limitations should be addressed before opening account registration to a broad public audience.
