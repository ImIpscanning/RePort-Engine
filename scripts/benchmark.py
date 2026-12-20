"""Pipeline performance: wall time per phase and peak Python memory for each example, plus machine info.
`python scripts/benchmark.py [--json] [--out docs/PERFORMANCE.json]`. Tools run as subprocesses: their memory is not
included in the Python peak (reported separately as a limitation)."""
import json, os, platform, statistics, sys, tempfile, time, tracemalloc
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from report import cli, core  # noqa: E402

EXAMPLES = ["platformer", "lanes25d", "game3d", "python_game", "cpp_game", "cs_game", "js_game", "godot_2d", "unity_2d", "unreal_project"]


def bench(example, tmp):
    p = cli.init_project(Path(tmp) / example, core.REPO_ROOT / "examples" / example)
    phases = {}
    tracemalloc.start()
    for ph in core.PHASES:
        t = time.perf_counter()
        core.run_phases(p, cli.HANDLERS, [ph])
        phases[ph] = round(time.perf_counter() - t, 3)
    _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    res = p.state()["completed"]
    return {"example": example, "seconds": phases, "total_s": round(sum(phases.values()), 3), "python_peak_mib": round(peak / 2**20, 1),
            "verdict": res["test"]["result"].get("verdict"), "frames": res["test"]["result"].get("frames_compared"),
            "luau_bytes": sum(f.stat().st_size for f in (p.root / "output/luau").glob("*.luau"))}


def stats(xs):
    """median, p95 (nearest rank), min, max of a list of seconds"""
    xs = sorted(xs)
    pick = lambda q: xs[min(len(xs) - 1, max(0, -(-len(xs) * q // 100) - 1))]
    return {"median": round(statistics.median(xs), 3), "p95": round(pick(95), 3), "min": xs[0], "max": xs[-1], "n": len(xs)}


def summarize(runs):
    """runs: bench() rows of one example in order. Run 1 is cold (first in this process), the rest warm."""
    warm = runs[1:] or runs
    return {"example": runs[0]["example"], "cold_total_s": runs[0]["total_s"], "warm_total_s": stats([r["total_s"] for r in warm]),
            "phases_median_s": {ph: round(statistics.median(r["seconds"][ph] for r in warm), 3) for ph in runs[0]["seconds"]},
            "python_peak_mib_max": max(r["python_peak_mib"] for r in runs), "verdict": runs[-1]["verdict"],
            "frames": runs[-1]["frames"], "luau_bytes": runs[-1]["luau_bytes"]}


if __name__ == "__main__":
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 5
    info = {"os": platform.platform(), "cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(),
            "python": platform.python_version(), "date": time.strftime("%Y-%m-%d"), "runs_per_example": runs}
    rows = []
    for e in EXAMPLES:
        per = []
        for i in range(runs):
            with tempfile.TemporaryDirectory() as t:
                per.append(bench(e, t))
        rows.append(summarize(per))
    out = {"machine": info, "results": rows, "definitions": {"cold": "first run of the example in a fresh Python process (tool caches such as the C# helper build are kept)",
                                                             "warm": "runs 2..N in the same process", "p95": "nearest-rank over the warm runs"},
           "limitations": ["subprocess (rojo, luau-lsp, clang, luau) memory not measured",
                           "in-Studio frame time not measured by this script (see docs/V1_BENCHMARKS.md)",
                           "with few runs p95 equals the max"]}
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    if "--json" in sys.argv or "--out" in sys.argv:
        print(json.dumps(out, indent=1))
    else:
        print(f"{info['os']} | {info['cpu']} | {info['cores']} cores | Python {info['python']} | {runs} runs")
        for r in rows:
            w = r["warm_total_s"]
            print(f"{r['example']:14} cold {r['cold_total_s']:6.2f}s  warm median {w['median']:6.2f}s p95 {w['p95']:6.2f}s "
                  f"min {w['min']:6.2f}s max {w['max']:6.2f}s  peak {r['python_peak_mib_max']:5.1f} MiB  {r['verdict']}")
