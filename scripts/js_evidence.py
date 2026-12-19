"""Evidence for the JavaScript/TypeScript cases (V5 §10-11): node (reference) vs generated Luau, per suite.

    python scripts/js_evidence.py examples/js_game [--record]
    python scripts/js_evidence.py examples/ts_game [--record]

Reuses scripts/dyn_evidence.py (suites, comparison, source mutations, recording): this file only plugs in the JS/TS
frontends, node as the reference and V8 block coverage (NODE_V8_COVERAGE) measured on the reference side."""
import json, os, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import dyn_evidence  # noqa: E402
from case_evidence import suite_inputs  # noqa: E402
from report import core, equivalence, jsfront  # noqa: E402

CODE_LINE_SKIP = ("//", "/*", "*", "}", "{", ")", "]")


def node_coverage(lang):
    """Line coverage from V8 block coverage: a line counts as hit when the innermost covered range containing its first
    non-blank character ran at least once. For TypeScript the lines are those of the transpiled JS (labelled)."""
    def cov(src_path: Path, suites, step, accessors):
        text = src_path.read_text(encoding="utf-8") if lang == "js" else equivalence.run_node_module(src_path, "ts", "transpile")
        hit_offsets = set()
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, NODE_V8_COVERAGE=d)
            for inputs in suites:
                spec = {"inputs": inputs, "fields": accessors, "step": step}
                equivalence.run_node_module(src_path, lang, "trace", json.dumps(spec), env=env)
            for f in Path(d).glob("*.json"):
                for script in json.loads(f.read_text(encoding="utf-8")).get("result", []):
                    if not script["url"].endswith("/module.mjs"): continue
                    count = [0] * (len(text) + 1)
                    ranges = sorted((r for fn in script["functions"] for r in fn["ranges"]),
                                    key=lambda r: (-(r["endOffset"] - r["startOffset"])))
                    for r in ranges:  # outer ranges first, nested ranges override
                        for i in range(r["startOffset"], min(r["endOffset"], len(text))): count[i] = r["count"]
                    hit_offsets.update(i for i, c in enumerate(count) if c > 0)
        executable, hit, off = set(), set(), 0
        for n, line in enumerate(text.splitlines(keepends=True), 1):
            s = line.strip()
            if s and not s.startswith(CODE_LINE_SKIP) and not s.startswith(("export {", "import ")):
                executable.add(n)
                if off + (len(line) - len(line.lstrip())) in hit_offsets: hit.add(n)
            off += len(line)
        return {"tool": "node V8 block coverage (NODE_V8_COVERAGE)" + (" on the TypeScript-transpiled JS" if lang == "ts" else ""),
                "lines_executable": len(executable), "lines_hit": len(hit),
                "percent": round(100 * len(hit) / max(1, len(executable)), 2), "missed_lines": sorted(executable - hit)}
    return cov


def frontends():
    return {"javascript": (lambda src, name: jsfront.compile_js(src, name), equivalence.run_js_trace, node_coverage("js")),
            "typescript": (lambda src, name: jsfront.compile_ts(src, name), equivalence.run_ts_trace, node_coverage("ts"))}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    case = Path([a for a in argv if not a.startswith("-")][0]).resolve()
    scripted = json.loads((case / "report.game.json").read_text(encoding="utf-8"))["trace"]["inputs"]
    dyn_evidence.frontends = frontends
    dyn_evidence.suite_inputs = lambda s, _: suite_inputs(s, scripted)  # `from_game_json` suites use the case's own route
    node = core.which("node")
    import subprocess
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip() if node else "?"
    real_run = dyn_evidence.run
    def run(c):
        out = real_run(c)
        spec = json.loads((c / "evidence-suites.json").read_text(encoding="utf-8"))
        out["reference"] = f"node {version} running {spec['source']}" + (" (transpiled by TypeScript 5.9.3 transpileModule, ES2022)" if spec["lang"] == "typescript" else "")
        out["notes"] = spec.get("notes", [])
        return out
    dyn_evidence.run = run
    return dyn_evidence.main(argv)


if __name__ == "__main__":
    sys.exit(main())
