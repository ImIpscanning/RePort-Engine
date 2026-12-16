# Case A2: own tile game EXE → Roblox (logic + graphics)

An original CC0 game (`game.c` + console driver `main.c`): a 16×12 tile level, 4 coins, a pit, gravity, jumping, and a
software renderer that draws tiles and a sprite into a 128×96 framebuffer. The graphics (palette, 4 tiles, the sprite)
and the level are **data tables compiled into the EXE**. The case exercises the full chain on a stripped binary:

| Stage | What runs | Result (2026-12-16) | Evidence |
|---|---|---|---|
| 1. Input | `build/tiles.exe`, built `clang -O1 -s` (no symbols), sha256 `f591e89f…2008abc` | — | — |
| 2. Pseudocode | REA 7.1.0 + Ghidra 12.2 `decompile-all` | 15 functions; Ghidra missed `collect_coin` and 4 of 7 printf args, recovered from the machine code | `output/exe_tiles_analysis/` (local), ids in `reconstructed/RECONSTRUCTION.md` |
| 3. Clean reconstruction | reconstruction agent, from the EXE only: tables read byte-exact from `.rdata`/`.data` | `reconstructed/game.c` (C subset, assigned names, provenance per item), 5 UNRESOLVED points | `reconstructed/RECONSTRUCTION.md`, `reconstructed/interface.json` |
| 4. Reconstruction vs original EXE | reconstructed C compiled + run on the same inputs as the EXE | identical on every suite (A column) | `evidence/latest.json` |
| 5. Luau | `report pipeline` (C subset → IR → Luau), luau-lsp Roblox type check | 0 errors; identical to the EXE on every suite incl. the framebuffer hash (B column) | `evidence/latest.json` |
| 6. Graphics | `report assets`: recovered tables → indexed PNG sheets | `tile_gfx.png` (4 tiles), `player_sprite.png`; indices round-trip exactly | `output/assets/asset-manifest.json` |
| 7. Roblox Studio | `report playtest`: trace in Play mode; host draws the framebuffer with EditableImage | 638/638 frames identical incl. framebuffer hash; host shows the 8 palette colours | `studio-playtest.json` |

## Reproduce

```powershell
tools\llvm-mingw\bin\clang -O1 -s -o examples\exe_tiles\build\tiles.exe examples\exe_tiles\main.c   # main.c includes game.c
python -m report pipeline examples/exe_tiles output/exe_tiles          # stages 5-6, verdict vs the EXE
python scripts/case_evidence.py examples/exe_tiles                     # stages 4-5 on all suites + mutations + coverage
python -m report playtest output/exe_tiles                             # stage 7 (Studio open on its start page)
```
A rebuild with the same llvm-mingw (`tools.lock.json`) differs from the recorded EXE only in the 4-byte PE header
`TimeDateStamp` (checked: 2 differing bytes, at file offsets 0x80-0x81 = e_lfanew 0x78 + 8), so its sha256 differs while code and
data, and every address in the reconstruction, are the same. Another compiler gives a different binary to which the
reconstruction's addresses do not apply.

## How the clean room was kept, and its limits
`game.c` and `main.c` were moved out of the repository while the reconstruction ran; the agent was told to use only the
EXE and not to search the file system, and its tools were REA/Ghidra, llvm-objdump and a PE reader. This is a procedural
separation on one machine, not an isolation guarantee. The agent did not run the EXE; validation (stage 4) was done
separately afterwards.

## What the evidence does and does not show
* Bounded: identical outputs on the executed suites only (scripted route with all 4 coins, death/respawn, ceiling bumps,
  wall pushes, idle, left+right, held jump, 3 seeded random runs, a 20 000-frame run). Not a proof for all inputs.
* Original-source branch coverage under all suites and the outcomes never taken are listed in `evidence/latest.json`.
* Mutation check: a mutant that no suite tells apart from the EXE marks a constant the inputs do not pin down
  (`evidence/latest.json` → `mutations`); such gaps are kept, not hidden.
* UNRESOLVED (from the binary alone): palette length, palette channel order (the host assumes 0x00RRGGBB, so on-screen
  colours are an adaptation), out-of-range accessor behaviour, int32 wrap analysis, driver behaviour.
