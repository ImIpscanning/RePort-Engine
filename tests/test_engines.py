"""V5 §16/§17: Unity and Unreal project adapters (report/unity.py, report/unreal.py) and their example traces."""
import json, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import core, csfront, equivalence, unity, unreal, uir  # noqa: E402

DOTNET = csfront.sdk()
LUAU = core.which("luau")
CLANG = core.which("clang++")
U2, U3, UE = ROOT / "examples/unity_2d", ROOT / "examples/unity_3d", ROOT / "examples/unreal_project"


def cfg(case): return json.loads((case / "report.game.json").read_text(encoding="utf-8"))


class UnityYaml(unittest.TestCase):
    def test_documents_tags_flow_and_sequences(self):
        text = """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1 &42
GameObject:
  m_Component:
  - component: {fileID: 4}
  - component: {fileID: 114}
  m_Name: A long name that Unity
    wrapped onto a second line
  m_IsActive: 1
--- !u!4 &-17 stripped
Transform:
  m_CorrespondingSourceObject: {fileID: 1001, guid: 0000000000000000e000000000000000, type: 3}
  m_PrefabInstance: {fileID: 9}
--- !u!114 &114
MonoBehaviour:
  m_Script: {fileID: 11500000, guid: 1a2b3c4d5e6f40718293a4b5c6d7e8f1, type: 3}
  amplitude: {x: 2.5, y: 0, z: -1}
  names:
  - one
  - 'it''s'
  empty:
  nested:
    inner: [1, 2, {a: b}]
"""
        docs = unity.parse_unity_yaml(text)
        self.assertEqual([(d["cls"], d["fid"], d["stripped"], d["type"]) for d in docs],
                         [(1, "42", False, "GameObject"), (4, "-17", True, "Transform"), (114, "114", False, "MonoBehaviour")])
        go, st, mb = (d["data"] for d in docs)
        self.assertEqual(go["m_Component"], [{"component": {"fileID": 4}}, {"component": {"fileID": 114}}])
        self.assertEqual(go["m_Name"], "A long name that Unity wrapped onto a second line")
        self.assertEqual(st["m_CorrespondingSourceObject"]["guid"], "0000000000000000e000000000000000")  # not a float
        self.assertEqual(mb["amplitude"], {"x": 2.5, "y": 0, "z": -1})
        self.assertEqual(mb["names"], ["one", "it's"])
        self.assertEqual(mb["empty"], "")
        self.assertEqual(mb["nested"]["inner"], [1, 2, {"a": "b"}])
        self.assertEqual(docs[2]["line"], 15)

    def test_guids_and_prefab_instances(self):
        guids = unity.read_guids(U2)
        self.assertEqual(guids["2b3c4d5e6f7041829304b5c6d7e8f9a2"], "Assets/Scripts/Collectible.cs")
        sc = unity.Scene(U2, "Assets/Scenes/Main.unity", guids)
        names = [g["name"] for g in sc.gos]
        self.assertEqual(names, ["Main Camera", "Player", "Ground", "GemA", "GemB", "GemC"])
        gemc = next(g for g in sc.gos if g["name"] == "GemC")
        mb = next(c for c in gemc["components"] if c["type"] == "MonoBehaviour")
        self.assertEqual(sc.script_of(mb), ("Assets/Scripts/Collectible.cs", "Collectible"))
        self.assertEqual(mb["data"]["points"], 25)                          # prefab override applied
        self.assertEqual(mb["data"]["radius"], 0.6)                         # prefab default kept
        self.assertEqual(sc.owner(unity._ref(mb["data"]["player"]))["name"], "Player")  # scene objectReference
        self.assertEqual(unity._vec(gemc["transform"]["data"]["m_LocalPosition"]), [5.5, -2.5, 0.0])

    def test_dimensionality_is_evidence_based_and_never_upgraded(self):
        self.assertEqual(unity.Scene(U2, "Assets/Scenes/Main.unity").dimensionality()[0], "2d")
        self.assertEqual(unity.Scene(U3, "Assets/Scenes/Arena.unity").dimensionality()[0], "3d")
        sc = unity.Scene(U2, "Assets/Scenes/Main.unity")
        sc.gos[1]["components"].append({"type": "MeshRenderer", "data": {}, "fid": "x"})  # e.g. a TextMesh on a 2D scene
        self.assertEqual(sc.dimensionality()[0], "2d")

    def test_scene_uir_layers(self):
        doc = unity.scene_uir(U3, "Assets/Scenes/Arena.unity")
        self.assertEqual(uir.validate(doc), [])
        crate = next(n for n in doc["scene"]["nodes"] if n.get("props", {}).get("name") == "Crate")
        self.assertEqual(crate["parent"], "go:400")
        kinds = {a["id"]: (a["kind"], a["status"]) for a in doc["assets"]["items"]}
        self.assertEqual(kinds["builtin:Cube"], ("model", "not-converted"))
        mat = next(a for a in doc["assets"]["items"] if a.get("file") == "Assets/Materials/Player.mat")
        self.assertEqual(mat["props"]["colors"]["_Color"], [0.9, 0.35, 0.2, 1.0])
        self.assertEqual([c["kind"] for c in doc["scene"]["cameras"]], ["perspective"])
        self.assertEqual([l["kind"] for l in doc["scene"]["lights"]], ["directional"])
        d2 = unity.scene_uir(U2, "Assets/Scenes/Main.unity")
        self.assertTrue(all(a["status"] == "not-converted" and a["kind"] == "sprite" for a in d2["assets"]["items"]))


@unittest.skipUnless(DOTNET, "needs the .NET SDK (tools/dotnet) for Roslyn")
class UnityScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = unity.build(U2, cfg(U2))

    def test_builds_and_uir_validates(self):
        self.assertIsNotNone(self.built["code"], [d for d in self.built["diagnostics"] if d["level"] == "error"])
        self.assertEqual(uir.validate(self.built["doc"]), [])
        self.assertEqual(self.built["doc"]["scene"]["scenes"][0]["dimensionality"], "2d")

    def test_lifecycle_mapping_and_serialized_fields(self):
        port, ref = self.built["port_src"], self.built["ref_src"]
        self.assertIn("c3.points = 25;", port)                    # prefab override reaches the component
        self.assertIn("c1.player = c0;", port)                    # fileID reference -> component instance
        self.assertIn('__U.Set(c0, "groundY", -2.5f);', ref)      # private [SerializeField] set by reflection on the original
        self.assertIn("    public float groundY = -2f;", port)    # ... and made public by the port pre-pass
        self.assertIn("public void Update()", port)
        boot, step = port.index("static void Boot()"), port.index("public static void Step(")
        self.assertLess(port.index("c0.Awake();", boot), step)    # Awake at load
        i_start, i_fixed, i_update = port.index("c0.Start();", step), port.index("acc -= 6", step), port.index("c0.Update();", step)
        self.assertLess(i_start, i_fixed); self.assertLess(i_fixed, i_update)
        self.assertNotIn("SerializeField", port)

    def _broken(self, script_edit):
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "p"; shutil.copytree(U2, dst, ignore=shutil.ignore_patterns("evidence"))
            f = dst / "Assets/Scripts/Collectible.cs"; f.write_text(script_edit(f.read_text(encoding="utf-8")), encoding="utf-8")
            return unity.build(dst, cfg(U2))

    def test_unsupported_api_and_callbacks_are_located_errors(self):
        b = self._broken(lambda s: s.replace("        t += Time.deltaTime;", "        t += Time.deltaTime; var r = GetComponent<PlayerController>();")
                         .replace("    void Start()", "    void OnTriggerEnter2D() { }\n    void Start()"))
        self.assertIsNone(b["code"])
        errs = [(d["file"], d["line"], d["msg"]) for d in b["diagnostics"] if d["level"] == "error"]
        self.assertTrue(any(f.endswith("Collectible.cs") and l == 14 and "OnTriggerEnter2D" in m for f, l, m in errs), errs)
        self.assertTrue(any(f.endswith("Collectible.cs") and l == 22 and "GetComponent" in m and "adapter subset" in m for f, l, m in errs), errs)


@unittest.skipUnless(DOTNET and LUAU, "needs the .NET SDK (tools/dotnet) and luau (tools/bin)")
class UnityEquivalence(unittest.TestCase):
    def test_example_traces_match_dotnet(self):
        for case in (U2, U3):
            c = cfg(case); b = unity.build(case, c)
            ref = unity.reference_trace(case, c, built=b)
            self.assertEqual(equivalence.compare(ref, unity.port_trace(b["code"], c))["verdict"], "demonstrated", case.name)

    def test_script_mutation_is_incompatible(self):
        c = cfg(U2); b = unity.build(U2, c)
        ref = unity.reference_trace(U2, c, built=b)
        src = (U2 / "Assets/Scripts/Collectible.cs").read_text(encoding="utf-8")
        mb = unity.build(U2, c, {"Assets/Scripts/Collectible.cs": src.replace("Mathf.Sin(t * 4f)", "Mathf.Sin(t * 5f)")})
        self.assertEqual(equivalence.compare(ref, unity.port_trace(mb["code"], c))["verdict"], "incompatible")


class UnrealProject(unittest.TestCase):
    def test_uproject_ini_build_cs(self):
        info = unreal.inspect_project(UE)
        self.assertEqual(info["uproject"], "RunnerDemo.uproject")
        self.assertEqual(info["engine_association"], "5.3")
        self.assertEqual(info["modules"]["RunnerDemo"]["deps"], ["Core", "CoreUObject", "Engine", "InputCore"])
        self.assertEqual(info["axis_mappings"]["MoveRight"], [("D", 1.0), ("A", -1.0), ("Right", 1.0), ("Left", -1.0)])
        self.assertEqual(info["action_mappings"]["Jump"], ["SpaceBar"])
        self.assertEqual(info["game_maps"]["GameDefaultMap"], "/Game/Maps/Main.Main")
        self.assertEqual(info["dimensionality"], "3d")
        self.assertEqual(unreal.parse_ini("[S]\n+K=(A=\"x\",B=2)\n; c\n-K=y\n"), [("S", "K", "+", '(A="x",B=2)'), ("S", "K", "-", "y")])

    def test_binary_umap_is_not_converted(self):
        info = unreal.inspect_project(UE)
        (b,) = info["binary_assets"]
        self.assertEqual((b["file"], b["kind"], b["status"], b["package_tag"]), ("Content/Maps/Main.umap", "level", "not-converted", False))
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "p"; shutil.copytree(UE, dst, ignore=shutil.ignore_patterns("evidence"))
            (dst / "Content/BP_Door.uasset").write_bytes(unreal.PACKAGE_TAG + b"\0" * 60)
            info = unreal.inspect_project(dst)
            bp = next(x for x in info["binary_assets"] if x["file"].endswith("BP_Door.uasset"))
            self.assertTrue(bp["package_tag"]); self.assertEqual(bp["status"], "not-converted")
            self.assertTrue(any(d["level"] == "error" and "Blueprint" in d["msg"] for d in info["diagnostics"]))

    def test_prepass_strips_macros_and_keeps_lines(self):
        a = unreal.Adapter(UE, cfg(UE))
        parts, spans, _ = a.combine()
        hdr = parts[[p for _, p in spans].index("Source/RunnerDemo/RunnerPawn.h")]
        raw = (UE / "Source/RunnerDemo/RunnerPawn.h").read_text(encoding="utf-8")
        self.assertEqual(hdr.count("\n"), raw.count("\n"))
        for macro in ("UCLASS", "UPROPERTY", "UFUNCTION", "GENERATED_BODY", "RUNNERDEMO_API", "#include", "SetupPlayerInputComponent"):
            self.assertNotIn(macro, hdr)
        self.assertIn(("ARunnerPawn", "axis", "MoveRight", "MoveRight", None), a.bindings)
        self.assertIn(("ARunnerPawn", "action", "Jump", "StartJump", "IE_Pressed"), a.bindings)
        cpp = parts[[p for _, p in spans].index("Source/RunnerDemo/RunnerPawn.cpp")]
        self.assertIn("APawn::BeginPlay();", cpp)                     # Super:: -> declared base


@unittest.skipUnless(CLANG, "needs clang++ (tools/llvm-mingw)")
class UnrealCpp(unittest.TestCase):
    def test_unsupported_api_is_a_located_error(self):
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "p"; shutil.copytree(UE, dst, ignore=shutil.ignore_patterns("evidence"))
            f = dst / "Source/RunnerDemo/FloatingMarker.cpp"
            f.write_text(f.read_text(encoding="utf-8").replace("\tRunningTime += DeltaTime;", "\tRunningTime += DeltaTime; FString Name;"), encoding="utf-8")
            b = unreal.build(dst, cfg(UE))
        self.assertIsNone(b["code"])
        self.assertTrue(any(d["level"] == "error" and d["file"].endswith("FloatingMarker.cpp") and d["line"] == 20 and "FString" in d["msg"]
                            for d in b["diagnostics"]), b["diagnostics"])

    @unittest.skipUnless(LUAU, "needs luau (tools/bin)")
    def test_example_trace_matches_clang_and_detects_mutation(self):
        c = cfg(UE); b = unreal.build(UE, c)
        self.assertIsNotNone(b["code"], b["diagnostics"])
        self.assertEqual(uir.validate(b["doc"]), [])
        self.assertEqual(b["doc"]["assets"]["items"][0]["status"], "not-converted")
        ref = unreal.reference_trace(UE, c, built=b)
        self.assertEqual(equivalence.compare(ref, unreal.port_trace(b["code"], c))["verdict"], "demonstrated")
        src = (UE / "Source/RunnerDemo/RunnerPawn.cpp").read_text(encoding="utf-8")
        mb = unreal.build(UE, c, {"Source/RunnerDemo/RunnerPawn.cpp": src.replace("Score += 100 * Combo;", "Score += 100;")})
        self.assertEqual(equivalence.compare(ref, unreal.port_trace(mb["code"], c))["verdict"], "incompatible")


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(DOTNET and CLANG and LUAU, "needs .NET SDK, clang++ and luau")
class EnginePipeline(unittest.TestCase):
    """`report pipeline` routes a report.game.json with "engine" through the adapter: one Game module, the reference
    built from the project's own scripts (reference-build in its manifest), a place, and a demonstrated verdict."""

    def test_unity_and_unreal_pipelines(self):
        from report import cli
        for case in ("unity_2d", "unreal_project"):
            with self.subTest(case), tempfile.TemporaryDirectory() as t:
                r = cli.pipeline(ROOT / "examples" / case, Path(t) / "p")
                self.assertEqual(r["verdict"], "demonstrated", r)
                out = Path(t) / "p" / "output"
                self.assertTrue((out / "luau" / "Game.luau").exists())
                self.assertEqual(uir.validate(json.loads((out / "luau" / "Game.uir.json").read_text(encoding="utf-8"))), [])
                self.assertTrue((out / "place" / "Game.rbxlx").exists())

    def test_engine_scripts_not_run_without_reference_build(self):
        from report import cli
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"; shutil.copytree(ROOT / "examples" / "unity_2d", src)
            (src / "report.manifest.json").unlink()  # defaults: no execution permissions
            r = cli.pipeline(src, Path(t) / "p")
            self.assertEqual(r["failed"], {})
            res = json.loads((Path(t) / "p/output/equivalence_report.json").read_text(encoding="utf-8"))
            self.assertEqual(res["verdict"], "insufficient-evidence")
            self.assertIn("reference-build", res["missing"][0])


class UnityLooks(unittest.TestCase):
    """Host colours come from the project's own sprites/materials (presentation only)."""
    def test_material_and_sprite_colours(self):
        import json
        from report import unity
        root = Path(__file__).resolve().parent.parent / "examples"
        l3 = unity.looks(root / "unity_3d", json.loads((root / "unity_3d/report.game.json").read_text(encoding="utf-8")))
        self.assertEqual(l3["Ground"], {"color": [76, 140, 76], "from": "Assets/Materials/Ground.mat"})  # _Color 0.3/0.55/0.3
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")
        l2 = unity.looks(root / "unity_2d", json.loads((root / "unity_2d/report.game.json").read_text(encoding="utf-8")))
        self.assertEqual(l2["Player"]["from"], "Assets/Sprites/player.png")
