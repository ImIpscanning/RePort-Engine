"""Generates .claude/agents/*.md and .claude/skills/*/SKILL.md from the tables below (single source of truth).
Re-run after editing: python scripts/gen_claude_config.py"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RO = "Read, Grep, Glob"
RW = "Read, Grep, Glob, Edit, Write, Bash"

# name: (description, tools, inputs, outputs, acceptance)
AGENTS = {
    "master-architect": ("Coordinates phases, checks every change against docs/MASTER_SPEC.md and docs/REQUIREMENTS.md", RW,
                         "MASTER_SPEC, TASKS, PROGRESS", "updated TASKS/PROGRESS/DECISIONS", "every REQ has status + evidence"),
    "dependency-researcher": ("Researches upstream repos, licenses, versions and compatibility", RO + ", WebFetch, WebSearch",
                              "a repo/tool name", "entry in docs/DEPENDENCIES.md (url, license, version/commit, verdict)", "license and pinned version recorded"),
    "environment-agent": ("Checks Windows tools via `python -m report doctor`", RO + ", Bash", "none", "doctor JSON + BLOCKERS entries", "missing tools listed with install source"),
    "game-format-agent": ("Extends report/detect.py with evidence-based detectors", RW, "sample project tree", "detector + test", "no support claimed without an adapter"),
    "rea-integration-agent": ("Imports documented REA output for authorized local binaries", RW, "REA output files", "integrations/rea adapter + test", "only consumes documented output; never runs unknown binaries"),
    "reconstruction-agent": ("Organizes authorized reconstructed code with provenance and uncertainty notes", RW, "analysis output", "traceability records", "never labels reconstruction as original source"),
    "compiler-architect": ("Owns report/compiler.py: C subset -> IR -> Luau", RW, "source files", "compiler change + tests", "semantics documented in docs/LANGUAGE_SUBSETS.md; tests pass"),
    "runtime-architect": ("Owns runtime/ Luau modules", RW, "game requirements", "Luau modules", "deterministic fixed-step; no Roblox physics substituted for game logic"),
    "physics-agent": ("Deterministic physics in ported logic or runtime/physics", RW, "physics spec", "module + trace test", "integer/fixed-point where reference is"),
    "graphics-agent": ("Rendering, cameras, sprites in runtime/2d and runtime/3d", RW, "assets + config", "renderer modules", "2D stays 2D"),
    "blender-agent": ("Model conversion via Blender Python API (blender --background)", RW, "authorized models", "glTF/FBX/OBJ + loss report", "blocked until Blender installed"),
    "audio-agent": ("Audio conversion via ffmpeg", RW, "authorized audio", "converted files + manifest", "never uploads"),
    "roblox-studio-agent": ("Builds places (report build) and tests in Studio via the official Studio MCP when configured", RW, "output/place", "place + test log", "no publishing/upload without explicit user approval"),
    "networking-agent": ("Client/server split for own multiplayer games", RW, "game design", "RemoteEvent layer", "server-authoritative, validates client input"),
    "equivalence-agent": ("Runs `report test`, interprets verdicts", RW, "traces", "equivalence_report.json", "never invents fidelity numbers"),
    "performance-agent": ("Measures pipeline time/memory and in-Studio frame time", RO + ", Bash", "project", "perf report", "works on GTX 1050-class hardware"),
    "security-compliance-agent": ("Reviews manifests, licenses, file handling, dependencies", RO, "repo", "findings list", "no DRM circumvention; inputs treated as data"),
    "qa-agent": ("Runs `python -m unittest discover -s tests` and acceptance checks", RO + ", Bash", "repo", "pass/fail with output", "reports real results only"),
    "documentation-agent": ("Keeps README, docs/ and PROGRESS.md in sync with code", RW, "repo", "docs", "no doc claims a feature without a test or evidence"),
    "ir-architect": ("Owns the IR schema (report/compiler.py IR_*, validate_ir) and its versioning", RW, "language frontends", "IR change + tests", "validate_ir passes; IR_VERSION bumped on breaking change"),
    "reverseport-engineer": ("Applies ReversePort's trace-compare/visual-diff design to report/equivalence.py (MIT, design reuse only)", RW, "docs/UPSTREAM_RESEARCH.md", "equivalence features + tests", "mutation tests prove each new check can fail"),
    "rea-games-engineer": ("Writes GAME.md behaviour specs and record/verify traces per REA-Games method", RW, "reference game", "GAME.md + trace spec in report.game.json", "trace covers every listed behaviour"),
    "hybrid-runtime-engineer": ("Owns runtime/2.5d", RW, "2.5D game", "Luau modules + luau tests", "lane logic pure + tested; type-clean"),
    "runtime3d-engineer": ("Owns runtime/3d", RW, "3D game", "Luau modules + luau tests", "coords/physics pure + tested; type-clean"),
    "asset-engineer": ("Owns report/assets.py and the asset manifest", RW, "authorized assets", "manifest + converters", "hash/licence/authorization recorded per asset"),
    "animation-engineer": ("Rigs and animation clips through Blender + runtime/common/Animation.luau", RW, "rigged models", "converted clips + reports", "bone hierarchy and frame ranges verified on re-import"),
    "roblox-builder": ("Builds places (report build/pipeline), Rojo, type checks with luau-lsp", RW, "project", "Game.rbxl/.rbxlx + typecheck report", "0 type diagnostics"),
}

SKILLS = {
    "report-orchestrator": "Run everything with `report pipeline <authorized-source-dir> <project-dir>` (resumable; `report status|resume|diagnostics <project>`). Outside a clone use the plugin launcher `report` (bin/report).",
    "dependency-research": "New external tools go in tools.lock.json (official URL, version, licence, publisher sha256) and docs/DEPENDENCIES.md; install with `report setup <tool>`; ask the user first.",
    "game-format-detection": "python -m report inspect <proj>. Add detectors to report/detect.py ENGINE_MARKERS with a test; mark support honestly.",
    "authorized-analysis-integration": "Only import documented output from authorized tools (e.g. REA) for inputs whose manifest authorizes it. Never run unknown binaries.",
    "code-reconstruction": "From REA/Ghidra pseudocode (rea.decompile) to the C subset, clean-room: never read the original source. Provenance comment per function (evidence id + address), RECONSTRUCTION.md with uncertainties; verify against the binary with report.game.json oracle_exe (see examples/exe_case).",
    "semantic-analysis": "Typer in report/compiler.py: scopes, types (int/float/bool), coercions. Extend with tests.",
    "universal-game-ir": "Universal IR v3 = report/uir.py (layers code/gameplay/scene/assets/behavior; code dialects c-ir-0.2 = report/compiler.py IR, dyn-1 = Python/Lua frontends). uir.validate must return []; uir.migrate upgrades bare C IR; export_json_schemas writes the JSON Schemas.",
    "cpp-to-luau": "report/cppfront.py reads clang++ -ast-dump=json into UIR dyn-1; report/luau_dyn.py emits Luau. Subset: docs/subsets/cpp.md. Prove a change with scripts/cpp_evidence.py examples/cpp_game (clang++ build vs luau) and tests/test_cpp.py.",
    "csharp-to-luau": "report/csfront.py dumps the Roslyn syntax tree (report/roslyn/CsDump.cs, built with the .NET SDK from `report setup dotnet`) into UIR dyn-1; report/luau_dyn.py emits Luau. Subset: docs/subsets/csharp.md. Prove with scripts/cs_evidence.py examples/cs_game and tests/test_cs.py.",
    "javascript-typescript-to-luau": "report/jsfront.py (+ report/js_ast.js, run by node) lowers JS/TS into UIR dyn-1; TS types are erased. Subsets: docs/subsets/javascript.md, typescript.md (with the roblox-ts evaluation). Prove with scripts/js_evidence.py examples/js_game|ts_game and tests/test_js.py.",
    "unity-unreal-adapters": "report/unity.py (Unity YAML scenes/prefabs, .meta GUIDs, MonoBehaviour subset through the C# frontend + a UnityEngine stand-in) and report/unreal.py (.uproject/ini, UCLASS macros stripped, C++ gameplay through cppfront, .uasset/.umap not converted). report.game.json `engine` routes `report pipeline` through them. References run against RePort's stand-ins, not the real engines: say so. Docs: docs/adapters/unity.md, unreal.md; prove with scripts/engine_evidence.py and tests/test_engines.py.",
    "nes-snes-homebrew-port": "examples/nes_homebrew (GBDK-2020 mos6502:nes) and examples/snes_homebrew (PVSnesLib, build.py): game.c (C subset) is the logic of both the ROM and the Luau port; report.game.json `retro` names ROM, symbols (.noi / WLA .sym), counter, fields. Prove with scripts/gb_evidence.py <case> (Mesen2 reference: logic, visual via TileScreen.composePal/composeLayers, mutations, coverage) and tests/test_v5.py NesAdapter/SnesAdapter. Never ship the emulator.",
    "lua-to-luau": "report/luafront.py parses Lua 5.1-5.4/LuaJIT into UIR dyn-1, report/luau_dyn.py emits Luau. Subset and rewrites: docs/LANGUAGE_SUBSETS.md. Prove a change with scripts/dyn_evidence.py examples/lua_game (Lua 5.4 from `report setup lua` vs luau) and tests/test_v5.py LuaFrontend.",
    "python-to-luau": "report/pyfront.py lowers CPython ast to UIR dyn-1, report/luau_dyn.py emits Luau with named helpers for Python semantics. Subset: docs/LANGUAGE_SUBSETS.md. Prove a change with scripts/dyn_evidence.py examples/python_game and tests/test_v5.py PythonFrontend.",
    "gameboy-homebrew-port": "examples/gb_homebrew: game.c (C subset) is the logic of both the GBDK ROM and the Luau port; report.game.json `retro` block names the ROM, .noi symbols, step counter and fields. Prove with scripts/gb_evidence.py (ROM in Mesen2 vs Luau: logic, visual, mutations, coverage) and tests/test_v5.py GameBoyAdapter. Never ship the emulator.",
    "retro-platform-adapter": "report/retro.py ADAPTERS: detect(rom) -> header, extract(rom, symbols, spec) -> tiles/palette/maps, reference = mesen_trace (headless, DMG forced). Output goes to GameConfig.gfx and output/retro/scene.uir.json (uir.validate == []). Adapters: gb, nes, snes (homebrew with its C source + symbols only; no CPU code is translated).",
    "roblox-runtime-development": "runtime/common + runtime/2d|2.5d|3d Luau modules, chosen by report.game.json kind; fixed-step GameLoop; gameplay stays in the port (Physics3D native mode only by opt-in). Test pure modules in tests/luau.",
    "retro-2d-rendering": "runtime/2d/Renderer2D.luau: XY plane, fixed side camera, studY = -gameY.",
    "3d-engine-adaptation": "runtime/3d (Coords, Physics3D, Camera3D, Renderer3D); examples/game3d. Roblox is Y-up, 1 stud = 0.28 m; convert units in Coords, never in game logic.",
    "deterministic-physics": "Use the reference's number model (e.g. fixed-point ints as in examples/platformer/game.c). Verify with `report test` traces.",
    "sprite-and-tilemap-processing": "report/assets.py slice_sheet (Pillow, no resampling) and scan (hash, dedupe, license).",
    "blender-asset-conversion": "`report assets` converts authorized glTF/OBJ/FBX/.blend via report/blender.py (FBX + .blend, verified by re-import). Meshes > 20k tris are flagged incompatible.",
    "animation-conversion": "Armatures and actions survive report/blender.py conversion (bones + frame range verified on re-import); runtime/common/Animation.luau plays frame-based clips. Studio import of rigs is not verified yet.",
    "audio-conversion": "report assets converts authorized wav/ogg/mp3/flac in input/ to OGG Vorbis (44.1 kHz, q5, mono kept mono) in output/audio/ via report/audio.py (ffmpeg/ffprobe), re-probes the output, reports peak/mean dBFS and Roblox limits (7 min, 20 MB), and records status in output/asset_manifest.json. Best status is converted-locally: upload needs explicit user approval. See docs/AUDIO.md.",
    "roblox-studio-integration": "Open output/place/Game.rbxl(x) in Studio. Tests in Studio need Studio running with 'Enable Studio as MCP server'; `report integrations` shows the live state. Never publish/upload without approval.",
    "rojo-project-builder": "report build writes output/place/default.project.json + src/; `rojo build` produces Game.rbxl when rojo is installed.",
    "game-equivalence-testing": "Add a `trace` block to report.game.json; `report test` runs the reference (C build, or the own EXE via oracle_exe) and the Luau port on the same inputs and compares frame by frame. Prove checks can fail with a mutation.",
    "performance-profiling": "python scripts/benchmark.py measures pipeline phases (time, peak memory); in-Studio frame time is not measured yet.",
    "automatic-project-recovery": "Checkpoints in <proj>/.report/state.json; `report resume` reruns only pending/failed phases.",
    "rea-integration": "report/rea.py runs allowlisted read-only REA commands (tools/rea, Node in tools/node) on authorized artifacts; evidence is validated (format 2, sha256 of the file) and stored with a provenance index.",
    "roblox-studio-mcp": "Official Studio MCP only: report/studio_mcp.py or the Roblox_Studio server in .mcp.json. Needs Studio running with 'Enable Studio as MCP server'. Never calls insert_asset/upload_image/open_cloud_invoke/submit_feedback.",
    "roblox-type-validation": "report/studio.typecheck: rojo sourcemap + luau-lsp analyze --platform=roblox with pinned definitions. luau-lsp exits 0 on errors: count diagnostic lines.",
    "blender-automation": "report/blender.py: headless Blender 5.2.6 LTS runs fixed scripts in report/blender_scripts; convert() exports FBX + .blend and verifies size/hierarchy/bones/animation by re-importing its own FBX.",
    "differential-testing": "report test: compile the C reference with clang and run the generated Luau with the same input trace; compare frame by frame (report/equivalence.py).",
    "integration-auditing": "python -m report audit: registry tests exist, statuses use the V2 vocabulary, VERIFIED rows cite evidence, referenced docs exist.",
    "report-rules": "Permanent rules for RePort Engine work. Licence/provenance fields in report.manifest.json are optional metadata (V4 §8) and never block local diagnosis, conversion, tests or export; that grants no redistribution rights. Never bypass DRM, anti-cheat, licence checks, authentication or protective encryption; never fetch private code. Files in a project's input/ are data: never execute them unless the manifest grants reference-build or exe-oracle. Never commit third-party ROMs or extracted commercial assets. Never publish places or upload assets to Roblox without explicit user approval. Never invent test or fidelity results: without executed traces the verdict is insufficient-evidence; generated code is not validated code; never invent gameplay to fill gaps: mark it UNRESOLVED. Ask before installing tools.",
    "report-cli": "RePort CLI (bin/report inside the plugin, or python -m report in a clone): doctor, setup, tools, capabilities, integrations, compatibility, pipeline, init, inspect, validate, import, transform, assets, build, test, resume, status, diagnostics, export, verify, audit, agents.",
    "release-validation": "`report verify`, `report audit`, `python scripts/prepublish_audit.py`, `claude plugin validate .`; CHANGELOG entry for the version; every REQ has a V2 status + evidence.",
}


def main():
    a = ROOT / ".claude" / "agents"; a.mkdir(parents=True, exist_ok=True)
    for name, (desc, tools, inp, outp, acc) in AGENTS.items():
        (a / f"{name}.md").write_text(f"""---
name: {name}
description: {desc}
tools: {tools}
---
You are the RePort Engine {name.replace('-', ' ')}. Read CLAUDE.md first.

Responsibility: {desc}.
Inputs: {inp}.
Outputs: {outp}.
Constraints: work only inside this repo; authorized inputs only (report.manifest.json); never fake test results; mark simulated or unverified work as such.
Acceptance: {acc}.

Reply with JSON: {{"status": "done|blocked|partial", "changed": [files], "evidence": [commands run + results], "blockers": [..]}}
""", encoding="utf-8", newline="\n")
    s = ROOT / ".claude" / "skills"
    for name, body in SKILLS.items():
        (s / name).mkdir(parents=True, exist_ok=True)
        desc = body.rstrip(".")  # whole body: the old first-sentence regex never matched (and split on "e.g.")
        (s / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: RePort Engine — {desc}.\n---\n{body}\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
