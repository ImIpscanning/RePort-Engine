"""Universal IR v3 (V5 §5): one versioned document with five layers.

    code      modules; each module is in a dialect:
                c-ir-0.2  the existing C compiler IR, unchanged (validated by compiler.validate_ir)
                dyn-1     dynamic-language IR shared by the Python/Lua/JS frontends (validated here)
    gameplay  entities, components, states, events, controls, rules, progression
    scene     scenes, node hierarchies, transforms, cameras, lights, geometry, colliders
    assets    sprites, tilemaps, palettes, textures, models, materials, rigs, animations, audio
    behavior  state machines, timers, traces, deterministic simulation, expected results

Schemas are plain Python data (exported as JSON Schema by `export_json_schemas`); `validate` returns a list of problems;
`dumps`/`loads` serialize canonically; `migrate` upgrades older documents (bare C IR 0.x -> UIR 3)."""
import json
from pathlib import Path

UIR_VERSION = "3.0.0"
DIALECTS = {"c-ir-0.2", "dyn-1"}

# ---- dyn-1: statements and expressions every dynamic frontend lowers to ------------------------------------------
DYN_STMT = {
    "local": ("names", "values?"),            # local a, b = ...
    "assign": ("targets", "values", "op?"),   # a, b = ...   or a += v (op)
    "setitem": ("obj", "idx", "value"),       # checked container store (Python semantics: bounds, negative index)
    "expr": ("e",),
    "return": ("values",),
    "break": (), "continue": (),
    "if": ("cond", "then", "else?"),
    "while": ("cond", "body"),
    "repeat": ("body", "cond"),               # Lua repeat ... until cond
    "for_range": ("var", "start", "stop", "step?", "body", "inclusive"),
    "for_in": ("vars", "iter", "body"),       # iter: {"k": "iter_*"} expression
    "func": ("name", "params", "body", "local", "vararg?", "method_of?"),
    "class": ("name", "bases", "fields", "methods"),
    "raise": ("e",),
    "try": ("body", "handlers", "final?"),
    "block": ("body",),
    "label": ("name",), "goto": ("name",),    # parsed so they can be diagnosed; never emitted
}
DYN_EXPR = {
    "nil": (), "bool": ("v",), "num": ("v",), "str": ("v",), "vararg": (),
    "var": ("name",),
    "list": ("items",), "dict": ("keys", "values"), "table": ("fields",), "paren": ("e",),
    "index": ("obj", "idx"), "attr": ("obj", "name"),
    "call": ("fn", "args"), "mcall": ("obj", "name", "args"),
    "bin": ("op", "l", "r"), "un": ("op", "e"), "and": ("l", "r"), "or": ("l", "r"), "not": ("e",),
    "cond": ("cond", "a", "b"),
    "lambda": ("params", "body", "vararg?"),
    "iter_range": ("start", "stop", "step"), "iter_list": ("e",), "iter_pairs": ("e",), "iter_ipairs": ("e",),
    "iter_dict_items": ("e",), "iter_enumerate": ("e", "start"), "iter_call": ("fn", "state?", "init?"),
    "iter_unpack": ("e",), "pyor": ("l", "r"), "pyand": ("l", "r"), "slice": ("obj", "lo?", "hi?"),
    "listcomp": ("elt", "vars", "iter", "cond?"),
}
# binary operators with fixed meaning; each frontend maps its own spelling and semantics to one of these
DYN_BINOPS = {"+", "-", "*", "/", "//", "%", "^", "..", "==", "~=", "<", "<=", ">", ">=", "is", "is_not", "in", "not_in",
              "&", "|", "~", "<<", ">>", "lua_shr"}
DYN_UNOPS = {"-", "#", "~", "len_py"}

# ---- non-code layers: field -> type spec ("str", "int", "num", "bool", "list:<type>", "dict", "ref:<collection>", "?"=optional)
LAYER_SCHEMAS = {
    "gameplay": {
        "entities": {"id": "str", "name": "str", "components": "list:str", "state?": "dict", "source?": "dict"},
        "components": {"id": "str", "kind": "str", "fields": "dict"},
        "events": {"id": "str", "args": "list:str"},
        "controls": {"id": "str", "action": "str", "bindings": "list:str"},
        "rules": {"id": "str", "description": "str", "implemented_by?": "str"},
        "progression": {"id": "str", "kind": "str", "detail": "dict"},
    },
    "scene": {
        "scenes": {"id": "str", "dimensionality": "str", "root": "str", "units_per_stud?": "num", "resolution?": "list:int"},
        "nodes": {"id": "str", "kind": "str", "parent?": "str", "transform?": "dict", "asset?": "ref:assets", "props?": "dict"},
        "cameras": {"id": "str", "kind": "str", "props": "dict"},
        "lights": {"id": "str", "kind": "str", "props": "dict"},
        "colliders": {"id": "str", "kind": "str", "node?": "str", "shape": "dict"},
    },
    "assets": {
        "items": {"id": "str", "kind": "str", "file?": "str", "sha256?": "str", "source": "dict", "props?": "dict",
                  "status": "str"},
    },
    "behavior": {
        "state_machines": {"id": "str", "states": "list:str", "initial": "str", "transitions": "list:dict"},
        "timers": {"id": "str", "period_frames": "int"},
        "traces": {"id": "str", "inputs": "list", "fields": "dict", "step?": "str"},
        "expected": {"trace": "str", "source": "str", "frames?": "int", "sha256?": "str"},
        "simulation": {"fps": "num", "deterministic": "bool", "number_model": "str"},
    },
}
ASSET_KINDS = {"sprite", "tilemap", "palette", "texture", "model", "material", "rig", "animation", "audio", "atlas", "level"}
ASSET_STATUS = {"converted-locally", "not-converted", "unsupported", "imported-in-roblox"}  # roblox import needs approval


def new(source: dict | None = None) -> dict:
    return {"uir_version": UIR_VERSION, "source": source or {}, "code": {"modules": []},
            "gameplay": {k: [] for k in LAYER_SCHEMAS["gameplay"]}, "scene": {k: [] for k in LAYER_SCHEMAS["scene"]},
            "assets": {"items": []}, "behavior": {k: [] for k in LAYER_SCHEMAS["behavior"] if k != "simulation"},
            "diagnostics": []}


def _check_type(v, spec, collections):
    if spec == "str": return isinstance(v, str)
    if spec == "int": return isinstance(v, int) and not isinstance(v, bool)
    if spec == "num": return isinstance(v, (int, float)) and not isinstance(v, bool)
    if spec == "bool": return isinstance(v, bool)
    if spec == "dict": return isinstance(v, dict)
    if spec == "list": return isinstance(v, list)
    if spec.startswith("list:"): return isinstance(v, list) and all(_check_type(x, spec[5:], collections) for x in v)
    if spec.startswith("ref:"): return isinstance(v, str) and v in collections.get(spec[4:], set())
    raise ValueError(spec)


def _check_record(rec, schema, path, collections, errs):
    if not isinstance(rec, dict): errs.append(f"{path}: not an object"); return
    for field, spec in schema.items():
        opt = field.endswith("?"); name = field.rstrip("?")
        if name not in rec:
            if not opt: errs.append(f"{path}: missing '{name}'")
            continue
        if not _check_type(rec[name], spec, collections): errs.append(f"{path}.{name}: expected {spec}")


def _check_dyn(node, path, errs, stmt):
    table = DYN_STMT if stmt else DYN_EXPR
    if not isinstance(node, dict) or node.get("k") not in table:
        errs.append(f"{path}: unknown {'statement' if stmt else 'expression'} {node.get('k') if isinstance(node, dict) else node!r}"); return
    for f in table[node["k"]]:
        if not f.endswith("?") and f not in node: errs.append(f"{path}: {node['k']} missing '{f}'")
    if node["k"] == "bin" and node.get("op") not in DYN_BINOPS: errs.append(f"{path}: unknown binary op {node.get('op')}")
    if node["k"] == "un" and node.get("op") not in DYN_UNOPS: errs.append(f"{path}: unknown unary op {node.get('op')}")
    for key, val in node.items():
        if key in ("k", "line"): continue
        sub = f"{path}.{key}"
        if key in ("then", "else", "body", "final") and isinstance(val, list):
            for i, s in enumerate(val): _check_dyn(s, f"{sub}[{i}]", errs, True)
        elif key == "methods":
            for i, s in enumerate(val): _check_dyn(s, f"{sub}[{i}]", errs, True)
        elif key == "fields":
            for i, f in enumerate(val):
                for part in ("key", "value"):
                    if isinstance(f.get(part), dict): _check_dyn(f[part], f"{sub}[{i}].{part}", errs, False)
        elif key == "handlers":
            for i, h in enumerate(val):
                for j, s in enumerate(h.get("body", [])): _check_dyn(s, f"{sub}[{i}].body[{j}]", errs, True)
        elif isinstance(val, dict) and "k" in val:
            _check_dyn(val, sub, errs, False)
        elif isinstance(val, list) and key not in ("names", "vars", "params", "bases", "fields", "keys_static"):
            for i, x in enumerate(val):
                if isinstance(x, dict) and "k" in x: _check_dyn(x, f"{sub}[{i}]", errs, False)


def validate(doc: dict) -> list[str]:
    from . import compiler
    errs = []
    if str(doc.get("uir_version", "")).split(".")[0] != UIR_VERSION.split(".")[0]:
        return [f"incompatible uir_version {doc.get('uir_version')!r} (expected {UIR_VERSION}); run uir.migrate"]
    for i, m in enumerate(doc.get("code", {}).get("modules", [])):
        p = f"code.modules[{i}]"
        if m.get("dialect") not in DIALECTS: errs.append(f"{p}: unknown dialect {m.get('dialect')}"); continue
        if not m.get("name"): errs.append(f"{p}: missing name")
        if m["dialect"] == "c-ir-0.2": errs += [f"{p}: {e}" for e in compiler.validate_ir(m.get("ir", {}))]
        else:
            for j, s in enumerate(m.get("body", [])): _check_dyn(s, f"{p}.body[{j}]", errs, True)
    collections = {"assets": {a.get("id") for a in doc.get("assets", {}).get("items", []) if isinstance(a, dict)}}
    for layer, tables in LAYER_SCHEMAS.items():
        data = doc.get(layer, {})
        for name, schema in tables.items():
            if name == "simulation":
                if "simulation" in data: _check_record(data["simulation"], schema, f"{layer}.simulation", collections, errs)
                continue
            ids = set()
            for j, rec in enumerate(data.get(name, [])):
                _check_record(rec, schema, f"{layer}.{name}[{j}]", collections, errs)
                rid = rec.get("id") if isinstance(rec, dict) else None
                if rid is not None:
                    if rid in ids: errs.append(f"{layer}.{name}: duplicate id {rid}")
                    ids.add(rid)
    for j, a in enumerate(doc.get("assets", {}).get("items", [])):
        if a.get("kind") not in ASSET_KINDS: errs.append(f"assets.items[{j}]: unknown kind {a.get('kind')}")
        if a.get("status") not in ASSET_STATUS: errs.append(f"assets.items[{j}]: unknown status {a.get('status')}")
    nodes = {n["id"] for n in doc.get("scene", {}).get("nodes", []) if isinstance(n, dict) and "id" in n}
    for j, n in enumerate(doc.get("scene", {}).get("nodes", [])):
        if n.get("parent") is not None and n["parent"] not in nodes: errs.append(f"scene.nodes[{j}]: parent {n['parent']} not found")
    for j, s in enumerate(doc.get("scene", {}).get("scenes", [])):
        if s.get("dimensionality") not in ("2d", "2.5d", "3d"): errs.append(f"scene.scenes[{j}]: dimensionality must be 2d/2.5d/3d")
        if s.get("root") not in nodes: errs.append(f"scene.scenes[{j}]: root {s.get('root')} not found")
    return errs


def migrate(doc: dict) -> dict:
    """Upgrade to UIR 3. Accepts a bare C IR (ir_version 0.x) or a UIR 3 document (returned unchanged)."""
    if str(doc.get("uir_version", "")).startswith("3."): return doc
    if "ir_version" in doc and doc.get("source_lang") == "C":
        out = new({"lang": "C", "migrated_from": f"c-ir {doc['ir_version']}"})
        out["code"]["modules"].append({"name": "main", "dialect": "c-ir-0.2", "lang": "C", "ir": doc})
        out["diagnostics"] = list(doc.get("diagnostics", []))
        return out
    raise ValueError("unknown IR document: neither UIR 3 nor C IR 0.x")


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def loads(text: str) -> dict:
    doc = migrate(json.loads(text))
    errs = validate(doc)
    if errs: raise ValueError("invalid UIR document:\n" + "\n".join(errs[:20]))
    return doc


def _json_schema(spec):
    if spec in ("str", "int", "num", "bool", "dict", "list"):
        return {"type": {"str": "string", "int": "integer", "num": "number", "bool": "boolean", "dict": "object", "list": "array"}[spec]}
    if spec.startswith("list:"): return {"type": "array", "items": _json_schema(spec[5:])}
    if spec.startswith("ref:"): return {"type": "string", "description": f"id of an item in {spec[4:]}"}
    raise ValueError(spec)


def export_json_schemas(out_dir: Path) -> list[str]:
    """Write one JSON Schema (draft 2020-12) per non-code layer, plus the dyn-1 node vocabulary."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True); written = []
    for layer, tables in LAYER_SCHEMAS.items():
        props = {}
        for name, schema in tables.items():
            rec = {"type": "object", "required": [f for f in schema if not f.endswith("?")],
                   "properties": {f.rstrip("?"): _json_schema(t) for f, t in schema.items()}}
            props[name] = rec if name == "simulation" else {"type": "array", "items": rec}
        s = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": f"report-engine/uir/{UIR_VERSION}/{layer}",
             "title": f"UIR {UIR_VERSION} {layer} layer", "type": "object", "properties": props}
        p = out_dir / f"{layer}.schema.json"; p.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8", newline="\n"); written.append(p.name)
    vocab = {"uir_version": UIR_VERSION, "dyn-1": {"statements": DYN_STMT, "expressions": DYN_EXPR,
             "binary_ops": sorted(DYN_BINOPS), "unary_ops": sorted(DYN_UNOPS)},
             "asset_kinds": sorted(ASSET_KINDS), "asset_status": sorted(ASSET_STATUS)}
    p = out_dir / "code-dyn-1.json"; p.write_text(json.dumps(vocab, indent=1) + "\n", encoding="utf-8", newline="\n"); written.append(p.name)
    return written
