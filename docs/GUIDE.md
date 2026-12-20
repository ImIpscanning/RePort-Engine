# RePort Engine guide (1.0.0-rc.2)

🇪🇸 [Guía en español](GUIDE.es.md). Every command here was run on this project; anything not verified says so.

## 1. Quick install (clone, Windows)
```powershell
git clone https://github.com/ImIpscanning/RePort-Engine
cd RePort-Engine
scripts\setup.ps1
python -m report doctor
```
`setup.ps1` downloads only the URLs pinned in `tools.lock.json` and checks each SHA-256. It never changes your PATH.

## 2. Full install
- `scripts\setup.ps1 -Optional` adds clang, Blender, Node, REA, JDK and Ghidra (about 3 GB).
- On Linux/macOS, use `sh scripts/setup.sh [--optional]`. CI runs the unit tests there, but Studio and the Windows-only references do not run on those systems.
- **Wheel, outside a clone:** `pip install report_engine-1.0.0rc2-py3-none-any.whl`, then `report --version`. Tools and caches go to `~/.report-engine`.
- A reference whose tool is missing yields `insufficient-evidence`, never a pass. This was checked in a venv under a folder whose name has spaces and accents.

## 3. Requirements
- Python ≥ 3.11 and git.
- Windows 10/11 x64 is the primary platform.
- Roblox Studio is needed only for in-Studio tests. See README § Requirements.

## 4. Configuration
- **Tools folder:** `-ToolsDir`, `REPORT_TOOLS_DIR` or `report.local.json` (see `report.local.example.json`).
- **Manifest:** `report.manifest.json` is optional. Its licence fields are metadata only. Running anything from your input needs explicit permissions there, and both default to off:
  - `reference-build` compiles your reference;
  - `exe-oracle` runs your own EXE.
- **Tool states:** `python -m report tools` shows each tool's state (MANAGED, EXTERNAL_VERIFIED, VERSION_MISMATCH, MISSING, CORRUPTED, UNVERIFIED).

## 5. First project
```powershell
python -m report pipeline examples/platformer output/platformer
python -m report status output/platformer
```
Then open `output/platformer/output/place/Game.rbxl` in Studio and press Play (A/D or arrows to move, Space to jump).

## 6. Code conversion
- Your game must be a deterministic module with a step function and getters, written in a supported subset (docs/LANGUAGE_SUBSETS.md, docs/subsets/).
- Add `report.game.json` with at least `{"kind": "2d", "entry": "<file>"}`. Copy a full one, with `host` and `trace`, from `examples/`.
- **Unsupported code:** the pipeline stops at `build` with `entry not transformed`. `output/transform_report.json` then lists every construct to change, with its line and an alternative. docs/V1_EXTERNAL_PROJECTS.md shows two real cases.

## 7. Asset processing
`python -m report assets <project>` handles images, models and audio:
- slices and hashes sprite sheets;
- converts glTF/OBJ/FBX/.blend with Blender;
- converts audio to OGG with ffmpeg.

Nothing is uploaded to Roblox. See docs/AUDIO.md and the asset skills in `.claude/skills`.

## 8. Roblox project generation
`report build` writes a Rojo project (`output/place/default.project.json` plus `src/`) and builds `Game.rbxl` and `Game.rbxlx`. Luau is type-checked with luau-lsp.

The runtime modules come from `runtime/`, chosen by `kind`: 2d, 2.5d or 3d.

## 9. Studio MCP
Only the official Studio MCP is used. Enable it in Studio under Assistant → Settings → MCP Servers → **Enable Studio as MCP server**, then run `python -m report integrations`.

`python -m report playtest <project>` runs the module in Studio. Studio session records are written by `scripts/studio_record.py` from a real session; it rejects black or uniform screenshots.

If Play renders a dark, empty viewport, wait or reopen the place. Never record that as evidence (BLOCKERS B-16).

## 10. Running tests
```powershell
python -m unittest discover -s tests -v
python scripts/acceptance.py            # 18-criterion matrix; --write updates docs/ACCEPTANCE_TESTS.md
python scripts/benchmark.py --runs 5    # docs/V1_BENCHMARKS.md
```
Tests that need an optional tool are skipped, with the reason, when that tool is missing.

## 11. Reading reports
In `<project>/output/`:
- `equivalence_report.json` holds the verdict:
  - `demonstrated` means frame-by-frame identical on the executed inputs only;
  - `insufficient-evidence` means one side did not run.
- `transform_report.json` lists diagnostics.
- `reports/compatibility-report.json` and `reports/fidelity-report.json` hold the compatibility and fidelity reports.

`python -m report dashboard <project> -o output/dashboard.html` renders all of them as one page.

## 12. Troubleshooting
- **`PermissionError` on `Game.rbxl.lock`:** the place is open in Studio. Close it, then rerun with `--force`.
- **`insufficient-evidence`:** the reference's tool (lua, clang, node, dotnet, godot) is not on PATH. Run `report setup <tool>`.
- **`luau failed: Error opening`** on old versions: a non-ASCII path. Fixed in rc.2.
- **`entry not transformed`:** read `output/transform_report.json` (section 6).

## 13. Writing adapters
- Read docs/adapters/godot.md, unity.md and unreal.md, and docs/PIPELINE_CONTRACTS.md.
- An adapter produces a UIR (`report/uir.py`; `uir.validate` must return `[]`) and one Luau Game module.
- Prove it with an evidence script (see `scripts/*_evidence.py`): reference and port on the same inputs, plus mutations that must be detected.
- Never add code that recognizes example names.

## 14. Contributing
See CONTRIBUTING.md, SECURITY.md and CODE_OF_CONDUCT.md. Before a push, run `python scripts/prepublish_audit.py`. Development happens on the single branch `main`.
