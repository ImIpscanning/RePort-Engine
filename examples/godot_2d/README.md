# godot_2d

Original Godot 4 example (CC0-1.0) for the V5 Godot adapter: a Node2D scene with a player script (input actions ->
velocity -> position, jump), three instanced coin scenes that emit `collected(value)` (connected in main.tscn) and
`queue_free()`, a score with a `match`-based phase and a Label HUD. No textures: visuals are Polygon2D nodes.

Measured 2026-12-19 (`python scripts/gd_evidence.py examples/godot_2d --record`, see evidence/latest.json): the original
project running in Godot 4.8 headless vs the generated Luau, 7 suites / 19,630 frames, all `demonstrated` (exact
match on 9 fields per frame), 7/7 source mutations (scripts and .tscn) detected. The generated place builds and passes
the luau-lsp Roblox type check (0 diagnostics). Not yet run in Roblox Studio (no studio-playtest.json).

```
python scripts/gd_evidence.py examples/godot_2d --record
python -m unittest tests.test_godot -v
```
Dimensionality: 2d (Node2D root). The place uses runtime/2d; the game is never converted to 3D.
