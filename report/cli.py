"""report — RePort Engine command line. Run `python -m report <command> -h` for help on each command."""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path
from . import core, detect, compiler, assets, studio, equivalence, blender, audio, registry, rea, frontends, uir, retro, snes

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = core.DATA_ROOT / "runtime"
TOOLS = ["python", "node", "git", "rojo", "luau", "luau-analyze", "blender", "ffmpeg", "stylua", "selene", "lune", "gcc", "clang"]
MAX_IMPORT_BYTES = 512 * 1024 * 1024  # resource budget for an import


def out(obj):
    print(json.dumps(obj, indent=2, default=str))


def doctor(_=None):
    from . import tooling, studio_mcp
    tools = {t: core.which(t) for t in TOOLS}
    plat = tooling.platform_key()
    studio_dir = {"windows": Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "Versions",
                  "macos": Path("/Applications/RobloxStudio.app")}.get(plat.split("-")[0])
    try:
        import PIL; pillow = PIL.__version__
    except ImportError:
        pillow = None
    caps = {
        "transform_c": True, "build_rbxlx": True, "build_rbxl": bool(tools["rojo"]),
        "run_luau_tests": bool(tools["luau"]), "run_c_reference": bool(tools["gcc"] or tools["clang"]),
        "blender_conversion": bool(tools["blender"]), "sprite_slicing": bool(pillow),
        "roblox_studio_installed": bool(studio_dir and studio_dir.exists()),
        "studio_mcp_launcher": studio_mcp.LAUNCHER.exists(),
        "rea_static": rea.available(), "rea_decompile": rea.decompiler_available(),
    }
    hints = []
    if plat.startswith("linux"): hints.append("Roblox Studio does not run on Linux: build/test/equivalence work, Studio steps are unavailable")
    if not caps["run_c_reference"]: hints.append("no C compiler: install clang/gcc (Windows: setup installs llvm-mingw)")
    if not studio_dir or not studio_dir.exists(): hints.append("Roblox Studio not found")
    elif not caps["studio_mcp_launcher"]: hints.append("Studio MCP launcher not found; set REPORT_STUDIO_MCP")
    if any(v["required"] and not v["installed"] for v in tooling.status()["tools"].values()):
        hints.append("required pinned tools missing: run scripts/setup.ps1 (Windows) or scripts/setup.sh")
    return {"python": sys.version.split()[0], "platform": plat, "tools_dir": str(core.TOOLS_ROOT), "tools": tools,
            "pillow": pillow, "capabilities": caps, "hints": hints}


# ---------- phase handlers (each returns a JSON-able result that is checkpointed) ----------
def h_validate(p):
    m = core.normalize_manifest(p.config["manifest"])  # projects created before V4 migrate here
    errs = core.validate_manifest(m)
    if errs: raise core.ReportError("manifest rejected: " + "; ".join(errs))
    missing = [k for k in ("owner", "license", "authorization", "redistribution") if m.get(k) is None]
    return {"manifest": "ok", "manifest_version": m["manifest_version"], "licence_metadata_missing": missing,
            "execution_permissions": m["authorized_integrations"]}


def h_inspect(p):
    prof = detect.detect(p.config["source"])
    targets = prof["binaries"] + prof["roms"]
    if targets and "rea" in p.config["manifest"].get("authorized_integrations", []):
        if not rea.available():
            prof["analysis"] = {"skipped": "REA not installed"}
        else:  # authorized static analysis; evidence stored with provenance for reconstruction
            src = Path(p.config["source"])
            base = src if src.is_dir() else src.parent
            prof["analysis"] = [rea.analyze_artifact(base / t["path"], p.root / "output" / "analysis") for t in targets]
    elif targets:
        prof["analysis"] = {"skipped": "manifest does not authorize the 'rea' integration"}
    return prof


def h_import(p):
    src, dst = Path(p.config["source"]), p.root / "input"
    total = sum(f.stat().st_size for f in src.rglob("*") if f.is_file())
    if total > MAX_IMPORT_BYTES: raise core.ReportError(f"import exceeds budget ({total} bytes)")
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(src, dst)  # copied as data only; nothing in input/ is ever executed
    return {"files": sum(1 for f in dst.rglob("*") if f.is_file()), "bytes": total}


def h_transform(p):
    inp, outd = p.root / "input", p.root / "output" / "luau"
    outd.mkdir(parents=True, exist_ok=True)
    report = {}
    cfg = game_cfg(p); mod = engine(cfg)
    if mod:  # engine project: the adapter reads scenes + scripts and emits one Game module (scripts are not compiled one by one)
        b = mod.build(inp, cfg)
        if b.get("doc"): (outd / "Game.uir.json").write_text(uir.dumps(b["doc"]), encoding="utf-8")
        st = "transformed" if b.get("code") else "unsupported"
        if b.get("code"): (outd / "Game.luau").write_text(b["code"], encoding="utf-8")
        report[cfg["engine"]] = {"status": st, "adapter": f"report/{ENGINES[cfg['engine']]}.py", "diagnostics": b.get("diagnostics", [])}
        (p.root / "output" / "transform_report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        return {k: v["status"] for k, v in report.items()}
    for f in sorted(inp.rglob("*")):
        if f.suffix == ".c":
            try:
                code, ir = compiler.c_to_luau(f.read_text(encoding="utf-8"))
            except compiler.CompileError as e:
                report[f.name] = {"status": "unsupported", "error": str(e), "unsupported_constructs": compiler.subset_scan(f.read_text(encoding="utf-8"))}; continue
            (outd / (f.stem + ".luau")).write_text(code, encoding="utf-8")
            (outd / (f.stem + ".ir.json")).write_text(json.dumps(ir, indent=1), encoding="utf-8")
            report[f.name] = {"status": "transformed", "diagnostics": ir["diagnostics"]}
        elif frontends.for_path(f):
            fe = frontends.for_path(f)
            code, doc, d = fe["compile"](f.read_text(encoding="utf-8"), f.stem)
            if doc: (outd / (f.stem + ".uir.json")).write_text(uir.dumps(doc), encoding="utf-8")
            if code is None:
                report[f.name] = {"status": "unsupported", "diagnostics": d}; continue
            (outd / (f.stem + ".luau")).write_text(code, encoding="utf-8")
            report[f.name] = {"status": "transformed", "frontend": fe["describe"], "diagnostics": d}
    (p.root / "output" / "transform_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return {k: v["status"] for k, v in report.items()}


def h_assets(p):
    res = assets.scan(p.root / "input", p.config["manifest"])
    (p.root / "output").mkdir(exist_ok=True)
    models = [a for a in res["assets"] if a.get("category") == "model" and "duplicate_of" not in a]
    converted = failed = 0
    if models and not core.which("blender"):
        for a in models: a["conversion"] = {"status": "not-converted", "reason": "Blender not installed"}
    for a in models if core.which("blender") else []:
        try:  # each model in its own Blender process: one bad file cannot take down the batch
            rep = blender.convert(p.root / "input" / a["path"], p.root / "output" / "models", scale=blender.STUDS_PER_METRE)
            a["conversion"] = {"status": "converted-locally", "fbx": rep["outputs"]["fbx"], "blend": rep["outputs"]["blend"],
                               "verified": rep["verification"]["ok"], "incompatible": rep["incompatible"]}
            a["output"] = str(rep["outputs"]["fbx"]); converted += 1
        except blender.BlenderError as e:
            a["conversion"] = {"status": "not-converted", "reason": str(e)[-500:]}; failed += 1
    sounds = [a for a in res["assets"] if a.get("kind") == "audio" and "duplicate_of" not in a]
    audio_ok = 0
    for a in sounds:  # never uploaded: best status is converted-locally
        try:
            rep = audio.convert(p.root / "input" / a["path"], p.root / "output" / "audio")
            a["output"] = (rep.pop("output")).relative_to(p.root).as_posix()
            a["conversion"] = {**rep, "reason": "; ".join(rep["roblox_limits"]) or None}
            audio_ok += rep["status"] == "converted-locally"
        except audio.AudioError as e:
            a["conversion"] = {"status": "not-converted", "reason": str(e)}
    assets.write_manifest(res, p.root / "output" / "asset_manifest.json")
    out = {"unique": res["unique"], "total": len(res["assets"]), "models_converted": converted, "models_failed": failed,
           "audio_converted": audio_ok, "audio_total": len(sounds)}
    entry = game_cfg(p).get("entry")
    iface = (p.root / "input" / entry).parent / "interface.json" if entry else None
    if iface and iface.exists() and json.loads(iface.read_text(encoding="utf-8")).get("graphics_tables"):
        # graphics recovered as code tables (reconstructed C) -> indexed PNG sheets
        try:
            g = assets.tables_to_png((p.root / "input" / entry).read_text(encoding="utf-8"),
                                     json.loads(iface.read_text(encoding="utf-8")), p.root / "output" / "assets")
            out["tables_converted"] = [{k: a[k] for k in ("file", "size", "round_trip_exact")} for a in g["assets"]]
        except ImportError:
            out["tables_converted"] = "skipped: Pillow not installed (pip install pillow)"
    return out


def engine(cfg):
    """The engine project adapter named by report.game.json 'engine' (unity/unreal/godot), or None."""
    name = cfg.get("engine")
    if not name: return None
    import importlib
    if name not in ENGINES: raise core.ReportError(f"no engine adapter {name!r} (have: {sorted(ENGINES)})")
    return importlib.import_module(f".{ENGINES[name]}", __package__)


ENGINES = {"unity": "unity", "unreal": "unreal", "godot": "godot"}


def game_cfg(p):
    f = p.root / "input" / "report.game.json"
    cfg = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    mod = engine(cfg)
    if mod and cfg.get("trace"):  # engine probes -> the generated module's Step + Probe_* getters
        cfg["trace"] = {**cfg["trace"], **mod.trace_spec(cfg)}
    return cfg


def entry_luau(p, cfg):
    """The transformed entry module: output/luau/Game.luau for engine projects, else the entry file's stem."""
    stem = "Game" if engine(cfg) else Path(cfg["entry"]).stem
    return p.root / "output" / "luau" / (stem + ".luau")


def lua_literal(v, ind=""):
    """JSON value -> Luau literal (tables for arrays/objects; keys quoted unless valid identifiers)."""
    if isinstance(v, bool): return "true" if v else "false"
    if v is None: return "nil"
    if isinstance(v, (int, float)): return repr(v)
    if isinstance(v, str): return json.dumps(v)  # JSON string escapes are valid Luau escapes
    inner = ind + "\t"
    if isinstance(v, list):
        return "{" + ", ".join(lua_literal(x, inner) for x in v) + "}"
    keys = [(k if re.fullmatch(r"[A-Za-z_]\w*", k) else f"[{json.dumps(k)}]") for k in v]
    return "{\n" + "".join(f"{inner}{k} = {lua_literal(x, inner)},\n" for k, x in zip(keys, v.values())) + ind + "}"


def retro_rom(p, spec):
    """ROM + symbols of a retro homebrew case, both inside the imported input/ folder."""
    inp = (p.root / "input").resolve()
    rom, noi = (inp / spec["rom"]).resolve(), (inp / spec["symbols"]).resolve()
    if not (rom.is_relative_to(inp) and noi.is_relative_to(inp)):
        raise core.ReportError("retro rom/symbols must stay inside the authorized source folder")
    if not rom.is_file() or not noi.is_file():
        raise core.ReportError(f"retro case not built: {spec['rom']} / {spec['symbols']} missing (see the case README)")
    return rom, noi


def retro_assets(p, spec):
    """Retro adapter: read tiles/palette/tilemaps out of the ROM (data only, nothing is executed); writes the Asset +
    Scene IR and a tile sheet PNG to output/retro/. Returns the graphics embedded in GameConfig."""
    adapter = retro.ADAPTERS.get(spec.get("platform"))
    if not adapter: raise core.ReportError(f"no retro adapter for platform {spec.get('platform')!r} (have: {sorted(retro.ADAPTERS)})")
    rom, noi = retro_rom(p, spec)
    data = rom.read_bytes()
    header = adapter["detect"](data)
    if not header: raise core.ReportError(f"{spec['rom']} is not a {adapter['profile']['platform']} image")
    gfx = adapter["extract"](data, retro.read_symbols(noi), spec["extract"])
    out = p.root / "output" / "retro"; out.mkdir(parents=True, exist_ok=True)
    doc = retro.scene_uir(spec["platform"], header, gfx, spec["extract"], core.sha256_file(rom))
    errs = uir.validate(doc)
    if errs: raise core.ReportError(f"retro UIR invalid: {errs[:3]}")
    (out / "scene.uir.json").write_text(uir.dumps(doc), encoding="utf-8")
    preview = gfx["palette"] if len(gfx["palette"]) == 4 else retro.DMG_SHADES  # NES: index tiles, not colours
    try: snes.tiles_to_png(gfx["tiles"], [tuple(c) for c in preview], out / "tiles.png")
    except ImportError: pass  # Pillow is optional: the sheet is a preview, the place uses gfx from GameConfig
    return {"tiles": gfx["tiles"], "palette": gfx["palette"], "palettes": gfx.get("palettes", {}), "header": header}


def place_tree(p):
    cfg = game_cfg(p)
    if not cfg.get("entry") and not engine(cfg):
        raise core.ReportError("input/report.game.json with an 'entry' (or an 'engine') is required to build a place")
    entry = entry_luau(p, cfg)
    if not entry.exists(): raise core.ReportError(f"entry not transformed: {entry.name}")
    cfg_out = {k: v for k, v in cfg.items() if k not in ("trace", "oracle_exe", "retro")}  # test-only keys stay out
    if cfg.get("retro"): cfg_out["gfx"] = retro_assets(p, cfg["retro"])
    mod = engine(cfg)
    if mod and hasattr(mod, "looks"): cfg_out["looks"] = mod.looks(p.root / "input", cfg)  # colours from the project's own assets
    cfg_lua = "return " + lua_literal(cfg_out) + "\n"
    kind = registry.select_runtime({"dimensionality": cfg.get("kind")})
    if not kind: raise core.ReportError(f"report.game.json 'kind' must be one of {sorted(registry.RUNTIMES)}")
    # runtime selection: common modules + only the selected dimensionality (2D is never upgraded to 3D)
    runtime = {f.name: f.read_text(encoding="utf-8") for d in ("common", kind)
               for f in sorted((RUNTIME / d).glob("*.luau"))}
    tree = {
        "ReplicatedStorage": {"Game.luau": entry.read_text(encoding="utf-8"), "GameConfig.luau": cfg_lua,
                              "RePortRuntime": runtime},
        "ServerScriptService": {"Boot.server.luau": "-- RePort: the ported game owns the player avatar, Roblox characters are disabled\n"
                                                    "game:GetService(\"Players\").CharacterAutoLoads = false\n"},
    }
    if cfg.get("host"):
        if not (p.root / "input" / cfg["host"]).is_file(): raise core.ReportError(f"host script not found: {cfg['host']}")
        tree["StarterPlayer.StarterPlayerScripts"] = {
            "Host.client.luau": (p.root / "input" / cfg["host"]).read_text(encoding="utf-8"),
            # the default chat window sits over the top-left HUD of ported games (seen in Studio playtests)
            # legacy chat via CoreGui, TextChatService (current default) via its window/input-bar configurations
            # the chat CoreGui re-enables itself while loading (seen in Studio): re-apply for the first seconds
            "RePortCoreGui.client.luau": "local tcs = game:GetService(\"TextChatService\")\n"
                                         "for _, n in { \"ChatWindowConfiguration\", \"ChatInputBarConfiguration\" } do\n"
                                         "\tlocal c = tcs:FindFirstChild(n)\n\tif c then (c :: any).Enabled = false end\nend\n"
                                         "for _ = 1, 25 do\n\tpcall(function() game:GetService(\"StarterGui\"):SetCoreGuiEnabled(Enum.CoreGuiType.Chat, false) end)\n"
                                         "\ttask.wait(0.2)\nend\n"}
    return tree, kind


def h_build(p):
    cfg = game_cfg(p)
    tree, kind = place_tree(p)
    res = studio.build(p.root / "output" / "place", cfg.get("name", "RePortGame"), tree)
    res["runtime"] = kind
    res["typecheck"] = studio.typecheck(p.root / "output" / "place")
    return res


def c_trace_harness(src, trace):
    ins = trace["inputs"]
    w = len(ins[0])  # inputs per step (3 for left/right/jump games, 4 with start, ...)
    call = ",".join(f"in[i][{k}]" for k in range(w))
    rows = ",".join("{" + ",".join(str(int(v)) for v in i) + "}" for i in ins)
    fields = trace["fields"]
    fmt = ",".join(f'\\"{k}\\":%d' for k in fields)
    args = ",".join(f"{g}()" for g in fields.values())
    return (src + f"\n#include <stdio.h>\nint main(void){{static int in[][{w}]={{{rows}}};int n={len(ins)};"
            f'printf("{{\\"frames\\":[");for(int i=0;i<n;i++){{{trace.get("step", "step")}({call});'
            f'printf("%s{{{fmt}}}",i?",":"",{args});}}printf("]}}");return 0;}}\n')


def luau_trace_harness(trace):
    rows = ",".join("{" + ",".join(str(int(v)) for v in i) + "}" for i in trace["inputs"])
    fmt = ",".join(f'"{k}":%.17g' for k in trace["fields"])
    args = ",".join(f"num((Game.{g}()))" for g in trace["fields"].values())  # first return value; booleans as 1/0
    call = ", ".join(f"i[{k + 1}]" for k in range(len(trace["inputs"][0])))
    return ("local function num(v) if v == true then return 1 elseif v == false or v == nil then return 0 end return v end\n"
            f"local out = {{}}\nfor _, i in {{{rows}}} do\n\tGame.{trace.get('step', 'step')}({call})\n"
            f"\ttable.insert(out, string.format('{{{fmt}}}', {args}))\nend\n"
            f"print('{{\"frames\":[' .. table.concat(out, ',') .. ']}}')\n")


def reference_trace(p, cfg, trace):
    """The reference side of a comparison: the own EXE (exe-oracle) or the C reference (reference-build).
    Returns (trace_or_None, notes); None means no reference could be executed, never a pipeline failure."""
    ref = None; notes = []
    mod = engine(cfg)
    if mod:  # engine project: its scripts, compiled by the native toolchain against RePort's engine stand-in
        if "reference-build" not in p.config["manifest"].get("authorized_integrations", []):
            return None, ["reference not executed: compiling and running the project's scripts needs 'reference-build' in the manifest"]
        ref = mod.reference_trace(p.root / "input", cfg, trace["inputs"])
        notes.append(getattr(mod, "REFERENCE_LABEL", None) or
                     f"reference = the project's own scripts built natively against RePort's {cfg['engine']} stand-in "
                     f"(report/{ENGINES[cfg['engine']]}.py); checks the transformation, not the real engine's behaviour")
        return ref, notes
    entry = (p.root / "input" / cfg.get("entry", "")).resolve()
    if not entry.is_relative_to((p.root / "input").resolve()):  # same boundary as retro_rom / oracle_exe
        raise core.ReportError("'entry' must stay inside the project's input/ folder")
    cc = core.which("gcc") or core.which("clang")
    oracle = cfg.get("oracle_exe")
    if cfg.get("retro"):  # retro homebrew: the ROM, run headless in the pinned emulator, is the reference
        spec = cfg["retro"]
        if "reference-build" not in p.config["manifest"].get("authorized_integrations", []):
            return None, ["reference not executed: running the homebrew ROM needs 'reference-build' in the manifest"]
        if not core.which("Mesen"):
            return None, ["reference not executed: Mesen2 not installed (report setup mesen)"]
        rom, noi = retro_rom(p, spec)
        ref = retro.mesen_trace(rom, retro.read_symbols(noi), {"inputs": trace["inputs"], "counter": spec["counter"]},
                                spec["fields"], p.root / ".report" / "mesen", platform=spec["platform"])
        ref.pop("screens", None)
        notes.append(f"reference = homebrew ROM {rom.name} sha256 {core.sha256_file(rom)[:16]} run headless in Mesen2 "
                     f"(pinned in tools.lock.json; comparison only, the port does not use it)")
    elif oracle:  # Case A: the original EXE is the reference; the reconstructed C is only the port's source
        src_root = Path(p.config["source"]).resolve()
        exe = (src_root / oracle["path"]).resolve()
        if not exe.is_relative_to(src_root):  # security boundary: a hard error, not an evidence gap
            raise core.ReportError("oracle_exe path must stay inside the authorized source folder")
        if "exe-oracle" not in p.config["manifest"].get("authorized_integrations", []):
            return None, ["reference not executed: running the oracle EXE needs 'exe-oracle' in the manifest's authorized_integrations"]
        if not exe.exists():
            return None, [f"reference not executed: oracle executable not found: {oracle['path']} (build it first, see the case README)"]
        ref = equivalence.run_exe_trace(exe, trace["inputs"], oracle["fields"])
        notes.append(f"reference = own executable {exe.name} sha256 {core.sha256_file(exe)[:16]}")
    elif (entry.suffix == ".c" or frontends.for_path(entry)) and "reference-build" not in p.config["manifest"].get("authorized_integrations", []):
        notes.append("reference not executed: compiling and running input/ code needs 'reference-build' in the manifest")
    elif frontends.for_path(entry):  # the source itself, run by its own interpreter, is the reference
        fe = frontends.for_path(entry)
        if frontends.missing_tool(fe): notes.append(f"reference not executed: {fe['reference_tool']} not installed (report setup {fe['reference_tool']})")
        else:
            ref = fe["reference"](entry, trace)
            notes.append(f"reference = {fe['reference_label']()} running {entry.name}")
    elif cc and entry.suffix == ".c":
        build = p.root / ".report" / "ref"; build.mkdir(parents=True, exist_ok=True)
        (build / "ref.c").write_text(c_trace_harness(entry.read_text(encoding="utf-8"), trace), encoding="utf-8")
        exe = build / "ref.exe"
        r = subprocess.run([cc, "-O0", "-o", str(exe), str(build / "ref.c")], capture_output=True, text=True, timeout=300)
        if r.returncode: raise core.ReportError("reference build failed: " + r.stderr[-1000:])
        run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        if run.returncode: raise core.ReportError(f"reference run failed (exit {run.returncode}): " + run.stderr[-1000:])
        try:
            ref = json.loads(run.stdout)
        except json.JSONDecodeError as e:
            raise core.ReportError(f"reference printed no valid trace ({e}): " + (run.stdout[:300] or run.stderr[-500:]))
    else:
        notes.append("reference not executed: no C compiler (gcc/clang) on PATH")
    return ref, notes


def h_test(p):
    cfg = game_cfg(p); trace = cfg.get("trace")
    if not trace: return {"verdict": "insufficient-evidence", "blocking": False, "reason": "no trace spec in report.game.json"}
    ref, notes = reference_trace(p, cfg, trace)
    port = equivalence.run_luau_trace(entry_luau(p, cfg), luau_trace_harness(trace))
    if port is None: notes.append("port not executed: `luau` CLI not on PATH")
    for t in (ref, port):
        if t is not None: t["inputs"] = trace["inputs"]
    res = equivalence.compare(ref, port, trace.get("tolerance"))
    res["notes"] = notes
    if res["verdict"] == "insufficient-evidence":
        # informative, never a pipeline stop: build/export continue and the reports show NOT_TESTED
        res.update(blocking=False, missing=[n for n in notes if "not executed" in n] or [res.get("reason")],
                   meaning="no claim about equivalence either way; the port was still generated, built and exported")
    (p.root / "output" / "equivalence_report.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


def h_export(p):
    dst = p.root / "export"
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(p.root / "output", dst)
    shutil.copy(p.state_file, dst / "state.json")
    from . import reports
    cfg = game_cfg(p)
    # roots the trace harness drives: step() plus one getter per traced field
    tr = cfg.get("trace", {})
    entry = [tr.get("step", "step")] + list(tr["fields"].values() if isinstance(tr.get("fields"), dict) else [])
    pt = p.root / "input" / "studio-playtest.json"  # recorded real Studio playtest, if any
    summary = reports.write_all(p.root / "input", dst / "reports", p.state()["completed"].get("test", {}).get("result"),
                                entry, json.loads(pt.read_text(encoding="utf-8")) if pt.exists() else None,
                                entry_file=Path(cfg["entry"]).as_posix() if cfg.get("entry") else None)
    return {"export": str(dst), "reports": summary}


def agents():
    out_ = []
    for f in sorted((ROOT / ".claude" / "agents").glob("*.md")):
        head = f.read_text(encoding="utf-8").split("---")[1]
        meta = dict(l.split(": ", 1) for l in head.strip().splitlines() if ": " in l)
        out_.append({"name": meta.get("name"), "tools": meta.get("tools"), "description": meta.get("description")})
    return out_


def integrations():
    res = {a["name"]: {"compatibility": a["compatibility"], **registry.available(a)}
           for a in registry.ADAPTERS if a["kind"] == "integration"}
    from . import studio_mcp
    try:  # live probe of the official server; never calls account-touching tools
        with studio_mcp.StudioMCP(timeout=20) as m:
            studios = json.loads(m.call("list_roblox_studios")).get("studios", []) if "list_roblox_studios" in (tools := m.tools()) else []
            res["roblox-studio-mcp"].update(available=bool(tools), reachable=True, server=m.server.get("serverInfo"), tools=len(tools), studios=len(studios),
                                            note=None if tools else "server reachable but Studio is not running with 'Enable Studio as MCP server'")
    except Exception as e:
        res["roblox-studio-mcp"].update(available=False, error=str(e)[-300:])
    return res


def diagnostics(p):
    st = p.state(); log = p.meta / "log.jsonl"
    errors = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if '"error"' in l][-20:] if log.exists() else []
    tr = p.root / "output" / "transform_report.json"
    return {"failed": st["failed"], "recent_errors": errors,
            "transform": json.loads(tr.read_text(encoding="utf-8")) if tr.exists() else None,
            "typecheck": st["completed"].get("build", {}).get("result", {}).get("typecheck"),
            "equivalence": st["completed"].get("test", {}).get("result")}


def verify():
    """Runs every test suite for real and reports counts; exit code 1 on any failure."""
    suites = {"python": [sys.executable, "-m", "unittest", "discover", "-s", "tests"]}
    if (ROOT / "tests" / "luau" / "run.luau").exists() and core.which("luau"):
        suites["luau-runtime"] = [core.which("luau"), "tests/luau/run.luau"]
    res = {}
    for name, cmd in suites.items():
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1800)
        lines = (r.stdout + r.stderr).strip().splitlines()
        # on failure keep unittest's ERROR/FAIL blocks (they start at the first "====" line), not just the summary
        first = next((i for i, l in enumerate(lines) if l.startswith("=" * 20)), len(lines) - 4)
        res[name] = {"ok": r.returncode == 0, "tail": lines[-4:] if r.returncode == 0 else lines[max(first, 0):][-120:]}
    res["ok"] = all(v["ok"] for v in res.values())
    return res


def audit():
    """Static consistency checks between docs, registry, tests and files. Findings, not fixes."""
    import re
    findings = []
    tests_src = "".join(f.read_text(encoding="utf-8") for f in (ROOT / "tests").glob("*.py"))
    for a in registry.ADAPTERS:
        for name in re.findall(r"\b([A-Z]\w+)(?:\.(test_\w+))?", a["tested"] or ""):
            cls, meth = name
            if f"class {cls}" not in tests_src or (meth and f"def {meth}" not in tests_src):
                findings.append(f"registry {a['name']}: cited test {cls}.{meth} not found")
        if a["compatibility"] == "compatible" and not a["tested"]:
            findings.append(f"registry {a['name']}: 'compatible' without a test")
    req = (ROOT / "docs" / "REQUIREMENTS.md").read_text(encoding="utf-8")
    allowed = {"VERIFIED", "IMPLEMENTED_NOT_VERIFIED", "PARTIAL", "BLOCKED", "UNSUPPORTED", "NOT_STARTED"}
    si = ei = None
    for line in req.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if "Status" in cells and "Evidence" in cells:  # columns located from the header row
            si, ei = cells.index("Status"), cells.index("Evidence"); continue
        if si and len(cells) > max(si, ei) and re.match(r"(REQ|V2)-\d+", cells[1]):
            status = cells[si].split()[0] if cells[si] else ""
            if status not in allowed: findings.append(f"{cells[1]}: status '{cells[si]}' not in {sorted(allowed)}")
            if status == "VERIFIED" and not re.search(r"`[^`]+`|\d+ (frames|tests|cases)", cells[ei]):
                findings.append(f"{cells[1]}: VERIFIED without cited evidence")
    for doc in re.findall(r"`?(docs/[\w_]+\.md)`?", (ROOT / "CLAUDE.md").read_text(encoding="utf-8") + req):
        if not (ROOT / doc).exists(): findings.append(f"referenced doc missing: {doc}")
    if len(list((ROOT / ".claude" / "agents").glob("*.md"))) == 0: findings.append("no agents")
    return {"findings": findings, "ok": not findings}


def init_project(project, source, name=None):
    mf = Path(source) / "report.manifest.json"
    # V4 §8: no manifest = defaults (licence unknown, no execution permissions); never a blocker for local work
    manifest = core.normalize_manifest(json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else None)
    errs = core.validate_manifest(manifest)
    if errs: raise core.ReportError("manifest rejected: " + "; ".join(errs))
    return core.Project.init(project, name or Path(source).name, Path(source).resolve(), manifest)


def pipeline(source, project, force=False):
    proj = Path(project)
    if force and proj.exists(): shutil.rmtree(proj)
    if not (proj / "report.project.json").exists():
        init_project(proj, source)
    p = core.Project(proj)
    results = core.run_phases(p, HANDLERS)
    st = p.state()
    return {"project": str(p.root), "ran": list(results), "pending": p.pending(), "failed": st["failed"],
            "runtime": st["completed"].get("inspect", {}).get("result", {}).get("runtime"),
            "verdict": st["completed"].get("test", {}).get("result", {}).get("verdict"),
            "place": st["completed"].get("build", {}).get("result", {}).get("rbxl")}


HANDLERS = {"validate": h_validate, "inspect": h_inspect, "import": h_import, "transform": h_transform,
            "assets": h_assets, "build": h_build, "test": h_test, "export": h_export}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="report", description="RePort Engine: port authorized games to Roblox Studio.")
    from . import __version__
    ap.add_argument("--version", action="version", version=f"report-engine {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check tools and capabilities")
    su = sub.add_parser("setup", help="install pinned tools from tools.lock.json into the tools dir")
    su.add_argument("tools", nargs="*", help="tool names (default: required ones)")
    su.add_argument("--optional", action="store_true", help="also install every optional tool for this platform")
    su.add_argument("--force", action="store_true", help="reinstall even if present")
    tp = sub.add_parser("tools", help="pinned vs installed tool versions (states: MANAGED, EXTERNAL_VERIFIED, ...)")
    tp.add_argument("--adopt", action="store_true", help="record EXTERNAL_VERIFIED tools as managed (no download)")
    db = sub.add_parser("dashboard", help="write a static HTML status dashboard")
    db.add_argument("projects", nargs="*"); db.add_argument("-o", "--output", default="output/dashboard.html")
    db.add_argument("--no-probe", action="store_true", help="skip the live Studio MCP probe")
    for c, h in [("capabilities", "tools + registry availability"), ("integrations", "integration status incl. live Studio MCP probe"),
                 ("agents", "list Claude Code agents"), ("verify", "run every test suite"), ("audit", "docs/registry/tests consistency")]:
        sub.add_parser(c, help=h)
    cp = sub.add_parser("compatibility", help="adapter compatibility matrix (optionally for a project)"); cp.add_argument("project", nargs="?")
    pt = sub.add_parser("playtest", help="run the trace inside Roblox Studio via the official MCP and compare with the reference")
    pt.add_argument("project"); pt.add_argument("--close-open-place", action="store_true",
                                                help="allow closing the place open in Studio (without saving) and reopen it afterwards")
    sc = sub.add_parser("scan", help="inventory, coverage, dependency map, game profile and compatibility report of any input (reads only)")
    sc.add_argument("source"); sc.add_argument("-o", "--output", required=True)
    sn = sub.add_parser("snes-tiles", help="uncompressed SNES 2/4/8bpp tiles (+ BGR555 palette) at given offsets -> PNG (reads only)")
    sn.add_argument("file"); sn.add_argument("-o", "--output", required=True)
    sn.add_argument("--offset", type=lambda v: int(v, 0), required=True); sn.add_argument("--count", type=int, required=True)
    sn.add_argument("--bpp", type=int, choices=(2, 4, 8), default=4); sn.add_argument("--palette", type=lambda v: int(v, 0))
    sn.add_argument("--colors", type=int, help="palette entries to read (default 2^bpp)")
    pl = sub.add_parser("pipeline", help="init + every phase end to end, resumable")
    pl.add_argument("source"); pl.add_argument("project"); pl.add_argument("--force", action="store_true", help="start over")
    i = sub.add_parser("init", help="create a project from a source folder (report.manifest.json optional)")
    i.add_argument("project"); i.add_argument("--source", required=True); i.add_argument("--name")
    for c, h in [("inspect", "detect engine/languages/assets"), ("validate", "check authorization manifest"),
                 ("import", "snapshot source into project/input"), ("transform", "C/Lua -> Luau"),
                 ("assets", "hash/dedupe/license assets"), ("build", "write Rojo project + Game.rbxlx"),
                 ("test", "run equivalence traces"), ("export", "copy outputs + state to export/"),
                 ("resume", "run every pending phase in order"), ("status", "show checkpoints"),
                 ("diagnostics", "errors, diagnostics, type check and equivalence of a project")]:
        s = sub.add_parser(c, help=h); s.add_argument("project")
        if c not in ("resume", "status", "diagnostics"): s.add_argument("--force", action="store_true", help="re-run even if checkpointed")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "doctor": return out(doctor())
        if a.cmd == "setup":
            from . import tooling
            r = tooling.install(a.tools or None, a.optional, a.force); out(r); return 0 if r["ok"] else 1
        if a.cmd == "dashboard":
            from . import dashboard
            o = Path(a.output); o.parent.mkdir(parents=True, exist_ok=True)
            o.write_text(dashboard.render(a.projects, None if a.no_probe else integrations()), encoding="utf-8")
            return out({"dashboard": str(o.resolve())})
        if a.cmd == "tools":
            from . import tooling
            return out({"adopted": tooling.adopt(), **tooling.status()} if a.adopt else tooling.status())
        if a.cmd == "capabilities": return out({**doctor(), "adapters": registry.matrix()})
        if a.cmd == "integrations": return out(integrations())
        if a.cmd == "agents": return out(agents())
        if a.cmd == "compatibility":
            m = registry.matrix()
            if a.project:
                prof = core.Project(a.project).state()["completed"].get("inspect", {}).get("result")
                if not prof: raise core.ReportError("run `report inspect` first")
                exts = {Path(f).suffix.lower() for f in (Path(core.Project(a.project).config["source"])).rglob("*") if f.is_file()}
                m = [x for x in m if set(next(a_["recognizes"] for a_ in registry.ADAPTERS if a_["name"] == x["name"])) & exts]
            return out(m)
        if a.cmd in ("verify", "audit"):
            r = verify() if a.cmd == "verify" else audit(); out(r)
            if not r["ok"]: sys.exit(1)
            return
        if a.cmd == "pipeline": return out(pipeline(a.source, a.project, a.force))
        if a.cmd == "playtest":
            from . import playtest
            p = core.Project(a.project); cfg = game_cfg(p)
            return out(playtest.playtest(p, place_tree(p)[0], reference_trace(p, cfg, cfg.get("trace") or {}) if cfg.get("trace") else (None, []),
                                         a.close_open_place))
        if a.cmd == "snes-tiles":
            from . import snes
            return out({**snes.convert(a.file, a.output, a.offset, a.count, a.bpp, a.palette, a.colors), "stages": snes.STAGES})
        if a.cmd == "scan":
            from . import reports
            return out(reports.write_all(a.source, a.output))
        if a.cmd == "init":
            p = init_project(a.project, a.source, a.name)
            return out({"project": str(p.root), "pending": p.pending()})
        p = core.Project(a.project); p.config
        if a.cmd == "status": return out({"completed": list(p.state()["completed"]), "failed": p.state()["failed"], "pending": p.pending()})
        if a.cmd == "resume": return out(core.run_phases(p, HANDLERS))
        if a.cmd == "diagnostics": return out(diagnostics(p))
        if getattr(a, "force", False):
            s = p.state(); s["completed"].pop(a.cmd, None); p.save_state(s)
        res = core.run_phases(p, HANDLERS, [a.cmd])
        return out(res.get(a.cmd, {"skipped": f"{a.cmd} already checkpointed (use --force)"}))
    except core.ReportError as e:
        print(f"error: {e}", file=sys.stderr); sys.exit(2)


if __name__ == "__main__":
    main()
