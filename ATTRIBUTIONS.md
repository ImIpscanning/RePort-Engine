# Attributions

Ideas and design reused (no code copied):

- **REA** — morluto/rea (MIT), commit 156f97d6 / rea-agents 7.1.0. RePort consumes REA's canonical Evidence JSON
  (`evidence_format` 2) and its CLI; evidence/provenance model follows REA's.
- **ReversePort** — laaielichter/Reverseport (MIT), commit 21981146 (v1.37.0). `report/equivalence.py` (per-field
  tolerances, first divergence) was written independently before ReversePort was evaluated; its `trace compare`
  (lag/interpolation) and `port_visual` PNG diff are the reference design for planned extensions.
- **rea-games** — erkamyaman/rea-games (MIT), commit 6d39f4f0. Its record → specify (GAME.md) → rebuild → verify
  loop matches the trace checks RePort already used; GAME.md behaviour specs are adopted for the examples.
- **roblox-dev-kit** — WojciechJelen/roblox-dev-kit (MIT), commit 5da82877. Roblox mesh limit (20k triangles) and FBX
  axis settings (forward −Z, up Y) used in `report/blender_scripts/convert.py`.
- **Roblox Studio MCP** — official server shipped with Roblox Studio; protocol usage per roblox-studio-agent-plugin docs.

All example games, models and fixtures in this repository are original works by RePort Engine contributors (CC0 for
example content, MIT for code).
