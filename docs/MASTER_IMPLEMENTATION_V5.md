# REPORT ENGINE — MASTER IMPLEMENTATION V5
## UNIVERSAL COMPILER, RETRO PLATFORMS & GAME ENGINE COMPATIBILITY

> Guardado literalmente desde la instrucción del usuario (2026-12-16). Única modificación: la ruta de un archivo comercial
> local del §13 está redactada, igual que en V4, para no publicarla en el repositorio.

Repositorio oficial:
https://github.com/ImIpscanning/RePort-Engine

Rama de desarrollo: main.

Actúa como un equipo multidisciplinario de ingenieros senior especializados en arquitectura de compiladores, portabilidad de videojuegos, análisis autorizado de software, motores gráficos, sistemas retro, Roblox Studio, Luau, Blender y automatización multiagente.

Tu misión es ampliar considerablemente la compatibilidad real de RePort Engine, conservando todos los avances de V4.

El objetivo no es simplemente reconocer archivos o generar informes de compatibilidad. El objetivo es transformar proyectos compatibles en videojuegos nativos, editables y jugables dentro de Roblox Studio.

---

# 1. RECUPERACIÓN DEL CONTEXTO

Lee completamente:

- CLAUDE.md
- docs/MASTER_SPEC.md
- docs/MASTER_IMPLEMENTATION_V2.md
- docs/MASTER_IMPLEMENTATION_V3.md
- docs/MASTER_IMPLEMENTATION_V3_1.md
- docs/MASTER_IMPLEMENTATION_V4.md
- docs/REQUIREMENTS.md
- docs/COMPATIBILITY_MATRIX.md
- docs/INTEGRATION_MATRIX.md
- docs/LANGUAGE_SUBSETS.md
- docs/ARCHITECTURE.md
- docs/PIPELINE_CONTRACTS.md
- docs/ACCEPTANCE_TESTS.md
- TASKS.md
- PROGRESS.md
- ROADMAP.md
- BLOCKERS.md
- DECISIONS.md
- CHANGELOG.md

Lee los documentos disponibles y registra cualquier archivo ausente.

Guarda este documento como:

`docs/MASTER_IMPLEMENTATION_V5.md`

Inspecciona el código fuente existente y recupera los requisitos pendientes.

No reinicies RePort Engine.

No elimines funcionalidades existentes.

No reconstruyas componentes funcionales sin una justificación técnica.

---

# 2. ESTADO ACTUAL

RePort Engine V4 ya dispone de:

- REA y Ghidra.
- Reconstrucción demostrada de ejecutables propios.
- Reconstrucción de EXE sin símbolos.
- Compilador C → IR → Luau.
- Soporte de arrays globales y hexadecimal.
- Conversión de recursos gráficos.
- EditableImage.
- Rojo.
- Roblox Studio MCP oficial.
- 48 herramientas MCP detectadas anteriormente.
- Runtimes 2D, 2.5D y 3D.
- Comparación automática dentro de Studio.
- Comando report playtest.
- Motor de equivalencia.
- Pruebas de mutación.
- Cobertura mediante llvm-cov.
- Agentes y skills.
- Instalador.
- GitHub Actions con nueve jobs superados anteriormente.
- Detección de ROMs SNES.
- Conversión parcial de tiles y paletas SNES.

Comprueba nuevamente este estado y ejecuta las pruebas de regresión.

Conserva todos los resultados reproducibles y artefactos existentes.

---

# 3. OBJETIVOS OBLIGATORIOS DE V5

Completar o ampliar las siguientes compatibilidades:

| Tecnología | Objetivo |
|---|---|
| Lua | Transformación semántica a Luau |
| SNES | Port nativo desde homebrew |
| Game Boy | Port nativo desde homebrew |
| NES | Port nativo desde homebrew |
| C++ | Frontend semántico |
| C# | Frontend semántico |
| Python | Frontend semántico |
| JavaScript | Frontend semántico |
| TypeScript | Frontend semántico |
| Unity | Adaptador de proyectos fuente |
| Unreal Engine | Adaptador de proyectos fuente |
| Godot | Adaptador de proyectos fuente |

Cada tecnología deberá tener una implementación real, ejemplos originales y pruebas reproducibles.

No marques como compatible un formato únicamente porque puede detectarse.

No inventes compatibilidad con características que no estén implementadas.

---

# 4. INVESTIGACIÓN Y REUTILIZACIÓN

Antes de desarrollar nuevos componentes, investiga herramientas existentes que puedan reutilizarse.

Repositorios principales:

- https://github.com/morluto/rea
- https://github.com/laaielichter/reverseport
- https://github.com/erkamyaman/rea-games
- https://github.com/WojciechJelen/roblox-dev-kit
- https://github.com/llvm/llvm-project
- https://github.com/tree-sitter/tree-sitter
- https://github.com/luau-lang/luau
- https://github.com/rojo-rbx/rojo
- https://github.com/dotnet/roslyn
- https://github.com/microsoft/TypeScript
- https://github.com/godotengine/godot

Investiga también:

- Babel.
- Python AST.
- LibTooling.
- Clang AST.
- Clang JSON AST.
- Parsers de Lua.
- Parsers de GDScript.
- Herramientas oficiales de Unity.
- Herramientas oficiales de Unreal Engine.
- Toolchains de desarrollo homebrew.
- Compiladores retro.
- Herramientas de conversión de sprites y tilemaps.

Comprueba autenticidad, licencias, versiones, interfaces y compatibilidad antes de instalar.

Prioriza la reutilización de componentes existentes.

No instales herramientas innecesarias ni dupliques dependencias.

---

# 5. UNIVERSAL IR V3

Amplía la representación intermedia actual para soportar múltiples lenguajes y motores.

Implementa las siguientes capas:

## Code IR

- Tipos primitivos.
- Tipos compuestos.
- Variables.
- Funciones.
- Módulos.
- Namespaces.
- Clases.
- Métodos.
- Interfaces.
- Estructuras.
- Arrays.
- Diccionarios.
- Enums.
- Expresiones.
- Control de flujo.
- Dependencias.

## Gameplay IR

- Entidades.
- Componentes.
- Estados.
- Eventos.
- Mecánicas.
- Controles.
- Interacciones.
- Reglas.
- Sistemas de progresión.

## Scene IR

- Escenas.
- Niveles.
- Jerarquías.
- Transformaciones.
- Cámaras.
- Iluminación.
- Geometría.
- Colisiones.

## Asset IR

- Sprites.
- Tilemaps.
- Paletas.
- Texturas.
- Modelos.
- Materiales.
- Rigs.
- Animaciones.
- Audio.

## Behavior IR

- Máquinas de estados.
- Temporizadores.
- Eventos.
- Trazas.
- Simulación determinista.
- Resultados esperados.

Cada representación debe disponer de esquemas versionados, validación, serialización y migraciones.

No rompas la compatibilidad con el compilador C existente.

---

# 6. LUA TO LUAU COMPILER

Completa la compatibilidad con proyectos Lua.

Contempla subconjuntos documentados de:

- Lua 5.1.
- Lua 5.2.
- Lua 5.3.
- Lua 5.4.
- LuaJIT.
- Luau.

Implementa:

- Parser.
- AST.
- Análisis semántico.
- Resolución de símbolos.
- Transformación de módulos.
- Funciones.
- Tablas.
- Metatables compatibles.
- Closures.
- Iteradores.
- Coroutines compatibles.
- Operaciones matemáticas.
- Operaciones de bits.
- Diagnósticos.

Identifica diferencias entre las bibliotecas estándar de Lua y las disponibles en Roblox.

Implementa una capa de compatibilidad únicamente para APIs que puedan reproducirse de forma segura.

Crea proyectos originales de prueba.

Ejecuta el Lua original y el Luau generado.

Compara resultados y registra incompatibilidades.

---

# 7. C++ TO LUAU COMPILER

Utiliza LLVM, Clang AST y herramientas compatibles para construir un frontend semántico.

No implementes el compilador mediante sustituciones de texto.

Incluye progresivamente:

- Tipos.
- Variables.
- Funciones.
- Namespaces.
- Structs.
- Clases.
- Métodos.
- Constructores.
- Herencia compatible.
- Polimorfismo compatible.
- Arrays.
- Enums.
- Referencias compatibles.
- Contenedores.
- Operadores.
- Plantillas dentro de un subconjunto limitado.
- Control de flujo.
- Conversiones numéricas.

Identifica características nativas imposibles de representar directamente en Luau.

No simules soporte para punteros arbitrarios, APIs del sistema operativo o gestión nativa de memoria.

Genera diagnósticos claros.

Crea como mínimo:

- Biblioteca matemática.
- Sistema de entidades.
- Máquina de estados.
- Videojuego 2D original.
- Proyecto 3D original.

Compila y ejecuta las referencias autorizadas.

Ejecuta el Luau generado.

Compara resultados mediante Fidelity Engine.

---

# 8. CSHARP TO LUAU COMPILER

Investiga Roslyn y sus interfaces documentadas.

Implementa un frontend C# basado en análisis sintáctico y semántico.

Incluye:

- Clases.
- Structs.
- Interfaces.
- Propiedades.
- Métodos.
- Constructores.
- Enums.
- Colecciones.
- Eventos.
- Delegados compatibles.
- Control de flujo.
- Tipos numéricos.
- Namespaces.
- Herencia compatible.
- Generics limitados.

Construye una capa de adaptación para APIs compatibles con Roblox.

No prometas compatibilidad completa con .NET.

Genera diagnósticos para operaciones que dependan de bibliotecas nativas o servicios incompatibles.

Este frontend deberá servir posteriormente al adaptador de Unity.

Crea proyectos de prueba originales y comparaciones C# versus Luau.

---

# 9. PYTHON TO LUAU COMPILER

Utiliza el AST oficial de Python y análisis semántico.

Admite progresivamente:

- Variables.
- Funciones.
- Clases.
- Listas.
- Diccionarios.
- Tuplas.
- Condiciones.
- Bucles.
- Comprensiones compatibles.
- Imports compatibles.
- Operaciones matemáticas.
- Excepciones dentro de un subconjunto documentado.
- Sistemas de estados.
- Generadores compatibles cuando resulte viable.

Trata explícitamente las diferencias de:

- Indexación.
- Mutabilidad.
- Tipos dinámicos.
- Valores nulos.
- División.
- Operaciones booleanas.
- Identidad de objetos.
- Orden de evaluación.

No dependas de ejecutar Python dentro de Roblox.

El resultado debe ser Luau nativo.

Crea un videojuego original en Python y demuestra su transformación dentro del alcance soportado.

---

# 10. JAVASCRIPT TO LUAU COMPILER

Evalúa Babel, parsers compatibles y herramientas de análisis semántico.

Implementa:

- Variables.
- Funciones.
- Closures.
- Arrays.
- Objetos.
- Clases.
- Métodos.
- Módulos.
- Operadores.
- Condiciones.
- Bucles.
- Eventos.
- Promesas dentro de una capa compatible, cuando resulte viable.

Gestiona explícitamente las diferencias de semántica entre JavaScript y Luau.

No consideres las APIs del navegador o Node.js automáticamente compatibles.

Genera diagnósticos para dependencias no soportadas.

Crea proyectos originales y pruebas JavaScript versus Luau.

---

# 11. TYPESCRIPT TO LUAU COMPILER

Utiliza el compilador oficial de TypeScript o componentes compatibles.

Reutiliza el frontend JavaScript cuando corresponda.

Implementa:

- Análisis de tipos.
- Interfaces.
- Enums.
- Clases.
- Generics compatibles.
- Uniones.
- Tipos opcionales.
- Módulos.
- Funciones.
- Resolución de dependencias.

Utiliza Luau estricto cuando sea viable.

Investiga roblox-ts como candidato de integración y reutilización.

No reinventes funcionalidades que ya puedan utilizarse mediante herramientas mantenidas y compatibles.

Comprueba que la integración produce proyectos Roblox editables.

---

# 12. UNIVERSAL RETRO ADAPTER SDK

Diseña una interfaz común para plataformas retro.

Cada adaptador deberá implementar:

- Detección de formato.
- Perfil de plataforma.
- Capacidades gráficas.
- Resolución.
- Paletas.
- Organización de recursos.
- Controles.
- Temporización.
- Comportamiento.
- Conversión de datos autorizados.
- Generación de Gameplay IR.
- Generación de Scene IR.
- Generación de Asset IR.
- Selección del runtime.
- Validación.

Utiliza ROMs homebrew originales para desarrollar y verificar las integraciones.

El proyecto Roblox generado no debe depender de un emulador para funcionar.

La emulación de una referencia homebrew podrá utilizarse exclusivamente como metodología de comparación durante las pruebas.

---

# 13. SNES ADAPTER V2

Completa el adaptador de Super Nintendo.

Actualmente existe detección de ROMs y conversión parcial de tiles y paletas.

Amplía los componentes pendientes mediante fixtures homebrew controlados.

Contempla:

- Archivos SMC y SFC.
- Perfiles de plataforma.
- Características LoROM y HiROM.
- Representaciones gráficas compatibles.
- Tiles.
- Paletas.
- Sprite sheets.
- Tilemaps.
- Fondos.
- Capas.
- Transparencias.
- Animaciones.
- Parallax.
- Resolución virtual.
- Temporización.
- Controles.
- Colisiones.
- Sistemas de audio compatibles.

Desarrolla una implementación original homebrew que incluya:

- Menú.
- Personaje.
- Movimiento.
- Salto.
- Enemigos ficticios.
- Colisiones.
- Niveles.
- HUD.
- Puntuación.
- Animaciones.
- Música original.
- Efectos de sonido originales.

Valida el flujo desde la entrada homebrew hasta un proyecto nativo de Roblox.

Diferencia claramente qué componentes se importan automáticamente, cuáles requieren adaptación y cuáles permanecen incompatibles.

## Caso local de diagnóstico

Existe el archivo:

`input/[REDACTED]/[REDACTED].SMC` *(ruta redactada en el repositorio público: nombra una ROM comercial local del usuario)*

Conserva su diagnóstico técnico y actualízalo cuando aumenten las capacidades del adaptador SNES.

No utilices el archivo comercial como sustituto del fixture autorizado.

No confundas reconocimiento del archivo con un port exitoso.

---

# 14. GAME BOY ADAPTER

Implementa soporte inicial para proyectos homebrew de Game Boy y, posteriormente, Game Boy Color.

Contempla:

- Archivos GB y GBC.
- Detección de plataforma.
- Resolución virtual.
- Paletas.
- Sprites.
- Tilemaps.
- Ventanas y capas.
- Animaciones.
- Controles.
- Temporización.
- Colisiones.
- Audio compatible.

Crea un videojuego homebrew original con varias escenas y mecánicas verificables.

Adapta sus recursos al runtime Retro 2D.

Genera un proyecto nativo mediante Luau.

Ejecuta el resultado dentro de Roblox Studio.

Compara el comportamiento con la referencia autorizada.

---

# 15. NES ADAPTER

Implementa soporte inicial para proyectos homebrew de NES.

Incluye:

- Reconocimiento de archivos NES.
- Cabeceras compatibles.
- Perfiles de plataforma.
- Tiles.
- Paletas.
- Sprites.
- Tilemaps.
- Scrolling.
- Capas.
- Resolución.
- Controles.
- Animaciones.
- Colisiones.
- Temporización.
- Audio compatible.

Comienza con un fixture original pequeño.

Amplía progresivamente su complejidad.

Documenta los formatos y características probados.

Genera un port nativo en Roblox Studio.

Verifica que no depende de un emulador para ejecutarse.

---

# 16. UNITY TO ROBLOX ADAPTER

Desarrolla un adaptador para proyectos fuente autorizados de Unity.

Reutiliza el frontend C#.

Incluye:

- Escenas.
- Prefabs.
- GameObjects.
- Components.
- Transforms.
- MonoBehaviours compatibles.
- Cámaras.
- Luces.
- Materiales.
- Texturas.
- Modelos.
- Animaciones.
- Colliders.
- Rigidbody.
- UI.
- Audio.
- Eventos.
- Controles.

Utiliza mecanismos oficiales de exportación cuando corresponda.

Construye una tabla de correspondencias entre conceptos de Unity y Roblox.

No declares compatibilidad completa con la API de Unity.

Crea ejemplos originales:

1. Juego 2D.
2. Juego 3D.
3. Escena con modelos y materiales.
4. Sistema de entidades.
5. Proyecto con animaciones.

Transforma los ejemplos a Roblox y comprueba su ejecución.

---

# 17. UNREAL ENGINE TO ROBLOX ADAPTER

Desarrolla un adaptador para proyectos fuente autorizados de Unreal Engine.

Reutiliza el frontend C++.

Contempla:

- Actors.
- Components.
- Levels.
- Transforms.
- Static Meshes.
- Skeletal Meshes.
- Materiales.
- Texturas.
- Luces.
- Cámaras.
- Animation Sequences.
- Colisiones.
- Input.
- Audio.
- Blueprints exportados mediante interfaces oficiales compatibles.

Implementa una representación intermedia independiente de Unreal.

Utiliza formatos de intercambio y mecanismos oficiales.

No prometas transformar automáticamente cualquier Blueprint, plugin nativo o característica gráfica avanzada.

Identifica qué sistemas requieren una adaptación específica.

Crea una escena y un videojuego original de prueba.

Genera un proyecto Roblox jugable dentro del subconjunto soportado.

---

# 18. GODOT TO ROBLOX ADAPTER

Desarrolla un adaptador para proyectos fuente autorizados de Godot.

Implementa un frontend GDScript basado en análisis sintáctico y semántico.

Contempla:

- project.godot.
- Escenas.
- Nodes.
- Node2D.
- Node3D.
- Recursos.
- Transformaciones.
- Señales.
- GDScript.
- Cámaras.
- Sprites.
- Tilemaps.
- Modelos.
- Materiales.
- Animaciones.
- Colisiones.
- Interfaces.
- Audio.

Implementa equivalencias de conceptos compatibles dentro de Roblox.

Crea ejemplos originales:

- Plataformas 2D.
- Juego 3D.
- Escena con señales.
- Escena con animaciones.
- Sistema de estados.

Comprueba su transformación a Luau y ejecución dentro de Roblox Studio.

---

# 19. UNIVERSAL ASSET ENGINE

Conecta los adaptadores de lenguajes y motores al sistema de recursos existente.

Amplía:

- Sprites.
- Tilemaps.
- Paletas.
- Atlas.
- Texturas.
- Materiales.
- Modelos.
- Rigging.
- Animaciones.
- Escenarios.
- Colisiones.
- Audio.
- Interfaces.

Integra Blender, FFmpeg y herramientas compatibles.

Utiliza hashes, deduplicación, caché, metadatos y trazabilidad.

Genera manifiestos de recursos.

Comprueba la conversión mediante fixtures originales.

No declares como importados en Roblox recursos que únicamente se hayan convertido localmente.

---

# 20. ROBLOX NATIVE RUNTIME

Conecta todos los nuevos adaptadores a los runtimes existentes:

- Retro 2D.
- Hybrid 2.5D.
- Universal 3D.

No conviertas automáticamente videojuegos 2D en 3D.

Conserva su estilo visual, resolución, movimiento y temporización cuando resulte técnicamente viable.

Amplía los módulos de:

- Input.
- Entities.
- Components.
- Camera.
- Animation.
- Physics.
- Audio.
- UI.
- Save.
- Scene.
- Events.
- Timers.
- Networking seguro.
- Resources.

El código resultante debe funcionar de forma independiente dentro de Roblox Studio.

No debe necesitar Claude Code permanentemente para ejecutarse.

---

# 21. ROBLOX STUDIO MCP

Utiliza exclusivamente el MCP oficial de Roblox Studio configurado en el proyecto.

Comprueba nuevamente:

- Servidor disponible.
- Studio conectado.
- Herramientas descubiertas.
- Instancia seleccionada.
- Operaciones locales permitidas.

Automatiza las pruebas de los nuevos proyectos mediante report playtest.

Para cada ejemplo:

1. Construye el proyecto.
2. Ábrelo en Studio.
3. Inicia Play.
4. Ejecuta entradas de prueba.
5. Inspecciona la consola.
6. Comprueba la lógica.
7. Comprueba los gráficos.
8. Registra resultados.
9. Corrige diferencias.
10. Ejecuta nuevamente las pruebas.

Preserva los proyectos abiertos por el usuario y sus cambios sin guardar.

No utilices executors de terceros.

No publiques ni subas recursos automáticamente.

---

# 22. FIDELITY ENGINE V3

Extiende el motor de equivalencia para todos los nuevos adaptadores.

Comprueba por separado:

- Fidelidad lógica.
- Fidelidad física.
- Fidelidad visual.
- Fidelidad temporal.
- Fidelidad sonora.
- Fidelidad de jugabilidad.

Utiliza:

- Trazas reproducibles.
- Estados intermedios.
- Comparaciones por campo.
- Framebuffer hashes.
- Capturas reales de Studio.
- Comparaciones de imágenes.
- Pruebas de mutación.
- Casos límite.
- Secuencias extensas.
- Cobertura de código cuando esté disponible.
- Pruebas de regresión.

No confíes exclusivamente en coincidencias de posiciones o puntuaciones.

Diferencia imágenes generadas por la lógica del juego de las imágenes efectivamente renderizadas por Roblox Studio.

Genera informes de divergencia.

No declares equivalencia absoluta basándote en una cantidad limitada de fotogramas.

---

# 23. MATRIZ DE COMPATIBILIDAD REAL

Crea una matriz detallada para cada tecnología.

Estados permitidos:

- NOT_STARTED.
- DETECTED.
- PARTIAL.
- EXPERIMENTAL.
- IMPLEMENTED_NOT_VERIFIED.
- VERIFIED.
- BLOCKED.
- UNSUPPORTED.

Cada frontend y adaptador debe registrar:

- Versiones probadas.
- Características soportadas.
- Características incompatibles.
- Ejemplos disponibles.
- Pruebas.
- Resultados.
- Dependencias.
- Limitaciones.
- Evidencias.

Actualiza automáticamente el dashboard mediante los resultados reales.

No marques un lenguaje entero como compatible únicamente porque una función matemática se transforma correctamente.

---

# 24. NUEVOS AGENTES ESPECIALIZADOS

Reutiliza los agentes existentes.

Amplía o crea agentes cuando falten responsabilidades concretas:

- Universal Compiler Architect.
- Lua Frontend Engineer.
- C++ Frontend Engineer.
- CSharp Frontend Engineer.
- Python Frontend Engineer.
- JavaScript Frontend Engineer.
- TypeScript Frontend Engineer.
- Retro Platform Architect.
- SNES Adapter Engineer.
- Game Boy Adapter Engineer.
- NES Adapter Engineer.
- Unity Adapter Engineer.
- Unreal Adapter Engineer.
- Godot Adapter Engineer.
- Universal IR Engineer.
- Roblox Runtime Engineer.
- Fidelity Engineer.
- Integration QA Engineer.

Cada agente deberá tener contratos claros de entrada, salida, herramientas, pruebas y criterios de aceptación.

No crees agentes redundantes.

No permitas que diferentes agentes modifiquen simultáneamente los mismos archivos sin coordinación.

---

# 25. SKILLS REUTILIZABLES

Crea o amplía las skills necesarias:

- lua-to-luau.
- cpp-to-luau.
- csharp-to-luau.
- python-to-luau.
- javascript-to-luau.
- typescript-to-luau.
- universal-ir.
- retro-platform-adapter.
- snes-homebrew-port.
- gameboy-homebrew-port.
- nes-homebrew-port.
- unity-project-adaptation.
- unreal-project-adaptation.
- godot-project-adaptation.
- differential-testing.
- studio-playtesting.
- visual-equivalence.
- compiler-regression-testing.

Conserva las skills existentes y evita duplicaciones.

Todas deben disponer de instrucciones aplicables al código real del framework.

---

# 26. PRUEBAS DE ACEPTACIÓN OBLIGATORIAS

Crea una matriz con los siguientes casos:

- Lua → Luau.
- C++ → Luau.
- C# → Luau.
- Python → Luau.
- JavaScript → Luau.
- TypeScript → Luau.
- SNES homebrew → Roblox.
- Game Boy homebrew → Roblox.
- NES homebrew → Roblox.
- Unity 2D → Roblox.
- Unity 3D → Roblox.
- Unreal Engine → Roblox.
- Godot 2D → Roblox.
- Godot 3D → Roblox.

Cada caso deberá contar con:

1. Entrada original autorizada.
2. Implementación real del adaptador.
3. Representación intermedia.
4. Código Luau generado.
5. Recursos compatibles.
6. Proyecto Rojo.
7. Game.rbxl.
8. Game.rbxlx.
9. Pruebas de comportamiento.
10. Informe de compatibilidad.
11. Informe de fidelidad.
12. Prueba real en Studio cuando corresponda.

No sustituyas los casos de aceptación por documentación, mocks o demos genéricas que no utilicen el adaptador correspondiente.

---

# 27. GITHUB ACTIONS Y REGRESIONES

Conserva los nueve jobs existentes.

Amplía CI para comprobar:

- Nuevos compiladores.
- Universal IR.
- Adaptadores.
- Conversión gráfica.
- Pruebas retro.
- Pruebas diferenciales.
- Esquemas.
- Seguridad.
- Packaging.
- Documentación.

Mantén compatibilidad con Windows, Linux y macOS dentro del alcance demostrado.

No simules Roblox Studio dentro de CI.

Ejecuta las pruebas de Studio localmente mediante su MCP oficial.

Registra los resultados por plataforma.

---

# 28. OPTIMIZACIÓN DE TOKENS Y RECURSOS

El desarrollo anterior consumió una cantidad considerable de recursos.

En esta versión:

- Evita investigaciones duplicadas.
- Reutiliza resultados persistentes.
- Reutiliza herramientas instaladas.
- No regeneres archivos innecesariamente.
- No reescribas componentes que ya pasan las pruebas.
- Utiliza subagentes con responsabilidades específicas.
- Limita la concurrencia.
- Establece límites de reintentos.
- Utiliza caché.
- Guarda checkpoints.
- Prioriza el disco D: para herramientas y archivos grandes.

Utiliza modelos de menor coste para tareas rutinarias cuando estén disponibles.

Reserva los modelos de razonamiento más avanzados para problemas complejos de semántica, arquitectura y equivalencia.

No reduzcas la calidad de las pruebas para ahorrar recursos.

---

# 29. GIT Y RAMA PRINCIPAL

Quiero mantener una única rama permanente: main.

Comprueba si todos los cambios de V4 están integrados.

No elimines ramas que todavía contengan avances sin integrar.

Trabaja sobre main mediante commits organizados y revisados, respetando los cambios existentes.

Antes de cada push:

- Ejecuta las pruebas correspondientes.
- Revisa los cambios.
- Comprueba que no existan credenciales.
- Comprueba que no existan archivos privados.
- Comprueba que input/ y los recursos no redistribuibles permanezcan fuera del repositorio.
- Actualiza la documentación.

No utilices force push.

No publiques releases estables automáticamente.

---

# 30. MODO AUTÓNOMO CONTINUO

Trabaja de manera continua entre las fases técnicamente disponibles.

Reglas:

1. No te limites a planificar.
2. Implementa y prueba.
3. No esperes otro mensaje para iniciar una tarea independiente.
4. No finalices simplemente porque completaste un lenguaje.
5. No finalices simplemente porque completaste una plataforma.
6. Conserva el progreso.
7. Registra bloqueos reales.
8. Continúa con tareas independientes cuando exista un bloqueo.
9. No inventes resultados.
10. Respeta los permisos del entorno.
11. Solicita los permisos necesarios mediante los mecanismos oficiales.
12. No eludas controles de seguridad.
13. Corrige regresiones.
14. No reduzcas silenciosamente el alcance.
15. Respeta los límites de recursos configurados.

Si ocurre una compactación, recuperación de sesión o interrupción, consulta:

- MASTER_IMPLEMENTATION_V5.md.
- TASKS.md.
- PROGRESS.md.
- BLOCKERS.md.
- DECISIONS.md.

Continúa desde el último checkpoint cuando la sesión y los recursos disponibles lo permitan.

---

# 31. ORDEN PRIORITARIO DE IMPLEMENTACIÓN

## Grupo A — Fundamentos

- Verificar V4.
- Universal IR.
- API de frontends.
- API de adaptadores.

## Grupo B — Retro

- SNES.
- Game Boy.
- NES.
- Retro Runtime.
- Recursos gráficos.
- Pruebas homebrew.

## Grupo C — Compiladores

- Lua.
- C++.
- C#.
- Python.
- JavaScript.
- TypeScript.

## Grupo D — Motores

- Godot.
- Unity.
- Unreal Engine.

## Grupo E — Integración

- Asset Engine.
- Runtimes.
- Roblox Studio.
- Fidelity Engine.
- Playability Engine.

## Grupo F — Estabilidad

- Pruebas.
- Auditoría.
- CI.
- Dashboard.
- Packaging.
- Documentación.
- Versionado.

Paraleliza únicamente las tareas que no tengan dependencias entre sí.

---

# 32. CRITERIOS DE FINALIZACIÓN

Antes de considerar V5 terminado, entrega una tabla con cada tecnología solicitada.

Para cada una indica:

- Estado.
- Subconjunto compatible.
- Archivos implementados.
- Pruebas ejecutadas.
- Resultado real.
- Ejemplo generado.
- Evidencia de ejecución.
- Limitaciones.
- Bloqueos pendientes.

Actualiza:

- README.md.
- README.es.md.
- CHANGELOG.md.
- ROADMAP.md.
- TASKS.md.
- PROGRESS.md.
- BLOCKERS.md.
- docs/REQUIREMENTS.md.
- docs/COMPATIBILITY_MATRIX.md.
- docs/INTEGRATION_MATRIX.md.
- docs/LANGUAGE_SUBSETS.md.
- docs/ACCEPTANCE_TESTS.md.

Realiza una auditoría independiente de los nuevos componentes.

No cambies artificialmente la versión a v1.0.0.

---

# 33. INSTRUCCIÓN FINAL

COMIENZA AHORA.

Conserva absolutamente todos los avances funcionales de RePort Engine V4.

Amplía el compilador.

Completa los adaptadores retro.

Implementa los adaptadores de motores gráficos.

Conecta los recursos.

Genera proyectos nativos.

Ejecuta los proyectos dentro de Roblox Studio.

Comprueba que sean jugables.

Compara su comportamiento con las referencias autorizadas.

Corrige los errores.

Continúa con todas las tareas disponibles dentro de los recursos y permisos existentes.

El objetivo de V5 es convertir RePort Engine en un framework de portabilidad multilenguaje, multiplataforma y multimotor con compatibilidad demostrada, código Luau editable y videojuegos realmente funcionales dentro de Roblox Studio.
