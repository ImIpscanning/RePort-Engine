# Blockers (updated 2026-12-19)

Resolved: B-01 luau, B-02 C compiler, B-03 Rojo, B-05 Blender (5.2.6 LTS), B-06 upstream research. Tools dir is configurable (REPORT_TOOLS_DIR / report.local.json); the maintainer machine keeps it on a second drive.

| ID | Blocks | Cause | Unblock |
|---|---|---|---|
| ~~B-04~~ resolved 2026-12-16: Studio MCP exposes tools; playtests run | Studio runs of all runtimes, Studio model import, visual comparison (REQ-29/31/35, Tests A/B/2.5D in Studio) | Official Studio MCP reachable (`report integrations`) but exposes 0 tools: Studio is not running with the server enabled | User: open Roblox Studio (signed in), open any place, Assistant → … → Settings → MCP Servers → turn on **Enable Studio as MCP server**. Then `python -m report integrations` should show tools > 0 |
| ~~B-07~~ resolved 2026-12-16: Ghidra 12.2 + Temurin JDK 25 installed by `report setup ghidra` | REA decompilation → reconstruction for Case A (own EXE) and ROMs | REA needs Ghidra ≥ 12.2 + 64-bit JDK ≥ 25; neither installed (the GHIDRA_INSTALL_DIR in the user environment points to a deleted folder and is ignored by RePort) | User approval to download Ghidra (NSA GitHub release, Apache-2.0) and a JDK 25 (e.g. Eclipse Temurin) into tools/ on D: |
| ~~B-08~~ resolved: original GB/NES/SNES homebrew built from examples/*_homebrew | Case B homebrew ROM | No licence-compatible homebrew ROM selected/created yet; Ghidra has no SM83/6502 decompiler by default | Choose a ROM (or build one) — decision needed |
| ~~B-09~~ resolved (public repo, CI 9 jobs) | CI on GitHub, release, plugin marketplace from GitHub | No remote repository | User decides account, name and visibility |
| ~~B-10~~ resolved by CI (ubuntu/macos/windows × py3.11/3.13) | Linux/macOS support claims | No Linux/macOS machine here | First CI run on GitHub |
| B-11 | 65C816/SPC700 analysis for SNES inputs | No disassembler/decompiler adapter; Ghidra 12.2 has no built-in 65816 processor | Evaluate a reviewed Ghidra 65816 extension or another documented tool; ask before installing |
| ~~B-12~~ | Automated `report playtest` | Resolved 2026-12-16: a test-only server script in a separate playtest place prints the traced fields to the Output console; the client reads it with allowlisted tools (no execute_luau) | — |

## B-13 — V5 §1 lists docs that were never provided (open, informational)
`docs/MASTER_IMPLEMENTATION_V3.md` and `docs/MASTER_IMPLEMENTATION_V3_1.md` do not exist in the repository or in any
earlier message of this project. Nothing was reconstructed from guesses. If they exist elsewhere, add them to docs/.


## B-14 — Unity and Unreal official editors (open, needs the user)
The Unity/Unreal references run against RePort's own stand-ins (C# UnityEngine shim, cppfront for Unreal C++), not the
real engines. Installing Unity Editor needs a Unity ID and licence acceptance in Unity Hub; Unreal Engine needs an Epic
Games account and its EULA. Claude cannot create those accounts or accept those terms. Unblock: the user installs the
editors (or says where they are), then the adapters can be compared against real Play-mode traces.

## B-15 — Restart paths not exercised on screen (resolved 2026-12-20)
Studio host playtests (2026-12-19) covered render, keyboard, collisions, camera and HUD. Restart/Game Over was reached
only for retro cases; the Unity/Unreal generated modules expose no reset entry point.

## B-16 — Studio Play viewport renders dark (resolved 2026-12-20, environment)
2026-12-20 ~18:00: after nine clean on-screen sessions, every Play capture (unreal_project, then unity_3d which had
rendered minutes earlier) shows only a dark grey viewport with the Roblox menu chrome and player list; the HUD and game
logic keep running (camera, parts and lighting values checked with execute_luau). Not caused by the places. Same
symptom as the 2026-12-19 dark captures, which went away when the Studio window was visible. Unblock: bring the Studio
window to the front (not minimised/covered); then replay unreal_project, godot_2d, godot_3d, platformer, game3d,
lanes25d, exe_case, exe_tiles. No screenshot from this state is used as evidence.

Resolved: about 15 minutes later Play rendered normally again with no change to the places; unreal_project, godot_2d,
godot_3d, platformer, game3d, lanes25d, exe_case and exe_tiles were then played and recorded. Cause not identified.

B-15 resolved: restart (game over → new game, or the host's R key) seen on screen for all 14 matrix cases; the five
older C cases (platformer, game3d, lanes25d, exe_case, exe_tiles) have no lose/reset state, recorded as N/A.
