#!/usr/bin/env python3
"""Hidden Why: generates the channel's brand assets into branding/.
   python branding/make_brand.py
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent
INK = (11, 15, 23)          # #0B0F17  background
INK2 = (22, 29, 43)         # #161D2B  panels
YELLOW = (255, 210, 63)     # #FFD23F  accent
WHITE = (245, 247, 250)     # #F5F7FA  text
MUTED = (139, 149, 168)     # #8B95A8  secondary text


def font(style="Black", size=100):
    for name in (f"Inter:style={style}", "Inter:style=ExtraBold", "DejaVu Sans:style=Bold"):
        p = subprocess.run(["fc-match", "-f", "%{file}", name], capture_output=True, text=True).stdout
        if p and "Italic" not in p and Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def mark(size, bg=True, ss=4):
    """The logo mark: a yellow question mark split by a dark 'slit'; the lower half is shifted,
    as if the answer is hiding just out of view."""
    S = size * ss
    img = Image.new("RGBA", (S, S), INK + (255,) if bg else (0, 0, 0, 0))
    q = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(q)
    f = font("Black", int(S * 0.9))
    bbox = d.textbbox((0, 0), "?", font=f)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((S - w) / 2 - bbox[0], (S - h) / 2 - bbox[1]), "?", font=f, fill=YELLOW)
    ys = [y for y in range(S) if q.getpixel((S // 2, y))[3] or any(q.getpixel((x, y))[3] for x in range(0, S, 8))]
    g0, g1 = ys[0], ys[-1]
    cut = int(g0 + (g1 - g0) * 0.52)  # slit just under the hook of the question mark
    gap = int(S * 0.05)               # slit height: the "hidden" part
    shift = 0
    top = q.crop((0, 0, S, cut - gap // 2))
    bottom = q.crop((0, cut + gap // 2, S, S))
    glyph = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    glyph.alpha_composite(top, (0, 0))
    glyph.alpha_composite(bottom, (shift, cut + gap // 2))
    # optical centring: centre the visible glyph, nudged slightly up
    bx = glyph.getbbox()
    dx = (S - (bx[2] - bx[0])) // 2 - bx[0]
    dy = (S - (bx[3] - bx[1])) // 2 - bx[1] - int(S * 0.01)
    shifted = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shifted.paste(glyph, (dx, dy), glyph)
    img.alpha_composite(shifted)
    return img.resize((size, size), Image.LANCZOS)


def wordmark(height, ss=3):
    """HIDDEN in white + WHY in yellow, one line."""
    H = height * ss
    f = font("Black", int(H * 0.82))
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    w1 = tmp.textlength("HIDDEN ", font=f)
    w2 = tmp.textlength("WHY", font=f)
    img = Image.new("RGBA", (int(w1 + w2) + 4, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    asc = f.getbbox("H")[1]
    d.text((0, -asc + (H - (f.getbbox("H")[3] - asc)) / 2), "HIDDEN", font=f, fill=WHITE)
    d.text((w1, -asc + (H - (f.getbbox("H")[3] - asc)) / 2), "WHY", font=f, fill=YELLOW)
    return img.resize((img.width // ss, height), Image.LANCZOS)


def avatar():
    m = mark(800)
    m.convert("RGB").save(OUT / "profielfoto_800.png")
    return m


def watermark():
    m = mark(150, bg=False)
    # dark round plate so it reads on any video
    plate = Image.new("RGBA", (150, 150), (0, 0, 0, 0))
    big = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    ImageDraw.Draw(big).ellipse((0, 0, 599, 599), fill=INK + (235,))
    plate.alpha_composite(big.resize((150, 150), Image.LANCZOS))
    plate.alpha_composite(m)
    plate.save(OUT / "watermerk_150.png")


def banner():
    W, H = 2560, 1440
    img = Image.new("RGB", (W, H), INK)
    # soft yellow glow behind the centre
    glow = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(glow).ellipse((W // 8 - 260, H // 8 - 120, W // 8 + 260, H // 8 + 120), fill=60)
    glow = glow.filter(ImageFilter.GaussianBlur(60)).resize((W, H), Image.BICUBIC)
    img = Image.composite(Image.new("RGB", (W, H), (70, 58, 20)), img, glow)
    # faint scattered question marks (only outside the safe area matters on TV, but subtle everywhere)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    import random
    rnd = random.Random(7)
    for _ in range(46):
        s = rnd.randint(60, 220)
        x, y = rnd.randint(-50, W), rnd.randint(-50, H)
        if 450 < x < 2110 and 480 < y < 960:
            continue  # keep the safe area clean
        d.text((x, y), "?", font=font("Black", s), fill=WHITE + (rnd.randint(8, 22),))
    img = img.convert("RGBA")
    img.alpha_composite(layer)
    # safe area 1546x423 centred: mark + wordmark + tagline
    cx, cy = W // 2, H // 2
    m = mark(250, bg=False)
    wm = wordmark(118)
    tag = "The hidden answers behind everyday things"
    ft = font("Medium", 44)
    dd = ImageDraw.Draw(img)
    tw = dd.textlength(tag, font=ft)
    block_w = m.width + 50 + max(wm.width, int(tw))
    x0 = cx - block_w // 2
    img.alpha_composite(m, (x0, cy - m.height // 2))
    tx = x0 + m.width + 50
    img.alpha_composite(wm, (tx, cy - 105))
    dd.text((tx + 4, cy + 35), tag, font=ft, fill=MUTED)
    # pill: upload rhythm
    pill = "NEW EXPLAINERS  MON–FRI"
    fp = font("Bold", 30)
    pw = dd.textlength(pill, font=fp) + 56
    py = cy + 108
    dd.rounded_rectangle((tx, py, tx + pw, py + 56), radius=28, fill=YELLOW)
    dd.text((tx + 28, py + 11), pill, font=fp, fill=INK)
    img.convert("RGB").save(OUT / "banner_2560x1440.png")
    # preview with safe-area guides (for checking only)
    prev = img.convert("RGB").copy()
    g = ImageDraw.Draw(prev)
    g.rectangle((cx - 773, cy - 211, cx + 773, cy + 211), outline=(255, 80, 80), width=4)
    prev.resize((1280, 720)).save(OUT / "banner_preview_safe_area.jpg", quality=88)


def brand_sheet():
    W, H = 1600, 900
    img = Image.new("RGBA", (W, H), INK + (255,))
    d = ImageDraw.Draw(img)
    img.alpha_composite(mark(260, bg=False), (90, 90))
    img.alpha_composite(wordmark(90), (400, 130))
    d.text((404, 240), "The hidden answers behind everyday things", font=font("Medium", 34), fill=MUTED)
    y = 430
    d.text((90, y - 60), "COLOURS", font=font("Bold", 26), fill=MUTED)
    for i, (c, name, hexv) in enumerate([(INK, "Ink", "#0B0F17"), (INK2, "Panel", "#161D2B"),
                                         (YELLOW, "Signal yellow", "#FFD23F"), (WHITE, "White", "#F5F7FA"),
                                         (MUTED, "Muted", "#8B95A8")]):
        x = 90 + i * 290
        d.rounded_rectangle((x, y, x + 250, y + 150), radius=18, fill=c, outline=(60, 68, 85), width=2)
        d.text((x, y + 170), name, font=font("Bold", 28), fill=WHITE)
        d.text((x, y + 208), hexv, font=font("Medium", 26), fill=MUTED)
    d.text((90, 780), "TYPE   Inter Black (titles, thumbnails)  ·  Inter Medium (body)",
           font=font("Bold", 28), fill=WHITE)
    img.convert("RGB").save(OUT / "brand_sheet.png")


if __name__ == "__main__":
    avatar()
    watermark()
    banner()
    brand_sheet()
    print("Brand assets written to", OUT)
