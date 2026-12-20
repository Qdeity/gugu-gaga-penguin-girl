"""Build the penguin-hood chibi girl from the supplied three-view reference.

This is a procedural, fully geometric build (no image planes or texture tricks).
Run with:
    blender -b --factory-startup --python build_model.py
"""

import bpy
import bmesh
import math
import os
import random
from mathutils import Vector, Matrix


HERE = os.path.dirname(os.path.abspath(__file__))
random.seed(23)
TAU = math.tau


# ---------------------------------------------------------------------------
# Scene bootstrap
# ---------------------------------------------------------------------------

bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.preferences.addon_enable(module="cycles")
except Exception as exc:
    print("cycles enable:", exc)

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.1


def make_collection(name, parent):
    coll = bpy.data.collections.new(name)
    parent.children.link(coll)
    return coll


ROOT_COLL = make_collection("PenguinGirl", scene.collection)
HOOD_COLL = make_collection("01_Hood_Penguin", ROOT_COLL)
FACE_COLL = make_collection("02_Face_Head", ROOT_COLL)
HAIR_COLL = make_collection("03_Hair", ROOT_COLL)
BODY_COLL = make_collection("04_Onesie_Body", ROOT_COLL)
ACC_COLL = make_collection("05_Collar_Pendant", ROOT_COLL)
STUDIO_COLL = make_collection("STUDIO_RenderRig", scene.collection)


def srgb(hexstr):
    h = hexstr.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in vals) + (1.0,)


def make_mat(name, hexcol, rough=0.65, metallic=0.0, spec=0.35, sheen=0.0,
             sheen_rough=0.55, coat=0.0, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb(hexcol)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    for key, value in (
        ("Specular IOR Level", spec),
        ("Sheen Weight", sheen),
        ("Sheen Roughness", sheen_rough),
        ("Coat Weight", coat),
    ):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = srgb(emission)
        bsdf.inputs["Emission Strength"].default_value = 1.0
    mat.diffuse_color = srgb(hexcol)
    return mat


MAT = {
    "hood": make_mat("MAT_Penguin_Indigo", "#3f4562", rough=0.86, spec=0.25, sheen=0.32, sheen_rough=0.6),
    "belly": make_mat("MAT_Cream_Belly", "#ded6c9", rough=0.9, spec=0.2, sheen=0.35, sheen_rough=0.65),
    "skin": make_mat("MAT_Skin_Warm", "#f1c6ba", rough=0.5, spec=0.32, sheen=0.08, coat=0.04),
    "nose": make_mat("MAT_Nose", "#efa9a1", rough=0.42, spec=0.38),
    "hair": make_mat("MAT_Hair_Charcoal", "#242226", rough=0.32, spec=0.5, coat=0.12),
    "hair_hi": make_mat("MAT_Hair_Ridge", "#2d2b31", rough=0.3, spec=0.5),
    "yellow": make_mat("MAT_Penguin_Gold", "#e3b83c", rough=0.62, spec=0.34, sheen=0.18),
    "yellow_shade": make_mat("MAT_Penguin_Gold_Shade", "#c99a2e", rough=0.68, spec=0.28),
    "eye_white": make_mat("MAT_Eye_Sclera", "#e9e6e7", rough=0.25, spec=0.4, coat=0.25),
    "hood_white": make_mat("MAT_Hood_Eye_White", "#ecebea", rough=0.72, spec=0.25),
    "pupil": make_mat("MAT_Pupil_Black", "#16161c", rough=0.22, spec=0.45, coat=0.25),
    "iris": make_mat("MAT_Iris_Slate", "#4f5261", rough=0.24, spec=0.42, coat=0.2),
    "iris_light": make_mat("MAT_Iris_Light", "#a1a0ac", rough=0.24, spec=0.42, coat=0.2),
    "iris_rim": make_mat("MAT_Iris_Rim", "#5d6070", rough=0.24, spec=0.42, coat=0.2),
    "highlight": make_mat("MAT_Eye_Highlight", "#ffffff", rough=0.1, spec=0.4, emission="#bdbdbd"),
    "lash": make_mat("MAT_Lash_Brow", "#2d2024", rough=0.52, spec=0.25),
    "brow": make_mat("MAT_Brow_WarmBrown", "#573d39", rough=0.58, spec=0.18),
    "mouth": make_mat("MAT_Mouth_Cavity", "#4f1d28", rough=0.5, spec=0.22),
    "tongue": make_mat("MAT_Tongue", "#e87f8e", rough=0.42, spec=0.3),
    "teeth": make_mat("MAT_Teeth", "#f6f0e9", rough=0.3, spec=0.35),
    "lip": make_mat("MAT_Lip_Rose", "#7c3a43", rough=0.48, spec=0.25),
    "blush": make_mat("MAT_Blush_Hatch", "#c9848c", rough=0.65, spec=0.2),
    "silver": make_mat("MAT_Silver", "#c4c6cd", rough=0.22, metallic=0.94, spec=0.5),
    "silver_dark": make_mat("MAT_Silver_Recess", "#55565f", rough=0.42, metallic=0.72, spec=0.35),
    "floor": make_mat("MAT_Studio_Floor", "#f6f5f2", rough=0.88, spec=0.2),
}


def add_fabric_microbump(mat, scale=190.0, strength=0.10, distance=0.020):
    """Fine procedural nap so plush surfaces do not look like smooth plastic."""
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        return
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.5
    noise.inputs["Roughness"].default_value = 0.62
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


for _mat_key, _m_scale, _m_strength, _m_dist in (
        ("hood", 175.0, 0.11, 0.022), ("belly", 165.0, 0.10, 0.018),
        ("yellow", 150.0, 0.10, 0.016), ("skin", 210.0, 0.045, 0.009),
        ("hood_white", 170.0, 0.08, 0.012)):
    add_fabric_microbump(MAT[_mat_key], _m_scale, _m_strength, _m_dist)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def pchip(xs, ys, x):
    """Shape-preserving cubic Hermite interpolation on a monotone coordinate."""
    n = len(xs)
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, n - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    i = lo
    h = xs[i + 1] - xs[i]

    def slope(j):
        if j == 0:
            d = (ys[1] - ys[0]) / (xs[1] - xs[0])
            return d
        if j == n - 1:
            return (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        a = (ys[j] - ys[j - 1]) / (xs[j] - xs[j - 1])
        b = (ys[j + 1] - ys[j]) / (xs[j + 1] - xs[j])
        if a * b <= 0:
            return 0.0
        m = (a + b) * 0.5
        lim = 3.0 * min(abs(a), abs(b))
        if abs(m) > lim:
            m = math.copysign(lim, m)
        return m

    m0, m1 = slope(i), slope(i + 1)
    u = (x - xs[i]) / h
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    return h00 * ys[i] + h10 * h * m0 + h01 * ys[i + 1] + h11 * h * m1


class Profile1D:
    def __init__(self, pairs):
        pairs = sorted(pairs)
        self.xs = [p[0] for p in pairs]
        self.ys = [p[1] for p in pairs]

    def __call__(self, x):
        return pchip(self.xs, self.ys, x)


def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mesh_object(name, verts, faces, coll, mat=None, smooth=True, recalc=False,
                origin=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if mat is not None:
        mesh.materials.append(mat)
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
    if origin is not None:
        d = Vector(origin)
        for v in mesh.vertices:
            v.co -= d
        obj.location = d
    return obj


def reverse_faces(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()


def align_front(obj):
    """Orient an open front-facing patch toward the viewer (negative Y)."""
    me = obj.data
    me.calc_loop_triangles()
    avg = Vector((0, 0, 0))
    for poly in me.polygons:
        avg += poly.normal * poly.area
    if avg.y > 0:
        reverse_faces(obj)


def apply_mod(obj, mod):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


def add_subsurf(obj, levels=1, render_levels=None):
    mod = obj.modifiers.new("Surface_Smoothing", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels if render_levels is None else render_levels
    return mod


def add_solidify(obj, thickness=0.02, offset=-1.0):
    mod = obj.modifiers.new("Plush_Edge_Thickness", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = offset
    mod.use_rim = True
    return mod


def add_bevel(obj, width=0.02, segments=2, angle_deg=42.0):
    mod = obj.modifiers.new("Soft_Edge_Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle_deg)
    mod.harden_normals = False
    return mod


def join_objects(objs, name, coll):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def make_vertical_solid(name, zmin, zmax, radii_fn, coll, mat, nz=72, nseg=96,
                        recalc=True, subsurf=0):
    """Closed ring-lofted solid. radii_fn(z) -> (rx, ry, y_center)."""
    verts = []
    faces = []
    rx0, ry0, yc0 = radii_fn(zmin)
    verts.append((0.0, yc0, zmin))
    rings = []
    for i in range(1, nz):
        z = zmin + (zmax - zmin) * i / nz
        rx, ry, yc = radii_fn(z)
        ring = []
        for j in range(nseg):
            t = TAU * j / nseg
            ring.append(len(verts))
            verts.append((rx * math.sin(t), yc - ry * math.cos(t), z))
        rings.append(ring)
    rx1, ry1, yc1 = radii_fn(zmax)
    top = len(verts)
    verts.append((0.0, yc1, zmax))
    # bottom cap
    first = rings[0]
    for j in range(nseg):
        faces.append((0, first[(j + 1) % nseg], first[j]))
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            k = (j + 1) % nseg
            faces.append((a[j], a[k], b[k], b[j]))
    last = rings[-1]
    for j in range(nseg):
        faces.append((last[j], last[(j + 1) % nseg], top))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=recalc)
    if subsurf:
        add_subsurf(obj, subsurf)
    return obj


def make_ellipsoid(name, center, radii, coll, mat, basis=None, nseg=40, nring=20,
                   recalc=True):
    """Ellipsoid whose local X/Y/Z half-axes are the columns of basis (or world)."""
    c = Vector(center)
    rx, ry, rz = radii
    if basis is None:
        U, V, W = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    else:
        U, V, W = [Vector(b).normalized() for b in basis]
    verts = []
    faces = []

    def add_local(x, y, z):
        verts.append(tuple(c + U * x + V * y + W * z))
        return len(verts) - 1

    bot = add_local(0, 0, -rz)
    rings = []
    for i in range(1, nring):
        lat = -math.pi / 2 + math.pi * i / nring
        rr = math.cos(lat)
        zz = math.sin(lat)
        ring = []
        for j in range(nseg):
            lon = TAU * j / nseg
            ring.append(add_local(rr * math.cos(lon) * rx, rr * math.sin(lon) * ry, zz * rz))
        rings.append(ring)
    top = add_local(0, 0, rz)
    first = rings[0]
    for j in range(nseg):
        faces.append((bot, first[(j + 1) % nseg], first[j]))
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            k = (j + 1) % nseg
            faces.append((a[j], a[k], b[k], b[j]))
    last = rings[-1]
    for j in range(nseg):
        faces.append((last[j], last[(j + 1) % nseg], top))
    return mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=recalc)


def catmull_nd(ctrl, per_seg=7, closed=False):
    """Uniform Catmull-Rom through control tuples of any dimension."""
    pts = [tuple(float(v) for v in p) for p in ctrl]
    n = len(pts)
    out = []
    if closed:
        for i in range(n):
            p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
            for k in range(per_seg):
                u = k / per_seg
                out.append(tuple(
                    0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * u +
                           (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * u * u +
                           (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * u ** 3)
                    for d in range(len(p1))))
        return out
    for i in range(n - 1):
        p0 = pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(i + 2, n - 1)]
        for k in range(per_seg):
            u = k / per_seg
            out.append(tuple(
                0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * u +
                       (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * u * u +
                       (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * u ** 3)
                for d in range(len(p1))))
    out.append(pts[-1])
    return out


def make_tube_loft(name, centers, U, V, widths, depths, coll, mat, nseg=16,
                   recalc=True, cap_start=True, cap_end=True, superexp=2.0):
    """Closed loft with an elliptical/superelliptical section."""
    n = len(centers)
    verts = []
    faces = []
    rings = []
    for i in range(n):
        ring = []
        c = Vector(centers[i])
        u = Vector(U[i])
        v = Vector(V[i])
        w = max(widths[i], 0.001)
        d = max(depths[i], 0.001)
        for j in range(nseg):
            a = TAU * j / nseg
            ca, sa = math.cos(a), math.sin(a)
            if superexp != 2.0:
                ca = math.copysign(abs(ca) ** (2.0 / superexp), ca)
                sa = math.copysign(abs(sa) ** (2.0 / superexp), sa)
            ring.append(len(verts))
            verts.append(tuple(c + u * (w * ca) + v * (d * sa)))
        rings.append(ring)
    ci0 = len(verts)
    verts.append(tuple(Vector(centers[0]) - Vector(U[0]) * 0 if False else Vector(centers[0])))
    ci1 = len(verts)
    verts.append(tuple(Vector(centers[-1])))
    if cap_start:
        r = rings[0]
        for j in range(nseg):
            faces.append((ci0, r[(j + 1) % nseg], r[j]))
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            k = (j + 1) % nseg
            faces.append((a[j], a[k], b[k], b[j]))
    if cap_end:
        r = rings[-1]
        for j in range(nseg):
            faces.append((r[j], r[(j + 1) % nseg], ci1))
    return mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=recalc)


def make_lock(name, ctrl, coll, mat, width_hint=(1, 0, 0), per_seg=7, nseg=12,
              superexp=2.0):
    """Hair lock built from Catmull-Rom control tuples (x,y,z,halfwidth,halfdepth)."""
    pts = catmull_nd(ctrl, per_seg=per_seg)
    centers = [p[:3] for p in pts]
    widths = [max(0.012, p[3]) for p in pts]
    depths = [max(0.009, p[4]) for p in pts]
    n = len(centers)
    U, V = [], []
    hint = Vector(width_hint).normalized()
    prev_u = None
    for i in range(n):
        if i == 0:
            t = Vector(centers[1]) - Vector(centers[0])
        elif i == n - 1:
            t = Vector(centers[-1]) - Vector(centers[-2])
        else:
            t = Vector(centers[i + 1]) - Vector(centers[i - 1])
        t.normalize()
        u = hint - t * hint.dot(t)
        if u.length < 1e-4:
            if prev_u is not None:
                u = prev_u - t * prev_u.dot(t)
            else:
                u = t.cross(Vector((0, 1, 0)))
        u.normalize()
        v = t.cross(u).normalized()
        U.append(u)
        V.append(v)
        prev_u = u
    return make_tube_loft(name, centers, U, V, widths, depths, coll, mat,
                          nseg=nseg, recalc=True, cap_start=True, cap_end=True,
                          superexp=superexp)


def make_grid_patch(name, rows, coll, mat, front=True, solidify=0.0, recalc=False):
    """rows: list of equal-length lists of 3-tuples; quads between rows."""
    nr, nc = len(rows), len(rows[0])
    verts = [tuple(p) for row in rows for p in row]
    faces = []
    for i in range(nr - 1):
        for j in range(nc - 1):
            a = i * nc + j
            b = a + 1
            c = (i + 1) * nc + j + 1
            d = (i + 1) * nc + j
            faces.append((a, b, c, d))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=recalc)
    if front:
        align_front(obj)
    if solidify:
        add_solidify(obj, solidify, offset=-1.0)
    return obj


# ---------------------------------------------------------------------------
# Hood / head profiles
# ---------------------------------------------------------------------------

# Penguin hood silhouette, measured from the reference (landscape coordinates).
HOOD_Z = [5.02, 5.16, 5.30, 5.47, 5.68, 5.88, 6.08, 6.29, 6.49, 6.70, 6.91,
          7.11, 7.32, 7.53, 7.73, 7.94, 8.14, 8.35, 8.56, 8.76, 8.97, 9.18,
          9.38, 9.58, 9.77, 9.93, 10.06, 10.13]
HOOD_RX = [0.85, 1.25, 1.62, 1.96, 2.25, 2.47, 2.62, 2.72, 2.75, 2.75, 2.73,
           2.69, 2.65, 2.60, 2.55, 2.49, 2.42, 2.34, 2.25, 2.17, 2.07, 1.93,
           1.74, 1.49, 1.19, 0.85, 0.44, 0.00]
HOOD_YB = [1.15, 1.55, 1.85, 2.15, 2.40, 2.55, 2.64, 2.72, 2.77, 2.80, 2.81,
           2.79, 2.76, 2.70, 2.65, 2.60, 2.54, 2.45, 2.35, 2.27, 2.19, 2.06,
           1.90, 1.72, 1.47, 1.10, 0.60, 0.15]
HOOD_YF = [-0.15, -0.45, -0.75, -1.00, -1.20, -1.30, -1.36, -1.40, -1.43, -1.45,
           -1.46, -1.46, -1.45, -1.44, -1.44, -1.45, -1.48, -1.50, -1.35, -1.12,
           -0.90, -0.78, -0.70, -0.80, -0.90, -0.70, -0.35, 0.00]
hood_rx_p = Profile1D(zip(HOOD_Z, HOOD_RX))
hood_yb_p = Profile1D(zip(HOOD_Z, HOOD_YB))
hood_yf_p = Profile1D(zip(HOOD_Z, HOOD_YF))


def hood_params(z):
    z = max(HOOD_Z[0], min(HOOD_Z[-1], z))
    rx = max(0.0, hood_rx_p(z))
    yb = hood_yb_p(z)
    yf = hood_yf_p(z)
    yc = 0.5 * (yb + yf)
    ry = max(0.05, 0.5 * (yb - yf))
    return rx, ry, yc


def hood_front_y(x, z):
    rx, ry, yc = hood_params(z)
    q = 1.0 - (x / max(rx, 1e-4)) ** 2
    q = max(0.01, q)
    return yc - ry * math.sqrt(q)


def hood_side_x(y, z):
    rx, ry, yc = hood_params(z)
    q = max(0.01, 1.0 - ((y - yc) / max(ry, 1e-4)) ** 2)
    return rx * math.sqrt(q)


def hood_normal(x, z, eps=0.012):
    p0 = Vector((x, hood_front_y(x, z), z))
    px1 = Vector((x + eps, hood_front_y(x + eps, z), z))
    px0 = Vector((x - eps, hood_front_y(x - eps, z), z))
    pz1 = Vector((x, hood_front_y(x, z + eps), z + eps))
    pz0 = Vector((x, hood_front_y(x, z - eps), z - eps))
    n = (px1 - px0).cross(pz1 - pz0)
    if n.length < 1e-8:
        return Vector((0, -1, 0))
    n.normalize()
    if n.y > 0:
        n = -n
    return n


# Face / head superellipse (fuller forehead and cheeks than a plain ellipsoid).
HEAD_C = Vector((0.0, -0.86, 6.80))
HEAD_RX, HEAD_RY, HEAD_RZ = 1.68, 1.25, 1.65


def head_vertical_factor(z):
    t = abs((z - HEAD_C.z) / HEAD_RZ)
    if t >= 1.0:
        return 0.0
    p = 3.0 if z >= HEAD_C.z else 2.25
    return math.sqrt(max(0.0, 1.0 - t ** p))


def head_params(z):
    f = head_vertical_factor(z)
    return HEAD_RX * f, HEAD_RY * f, HEAD_C.y


def face_y(x, z):
    rx, ry, yc = head_params(z)
    q = 1.0 - (x / max(rx, 1e-4)) ** 2
    q = max(0.012, q)
    return yc - ry * math.sqrt(q)


def face_normal(x, z, eps=0.008):
    p = [Vector((x, face_y(x, z), z)),
         Vector((x + eps, face_y(x + eps, z), z)),
         Vector((x - eps, face_y(x - eps, z), z)),
         Vector((x, face_y(x, z + eps), z + eps)),
         Vector((x, face_y(x, z - eps), z - eps))]
    n = (p[1] - p[2]).cross(p[3] - p[4])
    if n.length < 1e-8:
        return Vector((0, -1, 0))
    n.normalize()
    if n.y > 0:
        n = -n
    return n


# ---------------------------------------------------------------------------
# 01 — Hood (plush penguin hat), beak, eyes, side footprint emblem
# ---------------------------------------------------------------------------

def build_hood():
    rxs = [p[1] for p in zip(HOOD_Z, HOOD_RX)]
    # z is the lofting coordinate. Add a tiny nonzero radius near the caps so
    # the cap fans do not produce degenerate triangles.
    zmin, zmax = HOOD_Z[0], HOOD_Z[-1]

    def radii(z):
        return hood_params(z)

    hood = make_vertical_solid("Hood_Plush_Shell", zmin, zmax, radii, HOOD_COLL,
                               MAT["hood"], nz=128, nseg=160, recalc=True)

    # Carve the large tilted-oval face opening by deleting the outer faces that
    # fall inside a virtual ellipsoid positioned in front of the hood. This is
    # a true open hood (not a texture or a painted face plate).
    cut_center = Vector((0.0, -3.0, 6.95))
    cut_radii = Vector((1.86, 3.0, 2.0))

    def inside_cut(p):
        dx = (p.x - cut_center.x) / cut_radii.x
        dy = (p.y - cut_center.y) / cut_radii.y
        dz = (p.z - cut_center.z) / cut_radii.z
        return dx * dx + dy * dy + dz * dz < 1.0

    me = hood.data
    centers = [poly.center.copy() for poly in me.polygons]
    keep = []
    for i, c in enumerate(centers):
        if not (inside_cut(c) and c.y < -0.35):
            keep.append(i)
    # delete via bmesh so all connectivity is rebuilt correctly
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    to_del = [bm.faces[i] for i in range(len(bm.faces)) if i not in set(keep)]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    # remove now-unused vertices
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    add_solidify(hood, 0.11, offset=-1.0)
    add_bevel(hood, 0.048, segments=3, angle_deg=55.0)
    hood["part"] = "open plush penguin hood, carved face opening"

    # ---- penguin beak (rounded diamond wedge, mirrored around X=0) ----
    # Stations from the hood attachment out to the projecting tip.
    beak_stations = [
        # y, half-width(x), center-z, half-height
        (-1.10, 0.66, 9.156, 0.315),
        (-1.35, 0.76, 9.158, 0.370),
        (-1.62, 0.82, 9.170, 0.410),
        (-1.86, 0.69, 9.135, 0.350),
        (-2.06, 0.49, 9.075, 0.255),
        (-2.21, 0.27, 9.025, 0.145),
        (-2.29, 0.045, 9.003, 0.025),
    ]
    verts, faces = [], []
    nseg = 32
    for y, w, zc, h in beak_stations:
        for j in range(nseg):
            a = TAU * j / nseg
            ca, sa = math.cos(a), math.sin(a)
            # superellipse in the X-Z plane gives the plush diamond/oval blend
            ca = math.copysign(abs(ca) ** 0.74, ca)
            sa = math.copysign(abs(sa) ** 0.86, sa)
            verts.append((w * ca, y, zc + h * sa))
    for i in range(len(beak_stations) - 1):
        a = i * nseg
        b = (i + 1) * nseg
        for j in range(nseg):
            k = (j + 1) % nseg
            faces.append((a + j, a + k, b + k, b + j))
    # root cap and tip cap
    c0 = len(verts)
    verts.append((0.0, beak_stations[0][0], beak_stations[0][2]))
    c1 = len(verts)
    verts.append((0.0, beak_stations[-1][0], beak_stations[-1][2]))
    for j in range(nseg):
        k = (j + 1) % nseg
        faces.append((c0, k, j))
        a = (len(beak_stations) - 1) * nseg
        faces.append((a + j, a + k, c1))
    beak = mesh_object("Hood_Beak_Gold", verts, faces, HOOD_COLL, MAT["yellow"],
                       smooth=True, recalc=True)
    add_subsurf(beak, 1)
    # tiny inset crease line near the lower ridge: matches the folded plush beak
    # (kept as geometry rather than a texture).
    beak["part"] = "inflated yellow penguin beak"

    # ---- penguin eyes on the hood crown ----
    for s, tag in ((-1, "R"), (1, "L")):
        ex, ez = s * 0.87, 9.43
        # white oval rim
        make_ellipse_patch(
            f"Hood_Eye_{tag}_White_Rim", ex, ez, 0.305, 0.255,
            MAT["hood_white"], hood_front_y, offset=0.030, coll=HOOD_COLL,
            angle_deg=-10.0 * s)
        # dark oval pupil, slightly lower/inner like the reference
        make_ellipse_patch(
            f"Hood_Eye_{tag}_Pupil", ex - 0.028 * s, ez - 0.012, 0.172, 0.200,
            MAT["pupil"], hood_front_y, offset=0.060, coll=HOOD_COLL,
            angle_deg=-13.0 * s)
        # subtle outer white roll (a thin ring just behind the rim edge)
        pupil_ring_rx, pupil_ring_rz = 0.190, 0.213
        # A slightly raised ridge in white gel material makes the rim read plump.
        make_ellipse_ring_patch(
            f"Hood_Eye_{tag}_Rim_Roll", ex - 0.028 * s, ez - 0.012,
            pupil_ring_rx, pupil_ring_rz, 0.026, MAT["hood_white"],
            hood_front_y, offset=0.043, coll=HOOD_COLL)

    # ---- white three-toed footprint emblem on the character's left hood side ----
    build_hood_emblem()

    return hood


def make_ellipse_patch(name, cx, cz, rx, rz, mat, surface_fn, offset=0.02,
                       coll=None, angle_deg=0.0, nr=10, ns=56, bulge=0.0):
    """An elliptical relief patch that follows a surface y = surface_fn(x,z)."""
    coll = coll or FACE_COLL
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    verts = []
    faces = []
    # center
    x0, z0 = cx, cz
    verts.append((x0, surface_fn(x0, z0) - offset - bulge, z0))
    for i in range(1, nr + 1):
        rr = i / nr
        for j in range(ns):
            t = TAU * j / ns
            u, v = rx * rr * math.cos(t), rz * rr * math.sin(t)
            x = cx + u * ca - v * sa
            z = cz + u * sa + v * ca
            # domed front for the interior, zero at the outline
            add = bulge * (1.0 - rr * rr)
            verts.append((x, surface_fn(x, z) - offset - add, z))
    for j in range(ns):
        faces.append((0, 1 + j, 1 + (j + 1) % ns))
    for i in range(1, nr):
        for j in range(ns):
            k = (j + 1) % ns
            a = 1 + (i - 1) * ns + j
            b = 1 + (i - 1) * ns + k
            c = 1 + i * ns + k
            d = 1 + i * ns + j
            faces.append((a, b, c, d))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True)
    align_front(obj)
    return obj


def make_ellipse_ring_patch(name, cx, cz, rx, rz, width, mat, surface_fn,
                            offset=0.02, coll=None, angle_deg=0.0, nr=4, ns=64):
    coll = coll or FACE_COLL
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    verts = []
    faces = []
    for i in range(nr + 1):
        f = 1.0 - width * (i / nr) / max(rx, 1e-5) if False else 1.0 - (width / rx) * (i / nr)
        f = max(0.05, f)
        for j in range(ns):
            t = TAU * j / ns
            u, v = rx * f * math.cos(t), rz * f * math.sin(t)
            x = cx + u * ca - v * sa
            z = cz + u * sa + v * ca
            verts.append((x, surface_fn(x, z) - offset, z))
    for i in range(nr):
        for j in range(ns):
            k = (j + 1) % ns
            a = i * ns + j
            b = i * ns + k
            c = (i + 1) * ns + k
            d = (i + 1) * ns + j
            faces.append((a, b, c, d))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True)
    align_front(obj)
    return obj


def build_hood_emblem():
    """White bird-foot-shaped applique on the +X hood side."""
    # Local 2D coordinates: u = +Y (screen right in the side view), v = +Z.
    # A plump rounded heel, two splayed toes and a taller centre toe.
    outline = [
        (-0.00, -0.39), (0.12, -0.37), (0.22, -0.28), (0.28, -0.14),
        (0.31, 0.01), (0.38, 0.13), (0.37, 0.23), (0.30, 0.28),
        (0.24, 0.24), (0.22, 0.13), (0.20, 0.02),
        (0.13, 0.16), (0.07, 0.35), (0.01, 0.47), (-0.04, 0.49),
        (-0.095, 0.44), (-0.13, 0.28), (-0.14, 0.14),
        (-0.21, 0.22), (-0.29, 0.24), (-0.345, 0.19), (-0.33, 0.10),
        (-0.25, 0.00), (-0.22, -0.13), (-0.17, -0.28), (-0.09, -0.37),
    ]
    cy, cz = -0.13, 8.45
    # local 2D outline -> points on the +X hood surface
    pts3 = []
    for u, v in outline:
        y, z = cy + u, cz + v
        x = hood_side_x(y, z)
        pts3.append((x, y, z))

    # Use Blender's tessellator for the n-gon.
    from mathutils.geometry import tessellate_polygon
    vec2 = [Vector((u, v, 0.0)) for u, v in outline]
    tris = tessellate_polygon([vec2])
    verts_front = []
    for x, y, z in pts3:
        # move outwards in +X and smooth along surface a touch
        verts_front.append((x + 0.035, y, z))
    verts_back = [(x - 0.025, y, z) for x, y, z in pts3]
    n = len(outline)
    verts = verts_front + verts_back
    faces = []
    for a, b, c in tris:
        faces.append((a, b, c))
        faces.append((a + n, c + n, b + n))
    # sides
    # boundary edges of triangulation
    edge_count = {}
    for tri in tris:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            key = tuple(sorted((a, b)))
            edge_count[key] = edge_count.get(key, 0) + 1
    for (a, b), count in edge_count.items():
        if count == 1:
            faces.append((a, b, b + n, a + n))
    obj = mesh_object("Hood_Footprint_Emblem_L", verts, faces, HOOD_COLL,
                      MAT["hood_white"], smooth=True, recalc=True)
    add_bevel(obj, 0.022, segments=2, angle_deg=45.0)
    add_subsurf(obj, 1)
    obj["part"] = "white three-toed footprint applique on left hood panel"


def build_hood_opening_piping():
    """Soft raised welt around the carved face opening, mostly under the hair."""
    # The welt follows an analytic ring around the front of the hood: at each
    # z, the opening boundary is the intersection with the same cutting ellipsoid.
    cut_c = Vector((0.0, -3.0, 6.95))
    cut_r = Vector((1.86, 3.0, 2.0))
    pts = []
    # sample z from low to high; at each z find the boundary angle on the ellipse
    # just outside the cutter, then project onto hood surface.
    for i in range(49):
        z = 5.62 + (8.72 - 5.62) * i / 48
        dz = (z - cut_c.z) / cut_r.z
        q = max(0.001, 1 - dz * dz)
        rx = hood_rx_p(z)
        # x at cutter/hood intersection is approximately cut_r.x * sqrt(q)
        # and shrink slightly near the top and bottom closures.
        env = math.sin(math.pi * i / 48) ** 0.25
        x = min(rx * 0.92, cut_r.x * math.sqrt(q) * env * 0.92)
        # choose the hood-surface point with that x at the front-side boundary
        yr = cut_c.y + cut_r.y * math.sqrt(max(0.0, 1 - (x / cut_r.x) ** 2 - dz * dz))
        y = min(hood_front_y(x, z), yr)
        pts.append((x, y - 0.02, z))
    # build left & right welt
    for s, tag in ((-1, "R"), (1, "L")):
        pp = [pts[i] for i in range(len(pts) - 1, -1, -1)] if False else pts
        # path from low-left around top to low-right: construct explicit control
        ring = [(-p[0], p[1], p[2]) for p in pp[::-1]] + pp[1:]
        centers = [Vector(p) for p in ring]
        # skip if path has duplicate near-top points
        U, V = [], []
        for i, c in enumerate(centers):
            t = centers[min(i + 1, len(centers) - 1)] - centers[max(i - 1, 0)]
            if t.length < 1e-6:
                t = Vector((1, 0, 0))
            t.normalize()
            u = Vector((0, -1, 0))
            u = (u - t * u.dot(t))
            if u.length < 1e-4:
                u = Vector((1, 0, 0))
            u.normalize()
            v = t.cross(u).normalized()
            U.append(u)
            V.append(v)
        obj = make_tube_loft(f"Hood_Opening_Welt_{tag}", centers, U, V,
                             [0.045] * len(centers), [0.035] * len(centers),
                             HOOD_COLL, MAT["hood"], nseg=10, recalc=True)
        add_subsurf(obj, 1)
        # only need to build the welt once; its two sides above were meant as a
        # sanity check and would coincide. Remove the mirrored duplicate.
        if s == -1:
            bpy.data.objects.remove(obj, do_unlink=True)
            break


# ---------------------------------------------------------------------------
# 02 — Face
# ---------------------------------------------------------------------------


def build_head():
    zmin = HEAD_C.z - HEAD_RZ
    zmax = HEAD_C.z + HEAD_RZ
    head = make_vertical_solid("Head_Skin", zmin, zmax, head_params, FACE_COLL,
                               MAT["skin"], nz=96, nseg=128, recalc=True)
    head["part"] = "chibi head with full cheeks and superelliptic forehead"
    # small soft nose
    nz = 6.33
    ny = face_y(0.0, nz) - 0.055
    make_ellipsoid("Nose_Button", (0.0, ny, nz), (0.092, 0.085, 0.068),
                   FACE_COLL, MAT["nose"], nseg=32, nring=18)

    build_eyes()
    build_mouth()
    build_blush_marks()
    return head


def build_eyes():
    # Local eye coordinate: ex is the eye centre; q is measured outwards
    # (away from the nose) so the two sides mirror exactly.
    for s, tag in ((-1, "R"), (1, "L")):
        ex, ez = s * 1.035, 6.76
        # Eye white / full sclera oval
        make_ellipse_patch(
            f"Eye_{tag}_Sclera", ex, ez, 0.555, 0.452, MAT["eye_white"],
            face_y, offset=0.020, coll=FACE_COLL, nr=12, ns=72, bulge=0.005)
        # Outer dark iris disc
        ix, iz = s * 0.950, ez - 0.006
        make_ellipse_patch(
            f"Eye_{tag}_Iris_Base", ix, iz, 0.390, 0.405, MAT["iris"],
            face_y, offset=0.036, coll=FACE_COLL, nr=12, ns=64, bulge=0.010)
        # Slightly lighter lower crescent disc (sits behind the dark pupil)
        make_ellipse_patch(
            f"Eye_{tag}_Iris_LowerGlow", ix, iz - 0.123, 0.325, 0.222,
            MAT["iris_light"], face_y, offset=0.042, coll=FACE_COLL, nr=10,
            ns=56, bulge=0.006)
        # Inner ring glint behind pupil
        make_ellipse_patch(
            f"Eye_{tag}_Iris_Inner", ix, iz - 0.040, 0.270, 0.265,
            MAT["iris_rim"], face_y, offset=0.046, coll=FACE_COLL, nr=10,
            ns=56, bulge=0.005)
        # Deep charcoal pupil, tall oval
        make_ellipse_patch(
            f"Eye_{tag}_Pupil", ix, iz + 0.020, 0.182, 0.250, MAT["pupil"],
            face_y, offset=0.054, coll=FACE_COLL, nr=12, ns=56, bulge=0.008)
        # Main upper-left catch light (rotated rounded oval)
        make_ellipse_patch(
            f"Eye_{tag}_Catchlight_Big", ix - 0.112, iz + 0.130, 0.074, 0.096,
            MAT["highlight"], face_y, offset=0.066, coll=FACE_COLL,
            angle_deg=-22.0, nr=5, ns=32)
        # Small lower-right catch light
        make_ellipse_patch(
            f"Eye_{tag}_Catchlight_Small", ix + 0.165, iz - 0.155, 0.040, 0.045,
            MAT["highlight"], face_y, offset=0.066, coll=FACE_COLL,
            angle_deg=-15.0, nr=4, ns=28)
        # Tiny top inner glint
        make_ellipse_patch(
            f"Eye_{tag}_Catchlight_Tiny", ix + 0.104, iz + 0.185, 0.020, 0.026,
            MAT["highlight"], face_y, offset=0.066, coll=FACE_COLL,
            angle_deg=-20.0, nr=3, ns=20)

        # Eyebrow — thin, arched, partly disappearing under the fringe.
        # q coordinates: inner negative, outer positive.
        br = [(-0.36, 7.275, 0.006), (-0.20, 7.330, 0.021), (0.02, 7.362, 0.024),
              (0.24, 7.337, 0.020), (0.45, 7.268, 0.006)]
        ctrl = [(ex + s * q, z, w) for q, z, w in br]
        make_face_ribbon(f"Eye_{tag}_Eyebrow", ctrl, MAT["brow"], FACE_COLL,
                         offset=0.058, thickness=0.012)

        # Thick upper eyelash ribbon. 2D controls: outward coordinate q, z, halfwidth.
        lash = [
            (-0.50, 6.995, 0.012),
            (-0.40, 7.090, 0.044),
            (-0.22, 7.185, 0.060),
            (0.02, 7.225, 0.064),
            (0.27, 7.200, 0.057),
            (0.47, 7.110, 0.047),
            (0.62, 7.040, 0.030),
            (0.735, 7.050, 0.008),
        ]
        ctrl = [(ex + s * q, z, w) for q, z, w in lash]
        make_face_ribbon(f"Eye_{tag}_Upper_Lash", ctrl, MAT["lash"], FACE_COLL,
                         offset=0.074, thickness=0.025)
        # soft lower lash line (thin, follows the lower outer rim)
        low = [(0.54, 6.62, 0.006), (0.40, 6.42, 0.018),
               (0.17, 6.325, 0.020), (-0.08, 6.315, 0.013), (-0.26, 6.36, 0.004)]
        ctrl = [(ex + s * q, z, w) for q, z, w in low]
        make_face_ribbon(f"Eye_{tag}_Lower_Lash", ctrl, MAT["lash"], FACE_COLL,
                         offset=0.060, thickness=0.010)
        # Small outer-corner lash flicks (two tiny pointed strokes)
        for k, (q0, z0, q1, z1) in enumerate(((0.54, 6.76, 0.67, 6.83),
                                               (0.50, 6.69, 0.63, 6.70))):
            ctrl = [(ex + s * q0, z0, 0.025), (ex + s * (q0 + q1) / 2,
                                                (z0 + z1) / 2 + 0.008, 0.016),
                    (ex + s * q1, z1, 0.003)]
            make_face_ribbon(f"Eye_{tag}_Lash_Flick_{k+1}", ctrl, MAT["lash"],
                             FACE_COLL, offset=0.068, thickness=0.014)


def make_face_ribbon(name, ctrl, mat, coll, offset=0.04, thickness=0.015,
                     per_seg=8, surface_fn=face_y):
    """Ribbon following a 2D (x,z,halfwidth) path on the face surface."""
    pts = catmull_nd(ctrl, per_seg=per_seg)
    left, right = [], []
    n = len(pts)
    for i, p in enumerate(pts):
        x, z, w = p
        if i == 0:
            dx = pts[1][0] - pts[0][0]
            dz = pts[1][1] - pts[0][1]
        elif i == n - 1:
            dx = pts[-1][0] - pts[-2][0]
            dz = pts[-1][1] - pts[-2][1]
        else:
            dx = pts[i + 1][0] - pts[i - 1][0]
            dz = pts[i + 1][1] - pts[i - 1][1]
        ll = math.hypot(dx, dz) or 1.0
        nx, nz = -dz / ll, dx / ll
        w = max(0.002, w)
        xl, zl = x + nx * w, z + nz * w
        xr, zr = x - nx * w, z - nz * w
        left.append((xl, surface_fn(xl, zl) - offset, zl))
        right.append((xr, surface_fn(xr, zr) - offset, zr))
    rows = [left, right]
    obj = make_grid_patch(name, rows, coll, mat, front=True, recalc=False)
    # mesh rows of 2 produce quads (i,j)->(i+1,j); orientation sorted by align_front
    add_solidify(obj, thickness, offset=-1.0)
    add_subsurf(obj, 1)
    return obj


def build_mouth():
    mw0, mwt = 0.342, 0.405
    ztop0, zc0 = 6.140, 6.170
    zbot0 = 5.625
    nu, nv = 40, 22

    def shape(u, v):
        # u: -1..1 across the mouth, v: 0 top .. 1 bottom
        zt = zc0 - (zc0 - ztop0) * (u * u) + 0.014 * (1 - u * u)
        zb = zbot0 + (ztop0 - zbot0) * (abs(u) ** 1.75)
        w = mw0 + (mwt - mw0) * (math.sin(math.pi * v) ** 0.8)
        x = u * w
        z = zt * (1 - v) + zb * v
        return x, z

    rows = []
    for i in range(nv + 1):
        v = i / nv
        row = []
        for j in range(nu + 1):
            u = -1 + 2 * j / nu
            x, z = shape(u, v)
            row.append((x, face_y(x, z) - 0.020, z))
        rows.append(row)
    make_grid_patch("Mouth_Cavity", rows, FACE_COLL, MAT["mouth"], front=True,
                    solidify=0.006)

    # Tongue: a soft oval sitting in the bottom of the oral cavity.
    cx, cz = 0.0, 5.792
    rx, rz = 0.208, 0.122
    nr, ns = 8, 48
    verts, faces = [], []
    verts.append((cx, face_y(cx, cz) - 0.030, cz))
    for i in range(1, nr + 1):
        rr = i / nr
        for j in range(ns):
            t = TAU * j / ns
            x = cx + rx * rr * math.cos(t)
            z = cz + rz * rr * math.sin(t)
            # only lower part of the ellipse reads as a tongue; this sits fully
            # inside the mouth outline
            verts.append((x, face_y(x, z) - 0.029 - 0.010 * (1 - rr * rr), z))
    for j in range(ns):
        faces.append((0, 1 + j, 1 + (j + 1) % ns))
    for i in range(1, nr):
        for j in range(ns):
            k = (j + 1) % ns
            a = 1 + (i - 1) * ns + j
            b = 1 + (i - 1) * ns + k
            c = 1 + i * ns + k
            d = 1 + i * ns + j
            faces.append((a, b, c, d))
    tongue = mesh_object("Mouth_Tongue", verts, faces, FACE_COLL, MAT["tongue"],
                         smooth=True)
    align_front(tongue)
    add_subsurf(tongue, 1)

    # Upper teeth: a thin curved strip under the top lip.
    tu, tv = 30, 5
    rows = []
    for i in range(tv + 1):
        v = i / tv
        row = []
        for j in range(tu + 1):
            u = -1 + 2 * j / tu
            x = u * 0.238
            z_top = 6.163 - 0.022 * u * u
            z_bot = 6.095 - 0.006 * u * u - 0.022 * math.sin(math.pi * min(1, abs(u) * 1.25))
            if abs(u) > 0.8:
                z_bot = z_top - (z_top - 6.095) * (1 - abs(u)) / 0.2 * 0.4
            z = z_top * (1 - v) + z_bot * v
            row.append((x, face_y(x, z) - 0.031, z))
        rows.append(row)
    make_grid_patch("Mouth_Upper_Teeth", rows, FACE_COLL, MAT["teeth"],
                    front=True, solidify=0.004)

    # Rose outline around the opening.
    out = []
    # top from left to right
    for j in range(-12, 13):
        u = j / 12
        x, z = shape(u, 0.0)
        out.append((x, z, 0.017 if abs(u) < 0.96 else 0.010))
    for j in range(1, 20):
        u = 1.0
        x, z = shape(u * (1 - j / 20), j / 20)
        # take boundary: at v>0, outline is u=±1
        uu = 1 - 2 * 0
        xb, zb = shape(1.0, j / 20)
        out.append((xb, zb, 0.013))
    # bottom right -> left
    for j in range(12, -13, -1):
        u = j / 12
        x, z = shape(u, 1.0)
        out.append((x, z, 0.014))
    for j in range(19, 0, -1):
        xb, zb = shape(-1.0, j / 20)
        out.append((xb, zb, 0.010))
    # Make a closed ribbon path via manual edges
    pts = []
    for x, z, w in out:
        pts.append((x, z, w))
    # smooth tiny jitter by averaging once (closed path)
    sm = []
    n = len(pts)
    for i in range(n):
        a = pts[(i - 1) % n]
        b = pts[i]
        c = pts[(i + 1) % n]
        sm.append(((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4,
                   (a[2] + 2 * b[2] + c[2]) / 4))
    make_closed_face_ribbon("Mouth_Lip_Outline", sm, MAT["lip"], FACE_COLL,
                            offset=0.050, thickness=0.014)


def make_closed_face_ribbon(name, loop, mat, coll, offset=0.04, thickness=0.012,
                            surface_fn=face_y):
    """Closed outline path of (x,z,halfwidth) tuples."""
    n = len(loop)
    left, right = [], []
    for i in range(n):
        x, z, w = loop[i]
        xp, zp, _ = loop[(i - 1) % n]
        xn, zn, _ = loop[(i + 1) % n]
        dx, dz = xn - xp, zn - zp
        ll = math.hypot(dx, dz) or 1.0
        nx, nz = -dz / ll, dx / ll
        xl, zl = x + nx * w, z + nz * w
        xr, zr = x - nx * w, z - nz * w
        left.append((xl, surface_fn(xl, zl) - offset, zl))
        right.append((xr, surface_fn(xr, zr) - offset, zr))
    # duplicate first ring to close
    left.append(left[0])
    right.append(right[0])
    obj = make_grid_patch(name, [left, right], coll, mat, front=True)
    add_solidify(obj, thickness, offset=-1.0)
    add_subsurf(obj, 1)
    return obj


def build_blush_marks():
    # Three short warm-rose hatch strokes on each cheek, following the face.
    for s, tag in ((-1, "R"), (1, "L")):
        for i in range(3):
            cx = s * (1.16 + i * 0.075)
            cz = 6.255 - i * 0.006
            ctrl = [
                (cx - s * 0.045, cz - 0.040, 0.003),
                (cx, cz, 0.013),
                (cx + s * 0.050, cz + 0.045, 0.003),
            ]
            make_face_ribbon(f"Blush_{tag}_{i+1}", ctrl, MAT["blush"], FACE_COLL,
                             offset=0.034, thickness=0.006, per_seg=5)


# ---------------------------------------------------------------------------
# 03 — Hair: core, blunt fringe and layered bob / flicks
# ---------------------------------------------------------------------------


def build_hair():
    # --- dark hair core / wig cap ---
    C = Vector((0.0, -0.50, 6.84))
    RX, RY, RZ = 1.88, 1.58, 1.92

    def cap_params(z):
        t = (z - C.z) / RZ
        f = math.sqrt(max(0.0, 1.0 - t * t)) if abs(t) < 1 else 0.0
        return RX * f, RY * f, C.y

    zmin, zmax = C.z - RZ, C.z + RZ
    core = make_vertical_solid("Hair_Core_WigCap", zmin, zmax, cap_params,
                               HAIR_COLL, MAT["hair"], nz=88, nseg=128,
                               recalc=True)
    # cut away the face window (oval centered at z=6.4) from the front half
    bm = bmesh.new()
    bm.from_mesh(core.data)
    bm.faces.ensure_lookup_table()
    doomed = []
    for f in bm.faces:
        c = f.calc_center_median()
        window = (c.x / 1.31) ** 2 + ((c.z - 6.28) / 1.22) ** 2
        if c.y < -1.05 and window < 1.0:
            doomed.append(f)
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(core.data)
    bm.free()
    add_solidify(core, 0.085, offset=-1.0)
    add_subsurf(core, 1)
    core["part"] = "charcoal hair cap/wig foundation"

    # Solid side-of-bob volumes.  They close the bob silhouette from the side,
    # fill the gaps between the sculpted locks, and sit behind the eye corner
    # so the side profile remains readable.  Depth extent ends at Y≈-1.76, in
    # front of which the face profile (Y≈-2.1) stays visible.
    for s, tag in ((-1, "R"), (1, "L")):
        shell = make_ellipsoid(
            f"Hair_Side_BobShell_{tag}", (s * 1.62, -1.00, 6.66),
            (0.22, 0.76, 1.32), HAIR_COLL, MAT["hair"], nseg=56, nring=32,
            recalc=True)
        shell["part"] = "solid bob side volume under the layered locks"

    # --- blunt fringe: one continuous silky curtain with soft combed grooves ---
    # The reference fringe is a row of thin flat hair ribbons, not a block of
    # separate tubes.  We model a continuous shell whose front face is gently
    # corrugated per lock (15 locks), with a small lower-edge lobe per lock, and
    # fan it narrower toward the crown.
    nlocks = 15
    tipbase = [7.438, 7.410, 7.428, 7.392, 7.417, 7.384, 7.405, 7.380,
               7.405, 7.386, 7.417, 7.393, 7.426, 7.404, 7.438]
    yf_prof = Profile1D([
        (7.25, -2.080), (7.55, -2.105), (7.95, -2.105),
        (8.25, -1.985), (8.55, -1.690), (8.78, -1.200),
    ])
    nx_bangs, nv_bangs = nlocks * 10, 36
    bangs_rows = []
    for jv in range(nv_bangs + 1):
        v = jv / nv_bangs
        row = []
        for ju in range(nx_bangs + 1):
            u = -1.0 + 2.0 * ju / nx_bangs
            li = min(nlocks - 1, max(0, int((u + 1.0) * 0.5 * nlocks)))
            t = (u - (-1.0 + (li + 0.5) * 2.0 / nlocks)) * nlocks / 2.0
            t = max(-1.0, min(1.0, t))
            zb = tipbase[li] - 0.032 * (max(0.0, 1.0 - t * t) ** 0.75)
            # the top boundary arches down toward the temples so the combed
            # fringe merges under the side locks and the hood rim
            ztop = 8.78 - 0.30 * (abs(u) ** 1.5)
            z = zb + v * (ztop - zb)
            sfan = 1.0 - 0.18 * v
            x = u * 1.32 * sfan
            y = yf_prof(z)
            # soft convex curve across the forehead (sides tuck back under hood)
            y += 0.18 * (u * sfan) ** 2 + 0.05 * u ** 4
            # rounded ribbon bulge at lock centres, pinched groove at each seam
            ridge = max(0.0, math.cos(1.5707963 * t)) ** 0.56
            amp = 0.042 * (0.38 + 0.62 * (1.0 - v) ** 0.7)
            y -= ridge * amp
            row.append((x, y, z))
        bangs_rows.append(row)
    fringe = make_grid_patch("Hair_Fringe_Combed_Curtain", bangs_rows, HAIR_COLL,
                             MAT["hair"], front=False, recalc=True)
    me = fringe.data
    me.update()
    ny = sum(p.normal.y * p.area for p in me.polygons)
    if ny > 0:
        reverse_faces(fringe)
    add_solidify(fringe, 0.050, offset=0.0)
    add_subsurf(fringe, 1)
    fringe["part"] = "combed frontal fringe curtain with 15 soft lower lobes"

    # a few fine accent strands lying on the fringe surface
    for i, (xc, tz) in enumerate(((-0.97, 7.25), (-0.34, 7.26), (0.37, 7.26),
                                  (0.91, 7.25), (1.12, 7.29))):
        ctrl = [
            (xc * 0.9, -1.94, 8.25, 0.025, 0.026),
            (xc, -2.115, 7.82, 0.044, 0.028),
            (xc * 1.01, -2.115, 7.46, 0.037, 0.025),
            (xc * 1.03, -2.075, tz, 0.008, 0.011),
        ]
        make_lock(f"Hair_Fringe_Wisp_{i+1:02d}", ctrl, HAIR_COLL, MAT["hair_hi"],
                  width_hint=(1, 0, 0), per_seg=8, nseg=10, superexp=2.0)

    # --- side locks ---
    # Each ctrl tuple: root -> temple -> fullest cheek bob -> inward curl -> tip.
    # These sit BEHIND the facial plane in depth, leaving the profile clean in
    # the side view while the front view still sees the wide bob framing the face.
    side_sets = [
        # diagonal temple lock blending the fringe edge into the bob
        ("TempleBridge", [
            (1.03, -1.82, 8.56, 0.050, 0.035),
            (1.25, -1.93, 8.24, 0.130, 0.060),
            (1.48, -1.86, 7.78, 0.180, 0.074),
            (1.64, -1.66, 7.20, 0.170, 0.076),
            (1.69, -1.51, 6.72, 0.055, 0.045),
        ], (1, 0, 0)),
        ("Inner", [
            (-1.34, -1.10, 8.30, 0.095, 0.048),
            (-1.57, -1.43, 7.72, 0.180, 0.075),
            (-1.66, -1.45, 6.95, 0.235, 0.085),
            (-1.58, -1.34, 6.20, 0.220, 0.080),
            (-1.72, -1.20, 5.72, 0.030, 0.030),
        ], (1, 0, 0)),
        ("Cheek2", [
            (-1.46, -1.03, 8.44, 0.080, 0.048),
            (-1.72, -1.39, 7.66, 0.190, 0.080),
            (-1.82, -1.42, 6.86, 0.250, 0.090),
            (-1.73, -1.30, 6.08, 0.235, 0.085),
            (-1.95, -1.20, 5.62, 0.032, 0.030),
        ], (1, 0, 0)),
        ("BobFront", [
            (-1.55, -0.92, 8.48, 0.085, 0.050),
            (-1.93, -1.25, 7.58, 0.205, 0.085),
            (-2.06, -1.28, 6.79, 0.265, 0.095),
            (-2.04, -1.12, 6.02, 0.240, 0.090),
            (-2.24, -0.96, 5.55, 0.030, 0.030),
        ], (1, 0, 0)),
        ("BobOuter", [
            (-1.64, -0.78, 8.42, 0.080, 0.050),
            (-2.13, -1.10, 7.45, 0.200, 0.082),
            (-2.32, -1.02, 6.58, 0.270, 0.090),
            (-2.42, -0.84, 5.81, 0.225, 0.082),
            (-2.59, -0.62, 5.38, 0.030, 0.030),
        ], (1, 0, 0)),
        ("BobBack", [
            (-1.70, -0.48, 8.25, 0.080, 0.055),
            (-2.22, -0.82, 7.25, 0.200, 0.088),
            (-2.45, -0.72, 6.42, 0.265, 0.092),
            (-2.60, -0.55, 5.62, 0.220, 0.082),
            (-2.75, -0.34, 5.32, 0.028, 0.030),
        ], (1, 0, 0)),
        ("RearFill", [
            (-1.55, -0.20, 8.02, 0.085, 0.060),
            (-2.00, -0.42, 7.14, 0.200, 0.095),
            (-2.22, -0.40, 6.38, 0.250, 0.095),
            (-2.28, -0.28, 5.72, 0.200, 0.082),
            (-2.40, -0.08, 5.42, 0.030, 0.030),
        ], (1, 0, 0)),
        ("CheekWisp", [
            (-1.23, -1.55, 7.92, 0.035, 0.030),
            (-1.37, -1.62, 7.49, 0.070, 0.040),
            (-1.44, -1.62, 6.92, 0.080, 0.044),
            (-1.38, -1.55, 6.27, 0.060, 0.038),
            (-1.54, -1.46, 5.85, 0.012, 0.018),
        ], (1, 0, 0)),
    ]
    for s, tag in ((-1, "R"), (1, "L")):
        for li, (nm, ctrl, hint) in enumerate(side_sets):
            # Small left/right variation so the bob is not mechanically mirrored.
            j = 1.0 + 0.018 * math.sin((li + 1) * 2.13 + (0.7 if s > 0 else 0))
            cc = []
            for k, (x, y, z, w, d) in enumerate(ctrl):
                cc.append((s * x * (1.0 + (j - 1.0) * (k / 4)),
                           y, z + (0.025 * math.sin(li * 1.7 + s) if k == 4 else 0),
                           w * (1.0 if k < 4 else 1.0), d))
            make_lock(f"Hair_Side_{tag}_{nm}", cc, HAIR_COLL, MAT["hair"],
                      width_hint=hint, per_seg=8, nseg=14)

        # The characteristic outward temple flick.  Kept close to the hood
        # silhouette so the back view stays a clean egg shape.
        flick = [
            (s * 1.68, -1.05, 7.64, 0.050, 0.045),
            (s * 2.06, -1.17, 7.30, 0.150, 0.074),
            (s * 2.40, -1.14, 7.17, 0.185, 0.074),
            (s * 2.70, -1.04, 7.13, 0.110, 0.052),
            (s * (2.94 if s < 0 else 2.89), -0.94, 6.99 if s < 0 else 7.04, 0.010, 0.014),
        ]
        make_lock(f"Hair_Side_{tag}_TempleFlick", flick, HAIR_COLL, MAT["hair"],
                  width_hint=(0, 0, 1), per_seg=9, nseg=12)

        # extra short back locks to hide the join between bob and hood
        for i in range(3):
            x0 = 1.55 + i * 0.14
            ctrl = [
                (s * x0, 0.00 + i * 0.08, 7.95 - i * 0.08, 0.060, 0.050),
                (s * (x0 + 0.28), -0.28 + i * 0.06, 7.20 - i * 0.06, 0.165, 0.085),
                (s * (x0 + 0.41), -0.30 + i * 0.05, 6.50 - i * 0.07, 0.200, 0.090),
                (s * (x0 + 0.40), -0.18 + i * 0.05, 5.82 - i * 0.05, 0.150, 0.075),
                (s * (x0 + 0.45), -0.05 + i * 0.04, 5.50 - i * 0.04, 0.020, 0.025),
            ]
            make_lock(f"Hair_Side_{tag}_BackFill_{i+1}", ctrl, HAIR_COLL,
                      MAT["hair"], width_hint=(1, 0, 0), per_seg=7, nseg=12)

    # The reference back view shows only the clean hood dome.  A physical bob
    # this wide would peek out at the sides there, so gently tuck the outer
    # hair into the hood silhouette (smooth hyperbolic compression near the
    # limit, leaving the front bob silhouette intact for most of its height).
    for ob in HAIR_COLL.objects:
        if ob.type != "MESH":
            continue
        for v in ob.data.vertices:
            z = v.co.z
            if z < 5.05 or z > 9.0:
                continue
            lim = max(1.10, hood_rx_p(z) - 0.085)
            a = abs(v.co.x)
            low = lim * 0.72
            if a > low:
                span = lim - low
                a2 = low + span * (1.0 - math.exp(-(a - low) / max(span, 1e-4)))
                v.co.x = math.copysign(a2, v.co.x)

    return core


# ---------------------------------------------------------------------------
# 04 — Onesie body, belly patch, flippers, feet, tail
# ---------------------------------------------------------------------------

BODY_Z = [0.56, 0.68, 0.86, 1.10, 1.42, 1.80, 2.20, 2.60, 3.00, 3.40, 3.80,
          4.20, 4.50, 4.75, 4.95, 5.10, 5.17]
BODY_RX = [0.20, 1.10, 1.53, 1.82, 2.03, 2.15, 2.20, 2.22, 2.22, 2.20, 2.16,
           2.08, 1.96, 1.78, 1.48, 1.08, 0.62]
BODY_RY = [0.16, 0.72, 1.02, 1.32, 1.50, 1.60, 1.68, 1.73, 1.76, 1.78, 1.76,
           1.70, 1.55, 1.40, 1.14, 0.86, 0.48]
BODY_YC = [0.00, 0.02, 0.03, 0.04, 0.05, 0.05, 0.06, 0.07, 0.07, 0.06, 0.04,
           0.02, -0.04, -0.13, -0.25, -0.40, -0.52]
body_rx_p = Profile1D(zip(BODY_Z, BODY_RX))
body_ry_p = Profile1D(zip(BODY_Z, BODY_RY))
body_yc_p = Profile1D(zip(BODY_Z, BODY_YC))


def body_params(z):
    z = max(BODY_Z[0], min(BODY_Z[-1], z))
    return max(0.01, body_rx_p(z)), max(0.01, body_ry_p(z)), body_yc_p(z)


def torso_front_y(x, z):
    rx, ry, yc = body_params(z)
    q = 1.0 - (x / rx) ** 2
    q = max(0.015, q)
    return yc - ry * math.sqrt(q)


def build_body():
    zmin, zmax = BODY_Z[0], BODY_Z[-1]
    body = make_vertical_solid("Onesie_Torso", zmin, zmax, body_params, BODY_COLL,
                               MAT["hood"], nz=120, nseg=160, recalc=True)
    body["part"] = "plush pear-shaped penguin onesie torso"

    build_belly_patch()
    for s, tag in ((-1, "R"), (1, "L")):
        build_flipper(s, tag)
        build_foot(s, tag)
    build_tail()
    # short neck filler under the collar/head so no gap can ever show
    neck = make_vertical_solid(
        "Neck_Filler", 4.82, 5.44,
        lambda z: (0.88, 0.70, -0.55), FACE_COLL, MAT["skin"], nz=16, nseg=64)
    neck.hide_render = False

    return body


def build_belly_patch():
    zmin, zmax = 1.24, 4.955
    w_prof = Profile1D([
        (1.24, 0.015), (1.36, 0.56), (1.60, 1.08), (1.90, 1.44),
        (2.25, 1.62), (2.65, 1.68), (3.05, 1.685), (3.50, 1.62),
        (3.90, 1.525), (4.25, 1.41), (4.55, 1.285), (4.80, 1.15),
        (4.90, 1.06), (4.955, 0.99),
    ])
    nu, nv = 48, 92
    rows = []
    for i in range(nv + 1):
        z = zmin + (zmax - zmin) * i / nv
        w = w_prof(z)
        row = []
        for j in range(nu + 1):
            u = -1 + 2 * j / nu
            x = u * w
            # extreme edge; keep tiny non-zero half width
            y = torso_front_y(x, z) - 0.020
            row.append((x, y, z))
        rows.append(row)
    obj = make_grid_patch("Onesie_Belly_Patch", rows, BODY_COLL, MAT["belly"],
                          front=True)
    add_solidify(obj, 0.026, offset=-1.0)
    add_subsurf(obj, 1)
    obj["part"] = "cream egg-shaped belly inset panel"
    return obj


def build_flipper(s, tag):
    ctrl = [
        (s * 1.47, 0.05, 4.84, 0.34, 0.27),
        (s * 1.93, 0.15, 4.30, 0.55, 0.41),
        (s * 2.44, 0.24, 3.65, 0.65, 0.45),
        (s * 2.96, 0.26, 2.99, 0.565, 0.37),
        (s * 3.33, 0.22, 2.50, 0.300, 0.205),
        (s * 3.465, 0.20, 2.36, 0.060, 0.060),
    ]
    pts = catmull_nd(ctrl, per_seg=9)
    centers = [Vector(p[:3]) for p in pts]
    widths = [max(0.012, p[3]) for p in pts]
    depths = [max(0.012, p[4]) for p in pts]
    n = len(centers)
    U, V, Ts = [], [], []
    for i in range(n):
        if i == 0:
            t = centers[1] - centers[0]
        elif i == n - 1:
            t = centers[-1] - centers[-2]
        else:
            t = centers[i + 1] - centers[i - 1]
        t.normalize()
        # For BOTH arms U points inward/downward (toward the belly-side edge of
        # the flipper), while V is world +Y.  This makes the two-tone cream
        # underside consistent on the left and right sides.
        u = Vector((s * t.z, 0.0, -s * t.x))
        if u.length < 1e-4:
            u = Vector((-s, 0, 0))
        u.normalize()
        v = Vector((0, 1, 0))
        U.append(u)
        V.append(v)
        Ts.append(t)
    arm = make_tube_loft(f"Onesie_Flipper_{tag}", centers, U, V, widths, depths,
                         BODY_COLL, MAT["hood"], nseg=28, recalc=True,
                         superexp=2.1)
    add_subsurf(arm, 1)
    arm["part"] = "tapered plush penguin flipper arm"

    # Cream underside panel, a fitted surface patch wrapping the inner/lower
    # edge of the flipper.  The angular band faces the front camera as well as
    # the underside, exactly like the two-tone flipper in the reference.
    t0, t1 = 0.18, 0.992
    t0i = int(t0 * (n - 1))
    nseg_patch = 20
    rows = []
    for k in range(nseg_patch + 1):
        th = -0.95 + (0.15 + 0.95) * k / nseg_patch  # front side of inner/lower U
        row = []
        for i in range(t0i, n):
            # fade the band out at the very tip
            c = centers[i] + U[i] * (math.cos(th) * (widths[i] + 0.012)) + \
                V[i] * (math.sin(th) * (depths[i] + 0.012))
            row.append(tuple(c))
        rows.append(row)
    patch = make_grid_patch(f"Onesie_Flipper_{tag}_Cream_Underside", rows,
                            BODY_COLL, MAT["belly"], front=False)
    # orient outward away from the flipper center, not simply toward -Y
    # (the patch wraps around the inner silhouette, so check average direction)
    me = patch.data
    me.update()
    avg = Vector((0, 0, 0))
    for poly in me.polygons:
        avg += poly.normal * poly.area
    target = Vector((-s * 0.7, -0.6, -0.4))
    if avg.dot(target) < 0:
        reverse_faces(patch)
    add_subsurf(patch, 1)
    return arm


def build_foot(s, tag):
    cx = s * 1.15
    # Foot floor-plane z=0. Each foot is a union of a low pad, heel and three
    # plump toes; voxel remesh turns it into one soft sculpted plush foot.
    foot_parts = []
    foot_parts.append(make_ellipsoid(
        f"_tmp_foot_{tag}_pad", (cx, -0.03, 0.245), (0.44, 0.53, 0.235),
        BODY_COLL, MAT["yellow"], nseg=40, nring=18))
    foot_parts.append(make_ellipsoid(
        f"_tmp_foot_{tag}_heel", (cx, 0.23, 0.24), (0.41, 0.42, 0.22),
        BODY_COLL, MAT["yellow"], nseg=36, nring=16))
    toe_y = -0.66
    for ti, (dx, ang, w, l, h) in enumerate((
            (-0.325, -11.0, 0.205, 0.335, 0.215),
            (0.0, 0.0, 0.215, 0.385, 0.225),
            (0.325, 11.0, 0.205, 0.335, 0.215))):
        a = math.radians(ang)
        ux = Vector((math.cos(a), math.sin(a), 0))
        uy = Vector((-math.sin(a), math.cos(a), 0))
        # for the right foot, fan the outer toe slightly outward as well
        toe = make_ellipsoid(
            f"_tmp_foot_{tag}_toe{ti+1}",
            (cx + dx, toe_y + (0.025 if ti != 2 else 0.0), 0.225),
            (w, l, h), BODY_COLL, MAT["yellow"],
            basis=(ux, uy, Vector((0, 0, 1))), nseg=32, nring=16)
        foot_parts.append(toe)
    foot = join_objects(foot_parts, f"Onesie_Foot_{tag}", BODY_COLL)
    mod = foot.modifiers.new("Voxel_Union", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = 0.026
    mod.use_smooth_shade = True
    apply_mod(foot, mod)
    sm = foot.modifiers.new("Soft_Merge", "SMOOTH")
    sm.factor = 0.62
    sm.iterations = 3
    apply_mod(foot, sm)
    # flatten the sole onto the grounded plane
    for v in foot.data.vertices:
        if v.co.z < 0.012:
            v.co.z = 0.0
    for poly in foot.data.polygons:
        poly.use_smooth = True
    # triangulated remesh is heavy; a light decimate keeps the .blend nimble
    dec = foot.modifiers.new("Optimize_Foot_Mesh", "DECIMATE")
    dec.ratio = 0.36
    apply_mod(foot, dec)
    add_subsurf(foot, 1)
    foot["part"] = "three-toed webbed yellow foot, voxel-fused soft sculpt"
    return foot


def build_tail():
    ctrl = [
        (0.0, 1.05, 2.42, 0.25, 0.20),
        (0.0, 1.52, 2.30, 0.58, 0.42),
        (0.0, 1.95, 2.08, 0.86, 0.56),
        (0.0, 2.55, 1.65, 0.74, 0.50),
        (0.0, 3.08, 1.10, 0.50, 0.36),
        (0.0, 3.36, 0.73, 0.24, 0.19),
        (0.0, 3.45, 0.60, 0.025, 0.028),
    ]
    pts = catmull_nd(ctrl, per_seg=10)
    centers = [Vector(p[:3]) for p in pts]
    widths = [max(0.010, p[3]) for p in pts]
    depths = [max(0.010, p[4]) for p in pts]
    n = len(centers)
    U, V = [], []
    for i in range(n):
        if i == 0:
            t = centers[1] - centers[0]
        elif i == n - 1:
            t = centers[-1] - centers[-2]
        else:
            t = centers[i + 1] - centers[i - 1]
        t.normalize()
        u = Vector((1, 0, 0))
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u).normalized()
        U.append(u)
        V.append(v)
    tail = make_tube_loft("Onesie_Tail", centers, U, V, widths, depths,
                          BODY_COLL, MAT["hood"], nseg=32, recalc=True,
                          superexp=2.05)
    add_subsurf(tail, 1)
    tail["part"] = "broad plush penguin tail projecting back and down"
    return tail


# ---------------------------------------------------------------------------
# 05 — Collar and fish-bone pendant
# ---------------------------------------------------------------------------


def build_collar_and_pendant():
    # Metallic collar: a bevelled elliptical band with real thickness.
    zc = 5.075
    h = 0.195
    rx, ry, cy = 1.27, 0.885, -0.56
    thick = 0.050
    ns = 128
    # cross-section around thickness: outer-bottom, outer-top, inner-top,
    # inner-bottom (slightly chamfered)
    prof = [
        (0.015, -h + 0.010), (0.000, -h + 0.032), (0.000, h - 0.032),
        (0.015, h - 0.010), (-thick + 0.012, h - 0.004), (-thick, h - 0.026),
        (-thick, -h + 0.026), (-thick + 0.012, -h + 0.004),
    ]
    np = len(prof)
    verts = []
    for j in range(ns):
        a = TAU * j / ns
        ca, sa = math.cos(a), math.sin(a)
        for d, dz in prof:
            rr = 1.0 + d / max(rx, ry)
            verts.append((rx * ca * rr, cy + ry * sa * rr, zc + dz))
    faces = []
    for j in range(ns):
        k = (j + 1) % ns
        for p in range(np):
            q = (p + 1) % np
            faces.append((j * np + p, k * np + p, k * np + q, j * np + q))
    collar = mesh_object("Collar_Silver_Band", verts, faces, ACC_COLL,
                         MAT["silver"], smooth=True, recalc=True)
    add_bevel(collar, 0.014, segments=2, angle_deg=50)
    add_subsurf(collar, 1)
    collar["part"] = "wide silver choker/collar with soft rolled edges"

    # Pendant sits in front of the collar/chest. It is a true little fishbone.
    px = 0.0
    build_pendant(px)


def extrude_xz_poly(name, outline, y, thickness, mat, coll, bevel=0.012):
    """Extrude a 2D (x,z) polygon in the XZ plane from y-thick/2 to y+thick/2."""
    from mathutils.geometry import tessellate_polygon
    vec2 = [Vector((p[0], p[1], 0.0)) for p in outline]
    tris = tessellate_polygon([vec2])
    n = len(outline)
    yf = y - thickness / 2.0
    yb = y + thickness / 2.0
    verts = [(p[0], yf, p[1]) for p in outline] + [(p[0], yb, p[1]) for p in outline]
    faces = []
    for a, b, c in tris:
        faces.append((a, b, c))
        faces.append((a + n, c + n, b + n))
    ec = {}
    for tri in tris:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            key = tuple(sorted((a, b)))
            ec[key] = ec.get(key, 0) + 1
    for (a, b), cnt in ec.items():
        if cnt == 1:
            faces.append((a, b, b + n, a + n))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=True)
    if bevel:
        add_bevel(obj, bevel, segments=2, angle_deg=40)
        add_subsurf(obj, 1)
    return obj


def curve_tube_xz(name, pts_xz, y, radius, coll, mat, nseg=10, per_seg=8,
                  closed=False):
    """Polished tube in a front-facing XZ plane (constant/slowly varying y)."""
    ctrl = [(x, y, z) for x, z in pts_xz] if not closed else [(x, y, z) for x, z in pts_xz]
    # use catmull directly via make_tube_loft (no width/depth dimension)
    ps = catmull_nd([(x, z) for x, z in pts_xz], per_seg=per_seg, closed=closed)
    centers = [Vector((p[0], y, p[1])) for p in ps]
    n = len(centers)
    U, V = [], []
    for i in range(n):
        if closed:
            t = centers[(i + 1) % n] - centers[(i - 1) % n]
        else:
            t = centers[min(i + 1, n - 1)] - centers[max(i - 1, 0)]
        if t.length < 1e-8:
            t = Vector((1, 0, 0))
        t.normalize()
        u = Vector((0, 1, 0))
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u).normalized()
        U.append(u)
        V.append(v)
    if closed:
        # close the tube with duplicated ring
        centers = centers + [centers[0]]
        U = U + [U[0]]
        V = V + [V[0]]
        n = len(centers)
    return make_tube_loft(name, centers, U, V, [radius] * n, [radius] * n,
                          coll, mat, nseg=nseg, recalc=True, cap_start=not closed,
                          cap_end=True)


def build_pendant(x):
    def yy(z):
        zz = max(BODY_Z[0] + 0.05, min(5.12, z))
        return torso_front_y(0.0, zz) - 0.090

    # bail / eyelet joining the collar
    make_ellipse_torus_xz("Pendant_Bail_Ring", x, 4.925, 0.084, 0.095, 0.022,
                           yy(4.925) - 0.005, ACC_COLL, MAT["silver"], n_major=40,
                           n_minor=10)
    # tiny connector bar
    make_tube_between("Pendant_Bail_Stem", (x, yy(4.855), 4.855),
                      (x, yy(4.745), 4.745),
                      0.023, ACC_COLL, MAT["silver"], nseg=12)
    hy = yy(4.58)
    # fish skull / head plate
    head_outline = [
        (0.0, 4.735), (0.085, 4.722), (0.172, 4.680), (0.212, 4.608),
        (0.185, 4.535), (0.115, 4.470), (0.0, 4.420),
        (-0.115, 4.470), (-0.185, 4.535), (-0.212, 4.608),
        (-0.172, 4.680), (-0.085, 4.722),
    ]
    head_outline = [(x + px, z) for px, z in head_outline]
    extrude_xz_poly("Pendant_Fish_Head", head_outline, hy, 0.080,
                    MAT["silver"], ACC_COLL, bevel=0.022)
    # Gill line / tiny eye at right side of the fish skull
    make_ellipsoid("Pendant_Fish_Eye", (x + 0.075, hy - 0.055, 4.590),
                   (0.027, 0.018, 0.027), ACC_COLL, MAT["silver_dark"], nseg=24,
                   nring=12)
    # spine
    spine_pts = [(x, yy(z), z) for z in (4.445, 4.32, 4.18, 4.05, 3.985)]
    spine_ps = catmull_nd(spine_pts, per_seg=5)
    spine_centers = [Vector(p) for p in spine_ps]
    sU, sV = [], []
    for i in range(len(spine_centers)):
        t = spine_centers[min(i + 1, len(spine_centers) - 1)] - spine_centers[max(i - 1, 0)]
        t.normalize()
        u = Vector((0, 1, 0))
        u = (u - t * u.dot(t)).normalized()
        sU.append(u)
        sV.append(t.cross(u).normalized())
    make_tube_loft("Pendant_Spine", spine_centers, sU, sV,
                   [0.027] * len(spine_centers), [0.027] * len(spine_centers),
                   ACC_COLL, MAT["silver"], nseg=12, recalc=True)
    # ribs: four pairs, slightly curved downward with tapered tips
    ribs = [(4.355, 0.180), (4.272, 0.202), (4.188, 0.192), (4.108, 0.165),
            (4.035, 0.125)]
    for ri, (rz, ext) in enumerate(ribs):
        for s in (-1, 1):
            ry0 = yy(rz)
            ctrl = [
                (x + s * 0.010, ry0, rz + 0.012),
                (x + s * ext * 0.42, ry0 - 0.008, rz + 0.018),
                (x + s * ext * 0.80, ry0 - 0.010, rz - 0.002),
                (x + s * ext, yy(rz - 0.050) - 0.006, rz - 0.050),
            ]
            ps = catmull_nd(ctrl, per_seg=6)
            centers = [Vector(p) for p in ps]
            U, V = [], []
            for i in range(len(centers)):
                t = centers[min(i + 1, len(centers) - 1)] - centers[max(i - 1, 0)]
                t.normalize()
                u = Vector((0, 1, 0))
                u = (u - t * u.dot(t)).normalized()
                v = t.cross(u).normalized()
                U.append(u)
                V.append(v)
            nn = len(centers)
            rad = [0.022 * (1.0 - 0.45 * i / (nn - 1)) for i in range(nn)]
            make_tube_loft(f"Pendant_Rib_{ri+1}_{'L' if s > 0 else 'R'}",
                           centers, U, V, rad, rad, ACC_COLL, MAT["silver"],
                           nseg=10, recalc=True)
    # tail fan: two rounded lobes with a little notch between them
    tail_outline = [
        (0.0, 4.035), (0.095, 4.010), (0.205, 4.058), (0.238, 4.062),
        (0.245, 3.995), (0.192, 3.884), (0.093, 3.930), (0.0, 3.858),
        (-0.093, 3.930), (-0.192, 3.884), (-0.245, 3.995), (-0.238, 4.062),
        (-0.205, 4.058), (-0.095, 4.010),
    ]
    tail_outline = [(x + px, z) for px, z in tail_outline]
    extrude_xz_poly("Pendant_Fish_Tail_Fin", tail_outline, yy(3.96), 0.082,
                    MAT["silver"], ACC_COLL, bevel=0.018)


def make_tube_between(name, p0, p1, radius, coll, mat, nseg=12):
    p0, p1 = Vector(p0), Vector(p1)
    t = (p1 - p0).normalized()
    u = t.cross(Vector((0, 0, 1)))
    if u.length < 1e-4:
        u = Vector((1, 0, 0))
    u.normalize()
    v = t.cross(u).normalized()
    return make_tube_loft(name, [p0, p1], [u, u], [v, v], [radius, radius],
                          [radius, radius], coll, mat, nseg=nseg, recalc=True)


def make_ellipse_torus_xz(name, cx, cz, rx, rz, minor, y, coll, mat,
                          n_major=48, n_minor=10):
    """Torus-like ring in the XZ plane (hole faces front/back along Y)."""
    verts = []
    faces = []
    for i in range(n_major):
        a = TAU * i / n_major
        # centerline point on the ellipse
        px, pz = cx + rx * math.cos(a), cz + rz * math.sin(a)
        # tangent
        tx, tz = -rx * math.sin(a), rz * math.cos(a)
        tl = math.hypot(tx, tz) or 1.0
        # normal in XZ plane pointing outwards
        nx, nz = tz / tl, -tx / tl
        if nx * math.cos(a) + nz * math.sin(a) < 0:
            nx, nz = -nx, -nz
        for j in range(n_minor):
            b = TAU * j / n_minor
            # cross-section: radial (nx,nz) & Y
            ox = math.cos(b) * minor
            oy = math.sin(b) * minor
            verts.append((px + nx * ox, y + oy, pz + nz * ox))
    for i in range(n_major):
        i2 = (i + 1) % n_major
        for j in range(n_minor):
            j2 = (j + 1) % n_minor
            faces.append((i * n_minor + j, i2 * n_minor + j,
                          i2 * n_minor + j2, i * n_minor + j2))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=True)
    return obj


# ---------------------------------------------------------------------------
# Build all parts
# ---------------------------------------------------------------------------

print("Building hood ...")
build_hood()
print("Building head and face ...")
build_head()
print("Building hair ...")
build_hair()
print("Building onesie body ...")
build_body()
print("Building collar and pendant ...")
build_collar_and_pendant()


# parent all character parts to one root empty
root = bpy.data.objects.new("PenguinGirl_ROOT", None)
ROOT_COLL.objects.link(root)
root.empty_display_type = "PLAIN_AXES"
root.empty_display_size = 0.5
for o in list(ROOT_COLL.all_objects):
    if o is root or o.parent is not None:
        continue
    o.parent = root


# ---------------------------------------------------------------------------
# Studio, cameras, lights and render settings
# ---------------------------------------------------------------------------

def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def add_camera(name, loc, target, ortho_scale):
    cam_data = bpy.data.cameras.new(name + "_data")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_data.lens = 70
    cam = bpy.data.objects.new(name, cam_data)
    STUDIO_COLL.objects.link(cam)
    cam.location = loc
    look_at(cam, target)
    return cam


# Front camera looks toward +Y. Side camera sits on +X (the character faces
# screen-left, matching the center reference panel). Back camera sits at +Y.
CAM_FRONT = add_camera("CAM_Front", (0.0, -32.0, 7.20), (0.0, 0.0, 5.02), 11.25)
CAM_SIDE = add_camera("CAM_Side_LeftProfile", (32.0, 0.56, 7.20), (0.0, 0.56, 5.02), 11.25)
CAM_BACK = add_camera("CAM_Back", (0.0, 32.0, 7.20), (0.0, 0.0, 5.02), 11.25)
CAM_BEAUTY = add_camera("CAM_Beauty_ThreeQuarter", (11.5, -24.0, 8.2), (0.0, 0.25, 5.1), 11.25)
CAM_BEAUTY.data.type = "PERSP"
CAM_BEAUTY.data.lens = 76.0
scene.camera = CAM_FRONT

# Ground plane and an unobtrusive curved white backdrop far behind.
floor_mesh = bpy.data.meshes.new("Studio_Floor_mesh")
fs = 500.0
floor_mesh.from_pydata([(-fs, -fs, -0.003), (fs, -fs, -0.003),
                        (fs, fs, -0.003), (-fs, fs, -0.003)], [],
                       [(0, 1, 2, 3)])
floor = bpy.data.objects.new("Studio_Floor", floor_mesh)
STUDIO_COLL.objects.link(floor)
floor.data.materials.append(MAT["floor"])

# Let the studio floor read as bright white to the camera without turning it
# into an emitter that would flood the model with unshadowed bounce light.
fnt = MAT["floor"].node_tree
f_n, f_l = fnt.nodes, fnt.links
f_bsdf = f_n.get("Principled BSDF")
f_out = f_n.get("Material Output")
f_emit = f_n.new("ShaderNodeEmission")
f_emit.inputs["Color"].default_value = srgb("#8a8a87")
f_emit.inputs["Strength"].default_value = 1.0
f_add = f_n.new("ShaderNodeAddShader")
f_mix = f_n.new("ShaderNodeMixShader")
f_path = f_n.new("ShaderNodeLightPath")
f_l.new(f_bsdf.outputs[0], f_add.inputs[0])
f_l.new(f_emit.outputs[0], f_add.inputs[1])
f_l.new(f_path.outputs["Is Camera Ray"], f_mix.inputs[0])
f_l.new(f_bsdf.outputs[0], f_mix.inputs[1])
f_l.new(f_add.outputs[0], f_mix.inputs[2])
f_l.new(f_mix.outputs[0], f_out.inputs["Surface"])

# Soft contact-shadow card on the floor.  Real bounce shadows are very gentle
# under this high-key setup, so a studio-only alpha card grounds the feet.
sm = bpy.data.materials.new("MAT_Studio_Contact_Shadow")
sm.use_nodes = True
snt = sm.node_tree
sn, sl = snt.nodes, snt.links
sn.clear()
s_out = sn.new("ShaderNodeOutputMaterial")
s_mix = sn.new("ShaderNodeMixShader")
s_trans = sn.new("ShaderNodeBsdfTransparent")
s_diff = sn.new("ShaderNodeBsdfDiffuse")
s_diff.inputs["Color"].default_value = srgb("#17171c")
s_ramp = sn.new("ShaderNodeValToRGB")
s_tex = sn.new("ShaderNodeTexCoord")
s_dist = sn.new("ShaderNodeVectorMath")
s_dist.operation = "DISTANCE"
s_dist.inputs[1].default_value = (0.5, 0.5, 0.0)
s_mul = sn.new("ShaderNodeMath")
s_mul.operation = "MULTIPLY"
s_mul.inputs[1].default_value = 0.58
s_ramp.color_ramp.elements[0].position = 0.0
s_ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
s_ramp.color_ramp.elements[1].position = 0.47
s_ramp.color_ramp.elements[1].color = (0.42, 0.42, 0.42, 1)
s_e2 = s_ramp.color_ramp.elements.new(0.72)
s_e2.color = (0.12, 0.12, 0.12, 1)
s_e3 = s_ramp.color_ramp.elements.new(1.0)
s_e3.color = (0, 0, 0, 1)
sl.new(s_tex.outputs["Generated"], s_dist.inputs[0])
sl.new(s_dist.outputs["Value"], s_ramp.inputs["Fac"])
sl.new(s_ramp.outputs["Color"], s_mul.inputs[0])
sl.new(s_mul.outputs[0], s_mix.inputs[0])
sl.new(s_trans.outputs[0], s_mix.inputs[1])
sl.new(s_diff.outputs[0], s_mix.inputs[2])
sl.new(s_mix.outputs[0], s_out.inputs["Surface"])
try:
    sm.surface_render_method = "DITHERED"
except Exception:
    pass
ns_sh, nr_sh = 80, 14
svs = [(0.0, -0.10, 0.006)]
sfs = []
for ir in range(1, nr_sh + 1):
    rr = ir / nr_sh
    for iseg in range(ns_sh):
        a = TAU * iseg / ns_sh
        svs.append((2.65 * rr * math.cos(a), -0.10 + 1.55 * rr * math.sin(a), 0.006))
for iseg in range(ns_sh):
    sfs.append((0, 1 + iseg, 1 + (iseg + 1) % ns_sh))
for ir in range(1, nr_sh):
    for iseg in range(ns_sh):
        k = (iseg + 1) % ns_sh
        a = 1 + (ir - 1) * ns_sh + iseg
        b = 1 + (ir - 1) * ns_sh + k
        c = 1 + ir * ns_sh + k
        d = 1 + ir * ns_sh + iseg
        sfs.append((a, b, c, d))
shadow_card = mesh_object("Studio_Contact_Shadow", svs, sfs, STUDIO_COLL, sm,
                          smooth=True)
shadow_card.hide_select = True

# World: pure white for camera rays, softer neutral ambient for lighting.
world = bpy.data.worlds.new("Studio_World")
world.use_nodes = True
nt = world.node_tree
nodes = nt.nodes
links = nt.links
nodes.clear()
w_out = nodes.new("ShaderNodeOutputWorld")
w_mix = nodes.new("ShaderNodeMixShader")
w_path = nodes.new("ShaderNodeLightPath")
w_visible = nodes.new("ShaderNodeBackground")
w_ambient = nodes.new("ShaderNodeBackground")
w_visible.inputs["Color"].default_value = srgb("#ffffff")
w_visible.inputs["Strength"].default_value = 1.0
w_ambient.inputs["Color"].default_value = srgb("#eceef4")
w_ambient.inputs["Strength"].default_value = 0.95
links.new(w_path.outputs["Is Camera Ray"], w_mix.inputs[0])
links.new(w_ambient.outputs[0], w_mix.inputs[1])
links.new(w_visible.outputs[0], w_mix.inputs[2])
links.new(w_mix.outputs[0], w_out.inputs["Surface"])
scene.world = world


def add_area(name, loc, target, energy, size, color=(1.0, 0.98, 0.96)):
    ld = bpy.data.lights.new(name + "_data", "AREA")
    ld.energy = energy
    ld.shape = "DISK"
    ld.size = size
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    STUDIO_COLL.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


add_area("KEY_Softbox_FrontLeft", (-7.0, -9.0, 13.0), (0, 0, 5.0), 760, 8.0,
         (1.0, 0.965, 0.93))
add_area("FILL_Softbox_FrontRight", (8.0, -6.0, 7.0), (0, 0, 5.0), 280, 7.0,
         (0.92, 0.95, 1.0))
add_area("RIM_Softbox_Back", (1.0, 7.0, 12.0), (0, 0, 5.5), 420, 6.0,
         (0.95, 0.96, 1.0))
add_area("TOP_Softbox", (0.0, 0.0, 16.0), (0, 0, 0), 230, 8.0,
         (1.0, 1.0, 1.0))

# Render defaults: Cycles CPU, 32 samples + denoise, Standard/sRGB, 760 x 1180.
scene.render.engine = "CYCLES"
scene.cycles.samples = 40
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
scene.cycles.max_bounces = 5
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 2
scene.cycles.transparent_max_bounces = 4
scene.render.resolution_x = 760
scene.render.resolution_y = 1180
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
try:
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
except Exception as exc:
    print("view transform:", exc)
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0

# small scene metadata
scene["reference_image"] = "reference_threeview.png"
scene["scale_note"] = "1 Blender unit = 0.1 m; character is ~1.01 m tall"
scene["model_note"] = "Procedural geometric reconstruction. Materials are simple color placeholders only."

# Save final file
blend_path = os.path.join(HERE, "penguin_girl.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=False)
print("Saved", blend_path)

# print simple statistics
objs = [o for o in ROOT_COLL.all_objects if o.type == "MESH"]
print("MESHES:", len(objs), "VERTS:", sum(len(o.data.vertices) for o in objs),
      "POLYS:", sum(len(o.data.polygons) for o in objs))
