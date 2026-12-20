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
| Independent external tests for advertised capabilities | **NOT MET** | 3 external projects (C 2048.c, Python snake, official Godot `2d/pong`), all outside the subsets: UNSUPPORTED with located diagnostics; no third-party code converts unmodified (docs/V1_EXTERNAL_PROJECTS.md) |
| Performance measured | met (pipeline); in-Studio frame time not benchmarked | docs/V1_BENCHMARKS.md |
| Experimental separated | Unity/Unreal EXPERIMENTAL (B-14) | COMPATIBILITY_MATRIX |
| Open audit findings | none above LOW; MEDIUM #1 closed by decision D-V1-01, #2 fixed | V1_FINAL_AUDIT |
| Regressions | 173/173, 0 skipped; acceptance exit 0; verify ok; audit ok | 2026-12-20 |

## Verdict: not ready for 1.0.0 stable
Every verifiable §30 criterion is met except independent external evidence. Declaring 1.0.0 would require reading that
criterion as satisfied by correct rejections, which lowers it. Version stays 1.0.0-rc.2 (not tagged).

What would close it (maintainer choice, not done here):
1. Find third-party projects written within a subset (or a Godot project using only supported node types) and convert
   them unmodified; or
2. Explicitly redefine the advertised scope of 1.0.0 as "games authored for RePort's subsets" and accept the external
   results as conformance of the rejection path; or
3. Extend the subsets (e.g. Godot Area2D/signals) — feature work beyond V1 stabilisation.
