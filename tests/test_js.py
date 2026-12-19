"""V5 §10-11: JavaScript and TypeScript frontends (TypeScript compiler API -> UIR dyn-1 -> Luau)."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import cli, core, equivalence, jsfront, uir  # noqa: E402

NODE = core.which("node")
TS = (jsfront.TS_DIR / "package.json").exists()
LUAU = core.which("luau")


def errors(d):
    return [x for x in d if x["level"] == "error"]


@unittest.skipUnless(NODE and TS, "needs node and TypeScript (tools/node, tools/typescript)")
class Lowering(unittest.TestCase):
    def test_typed_operators_use_native_luau(self):
        code, doc, d = jsfront.compile_ts(
            "export function f(a: number, b: number, s: string, xs: number[]): string {\n"
            "  const n = a + b; const i = xs[a] | 0; return s + n + xs.length + `${i}`;\n}\n", "m")
        self.assertIsNotNone(code, d)
        self.assertEqual(uir.validate(doc), [])
        self.assertIn("n = a + b", code)
        self.assertIn("R.js_i32(xs[a + 1])", code)
        self.assertIn("#xs", code)
        self.assertNotIn("R.js_add(", code[code.index("\nlocal f\n"):])  # module body (helpers are emitted above it)
        self.assertIn("return {f = function(...)", code)  # exported functions are wrapped (no receiver)

    def test_untyped_operators_use_js_helpers(self):
        code, _, d = jsfront.compile_js("export function f(a, b) { if (a) return a + b; return a % b; }\n", "m")
        self.assertIsNotNone(code, d)
        for frag in ("R.js_truthy(a)", "R.js_add(a, b)", "math.fmod(a, b)"):
            self.assertIn(frag, code)

    def test_classes_and_this_convention(self):
        code, _, d = jsfront.compile_js("class A { m(x) { return x; } }\nclass B extends A { constructor() { super(); this.v = 1; } }\n"
                                        "const f = () => this;\nnew B().m(2);\n", "m")
        self.assertIsNotNone(code, d)
        for frag in ('A = R.js_class("A", nil)', "function A.m(this, x)", "A.constructor(this)", "B.new():m(2)", "function(__a)"):
            self.assertIn(frag, code)

    def test_for_loop_with_continue_runs_incrementor(self):
        code, _, d = jsfront.compile_js("let s = 0;\nfor (let i = 0; i < 4; i++) { if (i === 1) continue; s += i; }\n", "m")
        self.assertIsNotNone(code, d)
        self.assertIn("__first", code)

    def test_unsupported_constructs_are_located_errors(self):
        src = ("const el = document.getElementById('x');\n"        # 1 DOM
               "setTimeout(() => {}, 10);\n"                         # 2 timer
               "const fs = require('fs');\n"                         # 3 node
               "const r = Math.random();\n"                          # 4 non-deterministic
               "async function g() { await 1; }\n"                   # 5 async
               "class C { get v() { return 1; } }\n"                 # 6 getter
               "eval('1');\n"                                        # 7 eval
               "const t = Date.now();\n"                             # 8 wall clock
               "loop: for (;;) { break loop; }\n"                    # 9 label
               "const re = /a+/;\n"                                  # 10 regex
               "function* gen() { yield 1; }\n")                     # 11 generator
        code, _, d = jsfront.compile_js(src, "m")
        self.assertIsNone(code)
        lines = {x["line"] for x in errors(d)}
        self.assertTrue(set(range(1, 12)) <= lines, sorted(lines))
        msgs = " ".join(x["msg"] for x in errors(d))
        for frag in ("DOM", "timer", "Node.js", "non-deterministic", "async", "getters", "eval", "Date", "label", "regular", "generators"):
            self.assertIn(frag, msgs)

    def test_imports_and_syntax_errors(self):
        code, _, d = jsfront.compile_ts("import { x } from './other';\nexport const y = x;\n", "m")
        self.assertIsNone(code)
        self.assertEqual(errors(d)[0]["line"], 1)
        code, _, d = jsfront.compile_js("let = ;\n", "m")
        self.assertIsNone(code)
        self.assertTrue(errors(d) and errors(d)[0]["msg"].startswith("syntax error"))

    def test_for_let_closure_capture_is_rejected(self):
        code, _, d = jsfront.compile_js("const fs = [];\nfor (let i = 0; i < 3; i++) fs.push(() => i);\n", "m")
        self.assertIsNone(code)
        self.assertEqual(errors(d)[0]["line"], 2)

    def test_type_errors_disable_static_types(self):
        code, doc, d = jsfront.compile_ts("let n: number = 1;\nn = 'x' as any as number;\nconst s: string = 5;\nexport const z = n + 1;\n", "m")
        self.assertIsNotNone(code, d)
        self.assertTrue(any(x["level"] == "warning" and x["line"] == 3 for x in d))
        self.assertFalse(doc["source"]["types_trusted"])
        self.assertIn("R.js_add(n, 1)", code)

    def test_enums_fold_to_constants(self):
        code, _, d = jsfront.compile_ts("enum E { A = 2, B }\nexport function f(): number { return E.B; }\n", "m")
        self.assertIsNotNone(code, d)
        self.assertIn("return 3", code)
        self.assertIn('["3"] = "B"', code)  # reverse mapping keyed like JS property names


@unittest.skipUnless(NODE and TS and LUAU, "needs node, TypeScript and luau")
class Semantics(unittest.TestCase):
    def check(self, rel, lang):
        f = ROOT / rel
        src = f.read_text(encoding="utf-8")
        ref = equivalence.run_node_module(f, lang, "run").splitlines()
        self.assertGreater(len(ref), 5)
        for trust in (True, False):  # checker-typed fast paths and the all-dynamic helpers must both match node
            code, _, d = jsfront._compile(src, "sem", lang, trust)
            self.assertIsNotNone(code, errors(d))
            with tempfile.TemporaryDirectory() as t:
                m = Path(t) / "sem.luau"; m.write_text(code, encoding="utf-8")
                port = subprocess.run([LUAU, str(m)], capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()
            self.assertEqual(port, ref, f"trust_types={trust}")

    def test_js_semantics_match_node(self):
        self.check("fixtures/lang/js_semantics.js", "js")

    def test_ts_semantics_match_node(self):
        self.check("fixtures/lang/ts_semantics.ts", "ts")


@unittest.skipUnless(NODE and TS and LUAU, "needs node, TypeScript and luau")
class Examples(unittest.TestCase):
    def check(self, case, compile_fn, ref_fn, mutation):
        cfg = json.loads((ROOT / "examples" / case / "report.game.json").read_text(encoding="utf-8"))
        src_path = ROOT / "examples" / case / cfg["entry"]
        tr = cfg["trace"]
        ref = ref_fn(src_path, tr); ref["inputs"] = tr["inputs"]
        src = src_path.read_text(encoding="utf-8")
        self.assertEqual(src.count(mutation[0]), 1)
        with tempfile.TemporaryDirectory() as t:
            for s, want in ((src, "demonstrated"), (src.replace(*mutation), "incompatible")):
                code, doc, d = compile_fn(s, "game")
                self.assertIsNotNone(code, errors(d))
                self.assertEqual(uir.validate(doc), [])
                m = Path(t) / "game.luau"; m.write_text(code, encoding="utf-8")
                port = equivalence.run_luau_trace(m, cli.luau_trace_harness(tr)); port["inputs"] = tr["inputs"]
                self.assertEqual(equivalence.compare(ref, port)["verdict"], want)
        return ref

    def test_js_game_trace(self):
        ref = self.check("js_game", jsfront.compile_js, equivalence.run_js_trace, ("GRAVITY = 6", "GRAVITY = 7"))
        self.assertGreater(ref["frames"][-1]["score"], 0)

    def test_ts_game_trace_reaches_win(self):
        ref = self.check("ts_game", jsfront.compile_ts, equivalence.run_ts_trace, ("p.moving ? 2 : 1", "p.moving ? 3 : 1"))
        self.assertIn(3, {f["phase"] for f in ref["frames"]})  # Phase.Won


if __name__ == "__main__":
    unittest.main()
