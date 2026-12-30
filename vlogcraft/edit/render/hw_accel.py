"""Hardware acceleration detection and encoder/worker presets for VlogCraft."""

from __future__ import annotations

from functools import lru_cache
import os
import platform
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple


@lru_cache(maxsize=1)
def detect_hw_accel() -> Dict[str, Any]:
    """Probe FFmpeg hardware encoders/filters and CPU topology once per process."""
    cpu_count = os.cpu_count() or 4
    if os.environ.get("VLOGCRAFT_DISABLE_HW") == "1":
        return {
            "disabled": True,
            "system": platform.system(),
            "arch": platform.machine(),
            "cpu_count": cpu_count,
            "videotoolbox": False,
            "h264_videotoolbox": False,
            "hevc_videotoolbox": False,
            "prores_videotoolbox": False,
            "qtrle": False,
            "scale_vt": False,
        }

    enc_out = ""
    flt_out = ""
    try:
        enc_out = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=8,
        ).stdout
        flt_out = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=8,
        ).stdout
    except Exception:
        pass

    sys_name = platform.system()
    has_vt_h264 = "h264_videotoolbox" in enc_out
    has_vt_hevc = "hevc_videotoolbox" in enc_out
    has_vt_prores = "prores_videotoolbox" in enc_out
    has_qtrle = " qtrle " in enc_out or "\n V" in enc_out and "qtrle" in enc_out
    has_scale_vt = "scale_vt" in flt_out

    return {
        "disabled": False,
        "system": sys_name,
        "arch": platform.machine(),
        "cpu_count": cpu_count,
        "videotoolbox": sys_name == "Darwin" and (has_vt_h264 or has_vt_hevc),
        "h264_videotoolbox": has_vt_h264,
        "hevc_videotoolbox": has_vt_hevc,
        "prores_videotoolbox": has_vt_prores,
        "qtrle": has_qtrle,
        "scale_vt": has_scale_vt,
    }


def video_encoder_args(mode: str = "master", fps: float = 30.0) -> List[str]:
    """Return FFmpeg video encoder arguments tuned for preview/intermediate/master/alpha_overlay."""
    hw = detect_hw_accel()
    timescale = str(max(1000, int(round(fps)) * 1000))

    if mode == "alpha_overlay":
        if hw["qtrle"]:
            return ["-c:v", "qtrle", "-pix_fmt", "argb"]
        return ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]

    if mode == "preview":
        if hw["h264_videotoolbox"]:
            return [
                "-c:v", "h264_videotoolbox",
                "-q:v", "58",
                "-pix_fmt", "yuv420p",
                "-video_track_timescale", timescale,
            ]
        return ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "26", "-pix_fmt", "yuv420p", "-video_track_timescale", timescale]

    if mode == "intermediate":
        if hw["h264_videotoolbox"]:
            return [
                "-c:v", "h264_videotoolbox",
                "-q:v", "74",
                "-profile:v", "high",
                "-level", "4.2",
                "-pix_fmt", "yuv420p",
                "-video_track_timescale", timescale,
            ]
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-video_track_timescale", timescale]

    # Default: master
    if hw["h264_videotoolbox"]:
        return [
            "-c:v", "h264_videotoolbox",
            "-q:v", "72",
            "-profile:v", "high",
            "-level", "4.2",
            "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709",
            "-color_trc", "bt709",
            "-colorspace", "bt709",
            "-video_track_timescale", timescale,
        ]
    return [
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "16",
        "-profile:v", "high",
        "-level", "4.2",
        "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-colorspace", "bt709",
        "-video_track_timescale", timescale,
    ]


def hw_decode_args(
    src_meta: Optional[Dict[str, Any]] = None,
    want_scale_vt: bool = False,
) -> Tuple[List[str], Optional[str]]:
    """Return (ffmpeg_input_flags, hwdownload_pix_fmt) for hardware decoding."""
    hw = detect_hw_accel()
    if hw["disabled"] or not hw["videotoolbox"]:
        return [], None

    meta = src_meta or {}
    if (
        want_scale_vt
        and hw["scale_vt"]
        and not meta.get("is_hdr", False)
        and int(meta.get("rotation", 0) or 0) == 0
        and meta.get("vcodec") in ("h264", "hevc")
    ):
        pix_fmt = str(meta.get("pix_fmt") or "")
        hwdownload_fmt = "p010le" if "10" in pix_fmt else "nv12"
        return (
            ["-hwaccel", "videotoolbox", "-hwaccel_output_format", "videotoolbox_vld"],
            hwdownload_fmt,
        )

    return ["-hwaccel", "videotoolbox"], None


def optimal_workers(kind: str) -> Tuple[int, int]:
    """Return (max_workers, threads_per_worker) tuned for Apple Silicon and general hosts."""
    cpu_count = int(detect_hw_accel()["cpu_count"])
    if kind == "clips":
        return (min(8, max(2, cpu_count - 2)), 2)
    if kind == "chunks":
        return (min(6, max(2, cpu_count - 4)), 2)
    if kind == "chrome":
        return (min(4, max(2, cpu_count // 2)), 1)
    if kind == "io":
        return (min(8, cpu_count), 1)
    return (min(4, cpu_count), 2)


def strip_slow_filters_for_preview(vf: str) -> str:
    """Remove slow CPU bilateral filters cleanly when rendering preview mode."""
    cleaned = re.sub(r"bilateral=[^,]+,?", "", vf or "")
    cleaned = re.sub(r",+", ",", cleaned).strip(",")
    return cleaned
