import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

def extract_speech_segments(
    media_path: str | Path,
    noise_db: float = -28.0,
    min_silence_s: float = 0.25
) -> List[Dict[str, Any]]:
    """
    Detects continuous speech intervals by detecting pauses and silences.
    Splits spoken audio into sentence-level timing segments.
    """
    p = Path(media_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Media file not found: {p}")

    cmd = [
        "ffmpeg", "-i", str(p),
        "-filter:a", f"silencedetect=noise={noise_db}dB:d={min_silence_s}",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)

    from ...collect.probe import probe_file
    probe = probe_file(p)
    total_dur = probe["duration"]

    silences = []
    current_start = None
    for line in res.stderr.splitlines():
        if "silence_start:" in line:
            m = re.search(r"silence_start:\s*([\d\.]+)", line)
            if m:
                current_start = float(m.group(1))
        elif "silence_end:" in line and current_start is not None:
            m = re.search(r"silence_end:\s*([\d\.]+)", line)
            if m:
                end = float(m.group(1))
                silences.append((current_start, end))
                current_start = None

    # Invert silence to get speech intervals
    speech_segments = []
    last_end = 0.0
    for s_start, s_end in silences:
        if s_start - last_end >= 0.4:
            speech_segments.append({
                "start": round(last_end, 2),
                "end": round(s_start, 2),
                "duration": round(s_start - last_end, 2),
                "text": ""
            })
        last_end = s_end

    if total_dur - last_end >= 0.4:
        speech_segments.append({
            "start": round(last_end, 2),
            "end": round(total_dur, 2),
            "duration": round(total_dur - last_end, 2),
            "text": ""
        })

    return speech_segments

def generate_subtitles_from_audio(
    media_path: str | Path,
    default_text: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Generates aligned subtitles. Uses local Whisper / ASR if installed,
    or sentence-level pause-aligned subtitle timestamps.
    """
    segments = extract_speech_segments(media_path)
    
    # Try local faster-whisper or whisper if present in system
    try:
        from faster_whisper import WhisperModel
        # If available, run transcribe
        model = WhisperModel("base", device="cpu", compute_type="int8")
        trans_segments, _ = model.transcribe(str(media_path), language="zh")
        out = []
        for s in trans_segments:
            out.append({
                "start": round(s.start, 2),
                "end": round(s.end, 2),
                "text": s.text.strip()
            })
        if out:
            return out
    except Exception:
        pass

    # Fallback to speech pause rhythm segments
    for idx, s in enumerate(segments):
        s["text"] = f"（口播原声 #{idx+1}）" if not default_text else f"{default_text} #{idx+1}"

    return segments
