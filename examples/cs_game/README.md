# cs_game — Gem Courier (C#)

Original example (CC0) for the V5 C# frontend (docs/subsets/csharp.md). `Game.cs` is a small deterministic side-view
game: a state machine (`GameState` Ready/Playing/Dying/GameOver), entities with virtual `Update` (`Entity` ->
`Player`/`Gem`/`Patrol`/`Spark`, through the `IUpdatable` interface), value-type geometry (`Vec2`, `Box` structs with
an overloaded `+`), events (`World.Collected`/`World.Hurt`) wired to a `Scoreboard` (combo multiplier, a
`Dictionary` of stats), gem waves, falling sparks from an own `uint` LCG, and a HUD built with string interpolation.

```
python scripts/cs_evidence.py examples/cs_game --record    # .NET vs generated Luau, mutations, coverage
python -m unittest tests.test_cs -v
```

## Measured (evidence/latest.json, 2026-12-17)
- Reference: Game.cs compiled by the SDK's csc (SDK 10.0.405) and run on .NET 10.0.16; port: generated Luau under
  the `luau` CLI. 17 fields compared per frame (position, speed, score, combo, lives, state, wave, entity counts,
  jumps, distance, hits, LCG state as a fraction, HUD length).
- 8 suites, 30,920 frames: all `demonstrated` (exact match on every field of every frame).
- Source mutations: 10/10 detected (gravity, truncating tile division, LCG constants and shift, combo window, spawn
  rate, struct field vs whole-struct reset, wave value, combo reset, patrol bounce). A first candidate ("hit while
  dying") was an equivalent mutant (that guard is unreachable: hazards only hurt in the Playing state) and was
  replaced.
- Statement coverage of Game.cs (Roslyn instrumentation of every statement in a block/switch section, all suites):
  95/95 statements. Expression-bodied members are not counted separately.
- `report.game.json` trace (400 scripted frames) is `demonstrated` in tests/test_cs.py, and a one-constant LCG
  mutation is `incompatible`.
- The generated module type-checks with `luau-analyze` (default mode): 0 errors.

## Not verified
- Not run inside Roblox Studio yet: `host.client.luau` (pooled markers for gems/patrols/sparks over `Renderer2D`,
  HUD label, keyboard input) is unverified; there is no studio-playtest.json for this case.
