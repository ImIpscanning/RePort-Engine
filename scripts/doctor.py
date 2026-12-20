"""Dependency + platform diagnostics: `python scripts/doctor.py [--json]`. Exit 1 if a required tool is missing."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from report import cli, tooling  # noqa: E402

d, t = cli.doctor(), tooling.status()
missing = [n for n, v in t["tools"].items() if v["required"] and not v["installed"]]
if "--json" in sys.argv:
    print(json.dumps({"doctor": d, "pinned": t, "missing_required": missing}, indent=2))
else:
    print(f"RePort Engine doctor  platform={d['platform']}  python={d['python']}\ntools dir: {d['tools_dir']}\n")
    for n, v in t["tools"].items():
        mark = {"MANAGED": "ok ", "EXTERNAL_VERIFIED": "ok "}.get(v["state"], "~  " if v["installed"] else ("-- " if not v["required"] else "XX "))
        note = "" if v["provided_for_platform"] else "  (not provided for this platform: use the system package)"
        print(f"  {mark}{n:13} pinned {v['pinned']:28} {v['state']:17} {v['evidence']}{note}")
    print("\ncapabilities:")
    for k, v in d["capabilities"].items():
        print(f"  {'yes' if v else 'no ':3} {k}")
    for h in d["hints"]:
        print(f"hint: {h}")
    print("\nlegend: ok pinned version | ~ present (unmanaged/other version) | -- optional, absent | XX required, absent")
sys.exit(1 if missing else 0)
