"""Pipeline performance: wall time per phase and peak Python memory for each example, plus machine info.
`python scripts/benchmark.py [--json] [--out docs/PERFORMANCE.json]`. Tools run as subprocesses: their memory is not
included in the Python peak (reported separately as a limitation)."""
import json, os, platform, sys, tempfile, time, tracemalloc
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


if __name__ == "__main__":
    info = {"os": platform.platform(), "cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(),
            "python": platform.python_version(), "date": time.strftime("%Y-%m-%d")}
    with tempfile.TemporaryDirectory() as t:
        rows = [bench(e, t) for e in EXAMPLES]
    out = {"machine": info, "results": rows, "limitations": ["subprocess (rojo, luau-lsp, clang, luau) memory not measured",
                                                              "in-Studio frame time not measured (needs Studio)"]}
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    if "--json" in sys.argv or "--out" in sys.argv:
        print(json.dumps(out, indent=1))
    else:
        print(f"{info['os']} | {info['cpu']} | {info['cores']} cores | Python {info['python']}")
        for r in rows:
            print(f"{r['example']:11} total {r['total_s']:6.2f}s  peak {r['python_peak_mib']:5.1f} MiB  {r['verdict']} ({r['frames']} frames)  "
                  + " ".join(f"{k}={v}" for k, v in r["seconds"].items()))
