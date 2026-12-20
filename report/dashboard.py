"""Static, self-contained HTML dashboard built only from RePort's own state (no network, no JS dependencies):
tool versions, integration status, requirement matrix totals and per-project phases/verdicts.
`report dashboard [project ...] [-o file]`."""
import html, json, re, time
from pathlib import Path
from . import core, tooling

STATUS_ORDER = ["VERIFIED", "IMPLEMENTED_NOT_VERIFIED", "PARTIAL", "BLOCKED", "UNSUPPORTED", "NOT_STARTED"]
CSS = """
:root{--bg:#14171f;--panel:#1c2030;--ink:#e6e8ee;--mute:#9aa3b5;--line:#2c3246;--ok:#3fb67a;--warn:#e0a63a;--bad:#e2565b;--info:#5aa9e6}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:20px 28px;border-bottom:1px solid var(--line)}h1{margin:0;font-size:20px}header p{margin:4px 0 0;color:var(--mute)}
main{display:grid;gap:18px;padding:22px 28px;grid-template-columns:repeat(auto-fit,minmax(380px,1fr))}
section{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
h2{margin:0 0 10px;font-size:15px}table{width:100%;border-collapse:collapse}td,th{padding:4px 6px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--mute);font-weight:500}.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}
.ok{background:#1f4632;color:#8ff0bd}.warn{background:#4a3a17;color:#f6cf7d}.bad{background:#4d2124;color:#ff9da1}.info{background:#1c3550;color:#a9d3fb}
.bar{display:flex;height:12px;border-radius:6px;overflow:hidden;margin:6px 0 10px}.bar span{display:block}
small{color:var(--mute)}code{color:#c8d3f5}
"""
PILL = {"MANAGED": "ok", "EXTERNAL_VERIFIED": "ok", "VERSION_MISMATCH": "warn", "MISSING": "bad", "CORRUPTED": "bad",
        "UNVERIFIED": "warn", "NOT_PROBED": "info", "FAILED": "bad", "EXPERIMENTAL": "warn", "PARTIAL": "warn", "VERIFIED": "ok", "demonstrated": "ok", "installed": "ok", True: "ok", "IMPLEMENTED_NOT_VERIFIED": "info",
        "approximate": "info", "PARTIAL": "warn", "known-differences": "warn", "unmanaged": "warn", "BLOCKED": "bad",
        "incompatible": "bad", False: "bad", "insufficient-evidence": "warn", "UNSUPPORTED": "bad", "NOT_STARTED": "bad"}
BAR = {"VERIFIED": "var(--ok)", "IMPLEMENTED_NOT_VERIFIED": "var(--info)", "PARTIAL": "var(--warn)", "BLOCKED": "var(--bad)",
       "UNSUPPORTED": "#7d3b3e", "NOT_STARTED": "#3a3f52"}


def pill(v, text=None):
    return f'<span class="pill {PILL.get(v, "info")}">{html.escape(str(text if text is not None else v))}</span>'


def requirement_counts():
    req = (core.REPO_ROOT / "docs/REQUIREMENTS.md")
    counts = {s: 0 for s in STATUS_ORDER}
    if req.exists():
        si = None
        for line in req.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.split("|")]
            if "Status" in cells: si = cells.index("Status"); continue
            if si and len(cells) > si and re.match(r"REQ-\d+", cells[1] if len(cells) > 1 else ""):
                st = cells[si].split()[0] if cells[si] else ""
                if st in counts: counts[st] += 1
    return counts


def project_rows(projects):
    rows = []
    for d in projects:
        p = core.Project(d)
        if not p.state_file.exists(): continue
        st = p.state(); test = st["completed"].get("test", {}).get("result", {})
        build = st["completed"].get("build", {}).get("result", {})
        rows.append({"name": p.config.get("name", Path(d).name), "done": len(st["completed"]), "failed": list(st["failed"]),
                     "runtime": build.get("runtime"), "typecheck": (build.get("typecheck") or {}).get("errors"),
                     "verdict": test.get("verdict", "not run"), "frames": test.get("frames_compared")})
    return rows


EXPERIMENTAL = ("unity", "unreal")  # references are RePort stand-ins until checked against the official engines (B-14)
PILL.update({"PLAYABLE_VERIFIED": "ok", "PLAYABLE_WITH_LIMITATIONS": "info", "PARTIALLY_PLAYABLE": "warn",
             "NOT_PLAYABLE": "bad", "NOT_TESTED": "bad", "experimental": "warn"})


def playability_rows():
    """examples/*/studio-playtest.json: what was actually run in Roblox Studio."""
    rows = []
    for f in sorted((core.REPO_ROOT / "examples").glob("*/studio-playtest.json")):
        d = json.loads(f.read_text(encoding="utf-8")); hc = d.get("host_check")
        if hc is None and d.get("checks"): hc = {"checks": d["checks"]}  # 2026-12-16 record format
        rows.append({"case": f.parent.name, "status": d.get("status", "NOT_TESTED"), "trace": (d.get("trace") or {}).get("verdict"),
                     "frames": (d.get("trace") or {}).get("studio_frames"), "host": isinstance(hc, dict),
                     "restart": isinstance(hc, dict) and ("restart" in hc or any("respawn" in str(c.get("check", "")) or "restart" in str(c.get("check", "")) for c in hc.get("checks", []) if isinstance(c, dict))), "limits": len(d.get("limitations", [])),
                     "experimental": f.parent.name.startswith(EXPERIMENTAL)})
    return rows


def perf_rows():
    f = core.REPO_ROOT / "docs" / "PERFORMANCE.json"
    return json.loads(f.read_text(encoding="utf-8")).get("results", []) if f.exists() else []


def render(projects=(), integrations=None):
    counts, tools = requirement_counts(), tooling.status()
    total = sum(counts.values()) or 1
    bar = "".join(f'<span title="{s} {n}" style="width:{100 * n / total}%;background:{BAR[s]}"></span>' for s, n in counts.items() if n)
    req = "".join(f"<tr><td>{pill(s)}</td><td>{n}</td></tr>" for s, n in counts.items())
    tl = "".join(f"<tr><td><code>{html.escape(n)}</code></td><td>{html.escape(v['pinned'])}</td>"
                 f"<td>{pill(v['state'])} <small>{html.escape(v['evidence'])}</small></td></tr>"
                 for n, v in tools["tools"].items())
    integ = ""
    for n, v in (integrations or {}).items():
        avail = v.get("available")
        note = v.get("note") or v.get("error") or ", ".join(v.get("missing", []) or [])
        integ += f"<tr><td><code>{html.escape(n)}</code></td><td>{pill(v.get('compatibility'), v.get('compatibility'))}</td><td>{pill(bool(avail), 'yes' if avail else 'no')}</td><td><small>{html.escape(str(note or ''))[:140]}</small></td></tr>"
    proj = "".join(f"<tr><td>{html.escape(r['name'])}</td><td>{html.escape(str(r['runtime']))}</td><td>{r['done']}/{len(core.PHASES)}"
                   f"{' ' + pill(False, 'failed: ' + ', '.join(r['failed'])) if r['failed'] else ''}</td>"
                   f"<td>{pill(r['typecheck'] == 0, r['typecheck']) if r['typecheck'] is not None else '-'}</td>"
                   f"<td>{pill(r['verdict'])} <small>{r['frames'] or ''}</small></td></tr>" for r in project_rows(projects))
    play = "".join(f"<tr><td>{html.escape(r['case'])}{' ' + pill('experimental') if r['experimental'] else ''}</td><td>{pill(r['status'])}</td>"
                   f"<td>{pill(r['trace']) if r['trace'] else '-'} <small>{r['frames'] or ''}</small></td><td>{pill(r['host'], 'played' if r['host'] else 'no')}</td>"
                   f"<td>{pill(r['restart'], 'yes' if r['restart'] else 'no')}</td><td>{r['limits']}</td></tr>" for r in playability_rows())
    perf = "".join(f"<tr><td>{html.escape(r['example'])}</td><td>{r['cold_total_s']:.2f}</td><td>{r['warm_total_s']['median']:.2f}</td>"
                   f"<td>{r['warm_total_s']['p95']:.2f}</td><td>{r['phases_median_s'].get('build', 0):.2f}</td>"
                   f"<td>{r['python_peak_mib_max']}</td><td>{pill(r.get('verdict'))}</td></tr>" for r in perf_rows())
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RePort Engine dashboard</title><style>{CSS}</style></head><body>
<header><h1>RePort Engine</h1><p>{html.escape(tools['platform'])} · tools dir <code>{html.escape(tools['tools_dir'])}</code> · generated {time.strftime('%Y-%m-%d %H:%M')}</p></header>
<main>
<section><h2>Requirements ({sum(counts.values())})</h2><div class="bar">{bar}</div><table>{req}</table>
<small>From docs/REQUIREMENTS.md. VERIFIED = an automated test or recorded command ran and passed.</small></section>
<section><h2>Projects</h2><table><tr><th>Project</th><th>Runtime</th><th>Phases</th><th>Type errors</th><th>Equivalence</th></tr>{proj or '<tr><td colspan=5><small>none given</small></td></tr>'}</table></section>
<section><h2>Studio playability</h2><table><tr><th>Example</th><th>Status</th><th>Studio trace</th><th>Host on screen</th><th>Restart</th><th>Limits</th></tr>{play or '<tr><td colspan=6><small>no records</small></td></tr>'}</table>
<small>From examples/*/studio-playtest.json. Experimental: compared against RePort stand-ins, not the official engine.</small></section>
<section><h2>Pipeline performance</h2><table><tr><th>Example</th><th>Cold s</th><th>Warm median s</th><th>Warm p95 s</th><th>Build median s</th><th>Python peak MiB</th><th>Verdict</th></tr>{perf or '<tr><td colspan=7><small>run scripts/benchmark.py --out docs/PERFORMANCE.json</small></td></tr>'}</table>
<small>docs/PERFORMANCE.json; external tool memory not included.</small></section>
<section><h2>Integrations</h2><table><tr><th>Name</th><th>Declared</th><th>Usable now</th><th>Note</th></tr>{integ or '<tr><td colspan=4><small>not probed</small></td></tr>'}</table></section>
<section><h2>Pinned tools</h2><table><tr><th>Tool</th><th>Pinned</th><th>Installed</th></tr>{tl}</table></section>
</main></body></html>"""
