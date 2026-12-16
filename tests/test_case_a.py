"""Case A (own EXE): REA+Ghidra decompilation and the committed reconstruction, checked against the EXE itself as oracle.
The EXE is rebuilt here from examples/exe_case/main.c (our own CC0 code) and never committed."""
import random, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from report import cli, compiler, core, equivalence, rea  # noqa: E402

ROOT = core.REPO_ROOT
CC, LUAU = core.which("clang") or core.which("gcc"), core.which("luau")
FIELDS = {"x": "get_x", "y": "get_y", "score": "get_score"}
RECON = ROOT / "examples/exe_case/reconstructed/game.c"


def player_trace(seed, n=3000, right_bias=0.75):
    """Held inputs biased to the right so traces reach the steps, gem, pit and respawn."""
    rnd, ins = random.Random(seed), []
    while len(ins) < n:
        r = int(rnd.random() < right_bias); l = int(not r and rnd.random() < 0.5)
        ins += [[l, r, int(rnd.random() < 0.3)]] * rnd.randint(1, 40)
    return ins[:n]


@unittest.skipUnless(CC and LUAU, "needs a C compiler and luau")
class CaseAOracle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); t = Path(cls.tmp.name)
        cls.exe = t / ("own.exe" if sys.platform == "win32" else "own")
        subprocess.run([CC, "-O1", "-o", str(cls.exe), str(ROOT / "examples/exe_case/main.c")], check=True, capture_output=True)
        cls.port = t / "game.luau"; cls.port.write_text(compiler.c_to_luau(RECON.read_text(encoding="utf-8"))[0], encoding="utf-8")

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def verdict(self, module, ins):
        ref = equivalence.run_exe_trace(self.exe, ins, list(FIELDS))
        port = equivalence.run_luau_trace(module, cli.luau_trace_harness({"inputs": ins, "fields": FIELDS}))
        ref["inputs"] = port["inputs"] = ins
        return equivalence.compare(ref, port)

    def test_reconstruction_matches_exe(self):
        traces = [player_trace(s) for s in range(10)]
        for ins in traces:
            r = self.verdict(self.port, ins)
            self.assertEqual(r["verdict"], "demonstrated", r.get("first_mismatch"))

    def test_mutations_are_detected(self):
        src = RECON.read_text(encoding="utf-8")
        for old, new in (("vy = -110;", "vy = -108;"), ("2304", "2048")):
            self.assertIn(old, src)
            m = Path(self.tmp.name) / "mut.luau"
            m.write_text(compiler.c_to_luau(src.replace(old, new, 1))[0], encoding="utf-8")
            self.assertIn("incompatible", {self.verdict(m, player_trace(s))["verdict"] for s in range(10)}, old)

    def test_pipeline_does_not_run_unauthorized_oracle(self):
        """Without 'exe-oracle' the EXE is never started; since V4 (D-V4-06) that is reported as missing evidence
        (blocking: false) instead of stopping the local pipeline."""
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"; (src / "reconstructed").mkdir(parents=True); (src / "build").mkdir()
            for f in ("report.manifest.json", "report.game.json", "host.client.luau"):
                (src / f).write_text((ROOT / "examples/exe_case" / f).read_text(encoding="utf-8").replace('"exe-oracle"', '"none"'), encoding="utf-8")
            (src / "reconstructed/game.c").write_text(RECON.read_text(encoding="utf-8"), encoding="utf-8")
            (src / "build/platformer.exe").write_bytes(self.exe.read_bytes())
            with mock.patch("report.equivalence.run_exe_trace", side_effect=AssertionError("EXE run without exe-oracle")):
                r = cli.pipeline(src, Path(t) / "proj")
            self.assertEqual(r["failed"], {})
            res = core.Project(Path(t) / "proj").state()["completed"]["test"]["result"]
            self.assertEqual((res["verdict"], res["blocking"]), ("insufficient-evidence", False))
            self.assertIn("exe-oracle", res["missing"][0])


@unittest.skipUnless(rea.decompiler_available() and CC, "needs pinned Ghidra + JDK (report setup ghidra) and clang")
class CaseADecompile(unittest.TestCase):
    def test_ghidra_decompiles_own_exe(self):
        with tempfile.TemporaryDirectory() as t:
            exe = Path(t) / "own.exe"
            subprocess.run([CC, "-O1", "-o", str(exe), str(ROOT / "examples/exe_case/main.c")], check=True, capture_output=True)
            r = rea.decompile(exe, Path(t) / "an", name="step")
            self.assertEqual((r["provider"]["id"], r["counts"]["written"], r["counts"]["failed"]), ("ghidra", 1, 0))
            body = (Path(t) / "an" / r["functions"][0]).read_text(encoding="utf-8")
            self.assertIn("void step(", body); self.assertIn("not original source", body)


if __name__ == "__main__":
    unittest.main()
