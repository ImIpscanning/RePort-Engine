# Case A: your own EXE → Roblox

Shows the full chain for a binary you own: REA + Ghidra decompile it, a clean-room reconstruction turns the pseudocode into
the C subset, RePort compiles that to Luau, and the port is checked against the **executable itself** (the oracle).

`main.c` wraps our own CC0 platformer core in a console program: one `l r j` input line per frame on stdin, one `x y score`
line per frame on stdout. The EXE is a build artifact (git-ignored); build it first:

```powershell
python -m report setup llvm-mingw             # Windows; Linux/macOS use the system clang/gcc
tools\llvm-mingw\bin\clang -O1 -o examples\exe_case\build\platformer.exe examples\exe_case\main.c
python -m report pipeline examples/exe_case output/exe_case
```

Decompile it yourself (needs `python -m report setup ghidra`):
```powershell
python -c "from report import rea; from pathlib import Path; print(rea.decompile(Path('examples/exe_case/build/platformer.exe'), Path('output/exe_case_analysis')))"
```

`report.manifest.json` authorizes `rea` (analysis) and `exe-oracle` (RePort may run this EXE as the reference).
`reconstructed/RECONSTRUCTION.md` documents provenance, idioms, uncertainties and the limits of the clean-room claim.
