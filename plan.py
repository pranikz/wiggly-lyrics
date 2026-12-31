"""Timed lyrics -> storyboard.  python plan.py lyrics.lrc|words.json song.mp3 project.json [--style wiggly|chalk|notebook|zine|night]
.lrc may have word tags (<mm:ss.xx>word). With line times only, word times are estimated from word length."""
import json, os, re, sys
from collections import Counter
from pathlib import Path
T = r"(\d+):(\d+(?:\.\d+)?)"
sec = lambda m: int(m[0])*60 + float(m[1])

def from_lrc(txt):
    rows = []
    for l in txt.splitlines():
        stamps = re.findall(rf"\[{T}\]", l); body = re.sub(r"\[[^\]]*\]", "", l).strip()
        rows += [(sec(m), body) for m in stamps]
    rows.sort(); lines = []
    for i, (t, body) in enumerate(rows):
        if not body: continue
        tags = re.findall(rf"<{T}>\s*([^<]+)", body)
        if tags: lines.append([{"text": x[2].strip(), "start": sec(x)} for x in tags if x[2].strip()]); continue
        ws = body.split(); end = rows[i+1][0] if i+1 < len(rows) else t+3
        span = min(end-t, .55*len(ws))*.92; tot = sum(len(w)+2 for w in ws); at = t; line = []
        for w in ws: line.append({"text": w, "start": round(at, 3)}); at += span*(len(w)+2)/tot
        lines.append(line)
    return lines

def storyboard(lines, per_scene=9):
    key = lambda l: re.sub(r"[^\w\u0900-\u097f ]", "", " ".join(w["text"] for w in l).lower())
    n = Counter(map(key, lines)); scenes = []
    for l in lines:
        kind = "cards" if n[key(l)] > 1 and len(l) <= 7 else "verse"        # repeated line = hook
        if scenes and scenes[-1]["type"] == kind and (kind == "cards" or len(scenes[-1]["words"])+len(l) <= per_scene):
            scenes[-1]["words"] += [{**l[0], "br": True}] + l[1:]
        else: scenes.append({"type": kind, "words": list(l)})
    for s in scenes:
        if s["type"] == "verse": s["idea"] = "TODO: one visual joke for these words"; s["art"] = []
    return scenes

if __name__ == "__main__":
    src, audio, out = sys.argv[1:4]
    style = sys.argv[sys.argv.index("--style")+1] if "--style" in sys.argv else "wiggly"
    txt = Path(src).read_text("utf8"); lines = json.loads(txt) if src.endswith(".json") else from_lrc(txt)
    if not lines: raise SystemExit("no timed lyrics found")
    p = {"audio": os.path.relpath(audio, Path(out).resolve().parent), "style": style, "scenes": storyboard(lines)}
    Path(out).write_text(json.dumps(p, ensure_ascii=False, indent=1), "utf8")
    print(f"{len(lines)} lines -> {len(p['scenes'])} scenes, {sum(s['type']=='verse' for s in p['scenes'])} need art")
