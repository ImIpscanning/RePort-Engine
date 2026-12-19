"""Evidence for a C# case (V5 §8): the original program compiled by the SDK's csc and run on .NET (the reference) vs
the generated Luau under `luau`, per suite; source mutations that must be detected; statement coverage.

    python scripts/cs_evidence.py examples/cs_game [--record]

Reuses scripts/dyn_evidence.py (suites, comparison, mutations, recording) with the C# frontend plugged in.
Coverage: Roslyn rewrites a copy of the source with a counter before every statement inside a block or switch section
(report/roslyn/CsDump.cs --cover); each suite runs that copy in its own process and the hit lines are merged.
Expression-bodied members and unbraced embedded statements count with their parent line."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import dyn_evidence  # noqa: E402
from report import csfront, equivalence  # noqa: E402


def cs_coverage(src_path: Path, suites, step, accessors):
    instrumented = csfront.roslyn_dump(src_path.read_text(encoding="utf-8"), cover=True)
    executable = {int(x) for x in re.findall(r"__ReportCov\.Hit\((\d+)\)", instrumented)}
    hit = set()
    for inputs in suites:
        _, err = equivalence.run_cs_trace(src_path, {"inputs": inputs, "fields": accessors, "step": step}, source=instrumented, want_stderr=True)
        m = re.search(r"COV ([\d ]*)", err)
        if m: hit |= {int(x) for x in m[1].split()}
    return {"tool": "Roslyn statement instrumentation (report/roslyn/CsDump.cs --cover)", "lines_executable": len(executable),
            "lines_hit": len(executable & hit), "percent": round(100 * len(executable & hit) / max(1, len(executable)), 2),
            "missed_lines": sorted(executable - hit)}


def frontends():
    return {"csharp": (lambda src, name: csfront.compile_cs(src, name), equivalence.run_cs_trace, cs_coverage)}


def main(argv=None):
    dyn_evidence.frontends = frontends
    run = dyn_evidence.run

    def run_cs(case):
        out = run(case)
        s = csfront.sdk()
        src = json.loads((case / "evidence-suites.json").read_text(encoding="utf-8"))["source"]
        out["reference"] = f".NET {s['runtime']} running {src} compiled by the SDK's csc (SDK {s['sdk']})"
        return out
    dyn_evidence.run = run_cs
    return dyn_evidence.main(argv)


if __name__ == "__main__":
    sys.exit(main())
