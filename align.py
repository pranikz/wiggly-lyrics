"""Song + plain lyrics -> word timings.  python align.py song.mp3 lyrics.txt words.json --lang hi [--vocals]
Needs: pip install stable-ts  (and demucs for --vocals, which isolates the singing first: use it for loud music)"""
import argparse, json, subprocess, sys
from pathlib import Path
a = argparse.ArgumentParser(); a.add_argument("audio"); a.add_argument("lyrics"); a.add_argument("out")
a.add_argument("--lang", default="en"); a.add_argument("--model", default="large-v3"); a.add_argument("--vocals", action="store_true")
o = a.parse_args(); audio = o.audio
if o.vocals:
    subprocess.check_call([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", "stems", audio])
    audio = str(Path("stems/htdemucs") / Path(audio).stem / "vocals.wav")
import stable_whisper
text = "\n".join(l.strip() for l in Path(o.lyrics).read_text("utf8").splitlines() if l.strip())
res = stable_whisper.load_model(o.model).align(audio, text, language=o.lang, original_split=True)
if res is None: raise SystemExit("alignment failed: check --lang and that the lyrics match this recording")
lines = [[{"text": w.word.strip(), "start": round(w.start, 3)} for w in s.words if w.word.strip()] for s in res.segments]
Path(o.out).write_text(json.dumps([l for l in lines if l], ensure_ascii=False, indent=1), "utf8")
got, want = sum(map(len, lines)), len(text.split())
print(f"{got} words timed, lyrics have {want}" + ("" if got == want else "  <- check these by eye"))
