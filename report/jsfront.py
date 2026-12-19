"""JavaScript and TypeScript frontends (V5 §10-11): TypeScript compiler API -> UIR dyn-1 -> Luau.

Both languages are parsed by the official TypeScript compiler (tools/typescript, run by tools/node through
report/js_ast.js, which never executes the source). The checker's types decide `+`, truthiness, indexing and method
dispatch when they can be trusted (zero checker diagnostics); otherwise every such operation goes through a runtime
helper with JS semantics. The subset is documented in docs/subsets/javascript.md and docs/subsets/typescript.md;
everything outside it is an error with a line number.

Calling convention: every JS callable becomes a Luau function whose first parameter is `this` (arrow functions take a
dummy first parameter and see the enclosing `this` lexically). `f(x)` -> `f(nil, x)`, `o.m(x)` -> `o:m(x)`. Exported
functions are wrapped so the host calls `Game.step(l, r, j)` without a receiver."""
import json, re, subprocess
from pathlib import Path
from . import core, uir, luau_dyn

TS_DIR = core.TOOLS_ROOT / "typescript" / "node_modules" / "typescript"
AST_JS = Path(__file__).with_name("js_ast.js")


def N(k, **kw): return {"k": k, **kw}


class Unsupported(Exception):
    pass


# names Luau code relies on (helper table, builtins used inline): user bindings with these names are renamed
RESERVED = {"R", "math", "string", "table", "bit32", "type", "typeof", "tostring", "tonumber", "setmetatable",
            "getmetatable", "error", "pcall", "print", "select", "ipairs", "pairs", "rawget", "rawset", "rawequal", "next",
            "buffer", "utf8", "os", "debug", "coroutine", "require", "game", "workspace", "script", "unpack", "task",
            "assert", "xpcall", "newproxy", "vector", "Enum", "Instance", "self"}
FORBIDDEN = {
    **{n: "DOM/browser API: not available in Roblox (port the rendering/input to the host script)" for n in (
        "document", "window", "navigator", "localStorage", "sessionStorage", "XMLHttpRequest", "fetch", "alert",
        "confirm", "prompt", "requestAnimationFrame", "cancelAnimationFrame", "performance", "Image", "Audio",
        "location", "history", "screen", "addEventListener", "WebSocket", "Worker")},
    **{n: "timer API: no deterministic shim (drive time from step() frames instead)" for n in (
        "setTimeout", "setInterval", "clearTimeout", "clearInterval", "queueMicrotask", "setImmediate")},
    **{n: "Node.js API: not available in Roblox (single-file modules only)" for n in (
        "require", "module", "exports", "process", "Buffer", "__dirname", "__filename", "global")},
    "globalThis": "globalThis is not supported", "eval": "eval is never supported", "Function": "Function() is never supported",
    "arguments": "`arguments` is not supported (use rest parameters)",
    "Promise": "Promises/async have no deterministic layer in this subset", "Symbol": "Symbol is not supported",
    "Proxy": "Proxy is not supported", "Reflect": "Reflect is not supported", "WeakMap": "WeakMap is not supported",
    "WeakSet": "WeakSet is not supported", "WeakRef": "WeakRef is not supported",
    "Date": "Date is wall-clock time (non-deterministic): drive time from step() frames", "Intl": "Intl is not supported",
    "RegExp": "regular expressions are not supported", "JSON": "JSON is not supported in this subset",
    "BigInt": "BigInt is not supported", "Atomics": "Atomics is not supported", "SharedArrayBuffer": "not supported",
    "ArrayBuffer": "typed arrays are not supported", "DataView": "typed arrays are not supported",
    **{n: "typed arrays are not supported (use plain arrays)" for n in (
        "Uint8Array", "Int8Array", "Uint16Array", "Int16Array", "Uint32Array", "Int32Array", "Float32Array",
        "Float64Array", "Uint8ClampedArray")},
}
STR_METHODS = {"charAt", "charCodeAt", "at", "indexOf", "lastIndexOf", "includes", "startsWith", "endsWith", "slice",
               "substring", "toUpperCase", "toLowerCase", "trim", "trimStart", "trimEnd", "split", "repeat", "padStart",
               "padEnd", "concat", "replace", "replaceAll", "toString"}
ARR_METHODS = {"push", "pop", "shift", "unshift", "slice", "splice", "indexOf", "lastIndexOf", "includes", "join",
               "reverse", "concat", "map", "filter", "forEach", "reduce", "some", "every", "find", "findIndex", "fill",
               "sort", "at", "keys", "entries", "toString"}
MAP_METHODS = {"get", "set", "has", "delete", "clear", "forEach", "keys", "values", "entries"}
SET_METHODS = {"add", "has", "delete", "clear", "forEach", "keys", "values", "entries"}
NUM_METHODS = {"toFixed", "toString"}
MATH_FUNCS = {"floor": "math.floor", "ceil": "math.ceil", "abs": "math.abs", "sqrt": "math.sqrt", "sin": "math.sin",
              "cos": "math.cos", "tan": "math.tan", "atan": "math.atan", "atan2": "math.atan2", "asin": "math.asin",
              "acos": "math.acos", "exp": "math.exp", "log": "math.log"}
MATH_HELPERS = {"round": "js_round", "trunc": "js_trunc", "sign": "js_sign", "min": "js_min", "max": "js_max",
                "imul": "js_imul", "hypot": "js_hypot"}
MATH_CONSTS = {"PI": "math.pi", "E": "math.exp(1)", "SQRT2": "math.sqrt(2)", "LN2": "math.log(2)", "LN10": "math.log(10)",
               "LOG2E": "(1 / math.log(2))", "LOG10E": "(1 / math.log(10))", "SQRT1_2": "math.sqrt(0.5)"}
NUM_CONSTS = {"MAX_SAFE_INTEGER": 9007199254740991, "MIN_SAFE_INTEGER": -9007199254740991, "EPSILON": "2.220446049250313e-16",
              "MAX_VALUE": "1.7976931348623157e308", "MIN_VALUE": "5e-324", "POSITIVE_INFINITY": "math.huge",
              "NEGATIVE_INFINITY": "-math.huge", "NaN": "(0/0)"}
CMP = {"LessThanToken": "<", "LessThanEqualsToken": "<=", "GreaterThanToken": ">", "GreaterThanEqualsToken": ">=",
       "EqualsEqualsEqualsToken": "==", "ExclamationEqualsEqualsToken": "~="}
ARITH = {"MinusToken": "-", "AsteriskToken": "*", "SlashToken": "/", "AsteriskAsteriskToken": "^"}
BITS = {"AmpersandToken": "js_band", "BarToken": "js_bor", "CaretToken": "js_bxor", "LessThanLessThanToken": "js_shl",
        "GreaterThanGreaterThanToken": "js_sar", "GreaterThanGreaterThanGreaterThanToken": "js_shr"}
ASSIGN_OPS = {"EqualsToken": None, "PlusEqualsToken": "PlusToken", "MinusEqualsToken": "MinusToken",
              "AsteriskEqualsToken": "AsteriskToken", "SlashEqualsToken": "SlashToken", "PercentEqualsToken": "PercentToken",
              "AsteriskAsteriskEqualsToken": "AsteriskAsteriskToken", "AmpersandEqualsToken": "AmpersandToken",
              "BarEqualsToken": "BarToken", "CaretEqualsToken": "CaretToken", "LessThanLessThanEqualsToken": "LessThanLessThanToken",
              "GreaterThanGreaterThanEqualsToken": "GreaterThanGreaterThanToken",
              "GreaterThanGreaterThanGreaterThanEqualsToken": "GreaterThanGreaterThanGreaterThanToken",
              "AmpersandAmpersandEqualsToken": "AmpersandAmpersandToken", "BarBarEqualsToken": "BarBarToken",
              "QuestionQuestionEqualsToken": "QuestionQuestionToken"}
# Luau truthiness (nil/false) equals JS truthiness for these static types
NATIVE_TRUTHY = {t + q for t in ("bool", "obj", "arr", "fn", "map", "set") for q in ("", "?")} | {"nullish"}
LOOPS = {"ForStatement", "ForOfStatement", "ForInStatement", "WhileStatement", "DoStatement"}
FUNCS = {"FunctionDeclaration", "FunctionExpression", "ArrowFunction", "MethodDeclaration", "Constructor",
         "ClassDeclaration", "ClassExpression", "GetAccessor", "SetAccessor"}
CHAIN = {"PropertyAccessExpression", "ElementAccessExpression", "CallExpression"}
WRAPPERS = {"ParenthesizedExpression", "AsExpression", "NonNullExpression", "SatisfiesExpression", "TypeAssertionExpression"}
IDENT_RE = re.compile(r"[A-Za-z_]\w*")


def mangle(name):
    name = name.replace("$", "_S_")
    if not IDENT_RE.fullmatch(name) or not name.isascii(): name = "u_" + "".join(c if c.isalnum() and c.isascii() else f"_{ord(c):x}" for c in name)
    if name in RESERVED or name.startswith("__"): name = name + "_"
    return name


def children(n):
    for v in n.values():
        if isinstance(v, dict) and "kind" in v: yield v
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, dict) and "kind" in x: yield x


def walk(n, stop=FUNCS):
    """Pre-order walk that does not descend into nested function/class scopes (the root itself is always expanded)."""
    stack = [n]
    while stack:
        x = stack.pop(); yield x
        for c in children(x):
            if c["kind"] not in stop: stack.append(c)


def binding_names(b):
    if b["kind"] == "Identifier": return [b["text"]]
    out = []
    for e in b.get("elements", []):
        if e["kind"] == "BindingElement": out += binding_names(e["name"])
    return out


def unwrap(n):
    while n["kind"] in WRAPPERS: n = n["expression"]
    return n


class JSFront:
    def __init__(self, lang, trusted):
        self.lang, self.trusted = lang, trusted
        self.diags, self.exports, self.user_names = [], [], set()
        self.tmp, self.cls, self.ctor_inits, self.opt_ok = 0, [], None, set()

    # ---------- diagnostics ----------
    def diag(self, n, level, msg):
        self.diags.append({"level": level, "line": n.get("line", 0) if n else 0, "msg": msg})

    def err(self, n, msg):
        self.diag(n, "error", msg); raise Unsupported(msg)

    def fresh(self, p="__d"):
        self.tmp += 1
        return f"{p}{self.tmp}"

    def R(self, name, args, helper="js_base"):
        return N("call", fn=N("var", name="R." + name), args=args, helper=helper)

    def ty(self, n):
        k = n["kind"]
        if k == "NumericLiteral": return "num"
        if k in ("StringLiteral", "NoSubstitutionTemplateLiteral", "TemplateExpression"): return "str"
        if k in ("TrueKeyword", "FalseKeyword"): return "bool"
        if k == "ArrayLiteralExpression": return "arr"
        if k == "ParenthesizedExpression": return self.ty(n["expression"])
        if k == "BinaryExpression" and (n["op"] in CMP or n["op"] in ("EqualsEqualsToken", "ExclamationEqualsToken", "InstanceOfKeyword", "InKeyword")): return "bool"
        if k == "PrefixUnaryExpression" and n["op"] == "ExclamationToken": return "bool"
        return n.get("ty", "any") if self.trusted else "any"

    # ---------- module ----------
    def module(self, sf, name):
        for x in walk(sf, stop=set()):
            if x["kind"] in ("VariableDeclaration", "Parameter", "BindingElement"): self.user_names.update(binding_names(x["name"]))
            elif x["kind"] in ("FunctionDeclaration", "ClassDeclaration", "EnumDeclaration") and x.get("name"): self.user_names.add(x["name"]["text"])
        fnames = set()
        for s in sf["statements"]:
            if s["kind"] == "FunctionDeclaration" and s.get("name"): fnames.add(mangle(s["name"]["text"]))
            if s["kind"] == "VariableStatement" and s["declarationList"]["decl"] == "const":
                for d in s["declarationList"]["declarations"]:
                    if d["name"]["kind"] == "Identifier" and d.get("initializer") and unwrap(d["initializer"])["kind"] in ("ArrowFunction", "FunctionExpression"):
                        fnames.add(mangle(d["name"]["text"]))
        stmts = [s for s in sf["statements"] if not (s["kind"] == "ExpressionStatement" and s["expression"]["kind"] == "StringLiteral")]
        body = self.block(stmts, fn_body=True)
        if len(body) and body[0]["k"] == "local" and len(body[0]["names"]) > 190:
            self.diag(sf, "error", f"{len(body[0]['names'])} top-level bindings: Luau allows 200 locals per function (split the module)")
        if self.exports:
            fields = []
            for js, lu, _ in self.exports:
                v = N("var", name=lu)
                if lu in fnames: v = N("lambda", params=[], vararg=True, body=[N("return", values=[N("call", fn=v, args=[N("nil"), N("vararg")])])])
                fields.append({"key": N("str", v=js), "value": v})
            body.append(N("return", values=[N("table", fields=fields)]))
        return {"name": name, "dialect": "dyn-1", "lang": "JavaScript" if self.lang == "js" else "TypeScript", "body": body,
                "exports": [e[0] for e in self.exports]}

    def scope_names(self, stmts, fn_body):
        out = []
        for s in stmts:
            k = s["kind"]
            if k == "VariableStatement" and s["declarationList"]["decl"] != "var":
                for d in s["declarationList"]["declarations"]: out += binding_names(d["name"])
            elif k in ("FunctionDeclaration", "ClassDeclaration", "EnumDeclaration") and s.get("name") and s.get("body", s.get("members")) is not None:
                if "DeclareKeyword" not in s.get("mods", []): out.append(s["name"]["text"])
        if fn_body:
            for s in stmts:
                for x in walk(s):
                    if x["kind"] == "VariableDeclarationList" and x["decl"] == "var":
                        for d in x["declarations"]: out += binding_names(d["name"])
        seen = []
        for n in out:
            if n not in seen: seen.append(n)
        return seen

    def block(self, stmts, fn_body=False, exclude=()):
        names = [mangle(n) for n in self.scope_names(stmts, fn_body) if n not in exclude]
        out = [N("local", names=names)] if names else []
        funcs = [s for s in stmts if s["kind"] == "FunctionDeclaration"]
        for s in funcs + [s for s in stmts if s["kind"] != "FunctionDeclaration"]: out += self.stmt_safe(s)
        return out

    def stmt_safe(self, s):
        try:
            return self.stmt(s)
        except Unsupported:
            return []

    def body_of(self, s):
        """Loop/if body (a Block or a single statement) as a list of dyn-1 statements with its own scope."""
        if s["kind"] == "Block": return self.block(s["statements"])
        return self.block([s])

    # ---------- statements ----------
    def stmt(self, s):
        k, L = s["kind"], s["line"]
        mods = s.get("mods", [])
        if "DeclareKeyword" in mods: self.err(s, "ambient `declare` statements provide no value at run time (define it in the file)")
        if "DefaultKeyword" in mods: self.err(s, "`export default` is not supported: use named exports")
        if k == "VariableStatement":
            dl = s["declarationList"]
            if dl["decl"] == "using": self.err(s, "`using` declarations are not supported")
            if "ExportKeyword" in mods:
                for d in dl["declarations"]: self.exports += [(n, mangle(n), False) for n in binding_names(d["name"])]
            return self.var_decls(dl)
        if k == "FunctionDeclaration":
            if s.get("body") is None: return []  # overload signature
            if "ExportKeyword" in mods: self.exports.append((s["name"]["text"], mangle(s["name"]["text"]), True))
            fn = self.function(s)
            return [N("func", name=mangle(s["name"]["text"]), params=fn["params"], body=fn["body"], local=False,
                      vararg=fn.get("vararg", False), line=L)]
        if k == "ClassDeclaration": return self.classdecl(s)
        if k == "EnumDeclaration": return self.enumdecl(s)
        if k in ("InterfaceDeclaration", "TypeAliasDeclaration", "EmptyStatement"): return []
        if k == "ModuleDeclaration": self.err(s, "namespaces/modules are not supported (single-file module)")
        if k in ("ImportDeclaration", "ImportEqualsDeclaration"): self.err(s, "imports are not supported: the subset is one self-contained file (no node/npm modules)")
        if k == "ExportDeclaration":
            if s.get("moduleSpecifier") or not s.get("exportClause") or s["exportClause"]["kind"] != "NamedExports":
                self.err(s, "only `export { a, b as c }` of local names is supported")
            for e in s["exportClause"]["elements"]:
                local = (e.get("propertyName") or e["name"])["text"]
                self.exports.append((e["name"]["text"], mangle(local), False))
            return []
        if k == "ExportAssignment": self.err(s, "`export default`/`export =` is not supported: use named exports")
        if k == "ExpressionStatement": return self.expr_stmt(s["expression"])
        if k == "Block": return [N("block", body=self.block(s["statements"]), line=L)]
        if k == "IfStatement":
            out = N("if", cond=self.cond(s["expression"]), then=self.body_of(s["thenStatement"]), line=L)
            if s.get("elseStatement"): out["else"] = self.body_of(s["elseStatement"])
            return [out]
        if k == "WhileStatement": return [N("while", cond=self.cond(s["expression"]), body=self.body_of(s["statement"]), line=L)]
        if k == "DoStatement":
            return [N("repeat", body=self.body_of(s["statement"]), cond=N("not", e=self.cond(s["expression"])), line=L)]
        if k == "ForStatement": return self.for_stmt(s)
        if k == "ForOfStatement": return self.for_of(s)
        if k == "ForInStatement": return self.for_in(s)
        if k in ("BreakStatement", "ContinueStatement"):
            if s.get("label"): self.err(s, "labelled break/continue is not supported")
            return [N("break" if k == "BreakStatement" else "continue", line=L)]
        if k == "ReturnStatement":
            return [N("return", values=[self.ex(s["expression"])] if s.get("expression") else [], line=L)]
        if k == "ThrowStatement": return [N("raise", e=self.ex(s["expression"]), line=L)]
        if k == "TryStatement": return self.try_stmt(s)
        if k == "SwitchStatement": return self.switch(s)
        if k == "LabeledStatement": self.err(s, "labels are not supported")
        if k == "WithStatement": self.err(s, "`with` is never supported")
        if k == "DebuggerStatement": self.diag(s, "info", "debugger statement dropped"); return []
        self.err(s, f"statement {k} is not supported")

    def var_decls(self, dl):
        out = []
        for d in dl["declarations"]:
            init, name = d.get("initializer"), d["name"]
            if name["kind"] == "Identifier":
                if init is not None: out.append(N("assign", targets=[N("var", name=mangle(name["text"]))], values=[self.ex(init)], line=d["line"]))
                elif dl["decl"] == "let": out.append(N("assign", targets=[N("var", name=mangle(name["text"]))], values=[N("nil")], line=d["line"]))
            else:
                if init is None: self.err(d, "destructuring declaration without initializer")
                out += self.destructure(name, self.ex(init))
        return out

    def destructure(self, pat, value):
        """[a, b = 1, ...r] / {x, y: z = 2} into already-declared names; one level (nested patterns recurse)."""
        tmp = self.fresh(); body = [N("local", names=[tmp], values=[value])]
        src = N("var", name=tmp)
        for i, e in enumerate(pat["elements"]):
            if e["kind"] == "OmittedExpression": continue
            if pat["kind"] == "ArrayBindingPattern":
                v = N("mcall", obj=src, name="slice", args=[N("num", v=i)]) if e.get("rest") else N("index", obj=src, idx=N("num", v=i + 1))
            else:
                if e.get("rest"): self.err(e, "object rest in destructuring is not supported")
                key = e.get("propertyName") or e["name"]
                if key["kind"] not in ("Identifier", "StringLiteral"): self.err(e, "computed keys in destructuring are not supported")
                v = self.member(src, key["text"])
            if e["name"]["kind"] == "Identifier":
                t = N("var", name=mangle(e["name"]["text"]))
                body.append(N("assign", targets=[t], values=[v]))
                if e.get("initializer"): body.append(N("if", cond=N("bin", op="==", l=t, r=N("nil")), then=[N("assign", targets=[t], values=[self.ex(e["initializer"])])]))
            else:
                if e.get("initializer"): self.err(e, "defaults on nested patterns are not supported")
                body += self.destructure(e["name"], v)
        return [N("block", body=body)]

    def member(self, obj, name):
        if IDENT_RE.fullmatch(name) and name not in luau_dyn.LUAU_KW: return N("attr", obj=obj, name=name)
        return N("index", obj=obj, idx=N("str", v=name))

    def expr_stmt(self, e):
        e = unwrap(e) if e["kind"] == "ParenthesizedExpression" else e
        k, L = e["kind"], e["line"]
        if k == "BinaryExpression" and e["op"] in ASSIGN_OPS: return self.assign(e["left"], e["op"], e["right"])
        if k in ("PrefixUnaryExpression", "PostfixUnaryExpression") and e["op"] in ("PlusPlusToken", "MinusMinusToken"):
            return self.incdec(e["operand"], e["op"])
        if k == "CallExpression" and e["expression"]["kind"] == "SuperKeyword": return self.super_call(e)
        if k == "BinaryExpression" and e["op"] in ("AmpersandAmpersandToken", "BarBarToken"):
            c = self.cond(e["left"])
            return [N("if", cond=c if e["op"] == "AmpersandAmpersandToken" else N("not", e=c), then=self.expr_stmt(e["right"]), line=L)]
        if k == "ConditionalExpression":
            return [N("if", cond=self.cond(e["condition"]), then=self.expr_stmt(e["whenTrue"]), **{"else": self.expr_stmt(e["whenFalse"])}, line=L)]
        if k == "DeleteExpression":
            t = unwrap(e["expression"])
            if t["kind"] not in ("PropertyAccessExpression", "ElementAccessExpression") or self.ty(t["expression"]).rstrip("?") == "arr":
                self.err(e, "delete is supported on object properties only (arrays would get holes)")
            return self.store(t, N("nil"))
        if k == "VoidExpression": return self.expr_stmt(e["expression"])
        x = self.ex(e)
        if x["k"] in ("call", "mcall"): return [N("expr", e=x, line=L)]
        return [N("local", names=["_"], values=[x], line=L)]

    # ---------- functions and classes ----------
    def params(self, ps):
        names, pro, extra, props, vararg = [], [], [], [], False
        for p in ps:
            nm = p["name"]
            if nm["kind"] == "Identifier" and nm["text"] == "this": continue  # TS `this:` type annotation
            if p.get("rest"):
                if nm["kind"] != "Identifier": self.err(p, "rest parameters must be plain names")
                vararg = True; extra.append(mangle(nm["text"]))
                pro.append(N("assign", targets=[N("var", name=mangle(nm["text"]))], values=[self.R("js_arr", [N("table", fields=[{"value": N("vararg")}])])]))
                continue
            if nm["kind"] == "Identifier":
                pn = mangle(nm["text"]); names.append(pn)
            else:
                pn = self.fresh("__p"); names.append(pn); extra += [mangle(x) for x in binding_names(nm)]
            if p.get("initializer"):
                pro.append(N("if", cond=N("bin", op="==", l=N("var", name=pn), r=N("nil")),
                              then=[N("assign", targets=[N("var", name=pn)], values=[self.ex(p["initializer"])])]))
            if nm["kind"] != "Identifier": pro += self.destructure(nm, N("var", name=pn))
            if any(m in p.get("mods", []) for m in ("PublicKeyword", "PrivateKeyword", "ProtectedKeyword", "ReadonlyKeyword")):
                props.append(N("assign", targets=[self.member(N("var", name="this"), nm["text"])], values=[N("var", name=pn)]))
        return names, pro, extra, props, vararg

    def function(self, n, arrow=False, inits=()):
        if n.get("generator"): self.err(n, "generators are not supported")
        if "AsyncKeyword" in n.get("mods", []): self.err(n, "async functions are not supported (no deterministic Promise layer)")
        names, pro, extra, props, vararg = self.params(n.get("parameters", []))
        b = n["body"]
        saved = self.ctor_inits
        if n["kind"] != "Constructor": self.ctor_inits = None
        elif saved is not None:  # derived constructor: parameter properties are assigned right after super(...)
            self.ctor_inits = props + list(saved); props = []
        try:
            if b["kind"] == "Block":
                body = self.block(b["statements"], fn_body=True, exclude={x for p in n.get("parameters", []) for x in binding_names(p["name"])})
            else:
                body = [N("return", values=[self.ex(b)])]
        finally:
            self.ctor_inits = saved
        head = ([N("local", names=extra)] if extra else []) + pro + list(props) + list(inits)
        return {"params": ["__a" if arrow else "this"] + names, "body": head + body, "vararg": vararg}

    def lambda_(self, n):
        fn = self.function(n, arrow=n["kind"] == "ArrowFunction")
        return N("lambda", params=fn["params"], body=fn["body"], vararg=fn["vararg"])

    def classdecl(self, s):
        if not s.get("name"): self.err(s, "anonymous classes are not supported")
        name, L = mangle(s["name"]["text"]), s["line"]
        if "ExportKeyword" in s.get("mods", []): self.exports.append((s["name"]["text"], name, False))
        base = None
        for h in s.get("heritageClauses", []):
            if h.get("token") == "ExtendsKeyword":
                b = unwrap(h["types"][0]["expression"])
                if b["kind"] != "Identifier": self.err(h, "`extends` must name a class declared in this file")
                if b["text"] in ("Error", "Array", "Map", "Set", "Object") or b["text"] not in self.user_names:
                    self.err(h, f"extending {b['text']} is not supported (only classes declared in this file)")
                base = mangle(b["text"])
        out = [N("assign", targets=[N("var", name=name)], values=[self.R("js_class", [N("str", v=s["name"]["text"]), N("var", name=base) if base else N("nil")], "js_class")], line=L)]
        inits, statics, ctor = [], [], None
        for m in s["members"]:
            mk = m["kind"]
            if mk in ("SemicolonClassElement", "IndexSignature"): continue
            if mk in ("GetAccessor", "SetAccessor"): self.err(m, "getters/setters are not supported (use methods)")
            if mk == "ClassStaticBlockDeclaration": self.err(m, "static blocks are not supported")
            if mk == "Constructor":
                if m.get("body") is not None: ctor = m
                continue
            mname = m["name"]
            if mname["kind"] == "PrivateIdentifier": self.err(m, "#private members are not supported (use a plain name)")
            if mname["kind"] not in ("Identifier", "StringLiteral"): self.err(m, "computed member names are not supported")
            static = "StaticKeyword" in m.get("mods", [])
            if mk == "PropertyDeclaration":
                if "DeclareKeyword" in m.get("mods", []) or "AbstractKeyword" in m.get("mods", []): continue
                v = self.ex(m["initializer"]) if m.get("initializer") else N("nil")
                (statics if static else inits).append(N("assign", targets=[self.member(N("var", name=name if static else "this"), mname["text"])], values=[v], line=m["line"]))
            elif mk == "MethodDeclaration":
                if m.get("body") is None: continue
                self.cls.append(base)
                try:
                    fn = self.function(m)
                finally:
                    self.cls.pop()
                out.append(self.method_def(name, mname["text"], fn, m["line"]))
            else:
                self.err(m, f"class member {mk} is not supported")
        self.cls.append(base)
        try:
            if ctor:
                self.ctor_inits = inits if base else None
                try:
                    fn = self.function(ctor, inits=() if base else inits)
                finally:
                    self.ctor_inits = None
                if base and not any(x["kind"] == "ExpressionStatement" and x["expression"]["kind"] == "CallExpression"
                                    and x["expression"]["expression"]["kind"] == "SuperKeyword" for x in ctor["body"]["statements"]):
                    self.err(ctor, "a derived constructor must call super(...) as a top-level statement")
            elif base:
                fn = {"params": ["this"], "vararg": True, "body": [N("expr", e=N("call", fn=N("attr", obj=N("var", name=base), name="constructor"), args=[N("var", name="this"), N("vararg")]))] + inits}
            else:
                fn = {"params": ["this"], "vararg": False, "body": inits}
        finally:
            self.cls.pop()
        out.append(self.method_def(name, "constructor", fn, L))
        return out + statics

    def method_def(self, cls, mname, fn, L):
        if IDENT_RE.fullmatch(mname) and mname not in luau_dyn.LUAU_KW:
            return N("func", name=mname, params=fn["params"], body=fn["body"], local=False, vararg=fn["vararg"], method_of=cls, line=L)
        return N("assign", targets=[self.member(N("var", name=cls), mname)], values=[N("lambda", params=fn["params"], body=fn["body"], vararg=fn["vararg"])], line=L)

    def super_call(self, e):
        if self.ctor_inits is None or not self.cls or not self.cls[-1]:
            self.err(e, "super(...) is only supported as a top-level statement of a derived constructor")
        base = self.cls[-1]
        call = N("call", fn=N("attr", obj=N("var", name=base), name="constructor"), args=[N("var", name="this")] + self.args(e["arguments"]))
        return [N("expr", e=call, line=e["line"])] + self.ctor_inits

    def enumdecl(self, s):
        name = mangle(s["name"]["text"])
        if "ExportKeyword" in s.get("mods", []): self.exports.append((s["name"]["text"], name, False))
        fields = []
        for m, v in zip(s["members"], s["members_const"]):
            if v is None: self.err(m, "enum members must be constant")
            key = m["name"]["text"]
            fields.append({"key": N("str", v=key), "value": N("num", v=self.num(v)) if isinstance(v, (int, float)) else N("str", v=v)})
            if isinstance(v, (int, float)): fields.append({"key": N("str", v=self.numkey(v)), "value": N("str", v=key)})  # reverse mapping
        return [N("assign", targets=[N("var", name=name)], values=[N("table", fields=fields)], line=s["line"])]

    # ---------- loops, try, switch ----------
    def has_own(self, stmts, kinds, stop_loops=True, stop_switch=False):
        stop = FUNCS | (LOOPS if stop_loops else set()) | ({"SwitchStatement"} if stop_switch else set())
        for s in stmts:
            if s["kind"] in stop: continue
            for x in walk(s, stop):
                if x["kind"] in kinds and not x.get("label"): return x
        return None

    def closure_captures(self, body, names):
        for x in walk(body, stop=set()):
            if x["kind"] in ("ArrowFunction", "FunctionExpression", "FunctionDeclaration", "MethodDeclaration"):
                for y in walk(x, stop=set()):
                    if y["kind"] == "Identifier" and y["text"] in names: return x
        return None

    def for_stmt(self, s):
        L = s["line"]; init = s.get("initializer"); pre = []; names = []
        if init is not None:
            if init["kind"] == "VariableDeclarationList":
                if init["decl"] != "var":
                    names = [n for d in init["declarations"] for n in binding_names(d["name"])]
                    pre.append(N("local", names=[mangle(n) for n in names]))
                pre += self.var_decls(init)
            else:
                pre += self.expr_stmt(init)
        if names:
            c = self.closure_captures(s["statement"], set(names))
            if c: self.err(c, f"a closure captures the for-let variable(s) {', '.join(names)}: JS copies them per iteration, this subset does not (copy into a const inside the body)")
        cond = self.cond(s["condition"]) if s.get("condition") else N("bool", v=True)
        incr = self.expr_stmt(s["incrementor"]) if s.get("incrementor") else []
        body = self.body_of(s["statement"])
        cont = self.has_own([s["statement"]], {"ContinueStatement"})
        if not cont or not incr:
            loop = N("while", cond=cond, body=body + incr, line=L)
        else:  # `continue` must still run the incrementor: increment at the top of every iteration but the first
            first = self.fresh("__first")
            pre.append(N("local", names=[first], values=[N("bool", v=True)]))
            loop = N("while", cond=N("bool", v=True), body=[
                N("if", cond=N("not", e=N("var", name=first)), then=incr),
                N("assign", targets=[N("var", name=first)], values=[N("bool", v=False)]),
                N("if", cond=N("not", e=cond), then=[N("break")])] + body, line=L)
        return [N("block", body=pre + [loop], line=L)]

    def loop_target(self, s):
        """for (const x of ...) / for (x of ...): (luau var, prologue)."""
        init = s["initializer"]
        if init["kind"] == "VariableDeclarationList":
            d = init["declarations"][0]
            if d["name"]["kind"] == "Identifier": return mangle(d["name"]["text"]), [], init["decl"] == "var"
            v = self.fresh("__v")
            return v, ([N("local", names=[mangle(n) for n in binding_names(d["name"])])] if init["decl"] != "var" else []) + self.destructure(d["name"], N("var", name=v)), False
        v = self.fresh("__v")
        return v, self.store(init, N("var", name=v)), False

    def for_of(self, s):
        if s.get("awaitModifier"): self.err(s, "for await is not supported")
        var, pro, is_var = self.loop_target(s)
        e = s["expression"]; t = self.ty(e).rstrip("?")
        if t == "map": self.diag(s, "info", "Map iteration yields [key, value] arrays in insertion order (same as JS)")
        it = N("iter_ipairs", e=self.ex(e)) if t == "arr" else N("iter_call", fn=self.R("js_of", [self.ex(e)]))
        body = self.body_of(s["statement"])
        if is_var:  # `for (var x of ...)`: x is the function-scoped var
            lv = self.fresh("__v"); pro = [N("assign", targets=[N("var", name=var)], values=[N("var", name=lv)])]; var = lv
        return [N("for_in", vars=["_", var], iter=it, body=pro + body, line=s["line"])]

    def for_in(self, s):
        self.diag(s, "warning", "for-in order: integer keys ascending, then other keys sorted (JS uses insertion order for string keys)")
        var, pro, is_var = self.loop_target(s)
        body = self.body_of(s["statement"])
        if is_var:
            lv = self.fresh("__v"); pro = [N("assign", targets=[N("var", name=var)], values=[N("var", name=lv)])]; var = lv
        return [N("for_in", vars=["_", var], iter=N("iter_ipairs", e=self.R("js_keys", [self.ex(s["expression"])])), body=pro + body, line=s["line"])]

    def try_stmt(self, s):
        blocks = [s["tryBlock"]] + ([s["catchClause"]["block"]] if s.get("catchClause") else [])
        for b in blocks:
            if self.has_own(b["statements"], {"ReturnStatement"}, stop_loops=False): self.err(b, "return inside try/catch is not supported (the block runs inside pcall)")
            x = self.has_own(b["statements"], {"BreakStatement", "ContinueStatement"}, stop_switch=True)
            if x: self.err(x, "break/continue leaving a try/catch block is not supported (the block runs inside pcall)")
        hs = []
        if s.get("catchClause"):
            cv = s["catchClause"].get("variableDeclaration")
            if cv and cv["name"]["kind"] != "Identifier": self.err(cv, "destructuring catch parameters are not supported")
            hs.append({"name": mangle(cv["name"]["text"]) if cv else None, "body": self.block(s["catchClause"]["block"]["statements"])})
        fin = self.block(s["finallyBlock"]["statements"]) if s.get("finallyBlock") else []
        if not hs and fin:
            self.diag(s, "info", "try/finally: the error is re-raised after the finally block")
        node = N("try", body=self.block(s["tryBlock"]["statements"]), handlers=hs, final=[], line=s["line"])
        if not hs:  # emitter re-raises before `final`; run finally first, then re-raise
            ok, er = self.fresh("__ok"), self.fresh("__er")
            return [N("local", names=[ok, er], values=[N("call", fn=N("var", name="pcall"), args=[N("lambda", params=[], body=node["body"])])])] + fin + \
                [N("if", cond=N("not", e=N("var", name=ok)), then=[N("raise", e=N("var", name=er))])]
        node["final"] = fin
        return [node]

    def terminates(self, stmts):
        if not stmts: return False
        x = stmts[-1]
        if x["kind"] in ("ReturnStatement", "ThrowStatement", "ContinueStatement", "BreakStatement"): return True
        if x["kind"] == "Block": return self.terminates(x["statements"])
        if x["kind"] == "IfStatement" and x.get("elseStatement"):
            return self.terminates([x["thenStatement"]]) and self.terminates([x["elseStatement"]])
        return False

    def switch(self, s):
        L = s["line"]; disc = self.fresh("__sw")
        groups, labels = [], []
        for c in s["caseBlock"]["clauses"]:
            labels.append(c)
            if c["statements"] or c is s["caseBlock"]["clauses"][-1]:
                groups.append((labels, c["statements"])); labels = []
        chain, default, wrap = [], None, False
        for gi, (labs, stmts) in enumerate(groups):
            stmts = list(stmts)
            last = gi == len(groups) - 1
            if stmts and stmts[-1]["kind"] == "BreakStatement" and not stmts[-1].get("label"): stmts = stmts[:-1]
            elif not last and not self.terminates(stmts):
                self.err(labs[-1], "switch fall-through into the next case is not supported (end each case with break/return)")
            if self.has_own(stmts, {"BreakStatement"}, stop_switch=True): wrap = True
            is_default = any(c["kind"] == "DefaultClause" for c in labs)
            body = self.block(stmts)
            if is_default:
                if not last: self.err(labs[0], "`default` must be the last switch clause")
                default = body; continue
            conds = [N("bin", op="==", l=N("var", name=disc), r=self.ex(c["expression"])) for c in labs]
            c = conds[0]
            for x in conds[1:]: c = N("or", l=c, r=x)
            chain.append((c, body))
        node = default or []
        for c, body in reversed(chain):
            node = [N("if", cond=c, then=body, **({"else": node} if node else {}))]
        out = [N("local", names=[disc], values=[self.ex(s["expression"])])] + node
        if wrap:
            if self.has_own([g for _, st in groups for g in st], {"ContinueStatement"}):
                self.err(s, "continue inside a switch that also uses inner break is not supported")
            out = [N("repeat", body=out, cond=N("bool", v=True))]
        return [N("block", body=out, line=L)]

    # ---------- assignment ----------
    def pure(self, n):
        n = unwrap(n); k = n["kind"]
        if k in ("Identifier", "ThisKeyword", "NumericLiteral", "StringLiteral", "TrueKeyword", "FalseKeyword", "NullKeyword"): return True
        if k == "PropertyAccessExpression": return not n.get("optional") and self.pure(n["expression"])
        if k == "ElementAccessExpression": return not n.get("optional") and self.pure(n["expression"]) and self.pure(n["argumentExpression"])
        if k == "BinaryExpression" and n["op"] in ("PlusToken", "MinusToken", "AsteriskToken"): return self.pure(n["left"]) and self.pure(n["right"])
        return False

    def store(self, target, value):
        t = unwrap(target); k = t["kind"]; L = t["line"]
        if k == "Identifier": return [N("assign", targets=[N("var", name=mangle(t["text"]))], values=[value], line=L)]
        if k == "PropertyAccessExpression":
            obj = t["expression"]; name = t["name"]["text"]
            if obj["kind"] == "SuperKeyword": self.err(t, "assigning through super is not supported")
            ot = self.ty(obj).rstrip("?")
            if name == "length" and ot in ("arr", "any"):
                return [N("expr", e=self.R("js_set", [self.ex(obj), N("str", v="length"), value]), line=L)]
            if ot in ("str", "num"): self.err(t, f"cannot assign a property on a {ot}")
            return [N("assign", targets=[self.member(self.ex(obj), name)], values=[value], line=L)]
        if k == "ElementAccessExpression":
            obj, key = t["expression"], t["argumentExpression"]
            ot = self.ty(obj).rstrip("?")
            if ot == "arr": return [N("assign", targets=[N("index", obj=self.ex(obj), idx=self.plus1(key))], values=[value], line=L)]
            if ot in ("str", "num", "map", "set"): self.err(t, f"cannot assign an element of a {ot} with []")
            if ot in ("obj", "fn"): return [N("assign", targets=[N("index", obj=self.ex(obj), idx=self.key(key))], values=[value], line=L)]
            return [N("expr", e=self.R("js_set", [self.ex(obj), self.ex(key), value]), line=L)]
        if k == "ArrayLiteralExpression":
            els = t["elements"]
            if any(e["kind"] in ("SpreadElement", "OmittedExpression") for e in els): self.err(t, "only [a, b] = ... destructuring assignment is supported")
            tmp = self.fresh()
            out = [N("local", names=[tmp], values=[value])]
            for i, e in enumerate(els): out += self.store(e, N("index", obj=N("var", name=tmp), idx=N("num", v=i + 1)))
            return [N("block", body=out, line=L)]
        self.err(t, f"cannot assign to {k}")

    def assign(self, target, op, rhs):
        bop = ASSIGN_OPS[op]
        t = unwrap(target)
        if bop is None:
            if t["kind"] == "ArrayLiteralExpression" and unwrap(rhs)["kind"] == "ArrayLiteralExpression" and \
                    len(unwrap(rhs)["elements"]) == len(t["elements"]) and all(e["kind"] in ("Identifier", "PropertyAccessExpression") for e in t["elements"]):
                # [a, b] = [b, a]: Luau multiple assignment evaluates every right side first, like JS
                vals = [self.ex(e) for e in unwrap(rhs)["elements"]]
                tg = [self.store(e, N("nil"))[0]["targets"][0] for e in t["elements"]]
                return [N("assign", targets=tg, values=vals, line=t["line"])]
            return self.store(target, self.ex(rhs))
        if not self.pure(t): self.err(t, "compound assignment to a target with side effects (calls) is not supported: use a temporary")
        lt, rt = self.ty(t), self.ty(rhs)
        tk = t["kind"]
        direct = tk == "Identifier" or tk == "PropertyAccessExpression" and t["name"]["text"] != "length" or \
            tk == "ElementAccessExpression" and self.ty(t["expression"]).rstrip("?") in ("arr", "obj")
        if direct:
            luop = None
            if bop == "PlusToken" and lt == "num" and rt == "num": luop = "+"
            elif bop == "PlusToken" and lt == "str": luop = ".."
            elif bop in ARITH and lt == "num" and rt == "num": luop = ARITH[bop]
            if luop:
                tg = self.store(t, N("nil"))[0]["targets"][0]
                v = self.ex(rhs) if luop != ".." else self.tostr(rhs)
                return [N("assign", targets=[tg], values=[v], op=luop, line=t["line"])]
        if bop in ("AmpersandAmpersandToken", "BarBarToken", "QuestionQuestionToken"):
            c = {"AmpersandAmpersandToken": lambda x: self.truthy(t, x), "BarBarToken": lambda x: N("not", e=self.truthy(t, x)),
                 "QuestionQuestionToken": lambda x: N("bin", op="==", l=x, r=N("nil"))}[bop](self.ex(t))
            return [N("if", cond=c, then=self.store(t, self.ex(rhs)), line=t["line"])]
        return self.store(t, self.binop(bop, t, rhs))

    def incdec(self, target, op):
        """x++ is numeric even when x is untyped (no string concatenation): Luau's + coerces numeric strings like JS."""
        t = unwrap(target)
        if not self.pure(t): self.err(t, "++/-- on a target with side effects is not supported")
        luop = "+" if op == "PlusPlusToken" else "-"
        st = self.store(t, N("nil"))
        if st[0]["k"] == "assign":
            st[0]["values"] = [N("num", v=1)]; st[0]["op"] = luop
            return st
        return self.store(t, N("bin", op=luop, l=self.ex(t), r=N("num", v=1)))

    def iife(self, stmts, value):
        return N("call", fn=N("lambda", params=[], body=stmts + [N("return", values=[value])]), args=[])

    # ---------- expressions ----------
    def num(self, v):
        if isinstance(v, float) and v.is_integer() and abs(v) < 2 ** 53: return int(v)
        return v

    def numkey(self, v):
        """JS ToString of a number used as a property key."""
        v = self.num(v)
        return str(v) if isinstance(v, int) else repr(v)

    def plus1(self, key):
        k = unwrap(key)
        if k["kind"] == "NumericLiteral": return N("num", v=self.num(k["value"] + 1))
        return N("bin", op="+", l=self.ex(key), r=N("num", v=1))

    def key(self, key):
        t = self.ty(key)
        if t == "str": return self.ex(key)
        k = unwrap(key)
        if k["kind"] == "NumericLiteral": return N("str", v=self.numkey(k["value"]))
        return self.R("js_key", [self.ex(key)])

    def tostr(self, n):
        t = self.ty(n)
        if t == "str": return self.ex(n)
        if t == "num": return self.R("js_numstr", [self.ex(n)])
        return self.R("js_str", [self.ex(n)])

    def truthy(self, n, x):
        if self.ty(n) in NATIVE_TRUTHY: return x
        return self.R("js_truthy", [x])

    def cond(self, n):
        u = n
        while u["kind"] == "ParenthesizedExpression": u = u["expression"]
        if u["kind"] == "BinaryExpression" and u["op"] in ("AmpersandAmpersandToken", "BarBarToken"):
            return N("and" if u["op"] == "AmpersandAmpersandToken" else "or", l=self.cond(u["left"]), r=self.cond(u["right"]))
        if u["kind"] == "PrefixUnaryExpression" and u["op"] == "ExclamationToken": return N("not", e=self.cond(u["operand"]))
        return self.truthy(u, self.ex(u))

    def ex(self, n):
        try:
            return self._chain(n) if n["kind"] in CHAIN else self._ex(n)
        except KeyError as e:
            self.err(n, f"unexpected {n['kind']} shape ({e})")

    def _chain(self, n):
        opts, cur = [], n
        while cur["kind"] in CHAIN:
            if cur.get("optional") and id(cur) not in self.opt_ok: opts.append(cur)
            cur = cur["expression"]
        if not opts: return self._ex(n)
        if len(opts) > 1: self.err(n, "more than one ?. in a chain is not supported")
        o = opts[0]["expression"]
        if not self.pure(o): self.err(n, "?. on an expression with side effects is not supported: use a temporary")
        self.opt_ok.add(id(opts[0]))
        return N("cond", cond=N("bin", op="==", l=self.ex(o), r=N("nil")), a=N("nil"), b=self._ex(n))

    def _ex(self, n):
        k, L = n["kind"], n["line"]
        if k == "NumericLiteral": return N("num", v=self.num(n["value"]))
        if k in ("StringLiteral", "NoSubstitutionTemplateLiteral"):
            if not n["text"].isascii(): self.diag(n, "warning", "non-ASCII string: JS indexes UTF-16 units, Luau bytes (length/index/slice differ)")
            return N("str", v=n["text"])
        if k == "TrueKeyword": return N("bool", v=True)
        if k == "FalseKeyword": return N("bool", v=False)
        if k == "NullKeyword": return N("nil")
        if k == "ThisKeyword": return N("var", name="this")
        if k == "Identifier": return self.ident(n)
        if k in WRAPPERS: return self.ex(n["expression"])
        if k == "TemplateExpression":
            parts = [N("str", v=n["head"]["text"])] if n["head"]["text"] else []
            for sp in n["templateSpans"]:
                parts.append(self.tostr(sp["expression"]))
                if sp["literal"]["text"]: parts.append(N("str", v=sp["literal"]["text"]))
            acc = parts[0] if parts else N("str", v="")
            for p in parts[1:]: acc = N("bin", op="..", l=acc, r=p)
            return acc
        if k == "ArrayLiteralExpression": return self.array(n)
        if k == "ObjectLiteralExpression": return self.obj(n)
        if k == "PropertyAccessExpression": return self.prop(n)
        if k == "ElementAccessExpression": return self.elem(n)
        if k == "CallExpression": return self.call(n)
        if k == "NewExpression": return self.new(n)
        if k == "BinaryExpression":
            op = n["op"]
            if op in ASSIGN_OPS:
                st = self.assign(n["left"], op, n["right"])
                return self.iife(st, self.ex(n["left"]))
            return self.binop(op, n["left"], n["right"])
        if k == "PrefixUnaryExpression":
            op, e = n["op"], n["operand"]
            if op == "ExclamationToken": return N("not", e=self.cond(e))
            if op == "MinusToken": return N("un", op="-", e=self.ex(e))
            if op == "PlusToken": return self.ex(e) if self.ty(e) == "num" else self.R("js_tonum", [self.ex(e)])
            if op == "TildeToken": return self.R("js_bnot", [self.ex(e)], "js_bits")
            if op in ("PlusPlusToken", "MinusMinusToken"):
                if not self.pure(e): self.err(n, "++/-- on a target with side effects is not supported")
                return self.iife(self.incdec(e, op), self.ex(e))
        if k == "PostfixUnaryExpression":
            e = n["operand"]
            if not self.pure(e): self.err(n, "++/-- on a target with side effects is not supported")
            old = self.fresh("__o")
            st = [N("local", names=[old], values=[self.ex(e)])]
            st += self.store(e, N("bin", op="+" if n["op"] == "PlusPlusToken" else "-", l=N("var", name=old), r=N("num", v=1)))
            return self.iife(st, N("var", name=old))
        if k == "ConditionalExpression":
            return N("cond", cond=self.cond(n["condition"]), a=self.ex(n["whenTrue"]), b=self.ex(n["whenFalse"]))
        if k in ("ArrowFunction", "FunctionExpression"):
            if n.get("name"): self.diag(n, "info", "named function expression: the name is not bound inside its body")
            return self.lambda_(n)
        if k == "TypeOfExpression": return self.R("js_typeof", [self.ex(n["expression"])])
        if k == "VoidExpression": self.err(n, "`void` in an expression is not supported")
        if k == "DeleteExpression": self.err(n, "delete is only supported as a statement")
        if k == "AwaitExpression": self.err(n, "await is not supported (no deterministic Promise layer)")
        if k == "YieldExpression": self.err(n, "generators are not supported")
        if k == "RegularExpressionLiteral": self.err(n, "regular expressions are not supported")
        if k == "BigIntLiteral": self.err(n, "BigInt is not supported")
        if k == "TaggedTemplateExpression": self.err(n, "tagged templates are not supported")
        if k == "ClassExpression": self.err(n, "class expressions are not supported (declare the class)")
        if k == "SpreadElement": self.err(n, "spread is supported only in array literals and as the last call argument")
        if k == "SuperKeyword": self.err(n, "`super` is supported only as super(...) in constructors and super.method(...)")
        if k == "MetaProperty": self.err(n, "new.target/import.meta are not supported")
        if k == "OmittedExpression": self.err(n, "array holes are not supported")
        self.err(n, f"expression {k} is not supported")

    def ident(self, n):
        t = n["text"]
        if t not in self.user_names:
            if t == "undefined": return N("nil")
            if t == "NaN": return N("num", v="(0/0)")
            if t == "Infinity": return N("num", v="math.huge")
            if t in FORBIDDEN: self.err(n, f"{t}: {FORBIDDEN[t]}")
            if t in ("Math", "console", "Number", "Object", "Array", "String", "Boolean", "Map", "Set", "Error", "parseInt",
                     "parseFloat", "isNaN", "isFinite", "TypeError", "RangeError"):
                self.err(n, f"built-in {t} can only be called/accessed directly (not used as a value)")
        return N("var", name=mangle(t))

    def array(self, n):
        segs, cur = [], []
        for e in n["elements"]:
            if e["kind"] == "OmittedExpression": self.err(e, "array holes are not supported")
            if e["kind"] == "SpreadElement":
                if cur: segs.append(N("table", fields=cur)); cur = []
                segs.append(self.ex(e["expression"]))
                continue
            if unwrap(e)["kind"] == "NullKeyword" or (unwrap(e)["kind"] == "Identifier" and e["text"] == "undefined"):
                self.diag(e, "warning", "null/undefined inside an array leaves a hole in the Luau table (length and iteration change)")
            cur.append({"value": self.ex(e)})
        if len(segs) == 0: return self.R("js_arr", [N("table", fields=cur)])
        if cur: segs.append(N("table", fields=cur))
        return self.R("js_spread", segs)

    def obj(self, n):
        segs, cur = [], []
        for p in n["properties"]:
            pk = p["kind"]
            if pk == "SpreadAssignment":
                segs.append(N("table", fields=cur)); cur = []; segs.append(self.ex(p["expression"])); continue
            if pk in ("GetAccessor", "SetAccessor"): self.err(p, "getters/setters are not supported")
            nm = p["name"]
            if nm["kind"] in ("Identifier", "StringLiteral"): key = N("str", v=nm["text"])
            elif nm["kind"] == "NumericLiteral": key = N("str", v=self.numkey(nm["value"]))
            elif nm["kind"] == "ComputedPropertyName": key = self.key(nm["expression"])
            else: self.err(p, "this property name form is not supported")
            if pk == "PropertyAssignment": v = self.ex(p["initializer"])
            elif pk == "ShorthandPropertyAssignment": v = self.ident(p["name"])
            elif pk == "MethodDeclaration": v = self.lambda_(p)
            else: self.err(p, f"object member {pk} is not supported")
            cur.append({"key": key, "value": v})
        if not segs: return N("table", fields=cur)
        if cur: segs.append(N("table", fields=cur))
        return self.R("js_assign", [N("table", fields=[])] + segs)

    def prop(self, n):
        obj, name = n["expression"], n["name"]["text"]
        if "const" in n:  # enum member: the checker's constant value
            c = n["const"]
            return N("num", v=self.num(c)) if isinstance(c, (int, float)) else N("str", v=c)
        if n["name"]["kind"] == "PrivateIdentifier": self.err(n, "#private members are not supported")
        o = unwrap(obj)
        if o["kind"] == "Identifier" and o["text"] not in self.user_names:
            if o["text"] == "Math":
                if name in MATH_CONSTS: return N("num", v=MATH_CONSTS[name])
                self.err(n, f"Math.{name} is not supported as a value")
            if o["text"] == "Number":
                if name in NUM_CONSTS: return N("num", v=NUM_CONSTS[name])
                self.err(n, f"Number.{name} is not supported as a value")
        if o["kind"] == "SuperKeyword": self.err(n, "super.property is only supported in calls super.method(...)")
        t = self.ty(obj).rstrip("?")
        if name == "length":
            if t in ("arr", "str"): return N("un", op="#", e=self.ex(obj))
            if t == "any": return self.R("js_len", [self.ex(obj)])
        if name == "size" and t in ("map", "set"): return N("attr", obj=self.ex(obj), name="size")
        if t in ("str", "num", "arr", "map", "set"):
            self.err(n, f"property {name} of a {t} is not supported (only .length/.size, and method calls)")
        return self.member(self.ex(obj), name)

    def elem(self, n):
        obj, key = n["expression"], n["argumentExpression"]
        if "const" in n:
            c = n["const"]; return N("num", v=self.num(c)) if isinstance(c, (int, float)) else N("str", v=c)
        t = self.ty(obj).rstrip("?")
        if t == "arr": return N("index", obj=self.ex(obj), idx=self.plus1(key))
        if t == "str": return self.R("js_get", [self.ex(obj), self.ex(key)])
        if t in ("map", "set", "num", "bool"): self.err(n, f"[] on a {t} is not supported")
        if t in ("obj", "fn"): return N("index", obj=self.ex(obj), idx=self.key(key))
        return self.R("js_get", [self.ex(obj), self.ex(key)])

    def args(self, args):
        out = []
        for i, a in enumerate(args):
            if a["kind"] == "SpreadElement":
                if i != len(args) - 1: self.err(a, "spread is supported only as the last argument")
                x = self.ex(a["expression"])
                if self.ty(a["expression"]).rstrip("?") != "arr": x = self.R("js_spread", [x])
                out.append(N("call", fn=N("var", name="table.unpack"), args=[x]))
            else:
                out.append(self.ex(a))
        return out

    def call(self, n):
        f, args, L = unwrap(n["expression"]), n["arguments"], n["line"]
        if f["kind"] == "SuperKeyword": self.err(n, "super(...) is only supported as a top-level statement of a derived constructor")
        if f["kind"] == "Identifier" and f["text"] not in self.user_names and f["text"] in (
                "Number", "String", "Boolean", "parseInt", "parseFloat", "isNaN", "isFinite", "Array"):
            g = f["text"]
            a = self.args(args)
            if g == "Number": return self.R("js_tonum", a)
            if g == "String": return self.R("js_str", a)
            if g == "Boolean": return self.R("js_truthy", a)
            if g == "parseInt": return self.R("js_parseint", a, "js_num")
            if g == "parseFloat": return self.R("js_parsefloat", a, "js_num")
            if g == "isNaN": return self.R("js_isnan", a, "js_num")
            if g == "isFinite": return self.R("js_isfinite", a, "js_num")
            self.err(n, "Array(n) is supported only as Array(n).fill(v)")
        if f["kind"] == "PropertyAccessExpression":
            return self.method_call(n, f, f["expression"], f["name"]["text"], args)
        if f["kind"] in ("ElementAccessExpression",) and self.ty(f["expression"]).rstrip("?") in ("obj", "any") and self.pure(f["expression"]):
            # o[k](...) passes o as `this` in JS
            return N("call", fn=self.ex(f), args=[self.ex(f["expression"])] + self.args(args))
        return N("call", fn=self.ex(f), args=[N("nil")] + self.args(args))

    def method_call(self, n, f, obj, name, args):
        o = unwrap(obj)
        if f["name"]["kind"] == "PrivateIdentifier": self.err(n, "#private members are not supported")
        if o["kind"] == "SuperKeyword":
            if not self.cls or not self.cls[-1]: self.err(n, "super.method() outside a derived class")
            return N("call", fn=self.member(N("var", name=self.cls[-1]), name), args=[N("var", name="this")] + self.args(args))
        if o["kind"] == "Identifier" and o["text"] not in self.user_names:
            g = o["text"]
            if g == "console":
                if name != "log": self.err(n, f"console.{name} is not supported (console.log only)")
                return self.R("js_log", self.args(args))
            if g == "Math":
                if name == "random": self.err(n, "Math.random is non-deterministic: port a seeded PRNG into the game")
                if name == "pow": a, b = self.args(args); return N("bin", op="^", l=a, r=b)
                if name in MATH_FUNCS: return N("call", fn=N("var", name=MATH_FUNCS[name]), args=self.args(args))
                if name == "log2": return N("call", fn=N("var", name="math.log"), args=self.args(args) + [N("num", v=2)])
                if name == "log10": return N("call", fn=N("var", name="math.log10"), args=self.args(args))
                if name in MATH_HELPERS: return self.R(MATH_HELPERS[name], self.args(args), "js_math")
                self.err(n, f"Math.{name} is not supported")
            if g == "Number":
                m = {"isInteger": "js_isinteger", "isFinite": "js_numisfinite", "isNaN": "js_numisnan", "parseInt": "js_parseint", "parseFloat": "js_parsefloat"}
                if name in m: return self.R(m[name], self.args(args), "js_num")
                self.err(n, f"Number.{name} is not supported")
            if g == "Object":
                m = {"keys": "js_keys", "values": "js_values", "entries": "js_entries", "assign": "js_assign"}
                if name == "freeze": return self.args(args)[0]
                if name in m: return self.R(m[name], self.args(args))
                self.err(n, f"Object.{name} is not supported")
            if g == "Array":
                if name == "isArray": return self.R("js_isarray", self.args(args))
                if name == "from": return self.R("js_from", self.args(args))
                self.err(n, f"Array.{name} is not supported")
            if g in ("Date", "JSON", "Promise", "Reflect", "Symbol") or g in FORBIDDEN:
                self.err(o, f"{g}: {FORBIDDEN.get(g, 'not supported')}")
        if name == "fill" and o["kind"] in ("NewExpression", "CallExpression") and unwrap(o["expression"])["kind"] == "Identifier" \
                and unwrap(o["expression"])["text"] == "Array" and len(o.get("arguments") or []) == 1:
            if len(args) != 1: self.err(n, "Array(n).fill(v) takes exactly one argument")
            return self.R("js_filled", [self.ex(o["arguments"][0]), self.ex(args[0])])
        t = self.ty(obj).rstrip("?")
        a = self.args(args)
        if t == "str":
            if name not in STR_METHODS: self.err(n, f"string method {name} is not supported")
            return N("call", fn=self.member(N("var", name="R.JSS"), name), args=[self.ex(obj)] + a, helper="js_base")
        if t == "num":
            if name not in NUM_METHODS: self.err(n, f"number method {name} is not supported")
            return N("call", fn=self.member(N("var", name="R.JSN"), name), args=[self.ex(obj)] + a, helper="js_base")
        if t == "arr" and name not in ARR_METHODS: self.err(n, f"array method {name} is not supported")
        if t == "map" and name not in MAP_METHODS: self.err(n, f"Map method {name} is not supported")
        if t == "set" and name not in SET_METHODS: self.err(n, f"Set method {name} is not supported")
        if t == "fn":
            if name == "call": return N("call", fn=self.ex(obj), args=a if a else [N("nil")])
            if name in ("apply", "bind"): self.err(n, f"Function.{name} is not supported")
        if t == "any" and name in STR_METHODS | ARR_METHODS | NUM_METHODS:
            return self.R("js_m", [self.ex(obj), N("str", v=name)] + a)
        if not IDENT_RE.fullmatch(name) or name in luau_dyn.LUAU_KW:
            if not self.pure(obj): self.err(n, f"method name {name} is a Luau keyword: call it on a plain variable")
            return N("call", fn=self.member(self.ex(obj), name), args=[self.ex(obj)] + a)
        return N("mcall", obj=self.ex(obj), name=name, args=a)

    def new(self, n):
        c = unwrap(n["expression"]); a = self.args(n.get("arguments") or [])
        if c["kind"] != "Identifier": self.err(n, "`new` needs a class name declared in this file")
        g = c["text"]
        if g not in self.user_names:
            if g == "Map": return self.R("js_map", a, "js_coll")
            if g == "Set": return self.R("js_setnew", a, "js_coll")
            if g in ("Error", "TypeError", "RangeError"): return self.R("js_error", (a or [N("nil")])[:1] + [N("str", v=g)])
            if g == "Array": self.err(n, "new Array(n) is supported only as new Array(n).fill(v)")
            if g in FORBIDDEN: self.err(n, f"{g}: {FORBIDDEN[g]}")
            if g in ("Object", "String", "Number", "Boolean"): self.err(n, f"new {g}() is not supported")
        return N("call", fn=N("attr", obj=N("var", name=mangle(g)), name="new"), args=a)

    def logical(self, op, l, r):
        tl = self.ty(l)
        if op == "QuestionQuestionToken":
            if tl.rstrip("?") in ("num", "str", "obj", "arr", "fn", "map", "set"): return N("or", l=self.ex(l), r=self.ex(r))
            if self.pure(l): return N("cond", cond=N("bin", op="~=", l=self.ex(l), r=N("nil")), a=self.ex(l), b=self.ex(r))
            return self.R("js_nullish", [self.ex(l), N("lambda", params=[], body=[N("return", values=[self.ex(r)])])])
        isand = op == "AmpersandAmpersandToken"
        if tl in NATIVE_TRUTHY: return N("and" if isand else "or", l=self.ex(l), r=self.ex(r))
        if self.pure(l):
            c = self.R("js_truthy", [self.ex(l)])
            return N("cond", cond=c, a=self.ex(r) if isand else self.ex(l), b=self.ex(l) if isand else self.ex(r))
        return self.R("js_and" if isand else "js_or", [self.ex(l), N("lambda", params=[], body=[N("return", values=[self.ex(r)])])])

    def binop(self, op, l, r):
        if op in ("AmpersandAmpersandToken", "BarBarToken", "QuestionQuestionToken"): return self.logical(op, l, r)
        tl, tr = self.ty(l), self.ty(r)
        if op == "PlusToken":
            if tl == "num" and tr == "num": return N("bin", op="+", l=self.ex(l), r=self.ex(r))
            if tl == "str" or tr == "str": return N("bin", op="..", l=self.tostr(l), r=self.tostr(r))
            return self.R("js_add", [self.ex(l), self.ex(r)])
        if op in ARITH: return N("bin", op=ARITH[op], l=self.ex(l), r=self.ex(r))
        if op == "PercentToken": return N("call", fn=N("var", name="math.fmod"), args=[self.ex(l), self.ex(r)])
        if op in CMP: return N("bin", op=CMP[op], l=self.ex(l), r=self.ex(r))
        if op in ("EqualsEqualsToken", "ExclamationEqualsToken"):
            ne = op == "ExclamationEqualsToken"
            isnull = lambda x: unwrap(x)["kind"] == "NullKeyword" or (unwrap(x)["kind"] == "Identifier" and unwrap(x)["text"] == "undefined")
            if isnull(l) or isnull(r) or tl == tr and tl in ("num", "str", "bool") or \
                    {tl.rstrip("?"), tr.rstrip("?")} & {"obj", "arr", "fn", "map", "set"}:
                return N("bin", op="~=" if ne else "==", l=self.ex(l), r=self.ex(r))
            x = self.R("js_looseeq", [self.ex(l), self.ex(r)])
            return N("not", e=x) if ne else x
        if op in BITS:
            ul, ur = unwrap(l), unwrap(r)
            if op == "BarToken" and ur["kind"] == "NumericLiteral" and ur["value"] == 0: return self.R("js_i32", [self.ex(l)], "js_bits")
            return self.R(BITS[op], [self.ex(l), self.ex(r)], "js_bits")
        if op == "InstanceOfKeyword":
            c = unwrap(r)
            if c["kind"] == "Identifier" and c["text"] not in self.user_names:
                if c["text"] == "Array": return self.R("js_isarray", [self.ex(l)])
                if c["text"] in ("Error", "TypeError", "RangeError"): return self.R("js_iserror", [self.ex(l)])
                self.err(r, f"instanceof {c['text']} is not supported")
            return N("call", fn=N("var", name="R.isinstance"), args=[self.ex(l), self.ex(r)], helper="isinstance")
        if op == "InKeyword": return self.R("js_in", [self.ex(l), self.ex(r)])
        if op == "CommaToken": self.err(l, "the comma operator is not supported")
        self.err(l, f"operator {op} is not supported")


# ---------------- runtime helpers (registered into luau_dyn.HELPERS; names prefixed js_) ----------------
JS_HELPERS = {
    "js_base": ((), r"""local JSArray = {}
JSArray.__index = JSArray
R.JSArray = JSArray
local JSError = {}
JSError.__index = JSError
R.JSError = JSError
local JSS, JSN = {}, {}
R.JSS = JSS
R.JSN = JSN
function R.js_arr(t) return setmetatable(t, JSArray) end
function R.js_numstr(x)
	if x ~= x then return "NaN" end
	if x == math.huge then return "Infinity" elseif x == -math.huge then return "-Infinity" end
	if x == 0 then return "0" end
	if x % 1 == 0 and math.abs(x) < 1e21 then return string.format("%.0f", x) end
	local s = ""
	for p = 1, 17 do s = string.format("%." .. (p - 1) .. "e", x) if tonumber(s) == x then break end end
	local sign, d1, rest, e = string.match(s, "^(-?)(%d)%.?(%d*)e([-+]%d+)$")
	local digits = string.gsub(d1 .. rest, "0+$", "")
	if digits == "" then digits = "0" end
	local n, k = tonumber(e) + 1, #digits
	if k <= n and n <= 21 then return sign .. digits .. string.rep("0", n - k) end
	if 0 < n and n <= 21 then return sign .. string.sub(digits, 1, n) .. "." .. string.sub(digits, n + 1) end
	if -6 < n and n <= 0 then return sign .. "0." .. string.rep("0", -n) .. digits end
	local ex = n - 1
	local es = if ex >= 0 then "+" .. ex else tostring(ex)
	if k == 1 then return sign .. digits .. "e" .. es end
	return sign .. string.sub(digits, 1, 1) .. "." .. string.sub(digits, 2) .. "e" .. es
end
function R.js_str(v)
	local t = type(v)
	if t == "string" then return v end
	if t == "number" then return R.js_numstr(v) end
	if v == nil then return "undefined" end
	if t == "boolean" then return if v then "true" else "false" end
	if t == "table" then
		local mt = getmetatable(v)
		if mt == JSArray then
			local p = {}
			for i = 1, #v do p[i] = if v[i] == nil then "" else R.js_str(v[i]) end
			return table.concat(p, ",")
		end
		if mt == JSError then return if v.message == "" then v.name else v.name .. ": " .. v.message end
		local f = v.toString
		if type(f) == "function" then return f(v) end
		return "[object Object]"
	end
	return "function"
end
function R.js_truthy(v) return v ~= nil and v ~= false and v ~= 0 and v == v and v ~= "" end
function R.js_tonum(v)
	local t = type(v)
	if t == "number" then return v end
	if t == "boolean" then return if v then 1 else 0 end
	if t == "string" then
		local s = string.match(v, "^%s*(.-)%s*$")
		if s == "" then return 0 end
		if s == "Infinity" or s == "+Infinity" then return math.huge elseif s == "-Infinity" then return -math.huge end
		if string.find(s, "^0[xX]%x+$") then return tonumber(s) end
		if string.find(s, "^[-+]?%d+%.?%d*$") or string.find(s, "^[-+]?%.%d+$") or string.find(s, "^[-+]?%d+%.?%d*[eE][-+]?%d+$") or string.find(s, "^[-+]?%.%d+[eE][-+]?%d+$") then
			local sign = 1
			if string.sub(s, 1, 1) == "-" then sign = -1 s = string.sub(s, 2) elseif string.sub(s, 1, 1) == "+" then s = string.sub(s, 2) end
			return sign * (tonumber(s) :: number)
		end
		return 0 / 0
	end
	return 0 / 0
end
function R.js_add(a, b)
	local ta, tb = type(a), type(b)
	if ta == "number" and tb == "number" then return a + b end
	if ta == "string" or tb == "string" or ta == "table" or tb == "table" then return R.js_str(a) .. R.js_str(b) end
	return R.js_tonum(a) + R.js_tonum(b)
end
function R.js_looseeq(a, b)
	if a == b then return true end
	local ta, tb = type(a), type(b)
	if ta == tb or a == nil or b == nil then return false end
	if ta == "boolean" then return R.js_looseeq(if a then 1 else 0, b) end
	if tb == "boolean" then return R.js_looseeq(a, if b then 1 else 0) end
	if ta == "number" and tb == "string" then return a == R.js_tonum(b) end
	if ta == "string" and tb == "number" then return R.js_tonum(a) == b end
	if ta == "table" and (tb == "string" or tb == "number") then return R.js_looseeq(R.js_str(a), b) end
	if tb == "table" and (ta == "string" or ta == "number") then return R.js_looseeq(a, R.js_str(b)) end
	return false
end
function R.js_typeof(v)
	if v == nil then return "undefined" end
	local t = type(v)
	if t == "table" then return "object" end
	return t
end
function R.js_and(a, f) if R.js_truthy(a) then return f() end return a end
function R.js_or(a, f) if R.js_truthy(a) then return a end return f() end
function R.js_nullish(a, f) if a == nil then return f() end return a end
function R.js_key(k)
	if type(k) == "number" then return R.js_numstr(k) end
	if type(k) == "boolean" or k == nil then return R.js_str(k) end
	return k
end
function R.js_get(o, k)
	if type(o) == "string" then
		if k == "length" then return #o end
		if type(k) == "number" then
			if k < 0 or k >= #o or k % 1 ~= 0 then return nil end
			return string.sub(o, k + 1, k + 1)
		end
		return nil
	end
	if getmetatable(o) == JSArray then
		if type(k) == "number" then return o[k + 1] end
		if k == "length" then return #o end
	end
	return o[R.js_key(k)]
end
function R.js_set(o, k, v)
	if getmetatable(o) == JSArray then
		if type(k) == "number" then o[k + 1] = v return end
		if k == "length" then for i = #o, v + 1, -1 do o[i] = nil end return end
	end
	o[R.js_key(k)] = v
end
function R.js_len(o)
	if type(o) == "string" or getmetatable(o) == JSArray then return #o end
	return o.length
end
function R.js_isarray(o) return getmetatable(o) == JSArray end
function R.js_error(msg, name) return setmetatable({name = name or "Error", message = if msg == nil then "" else R.js_str(msg)}, JSError) end
function R.js_iserror(o) return type(o) == "table" and getmetatable(o) == JSError end
function R.js_in(k, o)
	if getmetatable(o) == JSArray then
		if type(k) == "number" then return k >= 0 and k < #o and k % 1 == 0 end
		return k == "length"
	end
	return o[R.js_key(k)] ~= nil
end
local function relidx(i, n, default)
	if i == nil then return default end
	i = R.js_tonum(i)
	if i ~= i then i = 0 end
	i = if i < 0 then math.ceil(i) else math.floor(i)
	if i < 0 then return math.max(0, n + i) end
	return math.min(i, n)
end
R.relidx = relidx
-- arrays: 0-based in JS, stored 1-based; callbacks receive `this` (nil) first like every JS function in the port
function JSArray.push(t, ...)
	local n = #t
	for i = 1, select("#", ...) do t[n + i] = (select(i, ...)) end
	return #t
end
function JSArray.pop(t)
	local n = #t
	if n == 0 then return nil end
	local v = t[n]
	t[n] = nil
	return v
end
function JSArray.shift(t) if #t == 0 then return nil end return table.remove(t, 1) end
function JSArray.unshift(t, ...)
	local a = {...}
	for i = #a, 1, -1 do table.insert(t, 1, a[i]) end
	return #t
end
function JSArray.slice(t, s, e)
	local n = #t
	s = relidx(s, n, 0) e = relidx(e, n, n)
	local o = {}
	for i = s + 1, e do o[#o + 1] = t[i] end
	return R.js_arr(o)
end
function JSArray.splice(t, s, dc, ...)
	local n = #t
	s = relidx(s, n, 0)
	dc = if dc == nil then n - s else math.min(math.max(math.floor(R.js_tonum(dc)), 0), n - s)
	local removed = {}
	for i = 1, dc do removed[i] = table.remove(t, s + 1) end
	local items = {...}
	for i = #items, 1, -1 do table.insert(t, s + 1, items[i]) end
	return R.js_arr(removed)
end
function JSArray.indexOf(t, v, from)
	for i = relidx(from, #t, 0) + 1, #t do if t[i] == v then return i - 1 end end
	return -1
end
function JSArray.lastIndexOf(t, v)
	for i = #t, 1, -1 do if t[i] == v then return i - 1 end end
	return -1
end
function JSArray.includes(t, v)
	for i = 1, #t do local x = t[i] if x == v or (x ~= x and v ~= v) then return true end end
	return false
end
function JSArray.join(t, sep)
	sep = if sep == nil then "," else sep
	local p = {}
	for i = 1, #t do p[i] = if t[i] == nil then "" else R.js_str(t[i]) end
	return table.concat(p, sep)
end
function JSArray.toString(t) return JSArray.join(t) end
function JSArray.reverse(t)
	local n = #t
	for i = 1, n // 2 do t[i], t[n - i + 1] = t[n - i + 1], t[i] end
	return t
end
function JSArray.concat(t, ...)
	local o = table.clone(t)
	for i = 1, select("#", ...) do
		local a = select(i, ...)
		if getmetatable(a) == JSArray then for k = 1, #a do o[#o + 1] = a[k] end else o[#o + 1] = a end
	end
	return R.js_arr(o)
end
function JSArray.map(t, f) local o = {} for i = 1, #t do o[i] = f(nil, t[i], i - 1, t) end return R.js_arr(o) end
function JSArray.filter(t, f)
	local o = {}
	for i = 1, #t do local v = t[i] if R.js_truthy(f(nil, v, i - 1, t)) then o[#o + 1] = v end end
	return R.js_arr(o)
end
function JSArray.forEach(t, f) for i = 1, #t do f(nil, t[i], i - 1, t) end end
function JSArray.some(t, f) for i = 1, #t do if R.js_truthy(f(nil, t[i], i - 1, t)) then return true end end return false end
function JSArray.every(t, f) for i = 1, #t do if not R.js_truthy(f(nil, t[i], i - 1, t)) then return false end end return true end
function JSArray.find(t, f) for i = 1, #t do if R.js_truthy(f(nil, t[i], i - 1, t)) then return t[i] end end return nil end
function JSArray.findIndex(t, f) for i = 1, #t do if R.js_truthy(f(nil, t[i], i - 1, t)) then return i - 1 end end return -1 end
function JSArray.reduce(t, f, ...)
	local i, acc = 1, ...
	if select("#", ...) == 0 then
		if #t == 0 then error("TypeError: Reduce of empty array with no initial value", 2) end
		acc = t[1] i = 2
	end
	for k = i, #t do acc = f(nil, acc, t[k], k - 1, t) end
	return acc
end
function JSArray.fill(t, v, s, e)
	local n = #t
	for i = relidx(s, n, 0) + 1, relidx(e, n, n) do t[i] = v end
	return t
end
function JSArray.at(t, i) i = math.floor(i) if i < 0 then i += #t end return t[i + 1] end
function JSArray.keys(t) local o = {} for i = 1, #t do o[i] = i - 1 end return R.js_arr(o) end
function JSArray.entries(t) local o = {} for i = 1, #t do o[i] = R.js_arr({i - 1, t[i]}) end return R.js_arr(o) end
function JSArray.sort(t, cmp)
	-- stable bottom-up merge sort (JS sort is stable since ES2019); default order compares String(x)
	local gt
	if cmp == nil then gt = function(a, b) return R.js_str(a) > R.js_str(b) end
	else gt = function(a, b) return R.js_tonum(cmp(nil, a, b)) > 0 end end
	local n = #t
	local a, b = table.clone(t), {}
	local w = 1
	while w < n do
		local i = 1
		while i <= n do
			local mid, hi = math.min(i + w, n + 1), math.min(i + 2 * w, n + 1)
			local l, r, k = i, mid, i
			while l < mid and r < hi do
				if gt(a[l], a[r]) then b[k] = a[r] r += 1 else b[k] = a[l] l += 1 end
				k += 1
			end
			while l < mid do b[k] = a[l] l += 1 k += 1 end
			while r < hi do b[k] = a[r] r += 1 k += 1 end
			i += 2 * w
		end
		a, b = b, a
		w *= 2
	end
	for i = 1, n do t[i] = a[i] end
	return t
end
-- strings: byte strings (JS indexes UTF-16 code units: identical for ASCII)
function JSS.charAt(s, i) i = i or 0 if i < 0 or i >= #s then return "" end return string.sub(s, i + 1, i + 1) end
function JSS.charCodeAt(s, i) i = i or 0 if i < 0 or i >= #s then return 0 / 0 end return string.byte(s, i + 1) end
function JSS.at(s, i) i = math.floor(i) if i < 0 then i += #s end if i < 0 or i >= #s then return nil end return string.sub(s, i + 1, i + 1) end
function JSS.indexOf(s, sub, from)
	local r = string.find(s, sub, math.max(0, from or 0) + 1, true)
	return if r then r - 1 else -1
end
function JSS.lastIndexOf(s, sub)
	for i = #s - #sub + 1, 1, -1 do if string.sub(s, i, i + #sub - 1) == sub then return i - 1 end end
	return -1
end
function JSS.includes(s, sub) return string.find(s, sub, 1, true) ~= nil end
function JSS.startsWith(s, p, pos) pos = pos or 0 return string.sub(s, pos + 1, pos + #p) == p end
function JSS.endsWith(s, p) return p == "" or string.sub(s, -#p) == p end
function JSS.slice(s, a, e)
	local n = #s
	a = relidx(a, n, 0) e = relidx(e, n, n)
	if a >= e then return "" end
	return string.sub(s, a + 1, e)
end
function JSS.substring(s, a, e)
	local n = #s
	local function c(x, d) if x == nil then return d end x = R.js_tonum(x) if x ~= x or x < 0 then return 0 end return math.min(math.floor(x), n) end
	a, e = c(a, 0), c(e, n)
	if a > e then a, e = e, a end
	return string.sub(s, a + 1, e)
end
function JSS.toUpperCase(s) return string.upper(s) end
function JSS.toLowerCase(s) return string.lower(s) end
function JSS.trim(s) return (string.match(s, "^%s*(.-)%s*$")) end
function JSS.trimStart(s) return (string.match(s, "^%s*(.*)$")) end
function JSS.trimEnd(s) return (string.match(s, "^(.-)%s*$")) end
function JSS.split(s, sep)
	local o = {}
	if sep == nil then return R.js_arr({s}) end
	if sep == "" then for i = 1, #s do o[i] = string.sub(s, i, i) end return R.js_arr(o) end
	local i = 1
	while true do
		local a, b = string.find(s, sep, i, true)
		if not a then o[#o + 1] = string.sub(s, i) break end
		o[#o + 1] = string.sub(s, i, a - 1)
		i = b + 1
	end
	return R.js_arr(o)
end
function JSS.repeat_(s, n) return string.rep(s, n) end
JSS["repeat"] = JSS.repeat_
function JSS.padStart(s, n, f)
	f = if f == nil then " " else f
	if #s >= n or f == "" then return s end
	local need = n - #s
	return string.sub(string.rep(f, math.ceil(need / #f)), 1, need) .. s
end
function JSS.padEnd(s, n, f)
	f = if f == nil then " " else f
	if #s >= n or f == "" then return s end
	local need = n - #s
	return s .. string.sub(string.rep(f, math.ceil(need / #f)), 1, need)
end
function JSS.concat(s, ...) local p = {s} for i = 1, select("#", ...) do p[#p + 1] = R.js_str((select(i, ...))) end return table.concat(p) end
function JSS.replace(s, a, b)
	if type(b) ~= "string" then error("RePort: replace() supports string replacements only", 2) end
	local i, j = string.find(s, a, 1, true)
	if not i then return s end
	return string.sub(s, 1, i - 1) .. b .. string.sub(s, j + 1)
end
function JSS.replaceAll(s, a, b)
	if a == "" then error("RePort: replaceAll with an empty pattern is not supported", 2) end
	local o, i = {}, 1
	while true do
		local x, y = string.find(s, a, i, true)
		if not x then o[#o + 1] = string.sub(s, i) break end
		o[#o + 1] = string.sub(s, i, x - 1) .. b
		i = y + 1
	end
	return table.concat(o)
end
function JSS.toString(s) return s end
function JSN.toFixed(x, d)
	d = d or 0
	if x ~= x then return "NaN" end
	if math.abs(x) >= 1e21 then return R.js_numstr(x) end
	return string.format("%." .. d .. "f", x)
end
function JSN.toString(x, radix)
	if radix == nil or radix == 10 then return R.js_numstr(x) end
	if x % 1 ~= 0 then error("RePort: toString(radix) supports integers only", 2) end
	local neg, n, digits = x < 0, math.abs(x), "0123456789abcdefghijklmnopqrstuvwxyz"
	if n == 0 then return "0" end
	local o = ""
	while n > 0 do local r = n % radix o = string.sub(digits, r + 1, r + 1) .. o n = (n - r) / radix end
	return (if neg then "-" else "") .. o
end
function R.js_m(o, name, ...)
	local t = type(o)
	if t == "string" then
		local f = JSS[name]
		if f == nil then error("TypeError: string method " .. name .. " is not supported", 2) end
		return f(o, ...)
	end
	if t == "number" then return JSN[name](o, ...) end
	local f = o[name]
	if f == nil and name == "toString" then return R.js_str(o) end
	return f(o, ...)
end
function R.js_keys(o)
	local out = {}
	if getmetatable(o) == JSArray then
		for i = 1, #o do out[i] = R.js_numstr(i - 1) end
		return R.js_arr(out)
	end
	local ints, strs = {}, {}
	for k in pairs(o) do
		local s = R.js_key(k)
		local n = tonumber(s)
		if n and n >= 0 and n % 1 == 0 and R.js_numstr(n) == s then ints[#ints + 1] = n else strs[#strs + 1] = s end
	end
	table.sort(ints)
	table.sort(strs)
	for _, n in ints do out[#out + 1] = R.js_numstr(n) end
	for _, s in strs do out[#out + 1] = s end
	return R.js_arr(out)
end
function R.js_values(o) local ks, out = R.js_keys(o), {} for i = 1, #ks do out[i] = R.js_get(o, ks[i]) end return R.js_arr(out) end
function R.js_entries(o) local ks, out = R.js_keys(o), {} for i = 1, #ks do out[i] = R.js_arr({ks[i], R.js_get(o, ks[i])}) end return R.js_arr(out) end
function R.js_assign(t, ...)
	for i = 1, select("#", ...) do
		local s = select(i, ...)
		if s ~= nil then for k, v in pairs(s) do t[k] = v end end
	end
	return t
end
function R.js_of(x): any
	local i = 0
	if type(x) == "string" then
		return function() i += 1 if i <= #x then return i, string.sub(x, i, i) end return nil end
	end
	local mt = getmetatable(x)
	if mt ~= nil and mt.__jsiter then return mt.__jsiter(x) end
	return function() i += 1 local v = x[i] if v ~= nil then return i, v end return nil end
end
function R.js_spread(...)
	local o = {}
	for i = 1, select("#", ...) do
		local s = select(i, ...)
		if type(s) == "table" and getmetatable(s) == nil then for k = 1, #s do o[#o + 1] = s[k] end
		else for _, v in R.js_of(s) do o[#o + 1] = v end end
	end
	return R.js_arr(o)
end
function R.js_from(x, f)
	local o = {}
	if type(x) == "table" and getmetatable(x) == nil and x.length ~= nil then
		for i = 1, x.length do o[i] = if f then f(nil, nil, i - 1) else nil end
	else
		local i = 0
		for _, v in R.js_of(x) do i += 1 o[i] = if f then f(nil, v, i - 1) else v end
	end
	return R.js_arr(o)
end
function R.js_filled(n, v) local o = table.create(n, v) return R.js_arr(o) end
local function inspect(v, top)
	local t = type(v)
	if t == "string" then return if top then v else "'" .. v .. "'" end
	if t == "number" and v == 0 and 1 / v < 0 then return "-0" end
	if t == "table" then
		local mt = getmetatable(v)
		if mt == JSArray then
			if #v == 0 then return "[]" end
			local p = {}
			for i = 1, #v do p[i] = inspect(v[i], false) end
			return "[ " .. table.concat(p, ", ") .. " ]"
		end
		if mt == JSError or (mt ~= nil and mt.__jsiter) then return R.js_str(v) end
		local keys = R.js_keys(v)
		local prefix = if mt ~= nil and mt.__name then mt.__name .. " " else ""
		if #keys == 0 then return prefix .. "{}" end
		local p = {}
		for i = 1, #keys do p[i] = keys[i] .. ": " .. inspect(v[keys[i]], false) end
		return prefix .. "{ " .. table.concat(p, ", ") .. " }"
	end
	return R.js_str(v)
end
function R.js_log(...)
	local p = table.pack(...)
	local o = {}
	for i = 1, p.n do o[i] = inspect(p[i], true) end
	print(table.concat(o, " "))
end"""),
    "js_bits": ((), r"""-- JS bitwise operators work on ToInt32/ToUint32 of their operands
function R.js_i32(x)
	if type(x) ~= "number" then x = tonumber(x) or 0 end
	if x ~= x or x == math.huge or x == -math.huge then return 0 end
	x = if x < 0 then math.ceil(x) else math.floor(x)
	x = x % 4294967296
	if x >= 2147483648 then x -= 4294967296 end
	return x
end
function R.js_u32(x) local v = R.js_i32(x) if v < 0 then v += 4294967296 end return v end
function R.js_band(a, b) return R.js_i32(bit32.band(R.js_u32(a), R.js_u32(b))) end
function R.js_bor(a, b) return R.js_i32(bit32.bor(R.js_u32(a), R.js_u32(b))) end
function R.js_bxor(a, b) return R.js_i32(bit32.bxor(R.js_u32(a), R.js_u32(b))) end
function R.js_bnot(a) return R.js_i32(bit32.bnot(R.js_u32(a))) end
function R.js_shl(a, b) return R.js_i32(bit32.lshift(R.js_u32(a), R.js_u32(b) % 32)) end
function R.js_sar(a, b) return R.js_i32(bit32.arshift(R.js_u32(a), R.js_u32(b) % 32)) end
function R.js_shr(a, b) return bit32.rshift(R.js_u32(a), R.js_u32(b) % 32) end"""),
    "js_math": (("js_bits",), r"""function R.js_round(x) local f = math.floor(x) if x - f >= 0.5 then return f + 1 end return f end
function R.js_trunc(x) if x >= 0 then return math.floor(x) end return math.ceil(x) end
function R.js_sign(x) if x > 0 then return 1 elseif x < 0 then return -1 end return x end
function R.js_min(...)
	local m = math.huge
	for i = 1, select("#", ...) do local v = select(i, ...) if v ~= v then return v end if v < m then m = v end end
	return m
end
function R.js_max(...)
	local m = -math.huge
	for i = 1, select("#", ...) do local v = select(i, ...) if v ~= v then return v end if v > m then m = v end end
	return m
end
function R.js_imul(a, b)
	a, b = R.js_u32(a), R.js_u32(b)
	local ah, al, bh, bl = bit32.rshift(a, 16), bit32.band(a, 65535), bit32.rshift(b, 16), bit32.band(b, 65535)
	return R.js_i32(al * bl + ((ah * bl + al * bh) % 65536) * 65536)
end
function R.js_hypot(a, b) return math.sqrt(a * a + b * b) end"""),
    "js_num": (("js_base",), r"""function R.js_parseint(s, radix)
	s = string.match(R.js_str(s), "^%s*(.-)%s*$")
	local sign = 1
	local c = string.sub(s, 1, 1)
	if c == "-" or c == "+" then if c == "-" then sign = -1 end s = string.sub(s, 2) end
	radix = if radix == nil then 0 else math.floor(R.js_tonum(radix))
	if radix ~= radix then radix = 0 end
	if (radix == 0 or radix == 16) and string.find(s, "^0[xX]") then s = string.sub(s, 3) radix = 16 end
	if radix == 0 then radix = 10 end
	if radix < 2 or radix > 36 then return 0 / 0 end
	local v, any = 0, false
	for i = 1, #s do
		local d = tonumber(string.sub(s, i, i), 36)
		if d == nil or d >= radix then break end
		v = v * radix + d any = true
	end
	if not any then return 0 / 0 end
	return sign * v
end
function R.js_parsefloat(s)
	s = string.match(R.js_str(s), "^%s*(.-)%s*$")
	local m = string.match(s, "^[-+]?Infinity")
	if m then return if string.sub(m, 1, 1) == "-" then -math.huge else math.huge end
	m = string.match(s, "^[-+]?%d*%.?%d*[eE][-+]?%d+") or string.match(s, "^[-+]?%d*%.?%d*")
	local v = R.js_tonum(m)
	if m == "" or m == "+" or m == "-" or m == "." then return 0 / 0 end
	return v
end
function R.js_isnan(x) x = R.js_tonum(x) return x ~= x end
function R.js_isfinite(x) x = R.js_tonum(x) return x == x and x ~= math.huge and x ~= -math.huge end
function R.js_numisnan(x) return type(x) == "number" and x ~= x end
function R.js_numisfinite(x) return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge end
function R.js_isinteger(x) return R.js_numisfinite(x) and x % 1 == 0 end"""),
    "js_class": ((), r"""function R.js_class(name, base)
	local c = {}
	c.__index = c
	c.__name = name
	if base then setmetatable(c, {__index = base}) end
	c.new = function(...) local o = setmetatable({}, c) c.constructor(o, ...) return o end
	return c
end"""),
    "js_coll": (("js_base",), r"""-- Map/Set keep insertion order like JS; keys/values/entries return arrays (JS returns iterators)
local JSMap = {}
JSMap.__index = JSMap
JSMap.__name = "Map"
R.JSMap = JSMap
local JSSet = {}
JSSet.__index = JSSet
JSSet.__name = "Set"
R.JSSet = JSSet
JSMap.__jsiter = function(m) local i = 0 return function() i += 1 if i <= #m._k then return i, R.js_arr({m._k[i], m._v[i]}) end return nil end end
JSSet.__jsiter = function(m) local i = 0 return function() i += 1 if i <= #m._k then return i, m._k[i] end return nil end end
function R.js_map(init)
	local m = setmetatable({_k = {}, _v = {}, _i = {}, size = 0}, JSMap)
	if init ~= nil then for _, e in R.js_of(init) do JSMap.set(m, e[1], e[2]) end end
	return m
end
function JSMap.get(m, k) local i = m._i[k] if i then return m._v[i] end return nil end
function JSMap.set(m, k, v)
	local i = m._i[k]
	if i then m._v[i] = v else local n = #m._k + 1 m._k[n] = k m._v[n] = v m._i[k] = n m.size = n end
	return m
end
function JSMap.has(m, k) return m._i[k] ~= nil end
function JSMap.delete(m, k)
	local i = m._i[k]
	if not i then return false end
	table.remove(m._k, i) table.remove(m._v, i) m._i[k] = nil
	for j = i, #m._k do m._i[m._k[j]] = j end
	m.size = #m._k
	return true
end
function JSMap.clear(m) table.clear(m._k) table.clear(m._v) table.clear(m._i) m.size = 0 end
function JSMap.forEach(m, f) for i = 1, #m._k do f(nil, m._v[i], m._k[i], m) end end
function JSMap.keys(m) return R.js_arr(table.clone(m._k)) end
function JSMap.values(m) local o = {} for i = 1, #m._k do o[i] = m._v[i] end return R.js_arr(o) end
function JSMap.entries(m) local o = {} for i = 1, #m._k do o[i] = R.js_arr({m._k[i], m._v[i]}) end return R.js_arr(o) end
function R.js_setnew(init)
	local s = setmetatable({_k = {}, _i = {}, size = 0}, JSSet)
	if init ~= nil then for _, v in R.js_of(init) do JSSet.add(s, v) end end
	return s
end
function JSSet.add(s, v) if s._i[v] == nil then local n = #s._k + 1 s._k[n] = v s._i[v] = n s.size = n end return s end
function JSSet.has(s, v) return s._i[v] ~= nil end
function JSSet.delete(s, v)
	local i = s._i[v]
	if not i then return false end
	table.remove(s._k, i) s._i[v] = nil
	for j = i, #s._k do s._i[s._k[j]] = j end
	s.size = #s._k
	return true
end
function JSSet.clear(s) table.clear(s._k) table.clear(s._i) s.size = 0 end
function JSSet.forEach(s, f) for i = 1, #s._k do f(nil, s._k[i], s._k[i], s) end end
function JSSet.values(s) return R.js_arr(table.clone(s._k)) end
JSSet.keys = JSSet.values
function JSSet.entries(s) local o = {} for i = 1, #s._k do o[i] = R.js_arr({s._k[i], s._k[i]}) end return R.js_arr(o) end"""),
}
_clash = set(JS_HELPERS) & (set(luau_dyn.HELPERS) - set(JS_HELPERS))
assert not _clash, f"helper name clash with luau_dyn: {_clash}"
for _k, _v in JS_HELPERS.items():
    luau_dyn.HELPERS.setdefault(_k, _v)


# ---------------- driver ----------------
def parse(src: str, lang: str):
    """Runs report/js_ast.js under node. Returns (result, None) or (None, error diagnostic)."""
    node = core.which("node")
    if not node: return None, {"level": "error", "line": 0, "msg": "node not installed (tools/node; see tools.lock.json)"}
    if not (TS_DIR / "package.json").exists():
        return None, {"level": "error", "line": 0, "msg": f"TypeScript compiler not found at {TS_DIR} (see tools.lock.json)"}
    r = subprocess.run([node, str(AST_JS), str(TS_DIR), lang], input=src.encode("utf-8"), capture_output=True, timeout=300)
    if r.returncode != 0:
        return None, {"level": "error", "line": 0, "msg": "TypeScript parser failed: " + r.stderr.decode("utf-8", "replace")[-600:]}
    return json.loads(r.stdout.decode("utf-8")), None


def _compile(src: str, name: str, lang: str, trust_types: bool = True):
    """trust_types=False forces the dynamic helpers everywhere (used by tests to check both lowering paths)."""
    from . import luau_dyn as ld
    res, perr = parse(src, lang)
    if perr: return None, None, [perr]
    diags = []
    syntax = [d for d in res["diagnostics"] if d["phase"] == "syntax"]
    for d in syntax: diags.append({"level": "error", "line": d["line"], "msg": f"syntax error: {d['msg']}"})
    if syntax: return None, None, diags
    types = [d for d in res["diagnostics"] if d["phase"] == "types"]
    for d in types:
        diags.append({"level": "warning", "line": d["line"], "msg": f"type checker (TS{d['code']}): {d['msg']}"})
    if not res["types_trusted"]:
        diags.append({"level": "info", "line": 0, "msg": f"{len(types)} type-checker diagnostic(s): static types are not trusted, "
                      "every +, condition, index and method call uses the dynamic JS-semantics helpers"})
    front = JSFront(lang, res["types_trusted"] and trust_types)
    mod = front.module(res["ast"], name)
    diags += front.diags
    doc = uir.new({"lang": mod["lang"], "module": name, "parser": "typescript compiler API 5.9 (tools/typescript)",
                   "types_trusted": res["types_trusted"]})
    doc["code"]["modules"].append(mod)
    doc["diagnostics"] = diags
    errs = uir.validate(doc)
    if errs: raise AssertionError("frontend produced invalid UIR: " + "; ".join(errs[:5]))
    if any(d["level"] == "error" for d in diags): return None, doc, diags
    return ld.emit_module(mod, None), doc, diags


def compile_js(src: str, name: str = "main"):
    """JavaScript (ES2020 subset) -> (luau_source_or_None, uir_document_or_None, diagnostics)."""
    return _compile(src, name, "js")


def compile_ts(src: str, name: str = "main"):
    """TypeScript (strict, types erased after use) -> (luau_source_or_None, uir_document_or_None, diagnostics)."""
    return _compile(src, name, "ts")
