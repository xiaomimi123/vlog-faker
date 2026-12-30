"""Build the real-footage Motion Engine v2 minimal test unit showcase & QA boards."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from ..audio.sfx_synth import ensure_sfx_library
from .overlay_composer import _find_node_bin, composite_final_with_overlays

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CLIP = REPO_ROOT / "阮总素材/12月9号咖啡口播素材/DJI_20261209143656_0350_D.MP4"
BOARDS_MJS = Path(__file__).resolve().with_name("motion_engine") / "render_showcase_boards.mjs"


def build_showcase(
    src_clip: Path = DEFAULT_CLIP,
    out_dir: Path | None = None,
    theme: str = "p1_handdrawn",
) -> dict:
    if out_dir is None:
        out_dir = REPO_ROOT / "output" / "motion_v2_showcase"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = out_dir / "ov_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    sfx_dir = ensure_sfx_library(REPO_ROOT)

    # 1. Cut crisp 14.0s 720x1280 fast-preview real-footage base clip + extract clean reference frame
    base_mp4 = out_dir / "base_14s_720p.mp4"
    ref_jpg = out_dir / "ref_frame.jpg"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", "0.5", "-t", "14.0", "-i", str(src_clip),
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,setsar=1",
            "-c:v", "libx264", "-preset", "superfast", "-crf", "24", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(base_mp4),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", "4.0", "-i", str(base_mp4),
            "-frames:v", "1", "-q:v", "2", str(ref_jpg),
        ],
        check=True,
    )

    # 2. Render visual comparison boards (5 themes x 4 types + 16-icon gallery)
    node_bin = _find_node_bin()
    res_b = subprocess.run([node_bin, str(BOARDS_MJS), str(ref_jpg), str(out_dir)], capture_output=True, text=True)
    if res_b.returncode != 0:
        raise RuntimeError(f"Showcase boards failed:\n{res_b.stderr}\n{res_b.stdout}")

    # 3. Build 14s showcase overlay schedule demonstrating upgraded templates + new illustrations + SFX
    jobs = [
        {
            "filename": "sc_intro.mov",
            "type": "intro",
            "theme": theme,
            "dur": 2.6,
            "badge": "MOTION ENGINE V2",
            "title": "动效与插画升级",
            "subtitle": "16 类动态插画 × 5 套主题",
            "icon": "fire_hype",
        },
        {
            "filename": "sc_doodle.mov",
            "type": "doodleCallout",
            "theme": "p2_fluid",
            "dur": 2.3,
            "icon": "coffee_steam",
            "text": "这杯真的太香",
            "sub": "手绘气泡 + 弹跳",
            "align": "left",
        },
        {
            "filename": "sc_stat.mov",
            "type": "statCounter",
            "theme": "p1_handdrawn",
            "dur": 2.3,
            "value": 68,
            "decimals": 0,
            "prefix": "¥",
            "suffix": "",
            "label": "实付总额",
            "sublabel": "滚轮计数 + 实测章",
            "icon": "money_pop",
        },
        {
            "filename": "sc_vs.mov",
            "type": "vsCompare",
            "theme": "p3_glass3d",
            "dur": 2.4,
            "leftTitle": "门店原价",
            "leftValue": "¥32",
            "rightTitle": "自磨单杯",
            "rightValue": "¥5",
            "badge": "VS",
        },
        {
            "filename": "sc_kw.mov",
            "type": "keywordHighlight",
            "theme": "p2_fluid",
            "dur": 2.0,
            "text": "直接封神",
            "sub": "3D 描边 + 手绘红圈",
        },
        {
            "filename": "sc_outro.mov",
            "type": "outro",
            "theme": "p4_cinematic",
            "dur": 2.4,
            "text": "Motion Engine v2",
            "subText": "自动化剪辑动效已全面就绪",
            "icon": "thumbs_up",
        },
    ]
    events = [
        {"filename": "sc_intro.mov", "start": 0.0, "dur": 2.6},
        {"filename": "sc_doodle.mov", "start": 2.6, "dur": 2.3},
        {"filename": "sc_stat.mov", "start": 4.9, "dur": 2.3},
        {"filename": "sc_vs.mov", "start": 7.2, "dur": 2.4},
        {"filename": "sc_kw.mov", "start": 9.6, "dur": 2.0},
        {"filename": "sc_outro.mov", "start": 11.6, "dur": 2.4},
    ]
    sfx_events = [
        {"file": str(sfx_dir / "whoosh_soft.wav"), "volume": 0.36, "start": 0.10},
        {"file": str(sfx_dir / "scribble_marker.wav"), "volume": 0.30, "start": 2.60},
        {"file": str(sfx_dir / "coin_chime.wav"), "volume": 0.28, "start": 4.95},
        {"file": str(sfx_dir / "swoosh_reveal.wav"), "volume": 0.32, "start": 7.35},
        {"file": str(sfx_dir / "stamp_thump.wav"), "volume": 0.28, "start": 9.62},
        {"file": str(sfx_dir / "ding_sparkle.wav"), "volume": 0.26, "start": 11.75},
    ]

    empty_ass = out_dir / "empty.ass"
    empty_ass.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,PingFang SC,44,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,2,40,40,360,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n",
        encoding="utf-8",
    )

    final_mp4 = out_dir / "motion_v2_showcase_720p.mp4"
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
            "theme": theme,
        },
        cache_dir=cache_dir,
    )

    # 4. Export audio WAV for direct listening + extract 6 key showcase frames
    audio_wav = out_dir / "showcase_audio.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(final_mp4), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
            str(audio_wav),
        ],
        check=True,
    )

    qa_frames = []
    for label, ts in [("intro", 1.2), ("doodle", 3.6), ("stat", 5.9), ("vs", 8.4), ("kw", 10.4), ("outro", 12.6)]:
        fp = out_dir / f"qa_{label}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", str(ts), "-i", str(final_mp4), "-frames:v", "1", "-q:v", "2", str(fp)],
            check=True,
        )
        qa_frames.append(str(fp))

    # Measure true peak via loudnorm JSON
    ln_res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(final_mp4), "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    summary = {
        "final_mp4": str(final_mp4),
        "themes_board": str(out_dir / "motion_v2_themes_board.jpg"),
        "illustrations_sheet": str(out_dir / "motion_v2_illustrations_sheet.jpg"),
        "audio_wav": str(audio_wav),
        "qa_frames": qa_frames,
        "mux_result": res,
        "loudnorm_tail": (ln_res.stderr or "")[-600:],
    }
    (out_dir / "showcase_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    build_showcase()
