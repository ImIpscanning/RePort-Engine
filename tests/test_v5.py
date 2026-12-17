"""V5: Universal IR v3 and the Python frontend."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import compiler, core, equivalence, luafront, pyfront, uir, cli  # noqa: E402

LUAU = core.which("luau")
LUA = core.which("lua")


class UniversalIR(unittest.TestCase):
    def test_c_ir_migrates_and_round_trips(self):
        _, ir = compiler.c_to_luau((ROOT / "fixtures/lang/arrays.c").read_text(encoding="utf-8"))
        doc = uir.migrate(ir)
        self.assertEqual(doc["uir_version"], uir.UIR_VERSION)
        self.assertEqual(uir.validate(doc), [])
        self.assertEqual(uir.loads(uir.dumps(doc)), doc)
        self.assertIs(uir.migrate(doc), doc)

    def test_validation_rejects_bad_layers(self):
        self.assertTrue(uir.validate({"uir_version": "2.0.0"}))
        d = uir.new()
        d["scene"]["nodes"].append({"id": "n", "kind": "part", "parent": "missing"})
        d["scene"]["scenes"].append({"id": "s", "dimensionality": "4d", "root": "n"})
        d["assets"]["items"].append({"id": "a", "kind": "sprite", "source": {}, "status": "uploaded"})
        d["code"]["modules"].append({"name": "m", "dialect": "dyn-1", "body": [{"k": "bin", "op": "+"}]})
        errs = "\n".join(uir.validate(d))
        for frag in ("parent missing", "dimensionality", "unknown status uploaded", "unknown statement"):
            self.assertIn(frag, errs)

    def test_json_schemas_export(self):
        with tempfile.TemporaryDirectory() as t:
            names = uir.export_json_schemas(Path(t))
            self.assertEqual(set(names), {"gameplay.schema.json", "scene.schema.json", "assets.schema.json",
                                          "behavior.schema.json", "code-dyn-1.json"})
            json.loads((Path(t) / "scene.schema.json").read_text())


class PythonFrontend(unittest.TestCase):
    def test_unsupported_features_are_located_diagnostics(self):
        src = "import os\ndef f(*a):\n    pass\nx = [i for i in range(3) for j in range(2)]\nclass A:\n    def g(self):\n        return super().g()\n"
        code, _, d = pyfront.compile_python(src)
        self.assertIsNone(code)
        lines = {x["line"] for x in d if x["level"] == "error"}
        self.assertTrue({1, 2, 4, 7} <= lines, d)

    def test_precision_warning(self):
        _, _, d = pyfront.compile_python("s = 1\ns = (s * 1103515245 + 1) % 2147483648\n")
        self.assertTrue(any("2^53" in x["msg"] for x in d))

    @unittest.skipUnless(LUAU, "needs luau (tools/)")
    def test_semantics_match_cpython(self):
        src = (ROOT / "fixtures/lang/py_semantics.py").read_text(encoding="utf-8")
        code, _, d = pyfront.compile_python(src, "sem")
        self.assertIsNotNone(code, d)
        ref = subprocess.run([sys.executable, "-I", str(ROOT / "fixtures/lang/py_semantics.py")], capture_output=True, text=True, check=True).stdout
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "sem.luau"; f.write_text(code, encoding="utf-8")
            port = subprocess.run([LUAU, str(f)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(port.splitlines(), ref.splitlines())

    @unittest.skipUnless(LUAU, "needs luau (tools/)")
    def test_game_trace_matches_cpython_and_detects_mutation(self):
        game = ROOT / "examples/python_game/game.py"
        cfg = json.loads((ROOT / "examples/python_game/report.game.json").read_text(encoding="utf-8"))
        tr = cfg["trace"]
        ref = equivalence.run_python_trace(game, tr)
        with tempfile.TemporaryDirectory() as t:
            for src, want in ((game.read_text(encoding="utf-8"), "demonstrated"),
                              (game.read_text(encoding="utf-8").replace("GRAVITY = 6", "GRAVITY = 7"), "incompatible")):
                code, _, _ = pyfront.compile_python(src, "game")
                f = Path(t) / "game.luau"; f.write_text(code, encoding="utf-8")
                port = equivalence.run_luau_trace(f, cli.luau_trace_harness(tr))
                self.assertEqual(equivalence.compare(ref, port)["verdict"], want)


class LuaFrontend(unittest.TestCase):
    def test_parser_handles_lua_syntax(self):
        src = ("local s = [==[a]]b]==] .. '\\x41\\65\\u{48}' --[[ c ]]\n"
               "local t = {1, 2; x = 3, ['y z'] = 4, f(), ...}\n"
               "local n = 0x10 + 1e2 + 0x1p4 + .5\n"
               "local o <const> = 1\n"
               "function a.b.c:d(...) return ... end\n")
        code, doc, d = luafront.compile_lua(src)
        self.assertIsNotNone(code, d)
        self.assertIn("{1, 2, x = 3, [\"y z\"] = 4, f(), ...}", code)  # field order kept: f() and ... expand last
        self.assertIn("function a.b.c:d(...)", code)
        self.assertIn("16", code)  # hex float 0x1p4 -> 16.0

    def test_unsupported_constructs_are_located_errors(self):
        src = "local f <close> = x\nsetfenv(1, {})\nlocal y = io.read()\n::top::\ngoto top\nlocal z = math.maxinteger\n"
        code, _, d = luafront.compile_lua(src)
        self.assertIsNone(code)
        lines = {x["line"] for x in d if x["level"] == "error"}
        self.assertTrue({1, 2, 3, 6} <= lines, d)
        self.assertTrue(any("goto" in x["msg"] for x in d if x["level"] == "error"))

    def test_lua51_and_luajit_names_rewritten(self):
        code, _, d = luafront.compile_lua("local t = {1, 2}\nprint(table.getn(t), math.mod(7, 3), bit.band(6, 3))\nfor w in string.gfind('a b', '%a') do end\n")
        self.assertIsNotNone(code, d)
        for frag in ("#t", "math.fmod(7, 3)", "bit32.band(6, 3)", "string.gmatch("):
            self.assertIn(frag, code)

    def test_goto_continue_becomes_continue(self):
        code, _, d = luafront.compile_lua("for i = 1, 3 do\n  if i == 2 then goto continue end\n  print(i)\n  ::continue::\nend\n")
        self.assertIsNotNone(code, d)
        self.assertIn("continue", code); self.assertNotIn("goto", code)

    @unittest.skipUnless(LUA and LUAU, "needs lua and luau (report setup lua)")
    def test_semantics_match_lua54(self):
        f = ROOT / "fixtures/lang/lua_semantics.lua"
        code, _, d = luafront.compile_lua(f.read_text(encoding="utf-8"), "sem")
        self.assertIsNotNone(code, d)
        ref = subprocess.run([LUA, str(f)], capture_output=True, text=True, check=True).stdout
        with tempfile.TemporaryDirectory() as t:
            m = Path(t) / "sem.luau"; m.write_text(code, encoding="utf-8")
            port = subprocess.run([LUAU, str(m)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(port.splitlines(), ref.splitlines())

    @unittest.skipUnless(LUA and LUAU, "needs lua and luau (report setup lua)")
    def test_game_trace_matches_lua_and_detects_mutation(self):
        game = ROOT / "examples/lua_game/game.lua"
        tr = json.loads((ROOT / "examples/lua_game/report.game.json").read_text(encoding="utf-8"))["trace"]
        ref = equivalence.run_lua_trace(game, tr)
        src = game.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as t:
            for s, want in ((src, "demonstrated"), (src.replace("self.cool = 3 end", "self.cool = 2 end"), "incompatible")):
                code, _, _ = luafront.compile_lua(s, "game")
                m = Path(t) / "game.luau"; m.write_text(code, encoding="utf-8")
                self.assertEqual(equivalence.compare(ref, equivalence.run_luau_trace(m, cli.luau_trace_harness(tr)))["verdict"], want)


if __name__ == "__main__":
    unittest.main()
