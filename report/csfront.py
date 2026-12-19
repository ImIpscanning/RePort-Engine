"""C# frontend (V5 §8): Roslyn syntax + semantic model -> UIR dyn-1 -> Luau.

Roslyn (shipped inside the pinned .NET SDK, tools/dotnet) parses and binds the source; report/roslyn/CsDump.cs prints
the tree as JSON with types, conversions, resolved symbols (overloads included) and constant values. This module
lowers that tree. The subset and every semantic decision are in docs/subsets/csharp.md; anything outside it is an
error diagnostic with a line number, never a silent approximation."""
import hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
from . import core

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "output" / "csharp"  # gitignored: helper build, dotnet home
HELPER_SRC = Path(__file__).parent / "roslyn" / "CsDump.cs"


# ---------------------------------------------------------------- .NET SDK plumbing (no NuGet, no downloads)
def dotnet_env():
    env = dict(os.environ)
    env.update(DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
               DOTNET_CLI_HOME=str(CACHE / "home"), NUGET_PACKAGES=str(CACHE / "nuget"), DOTNET_ROLL_FORWARD="Major")
    return env


def sdk():
    """Paths inside the installed SDK: dotnet, csc.dll, reference assemblies, Roslyn DLLs, runtime version."""
    dn = core.which("dotnet")
    if not dn: return None
    base = Path(dn).resolve().parent
    def newest(pattern):
        c = sorted(base.glob(pattern), key=lambda p: [int(x) if x.isdigit() else 0 for x in p.parts[-1].split(".")] if p.parts[-1][0].isdigit() else [0])
        return c[-1] if c else None
    sdkdir = newest("sdk/[0-9]*")
    bincore = sdkdir / "Roslyn" / "bincore" if sdkdir else None
    refpack = newest("packs/Microsoft.NETCore.App.Ref/[0-9]*")
    refdir = next(iter(sorted((refpack / "ref").glob("net*"))), None) if refpack else None
    rt = newest("shared/Microsoft.NETCore.App/[0-9]*")
    if not (bincore and (bincore / "csc.dll").exists() and refdir and rt): return None
    return {"dotnet": dn, "csc": bincore / "csc.dll", "bincore": bincore, "refdir": refdir, "runtime": rt.name,
            "tfm": refdir.name, "sdk": sdkdir.name}


def csc_build(sources, out: Path, extra_refs=(), kind="exe", main=None):
    """Compile C# sources with the SDK's csc.dll into `out` (+ runtimeconfig.json). Returns the csc output."""
    s = sdk()
    if not s: raise RuntimeError("dotnet SDK not found (tools/dotnet)")
    out.parent.mkdir(parents=True, exist_ok=True)
    refs = [f"-r:{p}" for p in sorted(s["refdir"].glob("*.dll"))] + [f"-r:{p}" for p in extra_refs]
    rsp = out.parent / (out.stem + ".rsp")  # response file: the reference list is too long for a command line
    rsp.write_text("\n".join([f'"-out:{out}"', f"-target:{kind}", "-nologo", "-nostdlib", *([f"-main:{main}"] if main else []), "-langversion:latest",
                              "-nullable:disable", "-optimize+", "-deterministic", *(f'"{r}"' for r in refs),
                              *(f'"{x}"' for x in sources)]), encoding="utf-8")
    r = subprocess.run([s["dotnet"], str(s["csc"]), f"@{rsp}"], capture_output=True, text=True, env=dotnet_env(), timeout=300)
    if r.returncode != 0: raise RuntimeError(f"csc failed:\n{r.stdout[-3000:]}{r.stderr[-1000:]}")
    (out.parent / (out.stem + ".runtimeconfig.json")).write_text(json.dumps(
        {"runtimeOptions": {"tfm": s["tfm"], "framework": {"name": "Microsoft.NETCore.App", "version": s["runtime"]}}}), encoding="utf-8")
    return r.stdout


def helper_dll():
    """Build report/roslyn/CsDump.cs once per (source, SDK) into output/csharp/<hash>/ and return the DLL path."""
    s = sdk()
    if not s: return None
    h = hashlib.sha256(HELPER_SRC.read_bytes() + s["sdk"].encode()).hexdigest()[:16]
    d = CACHE / f"csdump-{h}"
    dll = d / "CsDump.dll"
    if dll.exists(): return dll
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="csdump-", dir=CACHE))
    rdlls = [s["bincore"] / "Microsoft.CodeAnalysis.dll", s["bincore"] / "Microsoft.CodeAnalysis.CSharp.dll"]
    csc_build([HELPER_SRC], tmp / "CsDump.dll", rdlls)
    for p in rdlls: shutil.copy2(p, tmp / p.name)  # the host probes the app folder for these
    try: tmp.rename(d)
    except OSError: shutil.rmtree(tmp, ignore_errors=True)  # another process won the race
    return dll


def roslyn_dump(src: str, cover=False):
    """Run the helper on `src`; returns the parsed JSON (or the instrumented source when cover=True)."""
    s, dll = sdk(), helper_dll()
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "input.cs"; f.write_text(src, encoding="utf-8")
        args = [s["dotnet"], str(dll)] + (["--cover"] if cover else []) + [str(f), str(s["refdir"])]
        r = subprocess.run(args, capture_output=True, env=dotnet_env(), timeout=300)
    if r.returncode != 0: raise RuntimeError(f"Roslyn helper failed: {r.stderr.decode('utf-8', 'replace')[-2000:]}")
    out = r.stdout.decode("utf-8")
    if cover: return out
    d = json.loads(out)
    d["syms"], d["types"] = [], {}
    for i in range(len(d)):
        if f"syms{i}" not in d: break
        d["syms"] += d.pop(f"syms{i}"); d["types"].update(d.pop(f"types{i}"))
    return d


def build_cached(files: dict, main: str):
    """Compile {name: C# text} into an exe-style DLL with entry class `main`, cached by content hash under output/."""
    s = sdk()
    if not s: raise RuntimeError("dotnet SDK not found (tools/dotnet)")
    h = hashlib.sha256(json.dumps(files, sort_keys=True).encode() + main.encode() + s["sdk"].encode()).hexdigest()[:16]
    d = CACHE / f"build-{h}"
    dll = d / "prog.dll"
    if dll.exists(): return dll
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="build-", dir=CACHE))
    for name, text in files.items(): (tmp / name).write_text(text, encoding="utf-8")
    csc_build([tmp / n for n in files], tmp / "prog.dll", main=main)
    try: tmp.rename(d)
    except OSError: shutil.rmtree(tmp, ignore_errors=True)
    return dll


def run_dll(dll: Path, stdin: str = "", timeout=300) -> str:
    r = subprocess.run([sdk()["dotnet"], str(dll)], input=stdin.encode("utf-8"), capture_output=True, env=dotnet_env(), timeout=timeout)
    if r.returncode != 0: raise RuntimeError(f"dotnet run failed ({r.returncode}): {r.stderr.decode('utf-8', 'replace')[-1500:]}{r.stdout.decode('utf-8', 'replace')[-500:]}")
    return r.stdout.decode("utf-8").replace("\r\n", "\n")


MAIN_WRAPPER = """using System; using System.Globalization; using System.Linq; using System.Reflection;
static class __ReportMain {
    static int Main() {
        Console.OutputEncoding = new System.Text.UTF8Encoding(false);
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture; CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var m = typeof(__ReportMain).Assembly.GetTypes().Where(t => t != typeof(__ReportMain))
            .SelectMany(t => t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.DeclaredOnly))
            .Single(x => x.Name == "Main" && x.GetParameters().Length == 0);
        m.Invoke(null, null);
        return 0;
    }
}
"""


def run_cs_program(src_path: Path, timeout=300) -> str:
    """Reference side for a C# program with `static void Main()`: compiled by the SDK's csc and run on the pinned
    runtime with the invariant culture. Executes the source: callers must hold 'reference-build' for input/ files."""
    dll = build_cached({"program.cs": Path(src_path).read_text(encoding="utf-8"), "report_main.cs": MAIN_WRAPPER}, "__ReportMain")
    return run_dll(dll, timeout=timeout)


# ---------------------------------------------------------------- Luau runtime helpers (emitted only when used)
CS_HELPERS = {
    "cs_exc": ((), """local CsExc = {}
CsExc.__index = CsExc
CsExc.__tostring = function(e) return e.__type .. ": " .. tostring(e.Message) end
R.CsExc = CsExc
function R.exc(t, msg) return setmetatable({__type = t, Message = msg or ("Exception of type '" .. t .. "' was thrown.")}, CsExc) end
function R.catch(e)
\tif getmetatable(e) == CsExc then return e end
\tlocal s = tostring(e)
\tlocal t, m = string.match(s, "([%w%.]*Exception): (.*)$")
\treturn R.exc(t or "System.Exception", m or s)
end"""),
    "cs_num": (("cs_exc",), """function R.i32(x) x = x % 4294967296 if x >= 2147483648 then x -= 4294967296 end return x end
function R.u32(x) return x % 4294967296 end
function R.wrapn(x, bits, signed) local m = 2 ^ bits x = x % m if signed and x >= m / 2 then x -= m end return x end
function R.imul(a, b)
\t-- exact 32-bit product: split `a` in 16-bit halves so no partial product exceeds 2^53; the caller wraps
\ta = a % 4294967296 b = b % 4294967296
\tlocal lo = a % 65536
\treturn ((a - lo) / 65536 * b % 65536) * 65536 + lo * b
end
function R.idiv(a, b)
\tif b == 0 then error(R.exc("System.DivideByZeroException", "Attempted to divide by zero."), 0) end
\tlocal q = a / b
\tif q < 0 then return math.ceil(q) + 0 end
\treturn math.floor(q)
end
function R.irem(a, b)
\tif b == 0 then error(R.exc("System.DivideByZeroException", "Attempted to divide by zero."), 0) end
\treturn math.fmod(a, b) + 0
end
function R.f32(x) return (string.unpack("<f", string.pack("<f", x))) end
-- .NET 9+ float -> integer conversions saturate (NaN -> 0); 8/16-bit targets saturate to int32, then keep the low bits
function R.f2i(x, lo, hi)
\tif x ~= x then return 0 end
\tif x <= lo then return lo elseif x >= hi then return hi end
\tif x < 0 then return math.ceil(x) + 0 end
\treturn math.floor(x)
end
function R.dmax(a, b) if a ~= a or b ~= b then return 0 / 0 end return math.max(a, b) end
function R.dmin(a, b) if a ~= a or b ~= b then return 0 / 0 end return math.min(a, b) end
function R.round(x)
\t-- Math.Round(double): halves go to the even neighbour
\tlocal f = math.floor(x)
\tlocal d = x - f
\tif d > 0.5 or (d == 0.5 and f % 2 == 1) then f += 1 end
\treturn f
end
function R.sign(x)
\tif x ~= x then error(R.exc("System.ArithmeticException", "Function does not accept floating point Not-a-Number values."), 0) end
\tif x > 0 then return 1 elseif x < 0 then return -1 end return 0
end
function R.trunc(x) if x < 0 then return math.ceil(x) end return math.floor(x) end"""),
    "cs_str": (("cs_num",), """function R.numfmt(x, maxp, rt, hi)
\t-- .NET Core 3.0+ shortest round-trip formatting; scientific when the exponent is >= hi or <= -5
\tif x ~= x then return "NaN" end
\tif x == math.huge then return "Infinity" elseif x == -math.huge then return "-Infinity" end
\tif x == 0 then if 1 / x < 0 then return "-0" end return "0" end
\tlocal s = ""
\tfor p = 0, maxp do s = string.format("%." .. p .. "e", x) if rt(tonumber(s)) == x then break end end
\tlocal sign, d1, frac, ex = string.match(s, "^(-?)(%d)%.?(%d*)e([-+]%d+)$")
\tlocal digits = (string.gsub(d1 .. frac, "0+$", ""))
\tlocal e = tonumber(ex) :: number
\tif e >= hi or e < -4 then
\t\tlocal m = string.sub(digits, 1, 1)
\t\tif #digits > 1 then m ..= "." .. string.sub(digits, 2) end
\t\treturn sign .. m .. "E" .. (if e < 0 then "-" else "+") .. string.format("%02d", math.abs(e))
\tend
\tif e < 0 then return sign .. "0." .. string.rep("0", -e - 1) .. digits end
\tif #digits <= e + 1 then return sign .. digits .. string.rep("0", e + 1 - #digits) end
\treturn sign .. string.sub(digits, 1, e + 1) .. "." .. string.sub(digits, e + 2)
end
function R.dstr(x) return R.numfmt(x, 16, function(v) return v end, 17) end
function R.fstr(x) return R.numfmt(x, 8, R.f32, 9) end
function R.bstr(b) if b then return "True" end return "False" end
function R.ostr(v)
\tif v == nil then return "" end
\tlocal t = type(v)
\tif t == "string" then return v elseif t == "number" then return R.dstr(v) elseif t == "boolean" then return R.bstr(v) end
\tif t == "table" and v.ToString then return v:ToString() end
\tlocal mt = getmetatable(v)
\treturn if type(mt) == "table" and mt.__fullname then mt.__fullname else "System.Object"
end
function R.fmtD(x, n) local s = string.format("%d", math.abs(x)) s = string.rep("0", n - #s) .. s if x < 0 then s = "-" .. s end return s end
function R.fmtX(x, n, upper) local s = string.format(if upper then "%X" else "%x", x % 4294967296) return string.rep("0", n - #s) .. s end
function R.fmtF(x, n)
\tif x ~= x then return "NaN" elseif x == math.huge then return "Infinity" elseif x == -math.huge then return "-Infinity" end
\treturn string.format("%." .. n .. "f", x)
end
function R.align(s, w) if w >= 0 then return string.rep(" ", w - #s) .. s end return s .. string.rep(" ", -w - #s) end
function R.substr(s, a, n)
\tif n == nil then n = #s - a end
\tif a < 0 or n < 0 or a + n > #s then error(R.exc("System.ArgumentOutOfRangeException", "Index and length must refer to a location within the string."), 0) end
\treturn string.sub(s, a + 1, a + n)
end
function R.sindex(s, i)
\tif i < 0 or i >= #s then error(R.exc("System.IndexOutOfRangeException", "Index was outside the bounds of the array."), 0) end
\treturn string.byte(s, i + 1)
end
function R.sfind(s, p) if type(p) == "number" then p = utf8.char(p) end local i = string.find(s, p, 1, true) if i then return i - 1 end return -1 end
function R.sreplace(s, a, b)
\tif a == "" then error(R.exc("System.ArgumentException", "String cannot be of zero length."), 0) end
\tlocal out, i = {}, 1
\twhile true do
\t\tlocal x, y = string.find(s, a, i, true)
\t\tif not x then break end
\t\tout[#out + 1] = string.sub(s, i, x - 1) out[#out + 1] = b or "" i = y + 1
\tend
\tout[#out + 1] = string.sub(s, i)
\treturn table.concat(out)
end
function R.trim(s) return (string.match(s, "^%s*(.-)%s*$")) end
function R.pad(s, w, c, left) local p = string.rep(utf8.char(c or 32), w - #s) if left then return p .. s end return s .. p end
function R.sjoin(sep, l) local p = table.create(l.n) for i = 1, l.n do p[i] = l[i] or "" end return table.concat(p, sep) end
function R.startswith(s, p) return string.sub(s, 1, #p) == p end
function R.endswith(s, p) return p == "" or string.sub(s, -#p) == p end"""),
    "cs_coll": (("cs_exc", "cs_dg"), """local CsList = {}
CsList.__index = CsList
CsList.__fullname = "System.Collections.Generic.List`1"
R.CsList = CsList
local CsArray = {}
CsArray.__index = CsArray
CsArray.__fullname = "System.Array"
R.CsArray = CsArray
function R.newlist(t, n) t.n = n return setmetatable(t, CsList) end
function R.listfrom(o) return R.newlist(table.move(o, 1, o.n, 1, {}), o.n) end
function R.newarray(t, n) t.n = n return setmetatable(t, CsArray) end
function R.makearray(n, v, f)
\tif n < 0 then error(R.exc("System.OverflowException", "Arithmetic operation resulted in an overflow."), 0) end
\tlocal t = if f then {} else table.create(n, v)
\tif f then for i = 1, n do t[i] = f() end end
\tt.n = n
\treturn setmetatable(t, CsArray)
end
local function oob() error(R.exc("System.ArgumentOutOfRangeException", "Index was out of range. Must be non-negative and less than the size of the collection. (Parameter 'index')"), 0) end
local function aoob() error(R.exc("System.IndexOutOfRangeException", "Index was outside the bounds of the array."), 0) end
function R.lget(l, i) if i < 0 or i >= l.n then oob() end return l[i + 1] end
function R.lset(l, i, v) if i < 0 or i >= l.n then oob() end l[i + 1] = v end
function R.aget(a, i) if i < 0 or i >= a.n then aoob() end return a[i + 1] end
function R.aset(a, i, v) if i < 0 or i >= a.n then aoob() end a[i + 1] = v end
function CsList.Add(l, v) local n = l.n + 1 l[n] = v l.n = n end
function CsList.AddRange(l, o) local m = o.n for i = 1, m do l[l.n + 1] = o[i] l.n += 1 end end
function CsList.Insert(l, i, v)
\tlocal n = l.n
\tif i < 0 or i > n then oob() end
\tfor k = n, i + 1, -1 do l[k + 1] = l[k] end
\tl[i + 1] = v l.n = n + 1
end
function CsList.RemoveAt(l, i)
\tlocal n = l.n
\tif i < 0 or i >= n then oob() end
\tfor k = i + 1, n - 1 do l[k] = l[k + 1] end
\tl[n] = nil l.n = n - 1
end
function CsList.IndexOf(l, v) for k = 1, l.n do if l[k] == v then return k - 1 end end return -1 end
function CsList.Contains(l, v) return CsList.IndexOf(l, v) >= 0 end
function CsList.Remove(l, v) local i = CsList.IndexOf(l, v) if i < 0 then return false end CsList.RemoveAt(l, i) return true end
function CsList.Clear(l) for k = 1, l.n do l[k] = nil end l.n = 0 end
function CsList.ToArray(l) return R.newarray(table.move(l, 1, l.n, 1, {}), l.n) end
function CsList.Reverse(l) local n = l.n for k = 1, n // 2 do l[k], l[n - k + 1] = l[n - k + 1], l[k] end end
function CsList.Find(l, p) for k = 1, l.n do if R.dinvoke(p, l[k]) then return l[k] end end return nil end
function CsList.FindIndex(l, p) for k = 1, l.n do if R.dinvoke(p, l[k]) then return k - 1 end end return -1 end
function CsList.Exists(l, p) return CsList.FindIndex(l, p) >= 0 end
function CsList.TrueForAll(l, p) for k = 1, l.n do if not R.dinvoke(p, l[k]) then return false end end return true end
function CsList.RemoveAll(l, p)
\tlocal n, j = l.n, 0
\tfor k = 1, n do local v = l[k] if not R.dinvoke(p, v) then j += 1 l[j] = v end end
\tfor k = j + 1, n do l[k] = nil end
\tl.n = j
\treturn n - j
end
function CsList.ForEach(l, a) for k = 1, l.n do R.dinvoke(a, l[k]) end end
function R.introsort(l, cmp)
\t-- port of .NET ArraySortHelper<T>.IntrospectiveSort (Comparison<T> path) so equal keys end up where .NET puts them
\tlocal n = l.n
\tif n < 2 then return end
\tif cmp == nil then table.sort(l) return end -- default comparer: only numbers reach here (equal values are indistinguishable)
\tlocal function c(a, b) return R.dinvoke(cmp, a, b) end
\tlocal function sw(i, j) l[i], l[j] = l[j], l[i] end
\tlocal function gt(i, j) if c(l[i], l[j]) > 0 then sw(i, j) end end
\tlocal function insertion(lo, len)
\t\tfor i = 0, len - 2 do
\t\t\tlocal t = l[lo + i + 1]
\t\t\tlocal j = i
\t\t\twhile j >= 0 and c(t, l[lo + j]) < 0 do l[lo + j + 1] = l[lo + j] j -= 1 end
\t\t\tl[lo + j + 1] = t
\t\tend
\tend
\tlocal function down(lo, i, m)
\t\tlocal d = l[lo + i - 1]
\t\twhile i <= m // 2 do
\t\t\tlocal child = 2 * i
\t\t\tif child < m and c(l[lo + child - 1], l[lo + child]) < 0 then child += 1 end
\t\t\tif not (c(d, l[lo + child - 1]) < 0) then break end
\t\t\tl[lo + i - 1] = l[lo + child - 1]
\t\t\ti = child
\t\tend
\t\tl[lo + i - 1] = d
\tend
\tlocal function heapsort(lo, len)
\t\tfor i = len // 2, 1, -1 do down(lo, i, len) end
\t\tfor i = len, 2, -1 do sw(lo, lo + i - 1) down(lo, 1, i - 1) end
\tend
\tlocal function partition(lo, len)
\t\tlocal hi = len - 1
\t\tlocal mid = hi // 2
\t\tgt(lo, lo + mid) gt(lo, lo + hi) gt(lo + mid, lo + hi)
\t\tlocal pivot = l[lo + mid]
\t\tsw(lo + mid, lo + hi - 1)
\t\tlocal left, right = 0, hi - 1
\t\twhile left < right do
\t\t\trepeat left += 1 until not (c(l[lo + left], pivot) < 0)
\t\t\trepeat right -= 1 until not (c(pivot, l[lo + right]) < 0)
\t\t\tif left >= right then break end
\t\t\tsw(lo + left, lo + right)
\t\tend
\t\tif left ~= hi - 1 then sw(lo + left, lo + hi - 1) end
\t\treturn left
\tend
\tlocal function intro(lo, len, depth)
\t\twhile len > 1 do
\t\t\tif len <= 16 then
\t\t\t\tif len == 2 then gt(lo, lo + 1) return end
\t\t\t\tif len == 3 then gt(lo, lo + 1) gt(lo, lo + 2) gt(lo + 1, lo + 2) return end
\t\t\t\tinsertion(lo, len) return
\t\t\tend
\t\t\tif depth == 0 then heapsort(lo, len) return end
\t\t\tdepth -= 1
\t\t\tlocal p = partition(lo, len)
\t\t\tintro(lo + p + 1, len - p - 1, depth)
\t\t\tlen = p
\t\tend
\tend
\tlocal lg = 0
\twhile 2 ^ (lg + 1) <= n do lg += 1 end
\tintro(1, n, 2 * (lg + 1))
end
CsList.Sort = R.introsort
local CsDict = {}
CsDict.__index = CsDict
CsDict.__fullname = "System.Collections.Generic.Dictionary`2"
R.CsDict = CsDict
-- entries keep .NET's layout: insertion slots, removed slots reused last-freed-first, so iteration order matches
function R.newdict() return setmetatable({ks = {}, vs = {}, idx = {}, used = 0, free = {}, n = 0}, CsDict) end
local function knull() error(R.exc("System.ArgumentNullException", "Value cannot be null. (Parameter 'key')"), 0) end
local function dput(d, k, v, add)
\tif k == nil then knull() end
\tlocal i = d.idx[k]
\tif i then
\t\tif add then error(R.exc("System.ArgumentException", "An item with the same key has already been added. Key: " .. tostring(k)), 0) end
\t\td.vs[i] = v return
\tend
\tlocal nf = #d.free
\tif nf > 0 then i = d.free[nf] d.free[nf] = nil else d.used += 1 i = d.used end
\td.ks[i] = k d.vs[i] = v d.idx[k] = i d.n += 1
end
function CsDict.Add(d, k, v) dput(d, k, v, true) end
function R.dset(d, k, v) dput(d, k, v, false) end
function R.dget(d, k)
\tif k == nil then knull() end
\tlocal i = d.idx[k]
\tif i == nil then error(R.exc("System.Collections.Generic.KeyNotFoundException", "The given key '" .. tostring(k) .. "' was not present in the dictionary."), 0) end
\treturn d.vs[i]
end
function CsDict.ContainsKey(d, k) if k == nil then knull() end return d.idx[k] ~= nil end
function CsDict.ContainsValue(d, v) for i = 1, d.used do if d.ks[i] ~= nil and d.vs[i] == v then return true end end return false end
function CsDict.TryGetValue(d, k) if k == nil then knull() end local i = d.idx[k] if i == nil then return false, nil end return true, d.vs[i] end
function CsDict.Remove(d, k)
\tif k == nil then knull() end
\tlocal i = d.idx[k]
\tif i == nil then return false end
\td.idx[k] = nil d.ks[i] = nil d.vs[i] = nil d.free[#d.free + 1] = i d.n -= 1
\treturn true
end
function CsDict.Clear(d) table.clear(d.ks) table.clear(d.vs) table.clear(d.idx) table.clear(d.free) d.used = 0 d.n = 0 end
function R.dkeys(d) local o, n = {}, 0 for i = 1, d.used do if d.ks[i] ~= nil then n += 1 o[n] = d.ks[i] end end return R.newlist(o, n) end
function R.dvalues(d) local o, n = {}, 0 for i = 1, d.used do if d.ks[i] ~= nil then n += 1 o[n] = d.vs[i] end end return R.newlist(o, n) end
function R.dpairs(d)
\tlocal i = 0
\treturn function()
\t\twhile i < d.used do i += 1 if d.ks[i] ~= nil then return i, {Key = d.ks[i], Value = d.vs[i]} end end
\t\treturn nil
\tend
end
function R.lq_any(l, p) for k = 1, l.n do if p == nil or R.dinvoke(p, l[k]) then return true end end return false end
function R.lq_all(l, p) for k = 1, l.n do if not R.dinvoke(p, l[k]) then return false end end return true end
function R.lq_count(l, p) if p == nil then return l.n end local c = 0 for k = 1, l.n do if R.dinvoke(p, l[k]) then c += 1 end end return c end
function R.lq_sum(l) local s = 0 for k = 1, l.n do s += l[k] end return s end"""),
    "cs_dg": (("cs_exc",), """local Dg = {}
Dg.__index = Dg
Dg.__fullname = "System.Delegate"
R.Dg = Dg
-- a delegate is an immutable invocation list of (function, target) pairs; target is nil for static methods/lambdas
function R.dg(fn, tg) return setmetatable({f = {fn}, t = {tg}, n = 1}, Dg) end
function R.dinvoke(d, ...)
\tif d == nil then error(R.exc("System.NullReferenceException", "Object reference not set to an instance of an object."), 0) end
\tlocal n = d.n
\tfor i = 1, n - 1 do local tg = d.t[i] if tg ~= nil then d.f[i](tg, ...) else d.f[i](...) end end
\tlocal tg = d.t[n]
\tif tg ~= nil then return d.f[n](tg, ...) end
\treturn d.f[n](...)
end
function R.dinvoke_opt(d, ...) if d == nil then return nil end return R.dinvoke(d, ...) end
function R.dcombine(a, b)
\tif a == nil then return b elseif b == nil then return a end
\tlocal f, t = table.clone(a.f), table.clone(a.t)
\tfor i = 1, b.n do f[a.n + i] = b.f[i] t[a.n + i] = b.t[i] end
\treturn setmetatable({f = f, t = t, n = a.n + b.n}, Dg)
end
function R.dremove(a, b)
\t-- Delegate.Remove: drops the LAST occurrence of b's invocation list inside a
\tif a == nil then return nil elseif b == nil then return a end
\tfor s = a.n - b.n, 0, -1 do
\t\tlocal same = true
\t\tfor i = 1, b.n do if not (rawequal(a.f[s + i], b.f[i]) and rawequal(a.t[s + i], b.t[i])) then same = false break end end
\t\tif same then
\t\t\tif a.n == b.n then return nil end
\t\t\tlocal f, t, n = {}, {}, 0
\t\t\tfor i = 1, a.n do if i <= s or i > s + b.n then n += 1 f[n] = a.f[i] t[n] = a.t[i] end end
\t\t\treturn setmetatable({f = f, t = t, n = n}, Dg)
\t\tend
\tend
\treturn a
end"""),
    "cs_class": ((), """function R.class_(name, base, isstruct)
\tlocal c = {} c.__index = c c.__fullname = name
\tif isstruct then c.__struct = true end
\tif base then setmetatable(c, {__index = base}) end
\treturn c
end
function R.copy(v)
\t-- struct assignment: a value copy; struct-typed fields are copied too
\tlocal c = table.clone(v)
\tfor k, x in c do
\t\tif type(x) == "table" then local mt = getmetatable(x) if type(mt) == "table" and rawget(mt, "__struct") then c[k] = R.copy(x) end end
\tend
\treturn c
end
function R.is(o, c)
\tif type(o) ~= "table" then return false end
\tlocal m = getmetatable(o)
\twhile m do if m == c then return true end local p = getmetatable(m) m = p and p.__index end
\treturn false
end
function R.isiface(o, name)
\tif type(o) ~= "table" then return false end
\tlocal m = getmetatable(o)
\treturn type(m) == "table" and m.__ifaces ~= nil and m.__ifaces[name] == true
end"""),
}


# ---------------------------------------------------------------- lowering: Roslyn JSON -> dyn-1
class Unsupported(Exception):
    pass


def N(k, **kw): return {"k": k, **kw}


SPECIAL = {"System_Int32": "i32", "System_UInt32": "u32", "System_Int16": "i16", "System_UInt16": "u16", "System_Byte": "u8",
           "System_SByte": "i8", "System_Char": "char", "System_Int64": "i64", "System_UInt64": "u64", "System_Double": "f64",
           "System_Single": "f32", "System_Decimal": "dec", "System_Boolean": "bool", "System_String": "str",
           "System_Object": "obj", "System_Void": "void", "System_Delegate": "dg", "System_MulticastDelegate": "dg"}
RANGE = {"i8": (-128, 127), "u8": (0, 255), "i16": (-32768, 32767), "u16": (0, 65535), "char": (0, 65535),
         "i32": (-2 ** 31, 2 ** 31 - 1), "u32": (0, 2 ** 32 - 1), "i64": (-2 ** 63, 2 ** 63 - 1), "u64": (0, 2 ** 64 - 1)}
BITS = {"i8": (8, True), "u8": (8, False), "i16": (16, True), "u16": (16, False), "char": (16, False)}
INTS = set(RANGE)
NUMS = INTS | {"f32", "f64"}
LUAU_RESERVED = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in", "local", "nil",
                 "not", "or", "repeat", "return", "then", "true", "until", "while", "continue", "type", "export",
                 "self", "R", "math", "string", "table", "bit32", "utf8", "setmetatable", "getmetatable", "print", "error",
                 "pcall", "rawequal", "rawget", "rawset", "select", "tostring", "tonumber", "ipairs", "pairs", "next",
                 "game", "workspace", "script", "os", "task", "buffer", "coroutine", "debug", "typeof"}
BLOCKED_NS = {"System.IO": "file and stream I/O (System.IO) has no Roblox equivalent in this subset",
              "System.Net": "networking (System.Net) is not available; use Roblox HttpService/RemoteEvents in host code",
              "System.Threading": "threading/tasks (System.Threading) are not deterministic; not in the subset",
              "System.Reflection": "reflection (System.Reflection) is not in the subset",
              "System.Runtime": "runtime/interop services are not in the subset",
              "System.Diagnostics": "System.Diagnostics (timers, processes) is not deterministic; not in the subset",
              "System.Linq": "LINQ beyond Any/All/Count/Sum on List/array is not in the subset",
              "System.Text": "System.Text (StringBuilder, encodings, regex) is not in the subset"}
REJECT = {"UnsafeStatement": "unsafe code", "PointerType": "pointers", "FixedStatement": "fixed/pointers",
          "StackAllocArrayCreationExpression": "stackalloc", "ImplicitStackAllocArrayCreationExpression": "stackalloc",
          "AwaitExpression": "async/await (not deterministic frame by frame)", "LockStatement": "threading (lock)",
          "YieldReturnStatement": "iterators/yield (Unity coroutines need the engine adapter, not this subset)",
          "YieldBreakStatement": "iterators/yield", "GotoStatement": "goto", "GotoCaseStatement": "goto case",
          "GotoDefaultStatement": "goto default", "LabeledStatement": "labels", "QueryExpression": "LINQ query syntax",
          "CheckedStatement": "checked arithmetic (overflow exceptions)", "CheckedExpression": "checked arithmetic (overflow exceptions)",
          "TupleExpression": "tuples", "TupleType": "tuples", "RefExpression": "ref locals/returns", "RefType": "ref locals/returns",
          "DestructorDeclaration": "finalizers", "IndexerDeclaration": "user-defined indexers", "LocalFunctionStatement":
          "local functions (use a lambda or a method)", "UsingStatement": "using/IDisposable", "TypeOfExpression":
          "reflection (typeof)", "AddressOfExpression": "pointers", "PointerIndirectionExpression": "pointers",
          "PointerMemberAccessExpression": "pointers", "RangeExpression": "ranges", "IndexExpression": "index-from-end (^)",
          "WithExpression": "records/with", "RecordDeclaration": "records", "RecordStructDeclaration": "records",
          "ThrowExpression": "throw expressions", "ForEachVariableStatement": "deconstruction", "NullableType":
          "nullable value types (int?)", "AnonymousObjectCreationExpression": "anonymous types", "CollectionExpression":
          "collection expressions ([..]); use new List<T> { ... }", "MakeRefExpression": "__makeref", "RefValueExpression": "__refvalue",
          "SizeOfExpression": "sizeof", "ConversionOperatorDeclaration": "user-defined conversion operators",
          "DefaultConstraint": "default constraints", "FunctionPointerType": "function pointers", "ArgListExpression": "__arglist"}
BAD_MODS = {"unsafe": "unsafe code", "async": "async/await", "extern": "extern methods (native code)", "volatile": "volatile (threading)",
            "fixed": "fixed buffers", "new": "member hiding with `new` (rename the member)", "ref": "ref structs/returns"}


class CsFront:
    def __init__(self, dump):
        self.syms, self.types = dump["syms"], dump["types"]
        self.diags = []
        self.tmp = 0
        self.warned = set()
        self.loops = []       # stack of {"kind": "loop"|"switch", "wrapped": bool, "flag": name}
        self.pre = []         # stack of lists: locals an expression needs declared before its statement
        self.binding = None   # receiver of the innermost ?. (MemberBinding)
        self.catch_var = None
        self.in_ctor = False
        self.type_decls = {}  # type display -> [decl nodes] (partial types merge)
        self.order = []       # type displays in source order
        self.lua_names = {}

    # ---------------- diagnostics
    def diag(self, n, level, msg):
        self.diags.append({"level": level, "line": n.get("l", 0) if isinstance(n, dict) else 0, "msg": msg})

    def err(self, n, msg):
        self.diag(n, "error", msg); raise Unsupported(msg)

    def warn_once(self, n, key, msg):
        if key not in self.warned: self.warned.add(key); self.diag(n, "warning", msg)

    # ---------------- symbols and types
    def S(self, n): return self.syms[n["s"]] if "s" in n else None
    def DS(self, n): return self.syms[n["ds"]] if "ds" in n else None
    def T(self, t): return self.types.get(t) or {}

    def kind(self, t):
        if t is None: return "none"
        ti = self.T(t)
        if ti.get("tk") == "Enum": return self.kind(ti.get("under"))
        if ti.get("sp") in SPECIAL: return SPECIAL[ti["sp"]]
        tk = ti.get("tk")
        if tk == "Struct" and ti.get("src"): return "struct"
        if tk == "Struct": return "sysstruct"
        if tk == "Array": return "array"
        if tk == "Delegate": return "dg"
        if tk == "TypeParameter": return "tparam"
        if tk == "Dynamic": return "dynamic"
        return "ref"

    def orig(self, t): return self.T(t).get("orig", t)
    def is_struct(self, t): return self.kind(t) == "struct"

    def tvar(self, t, n=None):
        """Luau name of a source type (generic instantiations share their definition)."""
        o = self.orig(t)
        if o not in self.lua_names:
            if n is not None: self.err(n, f"type {t} is not defined in this source (only System types in the subset are mapped)")
            raise Unsupported(t)
        return N("var", name=self.lua_names[o])

    def vname(self, name): return name + "_" if name in LUAU_RESERVED or name in self.lua_names.values() or name.startswith("__") else name
    def mname(self, name): return name + "_" if name in LUAU_RESERVED - {"self", "R", "math", "string", "table", "bit32", "utf8", "print", "error"} else name

    def fresh(self, base="t"):
        self.tmp += 1
        return f"__{base}{self.tmp}"

    def check_ns(self, n, sym):
        ns = sym.get("ns") or ""
        for k, msg in BLOCKED_NS.items():
            if ns == k or ns.startswith(k + "."): self.err(n, f"{sym.get('display')}: {msg}")

    # ---------------- module
    def module(self, root, name):
        self.scan(root)
        for t in self.order: self.declare_type(t)
        body = []
        names = [self.lua_names[t] for t in self.order]
        if names: body.append(N("local", names=names))
        enum_stmts, class_stmts, member_stmts, init_stmts = [], [], [], []
        for t in self.sorted_types():
            decls = self.type_decls[t]; ti = self.T(t); var = self.lua_names[t]
            if ti.get("tk") == "Enum":
                fields = []
                for d in decls:
                    for m in d.get("Members", []):
                        s = self.DS(m); fields.append({"key": N("str", v=m["Identifier"]), "value": self.const(s.get("cv"), ti.get("under"), m)})
                enum_stmts.append(N("assign", targets=[N("var", name=var)], values=[N("table", fields=fields)], line=decls[0]["l"]))
                continue
            if ti.get("tk") == "Interface":
                class_stmts.append(N("assign", targets=[N("var", name=var)], values=[N("table", fields=[{"key": N("str", v="__fullname"), "value": N("str", v=t)}])]))
                continue
            if ti.get("tk") == "Delegate": continue
            try:
                class_stmts += self.class_header(t, decls[0])
                member_stmts += self.members(t, decls)
                init_stmts += self.static_init(t, decls)
            except Unsupported:
                pass
        body += enum_stmts + class_stmts + member_stmts + init_stmts
        return {"name": name, "dialect": "dyn-1", "lang": "C#", "body": body, "exports": []}

    def scan(self, n, ns=None):
        """Collect type declarations (nested and partial included) and reject constructs outside the subset."""
        if not isinstance(n, dict): return
        k = n.get("k")
        if k in REJECT: self.diag(n, "error", f"{REJECT[k]} is not in the C# subset (docs/subsets/csharp.md)"); return
        for m in n.get("Modifiers", []) if isinstance(n.get("Modifiers"), list) else []:
            if m in BAD_MODS and not (m == "new" and k in ("ObjectCreationExpression",)): self.diag(n, "error", f"`{m}`: {BAD_MODS[m]} is not in the C# subset")
        if k == "Parameter":
            for m in n.get("Modifiers", []):
                if m in ("ref", "out", "in", "params"): self.diag(n, "error", f"`{m}` parameters are not in the C# subset (return a value or a struct instead)")
        if k in ("ClassDeclaration", "StructDeclaration", "InterfaceDeclaration", "EnumDeclaration", "DelegateDeclaration"):
            s = self.DS(n); t = s["ty"]
            if n.get("ParameterList") and k != "DelegateDeclaration": self.diag(n, "error", "primary constructors are not in the C# subset")
            if t not in self.type_decls: self.type_decls[t] = []; self.order.append(t)
            self.type_decls[t].append(n)
        for key, v in n.items():
            if isinstance(v, dict): self.scan(v)
            elif isinstance(v, list):
                for x in v:
                    if isinstance(x, dict): self.scan(x)

    def declare_type(self, t):
        ti = self.T(t)
        simple = ti.get("name") or t
        used = set(self.lua_names.values())
        name = simple if simple not in used and simple not in LUAU_RESERVED else t.replace(".", "_").replace("<", "_").replace(">", "").replace(", ", "_")
        self.lua_names[t] = name

    def sorted_types(self):
        out, seen = [], set()
        def add(t):
            if t in seen or t not in self.type_decls: return
            seen.add(t)
            b = self.T(t).get("base")
            if b and self.orig(b) in self.type_decls: add(self.orig(b))
            out.append(t)
        for t in self.order: add(t)
        return out

    def base_of(self, t):
        b = self.T(t).get("base")
        return self.orig(b) if b and self.orig(b) in self.type_decls else None

    def class_header(self, t, d):
        ti = self.T(t); var = self.lua_names[t]
        b = ti.get("base")
        if b and self.orig(b) not in self.type_decls and self.T(b).get("sp") not in ("System_Object", "System_ValueType"):
            self.err(d, f"base type {b} is not defined in this source (inheriting from System types is not in the subset)")
        if ti.get("args") and any(self.static_fields(t)):
            self.err(d, "static fields in generic types are per instantiation in .NET; erased generics would share them")
        base = self.base_of(t)
        out = [N("assign", targets=[N("var", name=var)], values=[N("call", fn=N("var", name="R.class_"), helper="cs_class", args=[
            N("str", v=self.fullname(t)), N("var", name=self.lua_names[base]) if base else N("nil"),
            N("bool", v=ti.get("tk") == "Struct")])], line=d["l"])]
        ifs = ti.get("ifaces") or []
        if ifs:
            out.append(N("assign", targets=[N("attr", obj=N("var", name=var), name="__ifaces")],
                         values=[N("table", fields=[{"key": N("str", v=self.orig(i)), "value": N("bool", v=True)} for i in ifs])]))
        return out

    def fullname(self, t):
        ti = self.T(t); parts = [ti.get("meta", t)]
        o = ti.get("outer")
        while o: parts.insert(0, self.T(o).get("meta", o) + "+"); o = self.T(o).get("outer")
        ns = ti.get("ns")
        return ((ns + ".") if ns and ns != "<global namespace>" else "") + "".join(parts)

    def static_fields(self, t):
        for d in self.type_decls[t]:
            for m in d.get("Members", []):
                if m["k"] in ("FieldDeclaration", "EventFieldDeclaration") and "static" in m.get("Modifiers", []) and "const" not in m.get("Modifiers", []):
                    yield m

    # ---------------- members
    def instance_fields(self, t):
        """(name, type, initializer node or None, decl) for instance fields, auto-property backing fields and events."""
        out = []
        for d in self.type_decls[t]:
            for m in d.get("Members", []):
                mods = m.get("Modifiers", [])
                if "static" in mods or "const" in mods: continue
                if m["k"] in ("FieldDeclaration", "EventFieldDeclaration"):
                    for v in m["Declaration"]["Variables"]:
                        s = self.DS(v)
                        out.append((self.mname(v["Identifier"]), s["ty"], (v.get("Initializer") or {}).get("Value"), v))
                elif m["k"] == "PropertyDeclaration":
                    s = self.DS(m)
                    if self.is_auto(m):
                        out.append((self.prop_store(s), s["ty"], (m.get("Initializer") or {}).get("Value"), m))
        return out

    def is_auto(self, m):
        acc = (m.get("AccessorList") or {}).get("Accessors")
        return bool(acc) and not m.get("ExpressionBody") and all(not a.get("Body") and not a.get("ExpressionBody") for a in acc) \
            and "abstract" not in m.get("Modifiers", []) and self.T(self.DS(m).get("ct")).get("tk") != "Interface"

    def prop_store(self, s):
        return self.mname(s["name"]) if s.get("fieldlike") else s["name"] + "__bf"

    def all_instance_fields(self, t):
        b = self.base_of(t)
        return (self.all_instance_fields(b) if b else []) + self.instance_fields(t)

    def zero(self, ty, n):
        k = self.kind(ty)
        if k in NUMS: return N("num", v=0)
        if k == "bool": return N("bool", v=False)
        if k == "struct": return N("call", fn=N("attr", obj=self.tvar(ty, n), name="__alloc"), args=[])
        if k == "sysstruct":
            self.err(n, f"value type {ty} is not in the C# subset")
        if k == "tparam":
            ti = self.T(ty)
            if not ti.get("ref_constraint"): self.err(n, f"default value of type parameter {ty} is unknown after erasure (add a `class` constraint)")
        if k == "dec": self.err(n, "decimal is not in the C# subset (no exact Luau representation)")
        if k == "u64": self.err(n, "ulong is not in the C# subset (Luau numbers are doubles)")
        return N("nil")

    def members(self, t, decls):
        var = self.lua_names[t]; ti = self.T(t); out = []
        base = self.base_of(t)
        if base:
            mine = {f[0] for f in self.instance_fields(t)}
            for f in self.all_instance_fields(base):
                if f[0] in mine: self.diag(f[3], "error", f"field {f[0]} is declared in both {t} and a base class (rename one)")
        if ti.get("tk") in ("Class", "Struct") and not ti.get("static"):
            fields = [{"key": N("str", v=f[0]), "value": self.zero(f[1], f[3])} for f in self.all_instance_fields(t)]
            out.append(N("func", name="__alloc", params=[], local=False, method_of=var, line=decls[0]["l"], body=[
                N("return", values=[N("call", fn=N("var", name="setmetatable"), args=[N("table", fields=fields), N("var", name=var)])])]))
        ctors = [m for d in decls for m in d.get("Members", []) if m["k"] == "ConstructorDeclaration" and "static" not in m.get("Modifiers", [])]
        if ti.get("tk") == "Class" and not ti.get("static") and not ctors:
            out.append(self.ctor(t, None))
        for c in ctors: out.append(self.safe(lambda c=c: self.ctor(t, c)))
        for d in decls:
            for m in d.get("Members", []):
                k = m["k"]
                if k in ("MethodDeclaration", "OperatorDeclaration"): out.append(self.safe(lambda m=m: self.method(t, m)))
                elif k == "PropertyDeclaration": out += self.safe_list(lambda m=m: self.property(t, m))
        for iface_name, impl in ti.get("aliases") or []:
            out.append(N("assign", targets=[N("attr", obj=N("var", name=var), name=self.mname(iface_name))],
                         values=[N("attr", obj=N("var", name=var), name=self.mname(impl))]))
        return [x for x in out if x]

    def safe(self, fn):
        try: return fn()
        except Unsupported: return None

    def safe_list(self, fn):
        try: return fn()
        except Unsupported: return []

    def params(self, m):
        return [self.vname(p["Identifier"]) for p in (m.get("ParameterList") or {}).get("Parameters", [])]

    def fn_body(self, m, ret_void):
        if m.get("Body"): return self.block(m["Body"]["Statements"])
        e = (m.get("ExpressionBody") or {}).get("Expression")
        if e is None: return []
        return self.wrap_pre(lambda: self.expr_stmt(e) if ret_void else [N("return", values=[self.val(e)], line=e["l"])])

    def method(self, t, m):
        s = self.DS(m); mods = m.get("Modifiers", [])
        if "abstract" in mods or (not m.get("Body") and not m.get("ExpressionBody")): return None
        static = s["static"]
        self.cur_static = static
        params = ([] if static else ["self"]) + self.params(m)
        body = self.fn_body(m, s.get("ret") == "void")
        return N("func", name=self.mname(s["lua"]), params=params, body=body, local=False, method_of=self.lua_names[t], line=m["l"])

    def property(self, t, m):
        s = self.DS(m); var = self.lua_names[t]; out = []
        static = s["static"]; self.cur_static = static
        if s.get("fieldlike") or "abstract" in m.get("Modifiers", []): return []
        selfp = [] if static else ["self"]
        if self.is_auto(m):  # virtual/override/interface auto-property: accessors over a backing field
            store = N("attr", obj=N("var", name=var) if static else N("var", name="self"), name=self.prop_store(s))
            out.append(N("func", name="get_" + s["name"], params=selfp, body=[N("return", values=[self.copy_if(store, s["ty"])])], local=False, method_of=var, line=m["l"]))
            if s.get("has_set"):
                out.append(N("func", name="set_" + s["name"], params=selfp + ["value"], body=[N("assign", targets=[store], values=[N("var", name="value")])], local=False, method_of=var, line=m["l"]))
            return out
        if m.get("ExpressionBody"):
            return [N("func", name="get_" + s["name"], params=selfp, body=[N("return", values=[self.val(m["ExpressionBody"]["Expression"])])], local=False, method_of=var, line=m["l"])]
        for a in m["AccessorList"]["Accessors"]:
            kind = {"GetAccessorDeclaration": "get", "SetAccessorDeclaration": "set", "InitAccessorDeclaration": "set"}.get(a["k"])
            if not kind: self.err(a, f"accessor {a['k']} is not in the subset")
            body = self.fn_body(a, kind == "set")
            out.append(N("func", name=f"{kind}_{s['name']}", params=selfp + (["value"] if kind == "set" else []), body=body, local=False, method_of=var, line=a["l"]))
        return out

    def ctor_name(self, s):
        return "__ctor" + s["lua"][len(".ctor"):]

    def ctor(self, t, c):
        var = self.lua_names[t]; ti = self.T(t)
        self.cur_static = False; self.in_ctor = True
        try:
            body = []
            init = (c or {}).get("Initializer")
            chained = init is not None and init["k"] == "ThisConstructorInitializer"
            if not chained:
                for name, ty, e, decl in self.instance_fields(t):
                    if e is not None:
                        body += self.wrap_pre(lambda e=e, name=name: [N("assign", targets=[N("attr", obj=N("var", name="self"), name=name)], values=[self.val(e)], line=e["l"])])
            base = self.base_of(t)
            if init is not None:
                cs = self.S(init)
                target = t if chained else base
                if target is None:
                    pass  # base(...) of System.Object
                else:
                    args = self.args(init, cs)
                    body.append(N("expr", e=N("call", fn=N("attr", obj=N("var", name=self.lua_names[target]), name=self.ctor_name(cs)), args=[N("var", name="self")] + args), line=init["l"]))
            elif base is not None:
                bc = [self.DS(x) for d in self.type_decls[base] for x in d.get("Members", []) if x["k"] == "ConstructorDeclaration" and "static" not in x.get("Modifiers", [])]
                pl = [x for x in bc if not x["ps"]]
                if bc and not pl: self.err(c or self.type_decls[t][0], f"base class {base} has no parameterless constructor")
                name = self.ctor_name(pl[0]) if pl else "__ctor"
                body.append(N("expr", e=N("call", fn=N("attr", obj=N("var", name=self.lua_names[base]), name=name), args=[N("var", name="self")])))
            if c is not None: body += self.fn_body(c, True)
            body.append(N("return", values=[N("var", name="self")]))
            name = self.ctor_name(self.DS(c)) if c is not None else "__ctor"
            return N("func", name=name, params=["self"] + (self.params(c) if c else []), body=body, local=False, method_of=var, line=(c or self.type_decls[t][0])["l"])
        finally:
            self.in_ctor = False

    def static_init(self, t, decls):
        var = self.lua_names[t]; out = []
        self.cur_static = True
        for m in self.static_fields(t):
            for v in m["Declaration"]["Variables"]:
                s = self.DS(v); e = (v.get("Initializer") or {}).get("Value")
                try:
                    val = self.val(e) if e is not None else self.zero(s["ty"], v)
                    if val["k"] != "nil" or e is not None:
                        out += self.wrap_pre(lambda val=val, v=v: [N("assign", targets=[N("attr", obj=N("var", name=var), name=self.mname(v["Identifier"]))], values=[val], line=v["l"])])
                except Unsupported:
                    pass
        for d in decls:
            for m in d.get("Members", []):
                if m["k"] == "PropertyDeclaration" and "static" in m.get("Modifiers", []) and self.is_auto(m):
                    s = self.DS(m); e = (m.get("Initializer") or {}).get("Value")
                    try:
                        val = self.val(e) if e is not None else self.zero(s["ty"], m)
                        out.append(N("assign", targets=[N("attr", obj=N("var", name=var), name=self.prop_store(s))], values=[val], line=m["l"]))
                    except Unsupported:
                        pass
        for d in decls:
            for m in d.get("Members", []):
                if m["k"] == "ConstructorDeclaration" and "static" in m.get("Modifiers", []):
                    out.append(N("block", body=self.safe_list(lambda m=m: self.fn_body(m, True)), line=m["l"]))
        return out

    def exports(self):
        out = {}
        for t in self.order:
            ti = self.T(t)
            if not (ti.get("tk") == "Class" and ti.get("static")): continue
            for d in self.type_decls[t]:
                for m in d.get("Members", []):
                    if m["k"] == "MethodDeclaration" and "public" in m.get("Modifiers", []):
                        s = self.DS(m); key = s["name"]
                        if key in out and out[key] != (t, s["lua"]): self.diag(m, "error", f"public static method {key} is exported by two static classes")
                        out[key] = (t, s["lua"])
        return {k: f"{self.lua_names[t]}.{self.mname(lua)}" for k, (t, lua) in out.items()}

    # ---------------- statements
    def wrap_pre(self, fn):
        self.pre.append([])
        try:
            out = fn()
        finally:
            names = self.pre.pop()
        return ([N("local", names=names)] if names else []) + out

    def block(self, stmts):
        out = []
        for s in stmts:
            try:
                out += self.wrap_pre(lambda s=s: self.stmt(s))
            except Unsupported:
                pass
        return out

    def body_of(self, s):
        return self.block(s["Statements"]) if s["k"] == "Block" else self.block([s])

    def stmt(self, s):
        k = s["k"]; L = s["l"]
        if k == "Block": return [N("block", body=self.block(s["Statements"]), line=L)]
        if k == "EmptyStatement": return []
        if k == "LocalDeclarationStatement":
            if s.get("UsingKeyword"): self.err(s, "using declarations (IDisposable) are not in the subset")
            return self.local_decl(s["Declaration"])
        if k == "ExpressionStatement": return self.expr_stmt(s["Expression"])
        if k == "IfStatement":
            node = N("if", cond=self.expr(s["Condition"]), then=self.body_of(s["Statement"]), line=L)
            if s.get("Else"): node["else"] = self.body_of(s["Else"]["Statement"])
            return [node]
        if k == "WhileStatement":
            cond = self.expr(s["Condition"])
            return [N("while", cond=cond, body=self.loop_body(s["Statement"], []), line=L)]
        if k == "DoStatement":
            body = self.loop_body(s["Statement"], [], do_loop=True)
            return [N("repeat", body=body, cond=N("not", e=self.expr(s["Condition"])), line=L)]
        if k == "ForStatement": return self.for_(s)
        if k == "ForEachStatement": return self.foreach(s)
        if k == "SwitchStatement": return self.switch(s)
        if k == "BreakStatement":
            ctx = self.loops[-1] if self.loops else None
            if ctx and ctx["kind"] == "switch": return [N("break", line=L)]  # the switch runs inside `repeat ... until true`
            if ctx and ctx["wrapped"]: return [N("assign", targets=[N("var", name=ctx["flag"])], values=[N("bool", v=True)]), N("break", line=L)]
            return [N("break", line=L)]
        if k == "ContinueStatement":
            ctx = next((c for c in reversed(self.loops) if c["kind"] == "loop"), None)  # switches lower to if-chains
            inner = self.loops[next(i for i, c in enumerate(self.loops) if c is ctx) + 1:] if ctx else []
            if any(c["wrapped"] for c in inner): self.err(s, "`continue` inside a switch that also uses an early `break` is not supported")
            return [N("break", line=L)] if ctx and ctx["wrapped"] else [N("continue", line=L)]
        if k == "ReturnStatement":
            if self.in_ctor: return [N("return", values=[N("var", name="self")], line=L)]
            if s.get("Expression") is None: return [N("return", values=[], line=L)]
            return [N("return", values=[self.val(s["Expression"])], line=L)]
        if k == "ThrowStatement":
            if s.get("Expression") is None:
                if not self.catch_var: self.err(s, "`throw;` outside a catch block")
                return [N("raise", e=N("var", name=self.catch_var), line=L)]
            return [N("raise", e=self.expr(s["Expression"]), line=L)]
        if k == "TryStatement": return self.try_(s)
        if k == "UncheckedStatement": return [N("block", body=self.block(s["Block"]["Statements"]), line=L)]
        self.err(s, f"statement {k} is not in the C# subset")

    def local_decl(self, d):
        out = []
        for v in d["Variables"]:
            s = self.DS(v); name = self.vname(v["Identifier"])
            init = (v.get("Initializer") or {}).get("Value")
            if init is None:
                vals = [self.zero(s["ty"], v)] if self.is_struct(s["ty"]) else []
            elif init["k"] == "ArrayInitializerExpression":
                vals = [self.array_lit(init, self.T(s["ty"]).get("elem"))]
            else:
                vals = [self.val(init)]
            out.append(N("local", names=[name], values=vals, line=v["l"]))
        return out

    def jumps(self, s, found=None):
        """Does a loop body contain a `continue` for this loop (nested loops and lambdas excluded)?"""
        found = set() if found is None else found
        if not isinstance(s, dict): return found
        k = s.get("k")
        if k == "ContinueStatement": found.add("continue")
        if k == "BreakStatement": found.add("break")
        if k == "SwitchStatement":  # a break inside a switch section targets the switch
            for sec in s.get("Sections", []):
                for st in sec.get("Statements", []): found |= self.jumps(st) - {"break"}
            return found
        if k in ("ForStatement", "ForEachStatement", "WhileStatement", "DoStatement", "SimpleLambdaExpression",
                 "ParenthesizedLambdaExpression", "AnonymousMethodExpression"): return found
        for v in s.values():
            if isinstance(v, dict): self.jumps(v, found)
            elif isinstance(v, list):
                for x in v: self.jumps(x, found)
        return found

    def loop_body(self, stmt, incr, do_loop=False):
        """Body of a loop; with incrementors and a `continue`, the body runs inside `repeat ... until true` so
        `continue` (-> break) still reaches the incrementors, and `break` sets a flag checked after it."""
        wrapped = bool(incr) and "continue" in self.jumps(stmt)
        ctx = {"kind": "loop", "wrapped": wrapped, "flag": self.fresh("brk") if wrapped else None}
        self.loops.append(ctx)
        try:
            body = self.body_of(stmt)
        finally:
            self.loops.pop()
        if not wrapped: return body + incr
        if "break" not in self.jumps(stmt): return [N("repeat", body=body, cond=N("bool", v=True))] + incr
        return [N("local", names=[ctx["flag"]], values=[N("bool", v=False)]), N("repeat", body=body, cond=N("bool", v=True)),
                N("if", cond=N("var", name=ctx["flag"]), then=[N("break")])] + incr

    def for_(self, s):
        out = []
        if s.get("Declaration"): out += self.local_decl(s["Declaration"])
        for e in s.get("Initializers", []): out += self.expr_stmt(e)
        cond = self.expr(s["Condition"]) if s.get("Condition") else N("bool", v=True)
        incr = []
        for e in s.get("Incrementors", []): incr += self.expr_stmt(e)
        out.append(N("while", cond=cond, body=self.loop_body(s["Statement"], incr), line=s["l"]))
        return [N("block", body=out, line=s["l"])]

    def foreach(self, s):
        coll = s["Expression"]; ct = coll.get("t"); k = self.kind(ct); o = self.orig(ct)
        elem = s.get("elem"); name = self.vname(s["Identifier"]); L = s["l"]
        ctx = {"kind": "loop", "wrapped": False, "flag": None}
        self.loops.append(ctx)
        try:
            body = self.body_of(s["Statement"])
        finally:
            self.loops.pop()
        cx = self.expr(coll)
        if k == "str":
            tv = self.fresh("s"); i = self.fresh("i")
            return [N("block", body=[N("local", names=[tv], values=[cx]),
                    N("for_range", var=i, start=N("num", v=1), stop=N("un", op="#", e=N("var", name=tv)), inclusive=True, body=[
                        N("local", names=[name], values=[N("call", fn=N("var", name="string.byte"), args=[N("var", name=tv), N("var", name=i)])])] + body)], line=L)]
        if o == "System.Collections.Generic.Dictionary<TKey, TValue>":
            return [N("for_in", vars=["_", name], iter=N("iter_call", fn=N("call", fn=N("var", name="R.dpairs"), helper="cs_coll", args=[cx])), body=body, line=L)]
        if k == "array" or o in ("System.Collections.Generic.List<T>", "System.Collections.Generic.Dictionary<TKey, TValue>.KeyCollection",
                                 "System.Collections.Generic.Dictionary<TKey, TValue>.ValueCollection"):
            tv = self.fresh("c"); i = self.fresh("i")
            item = N("index", obj=N("var", name=tv), idx=N("var", name=i))
            return [N("block", body=[N("local", names=[tv], values=[cx]),
                    N("for_range", var=i, start=N("num", v=1), stop=N("attr", obj=N("var", name=tv), name="n"), inclusive=True, body=[
                        N("local", names=[name], values=[self.copy_if(item, elem)])] + body)], line=L)]
        self.err(s, f"foreach over {ct} is not in the subset (List<T>, T[], Dictionary<K,V>, .Keys/.Values, string)")

    def switch(self, s):
        gov = self.expr(s["Expression"]); L = s["l"]
        pre = []
        if not self.is_simple(gov):
            tv = self.fresh("sw"); pre = [N("local", names=[tv], values=[gov])]; gov = N("var", name=tv)
        branches, default = [], None
        early = any(self.early_break(sec) for sec in s["Sections"])
        for sec in s["Sections"]:
            stmts = list(sec["Statements"])
            if len(stmts) == 1 and stmts[0]["k"] == "Block" and stmts[0]["Statements"] and stmts[0]["Statements"][-1]["k"] == "BreakStatement":
                stmts = list(stmts[0]["Statements"])
            if stmts and stmts[-1]["k"] == "BreakStatement": stmts = stmts[:-1]
            elif not stmts or stmts[-1]["k"] not in ("ReturnStatement", "ThrowStatement", "ContinueStatement"):
                self.err(sec, "switch section must end with break/return/throw/continue")
            conds, is_default = [], False
            for lab in sec["Labels"]:
                if lab["k"] == "DefaultSwitchLabel": is_default = True
                elif lab["k"] == "CaseSwitchLabel": conds.append(N("bin", op="==", l=gov, r=self.expr(lab["Value"])))
                else: self.err(lab, "pattern case labels are not in the subset (constant cases only)")
            body = self.block_switch(stmts, early)
            if is_default: default = body
            else:
                c = conds[0]
                for x in conds[1:]: c = N("or", l=c, r=x)
                branches.append((c, body))
        node = default or []
        for c, b in reversed(branches):
            node = [N("if", cond=c, then=b, **({"else": node} if node else {}), line=L)]
        if early: node = [N("repeat", body=node, cond=N("bool", v=True), line=L)]
        return [N("block", body=pre + node, line=L)] if pre else node

    def early_break(self, sec):
        """A `break` for this switch anywhere but at the end of a section (nested loops/lambdas excluded)."""
        stmts = sec["Statements"]
        if len(stmts) == 1 and stmts[0]["k"] == "Block": stmts = stmts[0]["Statements"]
        stmts = stmts[:-1] if stmts and stmts[-1]["k"] == "BreakStatement" else stmts
        def walk(x):
            if not isinstance(x, dict): return False
            if x.get("k") == "BreakStatement": return True
            if x.get("k") in ("ForStatement", "ForEachStatement", "WhileStatement", "DoStatement", "SwitchStatement",
                              "SimpleLambdaExpression", "ParenthesizedLambdaExpression", "AnonymousMethodExpression"): return False
            return any(walk(v) if isinstance(v, dict) else any(walk(i) for i in v) if isinstance(v, list) else False for v in x.values())
        return any(walk(st) for st in stmts)

    def block_switch(self, stmts, early=False):
        """Section statements; a remaining `break` here targets the switch."""
        self.loops.append({"kind": "switch", "wrapped": early, "flag": None})
        try:
            return self.block(stmts)
        finally:
            self.loops.pop()

    def try_(self, s):
        if s.get("Finally"): self.err(s, "finally is not in the subset (Luau pcall cannot run it on every exit path)")
        for x in self.walk(s["Block"]):
            if x.get("k") in ("ReturnStatement", "BreakStatement", "ContinueStatement"):
                self.err(x, "return/break/continue inside try is not supported (the try body runs inside pcall)")
        body = self.block(s["Block"]["Statements"])
        catches = s.get("Catches", [])
        if len(catches) != 1: self.err(s, "exactly one catch clause is supported")
        c = catches[0]
        if c.get("Filter"): self.err(c, "exception filters (when) are not in the subset")
        decl = c.get("Declaration") or {}
        ety = (decl.get("Type") or {}).get("t", "System.Exception")
        raw = self.fresh("err"); saved = self.catch_var; self.catch_var = raw
        try:
            hb = []
            if ety != "System.Exception":
                hb.append(N("if", cond=N("bin", op="~=", l=N("attr", obj=N("call", fn=N("var", name="R.catch"), helper="cs_exc", args=[N("var", name=raw)]), name="__type"), r=N("str", v=ety)),
                            then=[N("raise", e=N("var", name=raw))]))
            if decl.get("Identifier"):
                hb.append(N("local", names=[self.vname(decl["Identifier"])], values=[N("call", fn=N("var", name="R.catch"), helper="cs_exc", args=[N("var", name=raw)])]))
            for x in self.walk(c["Block"]):
                if x.get("k") in ("ReturnStatement", "BreakStatement", "ContinueStatement"):
                    self.err(x, "return/break/continue inside catch is not supported")
            hb += self.block(c["Block"]["Statements"])
        finally:
            self.catch_var = saved
        return [N("try", body=body, handlers=[{"name": raw, "body": hb}], line=s["l"])]

    def walk(self, n):
        stack = [n]
        while stack:
            x = stack.pop()
            if not isinstance(x, dict): continue
            yield x
            for v in x.values():
                if isinstance(v, dict): stack.append(v)
                elif isinstance(v, list): stack.extend(i for i in v if isinstance(i, dict))

    # ---------------- expressions: helpers
    def num(self, v):
        if isinstance(v, bool): return N("bool", v=v)
        if isinstance(v, int): return N("num", v=v)
        if v != v: return N("num", v="(0 / 0)")
        if v in (float("inf"), float("-inf")): return N("num", v="math.huge" if v > 0 else "(-math.huge)")
        if v == 0 and str(v).startswith("-"): return N("num", v="(-0.0)")
        r = repr(v)
        return N("num", v=f"({r})" if r.startswith("-") else r)

    def const(self, cv, t, n):
        if cv is None: return N("nil")
        if isinstance(cv, bool): return N("bool", v=cv)
        if isinstance(cv, int): return N("num", v=cv)  # char code
        if cv.startswith("i:"):
            v = int(cv[2:])
            if abs(v) > 2 ** 53: self.warn_once(n, ("big", v), f"integer constant {v} is not exact in Luau (doubles)")
            return N("num", v=v)
        if cv.startswith("d:"): return self.num(float(cv[2:]))
        if cv.startswith("m:"): self.err(n, "decimal is not in the C# subset (no exact Luau representation)")
        if any(ord(c) > 127 for c in cv): self.warn_once(n, "nonascii", "non-ASCII string: Luau strings are UTF-8 bytes, so Length/indexing differ from UTF-16")
        return N("str", v=cv)

    def is_simple(self, x):
        return x["k"] in ("var", "num", "str", "bool", "nil") or (x["k"] == "attr" and self.is_simple(x["obj"]))

    def fresh_val(self, x):
        if x["k"] == "call" and x["fn"].get("name") in ("R.aget", "R.dget", "R.lget"): return False
        return x["k"] in ("call", "mcall")

    def copy_if(self, x, ty):
        if ty and self.is_struct(ty) and not self.fresh_val(x):
            return N("call", fn=N("var", name="R.copy"), helper="cs_class", args=[x])
        return x

    def H(self, name, helper, *args):
        return N("call", fn=N("var", name="R." + name), helper=helper, args=list(args))

    def iife(self, stmts):
        return N("call", fn=N("lambda", params=[], body=stmts), args=[])

    def val(self, n):
        """An expression used as a value that gets stored/passed/returned: structs are copied unless fresh."""
        return self.copy_if(self.expr(n), n.get("ct") or n.get("t"))

    def expr(self, n, conv=True):
        if "cv" in n: x = self.const(n["cv"], n.get("t"), n)
        else: x = self.expr_raw(n)
        return self.convert(x, n) if conv else x

    def convert(self, x, n):
        ct = n.get("ct"); conv = n.get("conv")
        if not ct or conv in ("lambda", "methodgroup", "null", "identity", "reference", "interpolated", None): return x
        if conv == "boxing": return self.copy_if(x, n.get("t"))
        if conv in ("numeric", "constant", "enum"): return self.numconv(x, n.get("t"), ct, n)
        if conv == "user": self.err(n, "user-defined implicit conversions are not in the subset")
        if conv == "nullable": self.err(n, "nullable value types are not in the subset")
        return x

    def wrap(self, x, k, n):
        if k == "i32": return self.H("i32", "cs_num", x)
        if k == "u32": return self.H("u32", "cs_num", x)
        if k in BITS: b, sg = BITS[k]; return self.H("wrapn", "cs_num", x, N("num", v=b), N("bool", v=sg))
        if k == "i64":
            self.warn_once(n, "i64", "long is modeled with Luau doubles: exact below 2^53, no 64-bit wraparound")
            return x
        self.err(n, f"integer type {k} is not in the subset")

    def numconv(self, x, ft, tt, n):
        fk, tk = self.kind(ft), self.kind(tt)
        if fk == tk or tk not in NUMS or fk not in NUMS:
            if "dec" in (fk, tk): self.err(n, "decimal is not in the C# subset")
            return x
        if "u64" in (fk, tk): self.err(n, "ulong is not in the C# subset (Luau numbers are doubles)")
        c = x["v"] if x["k"] == "num" and isinstance(x["v"], (int, float)) and not isinstance(x["v"], bool) else None
        if tk == "f64": return x
        if tk == "f32":
            if c is not None:
                import struct
                try: return self.num(struct.unpack("<f", struct.pack("<f", float(c)))[0])
                except OverflowError: return self.num(float("inf") if c > 0 else float("-inf"))
            return self.H("f32", "cs_num", x)
        lo, hi = RANGE[tk]
        if fk in ("f32", "f64"):
            if c is not None:
                v = 0 if c != c else int(max(min(c, 2 ** 31 - 1 if tk in BITS else hi), -2 ** 31 if tk in BITS else lo))
                return N("num", v=self.wrap_const(v, tk))
            if tk in BITS:
                return self.wrap(self.H("f2i", "cs_num", x, N("num", v=-2 ** 31), N("num", v=2 ** 31 - 1)), tk, n)
            if tk == "i64": self.warn_once(n, "i64", "long is modeled with Luau doubles: exact below 2^53, no 64-bit wraparound")
            return self.H("f2i", "cs_num", x, N("num", v=lo), N("num", v=hi))
        flo, fhi = RANGE[fk]
        if lo <= flo and fhi <= hi: return x
        if c is not None: return N("num", v=self.wrap_const(c, tk))
        return self.wrap(x, tk, n)

    def wrap_const(self, v, k):
        lo, hi = RANGE[k]; m = hi - lo + 1
        return (v - lo) % m + lo

    # ---------------- expressions
    def expr_raw(self, n):
        k = n["k"]; L = n["l"]
        if k == "ParenthesizedExpression": return self.expr(n["Expression"])
        if k in ("IdentifierName", "GenericName", "SimpleMemberAccessExpression", "MemberBindingExpression"):
            if n.get("conv") == "methodgroup" or (self.S(n) or {}).get("kind") == "Method": return self.method_group(n)
            return self.member_read(n)
        if k == "ThisExpression": return N("var", name="self")
        if k == "InvocationExpression": return self.invocation(n)
        if k in ("ObjectCreationExpression", "ImplicitObjectCreationExpression"): return self.creation(n)
        if k == "ArrayCreationExpression":
            at = n["t"]; elem = self.T(at).get("elem")
            if self.T(at).get("rank", 1) != 1: self.err(n, "multi-dimensional arrays are not in the subset (use jagged arrays)")
            if n.get("Initializer"): return self.array_lit(n["Initializer"], elem)
            sizes = n["Type"]["RankSpecifiers"][0]["Sizes"]
            size = self.expr(sizes[0])
            if self.is_struct(elem):
                return self.H("makearray", "cs_coll", size, N("nil"), N("lambda", params=[], body=[N("return", values=[self.zero(elem, n)])]))
            return self.H("makearray", "cs_coll", size, self.zero(elem, n))
        if k == "ImplicitArrayCreationExpression": return self.array_lit(n["Initializer"], self.T(n["t"]).get("elem"))
        if k == "ElementAccessExpression": return self.element_read(n)
        if k in BINARY or k in ("LogicalAndExpression", "LogicalOrExpression", "CoalesceExpression", "IsExpression", "AsExpression"):
            return self.binary(n)
        if k in ASSIGN_OPS or k == "SimpleAssignmentExpression" or k == "CoalesceAssignmentExpression":
            return self.assign(n, False)
        if k in ("PreIncrementExpression", "PreDecrementExpression", "PostIncrementExpression", "PostDecrementExpression"):
            return self.incdec(n, False)
        if k == "UnaryMinusExpression":
            s = self.S(n); rk = self.kind(s["ret"]) if s else "f64"
            if s and s.get("mk") == "UserDefinedOperator": return self.user_op(n, s, [n["Operand"]])
            x = N("un", op="-", e=self.expr(n["Operand"]))
            if rk == "i32": return self.H("i32", "cs_num", x)
            return self.H("f32", "cs_num", x) if rk == "f32" else x
        if k == "UnaryPlusExpression": return self.expr(n["Operand"])
        if k == "LogicalNotExpression": return N("not", e=self.expr(n["Operand"]))
        if k == "BitwiseNotExpression":
            rk = self.kind(n["t"]); x = N("un", op="~", e=self.expr(n["Operand"]))
            if rk == "i32": return self.H("i32", "cs_num", x)
            if rk == "u32": return x
            self.err(n, f"~ on {n['t']} is not in the subset")
        if k == "ConditionalExpression":
            return N("cond", cond=self.expr(n["Condition"]), a=self.expr(n["WhenTrue"]), b=self.expr(n["WhenFalse"]))
        if k == "CastExpression":
            inner = n["Expression"]; s = self.S(n)
            if s and s.get("kind") == "Method" and s.get("mk") == "Conversion": self.err(n, "user-defined conversions are not in the subset")
            x = self.expr(inner)
            return self.numconv(x, inner.get("ct") or inner.get("t"), n["t"], n)
        if k == "InterpolatedStringExpression": return self.interp(n)
        if k in ("SimpleLambdaExpression", "ParenthesizedLambdaExpression", "AnonymousMethodExpression"): return self.lambda_(n)
        if k == "ConditionalAccessExpression": return self.cond_access(n, False)
        if k in ("DefaultExpression", "DefaultLiteralExpression"): return self.zero(n.get("ct") or n["t"], n)
        if k == "NullLiteralExpression": return N("nil")
        if k == "SwitchExpression": return self.switch_expr(n)
        if k == "IsPatternExpression": return self.is_pattern(n)
        if k == "UncheckedExpression": return self.expr(n["Expression"])
        if k == "BaseExpression": self.err(n, "`base` is only supported as base.Member(...)")
        if k == "ArrayInitializerExpression": return self.array_lit(n, self.T(n.get("ct") or n.get("t")).get("elem"))
        self.err(n, f"expression {k} is not in the C# subset")

    def array_lit(self, init, elem):
        items = [self.copy_if(self.expr(e), elem) for e in init["Expressions"]]
        return self.H("newarray", "cs_coll", N("table", fields=[{"value": i} for i in items]), N("num", v=len(items)))

    def receiver(self, n, s):
        """Lowered receiver of a member access, or None for static members."""
        if s.get("static"): return None
        k = n["k"]
        if k in ("IdentifierName", "GenericName"): return N("var", name="self")
        if k == "MemberBindingExpression":
            if self.binding is None: self.err(n, "member binding outside ?.")
            return self.binding
        e = n["Expression"]
        if e["k"] in ("BaseExpression", "ThisExpression"): return N("var", name="self")
        return self.expr(e)

    def owner(self, s, n): return self.tvar(s["ct"], n)

    def member_read(self, n):
        s = self.S(n)
        if s is None: self.err(n, f"cannot resolve {n.get('Identifier') or n['k']} ({n.get('cand', 'no symbol')})")
        sk = s["kind"]
        if sk in ("Local", "Parameter"):
            if sk == "Parameter" and s.get("ref") not in (None, "None"): self.err(n, "ref/out parameters are not in the subset")
            return N("var", name=self.vname(s["name"]))
        if sk in ("NamedType", "Namespace"): self.err(n, f"type name {s['display']} used as a value")
        if not s.get("src"): return self.api_prop(n, s)
        recv = self.receiver(n, s)
        obj = self.owner(s, n) if recv is None else recv
        if sk in ("Field", "Event"): return N("attr", obj=obj, name=self.mname(s["name"]))
        if sk == "Property":
            if s.get("fieldlike"): return N("attr", obj=obj, name=self.prop_store(s))
            if n["k"] == "SimpleMemberAccessExpression" and n["Expression"]["k"] == "BaseExpression":
                return N("call", fn=N("attr", obj=self.owner(s, n), name="get_" + s["name"]), args=[N("var", name="self")])
            if recv is None: return N("call", fn=N("attr", obj=obj, name="get_" + s["name"]), args=[])
            return N("mcall", obj=obj, name="get_" + s["name"], args=[])
        self.err(n, f"member {s['display']} ({sk}) is not in the subset")

    def api_prop(self, n, s):
        self.check_ns(n, s)
        o = self.orig(s.get("ct")); name = s["name"]
        recv = self.receiver(n, s)
        if o == "string" and name == "Length": return N("un", op="#", e=recv)
        if name == "Count" and o in ("System.Collections.Generic.List<T>", "System.Collections.Generic.Dictionary<TKey, TValue>",
                                     "System.Collections.Generic.Dictionary<TKey, TValue>.KeyCollection",
                                     "System.Collections.Generic.Dictionary<TKey, TValue>.ValueCollection"): return N("attr", obj=recv, name="n")
        if o == "System.Array" and name == "Length": return N("attr", obj=recv, name="n")
        if o == "System.Collections.Generic.KeyValuePair<TKey, TValue>" and name in ("Key", "Value"): return N("attr", obj=recv, name=name)
        if o == "System.Exception" and name == "Message": return N("attr", obj=recv, name="Message")
        if o == "System.Collections.Generic.Dictionary<TKey, TValue>" and name in ("Keys", "Values"):
            return self.H("dkeys" if name == "Keys" else "dvalues", "cs_coll", recv)
        self.err(n, f"{s['display']} is outside the C# subset (docs/subsets/csharp.md lists the mapped System APIs)")

    def method_group(self, n):
        s = self.S(n)
        if s is None or s["kind"] != "Method": self.err(n, "cannot resolve method group")
        if not s.get("src"): self.err(n, f"method group of System API {s['display']} is not in the subset (wrap it in a lambda)")
        recv = self.receiver(n, s)
        if recv is None: return self.H("dg", "cs_dg", N("attr", obj=self.owner(s, n), name=self.mname(s["lua"])), N("nil"))
        if self.is_simple(recv): return self.H("dg", "cs_dg", N("attr", obj=recv, name=self.mname(s["lua"])), recv)
        tv = self.fresh("o")
        return self.iife([N("local", names=[tv], values=[recv]),
                          N("return", values=[self.H("dg", "cs_dg", N("attr", obj=N("var", name=tv), name=self.mname(s["lua"])), N("var", name=tv))])])

    def element_read(self, n):
        obj = n["Expression"]; ot = obj.get("t"); o = self.orig(ot); k = self.kind(ot)
        args = n["ArgumentList"]["Arguments"]
        if len(args) != 1: self.err(n, "only one-dimensional indexing is in the subset")
        x, i = self.expr(obj), self.expr(args[0]["Expression"])
        if k == "array": return self.H("aget", "cs_coll", x, i)
        if k == "str": return self.H("sindex", "cs_str", x, i)
        if o == "System.Collections.Generic.List<T>": return self.copy_if(self.H("lget", "cs_coll", x, i), n.get("t"))
        if o == "System.Collections.Generic.Dictionary<TKey, TValue>": return self.copy_if(self.H("dget", "cs_coll", x, i), n.get("t"))
        self.err(n, f"indexing {ot} is not in the subset")

    def binary(self, n):
        k = n["k"]; l, r = n.get("Left"), n.get("Right")
        if k == "LogicalAndExpression": return N("and", l=self.expr(l), r=self.expr(r))
        if k == "LogicalOrExpression": return N("or", l=self.expr(l), r=self.expr(r))
        if k == "CoalesceExpression":
            a = self.expr(l)
            if self.is_simple(a): return N("cond", cond=N("bin", op="~=", l=a, r=N("nil")), a=a, b=self.expr(r))
            tv = self.fresh("c")
            return self.iife([N("local", names=[tv], values=[a]), N("if", cond=N("bin", op="~=", l=N("var", name=tv), r=N("nil")),
                              then=[N("return", values=[N("var", name=tv)])]), N("return", values=[self.expr(r)])])
        if k == "IsExpression": return self.type_test(self.expr(l), r.get("t"), n)
        if k == "AsExpression":
            a = self.expr(l)
            if self.is_simple(a): return N("cond", cond=self.type_test(a, r.get("t"), n), a=a, b=N("nil"))
            tv = self.fresh("as"); x = N("var", name=tv)
            return self.iife([N("local", names=[tv], values=[a]), N("return", values=[N("cond", cond=self.type_test(x, r.get("t"), n), a=x, b=N("nil"))])])
        s = self.S(n)
        if s is None: self.err(n, f"cannot resolve operator {n.get('OperatorToken')}")
        if s.get("mk") == "UserDefinedOperator": return self.user_op(n, s, [l, r])
        op = BINARY[k]
        pk = self.kind(s["ps"][0]["ty"]) if s.get("ps") else "obj"
        if op in ("==", "~=", "<", "<=", ">", ">="):
            if pk == "dg": self.err(n, "delegate equality is not in the subset")
            return N("bin", op=op, l=self.expr(l), r=self.expr(r))
        rk = self.kind(s["ret"])
        if rk == "str" and op == "+": return N("bin", op="..", l=self.tostr(l), r=self.tostr(r))
        if rk == "dg" and op in ("+", "-"): return self.H("dcombine" if op == "+" else "dremove", "cs_dg", self.expr(l), self.expr(r))
        return self.arith(op, self.expr(l), self.expr(r), rk, n)

    def arith(self, op, a, b, rk, n):
        def mask(x): return N("num", v=x["v"] & 31) if x["k"] == "num" and isinstance(x["v"], int) else N("bin", op="&", l=x, r=N("num", v=31))
        if rk in ("i32", "u32"):
            w = lambda x: self.H(rk, "cs_num", x)
            if op in ("+", "-"): return w(N("bin", op=op, l=a, r=b))
            if op == "*": return w(self.H("imul", "cs_num", a, b))
            if op == "/": return self.H("idiv", "cs_num", a, b)
            if op == "%": return self.H("irem", "cs_num", a, b)
            if op in ("&", "|", "^"):
                x = N("bin", op="~" if op == "^" else op, l=a, r=b)
                return w(x) if rk == "i32" else x
            if op == "<<": return w(N("bin", op="<<", l=a, r=mask(b)))
            if op == ">>": return w(N("bin", op=">>" if rk == "i32" else "lua_shr", l=a, r=mask(b)))
            if op == ">>>": return w(N("bin", op="lua_shr", l=a, r=mask(b)))
        if rk == "i64":
            self.warn_once(n, "i64", "long is modeled with Luau doubles: exact below 2^53, no 64-bit wraparound")
            if op in ("+", "-", "*"): return N("bin", op=op, l=a, r=b)
            if op == "/": return self.H("idiv", "cs_num", a, b)
            if op == "%": return self.H("irem", "cs_num", a, b)
            self.err(n, f"operator {op} on long is not in the subset")
        if rk in ("f64", "f32"):
            x = N("call", fn=N("var", name="math.fmod"), args=[a, b]) if op == "%" else N("bin", op=op, l=a, r=b) if op in ("+", "-", "*", "/") else None
            if x is None: self.err(n, f"operator {op} on floating point is not in C#")
            return self.H("f32", "cs_num", x) if rk == "f32" else x
        if rk == "bool":
            if op == "^": return N("bin", op="~=", l=a, r=b)
            if op in ("&", "|"):  # non-short-circuit: both operands are evaluated
                return N("call", fn=N("lambda", params=["a", "b"], body=[N("return", values=[N("and" if op == "&" else "or", l=N("var", name="a"), r=N("var", name="b"))])]), args=[a, b])
        self.err(n, f"operator {op} on {rk} is not in the subset")

    def user_op(self, n, s, operands):
        return N("call", fn=N("attr", obj=self.owner(s, n), name=self.mname(s["lua"])), args=[self.val(x) for x in operands])

    def type_test(self, x, ty, n):
        k = self.kind(ty); ti = self.T(ty)
        if k == "str": return N("bin", op="==", l=N("call", fn=N("var", name="type"), args=[x]), r=N("str", v="string"))
        if ti.get("tk") == "Interface" and ti.get("src"): return self.H("isiface", "cs_class", x, N("str", v=self.orig(ty)))
        if ti.get("src") and ti.get("tk") in ("Class", "Struct"): return self.H("is", "cs_class", x, self.tvar(ty, n))
        self.err(n, f"type test against {ty} is not in the subset (source classes, interfaces and string only)")

    def is_pattern(self, n):
        x = self.expr(n["Expression"]); p = n["Pattern"]
        def test(p, x):
            pk = p["k"]
            if pk == "ConstantPattern": return N("bin", op="==", l=x, r=self.expr(p["Expression"]))
            if pk == "TypePattern": return self.type_test(x, p["Type"]["t"], p)
            if pk == "NotPattern" or (pk == "UnaryPattern"): return N("not", e=test(p["Pattern"], x))
            if pk == "DeclarationPattern":
                d = p["Designation"]
                if d["k"] == "DiscardDesignation": return self.type_test(x, p["Type"]["t"], p)
                name = self.vname(d["Identifier"])
                if not self.pre: self.err(n, "declaration patterns are only supported inside statements")
                self.pre[-1].append(name)
                return self.iife([N("if", cond=self.type_test(x, p["Type"]["t"], p), then=[
                    N("assign", targets=[N("var", name=name)], values=[x]), N("return", values=[N("bool", v=True)])]),
                    N("return", values=[N("bool", v=False)])])
            self.err(p, f"pattern {pk} is not in the subset")
        if self.is_simple(x): return test(p, x)
        tv = self.fresh("p")
        return self.iife([N("local", names=[tv], values=[x]), N("return", values=[test(p, N("var", name=tv))])])

    def switch_expr(self, n):
        gov = self.expr(n["GoverningExpression"])
        tv = self.fresh("sw")
        out = [N("return", values=[N("call", fn=N("var", name="error"), args=[self.H("exc", "cs_exc", N("str", v="System.Runtime.CompilerServices.SwitchExpressionException"), N("str", v="Non-exhaustive switch expression failed to match its input."))])])]
        for arm in reversed(n["Arms"]):
            if arm.get("WhenClause"): self.err(arm, "`when` clauses are not in the subset")
            p = arm["Pattern"]; v = [N("return", values=[self.val(arm["Expression"])])]
            if p["k"] == "DiscardPattern": out = v; continue
            if p["k"] != "ConstantPattern": self.err(p, "only constant and discard patterns are supported in switch expressions")
            out = [N("if", cond=N("bin", op="==", l=N("var", name=tv), r=self.expr(p["Expression"])), then=v, **({"else": out} if out else {}))]
        return self.iife([N("local", names=[tv], values=[gov])] + out)

    # ---------------- assignment
    def lvalue(self, n, setup):
        """-> (getter node, setter(value) -> stmts); receivers/indices evaluated once (temps appended to setup)."""
        def simp(x):
            if self.is_simple(x): return x
            tv = self.fresh("r"); setup.append(N("local", names=[tv], values=[x])); return N("var", name=tv)
        k = n["k"]
        if k == "ParenthesizedExpression": return self.lvalue(n["Expression"], setup)
        if k == "ElementAccessExpression":
            obj = n["Expression"]; ot = obj.get("t"); o = self.orig(ot)
            x = simp(self.expr(obj)); i = simp(self.expr(n["ArgumentList"]["Arguments"][0]["Expression"]))
            if self.kind(ot) == "array": g, sname = "aget", "aset"
            elif o == "System.Collections.Generic.List<T>": g, sname = "lget", "lset"
            elif o == "System.Collections.Generic.Dictionary<TKey, TValue>": g, sname = "dget", "dset"
            else: self.err(n, f"assignment through an indexer of {ot} is not in the subset")
            return self.H(g, "cs_coll", x, i), lambda v: [N("expr", e=self.H(sname, "cs_coll", x, i, v))]
        s = self.S(n)
        if s is None: self.err(n, "cannot resolve assignment target")
        sk = s["kind"]
        if sk in ("Local", "Parameter"):
            v = N("var", name=self.vname(s["name"]))
            return v, lambda val: [N("assign", targets=[v], values=[val])]
        if not s.get("src"): self.err(n, f"assignment to {s['display']} is not in the subset")
        recv = self.receiver(n, s)
        obj = self.owner(s, n) if recv is None else simp(recv)
        if sk in ("Field", "Event") or (sk == "Property" and s.get("fieldlike")):
            node = N("attr", obj=obj, name=self.prop_store(s) if sk == "Property" else self.mname(s["name"]))
            return node, lambda val: [N("assign", targets=[node], values=[val])]
        if sk == "Property":
            if recv is None:
                return (N("call", fn=N("attr", obj=obj, name="get_" + s["name"]), args=[]),
                        lambda val: [N("expr", e=N("call", fn=N("attr", obj=obj, name="set_" + s["name"]), args=[val]))])
            return (N("mcall", obj=obj, name="get_" + s["name"], args=[]),
                    lambda val: [N("expr", e=N("mcall", obj=obj, name="set_" + s["name"], args=[val]))])
        self.err(n, f"cannot assign to {s['display']}")

    def finish(self, setup, setter, value, as_stmt, ret_old=None):
        if as_stmt:
            body = setup + setter(value)
            return [N("block", body=body)] if setup else body
        tv = self.fresh("v")
        stmts = setup + [N("local", names=[tv], values=[value])] + setter(N("var", name=tv)) + [N("return", values=[ret_old or N("var", name=tv)])]
        return self.iife(stmts)

    def assign(self, n, as_stmt):
        k = n["k"]; left, right = n["Left"], n["Right"]; lt = left.get("t")
        setup = []
        get, setter = self.lvalue(left, setup)
        if k == "SimpleAssignmentExpression":
            if right["k"] == "ArrayInitializerExpression": value = self.array_lit(right, self.T(lt).get("elem"))
            else: value = self.val(right)
        elif k == "CoalesceAssignmentExpression":
            if not as_stmt: self.err(n, "??= inside an expression is not supported")
            return setup + [N("if", cond=N("bin", op="==", l=get, r=N("nil")), then=setter(self.val(right)))]
        else:
            op = ASSIGN_OPS[k]; s = self.S(n); lk = self.kind(lt)
            if lk == "dg" or (s and s.get("kind") == "Event") or (s and s.get("mk") in ("EventAdd", "EventRemove")):
                value = self.H("dcombine" if op == "+" else "dremove", "cs_dg", get, self.expr(right))
            elif lk == "str" and op == "+":
                value = N("bin", op="..", l=N("or", l=get, r=N("str", v="")), r=self.tostr(right))
            elif s and s.get("mk") == "UserDefinedOperator":
                value = N("call", fn=N("attr", obj=self.owner(s, n), name=self.mname(s["lua"])), args=[get, self.val(right)])
            else:
                if not s or not s.get("ps"): self.err(n, "cannot resolve compound operator")
                a = self.numconv(get, lt, s["ps"][0]["ty"], n)
                b = self.numconv(self.expr(right, conv=False), right.get("t"), s["ps"][1]["ty"], n)
                value = self.numconv(self.arith(op, a, b, self.kind(s["ret"]), n), s["ret"], lt, n)
        return self.finish(setup, setter, value, as_stmt)

    def incdec(self, n, as_stmt):
        k = n["k"]; operand = n["Operand"]; t = operand.get("t"); kk = self.kind(t)
        s = self.S(n)
        if s and s.get("mk") == "UserDefinedOperator": self.err(n, "user-defined ++/-- are not in the subset")
        setup = []
        get, setter = self.lvalue(operand, setup)
        op = "+" if "Increment" in k else "-"
        def step(x):
            y = N("bin", op=op, l=x, r=N("num", v=1))
            if kk in ("i32", "u32") or kk in BITS: return self.wrap(y, kk, n)
            if kk == "f32": return self.H("f32", "cs_num", y)
            if kk == "i64": self.warn_once(n, "i64", "long is modeled with Luau doubles: exact below 2^53, no 64-bit wraparound")
            if kk not in NUMS: self.err(n, f"++/-- on {t} is not in the subset")
            return y
        if as_stmt or k.startswith("Pre"): return self.finish(setup, setter, step(get), as_stmt)
        old = self.fresh("o")
        return self.iife(setup + [N("local", names=[old], values=[get])] + setter(step(N("var", name=old))) + [N("return", values=[N("var", name=old)])])

    def expr_stmt(self, e):
        k = e["k"]
        if k in ASSIGN_OPS or k in ("SimpleAssignmentExpression", "CoalesceAssignmentExpression"): return self.assign(e, True)
        if k in ("PreIncrementExpression", "PreDecrementExpression", "PostIncrementExpression", "PostDecrementExpression"): return self.incdec(e, True)
        if k == "ConditionalAccessExpression": return self.cond_access(e, True)
        x = self.expr(e)
        if x["k"] in ("call", "mcall"): return [N("expr", e=x, line=e["l"])]
        return [N("local", names=["_"], values=[x], line=e["l"])]

    # ---------------- calls
    def args(self, n, s):
        arglist = (n.get("ArgumentList") or {}).get("Arguments", [])
        ps = s.get("ps", [])
        out = [None] * len(ps)
        for i, a in enumerate(arglist):
            if a.get("RefKindKeyword"): self.err(a, f"`{a['RefKindKeyword']}` arguments are not in the subset")
            if a.get("NameColon"):
                name = a["NameColon"]["Name"]["Identifier"]
                if i >= len(ps) or ps[i]["name"] != name: self.err(a, "named arguments out of position are not supported")
            if i >= len(ps) or ps[i].get("params"): self.err(a, "params arrays are not in the subset")
            out[i] = self.copy_if(self.expr(a["Expression"]), ps[i]["ty"])
        for i, x in enumerate(out):
            if x is None:
                if "default" not in ps[i]: self.err(n, f"missing argument {ps[i]['name']}")
                out[i] = self.numconv(self.const(ps[i]["default"], ps[i]["ty"], n), ps[i]["ty"], ps[i]["ty"], n)
        return out

    def invocation(self, n):
        s = self.S(n); e = n["Expression"]
        if s is None: self.err(n, f"cannot resolve call ({n.get('cand', 'no symbol')})")
        if s.get("mk") == "DelegateInvoke":
            d = e["Expression"] if e["k"] == "SimpleMemberAccessExpression" and e["Name"]["Identifier"] == "Invoke" else e
            if e["k"] == "MemberBindingExpression": d_x = self.binding
            else: d_x = self.expr(d)
            return self.H("dinvoke", "cs_dg", d_x, *self.args(n, s))
        if not s.get("src"): return self.api_call(n, s)
        args = self.args(n, s)
        fn_name = self.mname(s["lua"])
        if s.get("ext"):
            return N("call", fn=N("attr", obj=self.owner(s, n), name=fn_name), args=[self.expr(e["Expression"])] + args)
        if s.get("static"): return N("call", fn=N("attr", obj=self.owner(s, n), name=fn_name), args=args)
        if e["k"] == "SimpleMemberAccessExpression" and e["Expression"]["k"] == "BaseExpression":
            return N("call", fn=N("attr", obj=self.owner(s, n), name=fn_name), args=[N("var", name="self")] + args)
        recv = self.receiver(e, s)
        return N("mcall", obj=recv, name=fn_name, args=args)

    def api_call(self, n, s):
        if self.orig(s.get("ct")) != "System.Linq.Enumerable": self.check_ns(n, s)
        o = self.orig(s.get("ct")); name = s["name"]; e = n["Expression"]
        arglist = (n.get("ArgumentList") or {}).get("Arguments", [])
        def recv():
            if e["k"] == "MemberBindingExpression": return self.binding
            if e["k"] != "SimpleMemberAccessExpression": self.err(n, f"{s['display']}: unsupported call form")
            return self.expr(e["Expression"])
        def A(i): return self.copy_if(self.expr(arglist[i]["Expression"]), s["ps"][i]["ty"] if i < len(s["ps"]) else None)
        def AN(i): return self.expr(arglist[i]["Expression"], conv=False)
        argn = len(arglist)
        if any(a.get("RefKindKeyword") for a in arglist) and not (name == "TryGetValue"):
            self.err(n, "ref/out arguments are not in the subset")
        if o == "System.Console" and name in ("WriteLine", "Write"):
            if argn > 1: self.err(n, f"Console.{name} with a composite format is not in the subset (use $\"...\")")
            if name == "Write" and not argn: self.err(n, "Console.Write() needs an argument")
            # Roblox has no stdout: Write buffers until the next WriteLine, which prints one line
            return self.H(name.lower(), "cs_console", self.tostr(arglist[0]["Expression"]) if argn else N("str", v=""))
        if o in ("System.Math", "System.MathF"): return self.math(n, s, o == "System.MathF", [A(i) for i in range(argn)])
        if name == "ToString" and s.get("static") is False:
            r = recv(); rt = e["Expression"].get("t") if e["k"] == "SimpleMemberAccessExpression" else None
            if argn == 0: return self.tostr_node(r, rt, n)
            fmt = arglist[0]["Expression"].get("cv")
            if not isinstance(fmt, str): self.err(n, "ToString(format) needs a constant format string")
            return self.fmt(r, rt, fmt, n)
        if o == "string":
            if name == "IsNullOrEmpty":
                a = A(0)
                if not self.is_simple(a): self.err(n, "string.IsNullOrEmpty needs a simple argument")
                return N("or", l=N("bin", op="==", l=a, r=N("nil")), r=N("bin", op="==", l=a, r=N("str", v="")))
            if name == "Join":
                et = self.T(arglist[1]["Expression"].get("t")).get("args", [None])[0] if self.kind(arglist[1]["Expression"].get("t")) != "array" else self.T(arglist[1]["Expression"].get("t")).get("elem")
                if argn != 2 or self.kind(et) != "str": self.err(n, "string.Join is supported for (string, List<string>/string[]) only")
                return self.H("sjoin", "cs_str", A(0), A(1))
            r = recv()
            if name == "Substring": return self.H("substr", "cs_str", r, *[A(i) for i in range(argn)])
            if name in ("ToUpper", "ToLower", "ToUpperInvariant", "ToLowerInvariant") and argn == 0:
                return N("call", fn=N("var", name="string.upper" if "Upper" in name else "string.lower"), args=[r])
            if name == "Contains" and argn == 1 and self.kind(s["ps"][0]["ty"]) == "str":
                return N("bin", op="~=", l=N("call", fn=N("var", name="string.find"), args=[r, A(0), N("num", v=1), N("bool", v=True)]), r=N("nil"))
            if name in ("StartsWith", "EndsWith") and argn == 1: return self.H(name.lower(), "cs_str", r, A(0))
            if name == "IndexOf" and argn == 1: return self.H("sfind", "cs_str", r, A(0))
            if name == "Replace" and argn == 2 and self.kind(s["ps"][0]["ty"]) == "str": return self.H("sreplace", "cs_str", r, A(0), A(1))
            if name == "Trim" and argn == 0: return self.H("trim", "cs_str", r)
            if name in ("PadLeft", "PadRight"): return self.H("pad", "cs_str", r, A(0), A(1) if argn > 1 else N("nil"), N("bool", v=name == "PadLeft"))
            if name == "Equals" and argn == 1: return N("bin", op="==", l=r, r=A(0))
        if o == "System.Collections.Generic.List<T>":
            et = self.T(s["ct"]).get("args", [None])[0]
            if name in ("Contains", "IndexOf", "Remove") and self.is_struct(et): self.err(n, f"List<{et}>.{name} uses value equality of structs; not in the subset")
            if name == "Find" and self.kind(et) in NUMS | {"bool", "struct"}: self.err(n, "List<T>.Find on value types returns default(T); not in the subset")
            if name == "Sort":
                if argn == 0 and self.kind(et) not in NUMS: self.err(n, f"List<{et}>.Sort() uses the default comparer (culture-sensitive for strings); pass a Comparison")
                if argn == 1 and self.kind(s["ps"][0]["ty"]) != "dg": self.err(n, "Sort(IComparer) is not in the subset; pass a Comparison<T> lambda")
                return self.H("introsort", "cs_coll", recv(), *[A(i) for i in range(argn)])
            if name in ("Add", "AddRange", "Insert", "RemoveAt", "Remove", "Clear", "Contains", "IndexOf", "ToArray", "Find", "FindIndex",
                        "Exists", "TrueForAll", "RemoveAll", "ForEach") or (name == "Reverse" and argn == 0):
                return N("mcall", obj=recv(), name=name, args=[A(i) for i in range(argn)])
        if o == "System.Collections.Generic.Dictionary<TKey, TValue>":
            kt = self.T(s["ct"]).get("args", [None])[0]
            if self.kind(kt) in ("struct", "f32", "f64"): self.err(n, f"Dictionary keys of type {kt} are not in the subset")
            if name == "TryGetValue": return self.try_get(n, recv(), arglist)
            if name in ("Add", "ContainsKey", "ContainsValue", "Clear") or (name == "Remove" and argn == 1):
                return N("mcall", obj=recv(), name=name, args=[A(i) for i in range(argn)])
        if o == "System.Linq.Enumerable" and s.get("ext"):
            src = e["Expression"]; st = src.get("t")
            if not (self.kind(st) == "array" or self.orig(st) == "System.Collections.Generic.List<T>"):
                self.err(n, "LINQ is supported on List<T>/T[] only")
            if name in ("Any", "All", "Count") and argn <= 1: return self.H("lq_" + name.lower(), "cs_coll", self.expr(src), *[A(i) for i in range(argn)])
            if name == "Sum" and argn == 0 and self.kind(s["ret"]) in ("i32", "f64"): return self.H("lq_sum", "cs_coll", self.expr(src)) if self.kind(s["ret"]) == "f64" else self.H("i32", "cs_num", self.H("lq_sum", "cs_coll", self.expr(src)))
            self.err(n, f"LINQ {name} is not in the subset (Any, All, Count, Sum only)")
        if o == "System.Array" and name == "Sort" and argn in (1, 2):
            return self.H("introsort", "cs_coll", A(0), *([A(1)] if argn == 2 else []))
        if o == "object" and name == "ReferenceEquals": return N("call", fn=N("var", name="rawequal"), args=[A(0), A(1)])
        if name == "Equals" and argn == 1 and self.kind(s.get("ct")) in NUMS | {"bool", "char", "str"}:
            return N("bin", op="==", l=recv(), r=A(0))
        self.err(n, f"{s['display']} is outside the C# subset (docs/subsets/csharp.md lists the mapped System APIs)")

    def try_get(self, n, d, arglist):
        if len(arglist) != 2: self.err(n, "TryGetValue(key, out value)")
        out = arglist[1]["Expression"]
        if out["k"] == "DeclarationExpression":
            name = self.vname(out["Designation"]["Identifier"])
            if not self.pre: self.err(n, "out var is only supported inside statements")
            self.pre[-1].append(name)
            target = N("var", name=name)
        else:
            s = self.S(out)
            if not s or s["kind"] not in ("Local", "Parameter"): self.err(n, "TryGetValue: the out argument must be a local")
            target = N("var", name=self.vname(s["name"]))
        ok, v = self.fresh("ok"), self.fresh("val")
        return self.iife([N("local", names=[ok, v], values=[N("mcall", obj=d, name="TryGetValue", args=[self.expr(arglist[0]["Expression"])])]),
                          N("assign", targets=[target], values=[N("cond", cond=N("var", name=ok), a=N("var", name=v), b=self.zero(out.get("t"), n))]),
                          N("return", values=[N("var", name=ok)])])

    def math(self, n, s, single, a):
        name = s["name"]; rk = self.kind(s["ret"])
        f32 = (lambda x: self.H("f32", "cs_num", x)) if rk == "f32" else (lambda x: x)
        def mf(fn, *xs): return N("call", fn=N("var", name="math." + fn), args=list(xs))
        if name in ("Sin", "Cos", "Tan", "Asin", "Acos", "Atan", "Exp", "Log", "Log10", "Atan2", "Sinh", "Cosh", "Tanh"):
            self.warn_once(n, "transcendental", "Math.Sin/Cos/Exp/... call the C runtime on both sides; results can differ in the last bit across platforms")
            if name == "Log" and len(a) == 2: return f32(N("bin", op="/", l=mf("log", a[0]), r=mf("log", a[1])))
            return f32(mf(name.lower(), *a))
        if name == "Sqrt": return f32(mf("sqrt", a[0]))
        if name == "Pow": return f32(N("bin", op="^", l=a[0], r=a[1]))
        if name == "Abs": return mf("abs", a[0])
        if name in ("Floor", "Ceiling"):
            if rk not in ("f64", "f32"): self.err(n, f"Math.{name} overload is not in the subset")
            return mf("floor" if name == "Floor" else "ceil", a[0])
        if name in ("Min", "Max"):
            if rk in ("f64", "f32"): return self.H("dmin" if name == "Min" else "dmax", "cs_num", a[0], a[1])
            return mf(name.lower(), a[0], a[1])
        if name == "Clamp": return mf("clamp", a[0], a[1], a[2])
        if name == "Round" and len(a) == 1: return self.H("round", "cs_num", a[0])
        if name == "Truncate": return self.H("trunc", "cs_num", a[0])
        if name == "Sign": return self.H("sign", "cs_num", a[0])
        self.err(n, f"{s['display']} is not mapped (see docs/subsets/csharp.md)")

    def creation(self, n):
        t = n.get("t"); s = self.S(n); o = self.orig(t); ti = self.T(t)
        init = n.get("Initializer")
        if o in self.type_decls:
            tv = self.tvar(t, n)
            if ti.get("tk") == "Struct" and (s is None or s.get("implicit")): x = N("call", fn=N("attr", obj=tv, name="__alloc"), args=[])
            else:
                if s is None: self.err(n, f"cannot resolve constructor of {t}")
                x = N("call", fn=N("attr", obj=tv, name=self.ctor_name(s)), args=[N("call", fn=N("attr", obj=tv, name="__alloc"), args=[])] + self.args(n, s))
            if init:
                if init["k"] != "ObjectInitializerExpression": self.err(init, "collection initializers on source types are not supported")
                tvn = self.fresh("o"); stmts = [N("local", names=[tvn], values=[x])]
                saved = self.binding; self.binding = N("var", name=tvn)
                try:
                    for a in init["Expressions"]:
                        if a["k"] != "SimpleAssignmentExpression": self.err(a, "object initializer entries must be `Member = value`")
                        setup = []
                        _, setter = self.lvalue(dict(a["Left"], k="MemberBindingExpression"), setup)
                        stmts += setup + setter(self.val(a["Right"]))
                finally:
                    self.binding = saved
                return self.iife(stmts + [N("return", values=[N("var", name=tvn)])])
            return x
        if o == "System.Collections.Generic.List<T>":
            et = ti.get("args", [None])[0]
            if init:
                items = [self.copy_if(self.expr(x), et) for x in init["Expressions"]]
                return self.H("newlist", "cs_coll", N("table", fields=[{"value": i} for i in items]), N("num", v=len(items)))
            args = (n.get("ArgumentList") or {}).get("Arguments", [])
            if args and self.kind(args[0]["Expression"].get("t")) not in INTS:
                return self.H("listfrom", "cs_coll", self.expr(args[0]["Expression"]))
            return self.H("newlist", "cs_coll", N("table", fields=[]), N("num", v=0))
        if o == "System.Collections.Generic.Dictionary<TKey, TValue>":
            if (n.get("ArgumentList") or {}).get("Arguments"): self.err(n, "Dictionary constructor arguments are not in the subset")
            x = self.H("newdict", "cs_coll")
            if not init: return x
            tvn = self.fresh("d"); stmts = [N("local", names=[tvn], values=[x])]
            for a in init["Expressions"]:
                if a["k"] == "ComplexElementInitializerExpression":
                    stmts.append(N("expr", e=N("mcall", obj=N("var", name=tvn), name="Add", args=[self.val(v) for v in a["Expressions"]])))
                elif a["k"] == "SimpleAssignmentExpression" and a["Left"]["k"] == "ImplicitElementAccess":
                    stmts.append(N("expr", e=self.H("dset", "cs_coll", N("var", name=tvn), self.expr(a["Left"]["ArgumentList"]["Arguments"][0]["Expression"]), self.val(a["Right"]))))
                else: self.err(a, "unsupported dictionary initializer entry")
            return self.iife(stmts + [N("return", values=[N("var", name=tvn)])])
        if ti.get("ns") == "System" and (ti.get("name") or "").endswith("Exception"):
            args = (n.get("ArgumentList") or {}).get("Arguments", [])
            if len(args) > 1: self.err(n, "exceptions take at most a message")
            return self.H("exc", "cs_exc", N("str", v=self.fullname(t)), *([self.expr(args[0]["Expression"])] if args else []))
        sym = self.S(n) or {"display": t, "ns": ti.get("ns")}
        self.check_ns(n, sym)
        if o == "System.Random": self.err(n, "System.Random is not in the subset: write a deterministic PRNG (e.g. an int LCG) in the game")
        self.err(n, f"creating {t} is outside the C# subset")

    # ---------------- strings
    def tostr(self, n):
        """string.Concat / interpolation semantics for an operand node (pre-conversion type decides the format)."""
        if n.get("k") == "NullLiteralExpression": return N("str", v="")
        return self.tostr_node(self.expr(n, conv=False), n.get("t"), n)

    def tostr_node(self, x, t, n):
        k = self.kind(t); ti = self.T(t)
        if k == "str":
            if x["k"] == "str" or (x["k"] == "bin" and x["op"] == "..") or (x["k"] == "call" and x["fn"].get("name", "").startswith(("string.", "R.", "utf8."))):
                return x  # literals, concatenations and mapped string APIs are never null
            return N("or", l=x, r=N("str", v=""))
        if ti.get("tk") == "Enum":
            if ti.get("src"): return self.H("enumname", "cs_str", self.tvar(t, n), x)
            self.err(n, f"ToString of System enum {t} is not mapped")
        if k == "char": return N("call", fn=N("var", name="utf8.char"), args=[x])
        if k in INTS: return N("call", fn=N("var", name="string.format"), args=[N("str", v="%d"), x])
        if k == "bool": return self.H("bstr", "cs_str", x)
        if k == "f64": return self.H("dstr", "cs_str", x)
        if k == "f32": return self.H("fstr", "cs_str", x)
        if k == "none": return N("str", v="")
        return self.H("ostr", "cs_str", x)

    def fmt(self, x, t, spec, n):
        import re
        m = re.fullmatch(r"([FfDdXx])(\d*)", spec or "")
        if not m: self.err(n, f"format \"{spec}\" is not in the subset (F<n>, D<n>, X<n>)")
        c, d = m[1], m[2]; k = self.kind(t)
        if c in "Ff":
            if k not in NUMS: self.err(n, "F format needs a number")
            return self.H("fmtF", "cs_str", x, N("num", v=int(d) if d else 2))
        if k not in INTS: self.err(n, f"{c} format needs an integer")
        if c in "Dd": return self.H("fmtD", "cs_str", x, N("num", v=int(d or 0)))
        return self.H("fmtX", "cs_str", x, N("num", v=int(d or 0)), N("bool", v=c == "X"))

    def interp(self, n):
        parts = []
        for c in n["Contents"]:
            if c["k"] == "InterpolatedStringText": parts.append(N("str", v=c.get("TextToken", ""))); continue
            e = c["Expression"]
            fc = c.get("FormatClause")
            x = self.fmt(self.expr(e, conv=False), e.get("t"), fc["FormatStringToken"], c) if fc else self.tostr(e)
            al = c.get("AlignmentClause")
            if al:
                w = al["Value"].get("cv")
                if not (isinstance(w, str) and w.startswith("i:")): self.err(c, "alignment must be a constant")
                x = self.H("align", "cs_str", x, N("num", v=int(w[2:])))
            parts.append(x)
        if not parts: return N("str", v="")
        acc = parts[0]
        for p in parts[1:]: acc = N("bin", op="..", l=acc, r=p)
        return acc if len(parts) > 1 or acc["k"] == "str" else N("bin", op="..", l=N("str", v=""), r=acc)

    # ---------------- lambdas and ?.
    def lambda_(self, n):
        dt = n.get("ct") or n.get("t")
        inv = self.T(dt).get("invoke")
        if inv is None: self.err(n, "lambda without a delegate type")
        ret_void = self.syms[inv]["ret"] == "void"
        if n["k"] == "SimpleLambdaExpression": ps = [n["Parameter"]]
        else: ps = (n.get("ParameterList") or {}).get("Parameters", [])
        params = [self.vname(p["Identifier"]) for p in ps]
        saved = (self.loops, self.in_ctor, self.catch_var)
        self.loops, self.in_ctor, self.catch_var = [], False, None
        try:
            if n.get("Block"): body = self.block(n["Block"]["Statements"])
            else:
                e = n["ExpressionBody"]
                body = self.wrap_pre(lambda: self.expr_stmt(e) if ret_void else [N("return", values=[self.val(e)])])
        finally:
            self.loops, self.in_ctor, self.catch_var = saved
        return self.H("dg", "cs_dg", N("lambda", params=params, body=body), N("nil"))

    def cond_access(self, n, as_stmt):
        a = self.expr(n["Expression"]); pre = []
        if not self.is_simple(a):
            tv = self.fresh("c"); pre = [N("local", names=[tv], values=[a])]; a = N("var", name=tv)
        saved = self.binding; self.binding = a
        try:
            w = n["WhenNotNull"]
            if w["k"] == "InvocationExpression" and (self.S(w) or {}).get("mk") == "DelegateInvoke":
                call = self.H("dinvoke_opt", "cs_dg", a, *self.args(w, self.S(w)))
                if as_stmt: return pre + [N("expr", e=call)]
                return self.iife(pre + [N("return", values=[call])]) if pre else call
            inner = self.expr_stmt(w) if as_stmt else self.expr(w)
        finally:
            self.binding = saved
        if as_stmt: return pre + [N("if", cond=N("bin", op="~=", l=a, r=N("nil")), then=inner)]
        x = N("cond", cond=N("bin", op="==", l=a, r=N("nil")), a=N("nil"), b=inner)
        return self.iife(pre + [N("return", values=[x])]) if pre else x


BINARY = {"AddExpression": "+", "SubtractExpression": "-", "MultiplyExpression": "*", "DivideExpression": "/", "ModuloExpression": "%",
          "LeftShiftExpression": "<<", "RightShiftExpression": ">>", "UnsignedRightShiftExpression": ">>>", "BitwiseAndExpression": "&",
          "BitwiseOrExpression": "|", "ExclusiveOrExpression": "^", "EqualsExpression": "==", "NotEqualsExpression": "~=",
          "LessThanExpression": "<", "LessThanOrEqualExpression": "<=", "GreaterThanExpression": ">", "GreaterThanOrEqualExpression": ">="}
ASSIGN_OPS = {"AddAssignmentExpression": "+", "SubtractAssignmentExpression": "-", "MultiplyAssignmentExpression": "*",
              "DivideAssignmentExpression": "/", "ModuloAssignmentExpression": "%", "AndAssignmentExpression": "&",
              "OrAssignmentExpression": "|", "ExclusiveOrAssignmentExpression": "^", "LeftShiftAssignmentExpression": "<<",
              "RightShiftAssignmentExpression": ">>", "UnsignedRightShiftAssignmentExpression": ">>>"}
CS_HELPERS["cs_console"] = ((), """local cbuf = {}
function R.write(s) cbuf[#cbuf + 1] = s end
function R.writeline(s) print(table.concat(cbuf) .. s) table.clear(cbuf) end""")
REJECT["EventDeclaration"] = "events with custom add/remove accessors"
CS_HELPERS["cs_str"] = (CS_HELPERS["cs_str"][0], CS_HELPERS["cs_str"][1] + """
function R.enumname(e, v)
\tlocal best = nil
\tfor k, x in e do if x == v and (best == nil or k < best) then best = k end end
\treturn best or string.format("%d", v)
end""")


def compile_cs(src: str, name: str = "main"):
    """Returns (luau_source_or_None, uir_document_or_None, diagnostics). None when any error diagnostic was raised."""
    from . import luau_dyn, uir
    for k, v in CS_HELPERS.items(): luau_dyn.HELPERS.setdefault(k, v)
    if not sdk(): return None, None, [{"level": "error", "line": 0, "msg": "dotnet SDK not found (tools/dotnet): the C# frontend needs Roslyn"}]
    dump = roslyn_dump(src)
    diags = [{"level": d["level"], "line": d["line"], "msg": "C# compiler: " + d["msg"]} for d in dump["diags"]]
    if any(d["level"] == "error" for d in diags): return None, None, diags
    front = CsFront(dump)
    try:
        mod = front.module(dump["root"], name)
        exports = front.exports()
    except Unsupported:
        mod, exports = None, {}
    diags += front.diags
    if mod is None: return None, None, diags
    doc = uir.new({"lang": "C#", "module": name})
    doc["code"]["modules"].append(mod)
    doc["diagnostics"] = diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("frontend produced invalid UIR: " + "; ".join(errs[:5]))
    if any(d["level"] == "error" for d in diags): return None, doc, diags
    code = luau_dyn.emit_module(mod, None)
    key = lambda k: k if k not in luau_dyn.LUAU_KW else f'["{k}"]'
    code += "return {" + ", ".join(f"{key(k)} = {v}" for k, v in sorted(exports.items())) + "}\n"
    return code, doc, diags
