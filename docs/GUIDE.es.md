# Guía de RePort Engine (1.0.0-rc.2)

🇬🇧 [English guide](GUIDE.md). Todos los comandos se han ejecutado en este proyecto; lo no verificado se indica.

## 1. Instalación rápida (clon, Windows)
```powershell
git clone https://github.com/ImIpscanning/RePort-Engine
cd RePort-Engine
scripts\setup.ps1
python -m report doctor
```
`setup.ps1` descarga solo las URL fijadas en `tools.lock.json` y comprueba cada SHA-256. Nunca modifica tu PATH.

## 2. Instalación completa
- `scripts\setup.ps1 -Optional` añade clang, Blender, Node, REA, JDK y Ghidra (unos 3 GB).
- En Linux/macOS: `sh scripts/setup.sh [--optional]`. La CI ejecuta allí las pruebas unitarias; Studio y las referencias exclusivas de Windows no.
- **Wheel, fuera del clon:** `pip install report_engine-1.0.0rc2-py3-none-any.whl` y después `report --version`. Las herramientas y cachés van a `~/.report-engine`.
- Si falta la herramienta de una referencia, el resultado es `insufficient-evidence`, nunca un aprobado. Comprobado en un venv dentro de una carpeta con espacios y acentos.

## 3. Requisitos
- Python ≥ 3.11 y git.
- Plataforma principal: Windows 10/11 x64.
- Roblox Studio solo hace falta para las pruebas en Studio.

## 4. Configuración
- **Carpeta de herramientas:** `-ToolsDir`, `REPORT_TOOLS_DIR` o `report.local.json`.
- **Manifiesto:** `report.manifest.json` es opcional y sus campos de licencia son solo metadatos. Ejecutar algo de tu entrada requiere un permiso explícito ahí; ambos están desactivados por defecto:
  - `reference-build`: compilar tu referencia;
  - `exe-oracle`: ejecutar tu propio EXE.
- **Estado de las herramientas:** `python -m report tools` muestra el estado de cada una.

## 5. Primer proyecto
```powershell
python -m report pipeline examples/platformer output/platformer
python -m report status output/platformer
```
Abre `output/platformer/output/place/Game.rbxl` en Studio y pulsa Play (A/D o flechas para moverte, Espacio para saltar).

## 6. Conversión de código
- El juego debe ser un módulo determinista con una función de paso y getters, escrito en un subconjunto soportado (docs/LANGUAGE_SUBSETS.md, docs/subsets/).
- Añade `report.game.json` con al menos `{"kind": "2d", "entry": "<archivo>"}`. En `examples/` hay ejemplos completos, con `host` y `trace`, que puedes copiar.
- **Código no soportado:** el pipeline se detiene en `build` con `entry not transformed`. Entonces `output/transform_report.json` lista cada construcción que hay que cambiar, con su línea y una alternativa. docs/V1_EXTERNAL_PROJECTS.md muestra dos casos reales.

## 7. Procesamiento de recursos
`python -m report assets <proyecto>`:
- trocea y calcula el hash de las hojas de sprites;
- convierte modelos con Blender;
- convierte el audio a OGG con ffmpeg.

No se sube nada a Roblox.

## 8. Generación del proyecto de Roblox
`report build` escribe un proyecto Rojo y genera `Game.rbxl` y `Game.rbxlx`. Los tipos de Luau se comprueban con luau-lsp. El runtime (`runtime/`) se elige según `kind`.

## 9. MCP de Studio
Solo se usa el MCP oficial. Actívalo en Studio: Assistant → Settings → MCP Servers → **Enable Studio as MCP server**. Después ejecuta `python -m report integrations`.

Los registros de sesión los escribe `scripts/studio_record.py` a partir de una sesión real, y rechaza capturas negras o uniformes. Si Play muestra una vista oscura y vacía, espera o vuelve a abrir el lugar; nunca la registres como evidencia.

## 10. Ejecutar pruebas
```powershell
python -m unittest discover -s tests -v
python scripts/acceptance.py
python scripts/benchmark.py --runs 5
```

## 11. Leer los informes
`output/equivalence_report.json` contiene el veredicto:
- `demonstrated`: idéntico fotograma a fotograma, solo en las entradas ejecutadas;
- `insufficient-evidence`: uno de los lados no se ejecutó.

Además, `transform_report.json` contiene los diagnósticos, y `reports/` los informes de compatibilidad y fidelidad. `python -m report dashboard <proyecto> -o output/dashboard.html` lo reúne todo en una página.

## 12. Solución de problemas
- **`PermissionError` en `Game.rbxl.lock`:** el lugar está abierto en Studio. Ciérralo y repite con `--force`.
- **`insufficient-evidence`:** falta en el PATH la herramienta de la referencia. Instálala con `report setup <herramienta>`.
- **`luau failed: Error opening`** en versiones antiguas: ruta con caracteres no ASCII. Corregido en rc.2.
- **`entry not transformed`:** revisa `output/transform_report.json`.

## 13. Escribir adaptadores
- Consulta docs/adapters/*.md y docs/PIPELINE_CONTRACTS.md.
- Un adaptador produce una UIR válida (`uir.validate` == `[]`) y un módulo Game de Luau.
- Demuéstralo con un script de evidencia: la referencia y el port con las mismas entradas, más mutaciones que deben detectarse.
- Nunca añadas código que reconozca nombres de ejemplos.

## 14. Contribuir
Consulta CONTRIBUTING.md, SECURITY.md y CODE_OF_CONDUCT.md. Antes de hacer push, ejecuta `python scripts/prepublish_audit.py`. Se trabaja en una sola rama, `main`.
