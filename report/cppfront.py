"""C++ frontend (V5 §7): Clang's own semantic AST (`-ast-dump=json`) -> UIR dyn-1 -> Luau.

Clang does parsing, name lookup, overload resolution, template instantiation and inserts every implicit conversion;
this module only lowers the resulting typed tree. No text substitution: the source text is read only to tell a
qualified call (`Base::f()`) from a virtual one, which the JSON dump does not record.

The parse runs against RePort's own declaration-only standard headers (SHIM below, `-nostdinc -nostdinc++`): they
declare exactly the supported library subset, so anything else is a clang error with a line number, and the AST stays
small (a real <vector> adds ~150 MB of JSON). The reference build uses the real headers.

Semantics made explicit (docs/subsets/cpp.md):
  int / %      truncating division and remainder (R.idiv / R.imod); division by zero raises
  unsigned     32-bit wrap emulated on + - * (R.umul32), conversions wrap modulo 2^bits; 64-bit types are exact
               only below 2^53 (warning)
  signed       overflow is UB in C++: not emulated; the reference is built with -fsanitize=signed-integer-overflow
               trapping, so a trace that overflows fails on the reference side instead of silently differing
  float        IEEE single precision emulated after every operation and conversion (R.f32); double is Luau number
  bool         Luau boolean; clang's IntegralToBoolean / bool->int conversions become `~= 0` / `if b then 1 else 0`
  objects      value semantics: copies are R.copy (deep, keeps the class), assignment copies in place (R.assign), so
               references (aliases to the same table) observe it
  references   to class objects alias the table; const references to scalars are values; non-const references to
               scalars are rejected (not representable)"""
import json, re, shutil, struct, subprocess, tempfile, codecs
from pathlib import Path
from . import core, uir

SHIM = {
    "cstddef": "#pragma once\nnamespace std { using size_t = decltype(sizeof 0); using ptrdiff_t = decltype((int*)0 - (int*)0); }\n"
               "using std::size_t;\n",
    "initializer_list": "#pragma once\n#include <cstddef>\nnamespace std { template <class E> class initializer_list {\n"
                        " const E* _b; size_t _n;\npublic:\n constexpr initializer_list() : _b(nullptr), _n(0) {}\n"
                        " constexpr size_t size() const { return _n; }\n const E* begin() const { return _b; }\n"
                        " const E* end() const { return _b + _n; }\n}; }\n",
    "vector": "#pragma once\n#include <cstddef>\n#include <initializer_list>\nnamespace std {\ntemplate <class T> class vector {\npublic:\n"
              " vector();\n explicit vector(size_t n);\n vector(size_t n, const T& value);\n vector(initializer_list<T> il);\n"
              " void push_back(const T& value);\n void pop_back();\n size_t size() const;\n bool empty() const;\n void clear();\n"
              " void resize(size_t n);\n void resize(size_t n, const T& value);\n"
              " T& operator[](size_t i);\n const T& operator[](size_t i) const;\n T& at(size_t i);\n const T& at(size_t i) const;\n"
              " T& front();\n const T& front() const;\n T& back();\n const T& back() const;\n"
              " T* begin();\n T* end();\n const T* begin() const;\n const T* end() const;\n};\n}\n",
    "array": "#pragma once\n#include <cstddef>\nnamespace std {\ntemplate <class T, size_t N> struct array {\n T _M_elems[N];\n"
             " T& operator[](size_t i);\n const T& operator[](size_t i) const;\n T& at(size_t i);\n const T& at(size_t i) const;\n"
             " T& front();\n const T& front() const;\n T& back();\n const T& back() const;\n"
             " constexpr size_t size() const noexcept { return N; }\n void fill(const T& value);\n"
             " T* begin();\n T* end();\n const T* begin() const;\n const T* end() const;\n};\n}\n",
    "algorithm": "#pragma once\n#include <utility>\nnamespace std {\ntemplate <class T> const T& min(const T& a, const T& b);\n"
                 "template <class T> const T& max(const T& a, const T& b);\n"
                 "template <class T> const T& clamp(const T& v, const T& lo, const T& hi);\n}\n",
    "utility": "#pragma once\nnamespace std { template <class T> void swap(T& a, T& b); }\n",
    "cstdio": "#pragma once\nextern \"C\" int printf(const char* fmt, ...);\nnamespace std { using ::printf; }\n",
    "cstdint": "#pragma once\n#include <cstddef>\nnamespace std {\ntypedef signed char int8_t; typedef short int16_t; typedef int int32_t;"
               " typedef long long int64_t;\ntypedef unsigned char uint8_t; typedef unsigned short uint16_t; typedef unsigned int uint32_t;"
               " typedef unsigned long long uint64_t;\n}\nusing std::int8_t; using std::int16_t; using std::int32_t; using std::int64_t;\n"
               "using std::uint8_t; using std::uint16_t; using std::uint32_t; using std::uint64_t;\n",
    "climits": "#pragma once\n#define CHAR_BIT 8\n#define INT_MAX 2147483647\n#define INT_MIN (-2147483647 - 1)\n#define UINT_MAX 4294967295u\n"
               "#define SHRT_MAX 32767\n#define SHRT_MIN (-32768)\n#define UCHAR_MAX 255\n",
}
MATH1 = {"sqrt": "math.sqrt", "fabs": "math.abs", "abs": "math.abs", "floor": "math.floor", "ceil": "math.ceil",
         "round": "math.round", "sin": "math.sin", "cos": "math.cos", "tan": "math.tan", "asin": "math.asin",
         "acos": "math.acos", "atan": "math.atan", "exp": "math.exp", "log": "math.log", "log10": "math.log10",
         "trunc": "R.trunc"}
MATH2 = {"atan2": "math.atan2", "fmod": "math.fmod", "pow": None}
INEXACT = {"sin", "cos", "tan", "asin", "acos", "atan", "atan2", "exp", "log", "log10", "pow"}  # libm vs Luau: last ulp may differ
_m = "".join(f"double {f}(double);\nfloat {f}(float);\ntemplate <class T> double {f}(T);\n" for f in MATH1 if f != "abs")
_m += "".join(f"double {f}(double, double);\nfloat {f}(float, float);\n" for f in MATH2)
_m += "int abs(int);\nlong abs(long);\nlong long abs(long long);\ndouble abs(double);\nfloat abs(float);\n"
SHIM["cmath"] = "#pragma once\n" + _m + "namespace std { " + "".join(f"using ::{f}; " for f in {**MATH1, **MATH2}) + "}\n"

INTS = {"bool": None, "char": (8, True), "signed char": (8, True), "unsigned char": (8, False), "short": (16, True),
        "unsigned short": (16, False), "int": (32, True), "unsigned int": (32, False), "long": (32, True),
        "unsigned long": (32, False), "long long": (64, True), "unsigned long long": (64, False), "wchar_t": (16, False),
        "char8_t": (8, False), "char16_t": (16, False), "char32_t": (32, False), "__size_t": (64, False)}
ALIASES = {"short int": "short", "unsigned short int": "unsigned short", "unsigned": "unsigned int", "long int": "long",
           "unsigned long int": "unsigned long", "long long int": "long long", "unsigned long long int": "unsigned long long",
           "size_t": "unsigned long long", "std::size_t": "unsigned long long", "signed": "int", "signed int": "int",
           "int8_t": "signed char", "int16_t": "short", "int32_t": "int", "int64_t": "long long", "uint8_t": "unsigned char",
           "uint16_t": "unsigned short", "uint32_t": "unsigned int", "uint64_t": "unsigned long long"}
RESERVED = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in", "local", "nil", "not",
            "or", "repeat", "return", "then", "true", "until", "while", "continue", "type", "export", "R", "self", "math",
            "table", "string", "bit32", "setmetatable", "getmetatable", "print", "error", "select", "pairs", "ipairs",
            "tostring", "tonumber", "buffer", "utf8", "os", "coroutine", "rawequal", "rawget", "rawset", "next",
            "unpack", "assert", "pcall", "game", "workspace", "script", "typeof", "debug", "task", "new"}
OPNAMES = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "mod", "==": "eq", "!=": "ne", "<": "lt", ">": "gt",
           "<=": "le", ">=": "ge", "+=": "iadd", "-=": "isub", "*=": "imul", "/=": "idiv", "%=": "imod", "[]": "index",
           "()": "call", "!": "not", "&&": "land", "||": "lor", "<<": "shl", ">>": "shr", "&": "band", "|": "bor",
           "^": "bxor", "~": "bnot", "++": "inc", "--": "dec", "=": "assign", "&=": "iband", "|=": "ibor", "^=": "ibxor"}
LOOPS = {"ForStmt", "WhileStmt", "DoStmt", "CXXForRangeStmt"}
TRANSPARENT = {"ExprWithCleanups", "MaterializeTemporaryExpr", "CXXBindTemporaryExpr", "ParenExpr", "ConstantExpr",
               "CXXDefaultArgExpr", "CXXDefaultInitExpr", "SubstNonTypeTemplateParmExpr"}
NOOP_CASTS = {"LValueToRValue", "NoOp", "DerivedToBase", "UncheckedDerivedToBase", "ToVoid", "ConstructorConversion",
              "UserDefinedConversion", "AtomicToNonAtomic", "NonAtomicToAtomic"}


class Unsupported(Exception):
    def __init__(self, node, msg):
        super().__init__(msg); self.node = node


def N(k, **kw): return {"k": k, **kw}
def num(v):
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        if v != v: return N("bin", op="/", l=N("num", v=0), r=N("num", v=0))
        return N("var", name="math.huge") if v > 0 else N("un", op="-", e=N("var", name="math.huge"))
    if v < 0 or (isinstance(v, float) and str(v).startswith("-")): return N("paren", e=N("un", op="-", e=num(-v)))
    if isinstance(v, float) and v.is_integer() and abs(v) < 2 ** 53: v = int(v)
    return N("num", v=v)
def var(n): return N("var", name=n)
def call(fn, *args, helper=None):
    e = N("call", fn=var(fn) if isinstance(fn, str) else fn, args=list(args))
    if helper: e["helper"] = helper
    return e
def R(fn, *args): return call("R." + fn, *args, helper="cpp")
def bin_(op, l, r): return N("bin", op=op, l=l, r=r)
def is_lit(e): return e["k"] == "num" or (e["k"] == "paren" and e["e"]["k"] == "un" and e["e"]["e"]["k"] == "num")
def lit_val(e): return e["v"] if e["k"] == "num" else -lit_val(e["e"]["e"])


class T:
    """A parsed C++ type. kind: bool int float enum class vector array carray void ptr fn unknown."""
    __slots__ = ("kind", "bits", "signed", "elem", "n", "name", "ref", "const", "text")
    def __init__(self, kind, **kw):
        self.kind = kind; self.bits = kw.get("bits"); self.signed = kw.get("signed"); self.elem = kw.get("elem")
        self.n = kw.get("n"); self.name = kw.get("name"); self.ref = kw.get("ref", False); self.const = kw.get("const", False)
        self.text = kw.get("text", "")
    @property
    def table(self): return self.kind in ("class", "vector", "array", "carray")
    @property
    def scalar(self): return self.kind in ("bool", "int", "float", "enum")
    def __repr__(self): return f"T({self.kind} {self.text})"


def split_args(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "<([": depth += 1
        elif ch in ">)]": depth -= 1
        if ch == "," and depth == 0: out.append(cur.strip()); cur = ""
        else: cur += ch
    if cur.strip(): out.append(cur.strip())
    return out


class CppFront:
    def __init__(self, ast, src_bytes, shim_dir):
        self.ast, self.src, self.shim = ast, src_bytes, str(shim_dir).replace("\\", "/").lower()
        self.diags, self.tmp = [], 0
        self.decls, self.owner, self.qual, self.canon_of = {}, {}, {}, {}
        self.records, self.enums, self.enum_vals = {}, {}, {}
        self.fname, self.mname, self.globals_ = {}, {}, {}
        self.loops, self.subst, self.warned = [], {}, set()
        self.cur_class = None
        self.patterns = set()

    # ---- diagnostics ----
    def diag(self, node, level, msg):
        d = {"level": level, "line": (node or {}).get("_line", 0), "msg": msg}
        if d not in self.diags: self.diags.append(d)
    def warn_once(self, key, node, msg):
        if key not in self.warned: self.warned.add(key); self.diag(node, "warning", msg)
    def bad(self, node, msg): raise Unsupported(node, msg)

    # ---- pass 0: absolute line/file on every node (the JSON dump omits unchanged file/line) ----
    def annotate(self):
        st = {"file": "", "line": 0}
        def rec(loc):
            if not isinstance(loc, dict): return
            for sub in ("spellingLoc", "expansionLoc"):
                if sub in loc: rec(loc[sub])
            if "file" in loc: st["file"] = loc["file"]
            if "line" in loc: st["line"] = loc["line"]
        def walk(n, parent_line, parent_file):
            if isinstance(n, list):
                for x in n: walk(x, parent_line, parent_file)
                return
            if not isinstance(n, dict): return
            line = file = None
            if "loc" in n:
                rec(n["loc"]); line, file = st["line"], st["file"]
            if "range" in n:
                rec(n["range"].get("begin"))
                if line is None: line, file = st["line"], st["file"]
                rec(n["range"].get("end"))
            if "kind" in n:
                n["_line"] = line or parent_line; n["_file"] = file or parent_file
            for k, v in n.items():
                if k in ("loc", "range", "referencedDecl", "type", "_line", "_file"): continue
                if isinstance(v, (dict, list)): walk(v, n.get("_line", parent_line), n.get("_file", parent_file))
        walk(self.ast, 0, "")

    def in_shim(self, n): return n.get("_file", "").replace("\\", "/").lower().startswith(self.shim)

    # ---- pass 1: declarations ----
    def collect(self):
        def walk(n, scope, rec):
            k = n.get("kind")
            if "id" in n and k and k.endswith("Decl"):
                self.decls[n["id"]] = n; self.qual[n["id"]] = "::".join(scope + [n.get("name", "")])
                if rec is not None: self.owner[n["id"]] = rec
                if n.get("previousDecl"):
                    self.canon_of[n["id"]] = self.canon_of.get(n["previousDecl"], n["previousDecl"])
                if n.get("parentDeclContextId") and n["parentDeclContextId"] in self.decls:
                    p = self.decls[n["parentDeclContextId"]]
                    if p.get("kind") == "CXXRecordDecl": self.owner[n["id"]] = p
            if k == "CXXRecordDecl" and n.get("completeDefinition") and not n.get("isImplicit"):
                q = "::".join(scope + [n["name"]])
                info = {"node": n, "qual": q, "luau": self.ident(q.replace("::", "_")), "fields": [], "methods": [],
                        "ctors": [], "bases": [b["type"]["qualType"] for b in n.get("bases", [])], "statics": [],
                        "shim": self.in_shim(n)}
                for key in (q, n["name"]): self.records.setdefault(key, info)
                for c in n.get("inner", []):
                    ck = c.get("kind")
                    if ck == "FieldDecl": info["fields"].append(c)
                    elif ck == "VarDecl": info["statics"].append(c)
                    elif ck == "CXXConstructorDecl" and not c.get("isImplicit"): info["ctors"].append(c)
                    elif ck in ("CXXMethodDecl", "CXXConversionDecl") and not c.get("isImplicit"): info["methods"].append(c)
                for c in n.get("inner", []): walk(c, scope + [n["name"]], n)
                return
            if k == "EnumDecl":
                q = "::".join(scope + [n.get("name", "")])
                for key in (q, n.get("name", "")): self.enums.setdefault(key, n)
                val = -1
                for c in n.get("inner", []):
                    if c.get("kind") != "EnumConstantDecl": continue
                    ce = self.find(c, "ConstantExpr")
                    val = int(ce["value"]) if ce and "value" in ce else val + 1
                    self.enum_vals[c["id"]] = val; self.decls[c["id"]] = c
                return
            if k == "FunctionTemplateDecl":
                self.patterns.update(c["id"] for c in n.get("inner", []) if c.get("kind") == "FunctionDecl"
                                     and not any(x.get("kind") == "TemplateArgument" for x in c.get("inner", [])))
            sub = scope + [n["name"]] if k == "NamespaceDecl" and n.get("name") else scope
            for c in n.get("inner", []):
                if isinstance(c, dict): walk(c, sub, None)  # only direct members of a class get an owner
        walk(self.ast, [], None)

    def find(self, n, kind):
        if not isinstance(n, dict): return None
        if n.get("kind") == kind: return n
        for c in n.get("inner", []):
            r = self.find(c, kind)
            if r: return r
        return None

    def canon(self, i): return self.canon_of.get(i, i)

    def ident(self, s):
        s = re.sub(r"\W", "_", s)
        return s + "_" if s in RESERVED else s

    # ---- types ----
    def ty(self, t) -> T:
        if isinstance(t, dict):
            t = t.get("desugaredQualType") or t.get("qualType", "")
        s = t.strip(); text = s
        ref = False
        if s.endswith("&&"): s, ref = s[:-2].strip(), True
        elif s.endswith("&"): s, ref = s[:-1].strip(), True
        const = False
        for q in ("const ", "volatile "):
            while s.startswith(q): s, const = s[len(q):], True
        for q in (" const", " volatile"):
            while s.endswith(q): s, const = s[: -len(q)], True
        kw = {"ref": ref, "const": const, "text": text}
        if "(lambda at" in s: return T("lambda", **kw)
        if "(*)" in s or s.endswith("*"): return T("ptr", **kw)
        if re.search(r"\(.*\)", s) and not s.startswith("std::"): return T("fn", **kw)
        m = re.fullmatch(r"(.*?)\s*\[(\d+)\]((?:\[\d+\])*)", s)
        if m:
            inner = (m[1] + (" " + m[3] if m[3] else "")).strip()
            return T("carray", elem=self.ty(("const " if const else "") + inner), n=int(m[2]), **kw)
        for p in ("struct ", "class ", "enum "):
            if s.startswith(p): s = s[len(p):]
        s = re.sub(r"^std::__1::", "std::", s)
        if s.startswith(("vector<", "array<")): s = "std::" + s  # printed unqualified inside the shim's own scope
        if s.startswith("std::vector<") and s.endswith(">"):
            a = split_args(s[len("std::vector<"):-1]); return T("vector", elem=self.ty(a[0]), **kw)
        if s.startswith("std::array<") and s.endswith(">"):
            a = split_args(s[len("std::array<"):-1])
            n = int(re.sub(r"[uUlL]+$", "", a[1])) if re.fullmatch(r"\d+[uUlL]*", a[1]) else None
            return T("array", elem=self.ty(a[0]), n=n, **kw)
        s = ALIASES.get(s, ALIASES.get(s.replace("std::", ""), s))
        if s == "bool": return T("bool", **kw)
        if s in INTS: b, sg = INTS[s]; return T("int", bits=b, signed=sg, **kw)
        if s == "float": return T("float", bits=32, **kw)
        if s == "double": return T("float", bits=64, **kw)
        if s == "long double": return T("float", bits=64, **kw)
        if s == "void": return T("void", **kw)
        if s in self.enums: return T("enum", bits=32, signed=True, name=s, **kw)
        if s in self.records: return T("class", name=s, **kw)
        return T("unknown", **kw)

    def ety(self, n): return self.ty(n.get("type", {}))

    def rec(self, t: T):
        return self.records.get(t.name)

    # ---- names ----
    def assign_names(self):
        user = [d for d in self.decls.values() if not self.in_shim(d) and not d.get("isImplicit")]
        def sig(d):
            t = d.get("type", {}).get("qualType", "")
            m = re.search(r"\((.*)\)(.*)$", t)
            return re.sub(r"\W+", "_", (m[1] + ("_c" if "const" in m[2] else "")) if m else t).strip("_") or "v"
        groups = {}
        for d in user:
            k = d.get("kind")
            if k == "FunctionDecl":
                inst = "TemplateInstantiationPattern" in d or any(c.get("kind") == "TemplateArgument" for c in d.get("inner", []))
                groups.setdefault(("f", self.qual[d["id"]], inst), set()).add(sig(d) if inst else self.canon(d["id"]))
            elif k in ("CXXMethodDecl", "CXXConversionDecl"):
                groups.setdefault(("m", d["name"]), set()).add(sig(d))
        for d in user:
            k, i = d.get("kind"), d["id"]
            name = d.get("name", "")
            if name.startswith("operator"):
                op = name[len("operator"):].strip()
                name = "op_" + OPNAMES.get(op, re.sub(r"\W", "_", op))
            if k == "FunctionDecl":
                inst = "TemplateInstantiationPattern" in d or any(c.get("kind") == "TemplateArgument" for c in d.get("inner", []))
                q = self.qual[i].rsplit("::", 1)[0] if "::" in self.qual[i] else ""
                base = (q.replace("::", "_") + "_" if q else "") + name
                if inst: base += "__" + sig(d)
                elif len(groups[("f", self.qual[i], False)]) > 1: base += "__" + sig(d)
                self.fname[self.canon(i)] = self.ident(base)
            elif k in ("CXXMethodDecl", "CXXConversionDecl"):
                self.mname[sig(d) + "|" + d["name"]] = self.ident(name + ("__" + sig(d) if len(groups[("m", d["name"])]) > 1 else ""))
        self._sig = sig

    def method_name(self, d): return self.mname.get(self._sig(d) + "|" + d["name"]) or self.ident(d["name"])

    def tmpname(self, base="t"):
        self.tmp += 1
        return f"__{base}{self.tmp}"

    # ---- module ----
    def module(self, name):
        self.annotate(); self.collect(); self.assign_names()
        tu = [n for n in self.ast.get("inner", []) if not self.in_shim(n) and not n.get("isImplicit")]
        body, pre = [], []
        def top(n, ns):
            k = n.get("kind")
            try:
                if k == "NamespaceDecl":
                    if not n.get("name"): self.bad(n, "anonymous namespaces are not supported (use a named namespace)")
                    for c in n.get("inner", []): top(c, ns + [n["name"]])
                elif k == "LinkageSpecDecl":
                    for c in n.get("inner", []): top(c, ns)
                elif k == "CXXRecordDecl":
                    if n.get("completeDefinition"): body.extend(self.record(n, pre))
                elif k == "FunctionDecl":
                    if self.body_of(n) is None:
                        if not any(self.canon(d["id"]) == self.canon(n["id"]) and self.body_of(d) is not None for d in self.decls.values() if d.get("kind") == "FunctionDecl"):
                            self.diag(n, "error", f"function '{n['name']}' is declared but not defined in this file (external/OS functions are not supported)")
                        return
                    if n["name"] == "main" and n.get("inner") and any(c.get("kind") == "ParmVarDecl" for c in n["inner"]):
                        self.bad(n, "main(argc, argv) is not supported (no process arguments in Roblox)")
                    pre.append(self.fname[self.canon(n["id"])]); body.append(self.function(n))
                elif k == "FunctionTemplateDecl":
                    for c in n.get("inner", []):
                        if c.get("kind") == "FunctionDecl" and ("TemplateInstantiationPattern" in c or any(x.get("kind") == "TemplateArgument" for x in c.get("inner", []))):
                            if self.body_of(c) is not None: pre.append(self.fname[self.canon(c["id"])]); body.append(self.function(c))
                elif k in ("CXXMethodDecl", "CXXConstructorDecl", "CXXDestructorDecl", "CXXConversionDecl"):
                    if self.body_of(n) is not None: body.extend(self.member_function(self.owner_rec(n), n))
                elif k == "VarDecl":
                    if n.get("parentDeclContextId") and self.owner.get(n["id"]):  # out-of-line static member definition
                        info = self.records[self.qual_of(self.owner[n["id"]])]
                        if n.get("inner"): body.append(N("assign", targets=[N("attr", obj=var(info["luau"]), name=self.ident(n["name"]))], values=[self.init_value(n)], line=n["_line"]))
                        return
                    if n.get("storageClass") == "extern" and not n.get("inner"): self.bad(n, "extern variables are not supported")
                    g = self.ident("_".join(ns + [n["name"]]))
                    self.globals_[n["id"]] = g; pre.append(g)
                    body.append(N("assign", targets=[var(g)], values=[self.init_value(n)], line=n["_line"]))
                elif k in ("EnumDecl", "TypedefDecl", "TypeAliasDecl", "UsingDirectiveDecl", "UsingDecl", "StaticAssertDecl",
                           "UsingShadowDecl", "EmptyDecl", "NamespaceAliasDecl"):
                    pass
                elif k == "ClassTemplateDecl": self.bad(n, "class templates are not supported (only std::vector/std::array; function templates are)")
                else: self.bad(n, f"unsupported top-level declaration {k}")
            except Unsupported as ex:
                self.diag(ex.node or n, "error", str(ex))
        for n in tu: top(n, [])
        pre = list(dict.fromkeys(pre))
        mod_body = ([N("local", names=pre)] if pre else []) + body
        exports = [self.fname[self.canon(d["id"])] for d in self.decls.values()
                   if d.get("kind") == "FunctionDecl" and not self.in_shim(d) and self.body_of(d) is not None
                   and "::" not in self.qual[d["id"]].lstrip(":") and "TemplateInstantiationPattern" not in d
                   and d.get("storageClass") != "static" and self.canon(d["id"]) in self.fname and d["id"] not in self.patterns]
        return {"name": name, "dialect": "dyn-1", "lang": "C++", "body": mod_body, "exports": list(dict.fromkeys(exports))}

    def qual_of(self, rec_node):
        for q, info in self.records.items():
            if info["node"] is rec_node: return info["qual"]
        return rec_node.get("name")

    def owner_rec(self, n):
        o = self.owner.get(n["id"]) or self.owner.get(self.canon(n["id"]))
        if o is None or self.qual_of(o) not in self.records: self.bad(n, f"'{n.get('name')}' belongs to a class outside the subset (lambda or library type)")
        return self.records[self.qual_of(o)]

    def body_of(self, fn):
        for c in fn.get("inner", []):
            if c.get("kind") == "CompoundStmt": return c
        return None

    # ---- classes ----
    def record(self, n, pre):
        info = self.records[self.qual_of(n)]
        if info["shim"]: return []
        L = info["luau"]; pre.append(L)
        if len(info["bases"]) > 1: self.bad(n, "multiple inheritance is not supported (single inheritance only)")
        for b in n.get("bases", []):
            if b.get("isVirtual"): self.bad(n, "virtual inheritance is not supported")
        if n.get("tagUsed") == "union": self.bad(n, "unions are not supported (no shared storage in Luau)")
        for c in n.get("inner", []):
            if c.get("kind") == "CXXRecordDecl" and c.get("completeDefinition") and not c.get("isImplicit"):
                self.bad(c, "nested classes are not supported (declare the class at namespace scope)")
            if c.get("kind") == "FieldDecl":
                ft = self.ty(c["type"])
                if ft.kind in ("ptr", "fn"): self.bad(c, f"pointer member '{c['name']}': raw pointers are not representable in Luau")
                if ft.ref: self.bad(c, f"reference member '{c['name']}' is not supported")
                if c.get("isBitfield"): self.bad(c, "bit-fields are not supported")
        base = self.rec(self.ty(info["bases"][0])) if info["bases"] else None
        out = [N("assign", targets=[var(L)], values=[call("R.class", N("str", v=L), var(base["luau"]) if base else N("nil"), helper="class")], line=n["_line"])]
        # implicit default construction: base default, then each field (in-class initializer or zero/default)
        self.cur_class = info
        b0 = []
        if base: b0.append(N("expr", e=self.base_default(base, n)))
        for f in info["fields"]:
            b0.append(N("assign", targets=[N("attr", obj=var("self"), name=self.ident(f["name"]))], values=[self.field_init(f)]))
        out.append(N("func", name="__init0", params=["self"], body=b0, local=False, method_of=L, line=n["_line"]))
        for s in info["statics"]:
            out.append(N("assign", targets=[N("attr", obj=var(L), name=self.ident(s["name"]))],
                         values=[self.init_value(s)], line=s["_line"]))
        for c in n.get("inner", []):
            if c.get("kind") in ("CXXMethodDecl", "CXXConstructorDecl", "CXXDestructorDecl", "CXXConversionDecl") and not c.get("isImplicit"):
                try:
                    out.extend(self.member_function(info, c))
                except Unsupported as ex:
                    self.diag(ex.node or c, "error", str(ex))
            elif c.get("kind") == "FunctionTemplateDecl": self.diag(c, "error", "member function templates are not supported")
        self.cur_class = None
        return out

    def base_default(self, base, at):
        k = self.default_ctor(base)
        return call(N("attr", obj=var(base["luau"]), name=k), var("self"))

    def default_ctor(self, info):
        for i, c in enumerate(info["ctors"]):
            ps = [p for p in c.get("inner", []) if p.get("kind") == "ParmVarDecl"]
            if all(p.get("init") or p.get("inner") for p in ps): return f"__ctor{self.ctor_index(info, c)}"
        return "__init0"

    def ctor_index(self, info, c):
        ids = []
        for x in info["ctors"]:
            cid = self.canon(x["id"])
            if cid not in ids: ids.append(cid)
        return ids.index(self.canon(c["id"]))

    def field_init(self, f):
        if f.get("hasInClassInitializer") and f.get("inner"):
            return self.convert_init(f["inner"][-1], self.ty(f["type"]))
        return self.default_value(self.ty(f["type"]), f)

    def member_function(self, info, c):
        k = c.get("kind")
        body = self.body_of(c)
        if c.get("explicitlyDefaulted") or c.get("explicitlyDeleted"): return []
        if k == "CXXDestructorDecl":
            if body is not None and body.get("inner"): self.bad(c, "destructors with a body are not supported (no deterministic destruction in Luau)")
            return []
        if body is None: return []
        prev, self.cur_class = self.cur_class, info
        try:
            params = [p for p in c.get("inner", []) if p.get("kind") == "ParmVarDecl"]
            pnames = [self.param(p) for p in params]
            if k == "CXXConstructorDecl":
                stmts = self.ctor_body(info, c)
                return [N("func", name=f"__ctor{self.ctor_index(info, c)}", params=["self"] + pnames, body=stmts,
                          local=False, method_of=info["luau"], line=c["_line"])]
            static = c.get("storageClass") == "static"
            self.check_return(c)
            return [N("func", name=self.method_name(c), params=([] if static else ["self"]) + pnames,
                      body=self.block(body), local=False, method_of=info["luau"], line=c["_line"])]
        finally:
            self.cur_class = prev

    def ctor_body(self, info, c):
        out, inited = [], set()
        inits = [x for x in c.get("inner", []) if x.get("kind") == "CXXCtorInitializer"]
        for x in inits:
            if "anyInit" in x: inited.add(x["anyInit"]["id"])
            if "delegatingInit" in x: self.bad(c, "delegating constructors are not supported")
        for f in info["fields"]:
            if f["id"] not in inited:
                out.append(N("assign", targets=[N("attr", obj=var("self"), name=self.ident(f["name"]))], values=[self.default_value(self.ty(f["type"]), f)]))
        has_base = any("baseInit" in x for x in inits)
        if info["bases"] and not has_base:
            out.insert(0, N("expr", e=self.base_default(self.rec(self.ty(info["bases"][0])), c)))
        for x in inits:
            e = x["inner"][0] if x.get("inner") else None
            if "baseInit" in x:
                bt = self.ty(x["baseInit"])
                out.append(N("expr", e=self.construct(e, bt, into=var("self")), line=x.get("_line")))
            elif "anyInit" in x:
                f = self.decls.get(x["anyInit"]["id"])
                out.append(N("assign", targets=[N("attr", obj=var("self"), name=self.ident(x["anyInit"]["name"]))],
                             values=[self.convert_init(e, self.ty(f["type"]) if f else self.ety(e))], line=x.get("_line")))
        return out + self.block(self.body_of(c))

    # ---- functions ----
    def param(self, p):
        t = self.ty(p["type"])
        if t.kind in ("ptr", "fn"): self.bad(p, f"pointer parameter '{p.get('name', '')}': raw pointers are not representable in Luau")
        if t.ref and t.scalar and not t.const:
            self.bad(p, f"non-const reference to scalar '{p.get('name', '')}' ({t.text}) is not representable in Luau (return the value instead)")
        if t.kind == "carray": self.bad(p, "array parameters decay to pointers; pass std::array or std::vector by reference")
        return self.ident(p.get("name") or self.tmpname("p"))

    def check_return(self, fn):
        rt = re.match(r"^(.*?)\s*\(", fn.get("type", {}).get("qualType", ""))
        if rt:
            t = self.ty(rt[1])
            if t.kind == "ptr": self.bad(fn, "functions returning pointers are not supported")
            if t.ref and t.scalar and not t.const: self.bad(fn, "returning a non-const reference to a scalar is not representable in Luau")

    def function(self, fn):
        self.check_return(fn)
        params = [p for p in fn.get("inner", []) if p.get("kind") == "ParmVarDecl"]
        if "..." in fn.get("type", {}).get("qualType", ""): self.bad(fn, "variadic functions are not supported")
        pn = [self.param(p) for p in params]
        return N("func", name=self.fname[self.canon(fn["id"])], params=pn, body=self.block(self.body_of(fn)), local=False, line=fn["_line"])

    # ---- statements ----
    def block(self, comp):
        out = []
        for s in comp.get("inner", []) if comp else []:
            out += self.stmt_safe(s)
        return out

    def stmt_safe(self, s):
        try:
            return self.stmt(s)
        except Unsupported as ex:
            self.diag(ex.node or s, "error", str(ex)); return []

    def body_stmts(self, s):
        if not s or not s.get("kind"): return []
        return self.block(s) if s.get("kind") == "CompoundStmt" else self.stmt_safe(s)

    def stmt(self, s):
        k = s.get("kind"); line = s.get("_line")
        def L(node): node.setdefault("line", line); return node
        if not k or k == "NullStmt": return []
        if k == "CompoundStmt": return [L(N("block", body=self.block(s)))]
        if k == "DeclStmt": return [L(x) for d in s.get("inner", []) for x in self.local_decl(d)]
        if k == "ReturnStmt":
            if not s.get("inner"): return [L(N("return", values=[]))]
            return [L(N("return", values=[self.return_value(s["inner"][0])]))]
        if k == "IfStmt":
            inner = s["inner"]; i = 0; pre = []
            if s.get("hasInit"): pre = self.stmt(inner[0]); i = 1
            if s.get("hasVar"): self.bad(s, "declarations in if conditions are not supported")
            if s.get("isConstexpr"): pass
            cond, then = inner[i], inner[i + 1]
            els = inner[i + 2] if s.get("hasElse") else None
            node = L(N("if", cond=self.cond(cond), then=self.body_stmts(then), **({"else": self.body_stmts(els)} if els else {})))
            return [L(N("block", body=pre + [node]))] if pre else [node]
        if k == "WhileStmt":
            if s.get("hasVar"): self.bad(s, "declarations in while conditions are not supported")
            cond, body = s["inner"]
            self.loops.append({"wrapped": False})
            try: b = self.body_stmts(body)
            finally: self.loops.pop()
            return [L(N("while", cond=self.cond(cond), body=b))]
        if k == "DoStmt":
            body, cond = s["inner"]
            return [L(self.loop_with_tail(N("repeat", body=[], cond=N("not", e=N("paren", e=self.cond(cond)))), body, []))]
        if k == "ForStmt":
            init, condvar, cond, inc, body = s["inner"]
            if condvar and condvar.get("kind"): self.bad(s, "declarations in for conditions are not supported")
            pre = self.stmt(init) if init and init.get("kind") else []
            tail = self.stmt_expr(inc) if inc and inc.get("kind") else []
            c = self.cond(cond) if cond and cond.get("kind") else N("bool", v=True)
            loop = self.loop_with_tail(N("while", cond=c, body=[]), body, tail)
            return [L(N("block", body=pre + [loop]))]
        if k == "CXXForRangeStmt": return [L(self.range_for(s))]
        if k == "SwitchStmt": return [L(self.switch(s))]
        if k == "BreakStmt":
            if not self.loops: self.bad(s, "break outside a loop")
            top = self.loops[-1]
            if top.get("switch"): self.bad(s, "break inside a switch case must be the case's last statement (no early exit from a case)")
            if top["wrapped"]: return [L(N("assign", targets=[var(top["flag"])], values=[N("bool", v=True)])), L(N("break"))]
            return [L(N("break"))]
        if k == "ContinueStmt":
            loop = next((x for x in reversed(self.loops) if not x.get("switch")), None)
            if loop is None: self.bad(s, "continue outside a loop")
            return [L(N("break" if loop["wrapped"] else "continue"))]
        if k in ("CXXTryStmt", "CXXThrowExpr"): self.bad(s, "exceptions are not supported (no try/throw in the subset)")
        if k in ("GotoStmt", "LabelStmt", "IndirectGotoStmt"): self.bad(s, "goto/labels are not supported")
        if k in ("CaseStmt", "DefaultStmt"): self.bad(s, "case label outside a supported switch shape")
        if k.endswith("Expr") or k.endswith("Operator") or k == "ExprWithCleanups": return [L(x) for x in self.stmt_expr(s)]
        self.bad(s, f"unsupported statement {k}")

    def has_continue(self, n):
        if not isinstance(n, dict): return False
        if n.get("kind") == "ContinueStmt": return True
        if n.get("kind") in LOOPS: return False
        return any(self.has_continue(c) for c in n.get("inner", []))

    def loop_with_tail(self, loop, body, tail):
        """while/repeat loop running `tail` (for-increment) after each iteration. A `continue` must still reach the tail:
        the body then runs inside `repeat ... until true` where continue -> break and break -> flag + break."""
        wrapped = self.has_continue(body) and (tail or loop["k"] == "repeat")
        ctx = {"wrapped": bool(wrapped)}
        if wrapped: ctx["flag"] = self.tmpname("brk")
        self.loops.append(ctx)
        try: b = self.body_stmts(body)
        finally: self.loops.pop()
        if wrapped:
            b = [N("local", names=[ctx["flag"]], values=[N("bool", v=False)]), N("repeat", body=b, cond=N("bool", v=True)),
                 N("if", cond=var(ctx["flag"]), then=[N("break")])]
        else:
            b = [N("block", body=b)] if loop["k"] == "repeat" else b  # do-while: body locals must not reach `until`
        loop["body"] = b + tail
        return loop

    def range_for(self, s):
        inner = s["inner"]
        if inner[0] and inner[0].get("kind"): self.bad(s, "range-for init statements are not supported")
        range_decl = inner[1]["inner"][0]; begin_decl = inner[2]["inner"][0]
        rng = self.ex(range_decl["inner"][0])
        rt = self.ety(range_decl["inner"][0])
        if rt.kind not in ("vector", "array", "carray"): self.bad(s, f"range-for over {rt.text} is not supported (vector, array, C array)")
        r, i = self.tmpname("r"), self.tmpname("i")
        self.subst[begin_decl["id"]] = N("index", obj=var(r), idx=var(i))
        self.loops.append({"wrapped": False})
        try:
            body = [x for d in inner[6].get("inner", []) for x in self.local_decl(d)] + self.body_stmts(inner[7])
        finally:
            self.loops.pop(); del self.subst[begin_decl["id"]]
        stop = num(rt.n) if rt.kind in ("array", "carray") and rt.n is not None else N("un", op="#", e=var(r))
        return N("block", body=[N("local", names=[r], values=[rng]),
                                N("for_range", var=i, start=num(1), stop=stop, body=body, inclusive=True)])

    def switch(self, s):
        cond, body = s["inner"][-2], s["inner"][-1]
        if s.get("hasInit") or s.get("hasVar"): self.bad(s, "switch init statements are not supported")
        groups = []  # [labels(list of values or None=default), stmts]
        for it in body.get("inner", []):
            if it.get("kind") in ("CaseStmt", "DefaultStmt"):
                labels, x = [], it
                while x.get("kind") in ("CaseStmt", "DefaultStmt"):
                    if x["kind"] == "CaseStmt":
                        ce = x["inner"][0]
                        if "value" not in ce: self.bad(x, "case label must be a constant")
                        if x.get("isGNURange"): self.bad(x, "case ranges are not supported")
                        labels.append(int(ce["value"]) if re.fullmatch(r"-?\d+", ce["value"]) else ce["value"])
                    else: labels.append(None)
                    x = x["inner"][-1]
                if groups and not groups[-1][1]: groups[-1][0].extend(labels)  # `case 1: case 2:` written as separate labels
                else: groups.append([labels, []])
                if x.get("kind") != "NullStmt" or True: groups[-1][1].append(x)
            else:
                if not groups: self.bad(it, "statement before the first case label")
                groups[-1][1].append(it)
        sv = self.tmpname("s")
        chain, default = [], None
        for gi, (labels, stmts) in enumerate(groups):
            stmts = [x for x in stmts if x.get("kind") != "NullStmt"]
            while stmts and stmts[-1].get("kind") == "CompoundStmt" and stmts[-1].get("inner"):  # case 1: { ...; break; }
                stmts = stmts[:-1] + stmts[-1]["inner"]
            ends = stmts and stmts[-1].get("kind") in ("BreakStmt", "ReturnStmt", "ContinueStmt")
            if not ends and gi != len(groups) - 1 and stmts:
                self.bad(stmts[-1] if stmts else s, "switch fallthrough between non-empty cases is not supported (end the case with break/return)")
            if stmts and stmts[-1].get("kind") == "BreakStmt": stmts = stmts[:-1]
            self.loops.append({"switch": True, "wrapped": False})
            try:
                lowered = [x for st in stmts for x in self.stmt_safe(st)]
            finally: self.loops.pop()
            vals = [v for v in labels if v is not None]
            if None in labels: default = lowered
            if vals:
                c = None
                for v in vals:
                    t = bin_("==", var(sv), num(v) if isinstance(v, int) else N("bool", v=v == "true"))
                    c = t if c is None else N("or", l=c, r=t)
                chain.append((c, lowered))
        node = default if default is not None else None
        tree = None
        for c, b in reversed(chain):
            tree = N("if", cond=c, then=b, **({"else": [tree] if tree else (node or [])} if (tree or node) else {}))
        stmts = [N("local", names=[sv], values=[self.ex(cond)])]
        if tree: stmts.append(tree)
        elif default: stmts += default
        return N("block", body=stmts)

    def local_decl(self, d):
        k = d.get("kind")
        if k in ("TypedefDecl", "TypeAliasDecl", "UsingDecl", "UsingDirectiveDecl", "StaticAssertDecl", "EnumDecl"): return []
        if k == "CXXRecordDecl": self.bad(d, "local classes are not supported")
        if k != "VarDecl": self.bad(d, f"unsupported local declaration {k}")
        if d.get("storageClass") == "static": self.bad(d, f"static local variable '{d['name']}' is not supported (use a global)")
        t = self.ty(d["type"])
        if t.kind == "lambda": self.bad(d, "lambdas are not supported (use a named function)")
        if t.kind in ("ptr", "fn"): self.bad(d, f"pointer variable '{d['name']}': raw pointers are not representable in Luau")
        if t.ref and t.scalar and not t.const:
            self.bad(d, f"non-const reference to scalar '{d['name']}' is not representable in Luau (index the container directly)")
        name = self.ident(d["name"])
        return [N("local", names=[name], values=[self.init_value(d)], line=d.get("_line"))]

    def init_value(self, d):
        t = self.ty(d["type"])
        init = next((c for c in d.get("inner", []) if c.get("kind") and not c["kind"].endswith("Attr")), None) if d.get("init") or d.get("inner") else None
        if init is None: return self.default_value(t, d)
        if t.ref: return self.ex(init)  # alias: no copy
        return self.convert_init(init, t)

    def convert_init(self, e, t):
        return self.ex(e)

    def return_value(self, e):
        x = self.strip(e)
        if x.get("kind") == "CXXConstructExpr" and len(x.get("inner", [])) == 1 and self.is_copy_ctor(x):
            a = self.strip(x["inner"][0])
            if a.get("kind") == "DeclRefExpr":
                d = self.decls.get(a["referencedDecl"]["id"]) or a["referencedDecl"]
                if d.get("kind") in ("VarDecl", "ParmVarDecl") and not self.ty(d["type"]).ref and a["referencedDecl"]["id"] not in self.globals_ \
                        and d.get("storageClass") != "static" and a["referencedDecl"]["id"] not in self.owner:
                    return self.ex(a)  # returning a by-value local: it dies here, no copy needed
        return self.ex(e)

    # ---- expression statements ----
    def stmt_expr(self, e):
        e = self.strip(e, casts=False)
        k = e.get("kind")
        if k in ("CStyleCastExpr", "CXXStaticCastExpr") and e.get("castKind") == "ToVoid":
            return [N("local", names=["_"], values=[self.ex(e["inner"][0])])]
        if k == "BinaryOperator" and e["opcode"] == "=":
            return [N("assign", targets=[self.lv(e["inner"][0])], values=[self.ex(e["inner"][1])])]
        if k == "BinaryOperator" and e["opcode"] == ",":
            return self.stmt_expr(e["inner"][0]) + self.stmt_expr(e["inner"][1])
        if k == "CompoundAssignOperator": return [self.compound(e)]
        if k == "UnaryOperator" and e["opcode"] in ("++", "--"):
            tgt = e["inner"][0]; t = self.ety(tgt)
            if t.kind == "ptr": self.bad(e, "pointer arithmetic is not supported")
            if t.kind == "bool": self.bad(e, "increment of bool is not supported")
            lv = self.lv(tgt)
            op = "+" if e["opcode"] == "++" else "-"
            if t.kind == "int" and t.signed and t.bits >= 32: return [N("assign", targets=[lv], values=[num(1)], op=op)]
            if t.kind == "float" and t.bits == 64: return [N("assign", targets=[lv], values=[num(1)], op=op)]
            self.pure(lv, e)
            promoted = t if t.kind == "float" or t.bits >= 32 else T("int", bits=32, signed=True)
            return [N("assign", targets=[lv], values=[self.conv(self.arith(op, lv, num(1), promoted, e), promoted, t, e)])]
        if k == "CXXOperatorCallExpr":
            d = self.callee_decl(e)
            if d and d.get("name") == "operator=" and (d.get("isImplicit") or self.in_shim(d)):
                return [N("expr", e=R("assign", self.lv(e["inner"][1]), self.ex(e["inner"][2])))]
        if k in ("CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr"):
            c = self.ex(e)
            if c["k"] in ("call", "mcall"): return [N("expr", e=c)]
            return [N("local", names=["_"], values=[c])]
        return [N("local", names=["_"], values=[self.ex(e)])]

    def compound(self, e):
        op = e["opcode"][:-1]; lhs, rhs = e["inner"]
        t = self.ety(lhs)
        if t.kind == "ptr": self.bad(e, "pointer arithmetic is not supported")
        ct, rt = self.ty(e["computeLHSType"]), self.ty(e["computeResultType"])
        lv = self.lv(lhs); r = self.ex(rhs)
        simple = t.kind == ct.kind == rt.kind and t.bits == ct.bits == rt.bits and (
            (t.kind == "int" and t.signed and t.bits >= 32) or (t.kind == "float" and t.bits == 64))
        if simple and op in ("+", "-"): return N("assign", targets=[lv], values=[r], op=op)
        if simple and op == "/" and t.kind == "float": return N("assign", targets=[lv], values=[r], op=op)
        self.pure(lv, e)
        val = self.binary(op, self.conv(lv, t, ct, e), r, ct, rt, e, rtype=self.ety(rhs))
        return N("assign", targets=[lv], values=[self.conv(val, rt, t, e)])

    def pure(self, ir, node):
        def calls(x):
            if isinstance(x, dict):
                if x.get("k") in ("call", "mcall"): return True
                return any(calls(v) for v in x.values())
            if isinstance(x, list): return any(calls(v) for v in x)
            return False
        if calls(ir): self.bad(node, "compound assignment to an lvalue containing a call is not supported (store the index in a local)")

    # ---- expressions ----
    def strip(self, e, casts=True):
        while True:
            k = e.get("kind")
            if k in TRANSPARENT and e.get("inner"): e = e["inner"][0]; continue
            if casts and k in ("ImplicitCastExpr",) and e.get("castKind") in NOOP_CASTS and e.get("inner"): e = e["inner"][0]; continue
            return e

    def cond(self, e):
        t = self.ety(e)
        x = self.ex(e)
        if t.kind == "bool": return x
        return self.conv(x, t, T("bool"), e)

    def lv(self, e):
        x = self.ex(e)
        if x["k"] == "paren": x = x["e"]
        if x["k"] not in ("var", "attr", "index"): self.bad(e, "unsupported assignment target")
        return x

    def ex(self, e):
        k = e.get("kind")
        if k in TRANSPARENT:
            if k == "ConstantExpr" and "value" in e and self.ety(e).kind in ("int", "enum") and re.fullmatch(r"-?\d+", e["value"]):
                return num(int(e["value"]))
            if not e.get("inner"): self.bad(e, f"{k} without operand")
            return self.ex(e["inner"][0])
        if k in ("ImplicitCastExpr", "CStyleCastExpr", "CXXStaticCastExpr", "CXXFunctionalCastExpr"):
            return self.cast(e)
        if k in ("CXXReinterpretCastExpr", "CXXConstCastExpr", "CXXDynamicCastExpr"):
            self.bad(e, f"{k.replace('CXX', '').replace('CastExpr', '').lower()}_cast is not supported")
        if k == "IntegerLiteral":
            v = int(e["value"])
            if v >= 2 ** 53: self.warn_once("bigint", e, "integer literal above 2^53 is not exact in Luau numbers")
            return num(v)
        if k == "CharacterLiteral": return num(int(e["value"]))
        if k == "CXXBoolLiteralExpr": return N("bool", v=bool(e["value"]))
        if k == "FloatingLiteral":
            v = float(e["value"])
            if self.ety(e).bits == 32: v = struct.unpack("<f", struct.pack("<f", v))[0]
            return num(v)
        if k in ("ImplicitValueInitExpr", "CXXScalarValueInitExpr"): return self.default_value(self.ety(e), e)
        if k == "DeclRefExpr": return self.declref(e)
        if k == "MemberExpr": return self.member(e)
        if k == "CXXThisExpr": self.bad(e, "`this` as a pointer value is not supported (use *this or members)")
        if k == "BinaryOperator": return self.binop(e)
        if k == "UnaryOperator": return self.unop(e)
        if k == "CompoundAssignOperator": self.bad(e, "assignment inside an expression is not supported (make it a statement)")
        if k == "ConditionalOperator":
            c, a, b = e["inner"]
            return N("cond", cond=self.cond(c), a=self.ex(a), b=self.ex(b))
        if k in ("CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr"): return self.callx(e)
        if k in ("CXXConstructExpr", "CXXTemporaryObjectExpr"): return self.construct(e, self.ety(e))
        if k == "InitListExpr": return self.initlist(e, self.ety(e))
        if k == "ArraySubscriptExpr":
            base, idx = e["inner"]
            b = self.strip(base, casts=False)
            if b.get("kind") == "ImplicitCastExpr" and b.get("castKind") == "ArrayToPointerDecay": return self.index(self.ex(b["inner"][0]), self.ex(idx))
            self.bad(e, "subscript on a pointer is not supported (arrays and containers only)")
        if k == "StringLiteral": self.bad(e, "string values are not supported (string literals only as printf arguments)")
        if k in ("CXXNewExpr", "CXXDeleteExpr"): self.bad(e, f"{'new' if k == 'CXXNewExpr' else 'delete'}: manual memory management is not supported (use values and std::vector)")
        if k == "CXXNullPtrLiteralExpr": self.bad(e, "nullptr: pointers are not supported")
        if k == "CXXThrowExpr": self.bad(e, "exceptions are not supported (throw)")
        if k == "LambdaExpr": self.bad(e, "lambdas are not supported")
        if k == "UnaryExprOrTypeTraitExpr": self.bad(e, f"{e.get('name', 'sizeof')}: object sizes/layout do not exist in Luau")
        if k == "CXXStdInitializerListExpr": return self.ex(e["inner"][0])
        if k == "RecoveryExpr": self.bad(e, "expression clang could not analyse")
        self.bad(e, f"unsupported expression {k}")

    def index(self, obj, idx):
        i = num(lit_val(idx) + 1) if is_lit(idx) else bin_("+", idx, num(1))
        return N("index", obj=obj, idx=i)

    def declref(self, e):
        rd = e["referencedDecl"]; i = rd["id"]; kind = rd.get("kind")
        if kind == "EnumConstantDecl": return num(self.enum_vals[i])
        if kind in ("VarDecl", "ParmVarDecl", "BindingDecl"):
            if kind == "BindingDecl": self.bad(e, "structured bindings are not supported")
            ci = self.canon(i)
            if ci in self.globals_: return var(self.globals_[ci])
            if i in self.globals_: return var(self.globals_[i])
            own = self.owner.get(ci) or self.owner.get(i)
            d = self.decls.get(i, {})
            if own is not None and d.get("kind") == "VarDecl":
                return N("attr", obj=var(self.records[self.qual_of(own)]["luau"]), name=self.ident(rd["name"]))
            return var(self.ident(rd["name"]))
        if kind in ("FunctionDecl", "CXXMethodDecl"): self.bad(e, "function pointers / function values are not supported")
        self.bad(e, f"reference to unsupported declaration {kind}")

    def member(self, e):
        base = e["inner"][0]
        d = self.decls.get(e["referencedMemberDecl"], {})
        if d.get("kind") == "VarDecl":  # static data member through an object
            return N("attr", obj=var(self.records[self.qual_of(self.owner[e["referencedMemberDecl"]])]["luau"]), name=self.ident(d["name"]))
        if d.get("kind") != "FieldDecl": self.bad(e, f"member '{e.get('name')}' used as a value")
        return N("attr", obj=self.object(base, e), name=self.ident(e["name"]))

    def object(self, base, at):
        b = self.strip(base)
        if b.get("kind") == "CXXThisExpr": return var("self")
        if at.get("isArrow"): self.bad(at, "-> on a pointer is not supported (pointers are not representable)")
        return self.ex(base)

    def cast(self, e):
        ck = e.get("castKind"); inner = e["inner"][0]
        to = self.ety(e)
        if ck in NOOP_CASTS:
            if ck == "UserDefinedConversion" or ck == "ConstructorConversion": return self.ex(inner)
            return self.ex(inner)
        if ck == "ArrayToPointerDecay": self.bad(e, "array-to-pointer decay is not supported (pass std::array/std::vector by reference)")
        if ck == "FunctionToPointerDecay": self.bad(e, "function pointers are not supported")
        if ck in ("IntegralCast", "IntegralToBoolean", "FloatingToBoolean", "FloatingToIntegral", "IntegralToFloating",
                  "FloatingCast", "BooleanToSignedIntegral"):
            fr = self.ety(inner)
            return self.conv(self.ex(inner), fr, to, e)
        self.bad(e, f"conversion {ck} is not supported")

    def conv(self, x, fr: T, to: T, node):
        if fr.kind == "enum": fr = T("int", bits=32, signed=True)
        if to.kind == "enum": to = T("int", bits=32, signed=True)
        if to.kind == "bool":
            if fr.kind == "bool": return x
            if is_lit(x): return N("bool", v=lit_val(x) != 0)
            return bin_("~=", x, num(0))
        if fr.kind == "bool":
            if x["k"] == "bool": return num(1 if x["v"] else 0)
            return N("cond", cond=x, a=num(1), b=num(0)) if to.kind != "float" or to.bits == 64 else N("cond", cond=x, a=num(1), b=num(0))
        if to.kind == "int":
            if fr.kind == "float":
                if is_lit(x):
                    v = float(lit_val(x)); v = float(int(v)) if v == v and abs(v) != float("inf") else v
                    return self.wrap(num(int(v)), to) if v == v and abs(v) != float("inf") else R("trunc", x)
                return self.wrap(R("trunc", x), to, node)
            if fr.kind != "int": self.bad(node, f"conversion from {fr.text} to {to.text} is not supported")
            if self.fits(fr, to): return x
            if x["k"] == "un" and x["op"] == "#" and (to.bits >= 32): return x  # a container length is never negative or >= 2^31
            return self.wrap(x, to, node)
        if to.kind == "float":
            if fr.kind == "int":
                if to.bits == 64 or fr.bits <= 16 or (is_lit(x) and abs(lit_val(x)) < 2 ** 24): return x
                return R("f32", x)
            if fr.kind == "float":
                if to.bits == 64 or fr.bits == 32: return x
                if is_lit(x): return num(struct.unpack("<f", struct.pack("<f", float(lit_val(x))))[0])
                return R("f32", x)
        if to.kind == fr.kind and to.kind in ("class", "vector", "array", "carray"): return x
        self.bad(node, f"conversion from {fr.text} to {to.text} is not supported")

    def fits(self, fr, to):
        if fr.kind != "int" or to.kind != "int": return False
        lo_f, hi_f = self.rng(fr); lo_t, hi_t = self.rng(to)
        return lo_t <= lo_f and hi_f <= hi_t

    def rng(self, t):
        if t.signed: return -(2 ** (t.bits - 1)), 2 ** (t.bits - 1) - 1
        return 0, 2 ** t.bits - 1

    def wrap(self, x, to, node=None):
        if is_lit(x):
            v = int(lit_val(x)); m = 2 ** to.bits
            v %= m
            if to.signed and v >= m // 2: v -= m
            if to.bits == 64 and abs(v) >= 2 ** 53: self.warn_once("u64", node, "64-bit integer values are exact only below 2^53 in Luau")
            return num(v)
        if to.bits == 64:
            self.warn_once("u64", node, "64-bit integer arithmetic is exact only below 2^53 in Luau (wrap at 2^64 is approximated)")
            return bin_("%", x, num(2 ** 64)) if not to.signed else x
        if not to.signed: return bin_("%", x, num(2 ** to.bits))
        if to.bits == 32: return R("s32", x)
        half = 2 ** (to.bits - 1)
        return bin_("-", N("paren", e=bin_("%", N("paren", e=bin_("+", x, num(half))), num(2 * half))), num(half))

    def binop(self, e):
        op = e["opcode"]; a, b = e["inner"]
        if op == "=": self.bad(e, "assignment inside an expression is not supported (make it a statement)")
        if op == ",": self.bad(e, "the comma operator is only supported in for-increments and statements")
        if op in ("&&", "||"):
            return N("and" if op == "&&" else "or", l=self.cond(a), r=self.cond(b))
        ta, tb, tr = self.ety(a), self.ety(b), self.ety(e)
        if ta.kind == "ptr" or tb.kind == "ptr": self.bad(e, "pointer arithmetic/comparison is not supported")
        if op in ("==", "!=", "<", ">", "<=", ">="):
            if ta.kind not in ("int", "float", "bool", "enum"): self.bad(e, f"comparison of {ta.text} is not supported")
            return bin_({"!=": "~="}.get(op, op), self.ex(a), self.ex(b))
        return self.binary(op, self.ex(a), self.ex(b), ta, tr, e, rtype=tb)

    def binary(self, op, x, y, ta, tr, node, rtype=None):
        t = tr
        if t.kind == "enum": t = T("int", bits=32, signed=True)
        if op in ("<<", ">>"):
            if t.kind != "int" or t.bits > 32: self.bad(node, "shifts are supported on 32-bit integers only")
            if op == "<<": r = call("bit32.lshift", x, y)
            else: r = call("bit32.arshift" if t.signed else "bit32.rshift", x, y)
            return R("s32", r) if t.signed else r
        if op in ("&", "|", "^"):
            if t.kind == "bool": return N("cond", cond=bin_("~=", call("bit32.b" + {"&": "and", "|": "or", "^": "xor"}[op], self.conv(x, ta, T("int", bits=32, signed=True), node), self.conv(y, ta, T("int", bits=32, signed=True), node)), num(0)), a=N("bool", v=True), b=N("bool", v=False))
            if t.kind != "int" or t.bits > 32: self.bad(node, "bitwise operators are supported on 32-bit integers only")
            r = call("bit32.b" + {"&": "and", "|": "or", "^": "xor"}[op], x, y)
            return R("s32", r) if t.signed else r
        return self.arith(op, x, y, t, node)

    def arith(self, op, x, y, t, node):
        if t.kind == "float":
            r = bin_(op if op != "%" else "%", x, y)
            if op == "%": self.bad(node, "% on floating point is not C++ (use std::fmod)")
            return R("f32", r) if t.bits == 32 else r
        if t.kind != "int": self.bad(node, f"arithmetic on {t.text} is not supported")
        if op == "/": return R("idiv", x, y)
        if op == "%": return R("imod", x, y)
        if op == "*":
            if not t.signed and t.bits == 32: return R("umul32", x, y)
            r = bin_("+", bin_("*", x, y), num(0))  # + 0 turns IEEE -0 (e.g. 0 * -5) into C++'s 0
        else: r = bin_(op, x, y)
        if t.signed:
            if t.bits == 64: self.warn_once("u64", node, "64-bit integer arithmetic is exact only below 2^53 in Luau")
            return r
        return self.wrap(r, t, node)

    def unop(self, e):
        op = e["opcode"]; a = e["inner"][0]
        if op in ("++", "--"): self.bad(e, f"{op} inside an expression is not supported (make it a statement)")
        if op == "&": self.bad(e, "address-of (&): pointers are not representable in Luau")
        if op == "*":
            s = self.strip(a)
            if s.get("kind") == "DeclRefExpr" and s["referencedDecl"]["id"] in self.subst: return self.subst[s["referencedDecl"]["id"]]
            if s.get("kind") == "CXXThisExpr": return var("self")
            self.bad(e, "dereference (*): pointers are not representable in Luau")
        if op == "!": return N("not", e=self.cond(a))
        t = self.ety(e)
        if op == "+": return self.ex(a)
        if op == "-":
            x = self.ex(a)
            if t.kind == "float":
                if is_lit(x): return num(-lit_val(x))
                return N("un", op="-", e=N("paren", e=x) if x["k"] == "un" else x)
            if is_lit(x): return self.wrap(num(-lit_val(x)), t) if not t.signed else num(-lit_val(x))
            r = bin_("-", num(0), x)  # 0 - x: never IEEE -0
            return r if t.signed else self.wrap(r, t)
        if op == "~":
            if t.kind != "int" or t.bits > 32: self.bad(e, "~ is supported on 32-bit integers only")
            r = call("bit32.bnot", self.ex(a))
            return R("s32", r) if t.signed else r
        if op == "__extension__": return self.ex(a)
        self.bad(e, f"unsupported unary operator {op}")

    # ---- calls ----
    def callee_decl(self, e):
        c = self.strip(e["inner"][0])
        while c.get("kind") == "ImplicitCastExpr" and c.get("castKind") == "FunctionToPointerDecay": c = self.strip(c["inner"][0])
        if c.get("kind") == "DeclRefExpr": return self.decls.get(c["referencedDecl"]["id"]) or c["referencedDecl"]
        if c.get("kind") == "MemberExpr": return self.decls.get(c["referencedMemberDecl"])
        return None

    def args_for(self, d, args):
        return [self.ex(a) for a in args]

    def callx(self, e):
        k = e["kind"]
        if k == "CXXMemberCallExpr":
            me = self.strip(e["inner"][0])
            if me.get("kind") != "MemberExpr": self.bad(e, "call through a member pointer is not supported")
            d = self.decls.get(me["referencedMemberDecl"])
            if d is None: self.bad(e, "call to an unknown method")
            if self.in_shim(d): return self.container_call(e, d, me["inner"][0], e["inner"][1:])
            obj = self.object(me["inner"][0], me)
            return self.method_call(e, d, obj, e["inner"][1:], qualified=self.qualified(me))
        d = self.callee_decl(e)
        if d is None: self.bad(e, "call through a function pointer/object is not supported")
        args = e["inner"][1:]
        if k == "CXXOperatorCallExpr":
            if self.in_shim(d):
                if d.get("kind") == "CXXMethodDecl": return self.container_call(e, d, args[0], args[1:])
                self.bad(e, f"{d.get('name')} is not supported")
            if d.get("kind") == "CXXMethodDecl":
                if d.get("name") == "operator=" and d.get("isImplicit"): self.bad(e, "object assignment inside an expression is not supported")
                return self.method_call(e, d, self.object(args[0], {}), args[1:], qualified=False)
        if self.in_shim(d) or d.get("kind") == "FunctionDecl" and self.qual.get(d["id"], "").startswith("std::"):
            return self.builtin(e, d, args)
        if d.get("kind") == "CXXMethodDecl":  # static method
            info = self.owner_rec(d)
            return call(N("attr", obj=var(info["luau"]), name=self.method_name(d)), *self.args_for(d, args))
        ci = self.canon(d["id"])
        if ci not in self.fname: self.bad(e, f"call to '{d.get('name')}' which is not defined in this file")
        return call(self.fname[ci], *self.args_for(d, args))

    def qualified(self, me):
        """True for `Base::f()` / `obj.Base::f()`: the dump has no qualifier flag, so read the callee's own source range."""
        r = me.get("range", {})
        b, en = r.get("begin", {}), r.get("end", {})
        if "offset" not in b or "offset" not in en or "spellingLoc" in b: return False
        return b"::" in self.src[b["offset"]: en["offset"] + en.get("tokLen", 0)]

    def method_call(self, e, d, obj, args, qualified):
        info = self.owner_rec(d)
        name = self.method_name(d)
        a = self.args_for(d, args)
        if d.get("storageClass") == "static": return call(N("attr", obj=var(info["luau"]), name=name), *a)
        if self.is_virtual(d, info) and not qualified: return N("mcall", obj=obj, name=name, args=a)
        return call(N("attr", obj=var(info["luau"]), name=name), obj, *a)

    def is_virtual(self, d, info):
        if d.get("virtual"): return True
        sig = self._sig(d)
        seen = set()
        while info and info["bases"]:
            b = self.rec(self.ty(info["bases"][0]))
            if not b or b["qual"] in seen: break
            seen.add(b["qual"])
            for m in b["methods"]:
                if m["name"] == d["name"] and self._sig(m) == sig and m.get("virtual"): return True
            info = b
        return False

    def container_call(self, e, d, base, args):
        name = d["name"]; bt = self.ety(base)
        if bt.kind not in ("vector", "array"):
            self.bad(e, f"{name} on {bt.text} is not supported")
        obj = self.ex(base)
        a = [self.ex(x) for x in args]
        size = num(bt.n) if bt.kind == "array" and bt.n is not None else N("un", op="#", e=obj)
        et = bt.elem
        if name == "operator[]": return self.index(obj, a[0])
        if name == "size": return size
        if name == "at": return N("index", obj=obj, idx=R("ati", a[0], size))  # checked; still an lvalue
        if name == "empty": return bin_("==", size, num(0))
        if name == "front": return N("index", obj=obj, idx=num(1))
        if name == "back": return N("index", obj=obj, idx=size)
        if name == "push_back":
            v = a[0]
            if et.table and not self.is_prvalue(args[0]): v = R("copy", v)
            return call("table.insert", obj, v)
        if name == "pop_back": return R("pop", obj)
        if name == "clear": return call("table.clear", obj)
        if name == "resize":
            mk = self.maker(et, a[1] if len(a) > 1 else None, e)
            return R("resize", obj, a[0], mk)
        if name == "fill":
            return R("fill", obj, a[0])
        if name in ("begin", "end"): self.bad(e, "iterators are not supported (use indices or range-for)")
        self.bad(e, f"std::{bt.kind}::{name} is not supported")

    def is_prvalue(self, a):
        x = a
        while x.get("kind") in ("ImplicitCastExpr", "ExprWithCleanups", "CXXBindTemporaryExpr") and x.get("inner"): x = x["inner"][0]
        return x.get("kind") == "MaterializeTemporaryExpr" or x.get("valueCategory") == "prvalue"

    def maker(self, et, value, node):
        """A function producing one fresh element (default-constructed, or a copy of `value`)."""
        if value is not None:
            if et.table: return N("lambda", params=[], body=[N("return", values=[R("copy", value)])])
            return N("lambda", params=[], body=[N("return", values=[value])])
        return N("lambda", params=[], body=[N("return", values=[self.default_value(et, node)])])

    def builtin(self, e, d, args):
        name = d.get("name"); rt = self.ety(e)
        if name == "printf": return self.printf(e, args)
        a = [self.ex(x) for x in args]
        f32 = rt.kind == "float" and rt.bits == 32
        def fl(x): return R("f32", x) if f32 else x
        if name == "printf": return self.printf(e, args)
        if name in INEXACT: self.warn_once("libm:" + name, e, f"{name}: the C library and Luau may differ in the last bit (not correctly rounded)")
        if name in MATH1 and len(a) == 1:
            if name == "abs" and rt.kind == "int": return call("math.abs", a[0])
            fn = MATH1[name]
            return fl(R("trunc", a[0]) if fn == "R.trunc" else call(fn, a[0]))
        if name in MATH2 and len(a) == 2:
            if name == "pow": return fl(bin_("^", a[0], a[1]))
            return fl(call(MATH2[name], a[0], a[1]))
        if name in ("min", "max", "clamp"):
            if not self.ty(args[0].get("type", {})).scalar: self.bad(e, f"std::{name} is supported on numbers only")
            return R({"min": "cmin", "max": "cmax", "clamp": "cclamp"}[name], *a)
        if name == "swap":
            t = self.ety(args[0])
            la, lb = self.lv(args[0]), self.lv(args[1])
            if t.table: return R("swap", la, lb)
            self.bad(e, "std::swap on scalars: write the swap with a temporary local")
        self.bad(e, f"library function '{name}' is not supported")

    def printf(self, e, args):
        f = self.strip(args[0], casts=False)
        while f.get("kind") == "ImplicitCastExpr": f = f["inner"][0]
        if f.get("kind") != "StringLiteral": self.bad(e, "printf format must be a string literal")
        fmt = self.cstr(f["value"])
        def fix(m):
            if m[3] in "pnaA": self.bad(e, f"printf %{m[3]} is not supported")
            conv = {"i": "d", "u": "d"}.get(m[3], m[3])
            return "%" + m[1] + conv
        fmt = re.sub(r"%([-+ #0]*\d*(?:\.\d+)?)(hh|h|ll|l|z|j|t|L)?([a-zA-Z%])", fix, fmt)
        rest = []
        for x in args[1:]:
            s = self.strip(x, casts=False)
            while s.get("kind") == "ImplicitCastExpr" and s.get("castKind") in ("ArrayToPointerDecay", "NoOp"): s = s["inner"][0]
            rest.append(N("str", v=self.cstr(s["value"])) if s.get("kind") == "StringLiteral" else self.ex(x))
        return R("printf", N("str", v=fmt), *rest)

    def cstr(self, lit):
        body = lit[lit.index('"') + 1: lit.rindex('"')]
        return codecs.decode(body.encode("latin-1"), "unicode_escape")

    # ---- objects ----
    def is_copy_ctor(self, x):
        ct = re.sub(r"\s*noexcept.*$", "", x.get("ctorType", {}).get("qualType", ""))
        m = re.fullmatch(r"void \((.*)\)", ct)
        if not m: return False
        ps = split_args(m[1])
        if len(ps) != 1: return False
        pt = self.ty(ps[0]); xt = self.ety(x)
        return pt.ref and (pt.kind == xt.kind) and (pt.kind != "class" or self.rec(pt) is self.rec(xt))

    def resolve_ctor(self, info, x):
        ct = re.sub(r"\s*noexcept.*$", "", x.get("ctorType", {}).get("qualType", "")).replace(" ", "")
        nargs = len([a for a in x.get("inner", []) if a.get("kind") != "CXXDefaultArgExpr"])
        exact = [c for c in info["ctors"] if c.get("type", {}).get("qualType", "").replace(" ", "") == ct]
        if exact: return exact[0]
        same = [c for c in info["ctors"] if len([p for p in c.get("inner", []) if p.get("kind") == "ParmVarDecl"]) == len(x.get("inner", []))]
        return same[0] if len(same) == 1 else None

    def construct(self, x, t: T, into=None):
        """CXXConstructExpr of type t. `into`: construct a base subobject in an existing table (constructor init)."""
        x = self.strip(x, casts=False)
        if x.get("kind") not in ("CXXConstructExpr", "CXXTemporaryObjectExpr"):
            if into is not None: self.bad(x, "unsupported base initializer")
            return self.ex(x)
        args = x.get("inner", [])
        if t.kind == "vector":
            if not args: return N("table", fields=[])
            if self.is_copy_ctor(x):
                return self.ex(args[0]) if self.is_prvalue(args[0]) else R("copy", self.ex(args[0]))
            a0 = self.strip(args[0])
            if a0.get("kind") == "CXXStdInitializerListExpr" or self.ety(args[0]).text.startswith(("std::initializer_list", "initializer_list")):
                il = self.find(a0, "InitListExpr")
                return N("table", fields=[{"value": self.ex(i)} for i in il.get("inner", [])])
            n = self.ex(args[0])
            return R("arr", n, self.maker(t.elem, self.ex(args[1]) if len(args) > 1 else None, x))
        if t.kind in ("array", "carray"):
            if not args: return self.default_value(t, x)
            if self.is_copy_ctor(x): return self.ex(args[0]) if self.is_prvalue(args[0]) else R("copy", self.ex(args[0]))
            self.bad(x, "unsupported std::array construction")
        if t.kind != "class": self.bad(x, f"construction of {t.text} is not supported")
        info = self.rec(t)
        if info is None or info["shim"]: self.bad(x, f"construction of {t.text} is not supported")
        L = info["luau"]
        if self.is_copy_ctor(x) and not self.resolve_ctor(info, x):
            if into is not None: return R("assign", var("self"), self.ex(args[0]))
            if self.is_prvalue(args[0]): return self.ex(args[0])
            return R("copy", self.ex(args[0]), var(L))
        c = self.resolve_ctor(info, x) if (args or info["ctors"]) else None
        a = [self.ex(i) for i in args]
        if c is None:
            if args: self.bad(x, f"cannot resolve the constructor of {t.text} ({x.get('ctorType', {}).get('qualType')})")
            fn = "__init0"
        else: fn = f"__ctor{self.ctor_index(info, c)}"
        if into is not None: return call(N("attr", obj=var(L), name=fn), into, *a)
        return R("make", var(L), N("attr", obj=var(L), name=fn), *a)

    def initlist(self, e, t: T):
        if "array_filler" in e:  # the dump puts [filler, explicit items...] there instead of "inner"
            filler, items = e["array_filler"][0], e["array_filler"][1:]
        else:
            filler, items = None, list(e.get("inner", []))
        if t.scalar:
            return self.ex(items[0]) if items else self.default_value(t, e)
        if t.kind == "array":
            if not items: return self.default_value(t, e)
            inner = self.strip(items[0])
            if inner.get("kind") == "InitListExpr": return self.initlist(inner, self.ty(inner["type"]))
            return self.ex(items[0])
        if t.kind == "carray":
            vals = [self.ex(i) for i in items]
            tbl = N("table", fields=[{"value": v} for v in vals])
            if len(vals) < t.n:
                fill = filler if filler is not None else {"kind": "ImplicitValueInitExpr", "type": {"qualType": t.elem.text}}
                fv = self.ex(fill) if fill.get("kind") else self.default_value(t.elem, e)
                if not t.elem.table and not vals: return call("table.create", num(t.n), fv)
                return R("pad", tbl, num(t.n), N("lambda", params=[], body=[N("return", values=[fv])]))
            return tbl
        if t.kind == "class":
            info = self.rec(t)
            if info["bases"]: self.bad(e, "aggregate initialization of a derived class is not supported")
            if info["ctors"]: self.bad(e, "brace initialization of a class with constructors resolved to an aggregate")
            fields = []
            for f, it in zip(info["fields"], items):
                fields.append({"key": N("str", v=self.ident(f["name"])), "value": self.ex(it)})
            for f in info["fields"][len(items):]:
                fields.append({"key": N("str", v=self.ident(f["name"])), "value": self.field_init(f)})
            return call("setmetatable", N("table", fields=fields), var(info["luau"]))
        if t.kind == "vector": self.bad(e, "unsupported vector initialization")
        self.bad(e, f"brace initialization of {t.text} is not supported")

    def default_value(self, t: T, node):
        if t.kind == "bool": return N("bool", v=False)
        if t.kind in ("int", "enum", "float"): return num(0)
        if t.kind == "vector": return N("table", fields=[])
        if t.kind in ("array", "carray"):
            if t.n is None: self.bad(node, f"array size of {t.text} must be a constant")
            if not t.elem.table: return call("table.create", num(t.n), self.default_value(t.elem, node))
            return R("arr", num(t.n), N("lambda", params=[], body=[N("return", values=[self.default_value(t.elem, node)])]))
        if t.kind == "class":
            info = self.rec(t)
            if info["shim"]: self.bad(node, f"{t.text} is not supported")
            return R("make", var(info["luau"]), N("attr", obj=var(info["luau"]), name=self.default_ctor(info)))
        if t.kind == "ptr": self.bad(node, "pointers are not representable in Luau")
        self.bad(node, f"type {t.text} is not supported")


def clang_ast(src: str, name: str):
    """Runs clang++ on `src` against the shim headers. Returns (ast | None, src_bytes, shim_dir, diagnostics)."""
    clang = core.which("clang++")
    if not clang:
        return None, None, None, [{"level": "error", "line": 0, "msg": "clang++ not found (tools/llvm-mingw); the C++ frontend needs Clang's AST"}]
    tmp = Path(tempfile.mkdtemp(prefix="report-cpp-"))
    shim = tmp / "shim"; shim.mkdir()
    for h, body in SHIM.items(): (shim / h).write_text(body, encoding="utf-8", newline="\n")
    data = src.encode("utf-8")
    f = tmp / (re.sub(r"\W", "_", name) + ".cpp"); f.write_bytes(data)
    try:
        r = subprocess.run([clang, "-x", "c++", "-std=c++17", "-fsyntax-only", "-nostdinc", "-nostdinc++", "-isystem", str(shim),
                            "-fno-color-diagnostics", "-fno-caret-diagnostics", "-Xclang", "-ast-dump=json", str(f)],
                           capture_output=True, timeout=120)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # only the path string of the shim is needed afterwards
    diags = []
    for line in r.stderr.decode("utf-8", "replace").splitlines():
        m = re.match(r"^(.*?):(\d+):\d+: (error|fatal error|warning): (.*)$", line)
        if not m: continue
        msg = m[4]
        hm = re.match(r"'([\w./]+)' file not found", msg)
        if hm: msg = f"header <{hm[1]}> is outside the supported C++ subset (supported: {', '.join(sorted(SHIM))})"
        if Path(m[1]).name != f.name: msg = f"in a supported header: {msg}"
        diags.append({"level": "warning" if m[3] == "warning" else "error", "line": int(m[2]) if Path(m[1]).name == f.name else 0, "msg": msg})
    if r.returncode != 0 or any(d["level"] == "error" for d in diags):
        return None, data, shim, diags or [{"level": "error", "line": 0, "msg": "clang++ failed"}]
    return json.loads(r.stdout), data, shim, diags


def compile_cpp(src: str, name: str = "main"):
    """Returns (luau_source_or_None, uir_document, diagnostics). None when any error diagnostic was raised."""
    from . import luau_dyn
    ast, data, shim, diags = clang_ast(src, name)
    if ast is None: return None, None, diags
    front = CppFront(ast, data, shim)
    front.diags = list(diags)
    mod = front.module(name)
    doc = uir.new({"lang": "C++", "module": name, "parser": "clang -ast-dump=json"})
    doc["code"]["modules"].append(mod)
    doc["diagnostics"] = front.diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("frontend produced invalid UIR: " + "; ".join(errs[:5]))
    if any(d["level"] == "error" for d in front.diags): return None, doc, front.diags
    return luau_dyn.emit_module(mod, mod["exports"]), doc, front.diags
