import unittest
from pathlib import Path
from report import compiler

ROOT = Path(__file__).resolve().parent.parent


class SubsetScan(unittest.TestCase):
    def test_flags_each_construct_with_alternative(self):
        src = '#include <stdio.h>\nunsigned int a[4][4];\nint f(int *p) { printf("x"); return rand(); }\nint main() { return 0; }\n'
        got = {x["construct"] for x in compiler.subset_scan(src)}
        for want in ("#include <stdio.h>", "unsigned type", "multi-dimensional array", "pointer or address-of",
                     "string literal", "C library / platform I/O call", "non-deterministic library call", "main() loop"):
            self.assertIn(want, got)
        self.assertTrue(all(x["alternative"] for x in compiler.subset_scan(src)))

    def test_no_false_positives_on_subset_examples(self):
        for f in ["platformer/game.c", "gb_homebrew/game.c", "nes_homebrew/game.c", "snes_homebrew/game.c",
                  "game3d/game3d.c", "lanes25d/lanes.c"]:
            self.assertEqual(compiler.subset_scan((ROOT / "examples" / f).read_text(encoding="utf-8")), [], f)

    def test_comments_ignored(self):
        self.assertEqual(compiler.subset_scan('int x; // printf("a")\n/* int *p; */\n'), [])


if __name__ == "__main__":
    unittest.main()
