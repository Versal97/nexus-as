# VERSAL Independent Model Council and Proactive Dialogue

## Independent model council

- `GET /v1/brain/providers` reports configured providers without exposing keys.
- `POST /v1/brain/council` sends a bounded task concurrently to selected OpenAI, Anthropic Claude, and Google Gemini providers.
- Keys are read only from backend environment variables: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`.
- Optional model overrides: `VERSAL_OPENAI_MODEL`, `VERSAL_CLAUDE_MODEL`, `VERSAL_GEMINI_MODEL`.
- Missing keys are reported as not configured; no credentials are committed or sent to the browser.
- Results are independent provider outputs, not proof of truth or a guaranteed consensus.

## Proactive dialogue

- `POST /v1/cognitive/next-steps` suggests up to three relevant next steps from recent dialogue.
- This is user-triggered, not a background agent. Suggestions are never executed and never written to memory automatically.
- The current configured VERSAL model generates the suggestions.

Both APIs are authenticated and read-only with respect to user data and external systems.

## Provider model defaults

Default model IDs are refreshed to current documented API models: `gpt-6-luna`, `claude-sonnet-5-5`, and `gemini-3.8-flash`. Override them with the environment variables above if an account does not have access to a default model.
