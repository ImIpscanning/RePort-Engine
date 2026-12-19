"""V5 §8: C# frontend (Roslyn -> UIR dyn-1 -> Luau) and its .NET reference execution."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import cli, core, csfront, equivalence, uir  # noqa: E402

DOTNET = csfront.sdk()
LUAU = core.which("luau")


def run_luau_main(code):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "m.luau"; f.write_text("local M = (function()\n" + code + "\nend)()\nM.Main()\n", encoding="utf-8")
        return subprocess.run([LUAU, str(f)], capture_output=True, text=True, check=True).stdout


@unittest.skipUnless(DOTNET, "needs the .NET SDK (tools/dotnet) for Roslyn")
class Lowering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = """using System; using System.Collections.Generic;
struct P { public int X; }
class A { public virtual int F() => 1; public event Action<int> E; public void Fire() { E?.Invoke(2); } }
class B : A { public override int F() => base.F() + 2; }
static class G {
    static float f = 0.5f;
    public static int Run(int a, int b, uint u, double d) {
        int s = a + b; s = a * b; s = a / b; s = a % b; s = a << 3; s = a >> b;
        u = u >> 1; f = f * 3;
        int t = (int)d; byte y = (byte)a;
        var p = new P(); var q = p; q.X = 3;
        var x = new B(); x.E += v => s += v; x.Fire();
        for (int i = 0; i < 3; i++) { if (i == 1) continue; s++; }
        switch (a) { case 1: s = 2; break; default: s = 3; break; }
        return s + x.F() + q.X;
    }
}"""
        cls.code, cls.doc, cls.diags = csfront.compile_cs(src, "low")

    def test_compiles_and_uir_validates(self):
        self.assertIsNotNone(self.code, self.diags)
        self.assertEqual(uir.validate(self.doc), [])
        self.assertEqual(self.doc["code"]["modules"][0]["dialect"], "dyn-1")

    def test_int32_semantics_are_explicit(self):
        for frag in ("R.i32(a + b)", "R.i32(R.imul(a, b))", "R.idiv(a, b)", "R.irem(a, b)", "R.i32(bit32.lshift(a, 3))",
                     "R.i32(bit32.arshift(a, bit32.band(b, 31)))", "bit32.rshift(u, 1)", "R.f2i(d, -2147483648, 2147483647)",
                     "R.wrapn(a, 8, false)"):
            self.assertIn(frag, self.code)

    def test_float_struct_virtual_event_lowering(self):
        self.assertIn("R.f32(G.f * 3.0)", self.code)                  # float arithmetic rounds to single precision
        self.assertIn("local q = R.copy(p)", self.code)              # struct assignment is a value copy
        self.assertIn("A.F(self)", self.code)                        # base.F(): non-virtual call
        self.assertIn("x:F()", self.code)                            # virtual dispatch through the metatable chain
        self.assertIn("R.dcombine(x.E, R.dg(", self.code)            # multicast event subscription
        self.assertIn("R.dinvoke_opt(self.E, 2)", self.code)         # E?.Invoke(2)
        self.assertIn("until true", self.code)                       # continue in a for loop still runs i++
        self.assertIn("if a == 1 then", self.code)                   # switch -> if chain

    def test_exports_are_public_static_methods_of_static_classes(self):
        self.assertTrue(self.code.rstrip().endswith("return {Run = G.Run}"))


@unittest.skipUnless(DOTNET, "needs the .NET SDK (tools/dotnet) for Roslyn")
class Diagnostics(unittest.TestCase):
    def test_unsupported_features_are_located_errors(self):
        src = """using System; using System.IO; using System.Linq; using System.Threading.Tasks;
static class G {
    static unsafe void A(int* p) { }
    static async Task B() { await Task.Delay(1); }
    static void C() { File.ReadAllText("x"); }
    static void D() { var t = typeof(int); }
    static void E(ref int x) { }
    static void F() { var r = new Random(1); }
    static void H() { try { } finally { } }
    static int I(int[] a) { return a.Select(x => x).First(); }
    static void J() { goto end; end: ; }
    static decimal K() => 1m;
}"""
        code, _, d = csfront.compile_cs(src, "bad")
        self.assertIsNone(code)
        errs = {}
        for x in d:
            if x["level"] == "error": errs[x["line"]] = errs.get(x["line"], "") + " | " + x["msg"]
        for line, frag in ((3, "unsafe"), (3, "pointers"), (4, "async"), (5, "System.IO"), (6, "typeof"), (7, "`ref`"), (8, "Random"),
                           (9, "finally"), (10, "LINQ"), (11, "goto"), (12, "decimal")):
            self.assertIn(line, errs, d)
            self.assertIn(frag, errs[line], (line, errs[line]))

    def test_csharp_compile_errors_are_reported_with_lines(self):
        code, _, d = csfront.compile_cs("static class G {\n static int F() { return \"x\"; }\n}\n", "e")
        self.assertIsNone(code)
        self.assertTrue(any(x["line"] == 2 and "CS0029" in x["msg"] for x in d), d)


@unittest.skipUnless(DOTNET and LUAU, "needs the .NET SDK (tools/dotnet) and luau (tools/bin)")
class Equivalence(unittest.TestCase):
    def test_semantics_fixture_matches_dotnet(self):
        f = ROOT / "fixtures/lang/cs_semantics.cs"
        code, _, d = csfront.compile_cs(f.read_text(encoding="utf-8"), "sem")
        self.assertIsNotNone(code, d)
        ref = csfront.run_cs_program(f)
        self.assertGreater(len(ref.splitlines()), 60)
        self.assertEqual(run_luau_main(code).splitlines(), ref.splitlines())

    def test_game_trace_matches_dotnet_and_detects_mutation(self):
        game = ROOT / "examples/cs_game/Game.cs"
        tr = json.loads((ROOT / "examples/cs_game/report.game.json").read_text(encoding="utf-8"))["trace"]
        ref = equivalence.run_cs_trace(game, tr)
        src = game.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as t:
            for text, want in ((src, "demonstrated"), (src.replace("1013904223u", "1013904221u"), "incompatible")):
                code, _, d = csfront.compile_cs(text, "Game")
                self.assertIsNotNone(code, d)
                f = Path(t) / "game.luau"; f.write_text(code, encoding="utf-8")
                port = equivalence.run_luau_trace(f, cli.luau_trace_harness(tr))
                self.assertEqual(equivalence.compare(ref, port)["verdict"], want)


if __name__ == "__main__":
    unittest.main()
