"""GDScript 2.0 frontend (V5 §18): own tokenizer + recursive-descent parser -> UIR dyn-1 -> Luau.

Godot ships no AST dump, so the parser is ours (indentation blocks, GDScript 4 operator precedence). The subset is
documented in docs/subsets/gdscript.md; everything outside it is an error diagnostic with a line number. Semantics
handled explicitly (measured against Godot 4.8, see tests/test_godot.py):
  int / float  tracked statically (literals, annotations, `:=`, member/return types). int/int `/` truncates, `%` on
               ints is C fmod, float `%` is rejected (as in Godot). A `/` whose operands are neither float nor both
               int is an error: Luau numbers cannot tell 2 from 2.0 at run time.
  Vector2/3    immutable value tables with float32 components (Godot's real_t); every component op rounds to
               float32 like the engine. `v.x = 1` rebinds `v` to a new vector (value semantics).
  text         str()/print() of a float uses Godot's 14-decimal rule and keeps ".0"; untyped numbers print as ints.
  truthiness   conditions on non-bool values use Godot rules (0, "", [], {}, Vector2.ZERO, null are false).
  ints         Luau numbers are doubles: ints are exact below 2^53; Godot wraps at 64 bits (not emulated)."""
import re
from . import uir, luau_dyn

# ---------------------------------------------------------------- tokenizer ----------------------------------------
OPS = sorted(["**=", "<<=", ">>=", "**", "<<", ">>", "==", "!=", "<=", ">=", "&&", "||", "+=", "-=", "*=", "/=", "%=",
              "&=", "|=", "^=", "->", ":=", "+", "-", "*", "/", "%", "<", ">", "=", "!", "&", "|", "^", "~", "(", ")",
              "[", "]", "{", "}", ",", ":", ".", ";", "@"], key=len, reverse=True)
NUM_RE = re.compile(r"0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*\.[\d_]*(?:[eE][+-]?\d+)?|\d[\d_]*(?:[eE][+-]?\d+)?|\.\d[\d_]*(?:[eE][+-]?\d+)?")
ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


class GDSyntaxError(Exception):
    def __init__(self, line, msg):
        super().__init__(msg); self.line = line


class Tok:
    __slots__ = ("k", "v", "line")

    def __init__(self, k, v, line): self.k, self.v, self.line = k, v, line

    def __repr__(self): return f"{self.k}:{self.v!r}@{self.line}"


def tokenize(src: str):
    toks, i, n, line, depth, stack, bol = [], 0, len(src), 1, 0, [""], True
    src = src.replace("\r\n", "\n")
    n = len(src)
    def emit(k, v): toks.append(Tok(k, v, line))
    while i < n:
        if bol and depth == 0:
            j = i
            while j < n and src[j] in " \t": j += 1
            if j >= n: break
            if src[j] in "\n#":
                while j < n and src[j] != "\n": j += 1
                i = j + 1; line += 1; continue
            ind = src[i:j]
            if ind != stack[-1]:
                if ind.startswith(stack[-1]):
                    stack.append(ind); emit("INDENT", None)
                else:
                    while stack[-1] != ind:
                        if not stack[-1].startswith(ind) or len(stack) == 1: raise GDSyntaxError(line, "inconsistent indentation (mixed tabs/spaces or a dedent to an unknown level)")
                        stack.pop(); emit("DEDENT", None)
            i, bol = j, False
        c = src[i]
        if c == "\n":
            if depth == 0 and toks and toks[-1].k != "NEWLINE": emit("NEWLINE", None)
            if depth == 0: bol = True
            line += 1; i += 1; continue
        if c in " \t\r": i += 1; continue
        if c == "\\" and src[i + 1:i + 2] == "\n": i += 2; line += 1; continue
        if c == "#":
            while i < n and src[i] != "\n": i += 1
            continue
        # strings (optional r / & (StringName) / ^ (NodePath) prefix; StringName and NodePath are plain text here)
        pre = ""
        if c in "r&^" and src[i + 1:i + 2] in ('"', "'"): pre, i = c, i + 1; c = src[i]
        if c in "\"'":
            q = src[i:i + 3] if src[i:i + 3] in ('"""', "'''") else c
            j, out = i + len(q), []
            start = line
            while True:
                if j >= n: raise GDSyntaxError(start, "unterminated string")
                if src.startswith(q, j): j += len(q); break
                ch = src[j]
                if ch == "\n":
                    if len(q) == 1: raise GDSyntaxError(line, "newline in string")
                    line += 1
                if ch == "\\" and pre != "r":
                    e = src[j + 1:j + 2]
                    if e == "u" or e == "U":
                        w = 4 if e == "u" else 6
                        out.append(chr(int(src[j + 2:j + 2 + w], 16))); j += 2 + w; continue
                    if e == "\n": j += 2; line += 1; continue
                    if e not in ESC: raise GDSyntaxError(line, f"unknown string escape \\{e}")
                    out.append(ESC[e]); j += 2; continue
                out.append(ch); j += 1
            emit("STR", "".join(out)); i = j; continue
        m = NUM_RE.match(src, i)
        if m and (c.isdigit() or (c == "." and src[i + 1:i + 2].isdigit())):
            s = m.group(0).replace("_", "")
            if s[:2].lower() in ("0x", "0b"): emit("INT", int(s, 0))
            elif any(ch in s for ch in ".eE"): emit("FLOAT", float(s))
            else: emit("INT", int(s, 10))
            i = m.end(); continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"): j += 1
            emit("NAME", src[i:j]); i = j; continue
        if c == "$":
            j = i + 1
            if j < n and src[j] in "\"'":
                q, k = src[j], j + 1
                while k < n and src[k] != q: k += 1
                emit("NODE", src[j + 1:k]); i = k + 1; continue
            while j < n and (src[j].isalnum() or src[j] in "_/"): j += 1  # `$A/B.method()`: the dot ends the path
            emit("NODE", src[i + 1:j]); i = j; continue
        for op in OPS:
            if src.startswith(op, i):
                if op in "([{": depth += 1
                elif op in ")]}": depth = max(0, depth - 1)
                emit("OP", op); i += len(op); break
        else:
            raise GDSyntaxError(line, f"unexpected character {c!r}")
    if toks and toks[-1].k != "NEWLINE": emit("NEWLINE", None)
    while len(stack) > 1: stack.pop(); emit("DEDENT", None)
    emit("EOF", None)
    return toks


# ---------------------------------------------------------------- parser -------------------------------------------
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "**=", "&=", "|=", "^=", "<<=", ">>="}
CMP_OPS = {"==", "!=", "<", "<=", ">", ">="}
BIN_LEVELS = [("|",), ("^",), ("&",), ("<<", ">>"), ("+", "-"), ("*", "/", "%")]


def X(t, line, **kw): return {"t": t, "line": line, **kw}


class Parser:
    def __init__(self, toks): self.toks, self.p = toks, 0

    def peek(self, o=0): return self.toks[min(self.p + o, len(self.toks) - 1)]

    def next(self):
        t = self.toks[self.p]; self.p += 1; return t

    def at(self, k, v=None, o=0):
        t = self.peek(o); return t.k == k and (v is None or t.v == v)

    def accept(self, k, v=None):
        if self.at(k, v): return self.next()
        return None

    def expect(self, k, v=None, what=None):
        t = self.peek()
        if not self.at(k, v): raise GDSyntaxError(t.line, f"expected {what or v or k}, found {t.v if t.v is not None else t.k}")
        return self.next()

    def name(self, what="a name"): return self.expect("NAME", what=what).v

    def end_stmt(self):
        if self.accept("OP", ";") and not self.at("NEWLINE"): return
        if self.at("DEDENT") or self.at("EOF"): return
        self.expect("NEWLINE", what="end of line")

    # ---- file / class level ----
    def file(self):
        items = []
        while not self.at("EOF"):
            if self.accept("NEWLINE"): continue
            if self.at("INDENT"): raise GDSyntaxError(self.peek().line, "unexpected indentation")
            items.append(self.member())
        return items

    def annotations(self):
        out = []
        while self.at("OP", "@"):
            line = self.next().line
            nm = self.name("annotation name")
            args = []
            if self.accept("OP", "("):
                while not self.accept("OP", ")"):
                    args.append(self.expr()); self.accept("OP", ",")
            out.append({"name": nm, "args": args, "line": line})
            self.accept("NEWLINE")
        return out

    def member(self):
        ann = self.annotations()
        if self.at("EOF"): return X("annotations", ann[0]["line"], annotations=ann)
        t = self.peek(); L = t.line
        if t.k == "NAME":
            v = t.v
            if v == "extends":
                self.next()
                node = X("extends", L, base=None, path=None)
                if self.at("STR"): node["path"] = self.next().v
                else: node["base"] = self.dotted()
                self.end_stmt(); return node
            if v == "class_name":
                self.next(); nm = self.name()
                base = None
                if self.accept("NAME", "extends"): base = self.dotted()
                self.end_stmt(); return X("class_name", L, name=nm, base=base)
            if v == "signal":
                self.next(); nm = self.name(); params = []
                if self.accept("OP", "("):
                    while not self.accept("OP", ")"):
                        params.append(self.name())
                        if self.accept("OP", ":"): self.type_()
                        self.accept("OP", ",")
                self.end_stmt(); return X("signal", L, name=nm, params=params)
            if v == "enum":
                self.next(); nm = self.name() if self.at("NAME") else None
                self.expect("OP", "{"); members = []
                while not self.accept("OP", "}"):
                    mn = self.name(); val = None
                    if self.accept("OP", "="): val = self.expr()
                    members.append((mn, val)); self.accept("OP", ",")
                self.end_stmt(); return X("enum", L, name=nm, members=members)
            if v == "class":
                self.next(); nm = self.name()
                self.skip_block()
                return X("unsupported", L, what=f"inner class {nm}")
            if v == "static":
                self.next()
                if self.at("NAME", "func"): f = self.func(); f["static"] = True; return f
                if self.at("NAME", "var"): node = self.var(ann); node["static"] = True; return node
                raise GDSyntaxError(L, "expected func or var after static")
            if v == "func": f = self.func(); f["annotations"] = ann; return f
            if v == "var": return self.var(ann)
            if v == "const": return self.const()
            if v == "pass": self.next(); self.end_stmt(); return X("pass", L)
        if ann: return X("annotations", L, annotations=ann)
        raise GDSyntaxError(L, f"unexpected {t.v if t.v is not None else t.k} at class level")

    def skip_block(self):
        self.expect("OP", ":")
        if self.accept("NEWLINE"):
            self.expect("INDENT"); d = 1
            while d:
                t = self.next()
                if t.k == "INDENT": d += 1
                elif t.k == "DEDENT": d -= 1
                elif t.k == "EOF": break
        else:
            while not self.at("NEWLINE") and not self.at("EOF"): self.next()
            self.accept("NEWLINE")

    def dotted(self):
        s = self.name("a type name")
        while self.accept("OP", "."): s += "." + self.name()
        return s

    def type_(self):
        t = self.dotted()
        if self.accept("OP", "["):
            inner = [self.type_()]
            while self.accept("OP", ","): inner.append(self.type_())
            self.expect("OP", "]")
            return t  # Array[int] / Dictionary[K, V]: the container type is what matters for lowering
        return t

    def var(self, ann):
        L = self.expect("NAME", "var").line
        nm = self.name(); typ = None; val = None; infer = False
        if self.accept("OP", ":="): infer = True; val = self.expr()
        else:
            if self.at("OP", ":") and not self.at("NEWLINE", o=1):
                self.next(); typ = self.type_()
            if self.accept("OP", "="): val = self.expr()
        if self.at("OP", ":"):  # property with set/get block
            self.skip_block()
            return X("unsupported", L, what=f"property setter/getter on `{nm}`")
        self.end_stmt()
        return X("var", L, name=nm, type=typ, value=val, infer=infer, annotations=[a["name"] for a in ann], static=False)

    def const(self):
        L = self.expect("NAME", "const").line
        nm = self.name(); typ = None; infer = False
        if self.accept("OP", ":="): infer = True
        else:
            if self.accept("OP", ":"): typ = self.type_()
            self.expect("OP", "=")
        val = self.expr(); self.end_stmt()
        return X("const", L, name=nm, type=typ, value=val, infer=infer)

    def func(self):
        L = self.expect("NAME", "func").line
        nm = self.name("a function name"); self.expect("OP", "(")
        params = []
        while not self.accept("OP", ")"):
            pl = self.peek().line
            pn = self.name("a parameter name"); pt = None; dv = None
            if self.accept("OP", ":="): dv = self.expr()
            else:
                if self.accept("OP", ":"): pt = self.type_()
                if self.accept("OP", "="): dv = self.expr()
            params.append({"name": pn, "type": pt, "default": dv, "line": pl}); self.accept("OP", ",")
        ret = None
        if self.accept("OP", "->"): ret = self.type_()
        body = self.suite()
        return X("func", L, name=nm, params=params, ret=ret, body=body, static=False, annotations=[])

    # ---- statements ----
    def suite(self):
        self.expect("OP", ":")
        if self.accept("NEWLINE"):
            self.expect("INDENT", what="an indented block")
            out = []
            while not self.accept("DEDENT"):
                if self.at("EOF"): break
                if self.accept("NEWLINE"): continue
                out.append(self.stmt())
            return out
        out = [self.simple()]
        while self.accept("OP", ";") and not self.at("NEWLINE"): out.append(self.simple())
        self.accept("NEWLINE")
        return out

    def stmt(self):
        t = self.peek(); L = t.line
        if t.k == "OP" and t.v == "@":
            ann = self.annotations()
            if self.at("NAME", "var"): return self.var(ann)
            return X("unsupported", L, what="annotation on a statement")
        if t.k == "NAME":
            v = t.v
            if v == "if":
                self.next(); branches = [(self.expr(), self.suite())]; els = None
                while True:
                    if self.at("NAME", "elif"): self.next(); branches.append((self.expr(), self.suite())); continue
                    if self.at("NAME", "else"): self.next(); els = self.suite()
                    break
                return X("if", L, branches=branches, orelse=els)
            if v == "while":
                self.next(); c = self.expr(); return X("while", L, cond=c, body=self.suite())
            if v == "for":
                self.next(); var = self.name(); vt = None
                if self.accept("OP", ":"): vt = self.type_()
                self.expect("NAME", "in"); it = self.expr()
                return X("for", L, var=var, vtype=vt, iter=it, body=self.suite())
            if v == "match":
                self.next(); subj = self.expr(); self.expect("OP", ":"); self.expect("NEWLINE"); self.expect("INDENT")
                branches = []
                while not self.accept("DEDENT"):
                    if self.accept("NEWLINE"): continue
                    bl = self.peek().line
                    pats = [self.pattern()]
                    while self.accept("OP", ","): pats.append(self.pattern())
                    guard = None
                    if self.accept("NAME", "when"): guard = self.expr()
                    branches.append({"patterns": pats, "guard": guard, "body": self.suite(), "line": bl})
                return X("match", L, subject=subj, branches=branches)
            if v == "var": return self.var([])
            if v == "const": return self.const()
            if v == "class":
                self.next(); self.name(); self.skip_block(); return X("unsupported", L, what="inner class")
        s = self.simple()
        self.end_stmt()
        return s

    def pattern(self):
        L = self.peek().line
        if self.at("NAME", "var"):
            self.next(); self.name(); return X("pat_unsupported", L, what="binding pattern `var x`")
        if self.at("OP", "["):
            self.expr(); return X("pat_unsupported", L, what="array pattern")
        if self.at("OP", "{"):
            self.expr(); return X("pat_unsupported", L, what="dictionary pattern")
        if self.at("NAME", "_"): self.next(); return X("pat_any", L)
        return X("pat_expr", L, e=self.expr())

    def simple(self):
        t = self.peek(); L = t.line
        if t.k == "NAME":
            if t.v == "pass": self.next(); return X("pass", L)
            if t.v == "break": self.next(); return X("break", L)
            if t.v == "continue": self.next(); return X("continue", L)
            if t.v == "breakpoint": self.next(); return X("unsupported", L, what="breakpoint")
            if t.v == "return":
                self.next()
                val = None if (self.at("NEWLINE") or self.at("OP", ";") or self.at("DEDENT") or self.at("EOF")) else self.expr()
                return X("return", L, value=val)
        e = self.expr()
        if self.peek().k == "OP" and self.peek().v in ASSIGN_OPS:
            op = self.next().v
            return X("assign", L, op=op, target=e, value=self.expr())
        return X("expr", L, e=e)

    # ---- expressions (GDScript 4 precedence, lowest first) ----
    def expr(self):
        e = self.ternary()
        while self.at("NAME", "as"):
            L = self.next().line; e = X("cast", L, e=e, type=self.type_())
        return e

    def ternary(self):
        a = self.or_()
        if self.at("NAME", "if"):
            L = self.next().line; c = self.or_(); self.expect("NAME", "else")
            return X("ternary", L, a=a, cond=c, b=self.ternary())
        return a

    def or_(self):
        l = self.and_()
        while self.at("NAME", "or") or self.at("OP", "||"):
            L = self.next().line; l = X("or", L, l=l, r=self.and_())
        return l

    def and_(self):
        l = self.not_()
        while self.at("NAME", "and") or self.at("OP", "&&"):
            L = self.next().line; l = X("and", L, l=l, r=self.not_())
        return l

    def not_(self):
        if self.at("NAME", "not") or self.at("OP", "!"):
            L = self.next().line; return X("not", L, e=self.not_())
        return self.in_()

    def in_(self):
        l = self.cmp()
        while True:
            if self.at("NAME", "in"): L = self.next().line; l = X("in", L, l=l, r=self.cmp(), neg=False); continue
            if self.at("NAME", "not") and self.at("NAME", "in", o=1):
                L = self.next().line; self.next(); l = X("in", L, l=l, r=self.cmp(), neg=True); continue
            return l

    def cmp(self):
        l = self.binary(0)
        if self.peek().k == "OP" and self.peek().v in CMP_OPS:
            t = self.next(); l = X("bin", t.line, op=t.v, l=l, r=self.binary(0))
            if self.peek().k == "OP" and self.peek().v in CMP_OPS:
                raise GDSyntaxError(self.peek().line, "chained comparison (a < b < c) compares a bool with a number in GDScript; write `a < b and b < c`")
        return l

    def binary(self, level):
        if level == len(BIN_LEVELS): return self.unary()
        l = self.binary(level + 1)
        while self.peek().k == "OP" and self.peek().v in BIN_LEVELS[level]:
            t = self.next(); l = X("bin", t.line, op=t.v, l=l, r=self.binary(level + 1))
        return l

    def unary(self):
        if self.at("OP", "-") or self.at("OP", "+"):
            t = self.next(); return X("un", t.line, op=t.v, e=self.unary())
        if self.at("OP", "~"):
            t = self.next(); return X("un", t.line, op="~", e=self.unary())
        return self.power()

    def power(self):
        l = self.is_()
        while self.at("OP", "**"):
            L = self.next().line
            r = self.unary() if self.at("OP", "-") else self.is_()
            l = X("bin", L, op="**", l=l, r=r)  # ** is left-associative in GDScript 4
        return l

    def is_(self):
        e = self.postfix()
        while self.at("NAME", "is"):
            L = self.next().line; self.accept("NAME", "not"); self.type_()
            e = X("unsupported_e", L, what="`is` type test")
        return e

    def postfix(self):
        e = self.atom()
        while True:
            t = self.peek()
            if t.k == "OP" and t.v == ".":
                self.next(); nm = self.name("an attribute name"); e = X("attr", t.line, obj=e, name=nm); continue
            if t.k == "OP" and t.v == "(":
                self.next(); args = []
                while not self.accept("OP", ")"):
                    args.append(self.expr()); self.accept("OP", ",")
                e = X("call", t.line, fn=e, args=args); continue
            if t.k == "OP" and t.v == "[":
                self.next(); idx = self.expr(); self.expect("OP", "]"); e = X("index", t.line, obj=e, idx=idx); continue
            return e

    def atom(self):
        t = self.next(); L = t.line
        if t.k == "INT": return X("num", L, v=t.v, int=True)
        if t.k == "FLOAT": return X("num", L, v=t.v, int=False)
        if t.k == "STR": return X("str", L, v=t.v)
        if t.k == "NODE": return X("node", L, path=t.v)
        if t.k == "NAME":
            if t.v in ("true", "false"): return X("bool", L, v=t.v == "true")
            if t.v == "null": return X("null", L)
            if t.v == "self": return X("self", L)
            if t.v == "await": self.unary(); return X("unsupported_e", L, what="await (coroutines)")
            if t.v == "func": raise GDSyntaxError(L, "lambda functions are not supported")
            return X("name", L, v=t.v)
        if t.k == "OP":
            if t.v == "(":
                e = self.expr(); self.expect("OP", ")"); return e
            if t.v == "[":
                items = []
                while not self.accept("OP", "]"):
                    items.append(self.expr()); self.accept("OP", ",")
                return X("array", L, items=items)
            if t.v == "{":
                keys, vals = [], []
                while not self.accept("OP", "}"):
                    if self.at("NAME") and self.at("OP", "=", o=1):
                        keys.append(X("str", self.peek().line, v=self.next().v)); self.next()
                    else:
                        keys.append(self.expr()); self.expect("OP", ":")
                    vals.append(self.expr()); self.accept("OP", ",")
                return X("dict", L, keys=keys, values=vals)
            if t.v == "%" and self.at("NAME"):
                return X("unsupported_e", L, what=f"unique node %{self.next().v}")
        raise GDSyntaxError(L, f"unexpected {t.v if t.v is not None else t.k}")


def parse(src: str):
    return Parser(tokenize(src)).file()


# ---------------------------------------------------------------- lowering -----------------------------------------
class Unsupported(Exception):
    pass


def N(k, **kw): return {"k": k, **kw}


NODE_2D = {"Node2D", "Sprite2D", "Marker2D", "Camera2D", "Polygon2D"}
NODE_3D = {"Node3D", "MeshInstance3D", "Marker3D", "Camera3D", "DirectionalLight3D", "OmniLight3D"}
NODE_UI = {"Control", "Label", "ColorRect"}
NODE_TYPES = {"Node"} | NODE_2D | NODE_3D | NODE_UI
NUM = {"int", "float"}
VEC = {"Vector2", "Vector3"}
LUAU_GLOBALS = {"R", "math", "string", "table", "print", "error", "type", "tostring", "tonumber", "setmetatable",
                "getmetatable", "rawget", "rawset", "rawequal", "pairs", "ipairs", "next", "select", "bit32", "utf8",
                "pcall", "game", "workspace", "script", "typeof", "unpack", "require", "buffer", "vector", "task"}
SUPPORTED_CALLBACKS = {"_init", "_ready", "_process", "_physics_process"}
VIRTUALS = {"_input", "_unhandled_input", "_unhandled_key_input", "_shortcut_input", "_enter_tree", "_exit_tree",
            "_notification", "_draw", "_gui_input", "_get", "_set", "_get_property_list", "_integrate_forces",
            "_to_string", "_can_drop_data", "_drop_data", "_get_drag_data", "_validate_property"}
ANNOTATIONS_OK = {"export", "onready", "warning_ignore", "icon", "export_range", "export_multiline", "export_enum",
                  "export_category", "export_group", "export_subgroup", "export_flags", "export_color_no_alpha",
                  "export_node_path", "export_file", "export_dir", "export_placeholder", "export_exp_easing"}
NODE_METHODS = {"get_node": "Variant", "has_node": "bool", "get_parent": "Variant", "get_children": "Array",
                "get_child": "Variant", "get_child_count": "int", "queue_free": "void", "is_queued_for_deletion": "bool",
                "emit_signal": "void", "connect": "int", "set_process": "void", "set_physics_process": "void",
                "is_processing": "bool", "is_physics_processing": "bool"}
VEC_METHODS = {"length": "float", "length_squared": "float", "normalized": "V", "dot": "float", "distance_to": "float",
               "distance_squared_to": "float", "lerp": "V", "move_toward": "V", "abs": "V", "floor": "V", "ceil": "V",
               "round": "V", "cross": "cross", "is_zero_approx": "bool", "is_equal_approx": "bool"}
ARR_METHODS = {"size": "int", "is_empty": "bool", "append": "void", "push_back": "void", "push_front": "void",
               "pop_back": "Variant", "pop_front": "Variant", "insert": "void", "remove_at": "void", "erase": "void",
               "has": "bool", "find": "int", "count": "int", "clear": "void", "front": "Variant", "back": "Variant",
               "duplicate": "Array", "sort": "void", "reverse": "void", "max": "Variant", "min": "Variant"}
DICT_METHODS = {"has": "bool", "get": "Variant", "keys": "Array", "values": "Array", "erase": "bool", "size": "int",
                "is_empty": "bool", "clear": "void", "duplicate": "Dictionary"}
STR_METHODS = {"length": "int", "to_upper": "String", "to_lower": "String", "substr": "String", "begins_with": "bool",
               "ends_with": "bool", "find": "int", "contains": "bool", "to_int": "int", "to_float": "float",
               "is_empty": "bool", "split": "Array", "strip_edges": "String", "repeat": "String"}
SIG_METHODS = {"emit": "void", "connect": "int", "disconnect": "void", "is_connected": "bool"}
VEC_CONSTS = {"Vector2": {"ZERO": (0, 0), "ONE": (1, 1), "LEFT": (-1, 0), "RIGHT": (1, 0), "UP": (0, -1), "DOWN": (0, 1)},
              "Vector3": {"ZERO": (0, 0, 0), "ONE": (1, 1, 1), "LEFT": (-1, 0, 0), "RIGHT": (1, 0, 0), "UP": (0, 1, 0),
                          "DOWN": (0, -1, 0), "FORWARD": (0, 0, -1), "BACK": (0, 0, 1)}}
SINGLETONS = {"Engine", "OS", "Time", "ResourceLoader", "ResourceSaver", "ProjectSettings", "DisplayServer",
              "RenderingServer", "PhysicsServer2D", "PhysicsServer3D", "AudioServer", "ClassDB", "JSON", "FileAccess",
              "DirAccess", "Performance", "TranslationServer", "IP", "Marshalls", "NavigationServer2D",
              "NavigationServer3D", "InputMap", "JavaClassWrapper", "JavaScriptBridge", "EditorInterface"}
# global functions: name -> (luau callee, helper or None, result type: a type name, "arg" (type of the first
# argument), "all" (int if all args int, float if all float, else Variant))
GLOBAL_FUNCS = {
    "sqrt": ("math.sqrt", None, "float"), "sin": ("math.sin", None, "float"), "cos": ("math.cos", None, "float"),
    "tan": ("math.tan", None, "float"), "asin": ("math.asin", None, "float"), "acos": ("math.acos", None, "float"),
    "atan": ("math.atan", None, "float"), "atan2": ("math.atan2", None, "float"), "exp": ("math.exp", None, "float"),
    "log": ("math.log", None, "float"), "pow": ("R.gd_pow", "gd_core", "float"),
    "abs": ("math.abs", None, "arg"), "absf": ("math.abs", None, "float"), "absi": ("math.abs", None, "int"),
    "sign": ("math.sign", None, "arg"), "signf": ("math.sign", None, "float"), "signi": ("math.sign", None, "int"),
    "floor": ("math.floor", None, "arg"), "floorf": ("math.floor", None, "float"), "floori": ("math.floor", None, "int"),
    "ceil": ("math.ceil", None, "arg"), "ceilf": ("math.ceil", None, "float"), "ceili": ("math.ceil", None, "int"),
    "round": ("math.round", None, "arg"), "roundf": ("math.round", None, "float"), "roundi": ("math.round", None, "int"),
    "min": ("math.min", None, "all"), "max": ("math.max", None, "all"), "mini": ("math.min", None, "int"),
    "maxi": ("math.max", None, "int"), "minf": ("math.min", None, "float"), "maxf": ("math.max", None, "float"),
    "clamp": ("R.gd_clamp", "gd_core", "all"), "clampi": ("R.gd_clamp", "gd_core", "int"),
    "clampf": ("R.gd_clamp", "gd_core", "float"), "lerp": ("R.gd_lerp", "gd_core", "arg"),
    "lerpf": ("R.gd_lerp", "gd_core", "float"), "move_toward": ("R.gd_move_toward", "gd_core", "float"),
    "fmod": ("math.fmod", None, "float"), "fposmod": ("R.gd_fposmod", "gd_core", "float"),
    "posmod": ("R.gd_posmod", "gd_core", "int"), "deg_to_rad": ("R.gd_deg_to_rad", "gd_core", "float"),
    "rad_to_deg": ("R.gd_rad_to_deg", "gd_core", "float"), "is_equal_approx": ("R.gd_eq_approx", "gd_core", "bool"),
    "is_zero_approx": ("R.gd_zero_approx", "gd_core", "bool"), "is_instance_valid": ("R.gd_valid", "gd_node", "bool"),
    "len": ("R.gd_len", "gd_core", "int"),
}
NONDETERMINISTIC = {"randi", "randf", "randf_range", "randi_range", "randomize", "seed", "rand_from_seed", "randfn"}
BITOPS = {"&": "&", "|": "|", "^": "~", "<<": "<<", ">>": ">>"}


def mangle(n): return n + "_" if n in luau_dyn.LUAU_KW or n in LUAU_GLOBALS else n


def R_(name, args, helper="gd_core"): return N("call", fn=N("var", name="R." + name), args=args, helper=helper)


def family(t):
    if t in NODE_2D: return "2d"
    if t in NODE_3D: return "3d"
    if t in NODE_UI: return "ui"
    if t == "Node": return "node"
    return None


def node_props(t):
    f = family(t)
    p = {"name": "String"}
    if f == "2d": p.update(position="Vector2", rotation="float", scale="Vector2", visible="bool", global_position="Vector2")
    if f == "3d": p.update(position="Vector3", rotation="Vector3", scale="Vector3", visible="bool", global_position="Vector3")
    if f == "ui": p.update(visible="bool")
    if t == "Label": p["text"] = "String"
    return p


class GDFront:
    def __init__(self, name):
        self.name, self.diags = name, []
        self.base, self.class_name = "RefCounted", None
        self.members, self.consts, self.enums, self.signals, self.funcs = {}, {}, {}, {}, {}
        self.locals, self.fn = [], None
        self.actions = []
        self.tmp = 0

    def diag(self, line, level, msg): self.diags.append({"level": level, "line": line, "msg": msg})

    def err(self, line, msg): self.diag(line, "error", msg); raise Unsupported(msg)

    def fresh(self, p="__t"):
        self.tmp += 1; return f"{p}{self.tmp}"

    # ---- module ----
    def module(self, items):
        body, methods, init, onready = [], [], [], []
        for it in items:  # pass 1: declarations (GDScript members are visible before their declaration line)
            t = it["t"]
            try:
                if t == "extends":
                    if it["path"]: self.err(it["line"], f"extends \"{it['path']}\": inheriting from another script is not supported")
                    if it["base"] not in NODE_TYPES | {"RefCounted", "Object"}:
                        self.err(it["line"], f"extends {it['base']}: node type outside the subset (supported: {', '.join(sorted(NODE_TYPES))}); "
                                             "physics bodies, areas, timers, animation and audio nodes need engine behaviour RePort does not port")
                    self.base = it["base"]
                elif t == "class_name":
                    self.class_name = it["name"]
                    if it["base"]: self.module([X("extends", it["line"], base=it["base"], path=None)])
                elif t == "signal": self.signals[it["name"]] = it["params"]
                elif t == "func":
                    if it["name"] in self.funcs: self.err(it["line"], f"function {it['name']} declared twice")
                    self.funcs[it["name"]] = it
                elif t == "var": self.members[it["name"]] = self.decl_type(it)
                elif t == "enum": self.enum(it)
            except Unsupported:
                pass
        for it in items:
            t, L = it["t"], it["line"]
            try:
                if t == "const":
                    x, ty = self.expr(it["value"])
                    ty = it["type"] or ty
                    self.consts[it["name"]] = ty
                    body.append(N("local", names=[mangle(it["name"])], values=[self.coerce(x, ty, it["type"])], line=L))
                elif t == "var":
                    if it["static"]: self.err(L, "static var is not supported")
                    for a in it["annotations"]:
                        if a not in ANNOTATIONS_OK: self.err(L, f"@{a} is not supported")
                    ty = self.members[it["name"]]
                    if it["value"] is None: val = self.default(ty, L)
                    else:
                        x, vt = self.expr(it["value"])
                        val = self.coerce(x, ty, vt)
                    st = N("assign", targets=[N("attr", obj=N("var", name="self"), name=mangle(it["name"]))], values=[val], line=L)
                    (onready if "onready" in it["annotations"] else init).append(st)
                elif t == "func": methods.append(self.method(it))
                elif t == "unsupported": self.err(L, f"{it['what']} is not supported")
                elif t == "annotations":
                    for a in it["annotations"]:
                        if a["name"] == "tool": self.diag(a["line"], "info", "@tool ignored: editor-time execution has no Roblox equivalent")
                        elif a["name"] not in ANNOTATIONS_OK: self.err(a["line"], f"@{a['name']} is not supported")
            except Unsupported:
                pass
        sigs = N("table", fields=[{"value": N("str", v=s)} for s in self.signals])
        ctor = N("lambda", params=["self"], body=init)
        body.append(N("local", names=["__script"], values=[N("call", fn=N("var", name="R.gd_script"), helper="gd_node",
                                                                args=[N("str", v=self.class_name or self.name), N("str", v=self.base), sigs, ctor])]))
        if onready:
            body.append(N("func", name="__onready", params=["self"], body=onready, local=False, method_of="__script"))
        body += methods
        return body

    def decl_type(self, it):
        if it["type"]: return self.norm_type(it["type"], it["line"])
        if it["infer"] and it["value"] is not None:
            saved = self.diags; self.diags = []
            try: return self.expr(it["value"])[1]
            except Unsupported: return "Variant"
            finally: self.diags = saved
        return "Variant"

    def norm_type(self, t, line):
        if t in ("StringName", "NodePath"): return "String"
        if t in self.enums or (t.split(".")[0] in self.enums): return "int"
        if t in ("int", "float", "bool", "String", "Vector2", "Vector3", "Array", "Dictionary", "Variant", "void",
                 "Signal", "Callable") or t in NODE_TYPES: return t
        if t == self.class_name: return self.base
        if t in ("Vector2i", "Vector3i", "Color", "Rect2", "Transform2D", "Transform3D", "Basis", "Quaternion", "PackedScene"):
            self.err(line, f"type {t} is outside the subset")
        return "Variant"  # other node/object types: dynamically typed

    def enum(self, it):
        v, out = 0, {}
        for mn, val in it["members"]:
            if val is not None:
                c = self.const_int(val)
                if c is None: self.err(it["line"], "enum values must be integer literals")
                v = c
            out[mn] = v; v += 1
        if it["name"]: self.enums[it["name"]] = out
        else:
            for k, x in out.items(): self.enums.setdefault("", {})[k] = x

    def const_int(self, e):
        if e["t"] == "num" and e["int"]: return e["v"]
        if e["t"] == "un" and e["op"] == "-" and e["e"]["t"] == "num" and e["e"]["int"]: return -e["e"]["v"]
        return None

    def default(self, ty, line):
        return {"int": N("num", v=0), "float": N("num", v=0.0), "bool": N("bool", v=False), "String": N("str", v=""),
                "Vector2": R_("V2", []), "Vector3": R_("V3", []), "Array": R_("arr", [N("table", fields=[])]),
                "Dictionary": R_("dict", [N("table", fields=[]), N("table", fields=[])])}.get(ty, N("nil"))

    def coerce(self, x, target, have):
        """Value stored into a typed int slot: Godot converts floats to int (truncation). Truncating an int is a no-op,
        so the conversion is emitted whenever the value is not statically int."""
        if target == "int" and have != "int": return R_("gd_int", [x])
        return x

    # ---- functions ----
    def method(self, f):
        L, nm = f["line"], f["name"]
        if f["static"]: self.err(L, f"static func {nm} is not supported")
        if nm in VIRTUALS: self.err(L, f"virtual callback {nm} is not supported (the RePort runtime only calls _init, _ready, _process and _physics_process)")
        if nm == "_init" and f["params"]: self.err(L, "_init with parameters is not supported (scene instancing passes none)")
        if nm in ("new", "instance", "class", "__onready") or nm.startswith("__"): self.err(L, f"method name {nm} is reserved by the generated module")
        self.fn = f
        scope, params, prologue = {}, [], []
        for i, p in enumerate(f["params"]):
            ty = self.norm_type(p["type"], p["line"]) if p["type"] else ("float" if nm in ("_process", "_physics_process") and i == 0 else "Variant")
            pn = mangle(p["name"])
            if p["default"] is not None:
                dx, dt = self.expr(p["default"])
                if p["type"] is None and dt != "Variant" and p.get("infer", False): ty = dt
                prologue.append(N("if", cond=N("bin", op="==", l=N("var", name=pn), r=N("nil")),
                                  then=[N("assign", targets=[N("var", name=pn)], values=[dx])]))
            if ty == "int": prologue.append(N("assign", targets=[N("var", name=pn)], values=[R_("gd_int", [N("var", name=pn)])]))
            scope[p["name"]] = ty; params.append(pn)
        self.locals = [scope]
        self.ret = self.norm_type(f["ret"], L) if f["ret"] else "Variant"
        body = prologue + self.block(f["body"])
        self.locals = []
        return N("func", name=mangle(nm), params=["self"] + params, body=body, local=False, method_of="__script", line=L)

    def block(self, stmts, scope=None):
        self.locals.append(scope or {})
        out = []
        for s in stmts:
            try: out += self.stmt(s)
            except Unsupported: pass
        self.locals.pop()
        return out

    def stmt(self, s):
        t, L = s["t"], s["line"]
        if t == "pass": return []
        if t == "break": return [N("break", line=L)]
        if t == "continue": return [N("continue", line=L)]
        if t == "unsupported": self.err(L, f"{s['what']} is not supported")
        if t == "expr":
            e = s["e"]
            if e["t"] not in ("call",): self.diag(L, "warning", "expression statement without effect")
            x, _ = self.expr(e)
            if x["k"] not in ("call", "mcall"): return []
            return [N("expr", e=x, line=L)]
        if t == "return":
            if s["value"] is None: return [N("return", values=[], line=L)]
            x, ty = self.expr(s["value"])
            return [N("return", values=[self.coerce(x, self.ret, ty)], line=L)]
        if t == "var":
            ty = self.decl_type(s)
            if s["value"] is None: val = self.default(ty, L)
            else:
                try:
                    x, vt = self.expr(s["value"]); val = self.coerce(x, ty, vt)
                except Unsupported:
                    self.locals[-1][s["name"]] = ty  # the name exists anyway: report only the initializer, not every later use
                    raise
            self.locals[-1][s["name"]] = ty
            return [N("local", names=[mangle(s["name"])], values=[val], line=L)]
        if t == "const":
            x, ty = self.expr(s["value"])
            ty = self.norm_type(s["type"], L) if s["type"] else ty
            self.locals[-1][s["name"]] = ty
            return [N("local", names=[mangle(s["name"])], values=[self.coerce(x, ty, ty)], line=L)]
        if t == "assign": return self.assign(s)
        if t == "if":
            out = None
            for cond, body in reversed(s["branches"]):
                node = N("if", cond=self.cond(cond), then=self.block(body), line=L)
                els = out if out is not None else (self.block(s["orelse"]) if s["orelse"] else None)
                if els: node["else"] = els if isinstance(els, list) else [els]
                out = [node]
            return out
        if t == "while": return [N("while", cond=self.cond(s["cond"]), body=self.block(s["body"]), line=L)]
        if t == "for": return [self.for_(s)]
        if t == "match": return [self.match(s)]
        self.err(L, f"statement {t} is not supported")

    def for_(self, s):
        L, it = s["line"], s["iter"]
        var = mangle(s["var"])
        vt = self.norm_type(s["vtype"], L) if s["vtype"] else None
        if it["t"] == "call" and it["fn"]["t"] == "name" and it["fn"]["v"] == "range" and not self.shadowed("range"):
            args = [self.expr(a) for a in it["args"]]
            if not 1 <= len(args) <= 3: self.err(L, "range() takes 1 to 3 arguments")
            for x, ty in args:
                if ty not in ("int", "Variant"): self.err(L, f"range() over {ty} values is not supported (ints only)")
            start, stop = (N("num", v=0), args[0][0]) if len(args) == 1 else (args[0][0], args[1][0])
            step = None
            if len(args) == 3:
                sv = self.const_int(it["args"][2])
                if sv is None:
                    body = self.block(s["body"], {s["var"]: vt or "int"})
                    return N("for_in", vars=[var], iter=N("iter_call", fn=R_("gd_iter", [R_("gd_range", [a for a, _ in args])])), body=body, line=L)
                if sv == 0: self.err(L, "range() step must not be zero")
                step = N("num", v=sv)
            body = self.block(s["body"], {s["var"]: vt or "int"})
            return N("for_range", var=var, start=start, stop=stop, step=step, body=body, inclusive=False, line=L)
        x, ty = self.expr(it)
        if ty == "int":
            body = self.block(s["body"], {s["var"]: vt or "int"})
            return N("for_range", var=var, start=N("num", v=0), stop=x, step=None, body=body, inclusive=False, line=L)
        if ty == "float": self.err(L, "for over a float is not supported")
        if ty == "Dictionary": self.diag(L, "info", "dictionary iteration follows insertion order (keys snapshot at loop start)")
        body = self.block(s["body"], {s["var"]: vt or ("String" if ty == "String" else "Variant")})
        return N("for_in", vars=[var], iter=N("iter_call", fn=R_("gd_iter", [x])), body=body, line=L)

    def match(self, s):
        L = s["line"]
        subj, st = self.expr(s["subject"])
        tmp = self.fresh("__m")
        chain, default = [], None
        for b in s["branches"]:
            if b["guard"] is not None: self.err(b["line"], "match guards (`when`) are not supported")
            conds, is_any = [], False
            for p in b["patterns"]:
                if p["t"] == "pat_unsupported": self.err(p["line"], f"match {p['what']} is not supported")
                if p["t"] == "pat_any": is_any = True; continue
                px, pt = self.expr(p["e"])
                if st in NUM and pt in NUM and st != pt:
                    self.err(p["line"], f"match: a {pt} pattern never matches a {st} value in Godot (match compares types)")
                if st == "Variant" and pt in NUM:
                    self.diag(p["line"], "warning", "match on an untyped value: Godot also requires int vs float to agree, Luau compares numbers only")
                conds.append(N("bin", op="==", l=N("var", name=tmp), r=px))
            body = self.block(b["body"])
            if is_any:
                if default is None: default = body
                break  # later branches are unreachable
            c = conds[0]
            for x in conds[1:]: c = N("or", l=c, r=x)
            chain.append((c, body))
        out = default
        for c, body in reversed(chain):
            node = N("if", cond=c, then=body)
            if out: node["else"] = out
            out = [node]
        return N("block", body=[N("local", names=[tmp], values=[subj])] + (out or []), line=L)

    # ---- assignment ----
    def assign(self, s):
        L, op, tgt = s["line"], s["op"], s["target"]
        if op == "=": val, vt = self.expr(s["value"])
        else:
            val, vt = self.binop(op[:-1], tgt, s["value"], L)
        return self.store(tgt, val, vt, L)

    def store(self, tgt, val, vt, L):
        t = tgt["t"]
        if t == "name":
            n = tgt["v"]
            for sc in reversed(self.locals):
                if n in sc:
                    if sc[n] is not None and n in sc and self.is_const_local(n): pass
                    return [N("assign", targets=[N("var", name=mangle(n))], values=[self.coerce(val, sc[n], vt)], line=L)]
            if n in self.members:
                return [N("assign", targets=[N("attr", obj=N("var", name="self"), name=mangle(n))], values=[self.coerce(val, self.members[n], vt)], line=L)]
            if n in self.consts: self.err(L, f"cannot assign to constant {n}")
            props = node_props(self.base) if family(self.base) else {}
            if n in props: return self.store(X("attr", L, obj=X("self", L), name=n), val, vt, L)
            self.err(L, f"assignment to unknown name {n}")
        if t == "attr":
            ox, ot = self.expr(tgt["obj"])
            name = tgt["name"]
            if ot in VEC or (ot == "Variant" and name in ("x", "y", "z")):
                if ot in VEC and name not in ("x", "y", "z")[:2 if ot == "Vector2" else 3]: self.err(L, f"{ot} has no component {name}")
                new = R_("gd_with", [ox, N("str", v=name), val])
                if self.assignable(tgt["obj"]): return self.store(tgt["obj"], new, ot, L)
                return [N("expr", e=new, line=L)]
            if name == "global_position": self.err(L, "assigning global_position is not supported (assign position)")
            if ot in ("int", "float", "bool", "String", "Array", "Dictionary"): self.err(L, f"cannot set .{name} on a {ot}")
            if name == "rotation": val = R_("gd_f32n", [val])  # Node2D.rotation is a real_t (float32) property
            ty = self.attr_type(tgt["obj"], ot, name)
            return [N("assign", targets=[N("attr", obj=ox, name=self.member_name(tgt["obj"], name))], values=[self.coerce(val, ty, vt)], line=L)]
        if t == "index":
            ox, ot = self.expr(tgt["obj"])
            if ot in VEC: self.err(L, "assigning vector components by index is not supported (use .x/.y/.z)")
            if ot == "String": self.err(L, "strings are immutable")
            ix, _ = self.expr(tgt["idx"])
            return [N("expr", e=R_("gd_set", [ox, ix, val]), line=L)]
        self.err(L, "invalid assignment target")

    def is_const_local(self, n): return False

    def assignable(self, e):
        return e["t"] in ("name", "self") or (e["t"] == "attr" and self.assignable(e["obj"])) or (e["t"] == "index")

    def member_name(self, obj, name):
        return mangle(name)

    def attr_type(self, obj, ot, name):
        if obj["t"] == "self": return self.members.get(name) or node_props(self.base).get(name, "Variant") if family(self.base) else self.members.get(name, "Variant")
        if ot in NODE_TYPES: return node_props(ot).get(name, "Variant")
        return "Variant"

    # ---- expressions: return (dyn node, static type) ----
    def shadowed(self, n):
        return any(n in sc for sc in self.locals) or n in self.members or n in self.funcs or n in self.consts

    def cond(self, e):
        x, ty = self.expr(e)
        return x if ty == "bool" else R_("gd_truthy", [x])

    def expr(self, e):
        t, L = e["t"], e["line"]
        if t == "num":
            if e["int"]:
                if abs(e["v"]) >= 2 ** 53: self.diag(L, "warning", f"integer {e['v']} is not exact in Luau (doubles); Godot ints are 64-bit")
                return N("num", v=e["v"]), "int"
            v = e["v"]
            return N("num", v=repr(v) if v == v and abs(v) != float("inf") else "math.huge"), "float"
        if t == "str": return N("str", v=e["v"]), "String"
        if t == "bool": return N("bool", v=e["v"]), "bool"
        if t == "null": return N("nil"), "null"
        if t == "self":
            if self.fn is None and not self.locals: pass
            return N("var", name="self"), self.base
        if t == "name": return self.name_ref(e["v"], L)
        if t == "unsupported_e": self.err(L, f"{e['what']} is not supported")
        if t == "array":
            items = []
            for it in e["items"]:
                if it["t"] == "null": self.err(it["line"], "null inside an Array is not supported (Luau tables cannot hold nil)")
                items.append(self.expr(it)[0])
            return R_("arr", [N("table", fields=[{"value": x} for x in items])]), "Array"
        if t == "dict":
            ks = [self.expr(k)[0] for k in e["keys"]]
            vs = []
            for v in e["values"]:
                if v["t"] == "null": self.err(v["line"], "null values in a Dictionary are not supported (Luau tables cannot hold nil)")
                vs.append(self.expr(v)[0])
            return R_("dict", [N("table", fields=[{"value": k} for k in ks]), N("table", fields=[{"value": v} for v in vs])]), "Dictionary"
        if t == "node": return self.node_path(e["path"], N("var", name="self"), L), "Variant"
        if t == "cast":
            x, _ = self.expr(e["e"])
            ty = self.norm_type(e["type"], L)
            if ty not in NODE_TYPES and ty != "Variant": self.err(L, f"`as {e['type']}`: only node types can be cast to")
            return x, ty
        if t == "ternary":
            a, at = self.expr(e["a"]); b, bt = self.expr(e["b"])
            return N("cond", cond=self.cond(e["cond"]), a=a, b=b), (at if at == bt else "Variant")
        if t in ("and", "or"):
            return N(t, l=self.cond(e["l"]), r=self.cond(e["r"])), "bool"
        if t == "not": return N("not", e=self.cond(e["e"])), "bool"
        if t == "in":
            c, ct = self.expr(e["r"]); x, _ = self.expr(e["l"])
            r = R_("gd_in", [c, x])
            return (N("not", e=r) if e["neg"] else r), "bool"
        if t == "un":
            x, ty = self.expr(e["e"])
            if e["op"] == "+": return x, ty
            if e["op"] == "~":
                self.diag(L, "warning", "~x uses bit32 in Luau (32-bit unsigned); Godot ints are 64-bit signed")
                return N("un", op="~", e=x), "int"
            if ty not in NUM | VEC | {"Variant"}: self.err(L, f"unary minus on {ty}")
            return N("un", op="-", e=x), ty
        if t == "bin":
            if e["op"] in ("==", "!=", "<", "<=", ">", ">="): return self.compare(e)
            return self.binop(e["op"], e["l"], e["r"], L)
        if t == "attr": return self.attr(e)
        if t == "index":
            ox, ot = self.expr(e["obj"]); ix, it = self.expr(e["idx"])
            if ot in VEC: self.err(L, "vector component access by index is not supported (use .x/.y/.z)")
            return R_("gd_get", [ox, ix]), ("String" if ot == "String" else "Variant")
        if t == "call": return self.call(e)
        self.err(L, f"expression {t} is not supported")

    def name_ref(self, n, L):
        for sc in reversed(self.locals):
            if n in sc: return N("var", name=mangle(n)), sc[n]
        if n in self.consts: return N("var", name=mangle(n)), self.consts[n]
        if n in self.enums.get("", {}): return N("num", v=self.enums[""][n]), "int"
        if n in self.members: return N("attr", obj=N("var", name="self"), name=mangle(n)), self.members[n]
        if n in self.signals: return N("attr", obj=N("var", name="self"), name=n), "Signal"
        if n in self.funcs: return R_("gd_callable", [N("var", name="self"), N("str", v=mangle(n))], "gd_node"), "Callable"
        props = node_props(self.base) if family(self.base) else {}
        if n in props:
            if n == "global_position": return R_("gd_gpos", [N("var", name="self")], "gd_node"), props[n]
            return N("attr", obj=N("var", name="self"), name=n), props[n]
        consts = {"PI": ("math.pi", "float"), "TAU": ("(2 * math.pi)", "float"), "INF": ("math.huge", "float"), "NAN": ("(0 / 0)", "float")}
        if n in consts: return N("num", v=consts[n][0]), consts[n][1]
        if n in self.enums: self.err(L, f"enum {n} used as a value (use {n}.MEMBER)")
        if n in SINGLETONS: self.err(L, f"engine singleton {n} is not supported")
        if n in ("preload", "load"): self.err(L, f"{n}() is not supported (resources are converted by the Godot adapter, not loaded at run time)")
        if n == "super": self.err(L, "super calls are not supported")
        if n in NONDETERMINISTIC: self.err(L, f"{n}() is not deterministic; use your own seeded generator in GDScript")
        if n in ("get_tree", "get_viewport", "get_window"): self.err(L, f"{n}() (SceneTree/Viewport access) is not supported")
        self.err(L, f"unknown identifier {n} (engine singletons, global classes and autoloads are outside the GDScript subset)")

    def node_path(self, path, base, L):
        if path.startswith("/") or path.startswith("%") or ":" in path:
            self.err(L, f"node path {path!r}: only relative paths of child names and '..' are supported")
        for part in path.split("/"):
            if not (part in ("..", ".") or re.fullmatch(r"[A-Za-z_][\w ]*|\w+", part)): self.err(L, f"node path {path!r}: unsupported segment {part!r}")
        return N("mcall", obj=base, name="get_node", args=[N("str", v=path)])

    def binop(self, op, le, re_, L):
        l, lt = self.expr(le); r, rt = self.expr(re_)
        if op == "+":
            if lt == "String" or rt == "String":
                if lt == rt: return N("bin", op="..", l=l, r=r), "String"
                if "Variant" not in (lt, rt): self.err(L, f"invalid operands {lt} + {rt} (convert with str())")
                return R_("gd_add", [l, r]), "Variant"
            if lt in NUM and rt in NUM: return N("bin", op="+", l=l, r=r), ("int" if lt == rt == "int" else "float")
            if lt in VEC and lt == rt: return N("bin", op="+", l=l, r=r), lt
            if lt == rt == "Array" or "Variant" in (lt, rt): return R_("gd_add", [l, r]), ("Array" if lt == rt == "Array" else "Variant")
            self.err(L, f"invalid operands {lt} + {rt}")
        if op in ("-", "*"):
            if lt in NUM and rt in NUM: return N("bin", op=op, l=l, r=r), ("int" if lt == rt == "int" else "float")
            if lt in VEC or rt in VEC:
                if op == "-" and lt != rt: self.err(L, f"invalid operands {lt} - {rt}")
                return N("bin", op=op, l=l, r=r), (lt if lt in VEC else rt)
            if "Variant" in (lt, rt) and not ({lt, rt} & {"String", "bool", "Array", "Dictionary"}): return N("bin", op=op, l=l, r=r), "Variant"
            self.err(L, f"invalid operands {lt} {op} {rt}")
        if op == "/":
            if lt == rt == "int": return R_("gd_idiv", [l, r]), "int"
            if lt in VEC: return N("bin", op="/", l=l, r=r), lt
            if "float" in (lt, rt) and {lt, rt} <= NUM | {"Variant"}: return N("bin", op="/", l=l, r=r), "float"
            if rt in VEC: self.err(L, "number / vector is not supported")
            self.err(L, f"`/` on {lt} and {rt}: int and float division differ in Godot and Luau numbers carry no int/float tag; "
                        "give the operands static types (var x: int / : float, or :=)")
        if op == "%":
            if lt == "String": return R_("gd_format", [l, r]), "String"
            if "float" in (lt, rt): self.err(L, "`%` on floats is a parse error in Godot (use fmod/fposmod)")
            if lt == rt == "int": return R_("gd_imod", [l, r]), "int"
            return R_("gd_mod", [l, r]), "Variant"
        if op == "**":
            return N("bin", op="^", l=l, r=r), ("int" if lt == rt == "int" else "float")
        if op in BITOPS:
            self.diag(L, "warning", "bit operations use bit32 in Luau: exact only for 0 <= values < 2^32 (Godot ints are 64-bit signed)")
            return N("bin", op=BITOPS[op], l=l, r=r), "int"
        self.err(L, f"operator {op} is not supported")

    def compare(self, e):
        op, L = e["op"], e["line"]
        l, lt = self.expr(e["l"]); r, rt = self.expr(e["r"])
        if op in ("==", "!="):
            prim = {"int", "float", "bool", "String", "null"} | VEC
            if lt in prim or rt in prim or lt in NODE_TYPES or rt in NODE_TYPES:
                return N("bin", op="==" if op == "==" else "~=", l=l, r=r), "bool"
            x = R_("gd_eq", [l, r])
            return (x if op == "==" else N("not", e=x)), "bool"
        if lt in VEC or rt in VEC: self.err(L, "ordering comparisons on vectors are not supported")
        return N("bin", op=op, l=l, r=r), "bool"

    def attr(self, e):
        L, name, o = e["line"], e["name"], e["obj"]
        if o["t"] == "name" and not self.shadowed(o["v"]):
            on = o["v"]
            if on in self.enums and on:
                if name not in self.enums[on]: self.err(L, f"enum {on} has no member {name}")
                return N("num", v=self.enums[on][name]), "int"
            if on in VEC_CONSTS:
                if name not in VEC_CONSTS[on]: self.err(L, f"{on}.{name} is not supported")
                return R_("V2" if on == "Vector2" else "V3", [N("num", v=c) for c in VEC_CONSTS[on][name]]), on
            if on == "Input": self.err(L, f"Input.{name} is only supported as a call (is_action_pressed, get_axis)")
        ox, ot = self.expr(o)
        if ot in VEC:
            if name not in ("x", "y", "z")[:2 if ot == "Vector2" else 3]: self.err(L, f"{ot}.{name} is not supported")
            return N("attr", obj=ox, name=name), "float"
        if ot in ("int", "float", "bool", "String", "Array", "Dictionary", "null"):
            if ot == "Dictionary": return R_("gd_get", [ox, N("str", v=name)]), "Variant"
            self.err(L, f"{ot} has no property {name}")
        if name == "global_position": return R_("gd_gpos", [ox], "gd_node"), ({"2d": "Vector2", "3d": "Vector3"}.get(family(ot)) or "Variant")
        if o["t"] == "self":
            if name in self.funcs: return R_("gd_callable", [ox, N("str", v=mangle(name))], "gd_node"), "Callable"
            if name in self.signals: return N("attr", obj=ox, name=name), "Signal"
            ty = self.members.get(name) or (node_props(self.base).get(name) if family(self.base) else None)
            if ty is None: self.err(L, f"self.{name}: unknown member")
            return N("attr", obj=ox, name=mangle(name)), ty
        return N("attr", obj=ox, name=mangle(name)), self.attr_type(o, ot, name)

    def args(self, args):
        return [self.expr(a) for a in args]

    def call(self, e):
        L, fn, a = e["line"], e["fn"], e["args"]
        if fn["t"] == "name":
            n = fn["v"]
            if any(n in sc for sc in self.locals): self.err(L, f"calling the local {n} is not supported (use .call())")
            if n in self.funcs:
                f = self.funcs[n]
                return N("mcall", obj=N("var", name="self"), name=mangle(n), args=[x for x, _ in self.args(a)]), \
                    (self.norm_type(f["ret"], L) if f["ret"] else "Variant")
            if n in ("Vector2", "Vector3"):
                xs = self.args(a)
                want = 2 if n == "Vector2" else 3
                if len(xs) not in (0, 1, want): self.err(L, f"{n}() takes 0, 1 (copy) or {want} arguments")
                if len(xs) == 1 and xs[0][1] not in VEC | {"Variant"}: self.err(L, f"{n}({xs[0][1]}) is not supported")
                return R_("V2" if n == "Vector2" else "V3", [x for x, _ in xs]), n
            if n in ("Array", "Dictionary") and not a:
                return self.default(n, L), n
            if n == "print":
                return N("call", fn=N("var", name="print"), args=[self.text(a, L)]), "void"
            if n == "str": return self.text(a, L), "String"
            if n == "int":
                xs = self.args(a)
                return (xs[0][0] if xs[0][1] == "int" else R_("gd_int", [xs[0][0]])), "int"
            if n == "float":
                xs = self.args(a)
                return (xs[0][0] if xs[0][1] in NUM else R_("gd_float", [xs[0][0]])), "float"
            if n == "bool": return self.cond(a[0]), "bool"
            if n == "range": return R_("gd_range", [x for x, _ in self.args(a)]), "Array"
            if n == "assert":
                c = self.cond(a[0])
                msg = self.expr(a[1])[0] if len(a) > 1 else N("str", v="Assertion failed.")
                return R_("gd_assert", [c, msg]), "void"
            if n in GLOBAL_FUNCS and not self.shadowed(n):
                callee, helper, rt = GLOBAL_FUNCS[n]
                xs = self.args(a)
                if n == "lerp" and xs and xs[0][1] in VEC: rt = xs[0][1]
                if rt == "arg": rt = xs[0][1] if xs and xs[0][1] in NUM | VEC else "Variant"
                elif rt == "all":
                    ts = {t for _, t in xs}
                    rt = ts.pop() if len(ts) == 1 and ts <= NUM else "Variant"
                if n in ("min", "max") and len(xs) < 2: self.err(L, f"{n}() needs at least 2 arguments")
                if n == "len" and xs and xs[0][1] in NUM: self.err(L, "len() of a number")
                return N("call", fn=N("var", name=callee), args=[x for x, _ in xs], **({"helper": helper} if helper else {})), rt
            if n in NODE_METHODS and family(self.base): return self.node_call(N("var", name="self"), n, a, L)
            return self.name_ref(n, L)  # raises a located error for unknown names
        if fn["t"] == "attr":
            o, m = fn["obj"], fn["name"]
            if o["t"] == "name" and o["v"] == "Input" and not self.shadowed("Input"):
                xs = [x for x, _ in self.args(a)]
                for arg in a:
                    if arg["t"] == "str" and arg["v"] not in self.actions: self.actions.append(arg["v"])
                if m == "is_action_pressed" and len(xs) == 1: return R_("gd_pressed", xs, "gd_node"), "bool"
                if m == "get_axis" and len(xs) == 2: return R_("gd_axis", xs, "gd_node"), "float"
                if m == "get_action_strength" and len(xs) == 1: return R_("gd_strength", xs, "gd_node"), "float"
                self.err(L, f"Input.{m} is not supported (supported: is_action_pressed, get_axis, get_action_strength; "
                            "just_pressed/just_released depend on engine frame counters)")
            if o["t"] == "name" and o["v"] in SINGLETONS and not self.shadowed(o["v"]): self.err(L, f"engine singleton {o['v']} is not supported")
            if o["t"] == "name" and o["v"] in ("Vector2", "Vector3") and not self.shadowed(o["v"]): self.err(L, f"{o['v']}.{m}() is not supported")
            if o["t"] == "self" and m in self.funcs: return self.call(X("call", L, fn=X("name", L, v=m), args=a))
            ox, ot = self.expr(o)
            xs = self.args(a)
            if ot in VEC:
                if m not in VEC_METHODS: self.err(L, f"{ot}.{m}() is not supported")
                rt = VEC_METHODS[m]
                rt = ot if rt == "V" else ("float" if ot == "Vector2" else "Vector3") if rt == "cross" else rt
                return N("mcall", obj=ox, name=m, args=[x for x, _ in xs]), rt
            if ot == "String":
                if m not in STR_METHODS: self.err(L, f"String.{m}() is not supported")
                return R_("gd_s_" + m, [ox] + [x for x, _ in xs]), STR_METHODS[m]
            if ot == "Array":
                if m not in ARR_METHODS: self.err(L, f"Array.{m}() is not supported")
                if m in ("append", "push_back", "push_front", "insert") and a and a[-1]["t"] == "null": self.err(L, "null inside an Array is not supported")
                return N("mcall", obj=ox, name=m, args=[x for x, _ in xs]), ARR_METHODS[m]
            if ot == "Dictionary":
                if m not in DICT_METHODS: self.err(L, f"Dictionary.{m}() is not supported")
                return N("mcall", obj=ox, name=m, args=[x for x, _ in xs]), DICT_METHODS[m]
            if ot == "Signal":
                if m not in SIG_METHODS: self.err(L, f"Signal.{m}() is not supported")
                if m == "connect" and len(xs) > 1: self.err(L, "connect flags are not supported")
                return N("mcall", obj=ox, name=m, args=[x for x, _ in xs]), SIG_METHODS[m]
            if ot == "Callable":
                if m != "call": self.err(L, f"Callable.{m}() is not supported")
                return N("mcall", obj=ox, name="call", args=[x for x, _ in xs]), "Variant"
            if ot in ("int", "float", "bool", "null"): self.err(L, f"{ot} has no method {m}")
            if o["t"] == "self" or ot in NODE_TYPES:
                if m in NODE_METHODS: return self.node_call(ox, m, a, L)
                if ot in NODE_TYPES and m not in self.funcs:
                    self.err(L, f"{ot}.{m}() is not in the supported Node API ({', '.join(sorted(NODE_METHODS))})")
            if m in ("get_tree", "add_child", "remove_child", "move_and_slide", "move_and_collide", "set_deferred", "call_deferred",
                     "duplicate", "reparent", "get_viewport", "play", "stop"):
                self.err(L, f".{m}() is not supported (engine behaviour outside the subset)")
            return N("mcall", obj=ox, name=mangle(m), args=[x for x, _ in xs]), "Variant"
        self.err(L, "only calls of names and methods are supported")

    def node_call(self, obj, m, a, L):
        if m in ("get_node", "has_node"):
            if len(a) != 1 or a[0]["t"] != "str": self.err(L, f"{m}() needs a literal relative path")
            path = a[0]["v"]
            x = self.node_path(path, obj, L)
            x["name"] = m
            return x, NODE_METHODS[m]
        if m in ("connect", "emit_signal"):
            if not a or a[0]["t"] != "str": self.err(L, f"{m}() needs the signal name as a literal")
            if m == "connect" and len(a) > 2: self.err(L, "connect flags are not supported")
        xs = [x for x, _ in self.args(a)]
        return N("mcall", obj=obj, name=m, args=xs), NODE_METHODS[m]

    def text(self, args, L):
        """str(a, b, ...) / print(a, b, ...): Godot concatenates the text of every argument, no separator."""
        vals, codes = [], ""
        for a in args:
            x, ty = self.expr(a)
            codes += {"String": "s", "int": "i", "float": "f"}.get(ty, "v")
            if ty in ("Variant", "Array", "Dictionary"):
                self.diag(L, "warning", f"text of a {ty} value: Luau cannot tell 3.0 from 3, so floats with integral values print as ints")
            vals.append(x)
        if not vals: return N("str", v="")
        if codes == "s": return vals[0]
        # Godot evaluates every argument first, then converts them (a shared Array printed after pop_back() shows the pop)
        return R_("gd_cat", [N("str", v=codes)] + vals)


# ---------------------------------------------------------------- runtime helpers ----------------------------------
GD_HELPERS = {
    "gd_core": ((), r"""-- GDScript value semantics (report/gdfront.py, docs/subsets/gdscript.md)
local function f32(x) return (string.unpack("<f", string.pack("<f", x))) end
R.gd_f32 = f32
function R.gd_f32n(v) if type(v) == "number" then return f32(v) end return v end
local function gdnum(x, base)
	-- Godot String::num / num_real: fixed decimals (14 for float64, 6 for float32 components), trailing zeros removed
	if x ~= x then return "nan" end
	if x == math.huge then return "inf" elseif x == -math.huge then return "-inf" end
	if x % 1 == 0 and math.abs(x) < 9.2e18 then return string.format("%d", x) .. ".0" end
	local d = base
	local a = math.abs(x)
	if a > 10 then d -= math.floor(math.log10(a)) end
	if d < 0 then
		if base ~= 14 then return gdnum(x, 14) end
		d = 6
	end
	local s = string.format("%." .. d .. "f", x)
	if string.find(s, ".", 1, true) then
		s = (string.gsub(s, "0+$", ""))
		s = (string.gsub(s, "%.$", ""))
	end
	if not string.find(s, ".", 1, true) then s ..= ".0" end
	return s
end
R.gd_num = gdnum
function R.gd_fstr(x) return gdnum(x, 14) end
function R.gd_istr(x) return string.format("%d", x) end
local V2, V3 = {}, {}
V2.__index = V2
V3.__index = V3
R.V2mt, R.V3mt = V2, V3
local function v2(x, y) return setmetatable({x = f32(x), y = f32(y)}, V2) end
local function v3(x, y, z) return setmetatable({x = f32(x), y = f32(y), z = f32(z)}, V3) end
function R.V2(x, y)
	if x == nil then return v2(0, 0) end
	if type(x) == "table" then return v2(x.x, x.y) end
	return v2(x, y)
end
function R.V3(x, y, z)
	if x == nil then return v3(0, 0, 0) end
	if type(x) == "table" then return v3(x.x, x.y, x.z) end
	return v3(x, y, z)
end
local function isvec(v) local m = getmetatable(v) return m == V2 or m == V3 end
local function same(a, b, op)
	if getmetatable(a) ~= getmetatable(b) then error("Invalid operands to operator " .. op, 3) end
end
V2.__add = function(a, b) same(a, b, "+") return v2(a.x + b.x, a.y + b.y) end
V2.__sub = function(a, b) same(a, b, "-") return v2(a.x - b.x, a.y - b.y) end
V2.__unm = function(a) return v2(-a.x, -a.y) end
V2.__eq = function(a, b) return a.x == b.x and a.y == b.y end
V2.__mul = function(a, b)
	if type(a) == "number" then a, b = b, a end
	if type(b) == "number" then local s = f32(b) return v2(a.x * s, a.y * s) end
	same(a, b, "*") return v2(a.x * b.x, a.y * b.y)
end
V2.__div = function(a, b)
	if type(b) == "number" then local s = f32(b) return v2(a.x / s, a.y / s) end
	same(a, b, "/") return v2(a.x / b.x, a.y / b.y)
end
V2.__tostring = function(a) return "(" .. gdnum(a.x, 6) .. ", " .. gdnum(a.y, 6) .. ")" end
V3.__add = function(a, b) same(a, b, "+") return v3(a.x + b.x, a.y + b.y, a.z + b.z) end
V3.__sub = function(a, b) same(a, b, "-") return v3(a.x - b.x, a.y - b.y, a.z - b.z) end
V3.__unm = function(a) return v3(-a.x, -a.y, -a.z) end
V3.__eq = function(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end
V3.__mul = function(a, b)
	if type(a) == "number" then a, b = b, a end
	if type(b) == "number" then local s = f32(b) return v3(a.x * s, a.y * s, a.z * s) end
	same(a, b, "*") return v3(a.x * b.x, a.y * b.y, a.z * b.z)
end
V3.__div = function(a, b)
	if type(b) == "number" then local s = f32(b) return v3(a.x / s, a.y / s, a.z / s) end
	same(a, b, "/") return v3(a.x / b.x, a.y / b.y, a.z / b.z)
end
V3.__tostring = function(a) return "(" .. gdnum(a.x, 6) .. ", " .. gdnum(a.y, 6) .. ", " .. gdnum(a.z, 6) .. ")" end
-- methods: every intermediate is rounded to float32 in the order Godot's C++ (real_t = float) evaluates it
local function lsq2(a) return f32(f32(a.x * a.x) + f32(a.y * a.y)) end
local function lsq3(a) return f32(f32(f32(a.x * a.x) + f32(a.y * a.y)) + f32(a.z * a.z)) end
function V2.length_squared(a) return lsq2(a) end
function V3.length_squared(a) return lsq3(a) end
function V2.length(a) return f32(math.sqrt(lsq2(a))) end
function V3.length(a) return f32(math.sqrt(lsq3(a))) end
function V2.normalized(a)
	local l = lsq2(a)
	if l == 0 then return v2(a.x, a.y) end
	l = f32(math.sqrt(l))
	return v2(a.x / l, a.y / l)
end
function V3.normalized(a)
	local l = lsq3(a)
	if l == 0 then return v3(0, 0, 0) end
	l = f32(math.sqrt(l))
	return v3(a.x / l, a.y / l, a.z / l)
end
function V2.dot(a, b) return f32(f32(a.x * b.x) + f32(a.y * b.y)) end
function V3.dot(a, b) return f32(f32(f32(a.x * b.x) + f32(a.y * b.y)) + f32(a.z * b.z)) end
function V2.cross(a, b) return f32(f32(a.x * b.y) - f32(a.y * b.x)) end
function V3.cross(a, b)
	return v3(f32(a.y * b.z) - f32(a.z * b.y), f32(a.z * b.x) - f32(a.x * b.z), f32(a.x * b.y) - f32(a.y * b.x))
end
function V2.distance_squared_to(a, b) local dx, dy = f32(a.x - b.x), f32(a.y - b.y) return f32(f32(dx * dx) + f32(dy * dy)) end
function V2.distance_to(a, b) return f32(math.sqrt(V2.distance_squared_to(a, b))) end
function V3.distance_squared_to(a, b) return lsq3(b - a) end
function V3.distance_to(a, b) return f32(math.sqrt(lsq3(b - a))) end
local function lerpf(a, b, w) return f32(a + f32(w * f32(b - a))) end
function V2.lerp(a, b, w) w = f32(w) return v2(lerpf(a.x, b.x, w), lerpf(a.y, b.y, w)) end
function V3.lerp(a, b, w) w = f32(w) return v3(lerpf(a.x, b.x, w), lerpf(a.y, b.y, w), lerpf(a.z, b.z, w)) end
local function movetoward(a, b, delta)
	delta = f32(delta)
	local vd = b - a
	local len = vd:length()
	if len <= delta or len < 0.00001 then return b end
	return a + vd / len * delta
end
V2.move_toward, V3.move_toward = movetoward, movetoward
function V2.abs(a) return v2(math.abs(a.x), math.abs(a.y)) end
function V3.abs(a) return v3(math.abs(a.x), math.abs(a.y), math.abs(a.z)) end
function V2.floor(a) return v2(math.floor(a.x), math.floor(a.y)) end
function V3.floor(a) return v3(math.floor(a.x), math.floor(a.y), math.floor(a.z)) end
function V2.ceil(a) return v2(math.ceil(a.x), math.ceil(a.y)) end
function V3.ceil(a) return v3(math.ceil(a.x), math.ceil(a.y), math.ceil(a.z)) end
function V2.round(a) return v2(math.round(a.x), math.round(a.y)) end
function V3.round(a) return v3(math.round(a.x), math.round(a.y), math.round(a.z)) end
local function zapprox(x) return math.abs(x) < 0.00001 end
local function eqapprox(a, b)
	if a == b then return true end
	local tol = 0.00001 * math.abs(a)
	if tol < 0.00001 then tol = 0.00001 end
	return math.abs(a - b) < tol
end
R.gd_zero_approx, R.gd_eq_approx = zapprox, eqapprox
function V2.is_zero_approx(a) return zapprox(a.x) and zapprox(a.y) end
function V3.is_zero_approx(a) return zapprox(a.x) and zapprox(a.y) and zapprox(a.z) end
function V2.is_equal_approx(a, b) return eqapprox(a.x, b.x) and eqapprox(a.y, b.y) end
function V3.is_equal_approx(a, b) return eqapprox(a.x, b.x) and eqapprox(a.y, b.y) and eqapprox(a.z, b.z) end
function R.gd_with(o, k, v)
	local m = getmetatable(o)
	if m == V2 then
		if k == "x" then return v2(v, o.y) elseif k == "y" then return v2(o.x, v) end
		error("Vector2 has no component " .. tostring(k), 2)
	elseif m == V3 then
		if k == "x" then return v3(v, o.y, o.z) elseif k == "y" then return v3(o.x, v, o.z) elseif k == "z" then return v3(o.x, o.y, v) end
		error("Vector3 has no component " .. tostring(k), 2)
	end
	o[k] = v
	return o
end
-- Array (reference type, 0-based from GDScript, negative indices count from the end)
local Arr = {}
Arr.__index = Arr
R.GDArr = Arr
function R.arr(t) return setmetatable(t, Arr) end
local function nonil(v) if v == nil then error("RePort: null inside an Array/Dictionary is not supported", 3) end return v end
local function aidx(a, i, what)
	local n = #a
	if type(i) ~= "number" then error("Invalid index type for Array", 3) end
	if i < 0 then i += n end
	if i < 0 or i >= n then error("Out of bounds " .. what .. " index '" .. tostring(i) .. "' (on base: 'Array')", 3) end
	return i + 1
end
function Arr.size(a) return #a end
function Arr.is_empty(a) return #a == 0 end
function Arr.append(a, v) a[#a + 1] = nonil(v) end
Arr.push_back = Arr.append
function Arr.push_front(a, v) table.insert(a, 1, nonil(v)) end
function Arr.pop_back(a) if #a == 0 then return nil end return table.remove(a) end
function Arr.pop_front(a) if #a == 0 then return nil end return table.remove(a, 1) end
function Arr.insert(a, i, v)
	local n = #a
	if i < 0 then i += n end
	if i < 0 or i > n then error("Array.insert: index out of bounds", 2) end
	table.insert(a, i + 1, nonil(v))
end
function Arr.remove_at(a, i) table.remove(a, aidx(a, i, "remove")) end
function Arr.find(a, v, from)
	from = from or 0
	if from < 0 then from += #a end
	for k = from + 1, #a do if R.gd_eq(a[k], v) then return k - 1 end end
	return -1
end
function Arr.has(a, v) return Arr.find(a, v) ~= -1 end
function Arr.erase(a, v) local i = Arr.find(a, v) if i ~= -1 then table.remove(a, i + 1) end end
function Arr.count(a, v) local c = 0 for k = 1, #a do if R.gd_eq(a[k], v) then c += 1 end end return c end
function Arr.clear(a) table.clear(a) end
function Arr.front(a) return a[aidx(a, 0, "get")] end
function Arr.back(a) return a[aidx(a, -1, "get")] end
function Arr.duplicate(a, deep)
	local o = table.create(#a)
	for k = 1, #a do
		local v = a[k]
		if deep and type(v) == "table" and v.duplicate and (getmetatable(v) == Arr or getmetatable(v) == R.GDDict) then v = v:duplicate(true) end
		o[k] = v
	end
	return setmetatable(o, Arr)
end
function Arr.sort(a) table.sort(a) end -- shortcut: not stable (Godot's sort is not either); equal keys only matter for mixed types
function Arr.reverse(a) local n = #a for k = 1, n // 2 do a[k], a[n - k + 1] = a[n - k + 1], a[k] end end
function Arr.max(a) local m = a[1] for k = 2, #a do if a[k] > m then m = a[k] end end return m end
function Arr.min(a) local m = a[1] for k = 2, #a do if a[k] < m then m = a[k] end end return m end
-- Dictionary: insertion-ordered like Godot's
local Dict = {}
R.GDDict = Dict
Dict.__index = function(d, k)
	local m = rawget(Dict, k)
	if m ~= nil then return m end
	local v = rawget(d, "__v")[k]
	if v == nil then error("Invalid access to property or key '" .. tostring(k) .. "' on a base object of type 'Dictionary'", 2) end
	return v
end
Dict.__newindex = function(d, k, v) Dict.set(d, k, v) end
function Dict.set(d, k, v)
	if isvec(k) then error("RePort: vector dictionary keys are not supported", 3) end
	local m = rawget(d, "__v")
	if m[k] == nil then table.insert(rawget(d, "__k"), k) end
	m[k] = nonil(v)
end
function R.dict(ks, vs)
	local d = setmetatable({__k = {}, __v = {}}, Dict)
	for i = 1, #ks do Dict.set(d, ks[i], vs[i]) end
	return d
end
function Dict.has(d, k) return rawget(d, "__v")[k] ~= nil end
function Dict.get(d, k, default) local v = rawget(d, "__v")[k] if v == nil then return default end return v end
function Dict.keys(d) return R.arr(table.clone(rawget(d, "__k"))) end
function Dict.values(d) local o, m = {}, rawget(d, "__v") for i, k in rawget(d, "__k") do o[i] = m[k] end return R.arr(o) end
function Dict.size(d) return #rawget(d, "__k") end
function Dict.is_empty(d) return #rawget(d, "__k") == 0 end
function Dict.erase(d, k)
	local m = rawget(d, "__v")
	if m[k] == nil then return false end
	m[k] = nil
	local ks = rawget(d, "__k")
	table.remove(ks, table.find(ks, k))
	return true
end
function Dict.clear(d) table.clear(rawget(d, "__k")) table.clear(rawget(d, "__v")) end
function Dict.duplicate(d) local o = R.dict({}, {}) for _, k in rawget(d, "__k") do Dict.set(o, k, rawget(d, "__v")[k]) end return o end
-- generic operations on values whose type is not known statically
function R.gd_get(o, k)
	local m = getmetatable(o)
	if m == Arr then return o[aidx(o, k, "get")] end
	if m == Dict then return Dict.__index(o, k) end
	if type(o) == "string" then
		local n = #o
		if k < 0 then k += n end
		if k < 0 or k >= n then error("Out of bounds string index", 2) end
		return string.sub(o, k + 1, k + 1)
	end
	if type(o) == "table" then return o[k] end
	error("Invalid index on a " .. type(o), 2)
end
function R.gd_set(o, k, v)
	local m = getmetatable(o)
	if m == Arr then o[aidx(o, k, "set")] = nonil(v) return end
	if m == Dict then Dict.set(o, k, v) return end
	if isvec(o) then error("RePort: vector component assignment by index is not supported", 2) end
	if type(o) == "table" then o[k] = v return end
	error("Invalid index assignment on a " .. type(o), 2)
end
function R.gd_len(o)
	if type(o) == "string" then return utf8.len(o) end
	local m = getmetatable(o)
	if m == Arr then return #o end
	if m == Dict then return #rawget(o, "__k") end
	error("len(): unsupported type", 2)
end
function R.gd_truthy(v)
	if v == nil or v == false then return false end
	local t = type(v)
	if t == "number" then return v ~= 0 end
	if t == "string" then return v ~= "" end
	if t == "table" then
		local m = getmetatable(v)
		if m == Arr then return #v > 0 end
		if m == Dict then return #rawget(v, "__k") > 0 end
		if m == V2 then return v.x ~= 0 or v.y ~= 0 end
		if m == V3 then return v.x ~= 0 or v.y ~= 0 or v.z ~= 0 end
		if rawget(v, "__freed") then return false end
	end
	return true
end
function R.gd_eq(a, b)
	if rawequal(a, b) then return true end
	local ma, mb = getmetatable(a), getmetatable(b)
	if ma ~= mb then return false end
	if ma == Arr then
		if #a ~= #b then return false end
		for k = 1, #a do if not R.gd_eq(a[k], b[k]) then return false end end
		return true
	end
	if ma == Dict then
		if #rawget(a, "__k") ~= #rawget(b, "__k") then return false end
		for _, k in rawget(a, "__k") do if not R.gd_eq(rawget(a, "__v")[k], rawget(b, "__v")[k]) then return false end end
		return true
	end
	return a == b
end
function R.gd_in(c, x)
	if type(c) == "string" then return string.find(c, x, 1, true) ~= nil end
	local m = getmetatable(c)
	if m == Arr then return Arr.find(c, x) ~= -1 end
	if m == Dict then return rawget(c, "__v")[x] ~= nil end
	error("Invalid operand for 'in'", 2)
end
function R.gd_add(a, b)
	local ta, tb = type(a), type(b)
	if ta == "number" and tb == "number" then return a + b end
	if ta == "string" and tb == "string" then return a .. b end
	if getmetatable(a) == Arr and getmetatable(b) == Arr then
		local o = table.clone(a) for k = 1, #b do o[#o + 1] = b[k] end return setmetatable(o, Arr)
	end
	if isvec(a) and isvec(b) then return a + b end
	error("Invalid operands '" .. ta .. "' and '" .. tb .. "' in operator '+'", 2)
end
local function trunc(x) return if x < 0 then math.ceil(x) else math.floor(x) end
function R.gd_int(x)
	local t = type(x)
	if t == "number" then if x ~= x or math.abs(x) == math.huge then return 0 end return trunc(x) end
	if t == "boolean" then return if x then 1 else 0 end
	if t == "string" then return trunc(tonumber(string.match(x, "^%s*[-+]?%d*%.?%d*")) or 0) end
	error("int(): unsupported type", 2)
end
function R.gd_float(x)
	if type(x) == "boolean" then return if x then 1 else 0 end
	return tonumber(x) or 0
end
function R.gd_idiv(a, b)
	if b == 0 then error("Division by zero error in operator '/'.", 2) end
	return trunc(a / b)
end
function R.gd_imod(a, b)
	if b == 0 then error("Modulo by zero error in operator '%'.", 2) end
	return math.fmod(a, b)
end
function R.gd_mod(a, b)
	if type(a) == "string" then return R.gd_format(a, b) end
	return R.gd_imod(a, b)
end
function R.gd_pow(a, b) return a ^ b end
function R.gd_clamp(v, lo, hi) if v < lo then return lo elseif v > hi then return hi end return v end
function R.gd_lerp(a, b, w)
	if isvec(a) then return a:lerp(b, w) end
	return a + (w * (b - a))
end
function R.gd_move_toward(a, b, d)
	if math.abs(b - a) <= d then return b end
	return a + math.sign(b - a) * d
end
function R.gd_fposmod(a, b)
	local v = math.fmod(a, b)
	if (v < 0 and b > 0) or (v > 0 and b < 0) then v += b end
	return v + 0.0
end
function R.gd_posmod(a, b)
	local v = math.fmod(a, b)
	if (v < 0 and b > 0) or (v > 0 and b < 0) then v += b end
	return v
end
function R.gd_deg_to_rad(x) return x * (math.pi / 180) end
function R.gd_rad_to_deg(x) return x * (180 / math.pi) end
function R.gd_range(a, b, s)
	if b == nil then a, b = 0, a end
	s = s or 1
	if s == 0 then error("range(): step argument is zero!", 2) end
	local o, i = {}, a
	while (s > 0 and i < b) or (s < 0 and i > b) do o[#o + 1] = i i += s end
	return setmetatable(o, Arr)
end
function R.gd_iter(o)
	local t = type(o)
	if t == "number" then
		local i, n = -1, o
		return function() i += 1 if i < n then return i end return nil end
	end
	if t == "string" then
		local i = 0
		return function() i += 1 if i <= #o then return string.sub(o, i, i) end return nil end
	end
	local m = getmetatable(o)
	if m == Arr then
		local i = 0
		return function() i += 1 return o[i] end
	end
	if m == Dict then
		local ks, i = table.clone(rawget(o, "__k")), 0
		return function() i += 1 return ks[i] end
	end
	error("Unable to iterate on a " .. t, 2)
end
local function quote(v) if type(v) == "string" then return '"' .. v .. '"' end return R.gd_str(v) end
function R.gd_str(v)
	if v == nil then return "<null>" end
	local t = type(v)
	if t == "boolean" then return if v then "true" else "false" end
	if t == "number" then
		if v % 1 == 0 and math.abs(v) < 9.2e18 then return string.format("%d", v) end
		return gdnum(v, 14)
	end
	if t == "string" then return v end
	local m = getmetatable(v)
	if m == V2 or m == V3 then return tostring(v) end
	if m == Arr then
		local p = {} for k = 1, #v do p[k] = quote(v[k]) end
		return "[" .. table.concat(p, ", ") .. "]"
	end
	if m == Dict then
		local p = {} for i, k in rawget(v, "__k") do p[i] = quote(k) .. ": " .. quote(rawget(v, "__v")[k]) end
		if #p == 0 then return "{  }" end
		return "{ " .. table.concat(p, ", ") .. " }"
	end
	if t == "table" and rawget(v, "__kind") then return tostring(v.name) .. ":<" .. v.__kind .. ">" end
	return tostring(v)
end
function R.gd_format(fmt, args)
	if getmetatable(args) ~= Arr then args = {args} end
	local i = 0
	local out = string.gsub(fmt, "%%([-+ 0]*%d*%.?%d*)([dsfxXoc%%])", function(flags, conv)
		if conv == "%" then return "%" end
		i += 1
		local a = args[i]
		if a == nil then error("not enough arguments for format string", 3) end
		if conv == "s" then return string.format("%" .. flags .. "s", R.gd_str(a)) end
		if conv == "c" then return utf8.char(a) end
		if conv == "f" then return string.format("%" .. flags .. "f", a) end
		return string.format("%" .. flags .. conv, R.gd_int(a))
	end)
	if i < #args then error("not all arguments converted during string formatting", 2) end
	return out
end
function R.gd_cat(codes, ...)
	local p = table.pack(...)
	local o = table.create(p.n)
	for k = 1, p.n do
		local c, v = string.sub(codes, k, k), p[k]
		o[k] = if c == "s" then v elseif c == "i" then string.format("%d", v) elseif c == "f" then gdnum(v, 14) else R.gd_str(v)
	end
	return table.concat(o)
end
function R.gd_assert(c, msg) if not c then error("Assertion failed: " .. tostring(msg), 2) end end
-- String methods (static String receivers)
function R.gd_s_length(s) return utf8.len(s) end
function R.gd_s_to_upper(s) return string.upper(s) end
function R.gd_s_to_lower(s) return string.lower(s) end
function R.gd_s_substr(s, from, len)
	if len == nil or len < 0 then return string.sub(s, from + 1) end
	return string.sub(s, from + 1, from + len)
end
function R.gd_s_begins_with(s, p) return string.sub(s, 1, #p) == p end
function R.gd_s_ends_with(s, p) return p == "" or string.sub(s, -#p) == p end
function R.gd_s_find(s, w, from) local i = string.find(s, w, (from or 0) + 1, true) return if i then i - 1 else -1 end
function R.gd_s_contains(s, w) return string.find(s, w, 1, true) ~= nil end
function R.gd_s_to_int(s) return R.gd_int(s) end
function R.gd_s_to_float(s) return tonumber(string.match(s, "^%s*[-+]?%d*%.?%d*[eE]?[-+]?%d*")) or 0 end
function R.gd_s_is_empty(s) return s == "" end
function R.gd_s_strip_edges(s) return (string.gsub(string.gsub(s, "^%s+", ""), "%s+$", "")) end
function R.gd_s_repeat(s, n) return string.rep(s, n) end
function R.gd_s_split(s, sep)
	local o, i = {}, 1
	while true do
		local a, b = string.find(s, sep, i, true)
		if not a then o[#o + 1] = string.sub(s, i) break end
		o[#o + 1] = string.sub(s, i, a - 1)
		i = b + 1
	end
	return setmetatable(o, Arr)
end"""),
    "gd_node": (("gd_core",), r"""-- Godot node subset: tree, signals, callables, input actions, ready/process scheduling
local Node = {}
Node.__index = Node
R.GDNode = Node
local FAMILY = {Node2D = "2d", Sprite2D = "2d", Marker2D = "2d", Camera2D = "2d", Polygon2D = "2d",
	Node3D = "3d", MeshInstance3D = "3d", Marker3D = "3d", Camera3D = "3d", DirectionalLight3D = "3d", OmniLight3D = "3d",
	Control = "ui", Label = "ui", ColorRect = "ui"}
R.gd_family = FAMILY
function R.gd_initnode(o, kind)
	o.__kind = kind
	o.__children = {}
	o.name = kind
	local f = FAMILY[kind]
	if f == "2d" then
		o.position, o.rotation, o.scale, o.visible = R.V2(0, 0), 0, R.V2(1, 1), true
	elseif f == "3d" then
		o.position, o.rotation, o.scale, o.visible = R.V3(0, 0, 0), R.V3(0, 0, 0), R.V3(1, 1, 1), true
	elseif f == "ui" then
		o.visible = true
	end
	if kind == "Label" then o.text = "" end
end
function R.gd_newnode(kind)
	local o = setmetatable({}, Node)
	R.gd_initnode(o, kind)
	return o
end
local Sig = {}
Sig.__index = Sig
local Callable = {}
Callable.__index = Callable
function R.gd_signal(o, name) return setmetatable({__o = o, __n = name, __c = {}}, Sig) end
function R.gd_callable(o, m)
	if type(o[m]) ~= "function" then error("Invalid callable: method '" .. tostring(m) .. "' not found", 2) end
	return setmetatable({obj = o, method = m}, Callable)
end
function Callable.call(c, ...) return c.obj[c.method](c.obj, ...) end
function Sig.connect(s, c)
	for _, x in s.__c do
		if x.obj == c.obj and x.method == c.method then error("Signal '" .. s.__n .. "' is already connected to given callable '" .. c.method .. "'", 2) end
	end
	table.insert(s.__c, c)
	return 0
end
function Sig.disconnect(s, c)
	for i, x in s.__c do if x.obj == c.obj and x.method == c.method then table.remove(s.__c, i) return end end
	error("Attempt to disconnect a nonexistent connection from signal '" .. s.__n .. "'", 2)
end
function Sig.is_connected(s, c)
	for _, x in s.__c do if x.obj == c.obj and x.method == c.method then return true end end
	return false
end
function Sig.emit(s, ...)
	for _, c in table.clone(s.__c) do
		if not rawget(c.obj, "__freed") then c.obj[c.method](c.obj, ...) end
	end
end
function R.gd_script(name, base, signals, init)
	local C = {}
	C.__index = C
	C.__script = name
	setmetatable(C, {__index = Node})
	C.new = function()
		local o = setmetatable({}, C)
		if FAMILY[base] or base == "Node" then R.gd_initnode(o, base) end
		for _, s in signals do o[s] = R.gd_signal(o, s) end
		init(o)
		if C._init then C._init(o) end
		return o
	end
	return C
end
function R.gd_add_child(p, c)
	c.__parent = p
	table.insert(p.__children, c)
end
function Node.get_node(o, path)
	local n = o
	for part in string.gmatch(path, "[^/]+") do
		if part == ".." then n = n.__parent
		elseif part ~= "." then
			local found = nil
			for _, c in n.__children do if c.name == part then found = c break end end
			n = found
		end
		if n == nil then error("Node not found: \"" .. path .. "\" (relative to \"" .. tostring(o.name) .. "\").", 2) end
	end
	return n
end
function Node.has_node(o, path) return (pcall(Node.get_node, o, path)) end
function Node.get_parent(o) return o.__parent end
function Node.get_children(o) return R.arr(table.clone(o.__children)) end
function Node.get_child(o, i) local n = #o.__children if i < 0 then i += n end return o.__children[i + 1] end
function Node.get_child_count(o) return #o.__children end
function Node.emit_signal(o, name, ...) o[name]:emit(...) end
function Node.connect(o, name, c) return o[name]:connect(c) end
function Node.set_process(o, b) o.__proc = b end
function Node.set_physics_process(o, b) o.__phys = b end
function Node.is_processing(o) return o._process ~= nil and o.__proc ~= false end
function Node.is_physics_processing(o) return o._physics_process ~= nil and o.__phys ~= false end
local deleteq = {}
function Node.queue_free(o) if not o.__queued then o.__queued = true table.insert(deleteq, o) end end
function Node.is_queued_for_deletion(o) return o.__queued == true end
local function free(o)
	o.__freed = true
	for _, c in o.__children do free(c) end
end
function R.gd_flush()
	local q = deleteq
	deleteq = {}
	for _, o in q do
		if not o.__freed then
			local p = o.__parent
			if p then table.remove(p.__children, table.find(p.__children, o)) end
			free(o)
		end
	end
end
function R.gd_valid(o) return o ~= nil and not rawget(o, "__freed") end
function R.gd_gpos(o)
	-- translation-only global transform: refuse silently wrong answers under rotated/scaled ancestors
	local f = FAMILY[o.__kind]
	local acc = o.position
	local p = o.__parent
	while p and FAMILY[p.__kind] == f do
		local r = p.rotation
		if (f == "2d" and r ~= 0) or (f == "3d" and (r.x ~= 0 or r.y ~= 0 or r.z ~= 0)) or (f == "2d" and (p.scale.x ~= 1 or p.scale.y ~= 1))
			or (f == "3d" and (p.scale.x ~= 1 or p.scale.y ~= 1 or p.scale.z ~= 1)) then
			error("RePort: global_position under a rotated or scaled parent is not supported", 2)
		end
		acc = p.position + acc
		p = p.__parent
	end
	return acc
end
local actions = {}
R.gd_actions = actions
function R.gd_pressed(a) return actions[a] == true end
function R.gd_strength(a) return if actions[a] == true then 1.0 else 0.0 end
function R.gd_axis(neg, pos) return R.gd_strength(pos) - R.gd_strength(neg) end
function R.gd_ready(n)
	-- Godot order: children first (post-order); @onready initializers run right before the node's own _ready
	for _, c in table.clone(n.__children) do R.gd_ready(c) end
	if n.__onready then n:__onready() end
	if n._ready then n:_ready() end
end
local function collect(n, out)
	out[#out + 1] = n
	for _, c in n.__children do collect(c, out) end
	return out
end
function R.gd_frame(root, delta)
	-- one Godot main-loop iteration: physics pass, delete queue, process pass, delete queue (tree order)
	for _, n in collect(root, {}) do
		if n._physics_process and n.__phys ~= false and not n.__freed then n:_physics_process(delta) end
	end
	R.gd_flush()
	for _, n in collect(root, {}) do
		if n._process and n.__proc ~= false and not n.__freed then n:_process(delta) end
	end
	R.gd_flush()
end
function R.gd_module(C, names)
	-- a single script as a module: one default instance, ready on first use; public methods exported as functions
	local M = {class = C, new = C.new}
	local inst = nil
	function M.instance()
		if not inst then
			inst = C.new()
			R.gd_ready(inst)
		end
		return inst
	end
	for _, n in names do
		M[n] = function(...)
			local o = M.instance()
			return o[n](o, ...)
		end
	end
	return M
end"""),
    "gd_game": (("gd_node",), r"""-- Godot scene instancing for a converted project (report/godot.py): scene data + compiled scripts
local function val(v)
	if type(v) == "table" then
		if v.t == "Vector2" then return R.V2(v.v[1], v.v[2]) end
		if v.t == "Vector3" then return R.V3(v.v[1], v.v[2], v.v[3]) end
	end
	return v
end
function R.gd_game(scene, scripts, actions, fps)
	local nodes = {}
	for i, d in scene.nodes do
		local C = if d.script then scripts[d.script] else nil
		if d.script and not C then error("RePort: script " .. d.script .. " was not converted", 2) end
		local o = if C then C.new() else R.gd_newnode(d.type)
		o.__kind = d.type
		o.name = d.name
		for k, v in d.props do o[k] = val(v) end
		nodes[i] = o
		if d.parent then R.gd_add_child(nodes[d.parent], o) end
	end
	for _, c in scene.connections do
		nodes[c.from][c.signal]:connect(R.gd_callable(nodes[c.to], c.method))
	end
	local root = nodes[1]
	R.gd_ready(root)
	local G = {scene = scene, nodes = nodes, root = root, actions = actions}
	local delta = 1 / fps
	function G.set_action(name, down) R.gd_actions[name] = down end
	function G.frame() R.gd_frame(root, delta) end
	function G.step(...)
		local a = {...}
		for i, name in actions do R.gd_actions[name] = (a[i] or 0) ~= 0 end
		R.gd_frame(root, delta)
	end
	function G.global_position(i) return R.gd_gpos(nodes[i]) end
	function G.alive(i) return not nodes[i].__freed end
	-- trace accessors and host queries: public methods of the root script, called on the root node
	return setmetatable(G, {__index = function(_, k)
		local f = root[k]
		if type(f) == "function" then return function(...) return f(root, ...) end end
		return nil
	end})
end"""),
}
_clash = set(GD_HELPERS) & (set(luau_dyn.HELPERS) - set(GD_HELPERS))
assert not _clash, _clash
for _k, _v in GD_HELPERS.items():
    luau_dyn.HELPERS.setdefault(_k, _v)


# ---------------------------------------------------------------- public API ---------------------------------------
def lower(src: str, name: str):
    """(GDFront, dyn-1 statements or None). Syntax errors are fatal; unsupported features are located diagnostics."""
    front = GDFront(name)
    try:
        items = parse(src)
    except GDSyntaxError as ex:
        front.diag(ex.line, "error", f"syntax error: {ex}")
        return front, None
    return front, front.module(items)


def public_methods(front):
    return [mangle(n) for n in front.funcs if not n.startswith("_")]


def compile_gd(src: str, name: str = "main"):
    """GDScript source -> (luau | None, uir_doc | None, diagnostics). The module returns
    {class, new, instance, <public methods>} (see GD_HELPERS gd_module)."""
    front, body = lower(src, name)
    if body is None: return None, None, front.diags
    mod = {"name": name, "dialect": "dyn-1", "lang": "GDScript",
           "body": body + [N("return", values=[N("call", fn=N("var", name="R.gd_module"), helper="gd_node",
                                                     args=[N("var", name="__script"), N("table", fields=[{"value": N("str", v=m)} for m in public_methods(front)])])])],
           "exports": public_methods(front), "base": front.base, "signals": list(front.signals), "actions": front.actions}
    doc = uir.new({"lang": "GDScript", "module": name})
    doc["code"]["modules"].append(mod)
    doc["diagnostics"] = front.diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("frontend produced invalid UIR: " + "; ".join(errs[:5]))
    if any(d["level"] == "error" for d in front.diags): return None, doc, front.diags
    return luau_dyn.emit_module(mod, None), doc, front.diags


def data_to_dyn(v):
    """JSON-like data -> dyn-1 table constructor (scene data embedded in the generated module)."""
    if v is None: return N("nil")
    if isinstance(v, bool): return N("bool", v=v)
    if isinstance(v, (int, float)): return N("num", v=v)
    if isinstance(v, str): return N("str", v=v)
    if isinstance(v, list): return N("table", fields=[{"value": data_to_dyn(x)} for x in v])
    return N("table", fields=[{"key": N("str", v=str(k)), "value": data_to_dyn(x)} for k, x in v.items()])
