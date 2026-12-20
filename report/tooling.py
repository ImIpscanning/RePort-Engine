"""Reproducible tool installer: downloads only the pinned URLs in tools.lock.json, verifies sha256, extracts into the
configured tools dir (core.TOOLS_ROOT). Never touches the global PATH; never runs downloaded install scripts."""
import hashlib, json, os, re, platform, shutil, stat, subprocess, sys, tarfile, urllib.request, zipfile
from pathlib import Path
from . import core

LOCK = core.DATA_ROOT / "tools.lock.json"


class ToolError(core.ReportError):
    pass


def platform_key():
    s, m = sys.platform, platform.machine().lower()
    arch = "arm64" if m in ("arm64", "aarch64") else "x64" if m in ("amd64", "x86_64") else m
    osname = "windows" if s.startswith("win") else "macos" if s == "darwin" else "linux" if s.startswith("linux") else s
    return f"{osname}-{arch}"


def lock():
    return json.loads(LOCK.read_text(encoding="utf-8"))


def _state_path(root):
    return Path(root) / ".installed.json"


def installed(root=None):
    p = _state_path(root or core.TOOLS_ROOT)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _artifact(spec, key):
    plats = spec.get("platforms", {})
    return plats.get(key) or plats.get("any")


def _download(url, dest: Path, sha256):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not (dest.exists() and core.sha256_file(dest) == sha256):
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(url, headers={"User-Agent": "report-engine-setup"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        got = core.sha256_file(tmp)
        if got != sha256:
            tmp.unlink()
            raise ToolError(f"sha256 mismatch for {url}: expected {sha256}, got {got}")
        tmp.replace(dest)
    return dest


def _safe_target(base: Path, name: str, strip: int):
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")][strip:]
    if not parts:
        return None
    if any(p == ".." for p in parts) or ":" in parts[0]:
        raise ToolError(f"unsafe path in archive: {name}")  # zip-slip guard: archives are untrusted data
    return base.joinpath(*parts)


def extract(archive: Path, dest: Path, strip=0):
    dest.mkdir(parents=True, exist_ok=True)
    n = archive.name
    if n.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                t = _safe_target(dest, info.filename, strip)
                if t is None: continue
                if info.is_dir():
                    t.mkdir(parents=True, exist_ok=True); continue
                t.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(t, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                mode = info.external_attr >> 16
                if os.name != "nt" and mode & 0o111:
                    t.chmod(t.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    elif n.endswith((".tar.gz", ".tgz", ".tar.xz")):
        with tarfile.open(archive) as tf:
            for m in tf.getmembers():
                t = _safe_target(dest, m.name, strip)
                if t is None: continue
                if m.isdir():
                    t.mkdir(parents=True, exist_ok=True)
                elif m.issym():
                    if os.path.isabs(m.linkname) or not (t.parent / m.linkname).resolve().is_relative_to(dest.resolve()):
                        raise ToolError(f"unsafe symlink in archive: {m.name}")
                    t.parent.mkdir(parents=True, exist_ok=True)
                    if t.exists() or t.is_symlink(): t.unlink()
                    os.symlink(m.linkname, t)
                elif m.isfile():
                    t.parent.mkdir(parents=True, exist_ok=True)
                    if not t.parent.resolve().is_relative_to(dest.resolve()):  # write through an earlier symlink chain
                        raise ToolError(f"archive member escapes the install dir: {m.name}")
                    with tf.extractfile(m) as src, open(t, "wb") as out:
                        shutil.copyfileobj(src, out, 1 << 20)
                    t.chmod(m.mode & 0o755 | 0o600)
    else:
        raise ToolError(f"unsupported archive type: {n}")


def _npm(root: Path):
    node = root / "node"
    return node / "npm.cmd" if os.name == "nt" else node / "bin" / "npm"


def _present(spec, root: Path):
    dest = root / spec["dest"]
    if "provides" in spec:  # several tools share a dir: look for this tool's own executables: look for this tool's own executables
        ext = ".exe" if os.name == "nt" else ""
        return all((dest / (p + ext)).exists() for p in spec["provides"])
    return dest.exists()


def _build_c(spec, archive: Path, root: Path):
    b = spec["build"]
    cc = core.which("clang") or core.which("gcc") or shutil.which("cc")
    if not cc:
        raise ToolError("building from source needs clang/gcc (install llvm-mingw first)")
    work = root / "_build" / spec["dest"]
    if work.exists(): shutil.rmtree(work)
    extract(archive, work)
    dest = root / spec["dest"]; dest.mkdir(parents=True, exist_ok=True)
    built = []
    for o in b["outputs"]:
        srcs = sorted(p for p in work.glob(b["sources"]) if p.name not in o.get("exclude", []))
        out = dest / (o["out"] + (".exe" if os.name == "nt" else ""))
        r = subprocess.run([cc, *b.get("flags", []), "-o", str(out), *map(str, srcs), *b.get("libs", [])], capture_output=True, text=True, timeout=900)
        if r.returncode:
            raise ToolError(f"build of {o['out']} failed: {r.stderr[-600:]}")
        built.append(out.name)
    return {"built_with": Path(cc).name, "binaries": built}


def install_one(name, spec, root: Path, key, force=False):
    state = installed(root)
    dest = root / spec["dest"]
    if not force and state.get(name, {}).get("version") == spec["version"] and _present(spec, root):
        return {"tool": name, "status": "up-to-date"}
    if not force and name not in state and _present(spec, root):
        return {"tool": name, "status": "present-unmanaged", "hint": "pass --force to replace with the pinned version"}
    if "npm" in spec:
        npm = _npm(root)
        if not npm.exists():
            raise ToolError(f"{name} needs node in the tools dir: install 'node' first")
        env = dict(os.environ, PATH=str(npm.parent) + os.pathsep + os.environ.get("PATH", ""))
        lockdir = core.DATA_ROOT / spec["lockfile_dir"]  # committed package-lock.json: every package pinned by sha512 integrity
        dest.mkdir(parents=True, exist_ok=True)
        for f in ("package.json", "package-lock.json"): shutil.copyfile(lockdir / f, dest / f)
        # run inside dest: `npm ci --prefix` mis-reads some lockfiles ("Missing: <pkg>@ from lock file")
        cmd = [str(npm), "ci", "--ignore-scripts", "--omit=optional", "--no-audit", "--no-fund"]
        r = subprocess.run((["cmd.exe", "/c"] if os.name == "nt" else []) + cmd, capture_output=True, text=True, env=env, timeout=900, cwd=str(dest))
        if r.returncode:
            raise ToolError(f"npm install {spec['npm']} failed: {(r.stdout + r.stderr)[-600:]}")
        rec = {"version": spec["version"], "npm": spec["npm"]}
    elif "git" in spec:
        git = shutil.which("git")
        if not git:
            raise ToolError("git not found (needed for reference checkouts)")
        dest.mkdir(parents=True, exist_ok=True)
        for c in (["init", "-q"], ["fetch", "-q", "--depth", "1", spec["git"], spec["commit"]], ["checkout", "-q", "FETCH_HEAD"]):
            r = subprocess.run([git, "-C", str(dest), *c], capture_output=True, text=True, timeout=600)
            if r.returncode:
                raise ToolError(f"git {' '.join(c)} failed: {r.stderr[-400:]}")
        rec = {"version": spec["version"], "commit": spec["commit"]}
    else:
        art = _artifact(spec, key)
        if not art:
            return {"tool": name, "status": "not-provided", "note": spec.get("note", f"no pinned build for {key}")}
        archive = _download(art["url"], root / "_downloads" / art["url"].rsplit("/", 1)[-1].replace("%2B", "+"), art["sha256"])
        if spec.get("build"):  # pinned C source tarball compiled locally (e.g. the Lua reference interpreter)
            rec = {"version": spec["version"], "sha256": art["sha256"], "url": art["url"], **_build_c(spec, archive, root)}
            state = installed(root); state[name] = rec
            _state_path(root).write_text(json.dumps(state, indent=1), encoding="utf-8")
            return {"tool": name, "status": "installed", **rec}
        if spec.get("file"):
            dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(archive, dest)
        else:
            if spec.get("strip") and dest.exists():
                shutil.rmtree(dest)  # whole-dir tools are replaced, never merged with another version
            extract(archive, dest, spec.get("strip", 0))
        rec = {"version": spec["version"], "sha256": art["sha256"], "url": art["url"]}
    state = installed(root); state[name] = rec
    _state_path(root).write_text(json.dumps(state, indent=1), encoding="utf-8")
    return {"tool": name, "status": "installed", **rec}


def resolve(names=None, optional=False):
    tools = lock()["tools"]
    names = list(names or [n for n, s in tools.items() if s.get("required") or optional])
    unknown = [n for n in names if n not in tools]
    if unknown:
        raise ToolError(f"unknown tools: {unknown}; known: {sorted(tools)}")
    order = []
    def add(n):
        for d in tools[n].get("requires", []): add(d)
        if n not in order: order.append(n)
    for n in names: add(n)
    return order


def install(names=None, optional=False, force=False, root=None):
    root, key, tools = Path(root or core.TOOLS_ROOT), platform_key(), lock()["tools"]
    root.mkdir(parents=True, exist_ok=True)
    results = []
    for n in resolve(names, optional):
        try:
            results.append(install_one(n, tools[n], root, key, force))
        except (ToolError, OSError, subprocess.SubprocessError) as e:
            results.append({"tool": n, "status": "failed", "error": str(e)})
    return {"platform": key, "tools_dir": str(root), "results": results, "ok": all(r["status"] != "failed" for r in results)}


# version probes for tools present in the tools dir without an install record: (executable, args, regex)
PROBES = {"rojo": ("rojo", ["--version"], r"Rojo (\S+)"), "luau-lsp": ("luau-lsp", ["--version"], r"^(\S+)"),
          "llvm-mingw": ("clang", ["--version"], r"clang version (\S+)"), "blender": ("blender", ["--version"], r"Blender (\S+)")}
STATES = ("MANAGED", "EXTERNAL_VERIFIED", "VERSION_MISMATCH", "MISSING", "CORRUPTED", "UNSUPPORTED", "UNVERIFIED")


def _probe_version(name, spec, root: Path):
    """(state, evidence) for a tool present without an install record. Only a checksum or a version string counts."""
    art = _artifact(spec, "any") or {}
    if spec.get("file"):
        f = root / spec["dest"]
        ok = art.get("sha256") and hashlib.sha256(f.read_bytes()).hexdigest() == art["sha256"]
        return ("EXTERNAL_VERIFIED", "sha256 matches tools.lock.json") if ok else ("VERSION_MISMATCH", "sha256 differs from tools.lock.json")
    if name not in PROBES: return "UNVERIFIED", "present, but this tool has no version probe (no --version)"
    exe, args, rx = PROBES[name]
    path = core.which(exe)
    if not path: return "UNVERIFIED", f"{exe} not resolvable"
    try:
        r = subprocess.run([path, *args], capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return "CORRUPTED", f"{exe} did not run: {e}"
    m = re.search(rx, r.stdout + r.stderr, re.M)
    if not m: return "UNVERIFIED", f"{exe} printed no version"
    found = m[1]
    return ("EXTERNAL_VERIFIED" if found in spec["version"] else "VERSION_MISMATCH"), f"{exe} reports {found}"


def status(root=None, probe=True):
    root, key = Path(root or core.TOOLS_ROOT), platform_key()
    st = installed(root)
    out = {}
    for n, s in lock()["tools"].items():
        rec = st.get(n)
        present = _present(s, root)
        provided = bool("npm" in s or "git" in s or _artifact(s, key))
        if rec:
            state, ev = ("MANAGED", rec.get("source", "installed by report setup")) if rec["version"] == s["version"] else ("VERSION_MISMATCH", f"record {rec['version']}")
            if not present: state, ev = "CORRUPTED", "install record exists but its files are missing (run report setup)"
        elif present:
            state, ev = _probe_version(n, s, root) if probe else ("UNVERIFIED", "not probed")
        else:
            state, ev = ("MISSING", "not installed") if provided else ("UNSUPPORTED", f"no pinned artifact for {key}")
        out[n] = {"pinned": s["version"], "required": bool(s.get("required")),
                  "installed": rec["version"] if rec else ("unmanaged" if present else None),
                  "current": state == "MANAGED", "state": state, "evidence": ev, "provided_for_platform": provided}
    return {"platform": key, "tools_dir": str(root), "tools": out}


def adopt(root=None):
    """Record EXTERNAL_VERIFIED tools as managed (source: adopted after a checksum/version check). Nothing is downloaded."""
    root = Path(root or core.TOOLS_ROOT); st = installed(root); done = []
    for n, v in status(root)["tools"].items():
        if v["state"] == "EXTERNAL_VERIFIED":
            st[n] = {"version": v["pinned"], "source": f"adopted: {v['evidence']}"}; done.append(n)
    if done: _state_path(root).write_text(json.dumps(st, indent=1), encoding="utf-8")
    return done
