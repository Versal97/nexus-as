# VERSAL Purple Intelligence — custom character asset

The VERSAL avatar loader now checks for `versal-purple-girl.glb` in this directory before using the existing fallback model.

## Required asset

Create or export a **rigged GLB**, not a PNG/JPEG portrait.

- One female character matching the approved VERSAL concept: long black hair, vivid violet eyes, delicate face, soft expression, dark futuristic outfit with subtle violet accents.
- Full-body humanoid skeleton; include bones named `Head` and `Neck` (or names ending in those strings).
- Recommended facial morph targets: `jawOpen`, `mouthSmile`, `browInnerUp`, `eyeBlinkLeft`, `eyeBlinkRight`.
- Include an idle animation if available. The runtime will play embedded clips and drive supported morph targets from voice state.
- Upright model, feet at ground level, approximately 1.68 m tall.

Save the finished asset as:

`web/assets/versal-purple-girl.glb`

The portrait render is a visual target only. The GLB must be modeled/rigged from that reference; code cannot turn a flat image into a faithful animated 3D person.
