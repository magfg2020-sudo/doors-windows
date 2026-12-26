# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the mesh of a door or a window from its settings.

Local space of an opening: x along the wall, z up, y into the wall. The front face of the wall
is y = 0, its back is y = depth. The origin is the middle of the bottom edge."""
import math

import bpy
from mathutils import Vector

FRAME, LEAF, GLASS, METAL = range(4)
PIVOT, TURN = "dw_pivot", "dw_turn"

_door = dict(family="DOOR", width=0.9, height=2.1, sill=0.0, leaves=1, cols=1, rows=1, frame=0.03, casing=True, ledge=False, handle=True, opens=True)
_window = dict(family="WINDOW", width=1.2, height=1.2, sill=0.9, leaves=2, cols=1, rows=1, frame=0.05, casing=False, ledge=True, handle=True, opens=True)
STYLES = {
    "PANEL": dict(_door, fill="PANEL", cols=2, rows=2),
    "PLAIN": dict(_door, fill="PLAIN"),
    "GLAZED": dict(_door, fill="GLASS", cols=2, rows=4),
    "DOUBLE": dict(_door, fill="GLASS", width=1.6, leaves=2),
    "WINDOW": dict(_window, fill="GLASS"),
    "BARS": dict(_window, fill="GLASS", cols=2, rows=3),
    "FIXED": dict(_window, fill="GLASS", width=1.8, leaves=1, handle=False, opens=False),
    "HOLE": dict(_door, family="HOLE", fill="NONE", casing=False, handle=False, opens=False),
}


class Solid:
    """Closed boxes and rods. Every point knows the hinge it turns round."""

    def __init__(self):
        self.verts, self.faces, self.mats, self.smooth, self.pivots, self.turns = [], [], [], [], [], []
        self.pivot, self.turn = Vector(), 0.0

    def add(self, verts, faces, mat, smooth=False):
        n = len(self.verts)
        self.verts += [Vector(v) for v in verts]
        self.faces += [tuple(i + n for i in f) for f in faces]
        self.mats += [mat] * len(faces)
        self.smooth += [smooth] * len(faces)
        self.pivots += [self.pivot.copy() for _ in verts]
        self.turns += [self.turn] * len(verts)

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        if min(x1 - x0, y1 - y0, z1 - z0) < 1e-5:
            return
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        self.add(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)

    def rod(self, a, b, r, mat, n=16):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        ring = [(u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r for i in range(n)]
        self.add([a + q for q in ring] + [b + q for q in ring], [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)] + [tuple(reversed(range(n))), tuple(range(n, 2 * n))], mat, True)
        self.smooth[-2:] = [False, False]


def _leaf(out, s, fill, x0, x1, z0, z1, y0, y1):
    """One door leaf or window sash: a frame with panels or panes, or a plain board."""
    door = STYLES[s.style]["family"] == "DOOR"
    if fill == "PLAIN":
        out.box(x0, x1, y0, y1, z0, z1, LEAF)
        return
    w, h = x1 - x0, z1 - z0
    side = min(0.105 if door else 0.055, w / 4)
    top, foot = min(side, h / 4), min(0.2 if door else side, h / 3)
    bar = 0.09 if fill == "PANEL" else 0.024
    out.box(x0, x0 + side, y0, y1, z0, z1, LEAF)
    out.box(x1 - side, x1, y0, y1, z0, z1, LEAF)
    out.box(x0 + side, x1 - side, y0, y1, z0, z0 + foot, LEAF)
    out.box(x0 + side, x1 - side, y0, y1, z1 - top, z1, LEAF)
    a, b, lo, hi = x0 + side, x1 - side, z0 + foot, z1 - top
    cols, rows = s.cols, s.rows
    bx, bz = min(bar, (b - a) / (2 * cols)), min(bar, (hi - lo) / (2 * rows))
    cw, ch = (b - a - bx * (cols - 1)) / cols, (hi - lo - bz * (rows - 1)) / rows
    mid = (y0 + y1) / 2
    thin = (y1 - y0) if fill == "PANEL" else min(0.028, y1 - y0)
    for i in range(cols):
        cx = a + i * (cw + bx)
        if i:
            out.box(cx - bx, cx, mid - thin / 2, mid + thin / 2, lo, hi, LEAF)
        for j in range(rows):
            cz = lo + j * (ch + bz)
            if j:
                out.box(cx, cx + cw, mid - thin / 2, mid + thin / 2, cz - bz, cz, LEAF)
            if fill == "GLASS":
                out.box(cx, cx + cw, mid - 0.003, mid + 0.003, cz, cz + ch, GLASS)
            else:
                t = (y1 - y0) * 0.2
                out.box(cx, cx + cw, mid - t, mid + t, cz, cz + ch, LEAF)
                m = min(0.035, cw / 5, ch / 5)
                for ya, yb in ((mid - t * 1.8, mid - t), (mid + t, mid + t * 1.8)):
                    out.box(cx + m, cx + cw - m, ya, yb, cz + m, cz + ch - m, LEAF)


def _handle(out, door, x, to, z, y0, y1):
    """Lever on both sides of a door, or on the inside of a window. to: direction towards the hinge."""
    for y, n in ((y0, -1), (y1, 1)) if door else ((y1, 1),):
        if door:
            out.rod((x, y, z), (x, y + n * 0.008, z), 0.026, METAL, 24)
            out.rod((x, y + n * 0.008, z), (x, y + n * 0.055, z), 0.009, METAL)
            out.rod((x - to * 0.009, y + n * 0.055, z), (x + to * 0.115, y + n * 0.055, z), 0.0095, METAL)
        else:
            out.box(x - 0.013, x + 0.013, y, y + 0.008, z - 0.035, z + 0.035, METAL)
            out.rod((x, y + 0.008, z), (x, y + 0.04, z), 0.007, METAL)
            out.rod((x, y + 0.04, z + 0.008), (x, y + 0.04, z - 0.11), 0.008, METAL)


def shape(s):
    out = Solid()
    st = STYLES[s.style]
    door, W, H, D = st["family"] == "DOOR", s.width, s.height, s.depth
    if st["family"] == "HOLE":
        return out
    t = min(s.frame, W / 5, H / 5)
    y0, y1 = 0.0, D
    if not door:
        deep = min(0.07, D)
        y0 = min(s.inset, D - deep)
        y1 = y0 + deep
    half = W / 2
    # Fixed frame
    out.box(-half, -half + t, y0, y1, 0, H, FRAME)
    out.box(half - t, half, y0, y1, 0, H, FRAME)
    out.box(-half + t, half - t, y0, y1, H - t, H, FRAME)
    if not door:
        out.box(-half + t, half - t, y0, y1, 0, t, FRAME)
    # Leaves
    n, gap = s.leaves, 0.003
    post = 0.0 if door else t * 0.8
    lo, hi = (0.006 if door else t + gap), H - t - gap
    room = (W - 2 * t - post * (n - 1)) / n
    th = min(0.04 if door else 0.05, (y1 - y0) * 0.8)
    back = s.inward
    ya, yb = (y1 - th, y1) if back else (y0, y0 + th)
    # The stop that a leaf closes against also covers the gap round it
    sa, sb = (max(y0, ya - 0.032), ya - 0.002) if back else (yb + 0.002, min(y1, yb + 0.032))
    for i in range(n):
        x0 = -half + t + i * (room + post)
        x1 = x0 + room
        if i and post:
            out.box(x0 - post, x0, y0, y1, t, H - t, FRAME)
        e = min(0.012, room / 10)
        first, last = i == 0 or post, i == n - 1 or post
        out.box(x0, x0 + e, sa, sb, 0 if door else t, H - t, FRAME) if first else None
        out.box(x1 - e, x1, sa, sb, 0 if door else t, H - t, FRAME) if last else None
        ia, ib = x0 + e * bool(first), x1 - e * bool(last)
        out.box(ia, ib, sa, sb, H - t - e, H - t, FRAME)
        if not door:
            out.box(ia, ib, sa, sb, t, t + e, FRAME)
        left = s.hinge == "LEFT" if n == 1 else i < n / 2
        a, b = x0 + gap, x1 - gap
        out.pivot = Vector((a if left else b, y1 if back else y0, 0))
        out.turn = (1.0 if left == back else -1.0) if s.opens else 0.0
        _leaf(out, s, st["fill"], a, b, lo, hi, ya, yb)
        if i and not post:
            # Strip over the gap between two leaves
            out.box(a - 0.02, a + 0.015, *((yb, yb + 0.008) if back else (ya - 0.008, ya)), lo, hi, LEAF)
        if s.handle:
            x = b - 0.05 if left else a + 0.05
            if not door:
                x = b - 0.0275 if left else a + 0.0275
            z = (1.0 if H > 1.3 else H / 2) if door else H / 2
            _handle(out, door, x, -1 if left else 1, z, ya, yb)
        out.pivot, out.turn = Vector(), 0.0
    # Boards round the opening, on both faces of the wall
    if s.casing:
        c, thick = s.casing_width, 0.016
        lap = t - 0.008 if door else 0.0
        a, top = half - lap, H - lap
        for ya, yb, front in ((-thick, 0, True), (D, D + thick, False)):
            if not front and not s.through:
                continue
            low = 0.0 if door or s.ledge else -c
            out.box(-a - c, -a, ya, yb, low, top, FRAME)
            out.box(a, a + c, ya, yb, low, top, FRAME)
            out.box(-a - c, a + c, ya, yb, top, top + c, FRAME)
            if not door and not s.ledge:
                out.box(-a, a, ya, yb, -c, 0, FRAME)
    if s.ledge and not door:
        h = min(0.03, t)
        out.box(-half, half, -0.045, y0, 0, h, FRAME)
        if s.through:
            out.box(-half, half, y1, D + 0.03, 0, h, FRAME)
    if s.flip:
        # Half a turn round the middle of the wall
        out.verts = [Vector((-v.x, D - v.y, v.z)) for v in out.verts]
        out.pivots = [Vector((-v.x, D - v.y, v.z)) for v in out.pivots]
    return out


def _attribute(me, name, kind, key, data):
    at = me.attributes.get(name)
    if at:
        me.attributes.remove(at)
    me.attributes.new(name, kind, "POINT").data.foreach_set(key, data)


def rebuild(ob):
    """Makes the mesh of an opening again, and the box that cuts the wall."""
    s = ob.doors_windows
    if ob.data.users > 1:
        ob.data = ob.data.copy()
    me, out = ob.data, shape(s)
    me.clear_geometry()
    if out.verts:
        me.from_pydata(out.verts, [], out.faces)
        me.polygons.foreach_set("material_index", out.mats)
        me.polygons.foreach_set("use_smooth", out.smooth)
        _attribute(me, PIVOT, "FLOAT_VECTOR", "vector", [c for p in out.pivots for c in p])
        _attribute(me, TURN, "FLOAT", "value", out.turns)
        uv = me.uv_layers.new(name="UVMap")
        data = [0.0] * (2 * len(me.loops))
        for p in me.polygons:
            n = p.normal
            flat = Vector((-n.y, n.x, 0))
            u = flat.normalized() if flat.length > 0.3 else Vector((1, 0, 0))
            v = n.cross(u)
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                data[2 * li], data[2 * li + 1] = co.dot(u), co.dot(v)
        uv.data.foreach_set("uv", data)
    else:
        w, h, d = s.width / 2, s.height, s.depth
        me.from_pydata([(x, y, z) for z in (0, h) for y in (0, d) for x in (-w, w)], [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)], [])
    me.update()
    if s.cutter:
        box = Solid()
        pad = 0.01
        box.box(-s.width / 2, s.width / 2, -pad, s.depth + pad * bool(s.through), -pad if s.low else 0, s.height, 0)
        s.cutter.data.clear_geometry()
        s.cutter.data.from_pydata(box.verts, [], box.faces)
        s.cutter.data.update()


LOOK = {"Paint": ((0.80, 0.79, 0.76), 0.45, 0), "Wood": ((0.30, 0.15, 0.065), 0.6, 0), "Metal": ((0.42, 0.42, 0.42), 0.3, 1), "Glass": ((0.75, 0.90, 0.88), 0.03, 0)}


def material(name):
    key = "DW " + name
    mat = bpy.data.materials.get(key)
    if mat:
        return mat
    mat = bpy.data.materials.new(key)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    sh = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    col, rough, metal = LOOK[name]
    sh.inputs["Base Color"].default_value = (*col, 1)
    sh.inputs["Roughness"].default_value = rough
    sh.inputs["Metallic"].default_value = metal
    mat.diffuse_color = (*col, 1)
    if name == "Glass":
        # See-through without render settings to change
        sh.inputs["Alpha"].default_value = 0.22
        mat.diffuse_color = (*col, 0.3)
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    return mat


# The leaves turn in a small node group, so the angle can be animated and renders without the add-on.
TREE = "Door Leaves"


def tree():
    g = bpy.data.node_groups.get(TREE)
    if g and g.get("dw") and g.library is None:
        return g
    g = bpy.data.node_groups.new(TREE, "GeometryNodeTree")
    g["dw"] = 1
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    a = g.interface.new_socket("Open", in_out="INPUT", socket_type="NodeSocketFloat")
    a.subtype, a.min_value, a.max_value, a.default_value = "ANGLE", 0.0, math.pi, 0.0
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new, link = g.nodes.new, g.links.new
    i, o, put, rot, mul, pos = (new(k) for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeSetPosition", "ShaderNodeVectorRotate", "ShaderNodeMath", "GeometryNodeInputPosition"))
    pivot, turn = new("GeometryNodeInputNamedAttribute"), new("GeometryNodeInputNamedAttribute")
    pivot.data_type, turn.data_type = "FLOAT_VECTOR", "FLOAT"
    pivot.inputs["Name"].default_value, turn.inputs["Name"].default_value = PIVOT, TURN
    rot.rotation_type, mul.operation = "Z_AXIS", "MULTIPLY"

    def out(node):
        return next(q for q in node.outputs if q.enabled and q.name == "Attribute")
    link(i.outputs["Open"], mul.inputs[0])
    link(out(turn), mul.inputs[1])
    link(pos.outputs[0], rot.inputs["Vector"])
    link(out(pivot), rot.inputs["Center"])
    link(mul.outputs[0], rot.inputs["Angle"])
    link(rot.outputs[0], put.inputs["Position"])
    link(i.outputs["Geometry"], put.inputs["Geometry"])
    link(put.outputs[0], o.inputs[0])
    for k, n in enumerate((i, turn, pivot, pos, mul, rot, put, o)):
        n.location = (180 * k, -140 * (k % 3))
    return g


def leaves_modifier(ob):
    return next((m for m in ob.modifiers if m.type == "NODES" and m.node_group and m.node_group.get("dw")), None)


def angle(ob):
    """(owner, property) of the opening angle, for the panel, for keyframes and for setting it."""
    m = leaves_modifier(ob)
    if m is None:
        return None
    key = next(q.identifier for q in m.node_group.interface.items_tree if q.item_type == "SOCKET" and q.in_out == "INPUT" and q.name == "Open")
    if hasattr(m, "properties"):          # Blender 5.2 and newer
        return getattr(m.properties.inputs, key), "value"
    return m, f'["{key}"]'


def set_angle(ob, value):
    owner, prop = angle(ob)
    if prop == "value":
        owner.value = value
    else:
        owner[prop[2:-2]] = value
    ob.update_tag()
