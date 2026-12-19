"""Universal Retro Adapter SDK (V5 §12) and the Game Boy adapter (V5 §14).

An adapter turns an AUTHORIZED homebrew ROM plus its build's symbol file into data RePort can use: a platform profile,
tiles/palette (Asset IR), tilemaps (Scene IR) and the reference behaviour (a trace recorded by running the ROM in a
pinned emulator, Mesen2). The Roblox port never contains or needs the emulator: its logic is the homebrew's own C game
logic compiled by report/compiler.py, its graphics are the tiles extracted here. What is NOT done: no CPU code is
decompiled or translated (the port needs the homebrew's source), no compressed graphics, no audio.

Adapter contract (one dict per platform in ADAPTERS): detect(rom bytes) -> header dict or None; profile;
extract(rom, symbols, spec) -> {"tiles", "palette", "maps"}; reference(rom, symbols, trace, fields) -> trace."""
import json
import subprocess
from pathlib import Path
from . import core, detect, snes, uir

PROFILES = {  # public hardware facts; only "gb" has an adapter so far
    "gb": {"platform": "Game Boy (DMG)", "cpu": "SM83", "resolution": [160, 144], "tile": 8, "bpp": 2,
           "palette": "4 shades via BGP/OBP0/OBP1", "fps": 59.73, "sprites": 40, "sprites_per_line": 10,
           "layers": ["background", "window", "sprites"], "buttons": ["up", "down", "left", "right", "a", "b", "select", "start"],
           "runtime": "2d"},
    "nes": {"platform": "NES (NTSC)", "cpu": "6502", "resolution": [256, 240], "tile": 8, "bpp": 2, "fps": 60.1,
            "palette": "4 BG + 4 sprite palettes of 3 colours + backdrop, chosen from the 2C02's 64 colour indices",
            "attributes": "one BG palette per 16x16 block", "sprites": 64, "sprites_per_line": 8,
            "layers": ["background", "sprites"], "buttons": ["up", "down", "left", "right", "a", "b", "select", "start"],
            "runtime": "2d"},
    "snes": {"platform": "SNES (NTSC)", "cpu": "65C816", "resolution": [256, 224], "tile": 8, "bpp": [2, 4, 8], "fps": 60.1,
             "palette": "CGRAM: 256 BGR555 colours (8 BG + 8 sprite palettes of 16 in 4bpp modes)", "sprites": 128,
             "sprites_per_line": 32, "layers": ["bg1", "bg2", "bg3", "bg4", "sprites"],
             "buttons": ["up", "down", "left", "right", "a", "b", "x", "y", "l", "r", "select", "start"], "runtime": "2d"},
}
DMG_SHADES = [[224, 248, 208], [136, 192, 112], [52, 104, 86], [8, 24, 32]]  # display colours for shades 0..3 (choice, not hardware data)


def gb_header(rom: bytes):
    """Cartridge header (public layout, 0x100-0x14F). None if this is not a GB/GBC image."""
    if len(rom) < 0x150 or rom[0x104:0x108] != bytes.fromhex("CEED6666"):
        return None
    chk = 0
    for b in rom[0x134:0x14D]:
        chk = (chk - b - 1) & 0xFF
    return {"title": rom[0x134:0x143].split(b"\0")[0].decode("ascii", "replace"), "cgb": rom[0x143] in (0x80, 0xC0),
            "cart_type": rom[0x147], "rom_kb": 32 << rom[0x148], "header_checksum_ok": chk == rom[0x14D]}


def read_symbols(noi: Path) -> dict:
    """Symbol file -> {name: address}: SDCC/GBDK .noi ('DEF _name 0xADDR') or WLA/no$snes .sym ('bbaaaaaa name',
    24-bit bank:address as written by PVSnesLib's wlalink -s)."""
    out = {}
    for line in noi.read_text(encoding="ascii", errors="replace").splitlines():
        p = line.split()
        if len(p) == 3 and p[0] == "DEF":
            out[p[1]] = int(p[2], 16)
        elif len(p) == 2 and len(p[0]) == 8 and not line.startswith(";"):
            try: out.setdefault(p[1], int(p[0], 16))
            except ValueError: pass
    return out


def rom_bytes(rom: bytes, symbols: dict, name: str, size: int) -> bytes:
    """Bytes of a ROM symbol. Only bank 0/1 without a mapper (addresses < 0x8000 = file offsets) is supported."""
    addr = symbols[name]
    if addr + size > 0x8000 or addr + size > len(rom):
        raise core.ReportError(f"{name}: banked ROM data is not supported (address {addr:#x})")
    return rom[addr:addr + size]


def gb_extract(rom: bytes, symbols: dict, spec: dict) -> dict:
    """spec = {"tiles": [symbol, count], "maps": {name: [symbol, width, height]}} -> tiles (64 shade indices each),
    the display palette and tilemaps, all read from the ROM image."""
    sym, count = spec["tiles"]
    tiles = snes.decode_tiles(rom_bytes(rom, symbols, sym, count * 16), 2)  # GB 2bpp = SNES 2bpp plane layout
    maps = {k: list(rom_bytes(rom, symbols, s, w * h)) for k, (s, w, h) in spec.get("maps", {}).items()}
    return {"tiles": tiles, "palette": DMG_SHADES, "maps": maps}


def nes_header(rom: bytes):
    """iNES / NES 2.0 header (public layout). None if this is not an iNES image."""
    if len(rom) < 16 or rom[:4] != b"NES\x1a":
        return None
    return {"prg_kb": rom[4] * 16, "chr_kb": rom[5] * 8, "mapper": (rom[6] >> 4) | (rom[7] & 0xF0),
            "nes2": (rom[7] & 0x0C) == 0x08, "mirroring": "vertical" if rom[6] & 1 else "horizontal", "battery": bool(rom[6] & 2),
            "chr_ram": rom[5] == 0, "size_ok": len(rom) >= 16 + rom[4] * 16384 + rom[5] * 8192}


def nes_bytes(rom: bytes, symbols: dict, name: str, size: int) -> bytes:
    """Bytes of a symbol in the fixed 32 KB PRG window ($8000-$FFFF). Only PRG-ROMs of exactly 32 KB are supported
    (the last 32 KB = what a GBDK NROM/UNROM-512 build without banking places there)."""
    h = nes_header(rom)
    addr = symbols[name]
    if h is None or h["prg_kb"] != 32 or not 0x8000 <= addr or addr + size > 0x10000:
        raise core.ReportError(f"{name}: only data in an unbanked 32 KB PRG-ROM is supported (address {addr:#x})")
    off = 16 + addr - 0x8000
    return rom[off:off + size]


def nes_extract(rom: bytes, symbols: dict, spec: dict) -> dict:
    """spec = {"tiles": [symbol, count], "maps": {name: [symbol, width, height]}, "palettes": {name: [symbol, count]}}.
    Tiles are stored in the 2bpp layout GBDK converts at load time (decoded like GB/SNES 2bpp); palettes are 2C02 colour
    indices (0-63). The display RGB of those indices is RePort's choice (NES_COLORS), not hardware data."""
    sym, count = spec["tiles"]
    tiles = snes.decode_tiles(nes_bytes(rom, symbols, sym, count * 16), 2)
    maps = {k: list(nes_bytes(rom, symbols, s, w * h)) for k, (s, w, h) in spec.get("maps", {}).items()}
    pals = {k: list(nes_bytes(rom, symbols, s, n)) for k, (s, n) in spec.get("palettes", {}).items()}
    return {"tiles": tiles, "palette": [NES_COLORS.get(i, [255, 0, 255]) for i in range(64)], "palettes": pals, "maps": maps}


def snes_header(rom: bytes):
    """SNES internal header (report/detect.py); None if there is none."""
    return detect.sniff_snes_bytes(rom)


def snes_bytes(rom: bytes, symbols: dict, name: str, size: int) -> bytes:
    """Bytes of a ROM symbol in a LoROM image without copier header (bank b, address $8000-$FFFF -> b*0x8000 + addr-0x8000)."""
    h = snes_header(rom)
    addr = symbols[name]
    bank, off = addr >> 16, addr & 0xFFFF
    if h is None or h["mapping"] != "LoROM" or h["copier_header"] or off < 0x8000 or off + size > 0x10000:
        raise core.ReportError(f"{name}: only LoROM data without a copier header is supported (address {addr:#08x})")
    start = (bank & 0x7F) * 0x8000 + off - 0x8000
    return rom[start:start + size]


def snes_extract(rom: bytes, symbols: dict, spec: dict) -> dict:
    """spec = {"tiles": [symbol, count, bpp], "cgram": [symbol, colours], "maps": {...}} -> tiles (palette numbers per
    pixel), the CGRAM as RGB (BGR555 expanded) and maps. CGRAM colours ARE the hardware data (not a display choice)."""
    sym, count, bpp = spec["tiles"]
    tiles = snes.decode_tiles(snes_bytes(rom, symbols, sym, count * snes.TILE_BYTES[bpp]), bpp)
    csym, n = spec["cgram"]
    raw = snes_bytes(rom, symbols, csym, n * 2)
    cgram = [list(c) for c in snes.decode_palette(raw)]
    maps = {k: list(snes_bytes(rom, symbols, s, w * h)) for k, (s, w, h) in spec.get("maps", {}).items()}
    # cgram_words: the raw BGR555 words (equal words show the same colour; the visual check keys on them)
    return {"tiles": tiles, "palette": cgram, "cgram_words": [raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2)], "maps": maps}


# Display colours for the 2C02 indices the example uses (approximations picked for RePort's original art; the visual
# check compares colour INDICES, never these RGB values). Unlisted indices are shown as magenta to stay visible.
NES_COLORS = {0x07: [88, 36, 0], 0x0F: [0, 0, 0], 0x10: [168, 168, 168], 0x16: [200, 40, 30], 0x17: [160, 72, 20],
              0x1A: [0, 150, 40], 0x21: [80, 170, 250], 0x27: [250, 140, 50], 0x28: [240, 200, 40], 0x29: [130, 220, 60],
              0x2A: [80, 220, 120], 0x30: [255, 255, 255], 0x36: [255, 200, 170], 0x38: [250, 240, 160]}


def scene_uir(platform: str, header: dict, gfx: dict, spec: dict, rom_sha256: str) -> dict:
    """Asset + Scene IR for the data extracted from the ROM (uir.validate returns [])."""
    src = {"platform": platform, "rom_sha256": rom_sha256, "title": header.get("title", "")}
    doc = uir.new(src)
    doc["assets"]["items"] = [
        {"id": "tiles", "kind": "atlas", "source": {**src, "symbol": spec["tiles"][0]}, "status": "converted-locally",
         "props": {"count": len(gfx["tiles"]), "tile": [8, 8], "bpp": 2}},
        {"id": "palette", "kind": "palette", "source": {"platform": platform, "note": "display colours are RePort's choice"},
         "status": "converted-locally", "props": {"colors": gfx["palette"]}}]
    for k, cols in gfx.get("palettes", {}).items():
        doc["assets"]["items"].append({"id": f"palette:{k}", "kind": "palette", "source": {**src, "symbol": spec["palettes"][k][0]},
                                       "status": "converted-locally", "props": {"indices": cols}})
    doc["scene"]["scenes"] = [{"id": "screen", "dimensionality": "2d", "root": "screen", "resolution": PROFILES[platform]["resolution"]}]
    doc["scene"]["nodes"] = [{"id": "screen", "kind": "screen", "props": {"layers": PROFILES[platform]["layers"]}}]
    for k, cells in gfx["maps"].items():
        _, w, h = spec["maps"][k]
        doc["assets"]["items"].append({"id": f"map:{k}", "kind": "tilemap", "source": {**src, "symbol": spec["maps"][k][0]},
                                       "status": "converted-locally", "props": {"width": w, "height": h, "tileset": "tiles", "cells": cells}})
        doc["scene"]["nodes"].append({"id": k, "kind": "tilemap", "parent": "screen", "asset": f"map:{k}"})
    return doc


MESEN_SCRIPT = r"""-- generated by report/retro.py: feed one input row per game step, record fields when the step counter is written
local INPUTS = {%(inputs)s}
local FIELDS = {%(fields)s}
local KEYS = {%(keys)s}
local MT = emu.memType.%(memtype)s
local n, total, out, screens, frames, hist = 0, #INPUTS, {}, {}, 0, {}
emu.addEventCallback(function()
  local i = INPUTS[math.min(n + 1, total)]
  local pad = {}
  for k, name in ipairs(KEYS) do pad[name] = i[k] == 1 end
  emu.setInput(pad, 0)
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  frames = frames + 1
  hist[frames] = n
  if %(every)d > 0 and frames %% %(every)d == 0 then
    -- steady: exactly one game step per frame over the last 4 frames (no long redraw in between)
    local steady = frames > 4 and hist[frames - 4] == n - 4 and hist[frames - 1] == n - 1
    local buf, ids, map, nid = emu.getScreenBuffer(), {}, {}, 0
    for p = 1, #buf do
      local c = buf[p] & 0xFFFFFF
      if map[c] == nil then map[c] = nid; nid = nid + 1 end
      ids[p] = string.char(48 + map[c])
    end
    local cols = {}
    for c, id in pairs(map) do cols[#cols + 1] = string.format('"%%d":%%d', id, c) end
    screens[#screens + 1] = string.format('{"steps":%%d,"steady":%%s,"colors":{%%s},"px":"%%s"}', n, tostring(steady), table.concat(cols, ","), table.concat(ids))
  end
end, emu.eventType.endFrame)
emu.addMemoryCallback(function(addr, value)
  if value ~= (n + 1) %% 256 then return end
  n = n + 1
  local row = {}
  for _, f in ipairs(FIELDS) do
    local v = f[3] == 2 and emu.read16(f[2], MT, true) or emu.read(f[2], MT, false)
    row[#row + 1] = string.format('"%%s":%%d', f[1], v)
  end
  out[#out + 1] = "{" .. table.concat(row, ",") .. "}"
  if n == total then
    print('{"frames":[' .. table.concat(out, ",") .. '],"screens":[' .. table.concat(screens, ",") .. ']}')
    emu.stop(0)
  end
end, emu.callbackType.write, %(counter)d)
"""


# one trace input row = these pad buttons in order (gb/nes cases use 4 inputs; the SNES case adds up/down for its menu)
MESEN_KEYS = {"gb": ["left", "right", "a", "start"], "nes": ["left", "right", "a", "start"],
              "snes": ["left", "right", "up", "down", "a", "start"]}
MESEN_PLATFORM = {  # debug memory view and command-line settings per console
    "gb": ("gameboyDebug", ["--gameboy.model=Gameboy", "--gameboy.blendFrames=false"]),  # plain DMG, no frame blending
    "nes": ("nesDebug", ["--nes.region=Ntsc", "--nes.port1.type=NesController"]),  # portable settings start with no pad
    "snes": ("snesDebug", ["--snes.region=Ntsc", "--snes.port1.type=SnesController"]),
}


def mesen_trace(rom: Path, symbols: dict, trace: dict, fields: dict, work: Path, screen_every: int = 0, platform: str = "gb") -> dict:
    """Run the ROM headless in the pinned Mesen2 (--testRunner) with trace['inputs'] ([left,right,a,start] per step).
    fields = {name: [symbol, size_bytes]}; trace['counter'] = symbol of the 16-bit step counter the game increments
    last in each step (its low-byte write marks 'step finished'). Returns {"frames": [...], "screens": [...]}."""
    exe = core.which("Mesen")
    if not exe:
        raise core.ReportError("Mesen2 not installed (report setup mesen)")
    settings = Path(exe).parent / "settings.json"
    if not settings.exists():  # portable mode: without it Mesen opens its first-run window instead of running headless
        settings.write_text("{}", encoding="ascii")
    work.mkdir(parents=True, exist_ok=True)
    script = work / "trace.lua"
    script.write_text(MESEN_SCRIPT % {
        "inputs": ",".join("{" + ",".join(str(int(v)) for v in row) + "}" for row in trace["inputs"]),
        "fields": ",".join(f'{{"{k}",{symbols[s]},{n}}}' for k, (s, n) in fields.items()),
        "counter": symbols[trace["counter"]], "every": screen_every, "memtype": MESEN_PLATFORM[platform][0],
        "keys": ",".join(f'"{k}"' for k in MESEN_KEYS.get(platform, MESEN_KEYS["gb"]))}, encoding="utf-8")
    r = subprocess.run([exe, "--testRunner", f"--timeout={max(30, len(trace['inputs']) // 20)}", *MESEN_PLATFORM[platform][1],
                        "--doNotSaveSettings", str(script), str(rom)],
                       capture_output=True, text=True, timeout=600)
    line = next((l for l in r.stdout.splitlines() if l.startswith('{"frames"')), None)
    if r.returncode != 0 or line is None:
        raise core.ReportError(f"Mesen trace failed (exit {r.returncode}): {r.stdout[-400:]}")
    return json.loads(line)


ADAPTERS = {"gb": {"profile": PROFILES["gb"], "detect": gb_header, "extract": gb_extract, "reference": mesen_trace},
            "nes": {"profile": PROFILES["nes"], "detect": nes_header, "extract": nes_extract, "reference": mesen_trace},
            "snes": {"profile": PROFILES["snes"], "detect": snes_header, "extract": snes_extract, "reference": mesen_trace}}
