# Progress log

## 2026-12-16 — session 1
Environment (`python -m report doctor`): Windows 10 IoT LTSC 21H2 (19044, not Windows 11), Python 3.14.5, Node 24.21, Git 2.56, ffmpeg 9.1, Pillow 12.1.1, Roblox Studio installed. Missing: rojo, luau, blender, gcc/clang, stylua, selene, lune.

Built and verified (22 tests pass: `python -m unittest discover -s tests -v`):
- Core, detector, C-subset compiler, assets, place builder, equivalence comparator, CLI.
- Full pipeline on `examples/platformer` → `output/platformer/output/place/Game.rbxlx` + Rojo project.

Generated but **not validated**:
- All Luau (compiler output, runtime/, host script): never executed or type-checked — no luau CLI and Studio not run.
- Equivalence verdict for Test A: `insufficient-evidence` (honest result, see BLOCKERS B-01/B-02).
- Agents and skills: prompt files only.

## 2026-12-16 — session 1, part 2
User approved installing tools. Installed luau 0.750, Rojo 7.8.0, llvm-mingw 20261215 (clang 23.1.8) into `tools/`, SHA-256 verified.
- Test A equivalence: **demonstrated**, 397 frames identical (x, y, score, frame), clang-compiled C vs generated Luau. Mutation check (gravity 6→7 in Luau) correctly reported `incompatible` at frame 0.
- Test C: 20 edge cases (negative div/mod, negative float truncation, recursion, bool-as-int) identical.
- Generated Luau passes `luau-analyze` in strict mode.
- `Game.rbxl` now produced by Rojo.
Still unverified: runtime/ GameLoop, Renderer2D and the host script have never run inside Roblox Studio.

## 2026-12-16 — V2 session
- Upstream research done (docs/UPSTREAM_RESEARCH.md). None of REA/ReversePort/REA-Games targets Roblox.
- tools/ moved to D: after C: filled up. Installed (sha256-verified): Blender 5.2.6 LTS, luau-lsp 1.71.0 + Roblox defs, Node 24.24.0, REA 7.1.0.
- Adapter registry, header sniffing (PE/ELF/NES/GB/GBA, CryEngine), runtime selection.
- Blender automation: 6 original model cases converted to FBX + .blend, verified by re-import; bug found and fixed (helper mesh exported).
- REA: 3 static evidence types on our own clang-built EXE, sha256 provenance, wired into `inspect`.
- Runtime: 17 new modules by runtime-architect agent (55 Luau tests, Roblox type-clean); re-verified independently.
- New games: Test B 3D (920 frames demonstrated), 2.5D lanes (346 frames demonstrated); all three have hosts and build into places with 0 Roblox type diagnostics.
- CLI: capabilities, integrations (live official Studio MCP probe), agents, compatibility, diagnostics, verify, audit, pipeline.
- Official Studio MCP reached over stdio; 0 tools until the Studio setting is on (B-04).
Not verified: anything inside Roblox Studio; REA decompilation; ROM case; dashboard; performance.

## 2026-12-16 — GitHub release spec
- Portable: tools dir configurable (REPORT_TOOLS_DIR / report.local.json / per-user for plugin installs); no personal paths in tracked files.
- tools.lock.json pins 12 tools for windows-x64 / linux-x64 / macos-arm64 with sha256; `report setup` + setup.ps1/setup.sh + doctor + update-tools. Clean clone install of everything on Windows verified; suite passed with minimal PATH.
- Ghidra 12.2 + JDK 25 installed through the installer; REA decompile-all works. Case A complete outside Studio: reconstruction by a separate agent from pseudocode only, demonstrated against the EXE (397 + 30,000 random frames); one Ghidra pseudocode inaccuracy found by the agent from machine code.
- Bug fixes found on the way: GameConfig serialization of nested objects; shared bin/ presence check; prepublish header check; stale user GHIDRA/JAVA env.
- Plugin + marketplace validated and installed for real; MIT + notices; README en/es; CI/release workflows (not run: no remote); CHANGELOG 0.1.0-alpha.1; dashboard; benchmark.
Not verified: Studio, Linux/macOS, CI, Case B ROM.

## 2026-12-16 — V4 (branch dev/v4)
- First GitHub CI runs found 3 real bugs, fixed: py3.11 f-string in gen_claude_config, PE-only assertion in a test, Windows CI installing only llvm-mingw.
- **Studio, for real** (official MCP, one Studio instance): platformer, lanes25d and game3d started in Play mode with an empty console; keyboard input moved the player (2D jump, 2.5D lane switch, 3D camera follow). exe_case logic in Studio matched the EXE after 30 frames (1232 2848 0). Evidence: `examples/*/studio-playtest.json`. The user's own open place was closed and reopened untouched.
- §8: licence fields optional (`core.normalize_manifest`, migration v1→v2); execution permissions unchanged.
- §4/§9/§19/§21: `report/reports.py` + `report scan`; export writes inventory, coverage, unresolved, dependency map, profile, compatibility, fidelity, divergence and playability reports.
- §15: SNES header detection with an original fixture; the local commercial ROM was diagnosed read-only (header only); its report stays in `output/` and is not committed.
- Not done (first V4 pass): automated playtest command, exe_case host, visual fidelity, 65C816 analysis.

## 2026-12-16 — V4, full chain with logic + graphics
- CI run 49921215549 (`dev/v4`): all 9 jobs success; macOS/py3.11 had been cancelled while waiting for a runner (no step started) and passed on re-run.
- **exe_tiles** (original CC0 tile game, stripped `-O1 -s` EXE): REA/Ghidra pseudocode → clean reconstruction by an agent that only had the EXE (sources moved out meanwhile; procedural clean room) → (A) reconstructed C vs EXE and (B) Luau vs EXE identical on 11 suites / 43 838 frames, every frame including a hash of the 128×96 framebuffer → graphics tables → PNG (exact round trip) → Studio: 638 frames identical in Play mode + EditableImage host showing the 8 palette colours. Ghidra missed one function and 4 printf arguments; the reconstruction followed the machine code there.
- `report playtest`: automated Studio comparison with allowlisted MCP tools only (probe script + console). Runs: platformer 397, exe_case 397, exe_tiles 638 frames, all demonstrated, console clean; the user's place was closed and reopened automatically.
- exe_case: host added (Studio: move + jump verified, PLAYABLE_WITH_LIMITATIONS); intermediate state (vx, vy, on_ground, frame, gem) via a second driver over the same game core; 11 suites (123 597 frames) incl. a 100 000-frame run identical for A and B. Mutations: 3 of 4 detected after adding mutation-guided suites; the gem-box constant is still not pinned down (possible equivalent mutant, not proven). exe_tiles: 4 of 4 detected.
- Generated ≠ validated: the Luau of both cases is validated only on the executed inputs listed in `evidence/latest.json`.
- `insufficient-evidence` now carries `blocking: false` and what is missing; missing `exe-oracle` or a missing EXE no longer stops build/export.
- Inventory fix: functions of a non-traced C file (the original `game.c` next to the reconstruction) were marked VERIFIED because dependencies were keyed by name across files; VERIFIED is now limited to the traced entry file.
- C subset: global 1-D arrays + hex literals, tested; a harness stack overflow at 100 000 inputs fixed (static input array).
- Inventory items of reconstructed code carry their REA evidence id and binary addresses; test-harness accessors carry none.
- SNES: stage table in `report/snes.py`; uncompressed 2/4/8bpp tiles + BGR555 palettes → PNG (`report snes-tiles`), tested with hand-derived vectors. Analysis, reconstruction, Luau and execution for SNES are not implemented; the local ROM diagnosis is not a port.
- Visual check: the image the exe_tiles host draws in Studio (EditableImage RGB, hash 900618) equals the EXE framebuffer after 600 idle frames decoded through the recovered palette (900618). One settled frame only.
- CI run 49929783191 (e6f543a): 8/9 jobs success; macOS/py3.13 cancelled after 15 min waiting for a runner (no step started), same pattern as before, not a test failure. The run for db46925 was cancelled as superseded by 3c4cc41 (which fixes a stale test fixture in db46925).
- CI run 49932223090 (3c4cc41): all 9 jobs success (tests on windows/ubuntu/macos × py3.11/3.13, heavy-integrations, docs-and-schemas, security).

## 2026-12-16 — single branch
- `dev/v4` integrated into `main` by fast-forward (570650e..5aafaf6): every commit kept with its original hash, no merge conflicts possible (main had no commits of its own). Before: 72 Python + 55 Luau tests OK, dev/v4 CI run 49942081568 all 9 jobs success. After: same tests OK on main, main CI run 49943767886 all 9 jobs success. Then `dev/v4` deleted locally and on GitHub (0 commits outside main, identical tree). Development continues on `main`; CI triggers on push to main and on pull requests.

## 2026-12-16 — V5 (main)
- Spec saved as docs/MASTER_IMPLEMENTATION_V5.md (ROM path redacted). MASTER_IMPLEMENTATION_V3.md and V3_1.md, listed in
  V5 §1, do not exist in the repository (never provided) — recorded in BLOCKERS B-13.
- V4 regression before changes: `report verify` ok (72 Python + 55 Luau).
- Universal IR v3 (`report/uir.py`): layers code/gameplay/scene/assets/behavior, JSON Schema export, `migrate` wraps C IR
  0.2 unchanged (the C compiler is untouched).
- Python frontend (`report/pyfront.py`) and Lua frontend (`report/luafront.py`) share the dyn-1 emitter
  (`report/luau_dyn.py`). Both run in `report pipeline` (transform, reference trace with `reference-build`), build,
  type-check 0 errors, and `report playtest`.
- Findings while testing (real, fixed or recorded): the first Python game LCG multiplied past 2^53 and diverged on
  the second coin (Python big ints vs doubles) — the comparison caught it; the frontend now warns and the mutation is
  kept in the suite. A `goto` outside loops was not diagnosed (test caught it, fixed). Lua line coverage missed
  coroutine bodies (hooks are per thread; fixed).
- Results: see REQ-70 and REQ-71. Generated Luau for these two examples is validated (traces), the frontends in
  general are not: only the documented subsets, on the executed inputs.
- Tools: Lua 5.4.9 (lua.org, publisher sha256) built from source by `report setup lua`; the user authorized the
  other toolchains (compilers, retro toolchains, Mesen2 for comparison only, Godot 4); not installed yet.

## 2026-12-17 — V5 Game Boy (main)
- Installed (pinned, digests checked): TypeScript 5.9.3 (npm lockfile), GBDK-2020 4.6.0, Mesen2 2.1.1. Mesen2 runs
  portable from `tools/mesen` (a `settings.json` there; without it Mesen opens its first-run window instead of the
  headless test runner).
- Frontend API `report/frontends.py`; Retro Adapter SDK + GB adapter `report/retro.py`; compositor `runtime/2d/TileScreen.luau`.
- `examples/gb_homebrew` (REQ-72): one C file is both the ROM's logic (GBDK) and the port's logic (C subset → Luau).
  Reference = the ROM in Mesen2. Logic identical on 5 suites / 14 473 steps (Luau and a clang build); visual identical on
  225 screens; 7/8 mutations detected; coverage 85.82 % lines; pipeline and Studio 989/989; host playable in Studio
  (title and play screens captured).
- Findings: Mesen2's defaults run DMG games as a GBC (colourised) with frame blending, which made the first visual
  comparison fail; the runner now forces a DMG without blending. `report playtest` silently lost and misaligned frames
  on long traces (first seen at 989 frames); fixed, with a test.
- Not verified: the chat-hiding line added to the host after the Studio check; audio (none in the homebrew).


## 2026-12-17/19 — V5 full-completion run (main)
V5 technology checklist (status = what was executed, not what was generated):

| Technology | Status | Evidence |
|---|---|---|
| Game Boy homebrew | VERIFIED (case) | GameBoyAdapter tests rerun; gb_evidence unchanged after the SNES/NES changes |
| NES homebrew | VERIFIED (case) | examples/nes_homebrew: ROM vs Luau 12 847 steps, 336 screens, 10/10 mutants, Studio 1847 frames + host played |
| SNES homebrew | VERIFIED (case, weaker visual timing) | examples/snes_homebrew: 10 685 steps, 282 screens (8-step window), 10/11 mutants (1 equivalent), Studio 1685 frames + host played |
| Lua | VERIFIED (subset) | unchanged from V5 part 1 |
| Python | VERIFIED (subset) | unchanged from V5 part 1 |
| C++ | VERIFIED (subset), host UNVERIFIED | cpp_game 23 133 frames vs clang++, Studio 400 frames; 3D C++ example not done |
| C# | VERIFIED (subset), host UNVERIFIED | cs_game 30 920 frames vs .NET, Studio 400 frames |
| JavaScript | VERIFIED (subset), host UNVERIFIED | js_game 34 244 frames vs node, Studio 442 frames |
| TypeScript | VERIFIED (subset), host UNVERIFIED | ts_game 33 256 frames, Studio 752 frames; roblox-ts evaluated (docs/subsets/typescript.md) |
| Godot (GDScript, 2D/3D) | VERIFIED (subset, on original examples), host UNVERIFIED | godot_2d 19 630 frames 7/7, godot_3d 18 420 frames 5/6 vs real Godot 4.8 headless; Studio 330/500 frames |
| Unity (2D/3D) | PARTIAL: transformation VERIFIED on hand-written projects; engine behaviour BLOCKED | report/unity.py; unity_2d 2 905 frames 8/8 mutants, unity_3d 3 200 frames 7/7; reference = scripts on .NET against RePort's UnityEngine stand-in; pipeline demonstrated; Studio 407/500 frames; no host; Unity Editor not installed |
| Unreal | PARTIAL: C++ gameplay VERIFIED on a hand-written project; assets BLOCKED | report/unreal.py; unreal_project 2 601 frames 8/8 mutants vs clang++ with RePort's stub; .uasset/.umap/Blueprints not converted (need the editor); Studio 341 frames; no host |

"host UNVERIFIED": host.client.luau (rendering + input) of those examples is generated and type-checked but was not played in Studio.

Fixes this run: SNES header title kept NUL padding; Studio playtest lost frames when the console dropped lines (probe now
repeats its recorded chunks until the host has every frame); retro hosts overflowed the Studio viewport (now fit with an
aspect constraint); Blender decoder crash on non-UTF output; WLA .obj build leftovers were scanned as models.

Acceptance matrix (scripts/acceptance.py): 14/14 cases have all 12 artifacts on 2026-12-19. Hosts of the language/engine examples (except GB/NES/SNES and Python/Lua) were not played in Studio.
