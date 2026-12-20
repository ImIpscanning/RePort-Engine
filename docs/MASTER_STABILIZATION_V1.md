# REPORT ENGINE — MASTER FINAL STABILIZATION V1.0.0

Repositorio:
https://github.com/ImIpscanning/RePort-Engine

Rama principal: main
Versión candidata de referencia: 1.0.0-rc.1
Objetivo final: 1.0.0 STABLE

# 1. MISIÓN PRINCIPAL

Actúa como un equipo multidisciplinario de ingenieros
senior responsables de finalizar, estabilizar, optimizar,
auditar y preparar para producción RePort Engine.

RePort Engine es un framework modular destinado a
transformar videojuegos propios, homebrew y proyectos
autorizados en proyectos nativos y editables de Roblox
Studio, conservando su lógica y comportamiento dentro
de las capacidades documentadas.

Tu objetivo es conseguir una primera versión estable,
reproducible, mantenible, extensible y verificable.

No quiero otra demostración conceptual.

Quiero terminar la base tecnológica de RePort Engine
para que otros desarrolladores puedan descargarlo,
instalarlo, utilizarlo y ampliar sus funcionalidades.

No prometas compatibilidad universal cuando no exista
evidencia suficiente.

# 2. RECUPERACIÓN COMPLETA DEL CONTEXTO

Antes de modificar el proyecto:

1. Inspecciona el estado actual del repositorio.
2. Comprueba la rama activa.
3. Comprueba los cambios locales.
4. Consulta los últimos commits.
5. Consulta las ejecuciones de GitHub Actions.
6. Identifica la versión real instalada.
7. Recupera los checkpoints existentes.

Lee completamente los documentos aplicables:

- CLAUDE.md
- memoria.md
- README.md
- README.es.md
- CHANGELOG.md
- ROADMAP.md
- TASKS.md
- PROGRESS.md
- BLOCKERS.md
- DECISIONS.md
- docs/MASTER_SPEC.md
- docs/MASTER_IMPLEMENTATION_V5.md
- docs/RELEASE_CANDIDATE.md
- docs/REQUIREMENTS.md
- docs/ACCEPTANCE_TESTS.md
- docs/COMPATIBILITY_MATRIX.md
- docs/INTEGRATION_MATRIX.md
- docs/LANGUAGE_SUBSETS.md
- docs/PERFORMANCE.json
- tools.lock.json
- pyproject.toml
- Configuración de .claude/
- Configuración de .github/

Si algún documento ya no existe, identifica su
sustituto y registra la diferencia.

No asumas que el estado anterior sigue siendo correcto.

Guarda esta especificación como:

docs/MASTER_STABILIZATION_V1.md

Crea o actualiza:

- docs/V1_FINAL_CHECKLIST.md
- docs/V1_TEST_MATRIX.md
- docs/V1_AUDIT.md
- docs/V1_RELEASE_READINESS.md
- docs/V1_KNOWN_LIMITATIONS.md
- docs/V1_BENCHMARKS.md

# 3. MODO AUTÓNOMO CONTINUO

Trabaja de forma autónoma hasta completar todos los
objetivos técnicamente disponibles.

REGLAS OBLIGATORIAS:

1. No finalices al terminar una fase.
2. No preguntes si debes continuar.
3. No finalices únicamente para informar avances.
4. No esperes instrucciones adicionales entre tareas
   rutinarias.
5. No te limites a planificar.
6. Implementa, ejecuta, verifica y corrige.
7. No elimines funcionalidades existentes para facilitar
   las pruebas.
8. No reduzcas silenciosamente el alcance.
9. No inventes resultados.
10. No sustituyas implementaciones reales por mocks.
11. No modifiques expectativas de pruebas únicamente
    para conseguir resultados positivos.
12. No marques como VERIFIED funciones sin evidencia.
13. Conserva checkpoints persistentes.
14. Respeta los permisos del entorno.
15. Continúa con tareas independientes cuando exista
    un bloqueo externo.
16. No realices cambios destructivos sin autorización.
17. No publiques versiones estables automáticamente.
18. No reescribas el historial de Git.
19. No crees ramas adicionales.
20. Trabaja únicamente en main.

Si se agota el contexto o se interrumpe la sesión,
actualiza memoria.md con:

- Trabajo completado.
- Archivos modificados.
- Evidencias obtenidas.
- Errores encontrados.
- Bloqueos.
- Próxima tarea exacta.
- Comandos necesarios para continuar.

Al recuperar la sesión, continúa desde el último
checkpoint válido.

# 4. OPTIMIZACIÓN DE TOKENS Y RECURSOS

El proyecto ha consumido anteriormente una cantidad
considerable de tokens.

Aplica una política de eficiencia:

- Máximo 2 subagentes simultáneos.
- Reutiliza las investigaciones existentes.
- Evita leer repetidamente archivos completos.
- Utiliza búsquedas específicas.
- Consulta diferencias mediante Git.
- Limita la salida de logs.
- Guarda resultados extensos en archivos locales.
- Devuelve únicamente resúmenes relevantes al contexto.
- Reutiliza dependencias instaladas.
- Evita reconstrucciones innecesarias.
- Utiliza caché con invalidación correcta.
- Emplea modelos económicos para tareas rutinarias
  cuando estén disponibles.
- Reserva razonamiento avanzado para problemas difíciles.
- Utiliza el disco D: para herramientas y cachés grandes
  cuando esté disponible y configurado.

No reduzcas la calidad de las pruebas para ahorrar tokens.

# 5. AGENTES ESPECIALIZADOS

Reutiliza los agentes y skills existentes.

Evalúa y completa las responsabilidades de:

- Master Architect.
- Compiler Engineer.
- Runtime Engineer.
- Asset Pipeline Engineer.
- Blender Engineer.
- Roblox Studio Engineer.
- Retro Platform Engineer.
- Dependency Engineer.
- Performance Engineer.
- Fidelity Engineer.
- Playability Engineer.
- Quality Assurance Engineer.
- Documentation Engineer.
- Release Engineer.
- Independent Auditor.

No crees agentes redundantes.

Cada agente debe entregar:

- Objetivo.
- Archivos modificados.
- Implementación realizada.
- Pruebas ejecutadas.
- Resultados.
- Evidencias.
- Limitaciones.
- Bloqueos.

El agente principal debe verificar los resultados de
cada subagente antes de integrarlos.

# 6. FASE 0 — AUDITORÍA INICIAL

Realiza una auditoría completa del estado actual.

Identifica:

- Código incompleto.
- TODO.
- FIXME.
- Implementaciones provisionales.
- Funciones vacías.
- Excepciones ignoradas.
- Pruebas omitidas.
- Dependencias innecesarias.
- Configuraciones específicas del ordenador.
- Rutas absolutas.
- Archivos huérfanos.
- Documentación desactualizada.
- Funcionalidades que solo funcionan con ejemplos
  preparados específicamente.
- Diferencias entre las capacidades anunciadas y reales.

Clasifica cada hallazgo:

- CRITICAL
- HIGH
- MEDIUM
- LOW
- INFORMATIONAL

Registra cada problema con un identificador único,
prioridad, causa raíz y criterio de resolución.

# 7. FASE 1 — DEPENDENCIAS Y ENTORNO

Audita todas las dependencias actuales:

- Python.
- Lua.
- Luau.
- Rojo.
- Luau LSP.
- Roblox Types.
- LLVM-MinGW.
- Blender.
- Node.js.
- TypeScript.
- .NET SDK.
- Roslyn.
- Godot.
- GBDK.
- PVSnesLib.
- Mesen.
- FFmpeg.
- Pillow.
- REA.
- Ghidra.
- JDK.
- ReversePort.
- REA-Games.

Comprueba especialmente las herramientas que aparecían
como UNMANAGED:

- luau
- rojo
- luau-lsp
- roblox-types
- llvm-mingw
- blender

Implementa un gestor de dependencias capaz de:

- Detectar instalaciones existentes.
- Identificar versiones.
- Verificar integridad.
- Importar instalaciones compatibles cuando sea seguro.
- Diferenciar instalaciones externas y gestionadas.
- Detectar incompatibilidades.
- Reparar instalaciones dañadas.
- Evitar instalaciones duplicadas.
- Verificar SHA-256 cuando esté disponible.
- Mantener versiones reproducibles.
- Permitir directorios configurables.
- Funcionar sin depender de rutas personales.

Estados recomendados:

- MANAGED
- EXTERNAL_VERIFIED
- VERSION_MISMATCH
- MISSING
- CORRUPTED
- UNSUPPORTED
- UNVERIFIED

No marques una herramienta como gestionada sin comprobar
su procedencia y estado.

Completa y verifica los comandos de diagnóstico e
instalación existentes.

# 8. FASE 2 — ESTABILIZACIÓN DEL CORE

Audita y termina:

- Configuration Manager.
- Project Manager.
- Adapter Registry.
- Plugin Registry.
- Dependency Manager.
- Task Scheduler.
- Cache Manager.
- Checkpoint Manager.
- Error Handler.
- Logging.
- Resource Budgets.
- Cancellation.
- Resume.
- Export Manager.

Comprueba que:

- Una interrupción no corrompa el proyecto.
- Las tareas completadas puedan reutilizarse.
- Los cambios invaliden únicamente la caché afectada.
- Los resultados sean reproducibles.
- No existan escrituras parciales peligrosas.
- Los errores expliquen su causa y posible solución.
- Dos proyectos no mezclen sus archivos.
- Los directorios con espacios funcionen.
- Los nombres Unicode funcionen.
- Los proyectos puedan trasladarse entre equipos.

# 9. FASE 3 — UNIVERSAL IR

Audita Universal IR v3 y su integración con todos
los adaptadores.

Comprueba:

- Esquemas.
- Serialización.
- Deserialización.
- Validación.
- Migraciones.
- Tipos.
- Funciones.
- Variables.
- Eventos.
- Entidades.
- Componentes.
- Temporizadores.
- Máquinas de estados.
- Coordenadas.
- Vectores.
- Matrices.
- Escenas.
- Recursos.
- Animaciones.
- Colisiones.
- Procedencia.

Crea pruebas de round-trip para comprobar que
serializar y reconstruir el IR no modifica su semántica.

Comprueba la compatibilidad entre versiones.

Evita que los adaptadores dependan innecesariamente
de los detalles internos de otros lenguajes.

# 10. FASE 4 — COMPILADORES

Audita todos los compiladores existentes:

- C.
- C++.
- C#.
- Lua.
- Python.
- JavaScript.
- TypeScript.
- GDScript.

Revisa especialmente:

- AST.
- Resolución de símbolos.
- Ámbitos.
- Tipado.
- Conversión numérica.
- Precisión.
- Operaciones binarias.
- Orden de evaluación.
- Funciones.
- Recursión.
- Clases.
- Herencia dentro del subconjunto admitido.
- Arrays.
- Colecciones.
- Referencias.
- Closures.
- Iteradores.
- Corutinas.
- Excepciones.
- Importaciones.
- Módulos.
- Dependencias entre archivos.

Comprueba que las características incompatibles generen
diagnósticos claros con archivo y línea.

No generes silenciosamente código incorrecto.

Ejecuta pruebas diferenciales contra los intérpretes
o compiladores originales.

Añade casos límite, pruebas negativas, mutaciones
y regresiones.

Investiga todas las mutaciones supervivientes y
determina si son equivalentes o representan errores
de cobertura.

# 11. FASE 5 — ADAPTADORES RETRO

Estabiliza los adaptadores existentes:

- Game Boy.
- NES.
- SNES.

Utiliza juegos homebrew originales y sus fuentes
autorizadas.

Comprueba:

- Lectura de formatos.
- Paletas.
- Tiles.
- Tilemaps.
- Sprites.
- Animaciones.
- Transparencias.
- Prioridades.
- Desplazamiento.
- HUD.
- Colisiones.
- Temporización.
- Entrada del jugador.
- Menús.
- Reinicios.
- Condiciones de victoria y derrota.

Ejecuta pruebas contra las referencias originales.

Diferencia expresamente:

- Recursos obtenidos desde la ROM.
- Lógica transformada desde código fuente.
- Lógica implementada manualmente.
- Funcionalidades no soportadas.

Documenta las limitaciones de cada plataforma.

No declares compatibilidad general con cualquier ROM
a partir de los ejemplos homebrew.

# 12. FASE 6 — MOTORES GRÁFICOS

## Godot

Completa y verifica los subconjuntos de:

- GDScript.
- project.godot.
- Escenas 2D y 3D.
- Nodos.
- Transformaciones.
- Cámaras.
- Colisiones.
- Recursos.
- Señales.
- Animaciones.
- Interfaces.
- Materiales.

Utiliza Godot real como referencia.

## Unity

Audita los adaptadores de proyectos fuente:

- C#.
- Escenas.
- GameObjects.
- Transform.
- Componentes.
- Prefabs.
- Cámaras.
- Colisionadores.
- Materiales.
- Sprites.
- Interfaces.

## Unreal Engine

Audita los adaptadores de proyectos fuente:

- C++.
- Actores.
- Componentes.
- Transformaciones.
- Cámaras.
- Colisiones.
- Materiales.
- Interfaces.
- Metadatos de proyectos.

No anuncies soporte de recursos binarios de Unreal
que no hayan sido procesados realmente.

Comprueba B-14.

Si Unity y Unreal oficiales están instalados, ejecuta
pruebas reales contra sus editores.

Si requieren cuentas, licencias o instalaciones que
necesiten intervención del usuario, registra el bloqueo
y continúa con las tareas independientes.

Los motores sin referencia oficial deberán conservar
la clasificación EXPERIMENTAL.

# 13. FASE 7 — UNIVERSAL ASSET ENGINE

Completa la arquitectura de procesamiento de recursos.

## Recursos 2D

- PNG.
- JPEG.
- BMP.
- Sprite sheets.
- Atlas.
- Tilemaps.
- Transparencias.
- Paletas.
- Animaciones por fotogramas.

## Recursos 3D

- OBJ.
- FBX.
- GLTF.
- GLB.
- Archivos Blender compatibles.
- Mallas.
- Normales.
- UV.
- Materiales.
- Texturas.
- Esqueletos.
- Rigs.
- Animaciones.

## Blender

Comprueba mediante Blender real:

- Importación.
- Conversión.
- Transformaciones de coordenadas.
- Escalado.
- Rotaciones.
- Optimización.
- Exportación.
- Reimportación.
- Conservación de geometría.

Implementa manifiestos de recursos con:

- Identificador.
- Archivo de origen.
- Hash.
- Tipo.
- Dimensiones.
- Dependencias.
- Resultado.
- Destino.
- Advertencias.

Implementa detección de duplicados y recursos ausentes.

## Roblox Assets

Separa claramente:

- Conversión local.
- Preparación para importación.
- Importación real en Studio.
- Referencias mediante Asset ID.
- Recursos pendientes de aprobación o subida.

Utiliza los mecanismos oficiales disponibles.

No subas recursos a Roblox ni publiques experiencias
sin autorización explícita.

# 14. FASE 8 — AUDIO ENGINE

Audita y completa:

- WAV.
- OGG.
- MP3.
- FLAC.
- Conversión mediante FFmpeg.
- Frecuencia de muestreo.
- Canales.
- Duración.
- Volumen.
- Normalización configurable.
- Bucles.
- Música.
- Efectos.
- Mezclador de audio.
- Gestión de recursos ausentes.

Comprueba los archivos generados.

Implementa pruebas de reproducción cuando existan
recursos originales y referencias válidas en Roblox.

Diferencia conversión de audio de reproducción real.

# 15. FASE 9 — ROBLOX UNIVERSAL RUNTIME

Audita línea por línea los módulos principales de Luau.

Revisa:

- GameLoop.
- EntitySystem.
- ComponentSystem.
- EventSystem.
- InputSystem.
- SceneManager.
- ResourceManager.
- AnimationSystem.
- AudioSystem.
- CameraSystem.
- StateManager.
- SaveSystem.
- TimeSystem.
- PhysicsSystem.
- UIManager.
- Networking.
- Diagnostics.

Comprueba:

- Paso fijo determinista.
- Independencia del framerate.
- Limpieza de conexiones.
- Liberación de recursos.
- Gestión de errores.
- Transiciones de escenas.
- Reinicios.
- Pausa y reanudación.
- Resoluciones diferentes.
- Compatibilidad de controles.

Verifica los runtimes:

- 2D.
- 2.5D.
- 3D.

Aplica análisis estático de Luau y los tipos oficiales
disponibles de Roblox.

# 16. FASE 10 — PLAYABILITY ENGINE

Revisa los 19 ejemplos registrados históricamente y
todos los ejemplos nuevos que existan en el repositorio.

- cpp_game
- cs_game
- exe_case
- exe_tiles
- game3d
- gb_homebrew
- godot_2d
- godot_3d
- js_game
- lanes25d
- lua_game
- nes_homebrew
- platformer
- python_game
- snes_homebrew
- ts_game
- unity_2d
- unity_3d
- unreal_project

Utiliza Roblox Studio MCP oficial.

Abre únicamente los proyectos generados para pruebas.
No modifiques las experiencias personales del usuario.

Para cada juego que corresponda, ejecuta:

1. Construcción del proyecto.
2. Apertura real en Roblox Studio.
3. Inicio de Play.
4. Verificación del renderizado.
5. Verificación del teclado.
6. Movimiento.
7. Colisiones.
8. Cámara.
9. HUD.
10. Interacciones.
11. Animaciones.
12. Condiciones de victoria y derrota.
13. Reinicio de partida.
14. Segunda partida.
15. Comprobación de consola.
16. Capturas antes y después.
17. Cierre correcto.

Si alguna prueba no corresponde al diseño del ejemplo,
utiliza NOT_APPLICABLE con justificación.

Investiga las capturas negras detectadas anteriormente.

No aceptes una captura negra como evidencia visual válida.

No confundas una ejecución del módulo de lógica con
la ejecución completa del juego.

Estados:

- PLAYABLE
- PLAYABLE_WITH_LIMITATIONS
- PARTIALLY_PLAYABLE
- NOT_PLAYABLE
- NOT_TESTED
- BLOCKED

Nunca marques como PLAYABLE un ejemplo sin pruebas
reales de pantalla y controles.

# 17. FASE 11 — ELIMINACIÓN DE LIMITACIONES

Lee todos los archivos studio-playtest.json.

Obtén todas las limitaciones existentes.

Para cada limitación registra:

- Identificador.
- Ejemplo afectado.
- Descripción.
- Causa raíz.
- Severidad.
- Solución.
- Prueba asociada.
- Estado anterior.
- Estado posterior.

Clasifica las limitaciones en:

- Error real.
- Prueba pendiente.
- Dependencia ausente.
- Característica no implementada.
- Restricción externa.
- Limitación documentada del subconjunto.

Corrige todas las que sean técnicamente solucionables.

No elimines registros de limitaciones sin evidencia.

Genera:

docs/V1_LIMITATIONS_REPORT.md

Incluye una comparación antes y después de cada ejemplo.

# 18. FASE 12 — FIDELITY ENGINE

Completa las métricas independientes de:

- Fidelidad lógica.
- Fidelidad visual.
- Fidelidad física.
- Fidelidad temporal.
- Fidelidad sonora.
- Fidelidad de controles.
- Fidelidad de escenas.
- Fidelidad de recursos.

Utiliza referencias originales autorizadas.

Implementa y valida:

- Trazas deterministas.
- Comparación por campo.
- Comparación de estados.
- Capturas de pantalla.
- Comparación de imágenes.
- Comparación de eventos.
- Comparación de tiempos.
- Pruebas de mutación.
- Secuencias extensas.
- Semillas reproducibles.
- Informes de divergencias.

Define tolerancias justificadas antes de las pruebas.

Diferencia coincidencias exactas de coincidencias con
tolerancia o ventanas temporales.

No declares fidelidad absoluta con pruebas limitadas.

# 19. FASE 13 — REDISEÑO DE LA MATRIZ DE ACEPTACIÓN

Audita especialmente scripts/acceptance.py.

Actualmente algunos criterios pueden depender únicamente
de la existencia de archivos.

Sustituye esos criterios por comprobaciones funcionales
cuando corresponda.

Para cada ejemplo comprueba:

1. La entrada es válida.
2. El adaptador realmente se ejecutó.
3. El IR contiene información válida.
4. El Luau generado compila.
5. El manifiesto de recursos es consistente.
6. El proyecto Rojo puede construirse.
7. Game.rbxl es válido y puede abrirse.
8. Game.rbxlx es válido y puede abrirse.
9. Las pruebas de comportamiento son correctas.
10. El informe de compatibilidad contiene datos reales.
11. El informe de fidelidad contiene resultados medidos.
12. Studio ejecuta el proyecto correctamente.
13. El renderizado está verificado.
14. Los controles están verificados.
15. El reinicio está verificado cuando corresponda.
16. No existen errores críticos de consola.
17. Las evidencias corresponden al código actual.
18. Las limitaciones están documentadas.

Añade pruebas negativas.

La matriz debe detectar y rechazar:

- Archivos vacíos.
- Archivos corruptos.
- Evidencias antiguas incompatibles.
- Informes incompletos.
- Resultados simulados.
- Proyectos sin scripts.
- Recursos ausentes sin documentar.
- Pruebas omitidas presentadas como aprobadas.

Mantén separadas las matrices de:

- Implementación.
- Compatibilidad.
- Aceptación.
- Jugabilidad.
- Fidelidad.
- Preparación para publicación.

# 20. FASE 14 — PRUEBAS EXTERNAS INDEPENDIENTES

Esta es una de las fases más importantes.

Comprueba si RePort Engine funciona con proyectos que
no hayan sido diseñados exclusivamente para sus pruebas.

Selecciona proyectos originales o de código abierto
con licencias compatibles y procedencia verificable.

Objetivos:

- Proyecto externo pequeño en C.
- Proyecto externo pequeño en C++.
- Proyecto externo en Python.
- Proyecto externo en Lua.
- Proyecto externo en JavaScript o TypeScript.
- Proyecto externo Godot 2D.
- Proyecto externo Godot 3D.
- Proyecto homebrew con código fuente disponible.

Registra la versión y procedencia de cada proyecto.

Antes de modificar el framework, ejecuta una prueba
inicial y registra los resultados.

No modifiques artificialmente cada proyecto externo
para hacerlo pasar.

Si existe una incompatibilidad:

1. Identifica la causa.
2. Determina si pertenece al subconjunto admitido.
3. Corrige el framework cuando sea apropiado.
4. Añade una prueba de regresión independiente.
5. Repite la prueba.
6. Documenta cualquier adaptación manual necesaria.

No contabilices código reescrito manualmente como
conversión automática.

No utilices implementaciones específicas para reconocer
un nombre de juego y devolver resultados preparados.

El objetivo es demostrar generalización real.

# 21. FASE 15 — INTEGRACIONES

Audita las integraciones existentes:

- REA.
- ReversePort.
- REA-Games.
- Ghidra.
- Blender.
- FFmpeg.
- Luau.
- Rojo.
- Roblox Studio MCP.
- Godot.
- LLVM.
- Roslyn.

Realiza comprobaciones funcionales con proyectos propios
y fixtures controlados.

Diferencia:

- Instalado.
- Detectado.
- Ejecutable.
- Integrado.
- Probado.
- Verificado.

No declares una integración funcional únicamente porque
su ejecutable exista o responda con una versión.

En los casos de ejecutables y ROMs propios, documenta
con precisión qué archivos fuente, símbolos y metadatos
necesita el adaptador.

Conserva la trazabilidad del código reconstruido.

No declares recuperación del código fuente original
cuando únicamente exista una aproximación.

# 22. FASE 16 — RENDIMIENTO Y MEMORIA

Ejecuta benchmarks reproducibles antes y después
de cualquier optimización.

Mide:

- Tiempo de inspección.
- Tiempo de transformación.
- Tiempo de procesamiento de recursos.
- Tiempo de compilación.
- Tiempo de exportación.
- Tiempo total.
- Memoria de Python.
- Memoria de herramientas externas.
- Uso de CPU.
- Tamaño de salida.
- Efectividad de caché.

Dentro de Roblox Studio mide cuando sea posible:

- FPS.
- Tiempo por fotograma.
- Memoria.
- Cantidad de instancias.
- Coste de renderizado.
- Coste del GameLoop.
- Crecimiento de memoria tras reinicios.
- Conexiones acumuladas.

Ejecuta varias repeticiones y registra mediana,
percentil 95 y contexto del hardware.

Optimiza únicamente problemas medidos.

No sacrifiques fidelidad para mejorar benchmarks.

Genera:

- docs/PERFORMANCE.json
- docs/V1_BENCHMARKS.md

# 23. FASE 17 — DASHBOARD DEFINITIVO

Completa el dashboard existente.

Debe mostrar:

- Versión del framework.
- Estado de las dependencias.
- Integraciones reales.
- Proyectos.
- Adaptadores.
- Lenguajes compatibles.
- Motores compatibles.
- Jugabilidad.
- Fidelidad.
- Limitaciones.
- Resultados de pruebas.
- Rendimiento.
- Bloqueos.
- Preparación para la release.

El dashboard debe obtener información de evidencias
reales y actualizadas.

Diferencia claramente:

- VERIFIED
- PARTIAL
- EXPERIMENTAL
- BLOCKED
- NOT_TESTED
- UNSUPPORTED
- FAILED

Evita mostrar NOT_PROBED como si fuera un fallo.

Permite consultar la causa específica de cada limitación.

Prioriza claridad, presentación profesional, navegación
sencilla y compatibilidad con pantallas pequeñas.

Si existe una interfaz web, utiliza las skills de
frontend-design disponibles y apropiadas.

# 24. FASE 18 — SEGURIDAD Y ROBUSTEZ

Revisa defensivamente:

- Validación de rutas.
- Archivos de entrada no confiables.
- Límites de tamaño.
- Archivos comprimidos.
- Consumo de recursos.
- Procesos externos.
- Timeouts.
- Cancelaciones.
- Dependencias.
- Credenciales.
- Datos personales.
- Archivos temporales.
- Limpieza de proyectos.
- Permisos.
- Validación de manifiestos.

Utiliza fixtures locales controlados para todas
las pruebas.

Evita la ejecución automática de programas desconocidos.

Comprueba que el framework no modifique archivos fuera
de los directorios autorizados.

No implementes mecanismos de evasión de protecciones,
DRM, autenticación o restricciones de acceso.

# 25. FASE 19 — INSTALACIÓN Y DISTRIBUCIÓN

Quiero una experiencia sencilla para usuarios nuevos.

Comprueba desde un entorno limpio:

- Clonación del repositorio.
- Instalación mínima.
- Instalación completa.
- Instalación de dependencias opcionales.
- Diagnóstico del entorno.
- Creación de un proyecto.
- Conversión de un ejemplo.
- Construcción del proyecto Roblox.
- Apertura en Studio.
- Exportación.

Prueba las rutas de distribución:

- Instalación desde código fuente.
- Wheel de Python.
- Source distribution.
- ZIP portátil.

Corrige la dependencia actual del wheel respecto al
repositorio cuando sea técnicamente viable.

El paquete debe incluir los recursos necesarios para
las funciones que promete proporcionar.

Comprueba:

- Runtime Luau.
- Esquemas.
- Plantillas.
- Archivos JavaScript.
- Componentes Roslyn.
- Manifiestos.
- Configuraciones.

No incluyas herramientas externas cuya redistribución
no esté permitida.

Implementa o mejora un asistente de instalación para
Windows mediante PowerShell.

Debe proporcionar mensajes comprensibles y permitir
reparar instalaciones incompletas.

Comprueba Windows, Linux y macOS dentro del alcance
realmente compatible.

# 26. FASE 20 — GITHUB ACTIONS

Comprueba los workflows actuales.

Mantén las verificaciones existentes y amplíalas para:

- Pruebas unitarias.
- Pruebas de integración.
- Compiladores.
- Universal IR.
- Runtimes.
- Validación de esquemas.
- Packaging.
- Instalación limpia.
- Documentación.
- Auditorías.
- Regresiones.
- Dependencias opcionales.
- Pruebas negativas.

Separa explícitamente:

- Pruebas ejecutadas.
- Pruebas aprobadas.
- Pruebas fallidas.
- Pruebas omitidas.
- Pruebas bloqueadas.

No presentes una suite con 81 pruebas omitidas como
si todas hubieran sido ejecutadas.

Ejecuta una suite completa con las herramientas disponibles.

Comprueba GitHub Actions sobre el último commit exacto
que se pretende publicar.

No consideres suficiente el resultado de un commit anterior.

# 27. FASE 21 — AUDITORÍA INDEPENDIENTE FINAL

Utiliza un subagente independiente de solo lectura.

El auditor debe revisar el código sin confiar ciegamente
en README, matrices o informes anteriores.

Debe comprobar:

- Calidad de implementación.
- Errores funcionales.
- Compatibilidad real.
- Cobertura insuficiente.
- Dependencias.
- Reproducibilidad.
- Integridad de evidencias.
- Experiencia de instalación.
- Limitaciones ocultas.
- Código específico de ejemplos.
- Diferencias entre documentación y comportamiento.
- Preparación real para producción.

El auditor debe entregar un informe estructurado.

El agente principal deberá verificar cada hallazgo,
corregir los problemas reales y repetir las pruebas.

Repite la auditoría de los componentes modificados
hasta resolver los hallazgos críticos y altos o
documentar claramente los bloqueos existentes.

# 28. FASE 22 — DOCUMENTACIÓN PROFESIONAL

Actualiza:

- README.md.
- README.es.md.
- CHANGELOG.md.
- ROADMAP.md.
- TASKS.md.
- PROGRESS.md.
- BLOCKERS.md.
- DECISIONS.md.
- memoria.md.
- Documentación técnica.
- Matrices de compatibilidad.
- Documentación del CLI.
- Documentación de adaptadores.
- Guías de instalación.
- Guías de solución de problemas.

Incluye instrucciones reales para:

- Instalar RePort Engine.
- Configurar dependencias.
- Configurar Roblox Studio MCP.
- Crear un proyecto.
- Convertir un proyecto compatible.
- Procesar recursos.
- Generar Game.rbxl.
- Ejecutar pruebas.
- Interpretar informes.
- Añadir un adaptador.
- Crear una integración.
- Contribuir al repositorio.

Incluye ejemplos sencillos en inglés y español.

No utilices insignias que anuncien funcionalidades
sin verificar.

# 29. FASE 23 — PREPARACIÓN DE V1.0.0

Comprueba si existen tags, borradores y releases previas.

Respeta cualquier versión candidata existente.

No sobrescribas tags publicados.

Prepara una nueva versión candidata si los cambios
posteriores a rc.1 lo justifican.

Verifica la coherencia entre:

- pyproject.toml.
- Versión del paquete.
- Versión del plugin.
- CHANGELOG.
- Dashboard.
- CLI.
- GitHub Actions.
- Documentación.

Revisa release.yml.

Actualmente debe comprobarse que el workflow distinga
correctamente entre una versión candidata y una estable.

Genera los paquetes distribuibles y sus hashes SHA-256.

Prepara las notas de publicación y el borrador de release.

No publiques automáticamente una versión estable.
No envíes paquetes a PyPI.
No publiques experiencias en Roblox.

# 30. CRITERIOS OBLIGATORIOS DE V1.0.0

La versión podrá clasificarse como READY_FOR_STABLE
únicamente cuando se cumpla lo siguiente:

- [ ] Todos los componentes anunciados como estables
      tienen evidencia funcional.
- [ ] Ningún error crítico pendiente.
- [ ] Ningún error de severidad alta pendiente.
- [ ] Suite completa ejecutada para el alcance estable.
- [ ] Matriz de aceptación funcional.
- [ ] Sin evidencias falsamente positivas.
- [ ] Instalación limpia comprobada.
- [ ] Distribución reproducible.
- [ ] Dependencias correctamente clasificadas.
- [ ] Integraciones verificadas o declaradas opcionales.
- [ ] Runtime estable.
- [ ] Ejemplos estables realmente jugables.
- [ ] Recursos y controles verificados cuando corresponda.
- [ ] Reinicios comprobados cuando correspondan.
- [ ] Pruebas externas independientes satisfactorias
      para el alcance anunciado.
- [ ] Auditoría independiente completada.
- [ ] GitHub Actions exitoso en el commit final.
- [ ] Documentación actualizada.
- [ ] Limitaciones conocidas publicadas.
- [ ] Paquetes de distribución comprobados.
- [ ] Sin credenciales ni archivos privados.

Las funcionalidades experimentales podrán coexistir
con la versión estable únicamente si están claramente
separadas, documentadas y no comprometen el núcleo.

No declares compatibilidad universal.

No ocultes funcionalidades incompletas.

# 31. INFORME FINAL OBLIGATORIO

Entrega los siguientes informes:

A. RESUMEN EJECUTIVO

- Estado inicial.
- Estado final.
- Cambios realizados.
- Problemas solucionados.
- Bloqueos pendientes.

B. MATRIZ DE TECNOLOGÍAS

Para cada lenguaje, motor y plataforma:

- Estado.
- Subconjunto soportado.
- Funcionalidades reales.
- Pruebas.
- Evidencias.
- Limitaciones.
- Requisitos externos.

C. MATRIZ DE JUGABILIDAD

Para cada ejemplo:

- Conversión.
- Construcción.
- Ejecución en Studio.
- Renderizado.
- Controles.
- Colisiones.
- Reinicio.
- Recursos.
- Limitaciones.
- Resultado.

D. RESULTADOS DE PRUEBAS

- Total descubierto.
- Total ejecutado.
- Total aprobado.
- Total fallido.
- Total omitido.
- Total bloqueado.

E. RENDIMIENTO

- Comparación antes y después.
- Memoria.
- CPU.
- Tiempo de conversión.
- Rendimiento en Roblox Studio.

F. AUDITORÍA FINAL

- Hallazgos.
- Correcciones.
- Evidencia de verificación.
- Riesgos restantes.

G. VEREDICTO

Utiliza exclusivamente uno de estos resultados:

- READY_FOR_STABLE
- READY_FOR_RELEASE_CANDIDATE
- NOT_READY
- BLOCKED

Justifica el veredicto con evidencias.

Incluye el commit final, los resultados de CI y la
ubicación de todos los archivos generados.

# 32. INSTRUCCIÓN FINAL

Lee esta especificación completa antes de comenzar.

Ejecuta todas las fases de manera autónoma, ordenada
y continua dentro de los permisos y recursos disponibles.

No conviertas este encargo en una simple planificación.

No vuelvas a construir desde cero los componentes
que ya funcionan.

Conserva los avances anteriores.

No omitas fases por conveniencia.

No finalices hasta completar todas las tareas disponibles
y documentar los bloqueos reales.

El objetivo es dejar RePort Engine con una base sólida,
estable, profesional, reproducible y preparada para su
primera versión pública 1.0.0.

COMIENZA AHORA.