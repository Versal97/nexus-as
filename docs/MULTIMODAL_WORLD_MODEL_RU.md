# VERSAL Multimodal World Bridge v1

The existing image observation and audio transcription routes now support an opt-in
`persist_to_world_model` flag. When enabled, the generated image description or
speech transcript is saved as a timestamped observation in the same session's
persistent World Model.

- Image: `POST /v1/vision/observe` with `session_id` and `persist_to_world_model: true`.
- Audio: `POST /v1/audio/transcribe` multipart fields `session_id` and
  `persist_to_world_model=true`.
- Direct ingestion: `POST /v1/multimodal/observations`.
- Status: `GET /v1/multimodal/status`.

The bridge stores only derived text, never raw image or audio bytes. It labels the
model-generated description/transcript as a hypothesis rather than ground truth.
Persistence is opt-in and session-scoped. It does not yet create a synchronized
continuous video/audio scene graph.
