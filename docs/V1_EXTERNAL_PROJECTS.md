# V1 — external open-source projects (generalization check)

Run 2026-12-20. Sources were cloned into the gitignored `output/external/` (nothing is committed or redistributed),
read before use, and only parsed by RePort: no external code was executed (no `reference-build`, no `exe-oracle`).
No code specific to these projects was added to RePort.

| Project | Language | Source (pinned) | Licence (read from LICENSE) | Input given to RePort | Result |
|---|---|---|---|---|---|
| 2048.c (Maurits van der Schee) | C | github.com/mevdschee/2048.c @ 6e6255cb27a3bc296f8bb418bb80bf6fce625525 (2026-12-15) | MIT | `2048.c` unchanged + `report.game.json` `{"entry":"2048.c"}` | **UNSUPPORTED** — compiler stops at line 52 (string literal); `subset_scan` lists 235 out-of-subset lines with alternatives (60 libc/terminal I/O calls, 51 string literals, 45 fixed-width ints, 32 two-dimensional arrays, 20 pointers, 8 excluded keywords, `rand`/`time`, `main()` loop, 8 platform headers) |
| free-python-games `snake.py` (Grant Jenks) | Python | github.com/grantjenks/free-python-games @ cfa331f3d2d20f3fb742c9cd5504cea53504b0ef (2022-12-27) | Apache-2.0 | `snake.py` unchanged + `{"entry":"snake.py"}` | **UNSUPPORTED** — 4 errors, each with a line: `from random/turtle/freegames import` (3) and a chained comparison with a non-trivial middle operand (line 29) |

Candidates found but not run (licence from the GitHub API only, not yet read from LICENSE): termtris (Lua, Unlicense),
Lua-ANSI-Snake (Lua, MIT), gabrielecirulli/2048 (JavaScript, MIT), godot-demo-projects `2d/pong` (GDScript, MIT),
dotnet-console-games (C#, MIT). Rejected: clumsy-bird and csnaketerm (GPL-3.0), mrrescue (licence unverifiable).

## What this shows
- Unmodified third-party games written for a desktop terminal or `turtle` are outside the subsets: RePort ports games
  written (or adapted) as a deterministic `step(inputs)` + getters module, which is how every example in this repo is
  structured. This is a real limitation for V1, not a defect to hide.
- The failure mode is correct and useful: no partial Luau is emitted, the pipeline stops at `build` with
  `entry not transformed`, and `output/transform_report.json` lists every construct to change with an alternative
  (C: new `unsupported_constructs`, added in this run; Python/JS/Lua/C#: frontend diagnostics, already present).
- Not done: manual adaptation of these games to the subset and a Studio session for them. Adapting them by hand and
  calling the result an automatic conversion would be misleading; if done later it must be labelled ADAPTED.
