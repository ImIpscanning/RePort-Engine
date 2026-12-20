"""Write examples/<case>/studio-playtest.json from a real Studio session: the trace comes from `report playtest`
(output/studio-traces/<case>.json); the host check is what was observed on screen through the official Studio MCP.
Screenshots are copied into evidence/studio/ and rejected if black or uniform (scripts/acceptance.screenshot_ok).

    python scripts/studio_record.py <case> --observed "..." --keys "D, Space" --shot before=<img> --shot after=<img>
        [--restart "..." --shot restart_before=<img> --shot restart_after=<img>] [--restart-na "reason"]
        [--console-error "..."] [--limitation "..."]
"""
import argparse, datetime, hashlib, importlib.util, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("acceptance", ROOT / "scripts" / "acceptance.py")
acc = importlib.util.module_from_spec(spec); spec.loader.exec_module(acc)


ATTESTATION = ("manual session through the official Roblox Studio MCP; CI cannot replay it. The screenshots are bound to "
               "this record by screenshot_sha256 (checked by scripts/acceptance.py); the observations are the operator's.")


def hashes(ex, rels):
    return {r: hashlib.sha256((ex / r).read_bytes()).hexdigest() for r in sorted(rels)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("--observed", required=True); ap.add_argument("--keys", required=True)
    ap.add_argument("--shot", action="append", default=[], help="name=path")
    ap.add_argument("--restart"); ap.add_argument("--restart-na")
    ap.add_argument("--console-error", action="append", default=[]); ap.add_argument("--limitation", action="append")
    a = ap.parse_args(argv)
    ex = ROOT / "examples" / a.case
    trace = json.loads((ROOT / "output" / "studio-traces" / f"{a.case}.json").read_text(encoding="utf-8"))
    if trace.get("verdict") != "demonstrated":
        print(f"warning: Studio trace verdict is {trace.get('verdict')}", file=sys.stderr)
    shots = {}
    for s in a.shot:
        name, src = s.split("=", 1)
        good, why = acc.screenshot_ok(Path(src))
        if not good: sys.exit(f"refusing screenshot {name}: {why}")
        dst = ex / "evidence" / "studio" / f"host_{name}.jpg"
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dst)
        shots[name] = str(dst.relative_to(ex)).replace("\\", "/")
    today = datetime.date.today().isoformat()
    old = json.loads((ex / "studio-playtest.json").read_text(encoding="utf-8")) if (ex / "studio-playtest.json").exists() else {}
    hc = {"executed_in": "Roblox Studio Play mode, client view, official MCP (user_keyboard_input + screen_capture)",
          "date": today, "keyboard": a.keys, "observed": a.observed, "console_errors": a.console_error,
          "screenshots": sorted(shots.values()), "screenshot_sha256": hashes(ex, shots.values()),
          "attestation": ATTESTATION}
    if a.restart_na:
        hc["restart"] = {"status": "NOT_APPLICABLE", "reason": a.restart_na}
    elif a.restart:
        hc["restart"] = {"observed": a.restart, "date": today,
                         "screenshots": [v for k, v in shots.items() if k.startswith("restart")]}
    rec = {"case": a.case, "date": today, "trace": trace, "host_check": hc,
           "status": "PLAYABLE_WITH_LIMITATIONS" if (a.limitation or old.get("limitations")) else "PLAYABLE",
           "limitations": a.limitation if a.limitation is not None else old.get("limitations", [])}
    (ex / "studio-playtest.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(acc.check(a.case), ensure_ascii=False))


if __name__ == "__main__":
    main()
