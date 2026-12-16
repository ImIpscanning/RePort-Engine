"""Universal game detector. Evidence-based: every claim lists the file that supports it.
support levels: compatible (adapter transforms it), partial, recognized (identified, no adapter), none."""
import json
from collections import Counter
from pathlib import Path

ENGINE_MARKERS = [  # (engine, marker relative path or glob, support)
    ("Unity", "ProjectSettings/ProjectVersion.txt", "recognized"),
    ("Unreal Engine", "*.uproject", "recognized"),
    ("Godot", "project.godot", "recognized"),
    ("GameMaker", "*.yyp", "recognized"),
    ("RPG Maker MV/MZ", "js/rpg_core.js", "recognized"),
    ("RPG Maker MZ", "js/rmmz_core.js", "recognized"),
    ("Ren'Py", "game/*.rpy", "recognized"),
    ("Source", "gameinfo.txt", "recognized"),
    ("CryEngine", "*.cryproject", "recognized"),
    ("LOVE2D", "main.lua", "partial"),
]
LANG_EXT = {".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".cc": "C++", ".cs": "C#", ".lua": "Lua",
            ".luau": "Luau", ".js": "JavaScript", ".ts": "TypeScript", ".py": "Python", ".rs": "Rust", ".gd": "GDScript"}
ASSET_EXT = {".png": "sprite/texture", ".bmp": "sprite/texture", ".jpg": "texture", ".gif": "sprite",
             ".obj": "model", ".fbx": "model", ".gltf": "model", ".glb": "model", ".blend": "model",
             ".wav": "audio", ".ogg": "audio", ".mp3": "audio", ".tmx": "tilemap", ".json": "data", ".ttf": "font"}
ROM_EXT = {".nes": "NES ROM", ".gb": "Game Boy ROM", ".gbc": "GBC ROM", ".sfc": "SNES ROM", ".gba": "GBA ROM"}
BINARY_EXT = {".exe": "PE executable", ".dll": "PE library", ".so": "ELF library", ".elf": "ELF"}
# Languages with a real transformer in this repo (see docs/LANGUAGE_SUBSETS.md)
TRANSFORMABLE = {"C": "c-subset", "Lua": "lua-passthrough", "Luau": "luau-passthrough"}
MAX_FILES = 50_000  # resource budget for huge trees
PE_MACHINE = {0x14C: "x86", 0x8664: "x86_64", 0xAA64: "arm64", 0x1C4: "arm"}
ELF_MACHINE = {3: "x86", 0x3E: "x86_64", 0x28: "arm", 0xB7: "arm64", 0xF3: "riscv"}


def sniff(path):
    """Identify a binary/ROM from its header bytes (content beats extension). Reads at most 512 bytes."""
    with open(path, "rb") as f:
        h = f.read(512)
    u16 = lambda o: int.from_bytes(h[o:o + 2], "little")
    if h[:2] == b"MZ" and len(h) >= 0x40:
        o = int.from_bytes(h[0x3C:0x40], "little")
        if h[o:o + 4] == b"PE\0\0":
            return {"format": "PE", "arch": PE_MACHINE.get(u16(o + 4), hex(u16(o + 4))),
                    "dll": bool(u16(o + 22) & 0x2000)}
        return {"format": "MZ/DOS", "arch": "x86-16"}
    if h[:4] == b"\x7fELF":
        return {"format": "ELF", "arch": ELF_MACHINE.get(u16(0x12), hex(u16(0x12))), "bits": 64 if h[4] == 2 else 32}
    if h[:4] == b"NES\x1a":
        return {"format": "iNES", "platform": "NES", "cpu": "6502", "mapper": (h[6] >> 4) | (h[7] & 0xF0),
                "prg_kb": h[4] * 16, "chr_kb": h[5] * 8}
    if h[0x104:0x108] == bytes.fromhex("CEED6666"):
        return {"format": "GB", "platform": "Game Boy Color" if h[0x143] in (0x80, 0xC0) else "Game Boy", "cpu": "SM83",
                "title": h[0x134:0x143].split(b"\0")[0].decode("ascii", "replace")}
    if len(h) > 0xB2 and h[0xB2] == 0x96:
        return {"format": "GBA", "platform": "Game Boy Advance", "cpu": "ARM7TDMI",
                "title": h[0xA0:0xAC].split(b"\0")[0].decode("ascii", "replace")}
    return None


def detect(root) -> dict:
    root = Path(root)
    files = [root] if root.is_file() else [p for _, p in zip(range(MAX_FILES), root.rglob("*")) if p.is_file()]
    base = root if root.is_dir() else root.parent
    rel = lambda p: str(p.relative_to(base)).replace("\\", "/")
    langs, assets, evidence, limits = Counter(), Counter(), [], []
    roms, bins = [], []
    for f in files:
        ext = f.suffix.lower()
        if ext in LANG_EXT: langs[LANG_EXT[ext]] += 1
        if ext in ASSET_EXT: assets[ASSET_EXT[ext]] += 1
        if ext in ROM_EXT or ext in BINARY_EXT:
            info = sniff(f) or {"format": "unknown (header not recognized)"}
            (roms if ext in ROM_EXT or "platform" in info else bins).append({"path": rel(f), **info})
    engine, engine_support, declared = "unknown", "none", None
    if root.is_dir():
        for name, marker, sup in ENGINE_MARKERS:
            hit = next(iter(root.glob(marker)), None)
            if hit:
                engine, engine_support = name, sup
                evidence.append(f"{name}: {rel(hit)}")
                break
        if (root / "report.game.json").exists():
            engine, engine_support = "RePort fixture", "compatible"
            evidence.append("report.game.json")
            declared = json.loads((root / "report.game.json").read_text(encoding="utf-8")).get("kind")
    if roms: limits.append("ROMs are recognized only; no CPU-emulation/decompilation adapter exists")
    if bins: limits.append("Binaries are recognized only; analysis requires an external authorized tool (e.g. REA) whose output is imported")
    from . import registry
    adapters = sorted({TRANSFORMABLE[l] for l in langs if l in TRANSFORMABLE})
    untransformable = sorted(l for l in langs if l not in TRANSFORMABLE)
    if untransformable: limits.append(f"No transformer for: {', '.join(untransformable)}")
    dim = declared or "unknown"
    if not declared and assets.get("model"): dim = "3d"
    elif not declared and (assets.get("sprite/texture") or assets.get("tilemap") or assets.get("sprite")): dim = "2d"
    # confidence: share of files we have a concrete classification for
    classified = sum(langs.values()) + sum(assets.values()) + len(roms) + len(bins)
    confidence = round(classified / len(files), 2) if files else 0.0
    support = "compatible" if adapters and not untransformable else "partial" if adapters else (
        "recognized" if classified else "none")
    return {"engine": engine, "engine_support": engine_support, "dimensionality": dim,
            "languages": dict(langs), "assets": dict(assets), "roms": roms, "binaries": bins,
            "adapters": adapters, "support": support, "runtime": registry.select_runtime({"dimensionality": dim}), "limitations": limits,
            "evidence": evidence, "file_count": len(files), "confidence": confidence}
