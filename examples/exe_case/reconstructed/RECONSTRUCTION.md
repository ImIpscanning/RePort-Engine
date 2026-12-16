# Case A: reconstruction of `platformer.exe` game logic

**This is a reconstruction, not the original source.** `game.c` was rebuilt from decompiler output and from the
EXE's bytes, which were read as data only. Licence: CC0 (our own binary). Status: **UNVERIFIED.** No
equivalence test has been run against the EXE. The orchestrator runs that separately.

## Target and evidence
- Target: `examples/exe_case/build/platformer.exe`, x86-64 PE (mingw CRT), sha256 `0c68837650d4071e6745a51bc553779a79adbdc274587d015af2474f0497cfaa`.
- `ev_4eeb36b5512fbffe0c52a46efa60163454699294333a0b7dbc8714ccaf6ad816`: REA `decompile_all` over all 92 functions (Ghidra 12.2). Used for `main` @0x140001ad0.
- `ev_ee5ed6b00ad2d808b6382ff059e1ec5e3bbdb15839a5d1c9004e63678e230bb7`: REA `decompile_all` with `name=step`. Used for `step` @0x1400014b0–0x140001a7f.
- Pseudocode files: `output/exe_case_analysis/decompiled/functions/0x1400014b0.c` (step) and `0x140001ad0.c` (main).

## Method
1. I read the `step` and `main` pseudocode. `main` loops over `scanf("%d %d %d")`, calls `step(l,r,j)` and prints `DAT_140005000, py, score`. Those three values became `get_x`, `get_y` and `get_score`.
2. I parsed the PE with the Python stdlib (`struct`), opened with `python -I`. I read the section headers and the COFF symbol table, which the mingw build kept (PointerToSymbolTable 0xd800, 173 entries). This gave the global names and the initial values in `.data`.
3. I turned the gotos, unsigned tricks and repeated inline tests in the pseudocode into structured code. The tile-solidity test appears inline 4 times per probe, so I factored it into `solid(tx,ty)`. `collides(x,y)` tests the 4 corners of the box, and `sign(v)` replaces the sign idiom.
4. In one place the pseudocode and the machine code seemed to disagree (see Idiom 7). I checked that spot by hand-decoding the `.text` bytes read as data. No disassembler was available or installed, and nothing was executed.
5. Subset check: `compiler.c_to_luau(game.c)` succeeds. Only the standard info diagnostics remain (no 32-bit wrap, div-by-zero).

## Initial values (.data: RVA 0x5000, file offset 0x2a00, VirtualSize 0xc0, raw 0x200; ImageBase 0x140000000)
| global | COFF symbol | VA | .data offset | file offset | raw LE bytes | value |
|---|---|---|---|---|---|---|
| px (Ghidra `DAT_140005000`) | px | 0x140005000 | 0x00 | 0x2a00 | 00 02 00 00 | 512 |
| py | py | 0x140005004 | 0x04 | 0x2a04 | 00 08 00 00 | 2048 |
| vx (Ghidra `_vx`) | vx | 0x140005060 | 0x60 | 0x2a60 | 00 00 00 00 | 0 |
| vy | vy | 0x140005064 | 0x64 | 0x2a64 | 00 00 00 00 | 0 |
| on_ground | on_ground | 0x140005068 | 0x68 | 0x2a68 | 00 00 00 00 | 0 |
| frame | frame | 0x14000506c | 0x6c | 0x2a6c | 00 00 00 00 | 0 |
| score | score | 0x140005070 | 0x70 | 0x2a70 | 00 00 00 00 | 0 |
| gem_taken | gem_taken | 0x140005074 | 0x74 | 0x2a74 | 00 00 00 00 | 0 |

## Decompiler idioms rewritten
1. **Signed division by 256.** `t = x + 0xff; if (-1 < x) t = x; t >> 8` is C `x / 256`, which truncates toward zero. The `+0x1be` / `+0xbf` form is `(x + 191) / 256`.
2. **Unsigned range checks.** `uVar - a < n` means `a <= v < a + n`. Examples: `tx - 0x14 < 3` means tx is 20..22, and `tx - 6 < 5` means tx is 6..10. `tx - 0xb < 0xfffffffb` means tx is *not* 6..10. `tx < 0x28` as unsigned means 0 <= tx < 40.
3. **Tile row 9.** `(y & 0xffffff00) == 0x900` means `y / 256 == 9`. This holds for any y, because a negative y can never give 9. `py - 0x821 < 0x100` means `(py + 223) / 256 == 9`, and `0xb20 < py` means `(py + 223) / 256 >= 12`. So the box is 192 x 224 (offsets +191, +223).
4. **Sign idiom.** `(char)((0 < v) - (v < 0))` is `sign(v)`.
5. **Gravity.** `min(vy, 0x72) + 6` is the same as `vy += 6; if (vy > 120) vy = 120;`.
6. **Gotos and loops.** I rewrote `goto LAB_1400015ad` and the decompiled `while(true)` loops as `if (!collides(next)) move; else { s = sign(v); while (!collides(cur + s)) cur += s; }`. I compared this with the loop bodies in the pseudocode:
   - Each loop probes `cur + s` and commits `cur = probe` only when the probe is free.
   - When the probe column is out of range (`> 0x27`), the loop stops. That matches `solid()` returning 1 when tx is outside 0..39.
7. **Missing bottom-left check in the vertical fast path.**
   - In the vertical fast path (`py = uVar2; goto LAB_1400019a7`), Ghidra's pseudocode only checks the bottom-left corner against the ground row (`(int)uVar2 < 0xb21 || uVar5 < 3`) inside the top-row-9 sub-expression. In that sub-expression the check can never fail, so the pseudocode in effect drops it.
   - I hand-decoded 0x1400015ee–0x140001726 from the EXE bytes, read as data. At 0x1400016b4–0x1400016cc there is an unconditional test, `cmp edx,3; setb dil; cmp ecx,0xb21; setl bpl; or bpl,dil; cmp bpl,1; jne slow`. So the binary does check the bottom-left corner. `game.c` follows the machine code (a full 4-corner `collides`), not the pseudocode as printed.
8. **on_ground.** The pseudocode has `on_ground = (uint)(-6 < vy)`, where `vy` is still the pre-gravity value. The bytes show the same thing: `[rsp]` keeps the old vy and the code does `cmp [rsp],-5; jl`, and vy is already stored with the new value at 0x1400014fb. `-6 < oldvy` is the same as `newvy > 0`, so I wrote `if (vy > 0) on_ground = 1; vy = 0;`.
9. **Gem pickup.** `DAT_140005000 - 0x701U < 0x2ff` means `1793 <= px < 2560`. Together with `py < 0x900` and `gem_taken == 0`, this sets `gem_taken = 1` and adds 100 to `score`.

## UNCERTAINTIES (not proven from the evidence)
- **No behavioural verification.** The reconstruction has not been compared with traces from the EXE, so there is no fidelity claim yet. The verdict stays `insufficient-evidence` until the orchestrator runs the equivalence test.
- **Hand decode covers only part of the code.** I hand-decoded only the vertical fast path, the prologue and gravity, and the on_ground tail. Everything else relies on Ghidra's pseudocode being correct. The gotos in the horizontal fast path and in both pixel-step loops were not checked against the bytes. Ghidra was wrong once in this function (Idiom 7), so the other paths could be wrong too.
- **Helpers may not match the original code.** `solid`, `collides` and `sign` are inferred because the same code repeats inline. The original might not have had these functions, or might have had them with other signatures. A tilemap array may have been constant-folded into the range tests, and the original level layout outside the range tests the binary actually checks cannot be recovered.
- **Rows above the map.** For negative tile rows (y < 0), the binary only checks columns. Whether the original treated the area above the map as open on purpose, or this is an artefact of folding, is unknown. Behaviour follows the binary.
- **Gem condition form.** The original probably wrote the gem test as a box overlap (for example `px + 192 > 0x7c0`). I wrote the folded constants exactly as they appear: `1793`, `2560`, `2304`.
- **32-bit wrap.** C `int` overflow wrap and the unsigned wrap in the range checks are not modelled. Luau numbers are doubles. This only matters for |values| near 2^31, which are unreachable from l, r, j in {0,1} given the respawn at py > 4096 and the column limit 0..39.
- **Inputs outside {0,1}.** `vx = (r - l) * 24` and `j != 0` are reproduced for all ints. The pixel-step loops end only because the map has bounded walls; that bound depends on the map, not on the inputs.
- **Names.** The global names come from the COFF symbol table of the EXE. Local and parameter names (`l`, `r`, `j`, `s`) are mine.
- **frame and vx.** `frame` and `vx` are kept as globals because the binary writes them. They are not observable through `main`.

## Verification (added by the orchestrator, 2026-12-16)
The status above is the reconstructing agent's own, written before any test. Afterwards, the orchestrator verified the
reconstruction independently against the executable as oracle (`tests/test_case_a.py`, `report pipeline examples/exe_case`):
- **demonstrated** on the 397-frame example trace and on 10 random player-like traces × 3000 frames (30,000 frames), 0 mismatches;
- mutations of the jump impulse and the gem bound are detected (incompatible); a gravity-cap mutation is an equivalent
  mutant (falls never last long enough to reach the cap before respawn), so it cannot be detected by any trace in this level.
- The tests rebuild the EXE from `examples/exe_case/main.c`. That build is not byte-reproducible (sha256 differs from the
  decompiled 0c68… build) but comes from the same source; the comparison is behavioural.

## Limits of the clean-room claim
- Separation was by instruction: the reconstructing agent was told not to read `examples/platformer/` (the original source)
  and reported that it did not; nothing technically prevented it.
- The EXE keeps its COFF symbol table, which names the original functions too (`step`, `solid`, `hit`, ...), not only the
  globals. The helper name `solid` coincides with the original; its *body* was derived from the inline code, but the name was
  likely visible in the symbol table. Future clean-room runs should strip symbols (`-s`) before decompiling.
