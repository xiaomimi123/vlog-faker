import json
from pathlib import Path
from typing import Any, Dict, List
from .shot_detector import detect_shots
from .audio_analyzer import analyze_audio
from ..collect.probe import probe_file

def aggregate_blogger_style(
    video_paths: List[str | Path],
    blogger_id: str,
    name: str = None,
    output_dir: str | Path = None
) -> Dict[str, Any]:
    """
    Analyzes multiple reference videos of a blogger and aggregates into a Style Template.
    """
    all_shots = []
    all_durations = []
    hook_durations = []
    body_durations = []
    outro_durations = []
    video_summaries = []

    for vp in video_paths:
        p = Path(vp).resolve()
        probe = probe_file(p)
        shot_res = detect_shots(p)
        audio_res = analyze_audio(p)

        shots = shot_res["shots"]
        total_dur = probe["duration"]
        
        # Categorize shots into hook, body, outro
        for s in shots:
            d = s["duration"]
            all_durations.append(d)
            if s["start"] < 5.0:
                hook_durations.append(d)
            elif s["end"] > total_dur - 5.0:
                outro_durations.append(d)
            else:
                body_durations.append(d)

        video_summaries.append({
            "filename": p.name,
            "duration": total_dur,
            "shot_count": len(shots),
            "mean_shot_len": shot_res["stats"]["mean"],
            "p50_shot_len": shot_res["stats"]["p50"],
            "loudness_lufs": audio_res["loudness"]["integrated_lufs"]
        })

    def calc_stats(dur_list: List[float]) -> Dict[str, float]:
        if not dur_list:
            return {"p10": 1.0, "p50": 2.0, "p90": 3.5, "mean": 2.0}
        s = sorted(dur_list)
        n = len(s)
        def p(pct): return round(s[int(pct * (n - 1))], 2)
        return {
            "p10": p(0.10),
            "p50": p(0.50),
            "p90": p(0.90),
            "mean": round(sum(s) / n, 2)
        }

    overall_stats = calc_stats(all_durations)
    hook_stats = calc_stats(hook_durations if hook_durations else all_durations)
    body_stats = calc_stats(body_durations if body_durations else all_durations)
    outro_stats = calc_stats(outro_durations if outro_durations else all_durations)

    style = {
        "id": blogger_id,
        "version": 1,
        "name": name or blogger_id,
        "description": f"Aggregated style template from {len(video_paths)} reference videos",
        "canvas": {
            "aspect": "9:16",
            "width": 1080,
            "height": 1920,
            "fps": 30.0
        },
        "structure": {
            "target_duration_s": [45.0, 90.0],
            "sections": [
                {
                    "role": "hook",
                    "duration_s": [3.0, 6.0],
                    "shot_len_s": hook_stats
                },
                {
                    "role": "body",
                    "duration_s": [30.0, 75.0],
                    "shot_len_s": body_stats
                },
                {
                    "role": "outro",
                    "duration_s": [3.0, 6.0],
                    "shot_len_s": outro_stats
                }
            ]
        },
        "rhythm": {
            "beat_sync": 0.70,
            "cut_on": "beat|speech_pause"
        },
        "transitions": {
            "mix": {
                "cut": 0.88,
                "dissolve": 0.08,
                "fadewhite": 0.04
            },
            "dissolve_ms": 300
        },
        "motion": {
            "mix": {
                "static": 0.45,
                "push-in": 0.40,
                "pan-left": 0.15
            },
            "push_in_scale": [1.0, 1.08]
        },
        "speed": {
            "ramp_prob": 0.1,
            "range": [0.8, 1.2]
        },
        "grade": {
            "eq": {
                "contrast": 1.05,
                "saturation": 1.10,
                "brightness": 0.0
            }
        },
        "captions": {
            "enabled": True,
            "source": "asr",
            "font": "Arial",
            "size": 48,
            "color": "#FFFFFF",
            "outline": {
                "color": "#000000",
                "width": 3
            },
            "position": {
                "anchor": "bottom",
                "margin_v": 240
            },
            "max_chars_per_line": 14,
            "animation": "none"
        },
        "audio": {
            "bgm_gain_db": -16.0,
            "duck_under_voice_db": -8.0,
            "sfx_on_transition": 0.2
        },
        "material_rules": {
            "prefer": ["face", "action", "scenery"],
            "avoid": ["blur", "shake"]
        }
    }

    report_md = f"""# 风格拆解与聚合报告：{blogger_id}

- **样本数量**：{len(video_paths)} 个视频
- **整体镜头时长统计**：
  - P10: {overall_stats['p10']}s
  - P50 (中位数): {overall_stats['p50']}s
  - P90: {overall_stats['p90']}s
  - 平均时长: {overall_stats['mean']}s
- **分段节奏特征**：
  - **Hook (前5秒)**: P50 = {hook_stats['p50']}s (平均 {hook_stats['mean']}s)
  - **Body (主体段)**: P50 = {body_stats['p50']}s (平均 {body_stats['mean']}s)
  - **Outro (结尾段)**: P50 = {outro_stats['p50']}s (平均 {outro_stats['mean']}s)

## 样本明细
| 文件名 | 时长 (s) | 镜头数 | 平均镜头 (s) | 中位镜头 (s) | 响度 (LUFS) |
|---|---|---|---|---|---|
"""
    for v in video_summaries:
        report_md += f"| {v['filename']} | {v['duration']:.1f} | {v['shot_count']} | {v['mean_shot_len']} | {v['p50_shot_len']} | {v['loudness_lufs']:.1f} |\n"

    if output_dir:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "style.json", "w", encoding="utf-8") as f:
            json.dump(style, f, ensure_ascii=False, indent=2)
        with open(out / "report.md", "w", encoding="utf-8") as f:
            f.write(report_md)

    return {
        "style": style,
        "report_md": report_md,
        "video_summaries": video_summaries
    }
