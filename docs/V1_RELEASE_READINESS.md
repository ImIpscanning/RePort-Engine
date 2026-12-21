# V1 release readiness — 1.0.0-rc.2

Candidate commit: see `git log` for the commit that adds this file (built artifacts were made from 5ba1206; code is
unchanged since, only docs). Not tagged; tagging needs the maintainer.

| Criterion (MASTER_FINAL_AUTONOMOUS_V1 §30) | State | Evidence |
|---|---|---|
| Zero open CRITICAL / HIGH | met | docs/V1_FINAL_AUDIT.md |
| Compilers stable within subsets; UIR validated | met (tested subsets) | 171 tests; acceptance IR column |
| 18-criterion matrix | 14/14 cases 18/18 | docs/ACCEPTANCE_TESTS.md |
| Stable projects playable in Studio; restarts | 19/19 played on screen; restart where the game has one | docs/V1_LIMITATIONS_REPORT.md |
| Regression tests; CI green | met on 5ba1206 (3 OS × Python 3.11/3.13 + integrations, docs, security) | GitHub Actions |
| Clean install; wheel outside the repo | met (venv, path with spaces and 'ñ') | memoria.md checkpoint c |
| Packages | wheel, sdist, portable zip, SHA256SUMS built locally | output/rc2/dist (gitignored) |
| Independent external tests for advertised capabilities | **NOT MET (partial)** | Lua: 1 external project (tictactoe.lua, MIT) converts unmodified and plays in Studio; equivalence not demonstrated (`reference-build` for third-party code not granted). C, Python, Godot: 3 external projects rejected with located diagnostics. C++, C#, JS/TS: no licence-verified single-file project fits the subset unmodified (searched 2026-12-20). docs/V1_EXTERNAL_PROJECTS.md |
| Performance measured | met (pipeline); in-Studio frame time not benchmarked | docs/V1_BENCHMARKS.md |
| Experimental separated | Unity/Unreal EXPERIMENTAL (B-14) | COMPATIBILITY_MATRIX |
| Open audit findings | none above LOW; MEDIUM #1 closed by decision D-V1-01, #2 fixed | V1_FINAL_AUDIT |
| Regressions | 175/175, 0 skipped; acceptance exit 0; verify ok; audit ok | 2026-12-20 |

## Verdict: not ready for 1.0.0 stable
Every verifiable §30 criterion is met except independent external evidence. Progress on 2026-12-20: the first
third-party project converted unmodified and was played in Studio (Lua), and three general harness bugs it exposed were
fixed. Still missing: (a) demonstrated equivalence on that project — needs the maintainer to grant `reference-build`
for it after reviewing the 83-line file (docs/external/tictactoe/); (b) any external project for C, C++, C#, Python,
JS/TS or GDScript that fits its subset unmodified. Version stays 1.0.0-rc.2 (not tagged).

Options (maintainer choice):
1. Grant `reference-build` for tictactoe.lua so its equivalence can be demonstrated, and keep searching other languages.
2. Explicitly scope 1.0.0 to "games authored for RePort's subsets", with the external results as conformance evidence
   for the rejection path and the one Lua conversion.
3. Extend the subsets (multi-file modules, `Math.random`/`random` via seeded shims, Godot Area2D) — feature work.
