# Upstream research (2026-12-16)

Gathered by the dependency-researcher subagent from GitHub API/README pages. Facts it marked unverified are flagged; nothing installed from these repos.

| Repo | Commit (2026-12) | License | Lang | What it really is | Roblox target? | Windows | RePort verdict |
|---|---|---|---|---|---|---|---|
| morluto/rea | `156f97d6` (rea-agents 7.1.0) | MIT | TypeScript (Node ^22.23.4 / ^24.22.1) | MCP server + CLI that drives Ghidra/IDA/Hopper/Kuna + static readers (PE/ELF/Mach-O, GB/GBA/NDS/N64/MD ROMs, .NET, IL2CPP, Godot PCK…); `--format json`, evidence bundles (`--evidence_output`) | no | experimental: read-only Ghidra + IDA | optional analysis provider; consume its JSON evidence output |
| laaielichter/Reverseport | `21981146` (1.37.0) | MIT | TypeScript (Node 22.23.4+) | engine detection/decoding + engine-to-engine porting (Godot/Unity/Unreal/three.js); `trace compare` with tolerances/interpolation/lag; `port_visual` PNG diff; built on REA | no | not stated | adopt trace-compare + visual-diff design; no code dep |
| erkamyaman/rea-games | `6d39f4f0` | MIT | JavaScript (Node 22) | record a deterministic web game (inputs, RNG tape, state per step) → rebuild from GAME.md → `verify` exact state + tape use, first-diff path | no | ports played on Windows | adopt GAME.md + tape/verify method |
| WojciechJelen/roblox-dev-kit | `5da82877` | MIT | Shell | macOS toolchain setup (Rokit, Rojo, Wally, StyLua, Selene, luau-lsp, Lune), Studio + Blender MCP registration, Blender→FBX flow (20k tris/mesh, FBX Forward Z / Up Y) | yes | "Windows paths are stubs only" | reuse limits/export settings only |
| Roblox/roblox-studio-agent-plugin | `57d72048` (0.2.3) | MIT | config only | Claude Code plugin pointing at Studio's built-in MCP server | yes | yes | **use**: official Studio MCP |

## Official Roblox Studio MCP
- Enable: Studio → Assistant → … → Settings → MCP Servers (older: Manage MCP Servers) → **Enable Studio as MCP server**. Studio must be signed in with a place open.
- Client config (stdio, Windows): `{"mcpServers": {"Roblox_Studio": {"command": "cmd.exe", "args": ["/c", "%LOCALAPPDATA%\\Roblox\\mcp.bat"]}}}`
- Tools (per docs; set varies by Studio version): `list_roblox_studios` (gives `studio_id` for every call), `execute_luau`, `start_stop_play`, `get_console_output`, `screen_capture`, `user_keyboard_input`, `search_game_tree`, `inspect_instance`, `script_read`, `multi_edit`, `open_place`, `save_place` (never publishes), …
- Policy: `insert_asset`, `upload_image`, `open_cloud_invoke`, `submit_feedback` touch the Roblox account → only with explicit user approval.

## Tool candidates
| Tool | Version | License | Windows asset sha256 (GitHub digest) |
|---|---|---|---|
| Lune | v0.11.2 | MPL-2.0 | `6d57c0be…3790` (lune-0.11.2-windows-x86_64.zip) |
| StyLua | v2.7.0 | MPL-2.0 | `13770877…3c50` (stylua-windows-x86_64.zip) |
| luau-lsp | 1.71.0 | MIT | `161e7906…1693` (luau-lsp-win64.zip) — `luau-lsp analyze --platform=roblox --definitions=@roblox=globalTypes.None.d.luau` type-checks Roblox scripts |
| Blender | 5.2.6 LTS (supported to 2028) or 4.5.18 LTS | GPL-2.0-or-later | from the release `.sha256` file |

## Consequences
- None of REA, ReversePort or REA-Games targets Roblox; they are analysis/verification providers. RePort keeps its own Roblox backend.
- Installed Node is 24.21; REA/ReversePort require ≥ 24.22.1 on Node 24 → Node update needed before running them.
- Not read: REA THIRD_PARTY_NOTICES.md, second half of REA mcp-contracts.md, rea-games STATUS.md, dev-kit rokit.toml, Roblox terms for API dump / Studio MCP.
