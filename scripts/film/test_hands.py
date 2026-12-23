"""The hand model on its own: does it still work after a change?
blender -b --factory-startup --python-exit-code 1 --python test_hands.py -- --check     numbers for 3 puppets, both hands, all shapes, 3 bar sizes (about a minute)
blender -b --factory-startup --python test_hands.py -- --sheet                           picture of all shapes from the back, palm and side -> look_hands/sheet.png"""
import os
import sys
import time
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,HERE)
import squirrel as S
import hands as H


def puppet(name):
    # Only construct the part under test, with the same palettes as models.py.
    q = S.Squirrel.__new__(S.Squirrel)
    q.name = name
    q.seed, wool = dict(normal=(1,'red'),fat=(2,'ginger'),old=(5,'grey'))[name]
    q.d = q.w = 1.
    q.F = {k:np.array(v) for k,v in S.FUR[wool].items()}
    q.B = S.SHAPE[name]
    q.root = S.empty(name)
    return q


def surface(f):
    v = np.empty(f.grid.size,'f')
    f.ob.data.vertices.foreach_get('co',v)
    return v.reshape(f.grid.shape)*1000/H.SIZE          # the solver's own millimetres


def tree(g):
    m,n = g.shape[:2]
    fs = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
          for j in range(m-1) for i in range(n)]
    fs.append(tuple(reversed(range(n))))
    return BVHTree.FromPolygons(g.reshape(-1,3).tolist(),fs)


def gap(points,bvh):
    # Signed point to face distance in mm. Skip distant queries.
    best = 100.
    for p in points.tolist():
        near,n,idx,d = bvh.find_nearest(p,100.)
        if near is not None:
            if (Vector(p)-near).dot(n)<0:
                # At a crease the nearest triangle can face away. Confirm
                # inside/outside against the first exit on a generic ray.
                ray = Vector((.752,.253,.417))
                _,normal,hit,_ = bvh.ray_cast(p,ray)
                if hit is not None and normal.dot(ray)>0:
                    d = -d
            best = min(best,d)
    return best


def check():
    errors = []
    stats = {}
    def measure(label,value,lo=-1.5,hi=np.inf):
        v = np.asarray(value)
        low,high = v.min(),v.max()
        a,b = stats.get(label,(np.inf,-np.inf))
        stats[label] = min(a,low),max(b,high)
        if not (lo<=low and high<=hi):
            errors.append(f'{case} {label} {np.round(v,3)}')
    for name in ('normal','fat','old'):
        q = puppet(name)
        for side in 'LR':
            hand = H.Hand(q,side)
            palm = surface(hand.core)
            core = tree(palm)
            for shape in H.SHAPES:
                for r in (.012,.030,.040):
                    case = (name,side,shape,r)
                    hand.set(shape,r=r)
                    measure('bone error',abs(np.linalg.norm(np.diff(hand.joints,axis=1),axis=2)-H.LENGTH),0,1e-5)
                    fingers = list(map(surface,hand.fingers))
                    nails = list(map(surface,hand.claws))
                    parts = [np.vstack([f,c]).reshape(-1,3) for f,c in zip(fingers,nails)]
                    if shape in H.BARS:
                        def radial(p):
                            return np.linalg.norm(p[...,1:]-[-30,-92],axis=-1)-1000*r/H.SIZE
                        measure('bar pad',[radial(f[24:]).min() for f in (fingers[1:] if shape=='trigger' else fingers)],-.05,2.5)
                        # Include edge midpoints to catch chords across the cylinder.
                        measure('bar depth',[radial(np.concatenate([f,(f[1:]+f[:-1])/2,
                                (f+np.roll(f,1,axis=1))/2])).min() for f in fingers+nails],-.6)                        # the palm is soft: a thick bar presses up to 6 mm into it
                        measure('palm on bar',[radial(palm).min()],-6.)
                    # The proximal collar is sewn into the palm. Test all exposed links.
                    measure('palm',[gap(p[(12 if i<4 else 10)*20:],core) for i,p in enumerate(parts)],-6.)
                    trees = list(map(tree,fingers))
                    if shape=='pinch':
                        measure('pinch',[min(gap(parts[i],trees[4]),gap(parts[4],trees[i])) for i in (0,)],0,2)          # thumb and first finger; the others stay open
                    if shape=='paper':
                        measure('paper',[((1 if i<4 else -1)*(p[(p[:,2]<=-55)&(p[:,2]>=-129),1]+30)).min() for i,p in enumerate(parts)],0,2.5)
                    measure('digits',[  # neighbours are soft and press on each other a little
                            min(gap(parts[i],trees[j]),gap(parts[j],trees[i]))
                            for i in range(4) for j in range(i+1,5)],-6.)
            case = (name,side)
            hand.set('spread','pinch',.4)
            expected = [surface(f) for f in hand.fingers]
            hand.set('cup',r=.04)
            hand.set('spread','pinch',.4)
            for f,reference in zip(hand.fingers,expected):
                np.testing.assert_array_equal(surface(f),reference)
            start = time.perf_counter()
            for i in range(100):
                hand.set(H.SHAPES[i%10],'rest',i/100)
            measure('ms/set',(time.perf_counter()-start)*10,0,15)
            for shape in ('grip','hook','cup','flat','paper'):
                for mix in (.2,.4,.6,.8):
                    case = (name,side,shape,'pinch',mix)
                    hand.set(shape,'pinch',mix)
                    thumb = tree(surface(hand.fingers[4]))
                    measure('closing clearance',[gap(surface(f).reshape(-1,3),thumb)
                                                 for f in hand.fingers[:2]])
            case = (name,side)
            print(case,{k:tuple(round(float(x),6) for x in v) for k,v in stats.items()},flush=True)
            if errors:
                break
        if errors:
            break
    if errors:
        raise AssertionError('\n'+'\n'.join(errors))


bpy.ops.wm.read_factory_settings(use_empty=True)

def sheet():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type=='METAL'
    gpu = any(device.use for device in prefs.devices)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = 8
    scene.cycles.use_denoising = True
    scene.world = bpy.data.worlds.new('warm grey')
    scene.world.color = (.34,.30,.26)
    bpy.ops.object.camera_add(location=(0,-4,0),rotation=(np.pi/2,0,0))
    cam = scene.camera = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 10*.405
    scene.render.resolution_x,scene.render.resolution_y = 1350,4500
    scene.render.resolution_percentage = 100
    for x,z,power in [(-1.7,2.4,230),(1.7,-1,100)]:
        bpy.ops.object.light_add(type='AREA',location=(x,-2,z))
        lamp = bpy.context.object
        lamp.rotation_euler = (-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.data.energy, lamp.data.size = power,3
    q = puppet('normal')
    bar = S.mat_simple('brass',(.32,.20,.07),.38,.42)
    paper = S.mat_simple('linen',(.73,.59,.32))
    ink = S.mat_simple('ink',(.025,.018,.015))
    for j,shape in enumerate(H.SHAPES):
        q.name = shape
        hand = H.Hand(q,'L')
        radius = dict(grip=.030,hook=.012,cup=.040).get(shape,.03)
        hand.set(shape,r=radius)
        if shape in H.BARS or shape=='paper':
            if shape=='paper':
                bpy.ops.mesh.primitive_cube_add(size=2)
                ob = bpy.context.object
                ob.scale = (.112,.0004,.037)
                ob.data.materials.append(paper)
            else:
                bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=radius,depth=.25,rotation=(0,np.pi/2,0))
                ob = bpy.context.object
                ob.data.materials.append(bar)
            ob.parent = hand.ob
            ob.location = hand.touch(shape,radius)
        z = (4.5-j)*.405
        for i,angle in enumerate([0,np.pi,np.pi/2]):
            root = S.empty(shape+str(i))
            for obj in hand.ob.children_recursive:
                clone = obj.copy()
                scene.collection.objects.link(clone)
                clone.parent = root
            root.location = ((i-1)*.405,0,z+.016)
            root.rotation_euler.z = angle
        for obj in hand.ob.children_recursive:
            obj.hide_render = True
        bpy.ops.object.text_add(location=(-.59,-.2,z+.139),rotation=(np.pi/2,0,0))
        label = bpy.context.object.data
        label.body = shape
        label.size = .031
        label.materials.append(ink)
    scene.render.filepath = os.path.join(HERE,'look_hands','sheet.png')
    if gpu:
        bpy.ops.render.render(write_still=True)
    else:
        preview(scene)


def preview(scene):
    """Headless fallback for hosts without a Metal context. Ray cast the
    same orthographic sheet through the evaluated Blender scene."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    w,h = scene.render.resolution_x,scene.render.resolution_y
    scale = h/scene.camera.data.ortho_scale
    rgb = np.full((h,w,4),[.46,.42,.365,1.],dtype='f')
    depth = np.ones((h,w),'f')
    hair = []
    light = Vector((-.5,-.75,.55)).normalized()
    for obj in scene.objects:
        if obj.hide_render:
            continue
        mat = np.array(obj.matrix_world)
        if obj.type=='CURVES':
            hc = obj.data
            v = np.empty(len(hc.position_data)*3,'f')
            hc.position_data.foreach_get('vector',v)
            count = len(hc.curves)
            path = (v.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]).reshape(count,-1,3)
            attr = hc.attributes['fcol']
            cols = np.empty(len(attr.data)*4,'f')
            attr.data.foreach_get('color',cols)
            hair.append((path,cols.reshape(count,-1,4)[...,:3]))
            continue
        if obj.type not in ('MESH','FONT'):
            continue
        ob = obj.evaluated_get(deps)
        me = ob.to_mesh()
        v = np.array([tuple(ob.matrix_world@p.co) for p in me.vertices])
        faces = [tuple(f.vertices) for f in me.polygons]
        bvh = BVHTree.FromPolygons(v.tolist(),faces)
        attr = me.attributes.get('fcol')
        if attr:
            c = np.empty(len(v)*4,'f')
            attr.data.foreach_get('color',c)
            cols = c.reshape(-1,4)[np.array(faces),:3].mean(axis=1)
        else:
            cols = [dict(brass=(.38,.24,.095),linen=(.8,.68,.4)).get(
                    me.materials[0].name,(.035,.017,.012))]*len(faces)
        xx,zz = (v[:,[0,2]]*scale+[w/2,h/2]).T
        for j in range(max(0,int(zz.min())),min(h,int(zz.max()+1))):
            z = (j+.5-h/2)/scale
            for i in range(max(0,int(xx.min())),min(w,int(xx.max()+1))):
                p,n,k,_ = bvh.ray_cast(((i+.5-w/2)/scale,-1,z),(0,1,0))
                if k is not None and p.y<depth[j,i]:
                    depth[j,i] = p.y
                    rgb[j,i,:3] = np.multiply(cols[k],.40+1.05*max(0,n.dot(light)))
        ob.to_mesh_clear()
    for path,cols in hair:
        # Sample each wool segment at subpixel intervals.
        t = np.linspace(0,1,12,endpoint=False)[None,None,:,None]
        pts = (path[:,:-1,None]+t*np.diff(path,axis=1)[:,:,None]).reshape(-1,3)
        colors = np.broadcast_to(cols[:,-(path.shape[1]-1):,None],(len(path),path.shape[1]-1,12,3)).reshape(-1,3)
        i,j = (pts[:,[0,2]]*scale+[w/2,h/2]).astype(int).T
        ok = (j>=0)&(j<h)&(i>=0)&(i<w)
        i,j,y = i[ok],j[ok],pts[ok,1]
        show = y<=depth[j,i]+.0002
        i,j = i[show],j[show]
        rgb[j,i,:3] = rgb[j,i,:3]*.45+colors[ok][show]*.62
    im = bpy.data.images.new('proof',w,h)
    im.pixels.foreach_set(rgb.ravel())
    im.filepath_raw = scene.render.filepath
    im.file_format = 'PNG'
    im.save()


if '--sheet' not in sys.argv:
    check()
if '--check' not in sys.argv:
    sheet()
