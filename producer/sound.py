"""Our own sound design, generated in code (no licences needed): a soft ambient music bed and small
sound effects (whoosh on scene changes, pop on bursts/pop-ins). Mixed quietly under the narration."""
import wave

import numpy as np

SR = 48000


def _write(path, x):
    x = np.clip(x, -1, 1)
    st = np.repeat((x * 32767).astype(np.int16)[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())


def music_bed(seconds, path, seed=0):
    """Calm pad: Am - F - C - G, 4 s per chord, warm sines with slow attack/release, gentle pulse."""
    rnd = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # MIDI
    out = np.zeros(n)
    dur = 4.0
    seg = int(dur * SR)
    env = np.ones(seg)
    a = int(1.2 * SR)
    env[:a] = np.linspace(0, 1, a) ** 2
    env[-a:] = np.linspace(1, 0, a) ** 2
    for k in range(int(np.ceil(seconds / dur)) + 1):
        notes = chords[k % 4]
        s0 = int(k * dur * SR) - int(0.6 * SR)
        for m in notes + (notes[0] - 12,):
            f = 440 * 2 ** ((m - 69) / 12)
            tt = np.arange(seg) / SR
            w = (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt + 0.3)) * env
            w *= 0.9 + 0.1 * np.sin(2 * np.pi * 0.25 * tt + rnd.random() * 6)
            lo, hi = max(s0, 0), min(s0 + seg, n)
            if hi > lo:
                out[lo:hi] += w[lo - s0:hi - s0] * (0.5 if m < notes[0] else 0.22)
    # soft high "sparkle" every 2 s
    for k in range(int(seconds / 2)):
        s0 = int((k * 2 + 1) * SR)
        f = 440 * 2 ** ((chords[(k // 2) % 4][rnd.integers(0, 3)] + 12 - 69) / 12)
        ln = int(1.5 * SR)
        if s0 + ln < n:
            tt = np.arange(ln) / SR
            out[s0:s0 + ln] += 0.08 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3)
    fade = int(2 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= np.max(np.abs(out)) + 1e-9
    _write(path, out * 0.8)


def _whoosh(rnd):
    ln = int(0.45 * SR)
    noise = rnd.standard_normal(ln)
    tt = np.linspace(0, 1, ln)
    env = np.sin(np.pi * tt) ** 2
    # sweep: crude band movement by mixing two smoothings
    lo = np.convolve(noise, np.ones(40) / 40, mode="same")
    hi = noise - np.convolve(noise, np.ones(6) / 6, mode="same")
    return (lo * (1 - tt) + hi * tt * 0.5) * env * 0.5


def _pop(rnd):
    ln = int(0.12 * SR)
    tt = np.arange(ln) / SR
    f = 900 * np.exp(-tt * 25) + 180
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-tt * 38) + 0.3 * rnd.standard_normal(ln) * np.exp(-tt * 90)) * 0.9


def _tick(rnd):
    ln = int(0.03 * SR)
    tt = np.arange(ln) / SR
    return np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 220) * 0.35


def sfx_track(seconds, events, path, seed=0):
    """events: list of (time, kind) with kind in whoosh | pop | tick."""
    rnd = np.random.default_rng(seed)
    n = int(seconds * SR) + SR
    out = np.zeros(n)
    gen = {"whoosh": _whoosh, "pop": _pop, "tick": _tick}
    for t0, kind in events:
        s = gen.get(kind)
        if not s:
            continue
        x = s(rnd)
        i = int(t0 * SR)
        if 0 <= i < n - len(x):
            out[i:i + len(x)] += x
    _write(path, out[:int(seconds * SR)])
