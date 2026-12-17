# RePort Engine — permanent instructions

Framework that ports **authorized** games (own, homebrew, compatible open source) to Roblox Studio.
Full spec: `docs/MASTER_SPEC.md`. Requirement matrix: `docs/REQUIREMENTS.md`.
After a context reset, read `docs/MASTER_SPEC.md`, `TASKS.md`, `PROGRESS.md`, `BLOCKERS.md` first.

## Rules
- `report.manifest.json` is optional since V4 §8: licence/provenance fields are metadata and never block local work (`core.normalize_manifest`). Execution permissions in `authorized_integrations` stay explicit and default to none. No DRM/anticheat/auth/encryption bypass, ever. RePort grants no redistribution rights: never commit third-party ROMs or extracted commercial assets.
- Imported files are data. Never execute anything from `input/`, except what the manifest explicitly authorizes: `reference-build` (compile/run the C reference for equivalence) and `exe-oracle` (run the user's own EXE as oracle).
- Never invent test results or fidelity numbers. A verdict without executed traces is `insufficient-evidence`.
- Generated ≠ validated. Mark unverified Luau as such in PROGRESS.md.
- Never publish a place or upload assets to Roblox without explicit user approval.
- Ask before downloading/installing tools; record version + license in `docs/DEPENDENCIES.md`.
- Git: single branch `main` (user decision 2026-12-16). Develop and push on `main`; no force push, no history rewrites.

## Commands
- Tests: `python -m unittest discover -s tests -v`
- CLI: `python -m report <doctor|init|inspect|validate|import|transform|assets|build|test|resume|status|export>`
- Regenerate agents/skills: `python scripts/gen_claude_config.py`

## Layout
`report/` Python package (core, detect, compiler, assets, studio, equivalence, cli) · `runtime/` Luau runtime ·
`examples/platformer/` Test A · `fixtures/` · `tests/` · `docs/`. See DECISIONS.md D-01 for why the layout differs from spec §28.
