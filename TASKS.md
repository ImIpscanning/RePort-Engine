# Tasks

Done: T-01…T-11, T-13 (see PROGRESS.md), plus V2: research, registry, detector headers, Blender engine, REA static integration, runtime modules, Test B 3D, 2.5D test, unified CLI, V2 docs.

Next (dependency order)
- [x] T-12 Studio runs of the 4 places via the official MCP (examples/*/studio-playtest.json)
- [ ] T-18 Import converted FBX models into Studio and check sizes  (B-04)
- [x] T-19 Case A: Ghidra decompile → clean-room reconstruction → equivalence vs the EXE
- [ ] T-20 Homebrew ROM case  (B-08)
- [ ] T-21 GAME.md behaviour specs for the 3 games (REA-Games method)
- [ ] T-22 Visual fidelity: Studio screenshots vs reference renders
- [x] T-23 Dashboard (`report dashboard`)
- [x] T-24a Pipeline performance (scripts/benchmark.py)
- [ ] T-24b result cache; concurrency setting; Studio frame time
- [ ] T-25 Independent audit by agents that did not implement the parts
- [ ] T-16 C++/C#/JS frontends (tree-sitter)
- [x] T-26 GitHub readiness: installer, lock, plugin, licences, README en/es, CI, CHANGELOG, local git
- [ ] T-27 Create remote + first CI run (needs user: account, name, visibility)

V4 (docs/MASTER_IMPLEMENTATION_V4.md)
- [x] V4-01 Optional licence metadata + manifest migration (§8)
- [x] V4-02 Inventory, coverage, unresolved, dependency map; `report scan` (§4)
- [x] V4-03 Fidelity/divergence/playability reports in export (§19, §21)
- [x] V4-04 SNES header adapter with original fixture (§15)
- [x] V4-05 Automated `report playtest`: trace in Studio Play mode via a test-only probe script + console (B-12)
- [x] V4-06 Host layer for exe_case so it is playable (Studio: move + jump, PLAYABLE_WITH_LIMITATIONS)
- [x] V4-07 Per-function evidence ids/addresses in the inventory for reconstructed code (§6)
- [~] V4-08 Visual fidelity: exe_tiles on-screen image (EditableImage) = EXE framebuffer for the settled frame; moving frames and export reports pending (§19)
- [ ] V4-09 65C816 analysis adapter (B-11)
- [x] V4-10 Full chain with logic + graphics on a stripped EXE (`examples/exe_tiles`)
- [x] V4-11 exe_case: intermediate state, edge/random/long suites, mutations, coverage (`scripts/case_evidence.py`)
- [x] V4-12 insufficient-evidence informative (`blocking: false`), never stops build/export
- [x] V4-13 C subset arrays + hex, tested and documented
- [x] V4-14 SNES tile/palette conversion (uncompressed 2/4/8bpp, BGR555) with original fixtures
- [x] V4-15 Mutation-guided suites: pit edge and coin probe corner now detected; gem box stays undetected (possible equivalent mutant, not proven)
- [ ] V4-16 SNES: locate/decompress graphics, tilemaps; any 65C816 analysis (B-11)

V5 (docs/MASTER_IMPLEMENTATION_V5.md)
- [x] V5-01 Save spec; V4 regression (72 Python + 55 Luau OK before V5 changes)
- [x] V5-02 Universal IR v3 (`report/uir.py`): layers, schemas, validation, migration from C IR 0.2
- [x] V5-03 Python frontend + original game, evidence, Studio
- [x] V5-04 Lua frontend + original game, evidence, Studio; Lua 5.4.9 pinned (source build)
- [x] V5-05 Frontend/adapter API (`report/frontends.py`) + Universal Retro Adapter SDK (`report/retro.py`, §12; GB adapter only so far)
- [ ] V5-06 Install authorized toolchains: done TypeScript 5.9.3, GBDK-2020 4.6.0, Mesen2 2.1.1; pending .NET SDK (Roslyn), cc65, PVSnesLib, Godot 4
- [ ] V5-07 JavaScript/TypeScript frontends (TypeScript compiler API), C# (Roslyn), C++ (Clang JSON AST)
- [ ] V5-08 Game Boy, NES, SNES v2 homebrew adapters with original ROMs (§13–15): Game Boy done (`examples/gb_homebrew`, REQ-72); NES and SNES v2 pending
- [ ] V5-09 Godot (GDScript frontend), Unity, Unreal adapters (§16–18)
- [ ] V5-10 Asset Engine, Fidelity v3 dimensions, acceptance matrix, agents/skills, final table, independent audit

