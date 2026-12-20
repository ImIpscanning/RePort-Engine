"""C subset -> Universal Game IR (function level) -> Luau.  Subset documented in docs/LANGUAGE_SUBSETS.md.
Semantics handled explicitly: C int division/modulo truncate toward zero, float->int truncation,
C truthiness (0 is false; in Luau 0 is truthy), comparisons yielding int 0/1."""
import re, json

IR_VERSION = "0.2.0"  # 0.2: global arrays ("array" stmt, "index" expr, assign.index); 0.1 IR is still valid
TOKEN = re.compile(r"\s+|//[^\n]*|/\*.*?\*/|(?P<pp>#[^\n]*)|(?P<num>0[xX][0-9a-fA-F]+|\d+\.\d*[fF]?|\.\d+[fF]?|\d+)|(?P<id>[A-Za-z_]\w*)"
                   r"|(?P<op>\+\+|--|\+=|-=|\*=|/=|%=|==|!=|<=|>=|&&|\|\||[-+*/%<>=!(){};,\[\]])", re.S)
INT_T = {"int", "long", "short", "char", "bool", "_Bool"}
FLOAT_T = {"float", "double"}
UNSUPPORTED_KW = {"unsigned", "struct", "union", "goto", "switch", "continue", "do", "static", "sizeof", "enum", "typedef"}
BIN_PREC = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}
LUAU_KW = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in", "local", "nil",
           "not", "or", "repeat", "return", "then", "true", "until", "while", "continue", "type", "export"}


class CompileError(Exception):
    def __init__(self, msg, line):
        super().__init__(f"line {line}: {msg}")
        self.line = line


_SCAN = [  # (pattern, construct, alternative) checked on comment-stripped lines
    (re.compile(r'"(?:[^"\\]|\\.)*"'), "string literal", "keep text in the Roblox host/HUD; the port exposes numbers through getters"),
    (re.compile(r"'(?:[^'\\]|\\.)+'"), "character literal", "use the integer code"),
    (re.compile(r"->|\b(?:int|char|float|double|void|bool|long|short|u?int\d+_t|\w+_t)\s*\*+\s*\w+|(?<![&\w)\]\s])\s*&\w|[(,=]\s*&\w"), "pointer or address-of", "use global variables/arrays and return values instead of out-parameters"),
    (re.compile(r"\[[^\]]*\]\s*\["), "multi-dimensional array", "flatten to a 1-D global array indexed y*W+x"),
    (re.compile(r"\bstruct\b|\bunion\b|\btypedef\b"), "struct/union/typedef", "use parallel global arrays or plain ints"),
    (re.compile(r"\bu?int(?:8|16|32|64)_t\b"), "fixed-width integer type", "use int"),
    (re.compile(r"\bunsigned\b"), "unsigned type", "use int and keep values in range explicitly"),
    (re.compile(r"\b(?:goto|switch|continue|do|static|sizeof|enum)\b"), "keyword outside the subset (UNSUPPORTED_KW)",
     "rewrite with if/else, while/for and plain globals"),
    (re.compile(r"\b(?:printf|puts|putchar|getchar|scanf|usleep|sleep|signal|tcgetattr|tcsetattr|exit|malloc|free|memcpy|memset|strcmp|strlen)\s*\("),
     "C library / platform I/O call", "move input, output and timing to the Roblox host; the game exposes step(inputs) and getters"),
    (re.compile(r"\b(?:rand|srand|time)\s*\("), "non-deterministic library call", "use a deterministic PRNG written in the game (e.g. an LCG) seeded by a constant"),
    (re.compile(r"\bmain\s*\("), "main() loop", "replace the loop with a step(...) function called once per frame by the host"),
]


def subset_scan(src):
    """Every line with a construct outside the C subset, with an alternative: [{line, construct, text, alternative}].
    Heuristic (regex on comment-stripped lines): complements CompileError, which stops at the first error."""
    src = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), src, flags=re.S)
    out = []
    for n, raw in enumerate(src.splitlines(), 1):
        ln = raw.split("//")[0]
        if ln.lstrip().startswith("#"):
            m = re.match(r"\s*#\s*include\s*<(\w+)\.h>", ln)
            if m and m.group(1) not in ("stdbool", "math"):
                out.append({"line": n, "construct": f"#include <{m.group(1)}.h>", "text": raw.strip(),
                            "alternative": "platform headers are not translated; keep that functionality in the Roblox host"})
            continue
        for pat, what, alt in _SCAN:
            if pat.search(ln):
                out.append({"line": n, "construct": what, "text": raw.strip()[:120], "alternative": alt})
    return out


def tokenize(src):
    toks, line, pos, diags = [], 1, 0, []
    while pos < len(src):
        m = TOKEN.match(src, pos)
        if not m:
            raise CompileError(f"unexpected character {src[pos]!r}", line)
        if m.group("pp"):
            diags.append({"level": "warning", "line": line, "msg": f"preprocessor line ignored: {m.group('pp').strip()}"})
        for kind in ("num", "id", "op"):
            if m.group(kind):
                toks.append((kind, m.group(kind), line))
        line += m.group(0).count("\n")
        pos = m.end()
    toks.append(("eof", "", line))
    return toks, diags


class Parser:
    def __init__(self, src):
        self.toks, self.diags = tokenize(src)
        self.i = 0

    def peek(self, o=0): return self.toks[self.i + o]
    def next(self):
        t = self.toks[self.i]; self.i += 1; return t
    def at(self, v): return self.peek()[1] == v and self.peek()[0] != "num"
    def expect(self, v):
        t = self.next()
        if t[1] != v:
            raise CompileError(f"expected {v!r}, got {t[1]!r}", t[2])
        return t
    def ident(self):
        t = self.next()
        if t[0] != "id":
            raise CompileError(f"expected identifier, got {t[1]!r}", t[2])
        if t[1] in UNSUPPORTED_KW:
            raise CompileError(f"'{t[1]}' is outside the supported C subset", t[2])
        return t[1]

    def is_type(self):
        k, v, line = self.peek()
        if k == "id" and v in UNSUPPORTED_KW:
            raise CompileError(f"'{v}' is outside the supported C subset", line)
        return k == "id" and v in INT_T | FLOAT_T | {"void", "const"}

    def ctype(self):
        while self.at("const"): self.next()
        k, v, line = self.next()
        while self.at("const"): self.next()
        if self.at("*"):
            raise CompileError("pointers are outside the supported C subset", line)
        return "float" if v in FLOAT_T else "void" if v == "void" else "int"

    def program(self):
        funcs, globs = [], []
        while self.peek()[0] != "eof":
            line, start = self.peek()[2], self.i
            ret = self.ctype()
            if self.peek(1)[1] != "(":  # global variable(s): module-level state
                self.i = start; globs += self.decl(glob=True); self.expect(";"); continue
            name = self.ident(); self.expect("(")
            params = []
            if self.at("void") and self.peek(1)[1] == ")": self.next()
            while not self.at(")"):
                t = self.ctype(); params.append({"name": self.ident(), "type": t})
                if not self.at(")"): self.expect(",")
            self.expect(")")
            if self.at(";"):  # prototype
                self.next(); continue
            funcs.append({"kind": "function", "name": name, "params": params, "ret": ret,
                          "body": self.block(), "provenance": {"lang": "C", "line": line}})
        return funcs, globs

    def body(self):
        """Statement used as if/loop body; a braced block is unwrapped (its scope is the body's)."""
        s = self.stmt()
        return s[0]["body"] if len(s) == 1 and s[0]["k"] == "block" else s

    def block(self):
        self.expect("{"); out = []
        while not self.at("}"): out += self.stmt()
        self.expect("}"); return out

    def stmt(self):
        k, v, line = self.peek()
        if v == "{": return [{"k": "block", "body": self.block()}]
        if self.is_type(): s = self.decl(); self.expect(";"); return s
        if v == "return":
            self.next(); e = None if self.at(";") else self.expr(); self.expect(";")
            return [{"k": "return", "value": e, "line": line}]
        if v == "break": self.next(); self.expect(";"); return [{"k": "break"}]
        if v == "if":
            self.next(); self.expect("("); c = self.expr(); self.expect(")")
            then = self.body(); els = None
            if self.at("else"): self.next(); els = self.body()
            return [{"k": "if", "cond": c, "then": then, "else": els}]
        if v == "while":
            self.next(); self.expect("("); c = self.expr(); self.expect(")")
            return [{"k": "while", "cond": c, "body": self.body()}]
        if v == "for":
            self.next(); self.expect("(")
            init = [] if self.at(";") else (self.decl() if self.is_type() else self.simple())
            self.expect(";")
            cond = {"k": "num", "v": "1"} if self.at(";") else self.expr(); self.expect(";")
            step = [] if self.at(")") else self.simple(); self.expect(")")
            return [{"k": "for", "init": init, "cond": cond, "step": step, "body": self.body()}]
        s = self.simple(); self.expect(";"); return s

    def decl(self, glob=False):
        const = self.at("const"); t = self.ctype(); out = []
        while True:
            line = self.peek()[2]; name = self.ident()
            if self.at("["):
                if not glob: raise CompileError("local arrays are outside the supported C subset (use a global array)", line)
                out.append(self.array(name, t, const, line))
                if not self.at(","): return out
                self.next(); continue
            init = None
            if self.at("="): self.next(); init = self.expr()
            out.append({"k": "local", "name": name, "type": t, "init": init, "line": line})
            if not self.at(","): return out
            self.next()

    def array(self, name, t, const, line):
        """Global 1-D array: `T name[N]`, `T name[N] = {...}`, `T name[] = {...}`; missing elements are 0 as in C."""
        self.expect("[")
        size = None
        if self.peek()[0] == "num": size = int(self.next()[1])
        self.expect("]")
        if self.at("["): raise CompileError("multi-dimensional arrays are outside the supported C subset", line)
        init = []
        if self.at("="):
            self.next(); self.expect("{")
            while not self.at("}"):
                init.append(self.expr())
                if not self.at("}"): self.expect(",")
            self.expect("}")
        size = len(init) if size is None else size
        if size <= 0: raise CompileError(f"array '{name}' needs a positive size", line)
        if len(init) > size: raise CompileError(f"too many initializers for '{name}[{size}]'", line)
        return {"k": "array", "name": name, "type": t, "size": size, "init": init, "const": const, "line": line}

    def simple(self):
        k, v, line = self.peek()
        if v in ("++", "--"):
            self.next(); n = self.ident()
            return [{"k": "assign", "name": n, "op": v[0], "value": {"k": "num", "v": "1"}, "line": line}]
        if k == "id" and self.peek(1)[1] == "[":  # element assignment: a[i] op= v
            start = self.i; n = self.ident(); self.next(); idx = self.expr(); self.expect("]")
            if self.peek()[1] in ("=", "+=", "-=", "*=", "/=", "%=", "++", "--"):
                op = self.next()[1]
                if op in ("++", "--"):
                    return [{"k": "assign", "name": n, "index": idx, "op": op[0], "value": {"k": "num", "v": "1"}, "line": line}]
                return [{"k": "assign", "name": n, "index": idx, "op": op[:-1] or None, "value": self.expr(), "line": line}]
            self.i = start
        if k == "id" and self.peek(1)[1] in ("=", "+=", "-=", "*=", "/=", "%=", "++", "--"):
            n = self.ident(); op = self.next()[1]
            if op in ("++", "--"):
                return [{"k": "assign", "name": n, "op": op[0], "value": {"k": "num", "v": "1"}, "line": line}]
            return [{"k": "assign", "name": n, "op": op[:-1] or None, "value": self.expr(), "line": line}]
        return [{"k": "expr", "value": self.expr(), "line": line}]

    def expr(self, minp=1):
        left = self.unary()
        while self.peek()[0] == "op" and BIN_PREC.get(self.peek()[1], 0) >= minp:
            op = self.next()[1]
            left = {"k": "bin", "op": op, "l": left, "r": self.expr(BIN_PREC[op] + 1)}
        if self.peek()[1] in ("=", "++", "--", "+=", "-="):
            raise CompileError("assignment/increment inside an expression is outside the supported subset", self.peek()[2])
        return left

    def unary(self):
        k, v, line = self.peek()
        if v in ("-", "!", "+"):
            self.next(); e = self.unary()
            return e if v == "+" else {"k": "un", "op": v, "e": e}
        if v == "(":
            self.next()
            if self.is_type():  # cast
                t = self.ctype(); self.expect(")")
                return {"k": "cast", "type": t, "e": self.unary()}
            e = self.expr(); self.expect(")"); return e
        if k == "num":
            self.next()
            if v[:2] in ("0x", "0X"): return {"k": "num", "v": str(int(v, 16))}  # hex literal (int)
            return {"k": "num", "v": v.rstrip("fF")}
        if k == "id":
            n = self.ident()
            if self.at("("):
                self.next(); args = []
                while not self.at(")"):
                    args.append(self.expr())
                    if not self.at(")"): self.expect(",")
                self.expect(")")
                return {"k": "call", "name": n, "args": args, "line": line}
            if self.at("["):
                self.next(); idx = self.expr(); self.expect("]")
                return {"k": "index", "name": n, "idx": idx, "line": line}
            return {"k": "var", "name": n, "line": line}
        raise CompileError(f"unexpected token {v!r}", line)


# ---------------- type pass ----------------
class Typer:
    def __init__(self, funcs, globs):
        self.sigs = {f["name"]: f for f in funcs}
        self.diags = []
        self.globals = {}
        for g in globs: self.stmt(g, [self.globals])

    def run(self, f):
        self.ret = f["ret"]
        scope = [self.globals, {p["name"]: p["type"] for p in f["params"]}]
        self.stmts(f["body"], scope)

    def lookup(self, scope, n, line, want_array=False):
        for s in reversed(scope):
            if n in s:
                t = s[n]
                if isinstance(t, tuple) != want_array:
                    raise CompileError(f"'{n}' is {'not ' if want_array else ''}an array" + ("" if want_array else "; index it"), line)
                return t
        raise CompileError(f"undeclared identifier '{n}'", line)

    def stmts(self, ss, scope):
        scope.append({})
        for s in ss: self.stmt(s, scope)
        scope.pop()

    def stmt(self, s, scope):
        k = s["k"]
        if k == "array":
            for e in s["init"]:
                self.expr(e, scope)
                if e["k"] not in ("num", "un") or (e["k"] == "un" and e["e"]["k"] != "num"):
                    raise CompileError(f"initializer of '{s['name']}' must be a constant", s["line"])
            scope[-1][s["name"]] = ("array", s["type"], s["const"])
            self.diags.append({"level": "info", "line": s["line"], "msg": f"'{s['name']}[{s['size']}]': out-of-range index is undefined in C; the Luau port raises an error instead"})
        elif k == "local":
            if s["init"]: self.expr(s["init"], scope)
            else: self.diags.append({"level": "info", "line": s["line"], "msg": f"uninitialized '{s['name']}' set to 0 (C leaves it indeterminate)"})
            scope[-1][s["name"]] = s["type"]
        elif k == "assign":
            if "index" in s:
                _, s["type"], const = self.lookup(scope, s["name"], s["line"], want_array=True)
                if const: raise CompileError(f"assignment to const array '{s['name']}'", s["line"])
                self.expr(s["index"], scope)
            else:
                s["type"] = self.lookup(scope, s["name"], s["line"])
            self.expr(s["value"], scope)
        elif k in ("expr",): self.expr(s["value"], scope)
        elif k == "return":
            if s["value"]: self.expr(s["value"], scope)
            s["type"] = self.ret
        elif k == "if":
            self.expr(s["cond"], scope); self.stmts(s["then"], scope)
            if s["else"]: self.stmts(s["else"], scope)
        elif k == "while": self.expr(s["cond"], scope); self.stmts(s["body"], scope)
        elif k == "for":
            scope.append({})
            for i in s["init"]: self.stmt(i, scope)
            self.expr(s["cond"], scope); self.stmts(s["body"], scope)
            for i in s["step"]: self.stmt(i, scope)
            scope.pop()
        elif k == "block": self.stmts(s["body"], scope)

    def expr(self, e, scope):
        k = e["k"]
        if k == "num": e["t"] = "float" if "." in e["v"] else "int"
        elif k == "var": e["t"] = self.lookup(scope, e["name"], e["line"])
        elif k == "index":
            _, e["t"], _ = self.lookup(scope, e["name"], e["line"], want_array=True); self.expr(e["idx"], scope)
            if e["idx"]["t"] == "float": raise CompileError("array index must be an integer", e["line"])
        elif k == "cast": self.expr(e["e"], scope); e["t"] = e["type"]
        elif k == "call":
            f = self.sigs.get(e["name"])
            if not f: raise CompileError(f"call to unknown function '{e['name']}' (only functions defined in the input are supported)", e["line"])
            if len(f["params"]) != len(e["args"]): raise CompileError(f"wrong argument count for '{e['name']}'", e["line"])
            for a, p in zip(e["args"], f["params"]): self.expr(a, scope); a["want"] = p["type"]
            e["t"] = f["ret"]
        elif k == "un":
            self.expr(e["e"], scope); e["t"] = "bool" if e["op"] == "!" else ("int" if e["e"]["t"] == "bool" else e["e"]["t"])
        elif k == "bin":
            self.expr(e["l"], scope); self.expr(e["r"], scope)
            if BIN_PREC[e["op"]] <= 4: e["t"] = "bool"
            else:
                e["t"] = "float" if "float" in (e["l"]["t"], e["r"]["t"]) else "int"
                if e["op"] == "%" and e["t"] == "float": raise CompileError("'%' on floating point is invalid C", 0)
        return e


def parse_c(src):
    p = Parser(src)
    funcs, globs = p.program()
    t = Typer(funcs, globs)
    for f in funcs: t.run(f)
    diags = p.diags + t.diags + [{"level": "info", "line": 0, "msg": "int overflow is not wrapped to 32 bits (Luau numbers are doubles); exact for |x| < 2^53"},
                                 {"level": "info", "line": 0, "msg": "integer division by zero yields inf/nan instead of C undefined behaviour"}]
    return {"ir_version": IR_VERSION, "source_lang": "C", "globals": globs, "functions": funcs, "diagnostics": diags}


IR_STMT = {"local", "array", "assign", "expr", "return", "break", "if", "while", "for", "block"}
IR_EXPR = {"num", "var", "cast", "call", "un", "bin", "index"}


def validate_ir(ir):
    """Schema check of the IR. Returns list of problems."""
    errs = []
    if ir.get("ir_version", "").split(".")[0] != IR_VERSION.split(".")[0]:
        errs.append(f"incompatible ir_version {ir.get('ir_version')}")
    def ex(e, path):
        if not isinstance(e, dict) or e.get("k") not in IR_EXPR: errs.append(f"{path}: bad expr"); return
        for c in ("l", "r", "e", "idx"):
            if c in e: ex(e[c], path + "." + c)
        for i, a in enumerate(e.get("args", [])): ex(a, f"{path}.args[{i}]")
    def st(ss, path):
        for i, s in enumerate(ss or []):
            p = f"{path}[{i}]"
            if s.get("k") not in IR_STMT: errs.append(f"{p}: bad stmt"); continue
            for c in ("value", "init", "cond", "index"):
                if isinstance(s.get(c), dict): ex(s[c], p + "." + c)
            if s.get("k") == "array":
                if not isinstance(s.get("size"), int) or s["size"] < len(s.get("init", [])): errs.append(f"{p}: bad array size")
                for j, e in enumerate(s.get("init", [])): ex(e, f"{p}.init[{j}]")
            for c in ("then", "else", "body", "step"):
                if isinstance(s.get(c), list): st(s[c], p + "." + c)
            if s.get("k") == "for": st(s["init"], p + ".init")
    st(ir.get("globals"), "globals")
    for f in ir.get("functions", []):
        if not f.get("name"): errs.append("function without name")
        st(f.get("body"), f"fn {f.get('name')}")
    return errs


# ---------------- Luau generation ----------------
LUAU_PREC = {"or": 1, "and": 2, "==": 3, "~=": 3, "<": 3, "<=": 3, ">": 3, ">=": 3, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}
HELPERS = {
    "__c_trunc": "local function __c_trunc(x: number): number\n\treturn if x < 0 then math.ceil(x) else math.floor(x)\nend",
    "__c_idiv": "local function __c_idiv(a: number, b: number): number\n\treturn __c_trunc(a / b)\nend",
    "__c_imod": "local function __c_imod(a: number, b: number): number\n\treturn a - __c_idiv(a, b) * b\nend",
}
HELPER_DEPS = {"__c_idiv": ["__c_trunc"], "__c_imod": ["__c_idiv", "__c_trunc"], "__c_trunc": []}


class LuauGen:
    def __init__(self, ir):
        self.ir, self.used = ir, set()

    def name(self, n): return n + "_" if n in LUAU_KW else n

    def use(self, h):
        self.used.add(h)
        for d in HELPER_DEPS[h]: self.used.add(d)

    def coerce(self, e, want):
        """Value of e converted to C type `want` (int/float)."""
        s, p = self.val(e)
        if want == "int" and e["t"] == "float":
            self.use("__c_trunc"); return f"__c_trunc({s})", 9
        return s, p

    def val(self, e):
        """(code, precedence) of e as a number."""
        if e["t"] == "bool":
            c, _ = self.cond(e); return f"(if {c} then 1 else 0)", 9
        return self.raw(e)

    def cond(self, e):
        if e["t"] == "bool": return self.raw(e)
        s, p = self.raw(e); return f"{self.paren(s, p, 3)} ~= 0", 3

    def paren(self, s, p, need): return f"({s})" if p < need else s

    def raw(self, e):
        k = e["k"]
        if k == "num": return e["v"], 9
        if k == "var": return self.name(e["name"]), 9
        if k == "index": return f"{self.name(e['name'])}[{self.idx(e['idx'])}]", 9
        if k == "cast": return self.coerce(e["e"], e["type"])
        if k == "call":
            args = ", ".join(self.coerce(a, a["want"])[0] for a in e["args"])
            return f"{self.name(e['name'])}({args})", 9
        if k == "un":
            if e["op"] == "!":
                c, p = self.cond(e["e"]); return f"not {self.paren(c, p, 7)}", 7
            s, p = self.val(e["e"]); return f"-{self.paren(s, p, 7)}", 7
        op = e["op"]
        if op in ("&&", "||"):
            lop = "and" if op == "&&" else "or"; pr = LUAU_PREC[lop]
            l, lp = self.cond(e["l"]); r, rp = self.cond(e["r"])
            return f"{self.paren(l, lp, pr)} {lop} {self.paren(r, rp, pr + 1)}", pr
        l, lp = self.val(e["l"]); r, rp = self.val(e["r"])
        if e["t"] == "int" and op in ("/", "%"):
            h = "__c_idiv" if op == "/" else "__c_imod"; self.use(h)
            return f"{h}({l}, {r})", 9
        lop = "~=" if op == "!=" else op; pr = LUAU_PREC[lop]
        return f"{self.paren(l, lp, pr)} {lop} {self.paren(r, rp, pr + 1)}", pr

    def idx(self, e):
        """C index (0-based) -> Luau table index (1-based)."""
        if e["k"] == "num": return str(int(e["v"]) + 1)
        s, p = self.val(e); return f"{self.paren(s, p, 5)} + 1"

    def block(self, ss, ind):
        return [line for s in ss for line in self.stmt(s, ind)]

    def stmt(self, s, ind):
        t, k = "\t" * ind, s["k"]
        if k == "local":
            v = self.coerce(s["init"], s["type"])[0] if s["init"] else "0"
            return [f"{t}local {self.name(s['name'])}: number = {v}"]
        if k == "array":
            vals = [self.coerce(e, s["type"])[0] for e in s["init"]] + ["0"] * (s["size"] - len(s["init"]))
            rows = [", ".join(vals[i:i + 16]) for i in range(0, len(vals), 16)]
            kind = "const " if s["const"] else ""
            return [f"{t}-- {kind}{s['type']} {s['name']}[{s['size']}] (C index i -> Luau index i + 1)",
                    f"{t}local {self.name(s['name'])}: {{number}} = {{", *[f"{t}\t{r}," for r in rows], f"{t}}}"]
        if k == "assign" and "index" in s:
            n = self.name(s["name"])
            if not s["op"]:
                return [f"{t}{n}[{self.idx(s['index'])}] = {self.coerce(s['value'], s['type'])[0]}"]
            # compound: evaluate the index once, as C does
            e = {"k": "bin", "op": s["op"], "l": {"k": "var", "name": "__i_elem", "t": s["type"]}, "r": s["value"]}
            e["t"] = "float" if "float" in (s["type"], s["value"]["t"]) else "int"
            return [f"{t}do", f"{t}\tlocal __i = {self.idx(s['index'])}", f"{t}\tlocal __i_elem = {n}[__i]",
                    f"{t}\t{n}[__i] = {self.coerce(e, s['type'])[0]}", f"{t}end"]
        if k == "assign":
            n = self.name(s["name"])
            if s["op"]:
                e = {"k": "bin", "op": s["op"], "l": {"k": "var", "name": s["name"], "t": s["type"]}, "r": s["value"]}
                e["t"] = "float" if "float" in (s["type"], s["value"]["t"]) else "int"
            else:
                e = s["value"]
            return [f"{t}{n} = {self.coerce(e, s['type'])[0]}"]
        if k == "expr":
            code = self.raw(s["value"])[0]
            return [f"{t}{code}" if s["value"]["k"] == "call" else f"{t}local _ = {code}"]
        if k == "return":
            return [f"{t}return" + (f" {self.coerce(s['value'], s['type'])[0]}" if s["value"] else "")]
        if k == "break": return [f"{t}break"]
        if k == "block": return [f"{t}do", *self.block(s["body"], ind + 1), f"{t}end"]
        if k == "while": return [f"{t}while {self.cond(s['cond'])[0]} do", *self.block(s["body"], ind + 1), f"{t}end"]
        if k == "for":
            return [f"{t}do", *self.block(s["init"], ind + 1),
                    f"{t}\twhile {self.cond(s['cond'])[0]} do", *self.block(s["body"], ind + 2),
                    *self.block(s["step"], ind + 2), f"{t}\tend", f"{t}end"]
        if k == "if":
            out = [f"{t}if {self.cond(s['cond'])[0]} then", *self.block(s["then"], ind + 1)]
            els = s["else"]
            while els and len(els) == 1 and els[0]["k"] == "if":
                out += [f"{t}elseif {self.cond(els[0]['cond'])[0]} then", *self.block(els[0]["then"], ind + 1)]
                els = els[0]["else"]
            if els: out += [f"{t}else", *self.block(els, ind + 1)]
            return out + [f"{t}end"]
        raise ValueError(f"unknown stmt {k}")

    def module(self):
        funcs = self.ir["functions"]
        glines = self.block(self.ir.get("globals") or [], 0)  # before helpers are collected
        defined, forward, body = set(), [], []
        for f in funcs:  # forward-declare functions called before their definition
            calls = set(re.findall(r"'name': '(\w+)'", str(f["body"])))
            forward += [self.name(c) for c in calls if c in {g["name"] for g in funcs} - defined - {f["name"]}]
            defined.add(f["name"])
        forward = sorted(set(forward))
        for f in funcs:
            params = ", ".join(f"{self.name(p['name'])}: number" for p in f["params"])
            ret = "" if f["ret"] == "void" else ": number"
            kw = "function" if self.name(f["name"]) in forward else "local function"
            body += [f"-- source: C line {f['provenance']['line']}",
                     f"{kw} {self.name(f['name'])}({params}){ret}", *self.block(f["body"], 1), "end", ""]
        helpers = [HELPERS[h] for h in ("__c_trunc", "__c_idiv", "__c_imod") if h in self.used]
        head = ["--!strict", "-- Generated by RePort Engine from C (IR " + self.ir["ir_version"] + "). Editable.", ""]
        if helpers: head += ["-- C semantics: integer division/modulo truncate toward zero", *helpers, ""]
        if glines: head += ["-- module state (C globals)", *glines, ""]
        if forward: head += [f"local {', '.join(forward)}", ""]
        exports = ", ".join(f"{self.name(f['name'])} = {self.name(f['name'])}" for f in funcs)
        return "\n".join(head + body + [f"return {{ {exports} }}", ""])


def c_to_luau(src):
    ir = parse_c(src)
    errs = validate_ir(ir)
    if errs: raise CompileError("IR validation failed: " + "; ".join(errs), 0)
    return LuauGen(ir).module(), ir


LUA_CHECKS = [  # (regex, level, message) — Lua 5.x features that differ in Roblox Luau
    (r"\bgoto\b|::\w+::", "error", "goto/labels are not supported in Luau"),
    (r"\b(setfenv|getfenv)\b", "warning", "setfenv/getfenv deoptimize Luau and are discouraged"),
    (r"\b(loadstring|load|dofile|loadfile)\s*\(", "error", "dynamic code loading is disabled in Roblox"),
    (r"\bio\.|\bos\.(execute|remove|rename|exit|getenv)", "error", "io/os file & process APIs do not exist in Roblox"),
    (r"require\s*\(?\s*[\"']", "warning", "string-path require must be rewritten to ModuleScript instance paths"),
    (r"[^<>~=]\s(<<|>>|&|\|)\s|~\w", "error", "Lua 5.3 bitwise operators: rewrite with bit32"),
    (r"\bmath\.random\b", "info", "math.random sequence differs from reference; use Random.new(seed) for determinism"),
]


def lua_diagnostics(src):
    out = []
    for i, line in enumerate(src.splitlines(), 1):
        code = line.split("--")[0]
        for rx, lvl, msg in LUA_CHECKS:
            if re.search(rx, code): out.append({"level": lvl, "line": i, "msg": msg})
    return out


if __name__ == "__main__":
    import sys
    code, ir = c_to_luau(open(sys.argv[1], encoding="utf-8").read())
    print(code); print(json.dumps(ir["diagnostics"], indent=1), file=sys.stderr)
