# LUMOKA COFFEE サンプル用：コーヒーカップの静止画を作る Blender スクリプト
# 使い方: blender -b -P render_cup.py -- <出力パス.png> [samples]
import bpy, bmesh, math, sys, random
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "//hero.png"
SAMPLES = int(argv[1]) if len(argv) > 1 else 160
random.seed(7)

# ---------- 初期化 ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1200
scene.render.film_transparent = False
scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
try:
    scene.view_settings.look = 'AgX - Punchy'
except Exception:
    pass

# ---------- 便利関数 ----------
def lathe(name, profile, steps=128):
    """(r, z) の輪郭を Z 軸まわりに回して回転体を作る"""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=math.tau, steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob

def spline(points, n):
    """Catmull-Rom で点列をなめらかにする"""
    out = []
    pts = [points[0]] + points + [points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = [Vector(p) for p in pts[i - 1:i + 3]]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)))
    out.append(tuple(points[-1]))
    return out

def subsurf(ob, lv=2):
    m = ob.modifiers.new("sub", 'SUBSURF'); m.levels = lv; m.render_levels = lv

def node(nt, kind, loc=(0, 0), **kw):
    n = nt.nodes.new(kind); n.location = loc
    for k, v in kw.items():
        if k in n.inputs:
            n.inputs[k].default_value = v
        else:
            setattr(n, k, v)
    return n

def bsdf_input(b, *names):
    for nm in names:
        if nm in b.inputs:
            return b.inputs[nm]
    return None

# ---------- 材質 ----------
def mat_ceramic():
    m = bpy.data.materials.new("ceramic"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.82, 0.77, 0.68, 1)
    b.inputs["Roughness"].default_value = 0.28
    c = bsdf_input(b, "Coat Weight", "Clearcoat")
    if c: c.default_value = 0.6
    cr = bsdf_input(b, "Coat Roughness", "Clearcoat Roughness")
    if cr: cr.default_value = 0.08
    # 鉄粉の斑点：細かいボロノイ距離をしきい値で点にする
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    vor = node(nt, "ShaderNodeTexVoronoi", (-700, 0)); vor.feature = 'F1'
    vor.inputs["Scale"].default_value = 3.4
    try: vor.inputs["Randomness"].default_value = 1.0
    except Exception: pass
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = node(nt, "ShaderNodeValToRGB", (-500, 0))
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.22, 0.12, 0.05, 1)
    ramp.color_ramp.elements[1].position = 0.1
    ramp.color_ramp.elements[1].color = (0.82, 0.77, 0.68, 1)
    ramp.color_ramp.interpolation = 'CONSTANT'
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    # 色むら
    noise = node(nt, "ShaderNodeTexNoise", (-700, -250)); noise.inputs["Scale"].default_value = 0.45
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    mix = node(nt, "ShaderNodeMixRGB", (-250, 0)); mix.blend_type = 'MULTIPLY'
    mix.inputs["Fac"].default_value = 0.18
    nt.links.new(ramp.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(noise.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    return m

def mat_clay():
    m = bpy.data.materials.new("clay"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.33, 0.17, 0.08, 1)
    b.inputs["Roughness"].default_value = 0.55
    return m

def mat_coffee():
    m = bpy.data.materials.new("coffee"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.0; b.inputs["IOR"].default_value = 1.33
    tc = node(nt, "ShaderNodeTexCoord", (-1000, 0))
    grad = node(nt, "ShaderNodeTexGradient", (-800, 0)); grad.gradient_type = 'SPHERICAL'
    mp = node(nt, "ShaderNodeMapping", (-900, 0))
    mp.inputs["Scale"].default_value = (0.235, 0.235, 0.235)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    noise = node(nt, "ShaderNodeTexNoise", (-800, -250))
    noise.inputs["Scale"].default_value = 2.2; noise.inputs["Detail"].default_value = 10.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    add = node(nt, "ShaderNodeMath", (-600, 0)); add.operation = 'MULTIPLY_ADD'
    add.inputs[1].default_value = 1.0
    nt.links.new(grad.outputs["Fac"], add.inputs[0])
    sub = node(nt, "ShaderNodeMath", (-650, -200)); sub.operation = 'MULTIPLY'
    sub.inputs[1].default_value = 0.18
    nt.links.new(noise.outputs["Fac"], sub.inputs[0])
    nt.links.new(sub.outputs[0], add.inputs[2])
    ramp = node(nt, "ShaderNodeValToRGB", (-400, 0))
    e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.006, 0.0025, 0.001, 1)
    e[1].position = 1.0; e[1].color = (0.03, 0.013, 0.005, 1)
    mid = e.new(0.85); mid.color = (0.012, 0.005, 0.002, 1)
    nt.links.new(add.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = node(nt, "ShaderNodeBump", (-300, -300)); bump.inputs["Strength"].default_value = 0.0
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m

def mat_slate():
    m = bpy.data.materials.new("slate"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.7
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    noise = node(nt, "ShaderNodeTexNoise", (-700, 0))
    noise.inputs["Scale"].default_value = 5.0; noise.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = node(nt, "ShaderNodeValToRGB", (-450, 0))
    ramp.color_ramp.elements[0].color = (0.016, 0.014, 0.012, 1)
    ramp.color_ramp.elements[1].color = (0.024, 0.021, 0.018, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    rr = node(nt, "ShaderNodeMapRange", (-450, -250))
    rr.inputs["To Min"].default_value = 0.62; rr.inputs["To Max"].default_value = 0.8
    nt.links.new(noise.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    bump = node(nt, "ShaderNodeBump", (-250, -350)); bump.inputs["Strength"].default_value = 0.02
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m

def mat_bean():
    m = bpy.data.materials.new("bean"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.11, 0.045, 0.015, 1)
    b.inputs["Roughness"].default_value = 0.35
    return m

CER, CLAY, COF, SLATE, BEAN = mat_ceramic(), mat_clay(), mat_coffee(), mat_slate(), mat_bean()
# コーヒーの地色は濃い焦げ茶で固定（グラデーションは使わない）
_cb = COF.node_tree.nodes['Principled BSDF']
for _l in list(_cb.inputs['Base Color'].links): COF.node_tree.links.remove(_l)
_cb.inputs['Base Color'].default_value = (0.006, 0.002, 0.0006, 1)

# ---------- 形 ----------
# カップ（高台 → 外側 → ふち → 内側）。単位は cm 相当
outer = spline([(0.0, 0.0), (2.7, 0.0), (2.9, 0.25), (3.3, 0.9), (4.3, 3.6), (4.75, 6.4), (4.85, 7.4)], 10)
inner = spline([(4.55, 7.4), (4.45, 6.4), (4.0, 3.8), (3.1, 1.3), (0.0, 0.8)], 10)
cup = lathe("cup", [(0.0, 0.25), (2.5, 0.25), (2.55, 0.0)] + outer[1:] + inner)
cup.data.materials.append(CER)

rim = bpy.data.objects.new("rim", bpy.data.meshes.new("rim"))
bpy.ops.mesh.primitive_torus_add(major_radius=4.70, minor_radius=0.16, major_segments=160, minor_segments=24, location=(0, 0, 7.4))
rim = bpy.context.active_object; rim.name = "rim"
for p in rim.data.polygons: p.use_smooth = True
rim.data.materials.append(CLAY)

bpy.ops.mesh.primitive_circle_add(vertices=128, radius=4.32, fill_type='NGON', location=(0, 0, 6.35))
coffee = bpy.context.active_object; coffee.name = "coffee"
coffee.data.materials.append(COF)

# 取っ手：曲線に沿った管
cv = bpy.data.curves.new("handle", 'CURVE'); cv.dimensions = '3D'
sp = cv.splines.new('BEZIER')
hp = [(3.9, 0, 6.0), (6.2, 0, 6.3), (7.4, 0, 4.6), (6.2, 0, 2.6), (3.4, 0, 2.2)]
sp.bezier_points.add(len(hp) - 1)
for bp, co in zip(sp.bezier_points, hp):
    bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'
cv.bevel_depth = 0.42; cv.bevel_resolution = 8
handle = bpy.data.objects.new("handle", cv); scene.collection.objects.link(handle)
handle.scale = (1, 0.72, 1)
handle.data.materials.append(CER)

cup_root = bpy.data.objects.new("cup_root", None); scene.collection.objects.link(cup_root)
for o in (cup, rim, coffee, handle):
    o.parent = cup_root
cup_root.location = (0, 0, 0.55)
cup_root.rotation_euler = (0, 0, math.radians(-35))

# ソーサー
sau_top = spline([(0.0, 0.55), (3.0, 0.55), (3.3, 0.75), (3.6, 0.75), (5.5, 0.95), (7.6, 1.55), (8.0, 1.7)], 8)
sau_bot = spline([(8.15, 1.6), (8.05, 1.35), (6.0, 0.6), (4.0, 0.2), (3.6, 0.0), (0.0, 0.0)], 8)
saucer = lathe("saucer", sau_top + sau_bot)
saucer.data.materials.append(CER)

# 豆
def bean(loc, rot):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=loc)
    o = bpy.context.active_object
    o.scale = (0.62, 0.45, 0.3)
    # 溝：中央を少しへこませる
    for v in o.data.vertices:
        if abs(v.co.y) < 0.12 and v.co.z > 0:
            v.co.z -= 0.25 * (1 - abs(v.co.y) / 0.12)
    for p in o.data.polygons: p.use_smooth = True
    o.rotation_euler = rot
    o.data.materials.append(BEAN)
    subsurf(o, 1)
    return o

for x, y, rz, flip in [(-10.5, 3.5, 0.4, 0), (-12.5, -2.5, 2.1, 1), (-9.0, -6.5, 1.2, 0),
                       (10.8, 2.0, 2.7, 0), (12.2, -3.8, 0.2, 1), (8.8, -7.2, 1.6, 0),
                       (-3.5, -11.0, 0.9, 0), (4.5, -11.5, 2.3, 1), (14.5, 6.5, 0.6, 0)]:
    bean((x, y, 0.28), (math.pi if flip else 0, 0, rz))

# 台
bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, 0))
table = bpy.context.active_object; table.data.materials.append(SLATE)

# ---------- 照明 ----------
world = bpy.data.worlds.new("world"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.0035, 0.003, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

def area(name, loc, size, energy, color, target=(0, 0, 4), spread=None):
    ld = bpy.data.lights.new(name, 'AREA'); ld.size = size; ld.energy = energy; ld.color = color
    if spread: ld.spread = math.radians(spread)
    o = bpy.data.objects.new(name, ld); scene.collection.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o

area("key", (-26, 14, 30), 12, 4200, (1.0, 0.8, 0.6), spread=34)      # 暖色、左上から
area("rim", (18, 26, 14), 8, 6000, (1.0, 0.88, 0.72))         # 後ろから輪郭
area("fill", (20, -24, 8), 14, 2500, (0.75, 0.82, 1.0))        # 弱い補助光

# ---------- カメラ ----------
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 85
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 2.8
cam = bpy.data.objects.new("cam", cam_d); scene.collection.objects.link(cam)
cam.location = (0, -60, 38)
focus = Vector((0, 0, 4.2))
cam.rotation_euler = (focus - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam_d.dof.focus_distance = (focus - cam.location).length
scene.camera = cam

# ---------- 書き出し ----------
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)
