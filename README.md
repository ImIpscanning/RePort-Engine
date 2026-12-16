# RePort Engine

Ports **authorized** games to Roblox Studio: detect → transform (C subset → IR → Luau) → assets → Rojo project + `Game.rbxlx` → equivalence test.
Status per requirement: `docs/REQUIREMENTS.md`. Open problems: `BLOCKERS.md`.

## Install
Python 3.11+ and (optional) Pillow. Optional tools are found in `tools/` first, then PATH: rojo, luau, luau-analyze, clang/gcc, blender. Versions and checksums: docs/DEPENDENCIES.md.

## Use
```
python -m report doctor
python -m report init output/platformer --source examples/platformer
python -m report resume output/platformer
python -m report status output/platformer
```
Every source folder needs `report.manifest.json` (see `examples/platformer`). To build a place it also needs `report.game.json`.
Open `output/platformer/output/place/Game.rbxlx` in Roblox Studio and press Play (A/D or arrows to move, Space to jump).

## Test
```
python -m unittest discover -s tests -v
```
