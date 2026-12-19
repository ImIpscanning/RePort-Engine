# js_game — Comet Courier (JavaScript, CC0)

Original example for the V5 JavaScript frontend (docs/subsets/javascript.md): a side-view platformer with a state
machine (TITLE/PLAY/DEAD/GAME OVER), classes with inheritance, an event emitter, a Map, closures, a xorshift32 PRNG
(`<<`, `>>>`, `^` with JS ToInt32/ToUint32 semantics) and a template-literal HUD. `game.js` is the source; the host
(`host.client.luau`) is hand-written glue. No DOM, timers or Math.random.

Measured 2026-12-17 (`scripts/js_evidence.py examples/js_game --record`, evidence/latest.json):
- reference: node v24.24.0 running game.js; port: generated Luau under the luau CLI
- 9 suites (5 scripted/pattern, 4 random), 34,244 frames, 14 fields per frame: all `demonstrated` (frame-exact)
- source mutations detected: 8/8
- line coverage of game.js on the reference side (node V8 block coverage): 167/167 lines (100%); one-line accessor
  functions count as executed when defined, so star_x/drone_x bodies are not proven executed by the traces
- report.game.json trace: 442 scripted input frames (tests/test_js.py checks it and a GRAVITY mutation)
- generated module: 0 luau-analyze errors in its own (non-strict) mode

Not done: Roblox Studio playtest of this case (no studio-playtest.json).

```
python scripts/js_evidence.py examples/js_game --record
python -m unittest tests.test_js -v
```
