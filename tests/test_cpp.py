"""V5 §7: C++ frontend (Clang JSON AST -> UIR dyn-1 -> Luau)."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import cli, core, cppfront, equivalence, uir  # noqa: E402

CLANG = core.which("clang++")
LUAU = core.which("luau")
GAME = ROOT / "examples/cpp_game"


def walk(n):
    if isinstance(n, dict):
        yield n
        for v in n.values(): yield from walk(v)
    elif isinstance(n, list):
        for v in n: yield from walk(v)


@unittest.skipUnless(CLANG, "needs clang++ (tools/llvm-mingw)")
class CppLowering(unittest.TestCase):
    def test_types_parse(self):
        f = cppfront.CppFront({}, b"", "")
        self.assertEqual((f.ty("unsigned int").bits, f.ty("unsigned int").signed), (32, False))
        self.assertEqual(f.ty("const std::vector<int> &").kind, "vector")
        t = f.ty("int[3][4]")
        self.assertEqual((t.kind, t.n, t.elem.kind, t.elem.n), ("carray", 3, "carray", 4))
        self.assertEqual(f.ty("std::array<float, 8>").elem.bits, 32)
        self.assertEqual(f.ty("int *").kind, "ptr")

    def test_lowering_produces_valid_uir_with_semantics_helpers(self):
        src = ("struct P { int x = 1; virtual int f() const { return x / 2; } };\nstruct Q : P { int f() const override { return 3; } };\n"
               "unsigned h(unsigned a) { return a * 3u; }\nfloat g(float a) { return a + 1.0f; }\n"
               "int k() { Q q; const P& p = q; return p.f() + (int)g(0.5f) % 2; }\n")
        code, doc, d = cppfront.compile_cpp(src, "t")
        self.assertIsNotNone(code, d)
        self.assertEqual(uir.validate(doc), [])
        mod = doc["code"]["modules"][0]
        self.assertEqual((mod["dialect"], mod["lang"]), ("dyn-1", "C++"))
        calls = {n["fn"]["name"] for n in walk(mod["body"]) if n.get("k") == "call" and n["fn"].get("k") == "var"}
        self.assertTrue({"R.idiv", "R.umul32", "R.f32", "R.imod", "R.class", "R.make"} <= calls, calls)
        self.assertTrue(any(n.get("k") == "mcall" and n["name"] == "f" for n in walk(mod["body"])))  # virtual dispatch
        self.assertEqual(set(mod["exports"]), {"h", "g", "k"})

    def test_rejected_features_have_line_numbers(self):
        src = ("#include <vector>\n"            # 1
               "int g(int* p) { return 0; }\n"  # 2 pointer parameter
               "void h(int& out) { out = 1; }\n"  # 3 non-const scalar reference
               "int k() { int* m = new int(3); delete m; return 0; }\n"  # 4 new/delete
               "int t() { try { throw 1; } catch (int) {} return 0; }\n"  # 5 exceptions
               "int v() { static int c = 0; return c; }\n"  # 6 static local
               "int y() { int i = 0; int j = i++; return j; }\n"  # 7 ++ in expression
               "union U { int a; float b; };\n"  # 8 union
               "int ext(int);\nint z() { return ext(1); }\n")  # 9 undefined external
        code, _, d = cppfront.compile_cpp(src, "bad")
        self.assertIsNone(code)
        errs = {x["line"] for x in d if x["level"] == "error"}
        self.assertTrue({2, 3, 4, 5, 6, 7, 8, 9} <= errs, d)
        msgs = " ".join(x["msg"] for x in d)
        for frag in ("raw pointers", "non-const reference", "manual memory", "exceptions", "unions"):
            self.assertIn(frag, msgs)

    def test_headers_outside_subset_are_rejected(self):
        for h in ("iostream", "cstdlib", "windows.h", "string"):
            code, _, d = cppfront.compile_cpp(f"#include <{h}>\nint f() {{ return 0; }}\n", "h")
            self.assertIsNone(code)
            self.assertEqual(d[0]["line"], 1)
            self.assertIn("outside the supported C++ subset", d[0]["msg"])


@unittest.skipUnless(CLANG and LUAU, "needs clang++ and luau (tools/)")
class CppEquivalence(unittest.TestCase):
    def test_semantics_fixture_matches_clang(self):
        fx = ROOT / "fixtures/lang/cpp_semantics.cpp"
        code, _, d = cppfront.compile_cpp(fx.read_text(encoding="utf-8"), "sem")
        self.assertIsNotNone(code, d)
        with tempfile.TemporaryDirectory() as t:
            exe = Path(t) / "sem.exe"
            subprocess.run([CLANG, *equivalence.CPP_FLAGS, "-o", str(exe), str(fx)], check=True, capture_output=True)
            ref = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
            m = Path(t) / "sem.luau"
            m.write_text("local M = (function()\n" + code + "\nend)()\nM.main()\n", encoding="utf-8")
            port = subprocess.run([LUAU, str(m)], capture_output=True, text=True, check=True).stdout
        self.assertGreater(len(ref.splitlines()), 25)
        self.assertEqual(port.splitlines(), ref.splitlines())

    def test_game_trace_matches_clang_and_detects_mutation(self):
        cfg = json.loads((GAME / "report.game.json").read_text(encoding="utf-8"))
        tr = cfg["trace"]
        src = (GAME / "game.cpp").read_text(encoding="utf-8")
        ref = equivalence.run_cpp_trace(GAME / "game.cpp", tr)
        ref["inputs"] = tr["inputs"]
        with tempfile.TemporaryDirectory() as t:
            for s, want in ((src, "demonstrated"), (src.replace("const int GRAVITY = 6;", "const int GRAVITY = 7;"), "incompatible")):
                code, _, d = cppfront.compile_cpp(s, "game")
                self.assertIsNotNone(code, d)
                f = Path(t) / "game.luau"; f.write_text(code, encoding="utf-8")
                port = equivalence.run_luau_trace(f, cli.luau_trace_harness(tr))
                port["inputs"] = tr["inputs"]
                self.assertEqual(equivalence.compare(ref, port)["verdict"], want)

    def test_reference_traps_undefined_behaviour(self):
        with tempfile.TemporaryDirectory() as t:
            g = Path(t) / "ub.cpp"
            g.write_text("int v = 2147483000;\nvoid step(int a, int b, int c) { v += 1000 * a; }\nint get_v() { return v; }\n", encoding="utf-8")
            tr = {"inputs": [[1, 0, 0]], "fields": {"v": "get_v"}, "step": "step"}
            with self.assertRaises(RuntimeError):
                equivalence.run_cpp_trace(g, tr)


if __name__ == "__main__":
    unittest.main()
