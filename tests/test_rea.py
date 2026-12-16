"""REA integration tests: real REA 7.1.0 runs on a binary we compile ourselves. Skipped if REA or clang is absent."""
import json, shutil, subprocess, tempfile, unittest
from pathlib import Path
from report import rea, core, cli

CC = core.which("clang")
ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(rea.available() and CC, "needs tools/rea + tools/node and clang")
class REAIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); t = Path(cls.tmp.name)
        cls.src = t / "src"; cls.src.mkdir()
        subprocess.run([CC, "-O1", "-o", str(cls.src / "own.exe"), str(ROOT / "examples/exe_case/main.c")], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_version_pinned(self):
        self.assertEqual(rea.run("--version"), rea.PINNED_VERSION)

    def test_static_evidence_with_provenance(self):
        idx = rea.analyze_artifact(self.src / "own.exe", Path(self.tmp.name) / "ev")
        self.assertEqual(idx["errors"], [])
        self.assertEqual({r["operation"] for r in idx["records"]}, {"inspect_artifact", "inspect_pe_imports", "audit_release_exposure"})
        pe = json.loads((Path(self.tmp.name) / "ev" / next(r["file"] for r in idx["records"] if r["operation"] == "inspect_pe_imports")).read_text())
        s = rea.summarize_pe(pe)
        self.assertEqual((s["architecture"], s["bits"]), ("amd64", 64))
        self.assertTrue(any("scanf" in f for fs in s["imports"].values() for f in fs))  # main.c reads input with scanf

    def test_evidence_for_other_file_rejected(self):
        ev = rea.run("inspect-artifact", self.src / "own.exe")
        other = self.src / "other.bin"; other.write_bytes(b"different")
        self.assertTrue(any("sha256" in e for e in rea.validate_evidence(ev, other)))

    def test_allowlist(self):
        with self.assertRaises(rea.REAError): rea.run("debug-with-gdb", "x")

    def test_pipeline_records_analysis(self):
        src = Path(self.tmp.name) / "case"; src.mkdir()
        shutil.copy(self.src / "own.exe", src)
        m = json.loads((ROOT / "examples/platformer/report.manifest.json").read_text())
        m["authorized_integrations"].append("rea")
        (src / "report.manifest.json").write_text(json.dumps(m))
        proj = Path(self.tmp.name) / "proj"
        cli.main(["init", str(proj), "--source", str(src)]); cli.main(["inspect", str(proj)])
        prof = core.Project(proj).state()["completed"]["inspect"]["result"]
        self.assertEqual(prof["binaries"][0]["arch"], "x86_64")
        self.assertEqual(len(prof["analysis"][0]["records"]), 3)


if __name__ == "__main__":
    unittest.main()
