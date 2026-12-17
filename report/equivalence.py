"""Equivalence engine: compares a reference trace with a port trace frame by frame.
A trace is {"inputs": [...], "frames": [{"x":..,"y":..,...}, ...]} produced by actually running each side.
Verdicts (spec §23): demonstrated | approximate | known-differences | insufficient-evidence | incompatible."""
import json
import sys, subprocess
from . import core
from pathlib import Path


def compare(ref: dict | None, port: dict | None, tolerance: dict | None = None, known: set | None = None) -> dict:
    if not ref or not port or not ref.get("frames") or not port.get("frames"):
        return {"verdict": "insufficient-evidence", "reason": "a trace is missing (side not executed)"}
    if ref.get("inputs") != port.get("inputs"):
        return {"verdict": "insufficient-evidence", "reason": "traces were produced from different inputs"}
    tol, known = tolerance or {}, known or set()
    n = min(len(ref["frames"]), len(port["frames"]))
    diffs, max_err, exact = [], {}, True
    for i in range(n):
        for k, rv in ref["frames"][i].items():
            pv = port["frames"][i].get(k)
            if pv == rv: continue
            if not isinstance(rv, (int, float)) or not isinstance(pv, (int, float)):
                diffs.append({"frame": i, "field": k, "ref": rv, "port": pv}); continue
            err = abs(pv - rv); max_err[k] = max(max_err.get(k, 0), err); exact = False
            if err > tol.get(k, 0):
                diffs.append({"frame": i, "field": k, "ref": rv, "port": pv})
    if len(ref["frames"]) != len(port["frames"]):
        diffs.append({"frame": n, "field": "__length__", "ref": len(ref["frames"]), "port": len(port["frames"])})
    unknown = [d for d in diffs if d["field"] not in known]
    first = diffs[0] if diffs else None
    if not diffs: verdict = "demonstrated" if exact else "approximate"
    elif not unknown: verdict = "known-differences"
    else: verdict = "incompatible"
    return {"verdict": verdict, "frames_compared": n, "mismatches": len(diffs), "first_mismatch": first,
            "max_abs_error": max_err, "tolerance": tol}


def run_exe_trace(exe: Path, inputs, fields, timeout=60) -> dict:
    """Case A oracle: runs the user's OWN, manifest-authorized executable with one "a b c" line per frame on stdin and
    reads one line of space-separated ints per frame (same order as `fields`). No shell, no arguments, bounded time."""
    stdin = "".join(" ".join(map(str, i)) + "\n" for i in inputs)
    r = subprocess.run([str(exe)], input=stdin, capture_output=True, text=True, timeout=timeout, shell=False)
    if r.returncode != 0:
        raise RuntimeError(f"oracle exited {r.returncode}: {r.stderr[-500:]}")
    rows = [l.split() for l in r.stdout.splitlines() if l.strip()]
    return {"frames": [dict(zip(fields, map(int, row))) for row in rows]}


PY_TRACE = """
import json, runpy, sys
g = runpy.run_path(sys.argv[1], run_name="report_trace")
spec = json.load(sys.stdin)
step = g[spec.get("step", "step")]
out = []
for i in spec["inputs"]:
    step(*i)
    out.append({k: g[f]() for k, f in spec["fields"].items()})
print(json.dumps({"frames": out}))
"""


def run_python_trace(module: Path, trace: dict, timeout=120) -> dict:
    """Reference side for Python sources: runs the module under this CPython in isolated mode (-I) and records the
    trace fields after every step. Executes the source, so callers must hold 'reference-build' for input/ files."""
    spec = {"inputs": trace["inputs"], "fields": trace["fields"], "step": trace.get("step", "step")}
    r = subprocess.run([sys.executable, "-I", "-c", PY_TRACE, str(Path(module).resolve())], input=json.dumps(spec), capture_output=True,
                       text=True, timeout=timeout, cwd=str(Path(module).parent))
    if r.returncode != 0:
        raise RuntimeError(f"python reference failed: {r.stderr[-800:]}")
    return json.loads(r.stdout)


LUA_TRACE = """
local path, specfile = ...
local Game = dofile(path)
local f = assert(io.open(specfile)); local n, fields = f:read("n", "n")
local names, getters = {}, {}
for i = 1, fields do names[i] = f:read("l") if names[i] == "" then names[i] = f:read("l") end getters[i] = f:read("l") end
local step = f:read("l")
local out = {}
for _ = 1, n do
  local l, r, j = f:read("n", "n", "n")
  Game[step](l, r, j)
  local row = {}
  for i = 1, fields do row[i] = string.format('"%s":%.17g', names[i], Game[getters[i]]()) end
  out[#out + 1] = "{" .. table.concat(row, ",") .. "}"
end
f:close()
io.write('{"frames":[' .. table.concat(out, ",") .. ']}')
"""


def run_lua_trace(module: Path, trace: dict, timeout=120) -> dict:
    """Reference side for Lua sources: the pinned Lua 5.4 interpreter (tools/lua) runs the module (which must return
    its table) and records the trace fields after every step. Callers must hold 'reference-build' for input/ files."""
    lua = core.which("lua")
    if not lua:
        raise RuntimeError("lua interpreter not installed (report setup lua)")
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        h, spec = Path(t) / "harness.lua", Path(t) / "spec.txt"
        h.write_text(LUA_TRACE, encoding="utf-8")
        fields = trace["fields"]
        spec.write_text(f"{len(trace['inputs'])} {len(fields)}\n" + "".join(f"{k}\n{g}\n" for k, g in fields.items())
                        + trace.get("step", "step") + "\n" + "".join(" ".join(map(str, i)) + "\n" for i in trace["inputs"]), encoding="utf-8")
        r = subprocess.run([lua, str(h), str(Path(module).resolve()), str(spec)], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"lua reference failed: {r.stderr[-800:]}")
    return json.loads(r.stdout)


def run_luau_trace(module_path: Path, harness: str, timeout=60) -> dict | None:
    """Runs a generated module under the standalone `luau` CLI if installed; harness prints a JSON trace."""
    luau = core.which("luau")
    if not luau:
        return None
    script = module_path.parent / "__trace.luau"
    script.write_text(f"local Game = (function()\n{module_path.read_text(encoding='utf-8')}\nend)()\n{harness}", encoding="utf-8")
    try:
        r = subprocess.run([luau, str(script)], capture_output=True, text=True, timeout=timeout)
    finally:
        script.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(f"luau failed: {r.stderr[-1000:]}")
    return json.loads(r.stdout)
