"""Original 20 s chiptune, so the demo needs no licensed music."""
import numpy as np, wave
from pathlib import Path
R=44100; B=.5; N=int(R*20); x=np.zeros(N+R); r=np.random.default_rng(1)
def add(t,s): i=int(t*R); x[i:i+len(s)]+=s[:len(x)-i]
def tone(m,d,kind,v,dec=5):
    t=np.arange(int(R*d))/R; p=(440*2**((m-69)/12)*t)%1
    s={"sq":np.where(p<.3,1.,-1.),"tri":4*abs(p-.5)-1}[kind]
    return v*s*np.exp(-dec*t)*np.minimum(1,(d-t)*80)
def kick(): t=np.arange(int(R*.25))/R; return .75*np.sin(2*np.pi*(45*t+6*(1-np.exp(-t*30))))*np.exp(-12*t)
def hat(v=.1): t=np.arange(int(R*.05))/R; return v*r.uniform(-1,1,len(t))*np.exp(-70*t)
def clap(): t=np.arange(int(R*.16))/R; return .28*r.uniform(-1,1,len(t))*np.exp(-24*t)
roots=[45,41,48,43]; mel=[69,72,76,72,69,67,69,None,65,69,72,69,67,64,67,None]
for b in range(40):
    t=b*B; root=roots[(b//4)%4]; hook=16<=b<24 or b>=32
    add(t,kick()); add(t+B/2,hat(.16)); add(t+B/4,hat()); add(t+3*B/4,hat())
    if b%2: add(t,clap())
    for h in (0,.5): add(t+h*B,tone(root-12+12*(h>0),B*.48,"tri",.34,4))
    for k,h in enumerate((0,.5)):
        m=mel[(2*b+k)%16]
        if m: add(t+h*B,tone(m+12*hook,B*.45,"sq",.13 if hook else .09))
    if hook:
        for q in range(4): add(t+q*B/4,tone(root+24+[0,3 if root==45 else 4,7,12][q],.11,"sq",.05))
x=np.tanh(x[:N]*1.1)*.85; x[-R//2:]*=np.linspace(1,0,R//2)
w=wave.open(str(Path(__file__).with_name("song.wav")),"wb"); w.setparams((1,2,R,0,"NONE","NONE")); w.writeframes((x*32767).astype("<i2").tobytes())
