"""Evidence for a C++ case (V5 §7): clang++-built original vs generated Luau, per suite.

    python scripts/cpp_evidence.py examples/cpp_game [--record]

Same evidence-suites.json format and procedure as scripts/dyn_evidence.py (which this reuses): every suite runs the
ORIGINAL C++ (clang++, real libc++, UB sanitizers trapping) and the generated Luau under `luau`, frame by frame;
every source mutation is recompiled and must be detected by some suite. Coverage of the original is measured with
clang source-based coverage (llvm-profdata + llvm-cov: lines, branches, functions) on the same suite inputs."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import dyn_evidence  # noqa: E402
from report import core, cppfront, equivalence  # noqa: E402


def cpp_coverage(src_path: Path, suites, step, accessors):
    tools = {t: core.which(t) for t in ("clang++", "llvm-profdata", "llvm-cov")}
    if not all(tools.values()): return {"status": "NOT_MEASURED", "reason": "clang++/llvm-profdata/llvm-cov not found"}
    with tempfile.TemporaryDirectory() as t:
        w = Path(t); exe = w / "cov.exe"
        tr = {"inputs": suites[0], "fields": accessors, "step": step}
        equivalence.build_cpp_harness(src_path, tr, exe, extra=["-fprofile-instr-generate", "-fcoverage-mapping"])
        env = dict(os.environ, LLVM_PROFILE_FILE=str(w / "cov-%p-%m.profraw"))
        for i, ins in enumerate(suites):
            r = subprocess.run([str(exe)], input=equivalence.cpp_trace_stdin({"inputs": ins}), capture_output=True, text=True,
                               env=env, timeout=600)
            if r.returncode: raise RuntimeError(f"coverage run {i} exited {r.returncode}")
        subprocess.run([tools["llvm-profdata"], "merge", "-o", str(w / "cov.profdata"), *map(str, w.glob("*.profraw"))], check=True)
        src = src_path.resolve()
        exp = json.loads(subprocess.run([tools["llvm-cov"], "export", str(exe), f"-instr-profile={w / 'cov.profdata'}"],
                                        capture_output=True, text=True, check=True).stdout)
    f = next(f for f in exp["data"][0]["files"] if Path(f["filename"]).resolve() == src)
    s = f["summary"]
    # segments: [line, col, count, has_count, is_region_entry, is_gap]; a line is missed if a counted region starts there with 0
    missed = sorted({seg[0] for seg in f.get("segments", []) if seg[3] and seg[4] and seg[2] == 0 and not seg[5]})
    never = sorted({(b[0], "true" if b[4] == 0 else "false") for b in f.get("branches", []) if b[4] == 0 or b[5] == 0})
    return {"tool": "clang -fprofile-instr-generate -fcoverage-mapping + llvm-cov export",
            "lines_percent": round(s["lines"]["percent"], 2), "branches_percent": round(s["branches"]["percent"], 2),
            "functions_percent": round(s["functions"]["percent"], 2), "percent": round(s["lines"]["percent"], 2),
            "lines": [s["lines"]["covered"], s["lines"]["count"]], "branches": [s["branches"]["covered"], s["branches"]["count"]],
            "regions_never_executed_start_lines": missed,
            "branch_outcomes_never_taken": [{"line": l, "outcome": o} for l, o in never]}


def frontends():
    out = _orig()
    out["cpp"] = (lambda src, name: cppfront.compile_cpp(src, name), equivalence.run_cpp_trace, cpp_coverage)
    return out


_orig = dyn_evidence.frontends
dyn_evidence.frontends = frontends


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("case"); ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    case = Path(a.case).resolve()
    out = dyn_evidence.run(case)
    v = subprocess.run([core.which("clang++"), "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    out["reference"] = f"{v}: original {json.loads((case / 'evidence-suites.json').read_text(encoding='utf-8'))['source']} " \
                       f"compiled with {' '.join(equivalence.CPP_FLAGS)} and run"
    out["diagnostics"] = [d for d in out["diagnostics"]]
    dest = ROOT / "output" / "evidence" / case.name; dest.mkdir(parents=True, exist_ok=True)
    (dest / "evidence.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    if a.record:
        (case / "evidence").mkdir(exist_ok=True)
        (case / "evidence" / "latest.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    cov = out["coverage"] or {}
    print(json.dumps({k: out[k] for k in ("frames_total", "all_demonstrated", "mutations_detected")} |
                     {"coverage": {k: cov.get(k) for k in ("lines_percent", "branches_percent", "functions_percent")},
                      "suites": [(s["name"], s["verdict"]) for s in out["suites"]],
                      "undetected": [m["name"] for m in out["mutations"] if not m["detected"]]}))
    return 0 if out["all_demonstrated"] else 1


if __name__ == "__main__":
    sys.exit(main())
