<p align="center"><img src=".claude-plugin/icon.png" width="120" alt="RePort Engine icon"></p>

# RePort Engine

**Port games you own or are authorized to port into native, editable Roblox Studio projects, and prove the port behaves like the original.**

> 🇪🇸 [Leer en español](README.es.md) · Status: **v1.0.0** — stable for games written within RePort's documented subsets ([scope](docs/V1_RELEASE_READINESS.md)); unmodified third-party games are mostly outside them. Unity and Unreal adapters are experimental: see [what is verified](#status-what-is-verified-and-what-is-not).

RePort Engine is a Python framework and Claude Code plugin. It turns authorized game sources (C code, your own EXE, homebrew, engine projects, models and sprites) into a Rojo project and a `Game.rbxl`/`.rbxlx` with readable Luau code. It also runs the original and the port side by side on the same inputs and compares them frame by frame. A port is called equivalent only after that comparison has actually run.

**What it will not do:** bypass DRM, anti-cheat, licence checks, authentication or protective encryption; fetch private code; run files from a project's `input/` unless the manifest explicitly authorizes building/running your reference (`reference-build`) or your own EXE oracle (`exe-oracle`); present a ROM running in an emulator as a port; publish or upload anything to Roblox without your explicit approval. Every input needs a `report.manifest.json` declaring ownership or authorization.

## Architecture

```mermaid
flowchart LR
  A["Authorized source<br/>report.manifest.json<br/>report.game.json"] --> V[validate]
  V --> I["inspect<br/>detect.py · registry<br/>REA evidence"]
  I --> M[import]
  M --> T["transform<br/>C subset → IR → Luau"]
  T --> S["assets<br/>hash · sprites<br/>Blender → FBX"]
  S --> B["build<br/>runtime 2D/2.5D/3D + host<br/>Rojo → Game.rbxl · luau-lsp"]
  B --> E["test<br/>reference (C build or own EXE)<br/>vs Luau port, frame by frame"]
  E --> X[export]
  R[("REA + Ghidra<br/>decompile own EXE")] -. pseudocode .-> C["clean-room reconstruction<br/>(C subset, with provenance)"] -.-> T
  B -. optional .-> ST["Roblox Studio<br/>(official MCP)"]
```

Every phase is checkpointed (`<project>/.report/state.json`), so `report resume` continues where a run stopped. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/PIPELINE_CONTRACTS.md](docs/PIPELINE_CONTRACTS.md).

## Features

| Area | What exists |
|---|---|
| Compiler | C subset → versioned IR → Luau with explicit C semantics (truncating division, int conditions, globals). Python (CPython `ast`) and Lua 5.1–5.4 (own parser) subsets → Universal IR v3 → Luau, with each language difference rewritten or reported. [Subsets](docs/LANGUAGE_SUBSETS.md) |
| Runtimes | Luau `common` (GameLoop, Events, State, Entities, Timers, Animation, Camera, Save, Input, Scene, Resources, Diagnostics, Audio, UI) plus `2d`, `2.5d` and `3d` modules, chosen automatically. A 2D game is never turned into 3D. |
| Equivalence | Reference vs port on identical input traces. Verdicts: demonstrated / approximate / known-differences / incompatible / insufficient-evidence. Mutation tests show the checks can fail. |
| Own EXE (Case A) | REA + Ghidra decompile your binary → clean-room reconstruction in the C subset → Luau, verified against the **EXE itself** as the oracle. |
| Assets | Hashing, dedupe, licences, sprite slicing; headless Blender converts glTF/OBJ/FBX/.blend to FBX + .blend, then re-imports to verify size, hierarchy, bones and animation. |
| Roblox | Rojo project, `Game.rbxl` + `Game.rbxlx`, Roblox-aware type check (luau-lsp + Roblox definitions), official Studio MCP client. |
| Tooling | One-command installer with pinned versions and SHA-256 checks, doctor, dashboard, benchmark, audits. |
| Claude Code | Plugin with 27 agents, 32 skills, a session hook and the Studio MCP server. |

## Status: what is verified and what is not

Verified means an automated test or a recorded command ran and passed on **2026-12-16, Windows 10 x64, Python 3.14** (full table: [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)).

| | Status |
|---|---|
| C subset → Luau, 3 example games (2D 397 frames, 2.5D 346, 3D 920) **demonstrated** equivalent | ✅ verified |
| Case A: own EXE decompiled (Ghidra 12.2 via REA 7.1.0), reconstructed clean-room, **demonstrated** vs the EXE on 30,000 random frames; mutations detected | ✅ verified |
| Blender: 6 model cases (static, multi-object, textured, rig, animation, collision) converted and re-import verified | ✅ verified |
| Places build with Rojo and **0** Roblox type diagnostics | ✅ verified |
| Clean install from a fresh clone (all 12 pinned tools), full suite on a minimal PATH | ✅ verified (Windows) |
| Claude Code plugin validates and installs (`claude plugin validate/install`) | ✅ verified |
| Running the 2D, 2.5D and 3D places **inside Roblox Studio** (Play mode, keyboard input, no console errors) through the official MCP | ✅ 2026-12-16, recorded in `examples/*/studio-playtest.json` |
| `report playtest`: the trace runs inside Studio (Play mode) and is compared with the reference; platformer, exe_case, exe_tiles identical | ✅ 2026-12-16 |
| Full chain on a stripped EXE with logic and graphics (`examples/exe_tiles`): pseudocode → clean reconstruction → validated vs the EXE → Luau → PNG assets → Studio | ✅ bounded to the executed inputs (`evidence/latest.json`) |
| SNES: header detection; uncompressed 2/4/8bpp tiles + BGR555 palettes → PNG | ✅ (original fixtures) |
| Python and Lua subsets → Luau: original games (`examples/python_game`, `examples/lua_game`) identical to CPython / Lua 5.4.9 on 35 760 / 41 132 frames, and 370 / 400 frames in Studio; playable hosts | ✅ bounded to the documented subsets and executed inputs |
| Game Boy homebrew → native Roblox port: original game (`examples/gb_homebrew`) identical to its ROM (run in Mesen2 for comparison only) on 14 473 steps and 225 screens, 989 frames in Studio; playable host | ✅ this case; DMG, homebrew with C source, no audio |
| C++, C#, JavaScript, TypeScript, Godot, Unity, Unreal, Game Boy, NES | ⛔ detected only; V5 work not started |
| SNES: 65C816/SPC700 analysis, reconstruction, Luau, running a SNES game in Studio | ⛔ not implemented, so there is no SNES port |
| Studio model import, comparison of the on-screen Roblox image with a reference | ⛔ not yet |
| Inventory, profile, compatibility, fidelity and playability reports (`report scan`, written on export) | ✅ logic fidelity from traces; other dimensions reported as NOT_TESTED |
| Homebrew ROM end to end (Case B) | ⛔ not started |
| Linux / macOS | ⚠️ unit tests run in CI (ubuntu-latest, macos-latest); Studio, Blender, Godot and the retro references only on Windows |
| C++, C#, JS/TS, Python, GDScript frontends; Unity/Unreal/Godot importers | ❌ recognized only, not converted |

## Requirements

- Python ≥ 3.11 and git.
- Windows 10/11 x64 is the primary platform. Linux x64 and macOS are tested by CI (GitHub Actions: unit tests on ubuntu-latest and macos-latest, Python 3.11 and 3.13); Studio, Blender, Godot and the retro references were only run on Windows.
- Optional: Roblox Studio (Windows/macOS) for in-Studio testing.
- Disk space: about 60 MB for the required tools. Everything (`-Optional`: Blender, clang, Node, REA, JDK, Ghidra) needs about 3 GB.

## Installation

```powershell
git clone https://github.com/ImIpscanning/RePort-Engine
cd RePort-Engine
scripts\setup.ps1              # required tools (luau, rojo, luau-lsp, Roblox types)
scripts\setup.ps1 -Optional    # + clang, Blender, Node, REA, JDK 25, Ghidra, upstream references
python scripts/doctor.py
```
Linux/macOS: `sh scripts/setup.sh [--optional]`.

- The installer creates `.venv`, downloads **only** the URLs pinned in [`tools.lock.json`](tools.lock.json) and checks each SHA-256. REA's npm tree is installed with `npm ci` from `locks/rea/package-lock.json` (sha512 per package); the two reference repositories are pinned by git commit. It never runs downloaded install scripts and never changes your PATH.
- To use another tools folder, pass `-ToolsDir D:\report-tools`, or set `REPORT_TOOLS_DIR`, or add `report.local.json` (see `report.local.example.json`).
- To install specific tools: `python -m report setup blender ghidra`. To check for newer upstream versions: `python scripts/update-tools.py` (read-only).

## Claude Code

**As a plugin** (agents, skills, hook and the Studio MCP server, without copying files):
```
/plugin marketplace add ImIpscanning/RePort-Engine
/plugin install report-engine@report-engine-marketplace
```
When installed as a plugin, tools go to `~/.report-engine/tools`. Run `report setup` from Claude to install them.

**In a clone**, open the folder in Claude Code: `.claude/agents`, `.claude/skills`, `.claude/settings.json` (test hook) and `.mcp.json` load automatically. The generator for agents and skills is `scripts/gen_claude_config.py`.

## REA integration

`report/rea.py` runs REA (pinned 7.1.0 via `npm ci` from a committed lockfile, portable Node, no shell) with an allowlist:
- static commands: `inspect-artifact`, `inspect-pe-imports`, `audit-release-exposure`;
- `decompile-all` and `analyze` through the pinned Ghidra + JDK;
- `doctor`, `evidence-import`, `--version` for diagnostics.

Evidence is accepted only if its SHA-256 matches the analysed file. Decompiled pseudocode is evidence, not source. A reconstruction step turns it into the C subset, and the result is verified against the binary. See [`examples/exe_case`](examples/exe_case) and its [RECONSTRUCTION.md](examples/exe_case/reconstructed/RECONSTRUCTION.md). A manifest must authorize `rea`, and `exe-oracle` to let RePort run your executable as the reference.

## Roblox Studio integration

Only the **official** Studio MCP server is used (`.mcp.json` → `%LOCALAPPDATA%\Roblox\mcp.bat`). To enable it:
1. In Roblox Studio (signed in), open a place.
2. Open Assistant → … → Settings → MCP Servers.
3. Turn on **Enable Studio as MCP server**.

`python -m report integrations` then reports the live state. The Python client only calls an allowlist of local tools (play, console, screenshot, inspect, open/save); `.claude/settings.json` denies the upload/cloud tools to Claude agents too. The plugin's MCP entry is Windows-only. On macOS, set `REPORT_STUDIO_MCP` to the launcher (not verified by us).

## Usage

```powershell
python -m report pipeline examples/platformer output/platformer   # validate → … → export, resumable
python -m report status output/platformer
python -m report dashboard output/platformer -o output/dashboard.html
```
Open `output/platformer/output/place/Game.rbxl` in Studio (A/D or arrows to move, Space to jump).

To port your own game:
1. Create a folder with your code. `report.manifest.json` is optional: licence fields are metadata only, but running anything from the input (`reference-build`, `exe-oracle`) needs an explicit permission there.
2. Add `report.game.json` (`kind`, `entry`, `host`, `trace`). Copy one from `examples/`.
3. Run `report pipeline`.

## CLI commands

`doctor` · `setup [tools] [--optional]` · `tools` · `capabilities` · `integrations` · `compatibility [project]` · `agents` · `pipeline <src> <proj>` · `init` · `validate` · `inspect` · `import` · `transform` · `assets` · `build` · `test` · `resume` · `status` · `diagnostics` · `export` · `dashboard` · `verify` · `audit`
(`python -m report <cmd> -h`; in the plugin, `report <cmd>`).

## Compatibility and limitations

See [docs/COMPATIBILITY_MATRIX.md](docs/COMPATIBILITY_MATRIX.md) and [docs/INTEGRATION_MATRIX.md](docs/INTEGRATION_MATRIX.md). Main limits today:
- Only the C subset is transformed.
- Luau numbers are doubles, so C int overflow is not wrapped.
- Roblox gameplay physics is used only by opt-in.
- Meshes over 20k triangles are flagged.
- Audio is inventoried, not converted.
- In Studio, playtests are driven through Claude with the official MCP; there is no automated `report playtest` yet. SNES ROMs are recognized from their header only.
- The wheel (`pip install .`) contains the CLI package only; the Luau runtime and the tool lock live in the repository, so use a clone.

## Examples (original, CC0)

| Example | Shows |
|---|---|
| [`examples/platformer`](examples/platformer) | 2D port, C → Luau, Rojo, equivalence |
| [`examples/lanes25d`](examples/lanes25d) | 2.5D lanes runtime |
| [`examples/game3d`](examples/game3d) | 3D runtime, studs conversion |
| [`examples/exe_case`](examples/exe_case) | own EXE → REA/Ghidra → reconstruction → EXE oracle |
| [`fixtures/models`](fixtures/models) | Blender conversion cases |

Bring your own authorized games separately. Never commit games, ROMs or assets you cannot redistribute.

## Development

- `python -m report verify` runs all suites (Python 57, Luau 55).
- `python -m report audit` checks docs and registry consistency.
- `python scripts/prepublish_audit.py` scans for secrets, personal paths and binaries/ROMs.
- `python scripts/benchmark.py` measures performance. About 1.3 s per example end to end and under 1 MiB of Python memory on a 12-thread Windows PC; most of that time is the Rojo build plus the type check.

CI ([`.github/workflows`](.github/workflows)) runs on GitHub; Linux/macOS results are in the Actions tab. Studio tests are never run or simulated in CI.

## Roadmap

1. Automated Studio playtests and visual comparison.
2. Case B: homebrew ROM.
3. GAME.md behaviour specs (REA-Games method).
4. Verify Linux and macOS through CI.
5. Additional frontends (C++ via clang AST, C#, JS/TS).
6. Engine importers.
7. Audio conversion.

Details: [ROADMAP.md](ROADMAP.md), [TASKS.md](TASKS.md), [CHANGELOG.md](CHANGELOG.md).

## Contributing, security, licence

[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Code: **MIT** ([LICENSE](LICENSE)). External tools keep their own licences and are downloaded, not redistributed: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Credits

Built on ideas and tools from REA (morluto), ReversePort, rea-games, roblox-dev-kit, Rojo, Luau, luau-lsp, Blender, Ghidra (NSA), Eclipse Temurin and Roblox Studio's official MCP. See [ATTRIBUTIONS.md](ATTRIBUTIONS.md).
