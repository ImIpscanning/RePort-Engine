# V1 final audit (independent, read-only) — 2026-12-20

Run by a read-only subagent from d42c43d (HEAD moved to 914927e during the run: rc.2 bump and docs only). Findings
re-checked by the main agent where marked. No CRITICAL or HIGH finding.

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | MEDIUM | The `reference-build`/`exe-oracle` permission is checked only in `report/cli.py reference_trace()`; the runners in `equivalence.py`, `godot.py`, `unity.py`, `csfront.py` trust their caller. | **Closed by maintainer decision (DECISIONS D-V1-01).** A guard inside the 13 runners was implemented and then reverted at the user's request (2026-12-20). The single enforcement point stays `cli.reference_trace()`, which refuses without the permission and keeps `entry`/`oracle_exe` inside the project; tests prove the reference and the EXE are never started without it (tests/test_report.py, tests/test_case_a.py mocks the runner to fail if called). Analysis, transformation and export execute no external code. Re-checked: no `scripts/*_evidence.py` reads `input/`. Residual risk: a new caller of a runner must go through `reference_trace()`. |
| 2 | MEDIUM | Studio records (`examples/*/studio-playtest.json`) are attestations from manual MCP sessions; CI cannot re-run them. | **Closed.** Each record now carries `screenshot_sha256` and an explicit `attestation` note; `scripts/acceptance.py` fails `render` when an image no longer matches its recorded hash (test: tests/test_acceptance.py `test_replaced_screenshot_rejected`). The sessions themselves remain manual attestations, stated as such. |
| 3 | LOW | platformer, game3d, lanes25d have no `evidence/latest.json`. | **By design**: these older C cases are outside the 14-case acceptance matrix; their equivalence is checked by `report test` in every pipeline run (`demonstrated`, re-run 2026-12-20) and by unit tests. |
| 4 | LOW | `main` moved during the audit. | Candidate frozen at the commit named in docs/V1_RELEASE_READINESS.md. |
| 5 | INFO | Verified OK: 171 tests pass; acceptance all PASS; versions consistent; safe archive extraction; no `shell=True`; no ROM/EXE tracked. | Main agent re-ran `report verify` (ok: true) and `report audit` (exit 0), which the subagent could not read. |

Not covered by the audit: translation correctness of each frontend beyond tests, uir.py, adapters, runtime Luau,
studio_mcp.py, README/matrix claims vs code. These remain covered only by the test suite and evidence scripts.
