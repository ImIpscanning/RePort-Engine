# python_game

Original example (CC0) for the V5 python frontend. See `evidence/latest.json` (reference interpreter vs generated Luau), `studio-playtest.json` (Roblox Studio) and docs/LANGUAGE_SUBSETS.md.

```
python -m report pipeline examples/python_game output/python_game
python scripts/dyn_evidence.py examples/python_game --record
python -m report playtest output/python_game --close-open-place
```
