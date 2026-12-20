"""Unreal Engine project adapter (V5 §17): *.uproject + Config/*.ini + Source/**/*.Build.cs + C++ gameplay classes.

Reads (never executes) an Unreal project folder:
  <Name>.uproject             JSON: engine association, modules, plugins
  Config/*.ini                Unreal's ini dialect (+/-/./! prefixes, repeated keys, struct values); legacy input
                              Axis/Action mappings and GameMapsSettings are used
  Source/**/*.Build.cs        module dependency names (regex over the C# file; never compiled or run)
  Source/**/*.h, *.cpp        gameplay classes -> report/cppfront.py (clang AST -> UIR dyn-1 -> Luau)
  Content/**/*.uasset/.umap   binary packages: detected (package tag checked) and reported `not-converted`; their
                              format is undocumented and needs the Unreal Editor, so they are never parsed
Blueprints live inside .uasset files: unsupported, diagnosed.

C++ path: a line-preserving pre-pass removes the reflection macros (UCLASS/USTRUCT/UENUM/UPROPERTY/UFUNCTION/UMETA/
GENERATED_BODY, <MODULE>_API), engine #includes and the pointer-based SetupPlayerInputComponent (its BindAxis/BindAction
calls are read first), rewrites `Super::` to the declared base class and concatenates headers + sources after a stub of
the engine subset (UE_STUB: AActor/APawn, FVector (double, UE5), FMath). A generated driver spawns the actors listed in
report.game.json (levels are binary), routes the 3-int input through the ini mappings and calls BeginPlay/Tick.
The SAME combined translation unit is the clang++ reference and the cppfront input: equivalence verifies the
transformation, not Unreal's engine behaviour. See docs/adapters/unreal.md."""
import json, re
from pathlib import Path
from . import uir

PACKAGE_TAG = b"\xc1\x83\x2a\x9e"  # 0x9E2A83C1 little-endian: first 4 bytes of every Unreal package
STUB_INCLUDES = {"CoreMinimal.h", "GameFramework/Actor.h", "GameFramework/Pawn.h", "Components/InputComponent.h",
                 "Math/UnrealMathUtility.h", "Math/Vector.h", "Engine/Engine.h"}
MACROS = ("UCLASS", "USTRUCT", "UENUM", "UPROPERTY", "UFUNCTION", "UMETA", "UPARAM", "GENERATED_BODY", "GENERATED_UCLASS_BODY",
          "GENERATED_USTRUCT_BODY")
UNSUPPORTED_API = {
    "UE_LOG": "logging macros", "TEXT": "TEXT()/FString (strings are outside the C++ subset)", "FString": "FString",
    "FName": "FName", "FText": "FText", "TArray": "TArray (use a fixed C array)", "TMap": "TMap", "TSet": "TSet",
    "CreateDefaultSubobject": "components created through the UObject system", "GetWorld": "UWorld access",
    "SpawnActor": "runtime spawning", "Cast": "UObject casts", "NewObject": "UObject allocation",
    "UStaticMeshComponent": "mesh components (pointers to UObjects)", "USceneComponent": "scene components",
    "UCameraComponent": "camera components", "FRotator": "rotations", "FQuat": "rotations", "SetActorRotation": "rotations",
    "AddMovementInput": "movement components", "GetWorldTimerManager": "timers", "FTimerHandle": "timers",
    "OnComponentBeginOverlap": "overlap events (delegates)", "UGameplayStatics": "gameplay statics",
    "DrawDebugLine": "debug drawing", "IsValid": "UObject validity", "FMath::RandRange": "random numbers (write an own PRNG)",
}
VECTOR_CONSTANTS = {"ZeroVector": "FVector(0.0, 0.0, 0.0)", "OneVector": "FVector(1.0, 1.0, 1.0)", "UpVector": "FVector(0.0, 0.0, 1.0)",
                    "ForwardVector": "FVector(1.0, 0.0, 0.0)", "RightVector": "FVector(0.0, 1.0, 0.0)"}
LEFT_KEYS = {"A", "Left", "Gamepad_DPad_Left", "Gamepad_LeftStick_Left"}
RIGHT_KEYS = {"D", "Right", "Gamepad_DPad_Right", "Gamepad_LeftStick_Right"}
ACTION_KEYS = {"SpaceBar", "W", "Up", "Gamepad_FaceButton_Bottom", "Enter"}

UE_STUB = r"""// ---- RePort Unreal stub (engine subset; semantics are RePort's, see docs/adapters/unreal.md)
#include <cmath>
typedef int int32; typedef unsigned int uint32; typedef unsigned char uint8; typedef short int16; typedef unsigned short uint16;
constexpr float PI = 3.1415926535897932f;
constexpr float UE_PI = 3.1415926535897932f;
constexpr float SMALL_NUMBER = 1.e-8f;
struct FVector {
    double X; double Y; double Z;
    FVector() : X(0.0), Y(0.0), Z(0.0) {}
    FVector(double InX, double InY, double InZ) : X(InX), Y(InY), Z(InZ) {}
    FVector operator+(const FVector& V) const { return FVector(X + V.X, Y + V.Y, Z + V.Z); }
    FVector operator-(const FVector& V) const { return FVector(X - V.X, Y - V.Y, Z - V.Z); }
    FVector operator-() const { return FVector(-X, -Y, -Z); }
    FVector operator*(double Scale) const { return FVector(X * Scale, Y * Scale, Z * Scale); }
    FVector operator/(double Scale) const { return FVector(X / Scale, Y / Scale, Z / Scale); }
    void operator+=(const FVector& V) { X += V.X; Y += V.Y; Z += V.Z; }
    void operator-=(const FVector& V) { X -= V.X; Y -= V.Y; Z -= V.Z; }
    void operator*=(double Scale) { X *= Scale; Y *= Scale; Z *= Scale; }
    double Size() const { return std::sqrt(X * X + Y * Y + Z * Z); }
    double SizeSquared() const { return X * X + Y * Y + Z * Z; }
    double Size2D() const { return std::sqrt(X * X + Y * Y); }
    static double Dist(const FVector& A, const FVector& B) { return (A - B).Size(); }
    static double DistSquared(const FVector& A, const FVector& B) { return (A - B).SizeSquared(); }
    static double DotProduct(const FVector& A, const FVector& B) { return A.X * B.X + A.Y * B.Y + A.Z * B.Z; }
};
struct FMath {
    static float Clamp(float V, float Lo, float Hi) { return V < Lo ? Lo : (V < Hi ? V : Hi); }
    static double Clamp(double V, double Lo, double Hi) { return V < Lo ? Lo : (V < Hi ? V : Hi); }
    static int32 Clamp(int32 V, int32 Lo, int32 Hi) { return V < Lo ? Lo : (V < Hi ? V : Hi); }
    static float Max(float A, float B) { return A >= B ? A : B; }
    static double Max(double A, double B) { return A >= B ? A : B; }
    static int32 Max(int32 A, int32 B) { return A >= B ? A : B; }
    static float Min(float A, float B) { return A <= B ? A : B; }
    static double Min(double A, double B) { return A <= B ? A : B; }
    static int32 Min(int32 A, int32 B) { return A <= B ? A : B; }
    static float Abs(float A) { return std::fabs(A); }
    static double Abs(double A) { return std::fabs(A); }
    static int32 Abs(int32 A) { return A >= 0 ? A : -A; }
    static float Sin(float A) { return (float)std::sin((double)A); }
    static double Sin(double A) { return std::sin(A); }
    static float Cos(float A) { return (float)std::cos((double)A); }
    static double Cos(double A) { return std::cos(A); }
    static float Sqrt(float A) { return std::sqrt(A); }
    static double Sqrt(double A) { return std::sqrt(A); }
    static float Lerp(float A, float B, float Alpha) { return A + Alpha * (B - A); }
    static double Lerp(double A, double B, double Alpha) { return A + Alpha * (B - A); }
    static int32 FloorToInt(float F) { return (int32)std::floor(F); }
    static int32 RoundToInt(float F) { return (int32)std::floor(F + 0.5f); }
    static bool IsNearlyZero(float V) { return std::fabs(V) <= SMALL_NUMBER; }
};
struct FActorTickFunction { bool bCanEverTick; FActorTickFunction() : bCanEverTick(false) {} };
class AActor {
public:
    FActorTickFunction PrimaryActorTick;
    AActor() {}
    virtual ~AActor() = default;
    virtual void BeginPlay() {}
    virtual void Tick(float DeltaSeconds) {}
    FVector GetActorLocation() const { return RootLocation; }
    bool SetActorLocation(const FVector& NewLocation) { RootLocation = NewLocation; return true; }
    void AddActorWorldOffset(const FVector& DeltaLocation) { RootLocation = RootLocation + DeltaLocation; }
private:
    FVector RootLocation;
};
class APawn : public AActor {
public:
    APawn() {}
};
"""


# ---------------------------------------------------------------- project files
def parse_ini(text: str) -> list[tuple]:
    """Unreal ini -> [(section, key, op, value)]; op is '' or one of + - . ! (array add/remove/add-dup/clear)."""
    out, sec = [], ""
    for raw in text.splitlines():
        l = raw.strip()
        if not l or l[0] in ";#": continue
        if l.startswith("[") and l.endswith("]"): sec = l[1:-1]; continue
        m = re.match(r"^([+\-.!]?)([^=]+?)=(.*)$", l)
        if m: out.append((sec, m[2].strip(), m[1], m[3].strip()))
    return out


def ini_struct(v: str) -> dict:
    """`(ActionName="Jump",Key=SpaceBar)` -> {"ActionName": "Jump", "Key": "SpaceBar"}."""
    return {k: s.strip('"') for k, s in re.findall(r'(\w+)=("[^"]*"|[^,)]*)', v)}


def build_deps(text: str) -> list[str]:
    deps = []
    for m in re.finditer(r"(Public|Private)DependencyModuleNames\.(?:AddRange|Add)\s*\((.*?)\)\s*;", text, re.S):
        deps += [x for x in re.findall(r'"([^"]+)"', m[2]) if x not in deps]
    return deps


def binary_asset(p: Path) -> dict:
    head = p.read_bytes()[:4]
    real = head == PACKAGE_TAG
    return {"file": p.as_posix(), "kind": "level" if p.suffix.lower() == ".umap" else "package",
            "package_tag": real, "status": "not-converted",
            "reason": ("Unreal binary package: the format is undocumented and version-specific and needs the Unreal Editor "
                       "(export through the editor, e.g. FBX/glTF/USD, is the supported route); not parsed" if real else
                       "no Unreal package tag (0x9E2A83C1): not a valid .uasset/.umap; not parsed"),
            "blueprint_suspect": p.stem.startswith(("BP_", "WBP_", "ABP_"))}


def inspect_project(project: Path) -> dict:
    """Summary of an Unreal project folder without compiling anything."""
    project = Path(project); diags = []
    ups = sorted(project.glob("*.uproject"))
    if len(ups) != 1:
        return {"engine": "unreal", "diagnostics": [{"level": "error", "file": "", "line": 0, "msg": f"expected one *.uproject, found {len(ups)}"}]}
    up = json.loads(ups[0].read_text(encoding="utf-8-sig"))
    ini = {}
    for f in sorted((project / "Config").glob("*.ini")):
        ini[f.name] = parse_ini(f.read_text(encoding="utf-8-sig", errors="replace"))
    modules = {}
    for f in sorted((project / "Source").rglob("*.Build.cs")):
        modules[f.name[:-len(".Build.cs")]] = {"file": f.relative_to(project).as_posix(), "deps": build_deps(f.read_text(encoding="utf-8-sig"))}
    for m in up.get("Modules", []):
        if m.get("Name") not in modules:
            diags.append({"level": "warning", "file": ups[0].name, "line": 0, "msg": f"module {m.get('Name')} has no Source/**/{m.get('Name')}.Build.cs"})
    for p in up.get("Plugins", []):
        if p.get("Enabled"):
            diags.append({"level": "warning", "file": ups[0].name, "line": 0, "msg": f"plugin {p.get('Name')}: plugins are not transformed (needs a specific adaptation)"})
    bins = [binary_asset(p) for p in sorted(project.rglob("*")) if p.suffix.lower() in (".uasset", ".umap") and p.is_file()]
    for b in bins:
        b["file"] = Path(b["file"]).relative_to(project.as_posix()).as_posix()
        diags.append({"level": "warning", "file": b["file"], "line": 0, "msg": f"not converted: {b['reason']}"})
        if b["blueprint_suspect"]:
            diags.append({"level": "error", "file": b["file"], "line": 0, "msg": "looks like a Blueprint (BP_/WBP_/ABP_ prefix): Blueprints are not supported (no public format; only C++ gameplay code is transformed)"})
    axes, actions = {}, {}
    for sec, k, op, v in [x for f in ini.values() for x in f]:
        if k == "AxisMappings": s = ini_struct(v); axes.setdefault(s.get("AxisName"), []).append((s.get("Key"), float(s.get("Scale", 1))))
        if k == "ActionMappings": s = ini_struct(v); actions.setdefault(s.get("ActionName"), []).append(s.get("Key"))
    if any(k == "DefaultPlayerInputClass" and "EnhancedInput" in v for f in ini.values() for _, k, _, v in f):
        diags.append({"level": "warning", "file": "Config/DefaultInput.ini", "line": 0, "msg": "Enhanced Input assets live in .uasset files: only legacy Axis/Action mappings are read"})
    maps = {k: v for f in ini.values() for sec, k, _, v in f if sec.endswith("GameMapsSettings")}
    deps = {d for m in modules.values() for d in m["deps"]}
    dim = "2d" if "Paper2D" in deps or any(p.get("Name") == "Paper2D" and p.get("Enabled") for p in up.get("Plugins", [])) else "3d"
    return {"engine": "unreal", "uproject": ups[0].name, "engine_association": up.get("EngineAssociation"),
            "modules": modules, "uproject_modules": up.get("Modules", []), "plugins": up.get("Plugins", []),
            "ini_files": sorted(ini), "game_maps": maps, "axis_mappings": axes, "action_mappings": actions,
            "binary_assets": bins, "dimensionality": dim, "dimensionality_evidence": "Paper2D dependency/plugin" if dim == "2d" else
            "Unreal renders 3D; no Paper2D dependency or plugin",
            "sources": sorted(p.relative_to(project).as_posix() for p in (project / "Source").rglob("*") if p.suffix in (".h", ".cpp")),
            "diagnostics": diags}


# ---------------------------------------------------------------- C++ pre-pass + driver
def _blank(s: str, a: int, b: int) -> str:
    """Replace s[a:b] with spaces, keeping newlines (line numbers stay valid)."""
    return s[:a] + re.sub(r"[^\n]", " ", s[a:b]) + s[b:]


def _balanced(s: str, i: int, open_="(", close=")") -> int:
    """Index after the bracket that closes s[i] (== open_)."""
    depth = 0
    for j in range(i, len(s)):
        if s[j] == open_: depth += 1
        elif s[j] == close:
            depth -= 1
            if depth == 0: return j + 1
    raise ValueError("unbalanced brackets")


class Adapter:
    def __init__(self, project: Path, cfg: dict, overrides: dict | None = None):
        self.project, self.cfg, self.overrides = Path(project), cfg, overrides or {}
        self.info = inspect_project(self.project)
        self.diags = list(self.info["diagnostics"])
        self.bindings = []  # (class, kind, name, method, event)

    def err(self, f, l, m): self.diags.append({"level": "error", "file": f, "line": l, "msg": m})

    def text(self, rel): return self.overrides.get(rel) or (self.project / rel).read_text(encoding="utf-8-sig")

    def prepass(self, rel: str, s: str, headers: set) -> str:
        s = s.replace("\r\n", "\n")
        for m in list(re.finditer(r"^[ \t]*#[ \t]*(include[ \t]*[\"<]([^\">]+)[\">]|pragma[ \t]+once)[^\n]*", s, re.M)):
            inc = m[2]
            if inc is None or inc in STUB_INCLUDES or inc.endswith(".generated.h") or Path(inc).name in headers:
                s = _blank(s, m.start(), m.end())
            elif m[1].startswith("include") and '"' in m[1]:
                self.err(rel, s.count("\n", 0, m.start()) + 1, f"#include \"{inc}\": not a project header and not in the Unreal stub ({', '.join(sorted(STUB_INCLUDES))})")
        for name in MACROS:
            for m in reversed(list(re.finditer(rf"\b{name}\s*\(", s))):
                s = _blank(s, m.start(), _balanced(s, m.end() - 1))
        s = re.sub(r"\b[A-Z][A-Z0-9_]*_API\b", lambda m: " " * len(m[0]), s)
        # SetupPlayerInputComponent takes a UInputComponent*: read its bindings, then drop it (decl and definition)
        for m in reversed(list(re.finditer(r"^[^\n;{}]*\bSetupPlayerInputComponent\s*\(", s, re.M))):
            close = _balanced(s, m.end() - 1)
            rest = s[close:]
            k = re.match(r"[^;{]*", rest).end()
            if close + k < len(s) and s[close + k] == "{":
                end = _balanced(s, close + k, "{", "}")
                body = s[close + k:end]
                owner = re.search(r"(\w+)\s*::\s*SetupPlayerInputComponent", m[0])
                cls = owner[1] if owner else self.class_at(s, m.start())
                for b in re.finditer(r"BindAxis\s*\(\s*(?:TEXT\s*\()?\s*\"(\w+)\"\s*\)?\s*,\s*this\s*,\s*&\s*\w+::(\w+)\s*\)", body):
                    self.bindings.append((cls, "axis", b[1], b[2], None))
                for b in re.finditer(r"BindAction\s*\(\s*(?:TEXT\s*\()?\s*\"(\w+)\"\s*\)?\s*,\s*(IE_Pressed|IE_Released)\s*,\s*this\s*,\s*&\s*\w+::(\w+)\s*\)", body):
                    self.bindings.append((cls, "action", b[1], b[3], b[2]))
                for b in re.finditer(r"\bBind(\w+)\s*\(", body):
                    if b[1] not in ("Axis", "Action"):
                        self.diags.append({"level": "warning", "file": rel, "line": s.count("\n", 0, close + k + b.start()) + 1,
                                           "msg": f"Bind{b[1]}: only BindAxis/BindAction with member functions are routed"})
                s = _blank(s, m.start(), end)
            else:
                s = _blank(s, m.start(), close + k + 1)
        # shortcut: cppfront initializes static class-typed members before the class's constructors exist, so the
        # constant vectors are spelled as constructor calls; upgrade when cppfront orders static member init.
        for k, v in VECTOR_CONSTANTS.items(): s = re.sub(rf"\bFVector\s*::\s*{k}\b", v, s)
        # Super:: is a typedef made by GENERATED_BODY: use the declared base of the enclosing class
        for m in reversed(list(re.finditer(r"\bSuper\s*::", s))):
            cls = self.class_at(s, m.start())
            base = self.bases.get(cls)
            if not base: self.err(rel, s.count("\n", 0, m.start()) + 1, f"Super:: outside a class with a known base ({cls})"); continue
            s = s[:m.start()] + base + "::" + s[m.end():]
        return s

    def class_at(self, s, pos):
        """Class owning the code at pos: the last `X::member(` definition or `class X` declaration before it."""
        best, at = None, -1
        for m in re.finditer(r"^[\w:<>&*\s~]*?\b(\w+)\s*::\s*~?\w+\s*\(", s[:pos], re.M):
            if m.start() > at: best, at = m[1], m.start()
        for m in re.finditer(r"\b(?:class|struct)\s+(\w+)\s*[:{]", s[:pos]):
            if m.start() > at: best, at = m[1], m.start()
        return best

    def hint(self, f, line):
        src = self.raw.get(f)
        if not src or line < 1: return ""
        text = src.split("\n")[line - 1] if line - 1 < len(src.split("\n")) else ""
        hits = [f"`{k}`: {v}" for k, v in UNSUPPORTED_API.items() if re.search(rf"\b{re.escape(k)}\b", text)]
        return (" -- Unreal API outside the adapter subset (docs/adapters/unreal.md): " + "; ".join(hits)) if hits else ""

    def combine(self):
        srcs = self.info.get("sources", [])
        hs = [p for p in srcs if p.endswith(".h")]; cpps = [p for p in srcs if p.endswith(".cpp")]
        self.raw = {p: self.text(p).replace("\r\n", "\n") for p in srcs}
        self.bases = {}
        for t in self.raw.values():
            for m in re.finditer(r"\b(?:class|struct)\s+(?:[A-Z][A-Z0-9_]*_API\s+)?(\w+)\s*(?:final\s*)?:\s*public\s+(\w+)", t):
                self.bases[m[1]] = m[2]
        names = {Path(p).name for p in hs}
        parts, spans, line = [UE_STUB], [], UE_STUB.count("\n") + 1
        spans.append((1, "<Unreal stub>"))
        for p in hs + cpps:  # headers first: the translation unit needs declarations before definitions
            body = self.prepass(p, self.raw[p], names)
            spans.append((line, p)); parts.append(body if body.endswith("\n") else body + "\n"); line += parts[-1].count("\n")
        return parts, spans, line

    @staticmethod
    def where(spans, line):
        for start, path in reversed(spans):
            if line >= start: return path, line - start + 1
        return "<stub>", line

    def driver(self):
        axes, actions = self.info["axis_mappings"], self.info["action_mappings"]
        L = ["// ---- RePort scene driver (actors from report.game.json: .umap levels are binary)"]
        actors = self.cfg["actors"]
        for i, a in enumerate(actors): L.append(f"{a['class']} actor{i};")
        L += ["bool booted = false;", "int prevAction = 0;", "static void Boot() {", "    booted = true;"]
        for i, a in enumerate(actors):
            x, y, z = (float(v) for v in a.get("location", (0, 0, 0)))
            L.append(f"    actor{i}.SetActorLocation(FVector({x!r}, {y!r}, {z!r}));")
        for i, _ in enumerate(actors): L.append(f"    actor{i}.BeginPlay();")
        L += ["}", "void Step(int left, int right, int action) {", "    if (!booted) Boot();"]
        pawn = next((i for i, a in enumerate(actors) if a.get("possessed")), None)
        for cls, kind, name, method, ev in self.bindings:
            if pawn is None or actors[pawn]["class"] != cls: continue
            if kind == "axis":
                terms = []
                for key, scale in axes.get(name, []):
                    v = "left" if key in LEFT_KEYS else "right" if key in RIGHT_KEYS else "action" if key in ACTION_KEYS else None
                    if v: terms.append(f"({scale!r}f * (float)({v} != 0))")
                    else: self.diags.append({"level": "warning", "file": "Config/DefaultInput.ini", "line": 0, "msg": f"axis {name}: key {key} is not routed from the 3-int input"})
                if not terms: self.diags.append({"level": "warning", "file": "Config/DefaultInput.ini", "line": 0, "msg": f"axis {name}: no mapping in Config/*.ini (bound value stays 0)"})
                L.append(f"    actor{pawn}.{method}({' + '.join(terms) or '0.0f'});")
            else:
                keys = actions.get(name, [])
                if not any(k in ACTION_KEYS for k in keys):
                    self.diags.append({"level": "warning", "file": "Config/DefaultInput.ini", "line": 0, "msg": f"action {name}: no key routed from input[2] ({keys})"}); continue
                cond = "action != 0 && prevAction == 0" if ev == "IE_Pressed" else "action == 0 && prevAction != 0"
                L.append(f"    if ({cond}) actor{pawn}.{method}();")
        L.append("    prevAction = action;")
        for i, _ in enumerate(actors): L.append(f"    if (actor{i}.PrimaryActorTick.bCanEverTick) actor{i}.Tick(1.0f / 60.0f);")
        L.append("}")
        names = {a.get("name", a["class"]): i for i, a in enumerate(actors)}
        for k, path in self.cfg["trace"]["probes"].items():
            head, _, rest = path.partition(".")
            if head not in names: self.err("report.game.json", 0, f"probe {k}: no actor named {head}"); rest = None
            expr = "0.0" if rest is None else f"actor{names[head]}." + re.sub(r"^location\.([xyz])$", lambda m: f"GetActorLocation().{m[1].upper()}", rest)
            L.append(f"double Probe_{k}() {{ if (!booted) Boot(); return (double)({expr}); }}")
        # read-only actor locations for the Roblox host (index = order in report.game.json actors); not used by traces
        L.append(f"int ActorCount() {{ return {len(actors)}; }}")
        for ax in "XYZ":
            L.append(f"double Actor{ax}(int i) {{ if (!booted) Boot(); " + "".join(f"if (i == {i}) return (double)(actor{i}.GetActorLocation().{ax}); " for i in range(len(actors))) + "return 0.0; }")
        # read-only host getters from report.game.json "host_getters": {"Name": "Actor.expr(i)"}; i is the index argument
        for name, path in self.cfg.get("host_getters", {}).items():
            head, _, rest = path.partition(".")
            if head not in names or not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.err("report.game.json", 0, f"host getter {name}: bad name or no actor named {head}"); continue
            L.append(f"double {name}(int i) {{ if (!booted) Boot(); return (double)(actor{names[head]}.{rest}); }}")
        return "\n".join(L) + "\n"

    def build(self):
        from . import cppfront
        out = {"diagnostics": self.diags, "code": None, "doc": None}
        if "sources" not in self.info: return out
        parts, spans, line = self.combine()
        spans.append((line, "<scene driver>"))
        src = "".join(parts) + self.driver()
        out["src"] = src
        if getattr(self, "ref_only", False): return out  # the clang++ reference needs only the combined source
        if any(d["level"] == "error" for d in self.diags): return out
        code, doc, d = cppfront.compile_cpp(src, self.cfg.get("module", "UnrealPort"))
        for x in d:
            f, l = self.where(spans, x.get("line", 0)) if x.get("line") else ("", 0)
            self.diags.append({**x, "file": f, "line": l, "msg": x["msg"] + self.hint(f, l)})
        if code is None: return out
        doc["source"].update({"engine": "unreal", "uproject": self.info["uproject"], "engine_association": self.info["engine_association"],
                              "modules": self.info["modules"], "binary_assets": self.info["binary_assets"], "game_maps": self.info["game_maps"]})
        root = "spawn-list"
        doc["scene"]["scenes"].append({"id": root, "dimensionality": self.info["dimensionality"], "root": root,
                                       "coordinates": "Unreal: left-handed, Z up, 1 unit = 1 cm (converted by the runtime host, not here)",
                                       "note": "levels (.umap) are binary and not read; nodes are the actors listed in report.game.json"})
        doc["scene"]["nodes"].append({"id": root, "kind": "scene-root"})
        for i, a in enumerate(self.cfg["actors"]):
            nid = f"actor:{a.get('name', a['class'])}"
            doc["scene"]["nodes"].append({"id": nid, "kind": "actor", "parent": root,
                                          "transform": {"position": [float(v) for v in a.get("location", (0, 0, 0))], "space": "world"},
                                          "props": {"class": a["class"], "possessed": bool(a.get("possessed"))}})
            doc["gameplay"]["entities"].append({"id": nid, "name": a.get("name", a["class"]), "components": []})
        for name, ms in self.info["axis_mappings"].items():
            doc["gameplay"]["controls"].append({"id": f"axis:{name}", "action": "axis", "bindings": [f"{k}*{s}" for k, s in ms]})
        for name, ks in self.info["action_mappings"].items():
            doc["gameplay"]["controls"].append({"id": f"action:{name}", "action": "button", "bindings": list(ks)})
        for b in self.info["binary_assets"]:
            if b["kind"] == "level":
                doc["assets"]["items"].append({"id": f"umap:{b['file']}", "kind": "level", "file": b["file"], "source": {"package_tag": b["package_tag"]},
                                               "status": "not-converted", "props": {"reason": b["reason"]}})
        tr = self.cfg["trace"]
        doc["behavior"]["traces"].append({"id": "spawn-list", "inputs": tr["inputs"], "fields": fields(self.cfg), "step": "Step"})
        doc["behavior"]["simulation"] = {"fps": 60, "deterministic": True, "number_model": "C++ float/double/int32 (cppfront); Tick(1/60)"}
        doc["diagnostics"] = self.diags
        errs = uir.validate(doc)
        if errs: raise AssertionError("invalid UIR: " + "; ".join(errs[:5]))
        out.update(code=code, doc=doc)
        return out


def fields(cfg): return {k: f"Probe_{k}" for k in cfg["trace"]["probes"]}


def build(project: Path, cfg: dict, overrides: dict | None = None) -> dict:
    """{"code": Luau | None, "doc": UIR v3 | None, "src": combined C++ translation unit, "diagnostics"}."""
    return Adapter(project, cfg, overrides).build()


def trace_spec(cfg, inputs=None):
    return {"inputs": inputs if inputs is not None else cfg["trace"]["inputs"], "fields": fields(cfg), "step": "Step"}


def reference_trace(project: Path, cfg: dict, inputs=None, built=None):
    """clang++ builds the combined translation unit (real libc++, UB traps) and runs it. Executes user code."""
    import tempfile
    from . import equivalence
    if built is None:
        a = Adapter(project, cfg); a.ref_only = True; built = a.build()
    b = built
    if "src" not in b: raise RuntimeError("project does not build")
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "unreal_ref.cpp"; f.write_text(b["src"], encoding="utf-8")
        return equivalence.run_cpp_trace(f, trace_spec(cfg, inputs))


def port_trace(code: str, cfg: dict, inputs=None):
    import tempfile
    from . import cli, equivalence
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "unreal_port.luau"; f.write_text(code, encoding="utf-8")
        return equivalence.run_luau_trace(f, cli.luau_trace_harness(trace_spec(cfg, inputs)), timeout=300)
