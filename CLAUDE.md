# RePort Engine — permanent instructions

Framework that ports **authorized** games (own, homebrew, compatible open source) to Roblox Studio.
Full spec: `docs/MASTER_SPEC.md`. Requirement matrix: `docs/REQUIREMENTS.md`.
After a context reset, read `docs/MASTER_SPEC.md`, `TASKS.md`, `PROGRESS.md`, `BLOCKERS.md` first.

## Rules
- Every input needs `report.manifest.json` (validated by `report/core.py:validate_manifest`). No DRM/anticheat/auth/encryption bypass, ever.
- Imported files are data. Never execute anything from `input/`, except what the manifest explicitly authorizes: `reference-build` (compile/run the C reference for equivalence) and `exe-oracle` (run the user's own EXE as oracle).
- Never invent test results or fidelity numbers. A verdict without executed traces is `insufficient-evidence`.
- Generated ≠ validated. Mark unverified Luau as such in PROGRESS.md.
- Never publish a place or upload assets to Roblox without explicit user approval.
- Ask before downloading/installing tools; record version + license in `docs/DEPENDENCIES.md`.

## Commands
- Tests: `python -m unittest discover -s tests -v`
- CLI: `python -m report <doctor|init|inspect|validate|import|transform|assets|build|test|resume|status|export>`
- Regenerate agents/skills: `python scripts/gen_claude_config.py`

## Layout
`report/` Python package (core, detect, compiler, assets, studio, equivalence, cli) · `runtime/` Luau runtime ·
`examples/platformer/` Test A · `fixtures/` · `tests/` · `docs/`. See DECISIONS.md D-01 for why the layout differs from spec §28.
