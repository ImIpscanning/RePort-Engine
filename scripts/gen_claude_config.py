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
    "report-orchestrator": "Run the pipeline: python -m report init <proj> --source <dir>; python -m report resume <proj>; python -m report status <proj>.",
    "dependency-research": "Record url, license, pinned version/commit and verdict in docs/DEPENDENCIES.md before installing anything.",
    "game-format-detection": "python -m report inspect <proj>. Add detectors to report/detect.py ENGINE_MARKERS with a test; mark support honestly.",
    "authorized-analysis-integration": "Only import documented output from authorized tools (e.g. REA) for inputs whose manifest authorizes it. Never run unknown binaries.",
    "code-reconstruction": "Keep provenance (source file+line) on every IR node; label reconstructed code as reconstruction.",
    "semantic-analysis": "Typer in report/compiler.py: scopes, types (int/float/bool), coercions. Extend with tests.",
    "universal-game-ir": "IR schema = report/compiler.py IR_STMT/IR_EXPR, versioned by IR_VERSION; validate_ir must pass.",
    "cpp-to-luau": "Not implemented. C subset only (docs/LANGUAGE_SUBSETS.md). C++ needs a real parser (clang/tree-sitter) first.",
    "csharp-to-luau": "Not implemented. Needs a C# parser (Roslyn or tree-sitter-c-sharp).",
    "lua-to-luau": "Lua is copied and scanned by compiler.lua_diagnostics; fix every 'error' diagnostic by hand or extend the scanner.",
    "roblox-runtime-development": "runtime/common and runtime/2d Luau modules; fixed-step GameLoop; game logic never delegated to Roblox physics.",
    "retro-2d-rendering": "runtime/2d/Renderer2D.luau: XY plane, fixed side camera, studY = -gameY.",
    "3d-engine-adaptation": "Not implemented (runtime/3d pending). Document coordinate conversion (Roblox is Y-up, right-handed, studs).",
    "deterministic-physics": "Use the reference's number model (e.g. fixed-point ints as in examples/platformer/game.c). Verify with `report test` traces.",
    "sprite-and-tilemap-processing": "report/assets.py slice_sheet (Pillow, no resampling) and scan (hash, dedupe, license).",
    "blender-asset-conversion": "Pending: requires Blender; run blender --background --python <script> on authorized models only.",
    "animation-conversion": "Pending.",
    "audio-conversion": "ffmpeg is available; conversion step not yet wired into the CLI.",
    "roblox-studio-integration": "Open output/place/Game.rbxlx in Studio. Official Studio MCP not yet configured (BLOCKERS.md). Never publish/upload without approval.",
    "rojo-project-builder": "report build writes output/place/default.project.json + src/; `rojo build` produces Game.rbxl when rojo is installed.",
    "game-equivalence-testing": "Add a `trace` block to report.game.json; `report test` runs reference (gcc/clang) and port (luau CLI) and compares.",
    "performance-profiling": "Pending: measure with time/tracemalloc on the pipeline and MicroProfiler in Studio.",
    "automatic-project-recovery": "Checkpoints in <proj>/.report/state.json; `report resume` reruns only pending/failed phases.",
    "rea-integration": "report/rea.py runs allowlisted read-only REA commands (tools/rea, Node in tools/node) on authorized artifacts; evidence is validated (format 2, sha256 of the file) and stored with a provenance index.",
    "roblox-studio-mcp": "Official Studio MCP only: report/studio_mcp.py or the Roblox_Studio server in .mcp.json. Needs Studio running with 'Enable Studio as MCP server'. Never calls insert_asset/upload_image/open_cloud_invoke/submit_feedback.",
    "roblox-type-validation": "report/studio.typecheck: rojo sourcemap + luau-lsp analyze --platform=roblox with pinned definitions. luau-lsp exits 0 on errors: count diagnostic lines.",
    "blender-automation": "report/blender.py: headless Blender 5.2.6 LTS runs fixed scripts in report/blender_scripts; convert() exports FBX + .blend and verifies size/hierarchy/bones/animation by re-importing its own FBX.",
    "differential-testing": "report test: compile the C reference with clang and run the generated Luau with the same input trace; compare frame by frame (report/equivalence.py).",
    "integration-auditing": "python -m report audit: registry tests exist, statuses use the V2 vocabulary, VERIFIED rows cite evidence, referenced docs exist.",
    "release-validation": "python -m unittest discover -s tests; every REQ in docs/REQUIREMENTS.md has status+evidence; BLOCKERS.md current.",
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
""", encoding="utf-8")
    s = ROOT / ".claude" / "skills"
    for name, body in SKILLS.items():
        (s / name).mkdir(parents=True, exist_ok=True)
        (s / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: RePort Engine — {re.split(r'(?<=[a-z0-9)`])\\.\\s', body)[0].rstrip('.')}.\n---\n{body}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
