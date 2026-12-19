"""Evidence for a Godot case (V5 §18): the ORIGINAL project run in Godot headless (reference) vs the generated Luau
game module under `luau`, per suite.

    python scripts/gd_evidence.py examples/godot_2d [--record]

Reads <case>/evidence-suites.json (same layout as scripts/dyn_evidence.py, plus "actions" and per-mutation "file").
Every mutation is applied to a scratch copy of the project (a script or a .tscn), re-converted, and must be detected
by some suite against the unmutated Godot reference. Godot has no line-coverage tool, so coverage is NOT_MEASURED.
--record writes <case>/evidence/latest.json."""
import argparse, datetime, json, shutil, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from report import cli, equivalence, godot  # noqa: E402
from case_evidence import suite_inputs  # noqa: E402


def port_module(project: Path, actions, work: Path, name: str) -> Path | None:
    res = godot.adapt(project, actions=actions)
    if res["luau"] is None: return None
    p = work / f"{name}.luau"; p.write_text(res["luau"], encoding="utf-8")
    return p


def run(case: Path):
    spec = json.loads((case / "evidence-suites.json").read_text(encoding="utf-8"))
    fields, actions = spec["accessors"], spec["actions"]
    work = Path(tempfile.mkdtemp(prefix="report-gdev-"))
    res = godot.adapt(case, actions=actions)
    if res["luau"] is None: raise SystemExit(f"project does not convert: {[d for d in res['diagnostics'] if d['level'] == 'error']}")
    mod = work / "port.luau"; mod.write_text(res["luau"], encoding="utf-8")
    suites, refs = [], {}
    for s in spec["suites"]:
        inputs = suite_inputs(s, None)
        tr = {"inputs": inputs, "fields": fields, "actions": actions}
        ref = equivalence.run_gd_trace(case / "project.godot", tr); ref["inputs"] = inputs
        refs[s["name"]] = (tr, ref)
        port = equivalence.run_luau_trace(mod, cli.luau_trace_harness(tr), timeout=600); port["inputs"] = inputs
        r = equivalence.compare(ref, port)
        last = ref["frames"][-1]
        suites.append({"name": s["name"], "purpose": s.get("purpose", ""), "frames": len(inputs), "verdict": r["verdict"],
                       "final_reference_state": last,
                       **({"first_mismatch": r.get("first_mismatch"), "mismatches": r.get("mismatches")} if r["verdict"] != "demonstrated" else {})})
    mutations = []
    for m in spec.get("mutations", []):
        mp = Path(tempfile.mkdtemp(prefix="report-gdmut-")) / "project"
        shutil.copytree(case, mp, ignore=shutil.ignore_patterns(".godot", "evidence"))
        f = mp / m["file"]; text = f.read_text(encoding="utf-8")
        if text.count(m["find"]) != 1: raise SystemExit(f"mutation {m['name']}: find text must occur exactly once in {m['file']}")
        f.write_text(text.replace(m["find"], m["replace"]), encoding="utf-8")
        mm = port_module(mp, actions, work, "mut")
        detected_by = None if mm else "conversion error"
        for name, (tr, ref) in (refs.items() if mm else []):
            try:
                port = equivalence.run_luau_trace(mm, cli.luau_trace_harness(tr), timeout=600); port["inputs"] = tr["inputs"]
                v = equivalence.compare(ref, port)["verdict"]
            except RuntimeError:
                v = "crashed"
            if v != "demonstrated": detected_by = f"{name} ({v})"; break
        mutations.append({"name": m["name"], "file": m["file"], "detected": detected_by is not None, "detected_by": detected_by})
    return {"case": case.name, "lang": "gdscript", "date": datetime.date.today().isoformat(),
            "reference": f"Godot {godot.godot_exe() and Path(godot.godot_exe()).stem} headless, --fixed-fps 60, real main loop, "
                         "original project (scratch copy)", "port": "generated Luau game module under luau CLI",
            "dimensionality": res["dimensionality"], "fields": list(fields), "suites": suites,
            "frames_total": sum(s["frames"] for s in suites), "all_demonstrated": all(s["verdict"] == "demonstrated" for s in suites),
            "mutations": mutations, "mutations_detected": f"{sum(m['detected'] for m in mutations)}/{len(mutations)}",
            "coverage": {"status": "NOT_MEASURED", "reason": "Godot ships no GDScript line-coverage tool"},
            "diagnostics": res["diagnostics"]}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("case"); ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    case = Path(a.case).resolve()
    out = run(case)
    dest = ROOT / "output" / "evidence" / case.name; dest.mkdir(parents=True, exist_ok=True)
    (dest / "evidence.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    if a.record:
        (case / "evidence").mkdir(exist_ok=True)
        (case / "evidence" / "latest.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("frames_total", "all_demonstrated", "mutations_detected")} |
                     {"suites": [(s["name"], s["verdict"]) for s in out["suites"]],
                      "undetected": [m["name"] for m in out["mutations"] if not m["detected"]]}))
    return 0 if out["all_demonstrated"] else 1


if __name__ == "__main__":
    sys.exit(main())
