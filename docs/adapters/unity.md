# Unity adapter (report/unity.py) — V5 §16

Status: implemented for a documented subset; tested on two hand-written example projects (examples/unity_2d,
examples/unity_3d), which were never opened in the Unity Editor. Full Unity API compatibility is **not** claimed.

## What is read (never executed)
| Input | Handling |
|---|---|
| `ProjectSettings/ProjectVersion.txt` | `m_EditorVersion` (metadata) |
| `ProjectSettings/EditorSettings.asset` | `m_DefaultBehaviorMode` (2D/3D fallback evidence only) |
| `Assets/**/*.meta` | `guid:` -> asset path |
| `*.unity`, `*.prefab`, `*.mat` | own tolerant parser for Unity YAML: `--- !u!<classID> &<fileID> [stripped]` documents, block mappings/sequences (Unity's same-indent `- ` style), flow maps/lists, quoted scalars, wrapped plain scalars, 32-hex GUIDs kept as strings |
| PrefabInstance | expanded in place (recursive, depth <= 8): objects get ids `<instance>:<prefabFileID>`, `m_Modifications` applied (dotted property paths, `objectReference`), `m_TransformParent`, stripped documents aliased. Not applied (warning): `Array.data[i]` overrides, removed components |

## UIR layers
- scene: one scene record with `dimensionality`, a synthetic root, one node per GameObject (local transform position /
  rotation quaternion / scale, name, active, tag, component list, Roblox counterparts), cameras (orthographic /
  perspective), lights, colliders (2D and 3D).
- gameplay: one entity per GameObject; components with their kind (`script:<Class>` for MonoBehaviours) and serialized
  fields; controls of the injected input.
- assets: sprites/textures (pixels-per-unit from the .meta), meshes (built-in Cube/Sphere/Plane/... as `builtin:*`),
  materials (`_Color` etc. extracted from the .mat), audio clips, animator controllers. Status is `not-converted`
  for all of them: no converter runs in this adapter. Nothing is reported as imported into Roblox.
- behavior: the scene trace and the step model.

## 2D vs 3D
Counted from components: 2D = SpriteRenderer, Rigidbody2D, *Collider2D, Tilemap(Renderer), SpriteShapeRenderer;
3D = MeshRenderer/MeshFilter/SkinnedMeshRenderer, Rigidbody, 3D colliders, CharacterController, Terrain. Only one kind
-> that kind. Mixed -> `3d` only if 3D components outnumber 2D ones and there is no orthographic camera, else `2d`.
No component evidence -> camera projection, then the project default, then `2d`. A 2D scene is never upgraded to 3D.

## Scripts (MonoBehaviour subset)
The user's C# is compiled with `SHIM_CS`, RePort's source-level UnityEngine subset, plus a generated driver:
- `MonoBehaviour : Behaviour : Component` (`gameObject`, `transform`, `enabled`, `name`, `tag`, `CompareTag`),
  `GameObject` (`name`, `tag`, `activeSelf`, `activeInHierarchy`, `SetActive`), `Transform` (`localPosition`,
  `position` through the parent chain, `localScale`, `parent`, `Translate`).
- `Vector2`, `Vector3` (fields, constructors, zero/one/up/..., magnitude, sqrMagnitude, normalized, + - * /, Dot,
  Distance, Lerp, MoveTowards, Scale, ClampMagnitude), `Mathf` (PI, Sin, Cos, Sqrt, Abs, Min, Max, Sign (1 for 0),
  Clamp, Clamp01, Lerp, MoveTowards, Floor/Ceil/Round(+ToInt), Repeat, PingPong), `Time` (deltaTime, fixedDeltaTime,
  time, frameCount), `Input` (GetAxisRaw Horizontal/Vertical, GetButton/Down/Up for Jump/Fire1/Submit, GetKey/Down/Up
  for arrows, A/D/W/Space), `Debug.Log(string)`, `KeyCode`, inspector attributes (SerializeField, Header, Range,
  Tooltip, Space, HideInInspector, RequireComponent, DisallowMultipleComponent).
- Input is injected: `Step(left, right, action)`; Horizontal = right - left, Vertical = action, Jump/Fire1/Submit and
  Space/Up/W = action.

Lifecycle (driver, deterministic): load = construct components (field initializers), assign serialized values, then
per GameObject in scene order `Awake` + `OnEnable` (if enabled) for active objects. Each `Step`: pending Awake/Start
(Start before the first update of that component, only when enabled and active in hierarchy), then `FixedUpdate` on a
50 Hz accumulator in integer 1/300 s units (a 60 Hz frame adds 5, a fixed step consumes 6; `Time.deltaTime` =
fixedDeltaTime inside), then `Update` and `LateUpdate` with deltaTime = 1/60, then `Time.frameCount/time` advance.
Object order is scene file order (Unity's is unspecified).

Serialized fields: values come from the scene/prefab (prefab overrides applied), typed by Roslyn's symbol table: float
(`2.5f`), double, integer types, bool (0/1), string, enums, Vector2/Vector3 maps, and references by fileID to a
GameObject, Transform or MonoBehaviour of the field's type. Asset references and other types are left at their
initializer with a warning.

Reference vs port: the reference compiles the **original** scripts with a reflection driver (private lifecycle methods
and private `[SerializeField]` fields are reached by name, as Unity does). The port applies a line-preserving pre-pass
(lifecycle methods and serialized/probed fields made `public`, inspector attributes removed: csfront rejects
System.Attribute subclasses) and a direct-call driver, then report/csfront.py -> Luau. Equivalence therefore covers the
pre-pass too, but only against RePort's shim semantics, not Unity's engine.

## Diagnostics (errors carry file and line)
- C# compiler errors map back to the script file/line; when the line uses a known UnityEngine API outside the shim
  (GetComponent, Find*, Instantiate, Destroy, coroutines, Quaternion/rotation, Rigidbody/Physics, Random, SceneManager,
  PlayerPrefs, Resources, AudioSource, Animator, Camera, mouse/touch input, ...) the reason is appended.
- Declared callbacks the driver never calls (OnDisable, OnDestroy, OnTrigger*/OnCollision* (2D/3D), OnGUI, OnMouse*,
  ...) are errors, not silent divergences. Coroutines are rejected by csfront (`yield`).
- Dynamic Rigidbody/Rigidbody2D: warning (the shim does not simulate physics). Scripts on rotated objects: warning.

## Unity -> Roblox correspondence (used by the runtimes; not all implemented)
| Unity | Roblox |
|---|---|
| GameObject / Transform | Instance (Model/Folder/Part) / CFrame |
| RectTransform, Canvas | GuiObject Position/Size, ScreenGui |
| SpriteRenderer (2D) | runtime/2d Renderer2D sprite (stays 2D) |
| MeshFilter + MeshRenderer, built-in Cube/Sphere/Plane | Part / MeshPart, Color/Material |
| Camera | Workspace.CurrentCamera |
| Light (directional / point / spot) | Lighting / PointLight / SpotLight |
| Rigidbody, 3D colliders | unanchored Part, CanCollide |
| Rigidbody2D, 2D colliders | runtime/2d Collision2D (no Roblox 2D physics) |
| MonoBehaviour | generated Luau module driven by the lifecycle step |
| AudioSource, Animator | Sound, AnimationController/Animator (not converted) |
| Coordinates | Unity left-handed Y-up metres vs Roblox right-handed Y-up studs: conversion belongs to the host (not done) |

## BLOCKED (needs the Unity Editor, not installed and not to be installed here)
- Verifying that the example projects open/play in Unity, and comparing against Unity's real engine behaviour.
- Binary-serialized scenes/assets, imported model data (FBX internals), AnimationClips, Shader Graph, addressables,
  asset bundles: the supported route is exporting through the editor (e.g. FBX/glTF), which needs Unity.

## Not done / limitations
- No Roblox host is generated for Unity cases and nothing ran in Roblox Studio (unverified).
- No coroutine lowering, no physics, no rotation in the script shim, no runtime instantiation/destruction, no
  GetComponent, GetAxis is unsmoothed (= GetAxisRaw), Awake/OnEnable of objects activated later run at the next frame
  start (Unity runs them inside SetActive).
- Asset conversion is not wired (everything `not-converted`); multi-scene projects build one scene at a time.
- Coverage of scripts is not measured for engine cases.
