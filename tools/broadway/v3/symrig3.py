"""Broadway v3 symbols in Blender: the ONE lighting rig (node group "BWRig" from art/lighting/rig.json, saved in
art/lighting/rig.blend), a mesh rig per symbol (tools/broadway/v3/rigs.py: bones, weights from prep3.py), every clip
keyed frame by frame from the spec's functions, rendered.

The symbol is its UNLIT base (art/sym_<ID>/base.png) on a finely cut plane, bent by its bones; its material shades it
from its normal map through BWRig on every frame, so the cel shadow and the teal rim stay put in the room while the
symbol moves (the light never turns with the art). Overlays (lit neon, lit bulbs) and light sprites (glows, rays)
sit on top, unlit; effect sprites (art/fx3) fly round it.

  blender -b --factory-startup --python tools/broadway/v3/symrig3.py -- <ID> [build,layers,render] [clips]
    build   -> art/blender/symbols3/<ID>.blend
    layers  -> art/sym_<ID>/shade.png, light.png, lit.png (1024, the rest pose: Gate 6d/6e layers + the flat icon)
    render  -> art/blender/renders3/<ID>/<clip>/####.png (552 px over 14 units, RGBA)
  blender -b --factory-startup --python tools/broadway/v3/symrig3.py -- rig   (writes art/lighting/rig.blend only)
"""
import json, math, os, random, sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rigs

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ART = os.path.join(ROOT, "art")
RIG = json.load(open(os.path.join(ART, "lighting", "rig.json"), encoding="utf-8"))
FX3 = os.path.join(ART, "fx3")
REN = os.path.join(ART, "blender", "renders3")
BLEND = os.path.join(ART, "blender", "symbols3")
START = {"idle": 1, "land": 101, "hit": 201, "appear": 301, "multi": 401}
CAM_UNITS, RES, CUTS, SIZE = 14.0, 552, 72, 10.0
HALF = SIZE / 2


def sock(socks, ident):
    return next(x for x in socks if x.identifier == ident)


def res(n):
    return sock(n.outputs, "Result_Color")


def lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


# ------------------------------------------------------------------ scene

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_scene(units=CAM_UNITS, res=RES):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.fps = rigs.FPS
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    try:
        sc.eevee.taa_render_samples = 16
    except AttributeError:
        pass
    cam = bpy.data.objects.get("cam")
    if not cam:
        cd = bpy.data.cameras.new("cam")
        cd.type = "ORTHO"
        cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(cam)
        cam.location = (0, -30, 0)
        cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.ortho_scale = units
    sc.camera = cam
    if sc.world is None:
        sc.world = bpy.data.worlds.new("world")


def load(path, noncolor=False):
    name = os.path.basename(os.path.dirname(path)) + "/" + os.path.basename(path)
    im = bpy.data.images.get(name)
    if im is None:
        im = bpy.data.images.load(path)
        im.name = name
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "STRAIGHT"
    return im


# ------------------------------------------------------------------ the lighting rig (node group)

def rig_group():
    ng = bpy.data.node_groups.get("BWRig")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("BWRig", "ShaderNodeTree")
    io = ng.interface
    io.new_socket("Base", in_out="INPUT", socket_type="NodeSocketColor")
    io.new_socket("Normal", in_out="INPUT", socket_type="NodeSocketColor")
    io.new_socket("RimMask", in_out="INPUT", socket_type="NodeSocketFloat")
    io.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    io.new_socket("Shade", in_out="OUTPUT", socket_type="NodeSocketColor")
    io.new_socket("Rim", in_out="OUTPUT", socket_type="NodeSocketFloat")
    N = ng.nodes
    L = ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")

    def vec(v):
        n = N.new("ShaderNodeCombineXYZ")
        for i, c in enumerate(v):
            n.inputs[i].default_value = c
        return n

    def math_(op, a=None, b=None, va=0.0, vb=0.0):
        n = N.new("ShaderNodeMath")
        n.operation = op
        if a is not None:
            L.new(a, n.inputs[0])
        else:
            n.inputs[0].default_value = va
        if b is not None:
            L.new(b, n.inputs[1])
        else:
            n.inputs[1].default_value = vb
        return n

    def smooth(val, lo, hi, rev=False):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.clamp = True
        L.new(val, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 1.0 if rev else 0.0
        n.inputs["To Max"].default_value = 0.0 if rev else 1.0
        return n

    def mix(fac, a, b, blend="MIX"):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        n.clamp_result = True
        fs = next(x for x in n.inputs if x.identifier == "Factor_Float")
        if isinstance(fac, float):
            fs.default_value = fac
        else:
            L.new(fac, fs)
        ins = {x.identifier: x for x in n.inputs}
        for sock, v in ((ins["A_Color"], a), (ins["B_Color"], b)):
            if isinstance(v, tuple):
                sock.default_value = (*v, 1.0)
            else:
                L.new(v, sock)
        return n

    nm = N.new("ShaderNodeNormalMap")
    nm.space = "TANGENT"
    nm.uv_map = "UVMap"
    L.new(gi.outputs["Normal"], nm.inputs["Color"])
    key = vec(RIG["key"]["dir"])
    dk = N.new("ShaderNodeVectorMath")
    dk.operation = "DOT_PRODUCT"
    L.new(nm.outputs["Normal"], dk.inputs[0])
    L.new(key.outputs[0], dk.inputs[1])
    # the painted shadow edge: a low-frequency wobble stuck to the drawing (UV), not to the screen
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = RIG["shadow"]["wobble_scale"]
    nz.inputs["Detail"].default_value = 1.0
    L.new(tc.outputs["UV"], nz.inputs["Vector"])
    w0 = math_("SUBTRACT", nz.outputs["Fac"], None, vb=0.5)
    w1 = math_("MULTIPLY", w0.outputs[0], None, vb=2 * RIG["shadow"]["wobble"])
    d = math_("ADD", dk.outputs["Value"], w1.outputs[0])
    sh, co = RIG["shadow"], RIG["core"]
    s = smooth(d.outputs[0], sh["threshold"] - sh["softness"], sh["threshold"] + sh["softness"])
    c = smooth(d.outputs[0], co["threshold"] - co["softness"], co["threshold"] + co["softness"])
    m1 = mix(s.outputs[0], lin(sh["rgb"]), (1.0, 1.0, 1.0))
    m2 = mix(c.outputs[0], lin(co["rgb"]), res(m1))
    # ink takes no shade and no rim (by its darkness)
    bw = N.new("ShaderNodeRGBToBW")
    L.new(gi.outputs["Base"], bw.inputs[0])
    ink = smooth(bw.outputs[0], 0.010, 0.030, rev=True)
    shade = mix(ink.outputs[0], res(m2), (1.0, 1.0, 1.0))
    col = mix(1.0, gi.outputs["Base"], res(shade), "MULTIPLY")
    rim = RIG["rim"]
    rk = vec(rim["dir"])
    dr = N.new("ShaderNodeVectorMath")
    dr.operation = "DOT_PRODUCT"
    L.new(nm.outputs["Normal"], dr.inputs[0])
    L.new(rk.outputs[0], dr.inputs[1])
    r = smooth(dr.outputs["Value"], rim["threshold"] - rim["softness"], rim["threshold"] + rim["softness"])
    noink = math_("SUBTRACT", None, ink.outputs[0], va=1.0)
    r1 = math_("MULTIPLY", r.outputs[0], gi.outputs["RimMask"])
    r2 = math_("MULTIPLY", r1.outputs[0], noink.outputs[0])
    r3 = math_("MULTIPLY", r2.outputs[0], None, vb=rim["strength"])
    out = mix(r3.outputs[0], res(col), lin(rim["rgb"]), "SCREEN")
    L.new(res(out), go.inputs["Color"])
    L.new(res(shade), go.inputs["Shade"])
    L.new(r3.outputs[0], go.inputs["Rim"])
    ng.use_fake_user = True
    return ng


def _fade_alpha(nt, alpha_sock):
    fade = nt.nodes.new("ShaderNodeValue")
    fade.name = fade.label = "fade"
    fade.outputs[0].default_value = 1.0
    am = nt.nodes.new("ShaderNodeMath")
    am.operation = "MULTIPLY"
    nt.links.new(alpha_sock, am.inputs[0])
    nt.links.new(fade.outputs[0], am.inputs[1])
    return am.outputs[0]


def _surface(nt, colour_sock, alpha_sock, strength=1.0):
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(colour_sock, em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alpha_sock, mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(mx.outputs[0], out.inputs["Surface"])


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    try:
        m.surface_render_method = "BLENDED"
    except AttributeError:
        m.blend_method = "BLEND"
    for n in list(m.node_tree.nodes):
        m.node_tree.nodes.remove(n)
    return m


def lit_material(name, base, normal, rimmask, mode="full"):
    m = new_mat(name)
    nt = m.node_tree
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = base; tb.interpolation = "Cubic"; tb.extension = "CLIP"
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = normal; tn.interpolation = "Linear"; tn.extension = "EXTEND"
    tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = rimmask; tr.interpolation = "Linear"; tr.extension = "EXTEND"
    g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = rig_group()
    nt.links.new(tr.outputs["Color"], g.inputs["RimMask"])
    nt.links.new(tb.outputs["Color"], g.inputs["Base"])
    nt.links.new(tn.outputs["Color"], g.inputs["Normal"])
    alpha = _fade_alpha(nt, tb.outputs["Alpha"])
    if mode == "full":
        _surface(nt, g.outputs["Color"], alpha)
    elif mode == "shade":
        _surface(nt, g.outputs["Shade"], alpha)
    elif mode == "light":
        am = nt.nodes.new("ShaderNodeMath"); am.operation = "MULTIPLY"
        nt.links.new(alpha, am.inputs[0]); nt.links.new(g.outputs["Rim"], am.inputs[1])
        rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*lin(RIG["rim"]["rgb"]), 1)
        _surface(nt, rgb.outputs[0], am.outputs[0])
    return m


def unlit_material(name, img, tint=(1, 1, 1), strength=1.0):
    m = new_mat(name)
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.interpolation = "Cubic"; t.extension = "CLIP"
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    sock(mul.inputs, "Factor_Float").default_value = 1.0
    nt.links.new(t.outputs["Color"], sock(mul.inputs, "A_Color"))
    sock(mul.inputs, "B_Color").default_value = (*tint, 1)
    alpha = _fade_alpha(nt, t.outputs["Alpha"])
    _surface(nt, res(mul), alpha, strength)
    return m


def grid_plane(name, size, cuts, mat):
    import bmesh
    from mathutils import Matrix
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_grid(bm, x_segments=cuts, y_segments=cuts, size=size / 2, calc_uvs=True)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ build

class H:
    pass


def sample(path, xs, zs):
    """weight map values at plane points (units), bilinear (Blender's pixel rows go bottom-up, like z)."""
    import numpy as np
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    a = px.reshape(h, w, 4)[..., 0]
    bpy.data.images.remove(img)
    u = np.clip((xs / SIZE + .5) * (w - 1), 0, w - 1.001)
    v = np.clip((zs / SIZE + .5) * (h - 1), 0, h - 1.001)
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - u0, v - v0
    return ((1 - fu) * (1 - fv) * a[v0, u0] + fu * (1 - fv) * a[v0, u0 + 1]
            + (1 - fu) * fv * a[v0 + 1, u0] + fu * fv * a[v0 + 1, u0 + 1])


def build(sid):
    clear()
    setup_scene()
    sp = rigs.SPECS[sid]
    d = os.path.join(ART, f"sym_{sid}")
    h = H()
    h.sid, h.sp = sid, sp
    base_e = bpy.data.objects.new("base", None)
    bpy.context.scene.collection.objects.link(base_e)
    base_e.location = (0, 0, -HALF * .86)
    mid_e = bpy.data.objects.new("mid", None)
    bpy.context.scene.collection.objects.link(mid_e)
    mid_e.parent = base_e
    mid_e.location = (0, 0, HALF * .86)
    h.base, h.mid = base_e, mid_e
    # armature
    ad = bpy.data.armatures.new("rig")
    arm = bpy.data.objects.new("rig", ad)
    bpy.context.scene.collection.objects.link(arm)
    arm.parent = mid_e
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones
    root = eb.new("root")
    root.head, root.tail = (0, 0, -HALF), (0, 0, -HALF + 1)
    made = {"root": root}
    pending = dict(sp.bones)
    while pending:
        for name, b in list(pending.items()):
            par = b.get("parent") or "root"
            if par not in made:
                continue
            e = eb.new(name)
            hx, hz = rigs.U(*b["head"])
            tx, tz = rigs.U(*b["tail"])
            e.head, e.tail = (hx, 0, hz), (tx, 0, tz)
            e.align_roll((0, -1, 0))
            e.parent = made[par]
            made[name] = e
            del pending[name]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    h.arm = arm
    # the icon
    rigbase = os.path.join(d, "base_rig.png")
    base_img = load(rigbase if os.path.exists(rigbase) else os.path.join(d, "base.png"))
    nrm_img = load(os.path.join(d, "normal.png"), noncolor=True)
    rim_img = load(os.path.join(d, "rimmask.png"), noncolor=True)
    h.mats = {m: lit_material(f"icon_{m}", base_img, nrm_img, rim_img, m) for m in ("full", "shade", "light")}
    icon = grid_plane("icon", SIZE, CUTS, h.mats["full"])
    import numpy as np
    xs = np.array([v.co.x for v in icon.data.vertices])
    zs = np.array([v.co.z for v in icon.data.vertices])
    for g in ["root"] + list(sp.bones):
        f = os.path.join(d, f"w_{g}.png")
        if not os.path.exists(f):
            continue
        ws = sample(f, xs, zs)
        vg = icon.vertex_groups.new(name=g)
        for i, w in enumerate(ws):
            if w > 0.002:
                vg.add([i], float(w), "REPLACE")
    if "root" not in icon.vertex_groups:
        vg = icon.vertex_groups.new(name="root")
        vg.add([v.index for v in icon.data.vertices], 1.0, "REPLACE")
    mod = icon.modifiers.new("rig", "ARMATURE")
    mod.object = arm
    icon.parent = arm
    h.icon = icon
    # pieces: their own picture on a plane carried rigidly by one bone, just in front of the icon
    h.pieces = {}
    for k, (name, v) in enumerate(getattr(sp, "pieces", {}).items()):
        img = load(os.path.join(d, f"piece_{name}.png"))
        mats = {m: lit_material(f"piece_{name}_{m}", img, nrm_img, rim_img, m) for m in ("full", "shade", "light")}
        ob = grid_plane("pc_" + name, SIZE, 2, mats["full"])
        vg = ob.vertex_groups.new(name=v["bone"])
        vg.add([vv.index for vv in ob.data.vertices], 1.0, "REPLACE")
        md = ob.modifiers.new("rig", "ARMATURE")
        md.object = arm
        ob.parent = arm
        ob.location = (0, -0.008 * (k + 1), 0)
        h.pieces[name] = (ob, mats)
    # overlays: the same bent mesh, another picture
    h.ov = {}
    for k, (name, o) in enumerate(sp.overlays.items()):
        ob = icon.copy()
        bpy.context.scene.collection.objects.link(ob)
        ob.name = "ov_" + name
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = unlit_material("ov_" + name, load(os.path.join(d, f"ov_{name}.png")),
                                                       strength=o.get("strength", 1.0))
        ob.location = (0, -0.02 - .01 * k, 0)
        h.ov[name] = ob
    # light sprites (glows, rays): flat planes on the symbol's centre pivot
    h.lt = {}
    for name, l in sp.lights.items():
        mat = unlit_material("lt_" + name, load(os.path.join(FX3, l["file"] + ".png")), l.get("tint", (1, 1, 1)),
                             l.get("strength", 1.0))
        ob = grid_plane("lt_" + name, l.get("size", 10.0), 1, mat)
        x, z = rigs.U(*l.get("at", (512, 512)))
        y = .6 if l.get("behind", True) else -.6
        if l.get("bone"):
            from mathutils import Matrix
            bone = arm.data.bones[l["bone"]]
            ob.parent = arm
            ob.parent_type = "BONE"
            ob.parent_bone = l["bone"]
            ob.matrix_parent_inverse = (bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()
        else:
            ob.parent = mid_e
        ob.location = (x, y, z)
        h.lt[name] = ob
    h.pools = {}
    return h


# ------------------------------------------------------------------ keying

def fade_sock(ob):
    m = ob.material_slots[0].material
    return m.node_tree.nodes["fade"].outputs[0]


def set_fade(ob, f, a):
    s = fade_sock(ob)
    s.default_value = max(0.0, min(1.0, a))
    s.keyframe_insert("default_value", frame=f)


def apply_pose(h, pose, f):
    rest = h.sp.rest() if hasattr(h.sp, "rest") else {}
    for key, ob, z0 in (("base", h.base, -HALF * .86), ("mid", h.mid, HALF * .86)):
        p = pose.get(key, {})
        ob.location = (p.get("x", 0.0), 0, z0 + p.get("z", 0.0))
        ob.rotation_euler = (0, -math.radians(p.get("r", 0.0)), 0)
        ob.scale = (p.get("sx", 1.0), 1, p.get("sz", 1.0))
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)
        ob.keyframe_insert("scale", frame=f)
    bones = pose.get("b", {})
    for pb in h.arm.pose.bones:
        if pb.name == "root":
            continue
        p = bones.get(pb.name, {})
        M = pb.bone.matrix_local
        xa, ya = Vector((M[0][0], M[1][0], M[2][0])), Vector((M[0][1], M[1][1], M[2][1]))
        dvec = Vector((p.get("x", 0.0), 0, p.get("z", 0.0)))
        pb.location = (dvec.dot(xa), dvec.dot(ya), 0)
        pb.rotation_euler = (0, 0, math.radians(p.get("r", 0.0)))
        pb.scale = (p.get("sx", 1.0), p.get("sy", 1.0), 1)
        pb.keyframe_insert("location", frame=f)
        pb.keyframe_insert("rotation_euler", frame=f)
        pb.keyframe_insert("scale", frame=f)
    ov = dict(rest.get("ov", {}), **pose.get("ov", {}))
    for name, ob in h.ov.items():
        set_fade(ob, f, ov.get(name, 0.0))
    lt = pose.get("lt", {})
    for name, ob in h.lt.items():
        p = dict(rest.get("lt", {}).get(name, {}), **lt.get(name, {}))
        set_fade(ob, f, p.get("a", 0.0))
        s = p.get("s", 1.0)
        ob.scale = (s, 1, s)
        ob.rotation_euler = (0, -math.radians(p.get("r", 0.0)), 0)
        ob.keyframe_insert("scale", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)


class Pool:
    def __init__(self, kind, h):
        self.kind, self.h, self.obs, self.busy = kind, h, [], []

    def take(self, f0, f1):
        for i, b in enumerate(self.busy):
            if b < f0 - 1:
                self.busy[i] = f1 + 1
                return self.obs[i]
        mat = unlit_material(f"fx_{self.kind}_{len(self.obs)}", load(os.path.join(FX3, self.kind + ".png")))
        ob = grid_plane(f"fx_{self.kind}_{len(self.obs)}", 1.0, 1, mat)
        set_fade(ob, 0, 0.0)
        self.obs.append(ob)
        self.busy.append(f1 + 1)
        return ob


def key_fx(h, clip, start):
    rng = random.Random(f"{h.sid}-{clip}")
    n = h.sp.clips[clip]
    last = n - 1 if clip == "idle" else n          # a particle finishes inside its clip (idle: before the loop seam)
    for p in h.sp.fx(clip, rng):
        p = dict(p, f1=min(p["f1"], last))
        p["f0"] = min(p["f0"], p["f1"] - 4)
        pool = h.pools.setdefault(p["kind"], Pool(p["kind"], h))
        ob = pool.take(start + p["f0"], start + p["f1"])
        size = p.get("size", 1.0)
        set_fade(ob, start + p["f0"] - 1, 0.0)
        for f in range(p["f0"], p["f1"] + 1):
            t = (f - p["f0"]) / max(1, p["f1"] - p["f0"])
            x, z, s, r, a = p["path"](t)
            lim = CAM_UNITS / 2 - .5 * s * size
            ob.location = (max(-lim, min(lim, x)), -1.0 if p.get("front", True) else 1.0, max(-lim, min(lim, z)))
            ob.scale = (max(.01, s * size),) * 3
            ob.rotation_euler = (0, -math.radians(r), 0)
            ob.keyframe_insert("location", frame=start + f)
            ob.keyframe_insert("scale", frame=start + f)
            ob.keyframe_insert("rotation_euler", frame=start + f)
            set_fade(ob, start + f, a)
        set_fade(ob, start + p["f1"] + 1, 0.0)


def key_all(h, clips=None):
    sc = bpy.context.scene
    apply_pose(h, {}, 0)                      # frame 0: the rest pose (the layers render here)
    for clip in (clips or list(h.sp.clips)):
        n, s0 = h.sp.clips[clip], START[clip]
        fn = getattr(h.sp, clip)
        k0 = 1 if clip == "land" else 0           # the landing starts on the rest pose: the board shows its frame 0 at rest
        if k0:
            apply_pose(h, {}, s0)
        for f in range(n + 1):
            apply_pose(h, fn(f, n), s0 + k0 + f)
        apply_pose(h, {}, s0 + k0 + n + 1)
        key_fx(h, clip, s0 + k0)
    # every frame is keyed: linear between them (no easing invented between keys)
    for idb in [o.animation_data for o in bpy.data.objects] + [m.node_tree.animation_data for m in bpy.data.materials]:
        if idb and idb.action:
            for fc in _fcurves(idb.action):
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"
    sc.frame_start, sc.frame_end = 0, max(START[c] + n for c, n in h.sp.clips.items()) + 2


def _fcurves(act):
    if hasattr(act, "fcurves") and act.fcurves is not None:
        try:
            return list(act.fcurves)
        except TypeError:
            pass
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in getattr(strip, "channelbags", []):
                out.extend(cb.fcurves)
    return out


# ------------------------------------------------------------------ render

def render_layers(h):
    """The rest pose at 1024 px over the 10-unit plane: shade (multiply), light (rim, additive), lit (the composite +
    the overlays lit, for the flat icon)."""
    sc = bpy.context.scene
    setup_scene(SIZE, 1024)
    sc.frame_set(0)
    d = os.path.join(ART, f"sym_{h.sid}")
    hide = [o for o in bpy.data.objects if o.name.startswith(("fx_", "lt_", "ov_"))]
    for o in hide:
        o.hide_render = True
    for mode, fname in (("shade", "shade.png"), ("light", "light.png"), ("full", "lit.png")):
        h.icon.material_slots[0].material = h.mats[mode]
        for ob, mats in h.pieces.values():
            ob.material_slots[0].material = mats[mode]
        sc.render.filepath = os.path.join(d, fname)
        bpy.ops.render.render(write_still=True)
    h.icon.material_slots[0].material = h.mats["full"]
    for ob, mats in h.pieces.values():
        ob.material_slots[0].material = mats["full"]
    for o in hide:
        o.hide_render = False
    setup_scene()


def render(h, clips=None):
    sc = bpy.context.scene
    setup_scene()
    for clip in (clips or list(h.sp.clips)):
        if clip not in h.sp.clips:
            continue
        dd = os.path.join(REN, h.sid, clip)
        os.makedirs(dd, exist_ok=True)
        for old in os.listdir(dd):
            os.remove(os.path.join(dd, old))
        n, s0 = h.sp.clips[clip], START[clip]
        frames = range(s0, s0 + n) if clip == "idle" else range(s0, s0 + n + (2 if clip == "land" else 1))
        for k, f in enumerate(frames):
            sc.frame_set(f)
            sc.render.filepath = os.path.join(dd, f"{k:04d}.png")
            bpy.ops.render.render(write_still=True)


def save_rig_blend():
    clear()
    rig_group()
    os.makedirs(os.path.join(ART, "lighting"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ART, "lighting", "rig.blend"))


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "rig":
        save_rig_blend()
        print("DONE rig")
        sys.exit(0)
    sid = args[0]
    steps = args[1].split(",") if len(args) > 1 else ["build", "layers", "render"]
    clips = args[2].split(",") if len(args) > 2 else None
    h = build(sid)
    key_all(h)
    os.makedirs(BLEND, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, sid + ".blend"))
    if "layers" in steps:
        render_layers(h)
    if "render" in steps:
        render(h, clips)
    print("DONE", sid)
