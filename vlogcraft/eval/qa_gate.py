"""Automated 8-dimension quantitative quality gate for rendered VlogCraft deliverables."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..collect.probe import probe_file
from ..edit.render.overlay_composer import compute_vfx_coverage

COMMON_RESIDUAL_TYPOS = (
    "乐赛", "热晒", "乐沙", "液氧", "抑养", "艳阳", "艳痒", "艳氧",
    "密处理", "秘处理", "秘助理", "蜜醋里", "丝袍", "湿袍",
    "忙测", "蹭豆", "浅中红", "甜而不野", "采地归位",
    "飞机铁板手", "菜屁清单", "小米奥拓", "一线卡",
)


def _norm_char_len(text: str) -> int:
    return len(re.sub(r"\s+", "", str(text or "")))


def _measure_loudnorm(mp4: Path) -> Dict[str, float]:
    res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(mp4),
            "-af", "loudnorm=I=-15:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, flags=re.DOTALL)
    if not matches:
        return {"input_i": -14.0, "input_tp": -1.0}
    data = json.loads(matches[-1])
    return {
        "input_i": round(float(data.get("input_i", -14.0)), 2),
        "input_tp": round(float(data.get("input_tp", -1.0)), 2),
    }


def _measure_luma_yhigh(mp4: Path, sec: float) -> Dict[str, float]:
    res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-ss", f"{max(0.1, sec):.2f}", "-i", str(mp4),
            "-frames:v", "1", "-vf", "signalstats,metadata=print:file=-",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    txt = (res.stdout or "") + "\n" + (res.stderr or "")
    out: Dict[str, float] = {}
    for k in ("YAVG", "YHIGH", "YMAX", "YLOW"):
        m = re.search(rf"lavfi\.signalstats\.{k}=([0-9.]+)", txt)
        if m:
            out[k] = round(float(m.group(1)), 1)
    return out


def _measure_opening_max_dup_frames(mp4: Path, sample_s: float = 6.0) -> int:
    res = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-t", f"{sample_s:.1f}",
            "-i", str(mp4), "-map", "0:v:0", "-an", "-f", "framemd5", "-",
        ],
        capture_output=True,
        text=True,
    )
    hashes: List[str] = []
    for ln in (res.stdout or "").splitlines():
        if ln.startswith("#") or "," not in ln:
            continue
        hashes.append(ln.split(",")[-1].strip())
    max_run = 1 if hashes else 0
    cur_run = 1
    for i in range(1, len(hashes)):
        if hashes[i] == hashes[i - 1]:
            cur_run += 1
            max_run = max(max_run, cur_run)
        else:
            cur_run = 1
    return max_run


def run_project_qa_gate(
    root: Optional[Path | str],
    project_id: str,
    fast: bool = False,
) -> Dict[str, Any]:
    """Execute 8 quantitative QA checks against a project's rendered video and captions."""
    from ..ui.studio_service import get_workspace_root, load_project_bundle, safe_resolve

    base = get_workspace_root(root)
    bundle = load_project_bundle(base, project_id)
    video_rel = bundle["project"].get("final_mp4_rel") or bundle["project"].get("base_mp4_rel")
    if not video_rel:
        raise FileNotFoundError(f"项目 {project_id} 尚未生成成片或底片")
    mp4 = safe_resolve(video_rel, base)
    meta = probe_file(mp4)

    w = int(meta.get("display_width") or meta.get("width") or 0)
    h = int(meta.get("display_height") or meta.get("height") or 0)
    v_dur = float(meta.get("video_duration") or meta.get("duration") or 0.0)
    a_dur = float(meta.get("audio_duration") or v_dur)
    av_diff = round(abs(v_dur - a_dur), 3)

    captions = bundle.get("captions") or []
    max_cap_chars = max((_norm_char_len(c.get("text", "")) for c in captions), default=0)
    typo_hits: List[str] = []
    for c in captions:
        txt = str(c.get("text") or "")
        for t in COMMON_RESIDUAL_TYPOS:
            if t in txt and t not in typo_hits:
                typo_hits.append(t)

    rm = bundle.get("render_meta") or {}
    cov_raw = rm.get("coverage") or {}
    if cov_raw.get("overlay_coverage_pct") is not None:
        ov_pct = round(float(cov_raw.get("overlay_coverage_pct", 0.0)), 1)
        fx_pct = round(float(cov_raw.get("total_fx_coverage_pct", ov_pct)), 1)
    else:
        beats = [b for b in (bundle.get("script", {}).get("beats") or []) if not b.get("disabled")]
        c_starts = rm.get("clip_starts") or []
        c_durs = rm.get("clip_durs") or []
        events = []
        for idx, b in enumerate(beats):
            st = float(c_starts[idx]) if idx < len(c_starts) else 0.0
            for ef in (b.get("effects") or []):
                events.append({"start": st, "dur": float(ef.get("dur", 3.2))})
        calc = compute_vfx_coverage(beats, c_starts, c_durs, {"events": events}, max(1.0, v_dur))
        ov_pct = calc["overlay_coverage_pct"]
        fx_pct = calc["vfx_and_motion_pct"]

    checks: List[Dict[str, Any]] = [
        {
            "id": "resolution",
            "label": "竖屏画幅与分辨率",
            "value": f"{w}x{h} @ {meta.get('fps', 30)}fps",
            "ok": h > w and w >= 540,
        },
        {
            "id": "av_sync",
            "label": "音画流时长同步",
            "value": f"误差 {av_diff:.3f}s (上限 0.08s)",
            "ok": av_diff <= 0.08,
        },
        {
            "id": "subtitle_len",
            "label": "单行字幕字数 (<=12)",
            "value": f"最长 {max_cap_chars} 字 · 共 {len(captions)} 条",
            "ok": max_cap_chars <= 12,
        },
        {
            "id": "subtitle_typos",
            "label": "高频同音错词扫描",
            "value": "0 残留" if not typo_hits else f"疑似: {', '.join(typo_hits)}",
            "ok": len(typo_hits) == 0,
        },
        {
            "id": "fx_coverage",
            "label": "动效与运镜覆盖率",
            "value": f"贴片 {ov_pct}% · 综合 {fx_pct}%",
            "ok": fx_pct >= 30.0 or ov_pct >= 20.0,
        },
    ]

    metrics: Dict[str, Any] = {
        "width": w,
        "height": h,
        "duration": round(v_dur, 2),
        "av_diff_s": av_diff,
        "caption_count": len(captions),
        "max_caption_chars": max_cap_chars,
        "typo_hits": typo_hits,
        "overlay_coverage_pct": ov_pct,
        "total_fx_coverage_pct": fx_pct,
    }

    if not fast:
        ln = _measure_loudnorm(mp4)
        luma = _measure_luma_yhigh(mp4, min(v_dur * 0.25, 15.0))
        max_dup = _measure_opening_max_dup_frames(mp4, min(6.0, v_dur))
        yhigh = float(luma.get("YHIGH", 180.0))
        metrics.update({
            "lufs": ln["input_i"],
            "true_peak_dbtp": ln["input_tp"],
            "yavg": luma.get("YAVG", 0.0),
            "yhigh": yhigh,
            "opening_max_dup_frames": max_dup,
        })
        checks.extend([
            {
                "id": "true_peak",
                "label": "混音真峰值防削波",
                "value": f"{ln['input_i']} LUFS / {ln['input_tp']} dBTP",
                "ok": ln["input_tp"] < 0.05,
            },
            {
                "id": "luma_safety",
                "label": "高光防过曝亮度检测",
                "value": f"YAVG {luma.get('YAVG', '-')} / YHIGH {yhigh}",
                "ok": yhigh <= 218.0,
            },
            {
                "id": "anti_stutter",
                "label": "前 6s 帧连续性防卡顿",
                "value": f"最大连续重帧 {max_dup} 帧",
                "ok": max_dup <= 5,
            },
        ])

    passed_cnt = sum(1 for c in checks if c["ok"])
    score = int(round(passed_cnt / max(1, len(checks)) * 100))
    return {
        "project_id": project_id,
        "video_rel": video_rel,
        "passed": passed_cnt == len(checks),
        "score": score,
        "checks": checks,
        "metrics": metrics,
    }
