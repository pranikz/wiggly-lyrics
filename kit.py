"""Drawing kit: brush, cloth, characters, lettering, print finish. Shared by hand-written and agent-drawn scenes."""
import math, random, functools
from pathlib import Path
import numpy as np, skia
from PIL import Image, ImageDraw, ImageFont
HERE=Path(__file__).parent; W,H,FPS=540,960,24; sin,cos,pi=math.sin,math.cos,math.pi
INK,NIGHT,PLUM,CORAL,GOLD,CREAM,TEAL,ROSE,SKIN="#241a45","#2f2766","#7d2553","#e5493d","#f5a92c","#fdf0d5","#1b8f8a","#f4a0ac","#d98a5b"
def col(h,a=1): return skia.Color(int(h[1:3],16),int(h[3:5],16),int(h[5:7],16),int(a*255))
def fill(c,h,p,a=1): c.drawPath(p,skia.Paint(Color=col(h,a),AntiAlias=True))
def stroke(c,h,p,w,a=1): c.drawPath(p,skia.Paint(Color=col(h,a),AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=w,StrokeCap=skia.Paint.kRound_Cap,StrokeJoin=skia.Paint.kRound_Join))
def sm(pts,closed=False):
    """smooth path through points"""
    n=len(pts); g=(lambda i:pts[i%n]) if closed else (lambda i:pts[min(max(i,0),n-1)]); p=skia.Path(); p.moveTo(*pts[0])
    for i in range(n if closed else n-1):
        a,b,d,e=g(i-1),g(i),g(i+1),g(i+2); p.cubicTo(b[0]+(d[0]-a[0])/6,b[1]+(d[1]-a[1])/6,d[0]-(e[0]-b[0])/6,d[1]-(e[1]-b[1])/6,*d)
    if closed: p.close()
    return p
def poly(pts): p=skia.Path(); p.addPoly([skia.Point(*q) for q in pts],True); return p
def oval(x,y,rx,ry): return skia.Path().addOval(skia.Rect.MakeLTRB(x-rx,y-ry,x+rx,y+ry))
def both(c,f,p,w=4): fill(c,f,p); stroke(c,INK,p,w)
def limb(c,pts,w,f=SKIN): p=sm(pts); stroke(c,INK,p,w+8); stroke(c,f,p,w)
def spark(c,x,y,r,h=CREAM,rot=0):
    c.save(); c.translate(x,y); c.rotate(rot); p=skia.Path(); p.moveTo(0,-r)
    for a,b in ((r,0),(0,r),(-r,0),(0,-r)): p.quadTo(0,0,a,b)
    fill(c,h,p); c.restore()

def ribbon(c,line,width,t,face=True,f=CORAL,edge=GOLD,dot=CREAM):
    """The dupatta. line(u)->(x,y) for u 0..1 is its spine; everything else is mapped onto the cloth."""
    N=70; P=[line(i/N) for i in range(N+1)]; nrm=[]
    for i in range(N+1):
        a,b=P[max(i-1,0)],P[min(i+1,N)]; d=math.hypot(b[0]-a[0],b[1]-a[1]) or 1; nrm.append((-(b[1]-a[1])/d,(b[0]-a[0])/d))
    wd=lambda u:width*(.78+.22*sin(u*9-t*5))*min(1,.55+u*3)
    at=lambda u,v:(lambda i,q:(P[i][0]+(P[min(i+1,N)][0]-P[i][0])*q+nrm[i][0]*wd(u)*v,P[i][1]+(P[min(i+1,N)][1]-P[i][1])*q+nrm[i][1]*wd(u)*v))(min(int(u*N),N),u*N-int(u*N))
    band=lambda v0,v1:poly([at(i/N,v0) for i in range(N+1)]+[at(i/N,v1) for i in range(N,-1,-1)])
    both(c,f,band(-.5,.5),5); fill(c,edge,band(-.46,-.33)); fill(c,edge,band(.33,.46))
    for k in range(3,30):
        u=k/30
        for v in ((-.16,.16) if k%2 else (0,)):
            x,y=at(u,v); c.drawCircle(x,y,width*.036,skia.Paint(Color=col(dot),AntiAlias=True))
    for i in range(9):                                      # tassels
        v=-.45+i*.1125; x,y=at(1,v); n=nrm[N]; tx,ty=n[1],-n[0]; q=sin(t*9+i)*5
        stroke(c,edge,sm([(x,y),(x+tx*13+q*n[0],y+ty*13+q*n[1]),(x+tx*26+q*2*n[0],y+ty*26+q*2*n[1])]),4)
    if face:
        for v in (-.17,.17):
            x,y=at(.075,v); both(c,CREAM,oval(x,y,width*.13,width*.15),4); fill(c,INK,oval(x-3,y+2*sin(t*3),width*.06,width*.07))

def girl(c,x,y,s,sway=0,arms="up",face="happy",dup=False,t=0,flip=1,skirt=None,top=None,skin=SKIN):
    """x,y = waist. sway -1..1 leans hips one way and head the other, skirt follows late."""
    c.save(); c.translate(x,y); c.scale(s*flip,s); lag=sin(math.asin(max(-1,min(1,sway)))-.7); hx,hy=-sway*13,-108
    braid=[(hx+2,hy+4),(hx-30-lag*8,hy+44),(hx-36-lag*26,hy+100),(hx-26-lag*44,hy+148)]; limb(c,braid,15,INK)
    for i in range(1,8):
        q=i/8; j=min(int(q*3),2); a,b=braid[j],braid[j+1]; r=q*3-j; stroke(c,PLUM,sm([(a[0]+(b[0]-a[0])*r-7,a[1]+(b[1]-a[1])*r-3),(a[0]+(b[0]-a[0])*r+7,a[1]+(b[1]-a[1])*r+3)]),2.5)
    c.drawCircle(*braid[-1],9,skia.Paint(Color=col(CORAL),AntiAlias=True))
    for q in (-1,1):                                       # feet
        fx=q*24+sway*10; both(c,skin,sm([(fx-9,150),(fx+9,150),(fx+q*14+9,176),(fx-10+q*6,177)],True)); stroke(c,GOLD,sm([(fx-10,157),(fx,161),(fx+10,157)]),5)
    n=10; hem=[(-112+224*i/n-lag*30,158+(8 if i%2 else -3)+7*sin(i*1.3-t*6)-abs(i-n/2)*2.4) for i in range(n+1)]
    sk=[(-19+sway*6,-6),(-46-lag*6,46),(-88-lag*20,112)]+hem+[(88-lag*20,112),(46-lag*6,46),(19+sway*6,-6)]; p=sm(sk,True); fill(c,skirt or (PLUM if dup else TEAL),p)
    c.save(); c.clipPath(p,True)
    for i in range(1,n): stroke(c,INK,sm([(sway*6+(i-5)*3.4,-4),((i-5)*13-lag*10,60),(hem[i][0],hem[i][1])]),2.2,.35)
    for off,wd,h in ((-12,13,GOLD),(-30,5,CREAM),(-44,8,CORAL)): stroke(c,h,sm([(a,b+off) for a,b in hem]),wd)
    for r,k in ((38,3),(66,5),(92,7)):
        for i in range(k): u=(i+.5)/k*2-1; c.drawCircle(u*(18+r*.72)-lag*r*.2,r+4*(1-u*u),4,skia.Paint(Color=col(ROSE),AntiAlias=True))
    c.restore(); stroke(c,INK,p,4.5)
    sx=-sway*8; both(c,skin,sm([(sx-17,-40),(sx+17,-40),(18+sway*6,-2),(-18+sway*6,-2)],True))
    ch=sm([(sx-27,-72),(sx-9,-77),(sx,-68),(sx+9,-77),(sx+27,-72),(sx+23,-34),(sx,-29),(sx-23,-34)],True); tc=top or (GOLD if dup else CORAL); both(c,tc,ch); stroke(c,CORAL if tc==GOLD else GOLD,sm([(sx-21,-37),(sx,-33),(sx+21,-37)]),4.5)
    stroke(c,GOLD,sm([(-20+sway*6,-3),(sway*6,4),(20+sway*6,-3)]),6)
    limb(c,[(sx,-74),(hx*.9,-88)],13,skin)
    A={"up":[[(-24,-66),(-62,-92),(-34,-148)],[(24,-66),(64,-88),(40,-146)]],"hip":[[(-24,-66),(-60,-42),(-24,-8)],[(24,-66),(68,-86),(58,-140)]],"wide":[[(-24,-66),(-66,-56),(-98,-88)],[(24,-66),(66,-56),(98,-88)]]}[arms]
    for q,a in enumerate(A):
        a=[(px+sx+(sway*10*(i)),py+(sway*8 if q else -sway*8)*i) for i,(px,py) in enumerate(a)]; limb(c,a,12,skin); (ex,ey),(wx,wy)=a[1],a[2]
        for k,h in ((.7,GOLD),(.8,CORAL),(.9,GOLD)): bx,by=ex+(wx-ex)*k,ey+(wy-ey)*k; d=math.hypot(wx-ex,wy-ey); u,v=-(wy-ey)/d*8,(wx-ex)/d*8; stroke(c,h,sm([(bx-u,by-v),(bx+u,by+v)]),4)
        d=math.hypot(wx-ex,wy-ey); u,v=(wx-ex)/d,(wy-ey)/d
        for g in (-.55,0,.5): stroke(c,INK,sm([(wx,wy),(wx+13*(u*cos(g)-v*sin(g)),wy+13*(v*cos(g)+u*sin(g)))]),9)
        for g in (-.55,0,.5): stroke(c,skin,sm([(wx,wy),(wx+13*(u*cos(g)-v*sin(g)),wy+13*(v*cos(g)+u*sin(g)))]),4.5)
    c.save(); c.translate(hx,hy); c.rotate(-sway*11)
    both(c,INK,oval(0,-5,31,32)); both(c,skin,sm([(-23,-10),(0,-27),(23,-10),(20,13),(0,28),(-20,13)],True),3.5)
    fill(c,INK,sm([(-27,6),(-26,-20),(0,-34),(2,-24),(-14,-16),(-21,-2)],True)); fill(c,INK,sm([(27,6),(26,-20),(0,-34),(-2,-24),(14,-16),(21,-2)],True))
    stroke(c,GOLD,sm([(0,-33),(0,-22)]),3); fill(c,GOLD,oval(0,-19,4,4)); fill(c,CORAL,oval(0,-9,2.8,2.8))
    for q in (-1,1):
        fill(c,CORAL,oval(q*14,9,5.5,3.6),.55)
        if face=="happy": stroke(c,INK,sm([(q*10-6,1),(q*10,-4),(q*10+6,1)]),3); stroke(c,INK,sm([(q*10+q*6,1),(q*10+q*10,-2)]),2.5)
        else: stroke(c,INK,sm([(q*10-6,-1),(q*10+6,-1)]),3.4); fill(c,INK,oval(q*10+3,2,2.8,3)); stroke(c,INK,sm([(q*10-6,-9),(q*10+6,-11 if q>0 else -8)]),2.4)
        jy=20+abs(sway)*2; stroke(c,GOLD,sm([(q*23,8),(q*24+sway*3,15)]),2.5); fill(c,GOLD,sm([(q*24+sway*3,13),(q*24-7+sway*4,jy+5),(q*24+7+sway*4,jy+5)],True)); fill(c,CORAL,oval(q*24+sway*4,jy+7,2.5,2.5))
    if face=="happy": fill(c,PLUM,sm([(-9,12),(0,14),(9,12),(0,21)],True))
    else: stroke(c,PLUM,sm([(-6,14),(2,16),(10,11)]),3.4)
    c.restore()
    if dup:                                                # dupatta home at last: draped over head and arm
        L=lambda u:(hx+(-62+150*u)*1.0+10*sin(u*5-t*2),hy-2-52*sin(pi*min(1,u*1.25))+u*u*150+8*sin(u*7-t*4))
        ribbon(c,L,30,t,False)
    c.restore()

def boy(c,x,y,s,run=0,face="shock",hold=False,t=0,flip=1,top=GOLD,pants=CREAM,skin=SKIN,moustache=True):
    c.save(); c.translate(x,y); c.scale(s*flip,s); c.rotate(9 if run else 0); a=run*2*pi
    for q in (0,pi):
        if run: k=sin(a+q); kn=(k*32,46-max(0,cos(a+q))*10); ft=(kn[0]-24+18*max(0,k)-max(0,-cos(a+q))*4,kn[1]+36-max(0,cos(a+q))*20)
        else: kn=((-13,48) if q else (13,48)); ft=((-14,92) if q else (14,92))
        limb(c,[(-9 if q else 9,8),kn,ft],17,pants); both(c,PLUM,oval(ft[0]+7,ft[1]+5,14,7))
    ar=[[(-22,-50),(-52,-34+12*sin(a)),(-44,-72)],[(22,-50),(54,-62),(88,-84+8*sin(a))]] if run else [[(-22,-50),(-40,-22),(-24,4)],[(22,-50),(50,-34),(66,-66)]]
    limb(c,ar[0],14,top); both(c,top,sm([(-24,-58),(0,-62),(24,-58),(27,0),(35,34),(0,40),(-35,34),(-27,0)],True),4.5); stroke(c,CORAL,sm([(-32,30),(0,35),(32,30)]),6)
    stroke(c,INK,sm([(0,-58),(1,-22)]),3); [fill(c,CREAM,oval(1,-50+i*11,2.6,2.6)) for i in range(3)]; limb(c,ar[1],14,top); both(c,skin,oval(*ar[1][-1],8,8),3.5)
    if hold: hx,hy=ar[1][-1]; stroke(c,TEAL,sm([(hx,hy+16),(hx+3,hy-26)]),5); [both(c,CORAL,oval(hx+3+10*cos(i*pi*.4),hy-34+10*sin(i*pi*.4),7,7),2.5) for i in range(5)]; fill(c,GOLD,oval(hx+3,hy-34,6,6))
    limb(c,[(0,-60),(2,-72)],13,skin); c.translate(2,-92); both(c,skin,sm([(-23,-8),(0,-25),(23,-8),(20,14),(0,27),(-20,14)],True),4)
    both(c,INK,sm([(-26,-4),(-32,-20),(-20,-36),(-4,-42),(16,-40),(31,-28),(27,-8),(19,-17),(4,-15),(-12,-17),(-20,-10)],True),3)
    for q in (-1,1):
        fill(c,CORAL,oval(q*14,9,5,3.4),.55)
        if face=="love": stroke(c,INK,sm([(q*10-6,0),(q*10,-5),(q*10+6,0)]),3)
        else: both(c,CREAM,oval(q*9,-2,7,8),2.5); fill(c,INK,oval(q*9+3,-3,3,3.4))
    if moustache: stroke(c,INK,sm([(-12,9),(-5,7),(0,10),(5,7),(12,9)]),5)
    fill(c,PLUM,oval(0,17,5,3 if face=="love" else 5.5)); c.restore()

def waves(c,y,t,cols,amp=7):
    for k,h in enumerate(cols):
        yy=y+k*30; pts=[(x,yy+amp*sin(x/38+t*(1.6+.3*k)+k*1.7)) for x in range(-20,W+41,20)]; p=sm(pts); p.lineTo(W+20,H+20); p.lineTo(-20,H+20); p.close(); fill(c,h,p); stroke(c,CREAM,sm(pts),2.5,.5)
def palm(c,x,y,s,sw):
    c.save(); c.translate(x,y); c.scale(s,s); T=[(0,0),(sw*12,-90),(sw*34,-180),(sw*66,-262)]; limb(c,T,20,PLUM)
    for i in range(1,9): q=i/9*3; j=int(q); r=q-j; a,b=T[j],T[min(j+1,3)]; px,py=a[0]+(b[0]-a[0])*r,a[1]+(b[1]-a[1])*r; stroke(c,GOLD,sm([(px-8,py+3),(px,py-3),(px+8,py+3)]),3,.8)
    X,Y=T[-1]
    for a in (-168,-128,-92,-50,-12):
        r=math.radians(a+sw*12); e=(X+118*cos(r),Y+92*sin(r)+34); m=(X+70*cos(r),Y+80*sin(r)-16); both(c,"#2fae8f",sm([(X,Y),m,e,(X+58*cos(r),Y+58*sin(r)+12)],True),4)
    for q in (-9,9): both(c,GOLD,oval(X+q,Y+9,9,9),3)
    c.restore()

beat=lambda b:abs(cos(pi*b))**6
def swing(b): return sin(pi*b/2+.2)
@functools.lru_cache(None)
def fnt(n,s): return ImageFont.truetype(str(HERE/f"{n}.ttf"),s)
@functools.lru_cache(600)
def word(txt,size,color,shadow,name="yatra-one"):
    """sign-painter lettering: solid face, block shadow down-right"""
    f=fnt(name,size); a,b,c_,d=f.getbbox(txt); k=max(3,size//16); pad=k+6; im=Image.new("RGBA",(int(c_-a)+2*pad+k,int(d-b)+2*pad+k)); dr=ImageDraw.Draw(im)
    for i in range(k,0,-1): dr.text((pad-a+i,pad-b+i),txt,shadow,f,stroke_width=1)
    dr.text((pad-a,pad-b),txt,color,f); return skia.Image.fromarray(np.asarray(im).copy(),colorType=skia.kRGBA_8888_ColorType),im.size
def lay(rows,box=(44,54,496,440),gap=14):
    x0,y0,x1,y1=box; out=[]; R=[]
    for r in rows:
        w=lambda s:sum(fnt("yatra-one",s).getbbox(t)[2]-fnt("yatra-one",s).getbbox(t)[0] for t in r)+(len(r)-1)*s*.28
        s=next((s for s in range(128,14,-2) if w(s)<=x1-x0),14); s=min(s,118 if len(r)==1 and len(r[0])<9 else 128); bb=[fnt("yatra-one",s).getbbox(t) for t in r]; R.append((r,s,w(s),min(b[1] for b in bb),max(b[3] for b in bb)))
    k=min(1,(y1-y0-14*(len(R)-1))/sum(q[4]-q[3] for q in R)); y=y0
    for r,s,_,_,_ in R:
        s=int(s*k); F=fnt("yatra-one",s); bb=[F.getbbox(t) for t in r]; tot=sum(b[2]-b[0] for b in bb)+(len(r)-1)*s*.3; x=(x0+x1-tot)/2; top=min(b[1] for b in bb); h=max(b[3] for b in bb)-top
        for t_,b in zip(r,bb): out.append((t_,s,x+(b[2]-b[0])/2,y+(b[1]-top)+(b[3]-b[1])/2)); x+=b[2]-b[0]+s*.3
        y+=h+14
    return out
def put(c,img,x,y,z,rot=0):
    im,(w,h)=img; c.save(); c.translate(x,y); c.rotate(rot); c.scale(z,z); c.drawImage(im,-w/2,-h/2,skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kLinear)); c.restore()
pop=lambda a:1+.35*math.exp(-a*16)*cos(a*32) if a>=0 else 0
@functools.lru_cache(None)
def field(v):
    r=np.random.default_rng(v); f=[np.asarray(Image.fromarray(r.uniform(-1.7,1.7,(H//26,W//26)).astype("f4")).resize((W,H),Image.BICUBIC)) for _ in (0,1)]; y,x=np.mgrid[:H,:W]
    g=np.asarray(Image.fromarray((r.normal(0,1,(H,W))*40+128).clip(0,255).astype("u1")).resize((W*2,H*2),Image.BICUBIC)).astype("f4"); return np.clip(np.rint(y+f[0]),0,H-1).astype(int),np.clip(np.rint(x+f[1]),0,W-1).astype(int),(1+(g-128)/128*.10)[...,None]
def finish(rgb,T):
    """hand-drawn line boil + print grain, at 1080x1920"""
    yy,xx,g=field(int(T*8)%4); return (np.asarray(Image.fromarray(rgb[yy,xx]).resize((W*2,H*2),Image.BICUBIC)).astype("f4")*g).clip(0,255).astype("u1")
