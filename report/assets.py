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
             "license": manifest.get("license"), "bytes": f.stat().st_size,
             "roblox": "needs_upload" if f.suffix.lower() in (".png", ".jpg", ".bmp", ".wav", ".ogg", ".mp3", ".fbx", ".obj") else "local"}
        if h in by_hash:
            e["duplicate_of"] = by_hash[h]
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
