"""Wiggly Lyrics app.  python app.py  ->  http://127.0.0.1:8765   (runs only on your own computer)"""
import json, os, re, shutil, subprocess, sys, threading, traceback, urllib.parse, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw
import artist, plan, wiggly
try: import director, studio
except ImportError as e: raise SystemExit(f"cannot start: {e}\nRun pip install -r requirements.txt. On Linux also: sudo apt install libegl1 libgl1")

HERE = Path(__file__).parent; DATA = HERE/"projects"; PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
JOBS, LOCK = {}, threading.Lock()

class Bad(Exception): pass
def folder(pid):
    if not re.fullmatch(r"[0-9a-f]{12}", pid or "") or not (DATA/pid).is_dir(): raise Bad("project not found")
    return DATA/pid
def load(pid): return json.loads((folder(pid)/"project.json").read_text("utf8"))
def save(pid, p):
    t = folder(pid)/f"{uuid.uuid4().hex}.tmp"; t.write_text(json.dumps(p, ensure_ascii=False, indent=1), "utf8"); os.replace(t, folder(pid)/"project.json")   # never half-written
def poster(p): return p.get("engine") == "poster"
def video(path): return (studio if poster(json.loads(Path(path).read_text("utf8"))) else wiggly).Video(path)
def seconds(path): return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(path)]))

def job(pid, fn):
    with LOCK:
        if any(j["pid"] == pid and j["state"] == "running" for j in JOBS.values()): raise Bad("this project is already busy")
        jid = uuid.uuid4().hex[:12]; j = JOBS[jid] = {"pid": pid, "state": "running", "progress": 0, "message": "Starting", "drawn": 0}
    def step(f=None, m=None, drawn=0): j["drawn"] += drawn; j["progress"] = j["progress"] if f is None else f; j["message"] = m or j["message"]
    def run():
        try: fn(step); j["state"] = "done"
        except (artist.ArtistError, ValueError, Bad) as e: j.update(state="error", message=str(e))
        except Exception as e: traceback.print_exc(); j.update(state="error", message=f"{type(e).__name__}: {e}")
    threading.Thread(target=run, daemon=True).start(); return {"job": jid}

def options(_):
    return {"styles": {"poster": [studio.CORAL, studio.GOLD, studio.TEAL], **{k: [v["paper"], v["ink"], v["desk"]] for k, v in wiggly.STYLES.items()}},
            "poster_palettes": {k: [v[c] for c in ("coral","gold","cream","teal","plum","night")] for k, v in studio.PALETTES.items()},
            "palettes": {k: [v.get(c, wiggly.COL[c]) for c in ("red","orange","yellow","teal","blue","maroon")] for k, v in wiggly.PALETTES.items()},
            "humour": list(artist.HUMOUR), "claude": bool(shutil.which("claude")), "codex": bool(shutil.which("codex"))}

def lyrics_search(b):
    u = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": b["q"][:200]})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "wiggly-lyrics"}), timeout=20) as r: hits = json.load(r)
    except Exception as e: raise Bad(f"lyrics search failed: {e}")
    return [{"title": h.get("trackName"), "artist": h.get("artistName"), "duration": h.get("duration"), "synced": bool(h.get("syncedLyrics")),
             "text": h.get("syncedLyrics") or h.get("plainLyrics") or ""} for h in hits[:12] if h.get("syncedLyrics") or h.get("plainLyrics")]

def create(b):
    """Cut the chosen part of the song, line the words up with it, build the storyboard."""
    d = folder(b["id"]); src = next(d.glob("source.*")); start = max(0, float(b.get("start") or 0)); length = float(b.get("length") or 0)
    if b.get("lines"): lines = [[{"text": str(w["text"]), "start": float(w["start"])} for w in l] for l in b["lines"]]
    else: lines = plan.from_lrc(b.get("lyrics", ""))
    if not lines: raise Bad("these lyrics have no timings yet; use tap to sync")
    end = min(seconds(src), start+length) if length else seconds(src)
    if end <= start: raise Bad("the start time is after the end of the song")
    lines = [[{**w, "start": round(w["start"]-start, 3)} for w in l if start-.05 <= w["start"] < end] for l in lines]; lines = [l for l in lines if l]
    if not lines: raise Bad("no lyrics fall inside that part of the song")
    for l in lines: l[0]["start"] = max(0, l[0]["start"])
    big = b.get("style") == "poster"
    if not big and b.get("style") not in wiggly.STYLES or b.get("palette") not in (studio.PALETTES if big else wiggly.PALETTES): raise Bad("unknown style or palette")
    odd = studio.unreadable("".join(w["text"] for l in lines for w in l)) if big else []
    if odd: raise Bad(f"the poster lettering covers Hindi, Marathi and English only, and cannot draw: {' '.join(odd[:12])}")
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(start),"-to",str(end),"-i",str(src),"-vn","-ar","44100","-af",f"afade=t=out:st={max(0,end-start-.6)}:d=0.6",str(d/"clip.wav")], check=True)
    p = {"audio": "clip.wav", "style": b["style"], "palette": b["palette"], "humour": b.get("humour", "desi"), "taste": str(b.get("taste", ""))[:500], "scenes": plan.storyboard(lines)}
    if big: bpm, beat0 = studio.beat_of(d/"clip.wav"); p.update(engine="poster", poster_palette=b["palette"], bpm=bpm, beat0=beat0)
    for f in d.glob("sketch*.jpg"): f.unlink()
    save(b["id"], p); return p

def sketches(path, hist, best):
    """the agent's attempts in order, so you can see how it got there"""
    w = Image.new("RGB", (360*len(hist), 640))
    for n, (_, im) in enumerate(hist): w.paste(im.crop((360, 0, 720, 640)), (360*n, 0))
    ImageDraw.Draw(w).rectangle((360*best+3, 3, 360*best+356, 636), outline="#1fd6bd", width=7); w.save(path, quality=85)

def paint(b, only=None):
    pid = b["id"]; p = load(pid)
    if b.get("provider") not in artist.PROVIDERS: raise Bad("choose an AI first")
    s = {"key": b.get("key", "").strip(), "model": b.get("model", "").strip()}     # used for this call, never written to disk
    if b["provider"].endswith("_key") and not s["key"]: raise Bad("paste an API key first")
    looks = min(2, max(0, int(b.get("looks", 2)))); note = str(b.get("note", ""))[:500]
    def go(step):
        if poster(p):
            def keep(i, hist, best): sketches(folder(pid)/f"sketch{i}.jpg", hist, best); save(pid, p); step(drawn=1)
            return director.paint(p, b["provider"], s, p["humour"], p["taste"], only, note, step, keep, looks)
        artist.paint(p, b["provider"], s, p["humour"], p["taste"], only, note, step); save(pid, p)
    return job(pid, go)

def restyle(b):
    p = load(b["id"]); pals = studio.PALETTES if poster(p) else wiggly.PALETTES
    if not poster(p) and b.get("style") in wiggly.STYLES: p["style"] = b["style"]
    if b.get("palette") in pals: p["palette"] = b["palette"]
    if poster(p): p["poster_palette"] = p["palette"]
    save(b["id"], p); return p

def render(b):
    d = folder(b["id"])
    def go(step):
        video(d/"project.json").render(str(d/"tmp.mp4"), lambda f: step(f, "Rendering video")); (d/"tmp.mp4").replace(d/"video.mp4")
    return job(b["id"], go)

ROUTES = {"options": options, "lyrics": lyrics_search, "create": create, "paint": paint, "redo": lambda b: paint(b, [int(b["scene"])]), "restyle": restyle, "render": render,
          "project": lambda b: load(b["id"]), "models": lambda b: artist.models(b["provider"], b.get("key", "")), "job": lambda b: JOBS.get(b["job"]) or {"state": "error", "message": "job not found"}}

class Handler(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def local(s):                                     # refuse other websites and DNS tricks: this app can use your AI account
        host = s.headers.get("Host", ""); org = s.headers.get("Origin")
        return host in (f"127.0.0.1:{PORT}", f"localhost:{PORT}") and org in (None, f"http://{host}")
    def out(s, code, body, kind="application/json", extra={}):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        s.send_response(code); s.send_header("Content-Type", kind); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", "no-store")
        for k, v in extra.items(): s.send_header(k, v)
        s.end_headers()
        try: s.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError): pass      # browser closed the tab or skipped in the video
    def do_GET(s):
        if not s.local(): return s.out(403, {"error": "local use only"})
        u = urllib.parse.urlparse(s.path); q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path == "/": return s.out(200, (HERE/"index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/still":
                v = video(folder(q["id"])/"project.json"); n = int(q["scene"]); sc = v.p["scenes"]; w = sc[n]["words"]; at = w[-1]["start"]+.2
                if n+1 < len(sc): at = min(at, sc[n+1]["words"][0]["start"]-.01)
                b = BytesIO(); v.frame(at).resize((405, 720)).save(b, "PNG"); return s.out(200, b.getvalue(), "image/png")
            if u.path == "/sketches": return s.out(200, (folder(q["id"])/f"sketch{int(q['scene'])}.jpg").read_bytes(), "image/jpeg")
            if u.path == "/video":
                f = (folder(q["id"])/"video.mp4").read_bytes(); m = re.fullmatch(r"bytes=(\d+)-(\d*)", s.headers.get("Range", ""))
                if m and int(m[1]) < len(f):
                    a, z = int(m[1]), min(int(m[2] or len(f)-1), len(f)-1); return s.out(206, f[a:z+1], "video/mp4", {"Content-Range": f"bytes {a}-{z}/{len(f)}", "Accept-Ranges": "bytes"})
                return s.out(200, f, "video/mp4", {"Accept-Ranges": "bytes"})
        except (Bad, KeyError, ValueError, IndexError, OSError) as e: return s.out(400, {"error": str(e)})
        s.out(404, {"error": "not found"})
    def do_POST(s):
        if not s.local(): return s.out(403, {"error": "local use only"})
        u = urllib.parse.urlparse(s.path); n = int(s.headers.get("Content-Length", 0))
        if n > 150_000_000: s.close_connection = True; return s.out(413, {"error": "file is over 150 MB"})
        body = s.rfile.read(n)
        try:
            if u.path == "/api/song":
                pid = uuid.uuid4().hex[:12]; d = DATA/pid; d.mkdir(parents=True)
                ext = Path(dict(urllib.parse.parse_qsl(u.query)).get("name", "")).suffix.lower(); f = d/("source"+(ext if re.fullmatch(r"\.\w{1,5}", ext) else ".bin")); f.write_bytes(body)
                try: return s.out(200, {"id": pid, "duration": seconds(f)})
                except (subprocess.CalledProcessError, ValueError): shutil.rmtree(d); raise Bad("that file is not audio I can read")
            fn = ROUTES.get(u.path.removeprefix("/api/"))
            if not fn: return s.out(404, {"error": "not found"})
            s.out(200, fn(json.loads(body or b"{}")))
        except (Bad, artist.ArtistError, ValueError, KeyError, TypeError) as e: s.out(400, {"error": str(e) if not isinstance(e, KeyError) else f"missing {e}"})
        except Exception as e: traceback.print_exc(); s.out(500, {"error": f"{type(e).__name__}: {e}"})

if __name__ == "__main__":
    for t in ("ffmpeg", "ffprobe"):
        if not shutil.which(t): raise SystemExit(f"{t} is missing: install ffmpeg first")
    DATA.mkdir(exist_ok=True); print(f"Wiggly Lyrics is running: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
