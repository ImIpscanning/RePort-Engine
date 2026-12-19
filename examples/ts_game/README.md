# ts_game — Lantern Maze (TypeScript, CC0)

Original example for the V5 TypeScript frontend (docs/subsets/typescript.md): a top-down maze with enums (numeric and
string), interfaces, a discriminated union (`Pickup`), a generic `Pool<T>` with a constraint, classes
with parameter properties, a Map, an own LCG and a phase state machine (Title/Play/Caught/Won). Left/right turn on
press, jump walks forward while held. `game.ts` is the source; the host (`host.client.luau`) is hand-written glue.

Measured 2026-12-17 (`scripts/js_evidence.py examples/ts_game --record`, evidence/latest.json):
- reference: node v24.24.0 running game.ts transpiled by TypeScript 5.9.3 `transpileModule` (ES2022); port:
  generated Luau under the luau CLI
- 8 suites (4 scripted/pattern, 4 random), 33,256 frames, 14 fields per frame: all `demonstrated` (frame-exact)
- source mutations detected: 8/8 (incl. reordering `enum Dir`)
- line coverage (V8 block coverage, lines of the transpiled JS): 173/175 (98.86%); unreached: the out-of-bounds
  branch of wall() (the maze is closed) and end() outside the Play phase
- report.game.json trace: 752 scripted frames, a route found by BFS over gem orders; it collects every gem and
  reaches Phase.Won at frame 678 (tests/test_js.py checks the trace, the Won phase and a fuel-drain mutation)
- generated module: 0 luau-analyze errors in its own (non-strict) mode; no Luau type annotations are emitted

Not done: Roblox Studio playtest of this case (no studio-playtest.json).
