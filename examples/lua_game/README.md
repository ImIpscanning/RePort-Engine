# lua_game

Original example (CC0) for the V5 lua frontend. See `evidence/latest.json` (reference interpreter vs generated Luau), `studio-playtest.json` (Roblox Studio) and docs/LANGUAGE_SUBSETS.md.

```
python -m report pipeline examples/lua_game output/lua_game
python scripts/dyn_evidence.py examples/lua_game --record
python -m report playtest output/lua_game --close-open-place
```
