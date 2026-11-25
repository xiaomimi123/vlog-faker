from concurrent.futures import ThreadPoolExecutor
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List
from ...collect.probe import probe_file
from ...replicate.shot_detector import detect_shots


def _analyze_voice_segments(path: Path, total_dur: float) -> Dict[str, Any]:
    """
    Fast voice-band (250Hz-3400Hz) volume and pause detection using ffmpeg.
    Splits long dialogue clips along natural speech pauses.
    """
    cmd = [
        "ffmpeg", "-hide_banner", "-i", str(path),
        "-vn", "-af", "highpass=f=250,lowpass=f=3400,volumedetect,silencedetect=noise=-30dB:d=0.35",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    err = res.stderr

    m_mean = re.search(r"mean_volume:\s*([-\d\.]+)\s*dB", err)
    mean_db = float(m_mean.group(1)) if m_mean else -60.0

    silences = []
    cur_start = None
    for line in err.splitlines():
        if "silence_start:" in line:
            m = re.search(r"silence_start:\s*([\d\.]+)", line)
            if m:
                cur_start = float(m.group(1))
        elif "silence_end:" in line and cur_start is not None:
            m = re.search(r"silence_end:\s*([\d\.]+)", line)
            if m:
                silences.append((cur_start, float(m.group(1))))
                cur_start = None
    if cur_start is not None and total_dur > cur_start:
        silences.append((cur_start, total_dur))

    # Build speech intervals with slight 0.12s padding so words aren't clipped
    speech_segs = []
    last_end = 0.0
    sil_total = 0.0
    for s_start, s_end in silences:
        sil_total += max(0.0, s_end - s_start)
        if s_start - last_end >= 0.8:
            seg_in = max(0.0, round(last_end - 0.12, 2))
            seg_out = min(total_dur, round(s_start + 0.12, 2))
            speech_segs.append({
                "start": seg_in,
                "end": seg_out,
                "duration": round(seg_out - seg_in, 2),
                "has_speech": True
            })
        last_end = s_end

    if total_dur - last_end >= 0.8:
        seg_in = max(0.0, round(last_end - 0.12, 2))
        seg_out = round(total_dur, 2)
        speech_segs.append({
            "start": seg_in,
            "end": seg_out,
            "duration": round(seg_out - seg_in, 2),
            "has_speech": True
        })

    active_ratio = max(0.0, (total_dur - sil_total) / total_dur) if total_dur > 0 else 0.0
    return {
        "voice_mean_db": round(mean_db, 1),
        "voice_active_ratio": round(active_ratio, 2),
        "speech_segments": speech_segs
    }


def _analyze_single_material(item: Path, fast_speech: bool = True) -> Dict[str, Any] | None:
    try:
        probe = probe_file(item)
        total_dur = probe["duration"]
        voice_info = _analyze_voice_segments(item, total_dur) if probe.get("has_audio") else {
            "voice_mean_db": -99.0,
            "voice_active_ratio": 0.0,
            "speech_segments": []
        }

        if total_dur <= 6.0:
            shots = [{
                "shot_id": 1,
                "start": 0.0,
                "end": round(total_dur, 2),
                "duration": round(total_dur, 2),
                "has_speech": voice_info["voice_mean_db"] > -34.0
            }]
        elif fast_speech:
            # Prefer pause-aligned speech segments; if too few (e.g. continuous ambient/speech),
            # subdivide long chunks into natural 6-10s candidate windows.
            raw_segs = voice_info["speech_segments"]
            shots = []
            sid = 1
            if raw_segs:
                for seg in raw_segs:
                    s_in, s_out = seg["start"], seg["end"]
                    if s_out - s_in <= 10.0:
                        shots.append({
                            "shot_id": sid,
                            "start": round(s_in, 2),
                            "end": round(s_out, 2),
                            "duration": round(s_out - s_in, 2),
                            "has_speech": True
                        })
                        sid += 1
                    else:
                        t = s_in
                        while t + 1.5 < s_out:
                            nxt = min(s_out, round(t + 8.0, 2))
                            shots.append({
                                "shot_id": sid,
                                "start": round(t, 2),
                                "end": nxt,
                                "duration": round(nxt - t, 2),
                                "has_speech": True
                            })
                            sid += 1
                            t = nxt
            if not shots:
                t = 0.0
                while t + 1.5 < total_dur:
                    nxt = min(total_dur, round(t + 8.0, 2))
                    shots.append({
                        "shot_id": sid,
                        "start": round(t, 2),
                        "end": nxt,
                        "duration": round(nxt - t, 2),
                        "has_speech": False
                    })
                    sid += 1
                    t = nxt
        else:
            shot_res = detect_shots(item, threshold=0.35, min_shot_duration=1.0)
            shots = shot_res["shots"]

        return {
            "file": str(item),
            "filename": item.name,
            "duration": round(total_dur, 2),
            "has_audio": probe.get("has_audio", False),
            "is_hdr": probe.get("is_hdr", False),
            "voice_mean_db": voice_info["voice_mean_db"],
            "voice_active_ratio": voice_info["voice_active_ratio"],
            "shots": shots
        }
    except Exception as e:
        print(f"Warning: failed to analyze material {item.name}: {e}")
        return None


def analyze_materials(
    material_dir: str | Path,
    output_file: str | Path = None,
    fast_speech: bool = True,
    max_workers: int = 6
) -> List[Dict[str, Any]]:
    """
    Analyzes all raw material clips in a directory in chronological/filename order.
    Uses voice-pause segmentation by default for fast, dialogue-friendly Vlog editing.
    """
    p = Path(material_dir).resolve()
    if not p.is_dir():
        raise NotADirectoryError(f"Directory not found: {p}")

    video_exts = {".mp4", ".mov", ".mkv", ".m4v"}
    files = [
        item for item in sorted(p.glob("*"))
        if item.is_file() and not item.name.startswith(".") and item.suffix.lower() in video_exts
    ]

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        results = list(ex.map(lambda f: _analyze_single_material(f, fast_speech=fast_speech), files))

    materials = [r for r in results if r is not None]

    if output_file:
        out_p = Path(output_file)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with open(out_p, "w", encoding="utf-8") as f:
            json.dump(materials, f, ensure_ascii=False, indent=2)

    return materials
