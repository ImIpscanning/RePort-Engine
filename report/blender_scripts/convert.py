"""Runs INSIDE Blender: blender --background --factory-startup --python convert.py -- <mode> <in> <out_dir> <json_args>
mode=convert : import model, report, save editable .blend, export Roblox FBX
mode=inspect : import model and report only (used to re-check our own FBX output)
Documented transform: Blender Z-up metres -> FBX Y-up (-Z forward) scaled by `scale` (studs per metre)."""
import sys, os, json
import bpy

ROBLOX_MAX_TRIS = 20000  # per MeshPart, Roblox import limit (see docs/UPSTREAM_RESEARCH.md)

argv = sys.argv[sys.argv.index("--") + 1:]
mode, src, out_dir = argv[0], argv[1], argv[2]
opts = json.loads(argv[3]) if len(argv) > 3 else {}
scale = float(opts.get("scale", 1.0))
bpy.ops.wm.read_factory_settings(use_empty=True)

ext = os.path.splitext(src)[1].lower()
importers = {".glb": lambda: bpy.ops.import_scene.gltf(filepath=src), ".gltf": lambda: bpy.ops.import_scene.gltf(filepath=src),
             ".fbx": lambda: bpy.ops.import_scene.fbx(filepath=src), ".obj": lambda: bpy.ops.wm.obj_import(filepath=src),
             ".blend": lambda: bpy.ops.wm.open_mainfile(filepath=src)}
if ext not in importers:
    print("REPORT_JSON" + json.dumps({"error": f"unsupported format {ext}"})); sys.exit(0)
importers[ext]()


def r(v): return round(v, 4)


def world_bbox(objs):
    pts = [o.matrix_world @ __import__("mathutils").Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts: return None
    lo = [min(p[i] for p in pts) for i in range(3)]; hi = [max(p[i] for p in pts) for i in range(3)]
    return {"min": [r(x) for x in lo], "max": [r(x) for x in hi], "size": [r(hi[i] - lo[i]) for i in range(3)]}


report = {"source": os.path.basename(src), "format": ext, "objects": [], "materials": [], "armatures": [],
          "actions": [], "warnings": [], "incompatible": []}
meshes = []
# importer helper objects (glTF bone display shapes) are not part of the asset
helpers = {pb.custom_shape.name for o in bpy.context.scene.objects if o.type == "ARMATURE"
           for pb in o.pose.bones if pb.custom_shape}
helpers |= {o.name for o in bpy.context.scene.objects if any(c.name == "glTF_not_exported" for c in o.users_collection)}
report["ignored_helpers"] = sorted(helpers)
for o in bpy.context.scene.objects:
    if o.name in helpers:
        continue
    e = {"name": o.name, "type": o.type, "parent": o.parent.name if o.parent else None}
    if o.type == "MESH":
        m = o.data; tris = sum(len(p.vertices) - 2 for p in m.polygons)
        e.update(verts=len(m.vertices), tris=tris, uv_layers=len(m.uv_layers),
                 materials=[s.material.name for s in o.material_slots if s.material],
                 collision=o.name.upper().endswith("_COL") or o.name.upper().startswith("UCX_"),
                 skinned=any(md.type == "ARMATURE" for md in o.modifiers))
        meshes.append(o)
        if tris > ROBLOX_MAX_TRIS:
            report["incompatible"].append(f"{o.name}: {tris} triangles > Roblox limit {ROBLOX_MAX_TRIS} (needs decimation/split)")
    if o.type == "ARMATURE":
        report["armatures"].append({"name": o.name, "bones": [{"name": b.name, "parent": b.parent.name if b.parent else None}
                                                               for b in o.data.bones]})
    report["objects"].append(e)
for mat in bpy.data.materials:
    if not mat.users: continue
    info = {"name": mat.name, "textures": []}
    if mat.node_tree:
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bc = n.inputs["Base Color"]
                info["base_color"] = [r(c) for c in bc.default_value[:3]]
                info["roughness"] = r(n.inputs["Roughness"].default_value)
                info["base_color_textured"] = bc.is_linked
            if n.type == "TEX_IMAGE" and n.image:
                info["textures"].append({"name": n.image.name, "size": list(n.image.size)})
    report["materials"].append(info)
for a in bpy.data.actions:
    fr = a.frame_range
    report["actions"].append({"name": a.name, "frame_start": r(fr[0]), "frame_end": r(fr[1])})
report["bbox"] = world_bbox([m for m in meshes if not m.name.upper().endswith("_COL")])
if not meshes: report["warnings"].append("no mesh objects")

if mode == "convert":
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    blend, fbx = os.path.join(out_dir, stem + ".blend"), os.path.join(out_dir, stem + ".fbx")
    for name in helpers:  # keep importer helpers out of the deliverables
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=blend)  # editable copy in source units
    bpy.ops.export_scene.fbx(filepath=fbx, global_scale=scale, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                             axis_forward="-Z", axis_up="Y", bake_anim=bool(report["actions"]), add_leaf_bones=False,
                             path_mode="COPY", embed_textures=True, mesh_smooth_type="FACE")
    report["outputs"] = {"blend": blend, "fbx": fbx}
    report["transform"] = {"scale": scale, "axis_forward": "-Z", "axis_up": "Y"}
print("REPORT_JSON" + json.dumps(report))
