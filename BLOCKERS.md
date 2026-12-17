# Blockers (updated 2026-12-16)

Resolved: B-01 luau, B-02 C compiler, B-03 Rojo, B-05 Blender (5.2.6 LTS), B-06 upstream research. Tools dir is configurable (REPORT_TOOLS_DIR / report.local.json); the maintainer machine keeps it on a second drive.

| ID | Blocks | Cause | Unblock |
|---|---|---|---|
| ~~B-04~~ resolved 2026-12-16: Studio MCP exposes tools; playtests run | Studio runs of all runtimes, Studio model import, visual comparison (REQ-29/31/35, Tests A/B/2.5D in Studio) | Official Studio MCP reachable (`report integrations`) but exposes 0 tools: Studio is not running with the server enabled | User: open Roblox Studio (signed in), open any place, Assistant → … → Settings → MCP Servers → turn on **Enable Studio as MCP server**. Then `python -m report integrations` should show tools > 0 |
| ~~B-07~~ resolved 2026-12-16: Ghidra 12.2 + Temurin JDK 25 installed by `report setup ghidra` | REA decompilation → reconstruction for Case A (own EXE) and ROMs | REA needs Ghidra ≥ 12.2 + 64-bit JDK ≥ 25; neither installed (the GHIDRA_INSTALL_DIR in the user environment points to a deleted folder and is ignored by RePort) | User approval to download Ghidra (NSA GitHub release, Apache-2.0) and a JDK 25 (e.g. Eclipse Temurin) into tools/ on D: |
| B-08 | Case B homebrew ROM | No licence-compatible homebrew ROM selected/created yet; Ghidra has no SM83/6502 decompiler by default | Choose a ROM (or build one) — decision needed |
| B-09 | CI on GitHub, release, plugin marketplace from GitHub | No remote repository | User decides account, name and visibility |
| B-10 | Linux/macOS support claims | No Linux/macOS machine here | First CI run on GitHub |
| B-11 | 65C816/SPC700 analysis for SNES inputs | No disassembler/decompiler adapter; Ghidra 12.2 has no built-in 65816 processor | Evaluate a reviewed Ghidra 65816 extension or another documented tool; ask before installing |
| ~~B-12~~ | Automated `report playtest` | Resolved 2026-12-16: a test-only server script in a separate playtest place prints the traced fields to the Output console; the client reads it with allowlisted tools (no execute_luau) | — |

## B-13 — V5 §1 lists docs that were never provided (open, informational)
`docs/MASTER_IMPLEMENTATION_V3.md` and `docs/MASTER_IMPLEMENTATION_V3_1.md` do not exist in the repository or in any
earlier message of this project. Nothing was reconstructed from guesses. If they exist elsewhere, add them to docs/.

