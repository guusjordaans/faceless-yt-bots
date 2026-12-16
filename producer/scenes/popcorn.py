"""Hand-drawn scenes for "Why Does Popcorn Pop?" (animator bot, Hidden Why).

Every function: fn(c, p, t, dur, a). The Ink background is already drawn. All shapes are cairo paths
(kernel teardrop, cross-section, popcorn blobs, pan, flames, gauge, pot, cob, bucket), deterministic in t.

Functions (options via the anim dict `a`):
  pan_popping     kernels in a hot pan popping one by one and jumping   (duds: [indices], n)
  kernel_anatomy  whole kernel sliced open: hull / starch / water       (focus: all|hull|starch|water|xray)
  heat_soak       pan + flames, heat waves soak into the cross-section  (temp: 0..1)
  steam_room      water -> steam needs more room / rattling pot lid     (mode: expand|pot)
  kernel_pressure sealed kernel, steam dots, push arrows + gauge        (value: 0..1, mode: gauge|goo)
  temp_popping    thermometer to 170/180 °C, a grid of kernels pops     (temp: 170|180)
  hull_crack      hot kernel shakes, crack spreads, steam bursts out    (mode: crack|sound, drop, foam)
  inside_out      kernel cracks and foams into popcorn, hull stays      (tag_hull, measure)
  kernel_jump     the starch leg: push, squish, kick, flip              (mode: leg|myth)
  leaky_vs_sealed popcorn's sealed hull vs a leaky one                  (mode: rice|corn|crack|dry)
  timeline        6,700 years ago in Peru -> movie night                (focus: past|full)
  recap_chain     4 cards: water -> steam -> crack -> pop               (steps: [0..3])
"""
import math
from functools import lru_cache

import cairocffi as cairo

from anim import INK, MUTED, PANEL, WHITE, YELLOW, ease_out, ease_out_back, rgb  # noqa: F401

HULL = "#F4B63C"
HULL_D = "#B97A22"
STARCH = "#25304A"
STARCH_HOT = "#4A3A3A"
WATER = "#62C3F0"
HEAT = "#FF7A3D"
RED = "#FF5A4E"
CARD = "#1B2436"
POP_SHADE = "#D9DEE7"
POP_EDGE = "#AEB6C4"

TAU = 2 * math.pi


# ---------------------------------------------------------------- small helpers
def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def seg(t, t0, t1):
    return clamp((t - t0) / max(t1 - t0, 1e-6))


def mix(h1, h2, k):
    a, b = rgb(h1), rgb(h2)
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def hsh(i, salt=0):
    """Deterministic pseudo-random 0..1."""
    x = math.sin(i * 12.9898 + salt * 78.233) * 43758.5453
    return x - math.floor(x)


def geo(p):
    """cx, cy, unit S, label baseline. Long: drawing in top 75%. Short: graphics in top 45%."""
    if p.short:
        return p.W / 2, p.H * 0.25, p.W * 0.2, p.H * 0.445
    return p.W / 2, p.H * 0.40, p.H * 0.2, p.H * 0.765


def title(c, p, a, t, delay=0.45):
    _, _, _, ly = geo(p)
    p.label(c, a.get("label", ""), p.W / 2, ly, 52 if p.short else 58, alpha=ease_out((t - delay) / 0.4), box=True)


def text(c, s, x, y, size, color=WHITE, alpha=1.0, align="center", weight=True):
    if not s or alpha <= 0.01:
        return
    c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if weight else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    w = c.text_extents(s)[4]
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    c.set_source_rgba(*rgb(color), alpha)
    c.move_to(x0, y)
    c.show_text(s)


def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def src(c, h, alpha=1.0):
    c.set_source_rgba(*(rgb(h) if isinstance(h, str) else h), alpha)


def dot(c, x, y, r, color, alpha=1.0):
    src(c, color, alpha)
    c.arc(x, y, r, 0, TAU)
    c.fill()


def arrow_line(c, x1, y1, x2, y2, w, color, alpha=1.0, head=None):
    if alpha <= 0.01:
        return
    head = head or w * 2.6
    ang = math.atan2(y2 - y1, x2 - x1)
    src(c, color, alpha)
    c.set_line_width(w)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(x1, y1)
    c.line_to(x2, y2)
    c.stroke()
    c.move_to(x2 - head * math.cos(ang - 0.55), y2 - head * math.sin(ang - 0.55))
    c.line_to(x2, y2)
    c.line_to(x2 - head * math.cos(ang + 0.55), y2 - head * math.sin(ang + 0.55))
    c.stroke()


@lru_cache(maxsize=16)
def _glow_surface(color):
    g = cairo.ImageSurface(cairo.FORMAT_ARGB32, 128, 128)
    gc = cairo.Context(g)
    rg = cairo.RadialGradient(64, 64, 0, 64, 64, 64)
    cr = rgb(color)
    for k in range(9):  # smooth falloff
        f = k / 8
        rg.add_color_stop_rgba(f, *cr, (1 - f) ** 2)
    gc.set_source(rg)
    gc.paint()
    return g


def glow(c, x, y, r, color, alpha):
    """Soft radial glow from a cached 128 px sprite (a live gradient this big costs ~10 ms a frame)."""
    if alpha <= 0.01 or r < 2:
        return
    c.save()
    c.translate(x - r, y - r)
    c.scale(r / 64, r / 64)
    c.set_source_surface(_glow_surface(color), 0, 0)
    c.get_source().set_filter(cairo.FILTER_BILINEAR)
    c.rectangle(0, 0, 128, 128)
    c.clip()
    c.paint_with_alpha(min(alpha * 1.6, 1))
    c.restore()


# ---------------------------------------------------------------- shapes
def kernel_path(c, s):
    """Popcorn kernel outline (teardrop, tip down) around the origin, half-width s."""
    c.move_to(0, 1.15 * s)
    c.curve_to(-0.28 * s, 1.08 * s, -0.94 * s, 0.55 * s, -0.99 * s, -0.18 * s)
    c.curve_to(-1.02 * s, -0.7 * s, -0.8 * s, -1.0 * s, -0.3 * s, -1.02 * s)
    c.curve_to(-0.1 * s, -1.05 * s, 0.1 * s, -1.05 * s, 0.3 * s, -1.02 * s)
    c.curve_to(0.8 * s, -1.0 * s, 1.02 * s, -0.7 * s, 0.99 * s, -0.18 * s)
    c.curve_to(0.94 * s, 0.55 * s, 0.28 * s, 1.08 * s, 0, 1.15 * s)
    c.close_path()


def drop_path(c, x, y, r):
    c.move_to(x, y - 1.7 * r)
    c.curve_to(x + 0.35 * r, y - 1.05 * r, x + r, y - 0.55 * r, x + r, y)
    c.arc(x, y, r, 0, math.pi)
    c.curve_to(x - r, y - 0.55 * r, x - 0.35 * r, y - 1.05 * r, x, y - 1.7 * r)
    c.close_path()


def draw_drop(c, x, y, r, alpha=1.0):
    drop_path(c, x, y, r)
    src(c, WATER, alpha)
    c.fill()
    src(c, WHITE, 0.55 * alpha)
    c.arc(x - 0.38 * r, y - 0.05 * r, 0.22 * r, 0, TAU)
    c.fill()


def draw_kernel(c, x, y, s, heat=0.0, angle=0.0, sx=1.0, sy=1.0, alpha=1.0, clip_half=0):
    """Whole kernel. clip_half: -1 left half only, +1 right half only."""
    if s <= 0.5 or alpha <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(sx, sy)
    if clip_half:
        c.rectangle(0 if clip_half > 0 else -2 * s, -2 * s, 2 * s, 4 * s)
        c.clip()
    kernel_path(c, s)
    g = cairo.LinearGradient(-s, -s, s, s)
    g.add_color_stop_rgba(0, *mix("#FFD866", HEAT, heat * 0.5), alpha)
    g.add_color_stop_rgba(1, *mix(HULL, RED, heat * 0.55), alpha)
    c.set_source(g)
    c.fill_preserve()
    c.set_line_width(max(2.5, s * 0.05))
    src(c, mix(HULL_D, "#8A2A1A", heat * 0.6), alpha)
    c.stroke()
    # tip cap
    c.move_to(-0.2 * s, 0.98 * s)
    c.curve_to(-0.1 * s, 1.15 * s, 0.1 * s, 1.15 * s, 0.2 * s, 0.98 * s)
    c.close_path()
    src(c, HULL_D, alpha)
    c.fill()
    # germ: the lighter teardrop patch on the face of a real kernel
    c.move_to(0, 0.92 * s)
    c.curve_to(-0.2 * s, 0.75 * s, -0.36 * s, 0.25 * s, -0.3 * s, -0.05 * s)
    c.curve_to(-0.24 * s, -0.38 * s, 0.24 * s, -0.38 * s, 0.3 * s, -0.05 * s)
    c.curve_to(0.36 * s, 0.25 * s, 0.2 * s, 0.75 * s, 0, 0.92 * s)
    c.close_path()
    src(c, mix("#FFE9A8", "#FFC48A", heat), 0.6 * alpha)
    c.fill()
    # gloss
    c.save()
    c.translate(-0.58 * s, -0.5 * s)
    c.rotate(0.6)
    c.scale(0.1 * s, 0.22 * s)
    c.arc(0, 0, 1, 0, TAU)
    c.restore()
    src(c, WHITE, 0.5 * alpha)
    c.fill()
    c.restore()


GRAN = [((hsh(i, 1) - 0.5) * 1.7, (hsh(i, 2) - 0.5) * 1.9, 0.045 + 0.025 * hsh(i, 3)) for i in range(48)]


def draw_section(c, x, y, s, t=0.0, heat=0.0, water=1.0, goo=0.0, hull_hi=0.0, starch_hi=0.0, water_hi=0.0,
                 dim_hull=0.0, dim_starch=0.0, bulge=1.0, drop_dx=0.0):
    """Cut-open kernel: thick hull ring, starch with granules, a water drop in the middle."""
    c.save()
    c.translate(x, y)
    c.scale(bulge, bulge)
    # hull
    kernel_path(c, s)
    src(c, mix(HULL, HEAT, heat * 0.45), 1 - 0.6 * dim_hull)
    c.fill_preserve()
    c.set_line_width(max(2.5, s * 0.045))
    src(c, HULL_D, 1 - 0.6 * dim_hull)
    c.stroke()
    if hull_hi > 0:
        kernel_path(c, s * 1.04)
        c.set_line_width(s * 0.05)
        src(c, YELLOW, hull_hi)
        c.stroke()
    # starch
    c.save()
    c.translate(0, -0.03 * s)
    kernel_path(c, s * 0.84)
    c.restore()
    col = mix(STARCH, STARCH_HOT, heat * 0.8)
    src(c, col, 1)
    c.fill_preserve()
    c.save()
    c.clip()
    if goo > 0:  # the starch melts into a soft wobbling goo
        for layer, (rad, col, al) in enumerate(((0.95, "#C9A86A", 0.55), (0.72, "#EBD9AE", 0.8))):
            for k in range(49):
                an = TAU * k / 48
                w = 1 + 0.07 * math.sin(an * 3 + t * 3 + layer) + 0.05 * math.sin(an * 5 - t * 4)
                rr = s * rad * w * (0.3 + 0.7 * goo)
                xx, yy = math.cos(an) * rr * 0.85, math.sin(an) * rr * 1.0 + 0.02 * s
                (c.move_to if k == 0 else c.line_to)(xx, yy)
            c.close_path()
            src(c, col, al * goo)
            c.fill()
    gran_a = (0.16 + 0.5 * starch_hi) * (1 - goo) * (1 - 0.6 * dim_starch)
    if gran_a > 0.01:
        for i, (gx, gy, gr) in enumerate(GRAN):
            sh = 1 + 0.25 * starch_hi * math.sin(t * 6 + i)
            src(c, WHITE if not starch_hi else mix(WHITE, YELLOW, 0.5), gran_a)
            c.arc(gx * s * 0.9, gy * s * 0.9, gr * s * sh, 0, TAU)
            c.fill()
    c.restore()
    # water drop
    if water > 0.02:
        r = s * 0.17 * water * (1 + 0.12 * water_hi * math.sin(t * 6))
        if water_hi > 0:
            for k in range(2):
                ph = ((t * 0.8 + k * 0.5) % 1.0)
                c.set_line_width(4)
                src(c, WATER, water_hi * (1 - ph) * 0.8)
                c.arc(drop_dx * s, 0.18 * s, r * (1.3 + 2.2 * ph), 0, TAU)
                c.stroke()
        draw_drop(c, drop_dx * s, 0.18 * s, r, 1)
    c.restore()


BLOBS = [(0.0, 0.0, 0.56), (-0.52, -0.22, 0.44), (0.5, -0.3, 0.46), (-0.36, 0.42, 0.42), (0.42, 0.36, 0.43),
         (0.02, -0.62, 0.42), (-0.78, 0.14, 0.3), (0.82, 0.08, 0.32), (0.05, 0.66, 0.32), (-0.6, -0.62, 0.28)]


def blob_pos(i, s, prog, ox=0.0, oy=0.0):
    bx, by, br = BLOBS[i]
    k = ease_out(prog)
    return ox + bx * s * k, oy + by * s * k


def draw_popcorn(c, x, y, s, prog=1.0, angle=0.0, from_y=0.0, hull=True, seed=0):
    """Fluffy popcorn from overlapping white blobs. prog 0..1 grows the blobs out of the centre."""
    if prog <= 0.01 or s <= 0.5:
        return
    c.save()
    c.translate(x, y)
    c.rotate(angle + seed * 0.9)
    items = []
    for i, (bx, by, br) in enumerate(BLOBS):
        pi = clamp(prog * 1.6 - i * 0.06)
        if pi <= 0:
            continue
        k = ease_out(pi)
        items.append((bx * s * k, by * s * k + from_y * (1 - k), br * s * ease_out_back(pi), i))
    if hull and prog > 0.5:  # bit of old hull, now stuck to the bottom
        hk = ease_out((prog - 0.5) / 0.5)
        c.save()
        c.translate(0.15 * s, 0.62 * s)
        c.rotate(0.5)
        c.move_to(-0.32 * s * hk, 0)
        c.curve_to(-0.2 * s * hk, 0.32 * s * hk, 0.2 * s * hk, 0.32 * s * hk, 0.32 * s * hk, 0)
        c.close_path()
        src(c, HULL, 1)
        c.fill_preserve()
        c.set_line_width(max(2, s * 0.04))
        src(c, HULL_D, 1)
        c.stroke()
        c.restore()
    ew = max(2.5, s * 0.045)
    for bx, by, br, i in items:  # outline pass: one path, one fill
        c.new_sub_path()
        c.arc(bx, by, br + ew, 0, TAU)
    src(c, POP_EDGE)
    c.fill()
    order = sorted(items, key=lambda it: it[1])  # back (top) to front (bottom)
    detail = s > 70
    for bx, by, br, i in order:
        dot(c, bx, by, br, POP_SHADE)
        dot(c, bx - br * 0.1, by - br * 0.12, br * 0.86, WHITE)
        if detail:
            c.set_line_width(max(1.5, s * 0.02))
            src(c, POP_EDGE, 0.45)
            c.arc(bx, by, br, 0.1 * math.pi, 0.9 * math.pi)
            c.stroke()
    c.restore()


@lru_cache(maxsize=32)
def _popcorn_sprite(size, seed, hull):
    d = int(size * 3.2) + 8
    g = cairo.ImageSurface(cairo.FORMAT_ARGB32, d, d)
    gc = cairo.Context(g)
    draw_popcorn(gc, d / 2, d / 2, size, 1.0, 0.0, seed=seed, hull=hull)
    return g


def popcorn_fast(c, x, y, s, prog=1.0, angle=0.0, seed=0, hull=True):
    """Same as draw_popcorn, but a fully grown one is stamped from a cached sprite (many on screen at once)."""
    if prog < 1.0:
        draw_popcorn(c, x, y, s, prog, angle, seed=seed, hull=hull)
        return
    g = _popcorn_sprite(int(round(s)), seed, hull)
    d = g.get_width()
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.set_source_surface(g, -d / 2, -d / 2)
    c.paint()
    c.restore()


def draw_pan(c, x, y, w, alpha=1.0):
    d = w * 0.075
    c.move_to(x - w / 2, y)
    c.line_to(x + w / 2, y)
    c.line_to(x + w / 2 - d, y + d)
    c.line_to(x - w / 2 + d, y + d)
    c.close_path()
    src(c, "#2C3650", alpha)
    c.fill_preserve()
    c.set_line_width(5)
    src(c, WHITE, 0.85 * alpha)
    c.stroke()
    rrect(c, x + w / 2 - 4, y + d * 0.2, w * 0.22, d * 0.36, d * 0.18)
    src(c, MUTED, alpha)
    c.fill()
    return y + d


def draw_flames(c, x, y, w, t, n=6, h=70, alpha=1.0):
    for i in range(n):
        fx = x - w / 2 + w * (i + 0.5) / n
        fh = h * (0.75 + 0.25 * math.sin(t * 9 + i * 2.1)) * alpha
        fw = w / n * 0.32
        sway = 0.18 * fw * math.sin(t * 7 + i)
        for col, k in ((HEAT, 1.0), (YELLOW, 0.55)):
            hh, ww = fh * k, fw * k
            c.move_to(fx - ww, y)
            c.curve_to(fx - ww, y - hh * 0.45, fx + sway, y - hh * 0.6, fx + sway * 2, y - hh)
            c.curve_to(fx + sway, y - hh * 0.6, fx + ww, y - hh * 0.45, fx + ww, y)
            c.close_path()
            src(c, col, 0.95 * alpha)
            c.fill()
    c.save()
    c.translate(0, 0)
    c.restore()


def draw_flames_down(c, x, y, w, t, n=6, h=70, alpha=1.0):
    """Flames hanging under a pan: draw upward flames whose base is at y + h (burner) and tips touch the pan."""
    draw_flames(c, x, y + h, w, t, n, h, alpha)


def draw_gauge(c, x, y, r, v, t, alpha=1.0, lab="PRESSURE"):
    dot(c, x, y, r, CARD, alpha)
    c.set_line_width(4)
    src(c, WHITE, 0.6 * alpha)
    c.arc(x, y, r, 0, TAU)
    c.stroke()
    a0, a1 = 0.75 * math.pi, 2.25 * math.pi
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    c.set_line_width(r * 0.13)
    src(c, MUTED, 0.35 * alpha)
    c.arc(x, y, r * 0.78, a0, a1)
    c.stroke()
    src(c, RED, 0.9 * alpha)
    c.arc(x, y, r * 0.78, a0 + 0.82 * (a1 - a0), a1)
    c.stroke()
    vv = clamp(v)
    if vv > 0.005:
        src(c, YELLOW if vv < 0.82 else RED, alpha)
        c.arc(x, y, r * 0.78, a0, a0 + vv * (a1 - a0) * 0.999)
        c.stroke()
    for k in range(11):
        an = a0 + (a1 - a0) * k / 10
        c.set_line_width(3)
        src(c, WHITE, 0.5 * alpha)
        c.move_to(x + math.cos(an) * r * 0.58, y + math.sin(an) * r * 0.58)
        c.line_to(x + math.cos(an) * r * 0.64, y + math.sin(an) * r * 0.64)
        c.stroke()
    jit = 0.03 * math.sin(t * 40) * clamp((vv - 0.75) * 4)
    an = a0 + (a1 - a0) * vv + jit
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(r * 0.07)
    src(c, WHITE, alpha)
    c.move_to(x, y)
    c.line_to(x + math.cos(an) * r * 0.66, y + math.sin(an) * r * 0.66)
    c.stroke()
    dot(c, x, y, r * 0.1, YELLOW, alpha)
    text(c, lab, x, y + r * 0.62, r * 0.17, MUTED, alpha)


def steam_dots(c, x, y, s, n, phase, r, alpha=1.0, color=WHITE, spread=0.7):
    """Molecules bouncing around inside the kernel (Lissajous paths, all different)."""
    for i in range(n):
        f1, f2 = 1.3 + 1.7 * hsh(i, 4), 1.1 + 1.9 * hsh(i, 5)
        u = math.sin(phase * f1 + hsh(i, 6) * 9)
        v = math.sin(phase * f2 + hsh(i, 7) * 9)
        dot(c, x + u * s * spread, y + v * s * spread * 0.95 + 0.05 * s, r, color, alpha)


def speed_phase(t, k, T):
    """Integrated phase for a speed that ramps from 1 to 1+k over T seconds (smooth, no jumps)."""
    if t < T:
        return t + k * t * t / (2 * T)
    return T + k * T / 2 + (1 + k) * (t - T)


def thermometer(c, x, y_top, h, w, fill, alpha=1.0, marks=None):
    rrect(c, x - w / 2, y_top, w, h, w / 2)
    src(c, CARD, alpha)
    c.fill_preserve()
    c.set_line_width(4)
    src(c, WHITE, 0.8 * alpha)
    c.stroke()
    bulb_y = y_top + h + w * 0.55
    dot(c, x, bulb_y, w * 0.95, WHITE, 0.8 * alpha)
    dot(c, x, bulb_y, w * 0.8, HEAT, alpha)
    fh = (h - w * 0.4) * clamp(fill)
    rrect(c, x - w * 0.28, y_top + h - fh, w * 0.56, fh + w * 0.6, w * 0.28)
    src(c, HEAT, alpha)
    c.fill()
    for k in range(1, 6):
        yy = y_top + h - (h - w * 0.4) * k / 6
        c.set_line_width(3)
        src(c, WHITE, 0.4 * alpha)
        c.move_to(x + w * 0.5, yy)
        c.line_to(x + w * 0.85, yy)
        c.stroke()
    return bulb_y


def pop_flash(c, x, y, s, k):
    """Yellow burst lines, k: 0..1 over the flash."""
    if k <= 0 or k >= 1:
        return
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(max(3, s * 0.12) * (1 - k))
    src(c, YELLOW, 1 - k)
    for j in range(8):
        an = j * TAU / 8 + 0.2
        r1, r2 = s * (0.9 + 1.2 * k), s * (1.4 + 1.8 * k)
        c.move_to(x + math.cos(an) * r1, y + math.sin(an) * r1)
        c.line_to(x + math.cos(an) * r2, y + math.sin(an) * r2)
        c.stroke()


# ---------------------------------------------------------------- scenes
def pan_popping(c, p, t, dur, a):
    """Hot pan, kernels pop one after another and jump; `duds` stay unpopped and get circled at the end."""
    cx, cy, S, _ = geo(p)
    n = int(a.get("n", 9 if not p.short else 6))
    duds = set(a.get("duds", []))
    pw = (p.W * 0.66) if not p.short else p.W * 0.86
    pan_y = cy + S * (0.55 if not p.short else 0.6)
    k_in = ease_out_back(t / 0.5)
    c.save()
    c.translate(cx, pan_y)
    c.scale(k_in, k_in)
    c.translate(-cx, -pan_y)
    glow(c, cx, pan_y + 40, pw * 0.42, HEAT, 0.18 + 0.05 * math.sin(t * 4))
    bot = draw_pan(c, cx, pan_y, pw)
    draw_flames(c, cx, bot + 62, pw * 0.8, t, 7, 54)
    c.restore()
    ks = pw / n * 0.24
    spread = max(1.0, min(dur * 0.75, 3.4) - 0.6)
    order = sorted(range(n), key=lambda i: hsh(i, 11))
    for rank, i in enumerate(order):
        kx = cx - pw * 0.42 + pw * 0.84 * (i + 0.5) / n
        base = pan_y - 1.15 * ks
        drop = ease_out_back((t - 0.15 - i * 0.04) / 0.45)
        if drop <= 0:
            continue
        tp = 0.6 + spread * rank / max(n - 1, 1)
        if i in duds or t < tp:
            shake = 0 if i in duds else clamp((t - tp + 0.5) / 0.5) * 6
            jx = shake * math.sin(t * 47 + i)
            draw_kernel(c, kx + jx, base - (1 - drop) * 140, ks * drop, heat=clamp(t / 3) * 0.6, angle=0.25 * math.sin(i))
            if i in duds and t > 0.6 + spread:
                q = ease_out((t - 0.6 - spread) / 0.4)
                c.set_line_width(5)
                src(c, YELLOW, q)
                c.arc(kx, base, ks * 1.9 * (1 + 0.05 * math.sin(t * 6)), 0, TAU * q)
                c.stroke()
            continue
        u = t - tp
        pop_flash(c, kx, base, ks, u / 0.3)
        T = 0.75
        ps = ks * 2.0
        h = (110 + 90 * hsh(i, 12)) * (1 if not p.short else 0.8)
        rest = pan_y - ps * 0.9
        if u < T:
            q = u / T
            yy = base + (rest - base) * q - 4 * h * q * (1 - q)
            ang = TAU * q * (1 if hsh(i, 13) > 0.5 else -1)
        else:
            yy, ang = rest, 0
            sq = math.exp(-(u - T) * 8) * math.sin((u - T) * 30) * 0.12
            ang = sq
        popcorn_fast(c, kx, yy, ps, clamp(u / 0.35), ang, seed=i)
        tw = clamp(u / 0.6)
        text(c, "POP", kx, base - 40 - 80 * tw, 30 if not p.short else 26, YELLOW, (1 - tw) * (u < 0.6))
    title(c, p, a, t)


def kernel_anatomy(c, p, t, dur, a):
    """A whole kernel gets sliced open; callouts name hull, starch and water (or `focus` on one part)."""
    cx, cy, S, _ = geo(p)
    focus = a.get("focus", "all")
    s = S * (1.12 if not p.short else 1.05)
    kx = cx - ((S * 0.75 if not p.short else S * 0.55) if focus != "xray" else 0)
    ky = cy + S * 0.02
    k_in = ease_out_back(t / 0.55)
    bob = 6 * math.sin(t * 1.6)
    if focus == "xray":
        draw_kernel(c, kx, ky + bob, s * k_in)
        # magnifying lens that shows the inside
        lr = s * 0.55
        lx = kx + s * 0.45 * math.sin(t * 1.1)
        ly = ky + bob + s * 0.35 * math.sin(t * 1.7 + 1)
        la = ease_out((t - 0.4) / 0.4)
        if la > 0:
            c.save()
            c.arc(lx, ly, lr * la, 0, TAU)
            c.clip()
            dot(c, lx, ly, lr * 1.5, INK)
            draw_section(c, kx, ky + bob, s, t, water_hi=0.6)
            c.restore()
            c.set_line_width(12)
            src(c, WHITE, la)
            c.arc(lx, ly, lr * la, 0, TAU)
            c.stroke()
            ang = 0.8
            c.set_line_width(26)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            src(c, YELLOW, la)
            c.move_to(lx + math.cos(ang) * (lr + 14) * la, ly + math.sin(ang) * (lr + 14) * la)
            c.line_to(lx + math.cos(ang) * (lr + 110) * la, ly + math.sin(ang) * (lr + 110) * la)
            c.stroke()
        title(c, p, a, t)
        return
    # slice: whole kernel first, then the section wipes in behind a white cut line
    cut = ease_out(seg(t, 0.25, 0.85))
    if cut < 1:
        draw_kernel(c, kx, ky + bob, s * k_in)
    if cut > 0:
        c.save()
        c.rectangle(kx - s * 1.2, ky - s * 1.3, s * 2.4 * cut, s * 2.7)
        c.clip()
        draw_section(c, kx, ky + bob, s * k_in, t,
                     hull_hi=(0.6 + 0.4 * math.sin(t * 5)) if focus == "hull" else 0,
                     starch_hi=1 if focus == "starch" else 0,
                     water_hi=1 if focus == "water" else 0,
                     dim_hull=0.0, dim_starch=0.5 if focus == "water" else 0)
        c.restore()
        if cut < 1:
            xx = kx - s * 1.2 + s * 2.4 * cut
            c.set_line_width(5)
            src(c, WHITE, 1)
            c.move_to(xx, ky - s * 1.25)
            c.line_to(xx, ky + s * 1.3)
            c.stroke()
    # callouts
    parts = [("hull", "HULL", "tough outer jacket", (0.62, -0.72), 0.9),
             ("starch", "STARCH", "the soft filling", (0.28, -0.25), 1.3),
             ("water", "WATER", "a tiny hidden drop", (0.0, 0.18), 1.7)]
    tx = kx + s * 1.45
    rows = {"hull": -0.62, "starch": 0.0, "water": 0.62}
    fs = 50 if not p.short else 44
    for key, name, sub, (px, py), t0 in parts:
        if focus != "all" and key != focus:
            continue
        q = ease_out(seg(t, t0 if focus == "all" else 0.9, (t0 if focus == "all" else 0.9) + 0.4))
        if q <= 0:
            continue
        ax, ay = kx + px * s, ky + bob + py * s
        ty = ky + (rows[key] * s if focus == "all" else -0.05 * s)
        dot(c, ax, ay, 9, YELLOW, q)
        c.set_line_width(4)
        src(c, YELLOW, q)
        mx = ax + (tx - 24 - ax) * q
        c.move_to(ax, ay)
        c.line_to(ax + (tx - 70 - ax) * 0.5 * q, ty if q > 0.5 else ay + (ty - ay) * q * 2)
        c.line_to(mx, ty)
        c.stroke()
        text(c, name, tx, ty + fs * 0.35, fs, WHITE, q, align="left")
        text(c, sub, tx, ty + fs * 0.35 + fs * 0.85, fs * 0.6, MUTED, q, align="left", weight=False)
    title(c, p, a, t)


def heat_soak(c, p, t, dur, a):
    """Pan and flames; heat waves travel in from all sides and the inside warms up."""
    cx, cy, S, _ = geo(p)
    temp = float(a.get("temp", 0.5))
    s = S * 0.85
    kx = cx - (S * 0.35 if not p.short else S * 0.3)
    ky = cy - S * 0.3
    pan_y = ky + 1.15 * s + 6
    k_in = ease_out_back(t / 0.5)
    heat = temp * ease_out(t / max(dur * 0.85, 1.5))
    glow(c, kx, ky, s * 2.0, HEAT, 0.12 + 0.25 * heat)
    bot = draw_pan(c, kx, pan_y, s * 3.4, k_in)
    draw_flames(c, kx, bot + 58, s * 2.6, t, 6, 50, k_in)
    # heat waves: wavy arcs moving inward
    for j in range(9):
        an = -math.pi * 0.05 - math.pi * 0.9 * j / 8 + math.pi
        an = math.pi + (j / 8) * math.pi  # around the upper half and sides
        for w in range(2):
            ph = ((t * 0.7 + w * 0.5 + j * 0.13) % 1.0)
            rr = s * (2.0 - 0.75 * ph)
            al = k_in * math.sin(ph * math.pi) * 0.9
            c.set_line_width(6)
            src(c, HEAT, al)
            c.arc(kx, ky, rr, an - 0.12, an + 0.12)
            c.stroke()
    for j in range(5):  # heat from the pan below
        ph = ((t * 0.9 + j * 0.21) % 1.0)
        hx = kx + (j - 2) * s * 0.55
        yy = pan_y - 10 - ph * s * 0.6
        c.set_line_width(6)
        src(c, HEAT, math.sin(ph * math.pi) * 0.8 * k_in)
        c.move_to(hx, yy)
        for q in range(1, 7):
            c.line_to(hx + 10 * math.sin(q * 1.6 + t * 6), yy - q * 9)
        c.stroke()
    jig = heat * 3 * math.sin(t * 30)
    draw_section(c, kx + jig * 0.3, ky, s * k_in, t, heat=heat, water_hi=0.3 + heat * 0.7, drop_dx=0.01 * jig)
    # bubbles forming around the drop as it heats
    for i in range(6):
        ph = ((t * (0.8 + heat) + i / 6) % 1.0)
        bx = kx + math.cos(i * 1.7) * s * 0.25 * ph
        by = ky + 0.18 * s - s * 0.3 * ph
        dot(c, bx, by, 5 * (1 - ph), WHITE, heat * (1 - ph))
    # thermometer
    tx = kx + s * 2.1
    top = ky - s * 0.8
    thermometer(c, tx, top, s * 1.9, s * 0.26, 0.15 + 0.8 * heat, k_in)
    if a.get("reading"):
        text(c, a["reading"], tx, top - 24, 48, YELLOW, ease_out((t - 0.8) / 0.4))
    title(c, p, a, t)


def steam_room(c, p, t, dur, a):
    """expand: packed water molecules vs. fast steam filling a big box. pot: lid rattles, steam escapes."""
    cx, cy, S, _ = geo(p)
    mode = a.get("mode", "expand")
    k_in = ease_out_back(t / 0.5)
    if mode == "pot":
        px, py = cx, cy + S * 0.25
        w, h = S * 2.4, S * 1.25
        bot = py + h / 2
        glow(c, px, bot, w, HEAT, 0.2)
        draw_flames(c, px, bot + 60, w * 0.8, t, 6, 56, k_in)
        rrect(c, px - w / 2, py - h / 2, w, h, w * 0.08)
        src(c, "#2C3650", 1)
        c.fill_preserve()
        c.set_line_width(6)
        src(c, WHITE, 0.9)
        c.stroke()
        for sgn in (-1, 1):
            rrect(c, px + sgn * (w / 2 + 6) - (40 if sgn < 0 else 0), py - h * 0.3, 40, 22, 11)
            src(c, MUTED, 1)
            c.fill()
        # water level with bubbles
        c.save()
        rrect(c, px - w / 2 + 8, py - h / 2 + 8, w - 16, h - 16, w * 0.06)
        c.clip()
        wl = py - h * 0.05
        c.move_to(px - w / 2, wl)
        for q in range(41):
            xx = px - w / 2 + w * q / 40
            c.line_to(xx, wl + 7 * math.sin(q * 0.8 + t * 5))
        c.line_to(px + w / 2, bot)
        c.line_to(px - w / 2, bot)
        c.close_path()
        src(c, WATER, 0.55)
        c.fill()
        for i in range(12):
            ph = ((t * (0.9 + hsh(i, 2)) + hsh(i, 3)) % 1.0)
            dot(c, px - w * 0.42 + w * 0.84 * hsh(i, 4), bot - 15 - ph * (bot - wl - 10), 5 + 6 * hsh(i, 5), WHITE,
                0.7 * (1 - ph))
        c.restore()
        # lid: lifts and rattles every 0.7 s
        cyc = (t * 1.4) % 1.0
        lift = (math.sin(cyc * math.pi) ** 2) * 18 if t > 0.5 else 0
        rot = 0.05 * math.sin(t * 23) * (lift > 2)
        ly = py - h / 2 - lift
        c.save()
        c.translate(px - w * 0.35, ly)
        c.rotate(rot)
        rrect(c, -w * 0.2, -16, w * 1.1, 18, 9)
        src(c, MUTED, 1)
        c.fill()
        rrect(c, w * 0.27, -42, w * 0.16, 28, 10)
        src(c, WHITE, 0.9)
        c.fill()
        c.restore()
        # steam puffs escaping around the lid
        for i in range(10):
            ph = ((t * 0.7 + i / 10) % 1.0)
            side = -1 if i % 2 else 1
            sx = px + side * (w * 0.55 + ph * 60) + 20 * math.sin(t * 2 + i)
            sy = py - h / 2 - 10 - ph * S * 1.1
            dot(c, sx, sy, 14 + 26 * ph, WHITE, 0.55 * (1 - ph) * clamp(t - 0.4))
        if a.get("escape"):
            q = ease_out((t - 0.8) / 0.4)
            arrow_line(c, px + w * 0.55, py - h / 2 - 10, px + w * 0.8, py - h / 2 - S * 0.6, 7, YELLOW, q)
            arrow_line(c, px - w * 0.55, py - h / 2 - 10, px - w * 0.8, py - h / 2 - S * 0.6, 7, YELLOW, q)
        title(c, p, a, t)
        return
    # expand
    gap = S * (1.65 if not p.short else 1.25)
    lx, rx = cx - gap, cx + gap * 0.55
    yy = cy
    # left: water, molecules packed and slow
    rr = S * 0.62
    draw_drop(c, lx, yy + rr * 0.25, rr * 1.15 * k_in, 0.35)
    for i in range(19):
        ring = 0 if i == 0 else (1 if i < 7 else 2)
        k = i if ring == 0 else (i - 1 if ring == 1 else i - 7)
        nn = 1 if ring == 0 else (6 if ring == 1 else 12)
        an = TAU * k / nn + 0.2 * ring
        x = lx + math.cos(an) * ring * rr * 0.32 + 3 * math.sin(t * 3 + i)
        y = yy + rr * 0.28 + math.sin(an) * ring * rr * 0.32 + 3 * math.cos(t * 2.7 + i)
        dot(c, x, y, rr * 0.13 * k_in, WATER)
        dot(c, x - 3, y - 3, rr * 0.045 * k_in, WHITE, 0.8)
    text(c, "WATER", lx, yy - rr * 1.55, 40 if not p.short else 34, WATER, k_in)
    # arrow
    p.arrow(c, lx + rr * 1.35, yy + rr * 0.25, rx - S * 1.3, seg(t, 0.4, 0.9))
    # right: steam box grows, molecules fly fast
    g = ease_out(seg(t, 0.6, 1.6))
    bw = S * (0.8 + 1.4 * g) * (1 if not p.short else 0.8)
    bh = S * (0.8 + 0.95 * g)
    if g > 0:
        c.set_line_width(5)
        c.set_dash([18, 12], t * 30)
        src(c, YELLOW, 0.9)
        rrect(c, rx - bw / 2, yy + rr * 0.25 - bh / 2, bw, bh, 24)
        c.stroke()
        c.set_dash([])
        for i in range(19):
            f1, f2 = 2.3 + 2.1 * hsh(i, 8), 1.9 + 2.4 * hsh(i, 9)
            x = rx + (bw / 2 - 18) * math.sin(t * f1 + i * 2.1)
            y = yy + rr * 0.25 + (bh / 2 - 18) * math.sin(t * f2 + i * 1.3)
            for tr in range(3):  # motion trail
                tt = t - tr * 0.025
                xt = rx + (bw / 2 - 18) * math.sin(tt * f1 + i * 2.1)
                yt = yy + rr * 0.25 + (bh / 2 - 18) * math.sin(tt * f2 + i * 1.3)
                dot(c, xt, yt, rr * 0.11 * (1 - 0.25 * tr), WHITE, (0.95 if tr == 0 else 0.25) * g)
            _ = (x, y)
        text(c, "STEAM", rx, yy + rr * 0.25 - bh / 2 - 26, 40 if not p.short else 34, WHITE, g)
    title(c, p, a, t)


def kernel_pressure(c, p, t, dur, a):
    """Sealed kernel: steam dots speed up, arrows push on the hull, the gauge climbs (mode goo: starch melts)."""
    cx, cy, S, _ = geo(p)
    mode = a.get("mode", "gauge")
    v = float(a.get("value", 0.8))
    s = S * (1.1 if not p.short else 0.95)
    kx = cx - (S * 0.9 if mode == "gauge" else 0)
    ky = cy + S * 0.02
    k_in = ease_out_back(t / 0.55)
    ramp = ease_out(t / max(min(dur * 0.8, 3.2), 1.0))
    pv = v * ramp
    pulse = 0.5 + 0.5 * math.sin(t * (4 + 8 * pv))
    bul = 1 + 0.035 * pv * pulse
    glow(c, kx, ky, s * 1.9, HEAT, 0.08 + 0.2 * pv)
    goo = ease_out(seg(t, 0.4, 2.2)) if mode == "goo" else 0
    draw_section(c, kx, ky, s * k_in, t, heat=0.3 + 0.5 * pv, water=max(0, 1 - ramp * 1.3), goo=goo,
                 hull_hi=0.35 * pv * pulse, bulge=bul)
    phase = speed_phase(t, 3 + 5 * v, 3.0)
    c.save()
    c.translate(kx, ky)
    c.scale(bul, bul)
    c.translate(-kx, -ky)
    c.translate(0, -0.03 * s)
    kernel_path_at = (kx, ky)
    c.save()
    c.translate(*kernel_path_at)
    kernel_path(c, s * 0.82 * k_in)
    c.restore()
    c.clip()
    steam_dots(c, kx, ky, s * k_in, 22 if mode == "gauge" else 14, phase, s * 0.06, 0.9 * clamp(t / 0.6))
    c.restore()
    # push arrows on the hull, pointing out
    for j in range(8):
        an = j * TAU / 8 + 0.39
        ex = 1.0 if abs(math.sin(an)) < 0.7 else 0.95
        bx = kx + math.cos(an) * s * 1.02 * ex
        by = ky + math.sin(an) * s * 1.02 * (1.05 if math.sin(an) > 0 else 1.0)
        L = s * (0.18 + 0.22 * pv * (0.6 + 0.4 * pulse))
        al = clamp((t - 0.5) / 0.4) * (0.4 + 0.6 * pv)
        arrow_line(c, bx + math.cos(an) * 14, by + math.sin(an) * 14, bx + math.cos(an) * (14 + L),
                   by + math.sin(an) * (14 + L), 7, YELLOW, al, head=18)
    if mode == "gauge":
        gx = kx + s * 1.95 + (0 if not p.short else -s * 0.15)
        gr = S * (0.72 if not p.short else 0.62)
        g_in = ease_out_back((t - 0.2) / 0.5)
        if g_in > 0:
            c.save()
            c.translate(gx, ky)
            c.scale(g_in, g_in)
            draw_gauge(c, 0, 0, gr, pv, t)
            c.restore()
    title(c, p, a, t)


def temp_popping(c, p, t, dur, a):
    """Thermometer climbs to 170 or 180 °C; then that share of a 3x4 grid of kernels pops."""
    cx, cy, S, _ = geo(p)
    temp = int(a.get("temp", 170))
    pops = {170: [1, 6, 8, 11], 180: [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11]}.get(temp, [1, 6, 8, 11])
    k_in = ease_out_back(t / 0.5)
    tx = cx - S * (2.4 if not p.short else 1.85)
    top = cy - S * 1.0
    fill = ease_out(seg(t, 0.2, 1.3)) * (0.78 if temp == 170 else 0.86)
    thermometer(c, tx, top, S * 1.9, S * 0.26, fill, k_in)
    shown = int(round(20 + (temp - 20) * ease_out(seg(t, 0.2, 1.3))))
    text(c, f"{shown}°C", tx, top - 28, 52 if not p.short else 44, YELLOW, k_in)
    cols, rows = 4, 3
    gw = S * (0.85 if not p.short else 0.62)
    gx0 = cx - S * (0.6 if not p.short else 0.5)
    gy0 = cy - S * 0.45
    ks = gw * 0.28
    for i in range(12):
        r_, c_ = divmod(i, cols)
        x = gx0 + c_ * gw
        y = gy0 + r_ * gw * 0.95
        din = ease_out_back((t - 0.1 - i * 0.03) / 0.4)
        if din <= 0:
            continue
        if i in pops:
            tp = 1.35 + 0.12 * pops.index(i)
            if t >= tp:
                u = t - tp
                pop_flash(c, x, y, ks, u / 0.3)
                popcorn_fast(c, x, y - 4 * 30 * clamp(u / 0.5) * (1 - clamp(u / 0.5)), ks * 1.6, clamp(u / 0.35),
                             seed=i)
                continue
            jx = clamp((t - tp + 0.4) / 0.4) * 4 * math.sin(t * 50 + i)
            draw_kernel(c, x + jx, y, ks * din, heat=fill * 0.6)
        else:
            draw_kernel(c, x, y, ks * din, heat=fill * 0.6, alpha=1 if t < 1.6 else 0.55)
    done = sum(1 for k, i in enumerate(pops) if t >= 1.35 + 0.12 * k)
    if t > 1.35:
        text(c, f"{done} of 12 popped", gx0 + gw * 1.5, gy0 - gw * 0.62, 40 if not p.short else 34, WHITE,
             ease_out((t - 1.35) / 0.3))
    title(c, p, a, t)


def hull_crack(c, p, t, dur, a):
    """Hot kernel shakes, a crack runs across the hull, steam rushes out (mode sound: silent crack, then POP)."""
    cx, cy, S, _ = geo(p)
    mode = a.get("mode", "crack")
    s = S * (1.05 if not p.short else 0.95)
    kx = cx - (S * 0.9 if mode == "sound" or a.get("drop") else 0)
    ky = cy + S * 0.05
    k_in = ease_out_back(t / 0.5)
    tc = min(1.2, max(0.8, dur * 0.3))
    pre = clamp(t / tc)
    after = t - tc
    shake = (pre ** 2) * 9 * (after < 0)
    jx, jy = shake * math.sin(t * 53), shake * math.cos(t * 47)
    glow(c, kx, ky, s * 2.1, HEAT, 0.12 + 0.3 * pre * (0.7 + 0.3 * math.sin(t * 9)))
    x, y = kx + jx, ky + jy
    draw_kernel(c, x, y, s * k_in * (1 + 0.04 * pre), heat=0.3 + 0.6 * pre)
    # crack line (zig-zag from the top down the side)
    pts = [(0.05, -1.04), (-0.08, -0.8), (0.1, -0.6), (-0.06, -0.38), (0.12, -0.18), (-0.02, 0.05), (0.14, 0.28)]
    if after > 0:
        q = clamp(after / 0.22)
        npt = 1 + q * (len(pts) - 1)
        open_ = ease_out(clamp((after - 0.15) / 0.3))
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for col, lw in ((INK, 8 + 10 * open_), (WHITE, 3)):
            c.set_line_width(lw)
            src(c, col, 1)
            c.move_to(x + pts[0][0] * s, y + pts[0][1] * s)
            for k in range(1, min(int(npt), len(pts) - 1) + 1):
                c.line_to(x + pts[k][0] * s, y + pts[k][1] * s)
            fr = npt - int(npt)
            if int(npt) < len(pts) - 1 and fr > 0:
                a0, a1 = pts[int(npt)], pts[int(npt) + 1]
                c.line_to(x + (a0[0] + (a1[0] - a0[0]) * fr) * s, y + (a0[1] + (a1[1] - a0[1]) * fr) * s)
            c.stroke()
        # steam jets out of the crack
        if after > 0.12:
            for i in range(14):
                ph = ((after * 1.4 + i / 14) % 1.0)
                k = pts[1 + i % 5]
                side = 1 if i % 2 else -1
                an = -math.pi / 2 + side * (0.5 + 0.5 * hsh(i, 3)) + 0.25 * k[1]
                d = s * (0.15 + 1.2 * ph)
                sx = x + k[0] * s + math.cos(an) * d
                sy = y + k[1] * s + math.sin(an) * d
                dot(c, sx, sy, 8 + 26 * ph, WHITE, 0.6 * (1 - ph) * clamp(after / 0.3))
        if a.get("foam") and after > 0.3:
            f = ease_out_back((after - 0.3) / 0.6)
            for i, (bx, by, br) in enumerate(BLOBS[:6]):
                fx = x + 0.02 * s + bx * s * 0.35 * f
                fy = y - 0.55 * s + by * s * 0.35 * f
                dot(c, fx, fy, br * s * 0.42 * f + 4, POP_EDGE)
            for i, (bx, by, br) in enumerate(BLOBS[:6]):
                dot(c, x + 0.02 * s + bx * s * 0.35 * f, y - 0.55 * s + by * s * 0.35 * f, br * s * 0.42 * f, WHITE)
    side_x = kx + s * 2.05
    if a.get("drop"):  # pressure gauge drops to zero at the crack
        gv = 0.9 * pre if after < 0 else 0.9 * (1 - ease_out(after / 0.35))
        g_in = ease_out_back((t - 0.2) / 0.5)
        if g_in > 0:
            c.save()
            c.translate(side_x, ky)
            c.scale(g_in, g_in)
            draw_gauge(c, 0, 0, S * 0.7, gv, t)
            c.restore()
    if mode == "sound":
        sx, sy = side_x - S * 0.1, ky - S * 0.25
        sz = S * 0.42
        s_in = ease_out_back((t - 0.2) / 0.5)
        c.save()
        c.translate(sx, sy)
        c.scale(s_in, s_in)
        c.move_to(-sz, -sz * 0.4)
        c.line_to(-sz * 0.45, -sz * 0.4)
        c.line_to(sz * 0.15, -sz)
        c.line_to(sz * 0.15, sz)
        c.line_to(-sz * 0.45, sz * 0.4)
        c.line_to(-sz, sz * 0.4)
        c.close_path()
        src(c, WHITE, 1)
        c.fill()
        loud = after - 0.3
        if loud < 0:  # silent: an X
            c.set_line_width(9)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            src(c, RED, 1)
            c.move_to(sz * 0.45, -sz * 0.35)
            c.line_to(sz * 1.05, sz * 0.35)
            c.move_to(sz * 1.05, -sz * 0.35)
            c.line_to(sz * 0.45, sz * 0.35)
            c.stroke()
        else:
            for k in range(3):
                ph = ((loud * 1.6 + k / 3) % 1.0)
                c.set_line_width(9)
                src(c, YELLOW, 1 - ph)
                c.arc(sz * 0.2, 0, sz * (0.55 + 1.1 * ph), -0.7, 0.7)
                c.stroke()
            pq = ease_out_back(loud / 0.3)
            c.save()
            c.translate(sz * 0.9, -sz * 1.55)
            c.scale(max(pq, 0.01), max(pq, 0.01))
            text(c, "POP!", 0, 0, sz * 0.75, YELLOW, 1)
            c.restore()
        c.restore()
        # little timeline: crack (silent) -> split second -> pop
        ly = ky + S * 0.8
        lw = S * 1.9
        l0 = sx - lw / 2
        q = ease_out(seg(t, 0.3, 0.8))
        c.set_line_width(5)
        src(c, MUTED, q)
        c.move_to(l0, ly)
        c.line_to(l0 + lw * q, ly)
        c.stroke()
        for frac, name, t_on in ((0.15, "CRACK", tc), (0.85, "POP", tc + 0.3)):
            on = t >= t_on
            dot(c, l0 + lw * frac, ly, 14, YELLOW if on else MUTED, q)
            text(c, name, l0 + lw * frac, ly + 50, 38, WHITE if on else MUTED, q)
        head = clamp((t - 0.3) / max(tc + 0.4, 0.5))
        dot(c, l0 + lw * (0.05 + 0.9 * head), ly, 7, WHITE, q)
    title(c, p, a, t)


def inside_out(c, p, t, dur, a):
    """The kernel splits, white starch foam bursts out and wraps around; the hull ends up as a small bit."""
    cx, cy, S, _ = geo(p)
    measure = a.get("measure")
    s = S * (0.95 if not p.short else 0.9) * (0.62 if measure else 1)
    kx, ky = cx, cy + S * 0.05
    if measure:
        kx = cx + S * 0.75
    k_in = ease_out_back(t / 0.45)
    T1 = min(1.0, max(0.7, dur * 0.25))
    pre = clamp(t / T1)
    u = t - T1
    glow(c, kx, ky, s * 2.2, YELLOW if u > 0 else HEAT, 0.12 + 0.12 * pre)
    if u <= 0:
        sh = pre ** 2 * 8
        draw_kernel(c, kx + sh * math.sin(t * 50), ky, s * k_in, heat=0.5 * pre)
    else:
        f = ease_out(clamp(u / 0.8))
        # hull halves fold down and shrink behind the foam
        for side in (-1, 1):
            ang = side * 1.25 * f
            sc = 1 - 0.68 * f
            px = kx + side * s * 0.08 * f
            py = ky + s * 0.62 * f
            c.save()
            c.translate(px, py + s * 1.0 * sc)
            c.rotate(ang)
            c.translate(0, -s * 1.0 * sc)
            draw_kernel(c, 0, 0, s * sc, heat=0.5, clip_half=side)
            c.restore()
        pop_flash(c, kx, ky - s * 0.6, s * 0.6, u / 0.35)
        bob = 8 * math.sin(t * 1.8) * clamp(u - 0.6)
        draw_popcorn(c, kx, ky - s * 0.1 + bob, s * (1.75 if measure else 1.15), clamp(u / 0.9), 0.08 * math.sin(t * 1.2) * clamp(u - 0.6),
                     from_y=-s * 0.6, hull=False)
        if a.get("tag_hull") and u > 0.9:
            q = ease_out((u - 0.9) / 0.4)
            hx, hy = kx, ky + s * 0.95
            c.set_line_width(6)
            src(c, YELLOW, q)
            c.arc(hx, hy, s * 0.45 * (1 + 0.04 * math.sin(t * 6)), 0, TAU * q)
            c.stroke()
            tx = hx + s * 1.5
            arrow_line(c, tx - 20, hy, hx + s * 0.55, hy, 6, YELLOW, q)
            text(c, "old hull", tx, hy + 14, 44 if not p.short else 38, WHITE, q, align="left")
    if measure:  # compare widths with a ghost of the original kernel
        gx = cx - S * 1.5
        q = ease_out(seg(t, 0.2, 0.6))
        c.set_line_width(4)
        c.set_dash([12, 10])
        src(c, MUTED, q)
        c.save()
        c.translate(gx, ky)
        kernel_path(c, s)
        c.restore()
        c.stroke()
        c.set_dash([])
        draw_kernel(c, gx, ky, s * 0.999 * q)
        by = ky + S * 1.25
        for x0, w, lab, on in ((gx - s, 2 * s, "1×", 0.4), (kx - 2.0 * s, 4.0 * s, "2×", T1 + 1.0)):
            qq = ease_out(seg(t, on, on + 0.4))
            if qq <= 0:
                continue
            c.set_line_width(5)
            src(c, YELLOW, qq)
            c.move_to(x0 + w / 2 - w / 2 * qq, by)
            c.line_to(x0 + w / 2 + w / 2 * qq, by)
            c.stroke()
            for e in (-1, 1):
                c.move_to(x0 + w / 2 + e * w / 2 * qq, by - 14)
                c.line_to(x0 + w / 2 + e * w / 2 * qq, by + 14)
                c.stroke()
            text(c, lab, x0 + w / 2, by - 22, 44, YELLOW, qq)
    title(c, p, a, t)


def kernel_jump(c, p, t, dur, a):
    """The starch 'leg': pushes out, squishes like a spring, kicks the kernel up into a flip. mode myth: rocket guess crossed out."""
    cx, cy, S, _ = geo(p)
    mode = a.get("mode", "leg")
    s = S * (0.66 if not p.short else 0.6)
    floor = cy + S * 1.08
    k_in = ease_out_back(t / 0.45)
    pw = S * (4.2 if not p.short else 3.6)
    glow(c, cx, floor, pw * 0.5, HEAT, 0.18)
    c.set_line_width(10)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    src(c, WHITE, 0.85 * k_in)
    c.move_to(cx - pw / 2 * k_in, floor)
    c.line_to(cx + pw / 2 * k_in, floor)
    c.stroke()
    src(c, HEAT, 0.6 * k_in)
    c.set_line_width(5)
    c.move_to(cx - pw / 2 * k_in, floor + 12)
    c.line_to(cx + pw / 2 * k_in, floor + 12)
    c.stroke()
    kx = cx - S * 1.0
    if mode == "myth":
        ky = floor - 1.15 * s - S * 0.55 - 12 * math.sin(t * 4)
        for i in range(16):  # rocket-style steam blast downward
            ph = ((t * 2.2 + i / 16) % 1.0)
            dx = (hsh(i, 1) - 0.5) * s * 0.9 * ph
            dot(c, kx + dx, ky + 1.1 * s + ph * S * 0.6, 8 + 18 * ph, WHITE, 0.7 * (1 - ph) * k_in)
        draw_kernel(c, kx, ky, s * k_in, heat=0.5)
        for side in (-1, 1):  # speed lines
            c.set_line_width(5)
            src(c, MUTED, 0.6 * k_in)
            c.move_to(kx + side * s * 1.3, ky - s * 0.2)
            c.line_to(kx + side * s * 1.3, ky + s * 0.9)
            c.stroke()
        text(c, "?", kx + s * 1.9, ky - s * 0.2, S * 0.9, YELLOW, ease_out((t - 0.3) / 0.3))
        q = ease_out(seg(t, 1.3, 1.6))
        if q > 0:
            c.set_line_width(22)
            src(c, RED, 0.95)
            r = S * 1.0
            c.move_to(kx - r, ky - r)
            c.line_to(kx - r + 2 * r * min(q * 2, 1), ky - r + 2 * r * min(q * 2, 1))
            c.stroke()
            if q > 0.5:
                k2 = (q - 0.5) * 2
                c.move_to(kx + r, ky - r)
                c.line_to(kx + r - 2 * r * k2, ky - r + 2 * r * k2)
                c.stroke()
            text(c, "MYTH", kx + S * 1.7, ky + S * 0.2, S * 0.42, RED, q, align="left")
        title(c, p, a, t)
        return
    # leg cycle
    P = 2.6
    u = ((t - 0.35) % P) / P if t > 0.35 else 0
    base = floor - 1.15 * s
    legx = kx - s * 0.25
    phase_names = [("LEG", 0.12, 0.42), ("SQUISH", 0.42, 0.6), ("KICK", 0.6, 1.0)]
    # trajectory preview (dotted arc)
    land_x = kx + S * 2.0
    apex = S * 0.8
    for k in range(18):
        q = k / 17
        xx = kx + (land_x - kx) * q
        yy = base - 4 * apex * q * (1 - q) - s * 0.6
        dot(c, xx, yy, 4, MUTED, 0.5 * clamp((t - 0.5) / 0.4))
    if u < 0.12:  # sizzling
        draw_kernel(c, kx + 3 * math.sin(t * 50), base, s * k_in, heat=0.6)
        title(c, p, a, t)
        return
    if u < 0.6:
        g = ease_out(seg(u, 0.12, 0.42))
        sq = ease_out(seg(u, 0.42, 0.6))
        leg_h = s * (0.15 + 0.85 * g) * (1 - 0.55 * sq)
        leg_w = s * (0.35 + 0.15 * g) * (1 + 0.6 * sq)
        lift = leg_h
        ky = base - lift * 0.9
        tilt = 0.35 * g
        # leg: white foam pushing on the pan
        c.save()
        c.translate(legx, floor - leg_h * 0.5)
        c.scale(leg_w, max(leg_h * 0.55, 1))
        c.arc(0, 0, 1, 0, TAU)
        c.restore()
        src(c, POP_EDGE, 1)
        c.set_line_width(6)
        c.stroke_preserve()
        src(c, WHITE, 1)
        c.fill()
        if sq > 0.1:  # spring lines
            for e in (-1, 1):
                c.set_line_width(4)
                src(c, YELLOW, sq)
                c.move_to(legx + e * (leg_w + 14), floor - 6)
                c.line_to(legx + e * (leg_w + 30), floor - 6)
                c.stroke()
        draw_kernel(c, kx, ky, s, heat=0.6, angle=tilt)
        dot(c, legx + s * 0.05, floor - leg_h * 0.9, s * 0.16, WHITE)
    else:
        q = seg(u, 0.6, 0.95)
        xx = kx + (land_x - kx) * q
        yy = base - 4 * apex * q * (1 - q) - s * 0.6 * q
        ang = 0.35 + TAU * ease_out(q)
        grow = ease_out(seg(u, 0.6, 0.85))
        if u < 0.72:
            draw_kernel(c, xx, yy, s * (1 - grow * 0.4), heat=0.6, angle=ang)
        draw_popcorn(c, xx, yy, s * 1.05, grow, ang)
        if u > 0.95:
            draw_popcorn(c, land_x, base - s * 0.5, s * 1.05, 1, 0)
        q2 = 1 - seg(u, 0.6, 0.75)
        for e in range(5):  # kick puff
            dot(c, legx + (e - 2) * 20 * (1 - q2 + 0.3), floor - 10, 10 * q2 + 2, WHITE, q2 * 0.8)
    # phase captions
    for k, (nm, a0, a1) in enumerate(phase_names):
        on = a0 <= u < a1
        xx = cx - S * 1.6 + k * S * 1.6
        yy = floor + 52
        text(c, nm, xx, yy, 36 if not p.short else 32, YELLOW if on else MUTED, clamp((t - 0.4) / 0.4))
    title(c, p, a, t)


def leaky_vs_sealed(c, p, t, dur, a):
    """Two cut-open grains: popcorn's hull holds the steam (pressure bar full); the other leaks (bar stays low)."""
    cx, cy, S, _ = geo(p)
    mode = a.get("mode", "rice")
    names = {"rice": "RICE", "corn": "SWEET CORN", "crack": "CRACKED", "dry": "DRIED OUT"}
    gap = S * (2.0 if not p.short else 1.22)
    s = S * (0.78 if not p.short else 0.74)
    ky = cy - S * 0.08
    k_in = ease_out_back(t / 0.5)
    phase = speed_phase(t, 4, 2.0)
    fs = 42 if not p.short else 34
    for side in (-1, 1):
        x = cx + side * gap
        good = side < 0
        din = ease_out_back((t - (0 if good else 0.15)) / 0.5)
        if din <= 0:
            continue
        text(c, "POPCORN" if good else names.get(mode, "RICE"), x, ky - 1.45 * s - 24, fs, YELLOW if good else WHITE, din)
        if good or mode in ("crack", "dry", "corn"):
            draw_section(c, x, ky, s * din, t, heat=0.3, water=0 if mode != "dry" or good else 0.4)
            c.save()
            c.translate(x, ky - 0.03 * s)
            kernel_path(c, s * 0.82 * din)
            c.restore()
            c.save()
            c.clip()
            n = 16 if (good or mode != "dry") else 3
            steam_dots(c, x, ky, s * din, n, phase if good else phase * 0.6, s * 0.075, 0.9)
            c.restore()
        else:  # rice grain: long, porous hull drawn as dashes
            c.save()
            c.translate(x, ky)
            c.rotate(-0.25)
            c.scale(din, din)
            c.save()
            c.scale(s * 0.62, s * 1.12)
            c.arc(0, 0, 1, 0, TAU)
            c.restore()
            src(c, STARCH, 1)
            c.fill_preserve()
            c.set_line_width(s * 0.09)
            c.set_dash([s * 0.18, s * 0.12])
            src(c, "#E8DDC0", 1)
            c.stroke()
            c.set_dash([])
            for i in range(10):
                gx, gy, _ = GRAN[i]
                dot(c, gx * s * 0.3, gy * s * 0.55, s * 0.06, WHITE, 0.6 * (0.5 + 0.5 * math.sin(t * 6 + i)))
            c.restore()
        # leaks
        if not good and mode != "dry":
            if mode == "crack":
                pts = [(0.62, -0.62)]
                c.set_line_width(10)
                src(c, INK, 1)
                c.move_to(x + 0.45 * s, ky - 0.82 * s)
                c.line_to(x + 0.62 * s, ky - 0.62 * s)
                c.line_to(x + 0.78 * s, ky - 0.66 * s)
                c.line_to(x + 0.95 * s, ky - 0.45 * s)
                c.stroke()
            elif mode == "corn":
                pts = [(-0.95, -0.2), (0.95, 0.0), (0.0, -1.04)]
            else:
                pts = [(math.cos(k * TAU / 8) * 0.68, math.sin(k * TAU / 8) * 1.1) for k in range(8)]
            for i in range(18):
                ph = ((t * 0.9 + i / 18) % 1.0)
                bx, by = pts[i % len(pts)]
                ln = math.hypot(bx, by) or 1
                ux, uy = bx / ln, by / ln
                d = s * (0.05 + 0.9 * ph)
                jit = 0.35 * (hsh(i, 2) - 0.5)
                ex = x + bx * s + (ux * math.cos(jit) - uy * math.sin(jit)) * d
                ey = ky + by * s + (uy * math.cos(jit) + ux * math.sin(jit)) * d
                dot(c, ex, ey, s * 0.06 * (1 + ph), WHITE, 0.8 * (1 - ph) * din)
        # pressure bar
        bw, bh = s * 2.1, 26
        by = ky + 1.25 * s + 56
        val = (0.95 if good else (0.25 if mode == "dry" else 0.12)) * ease_out(seg(t, 0.4, 2.0))
        val += (0.03 * math.sin(t * 9) if good else 0.04 * math.sin(t * 5 + 1))
        rrect(c, x - bw / 2, by, bw, bh, bh / 2)
        src(c, CARD, din)
        c.fill_preserve()
        c.set_line_width(3)
        src(c, WHITE, 0.5 * din)
        c.stroke()
        if val > 0.02:
            rrect(c, x - bw / 2 + 4, by + 4, (bw - 8) * clamp(val), bh - 8, (bh - 8) / 2)
            src(c, YELLOW if good else RED, din)
            c.fill()
        text(c, "PRESSURE", x, by + bh + 34, 28 if not p.short else 24, MUTED, din)
    title(c, p, a, t)


def draw_cob(c, x, y, s, angle=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    for side in (-1, 1):  # husk leaves
        c.move_to(0, s * 0.9)
        c.curve_to(side * s * 0.6, s * 0.4, side * s * 0.55, -s * 0.5, side * s * 0.2, -s * 0.9)
        c.curve_to(side * s * 0.25, -s * 0.3, side * s * 0.15, s * 0.4, 0, s * 0.9)
        src(c, "#5DBB63", 1)
        c.fill()
    rrect(c, -s * 0.28, -s * 0.85, s * 0.56, s * 1.6, s * 0.28)
    src(c, HULL_D, 1)
    c.fill()
    for r_ in range(9):
        for k in range(3):
            dot(c, -s * 0.15 + k * s * 0.15, -s * 0.72 + r_ * s * 0.17, s * 0.07, HULL)
    c.restore()


def draw_bucket(c, x, y, s, t):
    top, bot = y - s * 0.55, y + s * 0.75
    for i in range(5):
        x0 = x - s * 0.62 + i * s * 1.24 / 5
        x1 = x0 + s * 1.24 / 5
        b0 = x - s * 0.48 + i * s * 0.96 / 5
        b1 = b0 + s * 0.96 / 5
        c.move_to(x0, top)
        c.line_to(x1, top)
        c.line_to(b1, bot)
        c.line_to(b0, bot)
        c.close_path()
        src(c, RED if i % 2 == 0 else WHITE, 1)
        c.fill()
    for i in range(7):
        bx = x - s * 0.5 + i * s * 0.17
        by = top - s * 0.1 - s * 0.12 * math.sin(i * 1.3) - 3 * math.sin(t * 3 + i)
        popcorn_fast(c, bx, by, s * 0.2, 1, i * 0.7, seed=i, hull=False)


def timeline(c, p, t, dur, a):
    """6,700 years ago in Peru (cob, first pops) -> today's movie night (bucket, screen)."""
    cx, cy, S, _ = geo(p)
    focus = a.get("focus", "full")
    lx, rx = cx - S * (2.9 if not p.short else 1.85), cx + S * (2.9 if not p.short else 1.85)
    if focus == "past" and not p.short:
        lx = cx - S * 1.6
    ly = cy + S * 0.85
    q = ease_out(seg(t, 0.1, 0.9))
    c.set_line_width(8)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    src(c, MUTED, 0.8)
    c.move_to(lx, ly)
    c.line_to(lx + (rx - lx) * q, ly)
    c.stroke()
    for k in range(1, 12):
        xx = lx + (rx - lx) * k / 12
        if xx < lx + (rx - lx) * q:
            c.set_line_width(4)
            c.move_to(xx, ly - 12)
            c.line_to(xx, ly + 12)
            c.stroke()
    fs = 40 if not p.short else 32
    # past
    pin = ease_out_back((t - 0.2) / 0.5)
    dot(c, lx, ly, 16, YELLOW, clamp(pin))
    draw_cob(c, lx, cy - S * 0.1, S * 0.9 * max(pin, 0), -0.2)
    text(c, "6,700 YEARS AGO", lx, ly + 60, fs, WHITE, clamp(pin))
    text(c, "PERU", lx, ly + 60 + fs * 1.1, fs * 0.8, MUTED, clamp(pin))
    for i in range(4):  # first pops above the cob
        tp = 0.9 + i * 0.45
        if t > tp:
            u = (t - tp) % 1.8
            px = lx + S * (0.6 + 0.25 * i) * (1 if i % 2 else -1) * 0.8
            py = cy - S * 0.85 - 30 * math.sin(clamp(u / 0.6) * math.pi)
            popcorn_fast(c, px, py, S * 0.22, clamp(u / 0.3), 0.0, seed=i, hull=False)
    if focus == "past":  # a clay bowl of popcorn next to the cob
        bin_ = ease_out_back((t - 0.5) / 0.5)
        if bin_ > 0.02:
            bx, by = lx + S * (1.9 if not p.short else 1.5), cy + S * 0.12
            bw = S * 0.95 * bin_
            for k in range(6):
                popcorn_fast(c, bx - bw * 0.6 + k * bw * 0.24, by - S * 0.08 - 10 * (k % 2) - 4 * math.sin(t * 3 + k),
                             S * 0.2, 1, k * 0.8, seed=k + 3, hull=False)
            c.move_to(bx - bw, by)
            c.curve_to(bx - bw, by + bw * 0.75, bx + bw, by + bw * 0.75, bx + bw, by)
            c.close_path()
            src(c, "#C0703A", 1)
            c.fill()
            c.set_line_width(5)
            src(c, "#8A4A22", 1)
            c.move_to(bx - bw, by)
            c.line_to(bx + bw, by)
            c.stroke()
            for k in range(3):
                src(c, "#E8A86A", 0.8)
                c.set_line_width(4)
                c.move_to(bx - bw * 0.6 + k * bw * 0.6 - 18, by + bw * 0.28)
                c.line_to(bx - bw * 0.6 + k * bw * 0.6 + 18, by + bw * 0.28)
                c.stroke()
    # today
    if focus == "full":
        g = ease_out(seg(t, 0.6, 2.2))
        mx = lx + (rx - lx) * g
        glow(c, mx, ly, 60, YELLOW, 0.5)
        dot(c, mx, ly, 12, WHITE)
        rin = ease_out_back((t - 1.9) / 0.5)
        if rin > 0.02:
            dot(c, rx, ly, 16, YELLOW)
            # cinema screen
            sw, sh = S * 1.5 * rin, S * 0.85 * rin
            rrect(c, rx - sw / 2, cy - S * 1.15 - sh / 2 + S * 0.25, sw, sh, 10)
            src(c, CARD, 1)
            c.fill_preserve()
            c.set_line_width(5)
            src(c, WHITE, 0.8)
            c.stroke()
            gl = cairo.LinearGradient(rx - sw / 2, 0, rx + sw / 2, 0)
            gl.add_color_stop_rgba(0, *rgb(YELLOW), 0.15)
            gl.add_color_stop_rgba(0.5 + 0.4 * math.sin(t * 1.5), *rgb(YELLOW), 0.45)
            gl.add_color_stop_rgba(1, *rgb(YELLOW), 0.1)
            c.set_source(gl)
            rrect(c, rx - sw / 2 + 12, cy - S * 1.15 - sh / 2 + S * 0.25 + 12, sw - 24, sh - 24, 6)
            c.fill()
            draw_bucket(c, rx, cy + S * 0.05, S * 0.48 * rin, t)
            text(c, "MOVIE NIGHT", rx, ly + 60, fs, WHITE, clamp(rin))
            text(c, "TODAY", rx, ly + 60 + fs * 1.1, fs * 0.8, MUTED, clamp(rin))
    title(c, p, a, t)


def recap_chain(c, p, t, dur, a):
    """Four cards: water -> steam -> crack at 180 °C -> pop. `steps` picks which light up (default: one by one)."""
    cx, cy, S, _ = geo(p)
    steps = a.get("steps")
    names = ["WATER", "STEAM", "180°C CRACK", "POP!"]
    if p.short:
        cw, ch = S * 1.85, S * 1.45
        pos = [(cx - cw * 0.55, cy - ch * 0.58), (cx + cw * 0.55, cy - ch * 0.58),
               (cx - cw * 0.55, cy + ch * 0.58), (cx + cw * 0.55, cy + ch * 0.58)]
        cw, ch = cw * 0.98, ch * 0.98
    else:
        cw, ch = S * 1.65, S * 2.15
        pos = [(cx + (i - 1.5) * cw * 1.17, cy) for i in range(4)]
    for i, (x, y) in enumerate(pos):
        din = ease_out_back((t - 0.08 - i * 0.12) / 0.45)
        if din <= 0:
            continue
        if steps is None:
            hi = 1.0 if t > 0.5 + i * 0.55 else 0.0
        else:
            hi = 1.0 if i in steps else 0.0
        al = 0.45 + 0.55 * hi
        c.save()
        c.translate(x, y)
        c.scale(din, din)
        rrect(c, -cw / 2, -ch / 2, cw, ch, 26)
        src(c, CARD, 0.95)
        c.fill_preserve()
        c.set_line_width(6 if hi else 3)
        src(c, YELLOW if hi else MUTED, 1 if hi else 0.5)
        c.stroke()
        ks = min(cw, ch) * 0.24
        gy = -ch * 0.08
        tt = t if hi else 0.0
        if i == 0:
            draw_section(c, 0, gy, ks, tt, water_hi=hi)
        elif i == 1:
            draw_section(c, 0, gy, ks, tt, heat=0.6, water=0)
            c.save()
            c.translate(0, gy - 0.03 * ks)
            kernel_path(c, ks * 0.82)
            c.restore()
            c.save()
            c.clip()
            steam_dots(c, 0, gy, ks, 12, speed_phase(tt, 4, 1) if hi else 1.0, ks * 0.08)
            c.restore()
            draw_flames(c, 0, gy + ks * 1.95, ks * 1.6, tt, 4, ks * 0.55, 0.9)
        elif i == 2:
            sh = 4 * math.sin(tt * 50) * hi
            draw_kernel(c, sh, gy, ks, heat=0.8)
            c.set_line_width(6)
            src(c, INK, 1)
            c.move_to(0.05 * ks, gy - 1.0 * ks)
            c.line_to(-0.08 * ks, gy - 0.6 * ks)
            c.line_to(0.12 * ks, gy - 0.3 * ks)
            c.line_to(-0.02 * ks, gy)
            c.stroke()
            for j in range(6):
                ph = ((tt * 1.3 + j / 6) % 1.0)
                dot(c, ((j % 2) * 2 - 1) * ks * 0.5 * ph, gy - ks - ph * ks * 0.7, 5 + 12 * ph, WHITE,
                    0.6 * (1 - ph) * hi)
        else:
            bob = 6 * math.sin(tt * 3)
            draw_popcorn(c, 0, gy + bob, ks * 1.15, 1, 0.1 * math.sin(tt * 2))
        text(c, names[i], 0, ch / 2 - ch * 0.1, (36 if not p.short else 32), WHITE if hi else MUTED, 1)
        text(c, str(i + 1), -cw / 2 + 34, -ch / 2 + 52, 34, YELLOW if hi else MUTED, al)
        c.restore()
        if i < 3 and not p.short:
            arrow_line(c, x + cw / 2 + 10, y, x + cw * 0.67 - 10, y, 5, YELLOW, din * 0.8, head=12)
    title(c, p, a, t)
