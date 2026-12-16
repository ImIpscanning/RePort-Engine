# REPORT ENGINE — MASTER IMPLEMENTATION V4
## RECONSTRUCCIÓN FIEL, CÓDIGO LIMPIO Y PORT NATIVO A ROBLOX STUDIO

> Especificación recibida del usuario el 2026-12-16, guardada tal cual (§1 lo pide).
> Nota: `docs/MASTER_IMPLEMENTATION_V3.md` y `docs/MASTER_IMPLEMENTATION_V3_1.md`, citados en §1, no existen en el repositorio.
> Estado de cada requisito: `docs/REQUIREMENTS.md` (filas REQ-58 en adelante).

Repositorio: https://github.com/ImIpscanning/RePort-Engine

Continúa el proyecto existente. No lo reinicies ni lo sustituyas por una demostración nueva.

OBJETIVO PRINCIPAL

Desarrollar RePort Engine para analizar videojuegos, reconstruir su lógica recuperable con evidencia, transformarla en código limpio, adaptarla al entorno de Roblox y generar proyectos nativos, editables y jugables dentro de Roblox Studio.

El flujo deseado es:

Entrada → inventario completo → análisis → reconstrucción semántica → código limpio verificable → representación intermedia → adaptación a Roblox → generación de Luau → conversión e integración de recursos → ejecución en Studio → pruebas de equivalencia → corrección de diferencias → exportación → publicación opcional.

No quiero una recreación improvisada que solamente se parezca al juego. No quiero que un agente invente las mecánicas que no pudo comprender. No quiero que un proyecto genérico se presente como el port terminado.

Quiero conservar el comportamiento original mediante reconstrucción, adaptación explícita y validación reproducible.

La fidelidad exacta es un objetivo que debe demostrarse dentro de un alcance definido. No la declares conseguida sin evidencia suficiente.

## 1. RECUPERACIÓN DEL CONTEXTO

Lee los archivos existentes relevantes: CLAUDE.md, README.md, README.es.md, ROADMAP.md, TASKS.md, PROGRESS.md, BLOCKERS.md, DECISIONS.md, CHANGELOG.md, docs/MASTER_SPEC.md, docs/MASTER_IMPLEMENTATION_V2.md, docs/MASTER_IMPLEMENTATION_V3.md, docs/MASTER_IMPLEMENTATION_V3_1.md, docs/REQUIREMENTS.md, docs/INTEGRATION_MATRIX.md, docs/COMPATIBILITY_MATRIX.md, docs/ARCHITECTURE.md, docs/PIPELINE_CONTRACTS.md, docs/ACCEPTANCE_TESTS.md.

No inventes el contenido de archivos ausentes.

Inspecciona el código real, las pruebas, las integraciones y el estado del repositorio antes de modificar la arquitectura.

Guarda esta especificación como: docs/MASTER_IMPLEMENTATION_V4.md

Conserva los requisitos anteriores que no entren en conflicto con esta versión. Esta versión sustituye los requisitos anteriores sobre verificación documental de licencias y refuerza los requisitos de reconstrucción, fidelidad y validación.

Distingue claramente: Implementado. Probado localmente. Integrado. Verificado en Studio. Parcial. Pendiente. Bloqueado.

## 2. COMPROBACIÓN DEL ENTORNO

Comprueba el estado actual de: Python y dependencias del proyecto; REA; Ghidra; JDK; ReversePort; REA-Games; Blender; FFmpeg; Rojo; Luau y sus herramientas disponibles; Clang y otros frontends existentes; Claude Code; MCP oficial de Roblox Studio; Agentes y skills del proyecto.

Anteriormente se informó que el MCP estaba conectado, con una instancia de Studio y 48 herramientas. Trátalo como información histórica: comprueba su estado actual y descubre sus capacidades reales.

No reinstales herramientas que ya funcionan. No inventes APIs, comandos ni capacidades de los conectores.

Si una integración no está disponible: Registra el problema concreto. Identifica las operaciones afectadas. Continúa con tareas independientes. No simules una integración exitosa.

## 3. PRINCIPIO DE RECONSTRUCCIÓN SIN INVENCIONES

El pseudocódigo es evidencia derivada, no una copia perfecta del fuente.

El agente de reconstrucción debe convertirlo en código limpio conservando su semántica demostrable.

No debe: Inventar reglas de gameplay para llenar vacíos. Sustituir funciones desconocidas por implementaciones plausibles. Introducir valores arbitrarios y presentarlos como originales. Eliminar ramas difíciles para que el código compile. Convertir funciones desconocidas en no-ops silenciosos. Sustituir sistemas completos por una demo genérica. Afirmar que recuperó nombres, comentarios o estructuras originales cuando estos fueron inferidos. Presentar pseudocódigo descompilado como fuente original.

Cuando falte evidencia: Identifica exactamente qué se desconoce. Conserva las referencias al material de análisis. Formula hipótesis separadas del código verificado. Busca evidencia adicional mediante análisis y pruebas controladas. Mantén el componente como UNRESOLVED si no puede resolverse.

Las implementaciones experimentales deben quedar identificadas como tales y no incorporarse silenciosamente al resultado fiel.

## 4. INVENTARIO COMPLETO Y COBERTURA

Analiza todo el contenido accesible de la entrada.

Crea un inventario de: Archivos y contenedores. Módulos. Funciones identificadas. Datos y tablas. Recursos. Escenas y niveles. Scripts. Configuración. Dependencias. Servicios externos. Componentes desconocidos.

Cada elemento debe tener un estado explícito: DISCOVERED, ANALYZED, RECONSTRUCTED, ADAPTED, VERIFIED, UNRESOLVED, UNSUPPORTED, NOT_APPLICABLE.

No omitas elementos silenciosamente.

“No aplicable” exige una justificación concreta, por ejemplo una función del instalador que no forma parte del comportamiento del juego.

Distingue cobertura del inventario de cobertura del comportamiento. No afirmes que descubrir todas las funciones demuestra comprenderlas.

Genera: inventory.json, reconstruction-coverage.json, unresolved-components.json, dependency-map.json.

## 5. RECONSTRUCCIÓN SEMÁNTICA A CÓDIGO LIMPIO

Implementa una etapa específica entre el análisis y la generación Luau.

Debe reconstruir, cuando la evidencia lo permita: Flujo de control. Flujo de datos. Parámetros y retornos. Tipos. Estructuras. Estados. Constantes. Tablas. Relaciones entre funciones. Efectos secundarios. Orden de actualización. Dependencias temporales.

Preserva explícitamente: Ancho y signo de enteros. Desbordamientos definidos por la implementación de referencia. Operaciones de bits. Conversiones numéricas. Precisión y redondeo relevantes. Orden de evaluación observable. Aliasing y mutación cuando afecten al resultado. Máquinas de estados. Temporizadores. Generadores aleatorios. Orden de eventos. Serialización y formatos de datos.

No traduzcas operaciones mecánicamente cuando cambie su significado.

Usa nombres descriptivos cuando los originales no estén disponibles, pero identifica esos nombres como asignados durante la reconstrucción.

Separa: A. Representación fiel de bajo nivel. B. Código limpio reconstruido. C. Adaptación al entorno Roblox.

No mezcles la limpieza del código con cambios de comportamiento.

Cada transformación debe poder rastrearse y comprobarse por separado.

## 6. TRAZABILIDAD DE LA RECONSTRUCCIÓN

Para cada unidad reconstruida conserva: Identificador estable. Archivo o módulo de origen. Ubicación de origen cuando esté disponible. Herramienta y versión utilizadas. Evidencia utilizada. Dependencias. Tipos conocidos e inferidos. Suposiciones pendientes. Transformaciones realizadas. Pruebas asociadas. Resultado de validación.

Usa categorías claras: RECOVERED: obtenido directamente del material disponible. INFERRED: deducido y pendiente de validación suficiente. VALIDATED: comprobado dentro de un alcance documentado. ADAPTED: cambiado para funcionar en Roblox. UNRESOLVED: todavía no reconstruido.

No inventes porcentajes de confianza.

Una prueba superada no convierte automáticamente toda una función en equivalente para cualquier entrada.

## 7. VALIDACIÓN ANTES DE TRADUCIR A LUAU

Siempre que exista una referencia ejecutable utilizable en un entorno controlado, compara la reconstrucción con esa referencia.

Utiliza según corresponda: Pruebas diferenciales. Entradas y semillas reproducibles. Capturas de estados. Trazas de eventos. Casos límite. Pruebas de propiedades. Regresiones. Comparación de resultados numéricos. Comparación de secuencias temporales.

Para fragmentos apropiados, evalúa comprobaciones formales acotadas. No presentes pruebas finitas como demostración universal.

Si no puedes ejecutar la referencia: Indica qué validación está disponible. Distingue análisis estático de equivalencia observada. No marques equivalencia dinámica como verificada.

La reconstrucción y la traducción a Luau deben tener resultados de validación separados para localizar dónde aparece una divergencia.

## 8. FLUJO LOCAL SIN VERIFICACIÓN DOCUMENTAL DE LICENCIAS

RePort Engine no será un servicio de verificación legal.

No exijas para el pipeline local: Contratos. Comprobantes de compra. Fotografías de licencias. Validación comercial externa. Declaraciones obligatorias en cada ejecución.

Los campos de licencia y procedencia serán metadatos opcionales. Su ausencia no debe bloquear automáticamente diagnóstico, conversión, pruebas o exportación local.

Actualiza: Esquemas. Migraciones. CLI. Dashboard. Pipeline. Documentación. Pruebas.

Conserva la información existente.

Esta simplificación no concede derechos sobre el contenido ni autoriza su redistribución.

No elimines controles de seguridad, permisos de ejecución ni autenticación de servicios.

No implementes elusión de DRM, cracks, evasión de anticheat ni acceso no autorizado a servicios.

Si un componente no es accesible, registra la limitación y continúa con los componentes que sí puedan procesarse.

## 9. ENTRADAS Y PERFIL TÉCNICO

Contempla mediante adaptadores: Código fuente. Proyectos completos. Ejecutables. Bibliotecas. ROMs. Scripts. Modelos. Sprites. Texturas. Escenarios. Mapas. Audio. Configuraciones.

Aceptar una entrada para diagnóstico no significa que ya exista soporte para convertirla.

Genera un perfil con: Formato y arquitectura. Plataforma y motor. Lenguajes identificados. Dimensionalidad. Recursos. Dependencias. Controles. Renderizado. Física. Audio. Temporización. Servicios externos. Adaptadores aplicables. Limitaciones.

Genera: game-profile.json, compatibility-report.json, compatibility-report.html.

No inventes características que no puedas identificar.

## 10. ESTRATEGIAS DE ADAPTACIÓN

Selecciona la estrategia por componente.

A. Código fuente disponible: Usa parsers y análisis semántico para reconstruir contratos y transformar subconjuntos soportados.

B. Binario disponible: Utiliza análisis estático y resultados de reconstrucción trazables. La ejecución de binarios desconocidos requiere aislamiento adecuado.

C. Recursos disponibles: Convierte los formatos soportados y conserva sus asociaciones con escenas, animaciones y eventos.

D. Dependencias no recuperables: Documenta lo que falta y su impacto. Un reemplazo desarrollado desde especificaciones debe identificarse como implementación nueva, no como código recuperado.

No cambies automáticamente a una recreación aproximada cuando la reconstrucción fiel falle.

Una reimplementación aproximada debe ser un modo separado, explícito y desactivado por defecto para este objetivo.

## 11. INTEGRACIÓN DE HERRAMIENTAS

Conserva y mejora las integraciones existentes con: REA. Ghidra. ReversePort. REA-Games. Blender. FFmpeg. Rojo. Roblox Studio.

Define contratos de entrada y salida versionados.

Registra: Versión. Parámetros. Artefactos. Errores. Duración. Evidencias. Limitaciones.

No marques una herramienta como integrada si solo se menciona en documentación o se utiliza como referencia conceptual.

Valida nuevas capacidades con programas y recursos originales, incluidos ejecutables de prueba y ROMs homebrew reproducibles.

## 12. UNIVERSAL IR

Amplía la representación intermedia con:

Code IR: Funciones, tipos, expresiones, estructuras, módulos y efectos.
Gameplay IR: Entidades, componentes, reglas, estados, eventos y controles.
Scene IR: Escenas, cámaras, transformaciones, geometría e iluminación.
Asset IR: Modelos, sprites, texturas, materiales, animaciones y audio.
Behavior IR: Temporización, secuencias, estados esperados y trazas.

Incluye: Esquemas versionados. Validación. Migraciones. Serialización determinista. Procedencia. Relaciones entre componentes. Extensiones. Diagnósticos. Semántica numérica y temporal.

Preserva proyectos existentes y evita pérdidas silenciosas.

## 13. COMPILACIÓN SEMÁNTICA A LUAU

Desarrolla frontends para subconjuntos documentados de: C. C++. C#. Lua. Luau. JavaScript. TypeScript. Python. GDScript. Rust cuando exista una ruta viable.

Evalúa parsers oficiales, Clang AST, LLVM y Tree-sitter según su función. No confundas un parser sintáctico con un analizador semántico completo.

No utilices sustituciones de texto como compilador principal.

Genera Luau: Legible. Modular. Editable. Tipado cuando sea útil. Con dependencias explícitas. Sin stubs silenciosos. Con referencias de trazabilidad externas al código cuando convenga.

Implementa capas de compatibilidad para las diferencias semánticas que puedan representarse correctamente.

Si una construcción no puede traducirse: Emite un diagnóstico concreto. Identifica los componentes afectados. Evita presentar ese componente como terminado.

## 14. ADAPTADORES DE MOTORES Y PLATAFORMAS

Mantén una API pública extensible.

Contempla: Unity. Unreal Engine. Godot. Source. GameMaker. RPG Maker. Motores personalizados.

Para plataformas retro: NES. SNES. Game Boy. Game Boy Color. Game Boy Advance. Nintendo 64. Sega Mega Drive. Otras mediante adaptadores.

Cada adaptador declarará: Versiones y formatos. Capacidades implementadas. Subconjuntos soportados. Dependencias. Limitaciones. Pruebas. Recursos compatibles. Estrategia de runtime.

Prioriza rutas completas demostrables. No anuncies soporte por detectar una cabecera o generar una carpeta.

## 15. CASO SNES EXISTENTE

Existe una entrada indicada anteriormente: input/[REDACTED]/[REDACTED].SMC *(ruta redactada en el repositorio público: nombra una ROM comercial local del usuario)*

Comprueba si está presente sin inventar su existencia.

Si está disponible: Conserva intacto el original. Identifica formato y características verificables. Genera el inventario. Determina capacidades reales del adaptador. Documenta lógica, datos y recursos todavía no resueltos. Ejecuta las transformaciones implementadas que resulten aplicables. No sustituyas silenciosamente el contenido por una demo. No presentes un informe de detección como un port terminado.

No incorpores la ROM ni recursos comerciales extraídos al repositorio público o a los paquetes de distribución.

Valida las capacidades generales de SNES con fixtures homebrew originales y reproducibles.

## 16. RUNTIMES NATIVOS

Runtime 2D: Resolución virtual. Escalado y alineación de píxeles cuando sea viable. Sprites, atlas y animaciones. Tilemaps. Paletas. Capas y transparencias. Parallax. Cámaras. Colisiones. HUD y menús. Transiciones. Controles. Simulación de paso fijo cuando corresponda.

Runtime 2.5D: Escenarios 3D. Movimiento restringido a planos. Personajes 2D o 3D. Profundidad. Cámaras. Colisiones e iluminación.

Runtime 3D: Entidades y componentes. Escenas. Transformaciones. Cámaras. Movimiento. Física y colisiones. Rigs y animaciones. Materiales. Terrenos. Navegación. Interfaces. Guardado. Streaming y optimización cuando corresponda.

Selecciona entre: Sistemas nativos de Roblox. Simulación personalizada. Adaptación híbrida.

Cuando la física nativa produzca diferencias incompatibles con la referencia, evalúa una simulación propia para los sistemas afectados.

No conviertas automáticamente un juego 2D en uno 3D. No conviertas automáticamente un juego individual en multijugador.

## 17. RECURSOS GRÁFICOS Y AUDIO

Automatiza con herramientas disponibles: Importación. Conversión de geometría. UV. Texturas. Materiales. Rigs. Huesos. Animaciones. Colisiones. Escalas y ejes. Escenas. Audio, bucles y sincronización.

No confundas convertir un archivo local con importarlo correctamente en Roblox.

Conserva archivos editables y manifiestos de correspondencia.

Comprueba: Dimensiones. Transformaciones. Duraciones. Frecuencias. Orden de animación. Eventos asociados. Recursos ausentes. Diferencias introducidas.

No uses IDs de recursos inventados ni recursos genéricos para ocultar fallos de importación.

## 18. INTEGRACIÓN REAL CON ROBLOX STUDIO

Usa el MCP oficial y sus operaciones documentadas disponibles. Mantén Rojo como herramienta de organización y construcción.

Verifica: DataModel. Scripts y ModuleScripts. Workspace. ReplicatedStorage. StarterGui. StarterPlayer. Lighting. SoundService. Cámara. Recursos. Consola. Play Mode. Separación cliente/servidor cuando corresponda.

No dependas de executors externos.

Comprueba los proyectos existentes si están presentes: platformer. lanes25d. game3d. exe_case.

Un archivo construido correctamente no demuestra ejecución correcta.

Si faltan capacidades de automatización, indica qué comprobaciones requieren intervención manual. No fabriques resultados de playtests.

## 19. MOTOR DE FIDELIDAD

Evalúa por separado: Fidelidad lógica. Fidelidad visual. Fidelidad física. Fidelidad temporal. Fidelidad sonora. Fidelidad de controles. Fidelidad de progresión. Fidelidad de estados y persistencia.

Define antes de comparar: Referencia. Versión. Entradas. Semilla. Resolución. Paso de simulación. Duración de prueba. Métricas. Tolerancias justificadas.

Para valores discretos exige igualdad cuando corresponda. Para valores continuos documenta las tolerancias necesarias.

No amplíes tolerancias únicamente para hacer pasar las pruebas. No llames “exacto” a un resultado aproximado.

Utiliza estados: EXACT_ON_TESTED_CASES, WITHIN_DECLARED_TOLERANCES, DIVERGENT, NOT_TESTED, UNRESOLVED.

EXACT_ON_TESTED_CASES solo significa coincidencia en los casos probados, no equivalencia universal.

Genera: fidelity-report.json, fidelity-report.html, divergence-report.json.

## 20. BUCLE DE CORRECCIÓN DE DIVERGENCIAS

Cuando una prueba diverja:
1. Reproduce el fallo.
2. Localiza la primera diferencia observable.
3. Identifica si procede del análisis, reconstrucción, IR, traducción, adaptación, recursos o runtime.
4. Corrige la causa.
5. Ejecuta la prueba afectada.
6. Ejecuta las regresiones pertinentes.
7. Registra la evidencia.

No modifiques el resultado esperado para ocultar un fallo. No reemplaces pruebas reales por mocks. No elimines pruebas difíciles sin una razón documentada.

Mantén límites de reintentos. Si no puedes resolverlo, conserva el fallo visible y continúa con componentes independientes.

## 21. VALIDACIÓN DE JUGABILIDAD

Comprueba según el juego: Inicio. Menús. Entrada del jugador. Movimiento. Cámara. Interacciones. Colisiones. Animaciones. Audio. Estados. Niveles. Progresión. Condiciones de victoria o derrota. Reinicio. Guardado cuando corresponda. Errores del cliente y servidor.

Registra acciones y resultados reales.

Estados: PLAYABLE_VERIFIED, PLAYABLE_WITH_LIMITATIONS, PARTIALLY_PLAYABLE, NOT_PLAYABLE, NOT_TESTED.

La jugabilidad y la fidelidad son criterios distintos: un juego puede funcionar y aun así diferir del original.

Genera: playability-report.json, playability-report.html.

## 22. EXPORTACIÓN

Para los proyectos que puedan construirse genera: Game.rbxl y/o Game.rbxlx mediante herramientas disponibles. Proyecto Rojo. Código Luau. Recursos convertidos. Fuentes editables pertinentes. Manifiesto. Inventario. Informe de reconstrucción. Informe de compatibilidad. Informe de fidelidad. Informe de jugabilidad. Informe de pruebas. Instrucciones reproducibles.

El resultado no debe depender de Claude Code para ejecutarse.

Una exportación parcial debe identificarse como parcial. No entregues un archivo vacío o genérico como resultado completo.

## 23. PUBLICACIÓN OPCIONAL

Separa: Construcción local. Pruebas en Studio. Importación de recursos externos. Publicación de una experiencia.

La publicación no será necesaria para considerar terminada una exportación local.

Prepara el proyecto para publicación cuando se solicite: Revisa errores. Identifica recursos pendientes. Comprueba referencias y configuración. Documenta dependencias. Utiliza herramientas oficiales.

No publiques ni subas recursos automáticamente sin autorización. Si una prueba requiere una subida, explica qué se enviará.

No afirmes que una conversión concede derechos de redistribución o garantiza la aceptación de la plataforma.

## 24. CLI Y DASHBOARD

Conserva compatibilidad con comandos existentes.

Evalúa: report scan, report profile, report compatibility, report reconstruct, report verify, report pipeline, report playtest, report fidelity, report export, report doctor, report resume.

No obligues a ejecutar manualmente cada herramienta del pipeline.

El dashboard debe mostrar: Proyectos. Inventario. Dependencias. Integraciones. Fases. Reconstrucción. Evidencia. Componentes no resueltos. Recursos. Pruebas. Divergencias. Jugabilidad. Fidelidad. Rendimiento. Exportaciones.

Mantén el dashboard local por defecto. No priorices su apariencia sobre el funcionamiento del núcleo.

## 25. AGENTES Y COORDINACIÓN

Inspecciona los agentes y skills existentes. Verifica sus capacidades; no asumas que el número histórico sigue vigente.

Distribuye responsabilidades independientes: Inventario y análisis. Reconstrucción semántica. Validación de reconstrucción. IR y compilación. Adaptadores. Recursos. Runtime Roblox. Playtests. Auditoría.

Mantén un coordinador que revise contratos, dependencias y resultados.

El agente de reconstrucción no puede certificar su trabajo únicamente por considerar que el código “parece correcto”.

Usa revisión independiente y pruebas reproducibles.

No crees agentes decorativos ni duplicados. Evita ediciones concurrentes conflictivas.

## 26. RENDIMIENTO Y RECUPERACIÓN

Implementa: Caché. Procesamiento incremental. Checkpoints. Reanudación. Cancelación. Límites de concurrencia. Presupuestos de memoria y almacenamiento. Límites de reintentos. Limpieza segura de temporales.

Usa rutas configurables. Si existe y resulta apropiado, utiliza D: para artefactos grandes.

Mide los procesos pesados. No repitas análisis costosos cuando las entradas no cambiaron.

## 27. PRUEBAS, GITHUB Y DISTRIBUCIÓN

Conserva las pruebas existentes y añade cobertura significativa para: Migraciones de manifiestos. Ausencia de bloqueos por metadatos de licencia opcionales. Inventario. Reconstrucción. Semántica numérica. IR. Compilación. Adaptadores. Recursos. Runtimes. Studio. Fidelidad. Jugabilidad. Exportación. Recuperación. Seguridad. Packaging.

Comprueba: GitHub Actions. Instalación desde clon. Wheel. ZIP. Integración con Claude Code. Plataformas realmente probadas.

No incluyas credenciales, archivos privados, ROMs comerciales ni recursos que no deban redistribuirse.

Trabaja en una rama de desarrollo y conserva los cambios del usuario. No realices force push ni fusiones automáticas sin autorización.

## 28. EJECUCIÓN CONTINUA

Comienza a implementar; no te limites a proponer un plan.

Continúa entre fases técnicamente disponibles sin pedir confirmación para cada decisión rutinaria dentro del alcance autorizado.

Respeta los permisos reales del entorno.

Mantén actualizados: TASKS.md, PROGRESS.md, BLOCKERS.md, DECISIONS.md, ROADMAP.md, docs/REQUIREMENTS.md.

Ante un bloqueo: Describe la causa. Identifica el impacto. Registra la acción necesaria. Continúa con trabajo independiente.

Si se compacta el contexto, recupera el estado persistente y continúa desde el último checkpoint.

No prometas ejecución indefinida ni ignores límites del entorno. Deja un estado de reanudación preciso cuando sea necesario.

## 29. ORDEN DE IMPLEMENTACIÓN

1. Recuperar el contexto y comprobar el estado real.
2. Ejecutar las pruebas existentes.
3. Verificar MCP y proyectos actuales en Studio.
4. Corregir fallos de base.
5. Eliminar los bloqueos documentales del pipeline local.
6. Implementar inventario y trazabilidad completos.
7. Fortalecer la reconstrucción semántica.
8. Incorporar validación diferencial previa a Luau.
9. Completar IR y compilación.
10. Completar una ruta demostrable de principio a fin.
11. Corregir divergencias de esa ruta.
12. Ampliar adaptadores y recursos.
13. Completar runtimes y validación.
14. Mejorar dashboard y CLI.
15. Verificar packaging y distribución.
16. Auditar los resultados.

No abandones una ruta funcional para acumular adaptadores vacíos.

## 30. CRITERIOS DE TERMINACIÓN

No declares un port completo porque compile o abra Studio.

Para declararlo completo dentro de su alcance: Todos los componentes inventariados tienen un estado justificado. No hay componentes críticos no resueltos. La reconstrucción tiene evidencia trazable. El Luau conserva la semántica validada. Los recursos necesarios están integrados. Los sistemas adaptados tienen diferencias documentadas. El proyecto se ejecutó realmente en Studio. Las pruebas de jugabilidad pasan. Las pruebas de fidelidad cumplen los criterios declarados. La exportación es reproducible. No existen sustituciones silenciosas o resultados inventados.

Para declarar una versión estable del framework: Las capacidades anunciadas funcionan. Hay rutas completas verificadas. La instalación y distribución son reproducibles. Las limitaciones están documentadas.

No es necesario soportar todos los juegos para una versión estable. Sí es necesario no atribuirle capacidades que todavía no tiene.

INSTRUCCIÓN FINAL

Continúa RePort Engine ahora.

Analiza todo el contenido accesible de cada entrada. Reconstruye la lógica con evidencia. Convierte el pseudocódigo en código limpio sin alterar su semántica. Valida la reconstrucción antes de atribuirle equivalencia. Adapta el resultado a Luau y Roblox. Integra los recursos. Prueba el proyecto en Studio. Corrige las divergencias. Exporta resultados editables y verificables.

No inventes las partes que no entiendas. No confundas una aproximación con fidelidad exacta. No sustituyas el juego por una demo y lo presentes como terminado. No ocultes limitaciones.

El resultado buscado es el juego reconstruido con la mayor fidelidad demostrable, ejecutándose de forma nativa en Roblox Studio.
