# unity_2d — Gem Hop (Unity-style 2D project)

Original example (CC0) for the Unity adapter (`report/unity.py`, docs/adapters/unity.md). **Hand-written, not
created or exported by the Unity Editor**: `ProjectVersion.txt`, the `.unity` scene, the `.prefab`, the `.meta` GUIDs
and the PNGs were written by RePort's authors following Unity's text-serialization format. They have never been opened
in Unity (no editor is installed here), so whether Unity accepts them is NOT_VERIFIED.

Contents: `Assets/Scenes/Main.unity` (orthographic camera, `Player` with SpriteRenderer + BoxCollider2D + kinematic
Rigidbody2D + `PlayerController`, `Ground`, three PrefabInstances of `Assets/Prefabs/Collectible.prefab` with position,
name, `points` and `player` overrides), `Assets/Scripts/PlayerController.cs` (Update, Input.GetAxisRaw/GetButtonDown,
Vector2/Vector3, Mathf.Clamp, private `[SerializeField]` fields), `Assets/Scripts/Collectible.cs` (Start/Update,
Mathf.Sin bobbing, serialized reference to the player's component, SetActive).

```
python scripts/engine_evidence.py examples/unity_2d --record
python -m unittest tests.test_engines -v
```

## Measured (evidence/latest.json, 2026-12-19)
- Scene: 6 GameObjects (3 from prefab instances), dimensionality `2d` from evidence (11 2D components, 0 3D, 1
  orthographic camera). Assets layer: 3 sprites, all `not-converted` (referenced and hashed only).
- Reference: the original scripts + RePort's UnityEngine shim + a reflection driver, compiled by the SDK's csc and run on
  .NET 10.0.16. Port: pre-passed scripts + same shim + direct driver -> csfront -> Luau (773 lines, `luau-analyze`: 0 errors).
- 5 suites, 2,905 frames, 11 probes per frame: all `demonstrated`.
- Mutations: 8/8 detected. Finding: changing a field initializer that the scene serializes (`gravity = -25f` ->
  `-24f`) is an equivalent mutant, because the scene's serialized value overrides it, as in Unity; such mutants were
  replaced by ones in the integration code.
- Coverage: NOT_MEASURED.

## What this does not show
- The shim's semantics are RePort's (fixed 60 Hz frames, 50 Hz FixedUpdate accumulator, raw axes, no physics): this
  verifies the transformation, not Unity's engine behaviour.
- No Roblox host is generated for this case; not run in Roblox Studio (unverified).
