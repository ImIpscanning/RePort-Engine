import tempfile, unittest
from pathlib import Path
from report import core, equivalence


@unittest.skipUnless(core.which("luau"), "luau CLI not installed")
class UnicodePaths(unittest.TestCase):
    def test_luau_trace_in_non_ascii_folder_with_spaces(self):
        # regression: luau opened argv paths in the ANSI code page on Windows and failed on 'ñ'
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "prueba ñandú"; d.mkdir()
            m = d / "game.luau"; m.write_text("return { v = function() return 7 end }", encoding="utf-8")
            self.assertEqual(equivalence.run_luau_trace(m, 'print("[" .. Game.v() .. "]")'), [7])


if __name__ == "__main__":
    unittest.main()
