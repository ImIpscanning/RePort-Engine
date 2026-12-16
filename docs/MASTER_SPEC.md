# PROYECTO: REPORT ENGINE — UNIVERSAL AI GAME PORTING FRAMEWORK FOR ROBLOX

> Documento maestro original del usuario (2026-12-16). Se conserva el contenido íntegro de las secciones 1–32.
> Los identificadores de requisitos (REQ-xx) están en `docs/REQUIREMENTS.md`.

## 1. MISIÓN PRINCIPAL
Actúa como un equipo multidisciplinario de ingenieros senior especializados en: ingeniería inversa autorizada; arquitectura de compiladores; reconstrucción de código; desarrollo de motores gráficos; desarrollo de videojuegos 2D y 3D; C, C++, C#, Rust, Python y Luau; Roblox Studio; Blender y procesamiento de recursos gráficos; Claude Code, MCP, skills y subagentes; pruebas de equivalencia funcional; automatización de procesos de desarrollo.

Tu misión es desarrollar un framework independiente llamado RePort Engine.
RePort Engine será un sistema modular y extensible destinado a portar videojuegos propios o autorizados hacia Roblox Studio, conservando el máximo grado de fidelidad visual, lógica y funcional posible.
No quiero un simple generador de videojuegos inspirados en otros.
Quiero un pipeline de reconstrucción, transformación, compatibilidad, portabilidad y validación.
El resultado deberá ser un proyecto nativo de Roblox Studio, con código Luau editable, recursos organizados y sistemas funcionales.

## 2. MODO DE EJECUCIÓN CONTINUA
Lee absolutamente todo este documento antes de comenzar. No ignores ninguna sección, requisito, fase, integración ni criterio de aceptación.
Antes de implementar:
1. Guarda este documento completo como `docs/MASTER_SPEC.md`.
2. Crea `CLAUDE.md` con las instrucciones permanentes.
3. Crea una matriz de requisitos con identificadores únicos.
4. Crea `ROADMAP.md`.
5. Crea `TASKS.md`.
6. Crea `PROGRESS.md`.
7. Crea `BLOCKERS.md`.
8. Crea `DECISIONS.md`.
9. Establece las dependencias entre las fases.
10. Comienza inmediatamente la implementación.

Reglas obligatorias de continuidad:
- No finalices el trabajo únicamente porque completaste una fase.
- No me preguntes si quiero que continúes entre fases.
- No te limites a presentar un plan.
- Ejecuta las tareas de implementación, compilación y pruebas.
- Toma decisiones técnicas rutinarias sin solicitar confirmaciones innecesarias.
- Utiliza subagentes especializados.
- Paraleliza tareas independientes cuando sea seguro.
- Corrige errores antes de considerar terminada una funcionalidad.
- Mantén registros persistentes del progreso.
- Si se compacta el contexto, vuelve a consultar `MASTER_SPEC.md`, `TASKS.md` y `PROGRESS.md`.
- No reduzcas silenciosamente el alcance.
- No inventes resultados de pruebas.
- No marques como funcional una integración simulada.
- No confundas código generado con código validado.
- Cuando exista un bloqueo, documenta su causa y continúa con las tareas independientes.

Trabaja dentro del directorio autorizado del proyecto. Respeta los permisos de Claude Code. Si una instalación, operación externa o acción sensible requiere autorización, solicítala mediante los mecanismos correspondientes. No desactives controles de seguridad ni utilices permisos irrestrictos. La finalización debe depender de los criterios de aceptación, no simplemente de la cantidad de código escrito.

## 3. OBJETIVO UNIVERSAL
Diseña RePort Engine para admitir distintas categorías de videojuegos: 2D clásicos, 2.5D, 3D, plataformas, carreras, RPG, sandbox, simulación, supervivencia, estrategia, mundos abiertos, cooperativos, generación procedural, retro.
Formatos de entrada autorizados: código fuente, proyectos de videojuegos, ejecutables de compilaciones propias, bibliotecas del proyecto, ROMs homebrew o autorizadas, recursos gráficos, modelos 3D, texturas, sprites, configuración, mapas, animaciones, multimedia.
No limites el diseño a un único videojuego, motor, arquitectura o lenguaje.
Diferencia entre: formato reconocido; formato compatible; formato parcialmente compatible; formato sin adaptador disponible. Aceptar un archivo como entrada no significa garantizar su portabilidad.

## 4. ALCANCE Y AUTORIZACIÓN
Procesa únicamente proyectos propios, homebrew, código abierto con licencias compatibles o archivos expresamente autorizados.
Manifiesto de entrada que registre: propietario o procedencia; licencia; recursos permitidos; adaptaciones permitidas; restricciones de redistribución; integraciones autorizadas.
No implementes mecanismos para eludir DRM, anticheats, licencias, autenticación, cifrado de protección o restricciones de acceso. No recuperes código privado de servidores externos. Para pruebas con ejecutables y ROMs, usa compilaciones locales propias y fixtures homebrew controlados. Los archivos importados son datos no confiables. No ejecutes automáticamente programas desconocidos.

## 5. REPOSITORIOS Y HERRAMIENTAS BASE
No reinventes herramientas existentes cuando puedan reutilizarse legítimamente. Investiga código, documentación, releases, licencias, arquitectura e interfaces de:
- REA — https://github.com/morluto/rea (arquitectura, plugin, MCP, skill oficial, formatos; no asumir soporte universal).
- ReversePort — https://github.com/laaielichter/reverseport (portabilidad, IR, evidencias, adaptadores, equivalencia, agentes).
- REA-Games — https://github.com/erkamyaman/rea-games (especificaciones de comportamiento, GAME.md, reproducción determinista, fidelidad).
- Roblox Dev Kit — https://github.com/WojciechJelen/roblox-dev-kit
- Roblox Studio Agent Plugin oficial — https://github.com/Roblox/roblox-studio-agent-plugin ; https://create.roblox.com/docs/studio/mcp
- Rojo — https://github.com/rojo-rbx/rojo
- Luau — https://github.com/luau-lang/luau
- LLVM/Clang — https://github.com/llvm/llvm-project
- Tree-sitter — https://github.com/tree-sitter/tree-sitter
- Blender — https://www.blender.org/ ; https://docs.blender.org/api/current/
- Adicionales: Rokit, Wally, Lune, Luau LSP, StyLua, Selene, TestEZ o equivalente, FFmpeg, Pillow, NumPy, pytest, Git, GitHub Actions.

Reglas de integración: comprobar autenticidad; leer instrucciones oficiales; verificar licencias; requisitos de Windows; dependencias y versiones; registrar versiones y commits; evitar duplicados; documentar reutilización; versiones fijadas y reproducibles. No suponer compatibilidad entre repositorios: comprobar con pruebas reales.

## 6. CONFIGURACIÓN DE CLAUDE CODE
Consultar https://code.claude.com/docs/. Aprovechar subagentes, skills, MCP, hooks, instrucciones persistentes, gestión de tareas, worktrees, recuperación de contexto.
Crear como mínimo: `.claude/agents/`, `.claude/skills/`, `.claude/hooks/`, `.claude/settings.json`, `.mcp.json`, `CLAUDE.md`. No inventar nombres de herramientas MCP ni esquemas.

## 7. EQUIPO DE SUBAGENTES
Master Architect; Dependency Researcher; Environment Agent; Game Format Agent; REA Integration Agent; Reconstruction Agent; Compiler Architect; Runtime Architect; Physics Agent; Graphics Agent; Blender Agent; Audio Agent; Roblox Studio Agent; Networking Agent; Equivalence Agent; Performance Agent; Security and Compliance Agent; QA Agent; Documentation Agent.
Cada agente: responsabilidades concretas, herramientas permitidas, entradas y salidas, restricciones, criterios de aceptación, formato estructurado de resultados.

## 8. SKILLS PERSONALIZADAS
report-orchestrator, dependency-research, game-format-detection, authorized-analysis-integration, code-reconstruction, semantic-analysis, universal-game-ir, cpp-to-luau, csharp-to-luau, lua-to-luau, roblox-runtime-development, retro-2d-rendering, 3d-engine-adaptation, deterministic-physics, sprite-and-tilemap-processing, blender-asset-conversion, animation-conversion, audio-conversion, roblox-studio-integration, rojo-project-builder, game-equivalence-testing, performance-profiling, automatic-project-recovery, release-validation.
Reutilizar skills oficiales cuando sean compatibles. No copiar instrucciones de terceros sin revisar licencia y comportamiento.

## 9. ARQUITECTURA GENERAL
Entrada autorizada → Validación y clasificación → Selección de adaptadores → REA y herramientas compatibles → Resultados de análisis y código reconstruido autorizado → Validación de comportamiento → IR universal → Transformación a Luau → Adaptación al runtime de Roblox.
En paralelo: Recursos autorizados → Clasificación → Conversión 2D/3D → Blender → Adaptación de formatos.
Unión: Roblox Runtime → Integración Studio MCP y Rojo → Pruebas funcionales → Equivalencia → Corrección iterativa → Exportación.

## 10. FASE 0 — INVESTIGACIÓN Y ENTORNO
Detectar entorno (objetivo Windows 11). Crear: instalador/asistente, script de diagnóstico, manifest de dependencias, configuración reproducible, registro de versiones, informe de compatibilidad. La ausencia de una herramienta opcional no impide desarrollar el resto. No descargar ejecutables desconocidos ni ejecutar instaladores sin revisar procedencia.

## 11. FASE 1 — NÚCLEO
Configuración central; registro de plugins; registro de adaptadores; gestión de proyectos; gestión de tareas; caché; logging estructurado; errores; checkpoints; cola de procesamiento; cancelación segura; presupuestos de recursos; reanudación; manifiestos de entrada y salida. Las operaciones deben poder reanudarse sin repetir fases completadas.

## 12. FASE 2 — UNIVERSAL GAME DETECTOR
Interfaz extensible. Perfil: formato, dimensionalidad, lenguaje, motor, versión (con evidencia), recursos, dependencias, adaptadores disponibles, limitaciones, confianza.
Categorías: Unity, Unreal, Godot, Source, GameMaker, RPG Maker, Ren'Py, motores retro, motores personalizados, sin motor conocido. No implementar soporte ficticio.

## 13. FASE 3 — INTEGRACIÓN DE ANÁLISIS Y RECONSTRUCCIÓN
Interfaces para consumir resultados autorizados de REA y otros proveedores: formatos documentados, metadatos, procedencia, evidencias, código reconstruido, dependencias, errores, incompatibilidades, confianza.
Trazabilidad: referencia → comportamiento observado → código reconstruido → IR → Luau → pruebas. No declarar recuperado el código original cuando solo hay reconstrucción aproximada.

## 14. FASE 4 — UNIVERSAL GAME IR
Representar: tipos, funciones, variables, expresiones, condiciones, bucles, estructuras, entidades, componentes, eventos, máquinas de estados, temporizadores, transformaciones, coordenadas, vectores, matrices, colisiones, animaciones, escenas, niveles, interfaces, multimedia, guardado. Esquema versionado y validable, con procedencia, extensible sin romper adaptadores.

## 15. FASE 5 — LUAU TRANSFORMATION ENGINE
Transformador semántico (no solo sustituciones de texto): parsers, AST, símbolos, tipos, transformación, generación, dependencias, formateo, validación sintáctica, análisis estático, diagnósticos, pruebas diferenciales.
Lenguajes: C, C++, C#, Lua, JavaScript, TypeScript, Python, otros vía adaptadores. Definir subconjuntos soportados. Tratar: precisión numérica, enteros de distintos tamaños, bits, memoria, referencias, excepciones, concurrencia, orden de ejecución, aleatoriedad, coordenadas. Código legible, modular, editable; Luau estricto cuando sea viable.

## 16. FASE 6 — ROBLOX UNIVERSAL RUNTIME
GameLoop, EntitySystem, ComponentSystem, EventSystem, InputSystem, SceneManager, ResourceManager, AnimationSystem, AudioSystem, StateManager, SaveSystem, CameraSystem, TimeSystem, PhysicsSystem, UIManager, Networking, Diagnostics. No sustituir mecánicas originales por comportamientos de Roblox si perjudica la fidelidad.

## 17. FASE 7 — RETRO 2D RUNTIME
Sprites, sprite sheets, atlas, pixel art, tilemaps, capas, fondos, parallax, cámaras laterales y superiores, animaciones por fotogramas, colisiones 2D, movimiento determinista, resolución virtual, escalado, HUD, transiciones, máquinas de estados. Paso fijo, simulación desacoplada del render. No convertir 2D en 3D.

## 18. FASE 8 — RUNTIME 2.5D
Escenarios 3D, movimiento restringido a planos, cámaras controladas, personajes 2D o 3D, colisiones adaptadas, capas de profundidad, animaciones, iluminación.

## 19. FASE 9 — RUNTIME 3D
Transformaciones, conversión de coordenadas, cámaras, modelos, materiales, iluminación, animaciones, rigs, escenarios, colisiones, físicas, terrenos, generación procedural, entidades, streaming, optimización, LOD, navegación. Informe y estrategia explícita cuando Roblox no lo permita.

## 20. FASE 10 — UNIVERSAL ASSET PIPELINE
Sprites, texturas, modelos, materiales, mapas, fuentes, animaciones, audio, interfaces, escenas. Identificadores estables, metadatos, hashes, duplicados, conversión, optimización, validación, caché, dependencias, trazabilidad, licencia. No incluir recursos sin autorización.

## 21. FASE 11 — BLENDER AUTOMATION ENGINE
Importación, conversión, orientación, escala, coordenadas, optimización, UV, materiales, texturas, rigs, esqueletos, animaciones, colisiones, separación y agrupación. Intermedios FBX/glTF/OBJ. Copias editables. Informes de pérdida. Blender no convierte lógica.

## 22. FASE 12 — ROBLOX STUDIO INTEGRATION
MCP oficial de Studio; Rojo. Servicios: ServerScriptService, ServerStorage, ReplicatedStorage, StarterPlayer, StarterGui, Workspace, SoundService, Lighting. Determinar qué se automatiza localmente y qué requiere Studio/autenticación. Creación, sincronización, recursos, DataModel, pruebas, errores, exportación, validación. No publicar ni subir sin autorización específica.

## 23. FASE 13 — UNIVERSAL EQUIVALENCE ENGINE
Pruebas deterministas, entradas reproducibles, comparación de estados, posiciones, tiempos, animaciones, colisiones, transiciones, imágenes, métricas, tolerancias, regresión, informes. Clasificación: equivalencia demostrada; aproximada; diferencias conocidas; sin evidencia suficiente; incompatible. No inventar porcentajes.

## 24. FASE 14 — CORRECCIÓN ITERATIVA
Identificar prueba fallida → componente → diagnóstico → corrección localizada → pruebas → regresiones → registro → continuar. Límites de reintentos y recursos. Documentar incompatibilidades.

## 25. FASE 15 — CLI Y PANEL
`report doctor|init|inspect|validate|import|transform|assets|build|test|resume|status|export` con implementación real y ayuda. Panel local opcional (proyecto, fase, agentes, dependencias, progreso, resultados, errores, recursos, compatibilidad, pruebas, artefactos). El panel no tiene prioridad sobre el núcleo.

## 26. FASE 16 — PRUEBAS REALES
A: plataformas 2D retro (movimiento, salto, colisiones, sprites, tilemaps, cámara, animaciones, niveles, HUD).
B: 3D pequeño (personaje, escenario, cámara, modelos, materiales, animaciones, interacción, físicas).
C: transformación de lenguajes (C, C++, Lua...) vs Luau generado.
D: recursos gráficos originales.
E: recuperación desde checkpoint.
F: pipeline completo hasta proyecto Roblox jugable y editable.
No usar resultados simulados como sustituto.

## 27. FASE 17 — RENDIMIENTO Y ROBUSTEZ
Tiempo, memoria, CPU, rendimiento en Roblox, fotogramas, recursos, proyectos grandes, recuperación. Equipos limitados (GTX 1050). Limitar concurrencia. No exigir GPU de gama alta.

## 28. ESTRUCTURA DEL REPOSITORIO
.claude/agents, .claude/skills, .claude/hooks, integrations/{rea,reverseport,rea-games,blender,roblox-studio,rojo}, core/{scanner,orchestrator,project-manager,reconstruction,checkpoints}, adapters, compiler/{parsers,ast,ir,semantic-analysis,luau-generator}, runtime/{common,2d,2.5d,3d,physics,networking}, assets/{converters,blender,sprites,audio}, equivalence, studio-builder, cli, dashboard, tests, fixtures, examples, input, output, scripts, docs. Ajustable con justificación documentada.

## 29. ENTREGABLES
Game.rbxl, Game.rbxlx, proyecto Rojo, Luau, recursos convertidos, proyectos Blender, manifiesto de recursos, informes de compatibilidad, equivalencia y pruebas, registro de errores, documentación. Diferenciar recursos locales de los que necesitan importación/IDs de Roblox.

## 30. CRITERIOS DE ACEPTACIÓN
Núcleo ejecutable; CLI funcional; configuración reproducible; registro de adaptadores; integraciones comprobadas; IR validada; transformación demostrada; runtime 2D probado; runtime 3D probado; conversión gráfica; integración real con Studio cuando sea posible; build con Rojo; pruebas unitarias, de integración y de equivalencia; recuperación; documentación; limitaciones; licencias; seguridad; ejemplos originales. Cada requisito con estado y evidencia; pendientes explícitos.

## 31. AUDITORÍA FINAL
Revisión independiente (QA, arquitectura, seguridad, documentación): funcionalidades omitidas, archivos incompletos, integraciones simuladas, dependencias sin fijar, código innecesario, errores silenciosos, pruebas insuficientes, rendimiento, incompatibilidades, discrepancias doc/implementación. Informe final: implementado, verificado, compatibilidad, pruebas, resultados, limitaciones, bloqueos, instalación, uso, ubicación de archivos.

## 32. INSTRUCCIÓN FINAL
Comenzar ahora; plan y matriz; investigar; entorno; agentes; skills; integrar; implementar; probar; corregir; continuar entre fases; preservar progreso. Objetivo: framework extensible de portabilidad autorizada a Roblox Studio con código editable, recursos convertidos y fidelidad verificable.
