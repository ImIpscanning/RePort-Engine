# Dependencies

All downloaded from the projects' official GitHub releases; SHA-256 checked against the digest GitHub publishes for each asset. Installed project-local in `tools/` (git-ignored, no PATH change); `report.core.which` looks there first.

| Tool | Version | License | Use | Status |
|---|---|---|---|---|
| Python | 3.14.5 | PSF | framework | installed |
| Pillow | 12.1.1 | MIT-CMU | sprite slicing | installed |
| ffmpeg | 9.1 essentials | LGPL/GPL | audio (not wired yet) | installed |
| Rojo | 7.8.0 (rojo-7.8.0-windows-x86_64.zip, sha256 e0030779…da5a) | MPL-2.0 | `.rbxl` build | `tools/bin/rojo.exe` |
| Luau CLI + luau-analyze | 0.750 (luau-windows.zip, sha256 9b896137…dba4) | MIT | run + strict type-check generated code | `tools/bin/` |
| llvm-mingw (clang 23.1.8) | 20261215 ucrt-x86_64 (sha256 3a8a99a5…2797) | Apache-2.0 WITH LLVM-exception / MinGW-w64 licenses | compile C reference implementations | `tools/llvm-mingw/` |
| Blender | 5.2.6 LTS (blender-5.2.6-windows-x64.zip, sha256 005457c5…f033e from the official .sha256) | GPL-2.0-or-later | model conversion | `tools/blender/` |
| luau-lsp | 1.71.0 (luau-lsp-win64.zip, sha256 161e7906…1693 = GitHub digest) | MIT | Roblox type check | `tools/bin/luau-lsp.exe` |
| Roblox type definitions | globalTypes.None.d.luau @ luau-lsp commit af698a24 (sha256 cbc2c269…6984) | MIT repo (generated from Roblox API dump; dump terms not reviewed) | type check | `tools/bin/` |
| Node.js (portable) | 24.24.0 (node-v24.24.0-win-x64.zip, sha256 97cde0e6…61fc from nodejs.org SHASUMS256) | MIT | runs REA | `tools/node/` |
| REA (rea-agents) | 7.1.0 from npm, installed with --ignore-scripts --omit=optional | MIT | static analysis evidence | `tools/rea/` |
| Ghidra | 12.2 (ghidra_12.2_PUBLIC_20261016.zip, sha256 2c2cd776…be67 from the release notes) | Apache-2.0 | REA decompilation | `tools/ghidra/` |
| Eclipse Temurin JDK | 25.0.5+1 LTS (sha256 849d380a…eb5b from the Adoptium API) | GPL-2.0 WITH Classpath-exception | runs Ghidra | `tools/jdk/` |
| Lua | 5.4.9 (lua-5.4.9.tar.gz, sha256 2335b6c5…fb8e6 from lua.org/ftp, publisher) built from source with llvm-mingw clang | MIT | reference interpreter for the Lua frontend (`lua`, `luac`) | `tools/lua/` (V5; installed after user approval 2026-12-16) |
| GBDK-2020 | 4.6.0 (gbdk-win64.zip, sha256 be247b67…1383 = GitHub digest) | mixed, see LICENSES/ in the archive (ROMs built with it need no credit) | builds ORIGINAL Game Boy homebrew references | `tools/gbdk/` (V5; approved 2026-12-16) |
| Mesen2 | 2.1.1 (Mesen_2.1.1_Windows.zip, sha256 23ccc2bc…cbe = GitHub digest) | GPL-3.0 | runs homebrew ROMs headless (`--testRunner`) as the comparison reference only; never shipped in a port | `tools/mesen/` (portable `settings.json`; V5; approved 2026-12-16) |
| TypeScript | 5.9.3 (npm, sha512 integrity jl1vZzPD…TgSw== pinned in locks/typescript/package-lock.json) | Apache-2.0 | parser + type checker for the JS/TS frontends | `tools/typescript/` (V5; approved 2026-12-16) |
| .NET SDK | 10.0.405 (win-x64 zip; publisher sha512 from releases.json verified, sha256 computed from that file) | MIT | runs the C# reference programs; its Roslyn compiler builds report/roslyn/CsDump.cs for the C# frontend | `tools/dotnet/` (V5; approved 2026-12-16) |
| PVSnesLib | 4.8.0 (pvsneslib_480_64b_windows_release.zip, sha256 = GitHub digest) | MIT | builds ORIGINAL SNES homebrew references (examples/snes_homebrew/build.py runs its steps without make) | `tools/pvsneslib/` (V5; approved 2026-12-16) |
| Godot | 4.8-stable (Windows console editor, sha256 = GitHub digest) | MIT | runs ORIGINAL Godot example projects headless as the equivalence reference; never part of a port | `tools/godot/` (V5; approved 2026-12-16) |
| ReversePort / rea-games | pinned commits (reference checkouts, not executed) | MIT | design references | `tools/upstream/` |

The authoritative list for installation is `tools.lock.json` (all platforms); this file records licence notes and verification history.
