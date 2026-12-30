from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PROBE_CACHE: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
_PROBE_LOCK = threading.Lock()
_DISK_CACHE_LOADED = False
_DISK_CACHE_PATH = Path.home() / ".cache" / "vlogcraft" / "ffprobe_cache_v1.json"


def _ensure_disk_cache_loaded() -> None:
    global _DISK_CACHE_LOADED
    if _DISK_CACHE_LOADED:
        return
    with _PROBE_LOCK:
        if _DISK_CACHE_LOADED:
            return
        _DISK_CACHE_LOADED = True
        if _DISK_CACHE_PATH.is_file():
            try:
                raw = json.loads(_DISK_CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k_str, val in raw.items():
                        parts = k_str.rsplit("|", 2)
                        if len(parts) == 3 and isinstance(val, dict):
                            _PROBE_CACHE[(parts[0], int(parts[1]), int(parts[2]))] = val
            except Exception:
                pass


def _persist_disk_cache_entry(cache_key: Tuple[str, int, int], result: Dict[str, Any]) -> None:
    try:
        _DISK_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _PROBE_LOCK:
            if len(_PROBE_CACHE) > 2500:
                keys = list(_PROBE_CACHE.keys())[-1800:]
                snap = {f"{k[0]}|{k[1]}|{k[2]}": _PROBE_CACHE[k] for k in keys}
            else:
                snap = {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in _PROBE_CACHE.items()}
        tmp_p = _DISK_CACHE_PATH.with_suffix(".tmp")
        tmp_p.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        tmp_p.replace(_DISK_CACHE_PATH)
    except Exception:
        pass


def probe_file(file_path: str | Path) -> Dict[str, Any]:
    """
    Run ffprobe to extract format and stream metadata (with thread-safe memory + disk mtime+size cache).
    """
    _ensure_disk_cache_loaded()
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    st = path.stat()
    cache_key = (str(path), st.st_mtime_ns, st.st_size)
    with _PROBE_LOCK:
        cached = _PROBE_CACHE.get(cache_key)
    if cached is not None:
        return dict(cached)

    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(path)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {res.stderr}")

    info = json.loads(res.stdout)
    fmt = info.get("format", {})
    streams = info.get("streams", [])

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 30.0
    if video_stream and "r_frame_rate" in video_stream:
        r = video_stream["r_frame_rate"]
        if "/" in r:
            num, den = r.split("/")
            fps = round(float(num) / float(den), 3) if float(den) != 0 else 30.0
        else:
            fps = float(r)

    width = int(video_stream.get("width", 0)) if video_stream else 0
    height = int(video_stream.get("height", 0)) if video_stream else 0
    rotation = 0
    if video_stream:
        for sd in video_stream.get("side_data_list", []):
            if "rotation" in sd:
                rotation = int(sd["rotation"])
                break
        if rotation == 0 and video_stream.get("tags", {}).get("rotate"):
            try:
                rotation = int(video_stream["tags"]["rotate"])
            except ValueError:
                rotation = 0

    display_w, display_h = (height, width) if abs(rotation) in (90, 270) else (width, height)
    aspect = "16:9"
    if display_w and display_h:
        ratio = display_w / display_h
        if abs(ratio - 9/16) < 0.05:
            aspect = "9:16"
        elif abs(ratio - 16/9) < 0.05:
            aspect = "16:9"
        elif abs(ratio - 1.0) < 0.05:
            aspect = "1:1"
        elif abs(ratio - 4/3) < 0.05:
            aspect = "4:3"

    duration = float(fmt.get("duration", 0.0))
    video_duration = (
        float(video_stream["duration"])
        if video_stream and video_stream.get("duration") is not None
        else duration
    )
    audio_duration = (
        float(audio_stream["duration"])
        if audio_stream and audio_stream.get("duration") is not None
        else (duration if audio_stream is not None else 0.0)
    )
    pix_fmt = video_stream.get("pix_fmt") if video_stream else None
    color_transfer = video_stream.get("color_transfer") if video_stream else None
    color_primaries = video_stream.get("color_primaries") if video_stream else None
    is_hdr = color_transfer in ("arib-std-b67", "smpte2084") or (
        color_transfer in (None, "", "unknown")
        and color_primaries == "bt2020"
        and pix_fmt is not None
        and "10le" in pix_fmt
    )

    result = {
        "file": str(path),
        "filename": path.name,
        "size_bytes": int(fmt.get("size", 0)),
        "duration": duration,
        "video_duration": video_duration,
        "audio_duration": audio_duration,
        "width": width,
        "height": height,
        "display_width": display_w,
        "display_height": display_h,
        "rotation": rotation,
        "aspect": aspect,
        "fps": fps,
        "vcodec": video_stream.get("codec_name") if video_stream else None,
        "pix_fmt": pix_fmt,
        "color_transfer": color_transfer,
        "is_hdr": is_hdr,
        "has_audio": audio_stream is not None,
        "acodec": audio_stream.get("codec_name") if audio_stream else None,
        "sample_rate": int(audio_stream.get("sample_rate", 0)) if audio_stream else None,
        "channels": int(audio_stream.get("channels", 0)) if audio_stream else None,
        "bitrate": int(fmt.get("bit_rate", 0)) if fmt.get("bit_rate") else None
    }
    with _PROBE_LOCK:
        _PROBE_CACHE[cache_key] = dict(result)
    _persist_disk_cache_entry(cache_key, result)
    return dict(result)


def probe_files_parallel(
    paths: List[str | Path],
    max_workers: int = 8,
) -> List[Dict[str, Any]]:
    """Probe multiple media files in parallel while preserving input order."""
    if not paths:
        return []
    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(paths)))) as ex:
        return list(ex.map(probe_file, paths))
