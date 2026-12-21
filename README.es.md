<p align="center"><img src=".claude-plugin/icon.png" width="120" alt="Icono de RePort Engine"></p>

# RePort Engine

**Porta videojuegos propios o autorizados a proyectos nativos y editables de Roblox Studio, y demuestra que el port se comporta como el original.**

> 🇬🇧 [Read in English](README.md) · Estado: **v1.0.0** — estable para juegos escritos dentro de los subconjuntos documentados de RePort ([alcance](docs/V1_RELEASE_READINESS.md)); la mayoría de juegos de terceros sin modificar quedan fuera. Los adaptadores de Unity y Unreal son experimentales: consulta [qué está verificado](#estado-qué-está-verificado-y-qué-no).

RePort Engine es un framework en Python y un plugin de Claude Code. Convierte fuentes de juegos autorizados (código C, tu propio EXE, homebrew, proyectos de motor, modelos y sprites) en un proyecto Rojo y un `Game.rbxl`/`.rbxlx` con código Luau legible. Además ejecuta el original y el port con las mismas entradas y los compara fotograma a fotograma. Un port solo se considera equivalente cuando esa comparación se ha ejecutado de verdad.

**Lo que no hace:** eludir DRM, anticheats, licencias, autenticación o cifrado de protección; descargar código privado; ejecutar archivos del `input/` de un proyecto salvo que el manifiesto autorice explícitamente compilar/ejecutar tu referencia (`reference-build`) o tu propio EXE como oráculo (`exe-oracle`); presentar una ROM dentro de un emulador como port; publicar o subir nada a Roblox sin tu aprobación explícita. Toda entrada necesita un `report.manifest.json` que declare propiedad o autorización.

## Arquitectura

```mermaid
flowchart LR
  A["Fuente autorizada<br/>report.manifest.json<br/>report.game.json"] --> V[validate]
  V --> I["inspect<br/>detect.py · registry<br/>evidencia REA"]
  I --> M[import]
  M --> T["transform<br/>subconjunto C → IR → Luau"]
  T --> S["assets<br/>hash · sprites<br/>Blender → FBX"]
  S --> B["build<br/>runtime 2D/2.5D/3D + host<br/>Rojo → Game.rbxl · luau-lsp"]
  B --> E["test<br/>referencia (C o EXE propio)<br/>vs port Luau, por fotograma"]
  E --> X[export]
  R[("REA + Ghidra<br/>descompilar EXE propio")] -. pseudocódigo .-> C["reconstrucción clean-room<br/>(subconjunto C, con procedencia)"] -.-> T
  B -. opcional .-> ST["Roblox Studio<br/>(MCP oficial)"]
```

Cada fase guarda un checkpoint (`<proyecto>/.report/state.json`), así que `report resume` continúa donde se detuvo. Detalles: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/PIPELINE_CONTRACTS.md](docs/PIPELINE_CONTRACTS.md).

## Características

| Área | Qué existe |
|---|---|
| Compilador | Subconjunto C → IR versionada → Luau con semántica C explícita (división truncada, condiciones enteras, globales). Subconjuntos de Python (`ast` de CPython) y Lua 5.1–5.4 (parser propio) → Universal IR v3 → Luau, con cada diferencia del lenguaje reescrita o informada. [Subconjuntos](docs/LANGUAGE_SUBSETS.md) |
| Runtimes | Luau `common` (GameLoop, Events, State, Entities, Timers, Animation, Camera, Save, Input, Scene, Resources, Diagnostics, Audio, UI) más módulos `2d`, `2.5d` y `3d`, elegidos automáticamente. Un juego 2D nunca se convierte en 3D. |
| Equivalencia | Referencia y port con trazas de entrada idénticas. Veredictos: demonstrated / approximate / known-differences / incompatible / insufficient-evidence. Las mutaciones demuestran que las comprobaciones pueden fallar. |
| EXE propio (caso A) | REA + Ghidra descompilan tu binario → reconstrucción clean-room en el subconjunto C → Luau, verificada contra **el propio EXE** como oráculo. |
| Recursos | Hash, deduplicación, licencias, corte de sprites; Blender headless convierte glTF/OBJ/FBX/.blend en FBX + .blend y los reimporta para verificar tamaño, jerarquía, huesos y animación. |
| Roblox | Proyecto Rojo, `Game.rbxl` + `Game.rbxlx`, comprobación de tipos de Roblox (luau-lsp + definiciones de Roblox), cliente del MCP oficial de Studio. |
| Herramientas | Instalador de un comando con versiones fijadas y SHA-256, diagnóstico, panel, benchmark, auditorías. |
| Claude Code | Plugin con 27 agentes, 32 skills, un hook de sesión y el servidor MCP de Studio. |

## Estado: qué está verificado y qué no

Verificado significa que una prueba automática o un comando registrado se ejecutó y pasó el **2026-12-16, en Windows 10 x64 con Python 3.14** (tabla completa: [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)).

| | Estado |
|---|---|
| Subconjunto C → Luau: 3 juegos de ejemplo (2D 397 fotogramas, 2.5D 346, 3D 920) con equivalencia **demostrada** | ✅ verificado |
| Caso A: EXE propio descompilado (Ghidra 12.2 vía REA 7.1.0), reconstruido en clean-room y **demostrado** frente al EXE en 30.000 fotogramas aleatorios; mutaciones detectadas | ✅ verificado |
| Blender: 6 casos de modelo (estático, multiobjeto, texturas, rig, animación, colisión) convertidos y verificados por reimportación | ✅ verificado |
| Los places se construyen con Rojo y **0** diagnósticos de tipos de Roblox | ✅ verificado |
| Instalación limpia desde un clon nuevo (las 12 herramientas fijadas) y suite completa con PATH mínimo | ✅ verificado (Windows) |
| El plugin de Claude Code valida e instala (`claude plugin validate/install`) | ✅ verificado |
| Ejecutar los places 2D, 2.5D y 3D **dentro de Roblox Studio** (modo Play, entrada de teclado, consola sin errores) con el MCP oficial | ✅ 2026-12-16, registrado en `examples/*/studio-playtest.json` |
| `report playtest`: la traza se ejecuta dentro de Studio (modo Play) y se compara con la referencia; platformer, exe_case y exe_tiles idénticos | ✅ 2026-12-16 |
| Cadena completa sobre un EXE sin símbolos con lógica y gráficos (`examples/exe_tiles`): pseudocódigo → reconstrucción limpia → validación contra el EXE → Luau → recursos PNG → Studio | ✅ limitado a las entradas ejecutadas (`evidence/latest.json`) |
| SNES: detección de cabecera; tiles 2/4/8bpp sin comprimir + paletas BGR555 → PNG | ✅ (fixtures originales) |
| Subconjuntos de Python y Lua → Luau: juegos originales (`examples/python_game`, `examples/lua_game`) idénticos a CPython / Lua 5.4.9 en 35 760 / 41 132 fotogramas, y 370 / 400 fotogramas en Studio; hosts jugables | ✅ limitado a los subconjuntos documentados y a las entradas ejecutadas |
| Homebrew de Game Boy → port nativo en Roblox: juego original (`examples/gb_homebrew`) idéntico a su ROM (ejecutada en Mesen2 solo para comparar) en 14 473 pasos y 225 pantallas, 989 fotogramas en Studio; host jugable | ✅ este caso; DMG, homebrew con código C, sin audio |
| C++, C#, JavaScript, TypeScript, Godot, Unity, Unreal, Game Boy, NES | ⛔ solo detección; trabajo V5 no iniciado |
| SNES: análisis 65C816/SPC700, reconstrucción, Luau, ejecutar un juego de SNES en Studio | ⛔ no implementado, así que no hay port de SNES |
| Importación de modelos en Studio, comparación de la imagen de Roblox en pantalla con una referencia | ⛔ todavía no |
| Informes de inventario, perfil, compatibilidad, fidelidad y jugabilidad (`report scan`, y al exportar) | ✅ fidelidad lógica a partir de trazas; el resto de dimensiones figura como NOT_TESTED |
| ROM homebrew de principio a fin (caso B) | ⛔ no iniciado |
| Linux / macOS | ⚠️ pruebas unitarias en CI (ubuntu-latest, macos-latest); Studio, Blender, Godot y referencias retro solo en Windows |
| Frontends de C++, C#, JS/TS, Python, GDScript; importadores de Unity, Unreal o Godot | ❌ solo se reconocen, no se convierten |

## Requisitos

- Python ≥ 3.11 y git.
- La plataforma principal es Windows 10/11 x64. Linux x64 y macOS se prueban en CI (GitHub Actions: pruebas unitarias en ubuntu-latest y macos-latest, Python 3.11 y 3.13); Studio, Blender, Godot y las referencias retro solo se han ejecutado en Windows.
- Opcional: Roblox Studio (Windows/macOS) para pruebas dentro de Studio.
- Espacio en disco: unos 60 MB para las herramientas obligatorias. Todo (`-Optional`: Blender, clang, Node, REA, JDK, Ghidra) ocupa unos 3 GB.

## Instalación

```powershell
git clone https://github.com/ImIpscanning/RePort-Engine
cd RePort-Engine
scripts\setup.ps1              # herramientas obligatorias (luau, rojo, luau-lsp, tipos de Roblox)
scripts\setup.ps1 -Optional    # + clang, Blender, Node, REA, JDK 25, Ghidra, referencias upstream
python scripts/doctor.py
```
En Linux/macOS: `sh scripts/setup.sh [--optional]`.

- El instalador crea `.venv` y descarga **solo** las URL fijadas en [`tools.lock.json`](tools.lock.json), comprobando el SHA-256 de cada una. El árbol npm de REA se instala con `npm ci` desde `locks/rea/package-lock.json` (sha512 por paquete); los dos repositorios de referencia se fijan por commit de git. Nunca ejecuta scripts de instalación descargados ni modifica tu PATH.
- Para usar otra carpeta de herramientas: pasa `-ToolsDir D:\report-tools`, define `REPORT_TOOLS_DIR` o crea `report.local.json` (ver `report.local.example.json`).
- Para instalar herramientas concretas: `python -m report setup blender ghidra`. Para consultar si hay versiones más nuevas: `python scripts/update-tools.py` (solo lectura).

## Claude Code

**Como plugin** (agentes, skills, hook y servidor MCP de Studio, sin copiar archivos a mano):
```
/plugin marketplace add ImIpscanning/RePort-Engine
/plugin install report-engine@report-engine-marketplace
```
Instalado como plugin, las herramientas van a `~/.report-engine/tools`. Para instalarlas, ejecuta `report setup` desde Claude.

**Desde un clon**, abre la carpeta en Claude Code: `.claude/agents`, `.claude/skills`, `.claude/settings.json` (hook de pruebas) y `.mcp.json` se cargan solos. Los agentes y skills se generan con `scripts/gen_claude_config.py`.

## Integración con REA

`report/rea.py` ejecuta REA (7.1.0 fijado con `npm ci` desde un lockfile incluido, Node portátil, sin shell) con una lista de comandos permitidos:
- comandos estáticos: `inspect-artifact`, `inspect-pe-imports`, `audit-release-exposure`;
- `decompile-all` y `analyze` con el Ghidra y el JDK fijados;
- `doctor`, `evidence-import` y `--version` para diagnóstico.

La evidencia solo se acepta si su SHA-256 coincide con el archivo analizado. El pseudocódigo descompilado es evidencia, no código fuente. Un paso de reconstrucción lo convierte al subconjunto C y el resultado se verifica contra el binario. Consulta [`examples/exe_case`](examples/exe_case) y su [RECONSTRUCTION.md](examples/exe_case/reconstructed/RECONSTRUCTION.md). El manifiesto debe autorizar `rea`, y también `exe-oracle` para que RePort ejecute tu ejecutable como referencia.

## Integración con Roblox Studio

Solo se usa el servidor MCP **oficial** de Studio (`.mcp.json` → `%LOCALAPPDATA%\Roblox\mcp.bat`). Para activarlo:
1. En Roblox Studio, con sesión iniciada, abre un place.
2. Ve a Assistant → … → Settings → MCP Servers.
3. Activa **Enable Studio as MCP server**.

Después, `python -m report integrations` muestra el estado en vivo. El cliente Python solo llama a una lista permitida de herramientas locales (play, consola, captura, inspección, abrir/guardar); `.claude/settings.json` también deniega a los agentes las herramientas de subida/nube. La entrada MCP del plugin solo funciona en Windows. En macOS, apunta `REPORT_STUDIO_MCP` al lanzador (no verificado por nosotros).

## Ejemplos de uso

```powershell
python -m report pipeline examples/platformer output/platformer   # validate → … → export, reanudable
python -m report status output/platformer
python -m report dashboard output/platformer -o output/dashboard.html
```
Abre `output/platformer/output/place/Game.rbxl` en Studio (A/D o flechas para moverte, Espacio para saltar).

Para portar tu propio juego:
1. Crea una carpeta con tu código. `report.manifest.json` es opcional: los campos de licencia son solo metadatos, pero ejecutar algo de la entrada (`reference-build`, `exe-oracle`) requiere un permiso explícito en él.
2. Añade un `report.game.json` (`kind`, `entry`, `host`, `trace`). Puedes copiar uno de `examples/`.
3. Ejecuta `report pipeline`.

## Comandos CLI

`doctor` · `setup [herramientas] [--optional]` · `tools` · `capabilities` · `integrations` · `compatibility [proyecto]` · `agents` · `pipeline <src> <proy>` · `init` · `validate` · `inspect` · `import` · `transform` · `assets` · `build` · `test` · `resume` · `status` · `diagnostics` · `export` · `dashboard` · `verify` · `audit`
(`python -m report <cmd> -h`; dentro del plugin, `report <cmd>`).

## Compatibilidad y limitaciones

Ver [docs/COMPATIBILITY_MATRIX.md](docs/COMPATIBILITY_MATRIX.md) y [docs/INTEGRATION_MATRIX.md](docs/INTEGRATION_MATRIX.md). Límites principales hoy:
- Solo se transforma el subconjunto C.
- Los números de Luau son doubles, así que el desbordamiento de enteros de C no se reproduce.
- La física de Roblox solo se usa para la jugabilidad si se activa a propósito.
- Las mallas de más de 20.000 triángulos se marcan como incompatibles.
- El audio se inventaría, pero no se convierte.
- En Studio, los playtests se hacen a través de Claude con el MCP oficial; aún no existe un `report playtest` automático. Las ROMs de SNES solo se reconocen por su cabecera.
- El paquete wheel (`pip install .`) solo contiene el CLI; el runtime Luau y el lock de herramientas están en el repositorio, así que usa un clon.

## Ejemplos (originales, CC0)

| Ejemplo | Muestra |
|---|---|
| [`examples/platformer`](examples/platformer) | Port 2D, C → Luau, Rojo, equivalencia |
| [`examples/lanes25d`](examples/lanes25d) | Runtime 2.5D por carriles |
| [`examples/game3d`](examples/game3d) | Runtime 3D, conversión a studs |
| [`examples/exe_case`](examples/exe_case) | EXE propio → REA/Ghidra → reconstrucción → oráculo EXE |
| [`fixtures/models`](fixtures/models) | Casos de conversión con Blender |

Tus propios juegos autorizados se aportan por separado. Nunca subas juegos, ROMs ni recursos que no puedas redistribuir.

## Desarrollo

- `python -m report verify` ejecuta todas las suites (Python 57, Luau 55).
- `python -m report audit` comprueba la coherencia entre la documentación y el registro.
- `python scripts/prepublish_audit.py` busca secretos, rutas personales y binarios/ROMs.
- `python scripts/benchmark.py` mide el rendimiento: unos 1,3 s por ejemplo de principio a fin y menos de 1 MiB de memoria de Python en un PC Windows de 12 hilos. La mayor parte del tiempo es la construcción con Rojo más la comprobación de tipos.

La CI ([`.github/workflows`](.github/workflows)) se ejecuta en GitHub; los resultados de Linux y macOS están en la pestaña Actions. Las pruebas de Studio nunca se ejecutan ni se simulan en la CI.

## Hoja de ruta

1. Playtests automáticos en Studio y comparación visual.
2. Caso B: ROM homebrew.
3. Especificaciones de comportamiento GAME.md (método de REA-Games).
4. Verificar Linux y macOS con la CI.
5. Más frontends (C++ vía el AST de clang, C#, JS/TS).
6. Importadores de motores.
7. Conversión de audio.

Ver [ROADMAP.md](ROADMAP.md), [TASKS.md](TASKS.md) y [CHANGELOG.md](CHANGELOG.md).

## Contribuciones, seguridad y licencia

[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Código: **MIT** ([LICENSE](LICENSE)). Las herramientas externas conservan sus licencias y se descargan, no se redistribuyen: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Créditos

Basado en ideas y herramientas de REA (morluto), ReversePort, rea-games, roblox-dev-kit, Rojo, Luau, luau-lsp, Blender, Ghidra (NSA), Eclipse Temurin y el MCP oficial de Roblox Studio. Ver [ATTRIBUTIONS.md](ATTRIBUTIONS.md).
