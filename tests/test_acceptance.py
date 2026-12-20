"""Negative tests for scripts/acceptance.py: corrupted or simulated artifacts must not pass (V1 spec §19)."""
import importlib.util, json, shutil, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("acceptance", ROOT / "scripts" / "acceptance.py")
acc = importlib.util.module_from_spec(spec); spec.loader.exec_module(acc)
CASE = "cpp_game"


@unittest.skipUnless((ROOT / "output" / CASE / "export" / "state.json").exists(), "run report pipeline examples/cpp_game output/cpp_game first")
class AcceptanceRejects(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "examples" / CASE, self.tmp / "examples" / CASE)
        shutil.copytree(ROOT / "output" / CASE / "export", self.tmp / "output" / CASE / "export")
        self.ex, self.exp = self.tmp / "examples" / CASE, self.tmp / "output" / CASE / "export"

    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def status(self, col): return acc.check(CASE, self.tmp)[col][0]

    def test_baseline_passes_core_columns(self):
        r = acc.check(CASE, self.tmp)
        for c in ["input", "adapter", "IR", "Luau", "Rojo", "rbxl", "rbxlx", "behaviour", "fidelity", "Studio", "render"]:
            self.assertEqual(r[c][0], "PASS", (c, r[c]))

    def test_empty_and_corrupt_files(self):
        (self.exp / "transform_report.json").write_text("")
        (self.exp / "place" / "Game.rbxl").write_bytes(b"not a place")
        (self.exp / "place" / "Game.rbxlx").write_text("<roblox")
        self.assertEqual([self.status(c) for c in ("adapter", "rbxl", "rbxlx")], ["FAIL"] * 3)

    def test_simulated_or_skipped_results(self):
        eq = json.loads((self.exp / "equivalence_report.json").read_text(encoding="utf-8"))
        eq["verdict"] = "insufficient-evidence"; eq.pop("trace", None)
        (self.exp / "equivalence_report.json").write_text(json.dumps(eq))
        st = json.loads((self.ex / "studio-playtest.json").read_text(encoding="utf-8"))
        st["trace"]["studio_frames"] = 0; st["trace"]["frames_compared"] = 0
        (self.ex / "studio-playtest.json").write_text(json.dumps(st))
        self.assertEqual((self.status("behaviour"), self.status("Studio")), ("FAIL", "FAIL"))

    def test_black_screenshot_rejected(self):
        from PIL import Image
        Image.new("RGB", (320, 200), (20, 22, 28)).save(self.ex / "evidence" / "studio" / "host_after.jpg")
        self.assertEqual(self.status("render"), "FAIL")

    def test_replaced_screenshot_rejected(self):
        # a different, non-black image swapped in after the session no longer matches the recorded sha256
        shot = self.ex / "evidence" / "studio" / "host_after.jpg"
        shutil.copyfile(self.ex / "evidence" / "studio" / "host_before.jpg", shot)
        self.assertEqual(self.status("render"), "FAIL")

    def test_invalid_ir_and_missing_hash(self):
        ir = next(self.exp.rglob("*.uir.json")); ir.write_text(json.dumps({"uir": "3"}))
        man = json.loads((self.exp / "asset_manifest.json").read_text(encoding="utf-8"))
        man["assets"][0].pop("sha256"); (self.exp / "asset_manifest.json").write_text(json.dumps(man))
        self.assertEqual((self.status("IR"), self.status("assets")), ("FAIL", "FAIL"))

    def test_project_without_scripts(self):
        for f in (self.exp / "luau").glob("*.luau"): f.unlink()
        self.assertEqual(self.status("Luau"), "FAIL")


if __name__ == "__main__":
    unittest.main()
