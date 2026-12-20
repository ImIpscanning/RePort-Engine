"""RePort Engine tests. Run: python -m unittest discover -s tests -v"""
import json, shutil, subprocess, sys, tempfile, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from report import core, detect, compiler, studio, equivalence, assets, cli

ROOT = Path(__file__).resolve().parent.parent
GOOD_MANIFEST = {"owner": "me", "license": "CC0-1.0", "authorization": "own", "allowed_assets": ["*"],
                 "allowed_adaptations": [], "redistribution": "none", "authorized_integrations": []}


class Manifest(unittest.TestCase):
    def test_good(self): self.assertEqual(core.validate_manifest(GOOD_MANIFEST), [])
    def test_bad_type_and_value(self):
        errs = core.validate_manifest({"authorization": "found-online", "allowed_assets": "*"})
        self.assertTrue(any("authorization" in e for e in errs)); self.assertTrue(any("allowed_assets" in e for e in errs))

    def test_licence_metadata_optional(self):  # V4 §8
        m = core.normalize_manifest(None)
        self.assertEqual(core.validate_manifest(m), [])
        self.assertEqual(m["authorized_integrations"], [])  # execution permissions never default on
        old = core.normalize_manifest(GOOD_MANIFEST)  # v1 manifests keep every field
        self.assertEqual({k: old[k] for k in GOOD_MANIFEST}, GOOD_MANIFEST)
        self.assertEqual(old["manifest_version"], 2)

    def test_pipeline_without_manifest(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"; shutil.copytree(ROOT / "examples/platformer", src)
            (src / "report.manifest.json").unlink()
            r = cli.pipeline(src, Path(t) / "p")
            self.assertEqual(r["failed"], {})
            # no reference-build permission by default: equivalence is honestly not established
            self.assertEqual(r["verdict"], "insufficient-evidence")

    def test_missing_oracle_permission_is_informative_not_blocking(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"; shutil.copytree(ROOT / "examples/exe_tiles", src)
            (src / "report.manifest.json").unlink()  # defaults: no execution permissions
            r = cli.pipeline(src, Path(t) / "p")
            self.assertEqual(r["failed"], {})  # build and export still ran
            res = json.loads((Path(t) / "p/output/equivalence_report.json").read_text())
            self.assertEqual((res["verdict"], res["blocking"]), ("insufficient-evidence", False))
            self.assertIn("exe-oracle", res["missing"][0])
            self.assertTrue((Path(t) / "p/export/reports/fidelity-report.json").exists())

    def test_drm_refused(self):
        self.assertTrue(core.validate_manifest({**GOOD_MANIFEST, "drm_circumvention": True}))


class Compiler(unittest.TestCase):
    def setUp(self):
        self.code, self.ir = compiler.c_to_luau((ROOT / "fixtures/lang/mathlib.c").read_text())

    def test_ir_valid(self): self.assertEqual(compiler.validate_ir(self.ir), [])
    def test_no_c_operators_leak(self):
        body = self.code.split("-- source:", 1)[1]
        for op in ("&&", "||", "!=", "++", "/*"): self.assertNotIn(op, body)
    def test_c_division_semantics(self):
        self.assertIn("return __c_idiv(a, b)", self.code)
        self.assertIn("return __c_imod(a, b)", self.code)
        self.assertIn("return __c_trunc(f)", self.code)  # float -> int return
    def test_c_truthiness(self):
        self.assertIn("while b ~= 0 do", self.code)  # C `while (b)`: 0 is false, Luau 0 is truthy
        self.assertIn("(if x > 0 then 1 else 0) - (if x < 0 then 1 else 0)", self.code)
    def test_float_division_untouched(self):
        code, _ = compiler.c_to_luau("float h(float a, int b) { return a / b; }")
        self.assertIn("return a / b", code)
    def test_keyword_rename_and_globals(self):
        code, _ = compiler.c_to_luau("int end = 3; int f(int then) { return then + end; }")
        self.assertIn("local end_: number = 3", code); self.assertIn("return then_ + end_", code)
    def test_forward_reference(self):
        code, _ = compiler.c_to_luau("int b(int x); int a(int x) { return b(x); } int b(int x) { return x; }")
        self.assertIn("local b\n", code); self.assertIn("\nfunction b(", code)
    def test_unsupported_reported(self):
        for src in ("int f(int *p) { return 0; }", "struct S { int a; };", "int f(void) { goto x; }",
                    "int f(int x) { return g(x); }", "int f(int x) { return x++ + 1; }"):
            with self.assertRaises(compiler.CompileError, msg=src): compiler.c_to_luau(src)
    def test_platformer_compiles(self):
        code, ir = compiler.c_to_luau((ROOT / "examples/platformer/game.c").read_text())
        self.assertIn("local px: number = 512", code)
        self.assertEqual(compiler.validate_ir(ir), [])
    def test_ir_version_check(self):
        self.assertTrue(compiler.validate_ir({"ir_version": "9.0.0", "functions": []}))

    def test_lua_diagnostics(self):
        d = compiler.lua_diagnostics("local x = a & b\ngoto done\nlocal f = loadstring('x')\nprint(1) -- goto in comment")
        self.assertEqual({x["line"] for x in d if x["level"] == "error"}, {1, 2, 3})


class Detector(unittest.TestCase):
    def test_engines_and_limits(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); (t / "project.godot").write_text(""); (t / "a.gd").write_text(""); (t / "x.nes").write_bytes(b"\0")
            r = detect.detect(t)
            self.assertEqual(r["engine"], "Godot"); self.assertIn("project.godot", r["evidence"][0])
            self.assertEqual(r["support"], "recognized")  # no fictitious support
            (t / "project.godot").unlink(); (t / "g.cryproject").write_text("{}")
            self.assertEqual(detect.detect(t)["engine"], "CryEngine")
            self.assertTrue(any("ROM" in l for l in r["limitations"]))
    def test_binary_headers(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            if CC:  # a real PE produced by our own toolchain
                (t / "m.c").write_text("int main(void){return 0;}")
                subprocess.run([CC, "-o", str(t / "own.exe"), str(t / "m.c")], check=True, capture_output=True)
            elf = bytearray(64); elf[:5] = b"\x7fELF\x02"; elf[0x12] = 0xB7
            (t / "a.elf").write_bytes(bytes(elf))
            nes = bytearray(32); nes[:4] = b"NES\x1a"; nes[4], nes[5], nes[6] = 2, 1, 0x10
            (t / "home.nes").write_bytes(bytes(nes))
            gb = bytearray(0x150); gb[0x104:0x108] = bytes.fromhex("CEED6666"); gb[0x134:0x138] = b"TEST"
            (t / "x.bin.exe").write_bytes(bytes(gb))  # wrong extension: content wins
            (t / "junk.gba").write_bytes(b"\0" * 16)
            r = detect.detect(t)
            by = {e["path"]: e for e in r["roms"] + r["binaries"]}
            self.assertEqual((by["a.elf"]["format"], by["a.elf"]["arch"], by["a.elf"]["bits"]), ("ELF", "arm64", 64))
            self.assertEqual((by["home.nes"]["platform"], by["home.nes"]["mapper"], by["home.nes"]["prg_kb"]), ("NES", 1, 32))
            self.assertEqual((by["x.bin.exe"]["platform"], by["x.bin.exe"]["title"]), ("Game Boy", "TEST"))
            self.assertIn("x.bin.exe", [e["path"] for e in r["roms"]])
            self.assertTrue(by["junk.gba"]["format"].startswith("unknown"))
            if CC and sys.platform == "win32":  # the host compiler emits PE only on Windows
                self.assertEqual((by["own.exe"]["format"], by["own.exe"]["arch"], by["own.exe"]["dll"]), ("PE", "x86_64", False))
            elif CC and sys.platform.startswith("linux"):
                self.assertEqual(by["own.exe"]["format"], "ELF")

    def test_fixture(self):
        r = detect.detect(ROOT / "examples/platformer")
        self.assertEqual((r["support"], r["dimensionality"], r["runtime"]), ("compatible", "2d", "2d"))


class Studio(unittest.TestCase):
    def test_rbxlx_wellformed(self):
        tree = {"ReplicatedStorage": {"M.luau": "return ']]>'", "F": {"S.luau": "return 1"}},
                "StarterPlayer.StarterPlayerScripts": {"C.client.luau": "print(1)"},
                "ServerScriptService": {"B.server.luau": "print(2)"}}
        root = ET.fromstring(studio.rbxlx(tree))
        classes = [i.get("class") for i in root.iter("Item")]
        for c in ("ReplicatedStorage", "ModuleScript", "Folder", "StarterPlayer", "StarterPlayerScripts", "LocalScript", "Script"):
            self.assertIn(c, classes)
        src = [p.text for p in root.iter("ProtectedString")]
        self.assertIn("return ']]>'", src)  # CDATA terminator survives
        proj = studio.rojo_project("G", tree)["tree"]
        self.assertEqual(proj["StarterPlayer"]["StarterPlayerScripts"]["$path"], "src/client")


class Equivalence(unittest.TestCase):
    T = {"inputs": [[0, 1, 0]], "frames": [{"x": 1, "y": 2}, {"x": 2, "y": 2}]}
    def test_verdicts(self):
        eq = equivalence.compare
        self.assertEqual(eq(self.T, self.T)["verdict"], "demonstrated")
        off = json.loads(json.dumps(self.T)); off["frames"][1]["x"] = 2.5
        self.assertEqual(eq(self.T, off)["verdict"], "incompatible")
        self.assertEqual(eq(self.T, off, {"x": 1})["verdict"], "approximate")
        self.assertEqual(eq(self.T, off, known={"x"})["verdict"], "known-differences")
        self.assertEqual(eq(self.T, None)["verdict"], "insufficient-evidence")
        other = {**self.T, "inputs": [[1, 0, 0]]}
        self.assertEqual(eq(self.T, other)["verdict"], "insufficient-evidence")


class Recovery(unittest.TestCase):
    """Test E: interrupt mid-pipeline, resume from checkpoint without redoing finished phases."""
    def test_resume(self):
        with tempfile.TemporaryDirectory() as t:
            p = core.Project.init(Path(t) / "p", "x", t, GOOD_MANIFEST)
            calls = []
            def ok(name): return lambda _p: calls.append(name) or name
            def boom(_p): raise RuntimeError("interrupted")
            h = {ph: ok(ph) for ph in core.PHASES}; h["transform"] = boom
            with self.assertRaises(RuntimeError): core.run_phases(p, h, max_retries=0)
            self.assertEqual(p.pending()[0], "transform"); self.assertIn("transform", p.state()["failed"])
            calls.clear(); h["transform"] = ok("transform")
            core.run_phases(core.Project(p.root), h)
            self.assertEqual(calls, ["transform", "assets", "build", "test", "export"])
            self.assertEqual(p.pending(), [])


class Assets(unittest.TestCase):
    """Test D: original generated sprite sheet sliced, hashed, deduplicated."""
    def test_sheet_and_dedupe(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed (optional extra: pip install -e .[assets])")
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); img = Image.new("RGBA", (32, 16))
            for x in range(16): img.putpixel((x, 0), (255, 0, 0, 255))
            img.save(t / "hero.png"); shutil.copy(t / "hero.png", t / "copy.png")
            frames = assets.slice_sheet(t / "hero.png", 16, 16, t / "frames")
            self.assertEqual(len(frames), 2)
            self.assertEqual(Image.open(t / "frames" / frames[0]).getpixel((0, 0)), (255, 0, 0, 255))
            r = assets.scan(t, GOOD_MANIFEST)
            dup = [a for a in r["assets"] if a["path"] == "hero.png"][0]
            self.assertIn("duplicate_of", dup)  # copy.png sorts first and owns the id
            r2 = assets.scan(t, {**GOOD_MANIFEST, "allowed_assets": ["copy.png"]})
            self.assertIn("excluded-not-authorized", [a.get("status") for a in r2["assets"]])
            with self.assertRaises(ValueError): assets.slice_sheet(t / "hero.png", 10, 16, t / "f2")


class Pipeline(unittest.TestCase):
    """Test F (partial): full pipeline on the platformer up to a Studio place file."""
    def test_full(self):
        with tempfile.TemporaryDirectory() as t:
            proj = str(Path(t) / "proj")
            cli.main(["init", proj, "--source", str(ROOT / "examples/platformer")])
            cli.main(["resume", proj])
            p = core.Project(proj)
            self.assertEqual(p.pending(), [])
            place = p.root / "output" / "place"
            root = ET.parse(place / "Game.rbxlx").getroot()
            names = [n.text for n in root.iter("string")]
            for n in ("Game", "GameConfig", "GameLoop", "Renderer2D", "Host", "Boot"): self.assertIn(n, names)
            self.assertTrue((place / "src/shared/Game.luau").exists())
            self.assertTrue((p.root / "export" / "state.json").exists())

    def test_init_rejects_forbidden_manifest(self):
        # V4 §8 (DECISIONS D-V4-01): a missing manifest no longer blocks; forbidden requests still do
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "src").mkdir()
            (Path(t) / "src" / "report.manifest.json").write_text(json.dumps({"drm_circumvention": True}))
            with self.assertRaises(SystemExit): cli.main(["init", str(Path(t) / "p"), "--source", str(Path(t) / "src")])


if __name__ == "__main__":
    unittest.main()


CC, LUAU, ANALYZE = core.which("clang") or core.which("gcc"), core.which("luau"), core.which("luau-analyze")
CASES = [("clamp", (-5, 0, 10)), ("clamp", (15, 0, 10)), ("clamp", (7, 0, 10)), ("idiv_test", (-7, 2)), ("idiv_test", (7, -2)),
         ("idiv_test", (-9, -4)), ("imod_test", (-7, 2)), ("imod_test", (7, -3)), ("imod_test", (-9, -4)), ("to_int", (-2.7,)),
         ("to_int", (2.7,)), ("is_zero", (0,)), ("is_zero", (5,)), ("sum_to", (100,)), ("gcd", (1071, 462)), ("fact", (10,)),
         ("sign_bits", (-3,)), ("sign_bits", (0,)), ("sign_bits", (9,)), ("lerp", (1.0, 3.0, 0.25))]


@unittest.skipUnless(CC and LUAU, "needs clang/gcc and luau (tools/)")
class LanguageEquivalence(unittest.TestCase):
    """Test C: same inputs through the C reference (compiled) and the generated Luau (executed)."""
    def test_mathlib(self):
        src = (ROOT / "fixtures/lang/mathlib.c").read_text()
        code, ir = compiler.c_to_luau(src)
        ret = {f["name"]: f["ret"] for f in ir["functions"]}
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            fmt = lambda n: "%d" if ret[n] == "int" else "%.17g"
            calls = "".join(f'printf("{fmt(n)}\\n", {n}({", ".join(map(str, a))}));' for n, a in CASES)
            (t / "ref.c").write_text(src + f"\nint main(void){{{calls}return 0;}}\n")
            subprocess.run([CC, "-o", str(t / "ref.exe"), str(t / "ref.c")], check=True, capture_output=True)
            ref = subprocess.run([str(t / "ref.exe")], capture_output=True, text=True, check=True).stdout.split()
            lcalls = "".join(f'print(string.format("{fmt(n)}", M.{n}({", ".join(map(str, a))})))\n' for n, a in CASES)
            (t / "port.luau").write_text(f"local M = (function()\n{code}\nend)()\n{lcalls}")
            port = subprocess.run([LUAU, str(t / "port.luau")], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual((len(ref), len(port)), (len(CASES), len(CASES)))
        for (n, a), r, p in zip(CASES, ref, port):
            self.assertEqual(float(r), float(p), f"{n}{a}: C={r} Luau={p}")


ARRAY_CASES = [("lookup", (0,)), ("lookup", (2,)), ("lookup", (3,)), ("lookup", (5,)), ("accumulate", (13,)),
               ("get_count", (0,)), ("get_count", (1,)), ("get_count", (2,)), ("get_count", (3,)), ("get_hits", ())]


class Arrays(unittest.TestCase):
    def test_rejections(self):
        for src, msg in (("const int t[2] = {1, 2};\nvoid f(void) { t[0] = 3; }", "const"),
                         ("void f(void) { int a[3]; }", "array"), ("int m[2][2];", "array"),
                         ("int t[2];\nint f(float x) { return t[x]; }", "index")):
            with self.assertRaises(compiler.CompileError, msg=src) as e:
                code, ir = compiler.c_to_luau(src)
                errs = [d for d in ir["diagnostics"] if d["level"] == "error"]
                if errs: raise compiler.CompileError(errs[0]["msg"])
            self.assertIn(msg, str(e.exception).lower(), src)

    @unittest.skipUnless(CC and LUAU, "needs clang/gcc and luau (tools/)")
    def test_c_and_luau_agree(self):
        src = (ROOT / "fixtures/lang/arrays.c").read_text()
        code, _ = compiler.c_to_luau(src)
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            calls = "".join(f'printf("%d\\n", {n}({", ".join(map(str, a))}));' for n, a in ARRAY_CASES)
            (t / "ref.c").write_text(src + f"\n#include <stdio.h>\nint main(void){{{calls}return 0;}}\n")
            subprocess.run([CC, "-o", str(t / "ref.exe"), str(t / "ref.c")], check=True, capture_output=True)
            ref = subprocess.run([str(t / "ref.exe")], capture_output=True, text=True, check=True).stdout.split()
            lcalls = "".join(f'print(string.format("%d", M.{n}({", ".join(map(str, a))})))\n' for n, a in ARRAY_CASES)
            (t / "port.luau").write_text(f"local M = (function()\n{code}\nend)()\n{lcalls}")
            port = subprocess.run([LUAU, str(t / "port.luau")], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(ref, port)
        self.assertEqual(len(ref), len(ARRAY_CASES))
        self.assertEqual(ref[1:4], ["16", "255", "0"])  # hex literals; table[5] is zero-filled
        self.assertEqual(ref[9], "13")  # the index expression with a side effect ran once per compound assignment


class StudioPlaytestParsing(unittest.TestCase):
    def test_console_chunks(self):
        from report import playtest
        text = ("noise\n12:00 RPT_BEGIN|abc|3\nRPT|old|0|9,9\n12:00 RPT|abc|0|1,2;3,4\nRPT|abc|2|5.5,6\nRPT_END|abc\n")
        acc, done = playtest.parse_console(text, "abc", ["x", "y"])
        self.assertTrue(done)
        self.assertEqual(playtest.contiguous(acc, 3), [{"x": 1, "y": 2}, {"x": 3, "y": 4}, {"x": 5.5, "y": 6}])  # other runs ignored
        # a later poll after the first lines scrolled away: frames accumulate, and a gap is never compacted
        acc2, _ = playtest.parse_console("RPT|abc|2|5.5,6\n", "abc", ["x", "y"])
        self.assertIsNone(playtest.contiguous(acc2, 3))
        acc2, _ = playtest.parse_console("RPT|abc|0|1,2;3,4\n", "abc", ["x", "y"], acc2)
        self.assertEqual(len(playtest.contiguous(acc2, 3)), 3)
        self.assertIn("Game.game_step(", playtest.probe_script({"inputs": [[0, 1, 0]], "fields": {"x": "get_x"}, "step": "game_step"}, "r1"))


@unittest.skipUnless(ANALYZE, "needs luau-analyze (tools/)")
class LuauTypeCheck(unittest.TestCase):
    """Generated modules and the platform-independent runtime type-check in --!strict."""
    def test_strict(self):
        with tempfile.TemporaryDirectory() as t:
            files = []
            for name, src in (("mathlib", "fixtures/lang/mathlib.c"), ("game", "examples/platformer/game.c")):
                p = Path(t) / f"{name}.luau"; p.write_text(compiler.c_to_luau((ROOT / src).read_text())[0]); files.append(str(p))
            r = subprocess.run([ANALYZE, *files], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class RuntimesAndPipeline(unittest.TestCase):
    """V2 Phase F/J: runtime selection, unified pipeline for 2D/2.5D/3D, Roblox type check."""
    def run_pipeline(self, example, t):
        return cli.pipeline(ROOT / "examples" / example, Path(t) / example)

    def test_all_dimensionalities(self):
        expect = {"platformer": ("2d", "Renderer2D", "Renderer3D"), "game3d": ("3d", "Renderer3D", "Renderer2D"),
                  "lanes25d": ("2.5d", "Renderer25D", "Renderer3D")}
        with tempfile.TemporaryDirectory() as t:
            for ex, (rt, has, hasnt) in expect.items():
                r = self.run_pipeline(ex, t)
                self.assertEqual((r["runtime"], r["pending"], r["failed"]), (rt, [], {}), ex)
                if CC and LUAU: self.assertEqual(r["verdict"], "demonstrated", ex)
                names = [n.text for n in ET.parse(Path(t) / ex / "output/place/Game.rbxlx").getroot().iter("string")]
                self.assertIn(has, names, ex); self.assertNotIn(hasnt, names, ex)  # 2D never gets 3D modules

    @unittest.skipUnless(core.which("luau-lsp") and core.which("rojo"), "needs luau-lsp + rojo")
    def test_roblox_typecheck_catches_errors(self):
        with tempfile.TemporaryDirectory() as t:
            self.run_pipeline("platformer", t)
            place = Path(t) / "platformer/output/place"
            self.assertEqual(studio.typecheck(place)["errors"], 0)
            host = place / "src/client/Host.client.luau"
            host.write_text(host.read_text() + '\nlocal _p = Instance.new("Part")\n_p.Anchord = true\n')
            self.assertGreater(studio.typecheck(place)["errors"], 0)


@unittest.skipUnless(LUAU, "needs luau")
class LuauRuntimeSuite(unittest.TestCase):
    def test_runtime_unit_tests(self):
        r = subprocess.run([LUAU, "tests/luau/run.luau"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
        self.assertIn("0 failed", r.stdout)


class GameConfigLiteral(unittest.TestCase):
    @unittest.skipUnless(LUAU, "needs luau")
    def test_nested_config_round_trips_through_luau(self):
        cfg = {"name": "x\"y", "n": [1, 2.5], "nested": {"a": {"b": [True, False]}, "with space": 3}, "flag": True}
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "c.luau"
            f.write_text("local c = " + cli.lua_literal(cfg) + "\nprint(c.name, c.n[2], c.nested.a.b[1], c.nested['with space'], c.flag)\n")
            r = subprocess.run([LUAU, str(f)], capture_output=True, text=True)
            self.assertEqual(r.stdout.split(), ['x"y', "2.5", "true", "3", "true"], r.stderr)
