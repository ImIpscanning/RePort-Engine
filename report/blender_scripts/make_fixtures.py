"""Runs INSIDE Blender: blender --background --factory-startup --python make_fixtures.py -- <out_dir>
Creates original CC0 test models for the Blender pipeline. Non-uniform sizes catch axis swaps."""
import sys, os, math
import bpy

out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def box(name, size, loc=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if parent:
        o.parent = parent
    return o


def export_glb(name):
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, name + ".glb"), export_format="GLB")


# 1 static model (1 x 2 x 3 m) + OBJ copy
reset(); box("Crate", (1, 2, 3))
export_glb("static_crate")
bpy.ops.wm.obj_export(filepath=os.path.join(out, "static_crate.obj"))

# 2 multi-object scene with hierarchy
reset()
base = box("Base", (4, 4, 0.5))
box("Pillar_L", (0.5, 0.5, 3), (-1.5, 0, 1.75), base)
roof = box("Roof", (4, 4, 0.5), (0, 0, 3.5), base)
box("Chimney", (0.5, 0.5, 1), (1, 1, 4.25), roof)
export_glb("scene_house")

# 3 textured material (generated 16x16 checker image, packed)
reset(); o = box("Sign", (2, 0.2, 1))
img = bpy.data.images.new("checker", 16, 16)
img.pixels = [c for y in range(16) for x in range(16)
              for c in ((1, 0.2, 0.2, 1) if (x // 4 + y // 4) % 2 else (1, 1, 1, 1))]
img.filepath_raw = os.path.join(out, "checker.png"); img.file_format = "PNG"; img.save()
mat = bpy.data.materials.new("SignMat")
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.8
o.data.materials.append(mat)
export_glb("textured_sign")

# 4+5 rig + animation: 2-bone arm skinning a box, bone rotation keyed over 24 frames
reset()
bpy.ops.object.armature_add(location=(0, 0, 0))
arm = bpy.context.active_object; arm.name = "Rig"
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones; b1 = eb[0]; b1.name = "Upper"; b1.head = (0, 0, 0); b1.tail = (0, 0, 1)
b2 = eb.new("Lower"); b2.head = (0, 0, 1); b2.tail = (0, 0, 2); b2.parent = b1
bpy.ops.object.mode_set(mode="OBJECT")
limb = box("Limb", (0.3, 0.3, 2), (0, 0, 1))
bpy.ops.object.select_all(action="DESELECT"); limb.select_set(True); arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
arm.animation_data_create()
pb = arm.pose.bones["Lower"]; pb.rotation_mode = "XYZ"
for f, ang in ((1, 0), (12, 60), (24, 0)):
    pb.rotation_euler = (math.radians(ang), 0, 0); pb.keyframe_insert("rotation_euler", frame=f)
arm.animation_data.action.name = "Wave"
bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 24
export_glb("rigged_arm")

# 6 visual mesh + collision proxy (name suffix _COL is the documented convention)
reset(); box("Rock", (2, 1.5, 1)); box("Rock_COL", (2.2, 1.7, 1.1))
export_glb("collision_rock")
print("FIXTURES_OK")
