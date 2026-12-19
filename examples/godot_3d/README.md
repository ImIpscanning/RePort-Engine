# godot_3d

Original Godot 4 example (CC0-1.0) for the V5 Godot adapter: a Node3D scene with a moving platform
(`Vector3.move_toward` ping-pong, `arrived` signal connected in code), a player ball (input -> acceleration,
normalized input, lerp damping, speed cap, rides the platform), primitive meshes with StandardMaterial3D colors, a
rotated Camera3D and a light.

Measured 2026-12-19 (`python scripts/gd_evidence.py examples/godot_3d --record`, see evidence/latest.json): the original
project running in Godot 4.8 headless vs the generated Luau, 6 suites / 18,420 frames, all `demonstrated` (float32
vector math matches bit for bit on 10 fields per frame), 5/6 mutations detected (the survivor is documented in
evidence-suites.json). The generated place builds and passes the luau-lsp Roblox type check (0 diagnostics). Not yet
run in Roblox Studio (no studio-playtest.json).

```
python scripts/gd_evidence.py examples/godot_3d --record
```
Dimensionality: 3d (Node3D root). Axes kept (both Y-up, -Z forward), metres -> studs via runtime/3d Coords.
