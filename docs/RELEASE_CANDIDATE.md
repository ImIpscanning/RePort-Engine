# 1.0.0-rc.1 — candidate notes (not tagged, not released)

Package version stays `0.1.0a1` until the maintainer decides to tag. No stable release is published automatically.

## Gate (2026-12-19)
| Check | Result |
|---|---|
| Full test suite (maintainer machine, all toolchains) | 159 tests OK |
| Clean clone + `pip install -e .` (no extras, no toolchains) | 159 tests OK, 81 skipped (missing toolchains) |
| `report audit`, `scripts/prepublish_audit.py` | ok / OK |
| Acceptance matrix (`scripts/acceptance.py`) | 14/14 cases PASS (12/12 artifacts) |
| GitHub Actions | 9/9 jobs success (run 50556467191, commit 4e388d1) |

## Feature matrix
Status words: **verified** = executed evidence + Studio run; **partial** = works with documented limits; **blocked** = needs something only the user can provide.

| Feature | Status | Evidence |
|---|---|---|
| C subset → Luau (platformer, 2.5D, 3D) | verified | equivalence traces, Studio playtests |
| Python, Lua frontends | verified | dyn_evidence suites, Studio trace + host |
| C++, C#, JavaScript, TypeScript frontends | verified (subset) | 8–9 suites each, 23k–34k frames; Studio trace 400–752 frames; host played on screen 2026-12-19 |
| Game Boy / NES / SNES homebrew ports | verified (own homebrew only) | Mesen2 logic+visual+mutation+coverage; Studio host played |
| Godot GDScript 2D/3D | partial | 7/7 and 5/6 mutants; Studio trace; host played; 3D has no HUD |
| Unity 2D/3D adapters | partial | references are RePort stand-ins, not Unity (B-14); placeholder visuals; host played |
| Unreal adapter | partial | stand-in reference (B-14); coins not drawn; .uasset/.umap not converted |
| Universal IR v3 | verified | uir.validate == [] on all cases, JSON Schemas |
| Asset Engine (sprites, dedupe, Blender models/rigs) | partial | test_report, test_blender (re-import checks); Studio import of rigs not verified |
| Audio Engine | partial | test_audio (real ffmpeg conversions); not uploaded; no LUFS normalisation |
| 2D / 2.5D / 3D runtimes | verified | tests/luau + Studio screens |
| Fidelity reports | verified | reports.write_all per case |
| Playability | partial | 9 non-retro cases PLAYABLE_WITH_LIMITATIONS; restart paths mostly not exercised (B-15) |
| Commercial ROMs | out of scope | detection/scan only; never converted or committed |

## Before tagging
- Maintainer decision on version and tag; build with `release.yml`.
- B-14 (official Unity/Unreal editors) and B-15 remain open and are listed as limitations.
