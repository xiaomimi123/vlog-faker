"""Structured SKU tasting/review sheet with single-source sync to beat.effects, PNG scorecard, and publish copy."""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .publish_copy import get_publish_copy_for_deliverable, save_deliverable_publish_copy
from .workspace_paths import _read_json_safe, get_workspace_root, rel_to_root, safe_resolve

DEFAULT_COFFEE_AXES = ["酸度", "香气", "甜感", "醇厚", "干净度"]
DEFAULT_FOOD_AXES = ["口感", "鲜香", "弹度", "调味", "性价比"]


def _sku_file(proj_dir: Path) -> Path:
    return proj_dir / "sku_sheet.json"


def _infer_roast_level(spec_text: str) -> float:
    txt = str(spec_text or "")
    if "极浅" in txt:
        return 1.2
    if "浅中" in txt:
        return 2.2
    if "浅" in txt:
        return 1.7
    if "中深" in txt:
        return 3.9
    if "深" in txt:
        return 4.6
    return 3.0


def _bootstrap_sku_items_from_bundle(bundle: Dict[str, Any]) -> Dict[str, Any]:
    title = str(bundle.get("story", {}).get("title") or bundle["project"]["id"])
    is_coffee = any(k in title.lower() for k in ("咖啡", "coffee", "水洗", "日晒", "处理法", "冻干", "黑咖"))
    axes = list(DEFAULT_COFFEE_AXES if is_coffee else DEFAULT_FOOD_AXES)
    beats = bundle.get("script", {}).get("beats") or []

    # Try harvesting existing SKU-like effects from script beats
    items: List[Dict[str, Any]] = []
    seen_titles = set()
    for bi, bt in enumerate(beats):
        for ef in (bt.get("effects") or []):
            et = str(ef.get("type") or "")
            if et in ("tastingVerdict", "flavorRadar", "roastMeter", "itemTag"):
                nm = str(ef.get("title") or ef.get("levelLabel") or "").strip()
                if not nm or nm in seen_titles or len(nm) > 22:
                    continue
                seen_titles.add(nm)
                items.append({
                    "code": f"{len(items) + 1}号",
                    "name": nm,
                    "price": "",
                    "spec": str(ef.get("levelLabel") or ef.get("subtitle") or ("浅中烘" if is_coffee else "原味")),
                    "scores": [4, 4, 4, 4, 4],
                    "votes": 0,
                    "verdict": str(ef.get("summary") or ef.get("note") or ef.get("sub") or "风味干净均衡"),
                    "stamp": str(ef.get("stamp") or "推荐"),
                    "beat_idx": bi,
                })
                if len(items) >= 6:
                    break
        if len(items) >= 6:
            break

    if not items:
        preset_specs = (
            [
                ("1号杯", "云南水洗 · 浅中烘", "¥58/200g", "水洗 · 浅中烘", [4, 4, 4, 3, 5], 1, "柑橘明亮，收口干净", "看口味"),
                ("2号杯", "云南日晒 · 中烘", "¥68/200g", "日晒 · 中烘", [3, 5, 5, 4, 4], 5, "果香浓郁，甜感炸裂", "闭眼入"),
                ("3号杯", "云南红蜜 · 浅中烘", "¥72/200g", "红蜜 · 浅中烘", [3, 4, 5, 4, 4], 2, "蜂蜜顺滑，接受度高", "推荐"),
                ("4号杯", "厌氧发酵 · 中深烘", "¥85/200g", "厌氧 · 中深烘", [2, 5, 4, 5, 3], 0, "酒香明显，重口专属", "挑人"),
            ]
            if is_coffee
            else [
                ("1号款", "潮汕手打牛肉丸", "¥39.9", "手打高含肉量", [5, 5, 5, 4, 4], 4, "爆汁弹牙，全员第一", "闭眼入"),
                ("2号款", "深海鱼籽包心丸", "¥29.9", "爆浆鱼籽", [4, 4, 4, 4, 5], 2, "一口爆珠，性价比高", "推荐"),
                ("3号款", "黑椒脆骨贡丸", "¥26.8", "黑椒脆骨", [4, 4, 3, 4, 4], 1, "脆骨爽口，下锅快熟", "看口味"),
                ("4号款", "普通超市火锅丸", "¥19.9", "淀粉感偏重", [2, 2, 2, 3, 3], 0, "粉感明显，不太推荐", "避坑"),
            ]
        )
        for code, name, price, spec, scores, votes, verdict, stamp in preset_specs:
            items.append({
                "code": code,
                "name": name,
                "price": price,
                "spec": spec,
                "scores": scores,
                "votes": votes,
                "verdict": verdict,
                "stamp": stamp,
                "beat_idx": None,
            })

    return {
        "project_id": bundle["project"]["id"],
        "title": title,
        "category": "coffee" if is_coffee else "food",
        "axes": axes,
        "items": items,
        "updated_at": "",
        "is_draft": True,
    }


def get_project_sku_sheet(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """Load `output/<project_id>/sku_sheet.json` or generate a smart initial draft."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目不存在: {project_id}")
    raw = _read_json_safe(_sku_file(proj_dir), None)
    if isinstance(raw, dict) and isinstance(raw.get("items"), list):
        out = dict(raw)
        out["is_draft"] = False
    else:
        bundle = bundle_loader(base, project_id)
        out = _bootstrap_sku_items_from_bundle(bundle)

    card_png = proj_dir / "sku_summary_card.png"
    out["summary_card_rel"] = rel_to_root(card_png, base) if card_png.is_file() else None
    return out


def save_project_sku_sheet(
    root: Optional[Path | str],
    project_id: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    """Persist structured SKU tasting sheet to `output/<project_id>/sku_sheet.json`."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目不存在: {project_id}")

    axes = [str(x).strip() for x in (payload.get("axes") or DEFAULT_COFFEE_AXES) if str(x).strip()][:5]
    while len(axes) < 5:
        axes.append(f"维度{len(axes) + 1}")

    norm_items: List[Dict[str, Any]] = []
    for idx, raw in enumerate(payload.get("items") or []):
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or "").strip()
        if not name:
            continue
        raw_scores = raw.get("scores") if isinstance(raw.get("scores"), list) else [4, 4, 4, 4, 4]
        scores = []
        for s_i in range(5):
            try:
                v = float(raw_scores[s_i]) if s_i < len(raw_scores) else 4.0
            except (TypeError, ValueError):
                v = 4.0
            scores.append(round(max(1.0, min(5.0, v)), 1))
        try:
            votes = max(0, int(raw.get("votes") or 0))
        except (TypeError, ValueError):
            votes = 0
        b_idx = raw.get("beat_idx")
        if b_idx in ("", None):
            b_idx_val = None
        else:
            try:
                b_idx_val = max(0, int(b_idx))
            except (TypeError, ValueError):
                b_idx_val = None

        norm_items.append({
            "code": str(raw.get("code") or f"{idx + 1}号").strip(),
            "name": name,
            "price": str(raw.get("price") or "").strip(),
            "spec": str(raw.get("spec") or "").strip(),
            "scores": scores,
            "votes": votes,
            "verdict": str(raw.get("verdict") or "").strip(),
            "stamp": str(raw.get("stamp") or "推荐").strip(),
            "beat_idx": b_idx_val,
        })

    doc = {
        "project_id": project_id,
        "title": str(payload.get("title") or project_id).strip(),
        "category": str(payload.get("category") or "coffee").strip(),
        "axes": axes,
        "items": norm_items,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    _sku_file(proj_dir).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    card_png = proj_dir / "sku_summary_card.png"
    doc["summary_card_rel"] = rel_to_root(card_png, base) if card_png.is_file() else None
    doc["is_draft"] = False
    return doc


def sync_sku_sheet_to_effects(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """Push SKU table data directly into `script['beats'][i]['effects']` (single source of truth)."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    sheet = get_project_sku_sheet(base, project_id, bundle_loader)
    items = sheet.get("items") or []
    if not items:
        raise ValueError("SKU 表格为空，请先添加至少 1 款测评产品")

    bundle = bundle_loader(base, project_id)
    script_rel = bundle["project"].get("script_rel")
    script_path = safe_resolve(script_rel, base) if script_rel else (proj_dir / f"{project_id}_script.json")
    script = _read_json_safe(script_path, None) or dict(bundle.get("script") or {})
    beats = list(script.get("beats") or [])
    if not beats:
        raise ValueError("当前项目尚未生成分镜剧本，无法同步动效")

    axes = sheet.get("axes") or DEFAULT_COFFEE_AXES
    is_coffee = sheet.get("category") == "coffee"
    used_beats = set()
    synced_count = 0
    updated_indices: List[int] = []

    def _pick_beat_for_sku(sku: Dict[str, Any], sku_idx: int) -> int:
        explicit = sku.get("beat_idx")
        if isinstance(explicit, int) and 0 <= explicit < len(beats):
            return explicit
        # Search beat note / chapter / effects for SKU name or code
        needles = [sku["name"][:4], sku["code"], sku["spec"][:3]]
        needles = [n for n in needles if n and len(n) >= 2]
        for bi, bt in enumerate(beats):
            if bi in used_beats or bt.get("disabled"):
                continue
            hay = f"{bt.get('chapter', '')} {bt.get('note', '')}"
            if any(nd in hay for nd in needles):
                return bi
        # Evenly spread across body beats
        span = max(1, len(beats) - 2)
        pos = min(len(beats) - 1, max(1, int(round((sku_idx + 1) / (len(items) + 1) * span))))
        while pos in used_beats and pos + 1 < len(beats):
            pos += 1
        return pos

    for si, sku in enumerate(items):
        bi = _pick_beat_for_sku(sku, si)
        used_beats.add(bi)
        existing_effs = [
            ef for ef in (beats[bi].get("effects") or [])
            if isinstance(ef, dict) and not ef.get("_sku_synced")
        ]

        new_effs: List[Dict[str, Any]] = []
        if is_coffee and sku.get("spec"):
            new_effs.append({
                "type": "roastMeter",
                "title": f"{sku['code']} · {sku['name']}",
                "level": _infer_roast_level(sku["spec"]),
                "levelLabel": sku["spec"],
                "note": sku.get("price") or "实测定位",
                "icon": "coffee_beans_trio",
                "_sku_synced": True,
            })

        # Flavor / sensory radar tags from top 3 highest-scoring axes
        paired_axes = sorted(zip(axes, sku.get("scores") or [4, 4, 4, 4, 4]), key=lambda x: x[1], reverse=True)
        top_tags = [f"{ax} {sc:g}分" for ax, sc in paired_axes[:3]]
        new_effs.append({
            "type": "flavorRadar",
            "title": f"{sku['code']} · {sku['name']}",
            "subtitle": sku.get("price") or sku.get("spec") or "五维实测打分",
            "tags": top_tags,
            "scores": sku.get("scores") or [4, 4, 4, 4, 4],
            "axes": axes,
            "icon": "citrus_berry" if is_coffee else "food_sparkle",
            "_sku_synced": True,
        })

        verdict_sub = f"{sku['votes']}票" if sku.get("votes", 0) > 0 else (sku.get("price") or "实测")
        new_effs.append({
            "type": "tastingVerdict",
            "title": f"{sku['code']} · {sku['name']}",
            "summary": sku.get("verdict") or "实测表现稳定",
            "audience": sku.get("spec") or "推荐参考",
            "stamp": sku.get("stamp") or "推荐",
            "stampSub": verdict_sub,
            "icon": "iced_americano" if is_coffee else "trophy_crown",
            "_sku_synced": True,
        })

        beats[bi] = {**beats[bi], "effects": [*existing_effs, *new_effs]}
        synced_count += len(new_effs)
        updated_indices.append(bi)

    script["beats"] = beats
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "updated_beats": updated_indices,
        "synced_effects": synced_count,
        "bundle": bundle_loader(base, project_id),
    }


def save_sku_summary_png(
    root: Optional[Path | str],
    project_id: str,
    png_b64: str,
) -> Dict[str, Any]:
    """Save exported 1080x1440 Xiaohongshu SKU summary scorecard PNG."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目不存在: {project_id}")
    raw = png_b64.split(",", 1)[1] if "," in str(png_b64 or "") else str(png_b64 or "")
    if not raw:
        raise ValueError("缺少图片数据")
    out_png = proj_dir / "sku_summary_card.png"
    out_png.write_bytes(base64.b64decode(raw))
    return {"ok": True, "summary_card_rel": rel_to_root(out_png, base)}


def sync_sku_sheet_to_publish_copy(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """Inject factual SKU ranking & verdicts into the project's multi-platform publish copy."""
    base = get_workspace_root(root)
    sheet = get_project_sku_sheet(base, project_id, bundle_loader)
    items = sheet.get("items") or []
    if not items:
        raise ValueError("SKU 表格为空")
    bundle = bundle_loader(base, project_id)
    rel_path = bundle["project"].get("final_mp4_rel") or bundle["project"].get("base_mp4_rel")
    if not rel_path:
        raise FileNotFoundError("当前项目尚无成片，请先生成成片后再同步至三平台文案")

    ranked = sorted(items, key=lambda x: (int(x.get("votes") or 0), sum(x.get("scores") or [])), reverse=True)
    lines = []
    for idx, it in enumerate(ranked, 1):
        vote_s = f"（{it['votes']}票）" if int(it.get("votes") or 0) > 0 else ""
        price_s = f" {it['price']}" if it.get("price") else ""
        lines.append(f"{idx}. {it['name']}{price_s}{vote_s}｜{it.get('stamp', '推荐')}：{it.get('verdict', '')}")
    block = "\n".join(lines)

    cur_copy = get_publish_copy_for_deliverable(
        {"rel_path": rel_path, "title": bundle["story"]["title"], "category": "koubo", "project_dir": project_id},
        base,
    )
    platforms_patch = {}
    for pk in ("douyin", "xiaohongshu", "shipinhao"):
        pd = dict(cur_copy.get(pk) or {})
        base_desc = str(pd.get("desc") or "").split("\n【本期实测榜单】")[0].strip()
        if pk == "xiaohongshu":
            new_desc = f"{base_desc}\n\n【本期实测榜单】\n{block}"
        else:
            top1 = ranked[0]
            short_line = f"冠军：{top1['name']}（{top1.get('stamp', '推荐')} · {top1.get('verdict', '')}）"
            new_desc = f"{base_desc}\n{short_line}" if base_desc else short_line
        platforms_patch[pk] = {
            "title": str(pd.get("title") or ""),
            "desc": new_desc[:290] if pk == "douyin" else new_desc[:980],
            "tags": list(pd.get("tags") or []),
        }
    saved = save_deliverable_publish_copy(base, rel_path, platforms=platforms_patch)
    return {"ok": True, "rel_path": rel_path, "publish_copy": saved}
