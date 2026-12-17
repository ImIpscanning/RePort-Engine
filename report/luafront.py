"""Lua frontend (V5 §6): Lua 5.1-5.4 / LuaJIT source -> AST (own recursive-descent parser) -> UIR dyn-1 -> Luau.

Luau descends from Lua 5.1, so most constructs map one to one; the frontend's job is the differences, each one either
rewritten or reported with a line number (docs/LANGUAGE_SUBSETS.md, Lua section):
  rewritten  bitwise operators (5.3) -> bit32 (32-bit: warning), `goto continue` at the end of a loop body -> continue,
             <const> locals -> plain locals, hex floats -> decimal, 5.1 names (table.getn, math.mod, string.gfind),
             LuaJIT bit.* -> bit32.*, print/tostring -> Lua-compatible number formatting (%.14g)
  errors     goto/labels (other), <close>, _ENV, setfenv/getfenv, load/loadstring/dofile/loadfile, io.*, os.exit/
             execute/getenv/remove/rename/tmpname, string.dump, math.type/maxinteger/mininteger, collectgarbage
             (other than "count"), ffi/jit, module()
  warnings   integer subtype (5.3+): Luau numbers are doubles, exact below 2^53, and integral floats print without
             ".0"; integer overflow does not wrap; `..` on numbers uses Luau formatting"""
import re
from . import uir

KEYWORDS = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in", "local",
            "nil", "not", "or", "repeat", "return", "then", "true", "until", "while"}
SYMBOLS = sorted(["...", "..", "==", "~=", "<=", ">=", "<<", ">>", "//", "::", "+", "-", "*", "/", "%", "^", "#", "&",
                  "~", "|", "<", ">", "=", "(", ")", "{", "}", "[", "]", ";", ":", ",", "."], key=len, reverse=True)
BINARY = {  # Lua 5.4 precedence: (left, right) binding powers
    "or": (1, 1), "and": (2, 2), "<": (3, 3), ">": (3, 3), "<=": (3, 3), ">=": (3, 3), "~=": (3, 3), "==": (3, 3),
    "|": (4, 4), "~": (5, 5), "&": (6, 6), "<<": (7, 7), ">>": (7, 7), "..": (9, 8), "+": (10, 10), "-": (10, 10),
    "*": (11, 11), "/": (11, 11), "//": (11, 11), "%": (11, 11), "^": (14, 13)}
UNARY_PRIO = 12
ERROR_GLOBALS = {"setfenv": "setfenv is not available in Roblox", "getfenv": "getfenv is not available in Roblox",
                 "load": "load() compiles code at run time (disabled in Roblox)", "loadstring": "loadstring is disabled in Roblox",
                 "dofile": "dofile reads files (no file system in Roblox)", "loadfile": "loadfile reads files (no file system in Roblox)",
                 "module": "module() (Lua 5.1) is not supported: return a table instead", "_ENV": "_ENV is not supported in Luau",
                 "io": "the io library does not exist in Roblox", "ffi": "LuaJIT ffi cannot be represented in Luau",
                 "jit": "LuaJIT jit.* has no Luau equivalent"}
ERROR_MEMBERS = {("os", "exit"), ("os", "execute"), ("os", "getenv"), ("os", "remove"), ("os", "rename"), ("os", "tmpname"),
                 ("string", "dump"), ("math", "type"), ("math", "maxinteger"), ("math", "mininteger"), ("math", "ult")}
RENAMES = {("table", "getn"): None, ("math", "mod"): ("math", "fmod"), ("string", "gfind"): ("string", "gmatch")}


class LuaSyntaxError(Exception):
    pass


def N(k, **kw): return {"k": k, **kw}


# ---------------- lexer ----------------
def lex(src: str):
    toks, i, line, n = [], 0, 1, len(src)
    if src.startswith("#"):  # shebang
        i = src.find("\n") if "\n" in src else n
    def long_bracket(j):
        m = re.match(r"\[(=*)\[", src[j:])
        if not m: return None
        close = "]" + m[1] + "]"; start = j + len(m[0]); end = src.find(close, start)
        if end < 0: raise LuaSyntaxError(f"line {line}: unfinished long bracket")
        body = src[start:end]
        if body.startswith("\r\n"): body = body[2:]
        elif body.startswith("\n"): body = body[1:]
        return body, end + len(close)
    while i < n:
        c = src[i]
        if c == "\n": line += 1; i += 1; continue
        if c in " \t\r\f\v": i += 1; continue
        if src.startswith("--", i):
            lb = long_bracket(i + 2) if src.startswith("[", i + 2) else None
            if lb: line += src[i:lb[1]].count("\n"); i = lb[1]
            else:
                j = src.find("\n", i); i = n if j < 0 else j
            continue
        if c.isalpha() or c == "_":
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", src[i:]); w = m[0]
            toks.append(("kw" if w in KEYWORDS else "name", w, line)); i += len(w); continue
        if c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit()):
            m = re.match(r"0[xX](?:[0-9a-fA-F]*\.?[0-9a-fA-F]*)(?:[pP][+-]?\d+)?|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", src[i:])
            toks.append(("num", m[0], line)); i += len(m[0]); continue
        if c in "\"'":
            s, i, line = read_string(src, i, line); toks.append(("str", s, line)); continue
        if c == "[" and re.match(r"\[=*\[", src[i:]):
            body, j = long_bracket(i); toks.append(("str", body, line)); line += src[i:j].count("\n"); i = j; continue
        for sym in SYMBOLS:
            if src.startswith(sym, i):
                toks.append(("sym", sym, line)); i += len(sym); break
        else:
            raise LuaSyntaxError(f"line {line}: unexpected character {c!r}")
    toks.append(("eof", "<eof>", line))
    return toks


def read_string(src, i, line):
    q = src[i]; i += 1; out = bytearray()
    esc = {"n": 10, "t": 9, "r": 13, "a": 7, "b": 8, "f": 12, "v": 11, "\\": 92, '"': 34, "'": 39, "\n": 10}
    while True:
        if i >= len(src) or src[i] == "\n": raise LuaSyntaxError(f"line {line}: unfinished string")
        c = src[i]
        if c == q: return out.decode("latin-1"), i + 1, line
        if c != "\\": out += c.encode("utf-8"); i += 1; continue
        i += 1; c = src[i]
        if c in esc:
            out.append(esc[c]); i += 1
            if c == "\n": line += 1
        elif c == "x": out.append(int(src[i + 1:i + 3], 16)); i += 3
        elif c == "z":
            i += 1
            while i < len(src) and src[i] in " \t\r\n\f\v":
                if src[i] == "\n": line += 1
                i += 1
        elif c.isdigit():
            m = re.match(r"\d{1,3}", src[i:]); out.append(int(m[0])); i += len(m[0])
        elif c == "u":
            m = re.match(r"u\{([0-9a-fA-F]+)\}", src[i:]); out += chr(int(m[1], 16)).encode("utf-8"); i += len(m[0])
        else:
            raise LuaSyntaxError(f"line {line}: invalid escape \\{c}")


# ---------------- parser ----------------
class Parser:
    def __init__(self, toks):
        self.t, self.p, self.diags = toks, 0, []
        self.loops = []  # stack of loop bodies (for goto continue)

    @property
    def cur(self): return self.t[self.p]

    def at(self, v, kind=None): return self.cur[1] == v and self.cur[0] in ((kind,) if kind else ("kw", "sym"))

    def next(self): tok = self.t[self.p]; self.p += 1; return tok

    def expect(self, v):
        if not self.at(v): raise LuaSyntaxError(f"line {self.cur[2]}: expected '{v}' near '{self.cur[1]}'")
        return self.next()

    def name(self):
        if self.cur[0] != "name": raise LuaSyntaxError(f"line {self.cur[2]}: expected a name near '{self.cur[1]}'")
        return self.next()[1]

    def diag(self, line, level, msg): self.diags.append({"level": level, "line": line, "msg": msg})

    def chunk(self):
        body = self.block()
        if self.cur[0] != "eof": raise LuaSyntaxError(f"line {self.cur[2]}: unexpected '{self.cur[1]}'")
        return body

    def block_end(self): return self.cur[0] == "eof" or self.at("end") or self.at("else") or self.at("elseif") or self.at("until")

    def block(self):
        out = []
        while not self.block_end():
            if self.at("return"):
                line = self.next()[2]
                vals = [] if self.block_end() or self.at(";") else self.exprlist()
                if self.at(";"): self.next()
                out.append(N("return", values=vals, line=line))
                if not self.block_end(): raise LuaSyntaxError(f"line {self.cur[2]}: 'return' must be the last statement")
                break
            s = self.statement()
            if s is not None: out.append(s)
        return out

    def loop_body(self, closer):
        self.loops.append(set())
        body = self.block()
        gotos = self.loops.pop()
        # `goto L ... ::L::` where the label is the last statement of the loop body is exactly `continue`
        if body and body[-1]["k"] == "label":
            lab = body.pop()["name"]
            self.rewrite_continue(body, lab)
        if closer: self.expect(closer)
        return body

    def rewrite_continue(self, stmts, lab):
        for i, s in enumerate(stmts):
            if s["k"] == "goto" and s["name"] == lab: stmts[i] = N("continue", line=s.get("line", 0))
            for key in ("then", "else", "body"):
                if key in s and s["k"] not in ("while", "repeat", "for_range", "for_in", "func"): self.rewrite_continue(s[key], lab)

    def statement(self):
        tok = self.cur; line = tok[2]
        if self.at(";"): self.next(); return None
        if self.at("::"):
            self.next(); name = self.name(); self.expect("::"); return N("label", name=name, line=line)
        if self.at("goto"):
            self.next(); return N("goto", name=self.name(), line=line)
        if self.at("break"): self.next(); return N("break", line=line)
        if self.at("do"):
            self.next(); b = self.block(); self.expect("end"); return N("block", body=b, line=line)
        if self.at("while"):
            self.next(); c = self.expr(); self.expect("do"); return N("while", cond=c, body=self.loop_body("end"), line=line)
        if self.at("repeat"):
            self.next(); b = self.loop_body("until"); return N("repeat", body=b, cond=self.expr(), line=line)
        if self.at("if"):
            self.next(); c = self.expr(); self.expect("then"); then = self.block()
            node = N("if", cond=c, then=then, line=line); tail = node
            while self.at("elseif"):
                l2 = self.next()[2]; c2 = self.expr(); self.expect("then")
                nxt = N("if", cond=c2, then=self.block(), line=l2); tail["else"] = [nxt]; tail = nxt
            if self.at("else"): self.next(); tail["else"] = self.block()
            self.expect("end"); return node
        if self.at("for"):
            self.next(); n1 = self.name()
            if self.at("="):
                self.next(); a = self.expr(); self.expect(","); b = self.expr(); st = None
                if self.at(","): self.next(); st = self.expr()
                self.expect("do")
                return N("for_range", var=n1, start=a, stop=b, step=st, body=self.loop_body("end"), inclusive=True, line=line)
            names = [n1]
            while self.at(","): self.next(); names.append(self.name())
            self.expect("in"); exps = self.exprlist(); self.expect("do")
            it = N("iter_call", fn=exps[0], **({"state": exps[1]} if len(exps) > 1 else {}), **({"init": exps[2]} if len(exps) > 2 else {}))
            if len(exps) > 3: self.diag(line, "error", "generic for with more than 3 expressions (Lua 5.4 closing value) is not supported")
            return N("for_in", vars=names, iter=it, body=self.loop_body("end"), line=line)
        if self.at("function"):
            self.next(); parts = [self.name()]; method = False
            while self.at("."): self.next(); parts.append(self.name())
            if self.at(":"): self.next(); parts.append(self.name()); method = True
            name = ".".join(parts[:-1]) + (":" if method else ".") + parts[-1] if len(parts) > 1 else parts[0]
            params, va, body = self.funcbody(line)
            return N("func", name=name, params=params, body=body, local=False, vararg=va, line=line)
        if self.at("local"):
            self.next()
            if self.at("function"):
                self.next(); nm = self.name(); params, va, body = self.funcbody(line)
                return N("func", name=nm, params=params, body=body, local=True, vararg=va, line=line)
            names = []
            while True:
                names.append(self.name())
                if self.at("<"):
                    self.next(); attr = self.name(); self.expect(">")
                    if attr == "close": self.diag(line, "error", "<close> variables (Lua 5.4) have no Luau equivalent")
                    elif attr != "const": self.diag(line, "error", f"unknown attribute <{attr}>")
                if not self.at(","): break
                self.next()
            vals = []
            if self.at("="): self.next(); vals = self.exprlist()
            return N("local", names=names, values=vals, line=line)
        # expression statement or assignment
        e = self.suffixed()
        if self.at("=") or self.at(","):
            targets = [e]
            while self.at(","): self.next(); targets.append(self.suffixed())
            self.expect("=")
            for t in targets:
                if t["k"] not in ("var", "index", "attr"): raise LuaSyntaxError(f"line {line}: cannot assign to this expression")
            return N("assign", targets=targets, values=self.exprlist(), line=line)
        if e["k"] not in ("call", "mcall"): raise LuaSyntaxError(f"line {line}: syntax error near '{self.cur[1]}'")
        return N("expr", e=e, line=line)

    def funcbody(self, line):
        self.expect("("); params, va = [], False
        if not self.at(")"):
            while True:
                if self.at("..."): self.next(); va = True; break
                params.append(self.name())
                if not self.at(","): break
                self.next()
        self.expect(")")
        saved = self.loops; self.loops = []
        body = self.block(); self.loops = saved
        self.expect("end")
        return params, va, body

    def exprlist(self):
        out = [self.expr()]
        while self.at(","): self.next(); out.append(self.expr())
        return out

    def primary(self):
        tok = self.cur
        if tok[0] == "name": self.next(); return N("var", name=tok[1], line=tok[2])
        if self.at("("):
            self.next(); e = self.expr(); self.expect(")")
            return N("paren", e=e)  # parentheses truncate multiple results to one
        raise LuaSyntaxError(f"line {tok[2]}: unexpected '{tok[1]}'")

    def suffixed(self):
        e = self.primary()
        while True:
            if self.at("."): self.next(); e = N("attr", obj=e, name=self.name())
            elif self.at("["): self.next(); idx = self.expr(); self.expect("]"); e = N("index", obj=e, idx=idx)
            elif self.at(":"): self.next(); nm = self.name(); e = N("mcall", obj=e, name=nm, args=self.callargs())
            elif self.at("(") or self.at("{") or self.cur[0] == "str": e = N("call", fn=e, args=self.callargs())
            else: return e

    def callargs(self):
        if self.cur[0] == "str": return [N("str", v=self.next()[1], bytes=True)]
        if self.at("{"): return [self.table()]
        self.expect("(")
        args = [] if self.at(")") else self.exprlist()
        self.expect(")"); return args

    def table(self):
        self.expect("{"); fields = []
        while not self.at("}"):
            if self.at("["):
                self.next(); k = self.expr(); self.expect("]"); self.expect("="); fields.append({"key": k, "value": self.expr()})
            elif self.cur[0] == "name" and self.t[self.p + 1][1] == "=" and self.t[self.p + 1][0] == "sym":
                k = self.next()[1]; self.next(); fields.append({"key": N("str", v=k), "value": self.expr()})
            else:
                fields.append({"key": None, "value": self.expr()})
            if self.at(",") or self.at(";"): self.next()
            elif not self.at("}"): raise LuaSyntaxError(f"line {self.cur[2]}: expected '}}' near '{self.cur[1]}'")
        self.expect("}")
        return N("table", fields=fields)

    def simple(self):
        tok = self.cur
        if tok[0] == "num": self.next(); return self.number(tok[1], tok[2])
        if tok[0] == "str": self.next(); return N("str", v=tok[1], bytes=True)
        if self.at("nil"): self.next(); return N("nil")
        if self.at("true"): self.next(); return N("bool", v=True)
        if self.at("false"): self.next(); return N("bool", v=False)
        if self.at("..."): self.next(); return N("vararg")
        if self.at("{"): return self.table()
        if self.at("function"):
            line = self.next()[2]; params, va, body = self.funcbody(line)
            return N("lambda", params=params, body=body, vararg=va)
        return self.suffixed()

    def number(self, text, line):
        t = text.lower()
        if t.startswith("0x"):
            if "." in t or "p" in t: return N("num", v=repr(float.fromhex(text)))
            v = int(t, 16)
            if v >= 2 ** 63: v -= 2 ** 64  # Lua 5.3+: hex integers wrap around
            if abs(v) >= 2 ** 53: self.diag(line, "warning", f"integer {text} is not exact in Luau (doubles)")
            return N("num", v=text if v >= 0 and v < 2 ** 53 else repr(float(v)))
        if re.fullmatch(r"\d+", t) and int(t) >= 2 ** 53: self.diag(line, "warning", f"integer {text} is not exact in Luau (doubles)")
        return N("num", v=text)

    def expr(self, limit=0):
        line = self.cur[2]
        if self.at("not") or self.at("-") or self.at("#") or self.at("~"):
            op = self.next()[1]; operand = self.expr(UNARY_PRIO)
            if op == "not": left = N("not", e=operand)
            else:
                if op == "~": self.diag(line, "warning", "~x uses bit32.bnot (32-bit unsigned); Lua 5.3+ integers are 64-bit signed")
                left = N("un", op=op, e=operand)
        else:
            left = self.simple()
        while True:
            op = self.cur[1] if self.cur[0] in ("sym", "kw") else None
            if op not in BINARY or BINARY[op][0] <= limit: return left
            line = self.next()[2]
            right = self.expr(BINARY[op][1])
            if op in ("and", "or"): left = N(op, l=left, r=right)
            else:
                if op in ("&", "|", "~", "<<", ">>"):
                    self.diag(line, "warning", f"bitwise '{op}' uses bit32 in Luau: exact for 0 <= values < 2^32 (Lua 5.3+ integers are 64-bit)")
                left = N("bin", op={">>": "lua_shr"}.get(op, op), l=left, r=right)


# ---------------- semantic pass: library differences ----------------
def check_library(stmts, diags, locals_=frozenset()):
    """Walk the dyn-1 tree, rewrite renamed 5.1/LuaJIT library members and report unsupported globals."""
    def visit(node, scope):
        if isinstance(node, list):
            for x in node: visit(x, scope)
            return
        if not isinstance(node, dict): return
        k = node.get("k")
        if k == "var" and node["name"] in ERROR_GLOBALS and node["name"] not in scope:
            diags.append({"level": "error", "line": node.get("line", 0), "msg": ERROR_GLOBALS[node["name"]]})
        if k == "attr" and node["obj"].get("k") == "var" and node["obj"]["name"] not in scope:
            pair = (node["obj"]["name"], node["name"])
            if pair in ERROR_MEMBERS:
                diags.append({"level": "error", "line": node["obj"].get("line", 0), "msg": f"{pair[0]}.{pair[1]} has no Luau/Roblox equivalent"})
            elif pair in RENAMES and RENAMES[pair]:
                node["obj"]["name"], node["name"] = RENAMES[pair]
            elif pair[0] == "bit":  # LuaJIT bit library
                diags.append({"level": "warning", "line": node["obj"].get("line", 0), "msg": "LuaJIT bit.* mapped to bit32.* (results are unsigned in bit32, signed in LuaJIT)"})
                node["obj"]["name"] = "bit32"
                node["name"] = {"tobit": "band", "rol": "lrotate", "ror": "rrotate"}.get(node["name"], node["name"])
        if k == "call" and node["fn"].get("k") == "var" and node["fn"]["name"] == "collectgarbage" and "collectgarbage" not in scope:
            a = node["args"]
            if not (a and a[0].get("k") == "str" and a[0]["v"] == "count"):
                diags.append({"level": "error", "line": node["fn"].get("line", 0), "msg": "collectgarbage() other than \"count\" is not available in Roblox"})
        if k == "call" and node["fn"].get("k") == "var" and node["fn"]["name"] in ("print", "tostring") and node["fn"]["name"] not in scope:
            node["fn"] = N("var", name="R.lua_" + node["fn"]["name"]); node["helper"] = "lua_print"
            # values that are floats in Lua 5.3+ by construction keep their ".0" (variables cannot be tracked)
            node["args"] = [N("call", fn=N("var", name="R.lua_fstr"), args=[a]) if definitely_float(a) else a for a in node["args"]]
        if k in ("local",):
            visit(node.get("values", []), scope); scope = scope | set(node["names"])
            return scope
        if k == "func":
            if node["local"]: scope = scope | {node["name"]}
            visit(node["body"], scope | set(node["params"]))
            return scope
        if k == "lambda":
            visit(node["body"], scope | set(node["params"])); return scope
        if k == "for_range":
            for key in ("start", "stop", "step"): visit(node.get(key), scope)
            visit(node["body"], scope | {node["var"]}); return scope
        if k == "for_in":
            visit(node["iter"], scope); visit(node["body"], scope | set(node["vars"])); return scope
        for key, val in node.items():
            if key == "k": continue
            if isinstance(val, list) and key in ("then", "else", "body"):
                s2 = scope
                for st in val:
                    r = visit(st, s2)
                    if isinstance(r, frozenset) or isinstance(r, set): s2 = frozenset(r)
            elif isinstance(val, (dict, list)):
                if key == "fields":
                    for f in val:
                        visit(f.get("key"), scope); visit(f["value"], scope)
                else:
                    visit(val, scope)
        return scope
    s = frozenset(locals_)
    for st in stmts:
        r = visit(st, s)
        if isinstance(r, (set, frozenset)): s = frozenset(r)
    rewrite_getn(stmts)


FLOAT_MATH = {"sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "exp", "log", "pi", "huge"}


def definitely_float(e):
    k = e.get("k")
    if k == "num": return not e["v"].lower().startswith("0x") and any(c in e["v"].lower() for c in ".e")
    if k == "bin" and e["op"] in ("/", "^"): return True
    if k == "bin" and e["op"] in ("+", "-", "*", "%", "//"): return definitely_float(e["l"]) or definitely_float(e["r"])
    if k == "un" and e["op"] == "-": return definitely_float(e["e"])
    if k == "paren": return definitely_float(e["e"])
    if k == "call" and e["fn"].get("k") == "attr" and e["fn"]["obj"].get("k") == "var" and e["fn"]["obj"]["name"] == "math":
        return e["fn"]["name"] in FLOAT_MATH
    if k == "attr" and e["obj"].get("k") == "var" and e["obj"]["name"] == "math": return e["name"] in ("pi", "huge")
    return False


def rewrite_getn(node):
    """table.getn(t) (Lua 5.1) -> #t."""
    if isinstance(node, list):
        for x in node: rewrite_getn(x)
        return
    if not isinstance(node, dict): return
    for v in list(node.values()):
        if isinstance(v, (dict, list)): rewrite_getn(v)
    if node.get("k") == "call" and node["fn"].get("k") == "attr" and node["fn"]["obj"].get("k") == "var" \
            and (node["fn"]["obj"]["name"], node["fn"]["name"]) == ("table", "getn") and len(node["args"]) == 1:
        arg = node["args"][0]; node.clear(); node.update(N("un", op="#", e=arg))


def compile_lua(src: str, name: str = "main", dialect: str = "5.4"):
    """Returns (luau_source_or_None, uir_document, diagnostics)."""
    from . import luau_dyn
    try:
        p = Parser(lex(src)); body = p.chunk()
    except LuaSyntaxError as ex:
        return None, None, [{"level": "error", "line": int(re.match(r"line (\d+)", str(ex))[1]) if re.match(r"line (\d+)", str(ex)) else 0, "msg": f"syntax error: {ex}"}]
    diags = p.diags
    def leftover_goto(n):
        if isinstance(n, list):
            for x in n: leftover_goto(x)
        elif isinstance(n, dict):
            if n.get("k") in ("goto", "label"):
                diags.append({"level": "error", "line": n.get("line", 0), "msg": f"goto/label '{n['name']}' has no Luau equivalent (only `goto continue` at the end of a loop body is rewritten)"})
            for v in n.values():
                if isinstance(v, (dict, list)): leftover_goto(v)
    leftover_goto(body)
    check_library(body, diags)
    diags.insert(0, {"level": "info", "line": 0, "msg": "numbers are doubles in Luau: no integer subtype (exact below 2^53, integral floats print without '.0', no 64-bit wraparound)"})
    mod = {"name": name, "dialect": "dyn-1", "lang": f"Lua {dialect}", "body": body}
    doc = uir.new({"lang": "Lua", "dialect": dialect, "module": name})
    doc["code"]["modules"].append(mod); doc["diagnostics"] = diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("frontend produced invalid UIR: " + "; ".join(errs[:5]))
    if any(d["level"] == "error" for d in diags): return None, doc, diags
    return luau_dyn.emit_module(mod, None), doc, diags
