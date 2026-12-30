"""Zero-dependency deterministic 48kHz stereo procedural SFX synthesizer for VlogCraft.

Generates 10 crisp, tactile WAV assets into `<root>/library/sfx/` using only
Python's stdlib (`array`, `math`, `random`, `wave`). Peak levels are strictly <= 0.90.
"""

from __future__ import annotations

import array
import math
import random
import wave
from pathlib import Path
from typing import Callable, Dict, List, Tuple

SR = 48000
MAX_PEAK = 0.90


def _write_stereo_wav(path: Path, left: List[float], right: List[float] | None = None, sr: int = SR) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    r_arr = left if right is None else right
    n = min(len(left), len(r_arr))
    peak = 0.0
    for i in range(n):
        al = abs(left[i])
        ar = abs(r_arr[i])
        if al > peak:
            peak = al
        if ar > peak:
            peak = ar
    gain = (MAX_PEAK / peak) if peak > MAX_PEAK else 1.0
    buf = array.array("h", [0] * (n * 2))
    for i in range(n):
        lv = max(-MAX_PEAK, min(MAX_PEAK, left[i] * gain))
        rv = max(-MAX_PEAK, min(MAX_PEAK, r_arr[i] * gain))
        buf[2 * i] = int(lv * 32767.0)
        buf[2 * i + 1] = int(rv * 32767.0)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(buf.tobytes())
    return path


def _normalize(sig: List[float], target_peak: float = 0.78) -> List[float]:
    peak = max((abs(x) for x in sig), default=0.0)
    if peak < 1e-6:
        return sig
    scale = min(MAX_PEAK, target_peak) / peak
    return [x * scale for x in sig]


def _biquad_bp(samples: List[float], fc_start: float, fc_end: float, q: float = 1.2) -> List[float]:
    """Smooth time-varying 2-pole bandpass filter (Audio EQ Cookbook)."""
    out = [0.0] * len(samples)
    x1 = x2 = y1 = y2 = 0.0
    n = max(1, len(samples) - 1)
    for i, x0 in enumerate(samples):
        u = i / n
        fc = fc_start + (fc_end - fc_start) * u
        w0 = 2.0 * math.pi * max(60.0, min(SR * 0.44, fc)) / SR
        alpha = math.sin(w0) / (2.0 * max(0.25, q))
        cosw = math.cos(w0)
        a0 = 1.0 + alpha
        b0 = alpha / a0
        b2 = -alpha / a0
        a1 = (-2.0 * cosw) / a0
        a2 = (1.0 - alpha) / a0
        y0 = b0 * x0 + b2 * x2 - a1 * y1 - a2 * y2
        x2 = x1
        x1 = x0
        y2 = y1
        y1 = y0
        out[i] = y0
    return out


def _noise(rng: random.Random, n: int) -> List[float]:
    return [rng.uniform(-1.0, 1.0) for _ in range(n)]


def _gen_whoosh_soft(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.42
    n = int(dur * SR)
    nz_l = _biquad_bp(_noise(rng, n), 340.0, 1850.0, q=0.95)
    nz_r = _biquad_bp(_noise(rng, n), 380.0, 2100.0, q=0.95)
    left = [0.0] * n
    right = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        u = t / dur
        env = math.sin(math.pi * max(0.0, min(1.0, u))) ** 1.65
        ph += 2.0 * math.pi * (160.0 + 460.0 * (u ** 1.3)) / SR
        body = 0.10 * math.sin(ph)
        pan_l = math.cos(u * 0.95 + 0.25)
        pan_r = math.sin(u * 0.95 + 0.25)
        left[i] = (nz_l[i] * 0.90 + body) * env * pan_l
        right[i] = (nz_r[i] * 0.90 + body) * env * pan_r
    return _normalize(left, 0.72), _normalize(right, 0.72)


def _gen_whoosh_card(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.35
    n = int(dur * SR)
    nz = _biquad_bp(_noise(rng, n), 950.0, 3400.0, q=1.4)
    snap_nz = _biquad_bp(_noise(rng, n), 2400.0, 4800.0, q=2.0)
    left = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        u = t / dur
        env = min(1.0, t / 0.028) * math.exp(-t * 10.5) * (math.sin(math.pi * u) ** 0.65)
        ph += 2.0 * math.pi * (380.0 + 880.0 * math.exp(-t * 7.8)) / SR
        tonal = 0.20 * math.sin(ph) * math.exp(-t * 16.0)
        snap = 0.42 * snap_nz[i] * math.exp(-((t - 0.042) ** 2) / (2.0 * (0.011 ** 2)))
        left[i] = nz[i] * env * 0.85 + tonal + snap
    left = _normalize(left, 0.74)
    right = [0.0] * 10 + left[:-10]
    return left, right


def _gen_pop_bubble(_rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.22
    n = int(dur * SR)
    sig = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 310.0 + 560.0 * (1.0 - math.exp(-t * 36.0)) * math.exp(-t * 5.0)
        ph += 2.0 * math.pi * f / SR
        env = min(1.0, t / 0.004) * math.exp(-t * 20.0)
        harm = 0.24 * math.sin(2.0 * ph) * math.exp(-t * 30.0)
        sig[i] = (math.sin(ph) + harm) * env
    sig = _normalize(sig, 0.78)
    return sig, [x * 0.96 for x in sig]


def _gen_ding_sparkle(_rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.55
    n = int(dur * SR)
    left = [0.0] * n
    right = [0.0] * n
    notes = (
        (0.00, 1318.51, 0.42, 0.55),
        (0.045, 1661.22, 0.34, 0.45),
        (0.09, 1975.53, 0.30, 0.65),
        (0.14, 2637.02, 0.22, 0.35),
    )
    for off, freq, amp, pan in notes:
        i0 = int(off * SR)
        for i in range(i0, n):
            tt = (i - i0) / SR
            env = min(1.0, tt / 0.003) * math.exp(-tt * 7.8)
            w = 2.0 * math.pi * freq * tt
            tone = amp * (math.sin(w) + 0.18 * math.sin(2.0 * w) * math.exp(-tt * 14.0)) * env
            left[i] += tone * (1.0 - pan * 0.45)
            right[i] += tone * (0.55 + pan * 0.45)
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-6)
    scale = 0.76 / peak
    return [x * scale for x in left], [x * scale for x in right]


def _gen_shutter_click(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.18
    n = int(dur * SR)
    nz = _biquad_bp(_noise(rng, n), 1800.0, 5200.0, q=1.1)
    sig = [0.0] * n
    for i in range(n):
        t = i / SR
        e1 = math.exp(-((t - 0.014) ** 2) / (2.0 * (0.0045 ** 2)))
        e2 = math.exp(-((t - 0.068) ** 2) / (2.0 * (0.0065 ** 2)))
        click = nz[i] * (e1 + 0.65 * e2)
        mech = 0.26 * math.sin(2.0 * math.pi * 1150.0 * t) * e1 + 0.18 * math.sin(2.0 * math.pi * 620.0 * t) * e2
        sig[i] = click + mech
    sig = _normalize(sig, 0.76)
    right = [0.0] * 4 + sig[:-4]
    return sig, right


def _gen_stamp_thump(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.45
    n = int(dur * SR)
    nz = _biquad_bp(_noise(rng, n), 650.0, 2600.0, q=1.0)
    sig = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        f_sub = 48.0 + 96.0 * math.exp(-t * 20.0)
        ph += 2.0 * math.pi * f_sub / SR
        sub = 0.85 * math.sin(ph) * min(1.0, t / 0.004) * math.exp(-t * 9.5)
        body = 0.28 * math.sin(2.0 * math.pi * 185.0 * t) * math.exp(-t * 24.0)
        trans = 0.45 * nz[i] * math.exp(-((t - 0.010) ** 2) / (2.0 * (0.007 ** 2)))
        sig[i] = sub + body + trans
    sig = _normalize(sig, 0.84)
    return sig, list(sig)


def _gen_scribble_marker(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.38
    n = int(dur * SR)
    nz = _biquad_bp(_noise(rng, n), 2200.0, 4400.0, q=1.6)
    left = [0.0] * n
    for i in range(n):
        t = i / SR
        u = t / dur
        stroke_env = (
            math.exp(-((u - 0.16) ** 2) / (2.0 * (0.09 ** 2)))
            + 0.85 * math.exp(-((u - 0.46) ** 2) / (2.0 * (0.10 ** 2)))
            + 0.95 * math.exp(-((u - 0.77) ** 2) / (2.0 * (0.09 ** 2)))
        )
        grain = 0.75 + 0.25 * math.sin(2.0 * math.pi * 42.0 * t)
        fade = min(1.0, t / 0.015) * min(1.0, (dur - t) / 0.025)
        left[i] = nz[i] * stroke_env * grain * fade
    left = _normalize(left, 0.68)
    right = [0.0] * 12 + left[:-12]
    return left, right


def _gen_coin_chime(_rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.50
    n = int(dur * SR)
    left = [0.0] * n
    right = [0.0] * n

    def add_chime(off: float, f0: float, amp: float, pan_l: float, pan_r: float) -> None:
        i0 = int(off * SR)
        for i in range(i0, n):
            tt = (i - i0) / SR
            env = min(1.0, tt / 0.002) * math.exp(-tt * 7.5)
            val = amp * (
                math.sin(2.0 * math.pi * f0 * tt)
                + 0.35 * math.sin(4.0 * math.pi * f0 * tt) * math.exp(-tt * 10.0)
                + 0.14 * math.sin(6.02 * math.pi * f0 * tt) * math.exp(-tt * 16.0)
            ) * env
            left[i] += val * pan_l
            right[i] += val * pan_r

    add_chime(0.0, 987.77, 0.62, 1.0, 0.85)
    add_chime(0.085, 1318.51, 0.78, 0.85, 1.0)
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-6)
    scale = 0.78 / peak
    return [x * scale for x in left], [x * scale for x in right]


def _gen_comic_boing(_rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.42
    n = int(dur * SR)
    sig = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        base_f = 190.0 + 360.0 * (1.0 - math.exp(-t * 14.0))
        vib = 48.0 * math.sin(2.0 * math.pi * 16.0 * t) * math.exp(-t * 3.2)
        ph += 2.0 * math.pi * max(60.0, base_f + vib) / SR
        env = min(1.0, t / 0.005) * math.exp(-t * 5.2)
        sig[i] = (math.sin(ph) + 0.25 * math.sin(2.0 * ph)) * env
    sig = _normalize(sig, 0.74)
    return sig, [x * 0.94 for x in sig]


def _gen_swoosh_reveal(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.52
    n = int(dur * SR)
    nz_l = _biquad_bp(_noise(rng, n), 380.0, 3200.0, q=1.0)
    nz_r = _biquad_bp(_noise(rng, n), 440.0, 3600.0, q=1.0)
    left = [0.0] * n
    right = [0.0] * n
    sub_ph = 0.0
    for i in range(n):
        t = i / SR
        u = t / dur
        env_sw = math.exp(-((u - 0.50) ** 2) / (2.0 * (0.21 ** 2)))
        val_l = nz_l[i] * env_sw * 0.65
        val_r = nz_r[i] * env_sw * 0.65
        if t >= 0.24:
            th = t - 0.24
            c_env = min(1.0, th / 0.008) * math.exp(-th * 6.0)
            chord = c_env * (
                0.26 * math.sin(2.0 * math.pi * 523.25 * th)
                + 0.22 * math.sin(2.0 * math.pi * 659.25 * th)
                + 0.20 * math.sin(2.0 * math.pi * 783.99 * th)
                + 0.14 * math.sin(2.0 * math.pi * 1046.50 * th)
            )
            sub_ph += 2.0 * math.pi * (55.0 + 75.0 * math.exp(-th * 18.0)) / SR
            sub = 0.34 * math.sin(sub_ph) * min(1.0, th / 0.005) * math.exp(-th * 9.0)
            val_l += chord + sub
            val_r += chord * 0.92 + sub
        left[i] = val_l
        right[i] = val_r
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-6)
    scale = 0.78 / peak
    return [x * scale for x in left], [x * scale for x in right]


def _gen_coffee_pour(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.48
    n = int(dur * SR)
    nz_l = _biquad_bp(_noise(rng, n), 520.0, 1750.0, q=1.15)
    nz_r = _biquad_bp(_noise(rng, n), 580.0, 1900.0, q=1.15)
    left = [0.0] * n
    right = [0.0] * n
    glugs = (
        (0.06, 310.0, 520.0, 0.045, 0.34),
        (0.17, 360.0, 610.0, 0.040, 0.28),
        (0.28, 290.0, 560.0, 0.048, 0.32),
        (0.37, 410.0, 680.0, 0.036, 0.22),
    )
    glug_sig = [0.0] * n
    for off, f0, f1, width, amp in glugs:
        i0 = max(0, int((off - width * 1.6) * SR))
        i1 = min(n, int((off + width * 2.2) * SR))
        ph = 0.0
        for i in range(i0, i1):
            t = i / SR
            u = max(0.0, min(1.0, (t - off + width) / (width * 2.5)))
            f = f0 + (f1 - f0) * u
            ph += 2.0 * math.pi * f / SR
            env = math.exp(-((t - off) ** 2) / (2.0 * (width * 0.55) ** 2))
            glug_sig[i] += amp * math.sin(ph) * env

    for i in range(n):
        t = i / SR
        u = t / dur
        env = min(1.0, t / 0.045) * min(1.0, (dur - t) / 0.085)
        mod = 0.80 + 0.20 * math.sin(2.0 * math.pi * 11.5 * t)
        left[i] = nz_l[i] * env * mod * 0.68 + glug_sig[i] * env * 0.92
        right[i] = nz_r[i] * env * mod * 0.68 + glug_sig[i] * env * 0.88
    return _normalize(left, 0.72), _normalize(right, 0.72)


def _gen_roast_tick(rng: random.Random) -> Tuple[List[float], List[float]]:
    dur = 0.34
    n = int(dur * SR)
    nz = _biquad_bp(_noise(rng, n), 1400.0, 4600.0, q=1.5)
    sig = [0.0] * n
    ticks = (
        (0.02, 720.0, 0.68),
        (0.095, 860.0, 0.76),
        (0.17, 1080.0, 0.92),
    )
    for off, f0, amp in ticks:
        i0 = int(off * SR)
        for i in range(i0, n):
            tt = (i - i0) / SR
            if tt > 0.14:
                break
            click_env = math.exp(-tt / 0.0045)
            tone_env = min(1.0, tt / 0.0015) * math.exp(-tt * 34.0)
            click = nz[i] * click_env * 0.85
            detent = math.sin(2.0 * math.pi * f0 * tt) * tone_env * 0.55
            if off > 0.15:
                # Subtle bright rising ceramic ping on final locked dial tick
                ping_env = min(1.0, tt / 0.002) * math.exp(-tt * 18.0)
                detent += 0.35 * math.sin(2.0 * math.pi * 1567.98 * tt) * ping_env
            sig[i] += amp * (click + detent)
    left = _normalize(sig, 0.76)
    right = [0.0] * 6 + left[:-6]
    return left, right


SFX_GENERATORS: Dict[str, Callable[[random.Random], Tuple[List[float], List[float]]]] = {
    "whoosh_soft.wav": _gen_whoosh_soft,
    "whoosh_card.wav": _gen_whoosh_card,
    "pop_bubble.wav": _gen_pop_bubble,
    "ding_sparkle.wav": _gen_ding_sparkle,
    "shutter_click.wav": _gen_shutter_click,
    "stamp_thump.wav": _gen_stamp_thump,
    "scribble_marker.wav": _gen_scribble_marker,
    "coin_chime.wav": _gen_coin_chime,
    "comic_boing.wav": _gen_comic_boing,
    "swoosh_reveal.wav": _gen_swoosh_reveal,
    "coffee_pour.wav": _gen_coffee_pour,
    "roast_tick.wav": _gen_roast_tick,
}

SFX_FILENAMES: List[str] = list(SFX_GENERATORS.keys())


def ensure_sfx_library(root: str | Path | None = None, force: bool = False) -> Path:
    """Ensure all 12 procedural 48kHz stereo SFX WAV files exist under `<root>/library/sfx/`."""
    base = Path(root).resolve() if root is not None else Path.cwd().resolve()
    sfx_dir = base / "library" / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    for idx, (filename, gen_fn) in enumerate(SFX_GENERATORS.items()):
        out_path = sfx_dir / filename
        if out_path.is_file() and not force:
            continue
        rng = random.Random(20261221 + idx * 97)
        left, right = gen_fn(rng)
        _write_stereo_wav(out_path, left, right, sr=SR)
    return sfx_dir


def main() -> None:
    out_dir = ensure_sfx_library(Path.cwd(), force=True)
    files = sorted(p.name for p in out_dir.glob("*.wav"))
    print(f"Synthesized {len(files)} SFX WAV files -> {out_dir}")
    for name in files:
        print(f"  - {name}")


if __name__ == "__main__":
    main()
