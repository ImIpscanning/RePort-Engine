# V1 final audit (independent, read-only) — 2026-12-20

Run by a read-only subagent from d42c43d (HEAD moved to 914927e during the run: rc.2 bump and docs only). Findings
re-checked by the main agent where marked. No CRITICAL or HIGH finding.

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | MEDIUM | The `reference-build`/`exe-oracle` permission is checked only in `report/cli.py reference_trace()` (lines ~301-336); the runners in `equivalence.py`, `godot.py`, `unity.py`, `csfront.py` trust their caller. | **Open, accepted for rc.2.** The CLI path is correct (checks permission and that `entry`/`oracle_exe` stay inside the project). Re-checked: no `scripts/*_evidence.py` reads `input/`; they run the repository's own examples. Risk applies to future callers. Fix proposed for 1.0.0: one shared guard called inside each runner, plus a refusal test. |
| 2 | MEDIUM | Studio records (`examples/*/studio-playtest.json`) are attestations from manual MCP sessions; CI cannot re-run them. | **Documented.** Recorded by `scripts/studio_record.py` from real sessions (black/uniform screenshots rejected); all screenshot paths exist (audit-checked). Screenshot hashes in records: proposed for 1.0.0. |
| 3 | LOW | platformer, game3d, lanes25d have no `evidence/latest.json`. | **By design**: these older C cases are outside the 14-case acceptance matrix; their equivalence is checked by `report test` in every pipeline run (`demonstrated`, re-run 2026-12-20) and by unit tests. |
| 4 | LOW | `main` moved during the audit. | Candidate frozen at the commit named in docs/V1_RELEASE_READINESS.md. |
| 5 | INFO | Verified OK: 171 tests pass; acceptance all PASS; versions consistent; safe archive extraction; no `shell=True`; no ROM/EXE tracked. | Main agent re-ran `report verify` (ok: true) and `report audit` (exit 0), which the subagent could not read. |

Not covered by the audit: translation correctness of each frontend beyond tests, uir.py, adapters, runtime Luau,
studio_mcp.py, README/matrix claims vs code. These remain covered only by the test suite and evidence scripts.
