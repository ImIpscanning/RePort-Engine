"""Builds the SNES ROM with the pinned PVSnesLib 4.8.0 tools (tools.lock.json), without GNU make: the same steps as
PVSnesLib's devkitsnes/snes_rules (LoROM SlowROM): 816-tcc -> 816-opt -> constify -> wla-65816 -> wlalink.

    python examples/snes_homebrew/build.py [project_dir]   (default: this folder; output in <project>/build/)

Inputs per project: main.c (and anything it #includes), optional data.asm, ROMNAME/ROMTITLE below."""
import shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from report import core  # noqa: E402

HOME = core.TOOLS_ROOT / "pvsneslib" / "pvsneslib"
BIN, TOOLS = HOME / "devkitsnes" / "bin", HOME / "devkitsnes" / "tools"
LIB = HOME / "pvsneslib" / "lib" / "LoROM_SlowROM"
HDR = {"@HIROMDEF@": "", "@FASTROMDEF@": "", "@CARTRIDGETYPE@": "00", "@ROMSIZE@": "08", "@SRAMSIZE@": "00",
       "@COUNTRY@": "01", "@LICENSEECODE@": "00", "@VERSION@": "00", "@ROMBANKS@": "8", "@ROMBANKSIZE@": "8000",
       "@ROMMODE@": "LOROM", "@ROMSPEED@": "SLOWROM"}


def run(cmd, cwd):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"{Path(str(cmd[0])).name} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout


def build(proj: Path, name: str, title: str, sources=("main.c",), data=("data.asm",), out: Path | None = None) -> Path:
    if not (BIN / "816-tcc.exe").exists():
        sys.exit("PVSnesLib not installed: python -m report setup pvsneslib")
    out = out or proj / "build"
    if out.exists(): shutil.rmtree(out)
    out.mkdir()
    for f in [*sources, *data, *[p.name for p in proj.glob("*.c")], *[p.name for p in proj.glob("*.h")], *[p.name for p in proj.glob("*.pic")], *[p.name for p in proj.glob("*.pal")]]:
        if (proj / f).exists(): shutil.copy2(proj / f, out / f)
    hdr = (HOME / "devkitsnes" / "include" / "hdr.asm.in").read_text(encoding="ascii")
    for k, v in {**HDR, "@ROMTITLE@": title}.items():
        hdr = hdr.replace(k, v)
    (out / "hdr.asm").write_text(hdr, encoding="ascii")
    objs = []
    inc = [f"-I{HOME / 'pvsneslib' / 'include'}", f"-I{HOME / 'devkitsnes' / 'include'}", f"-I{out}"]
    for c in sources:
        stem = Path(c).stem
        run([BIN / "816-tcc", *inc, "-Wall", "-c", c, "-o", f"{stem}.ps"], out)
        run([TOOLS / "816-opt", "-i", f"{stem}.ps", "-o", f"{stem}.asp"], out)
        run([TOOLS / "constify", c, f"{stem}.asp", f"{stem}.asm"], out)
        objs.append(f"{stem}.asm")
    objs += [d for d in data if (out / d).exists()] + ["hdr.asm"]
    for a in objs:
        run([BIN / "wla-65816", "-d", "-s", "-x", "-o", a.replace(".asm", ".obj"), a], out)
    libs = sorted(LIB.glob("*.obj"))
    (out / "linkfile").write_text("[objects]\n" + "".join(a.replace(".asm", ".obj") + "\n" for a in objs)
                                  + "".join(f"{p}\n" for p in libs), encoding="ascii")
    run([BIN / "wlalink", "-d", "-s", "-A", "-c", "-L", LIB, "linkfile", f"{name}.sfc"], out)
    # keep only the ROM and its symbols: intermediates (*.obj are WLA objects, not Wavefront models) would be scanned as inputs
    for f in out.iterdir():
        if f.name not in (f"{name}.sfc", f"{name}.sym"): f.unlink()
    return out / f"{name}.sfc"


if __name__ == "__main__":
    proj = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
    rom = build(proj, "orbwarden", "ORB WARDEN")
    print(rom, rom.stat().st_size)
