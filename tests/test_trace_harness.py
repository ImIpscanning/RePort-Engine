import tempfile, unittest
from pathlib import Path
from report import cli, core, equivalence

# repository-written module (not user input): booleans from getters and 2-wide inputs
MOD = "local M = {}\nlocal s = 0\nfunction M.step(a, b) s = s + a * 10 + b end\nfunction M.total() return s end\nfunction M.big() return s > 15, 'x' end\nreturn M\n"
TRACE = {"inputs": [[1, 2], [0, 5], [1, 0]], "step": "step", "fields": {"total": "total", "big": "big"}}
WANT = [{"total": 12, "big": 0}, {"total": 17, "big": 1}, {"total": 27, "big": 1}]


class TraceHarness(unittest.TestCase):
    @unittest.skipUnless(core.which("lua"), "lua not installed")
    def test_lua_reference_any_width_and_booleans(self):
        with tempfile.TemporaryDirectory() as t:
            m = Path(t) / "m.lua"; m.write_text(MOD, encoding="utf-8")
            self.assertEqual(equivalence.run_lua_trace(m, TRACE)["frames"], WANT)

    @unittest.skipUnless(core.which("luau"), "luau not installed")
    def test_luau_port_booleans(self):
        with tempfile.TemporaryDirectory() as t:
            m = Path(t) / "m.luau"; m.write_text(MOD, encoding="utf-8")
            self.assertEqual(equivalence.run_luau_trace(m, cli.luau_trace_harness(TRACE))["frames"], WANT)


if __name__ == "__main__":
    unittest.main()
