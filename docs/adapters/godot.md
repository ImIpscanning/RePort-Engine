# Godot adapter (report/godot.py), V5 §18-20

Converts an authorized Godot 4 project (text scenes) into UIR v3 scene/assets/gameplay/behavior layers and one
self-contained Luau game module. Scripts go through the GDScript frontend (docs/subsets/gdscript.md). Project files are
parsed as data; nothing is executed except by the equivalence reference (below), which needs `reference-build`.

## Entry points
- `godot.adapt(project_dir, scene=None, actions=None) -> {uir, luau, scripts, scene, dimensionality, actions, diagnostics}`
- `godot.transform_project(input_dir, out_dir, cfg) -> report` writes `<entry stem>.luau` (the game module; entry is
  `project.godot`, so `project.luau`), `godot/<script>.luau` (each script standalone, for review) and
  `godot.uir.json`. Raises `ResourceError` if `cfg["kind"]` differs from the scene's dimensionality.
- `equivalence.run_gd_trace(module, trace)`: reference side. `module` = project.godot (scene mode) or a .gd file
  (script mode).

## Game module
`Game.step(a, b, c)` presses the configured actions (`report.game.json` "actions", one per input column) and runs
one frame: every `_physics_process` in tree order, delete queue, every `_process`, delete queue (Godot's main-loop
order, verified against Godot). Other members: `Game.set_action(name, down)`, `Game.frame()`, `Game.scene` (the scene
data: nodes with name, type, parent index, script, script-visible props and `visual` presentation data),
`Game.nodes[i]` (live nodes), `Game.global_position(i)`, `Game.alive(i)`, and any public method of the root script
(`Game.get_x()` calls `root:get_x()`); trace getters are root-script methods.

Instancing follows Godot: member initializers and `_init`, then .tscn property overrides (exported members), scene
`[connection]`s, then `_ready` children first with `@onready` initializers just before each `_ready`.

## Scene features
| Feature | Status |
|---|---|
| project.godot (name, main scene, `[input]` actions with key bindings) | parsed |
| .tscn nodes, hierarchy, `ExtResource`/`SubResource`, instanced sub-scenes (incl. property overrides) | parsed |
| Node2D position/rotation/scale, Node3D `transform` origin | script-visible |
| Node3D rotated/scaled basis | kept for rendering (`visual.basis`), script-visible rotation/scale start at identity (warning) |
| `[connection]` | connected before `_ready`; deferred/bound connections and missing target methods are errors |
| Polygon2D / ColorRect | rect + color for the host |
| Label | text, synced by the host to a HUD |
| MeshInstance3D with Box/Sphere/Cylinder/Capsule/Plane/Quad/Prism mesh + StandardMaterial3D albedo | Part size + color (assets `converted-locally`) |
| Camera2D / Camera3D (fov, basis), lights | UIR cameras/lights; host places the camera |
| CollisionShape2D/3D shapes | UIR colliders (data only, not simulated) |
| Textures, audio, mesh/scene files, animations, tilesets, sprite frames (ext_resource) | assets `not-converted` (sha256 recorded) |
| Physics bodies, areas, timers, AnimationPlayer, audio players, TileMap, particles, UI layout | warning: behaviour not ported, kept as a plain node with its transform |
| Embedded (built-in) scripts | error |

Asset status is `converted-locally` only for what the generated scene data actually contains (primitive mesh sizes,
material albedo colors); nothing is marked `imported-in-roblox`.

## Dimensionality (never 2D -> 3D)
Root node in the Node3D family -> 3d; Node2D/Control family -> 2d; a plain `Node` root is 3d only if the scene holds
Node3D-family nodes. A 2D scene is never upgraded: `transform_project` refuses `kind: "3d"` for it, and the place uses
runtime/2d (single XY plane, fixed side camera, studY = -gameY). 3D: Godot and Roblox are both Y-up right-handed with
-Z forward, so axes are kept and metres become studs through runtime/3d `Coords` (1 stud = 0.28 m).

## Reference (equivalence)
`run_headless` copies the project to a scratch folder (Godot writes `.godot/` caches there, never into the source
tree), redirects Godot's user data (APPDATA/LOCALAPPDATA/HOME/XDG_*) to `output/godot-home`, and runs a harness
SceneTree script with `--headless --fixed-fps 60`. Scene mode uses Godot's real main loop: the harness's MainLoop
`_physics_process` (which Godot calls before the nodes' physics pass) records the previous frame and presses the
actions for the next one. Any `SCRIPT ERROR` in the reference aborts the comparison. Godot itself is pinned at
`tools/godot/Godot_v4.8-stable_win64_console.exe`.

## Measured (2026-12-19, scripts/gd_evidence.py, evidence/latest.json in each example)
| Case | Suites | Frames | Verdict | Mutants detected |
|---|---|---|---|---|
| examples/godot_2d | 7 | 19,630 | all demonstrated (exact) | 7/7 |
| examples/godot_3d | 6 | 18,420 | all demonstrated (exact, float32 bit for bit) | 5/6 (one plausibly equivalent mutant, see notes) |

Both generated places build locally (studio.build + rojo) and pass the Roblox-aware type check (luau-lsp, 0
diagnostics). Not run inside Roblox Studio: no playtest evidence yet. GDScript line coverage is not measured (no tool).

## Limitations
- Only the scene graph and scripts within the GDScript subset are ported; engine subsystems (physics, animation,
  audio, tilemaps, UI layout, shaders) are diagnosed, not emulated.
- Global transforms are translation-only (errors under rotated/scaled ancestors).
- Main scene given as `uid://` is not resolved (pass `scene` / trace `scene` explicitly).
- One scene per game module; no run-time scene changes or instancing.
