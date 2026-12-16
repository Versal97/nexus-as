# VERSAL Distributed Intelligence v1

The model hub can consult distinct provider APIs concurrently: OpenAI, Anthropic Claude,
and Google Gemini. Each provider is enabled only when its own server-side credential
is configured. Credentials are never returned by the provider catalog. Unconfigured
or failed providers are reported rather than silently replaced.

Endpoint: `POST /v1/brain/council`.

This is a distributed multi-provider comparison, not a guarantee of independent truth.
Providers may share training data, assumptions, or failure modes. Agreement is not
proof, and the endpoint does not execute actions, write memory, or alter production.
