"""V5 §18: GDScript frontend (report/gdfront.py) and Godot project adapter (report/godot.py)."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import cli, core, equivalence, gdfront, godot, uir  # noqa: E402

LUAU = core.which("luau")
GODOT = godot.godot_exe()
FIXTURE = ROOT / "fixtures" / "lang" / "gd_semantics.gd"


def errors(d):
    return [x for x in d if x["level"] == "error"]


def run_luau(code, tail):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "m.luau"
        p.write_text(f"local M = (function()\n{code}\nend)()\n{tail}", encoding="utf-8")
        r = subprocess.run([LUAU, str(p)], capture_output=True, text=True, timeout=120)
    if r.returncode: raise AssertionError(r.stderr[-1500:])
    return r.stdout.strip("\n")


class Parser(unittest.TestCase):
    def test_blocks_and_precedence(self):
        items = gdfront.parse("extends Node\nfunc f(a: int, b := 2) -> int:\n\tif a:\n\t\treturn -2 ** 2\n\telse: return 2 ** 3 ** 2\n")
        f = items[1]
        self.assertEqual([p["name"] for p in f["params"]], ["a", "b"])
        ret1 = f["body"][0]["branches"][0][1][0]["value"]
        self.assertEqual((ret1["t"], ret1["op"], ret1["e"]["op"]), ("un", "-", "**"))  # ** binds tighter than unary minus
        ret2 = f["body"][0]["orelse"][0]["value"]
        self.assertEqual(ret2["l"]["op"], "**")  # left-associative

    def test_node_path_token_stops_at_dot(self):
        items = gdfront.parse("extends Node\nfunc f():\n\treturn $Coins/A.get_child_count()\n")
        call = items[1]["body"][0]["value"]
        self.assertEqual(call["fn"]["obj"], {"t": "node", "line": 3, "path": "Coins/A"})

    def test_syntax_error_has_line(self):
        _, _, d = gdfront.compile_gd("extends Node\nfunc f():\n\tvar x = (1 +\n\n\treturn 1 2\n", "m")
        self.assertEqual(len(errors(d)), 1)
        self.assertIn("syntax error", d[0]["msg"])


class Lowering(unittest.TestCase):
    def test_int_float_division_and_modulo(self):
        code, doc, d = gdfront.compile_gd("extends Node\nfunc f(a: int, b: int, x: float) -> float:\n\tvar i := a / b\n\tvar m := a % b\n"
                                          "\treturn x / 2 + i + m\n", "m")
        self.assertIsNotNone(code, d)
        self.assertEqual(uir.validate(doc), [])
        self.assertIn("R.gd_idiv(a, b)", code)
        self.assertIn("R.gd_imod(a, b)", code)
        self.assertIn("x / 2", code)

    def test_vector_component_assignment_rebinds(self):
        code, _, d = gdfront.compile_gd("extends Node2D\nvar v := Vector2.ZERO\nfunc f():\n\tposition.x += 1.5\n\tv.y = 2\n", "m")
        self.assertIsNotNone(code, d)
        self.assertIn('self.position = R.gd_with(self.position, "x", self.position.x + 1.5)', code)
        self.assertIn('self.v = R.gd_with(self.v, "y", 2)', code)

    def test_unsupported_features_are_located_errors(self):
        src = ("extends Node2D\n"                       # 1
               "func _ready():\n"                       # 2
               "\tawait get_tree().process_frame\n"     # 3 await
               "\tvar t = get_tree()\n"                 # 4 SceneTree
               "\tvar e = Engine.get_frames_drawn()\n"  # 5 singleton
               "\tvar n = get_node('/root/Main')\n"     # 6 absolute path
               "\tvar r = randi()\n"                    # 7 non-deterministic
               "\tvar q = 1.5 % 2\n"                    # 8 float modulo
               "\tvar u\n"                              # 9
               "\tvar w = u / 2\n"                      # 10 int/float division unknown
               "\tvar p = preload('res://x.tscn')\n"    # 11 resources
               "func _input(event):\n"                  # 12 virtual not called
               "\tpass\n"
               "func g(x):\n"                           # 14
               "\treturn x is Node\n")                  # 15 `is`
        code, _, d = gdfront.compile_gd(src, "m")
        self.assertIsNone(code)
        lines = sorted({x["line"] for x in errors(d)})
        self.assertEqual(lines, [3, 4, 5, 6, 7, 8, 10, 11, 12, 15], d)

    def test_rejected_initializer_does_not_cascade(self):
        # the local still exists after its initializer is rejected: one error, not one per later use
        _, _, d = gdfront.compile_gd("extends Node\nfunc f():\n\tvar n := String(name)\n\tvar a = n\n\treturn n\n", "m")
        self.assertEqual([x["line"] for x in errors(d)], [3])

    def test_unsupported_node_type_and_inheritance(self):
        _, _, d = gdfront.compile_gd("extends CharacterBody2D\nfunc _physics_process(delta):\n\tmove_and_slide()\n", "m")
        self.assertEqual([x["line"] for x in errors(d)][:1], [1])
        _, _, d = gdfront.compile_gd('extends "res://base.gd"\n', "m")
        self.assertEqual(errors(d)[0]["line"], 1)

    def test_text_of_untyped_values_warns(self):
        code, _, d = gdfront.compile_gd("extends Node\nvar x = 3.0\nfunc _ready():\n\tprint(x)\n", "m")
        self.assertIsNotNone(code)
        self.assertTrue(any(w["level"] == "warning" and w["line"] == 4 for w in d))


@unittest.skipUnless(LUAU, "needs the luau CLI (tools/bin)")
class LuauRuntime(unittest.TestCase):
    def test_measured_godot_outputs(self):
        # expected strings measured with Godot 4.8 headless (see test_fixture_identical_in_godot for the live check)
        code, _, d = gdfront.compile_gd(
            "extends Node\nfunc _ready():\n\tvar a: int = 7\n\tprint(a / 2, ' ', -7 / 2, ' ', -7 % 3, ' ', 1.0 / 3, ' ', 3.0, ' ', 1e20)\n"
            "\tprint(Vector2(0.1, 1.0 / 3), ' ', Vector2(1, 1).normalized().x, ' ', Vector2(3, 4).length())\n"
            "\tvar d := {'x': 1}\n\td['y'] = 2\n\td['x'] = 5\n\td.erase('x')\n\td['x'] = 1\n\tprint(d, d.keys())\n", "m")
        self.assertIsNotNone(code, d)
        self.assertEqual(run_luau(code, "M.instance()\n").splitlines(), [
            "3 -3 -1 0.33333333333333 3.0 100000000000000000000.0",
            "(0.1, 0.333333) 0.70710676908493 5.0",
            '{ "y": 2, "x": 1 }["y", "x"]'])

    def test_errors_at_run_time_not_silent(self):
        code, _, d = gdfront.compile_gd("extends Node\nfunc f(a: int, b: int):\n\treturn a / b\nfunc g():\n\tvar x := [1]\n\treturn x[3]\n", "m")
        self.assertIsNotNone(code, d)
        self.assertIn("Division by zero", run_luau(code, "print(pcall(M.f, 1, 0))\n"))
        self.assertIn("Out of bounds", run_luau(code, "print(pcall(M.g))\n"))


@unittest.skipUnless(LUAU and GODOT, "needs luau and Godot (tools/godot)")
class AgainstGodot(unittest.TestCase):
    def test_fixture_identical_in_godot(self):
        code, _, d = gdfront.compile_gd(FIXTURE.read_text(encoding="utf-8"), "gd_semantics")
        self.assertIsNotNone(code, errors(d))
        ref = godot.run_script_print(FIXTURE)
        self.assertGreater(len(ref.splitlines()), 20)
        self.assertEqual(run_luau(code, "M.instance()\n"), ref)

    def test_script_mode_trace(self):
        src = ("extends Node\nvar pos := Vector2(0, 0)\nvar n: int = 0\nfunc step(l: int, r: int, j: int) -> void:\n"
               "\tpos += Vector2(r - l, j) * 0.1\n\tn += l + r * 2\nfunc get_x() -> float:\n\treturn pos.x\n"
               "func get_n() -> int:\n\treturn n / 3\n")
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "logic.gd"; f.write_text(src, encoding="utf-8")
            tr = {"inputs": [[0, 1, 0], [1, 0, 1], [0, 1, 1]] * 20, "fields": {"x": "get_x", "n": "get_n"}, "step": "step"}
            ref = equivalence.run_gd_trace(f, tr)
            code, _, d = gdfront.compile_gd(src, "logic")
            m = Path(t) / "logic.luau"; m.write_text(code, encoding="utf-8")
            port = equivalence.run_luau_trace(m, cli.luau_trace_harness(tr))
        for x in (ref, port): x["inputs"] = tr["inputs"]
        self.assertEqual(equivalence.compare(ref, port)["verdict"], "demonstrated")

    def test_examples_match_godot(self):
        for case in ("godot_2d", "godot_3d"):
            cfg = json.loads((ROOT / "examples" / case / "report.game.json").read_text(encoding="utf-8"))
            tr = cfg["trace"]
            with tempfile.TemporaryDirectory() as t:
                rep = godot.transform_project(ROOT / "examples" / case, Path(t), cfg)
                self.assertEqual(rep["status"], "transformed", rep["diagnostics"])
                port = equivalence.run_luau_trace(Path(t) / "project.luau", cli.luau_trace_harness(tr))
            ref = equivalence.run_gd_trace(ROOT / "examples" / case / "project.godot", tr)
            for x in (ref, port): x["inputs"] = tr["inputs"]
            self.assertEqual(equivalence.compare(ref, port)["verdict"], "demonstrated", case)


TSCN = """[gd_scene load_steps=4 format=3 uid="uid://abc"]

[ext_resource type="Texture2D" uid="uid://tex" path="res://icon.png" id="1_tex"]
[ext_resource type="Script" path="res://hero.gd" id="2_s"]

[sub_resource type="RectangleShape2D" id="Shape_1"]
size = Vector2(16, 32)

[node name="Root" type="Node2D"]

[node name="Hero" type="Node2D" parent="."]
position = Vector2(10, 20.5)
script = ExtResource("2_s")
speed = 150.0
tags = [
 "a",
 "b"
]

[node name="Sprite" type="Sprite2D" parent="Hero"]
texture = ExtResource("1_tex")

[node name="Hit" type="CollisionShape2D" parent="Hero"]
shape = SubResource("Shape_1")

[connection signal="hit" from="Hero" to="." method="_on_hit"]
"""


class Adapter(unittest.TestCase):
    def project(self, t, files):
        for name, text in files.items(): (Path(t) / name).write_text(text, encoding="utf-8")
        return Path(t)

    def test_parse_resource(self):
        secs = godot.parse_resource(TSCN)["sections"]
        self.assertEqual([s["tag"] for s in secs], ["gd_scene", "ext_resource", "ext_resource", "sub_resource", "node", "node",
                                                     "node", "node", "connection"])
        hero = secs[5]
        self.assertEqual(hero["attrs"], {"name": "Hero", "type": "Node2D", "parent": "."})
        self.assertEqual(hero["props"]["position"], {"ctor": "Vector2", "args": [10, 20.5]})
        self.assertEqual(hero["props"]["tags"], ["a", "b"])
        t3 = godot.parse_resource("[node name=\"N\" type=\"Node3D\"]\ntransform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 1.5, -2, 3e-1)\n")
        self.assertEqual(t3["sections"][0]["props"]["transform"]["args"][9:], [1.5, -2, 0.3])

    def test_scene_layers_and_assets(self):
        with tempfile.TemporaryDirectory() as t:
            p = self.project(t, {"project.godot": 'config_version=5\n[application]\nrun/main_scene="res://s.tscn"\n', "s.tscn": TSCN,
                                 "hero.gd": "extends Node2D\nsignal hit\n@export var speed := 10.0\nvar tags: Array = []\nfunc _on_x():\n\tpass\n",
                                 "icon.png": "not really a png"})
            r = godot.adapt(p)
        doc = r["uir"]
        self.assertEqual(uir.validate(doc), [])
        self.assertEqual(r["dimensionality"], "2d")
        ids = {n["id"]: n for n in doc["scene"]["nodes"]}
        self.assertEqual(ids["Root/Hero/Sprite"]["parent"], "Root/Hero")
        self.assertEqual(ids["Root/Hero"]["transform"]["position"], {"t": "Vector2", "v": [10.0, 20.5]})
        tex = [a for a in doc["assets"]["items"] if a["kind"] == "texture"][0]
        self.assertEqual((tex["status"], len(tex["sha256"])), ("not-converted", 64))
        self.assertEqual(doc["scene"]["colliders"][0]["kind"], "RectangleShape2D")
        msgs = " ".join(d["msg"] for d in r["diagnostics"])
        self.assertIn("Sprite2D", msgs)  # behaviour/visual not ported is diagnosed
        self.assertIn("has no method _on_hit", msgs)  # Root has no script with that method
        self.assertIsNone(r["luau"])  # errors -> no game module

    def test_two_d_never_becomes_three_d(self):
        nodes = lambda *ts: [{"type": x} for x in ts]
        self.assertEqual(godot.dimensionality(nodes("Node", "Node2D", "Label"))[0], "2d")
        self.assertEqual(godot.dimensionality(nodes("Node", "Node3D", "Label"))[0], "3d")
        self.assertEqual(godot.dimensionality(nodes("Node2D", "Node3D"))[0], "2d")
        self.assertEqual(godot.dimensionality(nodes("Node"))[0], "2d")
        cfg = json.loads((ROOT / "examples" / "godot_2d" / "report.game.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(godot.ResourceError):
                godot.transform_project(ROOT / "examples" / "godot_2d", Path(t), {**cfg, "kind": "3d"})
            rep = godot.transform_project(ROOT / "examples" / "godot_2d", Path(t), cfg)
            self.assertEqual((rep["status"], rep["dimensionality"]), ("transformed", "2d"))
            self.assertTrue((Path(t) / "project.luau").is_file())

    def test_three_d_example_assets_converted_locally(self):
        r = godot.adapt(ROOT / "examples" / "godot_3d")
        self.assertEqual(r["dimensionality"], "3d")
        st = {a["status"] for a in r["uir"]["assets"]["items"]}
        self.assertEqual(st, {"converted-locally"})
        self.assertNotIn("imported-in-roblox", json.dumps(r["uir"]))


if __name__ == "__main__":
    unittest.main()
