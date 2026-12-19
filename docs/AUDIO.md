# Audio Engine

`report assets` -> `report/audio.py` (needs `ffmpeg` + `ffprobe`, found by `core.which`; tested with ffmpeg 9.1 essentials build).

## Pipeline
1. `assets.scan` lists authorized files (`allowed_assets`), hashes them, dedupes; every record has `kind`, `sha256`, `license`, `provenance`, `conversion.status`, `output`.
2. Each unique audio file (.wav/.ogg/.mp3/.flac) is probed (codec, channels, sample rate, duration).
3. Converted to OGG Vorbis: 44.1 kHz, `-q:a 5`, metadata stripped, channels = min(source, 2) (mono is not upmixed: ffmpeg's upmix drops ~3 dB).
4. Output re-probed: codec, rate, channels and duration (±0.1 s) must match -> `verified`.
5. Loudness: mean/peak dBFS from ffmpeg `volumedetect` (not LUFS, no normalization applied).
6. Roblox limits checked -> status `incompatible` with reason when exceeded.

Status values: `converted-locally` | `not-converted` + reason (ffmpeg missing, bad file, duplicate, no converter) | `incompatible` + reason.

## Limits used
Roblox Creator Docs, "Audio assets" (as of 2026, not re-checked online by the tool): formats mp3/ogg/wav/flac, max 7 minutes, max 20 MB per file. Constants: `ROBLOX_MAX_SECONDS`, `ROBLOX_MAX_BYTES` in `report/audio.py`.

## Not done
- No upload, ever without explicit approval: no rbxassetid is produced; `runtime/common/Audio.luau` plays silently (one warning per name) when no id is configured.
- No LUFS normalization, trimming, looping-point detection, or MP3 output.
- Tracker/chip music (NES/SNES APU) is not rendered to audio.
- Not listened to by a human; verification is probe-based only.
