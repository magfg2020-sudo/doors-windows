"""Places doors and windows with real mouse clicks. blender --factory-startup --enable-event-simulate -p 50 50 1100 750 -P click.py -- outdir"""
import bpy, sys, traceback, os, math
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import doors_windows as A; A.register()
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.filepaths.temporary_directory = out  # keeps the owner's recovery file
log = open(os.path.join(out, 'click.txt'), 'w'); say = lambda *a: (print(*a, file=log), log.flush())
R = lambda: [o for o in bpy.data.objects if o.doors_windows.on]
def run():
    w = bpy.context.window_manager.windows[0]; a = next(a for a in w.screen.areas if a.type == 'VIEW_3D'); r = next(r for r in a.regions if r.type == 'WINDOW')
    from bpy_extras.view3d_utils import location_3d_to_region_2d as L
    ctx = lambda: bpy.context.temp_override(window=w, area=a, region=r)
    def at(p): q = L(r, a.spaces.active.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def send(t, x, y, **k): w.event_simulate(t, 'PRESS', x=x, y=y, **k); yield; w.event_simulate(t, 'RELEASE', x=x, y=y, **k); yield; yield
    def move(x, y): w.event_simulate('MOUSEMOVE', 'NOTHING', x=x, y=y); yield
    def click(x, y, b='LEFTMOUSE'): yield from move(x, y); yield from send(b, x, y)
    def wall(): return bpy.data.objects['Cube']
    def hole(x, z=1.4):
        W = wall(); e = W.evaluated_get(bpy.context.evaluated_depsgraph_get()); i = W.matrix_world.inverted(); p = i @ Vector((x, -3, z)); q = i @ Vector((x, 3, z)); return not e.ray_cast(p, (q - p).normalized())[0]
    with ctx():
        bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(); bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.5)); bpy.context.object.scale = (9, .3, 3); bpy.ops.ed.undo_push(message='scene')
    v = a.spaces.active.region_3d; v.view_rotation = (Vector((0.35, 1, -.25))).to_track_quat('-Z', 'Y'); v.view_location = (0, 0, 1.4); v.view_distance = 12; yield; yield
    yield from move(*at((-2, -.15, 1)))
    with ctx(): say(bpy.ops.doors.place('INVOKE_DEFAULT', kind='DOOR'))
    yield; yield from move(*at((-2, -.15, 1))); yield; yield
    with ctx(): bpy.ops.screen.screenshot(filepath=os.path.join(out, 'preview.png'))
    yield; assert not R()
    yield from click(*at((-2, -.15, 1))); say('door', len(R())); assert len(R()) == 1 and hole(-2)
    d = R()[0]; say(tuple(round(c, 2) for c in d.matrix_world.translation), round(d.doors_windows.depth, 3)); assert abs(d.matrix_world.translation.x + 2) < .06 and abs(d.doors_windows.depth - .3) < 1e-3
    yield from click(*at((-2, -.15, 1))); assert len(R()) == 1, 'on top of the first'
    yield from click(*at((1, -.15, 1))); assert len(R()) == 2 and hole(1); yield from send('BACK_SPACE', *at((1, 0, 1))); assert len(R()) == 1 and not hole(1); say('backspace')
    yield from send('RET', *at((1, 0, 1))); assert bpy.context.object == R()[0]
    with ctx(): bpy.ops.doors.place('INVOKE_DEFAULT', kind='WINDOW')
    yield; yield from click(*at((0.5, -.15, 1.5))); yield from click(*at((2.7, -.15, 1.2))); yield from send('ESC', *at((2.7, 0, 1.2))); z = [round(o.matrix_world.translation.z, 3) for o in R()]; say('windows', len(R()), z); assert len(R()) == 3 and sorted(z) == [0, .9, .9]
    with ctx(): bpy.ops.ed.undo()
    yield; yield; assert len(R()) == 1 and not hole(.5) and hole(-2); say('undo')
    with ctx(): bpy.ops.ed.redo()
    yield; yield; yield; assert len(R()) == 3 and hole(.5) and hole(2.7); say('redo')
    # Shift+D by mouse, then delete with X
    o = next(o for o in R() if abs(o.matrix_world.translation.x - .5) < .1)
    with ctx():
        for x in bpy.context.selected_objects: x.select_set(False)
        o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.duplicate_move('INVOKE_DEFAULT')
    for i in range(9): yield from move(at((.5, 0, 1.5))[0] - 11 * i, at((.5, 0, 1.5))[1])
    yield from send('LEFTMOUSE', *(at((.5, 0, 1.5))[0] - 88, at((.5, 0, 1.5))[1]))
    for i in range(9): yield
    say('copy', len(R()), [round(o.matrix_world.translation.x, 2) for o in R()]); assert len(R()) == 4
    n = bpy.context.object; x = n.matrix_world.translation.x; assert abs(n.matrix_world.translation.y + .15) < 1e-4, 'left the wall'; assert n.doors_windows.cutter and n.doors_windows.cutter.parent == n and hole(x), 'hole of the copy'
    with ctx(): bpy.ops.object.delete()
    for i in range(3): yield
    assert len(R()) == 3 and (hole(x) == (abs(x - .5) < .6 or abs(x - 2.7) < .6)); assert sum(q.doors_windows.cut for q in bpy.data.objects) == 3; say('deleted')
    # A door dragged freely stays on the floor and in the wall
    d = next(o for o in R() if o.name.startswith('Door')); q = d.matrix_world.translation.copy()
    with ctx():
        for x in bpy.context.selected_objects: x.select_set(False)
        d.select_set(True); bpy.context.view_layer.objects.active = d; bpy.ops.transform.translate('INVOKE_DEFAULT')
    for i in range(6): yield from move(at((-2, 0, 1))[0] - 9 * i, at((-2, 0, 1))[1] + 12 * i)
    yield from send('LEFTMOUSE', at((-2, 0, 1))[0] - 45, at((-2, 0, 1))[1] + 60); yield; e = d.matrix_world.translation - q; say('dragged', tuple(round(c, 2) for c in e)); assert e.x < -.3 and abs(e.y) < 1e-4 and abs(e.z) < 1e-4 and hole(q.x + e.x)
    d.location.x = 0; yield; yield; assert hole(-2)
    # Move with a click, and Esc while moving
    d = next(o for o in R() if o.name.startswith('Door'))
    with ctx():
        for x in bpy.context.selected_objects: x.select_set(False)
        d.select_set(True); bpy.context.view_layer.objects.active = d; bpy.ops.doors.place('INVOKE_DEFAULT', move=True)
    yield; yield from send('ESC', *at((-3, -.15, 1))); assert hole(-2); say('move cancelled')
    with ctx(): bpy.ops.doors.place('INVOKE_DEFAULT', move=True)
    yield; yield from click(*at((-3.3, -.15, 1))); yield; assert len(R()) == 3 and hole(-3.3) and not hole(-2.0), 'moved'; say('moved', round(d.matrix_world.translation.x, 2))
    A.B.set_angle(d, 1.2); yield; yield
    with ctx(): bpy.ops.screen.screenshot(filepath=os.path.join(out, 'click.png'))
    yield; say('ALL OK')
g = run()
def tick():
    try: next(g); return .12
    except StopIteration: pass
    except Exception: say(traceback.format_exc())
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(tick, first_interval=1.5)
