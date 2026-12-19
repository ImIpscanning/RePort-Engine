"""Asset pipeline: stable ids (content hash), dedupe, license tagging, PNG sprite-sheet slicing.
Anything that needs a Roblox asset id is marked `needs_upload` — this tool never uploads."""
import json
from pathlib import Path
from .core import sha256_file
from .detect import ASSET_EXT


def scan(root: Path, manifest: dict) -> dict:
    allowed = manifest.get("allowed_assets", [])
    entries, by_hash = [], {}
    for f in sorted(p for p in Path(root).rglob("*") if p.is_file() and p.suffix.lower() in ASSET_EXT):
        rel = f.relative_to(root).as_posix()
        if "*" not in allowed and rel not in allowed:
            entries.append({"path": rel, "status": "excluded-not-authorized"}); continue
        h = sha256_file(f)
        e = {"id": "asset_" + h[:16], "path": rel, "sha256": h, "category": ASSET_EXT[f.suffix.lower()],
             "kind": ASSET_EXT[f.suffix.lower()].split("/")[0], "license": manifest.get("license"),
             "provenance": {k: manifest.get(k) for k in ("owner", "authorization", "source")},
             "conversion": {"status": "not-converted", "reason": "no converter run for this kind"}, "output": None, "bytes": f.stat().st_size,
             "roblox": "needs_upload" if f.suffix.lower() in (".png", ".jpg", ".bmp", ".wav", ".ogg", ".mp3", ".fbx", ".obj") else "local"}
        if h in by_hash:
            e["duplicate_of"] = by_hash[h]
            e["conversion"] = {"status": "not-converted", "reason": "duplicate of " + by_hash[h]}
        else:
            by_hash[h] = e["id"]
        entries.append(e)
    return {"assets": entries, "unique": len(by_hash)}


def slice_sheet(png: Path, frame_w: int, frame_h: int, out_dir: Path) -> list[str]:
    """Cuts a sprite sheet into frames (nearest-neighbour safe: no resampling). Requires Pillow."""
    from PIL import Image
    img = Image.open(png)
    if img.width % frame_w or img.height % frame_h:
        raise ValueError(f"{png.name}: {img.size} is not a multiple of frame {frame_w}x{frame_h}")
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for row in range(img.height // frame_h):
        for col in range(img.width // frame_w):
            p = out_dir / f"{png.stem}_{row}_{col}.png"
            img.crop((col * frame_w, row * frame_h, (col + 1) * frame_w, (row + 1) * frame_h)).save(p)
            frames.append(p.name)
    return frames


def write_manifest(result: dict, path: Path):
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")


def const_tables(c_source: str) -> dict:
    """Constant int arrays of a (reconstructed) C-subset file, read through the compiler's own parser."""
    from .compiler import c_to_luau
    _, ir = c_to_luau(c_source)
    out = {}
    for g in ir["globals"]:
        if g.get("k") == "array" and g.get("const"):
            vals = [int(e["v"]) if e["k"] == "num" else -int(e["e"]["v"]) for e in g["init"]]
            out[g["name"]] = vals + [0] * (g["size"] - len(vals))
    return out


def tables_to_png(c_source: str, interface: dict, out_dir: Path) -> dict:
    """Indexed graphics tables -> palette-mode PNG sheets (pixel values stay the exact table indices; no resampling).
    The palette is decoded as 0x00RRGGBB: an assumption recorded in the manifest, not a recovered fact."""
    from PIL import Image
    tables, out_dir = const_tables(c_source), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pal = tables[interface["palette_array"]]
    rgb = [ch for c in pal for ch in ((c >> 16) & 255, (c >> 8) & 255, c & 255)]
    assets = []
    for t in interface["graphics_tables"]:
        data, w, h, n = tables[t["array"]], t["tile_w"], t["tile_h"], t["count"]
        if len(data) != w * h * n:
            raise ValueError(f"{t['array']}: {len(data)} values, expected {w}x{h}x{n}")
        if max(data) >= len(pal) or min(data) < 0:
            raise ValueError(f"{t['array']}: index outside the {len(pal)}-entry palette")
        img = Image.new("P", (w * n, h))
        img.putpalette(rgb)
        sheet = [data[(x // w) * w * h + y * w + x % w] for y in range(h) for x in range(w * n)]  # frames side by side
        img.putdata(sheet)
        path = out_dir / f"{t['array']}.png"
        img.save(path, optimize=False)
        round_trip = list(Image.open(path).getdata()) == sheet  # indices must come back unchanged
        assets.append({"file": path.name, "sha256": sha256_file(path), "size": [w * n, h], "frames": n, "frame_size": [w, h],
                       "source_array": t["array"], "role": t.get("role"), "mode": "indexed (P)", "round_trip_exact": round_trip})
    result = {"palette": {"array": interface["palette_array"], "entries": len(pal),
                          "decoding": "0x00RRGGBB assumed (channel order not established by the binary)"},
              "assets": assets}
    write_manifest(result, out_dir / "asset-manifest.json")
    return result
