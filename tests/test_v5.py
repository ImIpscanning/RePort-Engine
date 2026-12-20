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


GB = ROOT / "examples" / "gb_homebrew"
CC = core.which("clang") or core.which("gcc")
LCC = core.which("lcc")


@unittest.skipUnless(LCC, "needs GBDK-2020 (report setup gbdk)")
class _RetroCase:
    """Shared checks for the NES/SNES homebrew adapters: ROM built here from the example (never committed), its data read
    back through the adapter, the Luau port equal to the clang build and to the ROM in Mesen2 on the example's route."""
    CASE = None

    def load(self, rom_path, sym_path):
        from report import retro
        self.retro, self.rom_path = retro, rom_path
        self.game = json.loads((self.CASE / "report.game.json").read_text(encoding="utf-8"))
        self.rom, self.syms = rom_path.read_bytes(), retro.read_symbols(sym_path)
        self.spec = self.game["retro"]

    def port(self, w):
        tr = self.game["trace"]
        (w / "g.luau").write_text(compiler.c_to_luau((self.CASE / "game.c").read_text(encoding="utf-8"))[0], encoding="utf-8")
        port = equivalence.run_luau_trace(w / "g.luau", cli.luau_trace_harness(tr), timeout=600); port["inputs"] = tr["inputs"]
        return port

    def check_c_build(self):
        tr = self.game["trace"]
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            sys.path.insert(0, str(ROOT / "scripts"))
            from case_evidence import c_trace
            ref = c_trace((self.CASE / "game.c").read_text(encoding="utf-8"), tr, CC, w); ref["inputs"] = tr["inputs"]
            port = self.port(w)
        r = equivalence.compare(ref, port, {})
        self.assertEqual(r["verdict"], "demonstrated", r.get("first_mismatch"))
        return port

    def check_mesen(self):
        tr, spec = self.game["trace"], self.spec
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            ref = self.retro.mesen_trace(self.rom_path, self.syms, {"inputs": tr["inputs"], "counter": spec["counter"]},
                                         spec["fields"], w, platform=spec["platform"])
            ref.pop("screens"); ref["inputs"] = tr["inputs"]
            port = self.port(w)
        r = equivalence.compare(ref, port, {})
        self.assertEqual(r["verdict"], "demonstrated", r.get("first_mismatch"))


def _load(path):  # the examples' art.py/build.py share names: load each by path, never through sys.path
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"{path.parent.name}_{path.stem}", path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


NES = ROOT / "examples" / "nes_homebrew"
SNES = ROOT / "examples" / "snes_homebrew"


@unittest.skipUnless(LCC, "needs GBDK-2020 lcc (report setup gbdk)")
class NesAdapter(_RetroCase, unittest.TestCase):
    """V5 §12: NES homebrew (GBDK-2020 mos6502:nes) -> iNES header, CHR tiles, palettes, rooms, attributes, port."""
    CASE = NES

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        out = Path(cls._tmp.name)
        r = subprocess.run([LCC, "-mmos6502:nes", "-Wl-j", "-o", str(out / "ember.nes"), "main.c"], cwd=NES,
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[-800:]
        cls.paths = (out / "ember.nes", out / "ember.noi")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        self.load(*self.paths)

    def test_header_and_extraction(self):
        h = self.retro.nes_header(self.rom)
        self.assertEqual((h["mapper"], h["prg_kb"]), (30, 32))
        self.assertIsNone(self.retro.nes_header(b"\0" * 64))
        gfx = self.retro.nes_extract(self.rom, self.syms, self.spec["extract"])
        art = _load(NES / "art.py")  # the example's own tile source
        self.assertEqual(gfx["tiles"], [[0 if c == "." else int(c) for c in t.replace(" ", "")] for t in art.all_tiles()])
        src = (NES / "game.c").read_text(encoding="utf-8")
        table = src[src.index("rooms[") :]
        table = table[table.index("{") + 1:table.index("};")]
        self.assertEqual(gfx["maps"]["rooms"], [int(v) for v in table.replace("\n", "").split(",")])
        self.assertEqual(len(gfx["palette"]), 64)
        doc = self.retro.scene_uir("nes", h, gfx, self.spec["extract"], "0" * 64)
        self.assertEqual(uir.validate(doc), [])

    @unittest.skipUnless(LUAU and CC, "needs luau and a C compiler")
    def test_port_matches_c_build_on_route(self):
        frames = self.check_c_build()["frames"]
        # the route visits all 3 rooms, wins and loses: every scene (title, play, win, game over) is reached
        self.assertEqual((sorted({f["room"] for f in frames}), sorted({f["scene"] for f in frames})), ([0, 1, 2], [0, 1, 2, 3]))
        self.assertEqual(max(f["score"] for f in frames), 480)

    @unittest.skipUnless(LUAU and core.which("Mesen"), "needs luau and Mesen2 (report setup mesen; Windows)")
    def test_port_matches_rom_in_mesen(self):
        self.check_mesen()


@unittest.skipUnless((core.TOOLS_ROOT / "pvsneslib" / "pvsneslib" / "devkitsnes" / "bin" / "816-tcc.exe").exists(),
                     "needs PVSnesLib (report setup pvsneslib)")
class SnesAdapter(_RetroCase, unittest.TestCase):
    """V5 §12: SNES homebrew (PVSnesLib, LoROM) -> header, 4bpp tiles, CGRAM, arena map, 3-sprite port."""
    CASE = SNES

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        rom = _load(SNES / "build.py").build(SNES, "orbwarden", "ORB WARDEN", out=Path(cls._tmp.name) / "b")
        cls.paths = (rom, rom.with_suffix(".sym"))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        self.load(*self.paths)

    def test_header_and_extraction(self):
        h = self.retro.snes_header(self.rom)
        self.assertEqual(h["title"].strip(), "ORB WARDEN")
        gfx = self.retro.snes_extract(self.rom, self.syms, self.spec["extract"])
        art = _load(SNES / "art.py")
        self.assertEqual(gfx["tiles"], art.all_tiles())
        self.assertEqual((len(gfx["palette"]), len(gfx["cgram_words"])), (256, 256))
        self.assertEqual(gfx["cgram_words"], art.cgram())  # the CGRAM in the ROM is the example's palette source
        self.assertEqual(gfx["palette"][1], [7 << 3 | 7 >> 2, 11 << 3 | 11 >> 2, 21 << 3 | 21 >> 2])  # rgb(60, 90, 170)
        src = (SNES / "game.c").read_text(encoding="utf-8")
        table = src[src.index("arena[832] = {") + 14:src.index("};", src.index("arena[832]"))]
        self.assertEqual(gfx["maps"]["arena"], [int(v) for v in table.replace("\n", "").split(",")])
        doc = self.retro.scene_uir("snes", h, gfx, self.spec["extract"], "0" * 64)
        self.assertEqual(uir.validate(doc), [])

    @unittest.skipUnless(LUAU and CC, "needs luau and a C compiler")
    def test_port_matches_c_build_on_route(self):
        frames = self.check_c_build()["frames"]
        self.assertEqual(max(f["score"] for f in frames), 450)  # all six orbs and the clear bonus
        self.assertEqual(min(f["lives"] for f in frames), 0)    # HARD mode game over

    @unittest.skipUnless(LUAU and core.which("Mesen"), "needs luau and Mesen2 (report setup mesen; Windows)")
    def test_port_matches_rom_in_mesen(self):
        self.check_mesen()


@unittest.skipUnless(LCC, "needs GBDK-2020 lcc (report setup gbdk)")
class GameBoyAdapter(unittest.TestCase):
    """V5 §12/§14: the GB adapter on the homebrew ROM, built here from examples/gb_homebrew with GBDK-2020
    (ROMs are never committed: scripts/prepublish_audit.py refuses them)."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        out = Path(cls._tmp.name)
        r = subprocess.run([LCC, "-Wl-j", '-Wm-yn"LANTERNHOP"', "-o", str(out / "lantern.gb"), "main.c"], cwd=GB,
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr[-800:]
        cls.rom_path, cls.noi_path = out / "lantern.gb", out / "lantern.noi"

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        from report import retro
        self.retro = retro
        self.game = json.loads((GB / "report.game.json").read_text(encoding="utf-8"))
        self.rom = self.rom_path.read_bytes()
        self.syms = retro.read_symbols(self.noi_path)

    def test_header_and_extraction(self):
        h = self.retro.gb_header(self.rom)
        self.assertEqual((h["title"], h["cgb"], h["cart_type"], h["rom_kb"], h["header_checksum_ok"]), ("LANTERNHOP", False, 0, 32, True))
        self.assertIsNone(self.retro.gb_header(b"\0" * 0x200))
        bad = bytearray(self.rom); bad[0x134] ^= 1
        self.assertFalse(self.retro.gb_header(bytes(bad))["header_checksum_ok"])
        spec = self.game["retro"]["extract"]
        gfx = self.retro.gb_extract(self.rom, self.syms, spec)
        self.assertEqual(len(gfx["tiles"]), 34)
        self.assertEqual(gfx["tiles"][1][:8], [3] * 8)  # brick: dark top row
        self.assertEqual(gfx["tiles"][0], [0] * 64)
        # the level read from the ROM equals the C source's level0 table
        src = (GB / "game.c").read_text(encoding="utf-8")
        table = src[src.index("level0[360] = {") + 15:src.index("};", src.index("level0[360]"))]
        self.assertEqual(gfx["maps"]["level0"], [int(v) for v in table.replace("\n", "").split(",")])
        doc = self.retro.scene_uir("gb", self.retro.gb_header(self.rom), gfx, spec, "0" * 64)
        self.assertEqual(uir.validate(doc), [])
        with self.assertRaises(core.ReportError):  # banked ROM data is refused, not misread
            self.retro.rom_bytes(self.rom, {"_x": 0x7FF0}, "_x", 0x20)

    @unittest.skipUnless(LUAU and CC, "needs luau and a C compiler")
    def test_port_matches_c_build_on_route(self):
        tr = self.game["trace"]
        with tempfile.TemporaryDirectory() as t:
            w = Path(t); src = (GB / "game.c").read_text(encoding="utf-8")
            sys.path.insert(0, str(ROOT / "scripts"))
            from case_evidence import c_trace
            ref = c_trace(src, tr, CC, w); ref["inputs"] = tr["inputs"]
            (w / "g.luau").write_text(compiler.c_to_luau(src)[0], encoding="utf-8")
            port = equivalence.run_luau_trace(w / "g.luau", cli.luau_trace_harness(tr)); port["inputs"] = tr["inputs"]
        r = equivalence.compare(ref, port, {})
        self.assertEqual(r["verdict"], "demonstrated", r.get("first_mismatch"))
        last = port["frames"][-1]
        self.assertEqual((last["scene"], last["score"], last["alive"]), (0, 190, 0))  # won with the stomp, back on the title

    @unittest.skipUnless(LUAU and core.which("Mesen"), "needs luau and Mesen2 (report setup mesen; Windows)")
    def test_port_matches_rom_in_mesen(self):
        tr, spec = self.game["trace"], self.game["retro"]
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            ref = self.retro.mesen_trace(self.rom_path, self.syms, {"inputs": tr["inputs"], "counter": spec["counter"]}, spec["fields"], w)
            ref.pop("screens"); ref["inputs"] = tr["inputs"]
            (w / "g.luau").write_text(compiler.c_to_luau((GB / "game.c").read_text(encoding="utf-8"))[0], encoding="utf-8")
            port = equivalence.run_luau_trace(w / "g.luau", cli.luau_trace_harness(tr)); port["inputs"] = tr["inputs"]
        self.assertEqual(equivalence.compare(ref, port, {})["verdict"], "demonstrated")

    @unittest.skipUnless(LUAU, "needs luau (tools/)")
    def test_tilescreen_transparency_and_dmg_priority(self):
        rt = (ROOT / "runtime" / "2d" / "TileScreen.luau").read_text(encoding="utf-8")
        script = (f"local TileScreen = (function()\n{rt}\nend)()\n"
                  "local solid1, ring = {}, {}\nfor i = 1, 64 do solid1[i] = 1; ring[i] = (i == 28) and 0 or 3 end\n"
                  "local two = {}\nfor i = 1, 64 do two[i] = 2 end\n"
                  "local tiles = {solid1, ring, two}\nlocal b = buffer.create(16 * 8)\n"
                  "TileScreen.compose(b, 16, 8, tiles, function(i) return 0 end, {{x = 4, y = 0, tile = 2, index = 0}, {x = 2, y = 0, tile = 1, index = 1}})\n"
                  "print(buffer.readu8(b, 0), buffer.readu8(b, 3 * 16 + 4), buffer.readu8(b, 3 * 16 + 5), buffer.readu8(b, 3 * 16 + 11))\n")
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "s.luau"; f.write_text(script, encoding="utf-8")
            out = subprocess.run([LUAU, str(f)], capture_output=True, text=True, timeout=60).stdout.split()
        # (0,0) bg shade 1; (4,3) both sprites opaque: smaller x wins (ring, 3); (5,3) the winner's colour-0 pixel shows
        # the other sprite (2); (11,3) only the sprite at x=4 (2)
        self.assertEqual(out, ["1", "3", "2", "2"])
