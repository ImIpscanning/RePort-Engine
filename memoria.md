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

## 3. En curso (sin commit)
- TypeScript 5.9.3 (Apache-2.0, integridad sha512 verificada en el registro npm):
  - `locks/typescript/package.json` y `package-lock.json` ya creados.
  - Entrada `typescript` añadida a `tools.lock.json` (npm, `lockfile_dir`).
  - **Problema:** `npm ci --prefix <dest>` falla con "Missing: typescript@ from lock file" (EUSAGE). El mismo
    `npm ci` ejecutado con cwd = `tools/typescript` funciona.
  - **Arreglo pendiente:** en `report/tooling.py` (rama `"npm"` de `install_one`), ejecutar npm con `cwd=dest` y sin
    `--prefix`. Después comprobar que `report setup rea --force` sigue funcionando y que
    `report setup typescript` instala la versión 5.9.3.
- CI del commit 958edbe (run 49953391661): estaba en cola, sin resultado confirmado. Revisarlo con
  `gh run view 49953391661`. Los cancelados de macOS mientras esperan runner (0 pasos) no son fallos de código.
- La run 49944224931 (b007be7) quedó como "failure" solo porque se canceló macOS 3.11 en cola (0 pasos).

## 4. Pendiente de V5, en orden (§31)
1. Herramientas autorizadas por el usuario (todas aprobadas). Los datos los investigó un agente; volver a comprobar
   antes de descargar.
   - .NET SDK: 8.0.428 (sha512 en releases.json; el canal 8.0 está EOL, valorar la LTS actual).
   - GBDK-2020 4.6.0.
   - cc65: solo hay un snapshot sin digest; el hash tendría que calcularlo yo y marcarlo como "computed".
   - PVSnesLib 4.8.0.
   - Mesen2 2.1.1 (GPL-3): solo como referencia de comparación. Confirmar el modo `--testrunner` con `--help`.
   - Godot 4.8-stable (SHA512-SUMS.txt; `--headless --script`).
2. Grupo A restante: API de frontends/adaptadores y el Universal Retro Adapter SDK (§12).
3. Grupo B: adaptadores homebrew originales para Game Boy, NES y SNES v2 → Retro 2D runtime → Studio. El emulador
   solo sirve para comparar.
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
