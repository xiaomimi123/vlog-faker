import json
from pathlib import Path
from typing import Any, Dict
from ..replicate.shot_detector import detect_shots
from ..collect.probe import probe_file

def evaluate_fidelity(
    video_path: str | Path,
    style_data: Dict[str, Any] | str | Path,
    output_report: str | Path = None
) -> Dict[str, Any]:
    """
    Evaluates fidelity by comparing rendered video statistics against style template distributions.
    """
    v_path = Path(video_path).resolve()
    if not v_path.is_file():
        raise FileNotFoundError(f"Rendered video not found: {v_path}")

    if isinstance(style_data, (str, Path)):
        with open(style_data, "r", encoding="utf-8") as f:
            style = json.load(f)
    else:
        style = style_data

    probe = probe_file(v_path)
    shots_info = detect_shots(v_path)
    rendered_stats = shots_info["stats"]

    # Target stats from template (body section)
    sections = style.get("structure", {}).get("sections", [])
    body_sec = next((s for s in sections if s["role"] == "body"), None)
    expected_stats = body_sec.get("shot_len_s", {}) if body_sec else {}

    exp_p50 = expected_stats.get("p50", 2.0)
    act_p50 = rendered_stats["p50"]
    diff_p50 = abs(act_p50 - exp_p50)
    p50_score = max(0.0, 100.0 - (diff_p50 / exp_p50) * 100.0) if exp_p50 else 100.0

    exp_p90 = expected_stats.get("p90", 3.5)
    act_p90 = rendered_stats["p90"]
    diff_p90 = abs(act_p90 - exp_p90)
    p90_score = max(0.0, 100.0 - (diff_p90 / exp_p90) * 100.0) if exp_p90 else 100.0

    overall_score = round(p50_score * 0.6 + p90_score * 0.4, 1)
    status = "PASS" if overall_score >= 70.0 else "NEEDS_TUNING"

    report = f"""# 保真度评估报告：{v_path.name}

- **对标模板**：{style.get('id')} (v{style.get('version', 1)})
- **成片总时长**：{probe['duration']:.2f}s
- **镜头总数**：{rendered_stats['count']}
- **保真度评分**：**{overall_score} / 100** ({status})

## 镜头节奏对比
| 指标 | 模板预期 (Body) | 成片实测 | 偏差 | 单项得分 |
|---|---|---|---|---|
| **中位镜头时长 (P50)** | {exp_p50:.2f}s | {act_p50:.2f}s | {act_p50 - exp_p50:+.2f}s | {p50_score:.1f} |
| **长镜头上限 (P90)** | {exp_p90:.2f}s | {act_p90:.2f}s | {act_p90 - exp_p90:+.2f}s | {p90_score:.1f} |
| **平均镜头时长 (Mean)** | {expected_stats.get('mean', 0.0):.2f}s | {rendered_stats['mean']:.2f}s | - | - |
"""
    if output_report:
        out_p = Path(output_report)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with open(out_p, "w", encoding="utf-8") as f:
            f.write(report)

    return {
        "score": overall_score,
        "status": status,
        "rendered_stats": rendered_stats,
        "expected_stats": expected_stats,
        "report_md": report
    }
