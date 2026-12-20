# Memoria de trabajo — RePort Engine (punto de reanudación, 2026-12-16)

Documento para retomar V5 tras una pausa o compactación. Léelo junto con `docs/MASTER_IMPLEMENTATION_V5.md`,
`TASKS.md`, `PROGRESS.md`, `BLOCKERS.md` y `DECISIONS.md`.

## 1. Reglas permanentes (no cambian)
- Rama única `main`. Sin force push ni reescritura de historia. Antes de cada push: `python -m report verify`
  (comprobar `"ok": true` en el JSON, no solo el código de salida), `python -m report audit`,
  `python scripts/prepublish_audit.py` (sin credenciales ni rutas personales), `input/` fuera del repo y docs al día.
- Commits con `git -c user.name=ImIpscanning -c user.email=<email aprobado por el usuario>`, terminados en
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Preguntar antes de instalar herramientas. Registrar versión, licencia y hash en `tools.lock.json` y en
  `docs/DEPENDENCIES.md`, e instalar en `tools/` (junction al disco D: de esta máquina, porque C: tiene poco espacio; ver DECISIONS D-11).
- Solo el MCP oficial de Roblox Studio (`mcp__Roblox_Studio__*`). Nunca el MCP `roblox-mcp` (executor de terceros).
  Nunca publicar ni subir a Roblox.
- La place del usuario en Studio queda intacta: después de cada prueba se reabre por su placeId. El `studio_id` cambia
  en cada apertura o cierre, así que hay que volver a llamar a `list_roblox_studios`. Para cerrar una copia local con
  cambios, primero `save_place` (solo sobre la copia en `output/hostcheck/`).
- No inventar resultados. Lo generado no está validado hasta que hay trazas ejecutadas. Las mutaciones no detectadas
  se documentan, no se ocultan.
- La ROM comercial local (input/, ignorado por git) es solo un diagnóstico de cabecera. Nunca se nombra en el repo y
  nunca se hace un port de ella.
- No existen `docs/MASTER_IMPLEMENTATION_V3.md` ni `V3_1.md` (BLOCKERS B-13).

## 2. Hecho en V5 (commit 958edbe, ya en main)
- `report/uir.py`: Universal IR v3 (UIR 3.0.0) con capas code/gameplay/scene/assets/behavior, JSON Schemas,
  `validate`, `migrate` (C IR 0.2 → UIR) y los dialectos `c-ir-0.2` y `dyn-1`.
- `report/luau_dyn.py`: emisor dyn-1 → Luau. Usa helpers nombrados (`R.*`) con parámetros `any`, y el type check da
  0 errores.
- `report/pyfront.py`: frontend Python basado en el `ast` de CPython.
- `report/luafront.py`: parser Lua 5.1–5.4/LuaJIT propio; `goto continue` se convierte en `continue`;
  bit32; formateo de números de Lua.
- Pipeline: `h_transform` acepta .py y .lua; `reference_trace` acepta .py (CPython) y .lua (Lua 5.4) con
  `reference-build`.
- `equivalence.run_python_trace` / `run_lua_trace`; `scripts/dyn_evidence.py <case> [--record]` ejecuta las suites,
  las mutaciones sobre el fuente y la cobertura (settrace / `luac -l` + hook por corrutina).
- Ejemplos originales CC0:
  - `examples/python_game`: 9 suites, 35 760 fotogramas idénticos a CPython; 5/6 mutaciones detectadas
    (sobrevive "stomp window"); cobertura 100 %; Studio 370/370 (run 9e48871ff335); host jugable.
  - `examples/lua_game`: 6 suites, 41 132 fotogramas idénticos a Lua 5.4.9; 5/6 mutaciones detectadas (la sexta es
    un mutante equivalente, argumentado); cobertura 98.63 %; Studio 400/400 (run 2e67251a0a73); host jugable.
  - En ambos hosts, la captura de pantalla durante Play solo muestra el HUD: el render no está verificado
    visualmente.
- `report setup lua`: Lua 5.4.9 compilado desde el tarball de lua.org (sha256 del publicador) con el soporte
  `build.outputs` de `report/tooling.py`. CI ejecuta `report setup lua`.
- Docs actualizados: REQ-69..71, LANGUAGE_SUBSETS (Python, Lua, dyn-1), COMPATIBILITY_MATRIX, CHANGELOG, README/es,
  TASKS (V5-01..10), PROGRESS, BLOCKERS B-13, DEPENDENCIES. Skills `python-to-luau`, `lua-to-luau` y
  `universal-game-ir` regeneradas con `scripts/gen_claude_config.py`.
- Hallazgos reales: el LCG pasaba de 2^53 (ahora genera un warning y la mutación queda en la suite); `goto` fuera de un
  bucle no se diagnosticaba (corregido); la cobertura de Lua no veía las corrutinas (corregido).
- Verificado en local antes del push: 85 tests de Python y 55 de Luau OK; audit y prepublish OK.

## 3. Hecho el 2026-12-17 (caso Game Boy)
- CI del commit 958edbe (run 49953391661): 8/9 jobs OK; macOS 3.13 lo canceló GitHub en cola (0 pasos), sin fallo de código.
- TypeScript 5.9.3 instalado (`report setup typescript`). Arreglo: `npm ci` se ejecuta dentro de la carpeta destino.
- GBDK-2020 4.6.0 y Mesen2 2.1.1 instalados con sus digests. Mesen2 funciona en modo portable (`tools/mesen/settings.json`)
  y se le fuerza `--gameboy.model=Gameboy --gameboy.blendFrames=false`.
- `report/frontends.py` (API de frontends), `report/retro.py` (Retro Adapter SDK + adaptador GB),
  `runtime/2d/TileScreen.luau` (compositor de tiles y sprites).
- `examples/gb_homebrew` "Lantern Hop" (REQ-72): ROM real; la lógica de la ROM y la del port salen del mismo `game.c`.
  Resultados frente a la ROM en Mesen2: 14 473 pasos idénticos, 225 pantallas idénticas píxel a píxel, 7/8 mutaciones
  detectadas, Studio 989/989 y jugable. Evidencia: `scripts/gb_evidence.py`.
- Corregido `report playtest`: con trazas largas perdía y desalineaba fotogramas.
- Pendiente de limpiar: la carpeta `Documentos\Mesen2` que creó una prueba con `--help` (acceso denegado al moverla).

## 4. Pendiente de V5, en orden (§31)
1. Herramientas autorizadas que faltan (ya aprobadas). Los datos los investigó un agente; volver a comprobar antes de
   descargar.
   - .NET SDK: 8.0.428 (sha512 en releases.json; el canal 8.0 está EOL, valorar la LTS actual).
   - cc65: solo hay un snapshot sin digest; el hash tendría que calcularlo yo y marcarlo como "computed".
   - PVSnesLib 4.8.0.
   - Godot 4.8-stable (SHA512-SUMS.txt; `--headless --script`).
2. Grupo B: NES y SNES v2 con homebrew original, con el mismo patrón que `examples/gb_homebrew` (necesitan cc65 y
   PVSnesLib; Mesen2 ya soporta NES y SNES).
4. Grupo C: JS/TS (API del compilador TS; evaluar roblox-ts), C# (Roslyn) y C++ (Clang JSON AST, con llvm-mingw que
   ya está instalado).
5. Grupo D: Godot (frontend GDScript), Unity y Unreal, con ejemplos originales.
6. Grupo E/F: Asset Engine, dimensiones de Fidelity v3, matriz de aceptación de 14 casos (docs/ACCEPTANCE_TESTS.md),
   agentes y skills (§24–25), tabla final por tecnología (§32), auditoría independiente y CI en 3 sistemas operativos.
7. Pendientes de V4: V4-08 (visual de fotogramas en movimiento) y V4-09/16 (análisis SNES 65C816).

## 5. Comandos útiles
```
python -m report verify                      # regresión completa (comprobar "ok")
python -m report pipeline examples/<caso> output/<caso> --force
python scripts/dyn_evidence.py examples/<caso> --record
python -m report playtest output/<caso> --close-open-place   # Studio abierto con su place
python -m report setup <tool> [--force]
python scripts/gen_claude_config.py && git diff --exit-code -- .claude
```

## Checkpoint 2026-12-17 (V5 full-completion run, in progress, NOT committed yet)
- Installed + locked (tools.lock.json, publisher hashes verified): .NET SDK 10.0.405 (sha512 from releases.json), PVSnesLib 4.8.0, Godot 4.8-stable. core._TOOL_DIRS += dotnet, godot. DEPENDENCIES.md rows still to add.
- NES (examples/nes_homebrew, "Ember Run", original CC0): art.py, rooms.py (generates the const block in game.c), game.c, main.c (GBDK -mmos6502:nes), desktop_driver.c. Adapter: report/retro.py nes_header/nes_bytes/nes_extract/NES_COLORS, ADAPTERS["nes"], MESEN_PLATFORM (NES needs --nes.port1.type=NesController), scene_uir (was gb_uir). runtime/2d/TileScreen.composePal. scripts/gb_evidence.py handles nes (index bijection, fixed screen_lag=2 measured: lags 0/1/3 fail, 2 matches 28/28 steady screens).
  Fixes found: attributes must be written in hardware layout; sprite Y needs DEVICE_SPRITE_PX_OFFSET_Y; HUD/redraw too slow on 6502 (was 1 step per 2 frames) -> fixed to 1 step/frame.
  Remaining: final route (planner in scratchpad), evidence-suites.json, --record, tests, host.client.luau, README, Studio check.
- C++ frontend: DONE by agent (report/cppfront.py, examples/cpp_game, scripts/cpp_evidence.py, tests/test_cpp.py, docs/subsets/cpp.md). Still to do: FRONTENDS['.cpp'] entry in report/frontends.py, registry, docs.
- JS/TS and C# agents: running (resumed after a usage-limit stop).
- Next after NES: SNES v2 (PVSnesLib), integrate frontends, Godot/Unity/Unreal, acceptance matrix, audit, commit+push.

## Checkpoint 2026-12-17 b (still NOT committed)
- NES: route done (1847 steps), evidence-suites.json (screen_lag 2), desktop_driver.c covers render fns; tests NesAdapter in tests/test_v5.py. Evidence --record was running.
- SNES (examples/snes_homebrew "Orb Warden"): ROM + Mesen logic trace match (A/B); visual = TileScreen.composeLayers vs Mesen with rows 7-229 of Mesen's 256x239 frame = BG lines 1-223, colour bijection on CGRAM BGR555 words (snes_extract now returns cgram_words). Mesen's SNES endFrame screen is not step-synchronized (matching step 0-6 back) -> screen_lag "window:8" + steady-only, stated in evidence notes. Route (BFS planner in scratchpad snesx/) = menu, 6 orbs, win, HARD mode, 3 hits, game over. Tests SnesAdapter; build.py takes out=. detect.sniff_snes_bytes title strips NULs (bug fix).
- Registry rows: cpp/csharp/javascript/typescript frontends + nes/snes adapters (partial). Skills regenerated (cpp, csharp, js-ts, nes-snes).
- C# pipeline: demonstrated, Game.rbxl built.
- Agents running: Godot (gdfront.py, godot.py, examples/godot_2d|3d, tests/test_godot.py) and Unity/Unreal (unity.py, unreal.py, examples/unity_2d|3d, unreal_project, tests/test_engines.py). Wire their FRONTENDS/registry/cli entries when they report.
- Then: docs (DEPENDENCIES rows dotnet/godot/pvsneslib, COMPATIBILITY_MATRIX, CHANGELOG, PROGRESS, TASKS, READMEs), ACCEPTANCE_TESTS, report verify/audit/prepublish, commit + push main.

## Checkpoint 2026-12-19
- Done and verified (not committed when written): NES + SNES cases complete (evidence recorded, Studio trace + host played, READMEs, tests NesAdapter/SnesAdapter), C++/C#/JS/TS Studio traces (examples/*/studio-playtest.json), registry rows, skills regenerated, DEPENDENCIES rows, CHANGELOG, COMPATIBILITY_MATRIX, PROGRESS checklist.
- Agents resumed 2026-12-19 after usage limit: Godot (gdfront.py/godot.py/examples/godot_2d|3d/tests/test_godot.py) and Unity/Unreal (unity.py/unreal.py/examples/unity_2d|3d, unreal_project/tests/test_engines.py). Their files are NOT in the first commit; integrate (FRONTENDS '.gd', registry, cli wiring, docs) when they report.
- Remaining after that: Group 4 (Asset Engine/audio/Fidelity v3 checks), docs/ACCEPTANCE_TESTS.md 14 cases, independent audit, CI run.

## Checkpoint 2026-12-19 b
- Pushed 9f1a3d5 (NES/SNES, C++/C#/JS/TS) and 1463090 (Unity/Unreal adapters, pipeline "engine" routing, scripts/acceptance.py).
- Acceptance matrix: 9/14 PASS 12/12; unity_2d, unity_3d, unreal_project 11/12 (missing only the Studio run: Studio was closed; run `python -m report playtest output/<case>` with Studio open, then `python scripts/acceptance.py --write`). Godot 2D/3D: agent still running (files untracked: report/gdfront.py, godot.py, examples/godot_*, tests/test_godot.py, scripts/gd_evidence.py, docs).
- To wire Godot: cli.ENGINES already maps "godot" -> report/godot.py; it must provide build(project, cfg), trace_spec(cfg, inputs), reference_trace(project, cfg, inputs). Add registry row, FRONTENDS '.gd' if a per-file frontend exists, docs, then commit.

## Checkpoint 2026-12-19 c
- Pushed 6a2fe73: Godot frontend/adapter, Studio traces for all engine cases. Acceptance matrix 14/14 with all 12 artifacts.
- Hosts not played in Studio for C++/C#/JS/TS/Unity/Unreal/Godot (status NOT_TESTED in studio-playtest.json); Unity/Unreal have no host.
- Remaining V5: Group 4 checks (Asset Engine/audio/Fidelity v3/Playability), independent audit, CI check, final per-technology table.

## Checkpoint d (2026-12-19)
- Studio screen+keyboard host playtests done for cpp/cs/js/ts/godot_2d/godot_3d/unity_2d/unity_3d/unreal (screenshots in examples/*/evidence/studio). Fixed Renderer2D boolean solidity, Godot basis order, chat over HUD.
- Audio Engine + Unity/Unreal hosts merged (4e388d1). Clean-install guards, RC notes docs/RELEASE_CANDIDATE.md (2b5cabb). CI 9/9 on 4e388d1.
- Pending: independent audit, perf pass (scripts/benchmark.py), dashboard polish, B-14 Unity/Unreal editors (user).

## Checkpoint e (2026-12-19)
- Audit subagent: 7 findings, all fixed (packaging, version 1.0.0rc1, Unity/Unreal EXPERIMENTAL, matrix, entry containment, ref errors, local-only tests doc).
- Perf: unity/unreal reference traces skip the port compile (docs/PERFORMANCE.json). Dashboard: playability + perf sections.
- Unreal coins drawn (host_getters), Unity colours from own assets (unity.looks), R restart in engine hosts (verified unity_2d, unreal).
- Studio viewport rendered black this session (environment); evidence via HUD/instance data.
- RC notes: docs/RELEASE_CANDIDATE.md. Not tagged. B-14 external.
- Tagged v1.0.0-rc.1 on 2b7393d (user request 2026-12-19); release workflow 50559183658 success; GitHub release is a DRAFT pre-release (not published).

## Checkpoint 2026-12-20 — V1 stabilization (spec: docs/MASTER_STABILIZATION_V1.md)
Done (uncommitted until the next commit):
- Dependency states (report/tooling.py status/adopt, `report tools --adopt`, doctor, dashboard, test_tooling).
- Wheel works outside a clone: core.IN_CLONE/DATA_ROOT/USER_HOME/CACHE_ROOT; runtime, tools.lock.json, locks/ shipped as report/_data; caches go to ~/.report-engine/cache. Verified: wheel in a fresh venv converted python_game (verdict demonstrated, Game.rbxl+rbxlx). CI step added (docs-and-schemas job).
- Runtime audit (subagent) fixes: Physics3D EPS contact (regression test fails without fix: x=-49), GameLoop dt validation + clamp only on real backlog + hz assert, Renderer3D re-add leak + non-Archivable clone, UI fade onDone only on Completed. New tests/luau/test_gameloop.luau. Luau 59/59. Remaining audit items (MEDIUM/LOW: destroy methods, input gamepad/gameProcessed, Scene pause hooks, camera aspect, Timers/Events isolation) -> list in docs/V1_KNOWN_LIMITATIONS.md.
- scripts/acceptance.py is functional (18 criteria, black-screenshot detection, commit-order staleness, retro suite verdicts). tests/test_acceptance.py: 6 negative tests OK.
- scripts/test_summary.py (run/passed/failed/skipped + reasons), CI step.
- Evidence re-recorded: unity_2d, unity_3d, unreal_project, godot_2d, godot_3d (rc=0). gb_homebrew re-record was running.
- Studio: cpp_game played (no black capture; renders), restart via game logic verified LIVES 0->3; acceptance cpp_game 18/18.
Next: commit+push; restart/screenshots for the other cases (lua/python/retro need host screenshots; godot/unity_3d restart); black-capture investigation result: not reproduced in a fresh Studio session; then V1_* docs, benchmarks median/p95, dashboard, final audit subagent, rc.2.

## Checkpoint 2026-12-20 b — FINAL AUTONOMOUS (spec: docs/MASTER_FINAL_AUTONOMOUS_V1.md)
- Pushed bfa201b (runtime restart cleanup/error isolation, Luau 65/65), d99b7a7 (GB time-window visual check, runtime-aware staleness, scripts/studio_record.py, chat overlay fix), f706b68, 4c40462. CI green on 4c40462 (user).
- Studio traces on the new runtime: all 19 examples demonstrated, 0 mismatches (output/studio-traces/<case>.json).
- On-screen host sessions recorded with studio_record.py: cpp_game, lua_game, cs_game, python_game, ts_game, snes_homebrew 18/18; js_game 17/18 (restart not reached: only hazard is the drone in the middle gap).
- Tips: execute_luau runs a fresh module copy (cannot read the host's live state); retro pickups need the player centre on the tile; studio_id changes after close_place (list_roblox_studios); save_place before close_place.
- Queue: js_game restart; gb, nes, unity_2d, unity_3d, unreal, godot_2d, godot_3d, platformer, game3d, lanes25d, exe_case, exe_tiles sessions; restart-leak test; benchmarks median/p95; external projects; V1 docs; independent audit; rc.2 artifacts (no stable).

## Checkpoint 2026-12-20 c — FINAL AUTONOMOUS (after 5ba1206)
- Pushed: 26d32c2 (unity host restart fix, leak check, benchmarks, subset_scan, external projects), d42c43d (all remaining
  Studio sessions; 14/14 matrix cases 18/18), 5ba1206 (rc.2 version + CHANGELOG + release.yml SHA256SUMS/prerelease
  split; luau non-ASCII path fix + test). CI on d42c43d green; 5ba1206 pending at time of writing.
- Studio: all 19 examples played on the current runtime. Five old C cases have no reset state → restart N/A.
  Studio dark viewport (B-16) cleared by itself; if it recurs, wait/reopen, never use dark captures.
- rc.2 artifacts built locally from 5ba1206 in output/rc2/dist (wheel, sdist, portable zip, SHA256SUMS). NOT tagged:
  tagging v1.0.0-rc.2 needs the user's go-ahead (rc.1 was tagged on request). Stable not published.
- Wheel checked in a venv under a path with spaces + 'ñ': lua_game insufficient-evidence (no lua outside clone, correct),
  platformer demonstrated with llvm-mingw on PATH.
- Remaining: independent audit (running) → V1_FINAL_AUDIT, fix CRITICAL/HIGH; V1_FINAL_CHECKLIST, V1_RELEASE_READINESS,
  V1_TEST_MATRIX, EN/ES guides; RELEASE_CANDIDATE.md for rc.2; final Spanish report with verdict.
