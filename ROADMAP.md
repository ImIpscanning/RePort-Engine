# Roadmap (phase dependencies)

```
P0 environment ─┬─> P1 core ──> P2 detector ──> P3 analysis import ──> P4 IR ──> P5 Luau transform ─┐
                │                                                                                 ├─> P12 Studio/Rojo ─> P13 equivalence ─> P14 correction ─> P16 real tests ─> P17 perf ─> audit
                └─> P10 assets ──> P11 Blender ───────────────────────────────────> P6 runtime ──┤
                                                                       P7 2D / P8 2.5D / P9 3D ──┘
P15 CLI grows with each phase; dashboard last.
```

| Phase | State (2026-12-16) |
|---|---|
| P0 environment | done: pinned installer, doctor, configurable tools dir |
| P1 core | done (no cross-project cache) |
| P2 detector | done |
| P3 analysis | REA static + Ghidra decompilation done |
| P4 IR | function-level IR done; scene/entity IR pending |
| P5 transform | C subset done; Lua partial; others not started |
| P6–P9 runtimes | common/2D/2.5D/3D done outside Studio |
| P10–P11 assets/Blender | done (Studio import pending) |
| P12 Studio/Rojo | done: 4 places played in Studio via the official MCP (2026-12-16); automated playtest command pending |
| P13 equivalence | done (logical); visual pending |
| P15 CLI + dashboard | done |
| P16 real tests | 2D, 2.5D, 3D, Case A done; Case B (ROM) not started |
| P17 performance | pipeline measured; Studio frame time pending |
| Release | v1.0.0-rc.1 tagged; v1.0.0-rc.2 prepared on main (not tagged); stable 1.0.0 waits for the open items in docs/RELEASE_CANDIDATE.md |
