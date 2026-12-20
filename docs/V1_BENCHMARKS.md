# V1 benchmarks

`python scripts/benchmark.py --runs 5 --out docs/PERFORMANCE.json`, 2026-12-20. Machine: Windows-10-10.0.19044-SP0, Intel64 Family 6 Model 158 Stepping 10, GenuineIntel, 12 cores, Python 3.14.5.

Cold = first run of the example in a fresh process; warm = runs 2..N in the same process (p95 is nearest-rank, so with 4 warm runs it equals the max). Times are the whole pipeline (validate → export) including clang/luau/rojo subprocesses.

| Example | Cold s | Warm median s | Warm p95 s | Warm min s | Warm max s | Python peak MiB | Verdict |
|---|---|---|---|---|---|---|---|
| platformer | 1.41 | 1.37 | 1.40 | 1.36 | 1.40 | 1.0 | demonstrated |
| lanes25d | 1.36 | 1.39 | 1.45 | 1.31 | 1.45 | 0.4 | demonstrated |
| game3d | 1.47 | 1.48 | 1.59 | 1.41 | 1.59 | 0.7 | demonstrated |
| python_game | 1.49 | 1.44 | 1.47 | 1.43 | 1.47 | 3.7 | demonstrated |
| cpp_game | 2.39 | 2.35 | 2.36 | 2.33 | 2.36 | 15.0 | demonstrated |
| cs_game | 2.67 | 2.49 | 2.55 | 2.33 | 2.55 | 9.8 | demonstrated |
| js_game | 2.32 | 2.20 | 2.24 | 2.17 | 2.24 | 7.4 | demonstrated |
| godot_2d | 2.40 | 1.99 | 2.09 | 1.88 | 2.09 | 8.0 | demonstrated |
| unity_2d | 4.26 | 4.07 | 4.17 | 4.06 | 4.17 | 7.6 | demonstrated |
| unreal_project | 1.91 | 1.85 | 1.89 | 1.81 | 1.89 | 8.1 | demonstrated |

Not measured: subprocess memory; in-Studio frame time (Studio sessions run the fixed-step GameLoop at 60 Hz; the unreal_project probe read 60 FPS, a single reading, not a benchmark). Restart leak check: docs/V1_RESTART_LEAK.md.
