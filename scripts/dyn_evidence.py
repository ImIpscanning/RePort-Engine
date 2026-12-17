"""Evidence for a dynamic-language case (V5 §6/§9): reference interpreter vs generated Luau, per suite.

    python scripts/dyn_evidence.py examples/python_game [--record]

Reads <case>/evidence-suites.json:
    {"lang": "python", "source": "game.py", "accessors": {field: fn}, "step": "step",
     "suites": [{name, purpose, pattern|random}], "mutations": [{name, find, replace}]}
For every suite: run the source under its own interpreter (the reference) and the generated Luau under `luau`, compare
frame by frame. Every mutation is applied to the SOURCE, recompiled, and must be detected by some suite. Line coverage
of the source is measured on the reference side with the same inputs. --record writes <case>/evidence/latest.json."""
import argparse, datetime, json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from report import cli, equivalence  # noqa: E402
from case_evidence import suite_inputs  # noqa: E402


def frontends():
    from report import pyfront
    out = {"python": (lambda src, name: pyfront.compile_python(src, name), equivalence.run_python_trace, python_coverage)}
    try:
        from report import luafront
        out["lua"] = (lambda src, name: luafront.compile_lua(src, name), equivalence.run_lua_trace, lua_coverage)
    except ImportError:
        pass
    return out


def python_coverage(src_path: Path, suites, step, accessors):
    """Executed / executable lines of the source with the stdlib tracer (same process, own example code only).
    Each suite runs in a fresh module instance, exactly as in the comparison."""
    import runpy, sys as _s, types
    code = compile(src_path.read_text(encoding="utf-8"), str(src_path), "exec")
    executable = set()
    def walk(co):
        executable.update(l for _, _, l in co.co_lines() if l)
        for c in co.co_consts:
            if isinstance(c, types.CodeType): walk(c)
    walk(code)
    hit = set(); target = str(src_path.resolve())
    def tracer(frame, event, arg):
        if frame.f_code.co_filename == target:
            if event == "line": hit.add(frame.f_lineno)
            return tracer
        return None
    _s.settrace(tracer)
    try:
        for inputs in suites:
            g = runpy.run_path(target, run_name="report_cov")
            for i in inputs:
                g[step](*i)
                for f in accessors.values(): g[f]()
    finally:
        _s.settrace(None)
    lines = src_path.read_text(encoding="utf-8").splitlines()
    executable = {l for l in executable if l <= len(lines) and lines[l - 1].strip() and not lines[l - 1].strip().startswith(("\"\"\"", "#"))}
    missed = sorted(executable - hit)
    return {"tool": "python sys.settrace", "lines_executable": len(executable), "lines_hit": len(executable & hit),
            "percent": round(100 * len(executable & hit) / max(1, len(executable)), 2), "missed_lines": missed}


LUA_COV = r"""
local path, specfile = ...
local hit, src = {}, "@" .. path
local f = assert(io.open(specfile))
local nsuites, step = f:read("n", "l")
step = f:read("l")
local getters = {}
for g in f:read("l"):gmatch("%S+") do getters[#getters + 1] = g end
local function hook(_, line) if debug.getinfo(2, "S").source == src then hit[line] = true end end
debug.sethook(hook, "l")
-- hooks are per coroutine: install the same line hook in every coroutine the game creates
local cocreate = coroutine.create
coroutine.create = function(fn) local co = cocreate(fn) debug.sethook(co, hook, "l") return co end
coroutine.wrap = function(fn)
  local co = coroutine.create(fn)
  return function(...)
    local r = table.pack(coroutine.resume(co, ...))
    if not r[1] then error(r[2], 2) end
    return table.unpack(r, 2, r.n)
  end
end
for _ = 1, nsuites do
  local Game = dofile(path)
  local n = f:read("n")
  for _ = 1, n do
    local l, r, j = f:read("n", "n", "n")
    Game[step](l, r, j)
    for _, g in ipairs(getters) do Game[g]() end
  end
end
debug.sethook()
local out = {}
for l in pairs(hit) do out[#out + 1] = l end
table.sort(out)
io.write(table.concat(out, " "))
"""


def lua_coverage(src_path: Path, suites, step, accessors):
    """Executable lines from `luac -l -l -p` (the compiler's own line info); hit lines from a debug.sethook line hook.
    Each suite runs in a fresh module instance (dofile), exactly as in the comparison."""
    import re, subprocess
    from report import core
    luac, lua = core.which("luac"), core.which("lua")
    if not (luac and lua): return None
    path = str(src_path.resolve())
    listing = subprocess.run([luac, "-l", "-l", "-p", path], capture_output=True, text=True, check=True).stdout
    executable = {int(m) for m in re.findall(r"^\s*\d+\s+\[(\d+)\]", listing, re.M)}
    with tempfile.TemporaryDirectory() as t:
        h, spec = Path(t) / "cov.lua", Path(t) / "spec.txt"
        h.write_text(LUA_COV, encoding="utf-8")
        body = f"{len(suites)}\n{step}\n" + " ".join(accessors.values()) + "\n"
        for inputs in suites: body += f"{len(inputs)}\n" + "".join(" ".join(map(str, i)) + "\n" for i in inputs)
        spec.write_text(body, encoding="utf-8")
        r = subprocess.run([lua, str(h), path, str(spec)], capture_output=True, text=True, timeout=900)
    if r.returncode: raise RuntimeError(r.stderr[-500:])
    hit = {int(x) for x in r.stdout.split()}
    return {"tool": "luac -l (executable lines) + debug.sethook", "lines_executable": len(executable), "lines_hit": len(executable & hit),
            "percent": round(100 * len(executable & hit) / max(1, len(executable)), 2), "missed_lines": sorted(executable - hit)}


def run(case: Path):
    spec = json.loads((case / "evidence-suites.json").read_text(encoding="utf-8"))
    compile_fn, ref_fn, cov_fn = frontends()[spec["lang"]]
    src_path = case / spec["source"]; src = src_path.read_text(encoding="utf-8")
    code, _, diags = compile_fn(src, src_path.stem)
    if code is None: raise SystemExit(f"source does not compile: {[d for d in diags if d['level'] == 'error']}")
    work = Path(tempfile.mkdtemp(prefix="report-dyn-"))
    mod = work / "port.luau"; mod.write_text(code, encoding="utf-8")
    fields, step = spec["accessors"], spec.get("step", "step")
    suites, refs, all_inputs = [], {}, []
    for s in spec["suites"]:
        inputs = suite_inputs(s, None); all_inputs.append(inputs)
        tr = {"inputs": inputs, "fields": fields, "step": step}
        ref = ref_fn(src_path, tr); refs[s["name"]] = (tr, ref)
        port = equivalence.run_luau_trace(mod, cli.luau_trace_harness(tr), timeout=300)
        r = equivalence.compare(ref, port)
        suites.append({"name": s["name"], "purpose": s.get("purpose", ""), "frames": len(inputs), "verdict": r["verdict"],
                       **({"first_mismatch": r.get("first_mismatch"), "mismatches": r.get("mismatches")} if r["verdict"] != "demonstrated" else {})})
    mutations = []
    for m in spec.get("mutations", []):
        if src.count(m["find"]) != 1: raise SystemExit(f"mutation {m['name']}: find text must occur exactly once")
        mcode, _, _ = compile_fn(src.replace(m["find"], m["replace"]), src_path.stem)
        mm = work / "mut.luau"; mm.write_text(mcode, encoding="utf-8")
        detected_by = None
        for name, (tr, ref) in refs.items():
            try:
                port = equivalence.run_luau_trace(mm, cli.luau_trace_harness(tr), timeout=300)
                v = equivalence.compare(ref, port)["verdict"]
            except RuntimeError:
                v = "crashed"
            if v != "demonstrated": detected_by = f"{name} ({v})"; break
        mutations.append({"name": m["name"], "detected": detected_by is not None, "detected_by": detected_by})
    out = {"case": case.name, "lang": spec["lang"], "date": datetime.date.today().isoformat(),
           "reference": f"{spec['lang']} interpreter running {spec['source']}", "port": "generated Luau under luau CLI",
           "fields": list(fields), "suites": suites, "frames_total": sum(s["frames"] for s in suites),
           "all_demonstrated": all(s["verdict"] == "demonstrated" for s in suites),
           "mutations": mutations, "mutations_detected": f"{sum(m['detected'] for m in mutations)}/{len(mutations)}",
           "coverage": cov_fn(src_path, all_inputs, step, fields) if cov_fn else None,
           "diagnostics": diags}
    return out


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
                     {"coverage": out["coverage"] and out["coverage"]["percent"], "suites": [(s["name"], s["verdict"]) for s in out["suites"]]}))
    return 0 if out["all_demonstrated"] else 1


if __name__ == "__main__":
    sys.exit(main())
