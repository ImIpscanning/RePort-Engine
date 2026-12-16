"""V4 reports: inventory/coverage (§4), profile/compatibility (§9), fidelity/divergence (§19), playability (§21).

Every status is derived from something RePort actually parsed, hashed or executed; anything else stays
UNRESOLVED / NOT_TESTED with the reason. Reports are deterministic (sorted keys, no timestamps inside).
"""
import html, json, re
from pathlib import Path

from . import compiler, detect
from .core import sha256_file

ITEM_STATUSES = ["DISCOVERED", "ANALYZED", "RECONSTRUCTED", "ADAPTED", "VERIFIED", "UNRESOLVED", "UNSUPPORTED", "NOT_APPLICABLE"]
FIDELITY = ["EXACT_ON_TESTED_CASES", "WITHIN_DECLARED_TOLERANCES", "DIVERGENT", "NOT_TESTED", "UNRESOLVED"]
PLAYABILITY = ["PLAYABLE_VERIFIED", "PLAYABLE_WITH_LIMITATIONS", "PARTIALLY_PLAYABLE", "NOT_PLAYABLE", "NOT_TESTED"]
META_FILES = {"report.manifest.json": "RePort authorization/licence metadata, not game behaviour",
              "report.game.json": "RePort port configuration (trace spec, runtime kind), not game behaviour",
              "studio-playtest.json": "recorded Studio playtest evidence, not game behaviour"}
VERDICT_TO_FIDELITY = {"demonstrated": "EXACT_ON_TESTED_CASES", "approximate": "WITHIN_DECLARED_TOLERANCES",
                       "known-differences": "DIVERGENT", "incompatible": "DIVERGENT", "insufficient-evidence": "NOT_TESTED"}


def _calls(node, out):
    if isinstance(node, dict):
        if node.get("k") == "call": out.add(node["name"])
        for v in node.values(): _calls(v, out)
    elif isinstance(node, list):
        for v in node: _calls(v, out)
    return out


def provenance_comment(lines, line):
    """Evidence id and addresses from the comment block right above a reconstructed item (1-based `line`), or None."""
    i, block = (line or 0) - 2, []
    while 0 <= i and not lines[i].strip(): i -= 1
    if i < 0 or not lines[i].rstrip().endswith("*/"): return None
    while i >= 0:
        block.insert(0, lines[i])
        if "/*" in lines[i]: break
        i -= 1
    text = "\n".join(block)
    ev = re.findall(r"\bev_[0-9a-f]{8,}", text)
    addrs = sorted(set(re.findall(r"\b(?:FUN_|DAT_)?(?:0x)?(1400[0-9a-fA-F]{5})\b", text)))
    return {"evidence_id": ev[0] if ev else None, "addresses": ["0x" + a for a in addrs],
            "no_own_address": "no own address" in text} if ev or addrs else None


def inventory(source, verdict=None, entry=(), entry_file=None) -> dict:
    """One item per file, plus one per function/global of parsed C sources. verdict: the project's test verdict,
    used only to mark functions of entry_file (the source that was compiled and traced) reachable from the traced
    entry points as VERIFIED (scope: the executed traces)."""
    root = Path(source)
    items, deps, file_deps = [], {}, {}
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = f.relative_to(root).as_posix(); ext = f.suffix.lower()
        it = {"id": "file:" + rel, "kind": "file", "path": rel, "bytes": f.stat().st_size, "sha256": sha256_file(f)}
        if f.name in META_FILES:
            it.update(status="NOT_APPLICABLE", reason=META_FILES[f.name])
        elif f.name == "interface.json" and "reconstructed" in f.parts:
            it.update(status="NOT_APPLICABLE", reason="reconstruction interface (names the traced functions)")
            # gaps the reconstruction itself declares stay visible as UNRESOLVED components (V4 §5)
            for k, gap in enumerate(json.loads(f.read_text(encoding="utf-8")).get("unresolved", [])):
                items.append({"id": f"gap:{rel}:{k}", "kind": "reconstruction-gap", "path": rel, "status": "UNRESOLVED",
                              "reason": gap})
        elif f.name.endswith(".client.luau") or f.name.endswith(".server.luau"):
            it.update(status="ADAPTED", category="roblox-adaptation", reason="hand-written Roblox host layer (not recovered code)")
        elif ext in detect.LANG_EXT:
            lang = detect.LANG_EXT[ext]
            it.update(category="source", language=lang)
            it.update(status="ANALYZED") if lang in detect.TRANSFORMABLE else it.update(status="UNSUPPORTED", reason=f"no {lang} frontend")
        elif ext in detect.ASSET_EXT:
            it.update(status="ANALYZED", category="asset/" + detect.ASSET_EXT[ext], reason="hashed and classified; conversion is the assets phase")
        elif (info := detect.sniff(f)) or ext in detect.ROM_EXT or ext in detect.BINARY_EXT:
            it.update(status="ANALYZED" if info else "UNRESOLVED", category="rom" if (info or {}).get("platform") or ext in detect.ROM_EXT else "binary",
                      header=info, reason="header identified; contained code/data not analyzed by any RePort adapter yet" if info
                      else "extension suggests ROM/binary but the header was not recognized")
        elif ext in (".md", ".txt"):
            it.update(status="NOT_APPLICABLE", reason="documentation")
        else:
            it.update(status="UNRESOLVED", reason="no adapter recognizes this file type")
        items.append(it)
        if it.get("language") == "C" and ext == ".c":
            try:
                ir = compiler.parse_c(f.read_text(encoding="utf-8", errors="replace"))
            except compiler.CompileError as e:
                it.update(status="UNRESOLVED", reason=f"outside the supported C subset: {e}"); continue
            errs = [d for d in ir["diagnostics"] if d["level"] == "error"]
            # §6: code rebuilt from decompiled evidence is INFERRED until traces validate it; plain source is RECOVERED
            prov = "INFERRED" if "reconstructed" in Path(rel).parts else "RECOVERED"
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            ev_of = (lambda ln: provenance_comment(lines, ln)) if prov == "INFERRED" else (lambda ln: None)
            for g in ir["globals"]:
                items.append({"id": f"global:{rel}:{g['name']}", "kind": "global", "path": rel, "line": g.get("line"),
                              "type": g.get("type"), "status": "ADAPTED", "provenance": prov, "evidence": ev_of(g.get("line"))})
            for fn in ir["functions"]:
                calls = sorted(_calls(fn["body"], set()))
                deps[fn["name"]] = calls; file_deps.setdefault(rel, {})[fn["name"]] = calls
                fl = fn.get("provenance", {}).get("line")
                items.append({"id": f"function:{rel}:{fn['name']}", "kind": "function", "path": rel, "name": fn["name"], "line": fl,
                              "evidence": ev_of(fl),
                              "params": [p["type"] for p in fn["params"]], "returns": fn["ret"], "calls": calls,
                              "status": "UNRESOLVED" if errs else "ADAPTED", "provenance": prov,
                              "reason": "; ".join(d["msg"] for d in errs) or None})
    # functions reachable from the traced entry points inherit the trace verdict, and only within that scope
    if verdict == "demonstrated" and entry and entry_file:
        graph, seen, todo = file_deps.get(entry_file, {}), set(), list(entry)
        while todo:
            n = todo.pop()
            if n in seen or n not in graph: continue
            seen.add(n); todo += graph[n]
        for it in items:
            if it["kind"] == "function" and it["path"] == entry_file and it["name"] in seen and it["status"] == "ADAPTED":
                it.update(status="VERIFIED", validation_scope="identical outputs on the executed traces only; not a proof for all inputs")
                if it["provenance"] == "INFERRED": it["provenance"] = "VALIDATED"
    counts = {s: sum(1 for i in items if i["status"] == s) for s in ITEM_STATUSES}
    return {"items": items, "counts": counts, "dependencies": deps}


def profile(source) -> dict:
    d = detect.detect(source)
    cfg_file = Path(source) / "report.game.json"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
    unknown = "unknown (not identified from the input)"
    return {"format": {"roms": d["roms"], "binaries": d["binaries"]}, "engine": d["engine"], "languages": d["languages"],
            "dimensionality": d["dimensionality"], "assets": d["assets"], "dependencies": unknown,
            "controls": cfg.get("trace", {}).get("inputs") or unknown, "rendering": unknown, "physics": unknown,
            "audio": unknown, "timing": f"fixed step, {cfg['fps']} fps (declared)" if cfg.get("fps") else unknown,
            "external_services": unknown, "adapters": d["adapters"], "support": d["support"], "runtime": d["runtime"],
            "limitations": d["limitations"], "evidence": d["evidence"]}


def fidelity(test_result: dict | None) -> tuple[dict, dict]:
    t = test_result or {}
    logic = VERDICT_TO_FIDELITY.get(t.get("verdict"), "NOT_TESTED")
    dims = {"logic": {"status": logic, "frames_compared": t.get("frames_compared"), "mismatches": t.get("mismatches"),
                      "tolerance": t.get("tolerance"), "reference": t.get("reference")}}
    for d in ("visual", "physics", "temporal", "audio", "controls", "progression", "state_persistence"):
        dims[d] = {"status": "NOT_TESTED", "reason": "no comparison of this dimension is implemented yet"}
    dims["physics"]["note"] = "gameplay physics runs inside the ported logic, so it is covered by 'logic' on the traced frames"
    divergence = {"first_mismatch": t.get("first_mismatch"), "mismatches": t.get("mismatches"), "status": logic,
                  "notes": t.get("notes", [])}
    return dims, divergence


def write_html(path, title, data):
    body = html.escape(json.dumps(data, indent=2, sort_keys=True))
    Path(path).write_text(f"<!DOCTYPE html><meta charset=utf-8><title>{html.escape(title)}</title>"
                          f"<h1>{html.escape(title)}</h1><pre>{body}</pre>", encoding="utf-8")


def _dump(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_all(source, out_dir, test_result=None, entry=(), playtest=None, entry_file=None) -> dict:
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    inv = inventory(source, (test_result or {}).get("verdict"), entry, entry_file)
    unresolved = [i for i in inv["items"] if i["status"] in ("UNRESOLVED", "UNSUPPORTED")]
    _dump(out / "inventory.json", inv["items"])
    _dump(out / "reconstruction-coverage.json", {"counts": inv["counts"], "note": "inventory coverage is not behaviour coverage"})
    _dump(out / "unresolved-components.json", unresolved)
    _dump(out / "dependency-map.json", inv["dependencies"])
    prof = profile(source)
    _dump(out / "game-profile.json", prof)
    compat = {"support": prof["support"], "adapters": prof["adapters"], "limitations": prof["limitations"], "unresolved": len(unresolved)}
    _dump(out / "compatibility-report.json", compat); write_html(out / "compatibility-report.html", "Compatibility", compat)
    dims, div = fidelity(test_result)
    _dump(out / "fidelity-report.json", dims); write_html(out / "fidelity-report.html", "Fidelity", dims)
    _dump(out / "divergence-report.json", div)
    play = playtest or {"status": "NOT_TESTED", "reason": "no Studio playtest recorded for this project"}
    assert play["status"] in PLAYABILITY, play["status"]
    _dump(out / "playability-report.json", play); write_html(out / "playability-report.html", "Playability", play)
    return {"counts": inv["counts"], "unresolved": len(unresolved), "fidelity_logic": dims["logic"]["status"], "playability": play["status"]}
