"""Declarative adapter/integration registry (spec V2 §10). Recognition is not support:
`compatibility` states what is demonstrated by tests, not what could be detected.
compatibility values: compatible (end-to-end tested) | partial | recognized (detected only) | unsupported."""
from . import core

ADAPTERS = [
    # ---- languages ----
    {"name": "c-subset", "kind": "language", "recognizes": [".c", ".h"], "compatibility": "compatible",
     "capabilities": ["parse", "type-check", "ir", "luau", "equivalence"], "dependencies": [], "optional": ["clang", "luau"],
     "tested": "tests/test_report.py LanguageEquivalence, Pipeline", "limitations": "see docs/LANGUAGE_SUBSETS.md (no pointers/arrays/structs)"},
    {"name": "lua-frontend", "kind": "language", "recognizes": [".lua"], "compatibility": "partial",
     "capabilities": ["parse", "ast", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": [], "optional": ["lua", "luau"],
     "tested": "tests/test_v5.py LuaFrontend; examples/lua_game/evidence/latest.json",
     "limitations": "Lua 5.1-5.4/LuaJIT subset (docs/LANGUAGE_SUBSETS.md): no goto except `goto continue`, no <close>/_ENV/load*, no integer subtype, bit ops are 32-bit"},
    {"name": "python-frontend", "kind": "language", "recognizes": [".py"], "compatibility": "partial",
     "capabilities": ["parse", "ast", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": [], "optional": ["luau"],
     "tested": "tests/test_v5.py PythonFrontend; examples/python_game/evidence/latest.json",
     "limitations": "documented subset (docs/LANGUAGE_SUBSETS.md): no imports besides math, no kwargs/*args, no generators, no int/float distinction"},
    {"name": "luau-passthrough", "kind": "language", "recognizes": [".luau"], "compatibility": "compatible",
     "capabilities": ["copy"], "dependencies": [], "tested": "Pipeline.test_full", "limitations": ""},
    {"name": "cpp-frontend", "kind": "language", "recognizes": [".cpp"], "compatibility": "partial",
     "capabilities": ["parse", "clang-ast", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": ["clang"], "optional": ["luau"],
     "tested": "tests/test_cpp.py; examples/cpp_game/evidence/latest.json",
     "limitations": "C++17 subset via clang -ast-dump=json (docs/subsets/cpp.md): no templates beyond std containers listed there, no pointers/new, no exceptions"},
    {"name": "csharp-frontend", "kind": "language", "recognizes": [".cs"], "compatibility": "partial",
     "capabilities": ["parse", "roslyn-ast", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": ["dotnet"], "optional": ["luau"],
     "tested": "tests/test_cs.py; examples/cs_game/evidence/latest.json",
     "limitations": "C# subset via Roslyn (docs/subsets/csharp.md): no generics beyond List/Dictionary, no LINQ/async/unsafe/reflection"},
    {"name": "javascript-frontend", "kind": "language", "recognizes": [".js"], "compatibility": "partial",
     "capabilities": ["parse", "ast", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": ["node"], "optional": ["luau"],
     "tested": "tests/test_js.py; examples/js_game/evidence/latest.json",
     "limitations": "ES2020 subset (docs/subsets/javascript.md): no async/generators/prototype mutation/eval, numbers are doubles"},
    {"name": "typescript-frontend", "kind": "language", "recognizes": [".ts"], "compatibility": "partial",
     "capabilities": ["parse", "type-erasure", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": ["node"], "optional": ["luau"],
     "tested": "tests/test_js.py; examples/ts_game/evidence/latest.json",
     "limitations": "the JavaScript subset plus erased types (docs/subsets/typescript.md); no Luau type annotations emitted; roblox-ts evaluated, not used"},
    {"name": "gdscript-frontend", "kind": "language", "recognizes": [".gd"], "compatibility": "partial",
     "capabilities": ["parse", "ast", "uir-dyn-1", "luau", "diagnostics", "equivalence"], "dependencies": [], "optional": ["godot", "luau"],
     "tested": "tests/test_godot.py; fixtures/lang/gd_semantics.gd",
     "limitations": "GDScript 2.0 subset with own parser (docs/subsets/gdscript.md): no await/lambdas/super/inheritance/singletons; ints exact below 2^53"},
    {"name": "rust-frontend", "kind": "language", "recognizes": [".rs"], "compatibility": "unsupported",
     "capabilities": [], "dependencies": [], "tested": None, "limitations": "no parser/transformer yet (not in V5 scope)"},
    # ---- engines (recognition only until a real importer exists) ----
    *[{"name": f"engine-{e}", "kind": "engine", "recognizes": [m], "compatibility": "recognized", "capabilities": ["detect"],
       "dependencies": [], "tested": "Detector.test_engines_and_limits" if e == "godot" else None,
       "limitations": "scene/asset import not implemented"}
      for e, m in [
                   ("gamemaker", "*.yyp"), ("rpgmaker", "js/rmmz_core.js|js/rpg_core.js"), ("renpy", "game/*.rpy"),
                   ("source", "gameinfo.txt"), ("cryengine", "*.cryproject"), ("love2d", "main.lua")]],
    {"name": "engine-unity", "kind": "engine", "experimental": True,  # B-14: not validated against the official engine
     "recognizes": ["ProjectSettings/ProjectVersion.txt"], "compatibility": "partial",
     "capabilities": ["detect", "unity-yaml", "meta-guids", "prefabs", "uir-scene", "2d-3d-decision", "monobehaviour-subset", "equivalence"],
     "dependencies": ["dotnet"], "optional": ["luau"],
     "tested": "tests/test_engines.py; examples/unity_2d/evidence/latest.json; examples/unity_3d/evidence/latest.json",
     "limitations": "EXPERIMENTAL (B-14). text scenes/prefabs + C# MonoBehaviour subset (docs/adapters/unity.md); the reference uses RePort's UnityEngine "
                    "stand-in, not Unity; no coroutines/physics/GetComponent/Instantiate; binary assets not converted; Unity Editor not used (BLOCKED)"},
    {"name": "engine-godot", "kind": "engine", "recognizes": ["project.godot"], "compatibility": "partial",
     "capabilities": ["detect", "tscn-tres", "uir-scene", "2d-3d-decision", "gdscript", "equivalence"],
     "dependencies": [], "optional": ["godot", "luau"],
     "tested": "tests/test_godot.py; examples/godot_2d/evidence/latest.json; examples/godot_3d/evidence/latest.json",
     "limitations": "text scenes + GDScript subset (docs/adapters/godot.md, docs/subsets/gdscript.md); reference = the original project in "
                    "Godot 4.8 headless; physics/areas/timers/animation/audio/tilemaps/UI diagnosed, not emulated; textures/audio not converted"},
    {"name": "engine-unreal", "kind": "engine", "experimental": True,  # B-14: not validated against the official engine
     "recognizes": ["*.uproject"], "compatibility": "partial",
     "capabilities": ["detect", "uproject", "ini-input", "uclass-strip", "cpp-gameplay", "uasset-detect", "equivalence"],
     "dependencies": ["clang"], "optional": ["luau"],
     "tested": "tests/test_engines.py; examples/unreal_project/evidence/latest.json",
     "limitations": "EXPERIMENTAL (B-14). C++ gameplay classes only via a stub header (docs/adapters/unreal.md); .uasset/.umap and Blueprints are reported "
                    "not-converted (need the Unreal Editor: BLOCKED); the reference is clang++ against RePort's stub, not Unreal"},
    # ---- binaries / ROMs ----
    {"name": "pe-header", "kind": "binary", "recognizes": [".exe", ".dll"], "compatibility": "recognized",
     "capabilities": ["detect", "architecture"], "dependencies": [], "tested": "Detector.test_binary_headers",
     "limitations": "code recovery requires an authorized analysis provider (REA)"},
    {"name": "elf-header", "kind": "binary", "recognizes": [".elf", ".so"], "compatibility": "recognized",
     "capabilities": ["detect", "architecture"], "dependencies": [], "tested": "Detector.test_binary_headers", "limitations": ""},
    {"name": "rom-header", "kind": "rom", "recognizes": [".nes", ".gb", ".gbc", ".gba", ".sfc"], "compatibility": "recognized",
     "capabilities": ["detect", "platform"], "dependencies": [], "tested": "Detector.test_binary_headers",
     "limitations": "no CPU-level translation; an emulator is never presented as a port"},
    {"name": "gameboy-homebrew-adapter", "kind": "rom", "recognizes": [".gb"], "compatibility": "partial",
     "capabilities": ["detect", "header-checksum", "symbols", "tiles", "palette", "tilemap", "uir-assets-scene", "reference-trace", "visual-compare"],
     "dependencies": [], "optional": ["mesen", "gbdk", "luau"],
     "tested": "tests/test_v5.py GameBoyAdapter; examples/gb_homebrew/evidence/latest.json",
     "limitations": "homebrew with its C source + .noi symbols only: logic is the homebrew's C subset compiled to Luau, no SM83 "
                    "code is translated; unbanked ROM data only; DMG only (no GBC); no audio; Mesen2 is the comparison reference, never part of the port"},
    {"name": "nes-homebrew-adapter", "kind": "rom", "recognizes": [".nes"], "compatibility": "partial",
     "capabilities": ["detect", "ines-header", "symbols", "tiles", "palette", "tilemap", "attributes", "uir-assets-scene", "reference-trace", "visual-compare"],
     "dependencies": [], "optional": ["mesen", "gbdk", "luau"],
     "tested": "tests/test_v5.py NesAdapter; examples/nes_homebrew/evidence/latest.json",
     "limitations": "homebrew built with GBDK-2020 (mos6502:nes) from its C source + .noi only; no 6502 code is translated; "
                    "mapper 30 / CHR-RAM layout of that toolchain; no audio; fixed 2-frame display lag measured and declared"},
    {"name": "snes-homebrew-adapter", "kind": "rom", "recognizes": [".sfc", ".smc"], "compatibility": "partial",
     "capabilities": ["detect", "lorom-header", "symbols", "tiles-4bpp", "cgram", "tilemap", "uir-assets-scene", "reference-trace", "visual-compare"],
     "dependencies": [], "optional": ["mesen", "pvsneslib", "luau"],
     "tested": "tests/test_v5.py SnesAdapter; examples/snes_homebrew/evidence/latest.json",
     "limitations": "homebrew built with PVSnesLib from its C source + WLA .sym only; no 65816 code is translated; LoROM, mode 1, 8x8 sprites; "
                    "visual check uses an 8-step window (Mesen SNES screen buffer is not step-synchronized); no audio"},
    # ---- assets ----
    {"name": "png-sprites", "kind": "asset", "recognizes": [".png"], "compatibility": "compatible",
     "capabilities": ["hash", "dedupe", "slice"], "dependencies": [], "optional": ["pillow"], "tested": "Assets.test_sheet_and_dedupe",
     "limitations": "Roblox needs uploaded image ids (never uploaded automatically)"},
    {"name": "blender-models", "kind": "asset", "recognizes": [".obj", ".fbx", ".gltf", ".glb", ".blend"], "compatibility": "partial",
     "capabilities": ["import", "normalize", "export-fbx", "report"], "dependencies": ["blender"], "tested": "tests/test_blender.py",
     "limitations": "see docs/COMPATIBILITY_MATRIX.md"},
    # ---- integrations / backends ----
    {"name": "rojo", "kind": "integration", "recognizes": [], "compatibility": "compatible", "capabilities": ["build-rbxl"],
     "dependencies": ["rojo"], "tested": "Pipeline.test_full", "limitations": ""},
    {"name": "luau-cli", "kind": "integration", "recognizes": [], "compatibility": "compatible",
     "capabilities": ["execute", "analyze"], "dependencies": ["luau", "luau-analyze"], "tested": "LuauTypeCheck, LanguageEquivalence", "limitations": ""},
    {"name": "clang-reference", "kind": "integration", "recognizes": [], "compatibility": "compatible",
     "capabilities": ["compile-reference"], "dependencies": ["clang"], "tested": "LanguageEquivalence", "limitations": ""},
    {"name": "blender", "kind": "integration", "recognizes": [], "compatibility": "partial", "capabilities": ["headless-python"],
     "dependencies": ["blender"], "tested": "tests/test_blender.py", "limitations": ""},
    {"name": "rea", "kind": "integration", "recognizes": [], "compatibility": "compatible",
     "capabilities": ["static-evidence", "decompile (Ghidra provider)"], "dependencies": ["node"],
     "tested": "REAIntegration, CaseADecompile", "limitations": "decompile needs pinned Ghidra + JDK (report setup ghidra); IDA/Hopper/Kuna providers not used"},
    {"name": "roblox-studio-mcp", "kind": "integration", "recognizes": [], "compatibility": "partial",
     "capabilities": ["play", "console", "screenshot", "inspect"], "dependencies": [], "tested": "SafetyGates.test_studio_mcp_allowlist",
     "limitations": "official server reachable; nothing run in Studio yet (needs 'Enable Studio as MCP server'); Windows launcher only"},
]


def available(a):
    missing = [d for d in a["dependencies"] if not core.which(d)]
    return {"available": not missing, "missing": missing}


def for_extension(ext):
    return [a for a in ADAPTERS if ext in a["recognizes"]]


def matrix():
    return [{**{k: a[k] for k in ("name", "kind", "compatibility", "capabilities", "tested", "limitations")}, **available(a)}
            for a in ADAPTERS]


RUNTIMES = {"2d": "runtime/2d", "2.5d": "runtime/2.5d", "3d": "runtime/3d"}


def select_runtime(profile):
    """Never upgrades dimensionality: 2D stays 2D."""
    return profile.get("dimensionality") if profile.get("dimensionality") in RUNTIMES else None
