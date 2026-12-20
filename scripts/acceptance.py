"""V1 acceptance matrix: functional checks on the artifacts of each case (pipeline outputs under output/<case>/export,
evidence and Studio records under examples/<case>). A file that merely exists does not pass: it must parse, validate
and carry measured results. Every cell is PASS, FAIL (with the reason) or N/A (with the justification).

    python -m report pipeline examples/<case> output/<case>     # for every case first
    python scripts/acceptance.py [--json] [--write]             # --write updates docs/ACCEPTANCE_TESTS.md
"""
import hashlib, json, subprocess, sys, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CASES = [("Lua → Luau", "lua_game"), ("C++ → Luau", "cpp_game"), ("C# → Luau", "cs_game"), ("Python → Luau", "python_game"),
         ("JavaScript → Luau", "js_game"), ("TypeScript → Luau", "ts_game"), ("SNES homebrew → Roblox", "snes_homebrew"),
         ("Game Boy homebrew → Roblox", "gb_homebrew"), ("NES homebrew → Roblox", "nes_homebrew"),
         ("Unity 2D → Roblox (experimental)", "unity_2d"), ("Unity 3D → Roblox (experimental)", "unity_3d"),
         ("Unreal Engine → Roblox (experimental)", "unreal_project"),
         ("Godot 2D → Roblox", "godot_2d"), ("Godot 3D → Roblox", "godot_3d")]
COLS = ["input", "adapter", "IR", "Luau", "assets", "Rojo", "rbxl", "rbxlx", "behaviour", "compat", "fidelity", "Studio",
        "render", "controls", "restart", "console", "current", "limits"]
RBXL_MAGIC = b"<roblox!\x89\xff\r\n\x1a\n"


def _json(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, (dict, list)) and d else None
    except (OSError, ValueError):
        return None


def screenshot_ok(path: Path):
    """A screenshot is visual evidence only if it shows something: not missing, not empty, not a black/uniform frame."""
    if not path.is_file() or path.stat().st_size == 0: return False, f"{path.name}: missing or empty"
    try:
        from PIL import Image, ImageStat
    except ImportError:
        return False, "Pillow not installed: screenshots cannot be checked"
    try:
        st = ImageStat.Stat(Image.open(path).convert("L"))
    except OSError:
        return False, f"{path.name}: not a readable image"
    mean, sd = st.mean[0], st.stddev[0]
    if mean < 40 and sd < 12: return False, f"{path.name}: black frame (mean {mean:.0f}, stddev {sd:.0f})"
    if sd < 3: return False, f"{path.name}: uniform frame (stddev {sd:.1f})"
    return True, ""


def _git(root, *args):
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def stale(case, files, root=ROOT):
    """Evidence files committed before a later commit that changed the example's sources (commit order, not dates).
    None when git history is unavailable."""
    srcs = [f"examples/{case}", f":!examples/{case}/evidence", f":!examples/{case}/studio-playtest.json", f":!examples/{case}/README.md"]
    out = []
    for f in files:
        # Studio records also depend on the Luau runtime the place runs on
        code, src = _git(root, "log", "-1", "--format=%H", "--", *srcs, *(["runtime"] if f.endswith("studio-playtest.json") else []))
        if code or not src: return None
        if _git(root, "status", "--porcelain", "--", f"examples/{case}/{f}")[1]:
            continue  # rewritten in the working tree after HEAD: newer than any committed source change
        _, ev = _git(root, "log", "-1", "--format=%H", "--", f"examples/{case}/{f}")
        if not ev or (ev != src and _git(root, "merge-base", "--is-ancestor", ev, src)[0] == 0): out.append(f)
    return out


def all_demonstrated(ev):
    """Evidence summary: language cases store all_demonstrated; retro cases store per-suite verdicts."""
    if "all_demonstrated" in ev: return ev["all_demonstrated"] is True
    vs = []
    for su in ev.get("suites") or []:
        for k, v in su.items():
            if not (isinstance(v, dict) and "verdict" in v): continue
            win = su.get("visual_window_luau_vs_rom_screen") or {}
            if (k == "visual_luau_vs_rom_screen" and v["verdict"] == "insufficient-evidence"
                    and win.get("verdict") == "demonstrated" and win.get("screens_judged", 0) > 0):
                continue  # no screen held still for the strict rule; the separately recorded time-window check judged them
            vs.append(v["verdict"])
    return bool(vs) and all(v == "demonstrated" for v in vs)


def check(case, root=ROOT):
    """{criterion: (status, reason)} with status PASS / FAIL / N/A."""
    from report import uir
    ex, exp = root / "examples" / case, root / "output" / case / "export"
    r = {}

    def ok(c, cond, why):
        r[c] = ("PASS", "") if cond else ("FAIL", why)

    cfg = _json(ex / "report.game.json")
    ok("input", isinstance(cfg, dict) and ("entry" in cfg or "engine" in cfg) and cfg.get("kind") in ("2d", "2.5d", "3d"),
       "report.game.json missing, unparsable, or without entry/engine and a valid kind")
    tr = _json(exp / "transform_report.json")
    errs = [d for d in (tr or {}).get("diagnostics", []) if isinstance(d, dict) and d.get("level") == "error"] if isinstance(tr, dict) else []
    ok("adapter", isinstance(tr, dict) and not errs, "transform_report.json missing/empty" if not tr else f"{len(errs)} error diagnostics")
    irs = list(exp.rglob("*.uir.json"))
    bad = [p.name for p in irs if not _json(p) or uir.validate(_json(p))]
    ok("IR", bool(irs) and not bad, "no *.uir.json" if not irs else f"invalid UIR: {bad[:3]}")
    state = _json(exp / "state.json") or {}
    tc = (((state.get("completed") or {}).get("build") or {}).get("result") or {}).get("typecheck") or {}
    ok("Luau", tc.get("checked") is True and tc.get("errors") == 0 and any((exp / "luau").glob("*.luau")),
       f"luau-lsp type check not clean: {tc.get('reason') or tc.get('errors')}")
    man = _json(exp / "asset_manifest.json")
    items = man.get("assets") if isinstance(man, dict) else None
    undoc = [a.get("path") for a in (items or []) if not a.get("sha256")]
    ok("assets", isinstance(items, list) and not undoc, "asset_manifest.json missing/empty" if items is None else f"entries without hash: {undoc[:3]}")
    proj = _json(exp / "place" / "default.project.json")
    ok("Rojo", isinstance(proj, dict) and "tree" in proj, "default.project.json missing or has no tree")
    rbxl = exp / "place" / "Game.rbxl"
    ok("rbxl", rbxl.is_file() and rbxl.read_bytes()[:14] == RBXL_MAGIC, "Game.rbxl missing or not a binary Roblox place")
    try:
        ok("rbxlx", ET.parse(exp / "place" / "Game.rbxlx").getroot().tag == "roblox", "root element is not <roblox>")
    except (OSError, ET.ParseError) as e:
        r["rbxlx"] = ("FAIL", f"Game.rbxlx: {e}")
    eq = _json(exp / "equivalence_report.json") or {}
    verdict = eq.get("verdict") or (eq.get("trace") or {}).get("verdict")
    frames = eq.get("frames_compared") or (eq.get("trace") or {}).get("frames_compared") or 0
    ev = _json(ex / "evidence" / "latest.json") or {}
    ok("behaviour", verdict == "demonstrated" and frames > 0 and all_demonstrated(ev),
       f"pipeline verdict {verdict} ({frames} frames), evidence all demonstrated={all_demonstrated(ev)}")
    comp = _json(exp / "reports" / "compatibility-report.json")
    ok("compat", isinstance(comp, dict) and len(comp) >= 2, "compatibility report missing or empty")
    fid = _json(exp / "reports" / "fidelity-report.json") or {}
    logic = fid.get("logic") or {}
    ok("fidelity", (logic.get("frames_compared") or 0) > 0 and logic.get("status") not in (None, "NOT_TESTED"),
       f"logic fidelity not measured ({logic.get('status')})")
    st = _json(ex / "studio-playtest.json") or {}
    t = st.get("trace") or {}
    ok("Studio", t.get("verdict") == "demonstrated" and (t.get("studio_frames") or t.get("frames_compared") or 0) > 0,
       f"no demonstrated Studio trace ({t.get('verdict')})")
    hc = st.get("host_check") if isinstance(st.get("host_check"), dict) else None
    shots = [ex / s for s in (hc or {}).get("screenshots", [])]
    shot_res = [screenshot_ok(p) for p in shots]
    want = (hc or {}).get("screenshot_sha256") or {}  # recorded at session time: the image must not change afterwards
    shot_res += [(False, f"{s.relative_to(ex).as_posix()}: no recorded sha256") for s in shots
                 if s.relative_to(ex).as_posix() not in want]
    shot_res += [(False, f"{n}: sha256 differs from the recorded one") for n, h in want.items()
                 if not (ex / n).is_file() or hashlib.sha256((ex / n).read_bytes()).hexdigest() != h]
    ok("render", bool(hc and shots) and all(s[0] for s in shot_res),
       "host not played on screen" if not hc else ("no screenshots recorded" if not shots else "; ".join(s[1] for s in shot_res if not s[0])))
    ok("controls", bool(hc) and "keyboard" in json.dumps(hc).lower(), "no keyboard input recorded in host_check")
    rs = (hc or {}).get("restart")
    if isinstance(rs, dict) and rs.get("status") == "NOT_APPLICABLE":
        r["restart"] = ("N/A", rs.get("reason", ""))
    else:
        ok("restart", isinstance(rs, dict) and bool(rs.get("observed")), "restart not exercised in Studio")
    cons = list(t.get("console_errors") or []) + list((hc or {}).get("console_errors") or [])
    ok("console", "console_errors" in t and not cons, f"console errors: {cons[:2]}" if cons else "console not recorded")
    old = stale(case, ["evidence/latest.json", "studio-playtest.json"], root)
    ok("current", old == [], "git history unavailable" if old is None else f"committed before a later source change: {old}")
    ok("limits", isinstance(st.get("limitations"), list), "studio-playtest.json has no limitations list")
    return r


def summary(r):
    passed = sum(v[0] == "PASS" for v in r.values()); na = sum(v[0] == "N/A" for v in r.values())
    need = len(COLS) - na
    return passed, need, "PASS" if passed == need else f"PARTIAL ({passed}/{need})"


def table(results):
    lines = ["| Case | " + " | ".join(COLS) + " | Result |", "|---|" + "---|" * (len(COLS) + 1)]
    for name, case in CASES:
        r = results[case]
        lines.append(f"| {name} (`{case}`) | " + " | ".join({"PASS": "✔", "FAIL": "✗", "N/A": "n/a"}[r[c][0]] for c in COLS)
                     + f" | {summary(r)[2]} |")
    return "\n".join(lines)


def failures(results):
    return "\n".join(f"- `{case}` {c}: {results[case][c][1]}" for _, case in CASES for c in COLS
                     if results[case][c][0] != "PASS" and results[case][c][1])


if __name__ == "__main__":
    results = {case: check(case) for _, case in CASES}
    sys.stdout.reconfigure(encoding="utf-8")
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1, ensure_ascii=False)); sys.exit(1 if any(v[0] == 'FAIL' for r in results.values() for v in r.values()) else 0)
    t = table(results)
    print(t); print(failures(results))
    if "--write" in sys.argv:
        doc = ROOT / "docs" / "ACCEPTANCE_TESTS.md"
        s = doc.read_text(encoding="utf-8")
        head = "## V5 §26 acceptance matrix"
        body = (f"{head}\n\nGenerated by `python scripts/acceptance.py --write`. Each cell is a functional check (V1 spec §19): "
                "files must parse and validate, verdicts must be `demonstrated` with frames > 0, the place must be a real "
                "binary/XML Roblox file, the luau-lsp type check must be clean, screenshots must not be black or uniform, and "
                "evidence must be newer than the last change to the example's sources. ✔ pass · ✗ fail · n/a justified.\n\n"
                f"{t}\n\n### Failing cells\n\n{failures(results) or '(none)'}\n")
        s = s[:s.index(head)] + body if head in s else s.rstrip() + "\n\n" + body
        doc.write_text(s, encoding="utf-8", newline="\n")
    sys.exit(1 if any(v[0] == 'FAIL' for r in results.values() for v in r.values()) else 0)  # failing cells fail the command (after --write, so the doc still updates)
