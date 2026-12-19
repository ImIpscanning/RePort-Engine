# Case V5-SNES: original SNES homebrew → native Roblox port

"Orb Warden" is an original CC0 SNES game written for RePort. It has:

- a title menu with a cursor (START / HARD);
- a walled arena with 6 orbs to collect;
- two bouncing enemies, faster in HARD mode;
- 3 lives with blinking invulnerability after a hit;
- a HUD (score, lives, orbs left, mode);
- win and game-over screens;
- a starfield on a second background layer.

It is a real LoROM image (`build/orbwarden.sfc`, 256 KB) built with PVSnesLib 4.8.0. PVSnesLib needs GNU make, which is
not installed here, so `build.py` runs the same tool chain step by step instead: 816-tcc → 816-opt → constify →
wla-65816 → wlalink.

**How the port is made.** The game rules and what goes on screen live in `game.c`, written in RePort's C subset.
PVSnesLib compiles it into the ROM through `main.c`, which handles only the pad, the BG1 map, DMA and three sprites.
RePort compiles the same file to Luau. The SNES adapter (`report/retro.py`) reads three things out of the ROM bytes,
using the WLA `.sym` file:

- the 4bpp tiles;
- the 256-colour CGRAM, as BGR555 words;
- the arena table.

The Roblox host draws them with `runtime/2d/TileScreen.composeLayers` (BG2 under BG1, sprites on top) at 256×224, 60 Hz.
**The Roblox game contains no emulator.** Mesen2 runs the ROM only as the reference that the port is compared with.

| Stage | What runs | Result (2026-12-17) | Evidence |
|---|---|---|---|
| ROM | `build.py` (PVSnesLib 4.8.0) | `orbwarden.sfc`, sha256 `d185fd6c…`, reproducible | built locally, not committed |
| Adapter | header, symbols, 42 tiles (4bpp), CGRAM, 32×26 arena → Asset + Scene IR | UIR validates; tiles equal `art.py`; CGRAM equals `art.cgram()`; arena equals `game.c` | `tests/test_v5.py SnesAdapter` |
| Logic | 4 suites, 10 685 steps: ROM in Mesen2 vs (A) clang build of `game.c` and (B) the Luau port | identical on every step, both columns | `evidence/latest.json` |
| Visual | Mesen2's rendered screen vs the Luau compositor fed with the ROM's tiles and CGRAM | 282 screens identical within the window rule below | `evidence/latest.json` |
| Mutations | 11 edits of the port | 10 detected (6 by logic, 4 only by the visual check); "enemy flip ignored" survives as an equivalent mutant: the enemy tile is mirror-symmetric | `evidence/latest.json` |
| Coverage | llvm-cov of `game.c` under all suites, render functions included | 94.09 % lines, 95.45 % branches | `evidence/latest.json` |
| Pipeline | `report pipeline` (reference = the ROM in Mesen2) | `demonstrated`, 1685/1685 steps | — |
| Studio | `report playtest` + Play with keyboard input and screenshots | 1685/1685 identical, console empty; title and arena visible and playable | `studio-playtest.json` |

The route suite takes the menu, collects all six orbs (paths found by BFS over the arena) and wins. It then starts
HARD mode from the menu, takes three hits, reaches game over and returns to the title.

## The visual check, and what is weaker than on NES

- **Frame geometry.** Mesen's SNES frame is 256×239. BG line *y* appears at row *y + 6*, and line 0 is never displayed.
  The check therefore compares port lines 1–223 with Mesen rows 7–229.
- **Colours.** Each port pixel is a CGRAM index. It is turned into that index's BGR555 word from the ROM. Words and
  Mesen RGB values must map one-to-one over every judged screen.
- **Timing (weaker, stated plainly).** The screen Mesen hands to the Lua `endFrame` callback is not synchronized with
  the game's step counter for SNES. The matching step was measured to vary from 0 to 6 steps back, while the ROM ran
  exactly one step per frame. A fixed lag (as on NES) passed only 5 of 13 screens, so it was not used. Instead a screen
  counts as matching when it equals the port's picture at one of the last 8 steps **exactly** (`screen_lag: "window:8"`).
  Every pixel must still agree.
- **Skipped screens.** Screens taken while BG1 is being rebuilt (about 17 frames) are skipped and listed.
- **Art change.** The player sprite was made asymmetric so that its flip is visible and testable.

## Reproduce

```powershell
python examples/snes_homebrew/art.py                     # only if you change the art (writes gfx.h)
python examples/snes_homebrew/build.py                   # build/orbwarden.sfc + .sym (needs report setup pvsneslib)
python -m report pipeline examples/snes_homebrew output/snes_homebrew
python scripts/gb_evidence.py examples/snes_homebrew      # suites, visual, mutations, coverage
python -m report playtest output/snes_homebrew
```

Controls in Roblox: WASD or arrows move, Space/Z is the A button, Enter is START.

## What is not covered

- **No audio.** The homebrew has none, and SPC700 audio is not handled.
- **Not a general SNES translator.** The port needs the homebrew's C source; no 65816 code is translated. A ROM without
  source gets header detection only.
- **Adapter limits.** Only this layout is tested: LoROM, mode 1, 8×8 tiles and sprites, no scrolling, no HDMA, no mode 7,
  no colour math.
- **Studio check scope.** Two screenshots and a short keyboard run. The pixel comparison runs on the luau CLI with the
  same compositor module.
