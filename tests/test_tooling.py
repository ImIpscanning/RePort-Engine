"""Installer (report/tooling.py): integrity, archive safety, dependency order, configurable tools dir. Offline."""
import io, json, os, sys, tarfile, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from report import core, tooling


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for n, data in files.items(): z.writestr(n, data)
    return path


class Tooling(unittest.TestCase):
    def test_lock_is_complete(self):
        tools = tooling.lock()["tools"]
        for n, s in tools.items():
            for k in ("version", "license", "home", "dest"): self.assertIn(k, s, n)
            for plat, art in s.get("platforms", {}).items():
                self.assertRegex(art["sha256"], r"^[0-9a-f]{64}$", f"{n}/{plat}")
                self.assertTrue(art["url"].startswith("https://"), n)
            for d in s.get("requires", []): self.assertIn(d, tools)
            if "git" in s: self.assertRegex(s["commit"], r"^[0-9a-f]{40}$")

    def test_dependency_order(self):
        order = tooling.resolve(["ghidra", "rea"])
        self.assertLess(order.index("jdk"), order.index("ghidra"))
        self.assertLess(order.index("node"), order.index("rea"))
        with self.assertRaises(tooling.ToolError): tooling.resolve(["not-a-tool"])

    def test_extract_strip_and_zip_slip(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            ok = make_zip(t / "ok.zip", {"pkg-1.0/bin/tool.txt": "x", "pkg-1.0/README": "r"})
            tooling.extract(ok, t / "out", strip=1)
            self.assertEqual((t / "out/bin/tool.txt").read_text(), "x")
            evil = make_zip(t / "evil.zip", {"../escaped.txt": "pwned"})
            with self.assertRaises(tooling.ToolError): tooling.extract(evil, t / "out2")
            self.assertFalse((t / "escaped.txt").exists())
            tp = t / "evil.tar.gz"
            with tarfile.open(tp, "w:gz") as tf:
                info = tarfile.TarInfo("pkg/link"); info.type = tarfile.SYMTYPE; info.linkname = "../../outside"
                tf.addfile(info)
            with self.assertRaises(tooling.ToolError): tooling.extract(tp, t / "out3", strip=1)

    def test_install_verifies_sha256_and_records_state(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            src = make_zip(t / "fake-1.0.zip", {"fake-1.0/fake.txt": "hello"})
            good = core.sha256_file(src)
            url = src.as_uri()
            spec = {"version": "1.0", "license": "MIT", "home": "x", "dest": "fake", "strip": 1,
                    "platforms": {"any": {"url": url, "sha256": good}}}
            bad = dict(spec, dest="bad", platforms={"any": {"url": url, "sha256": "0" * 64}})
            with mock.patch.object(tooling, "lock", return_value={"tools": {"fake": spec, "bad": bad}}):
                r = tooling.install(["fake", "bad"], root=t / "tools")
                st = {x["tool"]: x["status"] for x in r["results"]}
                self.assertEqual(st, {"fake": "installed", "bad": "failed"})
                self.assertIn("sha256 mismatch", r["results"][1]["error"])
                self.assertFalse(r["ok"])
                self.assertEqual((t / "tools/fake/fake.txt").read_text(), "hello")
                self.assertEqual(tooling.installed(t / "tools")["fake"]["sha256"], good)
                self.assertEqual(tooling.install(["fake"], root=t / "tools")["results"][0]["status"], "up-to-date")

    def test_tools_dir_is_configurable(self):
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.dict(os.environ, {"REPORT_TOOLS_DIR": t}):
                self.assertEqual(core.tools_root(), Path(t))
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("REPORT_TOOLS_DIR", None)
                with mock.patch.object(core, "LOCAL_CONFIG", Path(t) / "report.local.json"):
                    (Path(t) / "report.local.json").write_text(json.dumps({"tools_dir": t}))
                    self.assertEqual(core.tools_root(), Path(t))
                    (Path(t) / "report.local.json").write_text("{}")
                    self.assertEqual(core.tools_root(), core.REPO_ROOT / "tools")

    def test_plugin_install_keeps_tools_per_user(self):
        fake = Path.home() / ".claude" / "plugins" / "cache" / "m" / "report-engine" / "0.1.0"
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch.object(core, "REPO_ROOT", fake), \
                mock.patch.object(core, "LOCAL_CONFIG", fake / "report.local.json"):
            os.environ.pop("REPORT_TOOLS_DIR", None)
            self.assertEqual(core.tools_root(), Path.home() / ".report-engine" / "tools")

    def test_platform_key(self):
        self.assertRegex(tooling.platform_key(), r"^(windows|linux|macos)-(x64|arm64)$")


if __name__ == "__main__":
    unittest.main()


class PrepublishAudit(unittest.TestCase):
    def test_detects_planted_problems(self):
        sys.path.insert(0, str(core.REPO_ROOT / "scripts"))
        import prepublish_audit as pa
        with tempfile.TemporaryDirectory(dir=core.REPO_ROOT) as t:
            t = Path(t); rel = lambda p: p.relative_to(core.REPO_ROOT).as_posix()  # noqa: E731
            rom = t / "game.txt"; rom.write_bytes(b"NES\x1a" + bytes([2, 1, 0x10, 0]) + bytes(8) + bytes(32768))
            exe = t / "notes.dat"; exe.write_bytes((core.REPO_ROOT / "fixtures").exists() and b"MZ" + bytes(0x3A) + (0x40).to_bytes(4, "little") + b"PE\0\0\x64\x86" + bytes(400))
            key = t / "cfg.py"; key.write_text('TOKEN = "ghp_' + "a" * 36 + '"\n')
            home = t / "doc.md"; home.write_text("see " + "\\".join(["C:", "Users", "someone", "Desktop", "x"]) + "\n")
            clean = t / "ok.md"; clean.write_text("nothing here\n")
            got = {f["file"]: f["issue"] for f in pa.audit([rel(p) for p in (rom, exe, key, home, clean)])}
            self.assertIn("NES", got[rel(rom)]); self.assertIn("PE", got[rel(exe)])
            self.assertIn("GitHub token", got[rel(key)]); self.assertIn("user path", got[rel(home)])
            self.assertNotIn(rel(clean), got)


class Dashboard(unittest.TestCase):
    def test_render_escapes_and_counts(self):
        from report import dashboard
        page = dashboard.render([], {"x<script>": {"compatibility": "partial", "available": False, "note": "<b>n</b>"}})
        self.assertIn("&lt;script&gt;", page); self.assertNotIn("<b>n</b>", page)
        counts = dashboard.requirement_counts()
        self.assertGreater(sum(counts.values()), 40)
        for s in counts: self.assertIn(s, page)


class SafetyGates(unittest.TestCase):
    def test_studio_mcp_allowlist(self):
        from report import studio_mcp
        m = object.__new__(studio_mcp.StudioMCP)  # no server needed: refusal happens before any request
        for name in ("insert_asset", "run_code", "publish_place", "some_future_tool"):
            with self.assertRaises(studio_mcp.StudioMCPError): m.call(name)
        self.assertFalse(studio_mcp.ALLOWED & studio_mcp.FORBIDDEN)

    def test_reference_build_needs_authorization(self):
        from report import cli
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"; src.mkdir()
            for f in ("game.c", "report.game.json", "host.client.luau"):
                (src / f).write_text((core.REPO_ROOT / "examples/platformer" / f).read_text(encoding="utf-8"), encoding="utf-8")
            m = json.loads((core.REPO_ROOT / "examples/platformer/report.manifest.json").read_text())
            m["authorized_integrations"] = ["rojo"]
            (src / "report.manifest.json").write_text(json.dumps(m))
            r = cli.pipeline(src, Path(t) / "p")
            self.assertEqual(r["verdict"], "insufficient-evidence")
            self.assertFalse((Path(t) / "p/.report/ref").exists())  # nothing compiled from input/


class V4Reports(unittest.TestCase):
    def test_inventory_statuses_and_scope(self):
        from report import reports
        inv = reports.inventory(core.REPO_ROOT / "examples/exe_case", "demonstrated", ["step", "get_x"], "reconstructed/game.c")
        by = {i["id"]: i for i in inv["items"]}
        self.assertEqual(by["file:report.manifest.json"]["status"], "NOT_APPLICABLE")
        step = by["function:reconstructed/game.c:step"]
        self.assertEqual((step["status"], step["provenance"]), ("VERIFIED", "VALIDATED"))  # reached by the traces
        self.assertIn("not a proof", step["validation_scope"])
        self.assertEqual(by["file:main.c"]["status"], "UNRESOLVED")  # outside the C subset: listed, never dropped
        files = {p.relative_to(core.REPO_ROOT / "examples/exe_case").as_posix() for p in (core.REPO_ROOT / "examples/exe_case").rglob("*") if p.is_file()}
        self.assertEqual(files, {i["path"] for i in inv["items"] if i["kind"] == "file"})  # nothing omitted
        unverified = reports.inventory(core.REPO_ROOT / "examples/exe_case", "insufficient-evidence", ["step"], "reconstructed/game.c")
        self.assertFalse(any(i["status"] == "VERIFIED" for i in unverified["items"]))

    def test_verified_only_in_traced_file_and_gaps_listed(self):
        from report import reports
        inv = reports.inventory(core.REPO_ROOT / "examples/exe_tiles", "demonstrated", ["game_step", "fb_hash"], "reconstructed/game.c")
        verified = {i["path"] for i in inv["items"] if i["status"] == "VERIFIED"}
        self.assertEqual(verified, {"reconstructed/game.c"})  # the original game.c was never traced: never VERIFIED
        gaps = [i for i in inv["items"] if i["kind"] == "reconstruction-gap"]
        self.assertTrue(gaps and all(g["status"] == "UNRESOLVED" for g in gaps))
        recon = [i for i in inv["items"] if i["kind"] in ("function", "global") and i["path"] == "reconstructed/game.c"]
        self.assertTrue(all(i["evidence"] and i["evidence"]["evidence_id"].startswith("ev_") for i in recon))
        by = {i["id"]: i for i in inv["items"]}
        self.assertIn("0x1400014c0", by["function:reconstructed/game.c:game_step"]["evidence"]["addresses"])
        case = reports.inventory(core.REPO_ROOT / "examples/exe_case", "demonstrated", ["step"], "reconstructed/game.c")
        harness = {i["name"]: i["evidence"] for i in case["items"] if i.get("name") in ("get_vx", "get_gem")}
        self.assertEqual(harness, {"get_vx": None, "get_gem": None})  # test-harness accessors claim no binary evidence

    def test_fidelity_mapping(self):
        from report import reports
        dims, div = reports.fidelity({"verdict": "incompatible", "first_mismatch": {"frame": 3}})
        self.assertEqual((dims["logic"]["status"], dims["visual"]["status"], div["first_mismatch"]["frame"]), ("DIVERGENT", "NOT_TESTED", 3))
        self.assertEqual(reports.fidelity(None)[0]["logic"]["status"], "NOT_TESTED")


class SNESGraphics(unittest.TestCase):
    """Hand-derived vectors from the public SNES planar/BGR555 formats, plus round trips on original synthetic data."""
    def test_2bpp_row_vector(self):
        from report import snes
        data = bytes([0x81, 0xC0]) + bytes(14)  # row 0: plane0 10000001, plane1 11000000
        self.assertEqual(snes.decode_tiles(data, 2)[0][:8], [3, 2, 0, 0, 0, 0, 0, 1])

    def test_4bpp_upper_planes(self):
        from report import snes
        data = bytearray(32); data[1] = 0x80; data[17] = 0x80  # pixel 0: plane1 and plane3 set -> 0b1010
        self.assertEqual(snes.decode_tiles(bytes(data), 4)[0][0], 10)

    def test_round_trip_all_depths(self):
        import random
        from report import snes
        rng = random.Random(5)
        for bpp in (2, 4, 8):
            tiles = [[rng.randrange(1 << bpp) for _ in range(64)] for _ in range(3)]
            enc = snes.encode_tiles(tiles, bpp)
            self.assertEqual(len(enc), 3 * snes.TILE_BYTES[bpp])
            self.assertEqual(snes.decode_tiles(enc, bpp), tiles)
        with self.assertRaises(ValueError): snes.decode_tiles(bytes(31), 4)

    def test_bgr555(self):
        from report import snes
        pal = snes.decode_palette(bytes([0xFF, 0x7F, 0x1F, 0x00, 0xE0, 0x03, 0x00, 0x7C, 0x10, 0x00]))
        self.assertEqual(pal, [(255, 255, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255), (132, 0, 0)])

    def test_convert_to_png(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")
        from report import snes
        tiles = [[(i + k) % 16 for k in range(64)] for i in range(4)]
        blob = bytes(7) + snes.encode_tiles(tiles, 4) + bytes([0x1F, 0x00] * 16)  # original synthetic file
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "gfx.bin"; src.write_bytes(blob)
            r = snes.convert(src, Path(t) / "out.png", 7, 4, 4, 7 + 128)
            self.assertTrue(r["round_trip_exact"]); self.assertEqual(r["size"], [128, 8])
            with self.assertRaises(ValueError): snes.convert(src, Path(t) / "x.png", 7, 99, 4, None)
        self.assertTrue(snes.STAGES["analysis"].startswith("NOT IMPLEMENTED"))


class SNESHeader(unittest.TestCase):
    def test_original_lorom_fixture(self):
        from report import detect
        rom = bytearray(0x8000 * 2)  # 64 KiB original test image (no third-party data)
        rom[:4] = bytes([0x78, 0x18, 0xFB, 0x5C])  # sei; clc; xce; jml (bytes only, never executed)
        h = 0x7FC0
        rom[h:h + 21] = b"REPORT TEST ROM".ljust(21)
        rom[h + 0x15], rom[h + 0x17], rom[h + 0x19] = 0x20, 6, 1
        rom[h + 0x1C:h + 0x20] = bytes([0xFF, 0xFF, 0, 0])
        chk = sum(rom) & 0xFFFF
        rom[h + 0x1C:h + 0x20] = ((chk ^ 0xFFFF).to_bytes(2, "little") + chk.to_bytes(2, "little"))
        chk2 = sum(rom) & 0xFFFF  # header bytes changed the sum; checksum covers the whole image
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "test.sfc"; f.write_bytes(bytes(rom))
            info = detect.sniff(f)
            self.assertEqual((info["platform"], info["mapping"], info["title"], info["region"], info["rom_kb_declared"]),
                             ("SNES", "LoROM", "REPORT TEST ROM", "North America", 64))
            self.assertEqual(info["checksum_matches_data"], chk2 == chk)
            (Path(t) / "copier.smc").write_bytes(bytes(512) + bytes(rom))
            self.assertTrue(detect.sniff(Path(t) / "copier.smc")["copier_header"])
            bad = bytearray(rom); bad[h + 0x1C] ^= 1
            (Path(t) / "bad.sfc").write_bytes(bytes(bad))
            self.assertIsNone(detect.sniff(Path(t) / "bad.sfc"))  # complement mismatch: not accepted as SNES


class DependencyStates(unittest.TestCase):
    """report tools: MISSING / CORRUPTED / VERSION_MISMATCH / EXTERNAL_VERIFIED come from evidence, not presence."""
    def test_states_from_evidence(self):
        import hashlib, json, tempfile
        from pathlib import Path
        from report import tooling
        spec = tooling.lock()["tools"]["roblox-types"]
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertEqual(tooling.status(root, probe=False)["tools"]["roblox-types"]["state"], "MISSING")
            f = root / spec["dest"]; f.parent.mkdir(parents=True); f.write_text("-- not the pinned file")
            self.assertEqual(tooling.status(root)["tools"]["roblox-types"]["state"], "VERSION_MISMATCH")
            self.assertEqual(tooling.adopt(root), [])  # a mismatch is never adopted
            (root / ".installed.json").write_text(json.dumps({"rojo": {"version": spec["version"] and tooling.lock()["tools"]["rojo"]["version"]}}))
            self.assertEqual(tooling.status(root, probe=False)["tools"]["rojo"]["state"], "CORRUPTED")  # record without files
            sha = spec["platforms"]["any"]["sha256"]
            self.assertNotEqual(hashlib.sha256(f.read_bytes()).hexdigest(), sha)
