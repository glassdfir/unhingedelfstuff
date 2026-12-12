"""
Headless Blender 5.3 asset pipeline for FIVE NIGHTS ON THE SHELF (AAA 3D Edition).
Sculpts and exports the 3D Security Office, 6 3D CCTV House Rooms, and
articulated FNAF-lit Elf-on-the-Shelf & Roomba King models into
five-nights-on-the-shelf/assets/*.glb.

Usage:
  /Applications/Blender.app/Contents/MacOS/blender --background --python tools/build_fnots_assets.py
"""
import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "five-nights-on-the-shelf", "assets")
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


def mk_torus(name, R=0.5, r=0.1, maj=22, min_s=10, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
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


def mk_tube(name, points, radii, seg=12, mat=None, parent=None, cap_end=True):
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
    print(f"EXPORTED {filename:24s} ({kb:6.1f} KB)")


# ============================================================================
# 1. 3D SECURITY OFFICE (Blender +Y = front desk wall, -Y = camera behind desk)
# In Three.js: +Y up, -Z = looking at front desk wall!
# ============================================================================
def build_office():
    clear_scene()
    m_wall = make_mat("OffWall", (0.12, 0.14, 0.20), rough=0.82)
    m_wain = make_mat("OffWain", (0.20, 0.11, 0.07), rough=0.68)
    m_floor = make_mat("OffFloor", (0.16, 0.10, 0.07), rough=0.72)
    m_rug = make_mat("OffRug", (0.42, 0.06, 0.09), rough=0.92)
    m_desk = make_mat("OffDesk", (0.26, 0.14, 0.08), rough=0.45, coat=0.2)
    m_steel = make_mat("OffSteel", (0.24, 0.28, 0.34), rough=0.35, metal=0.78)
    m_steel_dk = make_mat("OffSteelDk", (0.12, 0.14, 0.18), rough=0.42, metal=0.65)
    m_red = make_mat("OffRed", (0.72, 0.06, 0.08), rough=0.4)
    m_gold = make_mat("OffGold", (0.94, 0.72, 0.18), rough=0.22, metal=0.88)
    m_crt = make_mat("OffCRT", (0.06, 0.28, 0.36), rough=0.12, emit=(0.14, 0.72, 0.92), emit_strength=1.8)
    m_lamp = make_mat("OffLamp", (1.0, 0.85, 0.55), rough=0.1, emit=(1.0, 0.82, 0.45), emit_strength=3.6)
    m_fur = make_mat("RudFur", (0.42, 0.22, 0.11), rough=0.82)
    m_ant = make_mat("RudAnt", (0.22, 0.11, 0.06), rough=0.75)
    m_nose = make_mat("RudNose", (1.0, 0.08, 0.10), rough=0.1, coat=0.8, emit=(1.0, 0.08, 0.10), emit_strength=3.2)
    m_blk = make_mat("OffBlk", (0.04, 0.04, 0.05), rough=0.35)
    m_bulbs = [
        make_mat("OBR", (1, 0.12, 0.16), rough=0.1, emit=(1, 0.12, 0.16), emit_strength=3.6),
        make_mat("OBG", (0.12, 1, 0.36), rough=0.1, emit=(0.12, 1, 0.36), emit_strength=3.6),
        make_mat("OBY", (1, 0.84, 0.18), rough=0.1, emit=(1, 0.84, 0.18), emit_strength=3.6),
        make_mat("OBB", (0.18, 0.75, 1), rough=0.1, emit=(0.18, 0.75, 1), emit_strength=3.6),
    ]

    root = mk_empty("OfficeRoot")
    # Floor, Rug, Ceiling, Back Wall (at +Y = 3.2 -> Three.js Z = -3.2)
    mk_box("Floor", (10.5, 8.0, 0.2), m_floor, loc=(0, 1.0, -0.1), parent=root)
    mk_box("Rug", (5.2, 3.6, 0.04), m_rug, loc=(0, 0.4, 0.02), bevel=0.015, parent=root)
    mk_box("Ceiling", (10.5, 8.0, 0.2), m_wall, loc=(0, 1.0, 3.7), parent=root)
    # Front wall (+Y = 3.2) spanning cleanly between Left & Right doorframes (X = -2.1 to +2.1)
    mk_box("FrontWall", (4.2, 0.28, 3.8), m_wall, loc=(0, 3.2, 1.85), parent=root)
    mk_box("FrontWain", (4.2, 0.34, 1.15), m_wain, loc=(0, 3.16, 0.58), parent=root)
    # Side angled hallway walls flanking Left (-X) and Right (+X) doorways!
    for sx in (-1, 1):
        # Wall pillar outside doorway
        mk_box(f"OuterWall{sx}", (0.35, 6.2, 3.8), m_wall, loc=(sx * 4.5, 0.8, 1.85), parent=root)
        # Hallway back wall behind doorway so spotlights reveal hallway depth!
        mk_box(f"HallBack{sx}", (3.4, 0.25, 3.8), m_wall, loc=(sx * 3.8, 5.4, 1.85), parent=root)
        mk_box(f"HallFloor{sx}", (3.4, 3.4, 0.2), m_floor, loc=(sx * 3.8, 4.2, -0.1), parent=root)
        # Heavy Steel Door Frame (doorway centered at X = sx*2.85, Y = 2.65, width=1.65, height=2.65)
        mk_box(f"FrameTop{sx}", (2.0, 0.45, 0.95), m_steel_dk, loc=(sx * 3.1, 2.75, 3.22), parent=root)
        mk_box(f"FrameIn{sx}", (0.28, 0.45, 2.8), m_steel_dk, loc=(sx * 2.15, 2.75, 1.4), parent=root)
        mk_box(f"FrameOut{sx}", (0.28, 0.45, 2.8), m_steel_dk, loc=(sx * 4.05, 2.75, 1.4), parent=root)
        # Glowing Wall Switch Plate beside door!
        mk_box(f"SwitchBox{sx}", (0.22, 0.10, 0.44), m_steel, loc=(sx * 1.92, 2.95, 1.45), bevel=0.02, parent=root)

    # Animated Hydraulic Steel Blast Doors (DoorL at -X, DoorR at +X, raised when open!)
    for sx, dname in [(-1, "DoorL"), (1, "DoorR")]:
        dg = mk_empty(dname, loc=(sx * 3.1, 2.75, 2.75), parent=root)
        mk_box(f"{dname}_Slab", (1.76, 0.22, 2.75), m_steel, loc=(0, 0, -1.375), bevel=0.03, parent=dg)
        for rz in (-0.4, -1.0, -1.6, -2.2):
            mk_box(f"{dname}_Rib{rz}", (1.68, 0.28, 0.14), m_steel_dk, loc=(0, 0, rz), parent=dg)
        mk_box(f"{dname}_Stripe", (1.72, 0.26, 0.24), m_red, loc=(0, 0, -2.56), parent=dg)

    # Security Desk (centered at Y = 2.15, top at Z = 0.96)
    mk_box("DeskTop", (3.25, 1.15, 0.12), m_desk, loc=(0, 2.20, 0.96), bevel=0.03, parent=root)
    for sx in (-1.42, 1.42):
        mk_box(f"DeskLeg{sx}", (0.22, 0.98, 0.94), m_wain, loc=(sx, 2.20, 0.47), bevel=0.02, parent=root)
    mk_box("DeskModesty", (2.75, 0.08, 0.72), m_wain, loc=(0, 2.55, 0.56), parent=root)

    # Stacked Retro Security CRT Monitors on Desk Left!
    for mx, mz, sc in [(-1.02, 1.28, 1.0), (-0.42, 1.24, 0.82), (-0.82, 1.72, 0.74)]:
        mk_box(f"CRT_{mx}", (0.56 * sc, 0.44 * sc, 0.46 * sc), m_steel_dk, loc=(mx, 2.38, mz), rot=(0, 0, 0.14), bevel=0.03, parent=root)
        mk_box(f"Scr_{mx}", (0.44 * sc, 0.06, 0.34 * sc), m_crt, loc=(mx + 0.02, 2.16, mz), rot=(0, 0, 0.14), parent=root)

    # Spinning 3D FNAF Desk Fan (Right side of desk, blades rotate in Three.js!)
    fan = mk_empty("DeskFan", loc=(0.98, 2.15, 1.02), parent=root)
    mk_cyl("FanBase", 0.20, 0.14, 0.08, 16, m_steel_dk, loc=(0, 0, 0.04), parent=fan)
    mk_cyl("FanNeck", 0.04, 0.04, 0.28, 10, m_steel, loc=(0, 0, 0.20), parent=fan)
    mk_torus("FanCage", 0.24, 0.022, 20, 8, m_steel, loc=(0, -0.04, 0.42), rot=(math.pi / 2, 0, 0), parent=fan)
    blades = mk_empty("FanBlades", loc=(0, -0.05, 0.42), parent=fan)
    mk_sphere("FanHub", 0.055, 10, 8, m_steel_dk, parent=blades)
    for k in range(4):
        a = k * math.pi / 2
        mk_box(f"Blade{k}", (0.075, 0.015, 0.19), m_steel,
               loc=(math.cos(a) * 0.11, 0, math.sin(a) * 0.11), rot=(0.25, a, 0), bevel=0.008, parent=blades)

    # Steaming Holiday Cocoa Mug + Warm Desk Lamp
    mk_cyl("Mug", 0.085, 0.08, 0.18, 14, m_red, loc=(0.48, 1.92, 1.11), parent=root)
    mk_torus("MugH", 0.055, 0.016, 12, 8, m_red, loc=(0.56, 1.92, 1.11), rot=(math.pi / 2, 0, 0), parent=root)
    mk_cyl("LampBase", 0.14, 0.10, 0.06, 12, m_gold, loc=(1.32, 2.42, 1.05), parent=root)
    mk_cyl("LampStem", 0.025, 0.025, 0.46, 8, m_gold, loc=(1.32, 2.42, 1.28), parent=root)
    mk_cyl("LampShade", 0.22, 0.10, 0.22, 14, m_lamp, loc=(1.32, 2.42, 1.56), parent=root)

    # Sculpted 3D Boopable Rudolph Plush sitting dead-center on desk!
    rud = mk_empty("Rudolph", loc=(0.06, 1.96, 1.02), parent=root)
    mk_sphere("RudBody", 0.14, 16, 12, m_fur, loc=(0, 0, 0.12), scale=(1.0, 0.9, 1.1), parent=rud)
    mk_sphere("RudHead", 0.15, 18, 14, m_fur, loc=(0, -0.02, 0.32), parent=rud)
    mk_sphere("RudSnout", 0.075, 14, 10, m_fur, loc=(0, -0.15, 0.29), scale=(1.1, 0.9, 0.85), parent=rud)
    mk_sphere("RudNose", 0.048, 14, 10, m_nose, loc=(0, -0.22, 0.30), parent=rud)
    for s in (-1, 1):
        mk_sphere(f"RudEye{s}", 0.024, 10, 8, m_blk, loc=(s * 0.058, -0.14, 0.36), parent=rud)
        mk_tube(f"RudAnt{s}", [(s * 0.07, 0.0, 0.44), (s * 0.14, 0.0, 0.56), (s * 0.19, -0.03, 0.62)], [0.018, 0.014, 0.008], 8, m_ant, parent=rud)
    mk_torus("RudScarf", 0.12, 0.036, 16, 8, m_red, loc=(0, 0, 0.21), parent=rud)

    # Glowing Holiday String Lights draped across front office wall!
    for i in range(13):
        t = i / 12
        x = -3.0 + t * 6.0
        z = 3.25 - math.sin(t * math.pi) * 0.35
        mk_sphere(f"OffBulb{i}", 0.065, 8, 6, m_bulbs[i % 4], loc=(x, 3.02, z), parent=root)

    export_glb("fnots_office.glb")


# ============================================================================
# 2. SIX 3D CCTV HOUSE ROOMS (Each placed at a clean offset in fnots_rooms.glb!)
# ============================================================================
def build_rooms():
    clear_scene()
    m_wall = make_mat("RmWall", (0.14, 0.16, 0.20), rough=0.85)
    m_floor = make_mat("RmFloor", (0.20, 0.12, 0.08), rough=0.75)
    m_brick = make_mat("RmBrick", (0.36, 0.13, 0.10), rough=0.9)
    m_wood = make_mat("RmWood", (0.28, 0.15, 0.08), rough=0.65)
    m_ember = make_mat("RmEmber", (1.0, 0.35, 0.08), rough=0.1, emit=(1.0, 0.32, 0.05), emit_strength=3.2)
    m_red = make_mat("RmRed", (0.72, 0.06, 0.08), rough=0.5)
    m_wht = make_mat("RmWht", (0.94, 0.94, 0.96), rough=0.7)
    m_pine = make_mat("RmPine", (0.04, 0.26, 0.11), rough=0.78)
    m_gold = make_mat("RmGold", (0.95, 0.75, 0.18), rough=0.2, metal=0.85, emit=(0.95, 0.72, 0.14), emit_strength=1.2)
    m_tile = make_mat("RmTile", (0.22, 0.24, 0.28), rough=0.4)
    m_cab = make_mat("RmCab", (0.16, 0.22, 0.26), rough=0.5)
    m_dock = make_mat("RmDock", (1.0, 0.08, 0.10), rough=0.1, emit=(1.0, 0.08, 0.10), emit_strength=3.4)
    m_orbs = [
        make_mat("ROrbR", (1, 0.12, 0.15), rough=0.1, emit=(1, 0.12, 0.15), emit_strength=2.8),
        make_mat("ROrbB", (0.15, 0.75, 1), rough=0.1, emit=(0.15, 0.75, 1), emit_strength=2.8),
        make_mat("ROrbY", (1, 0.85, 0.2), rough=0.1, emit=(1, 0.85, 0.2), emit_strength=2.8),
    ]

    def room_shell(name, ox):
        g = mk_empty(name, loc=(ox, 0, 0))
        mk_box(f"{name}_Fl", (8, 8, 0.2), m_floor, loc=(0, 0, -0.1), parent=g)
        mk_box(f"{name}_Bk", (8, 0.25, 4.5), m_wall, loc=(0, 3.8, 2.2), parent=g)
        mk_box(f"{name}_L", (0.25, 8, 4.5), m_wall, loc=(-3.9, 0, 2.2), parent=g)
        mk_box(f"{name}_R", (0.25, 8, 4.5), m_wall, loc=(3.9, 0, 2.2), parent=g)
        return g

    # CAM 1A (X = 20): THE MANTEL SHELF
    r0 = room_shell("Room_0", 20)
    mk_box("Fireplace", (4.6, 1.3, 3.4), m_brick, loc=(0, 3.1, 1.7), bevel=0.05, parent=r0)
    mk_box("Firebox", (2.0, 0.9, 1.25), m_ember, loc=(0, 2.55, 0.65), parent=r0)
    mk_box("Mantel", (5.2, 1.55, 0.24), m_wood, loc=(0, 3.0, 1.78), bevel=0.04, parent=r0)
    for sx in (-1.5, 0.0, 1.5):
        mk_box(f"Stock{sx}", (0.34, 0.12, 0.68), m_red, loc=(sx, 2.22, 1.35), bevel=0.04, parent=r0)
        mk_box(f"StockC{sx}", (0.38, 0.14, 0.14), m_wht, loc=(sx, 2.22, 1.66), parent=r0)

    # CAM 1B (X = 40): CHRISTMAS TREE
    r1 = room_shell("Room_1", 40)
    mk_cyl("TrTrunk", 0.32, 0.22, 1.2, 10, m_wood, loc=(0, 2.2, 0.6), parent=r1)
    for k in range(4):
        mk_cyl(f"TrTier{k}", 1.85 - k * 0.38, 0.12, 1.45, 12, m_pine, loc=(0, 2.2, 1.55 + k * 0.82), parent=r1, smooth=False)
    for i in range(15):
        u = i / 15
        a = i * 2.4
        rr = 1.6 - u * 1.2
        mk_sphere(f"TrOrb{i}", 0.11, 8, 6, m_orbs[i % 3], loc=(math.cos(a) * rr, 2.2 + math.sin(a) * rr, 1.1 + u * 2.7), parent=r1)
    mk_sphere("TrStar", 0.24, 10, 8, m_gold, loc=(0, 2.2, 4.4), parent=r1)

    # CAM 2A (X = 60): KITCHEN COUNTER
    r2 = room_shell("Room_2", 60)
    mk_box("Counter", (6.8, 1.4, 1.1), m_cab, loc=(0, 2.9, 0.55), bevel=0.03, parent=r2)
    mk_box("CounterTop", (7.0, 1.5, 0.12), m_tile, loc=(0, 2.9, 1.15), bevel=0.02, parent=r2)
    mk_box("UpperCab", (6.4, 0.85, 1.2), m_cab, loc=(0, 3.25, 3.1), bevel=0.03, parent=r2)
    mk_sphere("FlourSpill", 0.95, 14, 8, m_wht, loc=(-0.6, 2.65, 1.22), scale=(1.4, 0.65, 0.08), parent=r2)
    mk_cyl("CookieJar", 0.26, 0.26, 0.42, 14, m_red, loc=(1.7, 2.6, 1.42), parent=r2)

    # CAM 2B (X = 80): LEFT HALLWAY
    r3 = room_shell("Room_3", 80)
    for sy in (-1.2, 1.4):
        mk_box(f"HFrameL{sy}", (0.12, 0.95, 1.15), m_wood, loc=(-3.72, sy, 2.15), parent=r3)
        mk_box(f"HFrameR{sy}", (0.12, 0.95, 1.15), m_wood, loc=(3.72, sy, 2.15), parent=r3)
    mk_box("HallDoorEnd", (1.6, 0.22, 2.6), m_wood, loc=(0, 3.62, 1.3), parent=r3)

    # CAM 3A (X = 100): DINING ROOM + ROOMBA CHARGING DOCK!
    r4 = room_shell("Room_4", 100)
    mk_box("DiningTable", (3.2, 1.6, 0.14), m_wood, loc=(0, 2.4, 1.05), bevel=0.04, parent=r4)
    for sx in (-1.4, 1.4):
        for sy in (1.8, 3.0):
            mk_cyl(f"TLeg_{sx}_{sy}", 0.08, 0.08, 1.02, 8, m_wood, loc=(sx, sy, 0.51), parent=r4)
    mk_box("DockBase", (1.5, 0.55, 0.24), m_tile, loc=(0, 1.2, 0.12), bevel=0.04, parent=r4)
    mk_box("DockGlow", (1.1, 0.12, 0.14), m_dock, loc=(0, 0.92, 0.16), parent=r4)

    # CAM 3B (X = 120): RIGHT CORRIDOR + PRESENT STACKS!
    r5 = room_shell("Room_5", 120)
    for px, py, pz, s, m in [(-2.2, 2.2, 0.6, 1.2, m_red), (-2.1, 2.3, 1.55, 0.85, m_pine),
                             (2.2, 1.8, 0.55, 1.1, m_pine), (2.3, 1.9, 1.45, 0.75, m_red)]:
        mk_box(f"RGift_{px}_{pz}", (s, s, s), m, loc=(px, py, pz), bevel=0.05, parent=r5)

    export_glb("fnots_rooms.glb")


# ============================================================================
# 3. HAUNTED ELF-ON-THE-SHELF & ROOMBA KING CHARACTERS (fnots_chars.glb)
# Creepy bright-blue glowing iris eyes + tilted head pivots!
# ============================================================================
def build_chars():
    clear_scene()
    m_suit = make_mat("CSuit", (0.76, 0.04, 0.06), rough=0.45, coat=0.18)
    m_wht = make_mat("CWht", (0.96, 0.95, 0.92), rough=0.6)
    m_skin = make_mat("CSkin", (0.92, 0.64, 0.50), rough=0.44, coat=0.08)
    m_cheek = make_mat("CCheek", (0.86, 0.34, 0.36), rough=0.55)
    m_blk = make_mat("CBlk", (0.015, 0.015, 0.025), rough=0.06, coat=0.85)
    m_eye = make_mat("CEyeGlow", (0.18, 0.78, 1.0), rough=0.05, emit=(0.20, 0.82, 1.0), emit_strength=3.6)
    m_glint = make_mat("CGlint", (1, 1, 1), rough=0.0, emit=(1, 1, 1), emit_strength=4.0)
    m_gold = make_mat("CGold", (0.96, 0.74, 0.16), rough=0.18, metal=0.9)
    m_mouth = make_mat("CMouth", (0.12, 0.03, 0.04), rough=0.4)

    def mk_elf(name, hair_col, floppy=False, bow=False):
        m_hair = make_mat(f"Hair_{name}", hair_col, rough=0.5, coat=0.16)
        root = mk_empty(name)
        for s in (-1, 1):
            mk_cyl(f"{name}_Leg{s}", 0.10, 0.085, 0.60, 14, m_suit, loc=(s * 0.14, 0, 0.30), parent=root)
            mk_cyl(f"{name}_Arm{s}", 0.085, 0.07, 0.50, 14, m_suit, loc=(s * 0.28, -0.04, 0.86), rot=(0.18, 0, s * 0.12), parent=root)
            mk_sphere(f"{name}_Mit{s}", 0.10, 12, 10, m_wht, loc=(s * 0.31, -0.10, 0.60), parent=root)
        mk_cyl(f"{name}_Torso", 0.22, 0.25, 0.58, 16, m_suit, loc=(0, 0, 0.88), scale=(1.04, 0.84, 1.0), parent=root)
        mk_torus(f"{name}_Collar", 0.22, 0.065, 20, 10, m_wht, loc=(0, 0, 1.17), scale=(1.15, 1.0, 0.72), parent=root)

        head = mk_empty("Head", loc=(0, 0, 1.22), parent=root)
        mk_sphere(f"{name}_Sk", 0.305, 22, 16, m_skin, loc=(0, 0, 0.27), parent=head)
        mk_sphere(f"{name}_Ns", 0.04, 10, 8, m_skin, loc=(0, -0.295, 0.245), parent=head)
        for s in (-1, 1):
            mk_sphere(f"{name}_Er{s}", 0.065, 10, 8, m_skin, loc=(s * 0.295, 0.02, 0.245), scale=(0.55, 0.78, 1.0), parent=head)
            mk_sphere(f"{name}_Ch{s}", 0.058, 10, 8, m_cheek, loc=(s * 0.155, -0.248, 0.185), scale=(1.1, 0.32, 0.85), parent=head)
            ex = s * 0.108
            # Haunted FNAF glossy dark sclera + glowing cyan pinprick pupils!
            mk_sphere(f"{name}_Es{s}", 0.075, 14, 10, m_blk, loc=(ex, -0.258, 0.285), scale=(1.0, 0.55, 1.18), parent=head)
            mk_sphere(f"{name}_Ei{s}", 0.036, 12, 10, m_eye, loc=(ex, -0.292, 0.284), parent=head)
            mk_sphere(f"{name}_Eg{s}", 0.014, 8, 6, m_glint, loc=(ex - 0.012, -0.312, 0.298), parent=head)
        # Wide eerie mischievous grin
        mk_tube(f"{name}_Grin", [(-0.11, -0.268, 0.165), (-0.05, -0.292, 0.135), (0.05, -0.292, 0.135), (0.11, -0.268, 0.165)],
                [0.014, 0.022, 0.022, 0.014], 8, m_mouth, parent=head)
        mk_sphere(f"{name}_Hr", 0.318, 20, 14, m_hair, loc=(0, 0.028, 0.30), scale=(1.02, 0.97, 0.96), parent=head)
        mk_torus(f"{name}_Br", 0.285, 0.082, 22, 12, m_wht, loc=(0, 0.03, 0.445), rot=(math.radians(-14), 0, 0), parent=head)
        pts = ([(0, 0.03, 0.46), (0, 0.15, 0.65), (0.04, 0.34, 0.80), (0.10, 0.58, 0.80), (0.14, 0.72, 0.64)]
               if floppy else [(0, 0.03, 0.46), (0, 0.07, 0.68), (0.02, 0.16, 0.90), (0.05, 0.28, 1.10)])
        rads = [0.275, 0.22, 0.155, 0.085, 0.014] if floppy else [0.275, 0.21, 0.13, 0.014]
        mk_tube(f"{name}_Ht", pts, rads, 18, m_suit, parent=head)
        if bow:
            mk_sphere(f"{name}_Bc", 0.048, 10, 8, m_gold, loc=(0, -0.32, 0.51), parent=head)
            for s in (-1, 1):
                mk_sphere(f"{name}_Bl{s}", 0.082, 12, 8, m_gold, loc=(s * 0.095, -0.31, 0.52), scale=(1.2, 0.5, 0.72), parent=head)

    mk_elf("Char_logan", (0.14, 0.06, 0.03), floppy=False, bow=False)
    mk_elf("Char_ellie", (0.14, 0.06, 0.03), floppy=True, bow=False)
    mk_elf("Char_valarie", (0.28, 0.12, 0.05), floppy=False, bow=True)

    # Char_roomba: Glowing-red Roomba King!
    m_ch = make_mat("RmCh", (0.18, 0.20, 0.26), rough=0.25, metal=0.8)
    m_led = make_mat("RmLed", (1.0, 0.06, 0.10), rough=0.05, emit=(1.0, 0.06, 0.10), emit_strength=4.5)
    rb = mk_empty("Char_roomba")
    mk_cyl("RbBody", 0.72, 0.76, 0.26, 24, m_ch, loc=(0, 0, 0.16), parent=rb)
    mk_box("RbVisor", (0.56, 0.16, 0.11), m_led, loc=(0, -0.72, 0.22), bevel=0.025, parent=rb)
    mk_cyl("RbCrown", 0.30, 0.24, 0.20, 14, m_gold, loc=(0, 0.02, 0.40), parent=rb)
    for k in range(6):
        a = k * math.pi / 3
        mk_cyl(f"RbSpk{k}", 0.065, 0.01, 0.18, 8, m_gold, loc=(math.cos(a) * 0.26, 0.02 + math.sin(a) * 0.26, 0.56), parent=rb)

    export_glb("fnots_chars.glb")


def render_preview():
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, "fnots_office.glb"))
    for o in bpy.data.objects:
        if o.name in ("DoorL", "DoorR"):
            o.location.z += 2.65
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, "fnots_chars.glb"))
    for o in set(bpy.data.objects) - before:
        if o.name == "Char_logan":
            o.location = (-3.1, 3.55, 0.0)
        elif o.name == "Char_valarie":
            o.location = (3.1, 3.55, 0.0)
        elif o.name in ("Char_ellie", "Char_roomba"):
            o.location = (99, 99, 0)

    # Moody FNAF Office Warm Desk Lamp + Left Hallway Flashlight!
    l1 = bpy.data.lights.new("DeskL", "POINT")
    l1.energy = 120; l1.color = (1.0, 0.78, 0.45)
    lo1 = bpy.data.objects.new("DeskL", l1); lo1.location = (1.2, 1.8, 1.9); link(lo1)
    l2 = bpy.data.lights.new("HallL", "POINT")
    l2.energy = 180; l2.color = (0.85, 0.92, 1.0)
    lo2 = bpy.data.objects.new("HallL", l2); lo2.location = (-3.1, 3.0, 2.2); link(lo2)

    cam_d = bpy.data.cameras.new("C"); cam_d.lens = 24
    cam_o = bpy.data.objects.new("C", cam_d)
    cam_o.location = (0, -1.65, 1.58)
    cam_o.rotation_euler = (math.radians(88), 0, 0)
    link(cam_o); bpy.context.scene.camera = cam_o
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items] else "CYCLES"
    sc.render.resolution_x = 1280; sc.render.resolution_y = 680
    sc.render.filepath = "/Users/glass/.gemini/antigravity/brain/a0fbf364-44e1-48b7-9fac-612a5cf7af50/scratch/fnots_preview.png"
    os.makedirs(os.path.dirname(sc.render.filepath), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print("PREVIEW_RENDERED:", sc.render.filepath)


def main():
    build_office()
    build_rooms()
    build_chars()
    render_preview()


if __name__ == "__main__":
    main()
