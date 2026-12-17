"""Python frontend (V5 §9): CPython's own `ast` -> UIR dyn-1 -> Luau.

The subset is documented in docs/LANGUAGE_SUBSETS.md (Python section). Everything outside it is a diagnostic with a
line number, never a silent approximation. Semantics handled explicitly:
  indexing    list/str subscripts go through R.getitem/R.setitem: 0-based, negative indices, IndexError/KeyError
  division    `/` true division, `//` floor (math.floor(a/b)), `%` floor-mod (Luau's % already floors), `**` -> ^
  None        nil; a None stored in a list or dict is a warning (Luau tables drop nils)
  booleans    `and`/`or` return operands with Python truthiness (R.and_/R.or_); conditions use R.truthy unless the
              expression is statically boolean
  identity    `is` -> rawequal; `==` on non-literals is structural (R.eq)
  order       evaluation order of operands and arguments is left to right in both languages
  ints        Luau numbers are doubles: integers are exact below 2^53; int vs float is not tracked (3.0 prints as 3)"""
import ast
from . import uir

BUILTINS = {"print", "len", "range", "int", "float", "str", "abs", "min", "max", "sum", "round", "isinstance",
            "enumerate", "list", "bool", "dict", "repr"}
MATH_FUNCS = {"floor", "ceil", "sqrt", "sin", "cos", "tan", "atan2", "atan", "exp", "log", "fabs", "fmod", "hypot"}
MATH_CONSTS = {"pi": "math.pi", "inf": "math.huge", "tau": "(2 * math.pi)", "e": "math.exp(1)"}
BOOL_CALLS = {"isinstance", "bool"}
CMP = {ast.Eq: "==", ast.NotEq: "~=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Is: "is",
       ast.IsNot: "is_not", ast.In: "in", ast.NotIn: "not_in"}
BINOP = {ast.Sub: "-", ast.Div: "/", ast.Pow: "^", ast.Mod: "%", ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "~",
         ast.LShift: "<<", ast.RShift: ">>"}


class Unsupported(Exception):
    pass


def N(k, **kw): return {"k": k, **kw}


class PyFront:
    def __init__(self):
        self.diags, self.classes, self.modules = [], set(), {}
        self.globals_ = set()

    def diag(self, node, level, msg):
        self.diags.append({"level": level, "line": getattr(node, "lineno", 0), "msg": msg})

    def err(self, node, msg):
        self.diag(node, "error", msg); raise Unsupported(msg)

    # ---------- module ----------
    def module(self, tree: ast.Module, name: str) -> dict:
        names = []
        for s in tree.body:
            if isinstance(s, ast.ClassDef): self.classes.add(s.name)
        for s in tree.body:
            for n in self.assigned_names([s]):
                if n not in names: names.append(n)
        self.globals_ = set(names)
        body = [N("local", names=names)] if names else []
        for s in tree.body:
            if isinstance(s, (ast.Import, ast.ImportFrom)): self.imp(s); continue
            if isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str): continue  # docstring
            if isinstance(s, ast.If) and self.is_main_guard(s): self.diag(s, "info", "`if __name__ == '__main__'` block skipped"); continue
            body += self.stmt_safe(s, top=True)
        return {"name": name, "dialect": "dyn-1", "lang": "Python", "body": body, "exports": [n for n in names if not n.startswith("_")]}

    def is_main_guard(self, s):
        t = s.test
        return isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == "__name__"

    def imp(self, s):
        if isinstance(s, ast.Import):
            for a in s.names:
                if a.name != "math": self.diag(s, "error", f"import {a.name}: only `math` maps to Luau (write your own module code instead)")
                else: self.modules[a.asname or a.name] = "math"
        else:
            self.diag(s, "error", f"from {s.module} import ...: not supported (use `import math`)")

    def assigned_names(self, stmts, include_defs=True):
        """Names a Python scope binds (assignment targets, for targets, defs, classes), excluding nested scopes."""
        out = []
        def tgt(t):
            if isinstance(t, ast.Name): out.append(t.id)
            elif isinstance(t, (ast.Tuple, ast.List)):
                for e in t.elts: tgt(e)
        for s in stmts:
            for node in self.walk_scope(s):
                if isinstance(node, ast.Assign):
                    for t in node.targets: tgt(t)
                elif isinstance(node, (ast.AugAssign, ast.AnnAssign)): tgt(node.target)
                elif isinstance(node, ast.For): tgt(node.target)
                elif isinstance(node, (ast.FunctionDef, ast.ClassDef)) and include_defs: out.append(node.name)
                elif isinstance(node, ast.ExceptHandler) and node.name: out.append(node.name)
        seen = []
        for n in out:
            if n not in seen: seen.append(n)
        return seen

    def walk_scope(self, s):
        """ast.walk that does not descend into nested function/class/lambda/comprehension scopes."""
        stack = [s]
        while stack:
            n = stack.pop(); yield n
            if n is not s and isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Lambda, ast.ListComp)): continue
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n is s: continue
            stack.extend(reversed(list(ast.iter_child_nodes(n))))

    def stmt_safe(self, s, top=False):
        try:
            return self.stmt(s, top)
        except Unsupported:
            return []

    def body(self, stmts):
        out = []
        for s in stmts: out += self.stmt_safe(s)
        return out

    # ---------- statements ----------
    def stmt(self, s, top=False):
        L = getattr(s, "lineno", 0)
        if isinstance(s, ast.FunctionDef): return [self.funcdef(s, top=top)]
        if isinstance(s, ast.ClassDef): return self.classdef(s)
        if isinstance(s, ast.Return):
            if s.value is None: return [N("return", values=[], line=L)]
            if isinstance(s.value, ast.Tuple): return [N("return", values=[self.tuple_value(s.value)], line=L)]
            return [N("return", values=[self.expr(s.value)], line=L)]
        if isinstance(s, (ast.Assign, ast.AnnAssign)):
            targets = s.targets if isinstance(s, ast.Assign) else [s.target]
            if s.value is None: return []
            if len(targets) != 1: self.err(s, "chained assignment a = b = c is not supported")
            return self.assign(targets[0], s.value, L)
        if isinstance(s, ast.AugAssign):
            op = type(s.op)
            if isinstance(s.target, ast.Name) and op in (ast.Add, ast.Sub, ast.Mult) and self.numeric_hint(s.value):
                return [N("assign", targets=[N("var", name=s.target.id)], values=[self.expr(s.value)], op={ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[op], line=L)]
            fake = ast.BinOp(left=self.load(s.target), op=s.op, right=s.value); ast.copy_location(fake, s)
            return self.assign(s.target, fake, L)
        if isinstance(s, ast.Expr): return [N("expr", e=self.expr(s.value, stmt=True), line=L)]
        if isinstance(s, ast.Pass): return []
        if isinstance(s, ast.Break): return [N("break", line=L)]
        if isinstance(s, ast.Continue): return [N("continue", line=L)]
        if isinstance(s, ast.If):
            return [N("if", cond=self.cond(s.test), then=self.body(s.body), **({"else": self.body(s.orelse)} if s.orelse else {}), line=L)]
        if isinstance(s, ast.While):
            if s.orelse: self.err(s, "while ... else is not supported")
            return [N("while", cond=self.cond(s.test), body=self.body(s.body), line=L)]
        if isinstance(s, ast.For): return [self.for_(s)]
        if isinstance(s, (ast.Global, ast.Nonlocal)): return []
        if isinstance(s, ast.Raise):
            return [N("raise", e=self.exc_message(s.exc), line=L)]
        if isinstance(s, ast.Try):
            if s.orelse: self.err(s, "try ... else is not supported")
            hs = []
            for h in s.handlers:
                if h.type is not None and not (isinstance(h.type, ast.Name) and h.type.id == "Exception"):
                    self.err(h, "only `except:` / `except Exception` are supported (exception types are not matched)")
                hs.append({"name": h.name, "body": self.body(h.body)})
            if len(hs) > 1: self.err(s, "one except clause at most")
            return [N("try", body=self.body(s.body), handlers=hs, final=self.body(s.finalbody), line=L)]
        if isinstance(s, (ast.Import, ast.ImportFrom)): self.imp(s); return []
        if isinstance(s, ast.Assert):
            msg = self.expr(s.msg) if s.msg else N("str", v="AssertionError")
            return [N("if", cond=N("not", e=self.cond(s.test)), then=[N("raise", e=msg)], line=L)]
        self.err(s, f"statement {type(s).__name__} is not supported")

    def exc_message(self, exc):
        if exc is None: self.err(exc, "bare `raise` is not supported")
        if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name):
            arg = self.expr(exc.args[0]) if exc.args else N("str", v="")
            return N("bin", op="..", l=N("str", v=exc.func.id + ": "), r=self.call_builtin("str", [arg]))
        return self.expr(exc)

    def assign(self, target, value, L):
        if isinstance(target, ast.Name):
            return [N("assign", targets=[N("var", name=target.id)], values=[self.expr(value)], line=L)]
        if isinstance(target, ast.Subscript):
            if isinstance(target.slice, ast.Slice): self.err(target, "slice assignment is not supported")
            return [N("setitem", obj=self.expr(target.value), idx=self.expr(target.slice), value=self.expr(value), line=L)]
        if isinstance(target, ast.Attribute):
            return [N("assign", targets=[N("attr", obj=self.expr(target.value), name=target.attr)], values=[self.expr(value)], line=L)]
        if isinstance(target, (ast.Tuple, ast.List)):
            if not all(isinstance(e, ast.Name) for e in target.elts): self.err(target, "only names may be unpacked into")
            names = [N("var", name=e.id) for e in target.elts]
            if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(names):
                return [N("assign", targets=names, values=[self.expr(v) for v in value.elts], line=L)]  # a, b = b, a
            tmp = "__unpack"
            out = [N("local", names=[tmp], values=[self.expr(value)], line=L)]
            out.append(N("assign", targets=names, values=[N("index", obj=N("var", name=tmp), idx=N("num", v=i + 1)) for i in range(len(names))], line=L))
            return out
        self.err(target, f"cannot assign to {type(target).__name__}")

    def load(self, t):
        n = {ast.Name: lambda: ast.Name(id=t.id, ctx=ast.Load()),
             ast.Attribute: lambda: ast.Attribute(value=t.value, attr=t.attr, ctx=ast.Load()),
             ast.Subscript: lambda: ast.Subscript(value=t.value, slice=t.slice, ctx=ast.Load())}[type(t)]()
        return ast.copy_location(n, t)

    def funcdef(self, s, top=False, method_of=None):
        if s.decorator_list:
            if method_of and all(isinstance(d, ast.Name) and d.id == "staticmethod" for d in s.decorator_list): pass
            else: self.err(s, "decorators are not supported")
        a = s.args
        if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs: self.err(s, "*args/**kwargs/keyword-only parameters are not supported")
        params = [p.arg for p in a.args]
        prologue = []
        for p, d in zip(params[len(params) - len(a.defaults):], a.defaults):
            prologue.append(N("if", cond=N("bin", op="==", l=N("var", name=p), r=N("nil")),
                              then=[N("assign", targets=[N("var", name=p)], values=[self.expr(d)])]))
        declared = set()
        for node in ast.walk(s):
            if isinstance(node, (ast.Global, ast.Nonlocal)): declared.update(node.names)
        locs = [n for n in self.assigned_names(s.body) if n not in declared and n not in params]
        body = ([N("local", names=locs)] if locs else []) + prologue + self.body(s.body)
        return N("func", name=s.name, params=params, body=body, local=False, method_of=method_of, line=s.lineno)

    def classdef(self, s):
        if s.decorator_list or s.keywords: self.err(s, "class decorators/keywords are not supported")
        if len(s.bases) > 1: self.err(s, "multiple inheritance is not supported")
        bases = []
        if s.bases:
            b = s.bases[0]
            if not (isinstance(b, ast.Name) and b.id in self.classes): self.err(s, "a base class must be a class defined in the same module")
            bases = [N("var", name=b.id)]
        methods = []; self.cur_class = s.name
        for item in s.body:
            if isinstance(item, ast.FunctionDef): methods.append(self.funcdef(item, method_of=s.name))
            elif isinstance(item, (ast.Assign, ast.AnnAssign)) and isinstance(getattr(item, "targets", [getattr(item, "target", None)])[0], ast.Name):
                t = item.targets[0] if isinstance(item, ast.Assign) else item.target
                if item.value is not None:
                    methods.append(N("assign", targets=[N("attr", obj=N("var", name=s.name), name=t.id)], values=[self.expr(item.value)], line=item.lineno))
            elif isinstance(item, ast.Pass) or (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant)): pass
            else: self.err(item, f"class body statement {type(item).__name__} is not supported")
        return [N("class", name=s.name, bases=bases, fields=[], methods=methods, line=s.lineno)]

    def for_(self, s):
        if s.orelse: self.err(s, "for ... else is not supported")
        it, tgt, L = s.iter, s.target, s.lineno
        body = self.body(s.body)
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range" and isinstance(tgt, ast.Name):
            args = it.args
            if not 1 <= len(args) <= 3 or it.keywords: self.err(it, "range() takes 1 to 3 positional arguments")
            start, stop = (N("num", v=0), self.expr(args[0])) if len(args) == 1 else (self.expr(args[0]), self.expr(args[1]))
            step = None
            if len(args) == 3:
                sv = self.const_int(args[2])
                if sv is None:  # non-literal step: iterate a materialized range
                    return N("for_in", vars=[tgt.id], iter=N("iter_list", e=self.call_builtin("range", [self.expr(a) for a in args])), body=body, line=L)
                if sv == 0: self.err(it, "range() step must not be zero")
                step = N("num", v=sv)
            return N("for_range", var=tgt.id, start=start, stop=stop, step=step, body=body, inclusive=False, line=L)
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "enumerate":
            if not (isinstance(tgt, ast.Tuple) and len(tgt.elts) == 2 and all(isinstance(e, ast.Name) for e in tgt.elts)):
                self.err(s, "enumerate() needs `for i, v in ...`")
            start = self.expr(it.args[1]) if len(it.args) > 1 else N("num", v=0)
            return N("for_in", vars=[e.id for e in tgt.elts], iter=N("iter_enumerate", e=self.expr(it.args[0]), start=start), body=body, line=L)
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and it.func.attr == "items" and not it.args:
            self.diag(s, "warning", "dict iteration order is insertion order in Python but unspecified in Luau (pairs)")
            if not (isinstance(tgt, ast.Tuple) and len(tgt.elts) == 2): self.err(s, "items() needs `for k, v in ...`")
            return N("for_in", vars=[e.id for e in tgt.elts], iter=N("iter_pairs", e=self.expr(it.func.value)), body=body, line=L)
        if isinstance(tgt, ast.Name):
            return N("for_in", vars=[tgt.id], iter=N("iter_list", e=self.expr(it)), body=body, line=L)
        if isinstance(tgt, ast.Tuple) and all(isinstance(e, ast.Name) for e in tgt.elts):
            return N("for_in", vars=[e.id for e in tgt.elts], iter=N("iter_unpack", e=self.expr(it)), body=body, line=L)
        self.err(s, "unsupported for-loop target")

    def const_int(self, e):
        if isinstance(e, ast.Constant) and type(e.value) is int: return e.value
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub) and isinstance(e.operand, ast.Constant) and type(e.operand.value) is int:
            return -e.operand.value
        return None

    # ---------- expressions ----------
    def is_bool(self, e):
        if isinstance(e, ast.Compare): return True
        if isinstance(e, ast.Constant) and isinstance(e.value, bool): return True
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not): return True
        if isinstance(e, ast.BoolOp): return all(self.is_bool(v) for v in e.values)
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in BOOL_CALLS: return True
        return False

    def numeric_hint(self, e):
        if isinstance(e, ast.Constant): return type(e.value) in (int, float)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub): return self.numeric_hint(e.operand)
        if isinstance(e, ast.BinOp) and not isinstance(e.op, (ast.Add, ast.Mult)): return True  # -, /, //, %, ** are numeric-only
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ("len", "int", "abs", "round", "float"): return True
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and isinstance(e.func.value, ast.Name) and self.modules.get(e.func.value.id) == "math": return True
        if isinstance(e, ast.BinOp): return self.numeric_hint(e.left) or self.numeric_hint(e.right)
        return False

    def cond(self, e):
        x = self.expr(e)
        return x if self.is_bool(e) else self.call_builtin("truthy", [x])

    def tuple_value(self, e):
        return N("list", items=[self.expr(x) for x in e.elts])

    def expr(self, e, stmt=False):
        L = getattr(e, "lineno", 0)
        if isinstance(e, ast.Constant):
            v = e.value
            if v is None: return N("nil")
            if isinstance(v, bool): return N("bool", v=v)
            if isinstance(v, int):
                if abs(v) >= 2 ** 53: self.diag(e, "warning", f"integer {v} is not exact in Luau (doubles)")
                return N("num", v=v)
            if isinstance(v, float): return N("num", v=repr(v) if v == v and v not in (float("inf"), float("-inf")) else ("math.huge" if v > 0 else "-math.huge"))
            if isinstance(v, str): return N("str", v=v)
            self.err(e, f"constant of type {type(v).__name__} is not supported")
        if isinstance(e, ast.Name):
            if e.id == "None": return N("nil")
            return N("var", name=e.id)
        if isinstance(e, (ast.List, ast.Tuple)):
            for x in e.elts:
                if isinstance(x, ast.Constant) and x.value is None: self.diag(x, "warning", "None inside a list leaves a hole in a Luau table (length and iteration change)")
            return N("list", items=[self.expr(x) for x in e.elts])
        if isinstance(e, ast.Dict):
            if any(k is None for k in e.keys): self.err(e, "**dict unpacking is not supported")
            return N("dict", keys=[self.expr(k) for k in e.keys], values=[self.expr(v) for v in e.values])
        if isinstance(e, ast.Subscript):
            if isinstance(e.slice, ast.Slice):
                if e.slice.step is not None: self.err(e, "slice steps are not supported")
                return N("slice", obj=self.expr(e.value), **({"lo": self.expr(e.slice.lower)} if e.slice.lower else {}),
                         **({"hi": self.expr(e.slice.upper)} if e.slice.upper else {}))
            return N("index", obj=self.expr(e.value), idx=self.expr(e.slice), mode="py")
        if isinstance(e, ast.Attribute):
            if isinstance(e.value, ast.Name) and self.modules.get(e.value.id) == "math":
                if e.attr in MATH_CONSTS: return N("num", v=MATH_CONSTS[e.attr])
                self.err(e, f"math.{e.attr} is not mapped")
            return N("attr", obj=self.expr(e.value), name=e.attr)
        if isinstance(e, ast.BinOp): return self.binop(e)
        if isinstance(e, ast.UnaryOp):
            if isinstance(e.op, ast.Not): return N("not", e=self.cond(e.operand))
            if isinstance(e.op, ast.USub): return N("un", op="-", e=self.expr(e.operand))
            if isinstance(e.op, ast.UAdd): return self.expr(e.operand)
            if isinstance(e.op, ast.Invert):
                self.diag(e, "warning", "~x uses bit32 (32-bit unsigned) in Luau; Python ints are unbounded and signed")
                return N("un", op="~", e=self.expr(e.operand))
        if isinstance(e, ast.BoolOp):
            k = "and" if isinstance(e.op, ast.And) else "or"
            vals = e.values; acc = None
            plain = all(self.is_bool(v) for v in vals)
            for v in vals:
                x = self.expr(v)
                acc = x if acc is None else N(k if plain else "py" + k, l=acc, r=x)
            return acc
        if isinstance(e, ast.Compare): return self.compare(e)
        if isinstance(e, ast.IfExp): return N("cond", cond=self.cond(e.test), a=self.expr(e.body), b=self.expr(e.orelse))
        if isinstance(e, ast.Call): return self.call(e)
        if isinstance(e, ast.JoinedStr): return self.fstring(e)
        if isinstance(e, ast.ListComp): return self.listcomp(e)
        if isinstance(e, ast.Lambda):
            a = e.args
            if a.vararg or a.kwarg or a.defaults or a.kwonlyargs: self.err(e, "lambda with defaults/varargs is not supported")
            return N("lambda", params=[p.arg for p in a.args], body=[N("return", values=[self.expr(e.body)])])
        self.err(e, f"expression {type(e).__name__} is not supported")

    def binop(self, e):
        op = type(e.op); l, r = e.left, e.right
        if op is ast.Add:
            if self.is_str(l) or self.is_str(r): return N("bin", op="..", l=self.expr(l), r=self.expr(r))
            if self.numeric_hint(l) or self.numeric_hint(r): return N("bin", op="+", l=self.expr(l), r=self.expr(r))
            return N("call", fn=N("var", name="R.add"), args=[self.expr(l), self.expr(r)], helper="add")
        if op is ast.Mult:
            for side in (l, r):
                if isinstance(side, ast.Constant) and type(side.value) is int and abs(side.value) >= 2 ** 21:
                    self.diag(e, "warning", f"multiplying by {side.value}: products above 2^53 lose precision in Luau (Python ints are unbounded)")
            if self.numeric_hint(l) and self.numeric_hint(r): return N("bin", op="*", l=self.expr(l), r=self.expr(r))
            return N("call", fn=N("var", name="R.mul"), args=[self.expr(l), self.expr(r)], helper="mul")
        if op is ast.FloorDiv: return N("call", fn=N("var", name="math.floor"), args=[N("bin", op="/", l=self.expr(l), r=self.expr(r))])
        if op is ast.Mod and self.is_str(l): self.err(e, "%-formatting is not supported (use an f-string)")
        if op in (ast.BitAnd, ast.BitOr, ast.BitXor, ast.LShift, ast.RShift):
            self.diag(e, "warning", "bit operations use bit32 in Luau: exact only for 0 <= values < 2^32")
        if op in BINOP: return N("bin", op=BINOP[op], l=self.expr(l), r=self.expr(r))
        self.err(e, f"operator {op.__name__} is not supported")

    def is_str(self, e):
        return (isinstance(e, ast.Constant) and isinstance(e.value, str)) or isinstance(e, ast.JoinedStr) or \
               (isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ("str", "repr"))

    def compare(self, e):
        parts, left = [], e.left
        for op, right in zip(e.ops, e.comparators):
            if len(e.ops) > 1 and not isinstance(right, (ast.Name, ast.Constant)) and right is not e.comparators[-1]:
                self.err(e, "chained comparison with a non-trivial middle operand is not supported")
            o = CMP[type(op)]
            lx, rx = self.expr(left), self.expr(right)
            if o in ("==", "~=") and not (self.simple_literal(left) or self.simple_literal(right)):
                x = N("call", fn=N("var", name="R.eq"), args=[lx, rx], helper="eq")
                parts.append(x if o == "==" else N("not", e=x))
            elif o in ("is", "is_not") and (self.is_none(left) or self.is_none(right)):
                parts.append(N("bin", op="==" if o == "is" else "~=", l=lx, r=rx))
            else:
                parts.append(N("bin", op=o, l=lx, r=rx))
            left = right
        acc = parts[0]
        for p in parts[1:]: acc = N("and", l=acc, r=p)
        return acc

    def is_none(self, e): return isinstance(e, ast.Constant) and e.value is None

    def simple_literal(self, e):
        return (isinstance(e, ast.Constant) and not isinstance(e.value, str) or isinstance(e, ast.Constant) and isinstance(e.value, str)) or \
               (isinstance(e, ast.UnaryOp) and isinstance(e.operand, ast.Constant))

    def fstring(self, e):
        parts = []
        for v in e.values:
            if isinstance(v, ast.Constant): parts.append(N("str", v=v.value)); continue
            x = self.expr(v.value)
            if v.conversion not in (-1, None): self.err(v, "f-string conversions (!r, !s) are not supported")
            spec = v.format_spec
            if spec is None: parts.append(self.call_builtin("str", [x])); continue
            if not (len(spec.values) == 1 and isinstance(spec.values[0], ast.Constant)): self.err(v, "nested f-string format specs are not supported")
            s = spec.values[0].value
            import re
            m = re.fullmatch(r"(\d*)(\.\d+)?([dfx])", s)
            if not m: self.err(v, f"format spec {s!r} is not supported (supported: [width][.prec] with d, f or x)")
            parts.append(N("call", fn=N("var", name="string.format"), args=[N("str", v="%" + s), x]))
        if not parts: return N("str", v="")
        acc = parts[0]
        for p in parts[1:]: acc = N("bin", op="..", l=acc, r=p)
        return acc

    def listcomp(self, e):
        if len(e.generators) != 1: self.err(e, "nested comprehensions are not supported")
        g = e.generators[0]
        if g.is_async or len(g.ifs) > 1: self.err(e, "only one `if` per comprehension")
        loop = ast.For(target=g.target, iter=g.iter, body=[], orelse=[]); ast.copy_location(loop, e)
        acc = "__acc"
        push = N("expr", e=N("mcall", obj=N("var", name=acc), name="append", args=[self.expr(e.elt)]))
        inner = [N("if", cond=self.cond(g.ifs[0]), then=[push])] if g.ifs else [push]
        f = self.for_(loop); f["body"] = inner
        body = [N("local", names=[acc], values=[N("list", items=[])]), f, N("return", values=[N("var", name=acc)])]
        return N("call", fn=N("lambda", params=[], body=body), args=[])

    def call_builtin(self, name, args):
        return N("call", fn=N("var", name="R." + name), args=args, helper=name)

    def call(self, e):
        f = e.func
        kw = {k.arg: k.value for k in e.keywords}
        if None in kw: self.err(e, "**kwargs at call sites is not supported")
        if isinstance(f, ast.Name):
            n = f.id
            if n in self.classes:
                if kw: self.err(e, "keyword arguments are not supported")
                return N("call", fn=N("attr", obj=N("var", name=n), name="new"), args=[self.expr(a) for a in e.args])
            if n in BUILTINS and n not in self.globals_:
                if kw and not (n == "print" and set(kw) <= {"sep", "end"}): self.err(e, f"keyword arguments to {n}() are not supported")
                if n == "print" and kw: self.err(e, "print(sep=..., end=...) is not supported")
                args = [self.expr(a) for a in e.args]
                if n == "range": return self.call_builtin("range", args)
                if n == "float": return N("call", fn=N("var", name="tonumber"), args=args)
                if n == "abs": return N("call", fn=N("var", name="math.abs"), args=args)
                if n == "bool": return self.call_builtin("truthy", args)
                if n == "list": return self.call_builtin("tolist", args) if args else N("list", items=[])
                if n == "dict":
                    if args: self.err(e, "dict(x) is not supported; use a literal")
                    return N("dict", keys=[], values=[])
                if n == "enumerate": return self.call_builtin("enumerate", args)
                if n in ("min", "max", "sum"): return N("call", fn=N("var", name="R." + n), args=args, helper="minmax")
                if n == "round": return N("call", fn=N("var", name="R.round"), args=args, helper="pyround")
                if n == "repr": return N("call", fn=N("var", name="R.repr"), args=args, helper="str")
                return self.call_builtin(n, args)
            if kw: self.err(e, "keyword arguments are not supported")
            return N("call", fn=N("var", name=n), args=[self.expr(a) for a in e.args])
        if isinstance(f, ast.Attribute):
            obj = f.value
            if isinstance(obj, ast.Name) and self.modules.get(obj.id) == "math":
                if f.attr not in MATH_FUNCS: self.err(e, f"math.{f.attr} is not mapped")
                name = {"fabs": "abs", "fmod": "fmod"}.get(f.attr, f.attr)
                if f.attr == "hypot":
                    a, b = (self.expr(x) for x in e.args)
                    return N("call", fn=N("var", name="math.sqrt"), args=[N("bin", op="+", l=N("bin", op="*", l=a, r=a), r=N("bin", op="*", l=b, r=b))])
                if f.attr == "fmod": return N("call", fn=N("var", name="math.fmod"), args=[self.expr(x) for x in e.args])
                return N("call", fn=N("var", name="math." + name), args=[self.expr(x) for x in e.args])
            if isinstance(obj, ast.Call) and isinstance(obj.func, ast.Name) and obj.func.id == "super" and not obj.args:
                self.err(e, "super() is not supported; call Base.method(self, ...) explicitly")
            if isinstance(obj, ast.Name) and obj.id in self.classes:  # Base.method(self, ...)
                return N("call", fn=N("attr", obj=N("var", name=obj.id), name=f.attr), args=[self.expr(a) for a in e.args])
            if f.attr == "sort":
                key = self.expr(kw["key"]) if "key" in kw else N("nil")
                rev = self.expr(kw["reverse"]) if "reverse" in kw else N("nil")
                self.diag(e, "warning", "list.sort is not stable in Luau (table.sort); equal keys may reorder")
                return N("mcall", obj=self.expr(obj), name="sort", args=[key, rev])
            if f.attr == "join" and self.is_str(obj):
                return N("call", fn=N("var", name="R.join"), args=[self.expr(obj), self.expr(e.args[0])], helper="str_methods")
            if f.attr in ("split", "startswith", "endswith"):
                return N("call", fn=N("var", name="R." + f.attr), args=[self.expr(obj)] + [self.expr(a) for a in e.args], helper="str_methods")
            if f.attr in ("upper", "lower"):
                return N("call", fn=N("var", name="string." + f.attr), args=[self.expr(obj)])
            if kw: self.err(e, "keyword arguments are not supported")
            return N("mcall", obj=self.expr(obj), name=f.attr, args=[self.expr(a) for a in e.args])
        if kw: self.err(e, "keyword arguments are not supported")
        return N("call", fn=self.expr(f), args=[self.expr(a) for a in e.args])


def compile_python(src: str, name: str = "main"):
    """Returns (luau_source_or_None, uir_document, diagnostics). None when any error diagnostic was raised."""
    from . import luau_dyn
    front = PyFront()
    try:
        tree = ast.parse(src)
    except SyntaxError as ex:
        return None, None, [{"level": "error", "line": ex.lineno or 0, "msg": f"syntax error: {ex.msg}"}]
    mod = front.module(tree, name)
    doc = uir.new({"lang": "Python", "module": name})
    doc["code"]["modules"].append(mod)
    doc["diagnostics"] = front.diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("frontend produced invalid UIR: " + "; ".join(errs[:5]))
    if any(d["level"] == "error" for d in front.diags): return None, doc, front.diags
    return luau_dyn.emit_module(mod, mod["exports"]), doc, front.diags
