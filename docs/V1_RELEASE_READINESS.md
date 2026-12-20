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
| Independent external tests for advertised capabilities | **partial** | 2 external projects run; both outside subsets (docs/V1_EXTERNAL_PROJECTS.md); no external project converts unmodified |
| Performance measured | met (pipeline); in-Studio frame time not benchmarked | docs/V1_BENCHMARKS.md |
| Experimental separated | Unity/Unreal EXPERIMENTAL (B-14) | COMPATIBILITY_MATRIX |
| Open MEDIUM risks | 2 (permission guard placement; Studio attestations) | V1_FINAL_AUDIT |

Assessment: READY_FOR_RELEASE_CANDIDATE. Not READY_FOR_STABLE: no external project converts without manual adaptation,
and the MEDIUM permission-guard item should be closed before 1.0.0.
