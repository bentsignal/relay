# Relay's icon, "Switchback" (design 1; 2 to 6 are the ones it was picked from). Blender 5.2, Cycles:
# blender -b --factory-startup -P relay.py -- 1024 256 1        renders/source1.png, the icon
# blender -b --factory-startup -P relay.py -- 256 128 1 tray    renders/tiny1.png, drawn bolder for small sizes
# python icons.py                                               the files Relay is built with, from those two
import bpy, math, sys, os
from math import sin, cos, pi, sqrt, atan2, radians
from mathutils import Vector
b=bpy
root=os.path.dirname(os.path.abspath(__file__))
args=sys.argv[sys.argv.index('--')+1:]
tiny=args[-1]=='tray'
if tiny:args.pop()
size,samples=map(int,args[:2])
def xyz(x,y,z):return (x,y,z)
def vec(a):return Vector(a)
def color(c):
    if type(c)!=str:return c
    return tuple(((int(c[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
def mat(name,c,metal=0,rough=.36,coat=.0,grain=0,glow=0):
    m=b.data.materials.new(name)
    
    t=m.node_tree; n=t.nodes; l=t.links.new
    p=n.get('Principled BSDF')
    for k,v in {'Base Color':color(c),'Metallic':metal,'Roughness':rough,'Coat Weight':coat,'Coat Roughness':.21,'Emission Strength':glow,'Emission Color':color(c)}.items():p.inputs[k].default_value=v
    if grain:
        tex=n.new('ShaderNodeTexCoord')
        ns=n.new('ShaderNodeTexNoise');ns.inputs['Scale'].default_value=125 if grain>0 else 1
        ns.inputs['Detail'].default_value=2
        vc=n.new('ShaderNodeVectorMath');vc.operation='MULTIPLY';vc.inputs[1].default_value=(1,1,1) if grain>0 else (3,360,20)
        l(tex.outputs['Object'],vc.inputs[0]); l(vc.outputs[0],ns.inputs['Vector'])
        bump=n.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.005;bump.inputs['Strength'].default_value=abs(grain)
        l(ns.outputs[0],bump.inputs['Height']);l(bump.outputs[0],p.inputs['Normal'])
        ramp=n.new('ShaderNodeMapRange');ramp.inputs[3].default_value=rough-.10;ramp.inputs[4].default_value=rough+.10
        l(ns.outputs[0],ramp.inputs[0]);l(ramp.outputs[0],p.inputs['Roughness'])
    return m
def mesh(name,verts,faces,m,loc=(0,0,0),sm=True):
    g=b.data.meshes.new(name)
    g.from_pydata(verts,[],faces);g.update()
    o=b.data.objects.new(name,g);b.context.collection.objects.link(o)
    o.location=loc;g.materials.append(m)
    if sm:g.polygons.foreach_set('use_smooth',[True]*len(faces))
    return o
def bevel(o,r):
    if r>0:
        a=o.modifiers.new('Rolled edge','BEVEL'); a.width=r; a.segments=6;a.harden_normals=True
    a=o.modifiers.new('Normals','WEIGHTED_NORMAL');a.keep_sharp=True
    return o
def roundrect(w,h,r,n=20,soft=1):
    pts=[]
    for i in range(4):
        a,b=[(1,1),(-1,1),(-1,-1),(1,-1)][i]
        for j in range(n+1):
            ang=pi*(i+j/n)*.5
            u,v=cos(ang),sin(ang)
            pts.append((a*(w/2-r)+math.copysign(abs(u)**soft,u)*r,b*(h/2-r)+math.copysign(abs(v)**soft,v)*r))
    return pts
def extrusion(points,depth,m,loc,lip=0,name='Cast'):
    n=len(points)
    v=[(x,y,z) for z in (-depth/2,depth/2) for x,y in points]
    f=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    f.extend([tuple(reversed(range(n))),tuple(range(n,n*2))])
    return bevel(mesh(name,v,f,m,loc),lip)
def slab(x,y,z,w,h,d,r,m,lip=0,soft=1,ang=0):
    o=extrusion(roundrect(w,h,min(w*.4999,h*.4999,r),24,soft),d,m,(x,y,z),lip)
    o.rotation_euler.z=ang
    return o
def loft(name,profiles,m,loc=(0,0,0),closed=True):
    n=len(profiles[0]); nn=len(profiles)
    f=[]
    for j in range(nn if closed else nn-1):
        a=j*n;d=((j+1)%nn)*n
        for i in range(n):f.append((a+i,a+(i+1)%n,d+(i+1)%n,d+i))
    return mesh(name,sum(profiles,[]),f,m,loc)
def lathe(x,y,profile,m,n=96,name='Turned'):
    return loft(name,[[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for i in range(n)] for r,z in profile],m,(x,y,0))
def ring(x,y,z,r,inner,h,m,lip=.01,n=96):
    lip=min(lip,(r-inner)*.49,.49*h)
    p=[]
    for j,(u,v) in enumerate([(r-lip,-h/2+lip),(r-lip,h/2-lip),(inner+lip,h/2-lip),(inner+lip,-h/2+lip)]):
        for k in range(6):
            t=pi*.5*(j-1+k/5)
            p.append((u+lip*cos(t),z+v+lip*sin(t)))
    return lathe(x,y,p,m,n)
def cyl(x,y,z,r,d,m,lip=0,n=96):
    return extrusion([(r*cos(i*2*pi/n),r*sin(i*2*pi/n)) for i in range(n)],d,m,(x,y,z),lip,'Cylinder')
def rim(x,y,z,w,h,r,th,d,m,lip=.01,soft=.8):
    p=[]
    t=min(lip,th*.49,d*.49)
    for j,(u,v) in enumerate([(t,-d/2+t),(t,d/2-t),(th-t,d/2-t),(th-t,-d/2+t)]):
        for k in range(6):
            a=pi*.5*(j-1+k/5);dd=u-t*cos(a)
            p.append([(xx,yy,v+t*sin(a)) for xx,yy in roundrect(w-2*dd,h-2*dd,r-dd,24,soft)])
    return loft('Bezel',p,m,(x,y,z))
def ball(x,y,z,r,m):
    b.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=r,location=(x,y,z))
    o=b.context.object;o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
    return o
def tube(pts,r,m,ends=False):
    data=b.data.curves.new('Cable','CURVE');data.dimensions='3D';data.resolution_u=32;data.bevel_depth=r;data.bevel_resolution=8;data.use_fill_caps=True
    s=data.splines.new('POLY');s.points.add(len(pts)-1)
    for a,pt in zip(s.points,pts):a.co=(*pt,1)
    o=b.data.objects.new('Cable',data);b.context.collection.objects.link(o);o.data.materials.append(m)
    if ends:
        for pt in [pts[0],pts[-1]]:ball(*pt,r,m)
    return o
def path(*pts,steps=48):
    res=[]
    for i in range(0,len(pts)-1,3):
        a,b,c,d=map(vec,pts[i:i+4])
        for k in range(steps):
            t=k/steps;u=1-t;res.append(a*u**3+3*b*t*u**2+3*c*t*t*u+d*t**3)
    return res+[vec(pts[-1])]
def align(o,a,axis):
    o.location=vec(a);o.rotation_mode='QUATERNION';o.rotation_quaternion=vec(axis).to_track_quat('Z','Y');return o
def onaxis(origin,axis,dist,r,h,m,lip=.01,n=96):
    return align(cyl(0,0,0,r,h,m,lip,n),vec(origin)+vec(axis)*dist,axis)
def area(pos,power,w,h,tint,target=(0,0,0)):
    a=b.data.lights.new('Strip','AREA');a.energy=power;a.shape='RECTANGLE';a.size=w;a.size_y=h;a.color=tint
    o=b.data.objects.new('Strip',a);b.context.collection.objects.link(o);align(o,pos,vec(pos)-vec(target))
def studio(tilt=10,scale=4.8):
    global sc,black,dark,gun,alu,silver,chrome,gold,white,rubber,orange,ink,led,steel
    b.ops.wm.read_factory_settings(use_empty=True)
    sc=b.context.scene;sc.render.engine='CYCLES'
    pref=b.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.refresh_devices()
    for dev in pref.devices:dev.use=dev.type=='OPTIX'
    sc.cycles.device='GPU';sc.cycles.samples=samples;sc.cycles.use_denoising=True;sc.cycles.denoiser='OPTIX'
    sc.cycles.max_bounces=6;sc.cycles.adaptive_threshold=.015 if samples>=128 else .055
    sc.cycles.sample_clamp_indirect=4
    sc.render.resolution_x=size;sc.render.resolution_y=size;sc.render.resolution_percentage=100
    sc.render.film_transparent=True;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - High Contrast'
    sc.world=b.data.worlds.new('World')
    sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.32,.35,.4,1)
    b.ops.object.camera_add(location=(0,-12*sin(radians(tilt)),12*cos(radians(tilt))),rotation=(radians(tilt),0,0))
    sc.camera=b.context.object;sc.camera.data.type='ORTHO';sc.camera.data.ortho_scale=scale*(.926 if tiny else 1)
    area((-3.7,4.4,6.5),500,5,3,(1,.936,.84))
    area((4.8,1,3),235,1.25,6,(.78,.88,1))
    area((-5,-2,2),200,1.7,3,(.86,.94,1))
    area((0,4.6,1),395,5,.65,(1,.95,.86))
    area((2,-5,3),80,4,1,(1,.85,.68))
    black=mat('Recess','090a0b',.05,.53)
    ink=mat('Pitch','020304',0,.85)
    dark=mat('Anthracite','22242a',.56,.34,.08,.09)
    gun=mat('Gunmetal','2d3439',.69,.36,.09,-.105)
    steel=mat('Dark nickel','666966',.92,.24)
    alu=mat('Bead blasted','b3b5b6',.86,.32,0,.12)
    silver=mat('Silver','e4ded2',.93,.23)
    chrome=mat('Nickel','dbdcde',1,.145)
    gold=mat('Brass','d89a46',.89,.235)
    white=mat('Ivory','fff4de',.04,.28,.23,.055)
    rubber=mat('Rubber','18191b',0,.52,0,.13)
    orange=mat('Tangerine','f24900',0,.345,.18,.08)
    led=mat('Light','ff7405',0,.26,.15,0,3)
def tile(m,frame= None):
    slab(0,0,-.18,4,4,.46,1.12,frame or dark,.126,.77)
    slab(0,0,.028,3.968,3.968,.135,1.10,black,.055,.77)
    slab(0,0,.112,3.94,3.94,.195,1.08,m,.082,.77)
def jack(x,y,plug=False,rr=1):
    def R(z,r,i,h,m,lip=.01):ring(x,y,z,r*rr,i*rr,h,m,lip)
    cyl(x,y,.225,.483*rr,.075,black,.028)
    R(.252,.47,.32,.08,steel,.026)
    R(.276,.448,.35,.06,black,.014)
    R(.313,.403,.276,.115,alu,.019)
    R(.369,.365,.294,.055,chrome,.02)
    R(.324,.294,.241,.106,rubber,.014)
    R(.33,.247,.211,.08,silver,.013)
    R(.288,.215,.193,.076,steel,.008)
    cyl(x,y,.264,.201*rr,.01,ink)
def elbow(x,y,side,cord):
    jack(x,y,True)
    cyl(x,y,.437,.32,.155,chrome,.028)
    cyl(x,y,.525,.337,.135,rubber,.035)
    cyl(x,y,.587,.342,.054,cord,.012)
    cyl(x,y,.74,.352,.288,dark,.074)
    cyl(x,y,.871,.282,.052,black,.02)
    cyl(x,y,.895,.253,.055,cord,.025)
    a=(x,y,.734);axis=(0,side,0)
    onaxis(a,axis,.381,.226,.34,rubber,.047)
    for k in range(4):onaxis(a,axis,.514+.054*k,.218-.005*k,.047,rubber,.009)
    onaxis(a,axis,.46,.229,.052,steel,.009)
    for k in (-1,0,1):slab(x+k*.084,y,.923,.026,.208-abs(k)*.067,.008,.012,black,.003)
def patch():
    studio(11)
    tile(gun,steel)
    rim(0,0,.209,3.75,3.75,1.015,.018,.009,black,.004,.77)
    x=1.035;y=1.116
    for s in [1,-1]:
        elbow(-s*x,s*y,-s,orange)
        jack(s*1.165,s*1.19,False,.97)
    tube(path((-x,.615,.734),(-x,-1.116,.734),(-.59,-.39,.906),(0,0,.906),(.59,.39,.906),(x,.91,.734),(x,-.615,.734)),.245 if tiny else .186,orange)




def classic():
    studio(13)
    enamel=mat('Parchment','f7e3b8',.13,.29,.28,.07)
    red=mat('Vermilion','cb1e04',0,.32,.21,.08)
    brown=mat('Bronze','6e4932',.85,.285)
    tile(enamel,brown)
    rim(0,0,.204,3.826,3.826,1.06,.029,.023,brown,.011,.77)
    for y in (-1.116,1.116):
        for x in (-1.14,0,1.14):
            ring(x,y,.213,.445,.379,.049,brown,.019)
    for s in [1,-1]:
        x=s*1.14;y=1.116
        jack(x,-y,False,.84)
        jack(x,y,True,.9)
        cyl(x,y,.426,.303,.139,gold,.027)
        cyl(x,y,.54,.315,.13,rubber,.038)
        cyl(x,y,.76,.327,.365,red,.075)
        cyl(x,y,.944,.218,.022,brown,.008)
        cyl(x,y,.965,.186,.042,gold,.02)
        slab(x,y,.986,.233,.047,.013,.021,brown,.004,ang=s*.63)
        org=(x,y,.752);a=(0,-1,0)
        onaxis(org,a,.325,.235,.301,red,.052)
        onaxis(org,a,.479,.218,.105,brown,.015)
        for k in range(3):onaxis(org,a,.439+.043*k,.22,.031,gold,.007)
    for s in [1,-1]:jack(0,s*1.116,False,.84)
    tube(path((-1.14,.687,.752),(-1.14,-.19,.77),(-.67,-.518,.785),(0,-.518,.785),(.67,-.518,.785),(1.14,-.19,.77),(1.14,.687,.752)),.24 if tiny else .199,red)
def bloom():
    t=b.data.node_groups.new("Halation","CompositorNodeTree")
    sc.compositing_node_group=t
    t.interface.new_socket(name="Image",in_out="OUTPUT",socket_type="NodeSocketColor")
    rl=t.nodes.new("CompositorNodeRLayers")
    g=t.nodes.new("CompositorNodeGlare")
    for k,v in {"Type":"Fog Glow","Quality":"High","Threshold":.74,"Strength":1.7,"Size":.8,"Tint":(1,.295,.08,1)}.items():
        g.inputs[k].default_value=v
    out=t.nodes.new("NodeGroupOutput")
    t.links.new(rl.outputs[0],g.inputs[0]);t.links.new(g.outputs[0],out.inputs[0])
def pulse():
    studio(9)
    bloom()
    scope=mat('Scope glass','11282a',.29,.194,.35,.06)
    grid=mat('Grid','3e584e',.18,.365)
    tubeGlass=mat('Flame','f34f00',0,.21,.4,0,.5)
    tile(steel,black)
    rim(0,0,.22,3.975,3.975,1.16,.16,.15,alu,.059,.75)
    rim(0,0,.221,3.77,3.77,1.05,.126,.15,black,.036,.75)
    slab(0,0,.217,3.66,3.66,.127,.99,scope,.057,.75)
    for k in ([] if tiny else range(-4,5)):
        d=k*.35;w=3.54 if abs(k)<3 else (3.44 if abs(k)==3 else 3.14)
        for a in [0,1]:
            slab(d*a,d*(1-a),.281,w,.01 if k else .016,.003,.004,grid,ang=a*pi/2)
    for k in ([] if tiny else range(-23,24)):
        if k%5:slab(k*.07,0,.283,.009,.068,.003,.004,grid)
    pts=path((-1.48,0,.452),(-1.38,0,.452),(-1.22,0,.452),(-1.14,0,.452),
        (-.86,0,.452),(-.86,.493,.452),(-.71,.493,.452),
        (-.467,.493,.452),(-.52,-1.203,.452),(-.284,-1.203,.452),
        (-.009,-1.203,.452),(-.015,1.165,.452),(.26,1.165,.452),
        (.489,1.165,.452),(.451,-.46,.452),(.68,-.46,.452),
        (.85,-.46,.452),(.87,0,.452),(1.075,0,.452),
        (1.18,0,.452),(1.36,0,.452),(1.48,0,.452))
    tube(pts,.173 if tiny else .125,tubeGlass,True)
    light=mat('Incandescent','ff9526',0,.23,.4,0,3)
    tube([(x,y-.023,z+.081) for x,y,z in pts],.106 if tiny else .051,light,True)
    for x,y,z in pts[::16]:
        a=b.data.lights.new('Glow','POINT');a.energy=2.85;a.color=(1,.19,.012);a.shadow_soft_size=.108
        o=b.data.objects.new('Glow',a);b.context.collection.objects.link(o);o.location=(x,y,z-.13)
    for s in [1,-1]:
        x=s*1.42
        cyl(x,0,.335,.192,.106,black,.02)
        ring(x,0,.386,.171,.118,.066,steel,.016)

def grille(shell):
    v=[];f=[]
    for i in range(-19,20):
        for j in range(-16,17):
            x=.104*(j+.5*(i%2));y=.09*i
            if (abs(x)/1.75)**4.5+(abs(y)/1.75)**4.5>.94:continue
            base=len(v)
            for r,z in ((.031,.209),(.022,.216),(.019,.215)):
                for n in range(12):v.append((x+r*cos(n*pi/6),y+r*sin(n*pi/6),z))
            for t in (base,base+12):
                for n in range(12):f.append((t+n,t+(n+1)%12,t+(n+1)%12+12,t+n+12))
            f.append(tuple(range(base+24,base+36)))
    o=mesh('Perforations',v,f,shell)
    o.data.materials.append(ink)
    for i in range(24,len(f),25):o.data.polygons[i].material_index=1
def ribbon():
    studio(15)
    copper=mat('Copper','fa7b24',.75,.24,.22,-.085)
    amber=mat('Honey','ffbf4d',.66,.29,.14,-.08)
    shell=mat('Speaker','151719',.36,.32,.13,.18)
    tile(shell,steel)
    rim(0,0,.207,3.934,3.934,1.067,.032,.023,steel,.009,.77)
    if tiny:
        for i,h in enumerate([.89,2.87,1.64,2.28,.89]):
            slab((i-2)*.676,-.055,.407,.422,h,.36,.207,amber if i==1 else copper,.069)
        return
    grille(shell)
    for i,h in enumerate([.61,1.4,2.79,1.82,2.34,1.18,.61]):
        x=(i-3)*.472
        slab(x,-.055,.228,.446,h+.104,.081,.22,black,.034)
        slab(x,-.055,.283,.389,h+.03,.136,.193,steel,.05)
        slab(x,-.055,.447,.374,h,.362,.18,copper if i!=2 else amber,.079)
def plug(a,axis):
    if tiny:
        onaxis(a,axis,.32,.351,.764,steel,.047)
        onaxis(a,axis,.691,.36,.16,orange,.02)
        onaxis(a,axis,1.129,.236,.808,gold,.05)
        onaxis(a,axis,1.284,.24,.109,black,.01)
        return
    def add(d,r,h,m,l=.01):onaxis(a,axis,d,r,h,m,l)
    add(.09,.251,.30,rubber,.048)
    for k in range(3):add(.03+.058*k,.26,.034,dark,.008)
    add(.491,.309,.619,dark,.054)
    for k in range(3):add(.253+k*.061,.312,.027,steel,.005)
    add(.71,.316,.099,orange,.014)
    add(.798,.307,.08,chrome,.012)
    add(.873,.20,.11,steel,.018)
    add(1.14,.145,.579,gold,.012)
    add(1.04,.147,.041,black,.003)
    add(1.321,.147,.045,black,.003)
    prof=[(.116,1.35),(.119,1.406),(.086,1.472),(.088,1.49),(.124,1.531),(.124,1.57),(.076,1.643),(.046,1.652),(.001,1.652),(.001,1.35)]
    align(lathe(0,0,[(r*1.2,z) for r,z in prof],gold),a,axis)
def free():
    studio(7,5.36 if tiny else 5.12)
    sc.camera.location.x=.18
    pts=path((-1.26,-.43,.2),(-1.26,.11,.2),(-1.26,.75,.2),(-1.26,1.11,.2),
             (-1.26,1.7,.2),(-.765,2.02,.2),(-.26,2.02,.2),
             (.78,2.02,.2),(1.283,1.57,.2),(1.283,.969,.2),
             (1.283,.282,.2),(.69,.056,.2),(-.09,.056,.2),
             (-1.064,.056,.2),(-.578,1.28,.394),(.12,.513,.604),
             (.383,.224,.683),(.757,-.318,.72),(.928,-.619,.659))
    tube(pts,.289 if tiny else .241,mat('Fluoro','e53800',0,.36,.112,.11))
    plug(pts[0],(0,-1,0))
    plug(pts[-1],(.487,-.873,0))
def mixer():
    studio(13)
    vermilion=mat('Persimmon','b92b08',.52,.33,.19,-.146)
    plastic=mat('Dials','e9dfc7',.15,.29,.21,.081)
    paint=mat('Cream ink','ffe6bd',0,.44)
    tile(vermilion,dark)
    rim(0,0,.203,3.889,3.889,1.075,.021,.03,steel,.01,.77)
    for i,y in enumerate([.42,-.72,.88]):
        x=(i-1)*1.108
        slab(x,0,.221,.37 if tiny else .271,3.14,.04,.135,dark,.016)
        slab(x,0,.246,.32 if tiny else .198,3.071,.033,.097,ink,.012)
        for k in ([] if tiny else range(-6,7)):
            w=.18 if k%3==0 else .087
            for s in [1,-1]:slab(x+s*(.216+w/2),k*.235,.211,w,.034,.004,.01,paint)
        slab(x,y,.333,.643,.641,.191,.088,black,.063)
        slab(x,y,.435,.819,.762,.212,.088,plastic,.058)
        for s in [-1,1]:
            slab(x,y+s*.287,.547,.808,.184,.164,.063,plastic,.051)
            for j in range(-6,7):
                slab(x+j*.052,y+s*.287,.629,.021,.102,.011,.01,plastic,.005)
        if not tiny:slab(x,y,.544,.818,.095,.017,.016,dark,.006)
for no in args[2:]:
    [patch,classic,pulse,ribbon,free,mixer][int(no)-1]()
    os.makedirs(os.path.join(root,'renders'),exist_ok=True)
    sc.render.filepath=os.path.join(root,'renders',('tiny' if tiny else 'source' if size>=1024 else 'draft')+no+'.png')
    b.ops.render.render(write_still=True)


