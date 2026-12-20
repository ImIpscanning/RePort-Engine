"""Core: project state, checkpoints, structured log, authorization manifest, adapter registry."""
import json, time, hashlib
from pathlib import Path

PHASES = ["validate", "inspect", "import", "transform", "assets", "build", "test", "export"]

# V4 §8: licence/provenance fields are optional metadata; their absence never blocks local work.
# Execution permissions (authorized_integrations: reference-build, exe-oracle, rea, ...) stay explicit: default none.
MANIFEST_VERSION = 2
MANIFEST_DEFAULTS = {"owner": None, "license": None, "authorization": None, "redistribution": None,
                     "allowed_assets": ["*"], "allowed_adaptations": ["code-transformation", "asset-conversion"],
                     "authorized_integrations": []}
AUTHORIZATION_VALUES = {"own", "homebrew", "open-source", "explicit-permission"}


def normalize_manifest(m: dict | None) -> dict:
    """Migration v1 -> v2: keep every existing field, fill missing ones with defaults. Licence fields default to None."""
    out = {**MANIFEST_DEFAULTS, **(m or {})}
    out["manifest_version"] = MANIFEST_VERSION
    return out


class ReportError(Exception):
    pass


def validate_manifest(m: dict) -> list[str]:
    """Trust boundary: returns list of problems (types, forbidden requests); licence metadata is optional."""
    errs = []
    if m.get("authorization") is not None and m["authorization"] not in AUTHORIZATION_VALUES:
        errs.append(f"authorization, when given, must be one of {sorted(AUTHORIZATION_VALUES)}")
    for k in ("allowed_assets", "allowed_adaptations", "authorized_integrations"):
        if k in m and not isinstance(m[k], list):
            errs.append(f"{k} must be a list")
    if m.get("drm_circumvention"):
        errs.append("DRM/protection circumvention is never permitted")
    return errs


class Project:
    """A project dir: report.project.json (manifest+config), .report/state.json (checkpoints), .report/log.jsonl."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.meta = self.root / ".report"
        self.state_file = self.meta / "state.json"

    @classmethod
    def init(cls, root, name, source, manifest):
        p = cls(root)
        p.root.mkdir(parents=True, exist_ok=True)
        (p.root / "report.project.json").write_text(json.dumps(
            {"name": name, "source": str(source), "manifest": manifest}, indent=2), encoding="utf-8")
        p.meta.mkdir(exist_ok=True)
        p.save_state({"completed": {}, "failed": {}})
        p.log("init", name=name)
        return p

    @property
    def config(self):
        f = self.root / "report.project.json"
        if not f.exists():
            raise ReportError(f"not a RePort project: {self.root}")
        return json.loads(f.read_text(encoding="utf-8"))

    def state(self):
        return json.loads(self.state_file.read_text(encoding="utf-8")) if self.state_file.exists() else {"completed": {}, "failed": {}}

    def save_state(self, s):
        self.meta.mkdir(exist_ok=True)
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, indent=2), encoding="utf-8")
        tmp.replace(self.state_file)  # atomic: an interrupted write never corrupts the checkpoint

    def log(self, event, **kw):
        self.meta.mkdir(exist_ok=True)
        with open(self.meta / "log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "event": event, **kw}) + "\n")

    def checkpoint(self, phase, result):
        s = self.state()
        s["completed"][phase] = {"t": time.time(), "result": result}
        s["failed"].pop(phase, None)
        self.save_state(s)
        self.log("checkpoint", phase=phase)

    def fail(self, phase, error):
        s = self.state()
        s["failed"][phase] = {"t": time.time(), "error": str(error)}
        self.save_state(s)
        self.log("error", phase=phase, error=str(error))

    def pending(self):
        done = self.state()["completed"]
        return [p for p in PHASES if p not in done]


def run_phases(project, handlers, phases=None, max_retries=1):
    """Runs pending phases in order; completed phases are skipped (resume). Stops on first hard failure."""
    results = {}
    for phase in phases or project.pending():
        if phase in project.state()["completed"]:
            continue
        for attempt in range(max_retries + 1):
            try:
                results[phase] = handlers[phase](project)
                project.checkpoint(phase, results[phase])
                break
            except Exception as e:  # recorded, retried within budget, then surfaced
                project.fail(phase, e)
                if attempt == max_retries:
                    raise
    return results


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


REPO_ROOT = Path(__file__).resolve().parent.parent
IN_CLONE = (REPO_ROOT / "pyproject.toml").exists() and (REPO_ROOT / "runtime").is_dir()
# runtime/, tools.lock.json and locks/ ship inside the wheel as report/_data; a clone reads them from the checkout
DATA_ROOT = REPO_ROOT if IN_CLONE else Path(__file__).resolve().parent / "_data"
USER_HOME = Path.home() / ".report-engine"  # tools and caches of an installed (non-clone) copy
LOCAL_CONFIG = REPO_ROOT / "report.local.json"  # per-user, git-ignored; see report.local.example.json


def tools_root():
    """Tools directory: $REPORT_TOOLS_DIR, else report.local.json "tools_dir", else <repo>/tools (~/.report-engine/tools for an installed plugin)."""
    import os
    d = os.environ.get("REPORT_TOOLS_DIR")
    if not d and LOCAL_CONFIG.exists():
        d = json.loads(LOCAL_CONFIG.read_text(encoding="utf-8")).get("tools_dir")
    # an installed Claude Code plugin lives in a versioned cache dir that is replaced on update: keep tools per user
    default = USER_HOME / "tools" if not IN_CLONE or ("plugins" in REPO_ROOT.parts and "cache" in REPO_ROOT.parts) else REPO_ROOT / "tools"
    p = Path(d).expanduser() if d else default
    return p if p.is_absolute() else REPO_ROOT / p


TOOLS_ROOT = tools_root()
CACHE_ROOT = REPO_ROOT / "output" if IN_CLONE else USER_HOME / "cache"  # never write into site-packages
# per-OS layouts produced by scripts/setup (tools.lock.json); missing dirs are harmless
_TOOL_DIRS = [TOOLS_ROOT / d for d in ("bin", "llvm-mingw/bin", "blender", "blender/Blender.app/Contents/MacOS", "node", "node/bin", "lua", "mesen", "gbdk/bin", "dotnet", "godot")]


def which(name):
    """Project-local tools first (pinned versions, see tools.lock.json), then PATH."""
    import os, shutil
    return shutil.which(name, path=os.pathsep.join(map(str, _TOOL_DIRS))) or shutil.which(name)
