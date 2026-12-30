"""Publish schedule calendar, 3-platform performance analytics board, and one-click highlight shorts clipper."""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ..collect.probe import probe_file
from ..edit.render.hw_accel import video_encoder_args
from .deliverables_service import list_deliverables
from .workspace_paths import _read_json_safe, get_workspace_root, rel_to_root, safe_resolve

TRACKER_PLATFORMS = ("douyin", "xiaohongshu", "shipinhao")
VALID_PUB_STATUS = ("draft", "scheduled", "published")


def _tracker_path(base: Path) -> Path:
    return base / "output" / ".publish_tracker.json"


def _load_tracker_store(base: Path) -> Dict[str, Dict[str, Any]]:
    raw = _read_json_safe(_tracker_path(base), {})
    if isinstance(raw, dict) and isinstance(raw.get("records"), dict):
        return raw["records"]
    return {}


def _save_tracker_store(base: Path, records: Dict[str, Dict[str, Any]]) -> None:
    p = _tracker_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "version": "1.0",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "records": records,
    }
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def _default_plat_entry() -> Dict[str, Any]:
    return {
        "status": "draft",
        "publish_date": "",
        "url": "",
        "views": 0,
        "completion_rate": 0.0,
        "likes": 0,
        "saves": 0,
        "comments": 0,
    }


def _norm_plat_entry(raw: Any) -> Dict[str, Any]:
    d = _default_plat_entry()
    if not isinstance(raw, dict):
        return d
    st = str(raw.get("status") or "draft").strip()
    d["status"] = st if st in VALID_PUB_STATUS else "draft"
    d["publish_date"] = str(raw.get("publish_date") or "").strip()[:10]
    d["url"] = str(raw.get("url") or "").strip()
    for k in ("views", "likes", "saves", "comments"):
        try:
            d[k] = max(0, int(raw.get(k) or 0))
        except (TypeError, ValueError):
            d[k] = 0
    try:
        d["completion_rate"] = round(max(0.0, min(100.0, float(raw.get("completion_rate") or 0.0))), 1)
    except (TypeError, ValueError):
        d["completion_rate"] = 0.0
    return d


def get_publish_analytics_board(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Combine all deliverables with 3-platform publish schedule, metrics, and hook insights."""
    base = get_workspace_root(root)
    delivs = list_deliverables(base)
    finals = [it for it in (delivs.get("items") or []) if it.get("tier") == "final"]
    store = _load_tracker_store(base)

    rows: List[Dict[str, Any]] = []
    published_slots = 0
    scheduled_slots = 0
    pending_slots = 0
    total_views = 0
    total_engagement = 0
    comp_rates: List[float] = []
    cat_stats: Dict[str, Dict[str, Any]] = {
        "koubo": {"label": "口播测评", "count": 0, "views": 0, "rates": [], "likes": 0},
        "vlog": {"label": "日常 Vlog", "count": 0, "views": 0, "rates": [], "likes": 0},
    }
    calendar_events: List[Dict[str, Any]] = []

    for it in finals:
        rel = it["rel_path"]
        rec = store.get(rel) if isinstance(store.get(rel), dict) else {}
        plats_out: Dict[str, Dict[str, Any]] = {}
        row_views = 0
        row_eng = 0
        row_rates: List[float] = []

        for pk in TRACKER_PLATFORMS:
            pe = _norm_plat_entry((rec.get("platforms") or {}).get(pk))
            plats_out[pk] = pe
            if pe["status"] == "published":
                published_slots += 1
            elif pe["status"] == "scheduled":
                scheduled_slots += 1
            else:
                pending_slots += 1
            row_views += pe["views"]
            row_eng += pe["likes"] + pe["saves"] + pe["comments"]
            if pe["completion_rate"] > 0:
                row_rates.append(pe["completion_rate"])
                comp_rates.append(pe["completion_rate"])
            if pe["publish_date"]:
                calendar_events.append({
                    "date": pe["publish_date"],
                    "platform": pk,
                    "status": pe["status"],
                    "title": it["title"],
                    "rel_path": rel,
                    "project_dir": it.get("project_dir", ""),
                })

        total_views += row_views
        total_engagement += row_eng
        cat = it.get("category") if it.get("category") in cat_stats else "koubo"
        cat_stats[cat]["count"] += 1
        cat_stats[cat]["views"] += row_views
        cat_stats[cat]["likes"] += row_eng
        cat_stats[cat]["rates"].extend(row_rates)

        # Count exported shorts for this project
        shorts_cnt = 0
        if it.get("project_dir"):
            sdir = base / "output" / it["project_dir"] / "shorts"
            if sdir.is_dir():
                shorts_cnt = sum(1 for f in sdir.glob("*.mp4") if f.is_file())

        rows.append({
            "rel_path": rel,
            "project_dir": it.get("project_dir", ""),
            "title": it["title"],
            "date": it["date"],
            "category": cat,
            "category_label": it.get("category_label", ""),
            "standard_badge": it.get("standard_badge", ""),
            "duration": it.get("duration", 0.0),
            "cover_rel": it.get("cover_rel"),
            "hook_note": str(rec.get("hook_note") or (it.get("publish_copy", {}).get("douyin", {}).get("title") or it["title"])),
            "platforms": plats_out,
            "total_views": row_views,
            "total_engagement": row_eng,
            "avg_completion_rate": round(sum(row_rates) / len(row_rates), 1) if row_rates else 0.0,
            "shorts_count": shorts_cnt,
        })

    # Category summary comparison
    category_breakdown = []
    for ck, cv in cat_stats.items():
        avg_v = round(cv["views"] / max(1, cv["count"]))
        avg_r = round(sum(cv["rates"]) / len(cv["rates"]), 1) if cv["rates"] else 0.0
        category_breakdown.append({
            "category": ck,
            "label": cv["label"],
            "count": cv["count"],
            "total_views": cv["views"],
            "avg_views": avg_v,
            "avg_completion_rate": avg_r,
            "total_engagement": cv["likes"],
        })

    top_performers = sorted(
        [r for r in rows if r["total_views"] > 0 or r["total_engagement"] > 0],
        key=lambda x: (x["total_views"], x["avg_completion_rate"], x["total_engagement"]),
        reverse=True,
    )[:5]

    insight_lines = [
        "# 本账号发布复盘与爆款钩子规律（可直接粘贴给 AI 导演作为下期参考）",
        f"- 累计正式成片：{len(finals)} 部 · 已发布槽位 {published_slots} / 已排期 {scheduled_slots} / 待发布 {pending_slots}",
        f"- 累计记录播放：{total_views:,} · 平均完播率：{round(sum(comp_rates) / len(comp_rates), 1) if comp_rates else 0.0}%",
    ]
    for cb in category_breakdown:
        insight_lines.append(
            f"- 【{cb['label']}】共 {cb['count']} 部，累计播放 {cb['total_views']:,}，平均完播 {cb['avg_completion_rate']}%"
        )
    if top_performers:
        insight_lines.append("## 高表现作品钩子 TOP 榜")
        for i, tp in enumerate(top_performers, 1):
            insight_lines.append(
                f"{i}. 「{tp['hook_note']}」（{tp['category_label']} · {tp['duration']}s · 播放 {tp['total_views']:,} · 完播 {tp['avg_completion_rate']}%）"
            )
    else:
        insight_lines.append("提示：在下方为已发布成片录入 24h/72h 播放与完播数据后，系统将自动提炼高转化开场钩子规律。")

    calendar_events.sort(key=lambda x: (x["date"], x["platform"]))

    return {
        "summary": {
            "total_finals": len(finals),
            "published_slots": published_slots,
            "scheduled_slots": scheduled_slots,
            "pending_slots": pending_slots,
            "total_views": total_views,
            "total_engagement": total_engagement,
            "avg_completion_rate": round(sum(comp_rates) / len(comp_rates), 1) if comp_rates else 0.0,
        },
        "category_breakdown": category_breakdown,
        "top_performers": top_performers,
        "calendar_events": calendar_events,
        "insights_prompt": "\n".join(insight_lines),
        "items": rows,
    }


def save_publish_tracker_entry(root: Optional[Path | str], payload: Dict[str, Any]) -> Dict[str, Any]:
    """Persist schedule status, date, URL, and metrics for a deliverable."""
    base = get_workspace_root(root)
    rel = str(payload.get("rel_path") or "").strip()
    if not rel:
        raise ValueError("缺少成片路径 rel_path")

    store = _load_tracker_store(base)
    rec = dict(store.get(rel) or {"hook_note": "", "platforms": {}})
    plats = dict(rec.get("platforms") or {})

    if "hook_note" in payload:
        rec["hook_note"] = str(payload.get("hook_note") or "").strip()

    if isinstance(payload.get("platforms"), dict):
        for pk in TRACKER_PLATFORMS:
            if pk in payload["platforms"]:
                merged = {**_norm_plat_entry(plats.get(pk)), **(payload["platforms"][pk] or {})}
                plats[pk] = _norm_plat_entry(merged)
    elif payload.get("platform") in TRACKER_PLATFORMS:
        pk = str(payload["platform"])
        merged = {**_norm_plat_entry(plats.get(pk)), **{k: v for k, v in payload.items() if k in _default_plat_entry()}}
        plats[pk] = _norm_plat_entry(merged)

    rec["platforms"] = plats
    rec["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    store[rel] = rec
    _save_tracker_store(base, store)
    return get_publish_analytics_board(base)


# ---------------- ONE-CLICK HIGHLIGHT SHORTS CLIPPER ----------------

def recommend_project_shorts(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
    timeline_map_fn: Callable[[Path, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """Suggest 3 ready-to-export 30-55s highlight short cuts from a finished project's timeline."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目不存在: {project_id}")

    bundle = bundle_loader(base, project_id)
    tmap = timeline_map_fn(base, project_id)
    video_rel = tmap.get("video_rel") or bundle["project"].get("final_mp4_rel") or bundle["project"].get("base_mp4_rel") or ""
    dur = float(tmap.get("duration") or bundle["project"].get("est_duration") or 0.0)
    if video_rel:
        try:
            vp = safe_resolve(video_rel, base)
            if vp.is_file():
                real_dur = float(probe_file(vp).get("duration") or 0.0)
                if real_dur > dur:
                    dur = real_dur
        except Exception:
            pass
    segs = tmap.get("segments") or []

    proposals: List[Dict[str, Any]] = []
    if dur > 15.0:
        # 1. Opening Hook Cut (0 -> ~40s)
        p1_end = round(min(dur, max(25.0, min(45.0, dur * 0.25))), 1)
        proposals.append({
            "id": "hook_cut",
            "title": "开场强钩子引流切片",
            "reason": "前 3 秒强反差开场 + 第一轮核心看点，适合抖音/视频号冷启测试",
            "start_s": 0.0,
            "end_s": p1_end,
            "duration_s": round(p1_end, 1),
        })

        # 2. Densest VFX / Highlight Mid Cut (40s sliding window with highest effects_count)
        win_len = min(45.0, max(25.0, dur * 0.28))
        best_st = round(min(max(0.0, dur * 0.35), max(0.0, dur - win_len)), 1)
        best_score = -1
        for seg in segs:
            st = float(seg.get("tl_start", 0.0))
            if st < 15.0 or st + win_len > dur:
                continue
            sc = sum(
                (int(s2.get("effects_count", 0)) * 2 + (1 if s2.get("keep_audio") else 0))
                for s2 in segs
                if float(s2.get("tl_start", 0.0)) >= st and float(s2.get("tl_end", 0.0)) <= st + win_len + 2.0
            )
            if sc > best_score:
                best_score = sc
                best_st = round(st, 1)
        p2_end = round(min(dur, best_st + win_len), 1)
        proposals.append({
            "id": "peak_fx_cut",
            "title": "中段高密动效名场面切片",
            "reason": "自动定位动效与金句密度最高的 45 秒黄金片段，直接拿来发短爆款",
            "start_s": best_st,
            "end_s": p2_end,
            "duration_s": round(max(1.0, p2_end - best_st), 1),
        })

        # 3. Finale Verdict / Reveal Cut (last ~42s)
        p3_st = round(max(0.0, dur - min(45.0, dur * 0.30)), 1)
        proposals.append({
            "id": "verdict_cut",
            "title": "终极排名与反转揭晓切片",
            "reason": "直给最终投票结果与闭眼入结论，极易引发评论区讨论",
            "start_s": p3_st,
            "end_s": round(dur, 1),
            "duration_s": round(max(1.0, dur - p3_st), 1),
        })

    # List already exported shorts
    shorts_dir = proj_dir / "shorts"
    existing_shorts: List[Dict[str, Any]] = []
    if shorts_dir.is_dir():
        for f in sorted(shorts_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            if not f.is_file():
                continue
            try:
                pm = probe_file(f)
                sdur = round(float(pm.get("duration") or 0.0), 1)
            except Exception:
                sdur = 0.0
            existing_shorts.append({
                "filename": f.name,
                "rel_path": rel_to_root(f, base),
                "duration": sdur,
                "size_mb": round(f.stat().st_size / 1024 / 1024, 1),
                "created_at": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            })

    return {
        "project_id": project_id,
        "title": bundle["story"]["title"],
        "video_rel": video_rel,
        "duration": round(dur, 1),
        "proposals": proposals,
        "existing_shorts": existing_shorts,
    }


def export_project_short_clip(
    root: Optional[Path | str],
    project_id: str,
    payload: Dict[str, Any],
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """Cut a frame-accurate short highlight clip from the project's rendered video into `output/<pid>/shorts/`."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    bundle = bundle_loader(base, project_id)
    video_rel = str(payload.get("video_rel") or bundle["project"].get("final_mp4_rel") or bundle["project"].get("base_mp4_rel") or "")
    if not video_rel:
        raise FileNotFoundError("当前项目尚无可切片的成片视频")
    src_mp4 = safe_resolve(video_rel, base)
    if not src_mp4.is_file():
        raise FileNotFoundError(f"视频文件不存在: {video_rel}")

    start_s = max(0.0, float(payload.get("start_s", 0.0)))
    end_s = float(payload.get("end_s", start_s + 35.0))
    if end_s <= start_s + 1.0:
        raise ValueError("切片结束时间必须大于开始时间至少 1 秒")
    dur = end_s - start_s

    raw_name = str(payload.get("title") or payload.get("slug") or f"short_{int(start_s)}s_{int(end_s)}s").strip()
    slug = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "_", raw_name).strip("_")[:36] or "highlight_short"
    shorts_dir = proj_dir / "shorts"
    shorts_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = shorts_dir / f"{slug}_{int(start_s)}s_{int(end_s)}s.mp4"

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start_s:.3f}",
        "-i", str(src_mp4),
        "-t", f"{dur:.3f}",
        *video_encoder_args("preview", fps=30.0),
        "-af", "afade=t=in:st=0:d=0.15,alimiter=limit=0.80:level=disabled",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"高光切片导出失败: {res.stderr}")

    meta = probe_file(out_mp4)
    return {
        "ok": True,
        "filename": out_mp4.name,
        "rel_path": rel_to_root(out_mp4, base),
        "duration": round(float(meta.get("duration") or dur), 1),
        "size_mb": round(out_mp4.stat().st_size / 1024 / 1024, 1),
    }
