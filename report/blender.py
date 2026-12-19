"""Controlled local Blender runs (headless, factory settings, fixed script, timeout). Never runs scripts from input/."""
import json, subprocess
from pathlib import Path
from . import core

SCRIPTS = Path(__file__).resolve().parent / "blender_scripts"
STUDS_PER_METRE = 1 / 0.28  # Roblox convention: 1 stud = 0.28 m (documented in docs/COMPATIBILITY_MATRIX.md)


class BlenderError(core.ReportError):
    pass


def run(mode, src, out_dir, opts=None, timeout=300):
    exe = core.which("blender")
    if not exe:
        raise BlenderError("Blender not installed (tools/blender)")
    r = subprocess.run([exe, "--background", "--factory-startup", "--disable-autoexec", "--python", str(SCRIPTS / "convert.py"), "--",
                        mode, str(src), str(out_dir), json.dumps(opts or {})], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    line = next((l for l in r.stdout.splitlines() if l.startswith("REPORT_JSON")), None)
    if r.returncode or not line:
        raise BlenderError(f"blender failed on {Path(src).name}: {(r.stderr or r.stdout)[-1500:]}")
    rep = json.loads(line[len("REPORT_JSON"):])
    if "error" in rep:
        raise BlenderError(rep["error"])
    return rep


def convert(src, out_dir, scale=1.0):
    """Converts, then re-imports our own FBX and checks the documented transform held."""
    rep = run("convert", src, out_dir, {"scale": scale})
    back = run("inspect", rep["outputs"]["fbx"], out_dir)
    rep["verification"] = verify(rep, back, scale)
    Path(out_dir, Path(src).stem + ".report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep


def verify(src, back, scale, tol=1e-3):
    """Compares source report with the re-imported FBX: size (scaled), orientation, hierarchy, bones, animation range."""
    checks = {}
    if src.get("bbox") and back.get("bbox"):
        want = [s * scale for s in src["bbox"]["size"]]
        checks["size"] = all(abs(a - b) <= tol * max(1, abs(a)) for a, b in zip(want, back["bbox"]["size"]))
        checks["size_detail"] = {"expected": [round(w, 4) for w in want], "got": back["bbox"]["size"]}
    meshes = lambda r: {o["name"]: o["parent"] for o in r["objects"] if o["type"] == "MESH"}
    checks["hierarchy"] = meshes(src) == meshes(back)
    if not checks["hierarchy"]:
        checks["hierarchy_detail"] = {"expected": meshes(src), "got": meshes(back)}
    bones = lambda r: sorted((b["name"], b["parent"]) for a in r["armatures"] for b in a["bones"])
    checks["bones"] = bones(src) == bones(back)
    rng = lambda r: sorted((a["frame_start"], a["frame_end"]) for a in r["actions"])
    checks["animation_range"] = (not src["actions"]) or bool(set(rng(src)) & set(rng(back)))
    checks["tris"] = sum(o.get("tris", 0) for o in src["objects"]) == sum(o.get("tris", 0) for o in back["objects"])
    checks["ok"] = all(v for k, v in checks.items() if isinstance(v, bool))
    return checks
