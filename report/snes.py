"""SNES resource conversion (V4 §15): raw planar tiles (2/4/8 bpp) and BGR555 palettes -> indexed PNG.

Scope, stated plainly: this converts UNCOMPRESSED tile/palette bytes at offsets the user gives. It does not find graphics
inside a ROM, does not decompress (many games compress graphics), and does not analyse 65C816/SPC700 code. Input files
are only read. Layout (public SNES format): an 8x8 tile stores bit-planes in pairs; for each pair, 8 rows x 2 bytes
(row r: plane 2k at byte 2r, plane 2k+1 at byte 2r+1), pairs one after another; bit 7 is the leftmost pixel."""
from pathlib import Path

TILE_BYTES = {2: 16, 4: 32, 8: 64}

# pipeline stages for SNES input and what RePort actually does at each one (kept in sync with docs/REQUIREMENTS.md)
STAGES = {
    "detection": "IMPLEMENTED: internal header (LoROM/HiROM, copier header, checksum) - detect.sniff_snes",
    "analysis": "NOT IMPLEMENTED: no 65C816 disassembler/CFG, no SPC700 audio analysis (BLOCKERS B-11)",
    "reconstruction": "NOT IMPLEMENTED: no SNES code is reconstructed; nothing can be compiled to Luau",
    "resource_conversion": "PARTIAL: uncompressed 2/4/8bpp tiles + BGR555 palettes -> PNG at user-given offsets (report/snes.py); "
                           "locating graphics, decompression, tilemaps/OAM, Mode 7 and audio are not implemented",
    "luau_generation": "NOT IMPLEMENTED for SNES code",
    "execution_in_studio": "NOT IMPLEMENTED: there is no SNES port to run; a ROM diagnosis is not a port",
}


def decode_tiles(data: bytes, bpp: int) -> list[list[int]]:
    """Planar tiles -> list of 64 palette indices per tile (row-major). Trailing partial tiles are an error."""
    n = TILE_BYTES[bpp]
    if len(data) % n: raise ValueError(f"{len(data)} bytes is not a whole number of {bpp}bpp tiles ({n} bytes each)")
    tiles = []
    for t in range(0, len(data), n):
        px = [0] * 64
        for pair in range(bpp // 2):
            base = t + pair * 16
            for r in range(8):
                lo, hi = data[base + 2 * r], data[base + 2 * r + 1]
                for c in range(8):
                    bit = 7 - c
                    px[r * 8 + c] |= (((lo >> bit) & 1) << (2 * pair)) | (((hi >> bit) & 1) << (2 * pair + 1))
        tiles.append(px)
    return tiles


def encode_tiles(tiles: list[list[int]], bpp: int) -> bytes:
    """Inverse of decode_tiles (used to build original test fixtures)."""
    out = bytearray()
    for px in tiles:
        if len(px) != 64 or max(px) >= 1 << bpp or min(px) < 0: raise ValueError("tile needs 64 indices within the bpp range")
        for pair in range(bpp // 2):
            for r in range(8):
                for plane in (2 * pair, 2 * pair + 1):
                    out.append(sum(((px[r * 8 + c] >> plane) & 1) << (7 - c) for c in range(8)))
    return bytes(out)


def decode_palette(data: bytes) -> list[tuple[int, int, int]]:
    """BGR555 little-endian words (bit 15 ignored) -> 8-bit RGB, expanding 5 bits as (v << 3) | (v >> 2)."""
    if len(data) % 2: raise ValueError("palette data must be whole 16-bit words")
    out = []
    for i in range(0, len(data), 2):
        w = data[i] | data[i + 1] << 8
        r, g, b = w & 31, (w >> 5) & 31, (w >> 10) & 31
        out.append(tuple((v << 3) | (v >> 2) for v in (r, g, b)))
    return out


def tiles_to_png(tiles, palette, path: Path, columns=16) -> dict:
    from PIL import Image
    rows = -(-len(tiles) // columns)
    img = Image.new("P", (columns * 8, rows * 8))
    img.putpalette([ch for c in palette for ch in c])
    sheet = [0] * (columns * 8 * rows * 8)
    for i, px in enumerate(tiles):
        ox, oy = (i % columns) * 8, (i // columns) * 8
        for k, v in enumerate(px):
            sheet[(oy + k // 8) * columns * 8 + ox + k % 8] = v
    img.putdata(sheet)
    img.save(path, optimize=False)
    return {"file": str(path), "size": [columns * 8, rows * 8], "tiles": len(tiles),
            "round_trip_exact": list(Image.open(path).getdata()) == sheet}


def convert(src: Path, out: Path, offset: int, count: int, bpp: int, pal_offset: int | None, colors: int | None = None) -> dict:
    """Read `count` tiles at `offset` (and a palette at pal_offset, else a grey ramp) from a file the user owns."""
    data = Path(src).read_bytes()
    n = TILE_BYTES[bpp] * count
    if offset < 0 or offset + n > len(data): raise ValueError("tile range outside the file")
    ncol = colors or (1 << bpp)
    if pal_offset is None:
        palette, pal_note = [(v * 255 // (ncol - 1),) * 3 for v in range(ncol)], "grey ramp (no palette given)"
    else:
        if pal_offset < 0 or pal_offset + 2 * ncol > len(data): raise ValueError("palette range outside the file")
        palette, pal_note = decode_palette(data[pal_offset:pal_offset + 2 * ncol]), f"BGR555 at 0x{pal_offset:X}"
    res = tiles_to_png(decode_tiles(data[offset:offset + n], bpp), palette, Path(out))
    res.update(source_offset=offset, bpp=bpp, palette=pal_note,
               note="raw bytes interpreted as uncompressed tiles; whether this region really holds graphics is not verified")
    return res
