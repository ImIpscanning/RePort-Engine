# V1 — restart leak check (Roblox Studio)

Measured 2026-12-20 in Roblox Studio (official MCP), Play mode, place `output/unity_3d/output/place/Game.rbxl`,
host restart key R (loads a fresh copy of the generated module; see `examples/unity_3d/host.client.luau`).

| Moment | workspace descendants | PlayerGui descendants | game descendants | Instances memory |
|---|---|---|---|---|
| before restarts | 7 | 67 | 5024 | 109.72 MB |
| after 25 × R | 7 | 67 | 5025 | 109.72 MB |
| after 50 × R | 7 | 67 | 5025 | 109.72 MB |

Result: no instance growth across 50 restarts (the +1 between the first two rows did not repeat).

What this does and does not cover:
- Connections: not countable from a script. The host connects `InputBegan` and the GameLoop once at start; `restart()`
  only swaps the module table and connects nothing (code read, `host.client.luau` lines 18-22).
- Timers/Scene/Events/Diagnostics: covered by Luau unit tests (`tests/luau`, `clear`/`reset`/`destroy`), not in Studio.
- Game-logic restarts (game over → new game) in the other examples reset module state and create no instances; their
  on-screen second games are recorded in each `examples/<case>/studio-playtest.json`.
- Lua heap of the host VM is not exposed to `execute_luau` (it runs in its own VM), so heap growth was not measured.
