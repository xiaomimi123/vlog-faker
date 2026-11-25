import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List
from ...collect.probe import probe_file


def score_video_windows(
    video_path: str | Path,
    window_s: float = 3.0,
    max_duration: float = 90.0
) -> List[Dict[str, Any]]:
    """
    Splits a video into fixed time windows and evaluates visual stability,
    brightness, saturation, and voice-band energy using FFmpeg filters.
    Inspired by VideoHighlighter & cutclaw Reviewer scoring.
    """
    p = Path(video_path).resolve()
    meta = probe_file(p)
    dur = min(meta["duration"], max_duration)
    if dur <= 0.5:
        return []

    # Sample consecutive frame pairs every ~0.5s (at 60fps: frames 0,1 every 30 frames)
    # so YDIF measures true inter-frame jitter/shake rather than 0.5s scene delta.
    cmd = [
        "ffmpeg", "-hide_banner", "-t", str(dur), "-i", str(p),
        "-vf", "scale=360:-2,select='lt(mod(n,30),2)',signalstats,metadata=print:file=-",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    yavgs = [float(x) for x in re.findall(r"lavfi\.signalstats\.YAVG=([\d\.]+)", res.stdout)]
    satavgs = [float(x) for x in re.findall(r"lavfi\.signalstats\.SATAVG=([\d\.]+)", res.stdout)]
    # Only odd indices in the pair (1, 3, 5...) represent true 1-frame motion delta
    raw_ydifs = [float(x) for x in re.findall(r"lavfi\.signalstats\.YDIF=([\d\.]+)", res.stdout)]
    pair_ydifs = raw_ydifs[1::2] if len(raw_ydifs) > 1 else raw_ydifs

    windows = []
    n_win = max(1, int(dur // window_s))
    samples_per_sec = max(1, len(pair_ydifs) / max(0.5, dur))
    for w_idx in range(n_win):
        t_start = round(w_idx * window_s, 2)
        t_end = round(min(dur, (w_idx + 1) * window_s), 2)
        s0 = int(w_idx * window_s * samples_per_sec)
        s1 = max(s0 + 1, int((w_idx + 1) * window_s * samples_per_sec))

        y0, y1 = s0 * 2, max(s0 * 2 + 1, s1 * 2)
        luma = sum(yavgs[y0:y1]) / max(1, len(yavgs[y0:y1])) if yavgs[y0:y1] else 120.0
        sat = sum(satavgs[y0:y1]) / max(1, len(satavgs[y0:y1])) if satavgs[y0:y1] else 40.0
        motion = sum(pair_ydifs[s0:s1]) / max(1, len(pair_ydifs[s0:s1])) if pair_ydifs[s0:s1] else 4.0

        expo_score = 30.0 if 55 <= luma <= 215 else max(5.0, 30.0 - abs(luma - 130) * 0.25)
        if 0.8 <= motion <= 9.0:
            stab_score = 40.0
        elif motion > 18.0:
            stab_score = 10.0  # true whip-pan / heavy shake
        elif motion < 0.3:
            stab_score = 20.0
        else:
            stab_score = 30.0
        color_score = min(30.0, sat * 0.6)
        total_score = round(expo_score + stab_score + color_score, 1)

        tag = "HIGHLIGHT" if total_score >= 78 else ("SHAKY" if motion > 18 else "GOOD")
        windows.append({
            "start": t_start,
            "end": t_end,
            "luma": round(luma, 1),
            "sat": round(sat, 1),
            "motion": round(motion, 1),
            "score": total_score,
            "tag": tag
        })
    return windows


def analyze_script_highlights(script_path: str | Path) -> Dict[str, Any]:
    """
    Scores all unique source videos referenced in a script and ranks candidate highlight windows.
    """
    sc = json.loads(Path(script_path).read_text(encoding="utf-8"))
    base_dir = Path(sc.get("material_dir", ".")).resolve()
    unique_srcs = sorted({
        str((base_dir / b["src"]).resolve()) if not Path(b["src"]).is_absolute() else b["src"]
        for b in sc.get("beats", [])
    })

    results = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {src: ex.submit(score_video_windows, src, 3.0, 90.0) for src in unique_srcs}
        for src, fut in futs.items():
            wins = fut.result()
            results[Path(src).name] = {
                "total_windows": len(wins),
                "top_windows": sorted(wins, key=lambda x: x["score"], reverse=True)[:5],
                "windows": wins
            }
    return results
