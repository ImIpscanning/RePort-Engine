# Roadmap (phase dependencies)

```
P0 environment ─┬─> P1 core ──> P2 detector ──> P3 analysis import ──> P4 IR ──> P5 Luau transform ─┐
                │                                                                                 ├─> P12 Studio/Rojo ─> P13 equivalence ─> P14 correction ─> P16 real tests ─> P17 perf ─> audit
                └─> P10 assets ──> P11 Blender ───────────────────────────────────> P6 runtime ──┤
                                                                       P7 2D / P8 2.5D / P9 3D ──┘
P15 CLI grows with each phase; dashboard last.
```

| Phase | State |
|---|---|
| P0 | doctor done; installer pending |
| P1 | done (cache/queue pending) |
| P2 | done |
| P3 | pending (needs REA research) |
| P4 | code-level IR done; game-level IR pending |
| P5 | C subset done, Lua partial, others pending |
| P6/P7 | GameLoop + Renderer2D |
| P8/P9 | pending |
| P10 | scan/hash/slice done |
| P11 | blocked |
| P12 | rbxlx + Rojo project done; Studio run blocked |
| P13 | engine done; execution blocked |
| P15 | CLI done; dashboard pending |
| P16 | D, E verified; A/F partial; B pending; C blocked |
