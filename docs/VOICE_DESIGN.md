# VERSAL AI — voice architecture and cost controls

VERSAL supports two distinct voice paths. They must not be confused:

## Free local voice path

- Uses voices installed by iOS/Safari through the browser speech synthesis API.
- Lets the user select an available device voice and save local voice profiles.
- Voice descriptions can adjust supported local profile traits such as pitch, rate, timbre and expressive style.
- The profile is a set of playback preferences; it does not train a new neural voice or create a unique voice model.
- Availability and voice quality depend on the iPhone, iOS version, browser and installed system voices.
- This path does not require a paid cloud TTS request.

## Paid cloud voice path — deliberately disabled by default

MiniMax Voice Design can create an original synthetic voice from a text description, without cloning a real person's voice sample. It is a paid provider feature.

Production safeguards:
- The Render service has the `FAL_KEY` variable configured, but presence alone does not prove that the key is valid or funded.
- `VERSAL_MINIMAX_TTS_ENABLED` is explicitly set to `false` in production.
- OpenAI and ElevenLabs TTS have separate feature flags and are not enabled by this setting.
- The frontend requires a separate per-session cloud billing consent before a paid cloud action.
- No preview is generated automatically on page load.

Do not turn on the MiniMax feature flag or initiate a paid preview unless the account owner explicitly asks to resume paid voice generation.

## If paid voice generation is explicitly re-enabled later

1. Set `VERSAL_MINIMAX_TTS_ENABLED=true` privately in Render.
2. Deploy and check the authenticated `GET /v1/audio/providers` response.
3. Confirm only the intended provider is available.
4. Create one short preview after the user checks the per-session consent.
5. The user listens and explicitly saves the preview. Saving is a separate authenticated action.

The implementation includes account-scoped voice IDs, one-time preview claiming, preview expiry and count limits, HTTPS provider audio URL validation, and a maximum of 30 saved profiles per account.

## Endpoints

- `POST /v1/audio/voices/minimax/design`: create a paid preview.
- `POST /v1/audio/voices/minimax/save`: persist the selected preview's custom voice ID.
- `POST /v1/audio/speech`: synthesize later speech using a saved provider voice ID.

All routes require VERSAL authentication and the matching provider feature flag. A configured key is not proof of provider connectivity, successful billing, or a successful generation.

## VERSAL voice-kernel access

The browser exposes a deliberately narrow `window.VERSALVoiceKernel` interface to first-party VERSAL modules:

- `getSettings()` and `getAvailableDeviceVoices()` read the selected profile and voices installed by the device.
- `setSettings(patch)`, `saveSettings()`, and `syncSettings()` adjust and persist only validated voice preferences.
- `speak(text)` follows the user's existing auto-speak / active-session choice; it does not force unsolicited playback.
- `stopSpeech()` stops current speech playback.
- `getCapabilities()` explicitly reports that ChatGPT's private voice engine and provider credentials are not exposed.

This interface is not a bridge into ChatGPT's internal voice runtime. The free browser engine remains limited by the voices supplied by iOS/Safari. Natural neural speech requires an independently enabled cloud provider, a valid server-side key, and the user's per-session billing consent. All cloud provider flags remain unchanged by this change.
