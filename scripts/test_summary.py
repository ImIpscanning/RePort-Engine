"""Runs the unittest suite and reports discovered / run / passed / failed / errors / skipped separately, with every skip
reason grouped, so skipped tests are never presented as executed. Exit code 1 on any failure or error.
    python scripts/test_summary.py [--json out.json] [pattern]"""
import collections, json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv):
    out = argv[argv.index("--json") + 1] if "--json" in argv else None
    pattern = next((a for a in argv if a.endswith(".py") and a != out), "test*.py")
    sys.path.insert(0, str(ROOT / "tests"))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern=pattern)
    discovered = suite.countTestCases()
    res = unittest.TextTestRunner(verbosity=0, stream=sys.stderr).run(suite)
    skipped = len(res.skipped)
    report = {"discovered": discovered, "run": res.testsRun - skipped, "passed": res.testsRun - skipped - len(res.failures) - len(res.errors),
              "failed": len(res.failures), "errors": len(res.errors), "skipped": skipped,
              "skip_reasons": dict(collections.Counter(r for _, r in res.skipped).most_common())}
    print(json.dumps(report, indent=1))
    if out: Path(out).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
