"""Unity project adapter (V5 §16): Unity text-serialized scenes/prefabs + C# MonoBehaviours -> UIR v3 + Luau.

Reads (never executes) a Unity project folder:
  ProjectSettings/ProjectVersion.txt     editor version (metadata only)
  Assets/**/*.meta                        GUID -> asset path
  Assets/**/*.unity, *.prefab, *.mat      Unity's YAML (`--- !u!<classID> &<fileID>` documents; own tolerant parser,
                                          Unity YAML is not plain YAML: tags, stripped documents, fileID references)
Scene objects -> UIR scene layer (GameObjects, Transform/RectTransform hierarchy, cameras, lights, colliders),
gameplay layer (entities/components, MonoBehaviour serialized fields), assets layer (sprites/textures/meshes/materials
referenced; status `not-converted` unless something actually converted them). 2D vs 3D comes from component evidence
and is never upgraded.

Scripts: the user's C# is NOT changed for the reference. The adapter adds a C# shim of the UnityEngine subset it
supports (SHIM_CS: MonoBehaviour/Transform/GameObject, Vector2/Vector3, Mathf, Time, Input fed by an injected
3-int input) and a generated scene driver (`UnityScene.Step`, `UnityScene.Probe_*`) that builds the scene objects,
assigns their serialized fields and calls Awake/OnEnable/Start/FixedUpdate/Update/LateUpdate in a fixed order.
  reference = original scripts + shim + reflection driver, compiled by csc and run on .NET (Unity calls private
              lifecycle methods by name; reflection does the same)
  port      = scripts after a line-preserving pre-pass (lifecycle methods and serialized/probed fields made public so
              a direct-call driver binds) + the same shim + direct driver -> report/csfront.py -> Luau
The shim's semantics are RePort's, not Unity's: equivalence verifies the transformation, not Unity engine behaviour.
See docs/adapters/unity.md."""
import hashlib, json, re
from pathlib import Path
from . import uir

LIFECYCLE = ("Awake", "OnEnable", "Start", "FixedUpdate", "Update", "LateUpdate")
UNSUPPORTED_CALLBACKS = {  # declared in a MonoBehaviour but never called by the driver -> error, not silent divergence
    "OnDisable", "OnDestroy", "OnApplicationQuit", "OnGUI", "OnBecameVisible", "OnBecameInvisible", "Reset", "OnValidate",
    "OnTriggerEnter", "OnTriggerStay", "OnTriggerExit", "OnTriggerEnter2D", "OnTriggerStay2D", "OnTriggerExit2D",
    "OnCollisionEnter", "OnCollisionStay", "OnCollisionExit", "OnCollisionEnter2D", "OnCollisionStay2D", "OnCollisionExit2D",
    "OnMouseDown", "OnMouseUp", "OnMouseEnter", "OnMouseExit", "OnAnimatorMove"}
# UnityEngine names outside the shim: added to the C# compiler error of the line that uses them
UNSUPPORTED_API = {
    "GetComponent": "GetComponent<T>() (generic lookup is erased by the C# frontend); use a serialized reference field",
    "GetComponentInChildren": "component queries; use a serialized reference field",
    "FindObjectOfType": "scene queries; use a serialized reference field", "FindObjectsOfType": "scene queries",
    "Find": "GameObject.Find/Transform.Find scene queries", "Instantiate": "runtime instantiation",
    "Destroy": "runtime destruction (use SetActive(false))", "StartCoroutine": "coroutines (no coroutine lowering yet)",
    "Invoke": "MonoBehaviour.Invoke by name", "SendMessage": "SendMessage by name",
    "Quaternion": "rotations (the shim's Transform has no rotation)", "rotation": "rotations", "eulerAngles": "rotations",
    "Rotate": "rotations", "LookAt": "rotations", "Rigidbody": "physics bodies", "Rigidbody2D": "physics bodies",
    "AddForce": "physics", "Physics": "physics queries", "Physics2D": "physics queries", "Raycast": "physics queries",
    "Random": "UnityEngine.Random (write an own deterministic PRNG)", "SceneManager": "scene loading",
    "PlayerPrefs": "persistence", "Resources": "runtime asset loading", "AudioSource": "audio", "Animator": "animation",
    "Camera": "camera access", "mousePosition": "mouse input", "GetMouseButton": "mouse input", "GetMouseButtonDown": "mouse input",
    "touches": "touch input", "GetAxis": None, "ScriptableObject": "ScriptableObject assets", "Coroutine": "coroutines",
    "WaitForSeconds": "coroutines", "lossyScale": "scale hierarchy", "TransformDirection": "rotations",
}
UNSUPPORTED_API = {k: v for k, v in UNSUPPORTED_API.items() if v}

D2 = {"SpriteRenderer", "Rigidbody2D", "BoxCollider2D", "CircleCollider2D", "PolygonCollider2D", "CapsuleCollider2D",
      "EdgeCollider2D", "CompositeCollider2D", "TilemapRenderer", "Tilemap", "SpriteShapeRenderer"}
D3 = {"MeshRenderer", "MeshFilter", "SkinnedMeshRenderer", "Rigidbody", "BoxCollider", "SphereCollider", "CapsuleCollider",
      "MeshCollider", "CharacterController", "Terrain", "TerrainCollider"}
COLLIDERS = {"BoxCollider2D", "CircleCollider2D", "PolygonCollider2D", "CapsuleCollider2D", "EdgeCollider2D", "BoxCollider",
             "SphereCollider", "CapsuleCollider", "MeshCollider", "CharacterController", "TerrainCollider"}
ROBLOX_MAP = {  # Unity concept -> Roblox counterpart used by the runtimes (docs/adapters/unity.md has the full table)
    "GameObject": "Instance (Folder/Model, or Part when it renders)", "Transform": "CFrame/Position",
    "RectTransform": "GuiObject Position/Size", "SpriteRenderer": "runtime/2d Renderer2D sprite",
    "MeshFilter": "Part/MeshPart geometry", "MeshRenderer": "Part/MeshPart Color/Material", "Camera": "Workspace.CurrentCamera",
    "Light": "PointLight/SpotLight or Lighting (directional)", "Rigidbody": "unanchored Part (Roblox physics)",
    "Rigidbody2D": "no Roblox 2D physics: runtime/2d Collision2D only", "BoxCollider": "Part CanCollide",
    "BoxCollider2D": "runtime/2d Collision2D box", "CircleCollider2D": "runtime/2d Collision2D circle",
    "MonoBehaviour": "generated Luau module (csfront) driven by the lifecycle step", "AudioSource": "Sound",
    "Animator": "AnimationController/Animator", "Canvas": "ScreenGui", "AudioListener": "(implicit in Roblox)"}
MB_KEYS = {"m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance", "m_PrefabAsset", "m_GameObject", "m_Enabled",
           "m_EditorHideFlags", "m_Script", "m_Name", "m_EditorClassIdentifier", "m_PrefabParentObject", "m_PrefabInternal"}
BUILTIN_GUIDS = {"0000000000000000e000000000000000", "0000000000000000f000000000000000"}
BUILTIN_MESH = {10202: "Cube", 10206: "Cylinder", 10207: "Sphere", 10208: "Capsule", 10209: "Plane", 10210: "Quad"}
FPS, FIXED_HZ = 60, 50  # deterministic step: 60 frames/s; FixedUpdate on a 50 Hz accumulator (Unity's default 0.02 s)


# ---------------------------------------------------------------- Unity YAML
def _scalar(s: str):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        return s[1:-1].replace("''", "'") if s[0] == "'" else json.loads(s) if "\\" in s else s[1:-1]
    if re.fullmatch(r"[0-9a-fA-F]{32}", s): return s.lower()  # GUIDs ("0000000000000000e000000000000000" is not a float)
    if re.fullmatch(r"-?\d+", s): return int(s)
    if re.fullmatch(r"-?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", s): return float(s)
    return s


def _flow(s: str, i: int = 0):
    """Flow mapping/sequence/scalar starting at s[i]; returns (value, next index)."""
    while i < len(s) and s[i] == " ": i += 1
    if i < len(s) and s[i] in "{[":
        close = "}" if s[i] == "{" else "]"; out = {} if close == "}" else []; i += 1
        while True:
            while i < len(s) and s[i] in " ,": i += 1
            if i >= len(s): raise ValueError(f"unterminated flow collection: {s[:80]}")
            if s[i] == close: return out, i + 1
            if close == "}":
                j = s.index(":", i); key = s[i:j].strip(); v, i = _flow(s, j + 1); out[key] = v
            else:
                v, i = _flow(s, i); out.append(v)
    if i < len(s) and s[i] in "'\"":
        q = s[i]; j = i + 1
        while j < len(s) and not (s[j] == q and (q == "'" and s[j + 1:j + 2] != "'" or q == '"' and s[j - 1] != "\\")):
            j += 2 if q == "'" and s[j] == "'" else 1
        return _scalar(s[i:j + 1]), j + 1
    j = i
    while j < len(s) and s[j] not in ",}]": j += 1
    return _scalar(s[i:j]), j


def _indent(l): return len(l) - len(l.lstrip(" "))


def _block(lines, i, ind):
    """Block node at indentation `ind` starting at lines[i] (a mapping or a `- ` sequence). Returns (value, next i)."""
    while i < len(lines) and not lines[i].strip(): i += 1
    if i >= len(lines): return None, i
    if lines[i].lstrip(" ").startswith("-") and lines[i].strip() in ("-",) or lines[i].lstrip(" ").startswith("- "):
        out = []
        while i < len(lines) and _indent(lines[i]) == ind and (lines[i].strip() == "-" or lines[i].lstrip(" ").startswith("- ")):
            rest = lines[i].strip()[1:].strip()
            if not rest:
                v, i = _block(lines, i + 1, _indent(lines[i + 1]) if i + 1 < len(lines) else ind + 2); out.append(v); continue
            if re.match(r"^[^{\['\"][^:]*:(\s|$)", rest):  # "- key: value" opens a mapping at ind + 2
                lines[i] = " " * (ind + 2) + rest
                v, i = _block(lines, i, ind + 2); out.append(v)
            else:
                v, i = _value(lines, i, rest, ind); out.append(v)
            while i < len(lines) and not lines[i].strip(): i += 1
        return out, i
    out = {}
    while i < len(lines):
        l = lines[i]
        if not l.strip(): i += 1; continue
        if _indent(l) != ind or l.lstrip(" ").startswith("- "): break
        m = re.match(r"^\s*([^:]+?):(?:\s+(.*))?$", l) or re.match(r"^\s*([^:]+?):$", l)
        if not m: raise ValueError(f"line {i + 1}: cannot parse {l.strip()[:60]!r}")
        key, rest = m[1].strip(), (m[2] if m.lastindex and m.lastindex >= 2 else None)
        if rest is None or not rest.strip():
            j = i + 1
            while j < len(lines) and not lines[j].strip(): j += 1
            if j < len(lines) and (_indent(lines[j]) > ind or (_indent(lines[j]) == ind and lines[j].lstrip(" ").startswith("- "))):
                out[key], i = _block(lines, j, _indent(lines[j]))
            else:
                out[key], i = "", j  # Unity writes `m_Name: ` (trailing space, often stripped) for empty strings
        else:
            out[key], i = _value(lines, i, rest, ind)
    return out, i


def _value(lines, i, rest, ind):
    """Scalar or flow value starting on line i; joins continuation lines (wrapped plain scalars, multi-line flow)."""
    i += 1
    if rest.lstrip()[:1] in "{[":
        while rest.count("{") + rest.count("[") > rest.count("}") + rest.count("]") and i < len(lines):
            rest += " " + lines[i].strip(); i += 1
        return _flow(rest)[0], i
    while i < len(lines) and lines[i].strip() and _indent(lines[i]) > ind and not lines[i].lstrip(" ").startswith("- "):
        rest += " " + lines[i].strip(); i += 1
    return _scalar(rest), i


def parse_unity_yaml(text: str) -> list[dict]:
    """Unity text serialization -> [{"cls": classID, "fid": fileID (str), "stripped": bool, "type": "GameObject",
    "data": {...}, "line": 1-based line of the document header}]."""
    docs, cur, lines = [], None, text.replace("\r\n", "\n").split("\n")
    for n, l in enumerate(lines):
        m = re.match(r"^--- !u!(\d+) &(-?\d+)( stripped)?", l)
        if m:
            cur = {"cls": int(m[1]), "fid": m[2], "stripped": bool(m[3]), "line": n + 1, "body": []}; docs.append(cur)
        elif l.startswith("%") or l.startswith("---"):
            cur = None
        elif cur is not None:
            cur["body"].append(l)
    out = []
    for d in docs:
        body = d.pop("body")
        while body and not body[0].strip(): body.pop(0)
        if not body: continue
        try:
            v, _ = _block(body, 0, 0)
        except (ValueError, IndexError) as e:
            raise ValueError(f"document &{d['fid']} (line {d['line']}): {e}") from None
        (d["type"], d["data"]), = v.items() if isinstance(v, dict) and len(v) == 1 else [("?", v)]
        out.append(d)
    return out


def read_guids(project: Path) -> dict:
    """GUID (from each *.meta) -> asset path relative to the project."""
    out = {}
    for meta in sorted((project / "Assets").rglob("*.meta")):
        m = re.search(r"^guid:\s*([0-9a-fA-F]{32})", meta.read_text(encoding="utf-8", errors="replace"), re.M)
        if m: out[m[1].lower()] = meta.with_suffix("").relative_to(project).as_posix()
    return out


def project_version(project: Path):
    p = project / "ProjectSettings" / "ProjectVersion.txt"
    if not p.is_file(): return None
    m = re.search(r"m_EditorVersion:\s*(\S+)", p.read_text(encoding="utf-8", errors="replace"))
    return m[1] if m else None


# ---------------------------------------------------------------- scene loading (prefab instances expanded)
def _ref(v):
    return str(v["fileID"]) if isinstance(v, dict) and "fileID" in v and str(v["fileID"]) != "0" else None


def _remap(v, fn):
    if isinstance(v, dict):
        if "fileID" in v and not v.get("guid"): return {**v, "fileID": fn(str(v["fileID"]))}
        return {k: _remap(x, fn) for k, x in v.items()}
    if isinstance(v, list): return [_remap(x, fn) for x in v]
    return v


def _set_path(data, path, value):
    parts = path.split(".")
    for p in parts[:-1]:
        if not isinstance(data.get(p), dict): data[p] = {}
        data = data[p]
    data[parts[-1]] = value


def load_objects(project: Path, rel: str, guids: dict, diags: list, depth=0) -> tuple[list, dict]:
    """Documents of a scene/prefab with PrefabInstances expanded in place. Returns (objects in file order, aliases
    stripped-fileID -> instantiated fileID). Instantiated objects get the id "<instanceFid>:<prefabFid>"."""
    if depth > 8: raise ValueError(f"{rel}: prefab nesting deeper than 8")
    docs = parse_unity_yaml((project / rel).read_text(encoding="utf-8", errors="replace"))
    objs, aliases = [], {}
    for d in docs:
        d["file"] = rel
        if d["stripped"]:
            src, inst = _ref(d["data"].get("m_CorrespondingSourceObject") or d["data"].get("m_PrefabParentObject")), \
                _ref(d["data"].get("m_PrefabInstance") or d["data"].get("m_PrefabInternal"))
            if src and inst: aliases[d["fid"]] = f"{inst}:{src}"
            continue
        if d["type"] != "PrefabInstance":
            objs.append(d); continue
        mod = d["data"].get("m_Modification") or {}
        src = d["data"].get("m_SourcePrefab") or {}
        prel = guids.get(str(src.get("guid", "")).lower())
        if not prel:
            diags.append({"level": "warning", "file": rel, "line": d["line"], "msg": f"prefab instance &{d['fid']}: source prefab guid {src.get('guid')} not found in Assets/*.meta"})
            continue
        pobjs, paliases = load_objects(project, prel, guids, diags, depth + 1)
        ids = {o["fid"] for o in pobjs}
        new = lambda x: f"{d['fid']}:{paliases.get(x, x)}" if paliases.get(x, x) in ids else x
        clones = {}
        for o in pobjs:
            c = {**o, "fid": f"{d['fid']}:{o['fid']}", "data": _remap(o["data"], new), "instance_of": prel, "instance_line": d["line"],
                 "file": rel}
            clones[o["fid"]] = c
        for m in mod.get("m_Modifications") or []:
            t = _ref(m.get("target")); path = m.get("propertyPath", "")
            if t not in clones:
                diags.append({"level": "warning", "file": rel, "line": d["line"], "msg": f"prefab modification {path}: target {t} not in {prel}"}); continue
            if "Array." in path:
                diags.append({"level": "warning", "file": rel, "line": d["line"], "msg": f"prefab modification {path}: array overrides are not applied"}); continue
            val = m.get("objectReference") if _ref(m.get("objectReference")) else _scalar(str(m.get("value", "")))
            _set_path(clones[t]["data"], path, val)
        if mod.get("m_RemovedComponents"):
            diags.append({"level": "warning", "file": rel, "line": d["line"], "msg": "prefab instance removes components: not applied"})
        parent = _ref(mod.get("m_TransformParent"))
        for c in clones.values():
            if c["type"] in ("Transform", "RectTransform") and not _ref(c["data"].get("m_Father")):
                c["data"]["m_Father"] = {"fileID": parent or 0}
        objs += clones.values()
        aliases.update({k: f"{d['fid']}:{v}" for k, v in paliases.items()})
    return objs, aliases


class Scene:
    """GameObjects of one scene file, resolved: name, active, transform, parent, components."""

    def __init__(self, project: Path, rel: str, guids: dict | None = None):
        self.project, self.rel = Path(project), rel
        self.guids = guids if guids is not None else read_guids(self.project)
        self.diags = []
        objs, self.aliases = load_objects(self.project, rel, self.guids, self.diags)
        self.by_id = {o["fid"]: o for o in objs}
        self.gos = []
        for o in objs:
            if o["type"] != "GameObject": continue
            comps = [self.obj(_ref(c.get("component") if isinstance(c, dict) and "component" in c else c))
                     for c in o["data"].get("m_Component") or []]
            # prefab instances may add components declared in the scene (their m_GameObject points at the GO)
            comps = [c for c in comps if c] + [c for c in objs if c["type"] not in ("GameObject",) and c not in comps
                                               and self.resolve(_ref(c["data"].get("m_GameObject") if isinstance(c["data"], dict) else None)) == o["fid"]]
            tr = next((c for c in comps if c["type"] in ("Transform", "RectTransform")), None)
            self.gos.append({"fid": o["fid"], "name": str(o["data"].get("m_Name", "")), "active": o["data"].get("m_IsActive", 1) == 1,
                             "components": comps, "transform": tr, "line": o.get("instance_line", o["line"]), "file": o["file"],
                             "tag": o["data"].get("m_TagString", "Untagged")})
        tr_owner = {g["transform"]["fid"]: g for g in self.gos if g["transform"]}
        for g in self.gos:
            f = self.resolve(_ref(g["transform"]["data"].get("m_Father"))) if g["transform"] else None
            g["parent"] = tr_owner[f]["fid"] if f in tr_owner else None
        self.go_by_id = {g["fid"]: g for g in self.gos}

    def resolve(self, fid):
        return self.aliases.get(fid, fid) if fid else None

    def obj(self, fid):
        return self.by_id.get(self.resolve(fid))

    def owner(self, fid):
        """GameObject that owns object `fid` (the GO itself, or a component's m_GameObject)."""
        o = self.obj(fid)
        if not o: return None
        if o["type"] == "GameObject": return self.go_by_id.get(o["fid"])
        return self.go_by_id.get(self.resolve(_ref(o["data"].get("m_GameObject"))))

    def script_of(self, comp):
        g = str((comp["data"].get("m_Script") or {}).get("guid", "")).lower()
        path = self.guids.get(g)
        return (path, Path(path).stem) if path and path.endswith(".cs") else (None, None)

    def dimensionality(self, project_default=None):
        """('2d'|'3d', evidence). Evidence-based; mixed evidence never upgrades a 2D scene to 3D."""
        c2 = sum(1 for g in self.gos for c in g["components"] if c["type"] in D2)
        c3 = sum(1 for g in self.gos for c in g["components"] if c["type"] in D3)
        cams = [c["data"].get("orthographic", 0) for g in self.gos for c in g["components"] if c["type"] == "Camera"]
        ev = {"2d_components": c2, "3d_components": c3, "orthographic_cameras": sum(1 for x in cams if x == 1),
              "perspective_cameras": sum(1 for x in cams if x != 1)}
        if c2 and not c3: return "2d", ev
        if c3 and not c2: return "3d", ev
        if c2 and c3:
            ev["note"] = "mixed 2D/3D components: 3d only if 3D components dominate and no orthographic camera"
            return ("3d" if c3 > c2 and not ev["orthographic_cameras"] else "2d"), ev
        if cams: return ("2d" if ev["orthographic_cameras"] else "3d"), ev
        ev["note"] = f"no renderer/physics/camera evidence; project default behaviour mode = {project_default or 'unknown'}"
        return ("3d" if project_default == "3d" else "2d"), ev


def _vec(d, keys="xyz"):
    return [float(d.get(k, 0)) for k in keys] if isinstance(d, dict) else None


def _sha(p: Path): return hashlib.sha256(p.read_bytes()).hexdigest()


def project_default_mode(project: Path):
    p = project / "ProjectSettings" / "EditorSettings.asset"
    if not p.is_file(): return None
    m = re.search(r"m_DefaultBehaviorMode:\s*(\d)", p.read_text(encoding="utf-8", errors="replace"))
    return {"0": "3d", "1": "2d"}.get(m[1]) if m else None


def scene_uir(project: Path, rel: str, scene: Scene | None = None) -> dict:
    """UIR v3 document with the scene, gameplay and assets layers of one scene (no code; see build())."""
    project = Path(project); sc = scene or Scene(project, rel)
    dim, ev = sc.dimensionality(project_default_mode(project))
    doc = uir.new({"engine": "unity", "editor_version": project_version(project), "scene": rel, "dimensionality_evidence": ev})
    root = f"scene:{rel}"
    doc["scene"]["scenes"].append({"id": rel, "dimensionality": dim, "root": root,
                                   "coordinates": "Unity: left-handed, Y up, 1 unit = 1 m (converted by the runtime host, not here)"})
    doc["scene"]["nodes"].append({"id": root, "kind": "scene-root", "props": {"file": rel}})
    assets = {}

    def asset(ref, kind, why):
        if not isinstance(ref, dict) or str(ref.get("fileID", 0)) == "0": return None
        g = str(ref.get("guid", "")).lower()
        if g in BUILTIN_GUIDS:
            name = BUILTIN_MESH.get(int(ref["fileID"]), f"builtin-{ref['fileID']}") if kind == "model" else f"builtin-{ref['fileID']}"
            aid = f"builtin:{name}"
            assets.setdefault(aid, {"id": aid, "kind": kind, "source": {"builtin": name, "used_by": why}, "status": "not-converted",
                                    "props": {"reason": "Unity built-in resource: maps to a Roblox primitive, no file to convert"}})
            return aid
        path = sc.guids.get(g)
        aid = f"asset:{g}"
        if aid in assets: return aid
        item = {"id": aid, "kind": kind, "source": {"guid": g, "used_by": why}, "status": "not-converted",
                "props": {"reason": "referenced only; no converter ran for this asset"}}
        if path and (project / path).is_file():
            item["file"] = path; item["sha256"] = _sha(project / path)
            meta = (project / (path + ".meta")).read_text(encoding="utf-8", errors="replace")
            if kind == "sprite":
                m = re.search(r"spritePixelsToUnits:\s*([\d.]+)", meta)
                if m: item["props"]["pixels_per_unit"] = float(m[1])
                if not re.search(r"textureType:\s*8\b", meta): item["kind"] = "texture"
            if kind == "material" and path.endswith(".mat"):
                try:
                    mat = parse_unity_yaml((project / path).read_text(encoding="utf-8"))[0]["data"]
                    cols = {}
                    for c in (mat.get("m_SavedProperties") or {}).get("m_Colors") or []:
                        cols.update({k: _vec(v, "rgba") for k, v in c.items()} if isinstance(c, dict) else {})
                    item["props"]["colors"] = cols
                    item["props"]["shader_guid"] = (mat.get("m_Shader") or {}).get("guid")
                except (ValueError, IndexError, AttributeError):
                    doc["diagnostics"].append({"level": "warning", "line": 0, "msg": f"{path}: material not parsed"})
        else:
            item["props"]["reason"] = "asset file missing from the project"
        assets[aid] = item
        return aid

    for g in sc.gos:
        nid = f"go:{g['fid']}"
        t = g["transform"]["data"] if g["transform"] else {}
        node = {"id": nid, "kind": "gameobject", "parent": f"go:{g['parent']}" if g["parent"] else root,
                "transform": {"position": _vec(t.get("m_LocalPosition")), "rotation": _vec(t.get("m_LocalRotation"), "xyzw"),
                              "scale": _vec(t.get("m_LocalScale")), "space": "local"},
                "props": {"name": g["name"], "active": g["active"], "tag": g["tag"], "file": g["file"], "line": g["line"],
                          "components": [c["type"] for c in g["components"]],
                          "roblox": sorted({ROBLOX_MAP[c["type"]] for c in g["components"] if c["type"] in ROBLOX_MAP})}}
        comp_ids = []
        for c in g["components"]:
            cid = f"c:{c['fid']}"; d = c["data"]; kind = c["type"]; fields = {}
            if kind == "MonoBehaviour":
                path, cls = sc.script_of(c)
                kind = f"script:{cls}" if cls else "script:?"
                fields = {k: v for k, v in d.items() if k not in MB_KEYS}
                fields["__script"] = path
                if not cls: doc["diagnostics"].append({"level": "error", "file": g["file"], "line": g["line"],
                                                       "msg": f"{g['name']}: MonoBehaviour script guid not found among Assets/*.cs.meta"})
            elif kind == "SpriteRenderer":
                a = asset(d.get("m_Sprite"), "sprite", f"{g['name']}.SpriteRenderer")
                if a: node["asset"] = a
                fields = {"color": _vec(d.get("m_Color"), "rgba"), "sorting_order": d.get("m_SortingOrder", 0)}
            elif kind == "MeshFilter":
                a = asset(d.get("m_Mesh"), "model", f"{g['name']}.MeshFilter")
                if a: node["asset"] = a
            elif kind in ("MeshRenderer", "SkinnedMeshRenderer"):
                fields = {"materials": [asset(m, "material", f"{g['name']}.{kind}") for m in d.get("m_Materials") or []]}
            elif kind == "Camera":
                doc["scene"]["cameras"].append({"id": cid, "kind": "orthographic" if d.get("orthographic") == 1 else "perspective",
                                                "props": {"node": nid, "size": d.get("orthographic size"), "fov": d.get("field of view")}})
            elif kind == "Light":
                doc["scene"]["lights"].append({"id": cid, "kind": {0: "spot", 1: "directional", 2: "point", 3: "area"}.get(d.get("m_Type"), "unknown"),
                                               "props": {"node": nid, "color": _vec(d.get("m_Color"), "rgba"), "intensity": d.get("m_Intensity")}})
            elif kind in ("AudioSource",):
                asset(d.get("m_audioClip"), "audio", f"{g['name']}.AudioSource")
            elif kind == "Animator":
                asset(d.get("m_Controller"), "animation", f"{g['name']}.Animator")
            if kind in COLLIDERS:
                shape = {k: v for k, v in d.items() if k in ("m_Size", "m_Radius", "m_Offset", "m_Center", "m_Height", "m_IsTrigger")}
                doc["scene"]["colliders"].append({"id": cid, "kind": kind, "node": nid, "shape": shape})
            if kind in ("Rigidbody2D", "Rigidbody"):
                dynamic = d.get("m_BodyType", 0) == 0 if kind == "Rigidbody2D" else d.get("m_IsKinematic", 0) == 0
                fields = {"dynamic": dynamic}
                if dynamic: doc["diagnostics"].append({"level": "warning", "file": g["file"], "line": g["line"],
                                                       "msg": f"{g['name']}.{kind} is dynamic: the script shim does not simulate physics (scripts that rely on it diverge)"})
            doc["gameplay"]["components"].append({"id": cid, "kind": kind, "fields": fields})
            comp_ids.append(cid)
        if g["transform"] and any(c["type"] == "MonoBehaviour" for c in g["components"]) and any(abs(x) > 1e-9 for x in (_vec(t.get("m_LocalRotation"), "xyz") or [])):
            doc["diagnostics"].append({"level": "warning", "file": g["file"], "line": g["line"],
                                       "msg": f"{g['name']}: has scripts and a rotation; the script shim's Transform ignores rotation (recorded in the scene layer only)"})
        doc["scene"]["nodes"].append(node)
        doc["gameplay"]["entities"].append({"id": nid, "name": g["name"], "components": comp_ids})
    doc["assets"]["items"] = list(assets.values())
    doc["diagnostics"] += sc.diags
    return doc


# ---------------------------------------------------------------- C# side: shim, driver, pre-pass
SHIM_CS = r"""
namespace UnityEngine {
public struct Vector2 {
    public float x; public float y;
    public Vector2(float x, float y) { this.x = x; this.y = y; }
    public static Vector2 zero => new Vector2(0f, 0f);
    public static Vector2 one => new Vector2(1f, 1f);
    public static Vector2 up => new Vector2(0f, 1f);
    public static Vector2 down => new Vector2(0f, -1f);
    public static Vector2 left => new Vector2(-1f, 0f);
    public static Vector2 right => new Vector2(1f, 0f);
    public float sqrMagnitude => x * x + y * y;
    public float magnitude => (float)Math.Sqrt(x * x + y * y);
    public Vector2 normalized { get { float m = magnitude; return m > 1E-05f ? new Vector2(x / m, y / m) : new Vector2(0f, 0f); } }
    public static Vector2 operator +(Vector2 a, Vector2 b) => new Vector2(a.x + b.x, a.y + b.y);
    public static Vector2 operator -(Vector2 a, Vector2 b) => new Vector2(a.x - b.x, a.y - b.y);
    public static Vector2 operator -(Vector2 a) => new Vector2(-a.x, -a.y);
    public static Vector2 operator *(Vector2 a, float d) => new Vector2(a.x * d, a.y * d);
    public static Vector2 operator *(float d, Vector2 a) => new Vector2(a.x * d, a.y * d);
    public static Vector2 operator /(Vector2 a, float d) => new Vector2(a.x / d, a.y / d);
    public static float Dot(Vector2 a, Vector2 b) => a.x * b.x + a.y * b.y;
    public static float Distance(Vector2 a, Vector2 b) { float dx = a.x - b.x; float dy = a.y - b.y; return (float)Math.Sqrt(dx * dx + dy * dy); }
    public static Vector2 Lerp(Vector2 a, Vector2 b, float t) { t = Mathf.Clamp01(t); return new Vector2(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t); }
    public static Vector2 MoveTowards(Vector2 current, Vector2 target, float maxDistanceDelta) {
        float tx = target.x - current.x; float ty = target.y - current.y;
        float sq = tx * tx + ty * ty;
        if (sq == 0f || (maxDistanceDelta >= 0f && sq <= maxDistanceDelta * maxDistanceDelta)) return target;
        float dist = (float)Math.Sqrt(sq);
        return new Vector2(current.x + tx / dist * maxDistanceDelta, current.y + ty / dist * maxDistanceDelta);
    }
}
public struct Vector3 {
    public float x; public float y; public float z;
    public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
    public Vector3(float x, float y) { this.x = x; this.y = y; this.z = 0f; }
    public static Vector3 zero => new Vector3(0f, 0f, 0f);
    public static Vector3 one => new Vector3(1f, 1f, 1f);
    public static Vector3 up => new Vector3(0f, 1f, 0f);
    public static Vector3 down => new Vector3(0f, -1f, 0f);
    public static Vector3 left => new Vector3(-1f, 0f, 0f);
    public static Vector3 right => new Vector3(1f, 0f, 0f);
    public static Vector3 forward => new Vector3(0f, 0f, 1f);
    public static Vector3 back => new Vector3(0f, 0f, -1f);
    public float sqrMagnitude => x * x + y * y + z * z;
    public float magnitude => (float)Math.Sqrt(x * x + y * y + z * z);
    public Vector3 normalized { get { float m = magnitude; return m > 1E-05f ? new Vector3(x / m, y / m, z / m) : new Vector3(0f, 0f, 0f); } }
    public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
    public static Vector3 operator -(Vector3 a, Vector3 b) => new Vector3(a.x - b.x, a.y - b.y, a.z - b.z);
    public static Vector3 operator -(Vector3 a) => new Vector3(-a.x, -a.y, -a.z);
    public static Vector3 operator *(Vector3 a, float d) => new Vector3(a.x * d, a.y * d, a.z * d);
    public static Vector3 operator *(float d, Vector3 a) => new Vector3(a.x * d, a.y * d, a.z * d);
    public static Vector3 operator /(Vector3 a, float d) => new Vector3(a.x / d, a.y / d, a.z / d);
    public static float Dot(Vector3 a, Vector3 b) => a.x * b.x + a.y * b.y + a.z * b.z;
    public static Vector3 Scale(Vector3 a, Vector3 b) => new Vector3(a.x * b.x, a.y * b.y, a.z * b.z);
    public static float Distance(Vector3 a, Vector3 b) { float dx = a.x - b.x; float dy = a.y - b.y; float dz = a.z - b.z; return (float)Math.Sqrt(dx * dx + dy * dy + dz * dz); }
    public static Vector3 Lerp(Vector3 a, Vector3 b, float t) { t = Mathf.Clamp01(t); return new Vector3(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t); }
    public static Vector3 MoveTowards(Vector3 current, Vector3 target, float maxDistanceDelta) {
        float tx = target.x - current.x; float ty = target.y - current.y; float tz = target.z - current.z;
        float sq = tx * tx + ty * ty + tz * tz;
        if (sq == 0f || (maxDistanceDelta >= 0f && sq <= maxDistanceDelta * maxDistanceDelta)) return target;
        float dist = (float)Math.Sqrt(sq);
        return new Vector3(current.x + tx / dist * maxDistanceDelta, current.y + ty / dist * maxDistanceDelta, current.z + tz / dist * maxDistanceDelta);
    }
    public static Vector3 ClampMagnitude(Vector3 v, float maxLength) {
        float sq = v.sqrMagnitude;
        if (sq > maxLength * maxLength) { float m = (float)Math.Sqrt(sq); return new Vector3(v.x / m * maxLength, v.y / m * maxLength, v.z / m * maxLength); }
        return v;
    }
}
public static class Mathf {
    public const float PI = 3.14159274f;
    public const float Infinity = float.PositiveInfinity;
    public const float Epsilon = 1.401298E-45f;
    internal static float Sin(float f) => (float)Math.Sin(f);
    internal static float Cos(float f) => (float)Math.Cos(f);
    internal static float Sqrt(float f) => (float)Math.Sqrt(f);
    internal static float Abs(float f) => Math.Abs(f);
    internal static int Abs(int v) => Math.Abs(v);
    internal static float Min(float a, float b) => a < b ? a : b;
    internal static float Max(float a, float b) => a > b ? a : b;
    internal static int Min(int a, int b) => a < b ? a : b;
    internal static int Max(int a, int b) => a > b ? a : b;
    internal static float Sign(float f) => f >= 0f ? 1f : -1f;
    internal static float Clamp(float value, float min, float max) { if (value < min) value = min; else if (value > max) value = max; return value; }
    internal static int Clamp(int value, int min, int max) { if (value < min) value = min; else if (value > max) value = max; return value; }
    internal static float Clamp01(float value) { if (value < 0f) return 0f; if (value > 1f) return 1f; return value; }
    internal static float Lerp(float a, float b, float t) => a + (b - a) * Clamp01(t);
    internal static float MoveTowards(float current, float target, float maxDelta) {
        if (Math.Abs(target - current) <= maxDelta) return target;
        return current + Sign(target - current) * maxDelta;
    }
    internal static float Floor(float f) => (float)Math.Floor(f);
    internal static float Ceil(float f) => (float)Math.Ceiling(f);
    internal static float Round(float f) => (float)Math.Round(f);
    internal static int FloorToInt(float f) => (int)Math.Floor(f);
    internal static int CeilToInt(float f) => (int)Math.Ceiling(f);
    internal static int RoundToInt(float f) => (int)Math.Round(f);
    internal static float Repeat(float t, float length) => Clamp(t - Floor(t / length) * length, 0f, length);
    internal static float PingPong(float t, float length) { t = Repeat(t, length * 2f); return length - Abs(t - length); }
}
public static class Time {
    public static float deltaTime = 1f / 60f;
    public static float fixedDeltaTime = 0.02f;
    public static float time = 0f;
    public static int frameCount = 0;
}
public enum KeyCode { None, Space, LeftArrow, RightArrow, UpArrow, DownArrow, A, D, W, S }
public static class Input {
    static int left; static int right; static int action; static int pleft; static int pright; static int paction;
    internal static void ReportSet(int l, int r, int a) { pleft = left; pright = right; paction = action; left = l != 0 ? 1 : 0; right = r != 0 ? 1 : 0; action = a != 0 ? 1 : 0; }
    internal static float GetAxisRaw(string axisName) {
        if (axisName == "Horizontal") return right - left;
        if (axisName == "Vertical") return action;
        throw new ArgumentException("Input Axis " + axisName + " is not setup.");
    }
    internal static bool GetButton(string name) { Check(name); return action != 0; }
    internal static bool GetButtonDown(string name) { Check(name); return action != 0 && paction == 0; }
    internal static bool GetButtonUp(string name) { Check(name); return action == 0 && paction != 0; }
    static void Check(string name) { if (name != "Jump" && name != "Fire1" && name != "Submit") throw new ArgumentException("Input Button " + name + " is not setup."); }
    static int Key(KeyCode k, int l, int r, int a) {
        if (k == KeyCode.LeftArrow || k == KeyCode.A) return l;
        if (k == KeyCode.RightArrow || k == KeyCode.D) return r;
        if (k == KeyCode.Space || k == KeyCode.UpArrow || k == KeyCode.W) return a;
        return 0;
    }
    internal static bool GetKey(KeyCode k) => Key(k, left, right, action) != 0;
    internal static bool GetKeyDown(KeyCode k) => Key(k, left, right, action) != 0 && Key(k, pleft, pright, paction) == 0;
    internal static bool GetKeyUp(KeyCode k) => Key(k, left, right, action) == 0 && Key(k, pleft, pright, paction) != 0;
}
public static class Debug {
    internal static void Log(string message) { Console.WriteLine(message); }
}
public class GameObject {
    public string name; public string tag; public bool activeSelf; public Transform transform;
    internal GameObject(string name, string tag, bool active) { this.name = name; this.tag = tag; activeSelf = active; transform = new Transform(); transform.gameObject = this; transform.transform = transform; }
    public void SetActive(bool value) { activeSelf = value; }
    public bool activeInHierarchy => activeSelf && (transform.parent == null || transform.parent.gameObject.activeInHierarchy);
    public bool CompareTag(string t) => tag == t;
}
public class Component {
    public GameObject gameObject; public Transform transform;
    public string name => gameObject.name;
    public string tag => gameObject.tag;
    public bool CompareTag(string t) => gameObject.tag == t;
}
public class Transform : Component {
    public Vector3 localPosition; public Vector3 localScale = new Vector3(1f, 1f, 1f); public Transform parent;
    public Vector3 position {
        get { return parent == null ? localPosition : parent.position + localPosition; }
        set { localPosition = parent == null ? value : value - parent.position; }
    }
    public void Translate(Vector3 translation) { position = position + translation; }
    public void Translate(float x, float y, float z) { position = position + new Vector3(x, y, z); }
}
public class Behaviour : Component { public bool enabled = true; public bool isActiveAndEnabled => enabled && gameObject.activeInHierarchy; }
public class MonoBehaviour : Behaviour { }
}
"""
# Inspector attributes exist only for the reference build: the C# frontend rejects System.Attribute subclasses, so the
# port pre-pass removes these attribute lists from the scripts (they have no runtime effect in Unity either).
SHIM_ATTRS = r"""
namespace UnityEngine {
public class SerializeField : Attribute { }
public class HideInInspector : Attribute { }
public class Header : Attribute { public Header(string header) { } }
public class Tooltip : Attribute { public Tooltip(string tooltip) { } }
public class Range : Attribute { public Range(float min, float max) { } }
public class Space : Attribute { public Space() { } public Space(float height) { } }
public class RequireComponent : Attribute { public RequireComponent(Type t) { } }
public class DisallowMultipleComponent : Attribute { }
}
"""
ATTRS = ("SerializeField", "HideInInspector", "Header", "Tooltip", "Range", "Space", "RequireComponent", "DisallowMultipleComponent")
REF_HELPER = r"""
static class __U {
    const System.Reflection.BindingFlags F = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.DeclaredOnly;
    public static void Call(object o, string m) {
        for (var t = o.GetType(); t != null; t = t.BaseType) { var mi = t.GetMethod(m, F, null, System.Type.EmptyTypes, null); if (mi != null) { mi.Invoke(o, null); return; } }
        throw new System.Exception("no method " + m);
    }
    static System.Reflection.FieldInfo Field(object o, string f) {
        for (var t = o.GetType(); t != null; t = t.BaseType) { var fi = t.GetField(f, F); if (fi != null) return fi; }
        throw new System.Exception("no field " + f);
    }
    public static void Set(object o, string f, object v) { Field(o, f).SetValue(o, v); }
    public static object Get(object o, string f) => Field(o, f).GetValue(o);
}
"""


class Adapter:
    """Combines a scene with its scripts into the reference and port C# sources."""

    def __init__(self, project: Path, cfg: dict, overrides: dict | None = None):
        self.project, self.cfg = Path(project), cfg
        self.scene = Scene(self.project, cfg["scene"])
        self.overrides = overrides or {}
        self.diags = list(self.scene.diags)

    def err(self, file, line, msg): self.diags.append({"level": "error", "file": file, "line": line, "msg": msg})

    def scripts(self):
        """[(path, class, [component dicts])] in scene order; each script file once."""
        out = {}
        for g in self.scene.gos:
            for c in g["components"]:
                if c["type"] != "MonoBehaviour": continue
                path, cls = self.scene.script_of(c)
                if not path: self.err(g["file"], g["line"], f"{g['name']}: MonoBehaviour script not found (missing .cs or .meta)"); continue
                out.setdefault(path, (cls, []))[1].append((g, c))
        return [(p, cls, comps) for p, (cls, comps) in out.items()]

    def text(self, path): return self.overrides.get(path) or (self.project / path).read_text(encoding="utf-8")

    def combine(self, texts: dict, driver: str, attrs=True):
        """(source, line map). Usings are hoisted to line 1 (each original using line becomes blank)."""
        usings, bodies = [], []
        for path, t in texts.items():
            lines = t.replace("\r\n", "\n").split("\n")
            for i, l in enumerate(lines):
                if re.match(r"^\s*using\s+(static\s+)?[\w.]+(\s*=\s*[\w.<>]+)?\s*;\s*$", l):
                    u = l.strip()
                    if u not in usings: usings.append(u)
                    lines[i] = ""
            bodies.append((path, lines))
        if "using System;" not in usings: usings.insert(0, "using System;")
        out = [" ".join(usings)]; spans = []
        for path, lines in bodies:
            spans.append((len(out) + 1, path)); out += lines
        spans.append((len(out) + 1, "<UnityEngine shim>")); out += (SHIM_CS + (SHIM_ATTRS if attrs else "")).split("\n")
        spans.append((len(out) + 1, "<scene driver>")); out += driver.split("\n")
        return "\n".join(out) + "\n", spans

    @staticmethod
    def where(spans, line):
        for start, path in reversed(spans):
            if line >= start: return path, line - start + 1
        return "<usings>", line

    def analyse(self):
        """Roslyn pass over scripts + shim: field types/access, lifecycle methods, declaration lines."""
        from . import csfront
        self.texts = {p: self.text(p) for p, _, _ in self.scripts_list}
        src, spans = self.combine(self.texts, "")
        dump = csfront.roslyn_dump(src)
        for d in dump["diags"]:
            if d["level"] == "error":
                f, l = self.where(spans, d["line"]); self.err(f, l, "C# compiler: " + d["msg"] + self.hint(f, l))
        self.types, self.fields, self.methods, self.decls = dump["types"], {}, {}, []
        for s in dump["syms"]:
            if s.get("kind") == "Field" and s.get("src"): self.fields[(s["ct"], s["name"])] = s
            if s.get("kind") == "Method" and s.get("src") and s.get("mk") == "Ordinary": self.methods.setdefault(s["ct"], set()).add(s["name"])

        def walk(n, cls=None):
            if isinstance(n, dict):
                if n.get("k") in ("ClassDeclaration", "StructDeclaration"): cls = n.get("Identifier")
                if n.get("k") == "FieldDeclaration":
                    for v in n["Declaration"]["Variables"]: self.decls.append(("field", cls, v["Identifier"], v["l"], n.get("Modifiers", [])))
                if n.get("k") == "MethodDeclaration":
                    self.decls.append(("method", cls, n["Identifier"], n["ParameterList"]["l"], n.get("Modifiers", [])))
                for v in n.values(): walk(v, cls)
            elif isinstance(n, list):
                for v in n: walk(v, cls)
        walk(dump["root"])
        self.spans = spans

    def hint(self, file, line):
        if not file.endswith(".cs") or file not in getattr(self, "texts", {}): return ""
        text = self.texts[file].split("\n")[line - 1] if line - 1 < len(self.texts[file].split("\n")) else ""
        hits = [f"`{k}`: {v}" for k, v in UNSUPPORTED_API.items() if re.search(rf"\b{k}\b", text)]
        return (" -- UnityEngine API outside the adapter subset (docs/adapters/unity.md): " + "; ".join(hits)) if hits else ""

    def chain(self, cls):
        """The class and its source base classes (most derived first)."""
        out = []
        while cls and cls in self.types and self.types[cls].get("src"):
            out.append(cls); b = self.types[cls].get("base"); cls = self.types.get(b, {}).get("orig", b) if b else None
        return out

    def field(self, cls, name):
        for c in self.chain(cls):
            if (c, name) in self.fields: return self.fields[(c, name)]
        return None

    def literal(self, ty, v, comp_var, gfile, gline, name):
        """C# expression for a serialized value, or None (with a diagnostic) when the type is not supported."""
        ti = self.types.get(ty, {})
        try:
            if ty == "float": return f"{float(v)!r}f".replace("inff", "float.PositiveInfinity")
            if ty == "double": return repr(float(v))
            if ty in ("int", "short", "byte", "sbyte", "ushort", "uint", "long"): return str(int(v))
            if ty == "bool": return "true" if int(v) else "false"
            if ty == "string": return json.dumps("" if v is None else str(v))
            if ti.get("tk") == "Enum": return f"({ty})({int(v)})"
            if ty in ("UnityEngine.Vector2", "UnityEngine.Vector3"):
                ks = "xy" if ty.endswith("2") else "xyz"
                return f"new {ty}(" + ", ".join(f"{float(v.get(k, 0))!r}f" for k in ks) + ")"
        except (TypeError, ValueError, AttributeError):
            self.err(gfile, gline, f"{name}: serialized value {v!r} does not fit the field type {ty}"); return None
        if isinstance(v, dict) and "fileID" in v:
            if not _ref(v): return "null"
            if v.get("guid") and str(v["guid"]).lower() not in ("",):
                self.diags.append({"level": "warning", "file": gfile, "line": gline, "msg": f"{name}: references an asset ({self.scene.guids.get(str(v['guid']).lower(), v['guid'])}); asset references are not assigned (left null)"})
                return None
            o = self.scene.obj(_ref(v)); g = self.scene.owner(_ref(v))
            if not o or not g:
                self.err(gfile, gline, f"{name}: fileID {v['fileID']} not found in the scene"); return None
            gv = self.go_var[g["fid"]]
            if ty == "UnityEngine.GameObject": return gv if o["type"] == "GameObject" else f"{gv}"
            if ty == "UnityEngine.Transform": return f"{gv}.transform"
            if o["type"] == "MonoBehaviour" and o["fid"] in self.comp_var:
                cv, cls = self.comp_var[o["fid"]]
                if ty in self.chain(cls): return cv
            if o["type"] == "GameObject":  # Unity resolves a GameObject drag to the component of the field's type
                for c in g["components"]:
                    if c["fid"] in self.comp_var and ty in self.chain(self.comp_var[c["fid"]][1]): return self.comp_var[c["fid"]][0]
            self.err(gfile, gline, f"{name}: reference to {o['type']} cannot be assigned to a {ty} field"); return None
        self.diags.append({"level": "warning", "file": gfile, "line": gline, "msg": f"{name}: serialized {ty} values are not supported by the adapter; field keeps its initializer"})
        return None

    def probe(self, key, path, mode):
        """C# expression (double) for a probe path: GO.transform.position.x | GO.activeSelf | GO.Class.field[.x]."""
        parts = path.split(".")
        gos = [g for g in self.scene.gos if g["name"] == parts[0]]
        if len(gos) != 1: self.err(self.cfg["scene"], 0, f"probe {key}: {len(gos)} GameObjects named {parts[0]!r} (need exactly one)"); return "0.0"
        g = gos[0]; gv = self.go_var[g["fid"]]
        if parts[1:] in (["activeSelf"], ["activeInHierarchy"]): return f"({gv}.{parts[1]} ? 1.0 : 0.0)"
        if parts[1] == "transform": return f"(double)({gv}.{'.'.join(parts[1:])})"
        comp = next((self.comp_var[c["fid"]] for c in g["components"] if c["fid"] in self.comp_var and self.comp_var[c["fid"]][1] == parts[1]), None)
        if not comp: self.err(self.cfg["scene"], 0, f"probe {key}: {parts[0]} has no {parts[1]} script"); return "0.0"
        cv, cls = comp; f = self.field(cls, parts[2]) if len(parts) > 2 else None
        if not f: self.err(self.cfg["scene"], 0, f"probe {key}: {cls} has no field {parts[2:3]}"); return "0.0"
        rest = "".join("." + p for p in parts[3:])
        if mode == "ref":
            raw = f"(({f['ty']})__U.Get({cv}, \"{parts[2]}\")){rest}"
        else:
            self.make_public.add(("field", cls if (cls, parts[2]) in self.fields else f["ct"], parts[2])); raw = f"{cv}.{parts[2]}{rest}"
        ty = f["ty"] if not rest else "float"
        return f"({raw} ? 1.0 : 0.0)" if ty == "bool" else f"(double)({raw})"

    def driver(self, mode):
        """Scene driver: static class UnityScene with Step(left, right, action) and Probe_* getters."""
        L, comps = [], []
        L.append("public static class UnityScene {")
        for g in self.scene.gos:
            L.append(f"    static GameObject {self.go_var[g['fid']]};")
        for fid, (cv, cls) in self.comp_var.items():
            L.append(f"    static {cls} {cv}; static bool {cv}_aw; static bool {cv}_st;"); comps.append((fid, cv, cls))
        L += ["    static bool booted; static int acc;", "    static void Boot() {", "        booted = true;"]
        for g in self.scene.gos:
            gv = self.go_var[g["fid"]]; t = g["transform"]["data"] if g["transform"] else {}
            p = _vec(t.get("m_LocalPosition")) or [0, 0, 0]; s = _vec(t.get("m_LocalScale")) or [1, 1, 1]
            L.append(f"        {gv} = new GameObject({json.dumps(g['name'])}, {json.dumps(str(g['tag']))}, {'true' if g['active'] else 'false'});")
            L.append(f"        {gv}.transform.localPosition = new Vector3({p[0]!r}f, {p[1]!r}f, {p[2]!r}f); {gv}.transform.localScale = new Vector3({s[0]!r}f, {s[1]!r}f, {s[2]!r}f);")
        for g in self.scene.gos:
            if g["parent"]: L.append(f"        {self.go_var[g['fid']]}.transform.parent = {self.go_var[g['parent']]}.transform;")
        for fid, cv, cls in comps:
            c = self.scene.by_id[fid]; g = self.scene.owner(fid); gv = self.go_var[g["fid"]]
            L.append(f"        {cv} = new {cls}(); {cv}.gameObject = {gv}; {cv}.transform = {gv}.transform; {cv}.enabled = {'true' if c['data'].get('m_Enabled', 1) == 1 else 'false'};")
        for fid, cv, cls in comps:
            c = self.scene.by_id[fid]; g = self.scene.owner(fid)
            for k, v in c["data"].items():
                if k in MB_KEYS: continue
                f = self.field(cls, k)
                if not f:
                    self.diags.append({"level": "warning", "file": g["file"], "line": g["line"], "msg": f"{g['name']}.{cls}.{k}: serialized but not a field of the script (ignored, as Unity does)"}); continue
                lit = self.literal(f["ty"], v, cv, g["file"], g["line"], f"{g['name']}.{cls}.{k}")
                if lit is None: continue
                if mode == "ref": L.append(f"        __U.Set({cv}, \"{k}\", {lit});")
                else:
                    self.make_public.add(("field", f["ct"], k)); L.append(f"        {cv}.{k} = {lit};")
        L.append("        Time.deltaTime = 1f / 60f;")
        for fid, cv, cls in comps:  # Awake + OnEnable per object at load (active GameObjects), in scene order
            go = self.go_var[self.scene.owner(fid)["fid"]]
            L.append(f"        if ({go}.activeInHierarchy) {{ {cv}_aw = true;{self.calls(cv, cls, ('Awake',), mode)}{self.calls(cv, cls, ('OnEnable',), mode, f'{cv}.enabled')} }}")
        L.append("    }")
        L.append("    public static void Step(int left, int right, int action) {")
        L.append("        Input.ReportSet(left, right, action);")
        L.append("        if (!booted) Boot();")
        for fid, cv, cls in comps:
            go = self.go_var[self.scene.owner(fid)["fid"]]
            L.append(f"        if (!{cv}_aw && {go}.activeInHierarchy) {{ {cv}_aw = true;{self.calls(cv, cls, ('Awake',), mode)}{self.calls(cv, cls, ('OnEnable',), mode, f'{cv}.enabled')} }}")
        for fid, cv, cls in comps:
            go = self.go_var[self.scene.owner(fid)["fid"]]
            L.append(f"        if (!{cv}_st && {cv}.enabled && {go}.activeInHierarchy) {{ {cv}_st = true;{self.calls(cv, cls, ('Start',), mode)} }}")
        # integer accumulator in 1/300 s: a 60 Hz frame adds 5, a 50 Hz fixed step consumes 6
        L.append(f"        acc += {300 // FPS};")
        L.append(f"        while (acc >= {300 // FIXED_HZ}) {{")
        L.append(f"            acc -= {300 // FIXED_HZ}; Time.deltaTime = Time.fixedDeltaTime;")
        for phase in ("FixedUpdate",):
            for fid, cv, cls in comps: L.append(self.guarded(fid, cv, cls, phase, mode, "            "))
        L.append("        }")
        L.append("        Time.deltaTime = 1f / 60f;")
        for phase in ("Update", "LateUpdate"):
            for fid, cv, cls in comps: L.append(self.guarded(fid, cv, cls, phase, mode, "        "))
        L.append("        Time.frameCount = Time.frameCount + 1; Time.time = Time.frameCount * (1f / 60f);")
        L.append("    }")
        for k, path in self.cfg["trace"]["probes"].items():
            L.append(f"    public static double Probe_{k}() {{ if (!booted) Boot(); return {self.probe(k, path, mode)}; }}")
        # read-only scene access for the Roblox host (draws every GameObject); not used by traces
        gvs = [self.go_var[g["fid"]] for g in self.scene.gos]
        L.append(f"    public static int ObjCount() {{ return {len(gvs)}; }}")
        L.append("    public static GameObject Obj(int i) { if (!booted) Boot(); " + "".join(f"if (i == {k}) return {gv}; " for k, gv in enumerate(gvs)) + "return null; }")
        L.append("}")
        return "\n".join(x for x in L if x) + "\n" + (REF_HELPER if mode == "ref" else "")

    def calls(self, cv, cls, names, mode, cond=None):
        out = ""
        for n in names:
            owner = next((c for c in self.chain(cls) if n in self.methods.get(c, set())), None)
            if not owner: continue
            if mode == "port": self.make_public.add(("method", owner, n))
            call = f"__U.Call({cv}, \"{n}\");" if mode == "ref" else f"{cv}.{n}();"
            out += f" if ({cond}) {call}" if cond else f" {call}"
        return out

    def guarded(self, fid, cv, cls, phase, mode, ind):
        c = self.calls(cv, cls, (phase,), mode)
        if not c: return ""
        go = self.go_var[self.scene.owner(fid)["fid"]]
        return f"{ind}if ({cv}_st && {cv}.enabled && {go}.activeInHierarchy){c}"

    def prepass(self):
        """Port-side text edits, line-preserving: listed members become `public` (attributes on that line dropped)."""
        out = {p: t.replace("\r\n", "\n").split("\n") for p, t in self.texts.items()}
        for kind, cls, name, line, mods in self.decls:
            if (kind, cls, name) not in self.make_public or "public" in mods: continue
            f, l = self.where(self.spans, line)
            if f not in out: continue
            s = out[f][l - 1]
            s = re.sub(r"\[\s*(%s)\b[^\]]*\]\s*" % "|".join(ATTRS), "", s)
            s = re.sub(r"\b(private|protected|internal)\s+", "", s)
            i = len(s) - len(s.lstrip())
            out[f][l - 1] = s[:i] + "public " + s[i:]
        for lines in out.values():
            for i, s in enumerate(lines): lines[i] = re.sub(r"\[([^\[\]]*)\]\s*", _strip_attr, s)
        return {p: "\n".join(v) for p, v in out.items()}

    def lint(self):
        for kind, cls, name, line, mods in self.decls:
            if kind == "method" and name in UNSUPPORTED_CALLBACKS and any(cls == c for _, c, _ in self.scripts_list):
                f, l = self.where(self.spans, line)
                self.err(f, l, f"{cls}.{name}: Unity callback not driven by the adapter (supported: {', '.join(LIFECYCLE)})")
            if kind == "method" and name in LIFECYCLE and "static" in mods:
                f, l = self.where(self.spans, line); self.err(f, l, f"{cls}.{name}: static lifecycle methods are not called by Unity")

    def build(self):
        from . import csfront
        self.scripts_list = self.scripts()
        self.go_var = {g["fid"]: f"go{i}" for i, g in enumerate(self.scene.gos)}
        self.comp_var = {}
        for path, cls, comps in self.scripts_list:
            for g, c in comps: self.comp_var[c["fid"]] = (None, cls)
        self.comp_var = {fid: (f"c{i}", cls) for i, (fid, (_, cls)) in enumerate(sorted(self.comp_var.items(), key=lambda kv: [g["fid"] for g in self.scene.gos].index(self.scene.owner(kv[0])["fid"])))}
        self.analyse()
        for path, cls, _ in self.scripts_list:
            if cls not in self.types or not self.types[cls].get("src"):
                self.err(path, 0, f"script {path}: Unity requires a class named {cls} (file name) and none was found")
            elif "UnityEngine.MonoBehaviour" not in [self.types.get(c, {}).get("base") for c in self.chain(cls)]:
                self.err(path, 0, f"{cls} does not derive from MonoBehaviour")
        self.lint()
        out = {"diagnostics": self.diags, "code": None, "doc": None}
        if any(d["level"] == "error" for d in self.diags): return out
        self.make_public = set()
        ref_driver = self.driver("ref")
        port_driver = self.driver("port")
        out["ref_src"], _ = self.combine(self.texts, ref_driver)
        if getattr(self, "ref_only", False): return out  # reference traces need only the original source
        port_src, spans = self.combine(self.prepass(), port_driver, attrs=False)
        out["port_src"] = port_src
        if any(d["level"] == "error" for d in self.diags): return out
        code, doc, d = csfront.compile_cs(port_src, Path(self.cfg["scene"]).stem)
        for x in d:
            f, l = self.where(spans, x.get("line", 0))
            self.diags.append({**x, "file": f, "line": l, "msg": x["msg"] + self.hint(f, l)})
        if code is None: return out
        sdoc = scene_uir(self.project, self.cfg["scene"], self.scene)
        sdoc["code"] = doc["code"]; sdoc["diagnostics"] = self.diags + sdoc["diagnostics"]
        sdoc["source"]["scripts"] = [p for p, _, _ in self.scripts_list]
        sdoc["gameplay"]["controls"] = [
            {"id": "Horizontal", "action": "axis", "bindings": ["input[1] - input[0]", "LeftArrow/A", "RightArrow/D"]},
            {"id": "Vertical", "action": "axis", "bindings": ["input[2]", "UpArrow/W/Space"]},
            {"id": "Jump", "action": "button", "bindings": ["input[2]", "Fire1", "Submit"]}]
        tr = self.cfg["trace"]
        sdoc["behavior"]["traces"].append({"id": "scene", "inputs": tr["inputs"], "fields": fields(self.cfg), "step": "Step"})
        sdoc["behavior"]["simulation"] = {"fps": FPS, "deterministic": True,
                                          "number_model": f"C# float/int (csfront); FixedUpdate {FIXED_HZ} Hz accumulator, Update/LateUpdate {FPS} Hz"}
        errs = uir.validate(sdoc)
        if errs: raise AssertionError("invalid UIR: " + "; ".join(errs[:5]))
        out.update(code=code, doc=sdoc)
        return out


def _strip_attr(m):
    names = [x.strip() for x in re.sub(r"\([^()]*\)", "", m[1]).split(",")]
    return "" if names and all(n in ATTRS for n in names) else m[0]


def fields(cfg): return {k: f"Probe_{k}" for k in cfg["trace"]["probes"]}


def build(project: Path, cfg: dict, overrides: dict | None = None) -> dict:
    """{"code": Luau module | None, "doc": UIR v3 | None, "ref_src", "port_src", "diagnostics"} for cfg["scene"]."""
    return Adapter(project, cfg, overrides).build()


def trace_spec(cfg, inputs=None):
    return {"inputs": inputs if inputs is not None else cfg["trace"]["inputs"], "fields": fields(cfg), "step": "Step"}


def reference_trace(project: Path, cfg: dict, inputs=None, built=None):
    """Runs the ORIGINAL scripts + shim + reflection driver on .NET. Executes user code: input/ needs reference-build."""
    from . import equivalence
    if built is None:
        a = Adapter(project, cfg); a.ref_only = True; built = a.build()
    b = built
    if "ref_src" not in b: raise RuntimeError(f"scene does not build: {[d for d in b['diagnostics'] if d['level'] == 'error'][:3]}")
    return equivalence.run_cs_trace(Path(project), trace_spec(cfg, inputs), source=b["ref_src"])


def port_trace(code: str, cfg: dict, inputs=None, work: Path | None = None):
    """Runs the generated Luau under the luau CLI (None when luau is not installed)."""
    import tempfile
    from . import cli, equivalence
    with tempfile.TemporaryDirectory() as t:
        f = Path(work or t) / "unity_port.luau"; f.write_text(code, encoding="utf-8")
        return equivalence.run_luau_trace(f, cli.luau_trace_harness(trace_spec(cfg, inputs)), timeout=300)


def inspect_project(project: Path) -> dict:
    """Summary without compiling: version, scenes (with dimensionality), prefabs, scripts, GUID count."""
    project = Path(project); guids = read_guids(project); out = {"engine": "unity", "editor_version": project_version(project),
                                                                 "guids": len(guids), "scenes": [], "diagnostics": []}
    assets = project / "Assets"
    out["prefabs"] = sorted(p.relative_to(project).as_posix() for p in assets.rglob("*.prefab"))
    out["scripts"] = sorted(p.relative_to(project).as_posix() for p in assets.rglob("*.cs"))
    for p in sorted(assets.rglob("*.unity")):
        rel = p.relative_to(project).as_posix()
        try:
            sc = Scene(project, rel, guids)
            dim, ev = sc.dimensionality(project_default_mode(project))
            out["scenes"].append({"scene": rel, "gameobjects": len(sc.gos), "dimensionality": dim, "evidence": ev})
            out["diagnostics"] += sc.diags
        except (ValueError, OSError) as e:
            out["diagnostics"].append({"level": "error", "file": rel, "line": 0, "msg": f"scene not parsed: {e}"})
    return out


def _png_colour(path: Path):
    """Mean colour of the opaque pixels of an original sprite (Pillow optional; None without it)."""
    try:
        from PIL import Image
    except ImportError:
        return None
    px = [p for p in Image.open(path).convert("RGBA").getdata() if p[3] >= 128]
    if not px: return None
    return [round(sum(p[i] for p in px) / len(px)) for i in range(3)]


def looks(project: Path, cfg: dict) -> dict:
    """GameObject name -> {"color": [r, g, b], "from": asset path} taken from the project's own sprites (SpriteRenderer
    m_Sprite PNG) and materials (MeshRenderer _Color / _BaseColor). Presentation only: the host uses it for coloured
    parts because local images cannot be shown in Roblox without an upload (never done automatically)."""
    project = Path(project); sc = Scene(project, cfg["scene"]); out = {}
    for g in sc.gos:
        for c in g["components"]:
            d = c["data"] if isinstance(c.get("data"), dict) else {}
            refs = [d.get("m_Sprite")] if c["type"] == "SpriteRenderer" else (d.get("m_Materials") or []) if c["type"] == "MeshRenderer" else []
            for ref in refs:
                path = sc.guids.get(str((ref or {}).get("guid", "")).lower()) if isinstance(ref, dict) else None
                if not path or not (project / path).is_file(): continue
                rgb = None
                if path.lower().endswith(".png"):
                    rgb = _png_colour(project / path)
                elif path.lower().endswith(".mat"):
                    m = re.search(r"_(?:Base)?Color:\s*\{r:\s*([\d.]+),\s*g:\s*([\d.]+),\s*b:\s*([\d.]+)", (project / path).read_text(encoding="utf-8", errors="replace"))
                    if m: rgb = [round(float(v) * 255) for v in m.groups()]
                if rgb: out[g["name"]] = {"color": rgb, "from": path}; break
            if g["name"] in out: break
    return out
