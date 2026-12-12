"""
Headless Blender 5.3 asset pipeline for ELFNITE.
Sculpts, bevels, smooths, and exports studio-grade stylized .glb assets
into elfnite/assets/ (plus optional contact-sheet verification render).

Usage:
  /Applications/Blender.app/Contents/MacOS/blender --background --python tools/build_elfnite_assets.py
"""
import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "elfnite", "assets")
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, rough=0.55, metal=0.0, emit=None, emit_strength=0.0, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.15
    if emit is not None and emit_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m


def link(obj, parent=None):
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def set_smooth(obj, smooth=True):
    if obj.type != "MESH":
        return
    for p in obj.data.polygons:
        p.use_smooth = smooth


def add_subsurf(obj, levels=2, apply_mod=True):
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    if apply_mod:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    set_smooth(obj, True)
    return obj


def add_bevel(obj, width=0.04, segments=2, apply_mod=True):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)
    if apply_mod:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    set_smooth(obj, True)
    return obj


def mk_mesh(name, bm, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    link(obj, parent)
    set_smooth(obj, smooth)
    return obj


def mk_sphere(name, r=1.0, seg=20, ring=14, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=ring, radius=r)
    return mk_mesh(name, bm, mat, loc, rot, scale, parent, smooth=True)


def mk_box(name, size=(1, 1, 1), mat=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, parent=None, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    obj = mk_mesh(name, bm, mat, loc, rot, (1, 1, 1), parent, smooth=smooth)
    if bevel > 0:
        add_bevel(obj, bevel, 2, apply_mod=True)
    return obj


def mk_cyl(name, r1=0.5, r2=0.5, h=1.0, seg=16, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h)
    return mk_mesh(name, bm, mat, loc, rot, scale, parent, smooth=smooth)


def mk_torus(name, R=0.5, r=0.1, maj=24, min_s=12, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    bm = bmesh.new()
    verts = []
    for i in range(maj):
        a = 2 * math.pi * i / maj
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(min_s):
            b = 2 * math.pi * j / min_s
            cb, sb = math.cos(b), math.sin(b)
            rr = R + r * cb
            ring.append(bm.verts.new((rr * ca, rr * sa, r * sb)))
        verts.append(ring)
    for i in range(maj):
        ni = (i + 1) % maj
        for j in range(min_s):
            nj = (j + 1) % min_s
            bm.faces.new((verts[i][j], verts[ni][j], verts[ni][nj], verts[i][nj]))
    return mk_mesh(name, bm, mat, loc, rot, scale, parent, smooth=True)


def mk_tube_along(name, points, radii, seg=14, mat=None, parent=None, cap_end=True):
    """Create a smooth organic bent tube (ideal for curved elf hats, candy canes, scarves, sleigh runners!)."""
    bm = bmesh.new()
    rings = []
    n = len(points)
    prev_up = Vector((0, 1, 0))
    for i, (pt, rad) in enumerate(zip(points, radii)):
        p = Vector(pt)
        if i == 0:
            tang = (Vector(points[1]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(points[i - 1])).normalized()
        else:
            tang = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()
        side = tang.cross(prev_up)
        if side.length < 1e-4:
            side = tang.cross(Vector((1, 0, 0)))
        side.normalize()
        up = side.cross(tang).normalized()
        prev_up = up
        ring = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            v = p + (side * math.cos(a) + up * math.sin(a)) * rad
            ring.append(bm.verts.new(v))
        rings.append(ring)
    for i in range(n - 1):
        for j in range(seg):
            nj = (j + 1) % seg
            bm.faces.new((rings[i][j], rings[i][nj], rings[i + 1][nj], rings[i + 1][j]))
    if cap_end and radii[0] > 1e-4:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end and radii[-1] > 1e-4:
        bm.faces.new(rings[-1])
    return mk_mesh(name, bm, mat, parent=parent, smooth=True)


def mk_empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    link(e, parent)
    return e


def export_glb(filename):
    path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_normals=True,
        export_texcoords=True,
    )
    kb = os.path.getsize(path) / 1024
    print(f"EXPORTED {filename:22s} ({kb:6.1f} KB)")


# ============================================================================
# 1. STYLIZED PIXAR/FORTNITE ELF-ON-THE-SHELF CHARACTERS (Logan, Ellie, Valarie)
# Blender coords: +Z up, -Y forward (becomes +Z forward in Three.js!)
# Feet rest at Z = 0; total height ~1.95m before per-character scale.
# Named hierarchy for Three.js animation: LegL, LegR, Torso, ArmL, ArmR, Head, WeaponMount
# ============================================================================
def build_elf(filename, hair_col, scale=1.0, floppy=False, bow=False):
    clear_scene()
    m_suit = make_mat("ElfRed", (0.76, 0.045, 0.065), rough=0.46, coat=0.12)
    m_suit_dk = make_mat("ElfRedDk", (0.52, 0.025, 0.04), rough=0.58)
    m_white = make_mat("ElfWhite", (0.96, 0.95, 0.92), rough=0.62)
    m_skin = make_mat("ElfSkin", (0.93, 0.64, 0.50), rough=0.48, coat=0.06)
    m_cheek = make_mat("ElfCheek", (0.88, 0.36, 0.36), rough=0.55)
    m_hair = make_mat("ElfHair", hair_col, rough=0.52, coat=0.18)
    m_sclera = make_mat("EyeWhite", (0.98, 0.98, 1.0), rough=0.12, coat=0.6)
    m_iris = make_mat("EyeBlue", (0.04, 0.34, 0.72), rough=0.08, coat=0.8)
    m_pupil = make_mat("EyePupil", (0.015, 0.015, 0.025), rough=0.05, coat=0.9)
    m_glint = make_mat("EyeGlint", (1, 1, 1), rough=0.0, emit=(1, 1, 1), emit_strength=1.4)
    m_gold = make_mat("ElfGold", (0.94, 0.70, 0.14), rough=0.22, metal=0.85)
    m_belt = make_mat("ElfBelt", (0.09, 0.06, 0.05), rough=0.42)
    m_mouth = make_mat("ElfMouth", (0.58, 0.24, 0.20), rough=0.45)

    root = mk_empty("ElfRoot")
    root.scale = (scale, scale, scale)

    # Legs (hip pivots at Z=0.62)
    for side, name in [(-1, "LegL"), (1, "LegR")]:
        hip = mk_empty(name, loc=(side * 0.145, 0, 0.62), parent=root)
        # Tapered sleek red elf leg
        mk_cyl(f"{name}_Thigh", 0.11, 0.095, 0.34, 16, m_suit, loc=(0, 0, -0.17), parent=hip)
        mk_cyl(f"{name}_Shin", 0.095, 0.082, 0.26, 16, m_suit, loc=(0, 0, -0.43), parent=hip)
        # Cute cuffed red elf boot with curved toe (-Y forward!)
        mk_sphere(f"{name}_Boot", 0.105, 16, 12, m_suit_dk, loc=(0, -0.05, -0.56), scale=(0.95, 1.45, 0.65), parent=hip)
        mk_torus(f"{name}_Cuff", 0.09, 0.032, 16, 10, m_white, loc=(0, 0, -0.48), parent=hip)

    # Torso (tailored tunic + scalloped pointed white Elf-on-the-Shelf collar + belt!)
    torso = mk_empty("Torso", loc=(0, 0, 0.62), parent=root)
    mk_cyl("Pelvis", 0.25, 0.23, 0.16, 18, m_suit, loc=(0, 0, 0.06), scale=(1.05, 0.85, 1.0), parent=torso)
    mk_cyl("Chest", 0.22, 0.26, 0.44, 18, m_suit, loc=(0, 0, 0.34), scale=(1.06, 0.84, 1.0), parent=torso)
    # Subtle holiday tactical belt + gold buckle
    mk_torus("Belt", 0.225, 0.036, 22, 10, m_belt, loc=(0, 0, 0.16), scale=(1.05, 0.86, 1.15), parent=torso)
    mk_box("Buckle", (0.11, 0.04, 0.095), m_gold, loc=(0, -0.225, 0.16), bevel=0.015, parent=torso)
    # Iconic wide scalloped white Elf-on-the-Shelf collar (6 pointed petals radiating around neck!)
    mk_torus("CollarBase", 0.23, 0.068, 22, 12, m_white, loc=(0, 0, 0.56), scale=(1.15, 1.0, 0.72), parent=torso)
    for k in range(6):
        ang = k * math.pi / 3 + math.pi / 6
        px = math.sin(ang) * 0.28
        py = -math.cos(ang) * 0.26
        mk_cyl(f"CollarTip{k}", 0.12, 0.01, 0.25, 8, m_white,
               loc=(px, py, 0.50),
               rot=(math.radians(66) * math.cos(ang), math.radians(66) * math.sin(ang), 0),
               scale=(1.05, 0.42, 1.0), parent=torso)

    # Arms (shoulder pivots at Z=1.12) with puffy white mittens!
    for side, name in [(-1, "ArmL"), (1, "ArmR")]:
        sh = mk_empty(name, loc=(side * 0.265, 0, 1.12), parent=root)
        mk_sphere(f"{name}_ShCap", 0.095, 14, 10, m_suit, loc=(0, 0, 0), parent=sh)
        mk_cyl(f"{name}_Sleeve", 0.088, 0.072, 0.42, 14, m_suit, loc=(0, 0, -0.21), parent=sh)
        mk_torus(f"{name}_Wrist", 0.078, 0.028, 14, 10, m_white, loc=(0, 0, -0.41), parent=sh)
        # Puffy white Elf-on-the-Shelf mitten + thumb!
        mk_sphere(f"{name}_Mitten", 0.105, 16, 12, m_white, loc=(0, -0.02, -0.50), scale=(0.9, 1.08, 1.12), parent=sh)
        mk_sphere(f"{name}_Thumb", 0.048, 10, 8, m_white, loc=(-side * 0.068, -0.05, -0.47), parent=sh)
        if name == "ArmR":
            mk_empty("WeaponMount", loc=(0, -0.10, -0.50), parent=sh)

    # Head (sculpted cute Pixar proportions — pivot at Z=1.22, center at Z=1.48)
    head = mk_empty("Head", loc=(0, 0, 1.22), parent=root)
    mk_cyl("Neck", 0.095, 0.09, 0.12, 14, m_skin, loc=(0, 0, 0.04), parent=head)
    mk_sphere("Cranium", 0.305, 26, 20, m_skin, loc=(0, 0, 0.27), scale=(1.02, 0.96, 1.0), parent=head)
    # Soft chubby lower cheeks & cute tiny nose
    mk_sphere("Nose", 0.042, 12, 10, m_skin, loc=(0, -0.295, 0.245), scale=(1.1, 0.9, 0.85), parent=head)
    for side in (-1, 1):
        # Small rounded Elf ears (NOT huge goblin spikes—matches user's exact reference!)
        mk_sphere(f"Ear{side}", 0.068, 12, 10, m_skin, loc=(side * 0.30, 0.02, 0.25), scale=(0.55, 0.78, 1.0), parent=head)
        # Rosy circular blush cheeks
        mk_sphere(f"Cheek{side}", 0.058, 12, 10, m_cheek, loc=(side * 0.155, -0.248, 0.185), scale=(1.15, 0.32, 0.85), parent=head)
        # Huge glossy bright-blue Elf eyes with catchlight!
        ex = side * 0.108
        mk_sphere(f"Sclera{side}", 0.072, 16, 12, m_sclera, loc=(ex, -0.258, 0.285), scale=(1.0, 0.55, 1.18), parent=head)
        mk_sphere(f"Iris{side}", 0.048, 16, 12, m_iris, loc=(ex, -0.284, 0.282), scale=(1.0, 0.45, 1.15), parent=head)
        mk_sphere(f"Pupil{side}", 0.027, 12, 10, m_pupil, loc=(ex, -0.298, 0.282), scale=(1.0, 0.4, 1.12), parent=head)
        mk_sphere(f"Glint{side}", 0.014, 8, 6, m_glint, loc=(ex - 0.018, -0.306, 0.304), parent=head)
        # Subtle expressive eyebrows
        mk_tube_along(f"Brow{side}",
                      [(ex - 0.048, -0.275, 0.37), (ex, -0.285, 0.388), (ex + 0.048, -0.275, 0.372)],
                      [0.011, 0.014, 0.010], 8, m_hair, parent=head)

    # Soft rose-brown smile (subtle, no heavy lipstick!)
    mk_tube_along("Smile",
                  [(-0.068, -0.274, 0.158), (-0.032, -0.288, 0.142), (0, -0.292, 0.138),
                   (0.032, -0.288, 0.142), (0.068, -0.274, 0.158)],
                  [0.008, 0.011, 0.012, 0.011, 0.008], 8, m_mouth, parent=head)

    # Sculpted dark espresso hair cap + swept bangs!
    mk_sphere("HairCap", 0.318, 24, 18, m_hair, loc=(0, 0.028, 0.30), scale=(1.02, 0.97, 0.96), parent=head)
    # Swoopy foreground bangs framing forehead
    for bx, bz, rotz, scx in [(-0.14, 0.40, 0.35, 0.12), (-0.03, 0.425, 0.1, 0.13), (0.11, 0.405, -0.35, 0.12)]:
        mk_sphere(f"Bang_{bx:.2f}", 1.0, 12, 10, m_hair, loc=(bx, -0.21, bz),
                  rot=(0.25, 0, rotz), scale=(scx, 0.08, 0.085), parent=head)
    if floppy:
        # Ellie's fuller side hair tucks
        for side in (-1, 1):
            mk_sphere(f"SideHair{side}", 0.11, 12, 10, m_hair, loc=(side * 0.25, 0.05, 0.19), scale=(0.8, 1.1, 1.3), parent=head)

    # Thick plush curved white hat brim + iconic curved pointed Red Elf Hat (NO pom-pom!)
    mk_torus("HatBrim", 0.285, 0.082, 26, 14, m_white, loc=(0, 0.03, 0.445),
             rot=(math.radians(-14), 0, 0), scale=(1.04, 1.0, 1.05), parent=head)
    if floppy:
        # Ellie's curved floppy swept-back hat (matches reference!)
        hat_pts = [(0, 0.03, 0.46), (0, 0.12, 0.65), (0.04, 0.28, 0.80), (0.08, 0.48, 0.84), (0.12, 0.65, 0.72), (0.14, 0.74, 0.60)]
        hat_rads = [0.27, 0.22, 0.16, 0.105, 0.052, 0.012]
    else:
        # Logan / Valarie tall gently-curved classic pointed Elf hat (NO pom-pom!)
        hat_pts = [(0, 0.03, 0.46), (0, 0.06, 0.66), (0.02, 0.11, 0.85), (0.04, 0.19, 1.01), (0.06, 0.28, 1.11)]
        hat_rads = [0.275, 0.22, 0.155, 0.082, 0.012]
    mk_tube_along("ElfHat", hat_pts, hat_rads, 20, m_suit, parent=head, cap_end=True)

    if bow:
        # Valarie's sculpted golden satin ribbon bow perched cleanly on the white hat brim!
        mk_sphere("BowKnot", 0.048, 12, 10, m_gold, loc=(0, -0.32, 0.52), parent=head)
        for side in (-1, 1):
            mk_sphere(f"BowLoop{side}", 0.085, 14, 10, m_gold, loc=(side * 0.095, -0.31, 0.53),
                      rot=(0, side * 0.22, -side * 0.15), scale=(1.22, 0.52, 0.75), parent=head)

    export_glb(filename)


# ============================================================================
# 2. SCULPTED PEPPERMINT UMBRELLA GLIDER
# ============================================================================
def build_glider():
    clear_scene()
    m_red = make_mat("UmbRed", (0.82, 0.06, 0.08), rough=0.35, coat=0.25)
    m_wht = make_mat("UmbWhite", (0.98, 0.96, 0.94), rough=0.38, coat=0.2)
    m_gold = make_mat("UmbGold", (0.95, 0.72, 0.16), rough=0.2, metal=0.88)
    root = mk_empty("GliderRoot")

    # 12 ribbed scalloped peppermint canopy wedges!
    segs = 12
    R = 1.85
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        am = (a0 + a1) * 0.5
        bm = bmesh.new()
        top = bm.verts.new((0, 0, 0.72))
        mid0 = bm.verts.new((math.cos(a0) * R * 0.56, math.sin(a0) * R * 0.56, 0.50))
        mid1 = bm.verts.new((math.cos(a1) * R * 0.56, math.sin(a1) * R * 0.56, 0.50))
        out0 = bm.verts.new((math.cos(a0) * R, math.sin(a0) * R, 0.06))
        outm = bm.verts.new((math.cos(am) * R * 0.94, math.sin(am) * R * 0.94, 0.16))
        out1 = bm.verts.new((math.cos(a1) * R, math.sin(a1) * R, 0.06))
        bm.faces.new((top, mid0, mid1))
        bm.faces.new((mid0, out0, outm, mid1))
        bm.faces.new((mid1, outm, out1))
        mk_mesh(f"Panel{i}", bm, m_red if i % 2 == 0 else m_wht, parent=root, smooth=True)
        # Gold rib along seam
        mk_tube_along(f"Rib{i}", [(0, 0, 0.70), (math.cos(a0) * R * 0.56, math.sin(a0) * R * 0.56, 0.49),
                                  (math.cos(a0) * R, math.sin(a0) * R, 0.05)], [0.025, 0.022, 0.018], 6, m_gold, parent=root)

    # Gold finial & curled handle shaft
    mk_cyl("Finial", 0.07, 0.01, 0.24, 12, m_gold, loc=(0, 0, 0.84), parent=root)
    mk_tube_along("Shaft", [(0, 0, 0.72), (0, 0, -0.45), (0, -0.14, -0.62), (0, -0.26, -0.52)],
                  [0.036, 0.036, 0.042, 0.042], 12, m_gold, parent=root)
    # Crossbar grip for elf hands
    mk_cyl("Grip", 0.042, 0.042, 0.78, 12, m_red, loc=(0, 0, -0.42), rot=(0, math.pi / 2, 0), parent=root)
    export_glb("glider.glb")


# ============================================================================
# 3. SCULPTED ENEMY BOTS (Gingerbread Trooper, Frost Bear, Tactical Roomba King)
# ============================================================================
def build_gingerbread():
    clear_scene()
    m_gb = make_mat("GingerCookie", (0.58, 0.26, 0.10), rough=0.72)
    m_ice = make_mat("GingerIcing", (0.98, 0.96, 0.92), rough=0.35, coat=0.2)
    m_gumR = make_mat("GumdropRed", (0.9, 0.08, 0.12), rough=0.22, coat=0.6, emit=(0.8, 0.08, 0.1), emit_strength=0.35)
    m_gumG = make_mat("GumdropGrn", (0.08, 0.76, 0.26), rough=0.22, coat=0.6)
    m_eye = make_mat("GingerEye", (0.95, 0.08, 0.04), rough=0.1, emit=(1.0, 0.12, 0.02), emit_strength=2.2)
    m_bow = make_mat("GingerBow", (0.85, 0.08, 0.12), rough=0.4)

    root = mk_empty("GingerRoot")
    for side, name in [(-1, "LegL"), (1, "LegR")]:
        hip = mk_empty(name, loc=(side * 0.18, 0, 0.56), parent=root)
        mk_sphere(f"{name}_Mesh", 0.135, 16, 12, m_gb, loc=(0, 0, -0.28), scale=(1.0, 0.78, 2.2), parent=hip)
        mk_torus(f"{name}_Icing", 0.115, 0.028, 16, 8, m_ice, loc=(0, 0, -0.44), scale=(1.0, 0.8, 1.0), parent=hip)

    torso = mk_empty("Torso", loc=(0, 0, 0.56), parent=root)
    mk_box("CookieBody", (0.64, 0.28, 0.68), m_gb, loc=(0, 0, 0.36), bevel=0.11, parent=torso)
    # Gumdrop buttons + festive bowtie
    mk_sphere("Btn1", 0.072, 14, 10, m_gumR, loc=(0, -0.145, 0.44), scale=(1, 0.65, 1), parent=torso)
    mk_sphere("Btn2", 0.072, 14, 10, m_gumG, loc=(0, -0.145, 0.25), scale=(1, 0.65, 1), parent=torso)
    mk_sphere("BowC", 0.055, 12, 8, m_bow, loc=(0, -0.15, 0.62), parent=torso)
    for s in (-1, 1):
        mk_sphere(f"BowL{s}", 0.085, 12, 8, m_bow, loc=(s * 0.10, -0.145, 0.62), scale=(1.2, 0.45, 0.8), parent=torso)

    for side, name in [(-1, "ArmL"), (1, "ArmR")]:
        sh = mk_empty(name, loc=(side * 0.37, 0, 1.12), parent=root)
        mk_sphere(f"{name}_Mesh", 0.115, 14, 10, m_gb, loc=(0, 0, -0.24), scale=(1.0, 0.8, 2.1), parent=sh)
        mk_torus(f"{name}_Icing", 0.10, 0.026, 14, 8, m_ice, loc=(0, 0, -0.36), scale=(1.0, 0.8, 1.0), parent=sh)

    head = mk_empty("Head", loc=(0, 0, 1.24), parent=root)
    mk_sphere("CookieHead", 0.34, 22, 16, m_gb, loc=(0, 0, 0.32), scale=(1.05, 0.72, 1.0), parent=head)
    # Wavy icing hair squiggle on crown!
    mk_tube_along("IcingTop",
                  [(-0.22, -0.12, 0.56), (-0.11, -0.18, 0.62), (0, -0.19, 0.57), (0.11, -0.18, 0.62), (0.22, -0.12, 0.56)],
                  [0.036] * 5, 10, m_ice, parent=head)
    for side in (-1, 1):
        mk_sphere(f"Eye{side}", 0.058, 12, 10, m_eye, loc=(side * 0.12, -0.23, 0.35), parent=head)
        mk_box(f"Brow{side}", (0.14, 0.04, 0.038), m_ice, loc=(side * 0.12, -0.245, 0.44),
               rot=(0, side * 0.28, 0), bevel=0.01, parent=head)
    mk_tube_along("Grin", [(-0.14, -0.235, 0.20), (-0.06, -0.255, 0.17), (0.06, -0.255, 0.17), (0.14, -0.235, 0.20)],
                  [0.022] * 4, 8, m_ice, parent=head)
    export_glb("bot_gingerbread.glb")


def build_bear():
    clear_scene()
    m_fur = make_mat("BearFur", (0.36, 0.20, 0.10), rough=0.82)
    m_snout = make_mat("BearSnout", (0.68, 0.48, 0.32), rough=0.72)
    m_scarf = make_mat("BearScarf", (0.80, 0.08, 0.12), rough=0.65)
    m_vest = make_mat("BearVest", (0.12, 0.28, 0.18), rough=0.58)
    m_eye = make_mat("BearEye", (0.95, 0.08, 0.04), rough=0.1, emit=(1.0, 0.10, 0.02), emit_strength=2.0)
    m_nose = make_mat("BearNose", (0.06, 0.04, 0.04), rough=0.25, coat=0.5)

    root = mk_empty("BearRoot")
    for side, name in [(-1, "LegL"), (1, "LegR")]:
        hip = mk_empty(name, loc=(side * 0.20, 0, 0.56), parent=root)
        mk_cyl(f"{name}_L", 0.15, 0.14, 0.48, 14, m_fur, loc=(0, 0, -0.24), parent=hip)
        mk_sphere(f"{name}_Paw", 0.16, 14, 10, m_snout, loc=(0, -0.06, -0.50), scale=(1.0, 1.3, 0.65), parent=hip)

    torso = mk_empty("Torso", loc=(0, 0, 0.56), parent=root)
    mk_sphere("Belly", 0.40, 20, 14, m_fur, loc=(0, 0, 0.38), scale=(0.98, 0.84, 1.08), parent=torso)
    mk_cyl("Vest", 0.42, 0.45, 0.50, 18, m_vest, loc=(0, 0, 0.41), scale=(1.04, 0.90, 1.0), parent=torso)
    mk_torus("Scarf", 0.28, 0.085, 20, 12, m_scarf, loc=(0, 0, 0.72), parent=torso)
    mk_box("ScarfTail", (0.14, 0.06, 0.36), m_scarf, loc=(0.15, -0.32, 0.54), rot=(-0.15, 0.12, 0), bevel=0.02, parent=torso)

    for side, name in [(-1, "ArmL"), (1, "ArmR")]:
        sh = mk_empty(name, loc=(side * 0.44, 0, 1.15), parent=root)
        mk_cyl(f"{name}_A", 0.13, 0.12, 0.50, 14, m_fur, loc=(0, 0, -0.25), parent=sh)
        mk_sphere(f"{name}_Paw", 0.13, 12, 10, m_snout, loc=(0, -0.02, -0.50), parent=sh)

    head = mk_empty("Head", loc=(0, 0, 1.28), parent=root)
    mk_sphere("Skull", 0.35, 20, 14, m_fur, loc=(0, 0, 0.30), parent=head)
    mk_sphere("Muzzle", 0.16, 16, 12, m_snout, loc=(0, -0.28, 0.24), scale=(1.1, 0.9, 0.82), parent=head)
    mk_sphere("Nose", 0.068, 12, 10, m_nose, loc=(0, -0.40, 0.29), scale=(1.2, 0.85, 0.85), parent=head)
    for side in (-1, 1):
        mk_sphere(f"Ear{side}", 0.12, 14, 10, m_fur, loc=(side * 0.27, 0.02, 0.56), scale=(1.0, 0.65, 1.0), parent=head)
        mk_sphere(f"Eye{side}", 0.052, 12, 10, m_eye, loc=(side * 0.12, -0.30, 0.38), parent=head)
    export_glb("bot_bear.glb")


def build_roomba():
    clear_scene()
    m_ch = make_mat("RoombaMetal", (0.22, 0.24, 0.30), rough=0.28, metal=0.72)
    m_top = make_mat("RoombaTop", (0.10, 0.11, 0.15), rough=0.35, metal=0.45)
    m_gold = make_mat("RoombaCrown", (0.96, 0.74, 0.14), rough=0.18, metal=0.9)
    m_led = make_mat("RoombaLED", (1.0, 0.08, 0.12), rough=0.05, emit=(1.0, 0.08, 0.12), emit_strength=3.8)
    m_red = make_mat("RoombaGun", (0.82, 0.06, 0.08), rough=0.3, metal=0.2)

    root = mk_empty("RoombaRoot")
    mk_cyl("Chassis", 0.92, 0.96, 0.32, 28, m_ch, loc=(0, 0, 0.20), parent=root)
    mk_cyl("TopDeck", 0.76, 0.82, 0.10, 28, m_top, loc=(0, 0, 0.38), parent=root)
    mk_torus("Bumper", 0.94, 0.09, 28, 10, m_top, loc=(0, 0, 0.16), parent=root)
    # Glowing crimson cyclops visor!
    mk_box("Visor", (0.64, 0.18, 0.13), m_led, loc=(0, -0.92, 0.28), bevel=0.03, parent=root)
    # Royal golden spiked crown
    mk_cyl("CrownBand", 0.34, 0.28, 0.22, 16, m_gold, loc=(0, 0.04, 0.54), parent=root)
    for k in range(6):
        a = k * math.pi / 3
        mk_cyl(f"Spike{k}", 0.075, 0.008, 0.20, 8, m_gold, loc=(math.cos(a) * 0.30, 0.04 + math.sin(a) * 0.30, 0.72), parent=root)
    # Top twin candy blasters
    for s in (-1, 1):
        mk_cyl(f"Turret{s}", 0.08, 0.09, 0.72, 12, m_red, loc=(s * 0.44, -0.24, 0.48), rot=(math.pi / 2, 0, 0), parent=root)
    export_glb("bot_roomba.glb")


# ============================================================================
# 4. HERO ALPINE NORTH POLE CABIN (Notched Logs, Snow Eaves, Glowing Windows, Chimney!)
# Footprint ~7.4m wide x 6.4m deep, centered at (0,0), ground at Z=0, door at -Y (+Z in Three.js)
# ============================================================================
def build_cabin():
    clear_scene()
    m_log = make_mat("CabinLog", (0.34, 0.18, 0.09), rough=0.82)
    m_log_dk = make_mat("CabinLogDk", (0.24, 0.12, 0.06), rough=0.86)
    m_roof = make_mat("CabinRoof", (0.64, 0.06, 0.08), rough=0.58)
    m_snow = make_mat("CabinSnow", (0.94, 0.97, 1.0), rough=0.68, coat=0.15)
    m_stone = make_mat("CabinStone", (0.38, 0.40, 0.44), rough=0.88)
    m_door = make_mat("CabinDoor", (0.72, 0.06, 0.09), rough=0.42)
    m_gold = make_mat("CabinGold", (0.95, 0.72, 0.16), rough=0.22, metal=0.85)
    m_pine = make_mat("CabinWreath", (0.06, 0.34, 0.14), rough=0.75)
    m_win = make_mat("CabinWinGlow", (1.0, 0.82, 0.42), rough=0.1, emit=(1.0, 0.74, 0.28), emit_strength=2.8)
    m_bulbs = [
        make_mat("BulbR", (1, 0.15, 0.18), rough=0.1, emit=(1, 0.15, 0.18), emit_strength=3.5),
        make_mat("BulbG", (0.15, 1, 0.38), rough=0.1, emit=(0.15, 1, 0.38), emit_strength=3.5),
        make_mat("BulbY", (1, 0.85, 0.20), rough=0.1, emit=(1, 0.85, 0.20), emit_strength=3.5),
        make_mat("BulbB", (0.22, 0.78, 1), rough=0.1, emit=(0.22, 0.78, 1), emit_strength=3.5),
    ]

    root = mk_empty("CabinRoot")
    W, D, H = 7.2, 6.2, 4.2

    # Stone foundation plinth
    mk_box("Foundation", (W + 0.35, D + 0.35, 0.55), m_stone, loc=(0, 0, 0.275), bevel=0.06, parent=root)
    # Core dark wall backing
    mk_box("Core", (W - 0.1, D - 0.1, H), m_log_dk, loc=(0, 0, 0.55 + H / 2), parent=root)

    # Stacked horizontal timber logs with overhanging notched corners!
    n_logs = 9
    log_r = H / (n_logs * 1.9)
    for i in range(n_logs):
        z = 0.75 + i * (H / n_logs)
        mat = m_log if i % 2 == 0 else m_log_dk
        # Front & back logs
        for sy in (-1, 1):
            mk_cyl(f"LogFB_{i}_{sy}", log_r, log_r, W + 0.65, 10, mat,
                   loc=(0, sy * (D / 2 - 0.08), z), rot=(0, math.pi / 2, 0), parent=root)
        # Left & right logs
        for sx in (-1, 1):
            mk_cyl(f"LogLR_{i}_{sx}", log_r, log_r, D + 0.65, 10, mat,
                   loc=(sx * (W / 2 - 0.08), 0, z), rot=(math.pi / 2, 0, 0), parent=root)

    # Pitched overhanging Alpine Gable Roof + Thick Sculpted Snow Blanket!
    roof_z = 0.55 + H
    roof_h = 2.6
    ov_w, ov_d = W / 2 + 0.85, D / 2 + 0.85
    # Gable end triangles (timber)
    for sy in (-1, 1):
        bm = bmesh.new()
        v0 = bm.verts.new((-W / 2, sy * (D / 2 - 0.05), roof_z))
        v1 = bm.verts.new((W / 2, sy * (D / 2 - 0.05), roof_z))
        v2 = bm.verts.new((0, sy * (D / 2 - 0.05), roof_z + roof_h))
        bm.faces.new((v0, v1, v2) if sy < 0 else (v1, v0, v2))
        mk_mesh(f"Gable{sy}", bm, m_log, parent=root, smooth=False)

    # Left & Right sloped roof planes + thick snow slabs
    slope_len = math.hypot(ov_w, roof_h)
    slope_ang = math.atan2(roof_h, ov_w)
    for sx in (-1, 1):
        cx = sx * ov_w * 0.5
        cz = roof_z + roof_h * 0.5
        mk_box(f"Roof{sx}", (slope_len + 0.25, ov_d * 2, 0.22), m_roof,
               loc=(cx, 0, cz), rot=(0, sx * slope_ang, 0), bevel=0.04, parent=root)
        # Thick plump snow drift sitting atop each roof slope!
        mk_box(f"RoofSnow{sx}", (slope_len + 0.35, ov_d * 2 + 0.12, 0.32), m_snow,
               loc=(cx, 0, cz + 0.22), rot=(0, sx * slope_ang, 0), bevel=0.11, parent=root)
    # Ridge snow roll
    mk_cyl("SnowRidge", 0.28, 0.28, ov_d * 2 + 0.2, 12, m_snow,
           loc=(0, 0, roof_z + roof_h + 0.22), rot=(math.pi / 2, 0, 0), parent=root)

    # Stone Chimney with snow rim (at X=2.1, Y=1.2, top Z=roof_z + 3.4!)
    mk_box("Chimney", (1.05, 1.05, 3.2), m_stone, loc=(2.0, 1.2, roof_z + 1.4), bevel=0.07, parent=root)
    mk_box("ChimneyCap", (1.22, 1.22, 0.26), m_snow, loc=(2.0, 1.2, roof_z + 3.05), bevel=0.08, parent=root)

    # Recessed Warm Glowing Multipane Windows (front + sides!)
    def add_window(name, loc, rot_z=0):
        wg = mk_empty(name, loc=loc, parent=root)
        wg.rotation_euler = (0, 0, rot_z)
        mk_box(f"{name}_Fr", (1.46, 0.22, 1.48), m_log_dk, loc=(0, 0.02, 0), bevel=0.03, parent=wg)
        mk_box(f"{name}_Gl", (1.22, 0.14, 1.24), m_win, loc=(0, -0.09, 0), parent=wg)
        mk_box(f"{name}_M1", (0.08, 0.12, 1.28), m_log_dk, loc=(0, -0.15, 0), parent=wg)
        mk_box(f"{name}_M2", (1.26, 0.12, 0.08), m_log_dk, loc=(0, -0.15, 0), parent=wg)
        mk_box(f"{name}_Sill", (1.58, 0.36, 0.18), m_snow, loc=(0, -0.14, -0.74), bevel=0.06, parent=wg)

    add_window("WinFL", (-2.1, -D / 2 - 0.04, 2.55), 0)
    add_window("WinFR", (2.1, -D / 2 - 0.04, 2.55), 0)
    add_window("WinSL", (-W / 2 - 0.04, 0, 2.55), -math.pi / 2)
    add_window("WinSR", (W / 2 + 0.04, 0, 2.55), math.pi / 2)

    # Festive Red Front Door + Golden Knob + Wreath + Porch Awning!
    mk_box("DoorFrame", (1.58, 0.26, 2.55), m_log_dk, loc=(0, -D / 2 - 0.04, 1.82), bevel=0.03, parent=root)
    mk_box("DoorLeaf", (1.32, 0.18, 2.38), m_door, loc=(0, -D / 2 - 0.08, 1.76), bevel=0.02, parent=root)
    mk_sphere("Knob", 0.07, 10, 8, m_gold, loc=(0.45, -D / 2 - 0.20, 1.65), parent=root)
    mk_torus("Wreath", 0.32, 0.08, 18, 10, m_pine, loc=(0, -D / 2 - 0.20, 2.25), rot=(math.pi / 2, 0, 0), parent=root)
    mk_sphere("WreathBow", 0.09, 10, 8, m_door, loc=(0, -D / 2 - 0.27, 2.54), parent=root)
    # Porch snow steps
    mk_box("PorchStep", (2.2, 1.1, 0.40), m_stone, loc=(0, -D / 2 - 0.52, 0.20), bevel=0.05, parent=root)

    # Glowing Festive String Lights along front eave!
    for i in range(11):
        t = i / 10
        x = -ov_w + 0.35 + t * (ov_w * 2 - 0.7)
        z = roof_z + (1 - abs(t * 2 - 1)) * roof_h - 0.12
        mk_sphere(f"Bulb{i}", 0.11, 8, 6, m_bulbs[i % 4], loc=(x, -ov_d + 0.05, z), parent=root)

    export_glb("cabin.glb")


# ============================================================================
# 5. LAYERED SNOW-DRAPED FORTNITE PINE TREE (Irregular sculpted boughs, not cones!)
# ============================================================================
def build_pine_tree():
    clear_scene()
    m_bark = make_mat("PineBark", (0.24, 0.13, 0.06), rough=0.92)
    m_need = make_mat("PineNeedle", (0.05, 0.28, 0.12), rough=0.78)
    m_need_lt = make_mat("PineNeedleLt", (0.07, 0.35, 0.16), rough=0.76)
    m_snow = make_mat("PineSnow", (0.94, 0.97, 1.0), rough=0.65, coat=0.14)

    root = mk_empty("PineRoot")
    mk_cyl("Trunk", 0.42, 0.18, 3.8, 10, m_bark, loc=(0, 0, 1.9), parent=root, smooth=True)

    rng = random.Random(42)
    tiers = [
        (2.4, 2.45, 2.1),
        (3.8, 2.05, 1.9),
        (5.1, 1.62, 1.7),
        (6.3, 1.18, 1.5),
        (7.35, 0.72, 1.35),
    ]
    for ti, (z, rad, h) in enumerate(tiers):
        # Build irregular ruffled star-bough tier!
        bm = bmesh.new()
        n = 14
        top_v = bm.verts.new((0, 0, z + h))
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n + ti * 0.45
            # Alternate jutting bough tips & tucked notches
            jitter = (1.18 if i % 2 == 0 else 0.78) * (0.92 + rng.random() * 0.16)
            droop = -0.25 if i % 2 == 0 else 0.05
            ring.append(bm.verts.new((math.cos(a) * rad * jitter, math.sin(a) * rad * jitter, z + droop)))
        bot_c = bm.verts.new((0, 0, z + 0.15))
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((top_v, ring[i], ring[ni]))
            bm.faces.new((bot_c, ring[ni], ring[i]))
        mk_mesh(f"Tier{ti}", bm, m_need if ti % 2 == 0 else m_need_lt, parent=root, smooth=False)

        # Sculpted snow blanket resting on top half of each bough tier!
        bm2 = bmesh.new()
        top2 = bm2.verts.new((0, 0, z + h + 0.09))
        ring2 = []
        for i in range(n):
            a = 2 * math.pi * i / n + ti * 0.45
            jitter = (1.12 if i % 2 == 0 else 0.74) * (0.94 + rng.random() * 0.12)
            r2 = rad * 0.76 * jitter
            z2 = z + h * 0.34 + (-0.12 if i % 2 == 0 else 0.06)
            ring2.append(bm2.verts.new((math.cos(a) * r2, math.sin(a) * r2, z2)))
        for i in range(n):
            ni = (i + 1) % n
            bm2.faces.new((top2, ring2[i], ring2[ni]))
        mk_mesh(f"SnowCap{ti}", bm2, m_snow, parent=root, smooth=True)

    export_glb("pine_tree.glb")


# ============================================================================
# 6. HERO POLAR PLAZA GIANT CHRISTMAS TREE (Garlands, Ornaments, Glowing Star!)
# ============================================================================
def build_plaza_tree():
    clear_scene()
    m_bark = make_mat("PlazaBark", (0.25, 0.13, 0.06), rough=0.9)
    m_pine = make_mat("PlazaPine", (0.04, 0.29, 0.13), rough=0.75)
    m_snow = make_mat("PlazaSnow", (0.95, 0.98, 1.0), rough=0.65)
    m_gold = make_mat("PlazaGold", (0.98, 0.78, 0.18), rough=0.18, metal=0.9)
    m_star = make_mat("PlazaStar", (1.0, 0.90, 0.32), rough=0.05, emit=(1.0, 0.85, 0.25), emit_strength=4.5)
    m_orbs = [
        make_mat("OrbR", (0.95, 0.08, 0.14), rough=0.12, metal=0.6, emit=(0.95, 0.1, 0.14), emit_strength=1.2),
        make_mat("OrbG", (0.98, 0.78, 0.16), rough=0.12, metal=0.75, emit=(1.0, 0.78, 0.16), emit_strength=1.2),
        make_mat("OrbB", (0.14, 0.72, 1.0), rough=0.12, metal=0.6, emit=(0.14, 0.72, 1.0), emit_strength=1.4),
        make_mat("OrbM", (0.22, 0.94, 0.52), rough=0.12, metal=0.6, emit=(0.22, 0.94, 0.52), emit_strength=1.2),
    ]
    root = mk_empty("PlazaTreeRoot")
    mk_cyl("Trunk", 1.1, 0.75, 3.2, 14, m_bark, loc=(0, 0, 1.6), parent=root)
    # Stone planter ring around tree base
    mk_torus("Planter", 3.4, 0.45, 24, 10, m_snow, loc=(0, 0, 0.42), parent=root)

    for ti in range(6):
        z = 2.4 + ti * 1.95
        rad = 4.9 - ti * 0.72
        h = 3.1 - ti * 0.2
        bm = bmesh.new()
        n = 18
        top = bm.verts.new((0, 0, z + h))
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n + ti * 0.35
            j = 1.14 if i % 2 == 0 else 0.82
            ring.append(bm.verts.new((math.cos(a) * rad * j, math.sin(a) * rad * j, z)))
        for i in range(n):
            bm.faces.new((top, ring[i], ring[(i + 1) % n]))
        mk_mesh(f"PTier{ti}", bm, m_pine, parent=root, smooth=False)

    # Spiral golden garland helix
    g_pts, g_rads = [], []
    for k in range(64):
        u = k / 63
        a = u * math.pi * 10
        r = (4.6 - u * 4.0) * 0.92
        z = 2.9 + u * 10.6
        g_pts.append((math.cos(a) * r, math.sin(a) * r, z))
        g_rads.append(0.14)
    mk_tube_along("Garland", g_pts, g_rads, 8, m_gold, parent=root)

    # 36 Glowing metallic ornaments
    for i in range(36):
        u = i / 36
        a = i * 2.399
        r = (4.7 - u * 4.0) * 0.94
        z = 2.8 + u * 10.5
        mk_sphere(f"Orb{i}", 0.26, 12, 10, m_orbs[i % 4], loc=(math.cos(a) * r, math.sin(a) * r, z), parent=root)

    # Radiant 5-point Blooming Star Topper!
    bm = bmesh.new()
    top_z = 14.8
    cF = bm.verts.new((0, -0.28, top_z))
    cB = bm.verts.new((0, 0.28, top_z))
    pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        rr = 1.25 if k % 2 == 0 else 0.50
        pts.append(bm.verts.new((math.cos(a) * rr, 0, top_z + math.sin(a) * rr)))
    for k in range(10):
        nk = (k + 1) % 10
        bm.faces.new((cF, pts[k], pts[nk]))
        bm.faces.new((cB, pts[nk], pts[k]))
    mk_mesh("StarTopper", bm, m_star, parent=root, smooth=False)
    export_glb("plaza_tree.glb")


# ============================================================================
# 7. HERO FORTNITE HOLIDAY SUPPLY CHEST
# ============================================================================
def build_chest():
    clear_scene()
    m_red = make_mat("ChestRed", (0.78, 0.06, 0.10), rough=0.35, coat=0.3)
    m_gold = make_mat("ChestGold", (0.98, 0.76, 0.18), rough=0.18, metal=0.9)
    m_glow = make_mat("ChestGlow", (1.0, 0.88, 0.35), rough=0.05, emit=(1.0, 0.84, 0.22), emit_strength=3.6)

    root = mk_empty("ChestRoot")
    mk_box("Base", (1.28, 0.92, 0.66), m_red, loc=(0, 0, 0.33), bevel=0.06, parent=root)
    mk_box("GlowSeam", (1.22, 0.88, 0.08), m_glow, loc=(0, 0, 0.68), parent=root)
    mk_box("Lid", (1.32, 0.96, 0.34), m_red, loc=(0, 0, 0.86), bevel=0.09, parent=root)
    # Metallic gold straps & latch
    mk_box("RibbonX", (1.36, 0.22, 1.05), m_gold, loc=(0, 0, 0.54), bevel=0.02, parent=root)
    mk_box("RibbonY", (0.22, 1.00, 1.05), m_gold, loc=(0, 0, 0.54), bevel=0.02, parent=root)
    mk_box("Clasp", (0.26, 0.10, 0.24), m_gold, loc=(0, -0.49, 0.66), bevel=0.03, parent=root)
    # Sculpted satin bow on lid
    mk_sphere("BowC", 0.11, 12, 10, m_gold, loc=(0, 0, 1.12), parent=root)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        mk_sphere(f"BowL{k}", 0.16, 12, 10, m_gold,
                  loc=(math.cos(a) * 0.20, math.sin(a) * 0.20, 1.16),
                  rot=(0, 0, a), scale=(1.35, 0.65, 0.72), parent=root)
    export_glb("chest.glb")


# ============================================================================
# 8. HERO SANTA'S BATTLE SLEIGH (Ornate Sleigh + Striped Candy Hot-Air Balloon!)
# ============================================================================
def build_battle_sleigh():
    clear_scene()
    m_red = make_mat("BusRed", (0.78, 0.05, 0.08), rough=0.28, coat=0.45)
    m_wht = make_mat("BusWhite", (0.98, 0.96, 0.94), rough=0.35, coat=0.25)
    m_gold = make_mat("BusGold", (0.96, 0.74, 0.16), rough=0.18, metal=0.92)
    m_fire = make_mat("BusFlame", (1.0, 0.65, 0.15), rough=0.0, emit=(1.0, 0.58, 0.12), emit_strength=4.8)
    m_cyan = make_mat("BusThruster", (0.25, 0.85, 1.0), rough=0.0, emit=(0.25, 0.85, 1.0), emit_strength=4.5)

    root = mk_empty("BattleSleighRoot")
    # Ornate curved sleigh hull
    mk_box("Hull", (3.2, 6.2, 1.45), m_red, loc=(0, 0, 0.95), bevel=0.32, parent=root)
    mk_box("Rim", (3.45, 6.5, 0.22), m_gold, loc=(0, 0, 1.65), bevel=0.06, parent=root)
    # Curled golden ski runners!
    for s in (-1, 1):
        mk_tube_along(f"Runner{s}",
                      [(s * 1.55, 3.2, 0.15), (s * 1.55, 0, 0.12), (s * 1.55, -2.9, 0.18),
                       (s * 1.55, -3.9, 0.85), (s * 1.55, -3.7, 1.65), (s * 1.55, -3.1, 1.75)],
                      [0.14] * 6, 12, m_gold, parent=root)
        # Twin glowing exhaust thrusters on rear (+Y)
        mk_cyl(f"Thruster{s}", 0.42, 0.30, 1.1, 14, m_gold, loc=(s * 0.95, 3.3, 0.95), rot=(math.pi / 2, 0, 0), parent=root)
        mk_sphere(f"Flame{s}", 0.34, 10, 8, m_cyan, loc=(s * 0.95, 3.9, 0.95), scale=(1, 1.8, 1), parent=root)
        # Front warm lanterns (-Y)
        mk_sphere(f"Lamp{s}", 0.28, 10, 8, m_fire, loc=(s * 1.25, -3.2, 1.35), parent=root)

    # Suspension cables + burner ring
    for sx in (-1.3, 1.3):
        for sy in (-2.0, 2.0):
            mk_tube_along(f"Cable_{sx}_{sy}", [(sx, sy, 1.65), (sx * 0.55, sy * 0.45, 4.1)], [0.05, 0.05], 6, m_gold, parent=root)
    mk_torus("BurnerRing", 1.25, 0.14, 20, 10, m_gold, loc=(0, 0, 4.05), parent=root)
    mk_sphere("BurnerFlame", 0.62, 12, 10, m_fire, loc=(0, 0, 4.45), scale=(1, 1, 1.6), parent=root)

    # Striped Hot-Air Candy-Cane Battle Balloon! (12 alternating red/white gores)
    segs = 12
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        bm = bmesh.new()
        rings = []
        profile = [(4.1, 1.15), (5.0, 2.35), (6.4, 3.45), (7.9, 3.65), (9.3, 2.95), (10.3, 1.55), (10.75, 0.05)]
        for z, rad in profile:
            v0 = bm.verts.new((math.cos(a0) * rad, math.sin(a0) * rad * 1.12, z))
            v1 = bm.verts.new((math.cos(a1) * rad, math.sin(a1) * rad * 1.12, z))
            rings.append((v0, v1))
        for k in range(len(rings) - 1):
            bm.faces.new((rings[k][0], rings[k][1], rings[k + 1][1], rings[k + 1][0]))
        mk_mesh(f"Gore{i}", bm, m_red if i % 2 == 0 else m_wht, parent=root, smooth=True)
    mk_torus("BalloonBand", 3.66, 0.16, 28, 10, m_gold, loc=(0, 0, 7.6), scale=(1.0, 1.12, 1.0), parent=root)
    export_glb("battle_sleigh.glb")


# ============================================================================
# 9. HANDHELD 3D WEAPON PACK (Pickaxe, Mint AR, Snowgun, Icicle Sniper!)
# Each weapon is a named sub-group oriented along -Y (+Z in Three.js)
# ============================================================================
def build_weapons():
    clear_scene()
    m_red = make_mat("WepRed", (0.82, 0.06, 0.10), rough=0.28, metal=0.25, coat=0.35)
    m_wht = make_mat("WepWhite", (0.96, 0.96, 0.96), rough=0.32, coat=0.2)
    m_gold = make_mat("WepGold", (0.96, 0.74, 0.18), rough=0.2, metal=0.88)
    m_dark = make_mat("WepDark", (0.14, 0.16, 0.22), rough=0.38, metal=0.65)
    m_ice = make_mat("WepIce", (0.45, 0.88, 1.0), rough=0.08, coat=0.9, emit=(0.25, 0.78, 1.0), emit_strength=1.4)
    m_wood = make_mat("WepWood", (0.42, 0.22, 0.10), rough=0.68)

    # 1) Candy-Cane Pickaxe
    pk = mk_empty("Wep_pick")
    mk_cyl("PkShaft", 0.038, 0.042, 1.15, 10, m_wht, loc=(0, -0.25, 0.15), rot=(math.radians(78), 0, 0), parent=pk)
    mk_box("PkCollar", (0.12, 0.12, 0.12), m_gold, loc=(0, -0.78, 0.28), bevel=0.02, parent=pk)
    mk_tube_along("PkBlade",
                  [(-0.42, -0.74, 0.22), (-0.18, -0.82, 0.28), (0.0, -0.84, 0.30), (0.22, -0.82, 0.28), (0.44, -0.72, 0.20)],
                  [0.014, 0.052, 0.062, 0.052, 0.014], 10, m_ice, parent=pk)

    # 2) Mint AR (Fortnite Scar-style holiday rifle!)
    ar = mk_empty("Wep_ar")
    mk_box("ArBody", (0.11, 0.62, 0.15), m_red, loc=(0, -0.22, 0.04), bevel=0.02, parent=ar)
    mk_box("ArStock", (0.09, 0.26, 0.14), m_wht, loc=(0, 0.18, 0.01), bevel=0.02, parent=ar)
    mk_cyl("ArBarrel", 0.032, 0.032, 0.42, 10, m_dark, loc=(0, -0.68, 0.06), rot=(math.pi / 2, 0, 0), parent=ar)
    mk_box("ArMag", (0.075, 0.10, 0.24), m_gold, loc=(0, -0.32, -0.14), rot=(-0.22, 0, 0), bevel=0.015, parent=ar)
    mk_box("ArSight", (0.07, 0.14, 0.075), m_ice, loc=(0, -0.16, 0.15), bevel=0.01, parent=ar)

    # 3) Snowgun (Chunky festive tactical pump shotgun!)
    sg = mk_empty("Wep_shot")
    mk_box("SgBody", (0.14, 0.52, 0.16), m_dark, loc=(0, -0.18, 0.04), bevel=0.025, parent=sg)
    mk_cyl("SgBarrel", 0.062, 0.055, 0.48, 12, m_gold, loc=(0, -0.58, 0.08), rot=(math.pi / 2, 0, 0), parent=sg)
    mk_box("SgPump", (0.15, 0.22, 0.10), m_red, loc=(0, -0.52, -0.02), bevel=0.02, parent=sg)
    mk_box("SgStock", (0.11, 0.24, 0.13), m_wood, loc=(0, 0.16, 0.0), bevel=0.02, parent=sg)

    # 4) Icicle Sniper (Long crystalline sniper rifle + glowing cyan scope!)
    sn = mk_empty("Wep_sniper")
    mk_box("SnBody", (0.11, 0.65, 0.14), m_wood, loc=(0, -0.18, 0.03), bevel=0.02, parent=sn)
    mk_cyl("SnBarrel", 0.042, 0.022, 0.85, 10, m_ice, loc=(0, -0.82, 0.07), rot=(math.pi / 2, 0, 0), parent=sn)
    mk_cyl("SnScope", 0.052, 0.044, 0.36, 12, m_dark, loc=(0, -0.22, 0.18), rot=(math.pi / 2, 0, 0), parent=sn)
    mk_sphere("SnLens", 0.042, 10, 8, m_ice, loc=(0, -0.40, 0.18), parent=sn)

    export_glb("weapons.glb")


# ============================================================================
# 10. WORLD DRESSING PROPS (Alpine Snow Boulder, Glowing Victorian Candy Lamppost)
# ============================================================================
def build_props():
    clear_scene()
    m_rock = make_mat("RockMat", (0.34, 0.39, 0.48), rough=0.88)
    m_snow = make_mat("PropSnow", (0.94, 0.97, 1.0), rough=0.65)
    m_post = make_mat("LampPost", (0.12, 0.15, 0.20), rough=0.35, metal=0.75)
    m_red = make_mat("LampRed", (0.80, 0.08, 0.12), rough=0.4)
    m_glow = make_mat("LampGlow", (1.0, 0.88, 0.52), rough=0.05, emit=(1.0, 0.80, 0.35), emit_strength=4.2)

    # 1) Sculpted Faceted Snow-Capped Alpine Boulder
    rk = mk_empty("Prop_rock")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.35)
    rng = random.Random(7)
    for v in bm.verts:
        n = 0.78 + 0.36 * rng.random()
        v.co.x *= n * 1.15
        v.co.y *= n * 0.95
        v.co.z = max(-0.1, (v.co.z + 0.35) * n * 0.72)
    mk_mesh("BoulderBody", bm, m_rock, parent=rk, smooth=False)
    mk_sphere("BoulderSnow", 1.05, 14, 10, m_snow, loc=(0, 0, 0.92), scale=(1.05, 0.9, 0.38), parent=rk)

    # 2) Victorian North Pole Glowing Streetlamp
    lp = mk_empty("Prop_lamp")
    mk_cyl("LampBase", 0.34, 0.20, 0.55, 10, m_post, loc=(0, 0, 0.275), parent=lp)
    mk_cyl("LampPole", 0.10, 0.08, 4.0, 10, m_post, loc=(0, 0, 2.55), parent=lp)
    mk_torus("LampBow", 0.16, 0.05, 12, 8, m_red, loc=(0, 0, 4.15), parent=lp)
    mk_cyl("LampGlass", 0.22, 0.30, 0.58, 6, m_glow, loc=(0, 0, 4.82), parent=lp, smooth=False)
    mk_cyl("LampCap", 0.38, 0.04, 0.36, 6, m_post, loc=(0, 0, 5.28), parent=lp, smooth=False)

    export_glb("props.glb")


# ============================================================================
# OPTIONAL STUDIO PREVIEW RENDER (so we can visually inspect our Blender assets!)
# ============================================================================
def render_preview():
    clear_scene()
    assets = [
        ("elf_logan.glb", (-3.2, 0, 0)),
        ("elf_ellie.glb", (-1.8, 0, 0)),
        ("elf_valarie.glb", (-0.4, 0, 0)),
        ("bot_gingerbread.glb", (1.2, 0, 0)),
        ("bot_bear.glb", (2.8, 0, 0)),
        ("bot_roomba.glb", (4.5, 0, 0)),
        ("chest.glb", (-2.4, -2.2, 0)),
        ("cabin.glb", (-4.8, 7.0, 0)),
        ("pine_tree.glb", (4.5, 6.0, 0)),
        ("battle_sleigh.glb", (1.5, 12.0, 2.0)),
    ]
    for fn, loc in assets:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, fn))
        roots = [o for o in set(bpy.data.objects) - before if o.parent is None]
        for r in roots:
            r.location = (r.location.x + loc[0], r.location.y + loc[1], r.location.z + loc[2])

    # Snow ground
    m_gr = make_mat("PrevSnow", (0.85, 0.91, 0.98), rough=0.72)
    mk_box("PrevGround", (60, 60, 0.2), m_gr, loc=(0, 4, -0.1))

    # Warm sunlight + cool sky fill
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.2
    sun.color = (1.0, 0.92, 0.80)
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (math.radians(52), 0, math.radians(-35))
    link(so)

    world = bpy.data.worlds.new("W")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.24, 0.44, 1.0)
        bg.inputs[1].default_value = 0.9

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 38
    cam_o = bpy.data.objects.new("Cam", cam_d)
    cam_o.location = (0.6, -9.2, 3.2)
    cam_o.rotation_euler = (math.radians(80), 0, 0)
    link(cam_o)
    bpy.context.scene.camera = cam_o

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items] else "CYCLES"
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 16
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.filepath = "/Users/glass/.gemini/antigravity/brain/a0fbf364-44e1-48b7-9fac-612a5cf7af50/scratch/elfnite_assets_preview.png"
    os.makedirs(os.path.dirname(sc.render.filepath), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print("PREVIEW_RENDERED:", sc.render.filepath)


def main():
    build_elf("elf_logan.glb", hair_col=(0.14, 0.06, 0.03), scale=0.92, floppy=False, bow=False)
    build_elf("elf_ellie.glb", hair_col=(0.14, 0.06, 0.03), scale=1.02, floppy=True, bow=False)
    build_elf("elf_valarie.glb", hair_col=(0.28, 0.12, 0.05), scale=0.98, floppy=False, bow=True)
    build_glider()
    build_gingerbread()
    build_bear()
    build_roomba()
    build_cabin()
    build_pine_tree()
    build_plaza_tree()
    build_chest()
    build_battle_sleigh()
    build_weapons()
    build_props()
    render_preview()


if __name__ == "__main__":
    main()
