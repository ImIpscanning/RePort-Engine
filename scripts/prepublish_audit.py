"""Pre-publication audit (spec: GitHub release §16) over the files git would publish.
`python scripts/prepublish_audit.py [--json]` -> exit 1 on any finding. Read-only; also run in CI."""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from report import detect  # noqa: E402

SECRETS = [  # high-signal token formats only, to keep false positives near zero
    (r"AKIA[0-9A-Z]{16}", "AWS access key"), (r"gh[pousr]_[A-Za-z0-9]{36,}", "GitHub token"),
    (r"github_pat_[A-Za-z0-9_]{40,}", "GitHub fine-grained token"), (r"sk-(ant-)?[A-Za-z0-9_-]{32,}", "API secret key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "Slack token"), (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"_\|WARNING:-DO-NOT-SHARE-THIS", "Roblox .ROBLOSECURITY cookie"), (r"AIza[0-9A-Za-z_-]{35}", "Google API key"),
]
PERSONAL = [  # absolute user/home paths and drive-specific tool locations
    (r"[A-Za-z]:\\\\?Users\\\\?[^\\\s\"'`]+\\\\?(Desktop|Downloads|AppData|Documents)", "Windows user path"),
    (r"/(home|Users)/[a-z][\w.-]+/", "home directory path"), (r"[A-Za-z]:[\\/]RePort-Engine-tools", "maintainer tool path"),
    (r"\b[\w.+-]+@(gmail|hotmail|outlook|yahoo|icloud)\.com\b", "personal e-mail"),
]
ALLOW_PERSONAL = {"scripts/prepublish_audit.py"}  # the patterns themselves
MAX_BYTES = 2_000_000
REQUIRED = ["LICENSE", "THIRD_PARTY_NOTICES.md", "ATTRIBUTIONS.md", "SECURITY.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
            "README.md", "README.es.md", "CHANGELOG.md", "tools.lock.json", ".gitignore"]


def tracked():
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [p for p in r.stdout.splitlines() if (ROOT / p).is_file()]


def audit(files=None):
    files = tracked() if files is None else files
    findings = []
    for rel in files:
        p = ROOT / rel
        size = p.stat().st_size
        if size > MAX_BYTES:
            findings.append((rel, f"large file ({size} bytes): tools/assets must be downloaded, not committed"))
        info = (detect.sniff(p) if size else None) or {}
        if info:  # any recognized executable/ROM header, whatever the extension
            findings.append((rel, f"{info.get('platform') or 'executable'} detected by header ({info['format']}): binaries/ROMs are never published"))
        if rel.startswith(("tools/", "output/", "input/")) or "/_downloads/" in rel:
            findings.append((rel, "generated or downloaded path is tracked"))
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pat, what in SECRETS:
            if re.search(pat, text):
                findings.append((rel, f"possible secret: {what}"))
        if rel not in ALLOW_PERSONAL:
            for pat, what in PERSONAL:
                m = re.search(pat, text)
                if m:
                    findings.append((rel, f"{what}: {m.group(0)[:60]}"))
    for req in REQUIRED:
        if req not in files:
            findings.append((req, "required release file missing"))
    return [{"file": f, "issue": i} for f, i in findings]


if __name__ == "__main__":
    res = audit()
    if "--json" in sys.argv:
        print(json.dumps({"ok": not res, "findings": res}, indent=1))
    else:
        for r in res: print(f"{r['file']}: {r['issue']}")
        print("prepublish audit:", "OK" if not res else f"{len(res)} finding(s)")
    sys.exit(1 if res else 0)
