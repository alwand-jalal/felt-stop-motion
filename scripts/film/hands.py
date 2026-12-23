"""Wire and wool forepaws. Solver coordinates are millimetres, positive depth
towards the fingertips. Reflect only at the mesh boundary for the right paw.
"""
import numpy as np
import squirrel as S

SHAPES = ('rest', 'hang', 'grip', 'hook', 'pinch', 'cup', 'point', 'flat', 'spread', 'paper')
BARS = ('grip', 'hook', 'cup', 'trigger')      # trigger: a grip whose first finger lies straight along the rifle, never inside the guard
SIZE = 1.22                                    # big soft paws, like the ones in the reel
AXIS = np.array([-30., 92.])
ROOT = np.array([[-39,12,72],[-13,14,78],[13,14,77],[38,12,70],
                 [-33,-12,44]],float)
LENGTH = np.array([[31,24,19],[33,26,21],[32,25,20],[29,22,18],
                   [30,28,30]],float)
# Abduction, absolute flexions and opposing pad centre in solver space.
POSE = {
    'rest': ([-2,-.5,1,3], [[16,44,63],[19,49,71],[22,55,78],[26,61,86]], [-58,-44,89]),
    'hang': ([-2,0,1,3], [[10,26,43],[12,31,50],[15,36,57],[20,43,65]], [-57,-34,101]),
    'flat': ([-1,0,.4,1], [[11,24,32],[12,23,30],[13,23,31],[16,26,34]], [-65,-13,106]),
    'spread': ([-21,-6,8,23], [[-6,4,16],[-10,-2,8],[-7,5,17],[1,12,29]], [-99,-36,67]),
    'point': ([-4,0,2,5], [[0,5,13],[43,108,161],[47,114,168],[51,119,172]], [-51,-63,68]),
    'pinch': ([0,9,8,8], [[54,90,135],[42,111,163],[46,117,168],[49,120,169]], [-17,-67.2,81]),
    'twirl': ([0,9,8,8], [[54,90,135],[40,104,157],[42,108,161],[44,112,166]], [-17,-67.2,81]),
    'paper': ([-1,0,1,2], [[55,10,3],[53,9,1],[54,10,2],[61,11,3]], [-27,-43,109]),
}


def thumb(target):
    """Equal end links give a closed form elbow solution around the thenar pad."""
    v = np.array(target) - ROOT[4]
    u = S.nrm(v)
    pole = np.array([-.85,-1.,-.35])
    out = S.nrm(pole - u * (pole @ u))
    c = np.clip((np.linalg.norm(v)-LENGTH[4,1])/(2*LENGTH[4,0]), 0, 1)
    h = np.sqrt(1-c*c)*out
    return np.array([u*c+h, u, u*c-h])


def angles(shape, r):
    if shape == 'trigger':
        a, flex, t = angles('grip', r)
        a[0], flex[0] = np.radians(-22), np.radians([20, 46, 66])
        return a, flex, t
    if shape in BARS:
        # Fit successive links to the cylinder. Offset each joint by the
        # sagitta of its pad so the skin only needs local compression.
        loose = dict(grip=0, hook=6, cup=3)[shape]
        a = np.radians([-2,0,1,3])
        delta = ROOT[:4,1:]-AXIS
        rho = np.linalg.norm(delta,axis=1)
        theta = np.arctan2(delta[:,1],delta[:,0])
        bend = []
        for j, pad in enumerate((12.2,11.1,9.1)):
            reach = LENGTH[:4,j]*np.cos(a)
            dst = np.hypot(r+pad+loose*(1-j/2),reach*.42)
            step = np.arccos(np.clip((rho*rho+dst*dst-reach*reach)/(2*rho*dst),-1,1))
            bend.append(theta + np.arctan2(rho-dst*np.cos(step), dst*np.sin(step)))
            theta, rho = theta+step, dst
        flex = np.array(bend).T
        # Approach from the heel side, beside the index.
        t = np.radians(np.clip(226-1.62*r,156,203))
        end = [-62, -30+(r+12)*np.cos(t), 92-(r+12)*np.sin(t)]
    else:
        fan, bend, end = POSE[shape]
        a, flex = np.radians(fan), np.radians(bend)
        if shape in ('pinch','twirl'):
            # Match the index to the opposite side of the contact point.
            l,m,n = LENGTH[0]
            a[0] = np.arcsin(14/LENGTH[0].sum())
            v = (np.array([-46,85])-ROOT[0,1:])/np.cos(a[0])
            v -= l*np.array([-np.sin(flex[0,0]),np.cos(flex[0,0])])
            b = np.arccos(np.clip((v@v-m*m-n*n)/(2*m*n),-1,1))
            flex[0,1] = np.arctan2(-v[0],v[1])-np.arctan2(n*np.sin(b),m+n*np.cos(b))
            flex[0,2] = flex[0,1]+b
    return a, flex, thumb(end)


def outside(p, radius):
    d = p[...,1:]-AXIS
    p[...,1:] += d * np.maximum(0, radius/np.linalg.norm(d, axis=-1, keepdims=True)-1)


def seat(pad, radius, weight):
    """Seat one distal patch flush. Its neighbours share a tangent plane,
    keeping the adjacent triangular faces outside the round prop."""
    d = pad[24:,...,1:]-AXIS
    row,col = np.unravel_index(np.linalg.norm(d,axis=-1).argmin(),d.shape[:2])
    normal = S.nrm(d[row,col])
    rows = slice(max(0,row-1),row+2)
    cols = np.arange(col-1,col+2)%d.shape[1]
    patch = d[rows,cols]
    patch += np.maximum(0,radius-patch@normal)[...,None]*normal
    d[rows,cols] += weight*(patch-d[rows,cols])
    d[row,col] += weight*(radius*normal-d[row,col])
    pad[24:,...,1:] = d+AXIS


def colour(loft, rgb):
    c = np.ones((*rgb.shape[:-1],4), 'f')
    c[...,:3] = rgb
    loft.ob.data.attributes.new('fcol','FLOAT_COLOR','POINT').data.foreach_set('color',c.ravel())


class Hand:
    @staticmethod
    def touch(shape='rest', r=.030):
        return S.V(-.02075,-.057,-.083) if shape in ('pinch','twirl') else S.V(0,-.030,-.092)

    def contact(self, shape='rest', other=None, mix=0., r=.030, **_):
        """Where this hand touches: the held thing's middle, or the pads of an open palm."""
        def one(s):
            if s in ('rest','flat','hang','spread'):
                return S.V(0,-.026,-.062)
            return Hand.touch(s,r)*np.array([self.sign,1,1])
        return SIZE*(one(shape) if not other else one(shape)*(1-mix)+one(other)*mix)

    def __init__(self, q, side):
        self.sign = s = -1 if side=='L' else 1            # a left hand: palm to you, fingers down, thumb on your right
        self.scale = np.array([s,1,-1])*.001*SIZE
        nm = q.name+'_hand'+side
        self.ob = S.empty(nm,q.root)
        seed = q.seed+40+s
        F = dict(q.F)
        grey = float(np.ptp(F['top'])/max(F['top']))               # red ones get dark russet paws, the old one keeps grey
        F['top'] = F['top']*.86 + np.array([.0,.012,.003])*grey
        F['dark'] = F['dark']*1.05
        self.core = core = S.Loft(nm+'_c',64,86,S.mat_skin(),self.ob,0,subd=0)
        # A flattened knuckle section gradually rolls into a round forearm.
        d = np.linspace(-48,94,87)[:,None]
        a = -s*np.arange(64)*np.pi/32
        def profile(values):
            return np.interp(d,[-48,-32,-16,0,18,36,54,68,78,87,94],values)
        power = profile([1,1,1,1,.96,.91,.83,.78,.8,.92,1])
        def oval(v):
            return np.sign(v)*abs(v)**power
        x = oval(np.cos(a))*profile([34,34,33,32,32,37,52,56,52,39,0])
        y = oval(np.sin(a))*profile([33,33,32,30,28,27,25,22,19,13,0])
        pads = sum(np.exp(-((x-u)/w)**2-((d-v)/h)**2)
                   for u,v,w,h in [(-16,28,14,16),(15,32,13,15)]+[(u,61,9,10) for u in ROOT[:4,0]])
        pads *= np.maximum(0,-np.sin(a))**2
        y += profile([0,0,0,0,1,4,8,11,13,14,14])-pads*5.5
        g = np.stack(np.broadcast_arrays(x,y,d),-1)
        g += .43*S.wob(g.reshape(-1,3),seed,.095).reshape(*x.shape,1)
        # Keep the heel and back rigid. Only the short-fleece palm facing
        # the object yields, with a rounded transition into the knuckles.
        self.base = g
        self.last_fit = None
        core.set(g*self.scale)
        def col(p):
            k = S.smooth(.015,-.08,p[:,2,None])
            return (F['side']*.80*(1-k)+(F['side']*.45+F['top']*.35)*k+F['gold']*.11)*(1+.18*S.wob(p,9,70,2)[:,None])
        colour(core,col(core.grid.reshape(-1,3)).reshape(g.shape)+pads[...,None]*F['pink']*.28)
        q.coat(core.ob,17000,col,seed,lambda p:.0040+.0150*S.smooth(-.055,.030,p[:,2]),
               lambda p:np.tile([0,.08,-1.],(len(p),1)),lift=.30,
               mask=lambda p:S.smooth(-.012,.015,p[:,1])+S.smooth(-.05,0,p[:,2]))
        self.fingers, self.claws = [], []
        nail = S.mat_simple(nm+'_horn',(.038,.016,.009),.48)
        self.u = u = np.linspace(0,3,37)
        self.rad = np.interp(u,[0,.24,.76,1,1.4,1.8,2,2.45,2.85,3],
                             [15,14.6,13.2,13.4,12.3,11.6,11.8,10.8,10.2,9.6])
        self.rad = np.vstack([self.rad*k for k in (.97,1,.99,.93,1.26)])
        self.cap = np.linspace(0,np.pi/2,6)[1:]
        phi = -s*np.arange(20)*np.pi/10
        self.cos, self.sin = np.cos(phi)[:,None],np.sin(phi)[:,None]
        rng = np.random.default_rng(seed)
        self.noise = rng.normal(0,.13,(5,42,20,1))
        for i in range(5):
            f = S.Loft(nm+f'_f{i}',20,41,S.mat_skin(),self.ob,0,subd=0)
            self.fingers.append(f)
            self.claws.append(S.Loft(nm+f'_n{i}',20,8,nail,self.ob,0,subd=0))
            k = S.smooth(0,40,np.arange(42))[:,None,None]
            rgb = F['gold']*.08+(F['side']*.45+F['top']*.35)*(1-k)+(F['top']*.62+F['dark']*.30)*k      # russet, darker towards the claws
            gap = 1-(.43*np.abs(self.cos)**2 if i<4 else .20*np.abs(self.cos)**2.5)                    # shadow where two fingers meet
            colour(f,(rgb + F['pink']*.21*k**4*np.maximum(0,-self.sin)**2)*gap)
            f.fuzz(max(1,int(1500*q.d)),tuple(F['side']*.55+F['top']*.38+F['gold']*.10),seed+9+i,.0038)
            if not f.fz:
                continue
            hc,ii,jj,uv,v,w,L = f.fz
            ii[:] = rng.integers(1,10,len(ii)) if s<0 else rng.integers(11,20,len(ii))
            jj[:] = (rng.random(len(ii))**1.6*35).astype(int)
            L *= 1.65-jj/30
        self.set()

    def set(self, shape='rest', other=None, mix=0., r=.030, wiggle=(0,0,0,0,0)):
        r *= 1000/SIZE
        a,b,t = angles(shape,r)
        if other and mix:
            a,b,t = [x+(y-x)*mix for x,y in zip((a,b,t),angles(other,r))]
        def weight(poses):
            return float(shape in poses) if not other else (1-mix)*(shape in poses)+mix*(other in poses)
        bar = weight(BARS)
        pinch = weight(('pinch','twirl'))
        paper = weight(('paper',))
        fit = (bar,r) if bar else (0,0)
        if fit != self.last_fit:
            g = self.base.copy()
            if bar:
                depth = g[...,2]-AXIS[1]
                limit = AXIS[0]+np.sqrt(np.maximum(0,(r+.8)**2-depth**2))
                g[...,1] += bar*S.smooth(-12,0,r+.8-abs(depth))*np.logaddexp(0,(limit-g[...,1])/2)*2
            self.core.set(g*self.scale)
            self.last_fit = fit
        # Let the thumb clear the curled index on its way across the palm.
        t[:,1] -= 1.8*pinch*(1-pinch)
        w = np.clip(wiggle,-.12,.12)
        b += w[:4,None]*np.array([.2,.65,1])
        dirs = np.empty((5,3,3))
        dirs[:4, :,0] = np.sin(a[:,None])
        dirs[:4, :,1] = -np.cos(a[:,None])*np.sin(b)
        dirs[:4, :,2] = np.cos(a[:,None])*np.cos(b)
        t[:,0] += w[4]
        dirs[4] = S.nrm(t)
        self.joints = J = np.concatenate([ROOT[:,None],ROOT[:,None]+np.cumsum(dirs*LENGTH[...,None],1)],1)
        # Cubic Hermite skin around a three-link armature.
        tang = np.gradient(J,axis=1)
        j = np.minimum(2,self.u.astype(int))
        h = (self.u-j)[None,:,None]
        p = J[:,j]+(J[:,j+1]-J[:,j])*h*h*(3-2*h)+h*(1-h)*((1-h)*tang[:,j]-h*tang[:,j+1])
        if bar:
            outside(p,(r+self.rad[...,None]-.85)*bar)
        if paper:
            p[:4,:,1] = np.maximum(p[:4,:,1],-29.6+self.rad[:4]-130*(1-paper))
        z = S.nrm(np.gradient(p,axis=1))
        y = S.nrm(np.cross(z,[1,0,0]))
        x = np.cross(y,z)
        end = p[:,-1:]
        tip = self.rad[:,-1:,None]
        p = np.concatenate([p,end+z[:,-1:]*tip*np.sin(self.cap)[None,:,None]],1)
        rad = np.concatenate([self.rad,self.rad[:,-1:]*np.cos(self.cap)],1)
        idx = np.minimum(36,np.arange(42))
        # Bury the open collars inside the felt and taper the hidden thumb seam.
        collar = S.smooth(.43,0,self.u[:6])
        p[:4,:6,2] -= 5*collar
        p[4,:6] += collar[:,None]*[12,9,-3]
        rad[4,:6] *= 1-.88*collar**3
        frame = x[:,idx,None]*self.cos+y[:,idx,None]*self.sin
        skin = p[:,:,None]+frame*(rad[...,None,None]+self.noise*(rad[...,None,None]/10))
        h = np.linspace(0,1,9)[None,:,None]
        X,Y,Z = x[:,-1:],y[:,-1:],z[:,-1:]
        lift = pinch*np.array([1,0,0,0,1])[:,None,None]
        path = end+Z*(6+(4.2-2*lift)*h)+Y*(6+2*lift-(4-4*lift)*h*h)
        claw = path[:,:,None]+(X[:,:,None]*self.cos+S.nrm(Y+Z*h)[:,:,None]*self.sin)*(2.7*(1-h**1.5))[...,None]
        if pinch:
            # Keep horn on its own side of the pad-to-pad contact plane.
            axis = S.nrm(end[4,0]-end[0,0])
            seam = end[0,0]+axis*9.6
            for i,sign in ((0,-1),(4,1)):
                distance = sign*((claw[i]-seam)@axis)
                claw[i] += sign*np.maximum(0,1-distance-90*(1-pinch))[...,None]*axis
        if paper:
            # The edge enters the web at depth 55 mm.
            for surface in (skin,claw):
                surface[:4,...,1] = np.maximum(surface[:4,...,1],-29.45-130*(1-paper))
                front = surface[4,...,1]
                front[:] = np.minimum(front,-30.55+130*(1-paper)+np.maximum(0,55-surface[4,...,2])*2)
        if bar:
            outside(skin,(r+.24)*bar)
            outside(claw,(r+.28)*bar)
            for i,pad in enumerate(skin):
                closed = weight(('grip',)) if i==0 else weight(('grip','trigger'))
                if closed:
                    seat(pad,r+.002,S.smooth(.88,1,closed))
        for i,f in enumerate(self.fingers):
            f.set(skin[i]*self.scale)
            self.claws[i].set(claw[i]*self.scale)
