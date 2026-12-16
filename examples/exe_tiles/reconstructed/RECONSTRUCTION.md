# tiles.exe: reconstruction notes

**This is a reconstruction. It is not the original source.**

Status: **UNVERIFIED. Validation against the EXE is done separately.** The reconstructor did not run the EXE
and did not compare traces. No fidelity claim is made here.

## Provenance
- Input: `examples/exe_tiles/build/tiles.exe`. Windows x64 PE, stripped, CC0-1.0, own fixture (`report.manifest.json`, authorization `own`).
- sha256: `f591e89faeab6d5fde189516eab6174a59508164c2193d5d791a7024c2008abc` (checked with `sha256sum`).
- REA evidence: `ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96` (REA 7.1.0, Ghidra 12.2). Output is in `output/exe_tiles_analysis/`.
- Machine code: `llvm-objdump -d` (LLVM 23.1.8), range 0x140001360 to 0x140001ef0.
- Data: the PE section table and raw bytes were read with Python 3.14.5 and cross-checked with `llvm-objdump -s -j .rdata/.data`. The bytes were only read as data. Nothing in the input was executed.
- Licence of the reconstruction: CC0-1.0.
- **All names were assigned by the reconstructor.** The binary has no symbols.
- Tools did not reveal the original source. The source is not in this repository, and nothing outside the repository was read.

## Function mapping
| Address | Ghidra label | Assigned name | Role |
|---|---|---|---|
| 0x140001360 | FUN_140001360 | `collides(px,py)` | Tests whether the 128x128 box overlaps a blocking cell. It checks 4 corners: (x,y), (x+127,y), (x,y+127), (x+127,y+127). Columns outside 0..15 count as blocking. Rows outside 0..11 do not block. Tiles 1 and 2 block. |
| 0x140001450 | (not recognised) | `collect_coin(px,py)` | Works only when the cell is in range. If the tile is 3 and not yet taken, it marks the cell as taken and adds 10 to the score. |
| 0x1400014c0 | FUN_1400014c0 | `game_step(l,r,j)` | Per-frame update. The driver calls it once for each stdin line. |
| 0x140001ad0 | FUN_140001ad0 | `render()` | Draws the map tiles into the 128x96 framebuffer, then draws the sprite. |
| 0x140001c30 | FUN_140001c30 | `fb_hash()` | Calls `render()`, then computes `h = (h*31 + fb[i] + 1) % 1000003` over all 12288 cells. |
| 0x140001cb0 | (not recognised) | `get_x` | Returns 0x140005000. |
| 0x140001cc0 | (not recognised) | `get_y` | Returns 0x140005004. |
| 0x140001cd0 | (not recognised) | `get_vx` | Returns 0x140005060. |
| 0x140001ce0 | (not recognised) | `get_vy` | Returns 0x140005064. |
| 0x140001cf0 | (not recognised) | `get_ground` | Returns 0x140005068. |
| 0x140001d00 | (not recognised) | `get_score` | Returns 0x14000506c. |
| 0x140001d10 | (not recognised) | `get_frame` | Returns 0x140005070. The driver does not print it. |
| 0x140001d20 | (not recognised) | `get_pixel(i)` | Returns `framebuffer[i]`, with no bounds check. |
| 0x140001d30 | (not recognised) | `get_color(i)` | Returns `palette[i]`, with no bounds check. |
| (none) | n/a | `tile_blocks(tx,ty)` | Helper factored out by the reconstructor. The binary inlines this per-corner test and has no such function. |
| (none) | n/a | `sign_of(v)` | Helper factored out by the reconstructor for the inlined `setg/sets; sub` idiom. |
| 0x140001d40 | FUN_140001d40 | (driver, not ported) | `main`. Reads `"%d %d %d"` (0x140003880) and calls `game_step`. It then prints `"%d %d %d %d %d %d %d\n"` (0x140003889) with x, y, score, an inlined copy of the `fb_hash` loop, vx, vy and ground (0x140001daf to 0x140001e4a). With `--fb` (0x14000389f), it calls `render` and prints each cell with `"%d%c"` (0x1400038a4), using a space separator and a newline after cell 12287. |
| 0x140001000, 0x140001020, 0x140001250 to 0x1400012d0, 0x140001ef0 to 0x1400027e3 | | (CRT, not ported) | mingw/UCRT startup and atexit code. |

Column sources in the driver (from machine code): x = `[0x140005000]`, y = `[0x140005004]`, score = `[0x14000506c]`. These three are read after `game_step`. `render` does not change them. fbhash is the hash loop inlined after `render`. vx, vy and ground are read from `[0x140005060]`, `[0x140005064]` and `[0x140005068]`.

## Data tables (int32 little-endian; .rdata RVA 0x3000, .data RVA 0x5000)
| Array | Address | Section+offset | Elements | Bytes | Notes |
|---|---|---|---|---|---|
| `palette` | 0x140003060 | .rdata+0x60 | 8 | 32 | Only `get_color` reads it. The length is inferred from the layout (see UNRESOLVED). |
| `tile_gfx` | 0x140003080 | .rdata+0x80 | 256 | 1024 | 4 tiles, each 8x8 and row-major. Indexed as `t*64+k`. |
| `player_sprite` | 0x140003480 | .rdata+0x480 | 64 | 256 | One 8x8 sprite. |
| `level_map` | 0x140003580 | .rdata+0x580 | 192 | 768 | 16 columns x 12 rows. Values {0,1,2,3}. |
| `g_x`, `g_y` | 0x140005000, 0x140005004 | .data+0x0, +0x4 | 1 each | 4 each | Initial values 0x80 and 0x480. |
| `g_vx`, `g_vy`, `g_ground`, `g_score`, `g_frame` | 0x140005060 to 0x140005070 | .data+0x60 to +0x70 | 1 each | 4 each | Initial value 0. |
| `coin_taken` | 0x140005080 | .data+0x80 | 192 | 768 | Zero. The raw .data ends at +0x200, and .bss covers the rest (VirtualSize 0xC3C8). |
| `framebuffer` | 0x140005380 | .data+0x380 (.bss) | 12288 | 49152 | 128x96. Width 128 comes from `row*128` (`shll $7`). The height 96 comes from the bound check `row < 0x60` and from the hash loop bound 0xC000 bytes. |

Pixel values in `tile_gfx` and `player_sprite` are in 0..7. They are indices into the 8-entry `palette`, which is consistent with `get_color`.

## Idioms normalised
- `(v<0 ? v+127 : v) >> 7` becomes `v / 128`. `(v+127<0 ? v+254 : v+127) >> 7` becomes `(v+127) / 128`. `>> 4` with a +15 bias becomes `/ 16`. All of these are truncating C division, which keeps the machine semantics for negative values.
- Unsigned range checks such as `tx >u 15`, `(t-3) >u -3` (t ∈ {1,2}) and `(t-1) <u 2` become signed two-sided comparisons.
- `x-0x800 >=u 0xFFFFF781` is the same as `-127 <= x <= 2047`, and `y-0x600 >=u 0xFFFFF981` is the same as `-127 <= y <= 1535`. Both are written as plain comparisons in `collect_coin`.
- Signed `% 1000003` is done with a multiply-high by 0x8637A2A3 (`>>19`, sign fix-up). It is written as `% 1000003`.
- Render index `((k*16)&0x380) + ty*1024 + tx*8 + (k&7)` is written as `(ty*8 + k/8)*128 + tx*8 + k%8`. The `and $-8` is a no-op on multiples of 8.
- `vy = min(vy, 61) + 3` is written as `vy += 3; if (vy > 64) vy = 64;`. The two differ only if vy+3 overflows int32. That cannot happen here, because the code only ever stores -56, 0, or a value of at most 64.
- In the vertical blocked path, ground is computed as `old_vy >= -2` (0x1400015ed). Because new_vy = min(old_vy, 61) + 3, this equals `new_vy > 0`, so it is written as `if (g_vy > 0)` after the clamp.

## Places where machine code was followed over Ghidra pseudocode
1. **vy store.** At 0x140001506, the clamped vy is stored to 0x140005064 before any movement. Ghidra shows the store only on the non-blocked vertical path. This gives the same result because the blocked path overwrites vy with 0, but the C code follows the machine order.
2. **Driver printf.** Ghidra shows only 3 of the 7 printf arguments and turns the inlined hash loop into an empty loop. The column mapping was taken from the machine code at 0x140001daf to 0x140001e4a.
3. **Missing functions.** Ghidra did not recognise 0x140001450 or the accessors at 0x140001cb0 to 0x140001d30. They were reconstructed from the disassembly.
4. **Sprite transparency.** `render` tests bit i of the immediate 0xC3667EFFFFFF7E3C (0x140001bb5). A Python check showed that this bit equals `player_sprite[i] != 0` for all 64 i, so the code uses `player_sprite[i] != 0`. The C subset has no bit operations. The result is identical for this table, but whether the original wrote it as a mask is not known.
5. **Movement order.** Both blocked-move loops check `collides` at the position one step ahead and stop on the first hit. The machine order is the same as the order in `collides`. The horizontal loop also precomputes the column of the next candidate.

## UNRESOLVED / limits
- **Palette length (0x140003060).** `get_color` (0x140001d30) has no bounds check. The 8 entries are inferred because the next referenced object (`tile_gfx`) starts at 0x140003080, and because all pixel values are 0..7. If the EXE is asked for an index of 8 or more, it reads `tile_gfx` bytes. The reconstruction instead reads out of bounds of a separate array.
- **Palette colour format.** The values look like 0x00RRGGBB, but no code in the binary interprets them, so the channel order is not established.
- **`get_pixel` / `get_color` out-of-range indices.** The EXE reads adjacent memory. The Luau port gives different results. Out-of-range indices are not part of the documented contract.
- **int32 wrap-around.** This was not analysed exhaustively. With the bounded velocities and the respawn at y > 1664, no reachable overflow was identified. The generated Luau does not wrap.
- **Driver behaviour** (malformed stdin, EOF, `--fb` formatting) is not ported by design.
- The `coverage_note` in `report.game.json` refers to source-level coverage. The reconstructor has no access to the source and cannot confirm or deny that note.
