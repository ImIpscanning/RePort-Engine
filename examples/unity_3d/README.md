# unity_3d — Arena (Unity-style 3D project)

Original example (CC0) for the Unity adapter. **Hand-written, not created or exported by the Unity Editor**; never
opened in Unity (NOT_VERIFIED that Unity accepts the files).

Contents: `Assets/Scenes/Arena.unity` (perspective camera, directional light, `Ground` built-in Plane + MeshCollider,
`Player` built-in Cube + kinematic Rigidbody + `Mover`, `Platform` with `Oscillator` and a child `Crate`), materials
`Assets/Materials/*.mat` (Unity YAML; their `_Color` is extracted), `Mover.cs` (FixedUpdate, Vector3.MoveTowards,
ClampMagnitude, Distance, serialized Transform reference), `Oscillator.cs` (serialized Vector3, Mathf.Sin/PI/PingPong,
localPosition under a parent).

```
python scripts/engine_evidence.py examples/unity_3d --record
```

## Measured (evidence/latest.json, 2026-12-19)
- Scene: 6 GameObjects, dimensionality `3d` (12 3D components, 0 2D, 1 perspective camera); parent/child hierarchy
  kept (`Crate` under `Platform`). Assets: built-in Cube/Plane (`not-converted`: map to Roblox primitives) and 3
  materials with extracted colours (`not-converted`).
- Reference .NET 10.0.16 (original scripts + shim + reflection driver) vs csfront Luau (718 lines, `luau-analyze` 0
  errors): 4 suites, 3,200 frames, 11 probes: all `demonstrated`.
- Mutations 7/7 detected (one initializer-only mutant was equivalent because the scene serializes `accel`; replaced).
- Coverage: NOT_MEASURED.

## What this does not show
- Rotations are recorded in the scene layer but the shim's Transform has none; no physics; no Roblox host; not run in
  Roblox Studio (unverified).
