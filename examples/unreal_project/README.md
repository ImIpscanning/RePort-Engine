# unreal_project — RunnerDemo (Unreal-style C++ project)

Original example (CC0) for the Unreal adapter (`report/unreal.py`, docs/adapters/unreal.md). **Hand-written, not
created by the Unreal Editor**: `RunnerDemo.uproject`, `Config/*.ini`, `Source/RunnerDemo/*` were written by RePort's
authors and have never been built with Unreal Build Tool (no editor/engine installed here: NOT_VERIFIED).
`Content/Maps/Main.umap` is a placeholder containing only the text "not a real map", to exercise the binary
not-converted path.

Gameplay: `ARunnerPawn` (UCLASS/UPROPERTY/UFUNCTION macros, BeginPlay/Tick, legacy BindAxis/BindAction input, FVector,
FMath, coins with a combo) and `AFloatingMarker` (FMath::Sin float). Actors to spawn are listed in `report.game.json`
because levels are binary.

```
python scripts/engine_evidence.py examples/unreal_project --record
```

## Measured (evidence/latest.json, 2026-12-19)
- `.uproject`, 2 ini files (GameDefaultMap, 4 axis + 1 action mappings), Build.cs deps (Core, CoreUObject, Engine,
  InputCore) parsed. `Main.umap`: detected, no package tag, reported `not-converted`, never parsed.
- Reference: the combined translation unit (RePort's engine stub + pre-passed sources + driver) built by clang++
  (`-std=c++17 -O0`, UB sanitizers trapping) and run; port: cppfront Luau (509 lines, `luau-analyze` 0 errors).
- 4 suites, 2,601 frames, 10 probes: all `demonstrated`. Mutations 8/8 detected. Coverage: NOT_MEASURED.
- Found while building: the first run differed by one float ulp on one frame (`sinf` from libm vs Luau's double sin
  rounded to float). The stub's float `FMath::Sin/Cos` is now `(float)sin((double)x)`; real Unreal calls `sinf`.

## What this does not show
- Unreal engine behaviour (tick groups, movement components, physics, Blueprint defaults stored in .uasset): the stub's
  semantics are RePort's. No Roblox host; not run in Roblox Studio (unverified).
