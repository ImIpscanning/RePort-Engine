# REPORT ENGINE — V1.0.0 FINAL AUTONOMOUS COMPLETION

(Saved from the user's request of 2026-12-20. Complements docs/MASTER_STABILIZATION_V1.md and all earlier specs.)

Repository: https://github.com/ImIpscanning/RePort-Engine · branch `main` · from v1.0.0-rc.1 → next candidate v1.0.0-rc.2 → goal v1.0.0 STABLE.

## 1. Main instruction
Work autonomously all day until v1.0.0 is stabilised. Continue from the current state; do not restart the project, do not
repeat verified work needlessly, do not stop at the end of a phase, do not end the turn only to report progress. Keep all
existing functionality. Deliver a functional, stable, reproducible, maintainable, documented framework usable by others.

## 2. Long-running autonomous mode
Authorised routine operations: read/create/modify files; fix bugs; refactor; unit and integration tests; compile; run local
tests; use installed tools; official Roblox Studio MCP; open/close generated local test places; Blender and FFmpeg; official
docs; research public repositories; download open-source test projects with verified provenance and compatible licences;
install development dependencies inside the project tools directory (respecting environment permissions, verifying
integrity); specialised subagents; organised commits; push to main after verification; GitHub Actions; fix CI; build
distribution packages; prepare draft GitHub Releases.
If an operation needs a permission not held: record the blocker, name the exact permission, continue with independent work.
Never: disable safety mechanisms, accept licences on the user's behalf, enter credentials, access personal accounts
unnecessarily, modify personal Roblox experiences, publish games or assets to Roblox, publish to PyPI, publish the stable
release without confirmation, force push, delete others' local changes, create extra remote branches.

## 3. Mandatory continuity
Persistent task queue; each task: id, priority, state, dependencies, files, acceptance criteria, tests, evidence, result,
blockers. States: NOT_STARTED, IN_PROGRESS, IMPLEMENTED, VERIFIED, FAILED, BLOCKED, PARTIAL, EXPERIMENTAL, NOT_APPLICABLE.
After each task: verify, record evidence, update checkpoint, pick the next task, start it. On a failing test: root cause,
fix, regression test, re-check; after three reasonable attempts change strategy or record the blocker. Recover from
compaction through the persistent documents; on usage limits leave a checkpoint and resume.

## 4. State recovery
Historical reference commit da0af67; always work on current main. Read CLAUDE.md, memoria.md, READMEs, CHANGELOG, ROADMAP,
TASKS, PROGRESS, BLOCKERS, DECISIONS, docs/MASTER_SPEC.md, MASTER_IMPLEMENTATION_V5.md, MASTER_STABILIZATION_V1.md,
RELEASE_CANDIDATE.md, REQUIREMENTS.md, ACCEPTANCE_TESTS.md, COMPATIBILITY_MATRIX.md, INTEGRATION_MATRIX.md,
LANGUAGE_SUBSETS.md, V1_FINAL_CHECKLIST.md, V1_AUDIT.md, V1_KNOWN_LIMITATIONS.md, PERFORMANCE.json, tools.lock.json,
pyproject.toml, .github/workflows/, .claude/. Do not assume earlier reports are still valid; verify real code state.
Historical results (167 Python / 59 Luau tests, wheel install, UIR v3, 18-criterion matrix, runtime fixes, Studio
integration, compilers, retro and engine adapters, equivalence tools, dependency manager) must be re-confirmed by checks.

## 5. Token efficiency
Max two concurrent subagents; none for trivial tasks; no duplicated research; never send the whole repo to context; read
only relevant files; targeted searches; reuse indexes; keep large results on disk; limit command output; summarise passing
tests, full detail only on failure; reuse valid caches; do not reinstall working tools or rebuild unchanged examples;
targeted tests during development, full suite at integration points; keep memoria.md concise; use D: for large tools and
caches. Never reduce test quality or scope to save resources.

## 6. Agent team
Reuse .claude/agents: Master Architect, Compiler, Runtime, Asset Pipeline, Blender, Roblox Studio, Integration,
Performance, Dependency, QA, Documentation, Release engineers, Independent Auditor. Agents work on separate files. The main
agent owns integration, conflict resolution, validation, final tests, code quality and release state. A subagent's claim is
not sufficient evidence.

## 7. Priority 1 — active queue
1. Fix remaining runtime audit findings. 2. Studio visual tests and restarts for all cases. 3. Resolve Game Boy insufficient
visual evidence. 4. Benchmarks median/p95 and dashboard. 5. V1 docs and external project list. 6. Independent final audit
subagent. 7. Prepare v1.0.0-rc.2. Then continue with the rest of this spec.

## 8. Priority 2 — Luau runtime
Resolve all pending runtime audit findings: cleanup on restart, event disconnection, removal of old instances, releasing
references, timer cleanup, animation cancellation, state/scene/physics reset, camera and HUD reset, event and timer error
isolation, field of view, resolutions, keyboard, gamepad and touch where applicable. Review GameLoop, entities/components,
events, scenes, resources, input, animation, audio, camera, state, save, physics, time, UI, networking, diagnostics across
2D, 2.5D and 3D. Negative and regression tests. Stability across many consecutive restarts: instances, connections, timers,
memory, rendered objects and pending tasks must not grow without bound.

## 9. Priority 3 — real playability
Audit all examples (cpp_game, cs_game, exe_case, exe_tiles, game3d, gb_homebrew, godot_2d, godot_3d, js_game, lanes25d,
lua_game, nes_homebrew, platformer, python_game, snes_homebrew, ts_game, unity_2d, unity_3d, unreal_project, and any new
one). For each applicable: build from its documented entry; Game.rbxl; Game.rbxlx; Rojo project; open in Studio; Play;
rendering; camera; real controls; movement; collisions; interactions; scores; win; lose; restart; a second game; console;
verifiable screenshots — via the official Studio MCP. Running the logic module alone is not a playable experience. Black
captures: find the cause and capture again; black, empty or unrepresentative images are not visual evidence.
NOT_APPLICABLE with justification where a feature does not apply.

## 10. Priority 4 — remove limitations
Extract the limitations in every studio-playtest.json into a matrix (id, project, limitation, cause, severity, solution,
test, evidence, final state). Fix solvable ones. Distinguish incomplete features, real bugs, pending tests, external
constraints, subset limits, missing dependencies. Aim for PLAYABLE where criteria are really met; keep
PLAYABLE_WITH_LIMITATIONS for real constraints; never change states artificially or drop limitations for convenience; an
example never played on screen gets no verified playability.

## 11. Priority 5 — Game Boy, NES, SNES
Resolve the insufficient Game Boy visual evidence (two random sequences reached no stable screens): investigate sync,
capture, timing, frame identification, scene stability, input sequences, visual coverage. Keep the original tests; add
complementary deterministic sequences for the missing states; never turn insufficient into passed without new evidence.
Verify NES and SNES: tiles, tilemaps, sprites, palettes, transparency, layers, HUD, scrolling, sprite direction, menus,
restarts, collisions, timing. Only original homebrew and authorised projects. Document the difference between logic
transformed from source and assets taken from the reference build.

## 12. Priority 6 — compilers
Detailed audit of C, C++, C#, Lua, Python, JavaScript, TypeScript, GDScript frontends and the Luau backend: parsing, AST,
symbols, scopes, types, operators, numeric conversion, binary ops, division and modulo, negatives, precision, functions,
recursion, classes, collections, closures, iterators, references, evaluation order, imports, cross-file dependencies,
diagnostics, Luau generation. Investigate surviving mutants (equivalent vs test gaps). Differential and regression tests.
Unsupported constructs: file, line, explanation, suggested alternative. No silently wrong transformations.

## 13. Priority 7 — Universal IR
Stabilise UIR v3: versioned schemas, validation, serialisation, deserialisation, migration, cross-adapter compatibility,
provenance, types, entities, components, events, resources, scenes, transforms, animations, coordinates, dependencies.
Round-trip tests preserving semantics and data. Document the API for future adapters.

## 14. Priority 8 — Unity, Unreal, Godot
Godot (real Godot): 2D, 3D, GDScript, scenes, nodes, signals, transforms, collisions, cameras, resources, UI, animations.
Unity source adapter: C# subset, scenes, GameObjects, components, prefabs, materials, sprites, transforms, cameras,
physics, UI. Unreal source adapter: C++, actors, components, transforms, cameras, materials, collisions, resources, UI.
Do not claim support for real binary maps when only test representations or exported data are supported. Keep B-14 as an
external blocker if the official editors are unavailable; do not install them if they need accounts or pending licence
acceptance. Unity and Unreal stay EXPERIMENTAL until officially validated.

## 15. Priority 9 — 2D and 3D assets
Complete the Universal Asset Engine. Audit PNG, JPEG, BMP, OBJ, FBX, GLTF, GLB, BLEND, WAV, MP3, OGG, FLAC — only advertised
features, plus missing ones needed for stable scope. Verify sprite sheets, atlases, tiles, textures, transparency, models,
normals, UVs, materials, rigs, skeletons, animations, scale, rotation, coordinates, dependencies, duplicates, missing files.
Real Blender via its official API; re-import and geometric comparison where relevant. Do not replace assets with
placeholder cubes/colours without recording it. Separate: original, converted, Roblox-ready, imported, used at runtime
asset. Where an Asset ID or upload is needed, prepare the flow and document the pending step; never publish assets without
authorisation.

## 16. Priority 10 — Audio engine
FFmpeg conversion, format validation, sample rate, channels, duration, configurable normalisation, music, effects, loops,
volume, mixing, missing resources. Check converted files are valid. Distinguish local conversion from real playback in
Roblox. Use original test assets.

## 17. Priority 11 — external tests (mandatory)
Authorised to research and download public test projects with: available source, compatible verifiable licence,
identifiable provenance, reasonable size, no suspicious dependencies, no private files, no external accounts, no protection
to bypass. Prefer MIT, BSD, Apache-2.0, ISC, CC0/public domain, checking asset licences too. At least one per available
category: C, C++, C#, Lua, Python, JavaScript, TypeScript, Godot 2D, Godot 3D, retro homebrew with source. Independent of
RePort. Record repository, author, licence, commit, version, dependencies, features, initial result. Inspect before running
code; isolated environments; verified dependencies; never auto-run unknown programs.
Method: keep an unmodified copy; initial analysis; compatibility check; attempt conversion; record incompatibilities; fix
general RePort problems; add regressions; reconvert; build the Roblox project; verify when feasible. Never rewrite a game by
hand and present it as automatic; no name-specific code. Classify: automatic, with configuration, with manual adaptation,
partial, incompatible, blocked. Produce docs/V1_EXTERNAL_PROJECTS.md and docs/V1_GENERALIZATION_REPORT.md.

## 18. Priority 12 — integrations
Functional audit of REA, ReversePort, REA-Games, Ghidra, LLVM, Clang, Roslyn, Godot, Roblox Studio MCP, Blender, Rojo, Luau,
Luau LSP, FFmpeg, Mesen, GBDK, PVSnesLib — installation is not integration. Controlled tests of detection, availability,
version, interface, input, output, error handling, pipeline integration, reproducibility. For own EXE/ROM tests document
the source, symbols and metadata each path needs. Distinguish extracted assets, transformed logic and manual adaptation.
No claims of full automatic recovery from binaries without evidence.

## 19. Priority 13 — dependency manager
Review the 19 pinned tools and any new ones, especially Luau, Rojo, Luau LSP, Roblox Types, LLVM-MinGW, Blender. Resolve
Luau UNVERIFIED with verifiable provenance/integrity where possible; never invent a version the binary does not expose.
Use manifests, hashes and verified install records. States: MANAGED, EXTERNAL_VERIFIED, VERSION_MISMATCH, MISSING,
CORRUPTED, UNVERIFIED, UNSUPPORTED. Check first install, adoption, repair, controlled reinstall, diagnosis, directory
change, optional dependencies, operation without optional tools. Never remove working external installs.

## 20. Priority 14 — acceptance matrix
Keep and strengthen the 18 criteria: valid input; adapter really run; valid UIR; Luau generated and compilable; consistent
assets; valid Rojo project; valid Game.rbxl; valid Game.rbxlx; behaviour demonstrated; valid compatibility report; fidelity
report with measurements; real Studio run; rendering checked; controls checked; restart checked where applicable; no
critical console errors; current evidence; documented limitations. More negative tests: empty files, corrupt files,
incomplete reports, stale evidence, black captures, wrongly reused captures, fabricated results, missing assets, missing
scripts, invalid projects, skipped results marked passed. No functional criterion passes on file existence alone. Changing
a relevant source or runtime invalidates the affected evidence.

## 21. Priority 15 — fidelity engine
Independently: logic, graphics, physics, timing, controls, assets, audio, scenes. Reproducible metrics using traces,
per-field and state comparison, real captures, image comparison, events, mutation tests, deterministic sequences, edge
cases, reproducible seeds. Tolerances defined before running; no excessive tolerances; distinguish exact matches from
time-window matches; reports explain the first divergence.

## 22. Priority 16 — performance and memory
Benchmarks before/after optimising, several repetitions: median, p95, min, max, memory, CPU, input size, output size,
conversion, compile, asset and total time, cold and warm cache. Separate Python memory from external tools. In Studio where
possible: FPS, frame time, memory, instances, GameLoop cost, render cost, memory growth after restarts, accumulated
connections. Reasonable long runs. Optimise measured problems without sacrificing fidelity. Update docs/PERFORMANCE.json and
docs/V1_BENCHMARKS.md.

## 23. Priority 17 — final dashboard
Professional presentation: version, framework state, release readiness, installed and verified tools, integrations,
languages, engines, platforms, test cases, playability, performance, fidelity, limitations, blockers, audit results,
available evidence. Distinguish not-checked from real failure; show the exact cause of each state; data from generated
reports; no fictitious metrics or arbitrary percentages. Use frontend-design for a web UI where available and appropriate.

## 24. Priority 18 — installation and packaging
From a clean environment: download, minimal install, full install, optional dependencies, diagnosis, project creation,
conversion, build, export, opening in Studio. Check wheel, sdist, portable ZIP, install from GitHub, install outside the
repo, paths with spaces, Unicode paths, non-admin install. Package includes Luau runtime, schemas, templates, internal
resources, JS files, Roslyn components, manifests, configurations. Improve the Windows installer: diagnosis, install,
repair, tool selection, path configuration, final check, clear error messages. Do not distribute external tools without
checking redistribution terms.

## 25. Priority 19 — security and robustness
Defensive review: input validation, manifest validation, authorised directories, dependency integrity, resource limits,
temp files, safe file handling, external processes, timeouts, cancellation, credential protection, no private paths,
error handling, recovery from interruptions. Local controlled fixtures only; never auto-run unknown binaries; no DRM,
authentication, protective-encryption or access-restriction bypass. The public repo must contain no tokens, passwords,
credentials, personal files, commercial ROMs, private assets or non-redistributable builds.

## 26. Priority 20 — GitHub Actions
Check every workflow; extend: unit, integration, runtime, compiler, asset, regression, packaging, installation,
documentation, dependency, negative tests, release validation. Keep Windows, Linux and macOS compatibility. Fix real CI
errors; never delete jobs to get green. Distinguish passed, failed, skipped, blocked, cancelled, not executed. Verify the
exact commit used for the candidate.

## 27. Priority 21 — final independent audit
After the fixes, a read-only independent subagent inspects architecture, core, compilers, UIR, adapters, runtime, assets,
integrations, security, performance, packaging, install experience, docs, evidence, advertised compatibility, external
cases, release readiness — checking real code and results, not only reports. Severities CRITICAL, HIGH, MEDIUM, LOW,
INFORMATIONAL; per finding: file, line, description, impact, reproduction, recommended fix, post-fix evidence. Main agent
fixes all solvable CRITICAL and HIGH, reruns affected tests, reviews the changes again. Produce docs/V1_FINAL_AUDIT.md.

## 28. Priority 22 — final documentation
Update README.md, README.es.md, CHANGELOG.md, ROADMAP.md, TASKS.md, PROGRESS.md, BLOCKERS.md, DECISIONS.md, memoria.md,
docs/REQUIREMENTS.md, ACCEPTANCE_TESTS.md, COMPATIBILITY_MATRIX.md, INTEGRATION_MATRIX.md, LANGUAGE_SUBSETS.md,
V1_FINAL_CHECKLIST.md, V1_KNOWN_LIMITATIONS.md, V1_RELEASE_READINESS.md, V1_FINAL_AUDIT.md, V1_EXTERNAL_PROJECTS.md,
V1_BENCHMARKS.md. Guides in Spanish and English: quick install, full install, requirements, configuration, first project,
code conversion, asset processing, Roblox project generation, Studio MCP, running tests, reading reports, troubleshooting,
writing adapters, contributing. Only commands actually checked; no unsupported claims.

## 29. Priority 23 — versioning
Check the current version first. Prepare v1.0.0-rc.2 if it does not exist. Consistency across pyproject.toml, CLI, plugin,
dashboard, README, CHANGELOG, workflows, docs, distribution metadata. release.yml distinguishes alpha, beta, RC, stable.
Never overwrite tags or releases. Produce wheel, sdist, portable ZIP, SHA256SUMS, release notes, compatibility report,
limitations report. Prepare the files for v1.0.0 stable; if every criterion is met leave it ready for final approval and
manual publication.

## 30. Final acceptance criteria
READY_FOR_STABLE only when every mandatory stable-scope requirement is verified:
zero open CRITICAL; zero open HIGH; compilers stable within their subsets; UIR validated; 2D/2.5D/3D runtimes verified;
18-criterion matrix applied; stable projects playable in Studio; applicable restarts verified; current visual evidence;
regression tests passing; dependencies classified; clean install checked; wheel works outside the repo; distribution
packages verified; independent external tests passing for advertised capabilities; independent audit done; complete docs;
dashboard updated; performance measured; CI green on the final commit; known limitations documented; no private files or
credentials; no fictitious results; experimental features identified and separated from the stable core. Experimental
features may ship with 1.0.0 if clearly marked and harmless to the core. Never relabel a broken feature as experimental
just to pass the checklist.

## 31. Mandatory final report (Spanish)
1 Executive summary (initial and final state, work done, problems fixed, blockers). 2 Compatibility matrix (C, C++, C#, Lua,
Python, JavaScript, TypeScript, GDScript, Game Boy, NES, SNES, Godot, Unity, Unreal). 3 Playability matrix (all examples:
controls, screen, collisions, camera, restarts, limitations, final state). 4 Tests (discovered, run, passed, failed,
skipped, blocked, mutations detected, evidence). 5 Performance (before/after, FPS, memory, CPU, median, p95). 6 Audit
(findings, severity, fixes, remaining risks). 7 GitHub (final commit, main, Actions, packages, prepared version).
8 Verdict: exactly one of READY_FOR_STABLE / READY_FOR_RELEASE_CANDIDATE / NOT_READY / BLOCKED, justified with evidence.
If not ready, do every further independent fix within reach first.

## 32. Autonomous completion rule
Do not finish just because a compiler works, an example works, Actions are green, a phase ended, docs were generated, a
commit was made, the candidate is ready, a subagent finished, an isolated blocker appeared or an optional install needs
intervention. Continue while relevant, authorised, technically available work remains; after each phase review the
checklist and start the next. Fix solvable bugs, run available tests, record pending evidence, update stale docs. Never
invent results to close the project. Do not start V2 or add features outside V1 stabilisation scope.

## 33. Final goal
RePort Engine as close as possible to a stable v1.0.0, with every technically available task completed, verified and
documented, usable by other developers from a clean install. Update memoria.md after every major milestone.
