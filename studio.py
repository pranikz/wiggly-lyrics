"""Poster engine: draws agent-written JSON scenes with the kit, animates them on the beat, sets the lyrics, renders the MP4."""
import json, os, subprocess, tempfile, wave
from multiprocessing import get_context
from pathlib import Path
from kit import *
PALETTES={  # each: bg colours, accents. Names stay fixed so any scene can be recoloured
 "bazaar":dict(ink=INK,night=NIGHT,plum=PLUM,coral=CORAL,gold=GOLD,cream=CREAM,teal=TEAL,rose=ROSE,green="#2fae8f",sky="#8ec9d8",brown="#8a4f35",white="#ffffff"),
 "monsoon":dict(ink="#16283a",night="#1d3a52",plum="#4b3a66",coral="#e2725b",gold="#e9b44c",cream="#f3efe0",teal="#2a7f86",rose="#e7a6a1",green="#5a9a68",sky="#9cc5cf",brown="#7a5843",white="#ffffff"),
 "gulmohar":dict(ink="#3a1420",night="#5b1a35",plum="#8c2a45",coral="#ea4b35",gold="#f7b733",cream="#fff1dc",teal="#3d7a6b",rose="#f7a48b",green="#7a9a3a",sky="#f6cfa8",brown="#8a4b2f",white="#ffffff"),
 "midnight":dict(ink="#0f1230",night="#1c2150",plum="#51307a",coral="#ef6a6a",gold="#f4c95d",cream="#f1ecff",teal="#3aa6a0",rose="#e59ac0",green="#5bbf8a",sky="#6f8fe0",brown="#7b5a6e",white="#ffffff")}
NAMES=list(PALETTES["bazaar"])
class Scene:
    """Draws one scene. pal maps colour names to hex."""
    def __init__(s,spec,pal): s.left=4000; s.spec,s.pal=spec,PALETTES.get(pal,PALETTES["bazaar"])
    def k(s,name):
        if name not in s.pal: raise ValueError(f"unknown colour {name!r}; use one of {NAMES}")
        return s.pal[name]
    def draw(s,c,t,b): c.clear(col(s.k(s.spec.get("bg","teal")))); s.layers(c,s.spec["layers"],t,b,0)
    def layers(s,c,L,t,b,depth):
        if depth>5: raise ValueError("groups nested too deep")
        for i,l in enumerate(L):
            s.spend(1); l=dict(l); kind=l.pop("do",None); mv=l.pop("move",[]); fn=getattr(s,"d_"+str(kind),None)
            if not fn: raise ValueError(f"layer {i}: unknown do {kind!r}")
            c.save()
            try: s.move(c,mv if isinstance(mv,list) else [mv],t,b,l); fn(c,t,b,depth=depth,**l) if kind in("group","repeat") else fn(c,t,b,**l)
            except TypeError as e: raise ValueError(f"layer {i} ({kind}): {e}")
            finally: c.restore()
    def spend(s,n):
        s.left-=n                                                  # stops a runaway drawing from freezing the app
        if s.left<0: raise ValueError("scene is too heavy: use fewer repeats or a coarser pattern")
    def move(s,c,mv,t,b,l):
        for m in mv:
            a=float(m.get("amt",8)); n=max(.25,float(m.get("beats",2))); q=2*pi*(b/n+float(m.get("delay",0))); px,py=m.get("pivot") or (l.get("x",270),l.get("y",700)); ty=m["type"]
            if ty=="sway": c.translate(px,py); c.rotate(a*sin(q)); c.translate(-px,-py)
            elif ty=="spin": c.translate(px,py); c.rotate(360*b/n*(1 if a>=0 else -1)); c.translate(-px,-py)
            elif ty=="bob": c.translate(0,-a*abs(sin(q/2)))
            elif ty=="shake": c.translate(a*sin(q),0)
            elif ty=="pulse": z=1+a/100*abs(cos(q/2))**4; c.translate(px,py); c.scale(z,z); c.translate(-px,-py)
            elif ty=="drift": c.translate(float(m.get("dx",0))*t,float(m.get("dy",0))*t)
            else: raise ValueError(f"unknown move type {ty!r}")
    def d_rays(s,c,t,b,x=270,y=600,color="cream",n=16,alpha=.2):
        n=min(int(n),40)
        for i in range(n): a=2*pi*i/n+t*.06; w=pi/n; fill(c,s.k(color),poly([(x,y),(x+1100*cos(a),y+1100*sin(a)),(x+1100*cos(a+w),y+1100*sin(a+w))]),alpha)
    def d_disc(s,c,t,b,x,y,r,color="gold",line=None,w=4,ry=None):
        p=oval(x,y,r,ry or r); fill(c,s.k(color),p)
        if line: stroke(c,s.k(line),p,w)
    def d_waves(s,c,t,b,y=820,colors=("teal","night"),amp=7): waves(c,y,t,[s.k(q) for q in colors][:5],amp)
    def d_ground(s,c,t,b,y=870,color="plum",edge="gold",bumps=0): 
        pts=[(x,y-bumps*sin(x/110+1)) for x in range(-20,W+41,20)]; p=sm(pts); p.lineTo(W+20,H+20); p.lineTo(-20,H+20); p.close(); fill(c,s.k(color),p)
        if edge: stroke(c,s.k(edge),sm(pts),6)
    def d_stars(s,c,t,b,n=20,y0=430,y1=800,color="cream"):
        r=random.Random(7); [spark(c,r.randrange(W),r.uniform(y0,y1),3+5*abs(sin(t*2+i)),s.k(color)) for i in range(min(int(n),80))]
    def d_burst(s,c,t,b,x,y,r=90,color="gold",n=9): 
        q=b%1; [spark(c,x+(r*.4+r*q)*cos(2*pi*i/n),y+(r*.4+r*q)*sin(2*pi*i/n),r*.17*(1-q)+2,s.k(color),q*90) for i in range(min(int(n),24))]
    def d_palm(s,c,t,b,x,y,scale=1,sway=.6): palm(c,x,y,scale,swing(b)*sway)
    def d_woman(s,c,t,b,x,y,scale=1,arms="up",face="happy",sway=.6,flip=False,veil=False,skirt="teal",top="coral"):
        girl(c,x,y,scale,sway*swing(b),arms,face,veil,t,-1 if flip else 1,s.k(skirt),s.k(top))
    def d_man(s,c,t,b,x,y,scale=1,run=False,face="shock",flower=False,flip=False,top="gold",pants="cream",moustache=True):
        boy(c,x,y,scale,b if run else 0,face,flower,t,-1 if flip else 1,s.k(top),s.k(pants),SKIN,moustache)
    def d_cloth(s,c,t,b,pts,width=60,color="coral",edge="gold",dots="cream",face=False,flow=18):
        n=len(pts)-1
        if n<1: raise ValueError("cloth needs 2+ points")
        def L(u):
            q=min(u*n,n-1e-6); i=int(q); r=q-i; g=lambda j:pts[min(max(j,0),n)]; a,p,d,e=g(i-1),g(i),g(i+1),g(i+2)
            v=[.5*(2*p[m]+(d[m]-a[m])*r+(2*a[m]-5*p[m]+4*d[m]-e[m])*r*r+(3*p[m]-a[m]-3*d[m]+e[m])*r**3) for m in (0,1)]; return v[0]+flow*.3*sin(u*6+t*4),v[1]+flow*sin(u*8+t*6)*(.3+.7*u)
        ribbon(c,L,width,t,face,s.k(color),s.k(edge),s.k(dots))
    def d_shape(s,c,t,b,pts,fill_="none",line="ink",w=5,smooth=True,closed=True,pattern=None,**kw):
        f=kw.pop("fill",fill_)
        if kw: raise ValueError(f"shape does not take {list(kw)}")
        if len(pts)<2: raise ValueError("shape needs 2+ points")
        pts=[(float(x),float(y)) for x,y in pts]; p=sm(pts,closed) if smooth else skia.Path().addPoly([skia.Point(*q) for q in pts],closed)
        if f and f!="none": fill(c,s.k(f),p)
        if pattern:
            c.save(); c.clipPath(p,True); h=s.k(pattern.get("color","cream")); g=max(10,float(pattern.get("gap",22))); r=p.getBounds(); y=r.top(); j=0; z=float(pattern.get("size",4))
            while y<r.bottom()+g:
                s.spend(.1 if pattern.get("type")=="stripes" else max(.1,r.width()/g*.02))
                if pattern.get("type")=="stripes": stroke(c,h,sm([(r.left()-9,y),((r.left()+r.right())/2,y+5),(r.right()+9,y)]),z)
                else:
                    x=r.left()+(g/2 if j%2 else 0)
                    while x<r.right()+g: c.drawCircle(x,y,z,skia.Paint(Color=col(h),AntiAlias=True)); x+=g
                y+=g*.8; j+=1
            c.restore()
        if line and line!="none": stroke(c,s.k(line),p,w)
    def d_word(s,c,t,b,x,y,text,size=40,color="cream",shadow="ink",tilt=-6):
        size=max(18,min(int(size),110))
        while size>18 and fnt("yatra-one",size).getlength(str(text)[:24])>450: size-=2
        im=word(str(text)[:24],size,s.k(color),s.k(shadow)); h=im[1][0]/2; put(c,im,min(max(x,h+14),W-h-14),y,1+.05*beat(b),tilt)
    def d_group(s,c,t,b,layers,x=0,y=0,scale=1,rot=0,flip=False,depth=0): c.translate(x,y); c.rotate(rot); c.scale(-scale if flip else scale,scale); s.layers(c,layers,t,b,depth+1)
    def d_repeat(s,c,t,b,layers,n=5,dx=0,dy=0,around=None,x=0,y=0,depth=0):
        n=min(int(n),40)
        for i in range(n):
            c.save(); c.translate(x,y)
            if around: c.rotate(360*i/n); c.translate(0,-float(around))
            else: c.translate(dx*i,dy*i)
            s.layers(c,layers,t,b+i*.12,depth+1); c.restore()

def rows_of(words):
    """group words into sign-like rows: long words alone, short ones together"""
    out=[]
    for w in words:
        if out and sum(len(x) for x in out[-1])+len(w)<=9 and len(out[-1])<3: out[-1].append(w)
        else: out.append([w])
    return out
CARDS=[("coral","cream","plum","gold"),("teal","gold","ink","coral"),("gold","coral","cream","plum"),("plum","rose","ink","gold"),("night","gold","coral","teal"),("cream","coral","gold","teal")]
def lum(h): return .3*int(h[1:3],16)+.59*int(h[3:5],16)+.11*int(h[5:7],16)
def letters(spec,pal):
    """lyric colours that always read on this background"""
    P=PALETTES.get(pal,PALETTES["bazaar"]); bg=P[spec.get("bg","teal")]
    return (P["ink"],P["coral"] if abs(lum(P["coral"])-lum(bg))>28 else P["plum"],P["cream"]) if lum(bg)>125 else (P["cream"],P["gold"],P["ink"])
def lyrics(c,spec,pal,words,t,b,starts):
    fg,hi,sh=letters(spec,pal); hl=set(spec.get("highlight") or [])
    for i,(tx,size,x,y) in enumerate(lay(rows_of(words))):
        a=t-starts[i]
        if a>=0: put(c,word(tx,size,hi if i in hl else fg,sh),x,y,pop(a)*(1+.02*beat(b)),(-1.5,1.2,-.8)[i%3])
def card(c,pal,i,tx,a,t):
    P=PALETTES.get(pal,PALETTES["bazaar"]); bg,fg,sh,ac=(P[q] for q in CARDS[i%len(CARDS)]); c.clear(col(bg)); Scene({}, pal).d_rays(c,t,0,270,480,"gold" if CARDS[i%len(CARDS)][0]=="cream" else "cream",18,.15)
    R=215+18*math.exp(-a*9); fill(c,bg,oval(270,480,R-22,R-22)); [fill(c,ac,oval(270+R*cos(2*pi*k/24-t*.5),480+R*sin(2*pi*k/24-t*.5),9,9)) for k in range(24)]
    bb=lambda z:fnt("yatra-one",z).getbbox(tx); size=next((z for z in range(330,20,-4) if bb(z)[2]-bb(z)[0]<440 and bb(z)[3]-bb(z)[1]<330),20); put(c,word(tx,size,fg,sh),270,480,pop(a),(-5,4,-3)[i%3])

BLANK={"bg":"teal","layers":[{"do":"rays"},{"do":"stars"}]}         # shown until the agent has drawn the scene
@functools.lru_cache(None)
def _glyphs(): return set(__import__("fontTools.ttLib",fromlist=["TTFont"]).TTFont(str(HERE/"yatra-one.ttf")).getBestCmap())
def unreadable(text):
    """letters the poster font cannot draw"""
    return sorted({ch for ch in text if not ch.isspace() and ord(ch) not in _glyphs()})
def beat_of(path):
    """tempo and first beat, from the drums"""
    raw=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar","11025","-f","s16le","-"],capture_output=True,check=True).stdout; x=np.frombuffer(raw,"<i2")/32768; H_=64
    if len(x)<11025*4: return 120.,0.
    V=np.lib.stride_tricks.sliding_window_view(x,512)[::H_]; low=np.concatenate([np.log1p(60*np.abs(np.fft.rfft(V[i:i+4096]*np.hanning(512),axis=1))[:,:9]).sum(1) for i in range(0,len(V),4096)]); o=np.maximum(low[3:]-low[:-3],0); fps=11025/H_; dur=len(o)/fps; best=(-1,120.,0.)
    for step,rng in ((.25,np.arange(80,160,.25)),(.02,None)):
        for bpm in (rng if rng is not None else np.arange(best[1]-.3,best[1]+.3,step)):
            p=60/bpm; ph=np.arange(0,p,.012); g=np.arange(int(dur/p)-1)*p; v=np.interp((ph[:,None]+g).ravel(),np.arange(len(o))/fps,o).reshape(len(ph),-1).mean(1); j=int(v.argmax())
            if v[j]>best[0]: best=(float(v[j]),float(bpm),float(ph[j]))
    return round(best[1],2),round(max(0,best[2]+.012),3)

class Video:
    def __init__(s,path):
        s.path=str(path); s.dir=Path(path).resolve().parent; s.p=json.loads(Path(path).read_text("utf8")); s.pal=s.p.get("poster_palette","bazaar"); s.B=60/s.p.get("bpm",120); s.b0=s.p.get("beat0",0); s.sc=s.p["scenes"]
    def draw(s,T):
        n=max([i for i,q in enumerate(s.sc) if q["words"][0]["start"]<=T] or [0]); q=s.sc[n]; t=max(0,T-(q["words"][0]["start"] if n else 0)); b=(T-s.b0)/s.B; sf=skia.Surface(W,H); c=sf.getCanvas(); st=[w["start"] for w in q["words"]]
        if q["type"]=="cards": i=max([k for k,z in enumerate(st) if z<=T] or [0]); card(c,s.pal,i+n,q["words"][i]["text"],T-st[i],T)
        else: spec=q.get("poster") or BLANK; Scene(spec,s.pal).draw(c,int(t*12)/12,int(b*s.B*12)/12/s.B); lyrics(c,spec,s.pal,[w["text"] for w in q["words"]],T,b,st)
        return sf.toarray(colorType=skia.kRGBA_8888_ColorType)[:,:,:3]
    def frame(s,T): return Image.fromarray(finish(s.draw(T),T))
    def render(s,out,progress=lambda f:None):
        a=s.dir/s.p["audio"]; dur=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(a)])); N=math.ceil(dur*FPS); k=max(1,min(4,os.cpu_count() or 1)); size=48
        with tempfile.TemporaryDirectory() as d, get_context("spawn").Pool(k) as P:            # fresh workers: safe to start from the app's threads
            J=[(s.path,f"{d}/{i:05d}.mp4",f,min(N,f+size)) for i,f in enumerate(range(0,N,size))]
            for i,_ in enumerate(P.imap_unordered(_part,J)): progress((i+1)/len(J)*.97)
            l=Path(d)/"l.txt"; l.write_text("".join(f"file '{Path(j[1]).as_posix()}'\n" for j in J)); subprocess.check_call(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(l),"-i",str(a),"-c:v","copy","-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(out)])
def _part(j):
    path,o,a,z=j; v=Video(path); p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W*2}x{H*2}","-r",str(FPS),"-i","-","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p",o],stdin=subprocess.PIPE)
    for f in range(a,z): p.stdin.write(finish(v.draw(f/FPS),f/FPS).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError("ffmpeg failed")
def preview(spec,pal,words,beats=8):
    """what the agent sees: three moments side by side, lyrics on"""
    out=Image.new("RGB",(3*360,640))
    for i,f in enumerate((.12,.5,.95)):
        b=beats*f; sf=skia.Surface(W,H); c=sf.getCanvas(); Scene(spec,pal).draw(c,b*.48,b); lyrics(c,spec,pal,words,99,b,[0]*len(words)); out.paste(Image.fromarray(sf.toarray(colorType=skia.kRGBA_8888_ColorType)[:,:,:3]).resize((360,640),Image.LANCZOS),(i*360,0))
    return out
if __name__=="__main__": import sys; Video(sys.argv[1]).render(sys.argv[2])
