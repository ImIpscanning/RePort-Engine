"""Godot project adapter (V5 §18-20): project.godot + text scenes (.tscn/.tres) -> UIR scene/assets layers and one
self-contained Luau game module (scripts compiled by gdfront + scene data + node runtime).

Nothing from the project is executed here: files are parsed as data. Running the ORIGINAL project in Godot (headless,
reference side of the equivalence) lives in `run_headless` and is only called by equivalence.run_gd_trace.
Dimensionality comes from the scene's node types and is never upgraded (a 2D scene stays 2D)."""
import hashlib, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
from . import core, gdfront, uir

ROOT = Path(__file__).resolve().parents[1]
GODOT_NAMES = ("Godot_v4.8-stable_win64_console", "godot4", "godot")
FPS = 60

# ---------------------------------------------------------------- text resource format ------------------------------


class ResourceError(Exception):
    pass


class _Val:
    """Parser for Godot's text resource values: numbers, strings, bools, null, arrays, dictionaries and constructors
    such as Vector2(1, 2), ExtResource("1_x"), Object(InputEventKey, "keycode": 65)."""

    def __init__(self, s, i=0, line=1): self.s, self.i, self.line = s, i, line

    def ws(self):
        s = self.s
        while self.i < len(s) and s[self.i] in " \t\r\n;":
            if s[self.i] == ";":  # comment to end of line
                while self.i < len(s) and s[self.i] != "\n": self.i += 1
                continue
            if s[self.i] == "\n": self.line += 1
            self.i += 1

    def value(self):
        self.ws(); s, c = self.s, self.s[self.i:self.i + 1]
        if c in ('"',) or (c in "&^" and s[self.i + 1:self.i + 2] == '"'):
            if c != '"': self.i += 1
            return self.string()
        if c == "[":
            self.i += 1; out = []
            while True:
                self.ws()
                if s[self.i] == "]": self.i += 1; return out
                out.append(self.value()); self.ws()
                if s[self.i] == ",": self.i += 1
        if c == "{":
            self.i += 1; out = {}
            while True:
                self.ws()
                if s[self.i] == "}": self.i += 1; return out
                k = self.value(); self.ws()
                if s[self.i] != ":": raise ResourceError(f"line {self.line}: expected ':' in dictionary")
                self.i += 1; out[str(k)] = self.value(); self.ws()
                if s[self.i] == ",": self.i += 1
        m = re.compile(r"[-+]?(?:\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?|inf|nan)").match(s, self.i)
        if m and m.group(0):
            self.i = m.end(); t = m.group(0)
            if t.lstrip("+-") in ("inf", "nan"): return float(t)
            return float(t) if any(ch in t for ch in ".eE") else int(t)
        m = re.compile(r"[A-Za-z_][\w]*").match(s, self.i)
        if not m: raise ResourceError(f"line {self.line}: unexpected {s[self.i:self.i + 20]!r}")
        self.i = m.end(); name = m.group(0)
        if name in ("true", "false"): return name == "true"
        if name == "null": return None
        self.ws()
        if self.s[self.i:self.i + 1] != "(": return {"ident": name}
        self.i += 1; args, kw = [], {}
        while True:
            self.ws()
            if s[self.i] == ")": self.i += 1; break
            a = self.value(); self.ws()
            if s[self.i] == ":": self.i += 1; kw[str(a)] = self.value(); self.ws()
            else: args.append(a)
            if s[self.i] == ",": self.i += 1
        out = {"ctor": name, "args": args}
        if kw: out["kw"] = kw
        return out

    def string(self):
        s, out = self.s, []
        self.i += 1
        while True:
            if self.i >= len(s): raise ResourceError(f"line {self.line}: unterminated string")
            c = s[self.i]
            if c == '"': self.i += 1; return "".join(out)
            if c == "\\":
                e = s[self.i + 1]
                out.append({"n": "\n", "t": "\t", "r": "\r"}.get(e, e)); self.i += 2; continue
            if c == "\n": self.line += 1
            out.append(c); self.i += 1


def parse_resource(text: str) -> dict:
    """Godot text resource / scene / ConfigFile (project.godot) -> {"sections": [{tag, attrs, props, line}]}.
    Properties before the first section (ConfigFile globals) go into a section with tag None."""
    p = _Val(text.replace("\r\n", "\n"))
    sections = [{"tag": None, "attrs": {}, "props": {}, "line": 1}]
    s = p.s
    while True:
        p.ws()
        if p.i >= len(s): break
        if s[p.i] == "[":
            line = p.line; p.i += 1
            m = re.compile(r"[\w/.]+").match(s, p.i)
            if not m: raise ResourceError(f"line {line}: bad section header")
            tag = m.group(0); p.i = m.end(); attrs = {}
            while True:
                p.ws()
                if s[p.i] == "]": p.i += 1; break
                m = re.compile(r"[\w/.]+").match(s, p.i)
                if not m: raise ResourceError(f"line {p.line}: bad attribute in [{tag}]")
                p.i = m.end(); p.ws()
                if s[p.i] != "=": raise ResourceError(f"line {p.line}: expected '=' in [{tag}]")
                p.i += 1; attrs[m.group(0)] = p.value()
            sections.append({"tag": tag, "attrs": attrs, "props": {}, "line": line})
            continue
        line = p.line
        j = s.find("=", p.i)
        nl = s.find("\n", p.i)
        if j < 0 or (0 <= nl < j): raise ResourceError(f"line {line}: expected key = value")
        key = s[p.i:j].strip().strip('"'); p.i = j + 1
        sections[-1]["props"][key] = p.value()
    if not sections[0]["props"]: sections.pop(0)
    return {"sections": sections}


# ---------------------------------------------------------------- project / scenes ----------------------------------
FAM_2D = {"Node2D", "Sprite2D", "AnimatedSprite2D", "Marker2D", "Camera2D", "Polygon2D", "Line2D", "CharacterBody2D",
          "RigidBody2D", "StaticBody2D", "AnimatableBody2D", "Area2D", "CollisionShape2D", "CollisionPolygon2D",
          "TileMap", "TileMapLayer", "GPUParticles2D", "CPUParticles2D", "AudioStreamPlayer2D", "Path2D", "PathFollow2D",
          "RayCast2D", "VisibleOnScreenNotifier2D", "Parallax2D", "ParallaxBackground", "ParallaxLayer"}
FAM_UI = {"Control", "Label", "ColorRect", "Button", "Panel", "TextureRect", "RichTextLabel", "HBoxContainer",
          "VBoxContainer", "MarginContainer", "CenterContainer", "ProgressBar", "LineEdit"}
FAM_3D = {"Node3D", "MeshInstance3D", "Marker3D", "Camera3D", "DirectionalLight3D", "OmniLight3D", "SpotLight3D",
          "CharacterBody3D", "RigidBody3D", "StaticBody3D", "AnimatableBody3D", "Area3D", "CollisionShape3D",
          "CSGBox3D", "CSGSphere3D", "CSGMesh3D", "Sprite3D", "GPUParticles3D", "AudioStreamPlayer3D",
          "WorldEnvironment", "Path3D", "PathFollow3D", "RayCast3D", "GridMap"}
# node types whose engine behaviour (beyond being a transform in the tree) is ported: everything else is diagnosed
PORTED = {"Node", "Node2D", "Node3D", "Marker2D", "Marker3D", "Polygon2D", "Label", "Control", "MeshInstance3D",
          "Camera2D", "Camera3D", "DirectionalLight3D", "OmniLight3D", "ColorRect"}
PRIMITIVE_MESHES = {"BoxMesh", "SphereMesh", "CylinderMesh", "CapsuleMesh", "PlaneMesh", "QuadMesh", "PrismMesh"}
ASSET_KIND_BY_TYPE = {"Texture2D": "texture", "CompressedTexture2D": "texture", "ImageTexture": "texture",
                      "AtlasTexture": "atlas", "AudioStream": "audio", "AudioStreamWAV": "audio",
                      "AudioStreamOggVorbis": "audio", "AudioStreamMP3": "audio", "Mesh": "model", "ArrayMesh": "model",
                      "Material": "material", "StandardMaterial3D": "material", "ShaderMaterial": "material",
                      "CanvasItemMaterial": "material", "Animation": "animation", "AnimationLibrary": "animation",
                      "TileSet": "tilemap", "SpriteFrames": "sprite"}


def dim_family(t):
    if t in FAM_3D: return "3d"
    if t in FAM_2D: return "2d"
    if t in FAM_UI: return "ui"
    return "node"


def godot_exe():
    for n in GODOT_NAMES:
        p = core.which(n)
        if p: return p
    return None


def load_project(project_dir: Path) -> dict:
    project_dir = Path(project_dir)
    f = project_dir / "project.godot"
    if not f.is_file(): raise ResourceError(f"{project_dir}: no project.godot")
    secs = parse_resource(f.read_text(encoding="utf-8"))["sections"]
    get = lambda tag: next((s["props"] for s in secs if s["tag"] == tag), {})
    app, inp = get("application"), get("input")
    actions = {}
    for name, v in inp.items():
        binds = []
        for ev in (v.get("events", []) if isinstance(v, dict) else []):
            if isinstance(ev, dict) and ev.get("ctor") == "Object":
                kw = ev.get("kw", {})
                for k in ("physical_keycode", "keycode"):
                    if kw.get(k): binds.append(f"{ev['args'][0]['ident'] if ev['args'] and isinstance(ev['args'][0], dict) else 'event'}:{k}={kw[k]}"); break
        actions[name] = binds
    phys = get("physics").get("common/physics_ticks_per_second", FPS)
    return {"name": app.get("config/name", project_dir.name), "main_scene": app.get("run/main_scene"),
            "actions": actions, "physics_fps": phys}


def res_to_path(project_dir: Path, res: str) -> Path:
    if not res.startswith("res://"): raise ResourceError(f"{res}: only res:// paths are supported")
    p = (Path(project_dir) / res[6:]).resolve()
    if not p.is_relative_to(Path(project_dir).resolve()): raise ResourceError(f"{res}: path escapes the project")
    return p


def _vec(v, n):
    if isinstance(v, dict) and v.get("ctor") in ("Vector2", "Vector3") and len(v["args"]) == n: return [float(x) for x in v["args"]]
    return None


def _color(v):
    if isinstance(v, dict) and v.get("ctor") == "Color":
        a = [float(x) for x in v["args"]]
        return a + [1.0] * (4 - len(a))
    return None


def load_scene(project_dir: Path, res: str, diags: list, _depth=0) -> dict:
    """A .tscn -> {"nodes": [{path, name, type, parent, script, props, raw, line}], "connections", "ext", "sub"}.
    Instanced sub-scenes are expanded in place (their nodes get paths under the instancing node)."""
    if _depth > 8: raise ResourceError(f"{res}: scene instancing nested too deep")
    f = res_to_path(project_dir, res)
    secs = parse_resource(f.read_text(encoding="utf-8"))["sections"]
    ext = {str(s["attrs"].get("id")): s["attrs"] for s in secs if s["tag"] == "ext_resource"}
    sub = {str(s["attrs"].get("id")): {"type": s["attrs"].get("type"), "props": s["props"], "line": s["line"]}
           for s in secs if s["tag"] == "sub_resource"}
    nodes, conns, by_path = [], [], {}
    for s in secs:
        if s["tag"] == "node":
            a, L = s["attrs"], s["line"]
            name = a.get("name")
            parent = a.get("parent")
            path = "." if parent is None else (name if parent == "." else f"{parent}/{name}")
            inst = a.get("instance")
            if isinstance(inst, dict) and inst.get("ctor") == "ExtResource":
                e = ext.get(str(inst["args"][0]))
                if not e: raise ResourceError(f"{res}:{L}: unknown ExtResource {inst['args'][0]}")
                child = load_scene(project_dir, e["path"], diags, _depth + 1)
                base = len(nodes)
                for n in child["nodes"]:
                    n = dict(n)
                    n["path"] = path if n["path"] == "." else f"{path}/{n['path']}"
                    n["parent"] = parent if n["parent"] is None else (path if n["parent"] == "." else f"{path}/{n['parent']}")
                    if n["path"] == path:
                        n["name"] = name; n["props"] = {**n["props"], **s["props"]}; n["raw"] = {**n["raw"], **s["props"]}
                    nodes.append(n); by_path[n["path"]] = n
                for c in child["conns"]:
                    fix = lambda q: path if q == "." else f"{path}/{q}"
                    conns.append({**c, "from": fix(c["from"]), "to": fix(c["to"])})
                for k, v in child["ext"].items(): ext.setdefault(f"{res}#{k}", v)
                for k, v in child["sub"].items(): sub.setdefault(f"{res}#{k}", v)
                continue
            if path in by_path and not a.get("type"):  # editable children of an instance: property overrides
                by_path[path]["props"].update(s["props"]); by_path[path]["raw"].update(s["props"]); continue
            script = None
            sc = s["props"].get("script")
            if isinstance(sc, dict) and sc.get("ctor") == "ExtResource":
                script = ext.get(str(sc["args"][0]), {}).get("path")
            elif isinstance(sc, dict) and sc.get("ctor") == "SubResource":
                diags.append({"level": "error", "line": L, "file": res, "msg": f"node {path}: built-in (embedded) scripts are not supported; save the script as a .gd file"})
            n = {"path": path, "name": name, "type": a.get("type", "Node"), "parent": parent, "script": script,
                 "props": {k: v for k, v in s["props"].items() if k != "script"}, "raw": dict(s["props"]), "line": L,
                 "file": res, "ext": ext, "sub": sub}
            nodes.append(n); by_path[path] = n
        elif s["tag"] == "connection":
            a = s["attrs"]
            flags = int(a.get("flags", 0) or 0)
            if flags & 1: diags.append({"level": "error", "line": s["line"], "file": res, "msg": f"connection {a.get('signal')}: deferred connections are not supported"})
            if a.get("binds") or a.get("unbinds"): diags.append({"level": "error", "line": s["line"], "file": res, "msg": f"connection {a.get('signal')}: bound arguments are not supported"})
            conns.append({"signal": a["signal"], "from": a["from"], "to": a["to"], "method": a["method"], "line": s["line"]})
    if not nodes: raise ResourceError(f"{res}: scene has no nodes")
    return {"nodes": nodes, "conns": conns, "ext": ext, "sub": sub}


def dimensionality(nodes) -> tuple[str, list]:
    """2d / 3d from node types. Root decides; a plain Node root is 3d only if it holds Node3D-family nodes.
    Never upgrades: a scene without Node3D-family nodes is 2d."""
    notes = []
    fams = {dim_family(n["type"]) for n in nodes}
    root = dim_family(nodes[0]["type"])
    if root == "3d": d = "3d"
    elif root in ("2d", "ui"): d = "2d"
    else: d = "3d" if "3d" in fams else "2d"
    if d == "2d" and "3d" in fams: notes.append("3D nodes inside a 2D scene are kept as data only (no 3D rendering for a 2D game)")
    return d, notes


def _resolve_sub(n, v):
    if isinstance(v, dict) and v.get("ctor") == "SubResource": return n["sub"].get(str(v["args"][0]))
    if isinstance(v, dict) and v.get("ctor") == "ExtResource": return {"ext": n["ext"].get(str(v["args"][0]))}
    return None


def _visual_and_props(n, dim, diags, assets, colliders):
    """Script-visible properties (data for the runtime) and presentation data (for the host) of one node."""
    t, raw, props, vis = n["type"], n["raw"], {}, None
    fam = dim_family(t)
    for k, v in n["props"].items():
        if k in ("position", "scale") and fam == "2d" and _vec(v, 2): props[k] = {"t": "Vector2", "v": _vec(v, 2)}
        elif k == "rotation" and fam == "2d" and isinstance(v, (int, float)): props[k] = float(v)
        elif k == "visible" and isinstance(v, bool): props[k] = v
        elif k == "text" and isinstance(v, str): props[k] = v
        elif k == "transform" and fam == "3d" and isinstance(v, dict) and v.get("ctor") == "Transform3D":
            m = [float(x) for x in v["args"]]
            props["position"] = {"t": "Vector3", "v": m[9:12]}
            if m[:9] != [1, 0, 0, 0, 1, 0, 0, 0, 1]:
                diags.append({"level": "warning", "line": n["line"], "file": n["file"],
                              "msg": f"node {n['path']}: rotated/scaled transform kept for rendering only; script-visible rotation/scale start at identity"})
                vis = {"basis": m[:9]}
        elif k in ("position", "rotation", "scale") and fam == "3d":
            if k == "position" and _vec(v, 3): props[k] = {"t": "Vector3", "v": _vec(v, 3)}
        elif isinstance(v, (int, float, str, bool)) and n["script"]: props[k] = v  # script member overrides (@export)
        elif isinstance(v, dict) and v.get("ctor") in ("Vector2", "Vector3") and n["script"]:
            props[k] = {"t": v["ctor"], "v": [float(x) for x in v["args"]]}
    basis = (vis or {}).get("basis")
    if t == "Polygon2D":
        pts = raw.get("polygon", {}).get("args", []) if isinstance(raw.get("polygon"), dict) else []
        xs, ys = pts[0::2], pts[1::2]
        vis = {"kind": "rect", "rect": [min(xs), min(ys), max(xs), max(ys)] if xs else [0, 0, 0, 0],
               "color": _color(raw.get("color")) or [1, 1, 1, 1]}
    elif t == "ColorRect":
        vis = {"kind": "rect", "rect": [float(raw.get("offset_left", 0)), float(raw.get("offset_top", 0)),
                                        float(raw.get("offset_right", 0)), float(raw.get("offset_bottom", 0))],
               "color": _color(raw.get("color")) or [1, 1, 1, 1]}
    elif t == "Label": vis = {"kind": "label"}
    elif t == "Camera2D": vis = {"kind": "camera2d"}
    elif t == "Camera3D": vis = {"kind": "camera3d", "fov": float(raw.get("fov", 75.0))}
    elif t == "MeshInstance3D":
        mesh = _resolve_sub(n, raw.get("mesh"))
        mat = _resolve_sub(n, raw.get("material_override") or raw.get("surface_material_override/0"))
        if mesh and mesh.get("type") in PRIMITIVE_MESHES:
            mp = mesh["props"]
            size = _vec(mp.get("size"), 3) if mesh["type"] == "BoxMesh" else None
            if size is None:
                defaults = {"BoxMesh": [1, 1, 1], "SphereMesh": [1, 1, 1], "CylinderMesh": [1, 2, 1], "CapsuleMesh": [1, 2, 1],
                            "PlaneMesh": [2, 0, 2], "QuadMesh": [1, 1, 0], "PrismMesh": [1, 1, 1]}
                size = defaults[mesh["type"]]
                if mesh["type"] in ("SphereMesh", "CylinderMesh", "CapsuleMesh"):
                    r = float(mp.get("radius", 0.5)); h = float(mp.get("height", size[1]))
                    size = [2 * r, h, 2 * r]
            vis = {"kind": "mesh", "primitive": mesh["type"], "size": size, "color": [1, 1, 1, 1]}
            aid = f"{n['file']}#{mesh['type']}:{n['path']}"
            assets.append({"id": aid, "kind": "model", "source": {"file": n["file"], "sub_resource": mesh["type"], "line": mesh["line"]},
                           "props": {"primitive": mesh["type"], "size": size, "converted_to": "Part size in the generated scene data"},
                           "status": "converted-locally"})
            if mat and mat.get("type") == "StandardMaterial3D":
                vis["color"] = _color(mat["props"].get("albedo_color")) or [1, 1, 1, 1]
                assets.append({"id": aid + "/material", "kind": "material", "source": {"file": n["file"], "sub_resource": "StandardMaterial3D", "line": mat["line"]},
                               "props": {"albedo_color": vis["color"], "converted_to": "Part color (other material channels not converted)"},
                               "status": "converted-locally"})
            elif mat: diags.append({"level": "warning", "line": n["line"], "file": n["file"], "msg": f"node {n['path']}: material {mat.get('type') or 'file'} not converted"})
        else:
            diags.append({"level": "warning", "line": n["line"], "file": n["file"],
                          "msg": f"node {n['path']}: mesh is not a primitive sub_resource; it is listed as a not-converted asset"})
            vis = {"kind": "mesh", "primitive": None, "size": [1, 1, 1], "color": [1, 1, 1, 1], "placeholder": True}
    elif t in ("CollisionShape2D", "CollisionShape3D"):
        shape = _resolve_sub(n, raw.get("shape"))
        if shape and shape.get("type"):
            colliders.append({"id": n["path"], "kind": shape["type"], "node": n["path"],
                              "shape": {k: (_vec(v, 2) or _vec(v, 3) or v) for k, v in shape["props"].items() if isinstance(v, (int, float, dict))}})
    elif t == "Sprite2D":
        vis = {"kind": "sprite", "placeholder": True}
    if vis is not None and basis: vis["basis"] = basis
    return props, vis


def adapt(project_dir: Path, scene: str | None = None, actions: list | None = None) -> dict:
    """Godot project -> {"uir", "luau" (game module or None), "scripts" {res: luau}, "scene" (runtime data),
    "dimensionality", "diagnostics"}. Errors are diagnostics; "luau" is None when any error was found."""
    project_dir = Path(project_dir)
    proj = load_project(project_dir)
    diags = []
    main = scene or proj["main_scene"]
    if not main or not str(main).startswith("res://"):
        raise ResourceError("project has no res:// main scene (run/main_scene); pass the scene explicitly")
    sc = load_scene(project_dir, main, diags)
    nodes = sc["nodes"]
    dim, notes = dimensionality(nodes)
    for msg in notes: diags.append({"level": "info", "line": 0, "file": main, "msg": msg})
    index = {n["path"]: i for i, n in enumerate(nodes)}
    assets, colliders, data_nodes = [], [], []
    for n in nodes:
        if n["type"] not in PORTED:
            diags.append({"level": "warning", "line": n["line"], "file": n["file"],
                          "msg": f"node {n['path']} ({n['type']}): engine behaviour (physics/animation/audio/timers/tiles/UI layout) is not ported; kept as a plain node with its transform"})
        props, vis = _visual_and_props(n, dim, diags, assets, colliders)
        data_nodes.append({"name": n["name"], "type": n["type"], "parent": (index[n["parent"] if n["parent"] != "." else "."] + 1) if n["parent"] is not None else None,
                           "script": n["script"], "props": props, **({"visual": vis} if vis else {})})
    for e in {json.dumps(v, sort_keys=True): v for n in nodes for v in n["ext"].values()}.values():
        kind = ASSET_KIND_BY_TYPE.get(e.get("type"))
        path = e.get("path", "")
        if e.get("type") == "PackedScene" and path.lower().endswith((".glb", ".gltf", ".fbx", ".obj", ".blend")): kind = "model"
        if kind is None: continue
        fp = res_to_path(project_dir, path) if path.startswith("res://") else None
        item = {"id": path, "kind": kind, "file": path, "source": {"type": e.get("type"), "uid": e.get("uid")}, "status": "not-converted"}
        if fp and fp.is_file(): item["sha256"] = core.sha256_file(fp)
        assets.append(item)
    # scripts
    scripts, modules, actions_used, signals = {}, [], [], []
    for res in sorted({n["script"] for n in nodes if n["script"]}):
        fp = res_to_path(project_dir, res)
        if not fp.is_file():
            diags.append({"level": "error", "line": 0, "file": res, "msg": "script file not found"}); continue
        front, body = gdfront.lower(fp.read_text(encoding="utf-8"), fp.stem)
        for d in front.diags: diags.append({**d, "file": res})
        if body is None: continue
        modules.append({"name": res, "dialect": "dyn-1", "lang": "GDScript", "body": body, "exports": gdfront.public_methods(front),
                        "base": front.base, "signals": list(front.signals)})
        scripts[res] = front
        actions_used += [a for a in front.actions if a not in actions_used]
        signals += [{"id": f"{res}:{s}", "args": p} for s, p in front.signals.items()]
    for c in sc["conns"]:
        if c["from"] not in index or c["to"] not in index:
            diags.append({"level": "error", "line": c["line"], "file": main, "msg": f"connection {c['signal']}: node not found"}); continue
        tgt = nodes[index[c["to"]]]
        front = scripts.get(tgt["script"])
        if tgt["script"] is None or (front is not None and c["method"] not in front.funcs):
            diags.append({"level": "error", "line": c["line"], "file": main, "msg": f"connection {c['signal']}: {c['to']} has no method {c['method']}"})
    conns = [{"from": index[c["from"]] + 1, "to": index[c["to"]] + 1, "signal": c["signal"], "method": gdfront.mangle(c["method"])}
             for c in sc["conns"] if c["from"] in index and c["to"] in index]
    data = {"project": proj["name"], "scene": main, "dimensionality": dim, "fps": FPS, "nodes": data_nodes, "connections": conns}
    acts = list(actions) if actions is not None else actions_used
    # UIR document
    doc = uir.new({"lang": "GDScript", "engine": "Godot", "project": proj["name"], "scene": main})
    doc["code"]["modules"] = modules
    root_id = nodes[0]["name"]
    pid = lambda p: root_id if p == "." else f"{root_id}/{p}"
    asset_ids = {a["id"] for a in assets}
    for n, dn in zip(nodes, data_nodes):
        rec = {"id": pid(n["path"]), "kind": n["type"], "props": {"script": n["script"], **dn["props"], **({"visual": dn["visual"]} if "visual" in dn else {})}}
        if n["parent"] is not None: rec["parent"] = pid(n["parent"])
        tr = {k: dn["props"][k] for k in ("position", "rotation", "scale") if k in dn["props"]}
        if tr: rec["transform"] = tr
        mine = [a for a in asset_ids if a.endswith(":" + n["path"]) and "/material" not in a]
        if mine: rec["asset"] = mine[0]
        doc["scene"]["nodes"].append(rec)
        if n["type"] in ("Camera2D", "Camera3D"):
            doc["scene"]["cameras"].append({"id": pid(n["path"]), "kind": n["type"], "props": dn.get("visual", {})})
        if n["type"] in ("DirectionalLight3D", "OmniLight3D", "SpotLight3D"):
            doc["scene"]["lights"].append({"id": pid(n["path"]), "kind": n["type"], "props": {}})
    for c in colliders: c["id"] = pid(c["id"]); c["node"] = pid(c["node"])
    doc["scene"]["colliders"] = colliders
    doc["scene"]["scenes"].append({"id": main, "dimensionality": dim, "root": root_id})
    doc["assets"]["items"] = assets
    doc["gameplay"]["events"] = signals
    doc["gameplay"]["controls"] = [{"id": a, "action": a, "bindings": proj["actions"].get(a, [])} for a in acts]
    doc["behavior"]["simulation"] = {"fps": FPS, "deterministic": True,
                                     "number_model": "GDScript float = double; Vector2/3 components float32 (rounded per op); ints exact below 2^53"}
    doc["diagnostics"] = diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("adapter produced invalid UIR: " + "; ".join(errs[:5]))
    luau = None
    per_script = {}
    if not any(d["level"] == "error" for d in diags):
        from . import luau_dyn
        N = gdfront.N
        body = [N("local", names=["__scripts"], values=[N("table", fields=[])])]
        for m in modules:
            body.append(N("block", body=m["body"] + [N("assign", targets=[N("index", obj=N("var", name="__scripts"), idx=N("str", v=m["name"]))],
                                                         values=[N("var", name="__script")])]))
        body.append(N("return", values=[N("call", fn=N("var", name="R.gd_game"), helper="gd_game",
                                          args=[gdfront.data_to_dyn(data), N("var", name="__scripts"), gdfront.data_to_dyn(acts), N("num", v=FPS)])]))
        game = {"name": proj["name"], "dialect": "dyn-1", "lang": "GDScript (Godot project)", "body": body, "exports": []}
        check = uir.new(); check["code"]["modules"].append(game)
        errs = uir.validate(check)
        if errs: raise AssertionError("adapter produced invalid game module: " + "; ".join(errs[:5]))
        luau = luau_dyn.emit_module(game, None)
        for res in scripts:
            code, _, _ = gdfront.compile_gd(res_to_path(project_dir, res).read_text(encoding="utf-8"), Path(res).stem)
            per_script[res] = code
    return {"uir": doc, "luau": luau, "scripts": per_script, "scene": data, "dimensionality": dim,
            "actions": acts, "diagnostics": diags}


def transform_project(input_dir: Path, out_dir: Path, cfg: dict | None = None) -> dict:
    """Pipeline entry (`report transform` for a folder holding project.godot). Writes into out_dir:
    <entry stem>.luau (the game module: Game.step/Game.<root accessor>, used by `report test` and the place),
    godot/<script>.luau (each script standalone, for review) and godot.uir.json. Refuses a report.game.json 'kind'
    that differs from the scene's dimensionality (2D is never built as 3D)."""
    cfg = cfg or {}
    input_dir, out_dir = Path(input_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace = cfg.get("trace") or {}
    acts = cfg.get("actions") or trace.get("actions")
    if cfg.get("actions") and trace.get("actions") and cfg["actions"] != trace["actions"]:
        raise ResourceError("report.game.json 'actions' and trace.actions differ")
    res = adapt(input_dir, scene=cfg.get("scene") or trace.get("scene"), actions=acts)
    (out_dir / "godot.uir.json").write_text(uir.dumps(res["uir"]), encoding="utf-8")
    kind = cfg.get("kind")
    if kind and kind != res["dimensionality"]:
        raise ResourceError(f"report.game.json kind {kind!r} but the Godot scene is {res['dimensionality']}: "
                            "RePort never converts a 2D game into 3D (or 3D into 2D)")
    status = "unsupported" if res["luau"] is None else "transformed"
    if res["luau"] is not None:
        stem = Path(cfg.get("entry", "project.godot")).stem
        (out_dir / f"{stem}.luau").write_text(res["luau"], encoding="utf-8")
        sd = out_dir / "godot"; sd.mkdir(exist_ok=True)
        for r, code in res["scripts"].items():
            if code: (sd / (Path(r).stem + ".luau")).write_text(code, encoding="utf-8")
    return {"status": status, "frontend": "godot adapter (gdfront own parser -> UIR dyn-1)", "dimensionality": res["dimensionality"],
            "scripts": sorted(res["scripts"]), "nodes": len(res["scene"]["nodes"]), "actions": res["actions"],
            "assets": {s: sum(a["status"] == s for a in res["uir"]["assets"]["items"]) for s in uir.ASSET_STATUS},
            "diagnostics": res["diagnostics"]}


# ---------------------------------------------------------------- reference side: real Godot, headless ------------
HARNESS = r"""extends SceneTree
# RePort reference harness: runs the ORIGINAL GDScript inside this Godot build (comparison only; not part of the port).
var spec: Dictionary
var target: Node
var k := 0
var started := false
var frames: Array = []
var out_path := ""

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	spec = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	out_path = args[1]
	if spec.mode == "scene":
		target = load(spec.scene).instantiate()
	else:
		target = load(spec.script).new()
	root.add_child(target)

func ints(a: Array) -> Array:
	var o := []
	for x in a:
		o.append(int(x))
	return o

func row() -> Dictionary:
	var r := {}
	for name in spec.fields:
		r[name] = target.call(spec.fields[name])
	return r

func finish() -> void:
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify({"frames": frames}, "", false, true))
	f.close()
	quit()

# MainLoop callback: runs before the nodes' _physics_process of the same iteration (and after _ready of the scene)
func _physics_process(_delta: float) -> bool:
	if started and spec.mode != "scene":
		return false
	started = true
	if spec.mode != "scene":
		if spec.mode == "script":
			for inp in spec.inputs:
				target.callv(spec.step, ints(inp))
				frames.append(row())
		finish()
		return false
	if k > spec.inputs.size():
		return false
	if k > 0:
		frames.append(row())
	if k == spec.inputs.size():
		k += 1
		finish()
		return false
	var inp: Array = spec.inputs[k]
	for i in spec.actions.size():
		if int(inp[i]) != 0:
			Input.action_press(spec.actions[i])
		else:
			Input.action_release(spec.actions[i])
	k += 1
	return false
"""


def run_headless(project_dir: Path | None, spec: dict, extra_files: dict | None = None, timeout=900) -> dict:
    """Copies the project to a scratch folder (Godot writes .godot/ caches there, never into the source tree), runs
    HARNESS headless with a fixed 60 fps main loop and returns {"frames": [...], "stdout": str}. Godot's user data
    goes to output/godot-home (APPDATA/HOME redirected), so nothing is written to the user profile. Script errors in
    the reference (Godot keeps running after them) are raised."""
    exe = godot_exe()
    if not exe: raise RuntimeError("Godot not installed (tools/godot)")
    home = ROOT / "output" / "godot-home"; home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, APPDATA=str(home), LOCALAPPDATA=str(home), HOME=str(home), XDG_DATA_HOME=str(home),
               XDG_CONFIG_HOME=str(home), XDG_CACHE_HOME=str(home))
    with tempfile.TemporaryDirectory(prefix="report-gd-", ignore_cleanup_errors=True) as t:
        work = Path(t) / "project"
        if project_dir: shutil.copytree(project_dir, work, ignore=shutil.ignore_patterns(".godot", "evidence", "*.luau"))
        else:
            work.mkdir(); (work / "project.godot").write_text('config_version=5\n\n[application]\nconfig/name="report-script"\n', encoding="utf-8")
        for name, text in (extra_files or {}).items(): (work / name).write_text(text, encoding="utf-8")
        (work / "__report_harness.gd").write_text(HARNESS, encoding="utf-8")
        sp, out = Path(t) / "spec.json", Path(t) / "out.json"
        sp.write_text(json.dumps(spec), encoding="utf-8")
        r = subprocess.run([exe, "--headless", "--fixed-fps", str(FPS), "--path", str(work), "--script", "res://__report_harness.gd",
                            "--", sp.as_posix(), out.as_posix()], capture_output=True, text=True, timeout=timeout, env=env)
        err = r.stderr + ""
        if "SCRIPT ERROR" in err or "Parse Error" in err or r.returncode != 0 or not out.exists():
            raise RuntimeError(f"godot reference failed (exit {r.returncode}): {(err or r.stdout)[-1500:]}")
        frames = json.loads(out.read_text(encoding="utf-8"))["frames"]
    stdout = "\n".join(l for l in r.stdout.splitlines() if not l.startswith("Godot Engine v"))
    return {"frames": frames, "stdout": stdout.strip("\n")}


def find_project(path: Path) -> Path | None:
    p = Path(path).resolve()
    for d in [p] + list(p.parents):
        if (d / "project.godot").is_file(): return d
    return None


def run_script_print(gd_file: Path) -> str:
    """stdout of a .gd script (extends Node) instanced and added to the tree in Godot: whatever its _ready prints."""
    gd_file = Path(gd_file)
    proj = find_project(gd_file.parent)
    if proj:
        res = "res://" + gd_file.resolve().relative_to(proj).as_posix()
        return run_headless(proj, {"mode": "print", "script": res})["stdout"]
    return run_headless(None, {"mode": "print", "script": "res://" + gd_file.name}, {gd_file.name: gd_file.read_text(encoding="utf-8")})["stdout"]


# ---------------------------------------------------------------- engine contract (cli.py ENGINES) -----------------
def build(project: Path, cfg: dict) -> dict:
    """Pipeline contract: {"code": Game module | None, "doc": UIR v3, "diagnostics"}. Refuses a cfg 'kind' that differs
    from the scene's dimensionality (error diagnostic, no code): 2D is never built as 3D."""
    trace = cfg.get("trace") or {}
    res = adapt(project, scene=cfg.get("scene") or trace.get("scene"), actions=cfg.get("actions") or trace.get("actions"))
    diags, code = list(res["diagnostics"]), res["luau"]
    if cfg.get("kind") and cfg["kind"] != res["dimensionality"]:
        diags.append({"level": "error", "line": 0, "msg": f"report.game.json kind {cfg['kind']!r} but the Godot scene is "
                      f"{res['dimensionality']}: RePort never converts a 2D game into 3D (or 3D into 2D)"})
        code = None
    return {"code": code, "doc": res["uir"], "diagnostics": diags}


def trace_spec(cfg, inputs=None):
    t = cfg["trace"]
    return {"inputs": inputs if inputs is not None else t["inputs"], "fields": t["fields"], "step": t.get("step", "step")}


def reference_trace(project: Path, cfg: dict, inputs=None):
    """The ORIGINAL project in real Godot headless (scene mode). Executes user code: input/ needs reference-build."""
    from . import equivalence
    t = cfg.get("trace") or {}
    spec = {**trace_spec(cfg, inputs), "actions": cfg.get("actions") or t["actions"]}
    if cfg.get("scene") or t.get("scene"): spec["scene"] = cfg.get("scene") or t.get("scene")
    return equivalence.run_gd_trace(Path(project) / "project.godot", spec)

REFERENCE_LABEL = "reference = the original project run in Godot 4.8-stable headless (tools/godot), fixed 60 fps"
