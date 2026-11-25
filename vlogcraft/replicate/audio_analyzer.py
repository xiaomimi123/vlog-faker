import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

def analyze_audio(video_path: str | Path, max_duration: float = None) -> Dict[str, Any]:
    """
    Analyzes audio loudness (ebur128) and silence/pause intervals using ffmpeg.
    """
    path = Path(video_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")

    # 1. Loudness detection via ebur128
    cmd_loud = ["ffmpeg"]
    if max_duration:
        cmd_loud.extend(["-t", str(max_duration)])
    cmd_loud.extend([
        "-i", str(path),
        "-filter:a", "ebur128=peak=true",
        "-f", "null",
        "-"
    ])
    res_loud = subprocess.run(cmd_loud, capture_output=True, text=True)
    
    integrated_lufs = -24.0
    true_peak_db = -1.0
    for line in res_loud.stderr.splitlines():
        if "I:" in line and "LUFS" in line:
            m = re.search(r"I:\s*(-?[\d\.]+)\s*LUFS", line)
            if m:
                integrated_lufs = float(m.group(1))
        elif "Peak:" in line and "dBFS" in line:
            m = re.search(r"Peak:\s*(-?[\d\.]+)\s*dBFS", line)
            if m:
                true_peak_db = float(m.group(1))

    # 2. Silence detection (for speech pause rhythm)
    cmd_silence = ["ffmpeg"]
    if max_duration:
        cmd_silence.extend(["-t", str(max_duration)])
    cmd_silence.extend([
        "-i", str(path),
        "-filter:a", "silencedetect=noise=-30dB:d=0.3",
        "-f", "null",
        "-"
    ])
    res_silence = subprocess.run(cmd_silence, capture_output=True, text=True)
    
    silences = []
    current_start = None
    for line in res_silence.stderr.splitlines():
        if "silence_start:" in line:
            m = re.search(r"silence_start:\s*([\d\.]+)", line)
            if m:
                current_start = float(m.group(1))
        elif "silence_end:" in line and current_start is not None:
            m = re.search(r"silence_end:\s*([\d\.]+)", line)
            if m:
                end = float(m.group(1))
                silences.append({
                    "start": current_start,
                    "end": end,
                    "duration": round(end - current_start, 3)
                })
                current_start = None

    return {
        "loudness": {
            "integrated_lufs": integrated_lufs,
            "true_peak_db": true_peak_db
        },
        "silences": silences,
        "silence_count": len(silences)
    }
