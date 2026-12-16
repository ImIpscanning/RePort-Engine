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
- Not done: automated playtest command, exe_case host, visual fidelity, 65C816 analysis.
