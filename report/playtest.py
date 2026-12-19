"""`report playtest`: run the port's trace INSIDE Roblox Studio (Play mode, server) and compare it with the reference.

The playtest place is a separate build (output/playtest/) = the game's place + one test-only server script that drives
Game.step() with the trace inputs and prints the observed fields to the Output console. Only allowlisted, local Studio MCP
tools are used (open/close/save place, start/stop play, console). Nothing is uploaded or published."""
import json, time, uuid
from pathlib import Path

from . import core, equivalence, studio, studio_mcp

CHUNK = 20  # frames per console line (keeps each line short)
PLAYTEST_PREFIX = "RePortPlaytest-"


def probe_script(trace, run_id):
    fields = trace["fields"]
    rows = ",".join("{" + ",".join(str(int(v)) for v in i) + "}" for i in trace["inputs"])
    call = ", ".join(f"inp[{k + 1}]" for k in range(len(trace["inputs"][0])))
    fmt = ",".join("%.17g" for _ in fields)
    args = ", ".join(f"Game.{g}()" for g in fields.values())
    return f"""-- RePort trace probe: TEST-ONLY script, present only in the playtest place (never in the exported game).
local Game = require(game:GetService("ReplicatedStorage"):WaitForChild("Game")) :: any
local inputs = {{{rows}}}
local RUN = "{run_id}"
print("RPT_BEGIN|" .. RUN .. "|" .. #inputs)
local buf = {{}}
local start = 0
local sent = {{}}
for i, inp in inputs do
\tGame.{trace.get("step", "step")}({call})
\ttable.insert(buf, string.format("{fmt}", {args}))
\tif #buf == {CHUNK} then
\t\ttable.insert(sent, "RPT|" .. RUN .. "|" .. start .. "|" .. table.concat(buf, ";"))
\t\tprint(sent[#sent])
\t\tstart = i; buf = {{}}
\t\ttask.wait(0.2) -- pace: Studio's console keeps only recent lines between the host's 2 s polls
\tend
\tif i % 100 == 0 then task.wait() end -- yield so Studio stays responsive
end
if #buf > 0 then table.insert(sent, "RPT|" .. RUN .. "|" .. start .. "|" .. table.concat(buf, ";")); print(sent[#sent]) end
print("RPT_END|" .. RUN)
-- the console can drop lines: repeat the recorded chunks (the same strings, never recomputed) until the host has every
-- frame and stops Play
while true do
\tfor _, line in sent do print(line); task.wait(0.2) end
\tprint("RPT_END|" .. RUN)
end
"""


def parse_console(text, run_id, fields, acc=None):
    """Adds this run's frames found in the console text to acc {frame_index: row}. Studio's console keeps only the
    latest lines, so callers poll and accumulate. Returns (acc, done)."""
    acc, done = ({} if acc is None else acc), False
    for line in text.splitlines():
        i = line.find("RPT")
        if i < 0: continue
        parts = line[i:].strip().split("|")
        if len(parts) >= 2 and parts[1] != run_id: continue
        if parts[0] == "RPT_END": done = True
        elif parts[0] == "RPT" and len(parts) == 4:
            for k, row in enumerate(parts[3].split(";")):
                acc[int(parts[2]) + k] = dict(zip(fields, (float(v) if "." in v or "e" in v else int(v) for v in row.split(","))))
    return acc, done


def contiguous(acc, n):
    """Frames 0..n-1 in order, or None if any is missing (a gap must never shift later frames)."""
    return [acc[i] for i in range(n)] if all(i in acc for i in range(n)) else None


def _studio(m):
    st = json.loads(m.call("list_roblox_studios")).get("studios", [])
    if not st: raise core.ReportError("no Roblox Studio connected to the official MCP (enable 'Studio as MCP server')")
    if len(st) > 1: raise core.ReportError("several Studio instances connected; keep exactly one open for `report playtest`")
    return st[0]


def _wait_studio(m, want_open, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        try:
            s = _studio(m)
            if (s.get("mode") != "Unavailable") == want_open: return s
        except (core.ReportError, studio_mcp.StudioMCPError):
            pass
        time.sleep(2)
    raise core.ReportError("Studio did not reach the expected state in time")


def _call(m, s, name, **kw):
    """Studio gets a new studio_id when a place opens/closes; re-resolve it and retry once."""
    for attempt in range(15):
        try:
            return m.call(name, studio_id=s["id"], **kw)
        except studio_mcp.StudioMCPError as e:
            if "not connected" not in str(e) or attempt == 14: raise
            time.sleep(2)
            try: s.update(_studio(m))
            except (core.ReportError, studio_mcp.StudioMCPError): pass


def run_in_studio(place_file: Path, run_id, fields, n_frames, allow_close=False, timeout=300):
    with studio_mcp.StudioMCP(timeout=240) as m:
        s = _studio(m)
        restore = None
        unrestorable = None
        if s.get("mode") != "Unavailable":
            if s.get("mode") == "Play": _call(m, s, "start_stop_play", is_start=False)
            if not str(s.get("file") or "").startswith(PLAYTEST_PREFIX):  # not a RePort playtest place: the user's
                if not allow_close:
                    raise core.ReportError(f"Studio has a place open ({s.get('name')}); close it or pass --close-open-place "
                                           "(RePort closes it without saving; cloud places are reopened afterwards)")
                if s.get("placeId"): restore = {"place_id": s["placeId"], "universe_id": s.get("universeId")}
                else: unrestorable = s.get("name")  # Studio reports local files by name only: cannot reopen by path
            _call(m, s, "close_place")
            s = _wait_studio(m, want_open=False)
        _call(m, s, "open_place", file_path=str(Path(place_file).resolve()))
        s = _wait_studio(m, want_open=True)
        _call(m, s, "start_stop_play", is_start=True)
        text, acc, done, end = "", {}, False, time.time() + timeout
        while not (done and contiguous(acc, n_frames) is not None) and time.time() < end:
            time.sleep(2)
            text = _call(m, s, "get_console_output")
            acc, seen_end = parse_console(text, run_id, fields, acc)
            done = done or seen_end
        errors = [l for l in text.splitlines() if "error" in l.lower() and "RPT" not in l][:20]
        _call(m, s, "start_stop_play", is_start=False)
        _call(m, s, "save_place")  # our generated playtest file only: avoids Studio's save prompt
        _call(m, s, "close_place")
        if restore:
            s = _wait_studio(m, want_open=False)
            _call(m, s, "open_place", **restore)
        return {"frames": acc, "complete": done, "console_errors": errors, "restored_user_place": bool(restore),
                "not_reopened": unrestorable}


def playtest(p, place_tree, reference, allow_close=False):
    """place_tree: the game's place tree; reference: (ref_trace_or_None, notes)."""
    from .cli import game_cfg  # engine projects map their probes to the generated module's getters there
    cfg = game_cfg(p)
    trace = cfg.get("trace")
    if not trace: return {"verdict": "insufficient-evidence", "blocking": False, "reason": "no trace spec in report.game.json"}
    run_id = uuid.uuid4().hex[:12]
    tree = dict(place_tree)
    tree["ServerScriptService"] = {**tree.get("ServerScriptService", {}), "RePortTraceProbe.server.luau": probe_script(trace, run_id)}
    out = p.root / "output" / "playtest"
    built = studio.build(out, cfg.get("name", "RePortGame") + "-playtest", tree)
    place = out / f"{PLAYTEST_PREFIX}{run_id}.rbxlx"  # unique name: Studio reports open files by name only
    for old in out.glob(PLAYTEST_PREFIX + "*.rbxlx"): old.unlink()
    place.write_bytes(Path(built["rbxlx"]).read_bytes())
    observed = run_in_studio(place, run_id, list(trace["fields"]), len(trace["inputs"]), allow_close)
    ref, notes = reference
    frames = contiguous(observed["frames"], len(trace["inputs"]))
    port = {"frames": frames or [], "inputs": trace["inputs"]}
    if ref is not None: ref["inputs"] = trace["inputs"]
    res = equivalence.compare(ref, port, trace.get("tolerance"))
    res.update(executed_in="Roblox Studio, Play mode (server), official MCP", run_id=run_id,
               studio_frames=len(observed["frames"]), complete=observed["complete"],
               console_errors=observed["console_errors"], restored_user_place=observed["restored_user_place"],
               not_reopened=observed["not_reopened"], notes=notes)
    if not observed["complete"]:
        res["verdict"] = "insufficient-evidence"; res["reason"] = "the Studio run did not finish within the timeout"
    elif frames is None:
        res["verdict"] = "insufficient-evidence"
        res["reason"] = f"{len(trace['inputs']) - len(observed['frames'])} frames never seen in the Studio console"
    (p.root / "output" / "studio_equivalence.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res
