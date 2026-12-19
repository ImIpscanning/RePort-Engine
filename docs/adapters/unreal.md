# Unreal Engine adapter (report/unreal.py) — V5 §17

Status: implemented for a documented subset; tested on one hand-written example (examples/unreal_project) that was
never built with Unreal Build Tool or opened in the editor. No promise to transform arbitrary Blueprints, plugins or
advanced rendering features.

## What is read (never executed)
| Input | Handling |
|---|---|
| `*.uproject` (JSON) | EngineAssociation, Modules, Plugins (enabled plugins: warning, need a specific adaptation) |
| `Config/*.ini` | Unreal ini dialect: sections, `+ - . !` array ops, repeated keys, struct values `(K=V,...)`; legacy `AxisMappings`/`ActionMappings` and `GameMapsSettings`. Enhanced Input (assets in .uasset): warning |
| `Source/**/*.Build.cs` | dependency module names (regex over the file; never compiled) |
| `Source/**/*.h, *.cpp` | gameplay C++ -> report/cppfront.py |
| `*.uasset`, `*.umap` | binary: detected, package tag 0x9E2A83C1 checked, reported `not-converted` with the reason; never parsed. `BP_`/`WBP_`/`ABP_` names: error "Blueprints are not supported" |

Dimensionality: `3d`, or `2d` when Paper2D is a dependency/plugin (evidence; never upgraded).

## C++ gameplay subset
Pre-pass (line-preserving, so diagnostics keep their lines): removes `UCLASS/USTRUCT/UENUM/UPROPERTY/UFUNCTION/UMETA/
UPARAM(...)` (balanced, multi-line), `GENERATED_BODY()`, `<MODULE>_API`, `#pragma once`, engine includes
(`CoreMinimal.h`, `GameFramework/Actor.h`, `GameFramework/Pawn.h`, `Components/InputComponent.h`, ...), `*.generated.h`
and project headers (concatenated, headers first); reads `BindAxis("Name", this, &Class::Method)` and
`BindAction("Name", IE_Pressed|IE_Released, this, &Class::Method)` from `SetupPlayerInputComponent`, then removes that
function (it takes a `UInputComponent*`; pointers are outside the C++ subset); rewrites `Super::` to the declared base
class; spells `FVector::ZeroVector/OneVector/UpVector/ForwardVector/RightVector` as constructor calls.

Stub (`UE_STUB`, RePort's semantics): `int32/uint32/uint8/int16/uint16`, `PI`, `FVector` (double components as in UE5;
default constructor zero-initializes, unlike UE), `+ - * / += -= *=`, Size, SizeSquared, Size2D, Dist, DistSquared,
DotProduct; `FMath` Clamp/Min/Max/Abs (float, double, int32 overloads; mixed types are ambiguous, as with UE's
templates), Sin/Cos (float versions are `(float)sin((double)x)`; UE uses `sinf`), Sqrt, Lerp, FloorToInt, RoundToInt,
IsNearlyZero; `AActor` (PrimaryActorTick.bCanEverTick, virtual BeginPlay/Tick, Get/SetActorLocation,
AddActorWorldOffset), `APawn`. Everything else is the cppfront C++ subset (docs/subsets/cpp.md): no raw pointers, no
`new`, no strings, no TArray (use C arrays), no lambdas/delegates.

Driver: levels are binary, so the actors to spawn come from `report.game.json` (`actors: [{class, name, location,
possessed}]`). Boot sets each location then calls BeginPlay in list order. Each `Step(left, right, action)`: for the
possessed pawn, every bound axis gets the sum of `Scale` over its mapped keys (A/Left = left, D/Right = right,
SpaceBar/W/Up/Enter = action) every frame, bound actions fire on the press (or release) edge; then `Tick(1/60)` for
each actor with `bCanEverTick`. Probes: `<Actor>.location.x|y|z` or `<Actor>.<public member or Method()>[.X]`.

Reference = the same combined translation unit built by clang++ (real libc++, UB sanitizers trapping); port = cppfront
Luau. This verifies the transformation against RePort's stub, not Unreal's engine.

## Diagnostics
clang/cppfront errors map back to the source file and line; lines that use known Unreal APIs outside the stub
(UE_LOG, TEXT/FString/FName, TArray/TMap, CreateDefaultSubobject, GetWorld, SpawnActor, Cast, NewObject, components,
FRotator/FQuat, timers, overlap delegates, UGameplayStatics, FMath::RandRange, ...) get the reason appended.
Unknown quoted includes are errors. Other `Bind*` calls: warning.

## BLOCKED (needs the Unreal Editor/Engine, not installed and not to be installed here)
- Reading .uasset/.umap content (levels, Blueprint graphs, Blueprint default values of UPROPERTYs, meshes, materials,
  textures, animations, sounds): undocumented binary formats; the supported route is exporting from the editor (FBX,
  glTF, USD, Datasmith) which needs the editor.
- Building the example with Unreal Build Tool / checking it against real engine behaviour.

## Not done / limitations
- No Roblox host is generated and nothing ran in Roblox Studio (unverified).
- No components (UStaticMeshComponent etc.), physics, collision events, rotations, timers, spawning at runtime,
  GameMode/PlayerController classes; only legacy input mappings; one possessed pawn.
- UPROPERTY values edited in the editor live in .uasset files and are not seen: only C++ defaults are used.
- Coverage not measured for engine cases.
