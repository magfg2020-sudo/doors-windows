# SPDX-License-Identifier: GPL-3.0-or-later
"""Doors and Windows: click a wall, and the opening is cut and filled."""
import bpy
import gpu
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector
from . import build as B

STYLE = [("PANEL", "Panel door", "Door with raised panels"), ("PLAIN", "Plain door", "Smooth door"), ("GLAZED", "Glazed door", "Door with panes"), ("DOUBLE", "Double glass door", "Two leaves with glass"),
         ("WINDOW", "Window", "Window with sashes"), ("BARS", "Window with bars", "Every sash is divided into small panes"), ("FIXED", "Fixed window", "One pane that does not open"),
         ("HOLE", "Only the opening", "Cuts the wall and adds nothing")]
MATS = ("Paint", "Paint", "Glass", "Metal")
SKIP = {"rna_type", "name", "on", "cut", "cutter", "sill_was"}
Z = Vector((0, 0, 1))
_quiet = False


def _apply_style(s, style=None):
    global _quiet
    _quiet = True
    try:
        if style:
            s.style = style
        for k, v in B.STYLES[s.style].items():
            if k not in {"family", "fill"}:
                setattr(s, k, v)
    finally:
        _quiet = False


def _is_ours(s):
    return not _quiet and isinstance(s.id_data, bpy.types.Object) and s.on


def _changed(self, _context):
    if _is_ours(self):
        B.rebuild(self.id_data)


def _style_changed(self, _context):
    if _quiet:
        return
    sill = self.sill
    _apply_style(self)
    if _is_ours(self):
        self.id_data.name = NAMES[family(self)]
        _lift(self, sill)
        _lock(self.id_data)
        B.rebuild(self.id_data)


def _lift(s, was):
    ob = s.id_data
    ob.matrix_world = ob.matrix_world @ Matrix.Translation((0, 0, s.sill - was))
    s.sill_was = s.sill


def _sill_changed(self, _context):
    if _is_ours(self):
        _lift(self, self.sill_was)


class DOORS_settings(bpy.types.PropertyGroup):
    on: BoolProperty()                    # this object is a door or a window
    cut: BoolProperty()                   # this object is the box that cuts the wall
    cutter: PointerProperty(type=bpy.types.Object)
    sill_was: FloatProperty()
    through: BoolProperty(default=True)   # the opening goes through the wall
    low: BoolProperty()                   # the opening starts at the lower edge of the wall
    style: EnumProperty(name="Style", items=STYLE, update=_style_changed)
    width: FloatProperty(name="Width", default=0.9, min=0.1, soft_max=4, max=50, unit="LENGTH", update=_changed, description="Width of the opening in the wall")
    height: FloatProperty(name="Height", default=2.1, min=0.1, soft_max=4, max=50, unit="LENGTH", update=_changed, description="Height of the opening in the wall")
    sill: FloatProperty(name="Above the floor", default=0.0, min=0, soft_max=2, max=50, unit="LENGTH", update=_sill_changed, description="Height of the lower edge")
    leaves: IntProperty(name="Leaves", default=1, min=1, soft_max=4, max=12, update=_changed, description="How many parts stand side by side")
    cols: IntProperty(name="Panes across", default=2, min=1, soft_max=6, max=20, update=_changed)
    rows: IntProperty(name="Panes up", default=2, min=1, soft_max=8, max=30, update=_changed)
    frame: FloatProperty(name="Frame", default=0.03, min=0.005, soft_max=0.15, max=1, unit="LENGTH", update=_changed)
    inset: FloatProperty(name="Set back", default=0.08, min=0, soft_max=0.4, max=5, unit="LENGTH", update=_changed, description="Distance from the face of the wall to the window")
    depth: FloatProperty(name="Wall thickness", default=0.2, min=0.01, soft_max=1, max=10, unit="LENGTH", update=_changed, description="Measured when you click")
    casing: BoolProperty(name="Boards around", default=True, update=_changed, description="Flat boards on the wall round the opening")
    casing_width: FloatProperty(name="Board width", default=0.07, min=0.01, soft_max=0.3, max=2, unit="LENGTH", update=_changed)
    ledge: BoolProperty(name="Window sill", default=False, update=_changed)
    handle: BoolProperty(name="Handle", default=True, update=_changed)
    opens: BoolProperty(name="Can open", default=True, update=_changed)
    hinge: EnumProperty(name="Hinge", items=[("LEFT", "Left", "Seen from the front"), ("RIGHT", "Right", "Seen from the front")], update=_changed)
    inward: BoolProperty(name="Opens to the back", default=True, update=_changed, description="Away from the side you clicked on")
    flip: BoolProperty(name="Turn around", default=False, update=_changed, description="Swaps the front and the back")


NAMES = {"DOOR": "Door", "WINDOW": "Window", "HOLE": "Opening"}


def family(s):
    return B.STYLES[s.style]["family"]


def current(context):
    ob = context.object
    return ob if ob and ob.type == "MESH" and ob.doors_windows.on else None


def openings(context):
    return [o for o in context.selected_objects if o.type == "MESH" and o.doors_windows.on]


def _object_mode(context):
    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def _select(context, ob):
    for o in context.selected_objects:
        o.select_set(False)
    if ob.visible_get():
        ob.select_set(True)
        context.view_layer.objects.active = ob


# ---- the hole in the wall

def cut_of(wall, make=False):
    """Collection with the boxes that cut this wall."""
    for m in wall.modifiers:
        if m.type == "BOOLEAN" and m.operand_type == "COLLECTION" and m.collection and m.collection.get("dw"):
            return m.collection
    if not make:
        return None
    co = bpy.data.collections.new("Openings of " + wall.name)
    co["dw"] = 1
    m = wall.modifiers.new("Openings", "BOOLEAN")
    m.operation, m.operand_type, m.solver, m.collection = "DIFFERENCE", "COLLECTION", "EXACT", co
    return co


def add_cutter(ob):
    """Gives an opening its own box, and cuts the wall it belongs to."""
    s, wall = ob.doors_windows, ob.parent
    box = bpy.data.objects.new(ob.name + " Cut", bpy.data.meshes.new("Cut"))
    for c in ob.users_collection:
        c.objects.link(box)
    box.parent = ob
    box.doors_windows.cut = True
    box.display_type = "WIRE"
    box.hide_viewport = box.hide_render = box.hide_select = True
    box.visible_camera = box.visible_shadow = False
    s.cutter = box
    if wall and wall.type == "MESH":
        cut_of(wall, True).objects.link(box)


def _lock(ob):
    """On a wall it slides sideways, a window also up and down."""
    if ob.parent:
        ob.lock_location = (False, True, family(ob.doors_windows) == "DOOR")
        ob.lock_rotation = ob.lock_scale = (True, True, True)


def drop_cutter(box):
    me = box.data
    bpy.data.objects.remove(box)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)


def tidy():
    """Holes without a door are closed, and copies of a door get their own hole."""
    for box in [o for o in bpy.data.objects if o.type == "MESH" and o.library is None and o.doors_windows.cut]:
        if box.parent is None or not box.parent.users_scene:
            drop_cutter(box)
    for ob in [o for o in bpy.data.objects if o.type == "MESH" and o.library is None and o.doors_windows.on and o.users_scene]:
        box = ob.doors_windows.cutter
        if (box is None or box.parent != ob) and ob.parent and cut_of(ob.parent):
            add_cutter(ob)
            B.rebuild(ob)
    for wall in [o for o in bpy.data.objects if o.type == "MESH" and o.library is None]:
        co = cut_of(wall)
        if co and not co.objects:
            wall.modifiers.remove(next(m for m in wall.modifiers if m.type == "BOOLEAN" and m.collection == co))
    for co in [c for c in bpy.data.collections if c.get("dw") and c.library is None and not c.users]:
        bpy.data.collections.remove(co)


# ---- where an opening can go

def _ray(ev, mw, inv, start, direction, far):
    """World space ray on one evaluated object: (point, distance) or None."""
    a, b = inv @ start, inv @ (start + direction * far)
    d = b - a
    if d.length < 1e-9:
        return None
    ok, p, _, _ = ev.ray_cast(a, d.normalized(), distance=d.length)
    if not ok:
        return None
    p = mw @ p
    return p, (p - start).length


def _on_wall(wall):
    return [o for o in wall.children if o.type == "MESH" and o.doors_windows.on]


class Spot:
    """Place for an opening: matrix, wall, depth, through, low, fits."""


def find_spot(context, wall, p, n, s, moving=None):
    """Place on a wall for the settings s, at a point p with the normal n. None on floors and ceilings."""
    if abs(n.z) > 0.94:
        return None
    deps = context.evaluated_depsgraph_get()
    ev, mw = wall.evaluated_get(deps), wall.matrix_world
    inv = mw.inverted_safe()
    up = (Z - n * n.z).normalized()
    x = (-n).cross(up)
    W, H = s.width, s.height
    r = Spot()
    r.wall = wall
    behind = _ray(ev, mw, inv, p - n * 1e-4, -n, 1.0)
    r.through, r.depth = (True, behind[1] + 1e-4) if behind else (None, 0.2)
    if not behind:
        # A flat face is cut through, a solid block gets a niche
        r.through = _ray(ev, mw, inv, p - n * 1e-4, -n, 1e4) is None
    foot = min((mw @ Vector(c)).z for c in ev.bound_box)
    floor = foot
    start = p + n * 0.05
    for _ in range(50):
        ok, q, _, _, ob, _ = context.scene.ray_cast(deps, start, -Z)
        if not ok:
            break
        if not (ob.type == "MESH" and (ob.original.doors_windows.on or ob.original.doors_windows.cut)):
            floor = max(foot, q.z)
            break
        start = q - Z * 1e-3
    free = abs(n.z) > 0.3 or p.z - floor > max(3.0, s.sill + H + 0.6)
    at = p - up * (H / 2) if free else p + up * ((floor + s.sill - p.z) / up.z)
    others = []
    for o in _on_wall(wall):
        if o != moving and (o.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized().dot(-n) > 0.99:
            d = o.matrix_world.translation - at
            if abs(d.dot(n)) < 0.05:
                others.append((d.dot(x), d.dot(up), o.doors_windows.width, o.doors_windows.height))
    # In line with the openings beside, above and below
    if free:
        near = min((dz for _, dz, _, _ in others), key=abs, default=9)
        if abs(near) < 0.2:
            at = at + up * near
            others = [(a, b - near, w, h) for a, b, w, h in others]
    beside = min((dx for dx, dz, _, h in others if dz >= H or dz + h <= 0), key=abs, default=9)
    if abs(beside) < 0.12:
        at = at + x * beside
        others = [(a - beside, b, w, h) for a, b, w, h in others]

    def fits(k):
        if any(abs(dx - k) < (w + W) / 2 + 0.05 and dz < H + 0.05 and dz + h > -0.05 for dx, dz, w, h in others):
            return False
        c = at + x * k + n * 0.02
        return all(_ray(ev, mw, inv, c + x * a + up * b, -n, 0.04) for a in (0.01 - W / 2, 0, W / 2 - 0.01) for b in (0.02, H - 0.01))
    r.fits = True
    shift = next((k for i in range(int(W / 2 / 0.02) + 2) for k in (i * 0.02, -i * 0.02) if fits(k)), None)
    if shift is None:
        r.fits = False
    else:
        at = at + x * shift
    r.low = not free and abs(at.z - foot) < 0.02
    r.matrix = Matrix((x, -n, up)).transposed().to_4x4()
    r.matrix.translation = at
    r.corners = [at + x * a + up * b + n * 0.003 for a, b in ((-W / 2, 0), (W / 2, 0), (W / 2, H), (-W / 2, H))]
    return r


def settle(ob, spot):
    """Puts an opening into its place and cuts the wall there."""
    s = ob.doors_windows
    if s.cutter:
        drop_cutter(s.cutter)
    if spot:
        s.depth, s.through, s.low = spot.depth, spot.through, spot.low
        ob.parent = spot.wall
        # The object's own channels run along the wall, so that it can be locked to slide on it
        ob.matrix_parent_inverse = spot.wall.matrix_world.inverted_safe() @ spot.matrix
        ob.matrix_basis = Matrix()
        ob.matrix_world = spot.matrix
        _lock(ob)
        s.sill_was = s.sill
        add_cutter(ob)
    B.rebuild(ob)


def make(context, src, spot=None):
    """New door or window with the settings src."""
    global _quiet
    ob = bpy.data.objects.new(NAMES[family(src)], bpy.data.meshes.new("Door"))
    home = spot.wall.users_collection[0] if spot and spot.wall.users_collection else context.scene.collection
    if home.library or home.name not in {c.name for c in [context.scene.collection, *context.scene.collection.children_recursive]}:
        home = context.scene.collection
    home.objects.link(ob)
    s = ob.doors_windows
    _quiet = True
    try:
        for k in s.bl_rna.properties.keys():
            if k not in SKIP:
                setattr(s, k, getattr(src, k))
    finally:
        _quiet = False
    s.on = True
    for name in MATS:
        ob.data.materials.append(B.material(name))
    ob.modifiers.new("Door Leaves", "NODES").node_group = B.tree()
    settle(ob, spot)
    return ob


def _source(context, kind):
    """Settings for the next one: those of the active opening if it is of this kind, or the last used."""
    ob = current(context)
    if ob and family(ob.doors_windows) == kind:
        return ob.doors_windows
    s = context.scene.doors_windows
    if family(s) != kind:
        _apply_style(s, next(k for k, v in B.STYLES.items() if v["family"] == kind))
    return s


def look(context, region, rv3d, xy):
    """(object, point, normal towards the viewer) under the mouse, or None."""
    d = view3d_utils.region_2d_to_vector_3d(region, rv3d, xy)
    start = view3d_utils.region_2d_to_origin_3d(region, rv3d, xy)
    ok, p, n, _, ob, _ = context.scene.ray_cast(context.evaluated_depsgraph_get(), start, d)
    if not ok:
        return None
    n = n.normalized()
    return ob.original, p, -n if n.dot(d) > 0 else n


class DOORS_OT_place(bpy.types.Operator):
    bl_idname = "doors.place"
    bl_label = "Place on Walls"
    bl_description = "Click on walls. Every click cuts an opening and fills it"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=[("DOOR", "Door", ""), ("WINDOW", "Window", ""), ("HOLE", "Opening", "")], options={"HIDDEN", "SKIP_SAVE"})
    move: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, _event):
        _object_mode(context)
        self.ob = current(context) if self.move else None
        if self.move and self.ob is None:
            return {"CANCELLED"}
        self.area = context.area
        self.made, self.spot, self.why = [], None, ""
        # Kept by name of the object: settings can be changed in the panel while this runs
        self.src = self.ob.doors_windows if self.ob else _source(context, self.kind)
        self.home = None
        if self.ob and self.ob.doors_windows.cutter:
            box = self.ob.doors_windows.cutter
            self.home = [c for c in box.users_collection if c.get("dw")]
            for c in self.home:
                c.objects.unlink(box)
        self.lines = bpy.types.SpaceView3D.draw_handler_add(self._draw, (context,), "WINDOW", "POST_PIXEL")
        context.window.cursor_modal_set("CROSSHAIR")
        self._text()
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def _text(self):
        if self.move:
            t = "Click the new place on a wall   |   Esc: leave it where it was"
        else:
            t = f"Click on walls ({len(self.made)})   |   Backspace: remove the last one   |   Enter, right click or Esc: done"
        self.area.header_text_set(t + (f"   |   {self.why}" if self.why else ""))

    def _draw(self, context):
        """Outline of the opening under the mouse."""
        if context.area != self.area or not self.spot:
            return
        pts = [view3d_utils.location_3d_to_region_2d(context.region, context.region_data, c) for c in self.spot.corners]
        if not all(pts):
            return
        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        shader.bind()
        col = (1, .55, .1) if self.spot.fits else (1, .1, .1)
        flat = [(p.x, p.y, 0) for p in pts]
        shader.uniform_float("color", (*col, .25))
        batch_for_shader(shader, "TRIS", {"pos": [flat[i] for i in (0, 1, 2, 0, 2, 3)]}).draw(shader)
        shader.uniform_float("color", (*col, 1))
        gpu.state.line_width_set(2)
        batch_for_shader(shader, "LINES", {"pos": [flat[i] for i in (0, 1, 1, 2, 2, 3, 3, 0)]}).draw(shader)
        gpu.state.line_width_set(1)
        gpu.state.blend_set("NONE")

    def _find(self, context, region, xy):
        self.spot, self.why = None, ""
        hit = look(context, region, self.area.spaces.active.region_3d, xy)
        if hit is None:
            return
        ob, p, n = hit
        if ob == self.ob or ob.type != "MESH":
            self.why = "" if ob == self.ob else "This is not a mesh: convert it first (Object > Convert > Mesh)"
        elif ob.doors_windows.on:
            self.why = "There is one already"
        elif ob.library or not ob.is_editable:
            self.why = "This object is linked and cannot be cut"
        else:
            self.spot = find_spot(context, ob, p, n, self.src, self.ob)
            if self.spot is None:
                self.why = "Point at a wall"
            elif not self.spot.fits:
                self.why = "It does not fit here"

    def cancel(self, context):
        self._end(context)

    def _end(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.lines, "WINDOW")
        context.window.cursor_modal_restore()
        self.area.header_text_set(None)
        self.area.tag_redraw()
        if self.move:
            box = self.ob.doors_windows.cutter
            for c in self.home or []:
                if box and box.name not in c.objects:
                    c.objects.link(box)
            _select(context, self.ob)
            return {"CANCELLED"}
        if not self.made:
            return {"CANCELLED"}
        _select(context, self.made[-1])
        return {"FINISHED"}

    def modal(self, context, event):
        press = event.value in {"PRESS", "DOUBLE_CLICK"}
        if press and event.type in {"ESC", "RIGHTMOUSE", "RET", "NUMPAD_ENTER"}:
            return self._end(context)
        if press and not self.move and (event.type == "BACK_SPACE" or (event.type == "Z" and (event.ctrl or event.oskey))):
            if self.made:
                remove(self.made.pop())
                self.spot = None
                self._text()
                self.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type not in {"LEFTMOUSE", "MOUSEMOVE"} or self.area.spaces.active.type != "VIEW_3D":
            return {"PASS_THROUGH"}
        x, y = event.mouse_x, event.mouse_y
        region = next(r for r in self.area.regions if r.type == "WINDOW")
        hit = [r.type for r in self.area.regions if r.width > 1 and r.height > 1 and r.x <= x < r.x + r.width and r.y <= y < r.y + r.height]
        inside = hit == ["WINDOW"]
        if event.type == "MOUSEMOVE" or (press and inside):
            self.spot, self.why = None, ""
            if inside:
                self._find(context, region, Vector((x - region.x, y - region.y)))
            self._text()
            self.area.tag_redraw()
        if event.type == "MOUSEMOVE" or not press or not inside:
            return {"PASS_THROUGH"} if event.type == "MOUSEMOVE" or not inside else {"RUNNING_MODAL"}
        if self.spot is None or not self.spot.fits:
            self.report({"WARNING"}, self.why or "Click on a wall")
            return {"RUNNING_MODAL"}
        if self.move:
            settle(self.ob, self.spot)
            self.home = None
            self._end(context)
            return {"FINISHED"}
        self.made.append(make(context, self.src, self.spot))
        self.spot = None
        context.view_layer.update()
        self._text()
        return {"RUNNING_MODAL"}


def remove(ob):
    box, me = ob.doors_windows.cutter, ob.data
    if box and box.parent == ob:
        drop_cutter(box)
    bpy.data.objects.remove(ob)
    if me.users == 0:
        bpy.data.meshes.remove(me)
    tidy()


class DOORS_OT_single(bpy.types.Operator):
    bl_idname = "doors.single"
    bl_label = "Without a Wall"
    bl_description = "One at the 3D cursor, with the settings below. It cuts nothing"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        _object_mode(context)
        ob = make(context, (current(context) or context.scene).doors_windows)
        ob.location = context.scene.cursor.location
        _select(context, ob)
        return {"FINISHED"}


class DOORS_OT_same(bpy.types.Operator):
    bl_idname = "doors.same"
    bl_label = "Same for All Selected"
    bl_description = "Gives the settings of the active door or window to the other selected ones"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and current(context) is not None and len(openings(context)) > 1

    def execute(self, context):
        global _quiet
        src = current(context)
        for ob in openings(context):
            if ob == src:
                continue
            s, sill = ob.doors_windows, ob.doors_windows.sill
            _quiet = True
            try:
                for k in s.bl_rna.properties.keys():
                    if k not in SKIP | {"depth", "through", "low"}:
                        setattr(s, k, getattr(src.doors_windows, k))
            finally:
                _quiet = False
            _lift(s, sill)
            B.rebuild(ob)
        return {"FINISHED"}


class DOORS_OT_remove(bpy.types.Operator):
    bl_idname = "doors.remove"
    bl_label = "Remove and Close the Wall"
    bl_description = "Removes the selected doors and windows with their holes. Deleting them with X does the same"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(openings(context))

    def execute(self, context):
        for ob in openings(context):
            remove(ob)
        return {"FINISHED"}


class DOORS_OT_plain(bpy.types.Operator):
    bl_idname = "doors.plain"
    bl_label = "Make Plain Mesh"
    bl_description = "Ends the settings, so that you can model on by hand. The hole in the wall stays"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(openings(context))

    def execute(self, context):
        deps = context.evaluated_depsgraph_get()
        for ob in openings(context):
            m = B.leaves_modifier(ob)
            if m:
                me = bpy.data.meshes.new_from_object(ob.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
                for name in (B.PIVOT, B.TURN):
                    if name in me.attributes:
                        me.attributes.remove(me.attributes[name])
                ob.modifiers.remove(m)
                ob.data = me
            ob.doors_windows.on = False
            ob.lock_location = ob.lock_rotation = ob.lock_scale = (False, False, False)
        return {"FINISHED"}


class DOORS_PT_main(bpy.types.Panel):
    bl_label = "Doors and Windows"
    bl_idname = "DOORS_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Doors"

    def draw(self, context):
        lay = self.layout
        ob = current(context)
        col = lay.column(align=True)
        col.scale_y = 1.3
        for kind, text, icon in (("DOOR", "Click to Place Doors", "ADD"), ("WINDOW", "Click to Place Windows", "ADD"), ("HOLE", "Click to Cut Openings", "MOD_BOOLEAN")):
            col.operator("doors.place", text=text, icon=icon).kind = kind
        col.operator("doors.single", icon="OBJECT_ORIGIN")
        s = (ob or context.scene).doors_windows
        lay.label(text=f"Settings of {ob.name}" if ob else "Settings for the next one", icon="OBJECT_DATA" if ob else "SETTINGS")
        col = lay.column()
        col.use_property_split = True
        what = family(s)
        slot = B.angle(ob) if ob and s.opens and what != "HOLE" else None
        if slot:
            col.prop(slot[0], slot[1], text="Open")
        col.use_property_decorate = False
        rows = ["style", "width", "height", "sill"]
        if what != "HOLE":
            fill = B.STYLES[s.style]["fill"]
            rows += ["leaves"] + ["cols", "rows"] * (fill != "PLAIN") + ["frame"] + ["inset"] * (what == "WINDOW") + ["casing"] + ["casing_width"] * s.casing + ["ledge"] * (what == "WINDOW") + ["handle", "opens"]
            rows += (["hinge"] * (s.leaves == 1) + ["inward"]) * s.opens + ["flip"]
        rows += ["depth"] * bool(ob)
        names = {"cols": "Panels across", "rows": "Panels up"} if s.style == "PANEL" else {}
        for r in rows:
            col.prop(s, r, **({"text": names[r]} if r in names else {}))
        if ob:
            col = lay.column(align=True)
            op = col.operator("doors.place", text="Move with a Click", icon="RESTRICT_SELECT_OFF")
            op.move = True
            col.operator("doors.same", icon="DUPLICATE")
            col.operator("doors.remove", icon="X")
            col.operator("doors.plain", icon="MESH_DATA")


# Copies and deleted doors: the wall follows. Work is done in a timer: handlers must not change data.
_count = -1


@persistent
def _watch(_scene, _deps):
    global _count
    if len(bpy.data.objects) != _count:
        _count = len(bpy.data.objects)
        if not bpy.app.timers.is_registered(_follow):
            bpy.app.timers.register(_follow, first_interval=0.05)


def _busy():
    """While something is being moved with the mouse, objects must not be added."""
    for w in bpy.context.window_manager.windows:
        for op in w.modal_operators:
            if op.bl_idname.startswith("TRANSFORM_OT") or "duplicate" in op.bl_idname or op.bl_idname == "DOORS_OT_place":
                return True
    return False


def _follow():
    global _count
    if _busy() or bpy.context.mode != "OBJECT":
        return 0.2
    tidy()
    _count = len(bpy.data.objects)
    return None


CLASSES = (DOORS_settings, DOORS_OT_place, DOORS_OT_single, DOORS_OT_same, DOORS_OT_remove, DOORS_OT_plain, DOORS_PT_main)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Object.doors_windows = PointerProperty(type=DOORS_settings)
    bpy.types.Scene.doors_windows = PointerProperty(type=DOORS_settings)
    bpy.app.handlers.depsgraph_update_post.append(_watch)


def unregister():
    if _watch in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch)
    if bpy.app.timers.is_registered(_follow):
        bpy.app.timers.unregister(_follow)
    del bpy.types.Scene.doors_windows
    del bpy.types.Object.doors_windows
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
