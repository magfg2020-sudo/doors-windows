"""Presses every button and measures the result. blender -b --factory-startup -P ops.py -- file.zip"""
import bpy, sys, math, time, bmesh
from mathutils import Vector, Matrix
bpy.ops.extensions.package_install_files(filepath=sys.argv[sys.argv.index('--') + 1], repo='user_default', enable_on_install=True, overwrite=True)
import importlib; A = importlib.import_module('bl_ext.user_default.doors_windows'); B = A.B
C = bpy.context; sc = C.scene; S = sc.doors_windows
def clean_up():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    A.tidy(); C.view_layer.update()
clean_up()
def box(x0, x1, y0, y1, z0, z1, rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), rotation=(0, 0, rot)); o = C.object; o.scale = (x1-x0, y1-y0, z1-z0); C.view_layer.update(); return o
def ev(o): C.view_layer.update(); return o.evaluated_get(C.evaluated_depsgraph_get())
def pts(o): e = ev(o); return [e.matrix_world @ v.co for v in e.data.vertices]
def seen(p, d, far=100): C.view_layer.update(); r = sc.ray_cast(C.evaluated_depsgraph_get(), Vector(p), Vector(d), distance=far); return r[4].name if r[0] else None
def ray(o, p, d): e = ev(o); i = e.matrix_world.inverted(); a = i @ Vector(p); b = i @ (Vector(p) + Vector(d)); return e.ray_cast(a, (b - a).normalized())[0]
def solid(o):
    bm = bmesh.new(); bm.from_mesh(ev(o).data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0); bad = [0, 0]
    left = set(bm.verts)
    bm.free(); me = ev(o).data
    # islands from shared vertices by position inside one piece: every piece was added on its own, rods have doubled rings
    bm = bmesh.new(); bm.from_mesh(me); todo = set(bm.verts); n = 0
    while todo:
        st = [todo.pop()]; isl = {st[0]}
        while st:
            for e in st.pop().link_edges:
                for v in e.verts:
                    if v not in isl: isl.add(v); st.append(v)
        todo -= isl; n += 1; fs = {f for v in isl for f in v.link_faces}; c = sum((v.co for v in isl), Vector()) / len(isl)
        if sum((f.calc_center_median() - c).dot(f.normal) * f.calc_area() for f in fs) <= 0: bad[0] += 1
    bm.free(); assert not bad[0], ('inside out', bad); return n
def put(style, wall, p, n, **k):
    A._apply_style(S, style)
    for a, b in k.items(): setattr(S, a, b)
    C.view_layer.update(); sp = A.find_spot(C, wall, Vector(p), Vector(n), S)
    return A.make(C, S, sp) if sp and sp.fits else None
part = sys.argv[-1] if sys.argv[-1] in 'abcd' else 'abcd'
if 'a' in part or 'c' in part:
    # Every style in a wall: goes in, stays in the opening, light passes only where it should
    for st in list(B.STYLES)['c' in part::2]:
        w = box(-4, 4, 0, .2, 0, 3); o = put(st, w, (.5, 0, 1.4), (0, -1, 0)); s = o.doors_windows; assert abs(s.depth - .2) < 1e-4 and s.through, s.depth
        d = B.STYLES[st]; q = pts(o); x = [v.x for v in q]; z = [v.z for v in q]; y = [v.y for v in q]
        c = s.casing_width if s.casing else 0; print(st, len(o.data.polygons), 'faces x', round(min(x), 3), round(max(x), 3), 'y', round(min(y), 3), round(max(y), 3), 'z', round(min(z), 3), round(max(z), 3))
        assert abs(min(z) - d['sill']) < 1e-4 and d['sill'] + d['height'] - 1e-4 <= max(z) <= d['sill'] + d['height'] + c and .5 - d['width'] / 2 - c - 1e-4 <= min(x) <= .5 - d['width'] / 2 + 1e-4
        assert not ray(w, (.5, -1, d['sill'] + .3), (0, 1, 0)), 'hole'; assert ray(w, (-2, -1, 1), (0, 1, 0)); assert o.parent == w
        got = seen((.5 + .11, -1, d['sill'] + d['height'] / 2 + .07), (0, 1, 0)); assert (got is None) == (st == 'HOLE'), got
        if st != 'HOLE':
            solid(o)
            # no gap round closed leaves
            hits = sum(seen((.5 + (i / 60 - .5) * (d['width'] - .004), -1, d['sill'] + .01 + (j / 40) * (d['height'] - .02)), (0, 1, 0)) is None for i in range(61) for j in range(41)); assert hits == 0, ('gaps', hits)
            if s.opens:
                for back in (True, False):
                    for flip in (False, True):
                        s.inward, s.flip = back, flip; B.set_angle(o, 0); a = pts(o); B.set_angle(o, math.radians(90)); b = pts(o)
                        out = max(v.y for v in b) if back != flip else -min(v.y for v in b); assert out > (.6 if d['family'] == 'DOOR' else .3), (st, back, flip, out)
                        moved = [(p, r) for p, r in zip(a, b) if (p - r).length > 1e-4]; assert moved and all(abs(p.z - r.z) < 1e-5 for p, r in moved)
                        assert max(abs(v.x - .5) for v in b) <= d['width'] / 2 + c + 1e-3, 'leaf inside the wall'
        clean_up(); assert not [c for c in bpy.data.collections if c.get('dw')]
    print('PART A OK')
if 'd' in part:
    # The opened door: hinge side
    w = box(-4, 4, 0, .2, 0, 3); o = put('PLAIN', w, (0, 0, 1), (0, -1, 0)); s = o.doors_windows; B.set_angle(o, math.radians(90)); far = [v for v in pts(o) if v.y > .5]; assert max(v.x for v in far) < 0
    s.hinge = 'RIGHT'; far = [v for v in pts(o) if v.y > .5]; assert min(v.x for v in far) > 0; clean_up()
    # Walls: turned, scaled and turned, flat, with Solidify, solid block, slope, from the back
    a = math.radians(30); w = box(-3, 3, -.15, .15, 0, 2.8, a); n = Vector((math.sin(a), -math.cos(a), 0)); o = put('PANEL', w, n * .15 + Vector((0, 0, 1)), n); assert abs(o.doors_windows.depth - .3) < 1e-3; assert not ray(w, n * 2 + Vector((0, 0, 1)), -n); solid(o); clean_up()
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 1.5), rotation=(math.pi / 2, 0, 0)); w = C.object; w.scale = (6, 3, 1); C.view_layer.update(); o = put('WINDOW', w, (0, 0, 1.4), (0, -1, 0)); s = o.doors_windows; print('flat wall', s.through, round(s.depth, 3)); assert s.through and abs(s.depth - .2) < 1e-6; assert not ray(w, (.3, -1, 1.4), (0, 1, 0)) and ray(w, (2, -1, 1.4), (0, 1, 0)); clean_up()
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 1.5), rotation=(math.pi / 2, 0, 0)); w = C.object; w.scale = (6, 3, 1); bpy.ops.object.transform_apply(location=False, rotation=False); m = w.modifiers.new('s', 'SOLIDIFY'); m.thickness = .25; C.view_layer.update(); f = min(v.y for v in pts(w)); o = put('PLAIN', w, (0, f, 1), (0, -1, 0)); assert abs(o.doors_windows.depth - .25) < 1e-3; assert not ray(w, (0, -1, 1), (0, 1, 0)); clean_up()
    w = box(-4, 4, 0, 8, 0, 3); o = put('PANEL', w, (0, 0, 1), (0, -1, 0)); s = o.doors_windows; assert not s.through; hit = [v.y for v in pts(w) if abs(v.x) < .5]; print('niche', round(max(hit), 3)); assert abs(max(hit) - .2) < 1e-3; clean_up()
    w = box(-4, 4, 0, .2, 0, 3); o = put('WINDOW', w, (1, .2, 1.2), (0, 1, 0)); print('back', o.matrix_world.translation); assert abs(o.matrix_world.translation.y - .2) < 1e-5 and not ray(w, (1.2, 2, 1.4), (0, -1, 0)); clean_up()
    bpy.ops.mesh.primitive_cube_add(size=1); w = C.object; w.scale = (6, 5, .2); w.rotation_euler = (math.radians(35), 0, 0); C.view_layer.update(); n = w.matrix_world.to_3x3() @ Vector((0, 0, 1)); n.normalize(); o = put('FIXED', w, n * .1, n, width=.8, height=1.2); assert o and not ray(w, n * 2, -n); print('roof window ok'); assert A.find_spot(C, w, Vector(), Vector((0, 0, 1)), S) is None; clean_up()
    # Floors: on a step and above the ground
    w = box(-4, 4, 0, .2, 0, 3); box(-2, 2, -1, 0, 0, .15); o = put('PLAIN', w, (0, 0, 1), (0, -1, 0)); assert abs(o.matrix_world.translation.z - .15) < 1e-4; o = put('WINDOW', w, (3.2, 0, 1), (0, -1, 0)); assert abs(o.matrix_world.translation.z - .9) < 1e-4; clean_up()
    # Tall wall: free above 3 m, in line with the one beside and the one below
    w = box(-6, 6, 0, .2, 0, 9); a = put('WINDOW', w, (-3, 0, 1), (0, -1, 0)); b = put('WINDOW', w, (-2.93, 0, 5), (0, -1, 0)); c = put('WINDOW', w, (2, 0, 5.12), (0, -1, 0)); d = lambda o: tuple(round(v, 3) for v in o.matrix_world.translation); print('in line', d(a), d(b), d(c)); assert d(b)[0] == d(a)[0] and d(c)[2] == d(b)[2] == 4.4; clean_up()
    # Ends of the wall, too small walls, on top of each other
    w = box(-4, 4, 0, .2, 0, 3); o = put('PLAIN', w, (-3.9, 0, 1), (0, -1, 0)); e = o.matrix_world.translation.x - .45; print('end', round(e + 4, 3)); assert -4 <= e + .011 < -3.96
    o2 = put('PLAIN', w, (-3.0, 0, 1), (0, -1, 0)); g = o2.matrix_world.translation.x - o.matrix_world.translation.x; print('beside', round(g, 3)); assert .95 - 1e-4 <= g < 1.0; assert put('PLAIN', w, (o.matrix_world.translation.x, 0, 2.6), (0, -1, 0)) is None; clean_up()
    w = box(-4, 4, 0, .2, 0, 2); assert put('PLAIN', w, (0, 0, 1), (0, -1, 0)) is None; clean_up()
    print('PART D OK')
if 'b' in part:
    w = box(-6, 6, 0, .2, 0, 3); o = put('BARS', w, (-3, 0, 1), (0, -1, 0)); s = o.doors_windows; C.view_layer.objects.active = o
    area = lambda: sum(p.area for p in ev(w).data.polygons); hole = lambda x, z=1.4: not ray(w, (x, -1, z), (0, 1, 0))
    s.width = 2; assert hole(-3.9) and hole(-2.1); s.sill = .5; assert hole(-3, .6) and not hole(-3, 1.8); s.sill = .9
    mine = bpy.data.materials.new('mine'); o.data.materials[1] = mine; s.leaves = 3; assert o.data.materials[1] == mine; solid(o); s.casing = True; s.ledge = False; solid(o); s.style = 'PLAIN'; assert abs(o.matrix_world.translation.z) < 1e-5 and hole(-3, .2) and o.name.startswith('Door'); s.style = 'BARS'; assert abs(o.matrix_world.translation.z - .9) < 1e-5
    # Copy with Shift+D: own hole. Delete with X: hole closes. Move: hole follows. Wall moves: all follows
    for x in C.selected_objects: x.select_set(False)
    o.select_set(True); bpy.ops.object.duplicate(); c = C.object; c.location.x += 4; A._count = -1; A._follow(); assert hole(1) and hole(-3), 'copy'; assert c.doors_windows.cutter != o.doors_windows.cutter
    c.doors_windows.width = 1; assert abs(s.width - 1.2) < 1e-6 and not hole(1.55) and hole(-3.55); c.location.x += 1; assert hole(2) and not hole(.9)
    bpy.ops.object.delete(); A._follow(); assert not hole(2) and hole(-3), 'delete'; assert sum(x.doors_windows.cut for x in bpy.data.objects) == 1
    for x in C.selected_objects: x.select_set(False)
    o.select_set(True); C.view_layer.objects.active = o; bpy.ops.object.duplicate(linked=True); c = C.object; c.location.x += 4; A._follow(); assert hole(1) and c.data != o.data
    c.select_set(True); C.view_layer.objects.active = o; o.select_set(True); s.rows = 5; s.width = 1.5; bpy.ops.doors.same(); assert c.doors_windows.rows == 5 and hole(1.7) and len(c.data.polygons) == len(o.data.polygons)
    w.location.y = 3; w.rotation_euler.z = .4; C.view_layer.update(); f = w.matrix_world @ Vector((-3 / 12, -.5, 0)); assert (o.matrix_world.translation.xy - f.xy).length < 1e-4; w.location.y = .1; w.rotation_euler.z = 0
    for x in C.selected_objects: x.select_set(False)
    # The wall with its windows as a copy
    w.select_set(True); o.select_set(True); c.select_set(True); C.view_layer.objects.active = w; bpy.ops.object.duplicate(); w2 = C.object; w2.location.y += 5; A._follow(); assert not ray(w2, (-3, 4, 1.4), (0, 1, 0)) and not ray(w2, (1, 4, 1.4), (0, 1, 0)) and hole(-3) and len(A._on_wall(w2)) == 2
    for x in C.selected_objects: x.select_set(False)
    for x in A._on_wall(w2) + [w2]: x.select_set(True)
    bpy.ops.object.delete(); A._follow(); assert hole(-3) and hole(1) and sum(x.doors_windows.cut for x in bpy.data.objects) == 2
    # Animation without the add-on's help
    ow, pr = B.angle(o); path = ow.path_from_id('value') if pr == 'value' else 'modifiers["' + ow.name + '"]' + pr
    B.set_angle(o, 0); o.keyframe_insert(path, frame=1); B.set_angle(o, 1.5); o.keyframe_insert(path, frame=21); sc.frame_set(1); y1 = max(v.y for v in pts(o)); sc.frame_set(21); y2 = max(v.y for v in pts(o)); print('animated', round(y1, 2), round(y2, 2)); assert y2 > y1 + .2
    # Plain mesh keeps its shape and its hole
    for x in C.selected_objects: x.select_set(False)
    c.select_set(True); C.view_layer.objects.active = c; B.set_angle(c, 1.0); q = max(v.y for v in pts(c)); bpy.ops.doors.plain(); assert abs(max(v.y for v in pts(c)) - q) < 1e-4 and not c.modifiers and hole(1); A._follow(); assert hole(1)
    # Remove, single, only opening
    o.select_set(True); C.view_layer.objects.active = o; c.select_set(False); bpy.ops.doors.remove(); assert not hole(-3) and hole(1)
    sc.cursor.location = (0, -5, 0); bpy.ops.doors.single(); k = C.object; assert k.doors_windows.cutter is None or k.parent is None; A.tidy(); n = len(bpy.data.objects); A.tidy(); assert n == len(bpy.data.objects); k.doors_windows.width = 1.3
    # Render keeps the holes, save and load
    sc.render.resolution_x = sc.render.resolution_y = 32; bpy.ops.wm.save_as_mainfile(filepath=bpy.app.tempdir + 'x.blend'); bpy.ops.wm.open_mainfile(filepath=bpy.app.tempdir + 'x.blend'); C = bpy.context; sc = C.scene
    w = next(x for x in bpy.data.objects if A.cut_of(x)); assert not ray(w, (1, -1, 1.4), (0, 1, 0)); assert not any(x.visible_get() for x in bpy.data.objects if x.doors_windows.cut) and all(x.hide_render for x in bpy.data.objects if x.doors_windows.cut)
    # Speed: 30 windows in one wall
    clean_up(); w = box(-40, 40, 0, .3, 0, 3); t = time.time()
    S = sc.doors_windows
    for i in range(30): assert put('WINDOW', w, (-37 + 2.5 * i, 0, 1), (0, -1, 0))
    print('30 windows', round(time.time() - t, 2), 's'); t = time.time(); next(iter(A._on_wall(w))).doors_windows.width = 1; C.view_layer.update(); ev(w); print('one change', round(time.time() - t, 3), 's')
    bpy.ops.preferences.addon_disable(module='bl_ext.user_default.doors_windows'); bpy.ops.preferences.addon_enable(module='bl_ext.user_default.doors_windows'); print('PART B OK')
