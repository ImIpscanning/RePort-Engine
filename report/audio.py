"""Audio pipeline: ffprobe probe, conversion to OGG Vorbis with fixed parameters, loudness/peak report,
Roblox limit checks, verification by re-probing the output. Never uploads: the best status is "converted-locally"."""
import json, re, subprocess
from pathlib import Path
from .core import which, sha256_file

# Roblox audio upload limits (Creator Docs "Audio assets", read 2026; not re-checked online by this tool):
# accepted formats .mp3/.ogg/.wav/.flac, at most 7 minutes, at most 20 MB per file.
ROBLOX_MAX_SECONDS = 420
ROBLOX_MAX_BYTES = 20 * 1024 * 1024
INPUT_EXT = {".wav", ".ogg", ".mp3", ".flac"}
TARGET = {"codec": "vorbis", "sample_rate": 44100, "max_channels": 2, "quality": 5}  # ffmpeg -q:a 5 ~ 160 kbps


class AudioError(Exception): pass


def probe(path: Path) -> dict:
    exe = which("ffprobe")
    if not exe: raise AudioError("ffprobe not installed")
    r = subprocess.run([exe, "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "stream=codec_name,channels,sample_rate:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=60)
    if r.returncode: raise AudioError(r.stderr.strip()[-300:] or "ffprobe failed")
    d = json.loads(r.stdout)
    if not d.get("streams"): raise AudioError("no audio stream")
    s = d["streams"][0]
    return {"codec": s.get("codec_name"), "channels": int(s.get("channels", 0)),
            "sample_rate": int(s.get("sample_rate", 0)), "duration": float(d.get("format", {}).get("duration", 0))}


def loudness(path: Path) -> dict:
    """Mean/peak dBFS via ffmpeg volumedetect (not LUFS)."""
    r = subprocess.run([which("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=300)
    g = lambda k: (m := re.search(rf"{k}:\s*(-?[\d.]+|-inf) dB", r.stderr)) and float(m.group(1))
    return {"mean_dbfs": g("mean_volume"), "peak_dbfs": g("max_volume")}


def convert(src: Path, out_dir: Path) -> dict:
    """One authorized audio file -> out_dir/<stem>.ogg. Raises AudioError when ffmpeg is missing or fails."""
    src, out_dir = Path(src), Path(out_dir)
    if src.suffix.lower() not in INPUT_EXT: raise AudioError(f"unsupported extension {src.suffix}")
    if not which("ffmpeg"): raise AudioError("ffmpeg not installed")
    info = probe(src)
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / (src.stem + ".ogg")
    ch = min(info["channels"], TARGET["max_channels"])  # keep mono mono: ffmpeg's mono->stereo upmix drops ~3 dB
    r = subprocess.run([which("ffmpeg"), "-y", "-v", "error", "-i", str(src), "-vn", "-map_metadata", "-1",
                        "-c:a", "libvorbis", "-q:a", str(TARGET["quality"]), "-ar", str(TARGET["sample_rate"]),
                        "-ac", str(ch), str(dst)], capture_output=True, text=True, timeout=600)
    if r.returncode: raise AudioError(r.stderr.strip()[-300:] or "ffmpeg failed")
    out = probe(dst)
    problems = []
    if out["codec"] != TARGET["codec"]: problems.append(f"codec {out['codec']}")
    if out["sample_rate"] != TARGET["sample_rate"] or out["channels"] != ch: problems.append("format mismatch")
    if abs(out["duration"] - info["duration"]) > 0.1: problems.append(f"duration {info['duration']:.3f}s -> {out['duration']:.3f}s")
    size = dst.stat().st_size
    limits = []
    if out["duration"] > ROBLOX_MAX_SECONDS: limits.append(f"longer than {ROBLOX_MAX_SECONDS}s")
    if size > ROBLOX_MAX_BYTES: limits.append(f"larger than {ROBLOX_MAX_BYTES} bytes")
    return {"output": dst, "sha256": sha256_file(dst), "bytes": size, "source": info, "probe": out,
            "loudness": loudness(dst), "verified": not problems, "problems": problems, "roblox_limits": limits,
            "status": "incompatible" if limits else "converted-locally"}
