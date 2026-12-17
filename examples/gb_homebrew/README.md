# Case V5-GB: original Game Boy homebrew → native Roblox port

"Lantern Hop" is an original CC0 Game Boy game written for RePort: title screen, a one-screen level with 3 platforms,
4 coins, a patrolling enemy you can stomp, a pit, a door that opens once all coins are taken, a HUD, 3 lives, game over
and win screens. It is a real ROM (`build/lantern.gb`, 32 KB, no mapper) built with GBDK-2020.

**How the port is made.** The game rules live in `game.c`, written in RePort's C subset. GBDK compiles it into the ROM
(through `main.c`, which handles only the joypad, the tilemap and two sprites); RePort compiles the same file to Luau. The
Game Boy adapter (`report/retro.py`) reads the tiles and the level table out of the ROM bytes using the build's symbol
file, and the Roblox host draws them with `runtime/2d/TileScreen.luau` at 160×144, 60 Hz. **The Roblox game contains no
emulator.** Mesen2 runs the ROM only as the reference that the port is compared with.

| Stage | What runs | Result (2026-12-17) | Evidence |
|---|---|---|---|
| ROM | `lcc` (GBDK-2020 4.6.0) builds `main.c` + `game.c` | `lantern.gb`, sha256 `4efbadaf…` (reproducible), header checksum OK | built locally, not committed |
| Adapter | header, symbols, 34 tiles (2bpp), palette, 20×18 level → Asset + Scene IR | UIR validates; the level read from the ROM equals `game.c`'s table | `tests/test_v5.py GameBoyAdapter` |
| Logic | 5 suites, 14 473 steps: ROM in Mesen2 vs (A) clang build of `game.c` and (B) the Luau port | identical on every step, both columns | `evidence/latest.json` |
| Visual | Mesen2's rendered screen vs the Luau compositor fed with the ROM's tiles | 225 screens pixel-identical on 3 suites; 2 suites had no stable screen to judge (reported as insufficient evidence) | `evidence/latest.json` |
| Mutations | 8 edits of the port | 7 detected (5 by logic, 2 only by the visual check); "stomp window" survives, not proven equivalent | `evidence/latest.json` |
| Coverage | llvm-cov of `game.c` under all suites | 85.82 % lines, 86.44 % branches; every missed outcome is explained in the notes | `evidence/latest.json` |
| Pipeline | `report pipeline` (reference = the ROM in Mesen2) | `demonstrated`, 989/989 steps; luau-lsp 0 errors | — |
| Studio | `report playtest`; host checked with Play, keyboard input and screenshots | 989/989 identical, console empty; title and play screens visible and playable | `studio-playtest.json` |

## Reproduce

```powershell
python examples/gb_homebrew/art.py                                    # only if you change the art (writes tiles.h)
cd examples/gb_homebrew; ..\..\tools\gbdk\bin\lcc -Wl-j '-Wm-yn"LANTERNHOP"' -o build\lantern.gb main.c; cd ..\..
python -m report pipeline examples/gb_homebrew output/gb_homebrew     # verdict vs the ROM (needs report setup mesen)
python scripts/gb_evidence.py examples/gb_homebrew                    # suites, visual, mutations, coverage
python -m report playtest output/gb_homebrew                          # Studio open with no place, or --close-open-place
```

The ROM is not committed (`scripts/prepublish_audit.py` refuses ROMs, even our own); build it with the line above.
Rebuilding with the pinned GBDK-2020 4.6.0 gives the same sha256 (`4efbadaf…`, checked 2026-12-17).

Controls in Roblox: A/D or arrows move, Space/W/Up/Z jump (the Game Boy A button), Enter is START.

## What is not covered

- **No audio.** The homebrew has none. Roblox audio would need an asset upload, which RePort never does without approval.
- **Not a general Game Boy translator.** The port needs the homebrew's C source. No SM83 machine code is translated, so a
  ROM without source (any commercial game included) gets header detection and tile extraction at known symbols only.
- **Adapter limits.** Unbanked ROM data only (addresses below 0x8000); DMG only (no GBC palettes or banks). The compositor
  has no scrolling, window layer, 8×16 sprites, flips, BG priority or 10-sprites-per-line limit; this game uses none of them.
- **Studio check scope.** The visual check in Studio is two screenshots; the pixel-level comparison runs on the luau CLI
  with the same compositor module.
