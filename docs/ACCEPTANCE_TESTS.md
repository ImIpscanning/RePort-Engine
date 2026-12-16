# Acceptance tests (V2 §20) — 2026-12-16

Run everything: `python -m report verify` (Python suites incl. Blender and REA, plus Luau runtime suite).

| V2 §20 item | Status | Test / evidence |
|---|---|---|
| REA via real interfaces | VERIFIED | `tests/test_rea.py`, `tests/test_case_a.py` (Ghidra decompilation) |
| ReversePort evaluated/integrated | PARTIAL | evaluated; design only |
| REA-Games evaluated/integrated | PARTIAL | evaluated; method adopted, no GAME.md yet |
| Agents and skills functional | PARTIAL | 4 agents did real work; plugin install verified (docs/AGENT_REGISTRY.md) |
| Official MCP connected | PARTIAL | server reached; needs Studio setting (B-04) |
| 2D / 2.5D / 3D runtime executed in Studio | BLOCKED | B-04 |
| Blender automated | VERIFIED | `tests/test_blender.py` 8/8 |
| Models converted | VERIFIED | 6 model cases, round-trip verified |
| Graphic resources imported in Studio | BLOCKED | B-04 |
| Compiler validated | VERIFIED | `Compiler.*`, `LanguageEquivalence` |
| IR validated | VERIFIED (function-level) | `Compiler.test_ir_valid` |
| Own EXE end to end | VERIFIED (outside Studio) | `tests/test_case_a.py`, pipeline examples/exe_case demonstrated vs EXE |
| Homebrew ROM end to end | NOT_STARTED | |
| Logical equivalence | VERIFIED | Test A 397, Test B 920, 2.5D 346 frames; mathlib 20 cases; gravity mutation |
| Graphical comparisons | NOT_STARTED | needs Studio screenshots |
| Regression tests pass | VERIFIED | 57 Python + 55 Luau; also in a clean clone with minimal PATH |
| .rbxl / .rbxlx export | VERIFIED | Rojo 7.8.0 + XML writer, 3 places |
| Resume | VERIFIED | `Recovery.test_resume` |
| Unified CLI | VERIFIED | `report pipeline` (3 games) |
| Documentation | PARTIAL | docs/; no user manual beyond README |
| Licences reviewed | PARTIAL | REQ-46 |
| Limitations recorded | VERIFIED | COMPATIBILITY_MATRIX, BLOCKERS |

## GitHub release spec §16 (pre-publication)
| Check | Status | Evidence |
|---|---|---|
| No credentials, ROMs, binaries, personal paths, large files | VERIFIED | `scripts/prepublish_audit.py` (0 findings) + planted-problem test |
| Licence compatibility | VERIFIED | MIT; no vendored third-party code (THIRD_PARTY_NOTICES.md) |
| Clean install | VERIFIED (Windows) | fresh clone, `setup.ps1 -Optional`, suite with minimal PATH |
| Agents/skills/plugin | VERIFIED | `claude plugin validate` + real install |
| CLI | VERIFIED | `report pipeline` on 4 examples |
| Docs accuracy | VERIFIED | `report audit` |
| Dependency reproducibility | VERIFIED | `tools.lock.json` sha256 for every artifact |
| CI on GitHub | NOT_STARTED | needs a remote (user authorization) |
