# Candidate seed 991827 — 47 sites (adapt)

This is a **candidate**, not a validated final kingdom and not a completed paste.
The user chose `adapt` / "Pertahankan 47 situs": retain this complete layout,
adapt terrain before any paste, and keep final verification pending.

- Minecraft Java 1.21 / DataVersion **3953**
- Seed `991827`, origin `(0,0)`, kingdom `1024`, margin `256`
- **47 sites**, **49 road requests**
- Candidate layout coordinates: `sites.json`; road plan: `roads.json`
- Root `sites.json` and `output/fawe/placement_plan.json`: still pending

## Reproducible world read

A disposable Paper 1.21-130 server was force-loaded over the complete target area,
then saved and stopped before analysis. Both step-4 terrain reads produced exact
matching arrays and NPZ SHA-256:
`0b35227c8215b00e6b45146663fb085147165cc5786371c130957d0f9b054730`.

- 16 regions, 9,216/9,216 full chunks, 0 partial chunks skipped
- Chunk bounds: `[-16,-16,79,79]`
- `unseen_fraction=0.0`
- Step-4 water fraction: `0.1227145724826389`
- Full-resolution water fraction: `0.12291124131944445`
- World files and SHA-256 hashes: `world-hashes.json`

## Checks and open findings

| Report | Meaning | Result |
|---|---|---|
| `collision-step4.json` | Sampled-footprint screening | 0 slope errors; 13 sampled-water sites |
| `collision-fullres.json` | Full-resolution footprint bounds | 22 slope errors; 16 sampled-water sites |

`fullres_checks_passed=false`; these checks do **not** prove foundation or vanilla
structure safety. In particular, sampled-water results are not a complete
per-block shoreline audit.

**`paste_allowed=false` and `verification_complete=false`.**

Required before paste: terrain adaptation, foundation/floating-block checks,
vanilla-structure collision review, protected-border identity and outside-chunk
continuity checks, FAWE clipboard/no-paste verification, and in-game review.

## Recovered source

The former ignored seed-991827 candidate and analysis artifacts were unavailable
after workspace reload. This export was regenerated from the recovered disposable
world, not copied from the original candidate artifact.
