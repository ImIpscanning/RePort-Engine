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
from . import core, snes, uir

PROFILES = {  # public hardware facts; only "gb" has an adapter so far
    "gb": {"platform": "Game Boy (DMG)", "cpu": "SM83", "resolution": [160, 144], "tile": 8, "bpp": 2,
           "palette": "4 shades via BGP/OBP0/OBP1", "fps": 59.73, "sprites": 40, "sprites_per_line": 10,
           "layers": ["background", "window", "sprites"], "buttons": ["up", "down", "left", "right", "a", "b", "select", "start"],
           "runtime": "2d"},
    "nes": {"platform": "NES", "cpu": "6502", "resolution": [256, 240], "tile": 8, "bpp": 2, "fps": 60.1, "runtime": "2d"},
    "snes": {"platform": "SNES", "cpu": "65C816", "resolution": [256, 224], "tile": 8, "bpp": [2, 4, 8], "fps": 60.1, "runtime": "2d"},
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
    """SDCC/GBDK .noi symbol file ('DEF _name 0xADDR') -> {name: address}."""
    out = {}
    for line in noi.read_text(encoding="ascii", errors="replace").splitlines():
        p = line.split()
        if len(p) == 3 and p[0] == "DEF":
            out[p[1]] = int(p[2], 16)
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


def gb_uir(header: dict, gfx: dict, spec: dict, rom_sha256: str) -> dict:
    """Asset + Scene IR for the data extracted from the ROM (uir.validate returns [])."""
    src = {"platform": "gb", "rom_sha256": rom_sha256, "title": header["title"]}
    doc = uir.new(src)
    doc["assets"]["items"] = [
        {"id": "tiles", "kind": "atlas", "source": {**src, "symbol": spec["tiles"][0]}, "status": "converted-locally",
         "props": {"count": len(gfx["tiles"]), "tile": [8, 8], "bpp": 2}},
        {"id": "palette", "kind": "palette", "source": {"platform": "gb", "note": "DMG shades 0-3; display colours are RePort's choice"},
         "status": "converted-locally", "props": {"colors": gfx["palette"]}}]
    doc["scene"]["scenes"] = [{"id": "screen", "dimensionality": "2d", "root": "screen", "resolution": PROFILES["gb"]["resolution"]}]
    doc["scene"]["nodes"] = [{"id": "screen", "kind": "screen", "props": {"layers": PROFILES["gb"]["layers"]}}]
    for k, cells in gfx["maps"].items():
        _, w, h = spec["maps"][k]
        doc["assets"]["items"].append({"id": f"map:{k}", "kind": "tilemap", "source": {**src, "symbol": spec["maps"][k][0]},
                                       "status": "converted-locally", "props": {"width": w, "height": h, "tileset": "tiles", "cells": cells}})
        doc["scene"]["nodes"].append({"id": k, "kind": "tilemap", "parent": "screen", "asset": f"map:{k}"})
    return doc


MESEN_SCRIPT = r"""-- generated by report/retro.py: feed one input row per game step, record fields when the step counter is written
local INPUTS = {%(inputs)s}
local FIELDS = {%(fields)s}
local MT = emu.memType.gameboyDebug
local n, total, out, screens, frames = 0, #INPUTS, {}, {}, 0
emu.addEventCallback(function()
  local i = INPUTS[math.min(n + 1, total)]
  emu.setInput({left = i[1] == 1, right = i[2] == 1, a = i[3] == 1, start = i[4] == 1}, 0)
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  frames = frames + 1
  if %(every)d > 0 and frames %% %(every)d == 0 then
    local buf, ids, map, nid = emu.getScreenBuffer(), {}, {}, 0
    for p = 1, #buf do
      local c = buf[p] & 0xFFFFFF
      if map[c] == nil then map[c] = nid; nid = nid + 1 end
      ids[p] = string.char(48 + map[c])
    end
    local cols = {}
    for c, id in pairs(map) do cols[#cols + 1] = string.format('"%%d":%%d', id, c) end
    screens[#screens + 1] = string.format('{"steps":%%d,"colors":{%%s},"px":"%%s"}', n, table.concat(cols, ","), table.concat(ids))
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


def mesen_trace(rom: Path, symbols: dict, trace: dict, fields: dict, work: Path, screen_every: int = 0) -> dict:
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
        "counter": symbols[trace["counter"]], "every": screen_every}, encoding="utf-8")
    # a plain DMG without frame blending (Mesen's defaults colourise DMG games as a GBC and blend frames)
    r = subprocess.run([exe, "--testRunner", f"--timeout={max(30, len(trace['inputs']) // 20)}", "--gameboy.model=Gameboy",
                        "--gameboy.blendFrames=false", "--doNotSaveSettings", str(script), str(rom)],
                       capture_output=True, text=True, timeout=600)
    line = next((l for l in r.stdout.splitlines() if l.startswith('{"frames"')), None)
    if r.returncode != 0 or line is None:
        raise core.ReportError(f"Mesen trace failed (exit {r.returncode}): {r.stdout[-400:]}")
    return json.loads(line)


ADAPTERS = {"gb": {"profile": PROFILES["gb"], "detect": gb_header, "extract": gb_extract, "reference": mesen_trace}}
