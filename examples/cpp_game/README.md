# cpp_game — Gem Courier

Original example (CC0) for the V5 C++ frontend (`report/cppfront.py`, subset in `docs/subsets/cpp.md`). A 2D
platformer in one C++17 file: a small math library (`mathx`: `Vec2` with operators, `floordiv`, function templates
`approach`/`sign`), an entity system (`Entity` base with pure virtual `kind()`, virtual `update()`/`points()`;
`Gem`, `Bat`, `Crawler` stored by value in `std::vector`s and updated through `Entity&` by the function template
`tick_all`), a state machine (`enum class State`: Title, Playing, Dying, Won, GameOver), an unsigned 32-bit LCG,
single-precision camera smoothing, and a deterministic `step(left, right, jump)` with `get_*` accessors.

```
python scripts/cpp_evidence.py examples/cpp_game --record
python -m report pipeline examples/cpp_game output/cpp_game     # once ".cpp" is in report/frontends.py
```

## Measured (evidence/latest.json, 2026-12-17)
- Reference: the original `game.cpp`, unchanged, `#include`d by a trace harness and built with clang++ 23.1.8
  (llvm-mingw, real libc++) using `-O0 -ffp-contract=off` plus signed-overflow / divide-by-zero / float-cast UB
  sanitizers and libc++ hardening, all trapping. Port: generated Luau under the `luau` CLI.
- 8 suites (4 scripted, 4 random), 23,133 frames, 15 traced fields each: all `demonstrated` (identical every frame).
  Two random suites reach the exit (Won state, level rebuild); pit-loop reaches Game Over and the restart.
- Mutations of the C++ source detected: 8/10. Survivors, not proven equivalent: the stomp window 48 -> 40 (no
  first-contact penetration between 40 and 48 on these inputs) and the `floordiv` negative correction (every divided
  coordinate is >= 0 here, so floor and truncation agree).
- Coverage of `game.cpp` (llvm-cov source-based, same inputs): lines 247/277 (89.17 %), branches 144/168 (85.71 %),
  functions 75 %. The missed functions are host-only helpers (`solid_at`, `gem_x`, `enemy_x`, ...) that the traces do
  not call, plus the unused `Vec2::operator-`.
- `report.game.json` holds a 400-frame scripted trace used by `report test` and tests/test_cpp.py.
- Type check: `luau-analyze` on the generated module reports 0 errors.

## Not done / not verified
- Not run in Roblox Studio: `host.client.luau` (Renderer2D tiles, gem/enemy markers, HUD) is written but no Studio
  playtest was performed. Generated != validated for the host glue.
- The 3D project requested by V5 §7 is not done.
