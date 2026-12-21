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
    out.append({k: (lambda v: int(v) if isinstance(v, bool) else v)(g[f]()) for k, f in spec["fields"].items()})  # bools as 1/0, like the other sides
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
local f = assert(io.open(specfile)); local n, fields, width = f:read("n", "n", "n")
local function num(v) if v == true then return 1 elseif v == false or v == nil then return 0 end return v end  -- getters may return booleans
local names, getters = {}, {}
for i = 1, fields do names[i] = f:read("l") if names[i] == "" then names[i] = f:read("l") end getters[i] = f:read("l") end
local step = f:read("l")
local out = {}
for _ = 1, n do
  local args = {}
  for k = 1, width do args[k] = f:read("n") end  -- as many inputs per step as the trace has
  Game[step](table.unpack(args, 1, width))
  local row = {}
  for i = 1, fields do row[i] = string.format('"%s":%.17g', names[i], num((Game[getters[i]]()))) end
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
        spec.write_text(f"{len(trace['inputs'])} {len(fields)} {len(trace['inputs'][0]) if trace['inputs'] else 0}\n" + "".join(f"{k}\n{g}\n" for k, g in fields.items())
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
        # relative name + cwd: luau opens argv paths in the ANSI code page on Windows, so non-ASCII folders fail
        r = subprocess.run([luau, script.name], cwd=script.parent, capture_output=True, text=True, timeout=timeout)
    finally:
        script.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(f"luau failed: {r.stderr[-1000:]}")
    return json.loads(r.stdout)


CPP_FLAGS = ["-std=c++17", "-O0", *(["-static"] if sys.platform == "win32" else []), "-ffp-contract=off",  # macOS has no static crt0
             # undefined behaviour the Luau port does not emulate traps here instead of silently diverging
             "-fsanitize=signed-integer-overflow,integer-divide-by-zero,float-cast-overflow", "-fsanitize-trap=all",
             "-D_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_FAST"]  # libc++: out-of-range operator[] traps


def cpp_trace_harness(module: Path, trace: dict) -> str:
    """A main() that #includes the game source unchanged, reads `n` then n input rows from stdin, calls the step
    function and prints the trace fields after every step as JSON."""
    k = len(trace["inputs"][0]) if trace["inputs"] else 0
    fmt = ",".join(f'\\"{name}\\":%.17g' for name in trace["fields"])
    vals = ", ".join(f"(double)({g}())" for g in trace["fields"].values())
    args = ", ".join(f"a[{j}]" for j in range(k))
    src = str(Path(module).resolve()).replace("\\", "/")
    return (f'#include "{src}"\n#include <cstdio>\nint main() {{\n  int n = 0;\n  if (std::scanf("%d", &n) != 1) return 2;\n'
            f'  std::printf("{{\\"frames\\":[");\n  for (int f = 0; f < n; ++f) {{\n    int a[{max(k, 1)}] = {{0}};\n'
            f'    for (int j = 0; j < {k}; ++j) if (std::scanf("%d", &a[j]) != 1) return 3;\n    {trace.get("step", "step")}({args});\n'
            f'    std::printf("%s{{{fmt}}}", f ? "," : "", {vals});\n  }}\n  std::printf("]}}\\n");\n  return 0;\n}}\n')


def cpp_trace_stdin(trace: dict) -> str:
    return f"{len(trace['inputs'])}\n" + "".join(" ".join(map(str, i)) + "\n" for i in trace["inputs"])


def build_cpp_harness(module: Path, trace: dict, exe: Path, extra=(), timeout=300):
    cxx = core.which("clang++")
    if not cxx:
        raise RuntimeError("clang++ not installed (tools/llvm-mingw)")
    h = Path(exe).with_suffix(".harness.cpp")
    h.write_text(cpp_trace_harness(module, trace), encoding="utf-8")
    r = subprocess.run([cxx, *CPP_FLAGS, *extra, "-o", str(exe), str(h)], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"c++ reference does not compile: {r.stderr[-1500:]}")
    return exe


def run_cpp_trace(module: Path, trace: dict, timeout=300) -> dict:
    """Reference side for C++ sources: clang++ compiles the ORIGINAL source (real libc++ headers, UB sanitizers
    trapping) into a trace harness and runs it. Executes the source, so callers must hold 'reference-build' for input/."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        exe = build_cpp_harness(module, trace, Path(t) / "ref.exe")
        r = subprocess.run([str(exe)], input=cpp_trace_stdin(trace), capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"c++ reference exited {r.returncode} (a trap means undefined behaviour: signed overflow, "
                           f"division by zero, out-of-range index): {r.stderr[-500:]}")
    return json.loads(r.stdout)


JS_HARNESS = r"""
const fs = require("fs"), path = require("path"), os = require("os"), url = require("url");
const [file, lang, tsdir, action] = process.argv.slice(2);
(async () => {
  let src = fs.readFileSync(file, "utf8");
  if (lang === "ts") {
    const ts = require(tsdir);
    src = ts.transpileModule(src, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText;
  }
  if (action === "transpile") { process.stdout.write(src); return; }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "report-js-"));
  const m = path.join(tmp, "module.mjs");
  fs.writeFileSync(m, src);
  try {
    const mod = await import(url.pathToFileURL(m).href);
    if (action === "run") return;
    const spec = JSON.parse(fs.readFileSync(0, "utf8"));
    const step = mod[spec.step], out = [];
    for (const i of spec.inputs) {
      step(...i);
      const row = {};
      for (const [k, f] of Object.entries(spec.fields)) row[k] = mod[f]();
      out.push(row);
    }
    process.stdout.write(JSON.stringify({ frames: out }));
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
})().catch((e) => { console.error((e && e.stack) || String(e)); process.exit(1); });
"""


def run_node_module(module: Path, lang: str, action: str, stdin: str = "", timeout=300, env=None):
    """Runs a JS/TS source file under the pinned node (TS is first transpiled by the official compiler, ES2022/ESM).
    action: trace (stdin = JSON spec, stdout = trace), run (top-level code only) or transpile (stdout = emitted JS).
    Executes the source: callers must hold 'reference-build' for input/ files."""
    import tempfile
    node = core.which("node")
    if not node:
        raise RuntimeError("node not installed (tools/node; see tools.lock.json)")
    tsdir = core.TOOLS_ROOT / "typescript" / "node_modules" / "typescript"
    with tempfile.TemporaryDirectory() as t:
        h = Path(t) / "harness.cjs"
        h.write_text(JS_HARNESS, encoding="utf-8")
        r = subprocess.run([node, str(h), str(Path(module).resolve()), lang, str(tsdir), action], input=stdin.encode("utf-8"),
                           capture_output=True, timeout=timeout, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"node reference failed: {r.stderr.decode('utf-8', 'replace')[-800:]}")
    return r.stdout.decode("utf-8")


def run_js_trace(module: Path, trace: dict, timeout=300) -> dict:
    """Reference side for JavaScript sources: node imports the file as an ES module and records the trace fields
    after every step(...) call."""
    spec = {"inputs": trace["inputs"], "fields": trace["fields"], "step": trace.get("step", "step")}
    return json.loads(run_node_module(module, "js", "trace", json.dumps(spec), timeout))


def run_ts_trace(module: Path, trace: dict, timeout=300) -> dict:
    """Reference side for TypeScript sources: TypeScript's transpileModule (types erased, ES2022) then node, as for JS."""
    spec = {"inputs": trace["inputs"], "fields": trace["fields"], "step": trace.get("step", "step")}
    return json.loads(run_node_module(module, "ts", "trace", json.dumps(spec), timeout))


CS_TRACE = r"""using System; using System.Globalization; using System.Linq; using System.Reflection; using System.Text;
static class __ReportTrace {
    static MethodInfo Find(string name) {
        var ms = typeof(__ReportTrace).Assembly.GetTypes()
            .Where(t => t != typeof(__ReportTrace) && t.IsAbstract && t.IsSealed && !t.Name.StartsWith("__"))
            .SelectMany(t => t.GetMethods(BindingFlags.Public | BindingFlags.Static | BindingFlags.DeclaredOnly))
            .Where(m => m.Name == name).ToList();
        if (ms.Count != 1) throw new Exception("export " + name + ": " + ms.Count + " public static methods in static classes");
        return ms[0];
    }
    static int Main() {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture; CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var lines = Console.In.ReadToEnd().Replace("\r", "").Split('\n');
        var step = Find(lines[0]); int nf = int.Parse(lines[1]);
        var names = new string[nf]; var getters = new MethodInfo[nf];
        for (int i = 0; i < nf; i++) { var p = lines[2 + i].Split(' '); names[i] = p[0]; getters[i] = Find(p[1]); }
        var ps = step.GetParameters();
        var sb = new StringBuilder("{\"frames\":[");
        bool first = true;
        for (int li = 2 + nf; li < lines.Length; li++) {
            if (lines[li].Trim() == "") continue;
            var v = lines[li].Split(' ');
            var args = new object[ps.Length];
            for (int i = 0; i < ps.Length; i++) args[i] = Convert.ChangeType(int.Parse(v[i]), ps[i].ParameterType);
            step.Invoke(null, args);
            sb.Append(first ? "{" : ",{"); first = false;
            for (int i = 0; i < nf; i++) {
                object r = getters[i].Invoke(null, null);
                double d = r is bool b ? (b ? 1 : 0) : Convert.ToDouble(r, CultureInfo.InvariantCulture);
                sb.Append((i > 0 ? "," : "") + "\"" + names[i] + "\":" + d.ToString("R", CultureInfo.InvariantCulture));
            }
            sb.Append("}");
        }
        sb.Append("]}");
        Console.Out.Write(sb.ToString());
        var cov = typeof(__ReportTrace).Assembly.GetType("__ReportCov");
        if (cov != null) Console.Error.Write("COV " + string.Join(" ", (System.Collections.Generic.IEnumerable<int>)cov.GetField("Lines").GetValue(null)));
        return 0;
    }
}
"""


def run_cs_trace(module: Path, trace: dict, timeout=300, source: str | None = None, want_stderr=False):
    """Reference side for C# sources: the SDK's csc compiles the module with a small trace harness (exports are the
    public static methods of static classes, found by name) and the pinned .NET runtime runs it with the invariant
    culture. Executes the source, so callers must hold 'reference-build' for input/ files. `source` overrides the
    file text (coverage instrumentation)."""
    from . import csfront
    if not csfront.sdk(): raise RuntimeError("dotnet SDK not installed (tools/dotnet)")
    src = source if source is not None else Path(module).read_text(encoding="utf-8")
    dll = csfront.build_cached({"game.cs": src, "report_trace.cs": CS_TRACE}, "__ReportTrace")
    fields = trace["fields"]
    spec = trace.get("step", "step") + "\n" + f"{len(fields)}\n" + "".join(f"{k} {g}\n" for k, g in fields.items()) + \
        "".join(" ".join(map(str, i)) + "\n" for i in trace["inputs"])
    r = subprocess.run([csfront.sdk()["dotnet"], str(dll)], input=spec, capture_output=True, text=True, timeout=timeout, env=csfront.dotnet_env())
    if r.returncode != 0: raise RuntimeError(f"C# reference failed: {r.stderr[-1500:]}")
    out = json.loads(r.stdout)
    return (out, r.stderr) if want_stderr else out


def run_gd_trace(module: Path, trace: dict, timeout=900) -> dict:
    """Reference side for GDScript (report/godot.py runs Godot headless on a scratch copy; user data redirected).
    module = a .gd file: script mode, one instance added to the tree, then step(...) and the field getters are its
    methods. module = project.godot or a folder: scene mode, the main scene (or trace["scene"]) runs in Godot's real
    60 fps main loop; trace["actions"] are pressed per input column before each frame and the fields are methods of
    the scene's root script. Executes the source, so callers must hold 'reference-build' for input/ files."""
    from . import godot
    module = Path(module)
    if module.suffix == ".gd":
        proj = godot.find_project(module.parent)
        spec = {"mode": "script", "step": trace.get("step", "step"), "fields": trace["fields"], "inputs": trace["inputs"]}
        if proj:
            spec["script"] = "res://" + module.resolve().relative_to(proj).as_posix()
            out = godot.run_headless(proj, spec, timeout=timeout)
        else:
            spec["script"] = "res://" + module.name
            out = godot.run_headless(None, spec, {module.name: module.read_text(encoding="utf-8")}, timeout=timeout)
    else:
        proj = module if module.is_dir() else module.parent
        scene = trace.get("scene") or godot.load_project(proj)["main_scene"]
        spec = {"mode": "scene", "scene": scene, "actions": trace["actions"], "fields": trace["fields"], "inputs": trace["inputs"]}
        out = godot.run_headless(proj, spec, timeout=timeout)
    return {"frames": out["frames"]}
