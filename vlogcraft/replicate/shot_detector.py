import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

def detect_shots(
    video_path: str | Path,
    threshold: float = 0.3,
    min_shot_duration: float = 0.25,
    max_duration: float = None
) -> Dict[str, Any]:
    """
    Detect shot cuts using ffmpeg's native scene filter.
    Returns shot boundaries and duration statistics.
    """
    path = Path(video_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")

    # First get total duration
    from ..collect.probe import probe_file
    meta = probe_file(path)
    total_duration = meta["duration"]
    if max_duration and max_duration < total_duration:
        total_duration = max_duration

    cmd = ["ffmpeg"]
    if max_duration:
        cmd.extend(["-t", str(max_duration)])
    cmd.extend([
        "-i", str(path),
        "-filter:v", f"select='gt(scene,{threshold})',showinfo",
        "-f", "null",
        "-"
    ])

    res = subprocess.run(cmd, capture_output=True, text=True)
    
    # Parse showinfo output
    cut_times = [0.0]
    pattern = re.compile(r"pts_time:\s*([\d\.]+)")
    
    for line in res.stderr.splitlines():
        if "Parsed_showinfo" in line and "pts_time:" in line:
            match = pattern.search(line)
            if match:
                pts = float(match.group(1))
                if pts - cut_times[-1] >= min_shot_duration:
                    cut_times.append(pts)

    if cut_times[-1] < total_duration:
        cut_times.append(total_duration)

    shots = []
    durations = []
    for i in range(len(cut_times) - 1):
        s_in = cut_times[i]
        s_out = cut_times[i+1]
        dur = round(s_out - s_in, 3)
        if dur >= min_shot_duration or i == 0:
            shots.append({
                "shot_id": i + 1,
                "start": round(s_in, 3),
                "end": round(s_out, 3),
                "duration": dur
            })
            durations.append(dur)

    durations_sorted = sorted(durations)
    n = len(durations_sorted)
    
    def percentile(p: float) -> float:
        if not n:
            return 0.0
        idx = int(p * (n - 1))
        return round(durations_sorted[idx], 3)

    stats = {
        "count": n,
        "total_duration": total_duration,
        "mean": round(sum(durations) / n, 3) if n else 0.0,
        "min": min(durations) if n else 0.0,
        "max": max(durations) if n else 0.0,
        "p10": percentile(0.10),
        "p25": percentile(0.25),
        "p50": percentile(0.50),
        "p75": percentile(0.75),
        "p90": percentile(0.90)
    }

    return {
        "video": str(path),
        "stats": stats,
        "shots": shots
    }
