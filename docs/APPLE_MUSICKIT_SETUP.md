# Apple MusicKit setup for VERSAL AI

This integration enables full-track playback inside the VERSAL web app through Apple's official MusicKit JS. Every listener must sign in to Apple Music and have an active subscription for full songs. Playback is controlled by the listener; VERSAL does not download or store Apple Music tracks.

## Apple Developer setup

1. Join the Apple Developer Program.
2. In Certificates, Identifiers & Profiles, create a MusicKit identifier and a private key for Apple Music API.
3. Enable MusicKit for the app identifier / service as required by Apple's portal.
4. Keep the downloaded P8 private key private. Never commit it to GitHub or paste it into chat.

## Render environment variables

Add these environment variables to the VERSAL API service:

- APPLE_MUSICKIT_TEAM_ID: Apple Developer Team ID.
- APPLE_MUSICKIT_KEY_ID: MusicKit private key ID.
- APPLE_MUSICKIT_PRIVATE_KEY: complete contents of the downloaded P8 key. Render accepts multiline values; if entering a single line, use literal backslash-n between PEM lines.
- APPLE_MUSICKIT_ORIGINS: comma-separated allowed web origins. For the current Pages site use exactly https://versal97.github.io.

Restart/redeploy the Render service after saving the variables. The API signs a short-lived ES256 developer token on demand; the private key never leaves the server.

## Listener experience

1. In VERSAL chat, ask for a song, for example: Включи песню The Weeknd — Blinding Lights.
2. Select a result and press Воспроизвести полностью.
3. Approve Apple Music authorization and playback.

The web player works in supported browsers on iPhone, Android, and desktop. A future native iOS/Android app should use Apple's native MusicKit SDKs and its platform-specific authorization flow; this web integration does not itself create native apps.

## Important

- Full-track playback requires an active Apple Music subscription and user authorization.
- Apple controls catalog availability, storefront restrictions, subscription checks, and playback.
- Do not expose the P8 key or developer token in frontend code, GitHub, screenshots, or chat.
