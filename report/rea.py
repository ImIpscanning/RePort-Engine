"""REA (morluto/rea, MIT) integration: runs REA's documented CLI on AUTHORIZED local artifacts and stores its
canonical Evidence JSON (evidence_format 2) with provenance. Only read-only static commands are allowlisted;
decompilation needs a configured provider (Ghidra/IDA) and is reported as unavailable otherwise."""
import json, os, subprocess
from pathlib import Path
from . import core

REA_DIR = core.TOOLS_ROOT / "rea"
NODE_DIR = core.TOOLS_ROOT / "node"
GHIDRA_DIR = core.TOOLS_ROOT / "ghidra"
PINNED_VERSION = "7.1.0"
# read-only static commands that need no decompiler provider (verified on Windows, see docs/INTEGRATION_MATRIX.md)
STATIC = {"inspect-pe-imports", "inspect-artifact", "audit-release-exposure"}
PROVIDER = {"decompile-all", "analyze"}


class REAError(core.ReportError):
    pass


WIN = os.name == "nt"
NODE_BIN = NODE_DIR if WIN else NODE_DIR / "bin"  # official Node archives: node.exe at root (Windows), bin/node (POSIX)


def _cmd():
    """[node, rea.mjs]: run REA's JS entry with node directly. No cmd.exe/.cmd shim, so file names containing
    shell metacharacters (& | ^) are passed as plain arguments and cannot inject commands."""
    entry = REA_DIR / "node_modules" / "rea-agents" / "scripts" / "rea.mjs"
    node = NODE_BIN / ("node.exe" if WIN else "node")
    return [str(node), str(entry)] if entry.exists() and node.exists() else None


def _env():
    env = {k: v for k, v in os.environ.items() if k != "GHIDRA_INSTALL_DIR"}  # never inherit a stale user setting
    env["PATH"] = str(NODE_BIN) + os.pathsep + env.get("PATH", "")
    if (GHIDRA_DIR / "Ghidra" / "application.properties").exists():
        env["GHIDRA_INSTALL_DIR"] = str(GHIDRA_DIR)
    jdk = core.TOOLS_ROOT / "jdk"
    if (jdk / "bin").exists() or (jdk / "Contents").exists():  # pinned JDK for Ghidra (tools.lock.json); macOS archives nest Contents/Home
        home = jdk / "Contents" / "Home" if (jdk / "Contents" / "Home").exists() else jdk
        env["JAVA_HOME"] = str(home); env["PATH"] = str(home / "bin") + os.pathsep + env["PATH"]
    return env


def available():
    return _cmd() is not None


def decompiler_available():
    """Ghidra provider usable: REA present, Ghidra dir pinned in tools, JDK present (tools/jdk or JAVA_HOME)."""
    return available() and (GHIDRA_DIR / "Ghidra" / "application.properties").exists() \
        and _env().get("JAVA_HOME", "").startswith(str(core.TOOLS_ROOT / "jdk"))  # a user JAVA_HOME may be too old (needs >= 25)


def run(command, *args, timeout=600):
    if command not in STATIC | PROVIDER | {"doctor", "evidence-import", "--version"}:
        raise REAError(f"REA command not allowlisted: {command}")
    c = _cmd()
    if not c:
        raise REAError("REA not installed in tools/rea (see docs/DEPENDENCIES.md)")
    r = subprocess.run(c + [command, *map(str, args)] + ([] if command == "--version" else ["--json"]),
                       capture_output=True, text=True, timeout=timeout, env=_env())
    if command == "--version":
        return r.stdout.strip()
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise REAError(f"rea {command}: non-JSON output (exit {r.returncode}): {(r.stdout + r.stderr)[-600:]}")
    if r.returncode or "error" in data:
        raise REAError(f"rea {command}: {data.get('code')}: {data.get('message', '')[:400]}")
    return data


def validate_evidence(ev, artifact: Path):
    """Structural + provenance check: evidence must be REA format 2 and describe exactly this file."""
    errs = [f"missing {k}" for k in ("evidence_id", "evidence_format", "subject", "provider", "operation", "normalized_result") if k not in ev]
    if ev.get("evidence_format") != 2:
        errs.append(f"unsupported evidence_format {ev.get('evidence_format')}")
    sha = ((ev.get("subject") or {}).get("identity") or {}).get("sha256")
    if sha != core.sha256_file(artifact):
        errs.append("subject sha256 does not match the artifact (evidence is about a different file)")
    return errs


def analyze_artifact(artifact: Path, out_dir: Path, commands=("inspect-artifact", "inspect-pe-imports", "audit-release-exposure")):
    """Runs allowlisted static analyses; stores validated evidence and a provenance index entry per record."""
    out_dir.mkdir(parents=True, exist_ok=True)
    version = run("--version")
    index = {"artifact": artifact.name, "sha256": core.sha256_file(artifact), "rea_version": version, "records": [], "errors": []}
    for c in commands:
        if c == "inspect-pe-imports" and artifact.read_bytes()[:2] != b"MZ":
            continue
        try:
            ev = run(c, artifact)
        except REAError as e:
            index["errors"].append(str(e)); continue
        problems = validate_evidence(ev, artifact)
        if problems:
            index["errors"].append(f"{c}: rejected: {problems}"); continue
        f = out_dir / f"{ev['evidence_id']}.json"
        f.write_text(json.dumps(ev, indent=1), encoding="utf-8")
        index["records"].append({"evidence_id": ev["evidence_id"], "operation": ev["operation"], "file": f.name,
                                 "provider": ev["provider"].get("id"), "limitations": ev.get("limitations")})
    (out_dir / f"{artifact.name}.provenance.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    return index


def decompile(artifact: Path, out_dir: Path, name=None, timeout=1800):
    """REA decompile-all through the pinned Ghidra provider. Output is provider pseudocode (NOT original source):
    stored as evidence + functions/*.c for a reconstruction step, never compiled or executed as-is."""
    if not decompiler_available():
        raise REAError("decompiler unavailable: install the pinned Ghidra + JDK (report setup ghidra)")
    out_dir.mkdir(parents=True, exist_ok=True)
    dec = out_dir / "decompiled"
    if dec.exists():
        import shutil; shutil.rmtree(dec)  # REA requires a fresh output dir unless resuming
    ev = run("decompile-all", artifact, "--output", dec, *(["--name", name] if name else []), timeout=timeout)
    problems = validate_evidence(ev, artifact)
    if problems:
        raise REAError(f"decompile evidence rejected: {problems}")
    (out_dir / f"{ev['evidence_id']}.json").write_text(json.dumps(ev, indent=1), encoding="utf-8")
    n = ev["normalized_result"]
    return {"evidence_id": ev["evidence_id"], "provider": n.get("provider"), "counts": n.get("counts"),
            "functions": sorted(str(p.relative_to(out_dir)).replace("\\", "/") for p in (dec / "functions").glob("*.c")),
            "sha256": core.sha256_file(artifact)}


def summarize_pe(ev):
    """What the next components use from pe-imports evidence: architecture and imported API surface."""
    n = ev["normalized_result"]
    return {"architecture": n.get("architecture"), "bits": n.get("bits"),
            "imports": {d["name"]: [f["name"] for f in d.get("functions", []) if f.get("name")] for d in n.get("imports", [])}}
