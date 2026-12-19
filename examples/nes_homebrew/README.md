# Case V5-NES: original NES homebrew → native Roblox port

"Ember Run" is an original CC0 NES game written for RePort: a title screen, three rooms 32×28 tiles in size, platforms,
coins, a patrolling enemy you can stomp, pits, a flag that ends the run, a HUD (score, lives, coins), 3 lives, game over
and win screens. It is a real iNES ROM (`build/ember.nes`, mapper 30, 32 KB PRG, CHR-RAM) built with GBDK-2020's NES
target (`-mmos6502:nes`).

**How the port is made.** The game rules and what goes on screen live in `game.c`, written in RePort's C subset. GBDK
compiles it into the ROM through `main.c`, which handles only the pad, the nametable, the attribute table and two
sprites. RePort compiles the same file to Luau. The NES adapter (`report/retro.py`) reads the tiles, both palettes and
the room and attribute tables out of the ROM bytes, using the build's `.noi` symbol file. The Roblox host draws them with
`runtime/2d/TileScreen.composePal` at 256×240, 60 Hz. **The Roblox game contains no emulator.** Mesen2 runs the ROM only
as the reference that the port is compared with.

| Stage | What runs | Result (2026-12-17) | Evidence |
|---|---|---|---|
| ROM | `lcc -mmos6502:nes` (GBDK-2020 4.6.0) builds `main.c` + `game.c` | `ember.nes`, sha256 `84b30b36…` | built locally, not committed |
| Adapter | iNES header, symbols, 40 tiles, BG and sprite palettes, rooms and attributes → Asset + Scene IR | UIR validates; tiles equal `art.py`; rooms equal `game.c`'s table | `tests/test_v5.py NesAdapter` |
| Logic | 4 suites, 12 847 steps: ROM in Mesen2 vs (A) clang build of `game.c` and (B) the Luau port | identical on every step, both columns | `evidence/latest.json` |
| Visual | Mesen2's rendered screen vs the Luau compositor fed with the ROM's tiles and palettes | 336 screens identical (colour indices map one-to-one onto Mesen's RGB) | `evidence/latest.json` |
| Mutations | 10 edits of the port | 10 detected: 6 by logic, 4 (palette, flip, walk frame, HUD) only by the visual check | `evidence/latest.json` |
| Coverage | llvm-cov of `game.c` under all suites, render functions included | 94.65 % lines, 97.31 % branches | `evidence/latest.json` |
| Pipeline | `report pipeline` (reference = the ROM in Mesen2) | `demonstrated`, 1847/1847 steps | — |
| Studio | `report playtest` + Play with keyboard input and screenshots | 1847/1847 identical, console empty; title and room 0 visible and playable | `studio-playtest.json` |

## Declared display lag

The ROM shows the state of step *n − 2* when step *n* ends: its NMI uploads the previous frame's buffers. This lag was
measured, not tuned. Lags 0, 1 and 3 failed, and lag 2 matched all 28 stable screens of the first run. It is declared
as `screen_lag: 2` in `evidence-suites.json` and is a fixed offset, not a tolerance. Only screens where the step counter
advanced exactly once per frame are judged; the rest (room redraws) are listed as skipped.

## Reproduce

```powershell
python examples/nes_homebrew/art.py                     # only if you change the art (writes tiles.h)
python examples/nes_homebrew/rooms.py                   # only if you change the rooms (rewrites the tables in game.c)
cd examples/nes_homebrew; ..\..\tools\gbdk\bin\lcc -mmos6502:nes -Wl-j -o build\ember.nes main.c; cd ..\..
python -m report pipeline examples/nes_homebrew output/nes_homebrew
python scripts/gb_evidence.py examples/nes_homebrew      # suites, visual, mutations, coverage
python -m report playtest output/nes_homebrew
```

Controls in Roblox: A/D or arrows move, Space/W/Up/Z jump (the NES A button), Enter is START.

## Bugs found while building the reference

Each was a real defect in the ROM side, not the port, and was fixed in the source:

- The attribute table was written in GBDK's packed layout instead of the hardware layout.
- Sprites sat one line low (`DEVICE_SPRITE_PX_OFFSET_Y` was missing).
- The 6502 ran one step every two frames until the HUD was redrawn only on change.
- The enemy could walk off the left edge, because C truncates negative division.
- The stomp window was smaller than the fall speed.
- A room-1 platform was out of jump reach.

## What is not covered

- **No audio.** The homebrew has none.
- **Not a general NES translator.** The port needs the homebrew's C source; no 6502 code is translated. A ROM without
  source gets header detection only.
- **Adapter limits.** The layout GBDK-2020 produces (mapper 30, CHR-RAM, tiles in 2bpp GB layout converted at load) is
  the only one tested. The compositor has no scrolling, 8×16 sprites or 8-sprites-per-line limit; this game uses none of
  them. Display colours for 2C02 indices are RePort's choice; the check compares indices, not RGB.
- **Studio check scope.** Two screenshots and a short keyboard run. The pixel comparison runs on the luau CLI with the
  same compositor module.
