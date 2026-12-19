# VERSAL AI — original MiniMax voice design

VERSAL supports original, text-described MiniMax voices without cloning a real person's voice sample.

## Server setup

The production Render service needs these environment variables:

- `FAL_KEY`: a Fal API key. Add it privately in Render Dashboard → the `nexus-ai-api` service → Environment. Never paste the key into chat, GitHub source, or a frontend setting.
- `VERSAL_MINIMAX_TTS_ENABLED=true`: explicit operator opt-in for MiniMax paid voice design and speech. Leave it unset or `false` to keep MiniMax disabled.
- Other paid engines have separate opt-ins: `VERSAL_OPENAI_TTS_ENABLED=true` and `VERSAL_ELEVENLABS_TTS_ENABLED=true`. Do not set these unless you intend to enable those providers. Enabling MiniMax alone does not enable them.

The current production service does not have `FAL_KEY` or `VERSAL_MINIMAX_TTS_ENABLED` configured (verified by listing variable names only). Therefore the new MiniMax controls remain unavailable until the owner adds the key and enables the feature flag. This is intentional; deployment does not silently enable paid speech.

After configuring both variables, Render deploys the service. Check the authenticated `GET /v1/audio/providers` response: `cloud_tts_enabled` and `providers.minimax` must both be `true`; the OpenAI and ElevenLabs flags remain independently controlled.

## Creating a custom voice

1. Open VERSAL AI → Voice settings.
2. Select **MiniMax · авторский нейроголос**.
3. Enable the separate per-session cloud billing consent.
4. Enter a voice name and a description of an original synthetic voice.
5. Create the preview, listen to it, and explicitly save the one you want.
6. Select the saved profile; subsequent MiniMax speech requests use its persisted `custom_voice_id`.

MiniMax Voice Design's published schema states a preview charge of **$30 per 1 million characters**. The amount depends on the preview text length. The application does not create a preview automatically on page load.

The API limits each account to 30 saved profiles, keeps unsaved previews for 24 hours, limits pending MiniMax previews, validates provider-returned audio URLs, and only saves a voice after an explicit user action. Voice IDs are scoped to the authenticated VERSAL account.

## Endpoints

- `POST /v1/audio/voices/minimax/design`: create a paid preview.
- `POST /v1/audio/voices/minimax/save`: persist the selected preview's custom voice ID.
- `POST /v1/audio/speech`: synthesize later speech using the saved MiniMax ID.

All routes require VERSAL authentication and the cloud feature flag.
