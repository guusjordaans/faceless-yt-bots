"""Own animations for Hidden Why: brand-style motion graphics drawn with cairo, no stock footage.

A scene gets an `anim` object (written by the scriptwriter):
  {"layout": "hero", "icon": "popcorn", "label": "POP!", "motion": "pulse"}
  {"layout": "pair", "icons": ["droplet", "wind"], "connector": "arrow", "labels": ["water", "steam"]}
  {"layout": "flow", "icons": ["flame", "thermometer", "popcorn"], "labels": ["heat", "180°C", "pop"]}
  {"layout": "grid", "icon": "popcorn", "count": 12, "highlight": 3, "label": "3 out of 12"}
  {"layout": "bars", "bars": [{"label": "pop", "value": 96}, {"label": "dud", "value": 4}], "unit": "%"}
  {"layout": "meter", "value": 90, "icon": "gauge", "label": "10x air pressure"}   (needle swings to value 0-100)
  {"layout": "burst", "icon": "bean", "to_icon": "popcorn", "label": "pop!"}       (swells, shakes, explodes, new icon)
  {"layout": "rise", "value": 85, "icon": "flame", "label": "180°C"}              (column fills up like a thermometer)
  {"layout": "backdrop"}   (only the moving background: used under big animated numbers)
  {"layout": "custom", "module": "popcorn", "fn": "kernel_cross_section", "icon": "bean"}
      hand-drawn scene by the animator bot (producer/scenes/<module>.py, see agents/09-animator.md);
      "icon" is the fallback if the function fails.
Icons are Lucide icons (ISC licence, producer/icons). motion: float | pulse | spin | shake | rise | grow | none.
Colours: Ink #0B0F17, Panel #161D2B, Yellow #FFD23F, White #F5F7FA, Muted #8B95A8.
"""
import io
import math
import random
import subprocess
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
import cairosvg

ICONS = Path(__file__).parent / "icons"
INK, PANEL, YELLOW, WHITE, MUTED = "#0B0F17", "#161D2B", "#FFD23F", "#F5F7FA", "#8B95A8"
CONNECT = {"arrow": "arrow-right", "vs": None, "plus": "plus", "equals": "equal", "not": "x"}


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def icon_exists(name):
    return (ICONS / f"{name}.svg").exists()


@lru_cache(maxsize=256)
def icon_surface(name, color, size):
    p = ICONS / f"{name}.svg"
    if not p.exists():
        p = ICONS / "circle-help.svg"
    svg = p.read_text().replace("currentColor", color).replace('stroke-width="2"', 'stroke-width="1.7"')
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=size, output_height=size)
    return cairo.ImageSurface.create_from_png(io.BytesIO(png))


def ease_out_back(x):
    x = min(max(x, 0), 1)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ease_out(x):
    x = min(max(x, 0), 1)
    return 1 - (1 - x) ** 3


class Painter:
    def __init__(self, W, H, seed):
        self.W, self.H = W, H
        self.short = H > W
        rnd = random.Random(seed)
        self.dots = [(rnd.random(), rnd.random(), rnd.uniform(1.5, 4), rnd.uniform(0.004, 0.012), rnd.uniform(0, 6.3))
                     for _ in range(46)]
        self.font = "Inter"

    # ------------------------------------------------------------ pieces
    def background(self, c, t):
        W, H = self.W, self.H
        c.set_source_rgb(*rgb(INK))
        c.paint()
        g = cairo.RadialGradient(W * 0.5, H * 0.42, 0, W * 0.5, H * 0.42, max(W, H) * 0.65)
        r, gg, b = rgb(PANEL)
        g.add_color_stop_rgba(0, r, gg, b, 1)
        g.add_color_stop_rgba(1, r, gg, b, 0)
        c.set_source(g)
        c.paint()
        for x, y, rad, sp, ph in self.dots:  # slow drifting particles
            yy = (y - sp * t) % 1.0
            xx = x + 0.01 * math.sin(t * 0.6 + ph)
            c.set_source_rgba(*rgb(MUTED), 0.18 + 0.12 * math.sin(t + ph))
            c.arc(xx * W, yy * H, rad, 0, 2 * math.pi)
            c.fill()

    def disc(self, c, x, y, r, prog, glow=True):
        """Panel disc with a yellow ring that draws itself on."""
        if glow:
            g = cairo.RadialGradient(x, y, r * 0.6, x, y, r * 1.6)
            g.add_color_stop_rgba(0, *rgb(YELLOW), 0.10 * prog)
            g.add_color_stop_rgba(1, *rgb(YELLOW), 0)
            c.set_source(g)
            c.arc(x, y, r * 1.6, 0, 2 * math.pi)
            c.fill()
        c.set_source_rgba(*rgb("#1B2436"), 0.95)
        c.arc(x, y, r, 0, 2 * math.pi)
        c.fill()
        c.set_line_width(max(4, r * 0.05))
        c.set_source_rgb(*rgb(YELLOW))
        c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * ease_out(prog))
        c.stroke()

    def icon(self, c, name, x, y, size, scale=1.0, angle=0.0, alpha=1.0, color=WHITE):
        if scale <= 0.01 or alpha <= 0.01:
            return
        surf = icon_surface(name, color, int(size))
        c.save()
        c.translate(x, y)
        c.rotate(angle)
        c.scale(scale, scale)
        c.set_source_surface(surf, -size / 2, -size / 2)
        c.paint_with_alpha(alpha)
        c.restore()

    def label(self, c, text, x, y, size, color=WHITE, alpha=1.0, box=False):
        if not text or alpha <= 0.01:
            return
        text = text.upper()
        c.select_font_face(self.font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(size)
        ext = c.text_extents(text)
        tw = ext[4]
        if box:
            pad = size * 0.28
            c.set_source_rgba(*rgb(YELLOW), alpha)
            c.rectangle(x - tw / 2 - pad, y - size * 0.95, tw + 2 * pad, size * 1.3)
            c.fill()
            color = INK
        c.set_source_rgba(*rgb(color), alpha)
        c.move_to(x - tw / 2, y)
        c.show_text(text)

    def motion(self, kind, t, i=0):
        """(dx, dy, scale, angle) for an idle motion."""
        ph = i * 1.3
        if kind == "pulse":
            return 0, 0, 1 + 0.06 * math.sin(t * 5 + ph), 0
        if kind == "spin":
            return 0, 0, 1, t * 0.9
        if kind == "shake":
            return 6 * math.sin(t * 38 + ph), 0, 1, 0.04 * math.sin(t * 31 + ph)
        if kind == "rise":
            return 0, -30 * ease_out(t / 3), 1, 0
        if kind == "grow":
            return 0, 0, 0.85 + 0.25 * ease_out(t / 3), 0
        if kind == "none":
            return 0, 0, 1, 0
        return 0, 10 * math.sin(t * 1.6 + ph), 1, 0.03 * math.sin(t * 1.1 + ph)  # float

    def arrow(self, c, x1, y, x2, prog):
        if prog <= 0:
            return
        xe = x1 + (x2 - x1) * ease_out(prog)
        c.set_source_rgb(*rgb(YELLOW))
        c.set_line_width(8)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(x1, y)
        c.line_to(xe, y)
        c.stroke()
        if prog > 0.6:
            c.move_to(xe - 22, y - 18)
            c.line_to(xe, y)
            c.line_to(xe - 22, y + 18)
            c.stroke()

    # ------------------------------------------------------------ layouts
    def frame(self, c, a, t, dur):
        self.background(c, t)
        lay = a.get("layout", "hero")
        getattr(self, "lay_" + lay, self.lay_hero)(c, a, t, dur)

    def center_y(self):
        return self.H * (0.31 if self.short else 0.42)

    def lay_backdrop(self, c, a, t, dur):
        pass

    def lay_hero(self, c, a, t, dur):
        W, H = self.W, self.H
        cy = self.center_y()
        r = W * 0.22 if self.short else H * 0.25
        pop = ease_out_back(t / 0.55)
        self.disc(c, W / 2, cy, r * min(pop, 1.05), min(t / 0.9, 1))
        dx, dy, sc, ang = self.motion(a.get("motion", "float"), t)
        self.icon(c, a.get("icon", "circle-help"), W / 2 + dx, cy + dy, r * 1.15, pop * sc, ang)
        self.label(c, a.get("label", ""), W / 2, cy + r + (90 if not self.short else 80), 64 if not self.short else 54,
                   alpha=ease_out((t - 0.4) / 0.4), box=True)

    def lay_pair(self, c, a, t, dur):
        W, H = self.W, self.H
        cy = self.center_y()
        icons = (a.get("icons") or ["circle-help", "circle-help"])[:2]
        labels = (a.get("labels") or ["", ""]) + ["", ""]
        gap = W * (0.25 if not self.short else 0.27)
        r = H * 0.17 if not self.short else W * 0.15
        pos = [(W / 2 - gap, cy), (W / 2 + gap, cy)]
        for k, (x, y) in enumerate(pos):
            st = k * 0.7
            pop = ease_out_back((t - st) / 0.5)
            self.disc(c, x, y, r * min(pop, 1.05), min(max(t - st, 0) / 0.8, 1))
            dx, dy, sc, ang = self.motion(a.get("motion", "float"), t, k)
            self.icon(c, icons[k], x + dx, y + dy, r * 1.15, pop * sc, ang, color=WHITE if k == 0 else YELLOW)
            self.label(c, labels[k], x, y + r + 75, 52, alpha=ease_out((t - st - 0.3) / 0.4))
        conn = a.get("connector", "arrow")
        cp = (t - 0.45) / 0.5
        mx, my = W / 2, cy
        if conn == "arrow":
            self.arrow(c, pos[0][0] + r + 20, cy, pos[1][0] - r - 20, cp)
        elif conn == "vs":
            self.label(c, "VS", mx, my + 28, 80 if not self.short else 64, YELLOW, alpha=ease_out(cp))
        elif CONNECT.get(conn):
            self.icon(c, CONNECT[conn], mx, my, 110, ease_out_back(cp), color=YELLOW)

    def lay_flow(self, c, a, t, dur):
        W, H = self.W, self.H
        icons = (a.get("icons") or ["circle-help"])[:4]
        labels = (a.get("labels") or []) + [""] * 4
        n = len(icons)
        step = max(0.45, min(1.1, (dur - 0.8) / max(n, 1)))
        r = min(W / (n * 4.2), H * 0.15) if not self.short else W / (n * 3.3)
        pos = [(W * (k + 0.5) / n, self.center_y()) for k in range(n)]
        for k, (x, y) in enumerate(pos):
            st = k * step
            pop = ease_out_back((t - st) / 0.45)
            self.disc(c, x, y, r * min(pop, 1.05), min(max(t - st, 0) / 0.7, 1), glow=False)
            dx, dy, sc, ang = self.motion(a.get("motion", "float"), t, k)
            last = k == n - 1
            self.icon(c, icons[k], x + dx, y + dy, r * 1.2, pop * sc, ang, color=YELLOW if last else WHITE)
            self.label(c, labels[k], x, y + r + 70, 44 if not self.short else 38, alpha=ease_out((t - st - 0.2) / 0.4))
            if k < n - 1:
                self.arrow(c, x + r + 18, y, pos[k + 1][0] - r - 18, (t - st - 0.35) / 0.4)

    def lay_grid(self, c, a, t, dur):
        W, H = self.W, self.H
        n = max(1, min(int(a.get("count", 12)), 40))
        hl = max(0, min(int(a.get("highlight", 0)), n))
        cols = math.ceil(math.sqrt(n * (1.8 if not self.short else 1.6)))
        rows = math.ceil(n / cols)
        area_w, area_h = (W * 0.7, H * 0.5) if not self.short else (W * 0.84, H * 0.28)
        cell = min(area_w / cols, area_h / rows)
        x0 = W / 2 - cell * cols / 2 + cell / 2
        y0 = self.center_y() - cell * rows / 2 + cell / 2 - (0 if not self.short else H * 0.03)
        per = min(0.12, (dur * 0.4) / n)
        t_hl = min(n * per + 0.3, dur * 0.55)
        for k in range(n):
            x = x0 + (k % cols) * cell
            y = y0 + (k // cols) * cell
            pop = ease_out_back((t - k * per) / 0.35)
            on = k < hl and t > t_hl
            dx, dy, sc, ang = self.motion("pulse" if on else "none", t, k)
            self.icon(c, a.get("icon", "circle"), x, y, cell * 0.72, pop * sc, color=YELLOW if on else MUTED if hl else WHITE)
        self.label(c, a.get("label", ""), W / 2, y0 + rows * cell + 40, 60, alpha=ease_out((t - t_hl) / 0.4), box=True)

    def lay_bars(self, c, a, t, dur):
        W, H = self.W, self.H
        bars = (a.get("bars") or [{"label": "", "value": 1}])[:5]
        unit = a.get("unit", "")
        vmax = max(float(b.get("value", 0)) for b in bars) or 1
        n = len(bars)
        area_w, base, top = (W * 0.6, H * 0.7, H * 0.18) if not self.short else (W * 0.8, H * 0.38, H * 0.1)
        bw = area_w / n * 0.6
        for k, b in enumerate(bars):
            x = W / 2 - area_w / 2 + area_w * (k + 0.5) / n
            v = float(b.get("value", 0))
            g = ease_out((t - 0.2 - k * 0.25) / 0.9)
            h = (base - top) * v / vmax * g
            c.set_source_rgb(*rgb(YELLOW if v == vmax else MUTED))
            c.rectangle(x - bw / 2, base - h, bw, h)
            c.fill()
            val = v * g
            txt = (f"{val:,.0f}" if v == int(v) else f"{val:,.1f}") + unit
            self.label(c, txt, x, base - h - 24, 54, alpha=min(g * 2, 1))
            self.label(c, b.get("label", ""), x, base + (70 if not self.short else 56), 44 if not self.short else 38, MUTED)


def _lay_meter(self, c, a, t, dur):
    """Gauge whose needle swings up to `value` (0-100 of the dial), e.g. pressure or temperature."""
    W, H = self.W, self.H
    cx, cy = W / 2, self.center_y() + (H * 0.08 if not self.short else W * 0.12)
    r = H * 0.28 if not self.short else W * 0.36
    prog = ease_out((t - 0.2) / 1.6)
    v = max(0.0, min(float(a.get("value", 80)), 100.0)) / 100
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(r * 0.12)
    c.set_source_rgb(*rgb("#1B2436"))
    c.arc(cx, cy, r, math.pi, 2 * math.pi)
    c.stroke()
    c.set_source_rgb(*rgb(YELLOW))
    c.arc(cx, cy, r, math.pi, math.pi + math.pi * v * prog)
    c.stroke()
    ang = math.pi + math.pi * v * prog + 0.02 * math.sin(t * 9) * (prog > 0.95)
    c.set_line_width(r * 0.045)
    c.set_source_rgb(*rgb(WHITE))
    c.move_to(cx, cy)
    c.line_to(cx + math.cos(ang) * r * 0.82, cy + math.sin(ang) * r * 0.82)
    c.stroke()
    c.arc(cx, cy, r * 0.07, 0, 2 * math.pi)
    c.fill()
    if a.get("icon"):
        self.icon(c, a["icon"], cx, cy - r * 0.45, r * 0.35, ease_out_back(t / 0.5), color=MUTED)
    self.label(c, a.get("label", ""), cx, cy + r * 0.32 + 30, 60 if not self.short else 48,
               alpha=ease_out((t - 1.2) / 0.4), box=True)


def _lay_burst(self, c, a, t, dur):
    """Icon swells, shakes, then bursts: particles fly out and a second icon pops in."""
    W, H = self.W, self.H
    cx, cy = W / 2, self.center_y()
    r = H * 0.2 if not self.short else W * 0.2
    tb = min(1.4, dur * 0.4)  # moment of the burst
    rnd = random.Random(3)
    if t < tb:
        sw = 0.7 + 0.45 * (t / tb) ** 2
        sh = 8 * (t / tb) ** 3 * math.sin(t * 45)
        self.icon(c, a.get("icon", "bean"), cx + sh, cy, r * 1.1, sw, 0.05 * math.sin(t * 40) * (t / tb))
    else:
        k = t - tb
        for i in range(26):
            ang = rnd.uniform(0, 2 * math.pi)
            sp = rnd.uniform(0.6, 1.3) * r * 2.2
            d = sp * ease_out(k / 0.8)
            c.set_source_rgba(*rgb(YELLOW if i % 3 else WHITE), max(0, 1 - k / 1.4))
            c.arc(cx + math.cos(ang) * d, cy + math.sin(ang) * d, 9 * max(0.2, 1 - k / 1.4), 0, 2 * math.pi)
            c.fill()
        self.disc(c, cx, cy, r * min(ease_out_back(k / 0.45), 1.05), min(k / 0.6, 1))
        self.icon(c, a.get("to_icon", a.get("icon", "popcorn")), cx, cy, r * 1.15, ease_out_back(k / 0.45), color=YELLOW)
    self.label(c, a.get("label", ""), cx, cy + r + 90, 64 if not self.short else 54, alpha=ease_out((t - tb - 0.3) / 0.4),
               box=True)


def _lay_rise(self, c, a, t, dur):
    """Thermometer-style column that fills up to `value` percent with a label: heating, growing, filling."""
    W, H = self.W, self.H
    cx = W / 2
    top, bot = (H * 0.12, H * 0.68) if not self.short else (H * 0.08, H * 0.44)
    w = H * 0.07 if not self.short else W * 0.1
    v = max(0.0, min(float(a.get("value", 80)), 100.0)) / 100
    prog = ease_out((t - 0.2) / 1.8)
    c.set_source_rgb(*rgb("#1B2436"))
    c.rectangle(cx - w / 2, top, w, bot - top)
    c.fill()
    c.arc(cx, bot + w * 0.6, w, 0, 2 * math.pi)
    c.fill()
    lvl = bot - (bot - top) * v * prog
    c.set_source_rgb(*rgb(YELLOW))
    c.rectangle(cx - w * 0.3, lvl, w * 0.6, bot - lvl + w * 0.3)
    c.fill()
    c.arc(cx, bot + w * 0.6, w * 0.75, 0, 2 * math.pi)
    c.fill()
    if a.get("icon"):
        self.icon(c, a["icon"], cx + w * 2.6, lvl, w * 2.2, ease_out_back(t / 0.5), color=WHITE)
    self.label(c, a.get("label", ""), cx - w * 3.2 if not self.short else cx, lvl + 20 if not self.short else bot + w * 2.6,
               56 if not self.short else 46, alpha=ease_out((t - 1.0) / 0.4), box=True)


def _lay_custom(self, c, a, t, dur):
    """Hand-made scene by the animator bot: producer/scenes/<module>.py, function <fn>(c, p, t, dur, a)."""
    try:
        fn = _custom_fn(a["module"], a["fn"])
        c.save()
        fn(c, self, t, dur, a)
        c.restore()
    except Exception as e:  # never break a render: fall back to a hero with the given icon
        if not getattr(self, "_warned", False):
            print(f"  custom scene {a.get('module')}.{a.get('fn')} failed: {e!r} -> hero fallback")
            self._warned = True
        self.lay_hero(c, {"icon": a.get("icon", "circle-help"), "label": a.get("label", "")}, t, dur)


@lru_cache(maxsize=64)
def _custom_fn(module, fn):
    import importlib.util
    path = Path(__file__).parent / "scenes" / f"{module}.py"
    spec = importlib.util.spec_from_file_location(f"scenes_{module}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, fn)


Painter.lay_custom = _lay_custom
Painter.lay_meter = _lay_meter
Painter.lay_burst = _lay_burst
Painter.lay_rise = _lay_rise


def render_anim_scene(anim, audio, secs, out, W, H, FPS, seed=0):
    """Draw the scene frame by frame and mux it with the narration (same codec settings as stock scenes)."""
    p = Painter(W, H, seed)
    n = max(1, int(round(secs * FPS)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_GOOD)
    fade = f"fade=t=in:st=0:d=0.25,fade=t=out:st={max(0, secs - 0.25):.2f}:d=0.25"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(audio), "-t", f"{secs:.3f}", "-map", "0:v", "-map", "1:a",
           "-vf", f"{fade},format=yuv420p", "-af", f"apad=whole_dur={secs:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(n):
        t = f / FPS
        ctx.save()
        z = 1 + 0.035 * t / max(secs, 0.1)  # slow camera push-in
        ctx.translate(W / 2, H / 2)
        ctx.scale(z, z)
        ctx.translate(-W / 2, -H / 2)
        p.frame(ctx, anim, t, secs)
        ctx.restore()
        surf.flush()
        proc.stdin.write(bytes(surf.get_data()))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"anim render failed for {out}")


def still(anim, out, W, H, t=3.0, thumb=False):
    """One frame as PNG (used for thumbnails: icon big on the right, clear of the title text)."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    p = Painter(W, H, 7)
    if thumb:
        p.background(ctx, t)
        ctx.translate(W * 0.24, H * 0.08)
        ctx.translate(W / 2, H * 0.42)
        ctx.scale(1.35, 1.35)
        ctx.translate(-W / 2, -H * 0.42)
        p.disc(ctx, W / 2, H * 0.42, H * 0.25, 1)
        p.icon(ctx, anim.get("icon", "circle-help"), W / 2, H * 0.42, H * 0.25 * 1.15, color=YELLOW)
    else:
        p.frame(ctx, anim, t, t + 1)
    surf.write_to_png(str(out))
