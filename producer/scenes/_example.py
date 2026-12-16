"""Example of hand-made scenes for the animator bot. Each function draws ONE frame.

Signature: fn(c, p, t, dur, a)
  c   : cairocffi Context (already cleared? NO: the background is drawn for you first; draw on top)
  p   : Painter with helpers: p.W, p.H, p.short, p.center_y(), p.disc(c,x,y,r,prog), p.icon(c,name,x,y,size,scale,angle,alpha,color),
        p.label(c,text,x,y,size,color,alpha,box), p.arrow(c,x1,y,x2,prog)
  t   : seconds since scene start;  dur: scene length in seconds;  a: the anim dict from the script
Use the module-level helpers from anim (rgb, ease_out, ease_out_back) and brand colours INK PANEL YELLOW WHITE MUTED.
Keep the drawing in the upper ~75% of the frame (captions sit at the bottom; on Shorts graphics top 45%, captions at 66%).
Everything must be deterministic in t (no random without a fixed seed) and fast (< 10 ms per frame).
"""
import math

from anim import INK, MUTED, PANEL, WHITE, YELLOW, ease_out, ease_out_back, rgb  # noqa: F401


def steam_pressure(c, p, t, dur, a):
    """A kernel (ellipse) with steam dots bouncing inside; the shell glows as pressure rises, then cracks."""
    W, H = p.W, p.H
    cx, cy = W / 2, p.center_y()
    r = (H * 0.22) if not p.short else W * 0.22
    grow = 1 + 0.12 * ease_out(t / max(dur * 0.7, 0.1))
    c.save()
    c.translate(cx, cy)
    c.scale(grow, grow * 1.25)
    c.arc(0, 0, r, 0, 2 * math.pi)
    c.restore()
    c.set_source_rgb(*rgb(PANEL))
    c.fill_preserve()
    heat = min(t / max(dur * 0.7, 0.1), 1)
    c.set_source_rgba(*rgb(YELLOW), 0.4 + 0.6 * heat)
    c.set_line_width(10)
    c.stroke()
    for i in range(18):  # steam molecules
        ang = i * 2.4 + t * (1.5 + i % 5) * (1 + heat * 2)
        rr = r * 0.75 * abs(math.sin(i * 1.7 + t * (2 + heat * 4)))
        c.set_source_rgba(*rgb(WHITE), 0.8)
        c.arc(cx + math.cos(ang) * rr, cy + math.sin(ang) * rr * 1.2, 9, 0, 2 * math.pi)
        c.fill()
    p.label(c, a.get("label", ""), cx, cy + r * 1.45 + 40, 60, alpha=ease_out((t - 0.5) / 0.4), box=True)
