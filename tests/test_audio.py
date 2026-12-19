import math, struct, tempfile, unittest, wave
from pathlib import Path
from report import assets, audio, core

MANIFEST = {"owner": "me", "license": "CC0-1.0", "authorization": "own", "allowed_assets": ["*"]}


def tone(path, seconds=1.0, rate=22050):
    """Original CC0 fixture: 440 Hz sine at half scale, mono 16-bit."""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(16383 * math.sin(2 * math.pi * 440 * i / rate))) for i in range(int(rate * seconds))))


class AssetManifestFields(unittest.TestCase):
    def test_fields(self):
        with tempfile.TemporaryDirectory() as t:
            tone(Path(t) / "a.wav"); tone(Path(t) / "b.wav")
            r = assets.scan(Path(t), MANIFEST)
            for e in r["assets"]:
                for k in ("kind", "sha256", "license", "provenance", "conversion", "output"): self.assertIn(k, e)
                self.assertEqual(e["kind"], "audio")
            self.assertIn("duplicate", r["assets"][1]["conversion"]["reason"])


@unittest.skipUnless(core.which("ffmpeg") and core.which("ffprobe"), "ffmpeg not installed")
class AudioConversion(unittest.TestCase):
    def test_convert_and_verify(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "tone.wav"; tone(src)
            self.assertEqual(audio.probe(src), {"codec": "pcm_s16le", "channels": 1, "sample_rate": 22050, "duration": 1.0})
            r = audio.convert(src, Path(t) / "out")
            self.assertEqual(r["status"], "converted-locally"); self.assertTrue(r["verified"], r["problems"])
            self.assertEqual((r["probe"]["codec"], r["probe"]["channels"], r["probe"]["sample_rate"]), ("vorbis", 1, 44100))
            self.assertAlmostEqual(r["probe"]["duration"], 1.0, delta=0.1)
            self.assertAlmostEqual(r["loudness"]["peak_dbfs"], -6.0, delta=1.0)  # half scale = -6 dBFS

    def test_garbage_is_not_converted(self):
        with tempfile.TemporaryDirectory() as t:
            bad = Path(t) / "x.wav"; bad.write_bytes(b"not audio")
            with self.assertRaises(audio.AudioError): audio.convert(bad, Path(t) / "out")


if __name__ == "__main__": unittest.main()
