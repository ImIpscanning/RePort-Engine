"""dyn-1 (Universal IR v3 code dialect) -> Luau.

Every language difference the emitter cannot settle statically becomes a call into a small, named runtime helper that
is emitted into the module (only the helpers used, with their dependencies). Helpers are plain Luau: the generated
module needs nothing at run time besides itself."""
import re
from .uir import DYN_BINOPS

LUAU_KW = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in", "local", "nil", "not",
           "or", "repeat", "return", "then", "true", "until", "while"}  # continue/type/export are contextual in Luau

# name -> (deps, source). `R` is the helper table local to the module.
HELPERS = {
    "list_mt": ((), """local PyList = {}
PyList.__index = PyList
R.PyList = PyList
local function newlist(t) return setmetatable(t, PyList) end
R.list = newlist
local function checkidx(t, i, n)
\tif type(i) ~= "number" or i % 1 ~= 0 then error("TypeError: list indices must be integers", 3) end
\tif i < 0 then i += n end
\tif i < 0 or i >= n then error("IndexError: list index out of range", 3) end
\treturn i + 1
end
R.checkidx = checkidx
function PyList.append(t, v) t[#t + 1] = v end
function PyList.pop(t, i)
\tlocal n = #t
\tif n == 0 then error("IndexError: pop from empty list", 2) end
\tlocal k = if i == nil then n else checkidx(t, i, n)
\treturn table.remove(t, k)
end
function PyList.insert(t, i, v)
\tlocal n = #t
\tif i < 0 then i = math.max(0, i + n) end
\ttable.insert(t, math.min(i, n) + 1, v)
end
function PyList.remove(t, v)
\tfor k = 1, #t do if t[k] == v then table.remove(t, k) return end end
\terror("ValueError: list.remove(x): x not in list", 2)
end
function PyList.index(t, v)
\tfor k = 1, #t do if t[k] == v then return k - 1 end end
\terror("ValueError: value is not in list", 2)
end
function PyList.extend(t, o) for k = 1, #o do t[#t + 1] = o[k] end end
function PyList.clear(t) table.clear(t) end
function PyList.copy(t) return newlist(table.clone(t)) end
function PyList.count(t, v) local c = 0 for k = 1, #t do if t[k] == v then c += 1 end end return c end
function PyList.reverse(t) local n = #t for k = 1, n // 2 do t[k], t[n - k + 1] = t[n - k + 1], t[k] end end
function PyList.sort(t, key, reverse)
\t-- shortcut: table.sort is not stable (Python's sort is); equal keys may come out in another order
\tif key then table.sort(t, function(a, b) if reverse then return key(a) > key(b) end return key(a) < key(b) end)
\telseif reverse then table.sort(t, function(a, b) return a > b end) else table.sort(t) end
end"""),
    "dict_mt": ((), """local PyDict = {}
PyDict.__index = PyDict
R.PyDict = PyDict
R.dict = function(t) return setmetatable(t, PyDict) end
function PyDict.get(d, k, default) local v = rawget(d, k) if v == nil then return default end return v end
function PyDict.keys(d) local o = {} for k in pairs(d) do o[#o + 1] = k end return R.list(o) end
function PyDict.values(d) local o = {} for _, v in pairs(d) do o[#o + 1] = v end return R.list(o) end
function PyDict.items(d) local o = {} for k, v in pairs(d) do o[#o + 1] = R.list({k, v}) end return R.list(o) end
function PyDict.pop(d, k, default)
\tlocal v = rawget(d, k)
\tif v == nil then if default ~= nil then return default end error("KeyError: " .. tostring(k), 2) end
\trawset(d, k, nil) return v
end
function PyDict.setdefault(d, k, v) local c = rawget(d, k) if c == nil then rawset(d, k, v) return v end return c end
function PyDict.update(d, o) for k, v in pairs(o) do rawset(d, k, v) end end"""),
    "getitem": (("list_mt", "dict_mt"), """function R.getitem(o, k)
\tif getmetatable(o) == R.PyList then return o[R.checkidx(o, k, #o)] end
\tif type(o) == "string" then
\t\tlocal n = #o
\t\tif k < 0 then k += n end
\t\tif k < 0 or k >= n then error("IndexError: string index out of range", 2) end
\t\treturn string.sub(o, k + 1, k + 1)
\tend
\tlocal v = rawget(o, k)
\tif v == nil then error("KeyError: " .. tostring(k), 2) end
\treturn v
end"""),
    "setitem": (("list_mt",), """function R.setitem(o, k, v)
\tif getmetatable(o) == R.PyList then o[R.checkidx(o, k, #o)] = v else rawset(o, k, v) end
end"""),
    "len": (("list_mt",), """function R.len(o)
\tif type(o) == "string" then return #o end
\tif getmetatable(o) == R.PyList then return #o end
\tlocal n = 0 for _ in pairs(o) do n += 1 end return n
end"""),
    "truthy": (("list_mt",), """function R.truthy(v)
\tif v == nil or v == false or v == 0 or v == "" then return false end
\tif type(v) == "table" then
\t\tlocal mt = getmetatable(v)
\t\tif mt == R.PyList or mt == R.PyDict or mt == nil then return next(v) ~= nil end
\tend
\treturn true
end"""),
    "add": (("list_mt",), """function R.add(a, b)
\tif type(a) == "number" and type(b) == "number" then return a + b end
\tif type(a) == "string" and type(b) == "string" then return a .. b end
\tif getmetatable(a) == R.PyList and getmetatable(b) == R.PyList then
\t\tlocal o = table.clone(a) for k = 1, #b do o[#o + 1] = b[k] end return R.list(o)
\tend
\terror("TypeError: unsupported operand types for +", 2)
end"""),
    "mul": (("list_mt",), """function R.mul(a, b)
\tif type(a) == "number" and type(b) == "number" then return a * b end
\tif type(b) == "number" then a, b = a, b elseif type(a) == "number" then a, b = b, a end
\tif type(a) == "string" then return string.rep(a, math.max(0, b)) end
\tif getmetatable(a) == R.PyList then
\t\tlocal o = {} for _ = 1, b do for k = 1, #a do o[#o + 1] = a[k] end end return R.list(o)
\tend
\terror("TypeError: unsupported operand types for *", 2)
end"""),
    "contains": (("list_mt",), """function R.contains(c, v)
\tif type(c) == "string" then return string.find(c, v, 1, true) ~= nil end
\tif getmetatable(c) == R.PyList then for k = 1, #c do if c[k] == v then return true end end return false end
\treturn rawget(c, v) ~= nil
end"""),
    "eq": (("list_mt",), """function R.eq(a, b)
\tif a == b then return true end
\tif type(a) ~= "table" or type(b) ~= "table" then return false end
\tif getmetatable(a) ~= getmetatable(b) then return false end
\tif getmetatable(a) == R.PyList then
\t\tif #a ~= #b then return false end
\t\tfor k = 1, #a do if not R.eq(a[k], b[k]) then return false end end
\t\treturn true
\tend
\tif getmetatable(a) == R.PyDict then
\t\tfor k, v in pairs(a) do if not R.eq(v, rawget(b, k)) then return false end end
\t\tfor k in pairs(b) do if rawget(a, k) == nil then return false end end
\t\treturn true
\tend
\treturn false
end"""),
    "range": (("list_mt",), """function R.range(a, b, c)
\tif b == nil then a, b = 0, a end
\tc = c or 1
\tif c == 0 then error("ValueError: range() arg 3 must not be zero", 2) end
\tlocal o = {} local i = a
\twhile (c > 0 and i < b) or (c < 0 and i > b) do o[#o + 1] = i i += c end
\treturn R.list(o)
end"""),
    "numstr": ((), """function R.numstr(x)
\tif x ~= x then return "nan" end
\tif x == math.huge then return "inf" elseif x == -math.huge then return "-inf" end
\tif x % 1 == 0 and math.abs(x) < 1e16 then return string.format("%d", x) end
\tfor p = 1, 17 do local s = string.format("%." .. p .. "g", x) if tonumber(s) == x then return s end end
\treturn string.format("%.17g", x)
end"""),
    "str": (("numstr", "list_mt", "dict_mt"), """function R.repr(v)
\tif type(v) == "string" then return "'" .. v .. "'" end
\treturn R.str(v)
end
function R.str(v)
\tif v == nil then return "None" elseif v == true then return "True" elseif v == false then return "False" end
\tif type(v) == "number" then return R.numstr(v) end
\tif type(v) == "string" then return v end
\tlocal mt = getmetatable(v)
\tif mt == R.PyList then
\t\tlocal p = {} for k = 1, #v do p[k] = R.repr(v[k]) end return "[" .. table.concat(p, ", ") .. "]"
\tend
\tif mt == R.PyDict then
\t\tlocal p = {} for k, x in pairs(v) do p[#p + 1] = R.repr(k) .. ": " .. R.repr(x) end return "{" .. table.concat(p, ", ") .. "}"
\tend
\tif type(mt) == "table" and mt.__str__ then return mt.__str__(v) end
\treturn tostring(v)
end"""),
    "print": (("str",), """function R.print(...)
\tlocal p = table.pack(...)
\tlocal o = {} for k = 1, p.n do o[k] = R.str(p[k]) end
\tprint(table.concat(o, " "))
end"""),
    "int": ((), """function R.int(x)
\tif type(x) == "string" then x = tonumber(x) or error("ValueError: invalid literal for int()", 2) end
\tif x < 0 then return math.ceil(x) end return math.floor(x)
end"""),
    "enumerate": (("list_mt",), """function R.enumerate(t, start)
\tlocal o = {} for k = 1, #t do o[k] = R.list({k - 1 + (start or 0), t[k]}) end return R.list(o)
end"""),
    "class": ((), """function R.class(name, base)
\tlocal c = {} c.__index = c c.__name = name
\tif base then setmetatable(c, {__index = base}) end
\tc.new = function(...) local o = setmetatable({}, c) if c.__init__ then c.__init__(o, ...) end return o end
\treturn c
end"""),
    "isinstance": ((), """function R.isinstance(o, c)
\tif type(o) ~= "table" then return false end
\tlocal m = getmetatable(o)
\twhile m do if m == c then return true end local p = getmetatable(m) m = p and p.__index end
\treturn false
end"""),
    "minmax": (("list_mt",), """function R.min(a, ...)
\tlocal t = if select("#", ...) == 0 then a else {a, ...}
\tlocal m = t[1] for k = 2, #t do if t[k] < m then m = t[k] end end return m
end
function R.max(a, ...)
\tlocal t = if select("#", ...) == 0 then a else {a, ...}
\tlocal m = t[1] for k = 2, #t do if t[k] > m then m = t[k] end end return m
end
function R.sum(t) local s = 0 for k = 1, #t do s += t[k] end return s end"""),
    "pyround": ((), """function R.round(x, nd)
\t-- Python rounds halves to even
\tlocal m = 10 ^ (nd or 0)
\tlocal y = x * m
\tlocal f = math.floor(y)
\tlocal r = if y - f > 0.5 then f + 1 elseif y - f < 0.5 then f elseif f % 2 == 0 then f else f + 1
\treturn if nd then r / m else r
end"""),
    "str_methods": (("list_mt",), """function R.split(s, sep)
\tlocal o = {}
\tif sep == nil then for w in string.gmatch(s, "%S+") do o[#o + 1] = w end return R.list(o) end
\tlocal i = 1
\twhile true do
\t\tlocal a, b = string.find(s, sep, i, true)
\t\tif not a then o[#o + 1] = string.sub(s, i) break end
\t\to[#o + 1] = string.sub(s, i, a - 1) i = b + 1
\tend
\treturn R.list(o)
end
function R.join(sep, t) local p = {} for k = 1, #t do p[k] = t[k] end return table.concat(p, sep) end
function R.startswith(s, p) return string.sub(s, 1, #p) == p end
function R.endswith(s, p) return p == "" or string.sub(s, -#p) == p end"""),
    "lua_compat": ((), """-- Lua standard library pieces Luau lacks, reproduced exactly (V5 §6)
function R.unpack(t, i, j) return table.unpack(t, i or 1, j or #t) end
function R.lua_idiv(a, b) return math.floor(a / b) end"""),
}


def helper_source(used: set[str]) -> str:
    order, seen = [], set()
    def add(h):
        if h in seen: return
        seen.add(h)
        for d in HELPERS[h][0]: add(d)
        order.append(h)
    for h in sorted(used): add(h)
    if not order: return ""
    src = "\n".join(HELPERS[h][1] for h in order)
    # helpers take dynamically typed values: annotate every parameter as `any` so the Roblox type checker accepts them
    src = re.sub(r"function ([\w.:]*)\(([^)]*)\)", lambda m: f"function {m[1]}({_any(m[2])})", src)
    return "local R: any = {}\n" + src + "\n"


def _any(params):
    return ", ".join(p if p.strip() == "..." else f"{p.strip()}: any" for p in params.split(",") if p.strip())


PREC = {"or": 1, "and": 2, "==": 3, "~=": 3, "<": 3, "<=": 3, ">": 3, ">=": 3, "..": 4, "+": 5, "-": 5, "*": 6, "/": 6,
        "//": 6, "%": 6, "unary": 7, "^": 8}


class Emitter:
    def __init__(self):
        self.used, self.tmp = set(), 0

    def h(self, name, helper=None):
        self.used.add(helper or name)
        return "R." + name

    def name(self, n): return n + "_" if n in LUAU_KW else n

    # ---- expressions: return (code, precedence) ----
    def ex(self, e, prec=0):
        code, p = self._ex(e)
        return f"({code})" if p < prec else code

    def _ex(self, e):
        k = e["k"]
        if k == "nil": return "nil", 9
        if k == "bool": return ("true" if e["v"] else "false"), 9
        if k == "num": return e["v"] if isinstance(e["v"], str) else repr(e["v"]), 9
        if k == "str": return luau_string(e["v"], e.get("bytes", False)), 9
        if k == "paren": return f"({self.ex(e['e'])})", 9
        if k == "vararg": return "...", 9
        if k == "var": return (e["name"] if "." in e["name"] else self.name(e["name"])), 9
        if k == "list": return f"{self.h('list', 'list_mt')}({{{', '.join(self.ex(i) for i in e['items'])}}})", 9
        if k == "dict":
            body = ", ".join(f"[{self.ex(a)}] = {self.ex(b)}" for a, b in zip(e["keys"], e["values"]))
            return f"{self.h('dict', 'dict_mt')}({{{body}}})", 9
        if k == "table":  # fields in source order: a trailing call/vararg must stay last to expand
            parts = []
            for f in e["fields"]:
                key = f.get("key")
                if key is None: parts.append(self.ex(f["value"]))
                elif key["k"] == "str" and re.fullmatch(r"[A-Za-z_]\w*", key["v"]) and key["v"] not in LUAU_KW:
                    parts.append(f"{key['v']} = {self.ex(f['value'])}")
                else: parts.append(f"[{self.ex(key)}] = {self.ex(f['value'])}")
            return "{" + ", ".join(parts) + "}", 9
        if k == "index":
            mode = e.get("mode", "raw")
            if mode == "py": return f"{self.h('getitem')}({self.ex(e['obj'])}, {self.ex(e['idx'])})", 9
            return f"{self.prefix(e['obj'])}[{self.ex(e['idx'])}]", 9
        if k == "attr": return f"{self.prefix(e['obj'])}.{e['name']}", 9
        if k == "call":
            if e.get("helper"): self.used.add(e["helper"])
            fn = self.prefix(e["fn"])
            return f"{fn}({', '.join(self.ex(a) for a in e['args'])})", 9
        if k == "mcall": return f"{self.prefix(e['obj'])}:{e['name']}({', '.join(self.ex(a) for a in e['args'])})", 9
        if k == "not": return f"not {self.ex(e['e'], PREC['unary'])}", PREC["unary"]
        if k in ("and", "or"):
            p = PREC[k]; return f"{self.ex(e['l'], p)} {k} {self.ex(e['r'], p + 1)}", p
        if k == "pyor": return f"{self.h('or_', 'logic')}({self.ex(e['l'])}, function() return {self.ex(e['r'])} end)", 9
        if k == "pyand": return f"{self.h('and_', 'logic')}({self.ex(e['l'])}, function() return {self.ex(e['r'])} end)", 9
        if k == "slice":
            lo = self.ex(e["lo"]) if e.get("lo") else "nil"; hi = self.ex(e["hi"]) if e.get("hi") else "nil"
            return f"{self.h('slice', 'slice')}({self.ex(e['obj'])}, {lo}, {hi})", 9
        if k == "cond": return f"if {self.ex(e['cond'])} then {self.ex(e['a'])} else {self.ex(e['b'])}", 0
        if k == "un":
            op = {"-": "-", "#": "#", "~": "bit32.bnot"}[e["op"]]
            if op == "bit32.bnot": return f"bit32.bnot({self.ex(e['e'])})", 9
            return f"{op}{self.ex(e['e'], PREC['unary'])}", PREC["unary"]
        if k == "bin": return self.binop(e)
        if k == "lambda":
            params = [self.name(p) for p in e["params"]] + (["..."] if e.get("vararg") else [])
            return f"function({', '.join(params)})\n{self.block(e['body'], 1)}end", 0
        raise ValueError(f"cannot emit expression {k}")

    def prefix(self, e):
        """An expression used as a prefix (callee, indexed object): literals and constructors need parentheses."""
        code = self.ex(e, 9)
        return f"({code})" if e["k"] in ("str", "num", "table", "list", "dict", "lambda", "nil", "bool", "vararg") else code

    def binop(self, e):
        op, l, r = e["op"], e["l"], e["r"]
        bit = {"&": "band", "|": "bor", "~": "bxor", "<<": "lshift", ">>": "arshift"}
        if op in bit: return f"bit32.{bit[op]}({self.ex(l)}, {self.ex(r)})", 9
        if op == "is": return f"rawequal({self.ex(l)}, {self.ex(r)})", 9
        if op == "is_not": return f"not rawequal({self.ex(l)}, {self.ex(r)})", PREC["unary"]
        if op == "in": return f"{self.h('contains')}({self.ex(r)}, {self.ex(l)})", 9
        if op == "not_in": return f"not {self.h('contains')}({self.ex(r)}, {self.ex(l)})", PREC["unary"]
        if op == "lua_shr": return f"bit32.rshift({self.ex(l)}, {self.ex(r)})", 9
        p = PREC[op]
        right = p if op in ("^", "..") else p + 1  # ^ and .. are right-associative
        left = p + 1 if op in ("^", "..") else p
        return f"{self.ex(l, left)} {op} {self.ex(r, right)}", p

    # ---- statements ----
    def block(self, stmts, depth):
        return "".join(self.st(s, depth) for s in stmts)

    def st(self, s, d):
        t = "\t" * d; k = s["k"]
        if k == "local":
            names = ", ".join(self.name(n) for n in s["names"])
            vals = s.get("values") or []
            return f"{t}local {names}" + (f" = {', '.join(self.ex(v) for v in vals)}" if vals else "") + "\n"
        if k == "assign":
            if s.get("op"):
                return f"{t}{self.ex(s['targets'][0])} {s['op']}= {self.ex(s['values'][0])}\n"
            return f"{t}{', '.join(self.target(x) for x in s['targets'])} = {', '.join(self.ex(v) for v in s['values'])}\n"
        if k == "setitem":
            return f"{t}{self.h('setitem')}({self.ex(s['obj'])}, {self.ex(s['idx'])}, {self.ex(s['value'])})\n"
        if k == "expr": return f"{t}{self.ex(s['e'])}\n"
        if k == "return": return f"{t}return {', '.join(self.ex(v) for v in s['values'])}\n".replace("return \n", "return\n")
        if k == "break": return f"{t}break\n"
        if k == "continue": return f"{t}continue\n"
        if k == "if":
            out = f"{t}if {self.ex(s['cond'])} then\n{self.block(s['then'], d + 1)}"
            els = s.get("else") or []
            while len(els) == 1 and els[0]["k"] == "if":  # else-if chains
                s2 = els[0]; out += f"{t}elseif {self.ex(s2['cond'])} then\n{self.block(s2['then'], d + 1)}"; els = s2.get("else") or []
            if els: out += f"{t}else\n{self.block(els, d + 1)}"
            return out + f"{t}end\n"
        if k == "while": return f"{t}while {self.ex(s['cond'])} do\n{self.block(s['body'], d + 1)}{t}end\n"
        if k == "repeat": return f"{t}repeat\n{self.block(s['body'], d + 1)}{t}until {self.ex(s['cond'])}\n"
        if k == "for_range":
            v = self.name(s["var"]); step = s.get("step")
            if s["inclusive"]:  # Lua numeric for: bounds evaluated once, inclusive
                return f"{t}for {v} = {self.ex(s['start'])}, {self.ex(s['stop'])}{', ' + self.ex(step) if step else ''} do\n{self.block(s['body'], d + 1)}{t}end\n"
            # exclusive stop (Python range): the frontend only emits this with a literal step; stop is evaluated once
            sv = step["v"] if step else 1
            stop = f"{self.ex(s['stop'], PREC['-'])} - 1" if sv > 0 else f"{self.ex(s['stop'], PREC['+'])} + 1"
            return f"{t}for {v} = {self.ex(s['start'])}, {stop}{', ' + repr(sv) if step else ''} do\n{self.block(s['body'], d + 1)}{t}end\n"
        if k == "for_in":
            vs = ", ".join(self.name(v) for v in s["vars"]); it = s["iter"]; ik = it["k"]
            if ik == "iter_pairs": head = f"pairs({self.ex(it['e'])})"
            elif ik == "iter_ipairs": head = f"ipairs({self.ex(it['e'])})"
            elif ik == "iter_call":
                head = ", ".join(self.ex(x) for x in (it["fn"], it.get("state"), it.get("init")) if x)
            elif ik == "iter_list":  # Python iteration over a list/str/dict keys: values only
                return (f"{t}for _, {vs} in {self.h('iter', 'iter')}({self.ex(it['e'])}) do\n{self.block(s['body'], d + 1)}{t}end\n")
            elif ik == "iter_enumerate":  # for i, v in enumerate(xs, start)
                k_ = self.fresh(); i_, v_ = (self.name(x) for x in s["vars"])
                return (f"{t}for {k_}, {v_} in {self.h('iter', 'iter')}({self.ex(it['e'])}) do\n{t}\tlocal {i_} = {k_} - 1 + {self.ex(it['start'], PREC['+'] + 1)}\n"
                        f"{self.block(s['body'], d + 1)}{t}end\n")
            elif ik == "iter_unpack":  # for a, b in list_of_pairs
                tmp = self.fresh()
                unpack = "".join(f"{t}\tlocal {self.name(v)} = {tmp}[{i + 1}]\n" for i, v in enumerate(s["vars"]))
                return f"{t}for _, {tmp} in {self.h('iter', 'iter')}({self.ex(it['e'])}) do\n{unpack}{self.block(s['body'], d + 1)}{t}end\n"
            else: raise ValueError(f"cannot emit iterator {ik}")
            return f"{t}for {vs} in {head} do\n{self.block(s['body'], d + 1)}{t}end\n"
        if k == "func":
            params = [self.name(p) for p in s["params"]] + (["..."] if s.get("vararg") else [])
            name = s["name"] if s.get("method_of") is None else f"{s['method_of']}.{s['name']}"
            head = ("local function " if s["local"] else "function ") + (self.name(name) if "." not in name and ":" not in name else name)
            return f"{t}{head}({', '.join(params)})\n{self.block(s['body'], d + 1)}{t}end\n"
        if k == "class":
            base = self.ex(s["bases"][0]) if s["bases"] else "nil"
            out = f"{t}local {self.name(s['name'])} = {self.h('class')}({luau_string(s['name'])}, {base})\n"
            return out + self.block(s["methods"], d)
        if k == "raise": return f"{t}error({self.ex(s['e'])}, 0)\n"
        if k == "try":
            ok, err = self.fresh(), self.fresh()
            out = f"{t}local {ok}, {err} = pcall(function()\n{self.block(s['body'], d + 1)}{t}end)\n"
            hs = s["handlers"]
            if hs:
                out += f"{t}if not {ok} then\n"
                if hs[0].get("name"): out += f"{t}\tlocal {self.name(hs[0]['name'])} = {err}\n"
                out += self.block(hs[0]["body"], d + 1) + f"{t}end\n"
            else: out += f"{t}if not {ok} then error({err}, 0) end\n"
            return out + self.block(s.get("final") or [], d)
        if k == "block": return f"{t}do\n{self.block(s['body'], d + 1)}{t}end\n"
        raise ValueError(f"cannot emit statement {k}")

    def target(self, x):
        return self.ex(x)

    def fresh(self):
        self.tmp += 1
        return f"__t{self.tmp}"


HELPERS["iter"] = (("list_mt", "dict_mt"), """function R.iter(o)
\tif type(o) == "string" then
\t\tlocal i = 0
\t\treturn function() i += 1 if i <= #o then return i, string.sub(o, i, i) end return nil end
\tend
\tif getmetatable(o) == R.PyList then return ipairs(o) end
\tlocal keys = {} for k in pairs(o) do keys[#keys + 1] = k end
\tlocal i = 0
\treturn function() i += 1 if keys[i] ~= nil then return i, keys[i] end return nil end
end""")


HELPERS["lua_print"] = ((), """-- Lua-compatible number formatting (Lua uses %.14g; Luau prints the shortest round-trip form)
function R.lua_tostring(v)
\tif type(v) == "number" then
\t\tif v ~= v then return if string.format("%f", v):sub(1, 1) == "-" then "-nan" else "nan" end
\t\tif v == math.huge then return "inf" elseif v == -math.huge then return "-inf" end
\t\tif v % 1 == 0 and math.abs(v) < 1e15 then return string.format("%d", v) end
\t\treturn string.format("%.14g", v)
\tend
\treturn tostring(v)
end
function R.lua_fstr(v)
\tif type(v) == "number" and v % 1 == 0 and math.abs(v) < 1e15 then return string.format("%d.0", v) end
\treturn R.lua_tostring(v)
end
function R.lua_print(...)
\tlocal p = table.pack(...)
\tlocal o = {} for k = 1, p.n do o[k] = R.lua_tostring(p[k]) end
\tprint(table.concat(o, "\\t"))
end""")
HELPERS["logic"] = (("truthy",), """function R.or_(a, b) if R.truthy(a) then return a end return b() end
function R.and_(a, b) if not R.truthy(a) then return a end return b() end""")
HELPERS["slice"] = (("list_mt",), """function R.slice(o, lo, hi)
\tlocal n = if type(o) == "string" then #o else #o
\tlo = lo or 0 hi = hi or n
\tif lo < 0 then lo = math.max(0, lo + n) end
\tif hi < 0 then hi = math.max(0, hi + n) end
\tlo = math.min(lo, n) hi = math.min(hi, n)
\tif type(o) == "string" then return string.sub(o, lo + 1, hi) end
\treturn R.list(table.move(o, lo + 1, hi, 1, {}))
end""")
HELPERS["tolist"] = (("list_mt", "iter"), """function R.tolist(o)
\tlocal out = {} for _, v in R.iter(o) do out[#out + 1] = v end return R.list(out)
end""")


def luau_string(s: str, raw_bytes: bool = False) -> str:
    """raw_bytes: `s` holds one byte per character (Lua strings), emitted byte for byte."""
    out = []
    for ch in s:
        o = ord(ch)
        if ch == "\\": out.append("\\\\")
        elif ch == '"': out.append('\\"')
        elif ch == "\n": out.append("\\n")
        elif ch == "\t": out.append("\\t")
        elif ch == "\r": out.append("\\r")
        elif o < 32 or o == 127: out.append(f"\\{o}")
        elif o > 127: out.extend(f"\\{b}" for b in ([o] if raw_bytes else ch.encode("utf-8")))
        else: out.append(ch)
    return '"' + "".join(out) + '"'


def emit_module(module: dict, exports: list[str]) -> str:
    """dyn-1 module -> Luau ModuleScript source returning a table of `exports`."""
    em = Emitter()
    body = em.block(module["body"], 0)
    ret = "" if exports is None else "return {" + ", ".join(f"{n} = {em.name(n)}" for n in exports) + "}\n"
    header = f"--!nolint\n-- Generated by RePort Engine from {module.get('lang')} ({module.get('name')}); dialect dyn-1\n"
    return header + helper_source(em.used) + body + ret


# C++ frontend (report/cppfront.py): value semantics and C++ arithmetic, see docs/subsets/cpp.md
HELPERS["cpp"] = ((), """function R.make(c, ctor, ...)
\tlocal o = setmetatable({}, c)
\tctor(o, ...)
\treturn o
end
function R.copy(v, mt)
\tif type(v) ~= "table" then return v end
\tlocal t = {}
\tfor k, x in pairs(v) do t[k] = if type(x) == "table" then R.copy(x) else x end
\treturn setmetatable(t, mt or getmetatable(v))
end
function R.assign(d, s)
\tif rawequal(d, s) then return d end
\tfor k in pairs(d) do if rawget(s, k) == nil then d[k] = nil end end
\tfor k, x in pairs(s) do
\t\tlocal y = rawget(d, k)
\t\tif type(x) == "table" and type(y) == "table" then R.assign(y, x) else d[k] = R.copy(x) end
\tend
\treturn d
end
function R.swap(a, b)
\tlocal t = R.copy(a)
\tR.assign(a, b)
\tR.assign(b, t)
end
function R.idiv(a, b)
\tif b == 0 then error("integer division by zero", 2) end
\tlocal q = a / b
\treturn (if q < 0 then math.ceil(q) else math.floor(q)) + 0
end
function R.imod(a, b)
\tif b == 0 then error("integer division by zero", 2) end
\treturn math.fmod(a, b) + 0
end
function R.trunc(x)
\treturn (if x < 0 then math.ceil(x) else math.floor(x)) + 0
end
function R.s32(x)
\tx %= 4294967296
\treturn if x >= 2147483648 then x - 4294967296 else x
end
function R.umul32(a, b)
\tlocal ah, al = a // 65536, a % 65536
\treturn ((ah * b) % 65536 * 65536 + al * b) % 4294967296
end
function R.f32(x)
\treturn (string.unpack("<f", string.pack("<f", x)))
end
function R.cmin(a, b) return if b < a then b else a end
function R.cmax(a, b) return if a < b then b else a end
function R.cclamp(v, lo, hi) return if v < lo then lo elseif hi < v then hi else v end
function R.ati(i, n)
\tif i < 0 or i >= n then error("std::out_of_range: index " .. i .. " size " .. n, 2) end
\treturn i + 1
end
function R.pop(t)
\tif #t == 0 then error("pop_back on an empty vector", 2) end
\tt[#t] = nil
end
function R.arr(n, mk)
\tlocal t = table.create(n)
\tfor i = 1, n do t[i] = mk() end
\treturn t
end
function R.pad(t, n, mk)
\tfor i = #t + 1, n do t[i] = mk() end
\treturn t
end
function R.resize(t, n, mk)
\tfor i = #t, n + 1, -1 do t[i] = nil end
\tfor i = #t + 1, n do t[i] = mk() end
end
function R.fill(t, v)
\tfor i = 1, #t do t[i] = R.copy(v) end
end
local cout = ""
function R.printf(fmt, ...)
\tlocal s = string.format(fmt, ...)
\tcout ..= s
\twhile true do
\t\tlocal i = string.find(cout, "\\n", 1, true)
\t\tif not i then break end
\t\tprint(string.sub(cout, 1, i - 1))
\t\tcout = string.sub(cout, i + 1)
\tend
\treturn #s
end""")
