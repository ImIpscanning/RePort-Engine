"""Blender pipeline tests (spec V2 §12 mandatory cases 1-6). Real Blender runs; skipped if Blender is absent."""
import subprocess, tempfile, unittest
from pathlib import Path
from report import blender, core

BLENDER = core.which("blender")


@unittest.skipUnless(BLENDER, "needs Blender (tools/blender)")
class BlenderPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); t = Path(cls.tmp.name)
        cls.src, cls.out = t / "src", t / "out"
        subprocess.run([BLENDER, "--background", "--factory-startup", "--python",
                        str(blender.SCRIPTS / "make_fixtures.py"), "--", str(cls.src)], check=True, capture_output=True, timeout=300)
        cls.r = {p.name: blender.convert(p, cls.out, scale=blender.STUDS_PER_METRE)
                 for p in sorted(cls.src.iterdir()) if p.suffix in (".glb", ".obj")}

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_all_roundtrips_verified(self):
        for name, r in self.r.items():
            self.assertTrue(r["verification"]["ok"], f"{name}: {r['verification']}")
            self.assertTrue(Path(r["outputs"]["fbx"]).exists() and Path(r["outputs"]["blend"]).exists())

    def test_static_dimensions_and_orientation(self):  # case 1: 1x2x3 m box, axes must not swap
        for n in ("static_crate.glb", "static_crate.obj"):
            got = self.r[n]["verification"]["size_detail"]["got"]
            self.assertEqual([round(g * 0.28, 3) for g in got], [1.0, 2.0, 3.0], n)

    def test_scene_hierarchy(self):  # case 2
        parents = {o["name"]: o["parent"] for o in self.r["scene_house.glb"]["objects"]}
        self.assertEqual(parents["Chimney"], "Roof"); self.assertEqual(parents["Roof"], "Base")

    def test_material_texture(self):  # case 3
        m = self.r["textured_sign.glb"]["materials"][0]
        self.assertTrue(m["base_color_textured"]); self.assertEqual(m["textures"][0]["size"], [16, 16])

    def test_rig_and_animation(self):  # cases 4, 5
        r = self.r["rigged_arm.glb"]
        self.assertEqual(sorted(b["name"] for b in r["armatures"][0]["bones"]), ["Lower", "Upper"])
        self.assertEqual((r["actions"][0]["frame_start"], r["actions"][0]["frame_end"]), (1.0, 24.0))
        self.assertTrue(next(o for o in r["objects"] if o["name"] == "Limb")["skinned"])
        self.assertEqual(r["ignored_helpers"], ["Icosphere"])

    def test_collision_proxy(self):  # case 6
        flags = {o["name"]: o["collision"] for o in self.r["collision_rock.glb"]["objects"]}
        self.assertEqual(flags, {"Rock": False, "Rock_COL": True})

    def test_verification_detects_wrong_scale(self):  # mutation: the check must be able to fail
        r = self.r["scene_house.glb"]
        back = blender.run("inspect", r["outputs"]["fbx"], self.out)
        self.assertFalse(blender.verify(r, back, 1.0)["ok"])

    def test_unsupported_format(self):
        bad = Path(self.tmp.name) / "x.3ds"; bad.write_bytes(b"\0")
        with self.assertRaises(blender.BlenderError): blender.run("inspect", bad, self.out)


if __name__ == "__main__":
    unittest.main()
