"""Unified V4 Review & V2 Daily-Vlog shared production helpers (zero hardcoded output paths)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .audio.sfx_synth import ensure_sfx_library

APPLE_MOBILE_FONT_ROOT = Path("/System/Library/AssetsV2")


def resolve_library_bgm(
    name_or_category: str = "koubo",
    root: Optional[Path | str] = None,
) -> Optional[Path]:
    """Resolve a clean studio instrumental BGM WAV from `library/bgm/` without cross-project paths."""
    base = Path(root or Path.cwd()).resolve()
    bgm_dir = base / "library" / "bgm"
    if not bgm_dir.is_dir():
        return None
    cand = bgm_dir / name_or_category
    if cand.is_file():
        return cand
    key = name_or_category.lower().strip()
    prefs = (
        ("tianzhen_dj_inst_320s.wav", "tianzhen_dj_inst_116s.wav")
        if key in ("vlog", "daily_vlog", "daily-vlog-v2")
        else ("bgm_v2_piano_116bpm_360s.wav", "coffee_chill_bgm_400s.wav")
    )
    for fn in prefs:
        p = bgm_dir / fn
        if p.is_file():
            return p
    wavs = sorted(bgm_dir.glob("*.wav"))
    return wavs[0] if wavs else None


def resolve_library_sfx(filename: str, root: Optional[Path | str] = None) -> Optional[Path]:
    """Resolve an SFX file from `library/sfx/`, synthesizing default effects if needed."""
    base = Path(root or Path.cwd()).resolve()
    sfx_dir = ensure_sfx_library(base)
    cand = sfx_dir / filename
    if cand.is_file():
        return cand
    return None


def resolve_library_font(filename: str, root: Optional[Path | str] = None) -> Optional[Path]:
    """Resolve an `.otf/.ttf` font from `library/fonts/` or macOS MobileAsset font bundles."""
    base = Path(root or Path.cwd()).resolve()
    local_p = base / "library" / "fonts" / filename
    if local_p.is_file():
        return local_p.resolve()
    if APPLE_MOBILE_FONT_ROOT.is_dir():
        for match in APPLE_MOBILE_FONT_ROOT.rglob(filename):
            if match.is_file():
                return match
    return None


def predict_beat_timings(
    beats: Sequence[Dict[str, Any]],
    fps: int = 30,
) -> Tuple[List[float], List[float], float]:
    """
    Compute exact frame-locked `(clip_starts, clip_durs, total_dur)` at `1/fps` precision,
    eliminating 4-decimal rounding jumps (`.XX67` off-by-1-frame errors).
    """
    fps_int = max(1, int(fps))
    clip_starts: List[float] = []
    clip_durs: List[float] = []
    cur_frames = 0
    for b in beats:
        if b.get("disabled"):
            continue
        st_in = float(b.get("in", b.get("start", 0.0)))
        en_out = float(b.get("out", b.get("end", st_in + 2.0)))
        spd = max(0.25, float(b.get("speed", 1.0)))
        raw_dur = max(2.0 / fps_int, (en_out - st_in) / spd)
        dur_frames = max(2, int(math.floor(raw_dur * fps_int + 1e-6)))
        clip_starts.append(cur_frames / fps_int)
        clip_durs.append(dur_frames / fps_int)
        cur_frames += dur_frames
    return clip_starts, clip_durs, cur_frames / fps_int


def find_timeline_word_time(
    beats: Sequence[Dict[str, Any]],
    clip_starts: Sequence[float],
    units_by_src: Dict[str, Sequence[Dict[str, Any]]],
    aliases: Iterable[str],
    after_s: float = 0.0,
    lead_s: float = 0.42,
) -> Optional[float]:
    """
    Locate the timeline onset timestamp of any keyword/homophone alias in `aliases`,
    strictly enforcing `tl_time >= after_s` so Hook-reused footage never steals later chapter cues,
    and pre-triggering by `lead_s` (`0.40-0.45s`) for spring card settle alignment.
    """
    alias_list = [str(a).strip() for a in aliases if str(a).strip()]
    if not alias_list:
        return None
    enabled = [b for b in beats if not b.get("disabled")]
    for bi, b in enumerate(enabled):
        if bi >= len(clip_starts) or not b.get("keep_audio", True):
            continue
        tl_st = float(clip_starts[bi])
        st_in = float(b.get("in", b.get("start", 0.0)))
        en_out = float(b.get("out", b.get("end", st_in + 2.0)))
        spd = max(0.25, float(b.get("speed", 1.0)))
        tl_end = tl_st + max(0.1, (en_out - st_in) / spd)
        if tl_end < after_s:
            continue
        src_key = Path(str(b.get("src", ""))).name
        units = [
            u for u in (units_by_src.get(src_key) or [])
            if (float(u["e"]) / 1000.0) > st_in and (float(u["s"]) / 1000.0) < en_out
        ]
        if not units:
            continue
        joined = ""
        char_to_unit: List[int] = []
        for ui, u in enumerate(units):
            tok = str(u.get("tok", ""))
            joined += tok
            char_to_unit.extend([ui] * len(tok))
        for kw in alias_list:
            pos = joined.find(kw)
            if pos >= 0 and pos < len(char_to_unit):
                hit_u = units[char_to_unit[pos]]
                word_src_s = float(hit_u["s"]) / 1000.0
                tl_hit = tl_st + max(0.0, word_src_s - st_in) / spd
                if tl_hit >= after_s - 0.05:
                    return round(max(after_s, tl_hit - max(0.0, lead_s)), 3)
    return None
