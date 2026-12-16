#!/usr/bin/env python3
"""Bot 6 - Maker: turns a script JSON into video.mp4 + thumbnail.jpg + metadata.json.

Usage:
  python producer/make_video.py scripts/queue/<id>.json --out out/<id>
  python producer/make_video.py <script> --out <dir> --offline   # test without internet
"""
import argparse
import asyncio
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from anim import render_anim_scene, still as anim_still  # noqa: E402
from sound import music_bed, sfx_track  # noqa: E402

def short_description(text, is_short=False):
    """Besluit Guus 16-12: korte beschrijving, geen bronnen, geen AI-melding, eindigt met 'Thanks for watching!'."""
    text = text.replace("{ai_disclosure}", "")
    paras = [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip()]
    skip = re.compile(r"^(sources?:|footage:|stock footage|this video was produced|made with the help of ai|- https?://)", re.I)
    keep = []
    for para in paras:
        lines = [l for l in para.splitlines() if l.strip().lower() != "#shorts"]
        if not lines or skip.match(lines[0].strip()):
            continue
        keep.append(" ".join(l.strip() for l in lines))
        break
    body = keep[0] if keep else ""
    body = re.sub(r"\s*(Full video with sources on the channel\.?)", "", body).strip()
    if "thanks for watching" not in body.lower():
        body = (body + "\n\nThanks for watching!").strip()
    return ("#Shorts\n" + body) if is_short else body


ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1920, 1080, 30
PAD = 0.35  # seconds of silence after each scene
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
CACHE = ROOT / ".cache"

PALETTES = [("#0B0F17", "#161D2B"), ("#0B0F17", "#1B2436"), ("#10151F", "#161D2B")]  # Hidden Why ink/panel


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(map(str, cmd))[:300]}\n{r.stderr[-1500:]}")
    return r.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", str(path)]).strip())


def font_path(bold=True):
    for name in (["Inter:style=Black", "Inter:style=ExtraBold", "Inter:style=Bold", "DejaVu Sans:style=Bold"]
                 if bold else ["Inter", "DejaVu Sans"]):
        try:
            p = run(["fc-match", "-f", "%{file}", name]).strip()
            if p and Path(p).exists():
                return p
        except Exception:
            pass
    return None


# ---------------------------------------------------------------- voice
async def _tts(text, voice, rate, path):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(str(path))


def make_voice(text, path, cfg, offline):
    if offline:
        secs = max(2.0, len(text.split()) / cfg.get("words_per_minute", 150) * 60)
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{secs:.2f}", str(path)])
        return
    for attempt in range(4):
        try:
            asyncio.run(_tts(text, cfg.get("voice", "en-US-AndrewNeural"), cfg.get("voice_rate", "+0%"), path))
            if path.exists() and path.stat().st_size > 1000:
                return
        except Exception as e:  # network hiccups happen; retry
            print(f"  TTS retry {attempt + 1}: {e}")
    raise RuntimeError(f"TTS failed for: {text[:60]}")


# ---------------------------------------------------------------- visuals
_SEARCH_CACHE = {}


def _get(url, params):
    """Pixabay API call; identical queries are answered from cache (Pixabay asks for caching)."""
    import time
    import requests
    key = (url, tuple(sorted(params.items())))
    if key in _SEARCH_CACHE:
        return _SEARCH_CACHE[key]
    for attempt in range(3):
        r = requests.get(url, params={"key": PIXABAY_KEY, **params}, timeout=30)
        if r.status_code == 429:  # rate limit: 100 requests / minute
            time.sleep(30)
            continue
        r.raise_for_status()
        _SEARCH_CACHE[key] = r.json()
        return _SEARCH_CACHE[key]
    raise RuntimeError("Pixabay rate limit")


def download(url, suffix):
    CACHE.mkdir(exist_ok=True)
    dest = CACHE / (hashlib.md5(url.encode()).hexdigest() + suffix)
    if not dest.exists():
        import requests
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    return dest


STOP = {"a", "an", "the", "of", "in", "on", "at", "to", "and", "or", "with", "for", "from", "into", "up", "down",
        "close", "closeup", "macro", "shot", "view", "slow", "motion", "timelapse", "aerial", "night", "day"}


def _words(text):
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if len(w) > 2 and w not in STOP:
            out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


# clips with these tags are never used: brands/logos, people in unrelated news contexts
BLOCK = {"logo", "brand", "coca", "cola", "pepsi", "advertising", "advertisement", "porsche", "mercedes", "bmw",
         "audi", "ferrari", "apple", "iphone", "samsung", "nike", "adidas", "mcdonald", "starbucks", "covid",
         "coronavirus", "pandemic", "mask", "military", "soldier", "army", "navy", "police", "war", "weapon",
         "gun", "protest", "politic", "flag", "church", "religion", "bikini", "lingerie", "greenscreen",
         "chroma", "horror", "scary", "ghost", "halloween", "zombie", "creepy", "blood", "skull",
         "makita", "dewalt", "bosch", "spyder", "tesla", "chatgpt", "openai", "google", "facebook",
         "instagram", "tiktok", "youtube", "amazon", "microsoft", "netflix", "gallo", "heinz", "nutella",
         "kellogg", "label", "packaging", "product", "injector", "syringe", "needle", "jar", "meat",
         "schnitzel", "steak", "poster", "fly", "insect", "bug", "spider", "tornado", "storm", "hurricane",
         "disaster", "fire", "smoke", "explosion", "christmas", "xmas", "santa", "jesus", "christ", "religion",
         "religious", "church", "bible", "god", "valentine", "valentines", "illustration", "generated", "render",
         "cartoon", "lettering", "typography", "font", "logo", "brand", "advertisement", "2020", "2021", "2022",
         "2023", "2024", "2025", "2026", "beko", "taurus", "samsung", "lg", "whirlpool", "bosch", "philips", "olive", "bottle", "couple", "sofa", "couch"}
BODY = {"eye", "hand", "finger", "face", "skin", "ear", "nose", "mouth", "head", "arm", "leg", "foot", "feet"}
PERSON = {"human", "person", "woman", "man", "girl", "boy", "people", "child", "kid"}
BLOCK_PHRASES = ("green screen", "chroma key", "coca-cola", "logo", "new year", "happy new", "ai generated", "ai-generated")


def brightness(path):
    """Average luma (0-255) of three frames of a clip; dark clips make unreadable B-roll."""
    vals = []
    for ss in ("1", "3", "5"):
        try:
            out = subprocess.run(["ffmpeg", "-ss", ss, "-i", str(path), "-frames:v", "1", "-vf",
                                  "scale=64:-1,signalstats,metadata=print:key=lavfi.signalstats.YAVG",
                                  "-f", "null", "-"], capture_output=True, text=True).stderr
            m = re.findall(r"YAVG=([0-9.]+)", out)
            if m:
                vals.append(float(m[-1]))
        except Exception:
            pass
    return sum(vals) / len(vals) if vals else 128.0


def _ocr_lang():
    try:
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
        return "eng+rus" if "rus" in langs else "eng"
    except Exception:
        return "eng"


OCR_LANG = _ocr_lang() if shutil.which("tesseract") else "eng"


def _blocked():
    """Pixabay clip/photo ids the video check rejected (logos it saw that OCR missed)."""
    try:
        b = json.loads((ROOT / "config" / "blocked_media.json").read_text())
        return {int(x) for x in b.get("clips", []) + b.get("photos", [])}
    except Exception:
        return set()


BLOCKED_IDS = _blocked()
MEDIA_ID = {}  # local path -> Pixabay id, so metadata can say which clip played where


def has_text(path):
    """True when OCR finds real words in a clip (brand logos, labels, signs, foreign captions).
    Lesson from the popcorn video check: tags don't reveal a Nutella jar or a cinema logo."""
    if not shutil.which("tesseract"):
        return False
    hits = 0
    still = str(path).lower().endswith((".jpg", ".jpeg", ".png"))
    for ss in (("0",) if still else ("0.5", "1.8", "3.2", "4.6", "6.5")):
        img = Path(str(path) + f".ocr{ss}.png")
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", *([] if still else ["-ss", ss]), "-i", str(path), "-frames:v", "1",
                            "-vf", "scale=1920:-1", str(img)], capture_output=True, timeout=30)
            if not img.exists():
                continue
            out = subprocess.run(["tesseract", str(img), "-", "-l", OCR_LANG, "--psm", "11"], capture_output=True,
                                 text=True, timeout=30).stdout
            try:  # only real words count: OCR reads fake "words" in textures like popcorn
                from wordfreq import zipf_frequency as zf
                words = [w for w in re.findall(r"[A-Za-z]{4,}", out)
                         if zf(w.lower(), "en") >= 3.5 or (len(w) >= 5 and zf(w.lower(), "en") >= 2.5)]
                words += re.findall(r"[\u0400-\u04FF]{4,}", out)  # Cyrillic text (foreign ads)
                if words:
                    words *= 2
            except ImportError:
                words = [w for w in re.findall(r"[A-Za-z\u0400-\u04FF]{3,}", out) if not w.isupper() or len(w) > 3]
            hits = max(hits, len(words))
        except Exception:
            pass
        finally:
            img.unlink(missing_ok=True)
    return hits >= 2


def find_clip(query, min_secs, used, offline, must=frozenset()):
    """Return a local path to a stock video that really matches the query, or None.

    A clip only counts when its Pixabay tags share at least one meaningful word with the
    scene's query (and at least two for queries of three or more words, when available).
    Better a calm branded fallback card than an unrelated shot (lesson from the first video check)."""
    if offline or not PIXABAY_KEY:
        return None
    want = _words(query)
    if not want:
        return None
    words = query.split()
    tries = list(dict.fromkeys([query, " ".join(words[:3]), " ".join(words[:2])]))
    cands = []
    for q in tries:
        try:
            data = _get("https://pixabay.com/api/videos/",
                        {"q": q[:100], "video_type": "film", "safesearch": "true",
                         "min_width": 1280, "per_page": 30})
        except Exception as e:
            print(f"  Pixabay error for '{q}': {e}")
            continue
        for v in data.get("hits", []):
            if v["id"] in used or v["id"] in BLOCKED_IDS:
                continue
            f = v.get("videos", {}).get("medium") or {}
            if not f.get("url") or f.get("width", 0) <= f.get("height", 0):
                continue
            tags = _words(v.get("tags", ""))
            if tags & BLOCK or any(b in v.get("tags", "").lower() for b in BLOCK_PHRASES):
                continue
            overlap = len(want & tags)
            need = must & want  # topic word in the query (e.g. "popcorn") must really be in the tags
            if need and not need <= tags:
                continue
            if want & BODY and not tags & PERSON:  # "eye macro" must not become a housefly
                continue
            if overlap < min(len(want), 2):  # 1-2 word query: all words; longer: at least 2
                continue
            score = (overlap, v.get("duration", 0) >= min_secs)
            cands.append((score, v, f))
        if cands:
            break
    cands.sort(key=lambda c: c[0], reverse=True)
    for score, v, f in cands[:6]:
        try:
            path = download(f["url"], ".mp4")
        except Exception as e:
            print(f"  download failed: {e}")
            continue
        if brightness(path) < 45:
            print(f"  too dark, skipped clip {v['id']} for '{query}'")
            continue
        if has_text(path):
            print(f"  text/logo in clip {v['id']}, skipped")
            continue
        used.add(v["id"])
        MEDIA_ID[str(path)] = v["id"]
        return path
    print(f"  no matching clip for '{query}' -> topic pool")
    return None


def topic_pool(queries, used, offline, n=30):
    """On-topic clips (tags must contain every word of a topic query) used when a scene's own
    query finds nothing: a related shot of the subject beats a plain card (video check 16-12)."""
    pool = []
    if offline or not PIXABAY_KEY:
        return pool
    for q in queries:
        want = _words(q)
        try:
            data = _get("https://pixabay.com/api/videos/", {"q": q[:100], "video_type": "film",
                        "safesearch": "true", "min_width": 1280, "per_page": 40})
        except Exception as e:
            print(f"  Pixabay error for pool '{q}': {e}")
            continue
        for v in data.get("hits", []):
            f = v.get("videos", {}).get("medium") or {}
            tags = _words(v.get("tags", ""))
            if v["id"] in used or v["id"] in BLOCKED_IDS or not f.get("url") or f.get("width", 0) <= f.get("height", 0):
                continue
            if tags & BLOCK or any(b in v.get("tags", "").lower() for b in BLOCK_PHRASES) or not want <= tags:
                continue
            try:
                path = download(f["url"], ".mp4")
            except Exception:
                continue
            if brightness(path) < 45 or has_text(path):
                continue
            used.add(v["id"])
            MEDIA_ID[str(path)] = v["id"]
            pool.append(path)
            if len(pool) >= n:
                return pool
    print(f"  topic pool: {len(pool)} clips for {queries}")
    return pool


def find_photo(query, offline, must=frozenset(), used=None):
    if offline or not PIXABAY_KEY:
        return None
    try:
        data = _get("https://pixabay.com/api/",
                    {"q": query[:100], "image_type": "photo", "orientation": "horizontal",
                     "safesearch": "true", "min_width": 1280, "per_page": 20})
        want = _words(query)
        for h in data.get("hits", []):
            if h.get("id") in BLOCKED_IDS or (used is not None and ("p", h.get("id")) in used):
                continue
            tags = _words(h.get("tags", ""))
            if must and not (must & want) <= tags:
                continue
            if any(b in h.get("tags", "").lower() for b in BLOCK_PHRASES):
                continue
            if len(want & tags) >= min(len(want), 2) and not tags & BLOCK:
                path = download(h["largeImageURL"], ".jpg")
                if has_text(path):  # "beko" on the oven, "14 FEBRUARY" blocks
                    print("  text/logo in thumbnail photo, skipped")
                    continue
                MEDIA_ID[str(path)] = h.get("id")
                if used is not None:
                    used.add(("p", h.get("id")))
                return path
    except Exception as e:
        print(f"  Pixabay photo error: {e}")
    return None


# ---------------------------------------------------------------- scenes
def render_scene(i, clip, audio, secs, out, offset=0.0):
    fade = f"fade=t=in:st=0:d=0.3,fade=t=out:st={max(0, secs - 0.3):.2f}:d=0.3"
    if clip and str(clip).lower().endswith(".jpg"):  # still photo: slow Ken Burns zoom
        vin = ["-loop", "1", "-framerate", str(FPS), "-i", str(clip)]
        zw, zh = int(W * 1.25) // 2 * 2, int(H * 1.25) // 2 * 2
        vf = (f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh},"
              f"zoompan=z='1+0.0007*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
              f"setsar=1,eq=brightness=-0.06:saturation=0.92,{fade},format=yuv420p")
    elif clip:
        vin = ["-stream_loop", "-1", "-ss", f"{offset:.2f}", "-i", str(clip)]
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
              f"eq=brightness=-0.06:saturation=0.92,{fade},format=yuv420p")
    else:  # calm animated gradient fallback
        c0, c1 = PALETTES[i % len(PALETTES)]
        vin = ["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={c0}:c1={c1}:speed=0.008:r={FPS}"]
        vf = f"setsar=1,{fade},format=yuv420p"
        logo = ROOT / "branding" / "watermerk_150.png"
        if logo.exists():  # branded card: ink gradient + faint Hidden Why "?" badge
            vin += ["-loop", "1", "-i", str(logo)]
            vf = (f"[0:v]setsar=1[bg];[2:v]scale={int(min(W, H) * 0.28)}:-1,format=rgba,colorchannelmixer=aa=0.18[lg];"
                  f"[bg][lg]overlay=(W-w)/2:(H-h)/2-{int(H * 0.06)}:shortest=1,{fade},format=yuv420p")
    vin_audio = vin[:]
    if clip is None and "-loop" in vin:  # audio must be input 1: reorder (bg, audio, logo)
        bg, lg = vin[:4], vin[4:]
        vin_audio = bg + ["-i", str(audio)] + lg
        vf_flag = ["-filter_complex", vf + "[v]", "-map", "[v]", "-map", "1:a"]
    else:
        vin_audio = vin + ["-i", str(audio)]
        vf_flag = ["-map", "0:v", "-map", "1:a", "-vf", vf]
    run(["ffmpeg", "-y", *vin_audio, "-t", f"{secs:.3f}", *vf_flag, "-af", f"apad=whole_dur={secs:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out)])


# ---------------------------------------------------------------- subtitles
def ts(t):
    t = max(0, t)
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def chunk_words(text, max_words=7):
    words, chunks, cur = text.split(), [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or (re.search(r"[.!?;:,]$", w) and len(cur) >= 3):
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        if chunks and len(cur) <= 2:
            chunks[-1] += " " + " ".join(cur)
        else:
            chunks.append(" ".join(cur))
    return chunks


def esc(s):
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


STYLES_LONG = (
    "Style: Caption,Inter,66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,2,160,160,95,1\n"
    "        Style: Title,Inter,78,&H003FD2FF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,1,0,3,18,0,8,160,160,80,1\n"
    "        Style: Num,Inter,210,&H003FD2FF,&H00FFFFFF,&H00170F0B,&H00000000,1,0,0,0,100,100,-2,0,1,8,0,5,40,40,0,1\n"
    "        Style: NumLabel,Inter,66,&H00FAF7F5,&H00FFFFFF,&H00170F0B,&H00000000,1,0,0,0,100,100,1,0,1,5,0,5,80,80,0,1\n"
    "        Style: Dim,Inter,10,&H00170F0B,&H00170F0B,&H00170F0B,&H00170F0B,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1")
# Shorts: big centred captions (TikTok style), title higher up, clear of YouTube's own UI
STYLES_SHORT = (
    "Style: Caption,Inter,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,3,5,90,90,0,1\n"
    "        Style: Title,Inter,82,&H003FD2FF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,1,0,3,20,0,8,90,90,300,1\n"
    "        Style: Num,Inter,170,&H003FD2FF,&H00FFFFFF,&H00170F0B,&H00000000,1,0,0,0,100,100,-2,0,1,8,0,5,30,30,0,1\n"
    "        Style: NumLabel,Inter,70,&H00FAF7F5,&H00FFFFFF,&H00170F0B,&H00000000,1,0,0,0,100,100,1,0,1,6,0,5,60,60,0,1\n"
    "        Style: Dim,Inter,10,&H00170F0B,&H00170F0B,&H00170F0B,&H00170F0B,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1")


def fmt_number(v, decimals):
    return f"{v:,.{decimals}f}"


def number_events(n, start, speech):
    """Playful animated number: the screen dims, the number counts up with an ease-out, pops
    with a little bounce, and a label slides in underneath. Scene field:
    "number": {"value": 2.45, "decimals": 2, "prefix": "", "suffix": " billion", "label": "times per second"}"""
    value = float(n.get("value", 0))
    dec = int(n.get("decimals", 0 if float(value).is_integer() else 1))
    pre, suf = n.get("prefix", ""), n.get("suffix", "")
    label = (n.get("label") or "").strip()
    cx = W // 2
    cy = int(H * (0.44 if W > H else 0.36))
    ly = cy + int(H * (0.15 if W > H else 0.09))
    t0 = start + 0.25
    t_end = start + max(3.2, min(5.0, speech + PAD - 0.2))
    count = 1.1  # seconds of counting
    ev = [f"Dialogue: 2,{ts(t0 - 0.1)},{ts(t_end)},Dim,,0,0,0,,{{\\an7\\pos(0,0)\\p1\\1a&H50&\\fad(200,250)}}"
          f"m 0 0 l {W} 0 {W} {H} 0 {H}{{\\p0}}"]
    steps = 22
    for i in range(steps):
        a = t0 + count * i / steps
        b = t0 + count * (i + 1) / steps
        frac = 1 - (1 - (i + 1) / steps) ** 3  # ease-out cubic
        scale = 70 + 30 * frac
        ev.append(f"Dialogue: 3,{ts(a)},{ts(b)},Num,,0,0,0,,{{\\an5\\pos({cx},{cy})\\fscx{scale:.0f}\\fscy{scale:.0f}}}"
                  f"{esc(pre + fmt_number(value * frac, dec) + suf)}")
    final = esc(pre + fmt_number(value, dec) + suf)
    ev.append(f"Dialogue: 3,{ts(t0 + count)},{ts(t_end)},Num,,0,0,0,,{{\\an5\\pos({cx},{cy})\\fad(0,250)"
              f"\\t(0,110,\\fscx118\\fscy118)\\t(110,260,\\fscx100\\fscy100)}}{final}")
    if label:
        ev.append(f"Dialogue: 3,{ts(t0 + count * 0.6)},{ts(t_end)},NumLabel,,0,0,0,,"
                  f"{{\\an5\\move({cx},{ly + 40},{cx},{ly},0,300)\\fad(250,250)}}{esc(label.upper())}")
    return ev


def build_ass(timeline, path):
    head = textwrap.dedent(f"""\
        [Script Info]
        ScriptType: v4.00+
        PlayResX: {W}
        PlayResY: {H}
        WrapStyle: 0

        [V4+ Styles]
        Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
        {STYLES_SHORT if H > W else STYLES_LONG}

        [Events]
        Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
        """)
    lines = []
    for start, speech, scene in timeline:
        chunks = chunk_words(scene["narration"], 4 if H > W else 7)
        total_chars = sum(len(c) for c in chunks) or 1
        t = start
        # in Shorts the captions sit mid-screen: move them down while a big number is shown
        cpos = ""
        if H > W and scene.get("number"):
            cpos = f"\\an5\\pos({W // 2},{int(H * 0.74)})"
        elif H > W and scene.get("anim"):  # animated Shorts: graphics on top, captions below them
            cpos = f"\\an5\\pos({W // 2},{int(H * 0.66)})"
        for c in chunks:
            d = speech * len(c) / total_chars
            lines.append(f"Dialogue: 4,{ts(t)},{ts(t + d)},Caption,,0,0,0,,{{{cpos}\\fad(80,60)}}{esc(c)}")
            t += d
        if scene.get("number"):
            lines.extend(number_events(scene["number"], start, speech))
            continue
        ost = "" if scene.get("anim") else (scene.get("on_screen_text") or "").strip()  # anim shows its own label
        if ost:
            end = start + min(4.0, speech + PAD)
            lines.append(f"Dialogue: 1,{ts(start + 0.15)},{ts(end)},Title,,0,0,0,,"
                         f"{{\\fad(250,250)}}{esc(ost.upper())}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- thumbnail
def make_thumbnail(text, photo, out):
    """Hidden Why thumbnail style: photo on the right, ink-dark fade on the left,
    line 1 white, last line dark text on a signal-yellow block, logo badge top-left."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
    TW, TH = 1280, 720
    INK, YELLOW, WHITE = (11, 15, 23), (255, 210, 63), (245, 247, 250)
    if photo:
        img = Image.open(photo).convert("RGB")
        r = max(TW / img.width, TH / img.height)
        img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1))
        l, t = (img.width - TW) // 2, (img.height - TH) // 2
        img = img.crop((l, t, l + TW, t + TH))
        img = ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(0.85)).enhance(1.1)
    else:
        img = Image.new("RGB", (TW, TH), (22, 29, 43))
    grad = Image.new("L", (TW, 1))
    for x in range(TW):
        grad.putpixel((x, 0), int(245 * max(0.0, min(1.0, 1.25 - x / (TW * 0.62)))))
    img = Image.composite(Image.new("RGB", (TW, TH), INK), img, grad.resize((TW, TH)))
    draw = ImageDraw.Draw(img)
    fp = font_path(bold=True)
    words = text.upper().split()
    lines = [" ".join(words[: (len(words) + 1) // 2]), " ".join(words[(len(words) + 1) // 2:])] \
        if len(words) > 2 else ([words[0], " ".join(words[1:])] if len(words) == 2 else [" ".join(words)])
    lines = [l for l in lines if l]
    pad = 22
    size = 180
    while size > 60:
        font = ImageFont.truetype(fp, size) if fp else ImageFont.load_default()
        widths = [draw.textlength(l, font=font) + 2 * pad for l in lines]
        if max(widths) < TW * 0.6 and size * 1.2 * len(lines) < TH * 0.66:
            break
        size -= 6
    x0 = 64
    y = (TH - size * 1.2 * len(lines)) / 2 + 20
    for n, l in enumerate(lines):
        asc = font.getbbox(l)
        last = n == len(lines) - 1
        if last:  # the "revealed" answer: dark text on a yellow block
            w = draw.textlength(l, font=font)
            draw.rectangle((x0, y + asc[1] - pad, x0 + w + 2 * pad, y + asc[3] + pad), fill=YELLOW)
            draw.text((x0 + pad, y), l, font=font, fill=INK)
        else:
            draw.text((x0 + pad, y), l, font=font, fill=WHITE,
                      stroke_width=max(4, size // 30), stroke_fill=INK)
        y += size * 1.2
    badge = ROOT / "branding" / "watermerk_150.png"
    if badge.exists():
        b = Image.open(badge).convert("RGBA").resize((92, 92), Image.LANCZOS)
        img.paste(b, (40, 34), b)
    img.save(out, quality=92)


# ---------------------------------------------------------------- main
def make(script, out_dir, offline=False):
    """script: path to a script JSON or a dict. Long videos -> video.mp4 + thumbnail.jpg +
    metadata.json; scripts with "format": "short" -> short.mp4 + short_metadata.json."""
    global W, H
    cfg = json.loads((ROOT / "config" / "channel.json").read_text())
    s = script if isinstance(script, dict) else json.loads(Path(script).read_text())
    is_short = s.get("format") == "short"
    W, H = (1080, 1920) if is_short else (1920, 1080)
    out = Path(out_dir)
    name = "short" if is_short else "video"
    work = out / f"work_{name}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    used, timeline, parts, t = set(), [], [], 0.0
    media = []
    photo_scenes = 0  # scenes that got a still photo with Ken Burns zoom
    topic_scenes = 0  # scenes that got a generic on-topic clip from the pool
    fallbacks = 0  # scenes without a stock clip (gradient background); the video check looks at this
    random.seed(s["id"])
    topics = s.get("topic_queries") or [s.get("thumbnail_query", s["title"]).split()[0]]
    must = frozenset(w for q in topics for w in _words(q))
    animated = s.get("style") == "animated"
    sfx, prev_lay = [], None
    anim_scenes = 0
    pool = [] if animated and all(sc.get("anim") for sc in s["scenes"]) else topic_pool(topics, used, offline)
    pool_i = 0
    prev_pool = False
    for i, sc in enumerate(s["scenes"]):
        print(f"[{i + 1}/{len(s['scenes'])}] {sc['narration'][:60]}...")
        audio = work / f"a{i:03d}.mp3"
        make_voice(sc["narration"], audio, cfg, offline)
        speech = duration(audio)
        secs = speech + PAD
        part = work / f"s{i:03d}.mp4"
        if animated and sc.get("anim"):  # own motion graphics: no stock footage at all
            render_anim_scene({"layout": "backdrop"} if sc.get("number") else sc["anim"], audio, secs, part, W, H, FPS, seed=i)
            anim_scenes += 1
            secs = duration(part)
            timeline.append((t, speech, sc))
            lay = sc["anim"].get("layout", "hero")
            if lay != prev_lay or i == 0:
                sfx.append((t + 0.02, "whoosh"))
            prev_lay = lay
            if sc.get("number"):
                sfx += [(t + 0.25 + k * 0.1, "tick") for k in range(11)] + [(t + 1.35, "pop")]
            elif lay == "burst":
                sfx.append((t + min(1.4, secs * 0.4), "pop"))
            elif lay in ("hero", "grid"):
                sfx.append((t + 0.08, "pop"))
            media.append({"scene": i + 1, "start": round(t, 1), "end": round(t + secs, 1), "kind": "anim",
                          "pixabay_id": None})
            parts.append(part)
            t += secs
            continue
        want_photo = sc.get("media") == "photo"  # script asks for a still photo (Ken Burns) instead of a clip
        clip = find_photo(sc.get("visual_query", s["title"]), offline, must, used) if want_photo else None
        photo_scenes += clip is not None
        if clip is None:
            clip = find_clip(sc.get("visual_query", s["title"]), secs, used, offline, must)
        offset = 0.0
        if clip is None and pool and pool_i < (2 if len(pool) >= 12 else 3) * len(pool) and not (prev_pool and len(pool) == 1):
            # each pool clip max 2x per video, never the same one twice in a row
            clip = pool[pool_i % len(pool)]
            offset = (0.0, 5.0, 10.0, 2.5)[(pool_i // len(pool)) % 4]  # second use starts later in the clip
            pool_i += 1
            topic_scenes += 1
        prev_pool = clip is not None and clip in pool
        if clip is None:  # no video: a matching still photo with a slow zoom beats a plain card
            clip = find_photo(sc.get("visual_query", s["title"]), offline, must, used)
            photo_scenes += clip is not None
        fallbacks += clip is None
        part = work / f"s{i:03d}.mp4"
        render_scene(i, clip, audio, secs, part, offset)
        secs = duration(part)
        timeline.append((t, speech, sc))
        media.append({"scene": i + 1, "start": round(t, 1), "end": round(t + secs, 1),
                      "pixabay_id": MEDIA_ID.get(str(clip)) if clip else None,
                      "kind": "pool" if clip is not None and clip in pool else
                      ("photo" if clip and str(clip).endswith(".jpg") else ("clip" if clip else "card"))})
        parts.append(part)
        t += secs
    concat = work / "list.txt"
    concat.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    joined = work / "joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(joined)])
    ass = work / "subs.ass"
    build_ass(timeline, ass)
    fonts_dir = Path(font_path() or "/usr/share/fonts").parent
    if animated:  # own sound design: quiet music bed + effects under the voice
        music, fx = work / "music.wav", work / "sfx.wav"
        music_bed(t, music, seed=len(s["id"]))
        sfx_track(t, sfx, fx)
        run(["ffmpeg", "-y", "-i", str(joined), "-i", str(music), "-i", str(fx),
             "-filter_complex", f"[0:v]ass={ass}:fontsdir={fonts_dir}[v];"
             "[1:a]volume=0.05[m];[2:a]volume=0.35[f];[0:a][m][f]amix=inputs=3:normalize=0:duration=first[a]",
             "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "3500k", "-bufsize", "7000k",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / f"{name}.mp4")])
    else:
        run(["ffmpeg", "-y", "-i", str(joined), "-vf", f"ass={ass}:fontsdir={fonts_dir}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "3500k", "-bufsize", "7000k",
             "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-movflags", "+faststart", str(out / f"{name}.mp4")])
    if not is_short and animated:  # thumbnail from our own artwork
        icon = s.get("thumbnail_icon") or next((sc["anim"].get("icon") or (sc["anim"].get("icons") or [None])[0]
                                                 for sc in s["scenes"] if sc.get("anim")), "circle-help")
        photo = work / "thumb_anim.png"
        anim_still({"layout": "hero", "icon": icon, "motion": "none"}, photo, W, H, thumb=True)
        make_thumbnail(s.get("thumbnail_text", s["title"]), photo, out / "thumbnail.jpg")
        thumb_id = None
    elif not is_short:
        photo = find_photo(s.get("thumbnail_query", s["title"]), offline, must)
        if photo is None and pool:
            cand = work / "thumbsrc_pool.jpg"
            try:
                run(["ffmpeg", "-y", "-ss", "2", "-i", str(pool[0]), "-frames:v", "1", str(cand)])
                photo = cand
            except Exception:
                pass
        if photo is None:  # use a real frame from the video instead of an empty background
            for frac in (0.3, 0.5, 0.15, 0.7):
                cand = work / f"thumbsrc_{int(frac * 100)}.jpg"
                try:
                    run(["ffmpeg", "-y", "-ss", f"{t * frac:.1f}", "-i", str(joined), "-frames:v", "1", str(cand)])
                    photo = cand
                    break
                except Exception:
                    continue
        make_thumbnail(s.get("thumbnail_text", s["title"]), photo, out / "thumbnail.jpg")
        thumb_id = MEDIA_ID.get(str(photo))
    desc = short_description(s["description"], is_short)
    meta = {"id": s["id"], "format": "short" if is_short else "long", "title": s["title"][:100],
            "description": desc[:4900], "tags": s.get("tags", [])[:15], "duration_seconds": round(t, 1),
            "scenes": len(s["scenes"]), "fallback_scenes": fallbacks, "topic_pool_scenes": topic_scenes, "photo_scenes": photo_scenes, "anim_scenes": anim_scenes,
            "media": media}
    if not is_short:
        meta["thumbnail_pixabay_photo_id"] = thumb_id
    if is_short and t > 60:
        print(f"WARNING: short is {t:.0f}s (target 30s)")
    meta_name = "short_metadata.json" if is_short else "metadata.json"
    (out / meta_name).write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    shutil.rmtree(work)
    print(f"Done: {out / (name + '.mp4')} ({t / 60:.1f} min)")
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("--out", required=True)
    ap.add_argument("--offline", action="store_true", help="no TTS/Pixabay: silent audio + gradients")
    a = ap.parse_args()
    try:
        make(a.script, a.out, a.offline)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
