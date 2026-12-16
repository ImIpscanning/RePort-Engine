"""Builds a Rojo project tree and a Roblox XML place (.rbxlx) from one in-memory tree.
.rbxlx is written directly (documented XML format) so a place exists even without Rojo installed;
the binary .rbxl requires `rojo build` (see BLOCKERS.md)."""
import json, shutil, subprocess
from pathlib import Path
from xml.sax.saxutils import escape
from . import core

# service -> rojo folder; script suffix decides class
SERVICES = {"ServerScriptService": "server", "ReplicatedStorage": "shared",
            "StarterPlayer.StarterPlayerScripts": "client", "StarterGui": "gui", "ServerStorage": "storage"}
SUFFIX_CLASS = [(".server.luau", "Script"), (".client.luau", "LocalScript"), (".luau", "ModuleScript")]


def script_class(filename):
    for suf, cls in SUFFIX_CLASS:
        if filename.endswith(suf):
            return cls, filename[: -len(suf)]
    raise ValueError(f"not a Luau script: {filename}")


def write_tree(src_root: Path, tree: dict):
    """tree: {"ReplicatedStorage": {"Game.luau": code, "RePortRuntime": {"GameLoop.luau": code}}, ...}"""
    if src_root.exists():
        shutil.rmtree(src_root)
    def walk(d, node):
        d.mkdir(parents=True, exist_ok=True)
        for name, v in node.items():
            if isinstance(v, dict): walk(d / name, v)
            else: (d / name).write_text(v, encoding="utf-8")
    for service, node in tree.items():
        walk(src_root / SERVICES[service], node)


def rojo_project(name, tree):
    proj = {"name": name, "tree": {"$className": "DataModel"}}
    for service in tree:
        parts = service.split(".")
        node = proj["tree"].setdefault(parts[0], {"$className": parts[0]})
        if len(parts) == 2:
            node = node.setdefault(parts[1], {"$className": parts[1]})
        node["$path"] = f"src/{SERVICES[service]}"
    return proj


def _cdata(s):
    return "<![CDATA[" + s.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def rbxlx(tree):
    ref = iter(range(1, 1 << 30))
    def item(cls, name, body="", children=""):
        return (f'<Item class="{cls}" referent="RBX{next(ref)}"><Properties>'
                f'<string name="Name">{escape(name)}</string>{body}</Properties>{children}</Item>')
    def node(name, v):
        if isinstance(v, dict):
            return item("Folder", name, children="".join(node(k, c) for k, c in v.items()))
        cls, base = script_class(name)
        return item(cls, base, f'<ProtectedString name="Source">{_cdata(v)}</ProtectedString>')
    out, nested = [], {}
    for service, n in tree.items():
        parts = service.split(".")
        kids = "".join(node(k, c) for k, c in n.items())
        if len(parts) == 2:
            nested.setdefault(parts[0], []).append(item(parts[1], parts[1], children=kids))
        else:
            out.append(item(parts[0], parts[0], children=kids))
    out += [item(svc, svc, children="".join(ch)) for svc, ch in nested.items()]
    return '<roblox version="4">' + "".join(out) + "</roblox>"


def build(out_dir: Path, name: str, tree: dict) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_tree(out_dir / "src", tree)
    (out_dir / "default.project.json").write_text(json.dumps(rojo_project(name, tree), indent=2), encoding="utf-8")
    (out_dir / "Game.rbxlx").write_text(rbxlx(tree), encoding="utf-8")
    result = {"rojo_project": str(out_dir / "default.project.json"), "rbxlx": str(out_dir / "Game.rbxlx"), "rbxl": None}
    rojo = core.which("rojo")
    if rojo:
        r = subprocess.run([rojo, "build", str(out_dir / "default.project.json"), "-o", str(out_dir / "Game.rbxl")],
                           capture_output=True, text=True)
        result["rbxl"] = str(out_dir / "Game.rbxl") if r.returncode == 0 else None
        result["rojo_log"] = (r.stdout + r.stderr)[-2000:]
    else:
        result["rojo_log"] = "rojo not installed: Game.rbxl not produced (Game.rbxlx opens in Studio)"
    return result


def typecheck(place_dir: Path) -> dict:
    """Roblox-aware type check of a built place (luau-lsp + pinned Roblox definitions + Rojo sourcemap).
    luau-lsp exits 0 even with errors, so every reported diagnostic line counts as a failure."""
    lsp, rojo = core.which("luau-lsp"), core.which("rojo")
    defs = core.TOOLS_ROOT / "bin" / "globalTypes.None.d.luau"
    if not (lsp and rojo and defs.exists()):
        return {"checked": False, "reason": "luau-lsp, rojo or Roblox definitions missing in tools/"}
    place_dir = Path(place_dir)
    subprocess.run([rojo, "sourcemap", "default.project.json", "--output", "sourcemap.json"], cwd=place_dir,
                   capture_output=True, text=True, check=True)
    r = subprocess.run([lsp, "analyze", "--platform=roblox", f"--definitions=@roblox={defs}", "--sourcemap=sourcemap.json",
                        "--formatter=plain", "src"], cwd=place_dir, capture_output=True, text=True, timeout=300)
    diags = [l for l in (r.stdout + r.stderr).splitlines() if "(W" in l or "Error" in l]
    return {"checked": True, "errors": len(diags), "diagnostics": diags[:200]}
