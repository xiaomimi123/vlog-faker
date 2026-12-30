"""Effect asset registry, Motion Engine v2 catalog, and color/beauty/subtitle preset catalog."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .workspace_paths import _read_json_safe, get_workspace_root, rel_to_root, safe_resolve

DEFAULT_SFX: List[Dict[str, Any]] = [
    {"file": "whoosh_soft.wav", "label": "开场 / 转场扫风", "volume": 0.36, "enabled": True},
    {"file": "shutter_click.wav", "label": "章节打卡快门", "volume": 0.24, "enabled": True},
    {"file": "pop_bubble.wav", "label": "道具 / 轻气泡弹出", "volume": 0.25, "enabled": True},
    {"file": "ding_sparkle.wav", "label": "高光闪烁提示音", "volume": 0.25, "enabled": True},
    {"file": "scribble_marker.wav", "label": "手绘马克笔勾画", "volume": 0.26, "enabled": True},
    {"file": "coin_chime.wav", "label": "数字 / 价格清脆响", "volume": 0.26, "enabled": True},
    {"file": "comic_boing.wav", "label": "震惊 / 趣味弹跳音", "volume": 0.24, "enabled": True},
    {"file": "stamp_thump.wav", "label": "金句重音砸落", "volume": 0.24, "enabled": True},
    {"file": "swoosh_reveal.wav", "label": "VS 对比揭晓音效", "volume": 0.28, "enabled": True},
    {"file": "whoosh_card.wav", "label": "卡片飞入轻风", "volume": 0.22, "enabled": True},
    {"file": "coffee_pour.wav", "label": "咖啡手冲注水声", "volume": 0.24, "enabled": True},
    {"file": "roast_tick.wav", "label": "烘焙度/行程轴拨盘", "volume": 0.24, "enabled": True},
]

EFFECT_ASSET_GROUPS: List[Tuple[str, str]] = [
    ("coffee_vlog", "咖啡与Vlog组件"),
    ("cards", "卡片与包装"),
    ("illustrations", "32类动态插画"),
    ("subtitles", "动态字幕"),
    ("spotlight", "人物特写"),
    ("outro", "片尾定版"),
    ("concert", "演出/主题"),
    ("color_beauty", "调色与美颜"),
]
_EFFECT_GROUP_LABELS: Dict[str, str] = dict(EFFECT_ASSET_GROUPS)


def _infer_asset_group(item: Dict[str, Any]) -> str:
    explicit = str(item.get("group") or "").strip()
    if explicit in _EFFECT_GROUP_LABELS:
        return explicit
    cat = str(item.get("category") or "").lower()
    if "illustration" in cat:
        return "illustrations"
    if "coffee-review" in cat or "daily-vlog" in cat:
        return "coffee_vlog"
    if "subtitle" in cat:
        return "subtitles"
    if "big-head" in cat or "spotlight" in cat or "highlight" in cat or "opening-focus" in cat:
        return "spotlight"
    if "outro" in cat:
        return "outro"
    if "concert" in cat:
        return "concert"
    if "color" in cat or "beauty" in cat:
        return "color_beauty"
    return "cards"


def _resolve_asset_rel(base: Path, raw_path: Any) -> Optional[str]:
    txt = str(raw_path or "").strip()
    if not txt:
        return None
    try:
        p = safe_resolve(txt, base)
        if p.is_file():
            return rel_to_root(p, base)
    except (PermissionError, ValueError, OSError):
        return None
    return None


def list_effect_assets(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Load reusable motion/effect assets from library/motion_templates/registry.json."""
    base = get_workspace_root(root)
    reg_path = base / "library" / "motion_templates" / "registry.json"
    reg = _read_json_safe(reg_path, {"version": "2.0", "templates": []}) or {}
    raw_items = reg.get("templates") if isinstance(reg.get("templates"), list) else []

    assets: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {gid: 0 for gid, _ in EFFECT_ASSET_GROUPS}
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        aid = str(raw.get("id") or "").strip()
        if not aid:
            continue
        grp = _infer_asset_group(raw)
        counts[grp] = counts.get(grp, 0) + 1
        sample_rel = _resolve_asset_rel(base, raw.get("verified_sample"))
        sheet_rel = _resolve_asset_rel(base, raw.get("verified_sheet"))
        compare_rel = _resolve_asset_rel(base, raw.get("compare_video"))
        illu_rel = _resolve_asset_rel(base, raw.get("illustrations_sheet"))
        ref_raw = raw.get("reference_code")
        ref_codes = [
            str(x).strip()
            for x in (ref_raw if isinstance(ref_raw, list) else ([ref_raw] if ref_raw else []))
            if str(x).strip()
        ]
        tags = [str(t).strip() for t in (raw.get("tags") or []) if str(t).strip()]
        rules = [str(r).strip() for r in (raw.get("rules") or []) if str(r).strip()]
        assets.append({
            "id": aid,
            "code": str(raw.get("code") or aid),
            "name": str(raw.get("name") or aid),
            "group": grp,
            "group_label": _EFFECT_GROUP_LABELS.get(grp, "卡片与包装"),
            "category": str(raw.get("category") or ""),
            "status": str(raw.get("status") or "candidate"),
            "approved_at": str(raw.get("approved_at") or ""),
            "tags": tags,
            "summary": str(raw.get("summary") or ""),
            "rules": rules,
            "specs": raw.get("specs") if isinstance(raw.get("specs"), dict) else {},
            "engine_type": str(raw.get("engine_type") or ""),
            "default_props": raw.get("default_props") if isinstance(raw.get("default_props"), dict) else {},
            "reference_codes": ref_codes,
            "sample_rel": sample_rel,
            "sheet_rel": sheet_rel,
            "compare_rel": compare_rel,
            "illustrations_rel": illu_rel,
            "verified_sample": str(raw.get("verified_sample") or ""),
            "verified_sheet": str(raw.get("verified_sheet") or ""),
            "compare_video": str(raw.get("compare_video") or ""),
            "has_sample": bool(sample_rel),
            "has_sheet": bool(sheet_rel),
        })

    groups = [{"id": gid, "label": lbl, "count": counts.get(gid, 0)} for gid, lbl in EFFECT_ASSET_GROUPS]
    return {
        "version": str(reg.get("version") or "2.0"),
        "updated_at": str(reg.get("updated_at") or ""),
        "total": len(assets),
        "groups": groups,
        "assets": assets,
    }


def save_effect_asset(root: Optional[Path | str], payload: Dict[str, Any]) -> Dict[str, Any]:
    """Create or update an effect asset in library/motion_templates/registry.json."""
    base = get_workspace_root(root)
    reg_dir = base / "library" / "motion_templates"
    reg_dir.mkdir(parents=True, exist_ok=True)
    reg_path = reg_dir / "registry.json"
    reg = _read_json_safe(reg_path, {"version": "2.0", "updated_at": "", "templates": []}) or {}
    templates: List[Dict[str, Any]] = list(reg.get("templates") or [])

    name = str(payload.get("name") or "").strip()
    raw_id = str(payload.get("id") or "").strip()
    existing = next((t for t in templates if isinstance(t, dict) and t.get("id") == raw_id), None) if raw_id else None
    if not existing and not name:
        raise ValueError("资产名称不能为空")

    aid = raw_id
    if not aid:
        slug_base = re.sub(r"[^a-zA-Z0-9_]+", "_", str(payload.get("code") or name).strip()).strip("_").lower()
        aid = slug_base or f"asset_{uuid.uuid4().hex[:6]}"
        if any(t.get("id") == aid for t in templates if isinstance(t, dict)):
            aid = f"{aid}_{uuid.uuid4().hex[:4]}"

    status_val = str(payload.get("status") or (existing.get("status") if existing else "candidate")).strip()
    if status_val not in ("approved", "candidate"):
        status_val = "candidate"

    grp_val = str(payload.get("group") or (existing.get("group") if existing else "cards")).strip()
    if grp_val not in _EFFECT_GROUP_LABELS:
        grp_val = "cards"

    def _norm_list(val: Any) -> List[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str):
            return [x.strip() for x in re.split(r"[,，\n]+", val) if x.strip()]
        return []

    today = datetime.now().strftime("%Y-%m-%d")
    if existing:
        if "name" in payload and name:
            existing["name"] = name
        if "code" in payload and str(payload["code"]).strip():
            existing["code"] = str(payload["code"]).strip()
        if "group" in payload:
            existing["group"] = grp_val
        if "category" in payload:
            existing["category"] = str(payload["category"]).strip()
        if "status" in payload:
            existing["status"] = status_val
            if status_val == "approved" and not existing.get("approved_at"):
                existing["approved_at"] = today
        if "summary" in payload:
            existing["summary"] = str(payload["summary"]).strip()
        if "tags" in payload:
            existing["tags"] = _norm_list(payload["tags"])
        if "rules" in payload:
            existing["rules"] = _norm_list(payload["rules"])
        for fld in ("verified_sample", "verified_sheet", "compare_video", "reference_code"):
            if fld in payload:
                val = payload[fld]
                if isinstance(val, list):
                    existing[fld] = [str(x).strip() for x in val if str(x).strip()]
                else:
                    existing[fld] = str(val or "").strip()
    else:
        entry: Dict[str, Any] = {
            "id": aid,
            "code": str(payload.get("code") or aid).strip(),
            "name": name,
            "group": grp_val,
            "category": str(payload.get("category") or f"custom / {grp_val}").strip(),
            "status": status_val,
            "approved_at": str(payload.get("approved_at") or today),
            "tags": _norm_list(payload.get("tags")),
            "summary": str(payload.get("summary") or "").strip(),
            "rules": _norm_list(payload.get("rules")),
            "specs": payload.get("specs") if isinstance(payload.get("specs"), dict) else {},
            "reference_code": str(payload.get("reference_code") or "").strip(),
            "verified_sample": str(payload.get("verified_sample") or "").strip(),
            "verified_sheet": str(payload.get("verified_sheet") or "").strip(),
        }
        if str(payload.get("compare_video") or "").strip():
            entry["compare_video"] = str(payload.get("compare_video")).strip()
        templates.insert(0, entry)

    reg["version"] = str(reg.get("version") or "2.0")
    reg["updated_at"] = today
    reg["templates"] = templates
    reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    return list_effect_assets(base)


def get_motion_catalog(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Return structured Motion Engine v2 catalog (themes, 17 components, 32 illustrations, 12 SFX)."""
    base = get_workspace_root(root)
    showcase = base / "output" / "motion_v2_showcase"

    def _opt(name: str) -> Optional[str]:
        p = showcase / name
        return rel_to_root(p, base) if p.is_file() else None

    cv_sample = _opt("coffee_vlog_showcase_720p.mp4")
    me_sample = _opt("motion_v2_showcase_720p.mp4")

    themes = [
        {"id": "luxe_glass", "name": "Apple 液态玻璃（推荐）", "accent": "#F6C87A"},
        {"id": "editorial_receipt", "name": "精品手账小票", "accent": "#C85A17"},
        {"id": "p2_fluid", "name": "活力综艺弹跳", "accent": "#FF2E5B"},
        {"id": "p1_handdrawn", "name": "手绘纸感花字", "accent": "#D97706"},
        {"id": "p4_cinematic", "name": "35mm 电影纪实", "accent": "#E2C285"},
        {"id": "p3_glass3d", "name": "冷调科技玻璃", "accent": "#38BDF8"},
        {"id": "v1_minimal", "name": "经典编辑风", "accent": "#F59E0B"},
    ]

    components = [
        {"type": "bh1Viewfinder", "code": "BH1", "name": "人物大头聚焦", "group": "spotlight", "scene": "people", "scene_label": "人物高光", "when_to_use": "人物搞笑、惊呼或金句瞬间，自动框脸放大强调表情", "default_dur": 2.4, "desc": "AF 取景框锁定人脸 + 柔暗聚焦 + 高光反应标签", "preview_rel": _opt("qa_luxe_bh1.jpg"), "sample_rel": None, "default_props": {"cx": 540, "cy": 780, "bw": 460, "bh": 560, "tag": "高光名场面", "sub": "", "recLabel": "AF · LOCK"}},
        {"type": "reactionIsland", "code": "Island", "name": "灵动岛吐槽条", "group": "cards", "scene": "people", "scene_label": "人物高光", "when_to_use": "说出一句槽点、赞叹或内心 OS 时弹出", "default_dur": 2.8, "desc": "液态玻璃灵动岛7柱波形 / 暖纸手绘红圈便签", "preview_rel": _opt("qa_luxe_island.jpg"), "sample_rel": None, "default_props": {"kicker": "LIVE REACTION", "text": "高能名场面", "sub": ""}},
        {"type": "statCounter", "code": "Stat", "name": "数据数字卡", "group": "cards", "scene": "data", "scene_label": "数据/结论", "when_to_use": "提到几款、多少钱、几分钟等关键数字时弹出", "default_dur": 3.2, "desc": "滚动大号数字 + 说明小字，醒目不遮挡人脸", "preview_rel": _opt("qa_luxe_stat.jpg"), "sample_rel": me_sample, "default_props": {"value": 4, "prefix": "", "suffix": "款", "label": "第一锅实测", "sublabel": "实测记录", "metaLeft": "LIVE LOG"}},
        {"type": "itemTag", "code": "Tag", "name": "右侧浮标标签", "group": "cards", "scene": "tag", "scene_label": "对比/标签", "when_to_use": "介绍某样菜品、商品或步骤时轻巧标注", "default_dur": 3.4, "desc": "精简浮标贴在右侧，不挡主角和字幕", "preview_rel": _opt("qa_luxe_item.jpg"), "sample_rel": me_sample, "default_props": {"title": "画面亮点", "sub": "现场细节", "icon": "idea_bulb"}},
        {"type": "vsCompare", "code": "VS", "name": "双卡对比 PK", "group": "cards", "scene": "tag", "scene_label": "对比/标签", "when_to_use": "对比两款产品、价格或口感高下时弹出", "default_dur": 3.4, "desc": "左右双卡并排对比，突出胜出一侧", "preview_rel": _opt("qa_luxe_vs.jpg"), "sample_rel": me_sample, "default_props": {"leftTitle": "普通款", "leftValue": "表现一般", "rightTitle": "推荐款", "rightValue": "更胜一筹", "badge": "VS"}},
        {"type": "tastingVerdict", "code": "Verdict", "name": "结论盖章卡", "group": "coffee_vlog", "scene": "data", "scene_label": "数据/结论", "when_to_use": "某款评测收尾下结论、给出推荐印章时使用", "default_dur": 3.4, "desc": "文字结论 + 适合人群 + 闭眼入圆章", "preview_rel": _opt("qa_luxe_verdict.jpg"), "sample_rel": cv_sample, "default_props": {"title": "实测结论", "summary": "口感惊喜，推荐入手", "audience": "适合大多数人口味", "stamp": "闭眼入", "stampSub": "TOP 1"}},
        {"type": "vlogTimelineStrip", "code": "Route", "name": "进度行程轴", "group": "coffee_vlog", "scene": "flow", "scene_label": "节奏/片头尾", "when_to_use": "多段流程切换时交代当前走到哪一步", "default_dur": 3.4, "desc": "横向节点进度条，清晰展示全片脉络", "preview_rel": _opt("qa_luxe_route.jpg"), "sample_rel": cv_sample, "default_props": {"kicker": "TODAY ROUTE", "activeIdx": 1}},
        {"type": "keywordHighlight", "code": "Pop", "name": "大字金句砸落", "group": "cards", "scene": "people", "scene_label": "人物高光", "when_to_use": "一两个字的爆笑/震惊反应强力强调", "default_dur": 2.4, "desc": "强调大字 + 圈选动效，瞬间抓住注意力", "preview_rel": _opt("qa_kw.jpg"), "sample_rel": me_sample, "default_props": {"text": "直接封神", "sub": ""}},
        {"type": "doodleCallout", "code": "Doodle", "name": "插画气泡吐槽", "group": "cards", "scene": "people", "scene_label": "人物高光", "when_to_use": "搭配可爱/搞怪小插画的轻松点评", "default_dur": 3.0, "desc": "动态矢量小插画 + 弹性气泡文案", "preview_rel": _opt("qa_doodle.jpg"), "sample_rel": me_sample, "default_props": {"icon": "coffee_steam", "text": "这也太香了", "sub": "", "align": "left"}},
        {"type": "intro", "code": "Intro", "name": "透明开场标题", "group": "cards", "scene": "flow", "scene_label": "节奏/片头尾", "when_to_use": "视频前 3 秒交代主题与悬念钩子", "default_dur": 3.6, "desc": "透明叠在实拍画面上，不遮挡人物主体", "preview_rel": _opt("qa_luxe_intro.jpg"), "sample_rel": me_sample, "default_props": {"badge": "DAILY VLOG", "title": "开场标题", "subtitle": "真实记录"}},
        {"type": "outro", "code": "Outro", "name": "收尾引导片尾", "group": "outro", "scene": "flow", "scene_label": "节奏/片头尾", "when_to_use": "视频最后 5 秒自然收尾告别", "default_dur": 5.0, "desc": "底部柔暗浮层 + 收尾文案", "preview_rel": _opt("qa_luxe_outro.jpg"), "sample_rel": me_sample, "default_props": {"text": "今日记录完成 · 下期见", "subText": "感谢观看 · 真实记录"}},
        {"type": "chapterBanner", "code": "Chapter", "name": "章节大标题", "group": "cards", "scene": "flow", "scene_label": "节奏/片头尾", "when_to_use": "进入新一大幕/新地点时过渡提醒", "default_dur": 3.2, "desc": "大号编号 + 章节标题", "preview_rel": _opt("motion_v2_themes_board.jpg"), "sample_rel": me_sample, "default_props": {"num": "01", "title": "新章节开始", "sub": "", "icon": "camera_frame"}},
        {"type": "checkin", "code": "Checkin", "name": "地点打卡标", "group": "cards", "scene": "flow", "scene_label": "节奏/片头尾", "when_to_use": "探店、出行切换新场景时左上角标注", "default_dur": 3.5, "desc": "轻量时间地点雷达小标", "preview_rel": _opt("qa_luxe_item.jpg"), "sample_rel": me_sample, "default_props": {"mainText": "章节打卡", "subText": "现场实拍"}},
        {"type": "sticker", "code": "Sticker", "name": "趣味贴纸花字", "group": "cards", "scene": "people", "scene_label": "人物高光", "when_to_use": "轻松小吐槽或可爱感叹短句", "default_dur": 3.0, "desc": "弹性跳出的轻量短句花字", "preview_rel": _opt("qa_luxe_island.jpg"), "sample_rel": me_sample, "default_props": {"text": "居然这么香", "align": "left"}},
        {"type": "roastMeter", "code": "Roast", "name": "烘焙度指针尺", "group": "coffee_vlog", "scene": "coffee", "scene_label": "咖啡专用", "when_to_use": "介绍咖啡豆浅烘/中烘/深烘定位", "default_dur": 3.4, "desc": "极浅到深烘渐变标尺 + 咖啡豆弹簧滑针", "preview_rel": _opt("qa_cv_roast.jpg"), "sample_rel": cv_sample, "default_props": {"title": "烘焙度实测定位", "level": 2.0, "levelLabel": "浅中烘 · 花果香", "note": "酸质明亮 · 几乎无焦苦", "icon": "coffee_beans_trio"}},
        {"type": "flavorRadar", "code": "Radar", "name": "五维风味雷达", "group": "coffee_vlog", "scene": "coffee", "scene_label": "咖啡专用", "when_to_use": "拆解酸度/香气/甜感/醇厚/苦度五维口感", "default_dur": 3.6, "desc": "五维风味雷达图 + 风味胶囊", "preview_rel": _opt("qa_cv_radar.jpg"), "sample_rel": cv_sample, "default_props": {"title": "埃塞 · 水洗浅烘", "subtitle": "感官维度拆解", "tags": ["柑橘果酸", "白花香", "清甜"], "icon": "citrus_berry"}},
        {"type": "brewRecipeCard", "code": "Brew", "name": "手冲参数卡", "group": "coffee_vlog", "scene": "coffee", "scene_label": "咖啡专用", "when_to_use": "展示粉量/水温/粉水比/时间冲煮配方", "default_dur": 3.5, "desc": "V60 黄金参数四格卡片依次弹出", "preview_rel": _opt("qa_cv_brew.jpg"), "sample_rel": cv_sample, "default_props": {"title": "手冲黄金参数", "method": "V60 滴滤", "params": [{"k": "粉量", "v": "15g"}, {"k": "水温", "v": "92°C"}, {"k": "粉水比", "v": "1:15"}, {"k": "时长", "v": "2:10"}], "icon": "pour_over_v60"}},
    ]

    illustrations = [
        {"id": "pour_over_v60", "label": "V60 手冲萃取", "group": "coffee"},
        {"id": "coffee_beans_trio", "label": "深中浅烘焙豆", "group": "coffee"},
        {"id": "espresso_crema", "label": "意式油脂萃取", "group": "coffee"},
        {"id": "freeze_dried_jar", "label": "冻干咖啡瓶", "group": "coffee"},
        {"id": "iced_americano", "label": "分层冰美式", "group": "coffee"},
        {"id": "citrus_berry", "label": "柑橘莓果酸", "group": "coffee"},
        {"id": "nutty_chocolate", "label": "坚果黑巧韵", "group": "coffee"},
        {"id": "blind_cup_mystery", "label": "神秘盲测杯", "group": "coffee"},
        {"id": "latte_art_heart", "label": "爱心拉花杯", "group": "coffee"},
        {"id": "coffee_grinder", "label": "手摇磨豆机", "group": "coffee"},
        {"id": "concert_glowstick", "label": "演唱会荧光棒", "group": "vlog"},
        {"id": "vlog_day_clock", "label": "一日时间钟", "group": "vlog"},
        {"id": "store_awning", "label": "探店小门头", "group": "vlog"},
        {"id": "unbox_gift", "label": "惊喜拆箱礼", "group": "vlog"},
        {"id": "shopping_bag", "label": "买单手提袋", "group": "vlog"},
        {"id": "mood_sun_cloud", "label": "晴云好心情", "group": "vlog"},
        {"id": "coffee_steam", "label": "热气咖啡杯", "group": "general"},
        {"id": "food_sparkle", "label": "美味冒烟碗", "group": "general"},
        {"id": "money_pop", "label": "金币/省钱", "group": "general"},
        {"id": "car_ride", "label": "出行座驾", "group": "general"},
        {"id": "shock_bolt", "label": "震惊闪电", "group": "general"},
        {"id": "question_pop", "label": "灵魂问号", "group": "general"},
        {"id": "laugh_burst", "label": "爆笑喷射", "group": "general"},
        {"id": "fire_hype", "label": "燃爆火焰", "group": "general"},
        {"id": "heart_bloom", "label": "心动爆裂", "group": "general"},
        {"id": "sweat_awkward", "label": "尴尬冒汗", "group": "general"},
        {"id": "idea_bulb", "label": "灵感灯泡", "group": "general"},
        {"id": "location_radar", "label": "打卡雷达标", "group": "general"},
        {"id": "camera_frame", "label": "电影取景框", "group": "general"},
        {"id": "trophy_crown", "label": "冠军皇冠", "group": "general"},
        {"id": "warning_tape", "label": "避坑警示", "group": "general"},
        {"id": "thumbs_up", "label": "真香点赞", "group": "general"},
    ]

    return {
        "themes": themes,
        "components": components,
        "illustrations": illustrations,
        "sheets": {
            "coffee_vlog_16": _opt("coffee_vlog_illustrations_16.jpg"),
            "general_16": _opt("motion_v2_illustrations_sheet.jpg"),
            "themes_board": _opt("motion_v2_themes_board.jpg"),
            "components_board": _opt("coffee_vlog_components_board.jpg"),
        },
        "sfx": DEFAULT_SFX,
    }


def _parse_inline_effect_cues(raw_text: str) -> List[Dict[str, Any]]:
    """Parse structured bracket cues like [roastMeter:浅中烘] or [doodleCallout:pour_over_v60:手冲细节]."""
    txt = str(raw_text or "").strip()
    if not txt:
        return []
    effects: List[Dict[str, Any]] = []
    for m in re.finditer(r"\[([A-Za-z][A-Za-z0-9_]*)\s*:\s*([^\]]+)\]", txt):
        etype = m.group(1).strip()
        arg_str = m.group(2).strip()
        parts = [p.strip() for p in arg_str.split(":")]
        if etype == "roastMeter":
            lbl = parts[0]
            lvl = (
                1.8 if "浅" in lbl and "中" not in lbl
                else (2.1 if "浅中" in lbl else (4.6 if "深" in lbl and "中" not in lbl else (3.9 if "中深" in lbl else 3.0)))
            )
            effects.append({
                "type": "roastMeter",
                "level": lvl,
                "levelLabel": lbl,
                "title": parts[1] if len(parts) > 1 else "烘焙度实测定位",
                "icon": "coffee_beans_trio",
            })
        elif etype == "flavorRadar":
            tags = [t.strip() for t in re.split(r"[,，/、]", parts[0]) if t.strip()][:3]
            effects.append({
                "type": "flavorRadar",
                "title": parts[1] if len(parts) > 1 else "实测风味轮廓",
                "subtitle": "感官维度拆解",
                "tags": tags or ["果酸", "花香"],
                "icon": "citrus_berry",
            })
        elif etype == "brewRecipeCard":
            raw_p = [t.strip() for t in re.split(r"[,，/、]", parts[0]) if t.strip()]
            labels = ["粉量", "水温", "粉水比", "时长"]
            params = [{"k": labels[i], "v": raw_p[i]} for i in range(min(4, len(raw_p)))]
            effects.append({
                "type": "brewRecipeCard",
                "title": parts[1] if len(parts) > 1 else "手冲参数记录",
                "method": "V60 滴滤",
                "params": params,
                "icon": "pour_over_v60",
            })
        elif etype == "tastingVerdict":
            sub_p = [p.strip() for p in parts[0].split("|")]
            effects.append({
                "type": "tastingVerdict",
                "title": "盲测杯结论",
                "summary": sub_p[0],
                "stamp": sub_p[1] if len(sub_p) > 1 else "实测",
                "stampSub": "推荐",
                "icon": "iced_americano",
            })
        elif etype == "doodleCallout":
            icon = parts[0] if len(parts) > 1 else "idea_bulb"
            text = parts[1] if len(parts) > 1 else parts[0]
            effects.append({"type": "doodleCallout", "icon": icon, "text": text, "align": "left"})
        elif etype == "statCounter":
            num_raw = parts[0]
            m_n = re.search(r"(\d+(?:\.\d+)?)", num_raw)
            val = float(m_n.group(1)) if m_n else 0
            prefix = "¥" if ("¥" in num_raw or "￥" in num_raw) else ""
            effects.append({
                "type": "statCounter",
                "value": val,
                "prefix": prefix,
                "label": parts[1] if len(parts) > 1 else "核心数据",
                "icon": "money_pop" if prefix else "fire_hype",
            })
        elif etype == "keywordHighlight":
            effects.append({"type": "keywordHighlight", "text": parts[0], "sub": parts[1] if len(parts) > 1 else ""})
        elif etype == "vsCompare":
            ab = [p.strip() for p in parts[0].split("|")]
            effects.append({
                "type": "vsCompare",
                "leftTitle": "对比 A",
                "leftValue": ab[0] if len(ab) > 0 else "",
                "rightTitle": "对比 B",
                "rightValue": ab[1] if len(ab) > 1 else "",
                "badge": "VS",
            })
        elif etype == "vlogTimelineStrip":
            effects.append({
                "type": "vlogTimelineStrip",
                "kicker": "TODAY ROUTE",
                "activeIdx": int(parts[0]) if parts[0].isdigit() else 1,
            })
        elif etype in ("itemTag", "sticker", "checkin", "chapterBanner", "bh1Viewfinder", "reactionIsland"):
            effects.append({"type": etype, "title": parts[0], "text": parts[0], "tag": parts[0], "sub": parts[1] if len(parts) > 1 else ""})
    return effects


def get_motion_presets(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Return available motion overlay suites, color profiles, beauty presets, and real lab previews."""
    base = get_workspace_root(root)
    motion_lab = base / "output" / "2026-11-27_motion_lab"
    spotlight_lab = base / "output" / "2026-11-30_spotlight_lab"

    def _opt_rel(p: Path) -> Optional[str]:
        return rel_to_root(p, base) if p.is_file() else None

    lab_demos = []
    demo_specs = [
        ("intro", "开场透明标题卡", "board_01_intro.jpg", "compare_01_intro_4up.mp4"),
        ("checkin", "时间地点打卡标", "board_02_checkin.jpg", "compare_02_checkin_4up.mp4"),
        ("infocard", "道具 / 信息卡片", "board_03_infocard.jpg", "compare_03_infocard_4up.mp4"),
        ("callout", "高光花字与吐槽", "board_04_callout.jpg", "compare_04_callout_4up.mp4"),
        ("outro", "片尾引导浮层", "board_05_outro.jpg", "compare_05_outro_4up.mp4"),
    ]
    for key, label, img_name, mp4_name in demo_specs:
        img_rel = _opt_rel(motion_lab / img_name)
        mp4_rel = _opt_rel(motion_lab / mp4_name)
        if img_rel or mp4_rel:
            lab_demos.append({
                "key": key,
                "label": label,
                "board_rel": img_rel,
                "video_rel": mp4_rel,
            })

    lab_cmp = base / "output" / "2026-11-24_ruanzong_vlog" / "lab_compare"
    dec01_dir = base / "output" / "2026-12-01_vlog"
    spotlight_board = _opt_rel(spotlight_lab / "board_scene1_4styles.jpg")
    spotlight_video = _opt_rel(spotlight_lab / "compare_scene1_100yi_4up.mp4")
    color_board = _opt_rel(lab_cmp / "01_color_compare_board.jpg")
    subtitle_board = _opt_rel(lab_cmp / "02_subtitle_compare_board.jpg")
    vfx_board = _opt_rel(lab_cmp / "03_vfx_compare_board.jpg")
    beauty_video = _opt_rel(dec01_dir / "dec01_v3_vs_v4_compare.mp4")

    showcase_dir = base / "output" / "motion_v2_showcase"
    showcase_board = _opt_rel(showcase_dir / "motion_v2_themes_board.jpg")
    showcase_video = _opt_rel(showcase_dir / "motion_v2_showcase_720p.mp4")
    showcase_icons = _opt_rel(showcase_dir / "motion_v2_illustrations_sheet.jpg")

    presets = [
        {
            "id": "luxe_glass",
            "name": "A · Apple 液态玻璃灵动岛（推荐默认）",
            "tag": "高级极简",
            "desc": "烟熏磨砂玻璃 + 香槟金细高光棱边 + 动态斜向扫光 + 灵动岛7柱实时波形胶囊。",
            "accent": "#F6C87A",
            "bg_hint": "#101218",
        },
        {
            "id": "editorial_receipt",
            "name": "B · 精品手账小票极简风",
            "tag": "杂志质感",
            "desc": "暖奶白锯齿热敏小票 + 等宽打字机抬头 + 微条码与盖章 + 手绘红圈吐槽便签。",
            "accent": "#C85A17",
            "bg_hint": "#2A1F18",
        },
        {
            "id": "v1_minimal",
            "name": "V1 现代编辑风",
            "tag": "日常通用",
            "desc": "阻尼弹簧片头 + 雷达打卡 + 滚轮数字卡 + 16 类动态插画 + 柔和顶部进度线。",
            "accent": "#F59E0B",
            "bg_hint": "#2A2420",
        },
        {
            "id": "p1_handdrawn",
            "name": "P1 手绘纸感花字",
            "tag": "轻松生活",
            "desc": "锯齿暖纸卡 + 和纸胶带 + 荧光笔擦除 + 手绘红圈 + 实测红章，自带手账趣味感。",
            "accent": "#D97706",
            "bg_hint": "#3B2B1E",
        },
        {
            "id": "p2_fluid",
            "name": "P2 活力综艺弹跳",
            "tag": "灵动活泼",
            "desc": "反相位果冻挤压弹簧 + 3D 立体描边字 + 漫画爆炸气泡 + 速度线与彩带爆射。",
            "accent": "#FF2E5B",
            "bg_hint": "#321A14",
        },
        {
            "id": "p3_glass3d",
            "name": "P3 液态玻璃科技",
            "tag": "数码科技",
            "desc": "烟熏磨砂玻璃卡 + 顶部镜面高光 + 动态斜向扫光 + 极简 HUD 网格线，适合数码与车评。",
            "accent": "#38BDF8",
            "bg_hint": "#101A2E",
        },
        {
            "id": "p4_cinematic",
            "name": "P4 35mm 电影纪实",
            "tag": "高级质感",
            "desc": "35mm 胶片齿孔边框 + 香槟金细线 + 宋体排版与呼吸式 REC 取景框，适合纪实向。",
            "accent": "#E2C285",
            "bg_hint": "#1A1918",
        },
    ]

    subtitle_styles = [
        {
            "id": "sub1_weibei",
            "name": "SUB1 魏碑词级打字机（口播 V4 默认）",
            "tag": "测评口播",
            "desc": "WeibeiSC 粗黑钩边 + 词级零拆词均衡断行（<= 12 字），测评干货清晰利落。",
        },
        {
            "id": "s4_variety",
            "name": "S4 综艺圆体（日常 Vlog 默认）",
            "tag": "日常综艺",
            "desc": "Yuanti SC 白字暖棕粗描边，单行 <= 12 字，亲切耐看。",
        },
        {
            "id": "k6_bold_pop",
            "name": "K6 无框三层描边花字",
            "tag": "金句爆点",
            "desc": "明黄粗圆体 + 深棕外描边，情绪反差与金句瞬间更有冲击力。",
        },
        {
            "id": "s3_frosted_gold",
            "name": "S3 磨砂黑胶囊香槟金",
            "tag": "高级质感",
            "desc": "半透明磨砂暗底配香槟金重点字，适合探店、车评与干货分享。",
        },
        {
            "id": "default",
            "name": "冬青黑体极简",
            "tag": "纪实清爽",
            "desc": "Hiragino Sans GB 干净细黑描边，适合偏纪录片或沉稳口播。",
        },
    ]

    color_profiles = [
        {"id": "jy_j2_clean", "name": "J2 剪映清透原彩（口播 V4）", "swatch": "#F59E0B", "desc": "保边磨皮 + 高光防爆曲线，口播测评肤色与杯面通透不刺眼"},
        {"id": "b2_rosy_porcelain", "name": "B2 去灰冷白皮（Vlog V2）", "swatch": "#EC4899", "desc": "7600K 去黄提粉 + 阴影去灰，第一人称日常人像红润清透"},
        {"id": "c4_vivid", "name": "C4 鲜活通透（经典通用）", "swatch": "#D97706", "desc": "sat 1.22 · 户外/探店/美食通透立体，自动 HDR 防过曝"},
        {"id": "vlog_warm", "name": "Vlog 暖调基础", "swatch": "#E59866", "desc": "sat 1.12 · 温和自然的日常记录色调"},
        {"id": "appetite_pop", "name": "食欲鲜亮", "swatch": "#EA580C", "desc": "sat 1.24 · 突出菜品光泽与暖色质感"},
        {"id": "fuji_film", "name": "富士胶片微暖", "swatch": "#0D9488", "desc": "轻微胶片曲线与暗角，适合扫街氛围"},
        {"id": "black_gold", "name": "黑金夜景", "swatch": "#334155", "desc": "冷暖高反差，适合夜拍与霓虹灯光"},
        {"id": "c5_clean_beauty", "name": "C5 清透去黄", "swatch": "#60A5FA", "desc": "8200K 去室内暖黄偏色，肤色干净通透"},
    ]

    beauty_presets = [
        {
            "id": "none",
            "name": "关闭美颜（原画质感）",
            "tag": "真实肌理",
            "desc": "保留相机原生皮肤纹理与锐度，或使用已自带保边美颜的 J2 调色。",
        },
        {
            "id": "b2_rosy_porcelain",
            "name": "B2 冷白皮红润磨皮（Vlog V2 推荐）",
            "tag": "去灰冷白",
            "desc": "7600K 微冷调平衡 + 阴影压灰 + 轻度双边磨皮，自然冷白不假面。",
        },
        {
            "id": "c5_clean_beauty",
            "name": "C5 车内/室内去黄磨皮",
            "tag": "自然清透",
            "desc": "8200K 白平衡校正暖黄灯 + 保边双边磨皮，去暗沉不假面。",
        },
        {
            "id": "soft_glow",
            "name": "柔光提亮美颜",
            "tag": "人像通透",
            "desc": "温和提亮面部中间调 + 柔滑肤质，适合近景口播与车内自拍。",
        },
    ]

    spotlight_presets = [
        {
            "id": "none",
            "name": "关闭特写（常规景别）",
            "tag": "平稳叙事",
            "desc": "保持原始拍摄构图与景别，不做高光瞬时推近。",
        },
        {
            "id": "zoom_145",
            "name": "1.45× 高光锁脸推近",
            "tag": "综艺反差",
            "desc": "情绪爆发、金句吐槽瞬间 1.45× 锁定人脸推近 + 轻重音音效。",
        },
        {
            "id": "vignette_focus",
            "name": "聚光灯暗角人物特写",
            "tag": "戏剧聚焦",
            "desc": "1.28× 推近同时四周柔和压暗，瞬间把视线聚到主角表情。",
        },
    ]

    return {
        "motion_presets": presets,
        "subtitle_styles": subtitle_styles,
        "color_profiles": color_profiles,
        "beauty_presets": beauty_presets,
        "spotlight_presets": spotlight_presets,
        "lab_demos": lab_demos,
        "compare_assets": {
            "color": {"board_rel": color_board, "video_rel": None},
            "subtitle": {"board_rel": subtitle_board, "video_rel": None},
            "beauty": {"board_rel": None, "video_rel": beauty_video},
            "spotlight": {"board_rel": spotlight_board, "video_rel": spotlight_video},
            "motion": {
                "board_rel": showcase_board or vfx_board or (lab_demos[0]["board_rel"] if lab_demos else None),
                "video_rel": showcase_video or (lab_demos[0]["video_rel"] if lab_demos else None),
                "illustrations_rel": showcase_icons,
            },
        },
        "spotlight_demo": {
            "board_rel": spotlight_board,
            "video_rel": spotlight_video,
        } if (spotlight_board or spotlight_video) else None,
    }
