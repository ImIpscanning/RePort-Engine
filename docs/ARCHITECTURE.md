# Architecture

```
authorized source folder (report.manifest.json, report.game.json)
  │  report pipeline <src> <proj>   (= init + resume; every phase checkpointed in <proj>/.report/state.json)
  ▼
validate ─ manifest (core.validate_manifest)
inspect  ─ detect.py (engines, languages, header sniffing PE/ELF/ROM) + registry.select_runtime
         └ rea.py → REA 7.1.0 static evidence (if manifest authorizes "rea")  → output/analysis/*.json + provenance
import   ─ copy to input/ (data only)
transform─ compiler.py: C subset → IR (validated, versioned) → Luau ; Lua → diagnostics
assets   ─ assets.py (hash, dedupe, licence) + blender.py (headless Blender → FBX + .blend, round-trip verified)
build    ─ studio.py: tree = Game + GameConfig + RePortRuntime(common + selected dimension) + Host + Boot
           → Rojo project, Game.rbxlx, Game.rbxl (rojo), typecheck (luau-lsp + Roblox defs)
test     ─ cli.h_test: clang reference vs luau port on the same input trace → equivalence.compare
export   ─ output/ + state.json → export/
```

| Layer | Code | Notes |
|---|---|---|
| Core | report/core.py | project, checkpoints, log, retries, tool lookup (tools/ first) |
| Registry | report/registry.py | adapters + integrations with declared compatibility; recognition ≠ support |
| Analysis | report/rea.py | allowlisted read-only REA commands; evidence validated by sha256 |
| Compiler | report/compiler.py | parser → Typer → IR → LuauGen |
| Assets | report/assets.py, report/blender.py, report/blender_scripts/ | Blender runs fixed scripts only |
| Roblox | report/studio.py, report/studio_mcp.py, runtime/ | official Studio MCP only; account-touching tools refused |
| Fidelity | report/equivalence.py | 5 verdicts, per-field errors, tolerances |

Runtime (Luau): `runtime/common` (GameLoop, Events, State, Entities, Timers, Animation, Camera, Save, Input, Diagnostics, Scene, Resources, Audio, UI), `runtime/2d`, `runtime/2.5d`, `runtime/3d`. Pure modules are tested with the luau CLI; Roblox-bound modules are type-checked against Roblox definitions. Game logic always comes from the port (custom deterministic physics); Physics3D exposes `mode = native` for entities that may use Roblox physics.
