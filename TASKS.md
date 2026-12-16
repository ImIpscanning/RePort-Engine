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
- [ ] V4-05 Automated `report playtest` via a read-only state contract (B-12)
- [ ] V4-06 Host layer for exe_case so it is playable
- [ ] V4-07 Per-function evidence ids/addresses in the inventory for reconstructed code (§6)
- [ ] V4-08 Visual fidelity: screen_capture vs reference render (§19)
- [ ] V4-09 65C816 analysis adapter (B-11)
