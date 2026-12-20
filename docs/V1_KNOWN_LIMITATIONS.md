# V1 known limitations (1.0.0-rc.2)

Every item is backed by a record in the repository; nothing here is a guess. Per-example limitations from the Studio
sessions are in docs/V1_LIMITATIONS_REPORT.md (generated from `examples/*/studio-playtest.json`).

## Scope of conversion
- **Subsets only.** Each frontend converts a documented subset (docs/LANGUAGE_SUBSETS.md, docs/subsets/). Unmodified
  third-party games written for a terminal, `turtle` or an engine API are outside them: both external projects tried
  (2048.c, MIT; free-python-games snake, Apache-2.0) were rejected with located diagnostics (docs/V1_EXTERNAL_PROJECTS.md).
  A game must be structured as a deterministic `step(inputs)` module with getters, as every example is.
- **Hosts are hand-written.** The game logic and state are generated; the Roblox host script (input mapping, drawing,
  camera, HUD) in each example is hand-written glue (`examples/<case>/host.client.luau`).
- **Unity and Unreal are EXPERIMENTAL.** References run against RePort's own stand-ins (UnityEngine shim on .NET, Unreal
  stub under clang++), not the engines; `.uasset`, `.umap`, Blueprints and binary Unity assets are not converted. The
  editors need accounts and licence acceptance by the user (BLOCKERS B-14).
- **Retro ROMs need their C source.** GB/NES/SNES support covers homebrew whose C source and symbols are available; no CPU
  code is translated and ROMs without source are only recognized. Specific limits: GB DMG unbanked; NES mapper 30/CHR-RAM;
  SNES LoROM mode 1, 8x8 sprites. No audio on any retro case.
- **Binaries.** Own EXEs go through REA/Ghidra evidence and a manual/agent reconstruction to the C subset (examples/exe_case,
  exe_tiles); this is not automatic decompilation.

## Fidelity
- Equivalence is demonstrated for the executed input suites only (frames and mutants listed per case in
  docs/COMPATIBILITY_MATRIX.md), never proven for all inputs.
- Luau numbers are doubles: C integer overflow is not wrapped (exact below 2^53).
- godot_3d: one of six mutants survives (judged plausibly equivalent, not proven).
- SNES visual check uses an 8-step window, weaker than NES's fixed 2-frame lag.

## Roblox Studio
- All 19 examples were played on screen in Studio through the official MCP (2026-12-20); several on-screen actions were
  not exercised in every case (see the limitations report). In-Studio frame time was not benchmarked.
- Restart leak check covered instance counts over 50 restarts (unity_3d); connections and the host VM's Lua heap cannot be
  read from `execute_luau` (docs/V1_RESTART_LEAK.md).
- Studio's Play view once rendered dark for ~15 minutes with no cause identified (B-16, resolved by itself).
- Assets and audio are never uploaded: image/audio ids need the user's approval and account.

## Tooling and platform
- Pipeline memory for external tools (clang, luau, rojo, luau-lsp, dotnet, node) is not measured (docs/V1_BENCHMARKS.md).
- Outside a clone, references need their tools on PATH or installed with `report setup`; without them the verdict is
  `insufficient-evidence` (by design, never `demonstrated`).
- `luau` CLI on Windows cannot open non-ASCII argv paths; RePort works around it (fixed in rc.2, tests/test_unicode_paths.py).
