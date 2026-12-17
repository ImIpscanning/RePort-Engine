"""Bounded evidence for an own-EXE case: several input suites, each compared frame by frame against the EXE (oracle)
for (A) the reconstructed C (clean-room validation) and (B) the generated Luau (translation validation), kept separate.
Optional: branch coverage of the ORIGINAL source under all suites (llvm-cov), to show what the inputs did not reach.

    python scripts/case_evidence.py examples/exe_case [--record]

Suites come from <case>/evidence-suites.json. Results are evidence for the executed inputs only, never a proof for all
inputs. --record copies the result to <case>/evidence/latest.json (with date and commit) for the docs."""
import argparse, datetime, json, os, random, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from report import cli, compiler, core, equivalence  # noqa: E402


def suite_inputs(s, scripted):
    if s.get("from_game_json"): return scripted
    if "pattern" in s: return [[l, r, j] for l, r, j, n in s["pattern"] for _ in range(n)]
    rnd = s["random"]; rng = random.Random(rnd["seed"]); pl, pr, pj = rnd["p"]
    return [[int(rng.random() < pl), int(rng.random() < pr), int(rng.random() < pj)] for _ in range(rnd["n"])]


def c_trace(src, trace, cc, work):
    (work / "h.c").write_text(cli.c_trace_harness(src, trace), encoding="utf-8")
    subprocess.run([cc, "-O0", "-o", str(work / "h.exe"), str(work / "h.c")], check=True, capture_output=True)
    return json.loads(subprocess.run([str(work / "h.exe")], capture_output=True, text=True, timeout=600).stdout)


def coverage(case, cfg, inputs_all, work):
    tools = {t: core.which(t) for t in ("clang", "llvm-profdata", "llvm-cov")}
    if not all(tools.values()): return {"status": "NOT_MEASURED", "reason": "clang/llvm-profdata/llvm-cov not found"}
    exe = work / "cov.exe"
    subprocess.run([tools["clang"], "-O0", "-fprofile-instr-generate", "-fcoverage-mapping", "-o", str(exe),
                    str(case / cfg["driver"])], check=True, capture_output=True)
    env = dict(os.environ, LLVM_PROFILE_FILE=str(work / "cov-%p.profraw"))
    for ins in inputs_all:
        subprocess.run([str(exe)], input="".join(" ".join(map(str, i)) + "\n" for i in ins), capture_output=True, text=True,
                       env=env, check=True, timeout=600)
    subprocess.run([tools["llvm-profdata"], "merge", "-o", str(work / "cov.profdata"), *map(str, work.glob("cov-*.profraw"))], check=True)
    src = (case / cfg["source"]).resolve()
    exp = json.loads(subprocess.run([tools["llvm-cov"], "export", str(exe), f"-instr-profile={work / 'cov.profdata'}", str(src)],
                                    capture_output=True, text=True, check=True).stdout)
    f = next(f for f in exp["data"][0]["files"] if Path(f["filename"]).resolve() == src)
    s = f["summary"]
    # branch records: [line, col, end_line, end_col, true_count, false_count, ...]
    missed = sorted({(b[0], "true" if b[4] == 0 else "false") for b in f.get("branches", []) if b[4] == 0 or b[5] == 0})
    return {"source": cfg["source"], "lines_percent": round(s["lines"]["percent"], 2),
            "branches_percent": round(s["branches"]["percent"], 2), "functions_percent": round(s["functions"]["percent"], 2),
            "branch_outcomes_never_taken": [{"line": l, "outcome": o} for l, o in missed]}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("case"); ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    case = Path(a.case).resolve()
    man = core.normalize_manifest(json.loads((case / "report.manifest.json").read_text(encoding="utf-8")))
    if "exe-oracle" not in man["authorized_integrations"]:
        sys.exit("the case manifest does not authorize 'exe-oracle': the EXE is not run")
    game = json.loads((case / "report.game.json").read_text(encoding="utf-8"))
    ev = json.loads((case / "evidence-suites.json").read_text(encoding="utf-8"))
    exe = (case / ev["oracle"]["path"]).resolve()
    if not exe.is_relative_to(case): sys.exit("oracle path must stay inside the case folder")
    if not exe.exists(): sys.exit(f"oracle not built: {exe} (see the case README)")
    cc = core.which("clang") or core.which("gcc")
    src = (case / game["entry"]).read_text(encoding="utf-8")
    luau_code, _ = compiler.c_to_luau(src)
    fields, step = ev["oracle"]["fields"], game["trace"].get("step", "step")
    out = {"case": case.name, "notes": ev.get("notes", []), "oracle": {"path": ev["oracle"]["path"], "sha256": core.sha256_file(exe), "fields": fields},
           "reconstruction": {"path": game["entry"], "sha256": core.sha256_file(case / game["entry"])},
           "scope": "identical outputs on these executed inputs only; not a proof for all inputs", "suites": []}
    inputs_all = []
    with tempfile.TemporaryDirectory() as t:
        work = Path(t); (work / "m.luau").write_text(luau_code, encoding="utf-8")
        for s in ev["suites"]:
            ins = suite_inputs(s, game["trace"]["inputs"]); inputs_all.append(ins)
            trace = {"inputs": ins, "fields": {k: ev["accessors"][k] for k in fields}, "step": step}
            ref = equivalence.run_exe_trace(exe, ins, fields, timeout=600); ref["inputs"] = ins
            row = {"name": s["name"], "purpose": s.get("purpose"), "frames": len(ins)}
            if cc:
                rc = c_trace(src, trace, cc, work); rc["inputs"] = ins
                r = equivalence.compare(ref, rc, {}); row["A_reconstruction_vs_exe"] = {k: r.get(k) for k in ("verdict", "mismatches", "first_mismatch")}
            else:
                row["A_reconstruction_vs_exe"] = {"verdict": "insufficient-evidence", "reason": "no C compiler"}
            port = equivalence.run_luau_trace(work / "m.luau", cli.luau_trace_harness(trace), timeout=900)
            if port is not None: port["inputs"] = ins
            r = equivalence.compare(ref, port, {}); row["B_luau_vs_exe"] = {k: r.get(k) for k in ("verdict", "mismatches", "first_mismatch")}
            distinct = {k: len({f[k] for f in ref["frames"]}) for k in fields}
            row["distinct_values_seen"] = distinct  # shows which state actually varied in this suite
            out["suites"].append(row)
            print(f"{s['name']:<22} {len(ins):>6} frames  A={row['A_reconstruction_vs_exe']['verdict']:<22} B={row['B_luau_vs_exe']['verdict']}", flush=True)
        # mutation check: a mutant no suite catches marks a constant/branch the inputs do not pin down
        out["mutations"] = []
        for mu in ev.get("mutations", []):
            if src.count(mu["find"]) != 1: sys.exit(f"mutation {mu['name']!r}: 'find' must occur exactly once")
            (work / "mut.luau").write_text(compiler.c_to_luau(src.replace(mu["find"], mu["replace"]))[0], encoding="utf-8")
            row = {"name": mu["name"], "detected": False, "detected_by": None, "first_mismatch": None}
            for suite, ins in zip(ev["suites"], inputs_all):  # first suite that tells the mutant apart from the EXE
                trace = {"inputs": ins, "fields": {k: ev["accessors"][k] for k in fields}, "step": step}
                ref = equivalence.run_exe_trace(exe, ins, fields, timeout=600); ref["inputs"] = ins
                port = equivalence.run_luau_trace(work / "mut.luau", cli.luau_trace_harness(trace), timeout=900); port["inputs"] = ins
                r = equivalence.compare(ref, port, {})
                if r["verdict"] != "demonstrated":
                    row.update(detected=True, detected_by=suite["name"], first_mismatch=r.get("first_mismatch")); break
            out["mutations"].append(row)
            print(f"mutation {mu['name']:<40} {'detected by ' + row['detected_by'] if row['detected'] else 'NOT DETECTED by any suite'}", flush=True)
        if ev.get("coverage") and "reference-build" in man["authorized_integrations"]:
            out["original_source_coverage"] = coverage(case, ev["coverage"], inputs_all, work)
        else:
            out["original_source_coverage"] = {"status": "NOT_MEASURED", "reason": "needs 'reference-build' and a coverage block"}
    cov = out["original_source_coverage"]
    if "branches_percent" in cov:
        print(f"coverage of {cov['source']}: lines {cov['lines_percent']}%, branches {cov['branches_percent']}%, "
              f"{len(cov['branch_outcomes_never_taken'])} branch outcomes never taken")
    dst = Path("output/evidence") / case.name; dst.mkdir(parents=True, exist_ok=True)
    (dst / "evidence.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    if a.record:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        out.update(recorded=datetime.date.today().isoformat(), built_from_commit=commit, uncommitted_changes_possible=True)
        (case / "evidence").mkdir(exist_ok=True)
        (case / "evidence" / "latest.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    ok = all(r["A_reconstruction_vs_exe"]["verdict"] == "demonstrated" and r["B_luau_vs_exe"]["verdict"] == "demonstrated" for r in out["suites"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
