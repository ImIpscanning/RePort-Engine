"""Bounded evidence for a retro homebrew case (Game Boy or NES; the adapter is chosen by report.game.json retro.platform): every suite runs on the REAL ROM (headless Mesen2, the reference) and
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
    every, rest = rnd.get("settle", [0, 0])  # optional: after every `every` random steps, `rest` neutral steps
    out, since = [], 0
    while len(out) < rnd["n"]:
        row = [int(rng.random() < q) for q in p]
        k = rng.randint(1, hold)
        out += [row] * k; since += k
        if every and since >= every:
            out += [[0] * len(p)] * rest; since = 0
    return out[:rnd["n"]]


KEYS = {"n": [0, 0, 0, 0], "l": [1, 0, 0, 0], "r": [0, 1, 0, 0], "j": [0, 0, 1, 0], "s": [0, 0, 0, 1], "lj": [1, 0, 1, 0], "rj": [0, 1, 1, 0]}


# SNES rows: left right up down a start
KEYS6 = {"n": [0, 0, 0, 0, 0, 0], "l": [1, 0, 0, 0, 0, 0], "r": [0, 1, 0, 0, 0, 0], "u": [0, 0, 1, 0, 0, 0], "d": [0, 0, 0, 1, 0, 0],
         "a": [0, 0, 0, 0, 1, 0], "s": [0, 0, 0, 0, 0, 1], "ul": [1, 0, 1, 0, 0, 0], "ur": [0, 1, 1, 0, 0, 0],
         "dl": [1, 0, 0, 1, 0, 0], "dr": [0, 1, 0, 1, 0, 0]}


def expand(route, keys=None):
    keys = keys or (KEYS6 if "u:" in route or "d:" in route or "a:" in route else KEYS)
    out = []
    for tok in route.split():
        k, n = tok.split(":"); out += [keys[k]] * int(n)
    return out


def luau_screens(module, gfx, inputs, want, work, platform="gb"):
    """Runs the Luau port and composes the screen with runtime TileScreen at the wanted step numbers (1-based).
    GB: shade indices (compose); NES: 2C02 colour indices (composePal with the palettes read from the ROM)."""
    rows = ",".join("{" + ",".join(map(str, i)) + "}" for i in inputs)
    tl = ",".join("{" + ",".join(map(str, t)) + "}" for t in gfx["tiles"])
    w, h = retro.PROFILES[platform]["resolution"]
    if platform == "nes":
        pals = gfx["palettes"]
        draw = ("\t\t\t\ttable.insert(spr, {x = Game.spr_x(k), y = Game.spr_y(k), tile = Game.spr_tile(k), index = k, "
                "pal = Game.spr_pal(k), flip = Game.spr_flip(k) ~= 0})\n\t\t\tend\n\t\tend\n"
                f"\t\tTileScreen.composePal(buf, {w}, {h}, TILES, Game.bg_at, Game.pal_at, {{{','.join(map(str, pals['bg']))}}}, spr, "
                f"{{{','.join(map(str, pals['sprites']))}}})\n")
    elif platform == "snes":
        draw = ("\t\t\t\ttable.insert(spr, {x = Game.spr_x(k), y = Game.spr_y(k), tile = Game.spr_tile(k), index = k, "
                "pal = Game.spr_pal(k), flip = Game.spr_flip(k) ~= 0})\n\t\t\tend\n\t\tend\n"
                f"\t\tTileScreen.composeLayers(buf, {w}, {h}, TILES, {{{{at = Game.bg2_xy, pal = function() return 1 end}}, "
                "{at = Game.bg1_xy, pal = Game.bg1_pal}}, spr)\n")
    else:
        draw = ("\t\t\t\ttable.insert(spr, {x = Game.spr_x(k), y = Game.spr_y(k), tile = Game.spr_tile(k), index = k})\n"
                f"\t\t\tend\n\t\tend\n\t\tTileScreen.compose(buf, {w}, {h}, TILES, Game.bg_at, spr)\n")
    harness = (f"local TileScreen = (function()\n{RUNTIME.read_text(encoding='utf-8')}\nend)()\n"
               f"local TILES = {{{tl}}}\nlocal WANT = {{{','.join(f'[{n}]=true' for n in sorted(want))}}}\n"
               f"local buf, out = buffer.create({w} * {h}), {{}}\n"
               f"for s, i in {{{rows}}} do\n\tGame.step(table.unpack(i))\n\tif WANT[s] then\n"
               f"\t\tlocal spr = {{}}\n\t\tfor k = 0, {2 if platform == 'snes' else 1} do\n\t\t\tif Game.spr_on(k) ~= 0 then\n" + draw +
               "\t\tlocal px = string.gsub(buffer.tostring(buf), '.', function(c) return string.format('%02x', string.byte(c)) end)\n"
               "\t\ttable.insert(out, string.format('\"%d\":\"%s\"', s, px))\n\tend\nend\n"
               "print('{\"frames\":[{}],\"screens\":{' .. table.concat(out, ',') .. '}}')\n")
    return {k: bytes.fromhex(v) for k, v in equivalence.run_luau_trace(module, harness, timeout=900)["screens"].items()}


def visual(ref_screens, module, gfx, inputs, work, platform="gb", lag=None):
    """Compares Mesen's rendered screens with the Luau composition.
    lag None (GB): a screen is only judged when the port's picture was identical for the 4 steps before it (the ROM shows
    a step's picture 0-2 frames late: VRAM push + OAM DMA).
    lag "window:W" (SNES): Mesen's SNES screen buffer is not frame-synchronized with the script callback (measured
    offsets 0-6 steps), so the picture must equal the port's picture at one of steps n-W..n exactly (weaker than a
    fixed lag; every pixel and the global colour mapping must still agree).
    lag k (NES): the ROM shows step n-k's state; a screen is judged when the ROM ran exactly one step per frame over the
    last 4 frames ('steady', i.e. not inside a display-off redraw) and must equal the port's picture of step n-k.
    GB: Mesen colours are ranked by luminance (lightest = shade 0). NES: the port's colour INDICES must map to Mesen's RGB
    one-to-one across every judged screen (no RGB palette is assumed); a second index for one RGB, or one index shown
    as two RGB values, is a mismatch. SNES: the same, keyed by the BGR555 word in the ROM's CGRAM at the port's index."""
    ks = range(4) if lag is None else range(int(lag.split(":")[1]) + 1) if isinstance(lag, str) else [lag]
    want = {n - k for s in ref_screens for k in ks for n in [s["steps"]] if n - k >= 1}
    lua = luau_screens(module, gfx, inputs, want, work, platform)
    colors = {}
    for s in ref_screens:
        for i, c in s["colors"].items(): colors[c] = None
    lum = sorted(colors, key=lambda c: -(((c >> 16) & 255) * 299 + ((c >> 8) & 255) * 587 + (c & 255) * 114))
    shade = {c: i for i, c in enumerate(lum)}  # lightest = shade 0 (BGP 0xE4 maps index n to shade n)
    idx_rgb, rgb_idx = {}, {}  # NES/SNES: the bijection seen so far
    cgram = gfx.get("cgram_words", [])
    judged, skipped, bad = 0, 0, []
    for s in ref_screens:
        n = s["steps"]
        if isinstance(lag, str):  # "window:W": the picture must equal the port's picture at one of steps n-W..n
            pics = [p for k in range(int(lag.split(":")[1]) + 1) if (p := lua.get(str(n - k))) is not None]
            # NES/SNES: not during a map rebuild (lag frames). GB runs a step every few frames during play, so 'steady'
            # (one step per frame) never holds there; a screen caught mid-redraw simply fails to match (shown, not hidden)
            if not pics or (platform != "gb" and not s.get("steady")):
                skipped += 1; continue
        elif lag is not None:
            pics = [lua.get(str(n - lag))]
            if not s.get("steady") or n - lag < 1 or pics[0] is None:
                skipped += 1; continue
        else:
            pics = [lua.get(str(n - k)) for k in range(4)]
            if n < 4 or None in pics or len(set(pics)) != 1:
                skipped += 1; continue
        judged += 1
        if platform in ("nes", "snes"):
            rgb = {int(i): c for i, c in s["colors"].items()}
            diff = 0
            px = s["px"]
            if platform == "snes":
                # Mesen's SNES frame is 256x239: BG line y is at row y + 6 and line 0 is never displayed (the PPU shows
                # lines 1-224), so compare port lines 1-223 with Mesen rows 7-229.
                px = px[7 * 256:230 * 256]
            best = None
            for cand in pics:  # several candidates only in window mode; the first exact match wins
                pic = cand[256:224 * 256] if platform == "snes" else cand
                m1, m2, d = dict(idx_rgb), dict(rgb_idx), 0
                for a, b in zip(px, pic):
                    c, k = rgb[ord(a) - 48], b
                    if platform == "snes": k = cgram[k]  # CGRAM index -> its BGR555 word (equal words show the same colour)
                    if m1.setdefault(k, c) != c or m2.setdefault(c, k) != k: d += 1
                if best is None or d < best[0]: best = (d, m1, m2)
                if d == 0: break
            diff, idx_rgb, rgb_idx = best
        else:
            idmap = {int(i): shade[c] for i, c in s["colors"].items()}
            mesen = bytes(idmap[ord(ch) - 48] for ch in s["px"])
            # strict mode: the 4 candidates are identical; window mode: an exact match with any candidate step counts
            diff = min(sum(1 for a, b in zip(mesen, pic) if a != b) for pic in pics)
        if diff: bad.append({"steps": n, "pixels_different": diff})
    verdict = "insufficient-evidence" if not judged else ("demonstrated" if not bad else "incompatible")
    return {"verdict": verdict, "screens_judged": judged, "screens_skipped_unstable": skipped, "mismatching_screens": bad[:20],
            "mismatching_screen_count": len(bad), "distinct_colours_seen": len(lum)}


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
    plat = spec["platform"]
    tiles = retro.ADAPTERS[plat]["extract"](data, syms, spec["extract"])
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
                                    screen_every=ev.get("screen_every", 37), platform=plat)
            screens = ref.pop("screens"); ref["inputs"] = ins
            row = {"name": s["name"], "purpose": s.get("purpose", ""), "steps": len(ins)}
            if cc:
                rc = c_trace(src, trace, cc, work); rc["inputs"] = ins
                r = equivalence.compare(ref, rc, {}); row["A_clang_c_vs_rom"] = {k: r.get(k) for k in ("verdict", "mismatches", "first_mismatch")}
            else:
                row["A_clang_c_vs_rom"] = {"verdict": "insufficient-evidence", "reason": "no C compiler"}
            port = equivalence.run_luau_trace(work / "port.luau", cli.luau_trace_harness(trace), timeout=900); port["inputs"] = ins
            r = equivalence.compare(ref, port, {}); row["B_luau_vs_rom"] = {k: r.get(k) for k in ("verdict", "mismatches", "first_mismatch")}
            row["visual_luau_vs_rom_screen"] = visual(screens, work / "port.luau", tiles, ins, work, plat, ev.get("screen_lag"))
            if plat == "gb" and row["visual_luau_vs_rom_screen"]["verdict"] == "insufficient-evidence":
                # separate, weaker check (never merged into the strict verdict): the ROM shows a step 0-2 frames late,
                # so each sampled screen must equal the port's picture at one of steps n-2..n, pixel for pixel
                vw = visual(screens, work / "port.luau", tiles, ins, work, plat, "window:2")
                row["visual_window_luau_vs_rom_screen"] = dict(vw, match="exact pixels at one of steps n-2..n (time window, not a fixed step)")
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
                                            screen_every=ev.get("screen_every", 37), platform=plat)
                    refs[s["name"]] = ref
                ref = dict(refs[s["name"]], inputs=ins); screens = ref.pop("screens")
                port = equivalence.run_luau_trace(work / "mut.luau", cli.luau_trace_harness({"inputs": ins, "fields": fields, "step": step}), timeout=900)
                port["inputs"] = ins
                if equivalence.compare(ref, port, {})["verdict"] != "demonstrated":
                    row.update(detected=True, detected_by=s["name"], dimension="logic"); break
                if visual(screens, work / "mut.luau", tiles, ins, work, plat, ev.get("screen_lag"))["verdict"] == "incompatible":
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
