from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from ...collect.probe import probe_file, probe_files_parallel
from .hw_accel import hw_decode_args, optimal_workers, strip_slow_filters_for_preview, video_encoder_args

COLOR_PROFILES: Dict[str, str] = {
    "vlog_warm": (
        "eq=contrast=1.05:brightness=0.0:saturation=1.12:gamma=1.02,"
        "colorbalance=rm=0.025:gm=0.01:bm=-0.02"
    ),
    "black_gold": (
        "eq=contrast=1.10:brightness=-0.02:saturation=1.16:gamma=0.96,"
        "colorbalance=rs=-0.03:gs=-0.01:bs=0.035:rm=0.03:gm=0.01:bm=-0.025:rh=0.04:gh=0.015:bh=-0.03,"
        "unsharp=5:5:0.45:5:5:0.0"
    ),
    "fuji_film": (
        "eq=contrast=1.02:brightness=0.01:saturation=1.08:gamma=1.04,"
        "curves=all='0/0.04 0.5/0.52 1/0.98',"
        "colorbalance=rs=0.02:gs=0.01:bs=-0.015:rm=0.035:gm=0.015:bm=-0.035:rh=0.03:gh=0.02:bh=-0.02,"
        "vignette=PI/6"
    ),
    "appetite_pop": (
        "eq=contrast=1.08:brightness=0.02:saturation=1.24:gamma=1.04,"
        "colorbalance=rm=0.04:gm=0.01:bm=-0.03,"
        "unsharp=5:5:0.6:5:5:0.0"
    ),
    "c4_vivid": (
        "eq=contrast=1.08:brightness=0.0:saturation=1.22:gamma=1.04,"
        "colorbalance=rm=0.035:gm=0.015:bm=-0.018:rh=0.015:gh=0.01:bh=-0.01,"
        "unsharp=5:5:0.45:5:5:0.0"
    ),
    "c4_beauty": (
        "bilateral=sigmaS=4.5:sigmaR=0.055,"
        "eq=contrast=1.05:brightness=0.0:saturation=1.18:gamma=1.06,"
        "colorbalance=rm=0.032:gm=0.014:bm=-0.014:rh=0.012:gh=0.008:bh=-0.006,"
        "unsharp=5:5:0.38:5:5:0.0"
    ),
    "fresh_clean": (
        "eq=contrast=1.04:brightness=0.0:saturation=1.10:gamma=1.07,"
        "colorbalance=rm=0.012:gm=0.015:bm=0.018:rh=0.008:gh=0.012:bh=0.020,"
        "unsharp=5:5:0.35:5:5:0.0"
    ),
    "fresh_clean_b1": (
        "bilateral=sigmaS=3.0:sigmaR=0.042,"
        "eq=contrast=1.04:brightness=0.0:saturation=1.10:gamma=1.07,"
        "colorbalance=rm=0.012:gm=0.015:bm=0.018:rh=0.008:gh=0.012:bh=0.020,"
        "unsharp=5:5:0.35:5:5:0.0"
    ),
    "c5_clean_beauty": (
        "colortemperature=temperature=8200:mix=0.75:pl=1.0,"
        "colorbalance=rs=-0.008:gs=-0.012:bs=0.018:rm=0.008:gm=-0.012:bm=0.025:rh=0.005:gh=-0.008:bh=0.020,"
        "curves=m='0/0 0.22/0.25 0.55/0.59 0.88/0.90 1/1',"
        "eq=contrast=1.04:brightness=0.0:saturation=1.06:gamma=1.03,"
        "bilateral=sigmaS=5.0:sigmaR=0.038:planes=1,"
        "cas=strength=0.15"
    ),
    "cg2_vivid": (
        "curves=m='0/0 0.18/0.15 0.50/0.52 0.84/0.87 1/1',"
        "eq=contrast=1.12:brightness=0.0:saturation=1.26:gamma=1.03,"
        "colorbalance=rs=0.015:gs=0.000:bs=-0.018:rm=0.042:gm=0.006:bm=-0.026:rh=0.020:gh=0.005:bh=-0.018,"
        "unsharp=5:5:0.45:5:5:0.0"
    ),
    "jy_j2_clean": (
        "bilateral=sigmaS=3.8:sigmaR=0.042:planes=1,"
        "curves=m='0/0 0.14/0.155 0.36/0.40 0.54/0.58 0.74/0.74 0.88/0.855 1/0.96',"
        "eq=contrast=1.00:brightness=0.005:saturation=1.22:gamma=1.00,"
        "colorbalance=rs=0.000:rm=0.008:gm=-0.002:bm=0.004:rh=-0.010:gh=0.000:bh=0.014,"
        "unsharp=9:9:0.22:9:9:0.0"
    ),
    "b2_rosy_porcelain": (
        "curves=m='0/0 0.17/0.11 0.42/0.46 0.72/0.77 0.90/0.91 1/0.98',"
        "colortemperature=temperature=7600:mix=0.32:pl=1.0,"
        "bilateral=sigmaS=4.8:sigmaR=0.042:planes=1,"
        "eq=contrast=1.03:brightness=0.008:saturation=1.10:gamma=1.03,"
        "colorbalance=rm=0.014:gm=-0.004:bm=0.012:rh=0.006:gh=0.000:bh=0.010,"
        "unsharp=5:5:0.28:5:5:0.0"
    ),
}

def generate_ass_subtitles(
    captions: list,
    out_path: Path,
    width: int = 1080,
    height: int = 1920,
    title_text: Optional[str] = None,
    title_duration: float = 3.4,
    overlays: Optional[list] = None,
    style_preset: str = "default",
):
    """
    Generate an ASS subtitle file with clean macOS Chinese font (Hiragino Sans GB or Yuanti SC),
    supporting Opening Title Card, Chapter Cards, and Dialogue Captions.
    """
    if style_preset == "s4_variety":
        default_style = "Style: Default,Yuanti SC,46,&H00FFFFFF,&H000000FF,&H0014233B,&H80000000,1,0,0,0,100,100,2,0,1,3.5,1.8,2,48,48,440,1"
    else:
        default_style = "Style: Default,Hiragino Sans GB,46,&H00FFFFFF,&H000000FF,&H00141414,&H80000000,1,0,0,0,100,100,1,0,1,3.5,1.5,2,48,48,220,1"

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{default_style}
Style: ChildHi,Yuanti SC,56,&H0066F0FF,&H000000FF,&H0014233B,&H80000000,1,0,0,0,100,100,2,0,1,4.2,2.2,2,48,48,440,1
Style: Title,Hiragino Sans GB,62,&H00FFFFFF,&H0000FFFF,&H00101010,&HA0000000,1,0,0,0,100,100,2,0,1,4.5,2.5,5,60,60,360,1
Style: Chapter,Hiragino Sans GB,50,&H0066E0FF,&H0000FFFF,&H00121212,&H90000000,1,0,0,0,100,100,2,0,1,4.0,2.0,8,50,50,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def format_time(s: float) -> str:
        s = max(0.0, s)
        h = int(s // 3600)
        m = int((s % 3600) // 60)
        sec = s % 60
        return f"{h:d}:{m:02d}:{sec:05.2f}"

    lines = [header]

    has_title_in_overlays = False
    for ov in (overlays or []):
        ov_type = ov.get("type")
        txt = (ov.get("text") or "").strip().replace("\n", "\\N")
        if not txt:
            continue
        t_start = format_time(float(ov.get("start", 0.4)))
        t_end = format_time(float(ov.get("end", 3.8)))
        if ov_type == "title_card":
            has_title_in_overlays = True
            lines.append(f"Dialogue: 2,{t_start},{t_end},Title,,0,0,0,,{{\\fad(300,350)}}{txt}\n")
        elif ov_type == "chapter_card":
            lines.append(f"Dialogue: 2,{t_start},{t_end},Chapter,,0,0,0,,{{\\fad(250,300)}}▍ {txt}\n")

    if title_text and not has_title_in_overlays:
        t_start = format_time(0.4)
        t_end = format_time(0.4 + title_duration)
        clean_title = title_text.replace("\n", "\\N")
        lines.append(f"Dialogue: 2,{t_start},{t_end},Title,,0,0,0,,{{\\fad(300,350)}}{clean_title}\n")

    for c in captions:
        t_start = format_time(float(c["start"]))
        t_end = format_time(float(c["end"]))
        txt = (c.get("text") or "").replace("\n", "\\N")
        style_name = "ChildHi" if c.get("style") == "child_hi" else "Default"
        if txt:
            lines.append(f"Dialogue: 0,{t_start},{t_end},{style_name},,0,0,0,,{txt}\n")

    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def _xfade_name(trans_type: str) -> Optional[str]:
    mapping = {
        "dissolve": "fade",
        "fadewhite": "fadewhite",
        "fadeblack": "fadeblack",
        "wipeleft": "smoothleft",
        "wiperight": "smoothright",
    }
    return mapping.get(trans_type)


def _build_atempo_chain(speed: float) -> list[str]:
    """Split an arbitrary playback speed into FFmpeg atempo stages within [0.5, 2.0]."""
    chain: list[str] = []
    rem = float(speed)
    while rem > 2.0:
        chain.append("atempo=2.0")
        rem /= 2.0
    while rem < 0.5:
        chain.append("atempo=0.5")
        rem /= 0.5
    if abs(rem - 1.0) > 1e-3:
        chain.append(f"atempo={rem:.4f}")
    return chain


def _merge_voice_intervals(
    video_clips: list,
    actual_durs: list,
    clip_shifts: list,
    gap_merge_s: float = 0.6,
) -> list[tuple[float, float]]:
    """Collect post-xfade spoken clip intervals and merge adjacent dialogue gaps < gap_merge_s."""
    raw: list[tuple[float, float]] = []
    for idx, clip in enumerate(video_clips):
        if not clip.get("keep_audio", True) or clip.get("role") in ("hook", "outro"):
            continue
        st = max(0.0, float(clip["start"]) - float(clip_shifts[idx]))
        en = st + float(actual_durs[idx])
        if en > st + 0.1:
            raw.append((st, en))
    if not raw:
        return []
    raw.sort()
    merged: list[tuple[float, float]] = [raw[0]]
    for st, en in raw[1:]:
        prev_s, prev_e = merged[-1]
        if st - prev_e < gap_merge_s:
            merged[-1] = (prev_s, max(prev_e, en))
        else:
            merged.append((st, en))
    return merged


def _merge_hard_duck_intervals(
    video_clips: list,
    actual_durs: list,
    clip_shifts: list,
    gap_merge_s: float = 0.4,
) -> list[tuple[float, float]]:
    """Collect timeline intervals where live music/dance requires hard BGM attenuation (-54 dB)."""
    raw: list[tuple[float, float]] = []
    for idx, clip in enumerate(video_clips):
        if not clip.get("duck_bgm_hard"):
            continue
        st = max(0.0, float(clip["start"]) - float(clip_shifts[idx]))
        en = st + float(actual_durs[idx])
        if en > st + 0.1:
            raw.append((st, en))
    if not raw:
        return []
    raw.sort()
    merged: list[tuple[float, float]] = [raw[0]]
    for st, en in raw[1:]:
        prev_s, prev_e = merged[-1]
        if st - prev_e < gap_merge_s:
            merged[-1] = (prev_s, max(prev_e, en))
        else:
            merged.append((st, en))
    return merged


def _build_bgm_envelope_expr(
    intervals: list[tuple[float, float]],
    broll_db: float = -9.5,
    speech_db: float = -23.0,
    ramp_s: float = 0.45,
    hard_duck_intervals: Optional[list[tuple[float, float]]] = None,
    hard_duck_db: float = -54.0,
    hard_ramp_s: float = 0.25,
) -> str:
    """Build a smooth per-frame FFmpeg volume expression lowering BGM during speech and hard-ducking live music."""
    hi = 10.0 ** (float(broll_db) / 20.0)
    lo = 10.0 ** (float(speech_db) / 20.0)
    if not intervals or lo >= hi:
        base_expr = f"{hi:.6f}"
    else:
        r = max(0.05, float(ramp_s))
        duck_terms = []
        for s, e in intervals:
            s_pre = float(s) - r
            duck_terms.append(f"(clip((t-{s_pre:.3f})/{r:.3f},0,1)-clip((t-{float(e):.3f})/{r:.3f},0,1))")
        sum_expr = "+".join(duck_terms)
        duck_expr = f"min(1,{sum_expr})" if len(duck_terms) > 1 else duck_terms[0]
        diff = hi - lo
        base_expr = f"{hi:.6f}-{diff:.6f}*({duck_expr})"

    if not hard_duck_intervals:
        return base_expr

    hard_lo = 10.0 ** (float(hard_duck_db) / 20.0)
    hr = max(0.05, float(hard_ramp_s))
    h_terms = []
    for s, e in hard_duck_intervals:
        s_pre = float(s) - hr
        h_terms.append(f"(clip((t-{s_pre:.3f})/{hr:.3f},0,1)-clip((t-{float(e):.3f})/{hr:.3f},0,1))")
    h_sum = "+".join(h_terms)
    h_gate = f"min(1,{h_sum})" if len(h_terms) > 1 else h_terms[0]
    return f"(({base_expr})*(1-({h_gate}))+{hard_lo:.6f}*({h_gate}))"


def _build_mosaic_fc(
    in_label: str,
    boxes: list,
    canvas_w: int,
    canvas_h: int,
    target_w: int,
    target_h: int,
) -> tuple[list[str], str]:
    """Build filter_complex stages applying pixelated mosaic overlays over normalized canvas boxes."""
    sx = target_w / max(1, canvas_w)
    sy = target_h / max(1, canvas_h)
    cur = in_label
    stages: list[str] = []
    for i, b in enumerate(boxes):
        bx = max(0, min(target_w - 4, int(round(float(b["x"]) * sx))))
        by = max(0, min(target_h - 4, int(round(float(b["y"]) * sy))))
        bw = max(4, min(target_w - bx, int(round(float(b["w"]) * sx))))
        bh = max(4, min(target_h - by, int(round(float(b["h"]) * sy))))
        if bw > 4 and bw % 2 == 1:
            bw -= 1
        if bh > 4 and bh % 2 == 1:
            bh -= 1
        block_size = max(8, int(round(float(b.get("block_size", 24)) * sx)))
        sw = max(2, bw // block_size)
        sh = max(2, bh // block_size)
        enable_expr = ""
        if b.get("start_s") is not None or b.get("end_s") is not None:
            st = float(b.get("start_s", 0.0))
            en = float(b.get("end_s", 9999.0))
            enable_expr = f":enable='between(t,{st:.3f},{en:.3f})'"
        main_lbl = f"[m_main_{i}]"
        crop_lbl = f"[m_crop_{i}]"
        pix_lbl = f"[m_pix_{i}]"
        out_lbl = f"[m_out_{i}]"
        stages.append(f"{cur}split=2{main_lbl}{crop_lbl}")
        stages.append(f"{crop_lbl}crop=w={bw}:h={bh}:x={bx}:y={by},scale={sw}:{sh}:flags=area,scale={bw}:{bh}:flags=neighbor{pix_lbl}")
        stages.append(f"{main_lbl}{pix_lbl}overlay={bx}:{by}{enable_expr}{out_lbl}")
        cur = out_lbl
    return stages, cur


def _calc_xfade_duration(xf_name: Optional[str], xf_dur: float, cur_dur: float, seg_dur: float, fps_int: int) -> Tuple[str, float]:
    """Compute a frame-aligned transition duration strictly shorter than either adjacent segment."""
    min_xf = 2.0 / fps_int
    if xf_name and xf_dur >= 0.05:
        raw_d = min(xf_dur, cur_dur * 0.4, seg_dur * 0.4)
        name = xf_name
    else:
        raw_d = min(0.067, cur_dur * 0.25, seg_dur * 0.25)
        name = "fade"
    frames = max(2, int(math.floor(raw_d * fps_int)))
    safe_d = min(frames / fps_int, cur_dur - min_xf, seg_dur - min_xf)
    return name, max(min_xf, round(safe_d, 6))


def _stitch_group_xfade(
    seg_paths: list,
    seg_durs: list,
    transitions: list,
    out_file: Path,
    keep_source_audio: bool,
    preview: bool,
    fps: float = 30.0,
) -> float:
    """
    Stitches a group of rendered segments (up to ~8) with real FFmpeg xfade + acrossfade.
    Returns total stitched duration in seconds.
    """
    n = len(seg_paths)
    if n == 1:
        subprocess.run(["cp", str(seg_paths[0]), str(out_file)], check=True)
        return seg_durs[0]

    # Check if any transition in this group actually uses xfade
    has_any_xfade = any(t[0] is not None and t[1] > 0.05 for t in transitions[1:])
    if not has_any_xfade and not keep_source_audio:
        list_f = out_file.with_suffix(".txt")
        with open(list_f, "w", encoding="utf-8") as f:
            for sp in seg_paths:
                f.write(f"file '{sp.resolve()}'\n")
        res = subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(list_f), "-c", "copy", str(out_file)
        ], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Group concat failed: {res.stderr}")
        return sum(seg_durs)

    fps_int = max(1, int(round(fps)))
    aligned_durs = [
        max(2.0 / fps_int, math.floor(float(d) * fps_int) / fps_int)
        for d in seg_durs
    ]

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for sp in seg_paths:
        cmd.extend(["-i", str(sp)])

    fc = []
    # Lock both video & audio strictly to identical frame-boundary durations and constant 1/fps timebase
    for i in range(n):
        d_i = aligned_durs[i]
        fc.append(f"[{i}:v]fps={fps_int},settb=1/{fps_int},setsar=1,trim=duration={d_i:.6f},setpts=PTS-STARTPTS[v{i}]")
        if keep_source_audio:
            fc.append(
                f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=duration={d_i:.6f},asetpts=PTS-STARTPTS[a{i}]"
            )

    if not has_any_xfade:
        pairs = "".join(f"[v{i}][a{i}]" for i in range(n))
        fc.append(f"{pairs}concat=n={n}:v=1:a=1[vc][ac]")
        cur_v = "[vc]"
        cur_a = "[ac]"
        cur_dur = sum(aligned_durs)
    else:
        cur_v = "[v0]"
        cur_a = "[a0]"
        cur_dur = aligned_durs[0]

        for i in range(1, n):
            xf_in, xf_dur = transitions[i]
            xf_name, safe_d = _calc_xfade_duration(xf_in, xf_dur, cur_dur, aligned_durs[i], fps_int)

            offset = max(0.0, cur_dur - safe_d)
            nxt_v = f"[vx{i}]"
            fc.append(f"{cur_v}[v{i}]xfade=transition={xf_name}:duration={safe_d:.3f}:offset={offset:.3f}{nxt_v}")
            cur_v = nxt_v

            if keep_source_audio:
                nxt_a = f"[ax{i}]"
                fc.append(f"{cur_a}[a{i}]acrossfade=d={safe_d:.3f}:c1=tri:c2=tri{nxt_a}")
                cur_a = nxt_a

            cur_dur = cur_dur + aligned_durs[i] - safe_d

    cmd.extend(["-filter_complex", ";".join(fc), "-map", cur_v])
    if keep_source_audio:
        cmd.extend(["-map", cur_a])
    cmd.extend(video_encoder_args("preview" if preview else "intermediate", fps=fps))
    if keep_source_audio:
        cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
    cmd.append(str(out_file))

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"xfade stitch failed: {res.stderr}")
    return cur_dur

def render_timeline(
    timeline_data: Dict[str, Any] | str | Path,
    output_path: str | Path,
    preview: bool = False,
    title: Optional[str] = None,
    keep_source_audio: Optional[bool] = None
) -> Dict[str, Any]:
    """
    Renders a timeline into an MP4 video using FFmpeg.
    Supports automatic HDR-to-SDR tonemapping (HLG/PQ), source dialogue audio preservation,
    dynamic camera motions, transitions, color grading, and ASS subtitles/title cards.
    """
    if isinstance(timeline_data, (str, Path)):
        with open(timeline_data, "r", encoding="utf-8") as f:
            timeline = json.load(f)
    else:
        timeline = timeline_data

    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    canvas = timeline.get("canvas", {})
    canvas_w = int(canvas.get("width", 1080))
    canvas_h = int(canvas.get("height", 1920))
    target_w = 540 if preview else canvas_w
    target_h = 960 if preview else canvas_h
    fps = canvas.get("fps", 30.0)

    video_clips = timeline.get("tracks", {}).get("video", [])
    if not video_clips:
        raise ValueError("Timeline has no video clips in track!")

    if keep_source_audio is None:
        keep_source_audio = bool(
            timeline.get("keep_source_audio", False)
            or any(c.get("keep_audio", False) for c in video_clips)
        )
    denoise_audio = bool(timeline.get("denoise_audio", keep_source_audio))
    color_profile = str(timeline.get("color_profile", "vlog_warm"))
    color_filter = COLOR_PROFILES.get(color_profile, COLOR_PROFILES["vlog_warm"])
    if preview:
        color_filter = strip_slow_filters_for_preview(color_filter) or color_filter

    # Check title from param or timeline overlays
    overlays = timeline.get("tracks", {}).get("overlays", [])
    opening_title = title
    if not opening_title:
        title_ov = next((o for o in overlays if o.get("type") == "title_card"), None)
        if title_ov:
            opening_title = title_ov.get("text")

    # Cache source probe metadata in parallel (HDR detection, audio presence, fps)
    unique_srcs = list(dict.fromkeys(c["src"] for c in video_clips))
    probe_cache: Dict[str, Dict[str, Any]] = {}
    if unique_srcs:
        try:
            probed_list = probe_files_parallel(unique_srcs, max_workers=min(8, len(unique_srcs)))
            for src, meta in zip(unique_srcs, probed_list):
                probe_cache[src] = meta
        except Exception:
            for src in unique_srcs:
                try:
                    probe_cache[src] = probe_file(src)
                except Exception:
                    probe_cache[src] = {"is_hdr": False, "has_audio": False}

    any_clip_audio = any(
        c.get("keep_audio", True) and probe_cache.get(c["src"], {}).get("has_audio", False)
        for c in video_clips
    )
    keep_source_audio = bool(keep_source_audio and any_clip_audio)

    any_xfade_in_timeline = any(
        idx > 0 and _xfade_name(clip.get("transition_in", {}).get("type", "cut")) is not None
        for idx, clip in enumerate(video_clips)
    )
    use_pcm_fast_concat = not any_xfade_in_timeline
    seg_ext = ".mov" if use_pcm_fast_concat else ".mp4"
    clip_workers, clip_threads = optimal_workers("clips")
    fps_int = max(1, int(round(fps)))

    # Temporary directory for intermediate segmented clips
    with tempfile.TemporaryDirectory(prefix="vlogcraft_render_") as tmp_dir:
        tmp_p = Path(tmp_dir)
        segment_files = [tmp_p / f"seg_{idx:03d}{seg_ext}" for idx in range(len(video_clips))]

        def render_segment(idx_clip):
            idx, clip = idx_clip
            src = clip["src"]
            c_in = clip["in"]
            c_out = clip.get("out", c_in + clip["duration"])
            speed = float(clip.get("speed", 1.0))
            src_dur = max(0.2, c_out - c_in)
            c_dur = clip["duration"]
            motion = clip.get("motion", {}).get("type", "static")
            rotate_180 = bool(clip.get("rotate_180", False))
            mosaic_boxes = clip.get("mosaic") or []
            seg_out = segment_files[idx]
            src_meta = probe_cache.get(src, {})
            is_hdr = src_meta.get("is_hdr", False)
            has_audio = src_meta.get("has_audio", False)
            src_fps = float(src_meta.get("fps") or fps)
            clip_keep_audio = bool(keep_source_audio and clip.get("keep_audio", True) and has_audio)

            # 1. Normalize clip PTS so timed filters (motion/mosaic enable) start at t=0,
            #    apply optional lossless source-resolution zoom crop before scaling to target canvas,
            #    or post-grading dynamic face-locked zoom_start -> zoom_end.
            has_dyn_zoom = any(
                clip.get(k) is not None for k in ("zoom_start", "zoom_end", "crop_x")
            )
            use_two_stage_copyts = bool(clip_keep_audio and float(c_in) > 0.001)
            zoom = max(1.0, float(clip.get("zoom", 1.0)))
            focus_x = min(1.0, max(0.0, float(clip.get("focus_x", 0.5))))
            focus_y = min(1.0, max(0.0, float(clip.get("focus_y", clip.get("crop_y", 0.5)))))
            pre_filters = (
                [f"trim=start={float(c_in):.6f}:end={float(c_out):.6f},setpts=PTS-STARTPTS"]
                if use_two_stage_copyts
                else ["setpts=PTS-STARTPTS"]
            )
            # Drop 60fps->30fps before scaling/filtering on static 1x clips to halve pixel work
            if (
                src_fps > fps * 1.15
                and motion == "static"
                and not has_dyn_zoom
                and abs(speed - 1.0) <= 0.01
            ):
                pre_filters.append(f"fps={fps}")
            if not has_dyn_zoom and zoom > 1.01:
                pre_filters.append(
                    f"crop=w='trunc(min(iw,ih*{target_w}/{target_h})/{zoom:.4f}/2)*2':"
                    f"h='trunc(min(ih,iw*{target_h}/{target_w})/{zoom:.4f}/2)*2':"
                    f"x='(iw-ow)*{focus_x:.4f}':y='(ih-oh)*{focus_y:.4f}'"
                )
            scale_flags = "bilinear" if preview else "lanczos"
            scale_base = (
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags={scale_flags},"
                f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2"
            )
            pre_filters.append(scale_base)

            # 2. Natural HDR (HLG/PQ) -> SDR BT.709 tonemapping (HLG uses npl=300, PQ uses npl=100)
            if is_hdr:
                npl = 100 if src_meta.get("color_transfer") == "smpte2084" else 300
                pre_filters.append(
                    f"zscale=t=linear:npl={npl},format=gbrpf32le,"
                    "zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
                    "zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
                )

            # 2b. Correct upside-down footage before motion & mosaic coordinates
            if rotate_180:
                pre_filters.append("hflip,vflip")

            # 3. Dynamic camera motion
            safe_dur = max(0.2, src_dur)
            if motion == "push-in":
                push_filter = (
                    f"scale=w='{target_w}*(1.0+0.04*t/{safe_dur})':"
                    f"h='{target_h}*(1.0+0.04*t/{safe_dur})':eval=frame,"
                    f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2"
                )
                pre_filters.append(push_filter)
            elif motion == "pull-out":
                pull_filter = (
                    f"scale=w='{target_w}*(1.04-0.04*t/{safe_dur})':"
                    f"h='{target_h}*(1.04-0.04*t/{safe_dur})':eval=frame,"
                    f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2"
                )
                pre_filters.append(pull_filter)
            elif motion == "pan-left":
                pan_w = int(target_w * 1.05)
                pan_h = int(target_h * 1.05)
                pre_filters.append(
                    f"scale={pan_w}:{pan_h},"
                    f"crop={target_w}:{target_h}:'max(0,({pan_w}-{target_w})*(1-t/{safe_dur}))':({pan_h}-{target_h})/2"
                )
            elif motion == "pan-right":
                pan_w = int(target_w * 1.05)
                pan_h = int(target_h * 1.05)
                pre_filters.append(
                    f"scale={pan_w}:{pan_h},"
                    f"crop={target_w}:{target_h}:'min({pan_w}-{target_w},({pan_w}-{target_w})*t/{safe_dur})':({pan_h}-{target_h})/2"
                )

            # 4. Balanced warm Vlog color grading (clean skin tones & food without blowing out highlights)
            pre_filters.append(color_filter)
            pre_filters.append("setsar=1")

            post_filters = []
            if has_dyn_zoom:
                z_start = max(1.0, float(clip.get("zoom_start", clip.get("zoom", 1.0))))
                z_end = max(1.0, float(clip.get("zoom_end", z_start)))
                ramp_s = max(0.02, float(clip.get("zoom_ramp_s", 0.16)))
                fx = max(0.0, min(1.0, float(clip.get("crop_x", 0.5))))
                fy = max(0.0, min(1.0, float(clip.get("crop_y", 0.5))))
                if abs(z_end - z_start) < 0.005:
                    z_sw = 2 * int(round(target_w * z_start / 2))
                    z_sh = 2 * int(round(target_h * z_start / 2))
                    cx_px = max(0, min(z_sw - target_w, int(round(z_sw * fx - target_w / 2))))
                    cy_px = max(0, min(z_sh - target_h, int(round(z_sh * fy - target_h / 2))))
                    post_filters.append(f"scale={z_sw}:{z_sh},crop={target_w}:{target_h}:{cx_px}:{cy_px},setsar=1")
                else:
                    ramp_src = max(0.02, ramp_s * speed)
                    z_expr = f"{z_start:.3f}+({z_end - z_start:.3f})*min(1,t/{ramp_src:.3f})"
                    post_filters.extend([
                        f"fps={fps}",
                        f"scale=w='2*trunc({target_w}*({z_expr})/2)':h='2*trunc({target_h}*({z_expr})/2)':eval=frame",
                        f"crop={target_w}:{target_h}:x='max(0,min(iw-{target_w},iw*{fx:.3f}-{target_w // 2}))':y='max(0,min(ih-{target_h},ih*{fy:.3f}-{target_h // 2}))'",
                        "setsar=1",
                    ])
            if abs(speed - 1.0) > 0.01:
                post_filters.append(f"setpts=PTS/{speed:.3f}")
            post_filters.append(f"fps={fps_int},settb=1/{fps_int}")
            d_lock = max(2.0 / fps_int, math.floor(min(c_dur, src_dur / speed) * fps_int) / fps_int)
            if use_pcm_fast_concat:
                post_filters.append(f"trim=duration={d_lock:.6f},setpts=PTS-STARTPTS")
            post_filters.append("format=yuv420p")

            af_parts = []
            if clip_keep_audio:
                fade_d = min(0.03, c_dur * 0.15)
                fade_out_st = max(0.0, d_lock - fade_d) if use_pcm_fast_concat else max(0.0, c_dur - fade_d)
                af_head = (
                    f"atrim=start={float(c_in):.6f}:end={float(c_out):.6f},asetpts=PTS-STARTPTS"
                    if use_two_stage_copyts
                    else "asetpts=PTS-STARTPTS"
                )
                af_parts = [af_head, "aresample=48000", "aformat=channel_layouts=stereo"]
                if abs(speed - 1.0) > 0.01:
                    af_parts.extend(_build_atempo_chain(speed))
                audio_gain_db = float(clip.get("audio_gain_db", 0.0))
                if denoise_audio:
                    if audio_gain_db >= 12.0:
                        af_parts.extend([
                            "highpass=f=240",
                            "lowpass=f=3800",
                            "afftdn=nf=-20:nr=18:tn=1",
                        ])
                    else:
                        af_parts.extend([
                            "highpass=f=90",
                            "lowpass=f=10500",
                            "afftdn=nf=-22:nr=14:tn=1",
                        ])
                if abs(audio_gain_db) > 0.05:
                    af_parts.extend([
                        f"volume={audio_gain_db:.1f}dB",
                        "alimiter=limit=0.80:level=disabled",
                    ])
                af_parts.extend([
                    f"afade=t=in:st=0:d={fade_d:.3f}",
                    f"afade=t=out:st={fade_out_st:.3f}:d={fade_d:.3f}",
                ])
                if use_pcm_fast_concat:
                    af_parts.append(f"apad=whole_dur={d_lock:.6f},atrim=duration={d_lock:.6f},asetpts=PTS-STARTPTS")

            hw_dec, _ = hw_decode_args(src_meta, want_scale_vt=False)
            if use_two_stage_copyts:
                pre_seek = max(0.0, float(c_in) - 2.0)
                read_span = (float(c_out) - pre_seek) + 0.5
                cmd = [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-threads", str(clip_threads), "-filter_threads", str(clip_threads),
                    *hw_dec,
                    "-ss", f"{pre_seek:.6f}",
                    "-t", f"{read_span:.6f}",
                    "-i", src,
                    "-copyts",
                ]
            else:
                cmd = [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-threads", str(clip_threads), "-filter_threads", str(clip_threads),
                    *hw_dec,
                    "-ss", str(c_in),
                    "-t", str(src_dur),
                    "-i", src,
                ]
            if keep_source_audio and not clip_keep_audio:
                null_dur = d_lock if use_pcm_fast_concat else c_dur
                cmd.extend([
                    "-f", "lavfi", "-t", str(null_dur),
                    "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                ])

            v_enc = video_encoder_args("preview" if preview else "intermediate", fps=fps)
            a_enc = (
                ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"]
                if use_pcm_fast_concat
                else ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
            )

            if mosaic_boxes:
                fc_parts = [f"[0:v]{','.join(pre_filters)}[v_pre]"]
                m_stages, m_out = _build_mosaic_fc("[v_pre]", mosaic_boxes, canvas_w, canvas_h, target_w, target_h)
                fc_parts.extend(m_stages)
                fc_parts.append(f"{m_out}{','.join(post_filters)}[v_out]")
                if clip_keep_audio:
                    fc_parts.append(f"[0:a]{','.join(af_parts)}[a_out]")
                    a_map_arg = ["-map", "[a_out]"]
                elif keep_source_audio:
                    a_map_arg = ["-map", "1:a:0"]
                else:
                    a_map_arg = ["-an"]
                cmd.extend([
                    "-filter_complex", ";".join(fc_parts),
                    "-map", "[v_out]",
                    *a_map_arg,
                    *v_enc,
                ])
                if keep_source_audio:
                    cmd.extend([*a_enc, "-shortest"])
                cmd.append(str(seg_out))
            else:
                vf = ",".join(pre_filters + post_filters)
                if clip_keep_audio:
                    cmd.extend([
                        "-vf", vf,
                        "-af", ",".join(af_parts),
                        *v_enc,
                        *a_enc,
                        "-shortest",
                        str(seg_out)
                    ])
                elif keep_source_audio:
                    cmd.extend([
                        "-map", "0:v:0", "-map", "1:a:0",
                        "-vf", vf,
                        *v_enc,
                        *a_enc,
                        "-shortest",
                        str(seg_out)
                    ])
                else:
                    cmd.extend([
                        "-vf", vf,
                        "-an",
                        *v_enc,
                        str(seg_out)
                    ])

            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"Failed to render segment {idx} ({src}): {res.stderr}")

        # Parallel segment rendering for speed
        with ThreadPoolExecutor(max_workers=clip_workers) as ex:
            list(ex.map(render_segment, enumerate(video_clips)))

        # Probe actual stream durations (min of video & audio when audio present) so xfade offsets never exceed video end
        seg_metas = probe_files_parallel(segment_files, max_workers=min(8, len(segment_files)))
        actual_durs = []
        for seg_m in seg_metas:
            v_d = float(seg_m.get("video_duration", seg_m["duration"]))
            a_d = float(seg_m.get("audio_duration", 0.0))
            actual_durs.append(min(v_d, a_d) if (keep_source_audio and a_d > 0.0) else v_d)

        if use_pcm_fast_concat:
            # Zero-reencode stream-copy concat in <1s (PCM 48kHz audio avoids AAC priming drift)
            concat_video = tmp_p / "concat_base.mov"
            list_file = tmp_p / "concat_list.txt"
            list_file.write_text(
                "".join(f"file '{sf.resolve()}'\n" for sf in segment_files),
                encoding="utf-8",
            )
            res_cat = subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-c", "copy", str(concat_video),
                ],
                capture_output=True,
                text=True,
            )
            if res_cat.returncode != 0:
                raise RuntimeError(f"Stream-copy concat failed: {res_cat.stderr}")
            clip_starts = []
            cur_acc = 0.0
            for d in actual_durs:
                clip_starts.append(round(cur_acc, 3))
                cur_acc += d
            clip_durs = [round(d, 3) for d in actual_durs]
            clip_shifts = [round(float(video_clips[i]["start"]) - clip_starts[i], 3) for i in range(len(video_clips))]
        else:
            trans_specs = []
            for idx, clip in enumerate(video_clips):
                if idx == 0:
                    trans_specs.append((None, 0.0))
                else:
                    ti = clip.get("transition_in", {})
                    xf_name = _xfade_name(ti.get("type", "cut"))
                    xf_dur = float(ti.get("duration_ms", 250)) / 1000.0 if xf_name else 0.0
                    trans_specs.append((xf_name, xf_dur))

            # Hierarchical chunked xfade stitching (max 6 inputs per pass, parallelized per pass) with exact clip start tracking
            group_size = 6
            cur_items = [
                {
                    "path": segment_files[i],
                    "dur": actual_durs[i],
                    "trans": trans_specs[i],
                    "members": [(i, 0.0)],
                }
                for i in range(len(segment_files))
            ]
            pass_num = 0
            while len(cur_items) > 1:
                groups = [cur_items[g_s:g_s + group_size] for g_s in range(0, len(cur_items), group_size)]

                def _run_group(g_idx_grp):
                    g_idx, grp = g_idx_grp
                    if len(grp) == 1:
                        return grp[0]
                    g_paths = [it["path"] for it in grp]
                    g_durs = [it["dur"] for it in grp]
                    g_trans = [(None, 0.0)] + [it["trans"] for it in grp[1:]]
                    chunk_out = tmp_p / f"stitch_p{pass_num}_{g_idx * group_size:03d}.mp4"
                    _stitch_group_xfade(g_paths, g_durs, g_trans, chunk_out, keep_source_audio, preview, fps=fps)

                    has_xf = any(t[0] is not None and t[1] > 0.05 for t in g_trans[1:])
                    eff_durs = (
                        [max(2.0 / fps_int, math.floor(float(d) * fps_int) / fps_int) for d in g_durs]
                        if (has_xf or keep_source_audio) else g_durs
                    )
                    merged_members = list(grp[0]["members"])
                    cur_d = eff_durs[0]
                    for i in range(1, len(grp)):
                        if has_xf:
                            xf_in, xf_dur = g_trans[i]
                            _, safe_d = _calc_xfade_duration(xf_in, xf_dur, cur_d, eff_durs[i], fps_int)
                            off = max(0.0, cur_d - safe_d)
                            cur_d = cur_d + eff_durs[i] - safe_d
                        else:
                            off = cur_d
                            cur_d += eff_durs[i]
                        for c_i, rel_s in grp[i]["members"]:
                            merged_members.append((c_i, off + rel_s))

                    chunk_meta = probe_file(chunk_out)
                    c_v_dur = float(chunk_meta.get("video_duration", chunk_meta["duration"]))
                    c_a_dur = float(chunk_meta.get("audio_duration", 0.0))
                    if keep_source_audio and chunk_meta.get("has_audio") and abs(c_v_dur - c_a_dur) > 0.5:
                        raise RuntimeError(
                            f"拼接分段音画时长异常失步（pass {pass_num} grp {g_idx}）: "
                            f"video={c_v_dur:.2f}s vs audio={c_a_dur:.2f}s"
                        )
                    chunk_dur = min(c_v_dur, c_a_dur) if (keep_source_audio and c_a_dur > 0.0) else c_v_dur

                    return {
                        "path": chunk_out,
                        "dur": chunk_dur,
                        "trans": grp[0]["trans"],
                        "members": merged_members,
                    }

                with ThreadPoolExecutor(max_workers=min(4, max(1, len(groups)))) as ex:
                    cur_items = list(ex.map(_run_group, enumerate(groups)))
                pass_num += 1

            concat_video = cur_items[0]["path"]
            clip_starts = [0.0] * len(video_clips)
            for c_i, abs_s in cur_items[0]["members"]:
                clip_starts[c_i] = round(abs_s, 3)
            clip_durs = [round(d, 3) for d in actual_durs]
            clip_shifts = [round(float(video_clips[i]["start"]) - clip_starts[i], 3) for i in range(len(video_clips))]

        # Shift captions & overlays to account for xfade overlaps
        def shift_time(t: float, clip_idx: Optional[int] = None) -> float:
            if clip_idx is not None and 0 <= clip_idx < len(clip_shifts):
                return max(0.0, round(t - clip_shifts[clip_idx], 2))
            # Find matching clip by original start
            best_i = 0
            for i, c in enumerate(video_clips):
                if c["start"] <= t:
                    best_i = i
                else:
                    break
            return max(0.0, round(t - clip_shifts[best_i], 2))

        raw_captions = timeline.get("tracks", {}).get("captions", [])
        captions = []
        for c in raw_captions:
            ci = c.get("clip_idx")
            s_t = shift_time(float(c["start"]), ci)
            e_t = shift_time(float(c["end"]), ci)
            if e_t > s_t + 0.15:
                captions.append({**c, "start": s_t, "end": e_t})

        adjusted_overlays = []
        for ov in overlays:
            if ov.get("type") == "title_card":
                adjusted_overlays.append(ov)
            else:
                s_t = shift_time(float(ov.get("start", 0.0)))
                e_t = shift_time(float(ov.get("end", s_t + 2.5)))
                if e_t > s_t + 0.3:
                    adjusted_overlays.append({**ov, "start": s_t, "end": e_t})

        # Handle Subtitles, Title Card, and Audio
        audio_clips = timeline.get("tracks", {}).get("audio", [])

        final_inputs = ["-i", str(concat_video)]
        filter_complex = []
        v_map = "0:v"
        a_map = None

        bgm_clip = next((a for a in audio_clips if a.get("role") == "bgm"), None)
        has_bgm = bool(bgm_clip and Path(bgm_clip["src"]).is_file())

        if keep_source_audio and has_bgm:
            bgm_in = float(bgm_clip.get("in", 0.0))
            if bgm_in > 0.0:
                final_inputs.extend(["-ss", f"{bgm_in:.3f}", "-i", str(Path(bgm_clip["src"]).resolve())])
            else:
                final_inputs.extend(["-stream_loop", "-1", "-i", str(Path(bgm_clip["src"]).resolve())])
            broll_db = float(bgm_clip.get("gain_db", -9.5))
            speech_db = float(bgm_clip.get("speech_gain_db", broll_db - 13.5))
            voice_intervals = _merge_voice_intervals(video_clips, actual_durs, clip_shifts, gap_merge_s=0.6)
            hard_duck_intervals = _merge_hard_duck_intervals(video_clips, actual_durs, clip_shifts)
            env_expr = _build_bgm_envelope_expr(
                voice_intervals,
                broll_db=broll_db,
                speech_db=speech_db,
                ramp_s=0.45,
                hard_duck_intervals=hard_duck_intervals,
            )
            # Smooth clip-level envelope ducking + vocal-band EQ carve so BGM stays crisp and layered under speech
            filter_complex.append("[0:a]loudnorm=I=-15:TP=-1.5:LRA=9[a_voice]")
            filter_complex.append(
                f"[1:a]loudnorm=I=-14:TP=-1.5:LRA=7,highpass=f=45,"
                f"equalizer=f=1200:t=q:w=1.2:g=-4.5,treble=g=-1.5,"
                f"volume='{env_expr}':eval=frame,apad[a_bgm_duck]"
            )
            filter_complex.append("[a_voice][a_bgm_duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.80:level=disabled[a_out]")
            a_map = "[a_out]"
        elif keep_source_audio:
            filter_complex.append("[0:a]loudnorm=I=-15:TP=-1.5:LRA=9,alimiter=limit=0.80:level=disabled[a_out]")
            a_map = "[a_out]"
        elif has_bgm:
            bgm_in = float(bgm_clip.get("in", 0.0))
            if bgm_in > 0.0:
                final_inputs.extend(["-ss", f"{bgm_in:.3f}", "-i", str(Path(bgm_clip["src"]).resolve())])
            else:
                final_inputs.extend(["-stream_loop", "-1", "-i", str(Path(bgm_clip["src"]).resolve())])
            gain = float(bgm_clip.get("gain_db", -12.0))
            filter_complex.append(f"[1:a]loudnorm=I=-14:TP=-1.5:LRA=7,volume={gain}dB,alimiter=limit=0.80:level=disabled,apad[a_bgm]")
            a_map = "[a_bgm]"
        else:
            final_inputs.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"])
            filter_complex.append("[1:a]apad[a_silent]")
            a_map = "[a_silent]"

        # Subtitles, Title Card, and Chapter Cards burning
        need_video_reencode = False
        if captions or opening_title or adjusted_overlays:
            ass_path = tmp_p / "subtitles.ass"
            generate_ass_subtitles(
                captions, ass_path, target_w, target_h,
                title_text=opening_title,
                overlays=adjusted_overlays
            )
            filter_complex.append(f"[0:v]subtitles='{ass_path}'[v_sub]")
            v_map = "[v_sub]"
            need_video_reencode = True

        final_cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        final_cmd.extend(final_inputs)
        if filter_complex:
            final_cmd.extend(["-filter_complex", ";".join(filter_complex)])
        final_cmd.extend(["-map", v_map, "-map", a_map])
        if need_video_reencode:
            final_cmd.extend(video_encoder_args("preview" if preview else "master", fps=fps))
        else:
            # Fast stream copy for video when no subtitles/overlays need burning
            final_cmd.extend(["-c:v", "copy"])
        final_cmd.extend([
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(out_file)
        ])

        res_final = subprocess.run(final_cmd, capture_output=True, text=True)
        if res_final.returncode != 0:
            raise RuntimeError(f"Final render pass failed: {res_final.stderr}")

    probe_out = probe_file(out_file)
    out_v_dur = float(probe_out.get("video_duration", probe_out["duration"]))
    out_a_dur = float(probe_out.get("audio_duration", 0.0))
    if probe_out.get("has_audio") and abs(out_v_dur - out_a_dur) > 1.0:
        raise RuntimeError(
            f"成片音画时长不一致（video={out_v_dur:.2f}s vs audio={out_a_dur:.2f}s），渲染已拦截"
        )
    expected_total = (clip_starts[-1] + clip_durs[-1]) if clip_starts else 0.0
    if expected_total > 1.0 and out_v_dur < expected_total * 0.88:
        raise RuntimeError(
            f"成片视频时长严重缩水（实际 {out_v_dur:.2f}s < 预期 {expected_total:.2f}s * 0.88），渲染已拦截"
        )
    return {
        "output_file": str(out_file),
        "duration": probe_out["duration"],
        "width": probe_out["width"],
        "height": probe_out["height"],
        "size_bytes": probe_out["size_bytes"],
        "clip_starts": clip_starts,
        "clip_durs": clip_durs,
    }
