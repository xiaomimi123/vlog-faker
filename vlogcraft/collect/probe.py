import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

def probe_file(file_path: str | Path) -> Dict[str, Any]:
    """
    Run ffprobe to extract format and stream metadata.
    """
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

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

    return {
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
