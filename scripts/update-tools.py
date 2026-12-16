"""Check pinned tools against upstream releases (read-only): `python scripts/update-tools.py [--install]`.
Re-pinning is a reviewed edit of tools.lock.json (new URL + publisher sha256); this script never edits the lock.
--install (re)installs exactly the pinned versions (same as `report setup --force`)."""
import json, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from report import tooling  # noqa: E402

LATEST = {  # where to read the newest version (GitHub redirect, no API token needed)
    "luau": "luau-lang/luau", "rojo": "rojo-rbx/rojo", "luau-lsp": "JohnnyMorganz/luau-lsp",
    "llvm-mingw": "mstorsjo/llvm-mingw", "ghidra": "NationalSecurityAgency/ghidra", "rea": "morluto/rea",
}


def latest_tag(repo):
    req = urllib.request.Request(f"https://github.com/{repo}/releases/latest", method="HEAD",
                                 headers={"User-Agent": "report-engine-update-check"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.geturl().rsplit("/", 1)[-1]


if "--install" in sys.argv:
    r = tooling.install(optional=True, force=True); print(json.dumps(r, indent=1)); sys.exit(0 if r["ok"] else 1)
tools, rows = tooling.lock()["tools"], []
for name, repo in LATEST.items():
    try:
        tag = latest_tag(repo)
    except Exception as e:  # network errors are reported, not fatal
        tag = f"error: {e}"
    pinned = tools[name]["version"]
    digits = lambda s: re.findall(r"\d+", s)  # noqa: E731
    lt = digits(tag)  # compare only the numeric parts the upstream tag carries (e.g. "Ghidra_12.2_build" -> 12, 2)
    rows.append({"tool": name, "pinned": pinned, "latest": tag, "newer": bool(lt) and lt != digits(pinned)[:len(lt)]})
print(json.dumps(rows, indent=1))
