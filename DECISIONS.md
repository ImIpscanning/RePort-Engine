# Decisions

- **D-01 Layout.** Spec §28 lists ~40 folders. Code lives in one Python package `report/` (core, detect, compiler, assets, studio, equivalence, cli) plus `runtime/` Luau. Empty placeholder folders were not created: a folder appears when it has real code. Mapping: core/* → `report/core.py`, core/scanner → `report/detect.py`, compiler/* → `report/compiler.py`, studio-builder + integrations/rojo → `report/studio.py`, equivalence → `report/equivalence.py`, assets/converters+sprites → `report/assets.py`.
- **D-02 Stdlib only.** Python 3.14 stdlib + Pillow (already installed). No pytest (unittest instead) so nothing had to be downloaded.
- **D-03 .rbxlx written directly.** Rojo is not installed; the XML place format is written by `studio.rbxlx` so a place exists anyway. `rojo build` is used automatically when present for `.rbxl`.
- **D-04 Adapter registry minimal.** `core.ADAPTERS` exists; until there is a second transformer per language, dispatch by file extension in `cli.h_transform` is simpler.
- **D-05 Test A logic in C.** The platformer core is written in the supported C subset so the real pipeline (C → IR → Luau) carries the game logic; the Luau host only does input/render.
- **D-06 Equivalence never assumed.** `report test` runs the reference via gcc/clang and the port via the `luau` CLI; if either is missing the verdict is `insufficient-evidence`.
- **D-07 Not using `roblox-mcp`.** The MCP server available in this session is a third-party executor/remote-spy tool, not the official Roblox Studio MCP named in the spec; it is not used.
- **D-09 Tools are project-local.** luau, Rojo and llvm-mingw live in `tools/` (git-ignored) instead of the user PATH, so versions are pinned per checkout and nothing system-wide changes.
- **D-10 Test A fixture corrected.** The first trace never jumped onto the platform: max jump height (~1008 units) was below the platform (1024). Platform moved from tile row 8 to 9 and the input script now covers jump, landing, pickup, pit, respawn and wall.
- **D-08 Test verdict is checkpointed.** Re-run with `report test <proj> --force` after installing tools.
- **D-11 tools/ on D:.** C: ran out of space while extracting Blender; tools/ became a junction to a second drive; since v0.1 the location is configurable (REPORT_TOOLS_DIR or report.local.json), so no path is hard-coded.
- **D-12 Blender 5.2.6 LTS** (supported to 2028) instead of 4.5. Blender runs headless with --factory-startup and only our fixed scripts; each model gets its own process and timeout.
- **D-13 Conversion is verified by re-import.** blender.convert re-imports its own FBX and compares size (scaled), mesh hierarchy, bones, animation range and triangle count. This caught a real bug (glTF bone-shape helper exported as a mesh).
- **D-14 Portable Node for REA.** REA needs Node ≥ 24.22.1; system Node is 24.21. A portable Node 24.24.0 lives in tools/node and is only put on PATH for REA child processes. A pre-existing user REA install and GHIDRA_INSTALL_DIR are left untouched and ignored.
- **D-15 REA static only, allowlisted.** Only read-only commands that need no provider; evidence must match the artifact's sha256.
- **D-16 Studio MCP client in Python.** report/studio_mcp.py speaks stdio JSON-RPC to the official StudioMCP so the pipeline can test in Studio without depending on this chat session; account/cloud tools are refused in code.
- **D-17 luau-lsp exit code ignored.** It exits 0 with errors; studio.typecheck counts diagnostic lines (proved by planted-error tests).
- **D-18 V2 skills mapped, not duplicated.** V2 skill names that duplicate existing skills are mapped in docs/AGENT_REGISTRY.md; skills without an implementation behind them were not written.
