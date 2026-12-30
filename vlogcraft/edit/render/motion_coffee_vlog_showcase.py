"""Build the 15s real-footage Coffee Review x Daily Vlog Pack showcase & QA boards."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from ..audio.sfx_synth import ensure_sfx_library
from .overlay_composer import _find_node_bin, composite_final_with_overlays

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CLIP = REPO_ROOT / "阮总素材/12月9号咖啡口播素材/DJI_20261209143656_0350_D.MP4"
BOARDS_MJS = Path(__file__).resolve().with_name("motion_engine") / "render_coffee_vlog_boards.mjs"


def build_coffee_vlog_showcase(src_clip: Path = DEFAULT_CLIP, out_dir: Path | None = None) -> dict:
    if out_dir is None:
        out_dir = REPO_ROOT / "output" / "motion_v2_showcase"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = out_dir / "cv_ov_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    sfx_dir = ensure_sfx_library(REPO_ROOT)

    base_mp4 = out_dir / "cv_base_15s_720p.mp4"
    ref_jpg = out_dir / "ref_frame.jpg"
    if not base_mp4.is_file():
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", "0.5", "-t", "15.0", "-i", str(src_clip),
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,setsar=1",
                "-c:v", "libx264", "-preset", "superfast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(base_mp4),
            ],
            check=True,
        )
    if not ref_jpg.is_file():
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "4.0", "-i", str(base_mp4), "-frames:v", "1", "-q:v", "2", str(ref_jpg)],
            check=True,
        )

    # 1. Render visual QA boards
    node_bin = _find_node_bin()
    res_b = subprocess.run([node_bin, str(BOARDS_MJS), str(ref_jpg), str(out_dir)], capture_output=True, text=True)
    if res_b.returncode != 0:
        raise RuntimeError(f"Coffee/Vlog boards failed:\n{res_b.stderr}\n{res_b.stdout}")

    # 2. Render 15s real-footage showcase video cycling through all 5 bespoke components
    jobs = [
        {
            "filename": "cv_roast.mov",
            "type": "roastMeter",
            "theme": "p1_handdrawn",
            "dur": 3.0,
            "title": "烘焙度实测定位",
            "level": 1.9,
            "levelLabel": "浅中烘 · 花果香",
            "note": "酸质明亮 · 几乎无焦苦",
            "icon": "coffee_beans_trio",
        },
        {
            "filename": "cv_radar.mov",
            "type": "flavorRadar",
            "theme": "p3_glass3d",
            "dur": 3.0,
            "title": "埃塞 · 水洗浅烘",
            "subtitle": "感官维度拆解",
            "dims": [
                {"label": "酸度", "score": 88},
                {"label": "香气", "score": 92},
                {"label": "甜感", "score": 80},
                {"label": "醇厚", "score": 52},
                {"label": "苦度", "score": 26},
            ],
            "tags": ["柑橘果酸", "白花香", "清甜"],
            "icon": "citrus_berry",
        },
        {
            "filename": "cv_brew.mov",
            "type": "brewRecipeCard",
            "theme": "v1_minimal",
            "dur": 3.0,
            "title": "手冲黄金参数",
            "method": "V60 滴滤",
            "params": [
                {"k": "粉量", "v": "15g"},
                {"k": "水温", "v": "92°C"},
                {"k": "粉水比", "v": "1:15"},
                {"k": "时长", "v": "2:10"},
            ],
            "icon": "pour_over_v60",
        },
        {
            "filename": "cv_verdict.mov",
            "type": "tastingVerdict",
            "theme": "p2_fluid",
            "dur": 3.0,
            "title": "盲测 2 号杯结论",
            "summary": "果酸干净顺口，冰喝更绝",
            "audience": "适合：爱清爽果香黑咖党",
            "stamp": "闭眼入",
            "stampSub": "实测",
            "icon": "iced_americano",
        },
        {
            "filename": "cv_route.mov",
            "type": "vlogTimelineStrip",
            "theme": "p4_cinematic",
            "dur": 3.0,
            "kicker": "TODAY ROUTE",
            "stops": [
                {"time": "10:00", "label": "出发", "icon": "car_ride"},
                {"time": "12:30", "label": "探店咖啡", "icon": "store_awning"},
                {"time": "15:00", "label": "盲测现场", "icon": "pour_over_v60"},
                {"time": "19:30", "label": "演唱会", "icon": "concert_glowstick"},
            ],
            "activeIdx": 2,
        },
    ]
    events = [
        {"filename": "cv_roast.mov", "start": 0.0, "dur": 3.0},
        {"filename": "cv_radar.mov", "start": 3.0, "dur": 3.0},
        {"filename": "cv_brew.mov", "start": 6.0, "dur": 3.0},
        {"filename": "cv_verdict.mov", "start": 9.0, "dur": 3.0},
        {"filename": "cv_route.mov", "start": 12.0, "dur": 3.0},
    ]
    sfx_events = [
        {"file": str(sfx_dir / "roast_tick.wav"), "volume": 0.30, "start": 0.14},
        {"file": str(sfx_dir / "coffee_pour.wav"), "volume": 0.32, "start": 3.08},
        {"file": str(sfx_dir / "coffee_pour.wav"), "volume": 0.28, "start": 6.10},
        {"file": str(sfx_dir / "stamp_thump.wav"), "volume": 0.28, "start": 9.35},
        {"file": str(sfx_dir / "roast_tick.wav"), "volume": 0.28, "start": 12.16},
    ]

    empty_ass = out_dir / "empty.ass"
    if not empty_ass.is_file():
        empty_ass.write_text(
            "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Default,PingFang SC,44,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,2,40,40,360,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n",
            encoding="utf-8",
        )

    final_mp4 = out_dir / "coffee_vlog_showcase_720p.mp4"
    res = composite_final_with_overlays(
        base_mp4=base_mp4,
        ass_path=empty_ass,
        final_mp4=final_mp4,
        schedule={
            "jobs": jobs,
            "events": events,
            "sfx_events": sfx_events,
            "progressBar": True,
            "fps": 30,
            "theme": "v1_minimal",
        },
        cache_dir=cache_dir,
    )

    audio_wav = out_dir / "coffee_vlog_audio.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(final_mp4), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(audio_wav)],
        check=True,
    )

    qa_frames = []
    for label, ts in [("roast", 1.2), ("radar", 4.3), ("brew", 7.3), ("verdict", 10.3), ("route", 13.3)]:
        fp = out_dir / f"qa_cv_{label}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", str(ts), "-i", str(final_mp4), "-frames:v", "1", "-q:v", "2", str(fp)],
            check=True,
        )
        qa_frames.append(str(fp))

    ln_res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(final_mp4), "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    summary = {
        "final_mp4": str(final_mp4),
        "illustrations_16": str(out_dir / "coffee_vlog_illustrations_16.jpg"),
        "components_board": str(out_dir / "coffee_vlog_components_board.jpg"),
        "audio_wav": str(audio_wav),
        "qa_frames": qa_frames,
        "mux_result": res,
        "loudnorm_tail": (ln_res.stderr or "")[-500:],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    build_coffee_vlog_showcase()
