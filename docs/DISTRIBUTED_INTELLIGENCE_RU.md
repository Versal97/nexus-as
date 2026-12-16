# VERSAL Distributed Intelligence v1

The model hub can consult distinct provider APIs concurrently:
- OpenAI
- Anthropic Claude
- Google Gemini

Each provider is enabled only when its own server-side credential is configured.
Credentials are never returned by the provider catalog. Results retain provider and
model labels; unconfigured or failed providers are reported rather than silently
replaced with another model.

Endpoint: `POST /v1/brain/council`.

The feature is a distributed multi-provider comparison, not a guarantee of independent
truth. Providers may share training data, assumptions, or failure modes. Agreement is
not proof, and the endpoint does not execute actions, write memory, or alter production.
