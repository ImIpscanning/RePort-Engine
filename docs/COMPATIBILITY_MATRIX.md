# Compatibility matrix

Live version: `python -m report compatibility` (from report/registry.py). Compatible = demonstrated end to end by tests; recognized = detected only.

| Input | Recognized | Transformed | Demonstrated | Notes |
|---|---|---|---|---|
| C (subset) source | yes | yes → Luau | yes (3 games, 20 edge cases) | docs/LANGUAGE_SUBSETS.md |
| Lua (5.1–5.4/LuaJIT subset) | yes | yes → UIR dyn-1 → Luau | yes: examples/lua_game vs Lua 5.4.9 (41 132 frames) and in Studio (400 frames) | V5 status VERIFIED for the documented subset only; docs/LANGUAGE_SUBSETS.md |
| Python (subset) | yes | yes → UIR dyn-1 → Luau | yes: examples/python_game vs CPython (35 760 frames) and in Studio (370 frames) | V5 status VERIFIED for the documented subset only |
| C++ (subset) | yes | yes: clang JSON AST → UIR dyn-1 → Luau | yes: examples/cpp_game vs clang++ (8 suites, 23 133 frames) and in Studio (400 frames) | docs/subsets/cpp.md; host played in Studio with keyboard + screenshots (examples/<c>/evidence/studio/, 2026-12-19) |
| C# (subset) | yes | yes: Roslyn syntax dump → UIR dyn-1 → Luau | yes: examples/cs_game vs .NET 10 (8 suites, 30 920 frames) and in Studio (400 frames) | docs/subsets/csharp.md; host played in Studio with keyboard + screenshots (examples/<c>/evidence/studio/, 2026-12-19) |
| JavaScript (subset) | yes | yes → UIR dyn-1 → Luau | yes: examples/js_game vs node (9 suites, 34 244 frames) and in Studio (442 frames) | docs/subsets/javascript.md; host played in Studio with keyboard + screenshots (examples/<c>/evidence/studio/, 2026-12-19) |
| TypeScript (subset) | yes | yes: types erased → UIR dyn-1 → Luau | yes: examples/ts_game vs node (8 suites, 33 256 frames) and in Studio (752 frames) | docs/subsets/typescript.md (roblox-ts evaluated, not used); host played in Studio with keyboard + screenshots (examples/<c>/evidence/studio/, 2026-12-19) |
| GDScript (subset) | yes | yes: own parser → UIR dyn-1 → Luau | yes: fixture identical in Godot 4.8 and Luau; see the Godot rows | docs/subsets/gdscript.md |
| Rust | yes | no | no | outside V5 scope |
| Unity project (text scenes/prefabs + C# MonoBehaviours) — **EXPERIMENTAL** | yes | yes: scene/prefab YAML → UIR scene; scripts + scene values → one Luau Game module | yes on hand-written examples: unity_2d (5 suites, 2 905 frames, 8/8 mutants), unity_3d (4 suites, 3 200 frames, 7/7) vs the scripts on .NET against RePort's UnityEngine stand-in | checks the transformation, not Unity's engine; Unity Editor not used (B-14, external); host played in Studio (colours from the project's sprites/materials, R restart verified on unity_2d); game module run in Studio (407 / 500 frames); docs/adapters/unity.md |
| Unreal project (C++ gameplay classes) — **EXPERIMENTAL** | yes | yes: .uproject/ini/Build.cs read; UCLASS macros stripped → cppfront → Luau | yes on a hand-written example: unreal_project (4 suites, 2 601 frames, 8/8 mutants) vs clang++ against RePort's stub | .uasset/.umap/Blueprints not converted (need the Unreal Editor: B-14, external); host played in Studio (coins drawn, R restart verified via instance data); game module run in Studio (341 frames); docs/adapters/unreal.md |
| Godot project (text scenes + GDScript) | yes | yes: .tscn/.tres → UIR scene; scripts → one Luau Game module | yes: godot_2d (7 suites, 19 630 frames, 7/7 mutants), godot_3d (6 suites, 18 420 frames, 5/6, 1 plausibly equivalent) vs the original project in Godot 4.8 headless; Studio 330 / 500 frames | engine subsystems diagnosed not emulated; host played in Studio with keyboard + screenshots (examples/<c>/evidence/studio/, 2026-12-19); docs/adapters/godot.md |
| GameMaker, RPG Maker, Ren'Py, Source, CryEngine, LÖVE | yes (marker file) | no | no | no importer |
| PE/ELF binaries (own) | yes (header: arch, bits, DLL) | REA static evidence + Ghidra decompilation | yes: Case A (examples/exe_case) vs the EXE | reconstruction to the C subset is a manual/agent step per game |
| Game Boy homebrew with C source (GBDK) | yes (header + checksum, symbols) | yes: C logic → Luau, tiles/palette/tilemap from the ROM → Asset/Scene IR | yes: examples/gb_homebrew vs the ROM in Mesen2 (14 473 steps, 225 screens) and in Studio (989 frames) | V5 status VERIFIED for this case; DMG, unbanked, no audio; Mesen2 is the reference only |
| NES homebrew with C source (GBDK-2020 NES) | yes (iNES header, symbols) | yes: C logic → Luau; tiles, palettes, rooms, attributes from the ROM → Asset/Scene IR | yes: examples/nes_homebrew vs the ROM in Mesen2 (12 847 steps, 336 screens, fixed 2-frame display lag) and in Studio (1847 frames + keyboard play) | mapper 30/CHR-RAM layout only; no audio; Mesen2 is the reference only |
| SNES homebrew with C source (PVSnesLib) | yes (LoROM header, WLA .sym) | yes: C logic → Luau; 4bpp tiles, CGRAM, arena from the ROM → Asset/Scene IR | yes: examples/snes_homebrew vs the ROM in Mesen2 (10 685 steps, 282 screens, 8-step window) and in Studio (1685 frames + keyboard play) | LoROM mode 1, 8x8 sprites only; no audio; window rule weaker than NES (see its README) |
| ROMs NES/GB/GBC/GBA without source | yes (header: platform, CPU, mapper/title) | no | no | no CPU translation; an emulator would never be presented as a port |
| PNG sprite sheets | yes | slice, hash, dedupe | yes | Roblox image ids require upload (never automatic) |
| glTF/GLB, OBJ, FBX, .blend | yes | FBX + .blend via Blender | yes (6 cases, round trip) | Studio import pending (B-04) |
| Audio (wav/ogg/mp3/flac) | yes | yes: `report assets` → OGG Vorbis via ffmpeg (report/audio.py) | conversion verified by re-probe (tests/test_audio.py) | status stays `converted-locally`: Roblox upload needs explicit approval; no example game uses audio, so playback in Studio is not verified; docs/AUDIO.md |

## Documented transforms and unavoidable differences
- 3D: source metres (or mm) → studs, 1 stud = 0.28 m; FBX export axis forward −Z, up Y; Blender scenes Z-up converted by the exporter. Verified by re-import (size, hierarchy, bones, frame range).
- 2D: game Y down → Roblox Y up (studY = −gameY); a 2D game is rendered on one plane with a fixed camera, never as free 3D.
- Numbers: Luau uses doubles; C int overflow is not wrapped (exact below 2^53); integer division/modulo/truncation emulated.
- Physics: the port's own deterministic step owns gameplay; Roblox parts are anchored and non-colliding (Physics3D `mode = native` opt-in per entity).
- Meshes over 20 000 triangles are reported as incompatible (Roblox import limit).
