"""Listing pictures. blender -b --factory-startup -P promo.py -- shot outdir"""
import bpy, sys, os, math
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); up = os.path.dirname(here); sys.path[:0] = [here, os.path.join(up, 'scale-people'), os.path.join(up, 'railings-fences')]
from mathutils import Vector
import doors_windows as A; A.register()
from scale_people import figure as F
shot, out = sys.argv[sys.argv.index('--') + 1:][:2]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
C = bpy.context; sc = C.scene; S = sc.doors_windows; OR = (.90, .20, .03, 1)
def mat(n, c, r=.8, m=0):
    k = bpy.data.materials.new(n); k.use_nodes = True; b = k.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = r; b.inputs['Metallic'].default_value = m; return k
PLASTER, GROUND, GRASS, ROOF, WOOD, BLUE, FLOOR, WARM, OCH = mat('p', (.72, .43, .17)), mat('g', (.52, .50, .47)), mat('gr', (.17, .25, .07), .95), mat('r', (.13, .055, .04), .7), mat('wo', (.27, .125, .05), .5), mat('bl', (.03, .14, .20), .4), mat('f', (.42, .27, .15), .5), mat('wa', (.84, .74, .60)), mat('oc', (.75, .33, .04), .5)
def box(x0, x1, y0, y1, z0, z1, m, name='Cube'):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)); o = C.object; o.name = name; o.scale = (x1-x0, y1-y0, z1-z0); o.data.materials.append(m); C.view_layer.update(); return o
def put(style, wall, p, n=(0, -1, 0), leaf=None, open=0, **k):
    A._apply_style(S, style)
    S.hinge, S.inward, S.flip = 'LEFT', True, False
    for a, b in k.items(): setattr(S, a, b)
    C.view_layer.update(); sp = A.find_spot(C, wall, Vector(p), Vector(n), S); assert sp and sp.fits, (style, p); o = A.make(C, S, sp)
    if leaf: o.data.materials[1] = leaf
    if open: A.B.set_angle(o, math.radians(open))
    C.view_layer.update(); return o
def one(x, y, z=0, yaw=0, **k): return F.add(C, location=(x, y, z), turn=math.radians(yaw), **k)
def cam(loc, at, lens=35, ortho=None):
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.location = loc
    c.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens
    if ortho: c.data.type = 'ORTHO'; c.data.ortho_scale = ortho
def sun(x, z, e):
    l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = e; l.data.angle = .03; l.rotation_euler = (math.radians(x), 0, math.radians(z)); sc.collection.objects.link(l)
def lamp(p, e, size=1.5):
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'AREA')); l.data.energy = e; l.data.size = size; l.data.color = (1, .78, .55); l.location = p; sc.collection.objects.link(l)
def world(c, s):
    sc.world.use_nodes = True; b = sc.world.node_tree.nodes['Background']; b.inputs[0].default_value = (*c, 1); b.inputs[1].default_value = s
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.eevee.taa_render_samples = 48
try: sc.eevee.use_raytracing = True
except AttributeError: pass
if shot in ('hero', 'cover'):
    box(-60, 60, -40, 60, -.2, -.02, GRASS); box(-.9, .9, -30, 0, -.1, 0, GROUND); box(-1.3, 1.3, -1.3, 0, 0, .15, GROUND)
    f = box(-6, 6, 0, .3, 0, 6.1, PLASTER, 'front'); s = box(5.7, 6, .3, 8, 0, 6.1, PLASTER, 'side'); box(-6, -5.7, .3, 8, 0, 6.1, PLASTER); box(-6, 6, 7.7, 8, 0, 6.1, PLASTER); box(-5.7, 5.7, .3, 7.7, 2.85, 3.05, WARM); box(-5.7, 5.7, .3, 7.7, -.05, .05, FLOOR)
    me = bpy.data.meshes.new('roof'); a, b, h = 6.5, .6, 2.7; me.from_pydata([(-a, -b, 6), (a, -b, 6), (a, 8 + b, 6), (-a, 8 + b, 6), (-a, 4, 6 + h), (a, 4, 6 + h), (-a, -b, 6.18), (a, -b, 6.18), (a, 8 + b, 6.18), (-a, 8 + b, 6.18), (-a, 4, 6.18 + h), (a, 4, 6.18 + h)], [], [(0, 1, 2, 3), (6, 7, 11, 10), (10, 11, 8, 9), (0, 1, 7, 6), (2, 3, 9, 8), (0, 3, 9, 10, 6), (1, 2, 8, 11, 7)]); r = bpy.data.objects.new('roof', me); sc.collection.objects.link(r); me.materials.append(ROOF)
    put('PANEL', f, (0, 0, 1), leaf=BLUE, width=1.05, height=2.25, casing_width=.11, open=38)
    for x in (-4, 4): put('BARS', f, (x, 0, 1.5), width=1.5, height=1.45, casing=True, casing_width=.1, open=0 if x < 0 else 0)
    for x in (-4, 0, 4): put('BARS', f, (x, 0, 4.55), width=1.3, height=1.3, casing=True, casing_width=.1, inward=False, open=65 if x == 4 else 0)
    put('DOUBLE', s, (6, 2.6, 1), (1, 0, 0), casing_width=.1); put('WINDOW', s, (6, 5.8, 1.4), (1, 0, 0), casing=True, casing_width=.1); put('WINDOW', s, (6, 3, 4.6), (1, 0, 0), casing=True, casing_width=.1); put('WINDOW', s, (6, 6, 4.6), (1, 0, 0), casing=True, casing_width=.1)
    one(-.9, -3.0, 0, 185, kind='WOMAN', outfit='COAT', pose='WALK', color=OR); one(.15, -3.3, 0, 175, kind='CHILD', pose='WALK', color=OR)
    for x in (-3.5, 3.5): lamp((x, 3, 2.6), 60); lamp((x, 3, 5.6), 40)
    sun(52, 40, 4.6); world((.36, .60, .95), .45); cam((5.6, -14.6, 2.0), (.15, 0, 3.55), 30)
    if shot == 'cover': sc.render.resolution_x = 1080; sc.camera.data.lens = 37
elif shot == 'styles':
    w = box(-4.9, 4.9, 0, .3, 0, 5.3, mat('sl', (.045, .115, .135), .7)); box(-60, 60, -30, 40, -.2, 0, mat('p2', (.50, .47, .42)))
    put('PANEL', w, (-4, 0, 1), leaf=OCH); put('PLAIN', w, (-2.35, 0, 1), leaf=WOOD, open=55, inward=False); put('GLAZED', w, (-.7, 0, 1)); put('DOUBLE', w, (1.45, 0, 1)); put('HOLE', w, (3.75, 0, 1), width=1.1)
    put('WINDOW', w, (-3.7, 0, 4.1), open=55, inward=False); put('BARS', w, (-1.45, 0, 4.1), casing=True); put('FIXED', w, (.95, 0, 4.1)); put('WINDOW', w, (3.45, 0, 4.1), leaves=3, width=1.9, leaf=WOOD)
    one(3.75, -.9, 0, -20, color=OR); sun(50, -32, 4.6); world((.7, .8, .95), .45); cam((-3.2, -24, 4.4), (0, 0, 2.62), ortho=11.4)
elif shot == 'inside':
    b = box(-3, 3, 3, 3.25, 0, 2.7, WARM); l = box(-3.2, -3, -3, 3.25, 0, 2.7, PLASTER); box(-3.2, 6, -3, 8, -.1, 0, FLOOR); box(3, 3.15, -3, 3.25, 0, 2.7, WARM); box(-3.2, 3.2, -3, 3.3, 2.7, 2.8, WARM); box(-40, 40, 3.3, 60, -.4, -.15, GRASS)
    put('GLAZED', b, (1.7, 3, 1), casing_width=.09, open=62, cols=2, rows=5); put('BARS', b, (-1.0, 3, 1.5), width=1.8, height=1.35, casing=True, casing_width=.09, flip=True); put('PANEL', l, (-3, 1.0, 1), (1, 0, 0), leaf=WOOD, casing_width=.09)
    one(.2, 1.7, 0, 20, kind='WOMAN', pose='ARMS_CROSSED', color=OR); lamp((0, 0, 2.6), 90, 2.5); sun(50, 160, 5); world((.62, .76, .95), .7); cam((1.6, -2.8, 1.55), (-.35, 3, 1.25), 24)
elif shot == 'icon':
    w = box(-1.05, 1.05, 0, .3, 0, 2.55, mat('i', (.93, .90, .84))); box(-30, 30, -30, 30, -.2, 0, mat('i2', (.80, .84, .86))); d = put('PLAIN', w, (0, 0, 1), leaf=mat('o', OR[:3], .5), width=1.15, height=2.1, inward=False, casing_width=.12, open=48, hinge='LEFT')
    sun(48, -35, 4.2); world((.7, .8, .95), .4); cam((3.2, -8, 4.2), (.02, 0, 1.17), ortho=3.1); sc.render.resolution_x = sc.render.resolution_y = 256
sc.render.filepath = os.path.join(os.path.abspath(out), shot + '.png'); bpy.ops.render.render(write_still=True)
