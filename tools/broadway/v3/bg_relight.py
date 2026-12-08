"""Broadway v3, Gate 6d/6e (Blender part) for the base-game ROOM: a crude 2.5D proxy of the bar, lit from the ONE rig.

Run headless:
  blender -b --factory-startup --python tools/broadway/v3/bg_relight.py -- [--quick] [--blend-only]
  (--blend-only: rebuild relight.blend, relight.json and the preview, keep the group renders already on disk)
Writes:
  art/bg_base_16x9/relight.blend            the proxy scene (camera fitted to the plate, every light, the projected plate)
  art/bg_base_16x9/render/<group>.png       16-bit, Standard view transform: the light of ONE group on a white
                                            override material = light without albedo (Cycles diffuse, direct + bounce)
  art/bg_base_16x9/render/preview.png       the plate camera-projected onto the proxy, lit by every group (a check only)
  art/bg_base_16x9/render/relight.json      exposures, sizes and the camera, for tools/broadway/v3/bg_compose.py

The camera: the painting is seen straight on toward its back wall. Read off the painting (1536 x 864 px): the floor meets
the back wall at v = 600 px and the floor planks run to a vanishing point at v = 375 px (eye level). The back wall
(y = 0) fills the frame 16 m wide at D = 14 m; x right, y away from the viewer, z up (rig.json's axes).
Objects are placed by the plate pixels they cover, at a chosen depth (at()): boxes and cylinders, nothing finer - the
shade only needs where light falls and where the forms throw their shadows.
Lights (art/scene_map.yaml, art/lighting/rig.json):
  key        the stage lamps / follow-spot rig: a far, soft spot along rig.json key.dir (az 135, el 35), centred on the
             stage, its cone fading out across the middle of the room (the bar stands in its shadow)
  fill       the room's own low warm bounce off the wood: a wide dim area light low in front, facing the wall
  rim_teal   the bar's back-shelf light (teal): an area light inside the back-bar's niche
  lamp_pink, lamp_blue    the two coloured stage lamps: spots from their housings, crossing over the stage
  neon_*     each neon sign: a rectangle of light the sign's size just off the wall, facing it
Only the key and fill make the shade layer; the others are the light layers' spill (bg_compose.py).
"""
import json, math, os, sys
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "art", "bg_base_16x9")
REN = os.path.join(OUT, "render")
RIG = json.load(open(os.path.join(ROOT, "art", "lighting", "rig.json"), encoding="utf-8"))
QUICK = "--quick" in sys.argv
BLEND_ONLY = "--blend-only" in sys.argv

PW, PH = 1536.0, 864.0             # the painting's px (every position below)
D, WM, HM = 14.0, 16.0, 9.0        # camera distance to the back wall; the frame at the wall (m)
VF, VH = 600 / PH, 375 / PH        # floor line, eye level (shares of the height)
Z_TOP = VF * HM
Z_EYE = Z_TOP - VH * HM


def at(u, v, y):
    """World point on the camera ray through painting px (u, v), at depth y (0 = back wall, negative = nearer)."""
    x, z = (u / PW - .5) * WM, Z_TOP - v / PH * HM
    t = (y + D) / D
    return Vector((t * x, y, Z_EYE + t * (z - Z_EYE)))


def floor_y(v):
    """Depth at which a point on the floor shows at painting row v."""
    zw = Z_TOP - v / PH * HM
    return Z_EYE / (Z_EYE - zw) * D - D


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.materials):
        for b in list(coll):
            coll.remove(b)


PLATE_MAT = None


def plate_material():
    """The plate projected from the camera (Window coordinates) as the base colour of every proxy surface."""
    m = bpy.data.materials.new("plate")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(OUT, "base.png"))
    tex.extension = "EXTEND"
    bs = nt.nodes.new("ShaderNodeBsdfDiffuse")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    # Window coordinates are inf/NaN for bounce hits on the floor and ceiling at the camera plane; Cycles 5.2.3 then
    # read outside the image (EXCEPTION_ACCESS_VIOLATION in kernel_image_interp). Clamp each axis to 0..1 first.
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tc.outputs["Window"], sep.inputs[0])
    for i in range(3):
        mth = nt.nodes.new("ShaderNodeMath")
        mth.operation = "ADD"
        mth.use_clamp = True
        mth.inputs[1].default_value = 0.0
        nt.links.new(sep.outputs[i], mth.inputs[0])
        nt.links.new(mth.outputs[0], comb.inputs[i])
    nt.links.new(comb.outputs[0], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bs.inputs["Color"])
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


def white_material():
    m = bpy.data.materials.new("white")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    bs = nt.nodes.new("ShaderNodeBsdfDiffuse")
    bs.inputs["Color"].default_value = (1, 1, 1, 1)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


def put(obj, name):
    obj.name = name
    if obj.data and hasattr(obj.data, "materials"):
        obj.data.materials.clear()
        obj.data.materials.append(PLATE_MAT)
    return obj


def box_world(name, x0, x1, y0, y1, z0, z1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bpy.ops.object.transform_apply(scale=True)
    return put(o, name)


def card(name, u0, v0, u1, v1, y_front, depth, z_floor=False):
    """A box covering painting px (u0..u1, v0..v1) seen at its front face y_front, reaching depth m back."""
    a, b = at(u0, v1, y_front), at(u1, v0, y_front)
    z0 = 0.0 if z_floor else a.z
    return box_world(name, a.x, b.x, y_front, y_front + depth, z0, b.z)


def cyl(name, u, v, r_px, y, length, axis="y", verts=24):
    """A cylinder centred on painting px (u, v) at depth y, radius r_px (painting px at that depth)."""
    c = at(u, v, y)
    r = r_px / PW * WM * (y + D) / D
    rot = {"y": (math.pi / 2, 0, 0), "z": (0, 0, 0), "x": (0, math.pi / 2, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=length, location=c, rotation=rot)
    return put(bpy.context.active_object, name)


def rod(name, u, v0, v1, y, r=0.025):
    a, b = at(u, v1, y), at(u, v0, y)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=r, depth=b.z - a.z, location=((a.x + b.x) / 2, y, (a.z + b.z) / 2))
    return put(bpy.context.active_object, name)


def build_room():
    # the shell: back wall, floor, ceiling (wide enough that nothing leaks at the frame's edges)
    box_world("wall", -12, 12, 0, 0.3, -1, Z_TOP + 1)
    box_world("floor", -14, 14, -D, 0.3, -0.3, 0)
    zc = Z_TOP - 70 / PH * HM
    box_world("ceiling", -14, 14, -D, 0.3, zc, zc + 0.3).visible_shadow = False   # (the key hangs under it)
    for i, u in enumerate((120, 400, 680, 960, 1240, 1520)):          # ceiling beams coming toward us
        a = at(u - 14, 0, 0)
        b = at(u + 14, 0, 0)
        box_world(f"beam{i}", a.x, b.x, -3.0, 0.0, zc - 0.22, zc).visible_shadow = False
    # ---- the stage (left)
    yr = floor_y(690)                                                  # the riser's front, on the floor
    top = at(440, 652, yr).z
    riser = box_world("riser", -14, at(440, 652, yr).x, yr, 0.0, 0.0, top)
    card("curtain_l", -80, 70, 58, 600, -0.6, 0.35, z_floor=True)
    card("curtain_r", 388, 70, 434, 600, -0.6, 0.35, z_floor=True)
    card("stagewall_edge", 430, 66, 446, 600, -0.25, 0.25, z_floor=True)
    yk = -1.7
    cyl("kick", 144, 538, 60, yk, 0.45, "y")
    cyl("floortom", 100, 520, 30, yk - 0.1, 0.4, "z")
    cyl("tom1", 142, 470, 26, yk + 0.2, 0.3, "y")
    cyl("tom2", 192, 462, 24, yk + 0.2, 0.3, "y")
    cyl("snare", 230, 505, 26, yk - 0.2, 0.18, "z")
    cyl("cymbal1", 98, 433, 46, yk + 0.1, 0.02, "z", 32)
    cyl("cymbal2", 228, 425, 40, yk + 0.1, 0.02, "z", 32)
    for i, u in enumerate((70, 98, 226, 240)):
        rod(f"stand{i}", u, 430, 590, yk + 0.05, 0.02)
    card("amp_head", 274, 428, 336, 470, -1.05, 0.35)
    card("amp_cab", 264, 472, 344, 584, -1.15, 0.45)
    rod("micstand", 372, 365, 598, -2.4, 0.03)
    cyl("micbase", 372, 594, 26, -2.4, 0.03, "z")
    for i, u in enumerate((78, 372)):                                  # the stage lamps' housings
        cyl(f"lamp{i}", u, 92, 24, -0.9, 0.5, "y")
    # ---- the middle wall
    card("wainscot", 440, 486, 1104, 600, -0.08, 0.08, z_floor=True)
    card("wainscot_rail", 436, 476, 1108, 490, -0.16, 0.16)
    for i, u0 in enumerate((573, 720, 866)):
        card(f"record{i}", u0, 198, u0 + 104, 304, -0.06, 0.06)
    card("shelf", 608, 362, 924, 378, -0.36, 0.36)
    for i, (u0, v0, u1) in enumerate(((616, 326, 680), (690, 310, 746), (762, 322, 846), (858, 310, 914))):
        card(f"shelfthing{i}", u0, v0, u1, 364, -0.3, 0.22)
    card("guitar_ac", 525, 282, 592, 462, -0.14, 0.1)
    card("guitar_e1", 958, 280, 1018, 460, -0.12, 0.08)
    card("guitar_e2", 1030, 280, 1096, 460, -0.12, 0.08)
    # neon sign boards (thin)
    for name, (u0, v0, u1, v1) in SIGN_BOXES.items():
        card("board_" + name, u0, v0, u1, v1, -0.05, 0.05)
    # ---- the bar (right)
    card("backbar_top", 1110, 168, 1430, 262, -0.42, 0.42)
    card("backbar_col_l", 1110, 262, 1152, 478, -0.42, 0.42)
    card("backbar_col_r", 1390, 262, 1430, 478, -0.42, 0.42)
    card("shelf1", 1150, 340, 1392, 352, -0.32, 0.32)
    card("shelf2", 1150, 404, 1392, 416, -0.32, 0.32)
    for row, (v0, v1) in enumerate(((290, 340), (356, 404))):        # the bottles standing on the two shelves
        for k in range(10):
            u = 1166 + k * 22.5
            card(f"bottle{row}_{k}", u - 6, v0, u + 6, v1, -0.22, 0.1)
    card("taps", 1156, 412, 1244, 476, -0.62, 0.1)
    card("coffeepot", 1258, 424, 1306, 476, -0.62, 0.15)
    yc = -0.62
    card("counter_top", 1096, 470, 1436, 492, yc - 0.06, 0.5)
    card("counter", 1100, 490, 1432, 600, yc, 0.4, z_floor=True)
    ys = floor_y(648)
    for i, u in enumerate((1187, 1278, 1368)):
        cyl(f"stool{i}_seat", u, 524, 32, ys, 0.12, "z", 32)
        for j, du in enumerate((-20, -7, 7, 20)):
            rod(f"stool{i}_leg{j}", u + du, 540, 648, ys + (0.06 if j in (1, 2) else -0.02), 0.022)
    yj = floor_y(616)
    card("jukebox", 1430, 400, 1530, 616, yj, 0.5, z_floor=True)
    cyl("jukebox_arch", 1480, 430, 50, yj + 0.26, 0.47, "y", 32)


SIGN_BOXES = {                     # painting px of each neon sign's board (bg_flatten.py SIGNS, a little tighter)
    "live_music": (90, 128, 374, 204),
    "guitar": (446, 170, 522, 428),
    "honky_tonk": (648, 104, 900, 172),
    "boot": (1438, 96, 1532, 280),
    "bar": (1436, 300, 1532, 362),
}
NEON_RGB = {"live_music": (0.25, 0.62, 1.0), "guitar": (1.0, 0.30, 0.62), "honky_tonk": (1.0, 0.70, 0.22),
            "boot": (1.0, 0.24, 0.20), "bar": (0.30, 0.95, 0.78)}


def light(name, kind, loc, target, colour, energy, group, **kw):
    ld = bpy.data.lights.new(name, kind)
    ld.color = colour
    ld.energy = energy
    for k, v in kw.items():
        setattr(ld, k, v)
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("-Z", "Y")
    o["group"] = group
    return o


def build_lights():
    key = Vector(RIG["key"]["dir"]).normalized()
    tgt = at(150, 480, -1.4)                                           # the middle of the stage
    light("key", "SPOT", tgt + key * 24.0, tgt, (1, 1, 1), 15000.0, "key",
          spot_size=math.radians(33), spot_blend=1.0, shadow_soft_size=1.6)
    # fill: low, warm, wide, from the floor in front toward the wall (rig fill rgb; colour applied in compose)
    light("fill", "AREA", (0, -9.0, 0.25), (0, 0, 1.6), (1, 1, 1), 160.0, "fill", shape="RECTANGLE", size=22.0, size_y=2.0)
    # the bar's back-shelf light: inside the niche, facing out and down a little
    nl = at(1271, 372, -0.08)
    light("rim_teal", "AREA", nl, nl + Vector((0.0, -1.0, -0.35)), (0.34, 0.92, 0.86), 120.0, "rim_teal",
          shape="RECTANGLE", size=(at(1392, 372, -0.08).x - at(1150, 372, -0.08).x), size_y=1.4)
    # the two coloured stage lamps, crossing over the stage
    for name, u, aim_u, col in (("lamp_pink", 78, 300, (1.0, 0.31, 0.69)), ("lamp_blue", 372, 120, (0.31, 0.71, 1.0))):
        p = at(u, 104, -0.9)
        light(name, "SPOT", p, at(aim_u, 560, -1.2), col, 160000.0, name, spot_size=math.radians(42), spot_blend=0.8,
              shadow_soft_size=0.15)
    # the neon signs: a rectangle of the sign's colour just off the wall, facing it (they light the wall round them)
    for name, (u0, v0, u1, v1) in SIGN_BOXES.items():
        c = at((u0 + u1) / 2, (v0 + v1) / 2, -0.32)
        w = at(u1, v0, -0.32).x - at(u0, v0, -0.32).x
        h = at(u0, v0, -0.32).z - at(u0, v1, -0.32).z
        light("neon_" + name, "AREA", c, c + Vector((0, 1, 0)), NEON_RGB[name], 5.0 * w * h + 1.0, "neon_" + name,
              shape="RECTANGLE", size=w, size_y=h)


def setup_render(scene):
    scene.render.engine = "CYCLES"
    try:
        scene.cycles.device = "CPU"
    except Exception:
        pass
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.use_adaptive_sampling = True
    try:
        scene.view_settings.view_transform = "Standard"
    except TypeError as e:
        print("view transform:", e)
    try:
        scene.view_settings.look = "None"
    except TypeError:
        pass
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.film_transparent = False
    w = scene.world or bpy.data.worlds.new("World")
    scene.world = w
    w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0, 0, 0, 1)
        bg.inputs[1].default_value = 0.0


def setup_camera(scene):
    cd = bpy.data.cameras.new("plate_cam")
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = 36.0
    cd.lens = 36.0 * D / WM
    cd.shift_y = ((Z_TOP - HM / 2) - Z_EYE) / WM
    cd.clip_start, cd.clip_end = 0.1, 100.0
    cam = bpy.data.objects.new("plate_cam", cd)
    scene.collection.objects.link(cam)
    cam.location = (0, -D, Z_EYE)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    scene.camera = cam
    return cd


def render(scene, group, path, res, samples, exposure=0.0):
    for o in scene.objects:
        if o.type == "LIGHT":
            o.hide_render = not (group == "all" or o.get("group") == group)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.view_settings.exposure = exposure
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", group, path)


def main():
    global PLATE_MAT
    os.makedirs(REN, exist_ok=True)
    clear()
    scene = bpy.context.scene
    PLATE_MAT = plate_material()
    white = white_material()
    build_room()
    build_lights()
    setup_render(scene)
    cd = setup_camera(scene)
    vl = scene.view_layers[0]
    hi = (960, 540) if QUICK else (1920, 1080)
    lo = (480, 270) if QUICK else (960, 540)
    spp_hi, spp_lo = (24, 12) if QUICK else (160, 64)
    groups = [("key", hi, spp_hi), ("fill", lo, spp_lo), ("rim_teal", lo, spp_lo), ("lamp_pink", lo, spp_lo),
              ("lamp_blue", lo, spp_lo)] + [("neon_" + n, lo, spp_lo) for n in SIGN_BOXES]
    exposure = -1.0                      # (keeps every group under 1.0 in the 16-bit file; undone in bg_compose.py)
    # the preview FIRST: Cycles 5.2.3 crashed (kernel_image_interp) rendering the projected plate after the
    # white-override passes, so the plate texture is uploaded on a fresh scene and the override passes follow
    render(scene, "all", os.path.join(REN, "preview.png"), lo, spp_lo, 0.0)
    if not BLEND_ONLY:
        vl.material_override = white
        for g, res, spp in groups:
            render(scene, g, os.path.join(REN, g + ".png"), res, spp, exposure)
        vl.material_override = None
    json.dump({"exposure": exposure, "groups": {g: list(r) for g, r, _ in groups}, "camera": {
        "D": D, "frame_m": [WM, HM], "lens_mm": cd.lens, "sensor_mm": 36.0, "shift_y": cd.shift_y, "eye_z": Z_EYE,
        "floor_v": VF, "eye_v": VH}, "key_dir": RIG["key"]["dir"], "neon_rgb": NEON_RGB, "sign_boxes_px1536": SIGN_BOXES,
        "quick": QUICK}, open(os.path.join(REN, "relight.json"), "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "relight.blend"))
    print("saved relight.blend")


main()
