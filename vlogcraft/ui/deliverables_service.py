"""Deliverable video timeline scanner, deduplication, and cover matching."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..collect.probe import probe_file
from .publish_copy import PLATFORM_RULES, get_publish_copy_for_deliverable
from .workspace_paths import get_workspace_root, rel_to_root

_DELIV_SKIP_PARTS = {
    "clips", "chunks", "_tmp", "tmp", "overlays", "cache", "compare_kit", "test_units",
    "v3_audit", "v3_bighead_compare", "v3_sub_compare", "outro_compare", "beauty_filter_select",
    "h2_clips", "style_lab", "style_lab_5styles", "style_upgrade_tu", "color_fix_lab",
    "beauty_color_lab", "vlog_style_lab", "versions", "qa", "qa_master", "tu_out", "tu",
    "ruan_v3_turbo_bench", "motion_v2_showcase", "storyboard_1.0_coffee_2cups",
    "web_render", "jianying_drafts", "m0_smoke", "project_batch_demo",
}

_DELIV_TITLE_OVERRIDES: Dict[str, str] = {
    "2026-12-03_coffee_koubo/coffee_review_v1_final.mp4": "咖啡测评横评 · 初版 V1 终版",
    "2026-12-03_coffee_koubo/coffee_review_v2pro_1080p_final.mp4": "咖啡测评横评 · V2 Pro 终版",
    "2026-12-03_coffee_koubo/coffee_review_v2pro_720p_preview.mp4": "咖啡测评横评 · V2 Pro 审稿预览",
    "2026-12-03_coffee_koubo/coffee_review_v3_1080p_final.mp4": "咖啡测评横评 · V3 标杆终版",
    "2026-12-03_coffee_koubo/coffee_review_v3_720p_preview.mp4": "咖啡测评横评 · V3 审稿预览",
    "2026-12-07_coffee_koubo/coffee_cupping_v3_1080p_final.mp4": "咖啡杯测口播 · V3 终版",
    "2026-12-07_coffee_koubo/coffee_cupping_v3_720p_preview.mp4": "咖啡杯测口播 · V3 审稿预览",
    "2026-12-07_vlog/master_1080p/vlog_2026-12-07_1080p_master.mp4": "全天日常 Vlog · 1080p 终版（V1 标杆）",
    "2026-12-07_vlog/full_v2_720p/full_vlog_v2_720p_preview.mp4": "全天日常 Vlog · V2 审稿预览",
    "2026-12-07_vlog/full_v1_720p/full_vlog_720p_preview.mp4": "全天日常 Vlog · V1 审稿预览",
    "2026-12-07_vlog/trial_act4/act4_trial_preview.mp4": "全天日常 Vlog · 第四幕试剪预览",
    "2026-12-09_coffee_koubo/coffee_blind_v3_1080p_final.mp4": "咖啡盲测口播 · V3 终版",
    "2026-12-09_coffee_koubo/coffee_blind_v3_720p_preview.mp4": "咖啡盲测口播 · V3 审稿预览",
    "2026-12-10_coffee_koubo/coffee_ruan_v3_compact_1080p_final.mp4": "咖啡盲测（阮总）· 精简干货终版",
    "2026-12-10_coffee_koubo/coffee_ruan_v3_compact_720p_preview.mp4": "咖啡盲测（阮总）· 精简审稿预览",
    "2026-12-10_coffee_koubo/coffee_ruan_v3_720p_preview.mp4": "咖啡盲测（阮总）· 标准审稿预览",
    "2026-12-10_coffee_koubo/coffee_zhou_v3_1080p_final.mp4": "咖啡盲测（周总）· 标准完整终版",
    "2026-12-10_coffee_koubo/coffee_zhou_v3_720p_preview.mp4": "咖啡盲测（周总）· 标准审稿预览",
    "2026-12-10_coffee_koubo/coffee_zhou_v3_compact_1080p_final.mp4": "咖啡盲测（周总）· 精简干货终版",
    "2026-12-10_coffee_koubo/zhou_v3_long_1080p/master/coffee_zhou_v3_long_master.mp4": "咖啡盲测（周总）· 深度长评终版（7分47秒）",
    "2026-12-15_coffee_koubo/coffee_ruan_v3_1080p_final.mp4": "12-15 咖啡测评（阮总）· V3 终版",
    "2026-12-15_coffee_koubo/coffee_ruan_v3_720p_preview.mp4": "12-15 咖啡测评（阮总）· 审稿预览",
    "2026-12-15_coffee_koubo/coffee_zhou_v3_1080p_final.mp4": "12-15 咖啡测评（周总）· V3 终版",
    "2026-12-15_coffee_koubo/coffee_zhou_v3_720p_preview.mp4": "12-15 咖啡测评（周总）· 审稿预览",
    "2026-12-16_concert_vlog/concert_vlog_c4_1080p_final.mp4": "演唱会日常 Vlog · C4 终版",
    "2026-12-16_concert_vlog/concert_vlog_v1_720p_preview.mp4": "演唱会日常 Vlog · 审稿预览",
    "2026-12-18_materials/coffee_blindtest_1218_v3_1080p_final.mp4": "12-18 咖啡盲测 · 单机位 V3 终版",
    "2026-12-18_materials/coffee_blindtest_1218_v3_720p_preview.mp4": "12-18 咖啡盲测 · 单机位审稿预览",
    "2026-12-18_materials/coffee_blindtest_1218_v3_multicam_1080p_final.mp4": "12-18 咖啡盲测 · 多机位 V3 终版",
    "2026-12-18_materials/coffee_blindtest_1218_v3_multicam_720p_preview.mp4": "12-18 咖啡盲测 · 多机位审稿预览",
    "2026-12-21_ruan_wanzi/2026-12-21_ruan_wanzi_final.mp4": "阮总丸子口播 · 终版（720p）",
    "2026-12-22_coffee_koubo/coffee_1222_v3_std_1080p_final.mp4": "四国水洗咖啡豆盲测（口播 V4 标杆终版）",
    "2026-12-22_coffee_koubo/coffee_1222_v3_std_720p_preview.mp4": "四国水洗咖啡豆盲测 · 720p 审稿预览",
    "2026-12-23_vlog/vlog_1223_v3_1080p_final.mp4": "阮阮的日常vlog：母女爵士舞（Vlog V2 标杆终版）",
    "2026-12-23_vlog/vlog_1223_v3_720p_preview.mp4": "阮阮的日常vlog · v3 审稿预览",
    "2026-12-26_vlog/vlog_1226_a_1080p_final.mp4": "阮阮的日常vlog：排毒巧克力乌龙（Vlog V2 终版）",
    "2026-12-26_vlog/vlog_1226_a_720p_preview.mp4": "阮阮的日常vlog：排毒巧克力乌龙 · 720p 审稿预览",
    "2026-12-26_coffee_koubo/coffee_1226_v4_comedy_1080p_final.mp4": "云南4处理法闭卷大考 · 爆笑综艺版（口播 V4 终版）",
    "2026-12-26_coffee_koubo/coffee_1226_v4_comedy_720p_preview.mp4": "云南4处理法闭卷大考 · 爆笑综艺版 720p 预览",
    "2026-12-26_coffee_koubo/coffee_1226_v4_pro_1080p_final.mp4": "云南4处理法双盲实测 · 专业干货版（口播 V4 终版）",
    "2026-12-26_coffee_koubo/coffee_1226_v4_pro_720p_preview.mp4": "云南4处理法双盲实测 · 专业干货版 720p 预览",
    "2026-12-29_coffee_koubo/coffee_1229_v4_std_1080p_final.mp4": "全网TOP3咖啡豆盲评横评（口播 V4 终版）",
    "2026-12-29_coffee_koubo/coffee_1229_v4_std_720p_preview.mp4": "全网TOP3咖啡豆盲评横评 · 720p 审稿预览",
    "2026-12-24_coffee_koubo/coffee_1224_v4_std_1080p_final.mp4": "云南同产区4种处理法盲测（口播 V4 终版）",
    "2026-12-24_coffee_koubo/coffee_1224_v4_std_720p_preview.mp4": "云南同产区4种处理法盲测 · 720p 审稿预览",
    "2026-12-23_vlog/vlog_1223_v2_720p_preview.mp4": "阮阮的日常vlog · v2 审稿预览",
    "2026-12-23_vlog/vlog_1223_b_720p_preview.mp4": "12-23 母女爵士舞 Vlog · v1 审稿预览",
}


def _pick_deliverable_cover(base: Path, project_dir: str, filename: str) -> Optional[str]:
    pdir = base / "output" / project_dir
    if not pdir.is_dir():
        return None
    covers = [
        f for f in sorted(pdir.glob("*cover*.png")) + sorted(pdir.glob("*cover*.jpg"))
        if f.is_file() and "safezone" not in f.name.lower()
    ]
    if not covers:
        return None
    nl = filename.lower()
    for token in ("comedy", "pro", "ruan", "zhou", "v2pro", "v1", "v3"):
        if token in nl:
            for c in covers:
                if token in c.name.lower():
                    return rel_to_root(c, base)
    for token in ("final", "d1", "s4"):
        for c in covers:
            if token in c.name.lower():
                return rel_to_root(c, base)
    return rel_to_root(covers[0], base)


def list_deliverables(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Scan output/ for finished videos & full-length review previews, deduplicated and grouped chronologically."""
    base = get_workspace_root(root)
    out_dir = base / "output"
    if not out_dir.is_dir():
        return {
            "summary": {
                "total": 0, "finals_count": 0, "previews_count": 0,
                "vlog_finals": 0, "koubo_finals": 0, "total_size_gb": 0.0,
            },
            "items": [],
            "groups": [],
        }

    candidates: List[Dict[str, Any]] = []
    for p in sorted(out_dir.rglob("*.mp4")):
        if not p.is_file():
            continue
        rel_out = p.relative_to(out_dir)
        if set(rel_out.parts[:-1]) & _DELIV_SKIP_PARTS:
            continue
        nm_low = p.name.lower()
        if (
            nm_low.startswith(("_", "qa_", "tu_", "outro_"))
            or any(k in nm_low for k in ("_base", "compare", "test_unit"))
        ):
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_size < 20 * 1024 * 1024:
            continue
        try:
            meta = probe_file(p)
        except Exception:
            continue

        project_dir = rel_out.parts[0] if len(rel_out.parts) > 1 else ""
        rel_out_posix = rel_out.as_posix()
        tier = "preview" if "preview" in nm_low else "final"
        category = "vlog" if ("vlog" in project_dir.lower() or "vlog" in nm_low) else "koubo"
        m_date = re.match(r"^(\d{4}-\d{2}-\d{2})", project_dir)
        date_str = m_date.group(1) if m_date else datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")

        if p.name in {"coffee_1222_v3_std_1080p_final.mp4", "coffee_1224_v4_std_1080p_final.mp4"}:
            standard_badge = "口播 V4 标杆"
        elif p.name == "vlog_1223_v3_1080p_final.mp4":
            standard_badge = "Vlog V2 标杆"
        elif p.name == "vlog_1226_a_1080p_final.mp4":
            standard_badge = "Vlog V2"
        elif p.name in {"vlog_2026-12-07_1080p_master.mp4", "concert_vlog_c4_1080p_final.mp4"}:
            standard_badge = "Vlog V1"
        elif tier == "final" and "v4" in nm_low:
            standard_badge = "口播 V4"
        elif tier == "final" and "v3" in nm_low:
            standard_badge = "口播 V3"
        else:
            standard_badge = ""

        title = _DELIV_TITLE_OVERRIDES.get(rel_out_posix) or p.stem.replace("_", " ").strip()
        w = int(meta.get("display_width") or meta.get("width") or 0)
        h = int(meta.get("display_height") or meta.get("height") or 0)
        dur = float(meta.get("video_duration") or meta.get("duration") or 0.0)
        fps = float(meta.get("fps") or 30.0)

        candidates.append({
            "rel_path": rel_to_root(p, base),
            "rel_out": rel_out_posix,
            "filename": p.name,
            "project_dir": project_dir,
            "title": title,
            "date": date_str,
            "tier": tier,
            "category": category,
            "category_label": "日常 Vlog" if category == "vlog" else "口播测评",
            "standard_badge": standard_badge,
            "width": w,
            "height": h,
            "fps": round(fps, 1),
            "duration": round(dur, 1),
            "size_bytes": int(st.st_size),
            "size_mb": round(st.st_size / 1024 / 1024, 1),
            "mtime_ts": float(st.st_mtime),
            "mtime_str": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            "cover_rel": _pick_deliverable_cover(base, project_dir, p.name) if project_dir else None,
            "_depth": len(rel_out.parts),
            "_lead_space": 1 if p.name != p.name.lstrip() else 0,
            "_has_final": 1 if "final" in nm_low else 0,
        })

    kept: List[Dict[str, Any]] = []

    def _rank(it: Dict[str, Any]) -> Tuple[int, int, int, float]:
        return (-it["_lead_space"], it["_has_final"], -it["_depth"], it["mtime_ts"])

    for cand in candidates:
        dup_idx: Optional[int] = None
        for i, ex in enumerate(kept):
            if (
                ex["project_dir"] == cand["project_dir"]
                and ex["tier"] == cand["tier"]
                and abs(ex["duration"] - cand["duration"]) <= 0.6
                and abs(ex["size_bytes"] - cand["size_bytes"]) <= 1024 * 1024
            ):
                dup_idx = i
                break
        if dup_idx is None:
            kept.append(cand)
        elif _rank(cand) > _rank(kept[dup_idx]):
            kept[dup_idx] = cand

    for it in kept:
        it.pop("rel_out", None)
        it.pop("_depth", None)
        it.pop("_lead_space", None)
        it.pop("_has_final", None)
        it["publish_copy"] = get_publish_copy_for_deliverable(it, base)

    kept.sort(key=lambda x: (x["date"], x["tier"] == "final", x["mtime_ts"]), reverse=True)

    groups_map: Dict[str, List[Dict[str, Any]]] = {}
    for it in kept:
        groups_map.setdefault(it["date"], []).append(it)
    groups = [
        {
            "date": d,
            "items": grp_items,
            "finals_count": sum(1 for x in grp_items if x["tier"] == "final"),
            "previews_count": sum(1 for x in grp_items if x["tier"] == "preview"),
        }
        for d, grp_items in groups_map.items()
    ]

    finals = [x for x in kept if x["tier"] == "final"]
    previews = [x for x in kept if x["tier"] == "preview"]
    summary = {
        "total": len(kept),
        "finals_count": len(finals),
        "previews_count": len(previews),
        "vlog_finals": sum(1 for x in finals if x["category"] == "vlog"),
        "koubo_finals": sum(1 for x in finals if x["category"] == "koubo"),
        "total_size_gb": round(sum(x["size_bytes"] for x in kept) / (1024 ** 3), 2),
        "finals_size_gb": round(sum(x["size_bytes"] for x in finals) / (1024 ** 3), 2),
    }
    return {"summary": summary, "items": kept, "groups": groups, "platform_rules": PLATFORM_RULES}
