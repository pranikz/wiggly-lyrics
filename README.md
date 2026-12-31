# Wiggly Lyrics
Song in, animated lyric video out (1080x1920 MP4). Your AI writes the story and draws each scene as shapes; code does the rest. No image or video model is used.

## Run it
Needs Python 3.12+ and [ffmpeg](https://ffmpeg.org/download.html).

    python -m venv .venv
    .venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip
    .venv/bin/python app.py                        # Windows: .venv\Scripts\python

Open http://127.0.0.1:8765

On Linux the poster look also needs `sudo apt install libegl1 libgl1`.

## Your AI
| Choice | Setup |
|---|---|
| Claude, sign-in | Install Claude Code, run `claude` once and sign in |
| ChatGPT, sign-in | `npm i -g @openai/codex`, then `codex login` |
| Gemini (for Antigravity users) | API key from Google AI Studio |
| Claude or OpenAI key | Paste it. It is used for each request and never saved to disk |

The sign-in choices start the official tool on your own computer, for your own use. If you host this app for other people, use API keys: Anthropic does not let third-party apps run on users' Claude subscriptions. Antigravity sign-in is left out because Google staff have given conflicting answers on whether apps may use it. Claude Opus 5.6 (the default for Claude keys) requires 30-day data retention.

## Lyrics and timing
- `[mm:ss.xx]` lyrics work straight away; word times inside a line are estimated. `<mm:ss.xx>word` tags give exact words.
- Plain lyrics: use Tap to sync in the app. Works for any song or language.
- Automatic (optional): `pip install stable-ts`, then `python align.py song.mp3 lyrics.txt words.json --lang hi`. Not tested yet.
- Lettering covers Latin and Devanagari (Hindi, Marathi). Other scripts need a font added in `font_for()` in `wiggly.py`.

## Music
Use audio you own or have licensed. The app does not download from YouTube: its terms forbid it.

## Files
`app.py` server, `index.html` page, `artist.py` AI prompt, providers and checks, `plan.py` lyrics to scenes, `wiggly.py` renderer (styles and palettes are at the top), `demo/` original example.
Without the app: `python wiggly.py demo/project.json out.mp4`

## Two looks
**Poster** (default): painted scenes, sign-painter lettering, movement on the beat. The agent plans a story, sketches each scene, looks at the rendered picture and redraws it. "How hard should it try?" sets how many redraws: more looks better, takes longer and uses more of your AI allowance.
**Doodles** (wiggly, chalk, notebook, zine, night): the quicker first engine, drawn in one go.

The beat finder assumes a steady tempo; songs that speed up or slow down will drift.
- `kit.py` brushes, characters, cloth, lettering and print finish; `studio.py` draws JSON scenes, finds the beat and renders the MP4.
- `director.py` is the agent: it plans the film, sketches each scene, looks at the rendered picture, redraws it, then picks the best version.
- Without the app: `python studio.py project.json out.mp4`.

Fonts: Patrick Hand, Kalam and Permanent Marker (licences in `fonts/`), Yatra One (`LICENSE-yatra-one.txt`).
