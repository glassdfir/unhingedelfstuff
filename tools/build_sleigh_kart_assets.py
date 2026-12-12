"""
Headless Blender 5.3 asset pipeline for SLEIGH KART 64 (AAA Edition).
Sculpts and exports stylized racing karts (Logan, Ellie, Valarie, Roomba King)
and track hero props/items into sleigh-kart-64/assets/*.glb.

Usage:
  /Applications/Blender.app/Contents/MacOS/blender --background --python tools/build_sleigh_kart_assets.py
"""
import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "sleigh-kart-64", "assets")
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, rough=0.45, metal=0.0, emit=None, emit_strength=0.0, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.12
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


def add_bevel(obj, width=0.04, segments=2):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(28)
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


def mk_empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    link(e, parent)
    return e


def mk_sphere(name, r=1.0, seg=20, ring=14, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=ring, radius=r)
    return mk_mesh(name, bm, mat, loc, rot, scale, parent, smooth=True)


def mk_box(name, size=(1, 1, 1), mat=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, parent=None, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    obj = mk_mesh(name, bm, mat, loc, rot, (1, 1, 1), parent, smooth=smooth)
    if bevel > 0:
        add_bevel(obj, bevel, 2)
    return obj


def mk_cyl(name, r1=0.5, r2=0.5, h=1.0, seg=18, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None, smooth=True):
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


def mk_tube(name, points, radii, seg=14, mat=None, parent=None, cap_end=True):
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
# SCULPTED ELF-ON-THE-SHELF RACING KART (Logan, Ellie, Valarie)
# Blender -Y = Forward (+Z in Three.js!)
# ============================================================================
def add_seated_elf(parent, hair_col, floppy=False, bow=False):
    m_suit = make_mat("ElfRed", (0.78, 0.045, 0.065), rough=0.42, coat=0.18)
    m_white = make_mat("ElfWhite", (0.97, 0.96, 0.93), rough=0.58)
    m_skin = make_mat("ElfSkin", (0.93, 0.64, 0.50), rough=0.45, coat=0.06)
    m_cheek = make_mat("ElfCheek", (0.88, 0.36, 0.36), rough=0.55)
    m_hair = make_mat("ElfHair", hair_col, rough=0.48, coat=0.2)
    m_sclera = make_mat("EyeWhite", (0.98, 0.98, 1.0), rough=0.1, coat=0.7)
    m_iris = make_mat("EyeBlue", (0.04, 0.35, 0.75), rough=0.06, coat=0.85)
    m_pupil = make_mat("EyePupil", (0.015, 0.015, 0.025), rough=0.04)
    m_glint = make_mat("EyeGlint", (1, 1, 1), rough=0.0, emit=(1, 1, 1), emit_strength=1.5)
    m_gold = make_mat("ElfGold", (0.96, 0.72, 0.14), rough=0.2, metal=0.88)

    d = mk_empty("Driver", loc=(0, 0.12, 0.72), parent=parent)
    mk_cyl("DTorso", 0.23, 0.26, 0.44, 16, m_suit, loc=(0, 0, 0.22), scale=(1.04, 0.86, 1.0), parent=d)
    # Scalloped white collar
    mk_torus("DCollar", 0.22, 0.068, 20, 10, m_white, loc=(0, 0, 0.46), scale=(1.15, 1.0, 0.72), parent=d)
    for k in range(6):
        ang = k * math.pi / 3 + math.pi / 6
        mk_cyl(f"DCTip{k}", 0.11, 0.01, 0.22, 8, m_white,
               loc=(math.sin(ang) * 0.26, -math.cos(ang) * 0.24, 0.41),
               rot=(math.radians(65) * math.cos(ang), math.radians(65) * math.sin(ang), 0),
               scale=(1.0, 0.42, 1.0), parent=d)
    # Arms reaching forward (-Y) to grip the racing steering wheel!
    for s in (-1, 1):
        mk_tube(f"DArm{s}", [(s * 0.25, 0.0, 0.40), (s * 0.28, -0.24, 0.35), (s * 0.20, -0.46, 0.38)],
                [0.082, 0.074, 0.068], 10, m_suit, parent=d)
        mk_sphere(f"DMit{s}", 0.095, 12, 10, m_white, loc=(s * 0.19, -0.50, 0.39), parent=d)

    # Head
    h = mk_empty("DHead", loc=(0, 0, 0.50), parent=d)
    mk_sphere("DCranium", 0.30, 22, 16, m_skin, loc=(0, 0, 0.26), parent=h)
    mk_sphere("DNose", 0.04, 10, 8, m_skin, loc=(0, -0.29, 0.24), parent=h)
    for s in (-1, 1):
        mk_sphere(f"DEar{s}", 0.065, 10, 8, m_skin, loc=(s * 0.29, 0.02, 0.24), scale=(0.55, 0.78, 1.0), parent=h)
        mk_sphere(f"DCheek{s}", 0.056, 10, 8, m_cheek, loc=(s * 0.15, -0.245, 0.18), scale=(1.1, 0.32, 0.85), parent=h)
        ex = s * 0.105
        mk_sphere(f"DSc{s}", 0.07, 14, 10, m_sclera, loc=(ex, -0.255, 0.28), scale=(1, 0.55, 1.15), parent=h)
        mk_sphere(f"DIr{s}", 0.046, 12, 10, m_iris, loc=(ex, -0.282, 0.278), scale=(1, 0.45, 1.12), parent=h)
        mk_sphere(f"DPu{s}", 0.026, 10, 8, m_pupil, loc=(ex, -0.296, 0.278), scale=(1, 0.4, 1.1), parent=h)
        mk_sphere(f"DGl{s}", 0.014, 8, 6, m_glint, loc=(ex - 0.016, -0.304, 0.298), parent=h)
    mk_sphere("DHair", 0.312, 20, 14, m_hair, loc=(0, 0.028, 0.29), scale=(1.02, 0.97, 0.96), parent=h)
    mk_torus("DBrim", 0.282, 0.082, 24, 12, m_white, loc=(0, 0.03, 0.435), rot=(math.radians(-14), 0, 0), parent=h)
    if floppy:
        pts = [(0, 0.03, 0.45), (0, 0.14, 0.64), (0.04, 0.32, 0.78), (0.08, 0.54, 0.80), (0.12, 0.72, 0.66)]
        rads = [0.27, 0.22, 0.155, 0.09, 0.014]
    else:
        pts = [(0, 0.03, 0.45), (0, 0.10, 0.65), (0.02, 0.20, 0.84), (0.04, 0.34, 1.00)]
        rads = [0.27, 0.21, 0.13, 0.014]
    mk_tube("DHat", pts, rads, 18, m_suit, parent=h)
    if bow:
        mk_sphere("DBowC", 0.048, 10, 8, m_gold, loc=(0, -0.315, 0.50), parent=h)
        for s in (-1, 1):
            mk_sphere(f"DBowL{s}", 0.082, 12, 8, m_gold, loc=(s * 0.095, -0.305, 0.51), scale=(1.2, 0.5, 0.72), parent=h)


def build_elf_kart(filename, body_col, trim_col, hair_col, floppy=False, bow=False, underglow=None):
    clear_scene()
    m_body = make_mat("KartBody", body_col, rough=0.22, metal=0.25, coat=0.75)
    m_trim = make_mat("KartTrim", trim_col, rough=0.18, metal=0.88)
    m_dark = make_mat("KartDark", (0.09, 0.10, 0.14), rough=0.52, metal=0.3)
    m_tire = make_mat("KartTire", (0.07, 0.07, 0.09), rough=0.78)
    m_chrome = make_mat("KartChrome", (0.85, 0.90, 0.96), rough=0.12, metal=0.95)
    m_head = make_mat("KartHeadL", (1.0, 0.94, 0.72), rough=0.05, emit=(1.0, 0.90, 0.55), emit_strength=3.8)
    m_tail = make_mat("KartTailL", (1.0, 0.12, 0.15), rough=0.05, emit=(1.0, 0.10, 0.12), emit_strength=3.6)

    root = mk_empty("KartRoot")
    # Aerodynamic Formula-Sleigh Sculpted Chassis!
    mk_box("Chassis", (1.42, 2.55, 0.56), m_body, loc=(0, 0.05, 0.56), bevel=0.16, parent=root)
    mk_box("NoseCone", (1.16, 1.05, 0.42), m_body, loc=(0, -1.35, 0.50), rot=(0.12, 0, 0), bevel=0.14, parent=root)
    # Golden racing trim strip + curled sleigh bumper runners!
    mk_box("HoodStripe", (0.28, 1.55, 0.06), m_trim, loc=(0, -1.05, 0.78), rot=(0.12, 0, 0), bevel=0.02, parent=root)
    for s in (-1, 1):
        mk_tube(f"Runner{s}",
                [(s * 0.82, 1.25, 0.18), (s * 0.82, 0.0, 0.16), (s * 0.82, -1.35, 0.20),
                 (s * 0.76, -1.92, 0.52), (s * 0.66, -1.80, 0.86)],
                [0.065] * 5, 10, m_trim, parent=root)
        # Dual upturned chrome turbo exhaust pipes at rear (+Y)!
        mk_cyl(f"Pipe{s}", 0.11, 0.14, 0.85, 14, m_chrome, loc=(s * 0.42, 1.38, 0.82), rot=(math.radians(-58), 0, 0), parent=root)
        # Glowing headlights (-Y) & brake lights (+Y)
        mk_sphere(f"HeadL{s}", 0.12, 12, 10, m_head, loc=(s * 0.44, -1.82, 0.58), scale=(1, 0.55, 1), parent=root)
        mk_box(f"TailL{s}", (0.28, 0.08, 0.12), m_tail, loc=(s * 0.44, 1.34, 0.62), bevel=0.02, parent=root)

    # Rear racing spoiler wing!
    for s in (-1, 1):
        mk_box(f"WingStrut{s}", (0.08, 0.16, 0.48), m_dark, loc=(s * 0.52, 1.12, 1.04), rot=(-0.22, 0, 0), parent=root)
    mk_box("WingBlade", (1.68, 0.36, 0.08), m_trim if bow else m_body, loc=(0, 1.20, 1.28), rot=(0.14, 0, 0), bevel=0.03, parent=root)

    # Bucket seat + steering column + steering wheel
    mk_box("SeatBack", (0.92, 0.18, 0.68), m_dark, loc=(0, 0.58, 1.02), rot=(-0.18, 0, 0), bevel=0.06, parent=root)
    mk_cyl("SteerCol", 0.05, 0.05, 0.52, 10, m_chrome, loc=(0, -0.58, 0.92), rot=(math.radians(52), 0, 0), parent=root)
    mk_torus("SteerWheel", 0.22, 0.038, 18, 10, m_dark, loc=(0, -0.38, 1.09), rot=(math.radians(52), 0, 0), parent=root)

    # 4 Chunky Racing Tires + Metallic Hubcaps!
    for wx, wy, r in [(-0.88, -1.02, 0.34), (0.88, -1.02, 0.34), (-0.96, 0.88, 0.40), (0.96, 0.88, 0.40)]:
        w = mk_empty(f"W_{wx:.1f}_{wy:.1f}", loc=(wx, wy, r), parent=root)
        mk_cyl("Tire", r, r, 0.34, 20, m_tire, rot=(0, math.pi / 2, 0), parent=w)
        mk_cyl("Hub", r * 0.56, r * 0.56, 0.37, 16, m_trim, rot=(0, math.pi / 2, 0), parent=w)

    if underglow:
        m_ug = make_mat("UnderGlow", underglow, rough=0.1, emit=underglow, emit_strength=3.2)
        mk_box("GlowStrip", (1.28, 2.2, 0.06), m_ug, loc=(0, 0, 0.24), parent=root)

    add_seated_elf(root, hair_col, floppy=floppy, bow=bow)
    export_glb(filename)


def build_roomba_kart():
    clear_scene()
    m_ch = make_mat("RKM", (0.20, 0.22, 0.28), rough=0.22, metal=0.82, coat=0.4)
    m_dk = make_mat("RKD", (0.08, 0.09, 0.12), rough=0.45, metal=0.4)
    m_gold = make_mat("RKG", (0.98, 0.76, 0.16), rough=0.16, metal=0.92)
    m_led = make_mat("RKL", (1.0, 0.08, 0.12), rough=0.05, emit=(1.0, 0.08, 0.12), emit_strength=4.2)
    m_thr = make_mat("RKT", (0.2, 0.85, 1.0), rough=0.05, emit=(0.2, 0.85, 1.0), emit_strength=3.8)
    m_tire = make_mat("RKTire", (0.06, 0.06, 0.08), rough=0.8)

    root = mk_empty("KartRoot")
    mk_cyl("Body", 1.24, 1.32, 0.46, 30, m_ch, loc=(0, 0, 0.46), parent=root)
    mk_cyl("TopDeck", 1.02, 1.08, 0.14, 30, m_dk, loc=(0, 0, 0.72), parent=root)
    mk_torus("Bumper", 1.28, 0.12, 30, 10, m_dk, loc=(0, 0, 0.36), parent=root)
    mk_box("Visor", (0.95, 0.22, 0.16), m_led, loc=(0, -1.24, 0.52), bevel=0.04, parent=root)
    # Huge Royal Crown + twin racing thrusters!
    mk_cyl("Crown", 0.56, 0.46, 0.36, 18, m_gold, loc=(0, 0.05, 0.96), parent=root)
    for k in range(6):
        a = k * math.pi / 3
        mk_cyl(f"Spk{k}", 0.12, 0.015, 0.32, 8, m_gold, loc=(math.cos(a) * 0.48, 0.05 + math.sin(a) * 0.48, 1.25), parent=root)
    for s in (-1, 1):
        mk_cyl(f"Boost{s}", 0.22, 0.18, 0.95, 14, m_gold, loc=(s * 0.62, 1.15, 0.65), rot=(math.pi / 2, 0, 0), parent=root)
        mk_sphere(f"Core{s}", 0.16, 10, 8, m_thr, loc=(s * 0.62, 1.62, 0.65), parent=root)
    for wx, wy in [(-1.12, -0.72), (1.12, -0.72), (-1.18, 0.75), (1.18, 0.75)]:
        mk_cyl(f"RW_{wx}", 0.36, 0.36, 0.32, 18, m_tire, loc=(wx, wy, 0.36), rot=(0, math.pi / 2, 0), parent=root)
        mk_cyl(f"RH_{wx}", 0.20, 0.20, 0.35, 14, m_gold, loc=(wx, wy, 0.36), rot=(0, math.pi / 2, 0), parent=root)
    export_glb("kart_roomba.glb")


# ============================================================================
# TRACK HERO PROPS & ITEMS PACK (track_props.glb)
# ============================================================================
def build_track_props():
    clear_scene()
    m_red = make_mat("PRed", (0.82, 0.06, 0.10), rough=0.28, coat=0.45)
    m_wht = make_mat("PWhite", (0.96, 0.97, 1.0), rough=0.55)
    m_gold = make_mat("PGold", (0.98, 0.76, 0.16), rough=0.18, metal=0.9)
    m_cyan = make_mat("PCyan", (0.18, 0.82, 1.0), rough=0.12, coat=0.8, emit=(0.15, 0.72, 1.0), emit_strength=1.5)
    m_qglow = make_mat("QGlow", (1.0, 0.86, 0.22), rough=0.05, emit=(1.0, 0.82, 0.18), emit_strength=3.2)
    m_pine = make_mat("PPine", (0.05, 0.30, 0.13), rough=0.78)
    m_bark = make_mat("PBark", (0.24, 0.13, 0.06), rough=0.9)
    m_coal = make_mat("PCoal", (0.10, 0.10, 0.13), rough=0.65)
    m_ember = make_mat("PEmber", (1.0, 0.25, 0.05), rough=0.1, emit=(1.0, 0.28, 0.04), emit_strength=3.5)
    m_cake = make_mat("PCake", (0.48, 0.24, 0.10), rough=0.72)
    m_cherry = make_mat("PCherry", (0.98, 0.08, 0.16), rough=0.15, emit=(0.95, 0.08, 0.16), emit_strength=2.4)
    m_ice = make_mat("PIce", (0.55, 0.92, 1.0), rough=0.06, coat=0.95, emit=(0.28, 0.78, 1.0), emit_strength=1.2)

    # 1) Prop_itembox: Faceted holographic Mario Kart ? Cube!
    ib = mk_empty("Prop_itembox")
    mk_box("IBCore", (1.42, 1.42, 1.42), m_cyan, bevel=0.16, parent=ib)
    mk_box("IBFrame1", (1.56, 0.22, 1.56), m_qglow, bevel=0.04, parent=ib)
    mk_box("IBFrame2", (0.22, 1.56, 1.56), m_qglow, bevel=0.04, parent=ib)
    mk_box("IBFrame3", (1.56, 1.56, 0.22), m_qglow, bevel=0.04, parent=ib)

    # 2) Prop_tree: Layered Snow-Draped Pine Tree
    tr = mk_empty("Prop_tree")
    mk_cyl("TrBark", 0.45, 0.20, 3.6, 10, m_bark, loc=(0, 0, 1.8), parent=tr)
    rng = random.Random(19)
    for ti, (z, rad, h) in enumerate([(2.2, 2.7, 2.2), (3.8, 2.1, 2.0), (5.3, 1.5, 1.8), (6.6, 0.9, 1.5)]):
        bm = bmesh.new()
        top = bm.verts.new((0, 0, z + h))
        ring = [bm.verts.new((math.cos(2 * math.pi * i / 12 + ti * .4) * rad * (1.16 if i % 2 == 0 else 0.78),
                              math.sin(2 * math.pi * i / 12 + ti * .4) * rad * (1.16 if i % 2 == 0 else 0.78), z)) for i in range(12)]
        for i in range(12):
            bm.faces.new((top, ring[i], ring[(i + 1) % 12]))
        mk_mesh(f"TT{ti}", bm, m_pine, parent=tr, smooth=False)
        mk_cyl(f"TS{ti}", rad * 0.72, 0.05, h * 0.62, 12, m_wht, loc=(0, 0, z + h * 0.72), parent=tr, smooth=True)

    # 3) Prop_gift: Sculpted Glossy Wrapped Present
    gf = mk_empty("Prop_gift")
    mk_box("GfBox", (2.6, 2.6, 2.6), m_red, loc=(0, 0, 1.3), bevel=0.14, parent=gf)
    mk_box("GfRib1", (2.72, 0.42, 2.72), m_gold, loc=(0, 0, 1.3), bevel=0.04, parent=gf)
    mk_box("GfRib2", (0.42, 2.72, 2.72), m_gold, loc=(0, 0, 1.3), bevel=0.04, parent=gf)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        mk_sphere(f"GfBow{k}", 0.42, 12, 8, m_gold, loc=(math.cos(a) * 0.48, math.sin(a) * 0.48, 2.8), rot=(0, 0, a), scale=(1.3, 0.6, 0.7), parent=gf)

    # 4) Prop_shell: Glowing Coal Shell
    sh = mk_empty("Prop_shell")
    mk_sphere("ShCore", 0.82, 14, 10, m_coal, loc=(0, 0, 0.8), parent=sh)
    mk_torus("ShRing", 0.80, 0.14, 18, 8, m_ember, loc=(0, 0, 0.8), parent=sh)

    # 5) Prop_fruitcake: Homing Fruitcake with glowing candied cherries!
    fc = mk_empty("Prop_fruitcake")
    mk_box("FcLoaf", (1.2, 1.5, 0.9), m_cake, loc=(0, 0, 0.6), bevel=0.18, parent=fc)
    mk_box("FcFrost", (1.1, 1.4, 0.22), m_wht, loc=(0, 0, 1.05), bevel=0.08, parent=fc)
    for cx, cy in [(-0.3, -0.35), (0.3, -0.2), (0.0, 0.35)]:
        mk_sphere(f"FcCh_{cx}", 0.16, 10, 8, m_cherry, loc=(cx, cy, 1.22), parent=fc)

    # 6) Prop_ice: Faceted Slick Ice Cube
    ic = mk_empty("Prop_ice")
    mk_box("IcCube", (1.65, 1.65, 1.15), m_ice, loc=(0, 0, 0.58), bevel=0.18, parent=ic)

    export_glb("track_props.glb")


def render_preview():
    clear_scene()
    for fn, loc in [
        ("kart_logan.glb", (-3.8, 0, 0)),
        ("kart_ellie.glb", (-1.2, 0, 0)),
        ("kart_valarie.glb", (1.4, 0, 0)),
        ("kart_roomba.glb", (4.2, 0, 0)),
    ]:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, fn))
        for o in set(bpy.data.objects) - before:
            if o.parent is None:
                o.location = (o.location.x + loc[0], o.location.y + loc[1], o.location.z + loc[2])
    m_gr = make_mat("G", (0.12, 0.16, 0.28), rough=0.35)
    mk_box("Floor", (30, 30, 0.2), m_gr, loc=(0, 0, -0.1))
    sun = bpy.data.lights.new("S", "SUN")
    sun.energy = 3.2
    so = bpy.data.objects.new("S", sun)
    so.rotation_euler = (math.radians(52), 0, math.radians(-30))
    link(so)
    cam_d = bpy.data.cameras.new("C")
    cam_d.lens = 38
    cam_o = bpy.data.objects.new("C", cam_d)
    cam_o.location = (0.2, -9.0, 3.0)
    cam_o.rotation_euler = (math.radians(78), 0, 0)
    link(cam_o)
    bpy.context.scene.camera = cam_o
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items] else "CYCLES"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 640
    sc.render.filepath = "/Users/glass/.gemini/antigravity/brain/a0fbf364-44e1-48b7-9fac-612a5cf7af50/scratch/sleigh_kart_preview.png"
    os.makedirs(os.path.dirname(sc.render.filepath), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print("PREVIEW_RENDERED:", sc.render.filepath)


def main():
    build_elf_kart("kart_logan.glb", body_col=(0.80, 0.05, 0.08), trim_col=(0.98, 0.76, 0.16), hair_col=(0.14, 0.06, 0.03), floppy=False, bow=False, underglow=(1.0, 0.25, 0.2))
    build_elf_kart("kart_ellie.glb", body_col=(0.06, 0.58, 0.36), trim_col=(1.0, 0.45, 0.55), hair_col=(0.14, 0.06, 0.03), floppy=True, bow=False, underglow=(0.2, 1.0, 0.65))
    build_elf_kart("kart_valarie.glb", body_col=(0.12, 0.36, 0.88), trim_col=(0.98, 0.78, 0.18), hair_col=(0.28, 0.12, 0.05), floppy=False, bow=True, underglow=(0.3, 0.75, 1.0))
    build_roomba_kart()
    build_track_props()
    render_preview()


if __name__ == "__main__":
    main()
