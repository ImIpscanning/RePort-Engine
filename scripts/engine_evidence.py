"""Evidence for an engine-project case (V5 §16/§17): reference vs generated Luau per suite, plus source mutations.

    python scripts/engine_evidence.py examples/unity_2d [--record]

<case>/evidence-suites.json:
    {"engine": "unity"|"unreal", "suites": [{name, purpose, pattern|random|from_game_json}],
     "mutations": [{name, file, find, replace}]}
Unity:  reference = original scripts + RePort's UnityEngine shim + reflection driver on .NET (csc); port = csfront Luau.
Unreal: reference = the combined translation unit (RePort's engine stub + pre-passed sources + driver) built by clang++;
        port = cppfront Luau.
Both references run RePort's shim/stub, not the engines: this verifies the transformation, not Unity/Unreal behaviour.
Each mutation edits one project source file (found exactly once), is rebuilt and must be detected by some suite.
Coverage is not measured for engine cases (NOT_MEASURED)."""
import argparse, datetime, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from report import equivalence, unity, unreal  # noqa: E402
from case_evidence import suite_inputs  # noqa: E402


def run(case: Path):
    spec = json.loads((case / "evidence-suites.json").read_text(encoding="utf-8"))
    cfg = json.loads((case / "report.game.json").read_text(encoding="utf-8"))
    mod = {"unity": unity, "unreal": unreal}[spec["engine"]]
    built = mod.build(case, cfg)
    if not built["code"]:
        raise SystemExit(f"does not build: {[d for d in built['diagnostics'] if d['level'] == 'error'][:5]}")
    suites, refs = [], {}
    for s in spec["suites"]:
        inputs = suite_inputs(s, cfg["trace"]["inputs"])
        ref = mod.reference_trace(case, cfg, inputs, built=built)
        r = equivalence.compare(ref, mod.port_trace(built["code"], cfg, inputs))
        refs[s["name"]] = (inputs, ref)
        suites.append({"name": s["name"], "purpose": s.get("purpose", ""), "frames": len(inputs), "verdict": r["verdict"],
                       **({"first_mismatch": r.get("first_mismatch"), "mismatches": r.get("mismatches")} if r["verdict"] != "demonstrated" else {})})
    mutations = []
    for m in spec.get("mutations", []):
        text = (case / m["file"]).read_text(encoding="utf-8-sig")
        if text.count(m["find"]) != 1: raise SystemExit(f"mutation {m['name']}: find text must occur exactly once in {m['file']}")
        mb = mod.build(case, cfg, {m["file"]: text.replace(m["find"], m["replace"])})
        detected_by = None if mb["code"] else "build (rejected)"
        for name, (inputs, ref) in refs.items():
            if detected_by: break
            try:
                v = equivalence.compare(ref, mod.port_trace(mb["code"], cfg, inputs))["verdict"]
            except RuntimeError:
                v = "crashed"
            if v != "demonstrated": detected_by = f"{name} ({v})"
        mutations.append({"name": m["name"], "file": m["file"], "detected": detected_by is not None, "detected_by": detected_by})
    if spec["engine"] == "unity":
        from report import csfront
        s = csfront.sdk(); reference = f".NET {s['runtime']} (SDK {s['sdk']}): original scripts + RePort UnityEngine shim + reflection driver"
    else:
        import subprocess
        from report import core
        v = subprocess.run([core.which("clang++"), "--version"], capture_output=True, text=True).stdout.splitlines()[0]
        reference = f"{v}: RePort Unreal stub + pre-passed sources + driver, flags {' '.join(equivalence.CPP_FLAGS)}"
    return {"case": case.name, "engine": spec["engine"], "date": datetime.date.today().isoformat(), "reference": reference,
            "reference_scope": "RePort's shim/stub semantics, not the real engine (verifies the transformation only)",
            "port": "generated Luau under luau CLI", "fields": list(cfg["trace"]["probes"]), "suites": suites,
            "frames_total": sum(s["frames"] for s in suites), "all_demonstrated": all(s["verdict"] == "demonstrated" for s in suites),
            "mutations": mutations, "mutations_detected": f"{sum(m['detected'] for m in mutations)}/{len(mutations)}",
            "coverage": {"status": "NOT_MEASURED"},
            "diagnostics": [d for d in built["diagnostics"] if d["level"] != "info"]}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("case"); ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    case = Path(a.case).resolve()
    out = run(case)
    dest = ROOT / "output" / "evidence" / case.name; dest.mkdir(parents=True, exist_ok=True)
    (dest / "evidence.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    if a.record:
        import subprocess
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        out.update(built_from_commit=commit, uncommitted_changes_possible=True)
        (case / "evidence").mkdir(exist_ok=True)
        (case / "evidence" / "latest.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("frames_total", "all_demonstrated", "mutations_detected")} |
                     {"suites": [(s["name"], s["verdict"]) for s in out["suites"]],
                      "undetected": [m["name"] for m in out["mutations"] if not m["detected"]]}))
    return 0 if out["all_demonstrated"] else 1


if __name__ == "__main__":
    sys.exit(main())
