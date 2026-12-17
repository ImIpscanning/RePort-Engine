# Compatibility matrix

Live version: `python -m report compatibility` (from report/registry.py). Compatible = demonstrated end to end by tests; recognized = detected only.

| Input | Recognized | Transformed | Demonstrated | Notes |
|---|---|---|---|---|
| C (subset) source | yes | yes → Luau | yes (3 games, 20 edge cases) | docs/LANGUAGE_SUBSETS.md |
| Lua (5.1–5.4/LuaJIT subset) | yes | yes → UIR dyn-1 → Luau | yes: examples/lua_game vs Lua 5.4.9 (41 132 frames) and in Studio (400 frames) | V5 status VERIFIED for the documented subset only; docs/LANGUAGE_SUBSETS.md |
| Python (subset) | yes | yes → UIR dyn-1 → Luau | yes: examples/python_game vs CPython (35 760 frames) and in Studio (370 frames) | V5 status VERIFIED for the documented subset only |
| C++, C#, JS, TS, GDScript, Rust | yes | no | no | V5 status DETECTED (frontends not started; TypeScript 5.9.3 installed, the other toolchains authorized, not installed) |
| Unity, Unreal, Godot, GameMaker, RPG Maker, Ren'Py, Source, CryEngine, LÖVE | yes (marker file) | no | no | no importer |
| PE/ELF binaries (own) | yes (header: arch, bits, DLL) | REA static evidence + Ghidra decompilation | yes: Case A (examples/exe_case) vs the EXE | reconstruction to the C subset is a manual/agent step per game |
| Game Boy homebrew with C source (GBDK) | yes (header + checksum, symbols) | yes: C logic → Luau, tiles/palette/tilemap from the ROM → Asset/Scene IR | yes: examples/gb_homebrew vs the ROM in Mesen2 (14 473 steps, 225 screens) and in Studio (989 frames) | V5 status VERIFIED for this case; DMG, unbanked, no audio; Mesen2 is the reference only |
| ROMs NES/GB/GBC/GBA without source | yes (header: platform, CPU, mapper/title) | no | no | no CPU translation; an emulator would never be presented as a port |
| PNG sprite sheets | yes | slice, hash, dedupe | yes | Roblox image ids require upload (never automatic) |
| glTF/GLB, OBJ, FBX, .blend | yes | FBX + .blend via Blender | yes (6 cases, round trip) | Studio import pending (B-04) |
| Audio (wav/ogg/mp3) | yes | no | no | ffmpeg present, not wired |

## Documented transforms and unavoidable differences
- 3D: source metres (or mm) → studs, 1 stud = 0.28 m; FBX export axis forward −Z, up Y; Blender scenes Z-up converted by the exporter. Verified by re-import (size, hierarchy, bones, frame range).
- 2D: game Y down → Roblox Y up (studY = −gameY); a 2D game is rendered on one plane with a fixed camera, never as free 3D.
- Numbers: Luau uses doubles; C int overflow is not wrapped (exact below 2^53); integer division/modulo/truncation emulated.
- Physics: the port's own deterministic step owns gameplay; Roblox parts are anchored and non-colliding (Physics3D `mode = native` opt-in per entity).
- Meshes over 20 000 triangles are reported as incompatible (Roblox import limit).
