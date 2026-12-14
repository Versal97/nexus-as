# VERSAL AI: controlled evolution and song identification

## Song identification from an audio attachment

The iPhone web app now includes **Найти песню по аудио** in Инструменты → Музыка и видео. Choose an MP3, M4A, WAV, AAC, FLAC, OGG, or WebM recording (up to 20 MB) and tap **Найти песню**.

The backend forwards the recording to AudD over HTTPS and returns a matched title, artist, optional album/date, and available Spotify / Apple Music / provider links. The AudD credential stays on the server. No match is reported as no match; the feature does not invent a song.

### Server configuration

1. Create an AudD API account and obtain an API token from the provider.
2. In the Render service for VERSAL AI, add the environment variable `AUDD_API_TOKEN`.
3. Redeploy the backend after merging this change.
4. Open VERSAL on iPhone, choose Инструменты → Музыка и видео, attach a short, clear audio excerpt, and run the search.

The feature returns HTTP 503 until `AUDD_API_TOKEN` is configured. Provider quotas and plan limits apply. The uploaded audio is sent to AudD for recognition; do not upload recordings you do not have permission to share.

## VERSAL SELF-EVOLUTION 2.0

The existing self-learning engine stores reviewed knowledge and only applies approved behavior versions. The code agent adds a weekly architecture/code review proposal workflow:

- Runs weekly (Monday 08:00 UTC) after the workflow is merged to the default branch, or manually from GitHub Actions.
- Requires repository secret `OPENAI_API_KEY` and repository variable `VERSAL_CODE_MODEL`.
- Generates a constrained patch only under `backend/app/`, `backend/tests/`, and `web/`.
- Runs backend tests and frontend syntax checks before opening a draft pull request.
- Never merges or deploys generated changes. A human must review and merge each proposal.

This is controlled software evolution, not autonomous model-weight training. It does not silently rewrite production code or bypass review.
