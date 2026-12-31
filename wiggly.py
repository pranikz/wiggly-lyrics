"""Wiggly lyric-video renderer.  python wiggly.py project.json out.mp4 [--still SEC out.png]"""
import json, math, random, subprocess, sys, functools
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

HERE = Path(__file__).parent
W, H, UP, FPS = 270, 480, 4, 24           # tiny canvas, scaled up = chunky pixels
PAPER = (12, 22, W - 12, H - 22)
STYLES = {  # art taste: paper, ink, pattern, jiggle
    "wiggly":   dict(paper="#faf8f0", ink="#1b1c4b", desk="#d9d6cf", wiggle=8, amp=1.3, shake=1.0, bold=0, bg="", speckle=.55),
    "chalk":    dict(paper="#234539", ink="#f3f1e2", desk="#8a5a35", wiggle=6, amp=1.6, shake=.5, bold=0, bg="dust", speckle=0),
    "notebook": dict(paper="#fdfcf5", ink="#22306e", desk="#c9b79c", wiggle=6, amp=1.1, shake=.7, bold=-1, bg="lines", speckle=0),
    "zine":     dict(paper="#ffe14d", ink="#17121c", desk="#f2503b", wiggle=12, amp=2.0, shake=2.0, bold=1, bg="dots", speckle=.8),
    "night":    dict(paper="#17163a", ink="#f4efd9", desk="#0b0a1f", wiggle=5, amp=1.1, shake=.4, bold=0, bg="stars", speckle=.25),
}
COL = dict(red="#f2455c", maroon="#a51d5b", orange="#f58433", yellow="#f7c92f", blue="#1f6fd6",
           teal="#1fd6bd", green="#3fb53a", pink="#e83fb0", white="#ffffff", skin="#f3c14b", brown="#8a4b2a")
CARDS = [("orange", "yellow", "#1b1c4b"), ("pink", "blue", "#f7e94a"), ("teal", "green", "#b3122f"),
         ("red", "orange", "#fff27a"), ("blue", "#174a9c", "#f7e94a"), ("green", "#2a8a2a", "#fff27a")]
PALETTES = {  # colour taste: remaps the named colours everywhere, art and chorus cards alike
    "classic": {},
    "candy":  dict(red="#ff5d8f", maroon="#c94fa0", orange="#ffa26b", yellow="#ffe07a", blue="#6aa8ff", teal="#7ee8d3", green="#8fdc7c", pink="#ff8fd0", skin="#ffcf9e",
                   cards=[("pink","#ffc2e6","#5a2a7a"),("teal","#c4fff1","#c2307a"),("yellow","orange","#5a2a7a"),("blue","#b5d3ff","#4a1d6e")]),
    "sunset": dict(red="#e4433f", maroon="#7a1f4f", orange="#ff8a3d", yellow="#ffc857", blue="#5a3d9a", teal="#f49d9d", green="#b5843c", pink="#d64a8a", skin="#eeb36b",
                   cards=[("maroon","red","#ffd98a"),("orange","yellow","#5b1540"),("blue","pink","#ffe0a3"),("red","orange","#fff0b8")]),
    "neon":   dict(red="#ff2e63", maroon="#8a2be2", orange="#ff7b00", yellow="#f5ff3b", blue="#2563ff", teal="#00f5d4", green="#39ff14", pink="#ff2bd6", skin="#ffd23f",
                   cards=[("#120f2d","pink","#00f5d4"),("#120f2d","blue","#f5ff3b"),("#120f2d","maroon","#39ff14"),("pink","#120f2d","#f5ff3b")]),
    "earthy": dict(red="#b5452f", maroon="#7b3b36", orange="#d08a3e", yellow="#e2bd5b", blue="#3f6b7d", teal="#8bb29b", green="#6b7f3a", pink="#c97b76", skin="#dca86a",
                   cards=[("green","#8d9f55","#fbf1d3"),("red","orange","#fbf1d3"),("blue","teal","#fbf1d3"),("yellow","orange","#4a2723")]),
    "mono":   dict(red="#d6312b", maroon="#4a4a4a", orange="#a8a8a8", yellow="#e2e2e2", blue="#7a7a7a", teal="#c4c4c4", green="#8f8f8f", pink="#d6312b", skin="#f4f4f4", brown="#5a5a5a",
                   cards=[("#111111","#3a3a3a","#ffffff"),("#ffffff","#d5d5d5","#111111"),("#d6312b","#a81f1a","#ffffff")]),
}

def deva(t): return any("\u0900" <= c <= "\u097f" for c in t)

@functools.lru_cache(None)
def font(kind, size):
    return ImageFont.truetype(str(HERE / "fonts" / f"{kind}.ttf"), size)

def font_for(text, size, loud=False):
    return font("devanagari" if deva(text) else ("loud" if loud else "latin"), size)

class Pen:
    """Everything the art can be made of. Coordinates are canvas pixels (270 x 480)."""
    def __init__(s, img, st):
        s.d, s.st = ImageDraw.Draw(img), st; s.d.fontmode = "1"
    def c(s, n): return s.st.get(n) or COL.get(n, n)
    def line(s, pts, color="ink", w=3):
        pts = [tuple(p) for p in pts]; w = max(1, w + s.st["bold"]); s.d.line(pts, s.c(color), w)
        if w > 2:
            r = w / 2 - .5
            for x, y in pts: s.d.ellipse((x-r, y-r, x+r, y+r), s.c(color))
    def curve(s, pts, color="ink", w=3): s.line(smooth(pts), color, w)
    def blob(s, pts, fill, outline="ink", w=3):
        p = smooth(pts, True); s.d.polygon([tuple(a) for a in p], s.c(fill))
        if outline: s.line(p + p[:1], outline, w)
    def poly(s, pts, fill, outline="ink", w=3):
        s.d.polygon([tuple(a) for a in pts], s.c(fill))
        if outline: s.line(list(pts) + [pts[0]], outline, w)
    def oval(s, x, y, rx, ry, fill=None, outline="ink", w=3):
        s.d.ellipse((x-rx, y-ry, x+rx, y+ry), s.c(fill) if fill else None, s.c(outline) if outline else None, w)
    def text(s, x, y, t, size=16, color="ink", loud=False):
        room = PAPER[2]-PAPER[0]-24                       # keep lettering on the paper, whatever the agent asked for
        while size > 9 and font_for(t, size, loud).getlength(t) > room: size -= 1
        h = font_for(t, size, loud).getlength(t)/2
        s.d.text((min(max(x, PAPER[0]+12+h), PAPER[2]-12-h), y), t, s.c(color), font_for(t, size, loud), anchor="mm")
    def heart(s, x, y, r=7, fill="red"):
        s.poly([(x+r*.0625*16*math.sin(a)**3, y-r*.0625*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)))
                for a in np.linspace(0, 2*math.pi, 24, False)], fill, "ink", 2)
    def star(s, x, y, r=8, fill="yellow"):
        s.poly([(x+(r if i%2 == 0 else r*.4)*math.sin(i*math.pi/5), y-(r if i%2 == 0 else r*.4)*math.cos(i*math.pi/5)) for i in range(10)], fill, "ink", 2)
    def rays(s, x, y, r1, r2, n=12, color="yellow", w=3):
        for i in range(n):
            a = 2*math.pi*i/n; s.line([(x+r1*math.cos(a), y+r1*math.sin(a)), (x+r2*math.cos(a), y+r2*math.sin(a))], color, w)
    def limb(s, pts, color, w):
        s.line(pts, "ink", w+5); s.line(pts, color, w)
    def person(s, x, y, scale=1, shirt="blue", pants="maroon", hair="short", skin="skin", face="happy",
               left=(200, 200), right=(-20, -20), legs=True, look=0, hair_color=None):
        """x,y = middle of head. left/right = (upper-arm, forearm) angles in degrees: 0 right, 90 up, 180 left, 270 down."""
        k = scale; r = 25*k; hc = hair_color or "#1b1c4b"
        if hair == "long": s.blob([(x-r*1.15,y-r*.5),(x,y-r*1.35),(x+r*1.15,y-r*.5),(x+r*1.4,y+r*2),(x,y+r*1.8),(x-r*1.4,y+r*2)], hc)
        sh, hip = y+r*1.55, y+r*4.1
        if legs:
            for sg in (-1, 1):
                s.limb([(x+sg*r*.42, hip), (x+sg*r*.6, hip+r*2.2)], pants, int(15*k))
                s.oval(x+sg*r*.85, hip+r*2.45, r*.55, r*.27, "ink", "ink")
        s.limb([(x, y+r*.8), (x, sh)], skin, int(9*k))
        s.blob([(x-r*.95,sh-r*.1),(x,sh-r*.25),(x+r*.95,sh-r*.1),(x+r*.8,hip),(x,hip+r*.15),(x-r*.8,hip)], shirt)
        s.oval(x, y, r*.95, r*1.1, skin)
        if hair == "long": s.blob([(x-r*.98,y-r*.1),(x-r*.7,y-r*1.05),(x,y-r*1.3),(x+r*.7,y-r*1.05),(x+r*.98,y-r*.1),(x+r*.3,y-r*.65),(x-r*.4,y-r*.6)], hc)
        elif hair == "short": s.poly([(x-r,y-r*.1),(x-r*1.02,y-r*.9),(x-r*.45,y-r*1.35),(x-r*.2,y-r*1.2),(x+r*.1,y-r*1.5),(x+r*.4,y-r*1.2),(x+r*.95,y-r*1.0),(x+r,y-r*.1),(x+r*.7,y-r*.6),(x,y-r*.7),(x-r*.7,y-r*.55)], hc)
        elif hair == "bun":
            s.oval(x, y-r*1.45, r*.45, r*.4, hc); s.blob([(x-r,y-r*.2),(x-r*.6,y-r*1.1),(x+r*.6,y-r*1.1),(x+r,y-r*.2),(x,y-r*.7)], hc)
        s.face(x+look*r*.18, y, r, face)
        for sg, (a, b) in ((-1, left), (1, right)):      # arms last, so they can cross the body or face
            p = [(x+sg*r*.85, sh+r*.15)]
            for ang in (a, b): p.append((p[-1][0]+r*1.25*math.cos(math.radians(ang)), p[-1][1]-r*1.25*math.sin(math.radians(ang))))
            s.limb(p, shirt, int(10*k)); s.oval(*p[-1], 6.5*k, 6.5*k, skin)
    def face(s, x, y, r, mood):
        e, m, ink = r*.38, y+r*.45, "#1b1c4b"
        def dots(rr=.1):
            for sg in (-1, 1): s.oval(x+sg*e, y-r*.05, max(2, r*rr), max(2, r*rr*1.3), ink, None)
        def arc(sg, yy, h):  s.curve([(x+sg*e-r*.2, yy), (x+sg*e, yy-h), (x+sg*e+r*.2, yy)], ink, 2)
        for sg in (-1, 1): s.oval(x+sg*r*.6, y+r*.28, r*.17, r*.1, "red", None)
        if mood in ("happy", "love"):
            for sg in (-1, 1): s.heart(x+sg*e, y-r*.08, r*.28) if mood == "love" else arc(sg, y, r*.22)
            s.blob([(x-r*.42,m-r*.1),(x,m-r*.02),(x+r*.42,m-r*.1),(x,m+r*.38)], "white", ink, 2)
        elif mood == "angry":
            dots(); [s.line([(x+sg*r*.65, y-r*.42), (x+sg*r*.15, y-r*.2)], ink, 3) for sg in (-1, 1)]
            s.blob([(x-r*.35,m+r*.25),(x,m-r*.08),(x+r*.35,m+r*.25),(x,m+r*.3)], "red", ink, 2)
        elif mood == "sad":
            dots(); s.curve([(x-r*.3, m+r*.2), (x, m), (x+r*.3, m+r*.2)], ink, 2); s.blob([(x+e,y+r*.15),(x+e+r*.14,y+r*.42),(x+e-r*.14,y+r*.42)], "blue", None)
        elif mood == "shock":
            for sg in (-1, 1): s.oval(x+sg*e, y-r*.1, r*.25, r*.3, "white", ink, 2); s.oval(x+sg*e, y-r*.1, 2, 2, ink, None)
            s.oval(x, m+r*.12, r*.17, r*.24, "maroon", ink, 2)
        elif mood == "smug":
            for sg in (-1, 1): s.line([(x+sg*e-r*.22, y-r*.1), (x+sg*e+r*.22, y-r*.1)], ink, 3); s.oval(x+sg*e+r*.08, y, 2, 2, ink, None)
            s.curve([(x-r*.2, m+r*.1), (x+r*.1, m+r*.14), (x+r*.42, m-r*.1)], ink, 2)
        elif mood == "sleep":
            for sg in (-1, 1): arc(sg, y-r*.1, -r*.16)
            s.oval(x, m+r*.05, r*.1, r*.12, "maroon", ink, 2)
        else: dots(); s.line([(x-r*.25, m), (x+r*.25, m)], ink, 2)

def smooth(pts, closed=False, n=7):
    P = [np.array(p, float) for p in pts]; out = []; L = len(P)
    if L < 3: return [tuple(p) for p in P]
    g = (lambda i: P[i % L]) if closed else (lambda i: P[min(max(i, 0), L-1)])
    for i in range(L if closed else L-1):
        a, b, c, d = g(i-1), g(i), g(i+1), g(i+2)
        for t in np.linspace(0, 1, n, False):
            out.append(tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)))
    return out if closed else out + [tuple(P[-1])]

SHAPES = ("line","curve","blob","poly","oval","text","heart","star","rays","limb","person")
def draw_art(pen, art):
    for item in art:
        a = dict(item); kind = a.pop("do")
        if kind not in SHAPES: raise ValueError(f"unknown art shape {kind!r}; use one of {SHAPES}")
        getattr(pen, kind)(**a)

def wrap(words, size, width):
    sp, rows, x = size*.3, [[]], 0
    for i, w in enumerate(words):
        f = font_for(w["text"], size, w.get("hl")); wl = max(f.getlength(w["text"]), f.getbbox(w["text"])[2])
        if wl > width: return None
        if rows[-1] and (x + wl > width or w.get("br")): rows.append([]); x = 0
        rows[-1].append((i, x, wl)); x += wl + sp
    return rows

def layout(words, box):
    x0, y0, x1, y1 = box
    for size in range(58, 11, -1):
        rows = wrap(words, size, x1-x0)
        if rows and len(rows)*size*1.12 <= y1-y0: break
    else: raise ValueError("too many words in one scene: " + " ".join(w["text"] for w in words))
    return size, {i: (x0+x, y0+size*1.12*(r+.5), wl) for r, row in enumerate(rows) for i, x, wl in row}

def base(scene, st, seed):
    img = Image.new("RGB", (W, H), st["paper"]); d = ImageDraw.Draw(img); r = random.Random(5); mix = lambda k: tuple(
        int(int(st["paper"][i:i+2], 16)*(1-k) + int(st["ink"][i:i+2], 16)*k) for i in (1, 3, 5))
    if st["bg"] == "lines":
        for y in range(44, H, 18): d.line((0, y, W, y), "#a9c6e8")
        d.line((34, 0, 34, H), "#ee9a9a", 2)
    elif st["bg"] == "dots":
        for y in range(H//2, H, 7):
            for x in range((y % 2)*4, W, 7): q = 3*(y-H/2)/(H/2); d.ellipse((x-q, y-q, x+q, y+q), mix(.13))
    elif st["bg"] == "dust":
        for _ in range(60): x, y = r.randrange(W), r.randrange(H); d.line((x, y, x+r.randrange(10, 50), y+r.randrange(-6, 6)), mix(.07), 2)
    elif st["bg"] == "stars":
        for _ in range(70): x, y = r.randrange(W), r.randrange(H); d.rectangle((x, y, x+r.randrange(2), y+r.randrange(2)), mix(.6))
    return img, Pen(img, st), random.Random(seed)

def draw_verse(scene, shown, st):
    img, pen, rnd = base(scene, st, 1)
    draw_art(pen, scene.get("art", []))
    size, pos = layout(scene["words"], scene.get("text_box", [26, 38, W-26, 205]))
    for i, w in enumerate(scene["words"][:shown]):
        x, y, wl = pos[i]
        dark = int(st["paper"][3:5], 16) < 110           # dark paper: colour the word itself, a swipe would swallow it
        if w.get("hl") and not dark:                     # marker swipe behind loud words
            pen.line([(x+2+j*(wl-4)/6, y+(-1)**j*size*.17) for j in range(7)], w["hl"], int(size*.62))
        f = font_for(w["text"], size, w.get("hl"))
        pen.d.text((x, y), w["text"], pen.c((w["hl"] if dark else "#1b1c4b") if w.get("hl") else w.get("color", "ink")), f, anchor="lm")
    return img

def draw_card(scene, i, st):
    cards = st.get("cards", CARDS); bg, swirl, ink = cards[max(i, 0) % len(cards)]
    img, pen, rnd = base(scene, st, i); pen.d.rectangle((0, 0, W, H), pen.c(bg))
    pen.oval(W/2, H/2, 34, 44, swirl, None); pts = []
    for a in np.arange(0, 2*math.pi*7, .25):
        r = 20 + a*3.1 + rnd.uniform(-3, 3); pts.append((W/2+r*math.cos(a)*.85, H/2+r*math.sin(a)*1.25))
    pen.line(pts, swirl, 5)
    if i < 0: return img
    w = scene["words"][i]
    for size in range(150, 8, -2):                       # centre on real glyph bounds: Hindi overhangs its advance width
        f = font_for(w["text"], size, True); a, b, c, d = f.getbbox(w["text"], stroke_width=1)
        if c-a < W-64: break
    pen.d.text((W/2-(a+c)/2, H/2-(b+d)/2), w["text"], ink, f, stroke_width=1, stroke_fill=ink)
    return img

@functools.lru_cache(None)
def field(v, amp):                                       # smooth random warp = "boiling" line
    r = np.random.default_rng(v)
    f = [np.asarray(Image.fromarray(r.uniform(-amp, amp, (H//11, W//11)).astype("f4")).resize((W, H), Image.BICUBIC)) for _ in (0, 1)]
    yy, xx = np.mgrid[:H, :W]
    return np.clip(np.rint(yy+f[0]), 0, H-1).astype(int), np.clip(np.rint(xx+f[1]), 0, W-1).astype(int)

def finish(img, st, v, speckle):
    a = np.asarray(img)[field(v, st["amp"])].copy()
    x0, y0, x1, y1 = PAPER; yy, xx = np.mgrid[:H, :W]
    rgb = lambda c: np.array([int(c[i:i+2], 16) for i in (1, 3, 5)], "u1")
    if speckle:
        dx = np.minimum(xx-x0, x1-xx)/26; dy = np.minimum(yy-y0, y1-yy)/26
        edge = np.clip(1-dx, 0, 1)**2 + np.clip(1-dy, 0, 1)**2
        a[np.random.default_rng(90+v).random((H, W)) < edge*st["speckle"]] = rgb(st["ink"])
    out = (xx < x0) | (xx >= x1) | (yy < y0) | (yy >= y1)
    a[out] = rgb(st["desk"]); a[out & ((xx+yy) % 4 == 0) & (yy % 2 == 0)] = rgb(st["ink"])
    rim = out & (xx >= x0-2) & (xx < x1+3) & (yy >= y0-2) & (yy < y1+4); a[rim] = rgb(st["ink"])
    return Image.fromarray(a)

class Video:
    def __init__(s, path):
        s.dir = Path(path).resolve().parent; s.p = json.loads(Path(path).read_text("utf8"))
        s.st = {**STYLES[s.p.get("style", "wiggly")], **PALETTES[s.p.get("palette", "classic")]}
        if not features.check("raqm"): print("WARNING: Pillow has no raqm; Hindi letters will not join correctly", file=sys.stderr)
        s.cuts = []                                      # (start, scene, words shown)
        for n, sc in enumerate(s.p["scenes"]):
            if sc["type"] not in ("verse", "cards"): raise ValueError(f"scene {n}: type must be verse or cards")
            s.cuts += [(w["start"], n, i) for i, w in enumerate(sc["words"])]
        if not s.cuts: raise ValueError("no words to show")
        if s.cuts[0][0] > .05: s.cuts.insert(0, (0, 0, -1))          # intro: art first, no words yet
        if s.cuts != sorted(s.cuts): raise ValueError("word start times go backwards; check the timings")
    @functools.lru_cache(60)
    def cell(s, cut, v):
        _, n, i = s.cuts[cut]; sc = s.p["scenes"][n]; card = sc["type"] == "cards"
        return finish(draw_card(sc, i, s.st) if card else draw_verse(sc, i+1, s.st), s.st, v, not card)
    def frame(s, t):
        cut = max([k for k, c in enumerate(s.cuts) if c[0] <= t+1e-6] or [0])
        im = s.cell(cut, int(t*s.st["wiggle"]) % 3).resize((W*UP, H*UP), Image.NEAREST)
        r = random.Random(cut); k = s.st["shake"]; age = t - s.cuts[cut][0]      # each cut = a "new take"
        ang = math.radians(r.uniform(-1.1, 1.1)*k + .25*k*math.sin(t*1.7)); z = 1/(1.035 + .02*max(0, 1-age/.12))
        dx, dy = r.uniform(-9, 9)*k + 4*k*math.sin(t*2.3), r.uniform(-9, 9)*k + 4*k*math.cos(t*1.9)
        c, q, X, Y = math.cos(ang)*z, math.sin(ang)*z, W*UP/2, H*UP/2
        return im.transform(im.size, Image.AFFINE, (c, q, X-c*X-q*Y+dx, -q, c, Y+q*X-c*Y+dy), Image.BILINEAR, fillcolor=s.st["desk"])
    def render(s, out, progress=lambda f: None):
        audio = s.dir / s.p["audio"]
        dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(audio)]))
        ff = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W*UP}x{H*UP}","-r",str(FPS),"-i","-",
             "-i",str(audio),"-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",out], stdin=subprocess.PIPE)
        n = math.ceil(dur*FPS)
        for f in range(n): ff.stdin.write(s.frame(f/FPS).tobytes()); progress((f+1)/n)
        ff.stdin.close()
        if ff.wait(): raise ValueError("ffmpeg failed")

if __name__ == "__main__":
    v = Video(sys.argv[1])
    if "--still" in sys.argv: k = sys.argv.index("--still"); v.frame(float(sys.argv[k+1])).save(sys.argv[k+2])
    else: v.render(sys.argv[2])
