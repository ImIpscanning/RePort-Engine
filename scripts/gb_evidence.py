"""Bounded evidence for a Game Boy homebrew case: every suite runs on the REAL ROM (headless Mesen2, the reference) and
is compared step by step with (A) game.c built by clang (32-bit int, desktop) and (B) the generated Luau port. Separate
dimensions: logic (fields), visual (Mesen's rendered screen vs the Luau TileScreen compositor fed with tiles read from the
ROM), mutations of the port, and line/branch coverage of game.c.

    python scripts/gb_evidence.py examples/gb_homebrew [--record]

Evidence for the executed inputs only, never a proof for all inputs."""
import argparse, datetime, json, random, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from report import cli, compiler, core, equivalence, retro  # noqa: E402
from case_evidence import c_trace, coverage  # noqa: E402

RUNTIME = Path(__file__).resolve().parents[1] / "runtime" / "2d" / "TileScreen.luau"


def suite_inputs(s, scripted):
    if s.get("from_game_json"): return scripted
    if "replace" in s:  # the scripted route with one segment changed
        a, b = s["replace"]; route = s["_route"]
        if route.count(a) != 1: sys.exit(f"suite {s['name']}: {a!r} must occur once in the route")
        return expand(route.replace(a, b))
    rnd = s["random"]; rng = random.Random(rnd["seed"]); p = rnd["p"]; hold = rnd.get("hold", 1)
    out = []
    while len(out) < rnd["n"]:
        row = [int(rng.random() < q) for q in p]
        out += [row] * rng.randint(1, hold)
    return out[:rnd["n"]]


KEYS = {"n": [0, 0, 0, 0], "l": [1, 0, 0, 0], "r": [0, 1, 0, 0], "j": [0, 0, 1, 0], "s": [0, 0, 0, 1], "lj": [1, 0, 1, 0], "rj": [0, 1, 1, 0]}


def expand(route):
    out = []
    for tok in route.split():
        k, n = tok.split(":"); out += [KEYS[k]] * int(n)
    return out


def luau_screens(module, tiles, inputs, want, work):
    """Runs the Luau port and composes the screen with runtime TileScreen at the wanted step numbers (1-based)."""
    rows = ",".join("{" + ",".join(map(str, i)) + "}" for i in inputs)
    tl = ",".join("{" + ",".join(map(str, t)) + "}" for t in tiles)
    harness = (f"local TileScreen = (function()\n{RUNTIME.read_text(encoding='utf-8')}\nend)()\n"
               f"local TILES = {{{tl}}}\nlocal WANT = {{{','.join(f'[{n}]=true' for n in sorted(want))}}}\n"
               "local buf, out = buffer.create(160 * 144), {}\n"
               f"for s, i in {{{rows}}} do\n\tGame.step(i[1], i[2], i[3], i[4])\n\tif WANT[s] then\n"
               "\t\tlocal spr = {}\n\t\tfor k = 0, 1 do\n\t\t\tif Game.spr_on(k) ~= 0 then\n"
               "\t\t\t\ttable.insert(spr, {x = Game.spr_x(k), y = Game.spr_y(k), tile = Game.spr_tile(k), index = k})\n"
               "\t\t\tend\n\t\tend\n\t\tTileScreen.compose(buf, 160, 144, TILES, Game.bg_at, spr)\n"
               "\t\tlocal px = string.gsub(buffer.tostring(buf), '.', function(c) return string.char(48 + string.byte(c)) end)\n"
               "\t\ttable.insert(out, string.format('\"%d\":\"%s\"', s, px))\n\tend\nend\n"
               "print('{\"frames\":[{}],\"screens\":{' .. table.concat(out, ',') .. '}}')\n")
    return equivalence.run_luau_trace(module, harness, timeout=900)["screens"]


def visual(ref_screens, module, tiles, inputs, work):
    """Compares Mesen's rendered screens with the Luau composition. A screen is only judged when the port's picture was
    identical for the 4 steps before it (the ROM shows a step's picture 0-2 frames late: VRAM push + OAM DMA)."""
    want = {n - k for s in ref_screens for k in range(4) for n in [s["steps"]] if n - k >= 1}
    lua = luau_screens(module, tiles, inputs, want, work)
    colors = {}
    for s in ref_screens:
        for i, c in s["colors"].items(): colors[c] = None
    lum = sorted(colors, key=lambda c: -(((c >> 16) & 255) * 299 + ((c >> 8) & 255) * 587 + (c & 255) * 114))
    shade = {c: i for i, c in enumerate(lum)}  # lightest = shade 0 (BGP 0xE4 maps index n to shade n)
    judged, skipped, bad = 0, 0, []
    for s in ref_screens:
        n = s["steps"]
        pics = [lua.get(str(n - k)) for k in range(4)]
        if n < 4 or None in pics or len(set(pics)) != 1:
            skipped += 1; continue
        idmap = {int(i): str(shade[c]) for i, c in s["colors"].items()}
        mesen = "".join(idmap[ord(ch) - 48] for ch in s["px"])
        diff = sum(1 for a, b in zip(mesen, pics[0]) if a != b)
        judged += 1
        if diff: bad.append({"steps": n, "pixels_different": diff})
    verdict = "insufficient-evidence" if not judged else ("demonstrated" if not bad else "incompatible")
    return {"verdict": verdict, "screens_judged": judged, "screens_skipped_unstable": skipped, "mismatching_screens": bad,
            "distinct_colours_seen": len(lum)}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("case"); ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    case = Path(a.case).resolve()
    man = json.loads((case / "report.manifest.json").read_text(encoding="utf-8"))
    if "reference-build" not in man["authorized_integrations"]:
        sys.exit("the case manifest does not authorize 'reference-build': the ROM is not run")
    game = json.loads((case / "report.game.json").read_text(encoding="utf-8"))
    ev = json.loads((case / "evidence-suites.json").read_text(encoding="utf-8"))
    spec = game["retro"]
    rom, noi = case / spec["rom"], case / spec["symbols"]
    if not rom.exists(): sys.exit(f"ROM not built: {rom} (see the case README)")
    syms, data = retro.read_symbols(noi), rom.read_bytes()
    tiles = retro.gb_extract(data, syms, spec["extract"])["tiles"]
    src = (case / game["entry"]).read_text(encoding="utf-8")
    fields, step = game["trace"]["fields"], game["trace"].get("step", "step")
    cc = core.which("clang") or core.which("gcc")
    out = {"case": case.name, "notes": ev.get("notes", []),
           "reference": {"rom": spec["rom"], "sha256": core.sha256_file(rom), "runner": "Mesen2 2.1.1 --testRunner (tools.lock.json)"},
           "scope": "identical outputs on these executed inputs only; not a proof for all inputs", "suites": []}
    inputs_all = []
    with tempfile.TemporaryDirectory() as t:
        work = Path(t)
        (work / "port.luau").write_text(compiler.c_to_luau(src)[0], encoding="utf-8")
        for s in ev["suites"]:
            s = dict(s, _route=game["trace"]["route"])
            ins = suite_inputs(s, game["trace"]["inputs"]); inputs_all.append(ins)
            trace = {"inputs": ins, "fields": fields, "step": step}
            ref = retro.mesen_trace(rom, syms, {"inputs": ins, "counter": spec["counter"]}, spec["fields"], work / "m",
                                    screen_every=ev.get("screen_every", 37))
            screens = ref.pop("screens"); ref["inputs"] = ins
            row = {"name": s["name"], "purpose": s.get("purpose", ""), "steps": len(ins)}
            if cc:
                rc = c_trace(src, trace, cc, work); rc["inputs"] = ins
                r = equivalence.compare(ref, rc, {}); row["A_clang_c_vs_rom"] = {k: r.get(k) for k in ("verdict", "mismatches", "first_mismatch")}
            else:
                row["A_clang_c_vs_rom"] = {"verdict": "insufficient-evidence", "reason": "no C compiler"}
            port = equivalence.run_luau_trace(work / "port.luau", cli.luau_trace_harness(trace), timeout=900); port["inputs"] = ins
            r = equivalence.compare(ref, port, {}); row["B_luau_vs_rom"] = {k: r.get(k) for k in ("verdict", "mismatches", "first_mismatch")}
            row["visual_luau_vs_rom_screen"] = visual(screens, work / "port.luau", tiles, ins, work)
            out["suites"].append(row)
            v = row["visual_luau_vs_rom_screen"]
            print(f"{s['name']:<18} {len(ins):>6} steps  A={row['A_clang_c_vs_rom']['verdict']:<14} B={row['B_luau_vs_rom']['verdict']:<14} "
                  f"visual={v['verdict']} ({v['screens_judged']} screens, {v['screens_skipped_unstable']} skipped)", flush=True)
        refs = {}
        out["mutations"] = []
        for mu in ev.get("mutations", []):
            if src.count(mu["find"]) != 1: sys.exit(f"mutation {mu['name']!r}: 'find' must occur exactly once")
            (work / "mut.luau").write_text(compiler.c_to_luau(src.replace(mu["find"], mu["replace"]))[0], encoding="utf-8")
            row = {"name": mu["name"], "detected": False, "detected_by": None, "dimension": None}
            for s, ins in zip(ev["suites"], inputs_all):
                if s["name"] not in refs:
                    ref = retro.mesen_trace(rom, syms, {"inputs": ins, "counter": spec["counter"]}, spec["fields"], work / "m",
                                            screen_every=ev.get("screen_every", 37))
                    refs[s["name"]] = ref
                ref = dict(refs[s["name"]], inputs=ins); screens = ref.pop("screens")
                port = equivalence.run_luau_trace(work / "mut.luau", cli.luau_trace_harness({"inputs": ins, "fields": fields, "step": step}), timeout=900)
                port["inputs"] = ins
                if equivalence.compare(ref, port, {})["verdict"] != "demonstrated":
                    row.update(detected=True, detected_by=s["name"], dimension="logic"); break
                if visual(screens, work / "mut.luau", tiles, ins, work)["verdict"] == "incompatible":
                    row.update(detected=True, detected_by=s["name"], dimension="visual"); break
            out["mutations"].append(row)
            print(f"mutation {mu['name']:<34} " + (f"detected by {row['detected_by']} ({row['dimension']})" if row["detected"]
                                                  else "NOT DETECTED by any suite"), flush=True)
        out["original_source_coverage"] = coverage(case, ev["coverage"], inputs_all, work) if ev.get("coverage") else \
            {"status": "NOT_MEASURED", "reason": "no coverage block"}
    cov = out["original_source_coverage"]
    if "branches_percent" in cov:
        print(f"coverage of {cov['source']}: lines {cov['lines_percent']}%, branches {cov['branches_percent']}%, "
              f"{len(cov['branch_outcomes_never_taken'])} branch outcomes never taken")
    dst = Path("output/evidence") / case.name; dst.mkdir(parents=True, exist_ok=True)
    (dst / "evidence.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    if a.record:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        out.update(recorded=datetime.date.today().isoformat(), built_from_commit=commit, uncommitted_changes_possible=True)
        (case / "evidence").mkdir(exist_ok=True)
        (case / "evidence" / "latest.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    ok = all(r[k]["verdict"] == "demonstrated" for r in out["suites"]
             for k in ("A_clang_c_vs_rom", "B_luau_vs_rom", "visual_luau_vs_rom_screen"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
