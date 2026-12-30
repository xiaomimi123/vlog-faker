import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ...collect.probe import probe_file
from ..audio.sfx_synth import ensure_sfx_library
from .chunk_compositor import composite_chunked_turbo
from .hw_accel import hw_decode_args, video_encoder_args

RENDER_OVERLAYS_MJS = Path(__file__).resolve().with_name("render_overlays.mjs")
SFX_REL_DIR = Path("refs/overlay-studio/motion-playground/public/sfx-default")
BUILTIN_SFX_REL_DIR = Path("library/sfx")

LEGACY_SFX_ALIAS: Dict[str, str] = {
    "whoosh-soft.mp3": "whoosh_soft.wav",
    "whoosh-soft.wav": "whoosh_soft.wav",
    "shutter.mp3": "shutter_click.wav",
    "shutter.wav": "shutter_click.wav",
    "click.mp3": "pop_bubble.wav",
    "click.wav": "pop_bubble.wav",
    "pop-light.mp3": "pop_bubble.wav",
    "pop-light.wav": "pop_bubble.wav",
    "sparkle.mp3": "ding_sparkle.wav",
    "sparkle.wav": "ding_sparkle.wav",
}

DOODLE_CUES: List[tuple[tuple[str, ...], str, str]] = [
    (("手冲", "V60", "滤杯", "注水", "手冲壶"), "pour_over_v60", "coffee_pour.wav"),
    (("冰美式", "冰咖", "加冰", "冰饮", "冰块"), "iced_americano", "coffee_pour.wav"),
    (("冻干", "速溶", "三顿半", "咖啡粉", "咖啡瓶"), "freeze_dried_jar", "roast_tick.wav"),
    (("浓缩", "意式", "油脂", "crema", " espresso"), "espresso_crema", "coffee_pour.wav"),
    (("拉花", "拿铁", "奶泡", "澳白"), "latte_art_heart", "coffee_pour.wav"),
    (("磨豆", "研磨", "粗细", "手摇磨"), "coffee_grinder", "roast_tick.wav"),
    (("盲测", "编号", "1号杯", "2号杯", "3号杯", "神秘"), "blind_cup_mystery", "comic_boing.wav"),
    (("柑橘", "果酸", "莓果", "柠檬", "橙子", "花香"), "citrus_berry", "ding_sparkle.wav"),
    (("坚果", "巧克力", "可可", "榛子", "焦糖", "焦香"), "nutty_chocolate", "scribble_marker.wav"),
    (("烘焙", "浅烘", "中烘", "深烘", "豆子"), "coffee_beans_trio", "roast_tick.wav"),
    (("咖啡", "美式", "冷萃", "瑰夏"), "coffee_steam", "scribble_marker.wav"),
    (("演唱会", "现场", "荧光棒", "唱歌", "舞台", "应援"), "concert_glowstick", "ding_sparkle.wav"),
    (("探店", "门头", "进店", "小店", "网红店", "开业"), "store_awning", "shutter_click.wav"),
    (("拆箱", "开箱", "快递", "礼盒", "礼物", "收到"), "unbox_gift", "pop_bubble.wav"),
    (("买单", "购物", "剁手", "逛街", "提袋", "下单"), "shopping_bag", "coin_chime.wav"),
    (("天气", "阳光", "晴天", "好心情", "兜风", "周末"), "mood_sun_cloud", "ding_sparkle.wav"),
    (("面线", "铁板", "好吃", "美味", "火锅", "烧烤", "拉面", "汉堡", "吃饭", "干饭"), "food_sparkle", "ding_sparkle.wav"),
    (("小米", "Ultra", "开车", "打车", "出发", "机车", "上车", "停车"), "car_ride", "whoosh_card.wav"),
    (("居然", "离谱", "震惊", "卧槽", "天哪", "没想到", "炸裂", "夸张"), "shock_bolt", "comic_boing.wav"),
    (("为什么", "怎么", "难道", "到底", "啥情况", "疑惑", "真的假的"), "question_pop", "comic_boing.wav"),
    (("哈哈", "笑死", "太逗", "爆笑", "乐死", "绷不住"), "laugh_burst", "pop_bubble.wav"),
    (("尴尬", "翻车", "踩雷", "难喝", "完蛋", "无语", "崩了"), "sweat_awkward", "comic_boing.wav"),
    (("注意", "避坑", "千万别", "小心", "警惕", "警告"), "warning_tape", "stamp_thump.wav"),
    (("喜欢", "爱了", "心动", "好感", "幸福", "治愈"), "heart_bloom", "ding_sparkle.wav"),
    (("绝了", "太香", "推荐", "靠谱", "真香", "赞", "满意", "好喝"), "thumbs_up", "pop_bubble.wav"),
    (("冠军", "第一", "天花板", "王者", "夯", "满分", "稳赢"), "trophy_crown", "swoosh_reveal.wav"),
    (("爆款", "太燃", "冲冲", "牛逼", "厉害", "燃"), "fire_hype", "stamp_thump.wav"),
    (("原来", "发现", "窍门", "秘诀", "思路", "攻略", "技巧", "建议"), "idea_bulb", "ding_sparkle.wav"),
]

ITEM_ICON_CUES: List[tuple[tuple[str, ...], str]] = [
    (("手冲", "V60", "滤杯"), "pour_over_v60"),
    (("冰美式", "冷萃", "冰咖"), "iced_americano"),
    (("冻干", "速溶"), "freeze_dried_jar"),
    (("拿铁", "拉花"), "latte_art_heart"),
    (("磨豆", "研磨"), "coffee_grinder"),
    (("烘焙", "豆子", "咖啡豆"), "coffee_beans_trio"),
    (("咖啡", "瑰夏"), "coffee_steam"),
    (("面线", "菜品", "菜单", "铁板", "甜品", "美食", "奶茶"), "food_sparkle"),
    (("小米", "Ultra", "机车", "车", "座驾"), "car_ride"),
    (("演唱会", "荧光棒"), "concert_glowstick"),
    (("探店", "门头"), "store_awning"),
    (("开箱", "拆箱"), "unbox_gift"),
    (("iPhone", "eSIM", "相机", "拍摄", "镜头"), "camera_frame"),
]

ROAST_LEVEL_CUES: List[tuple[tuple[str, ...], float, str, str]] = [
    (("极浅",), 1.2, "极浅烘 · 花香主导", "轻盈酸质 · 茶叶感"),
    (("浅中烘",), 2.1, "浅中烘 · 花果平衡", "柑橘调明显 · 干净顺口"),
    (("浅烘",), 1.8, "浅烘 · 果酸明亮", "花果香气突出 · 苦度低"),
    (("中深烘",), 3.9, "中深烘 · 焦糖厚实", "坚果可可韵 · 回甘持久"),
    (("深中浅",), 3.0, "深中浅对比", "三种烘焙度风味差明显"),
    (("中烘",), 3.0, "中烘 · 均衡醇厚", "酸苦平衡 · 日常百搭"),
    (("深烘",), 4.6, "深烘 · 浓醇焦香", "黑巧木质调 · 适合加奶"),
]

FLAVOR_KEYWORDS = (
    "果酸", "柑橘", "花香", "甜感", "回甘", "醇厚",
    "坚果", "巧克力", "可可", "焦糖", "苦", "顺滑",
    "层次", "风味", "莓果", "干净", "明亮",
)

BREW_TEMP_RE = re.compile(r"(\d{2,3})\s*(?:°C|℃|度)")
BREW_DOSE_RE = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*(?:g|克)")
BREW_RATIO_RE = re.compile(r"(1\s*[:：]\s*\d{1,2})")
BREW_TIME_RE = re.compile(r"(\d\s*[:：]\s*\d{2}|\d{2,3}\s*秒)")

DEFAULT_SFX_BY_TYPE: Dict[str, str] = {
    "intro": "whoosh_soft.wav",
    "outro": "ding_sparkle.wav",
    "checkin": "shutter_click.wav",
    "itemTag": "pop_bubble.wav",
    "sticker": "ding_sparkle.wav",
    "doodleCallout": "scribble_marker.wav",
    "statCounter": "coin_chime.wav",
    "vsCompare": "swoosh_reveal.wav",
    "keywordHighlight": "stamp_thump.wav",
    "chapterBanner": "whoosh_card.wav",
    "flavorRadar": "coffee_pour.wav",
    "roastMeter": "roast_tick.wav",
    "brewRecipeCard": "coffee_pour.wav",
    "tastingVerdict": "stamp_thump.wav",
    "vlogTimelineStrip": "roast_tick.wav",
    "bh1Viewfinder": "shutter_click.wav",
    "reactionIsland": "pop_bubble.wav",
}

DEFAULT_DUR_BY_TYPE: Dict[str, float] = {
    "intro": 3.6,
    "outro": 5.0,
    "checkin": 3.5,
    "itemTag": 3.4,
    "sticker": 3.4,
    "doodleCallout": 3.0,
    "statCounter": 3.2,
    "vsCompare": 3.4,
    "keywordHighlight": 2.6,
    "chapterBanner": 3.2,
    "flavorRadar": 3.6,
    "roastMeter": 3.4,
    "brewRecipeCard": 3.5,
    "tastingVerdict": 3.4,
    "vlogTimelineStrip": 3.4,
    "bh1Viewfinder": 2.4,
    "reactionIsland": 2.8,
}

STAT_RE = re.compile(
    r"(?:¥\s*(\d+(?:\.\d+)?))|"
    r"(\d+(?:\.\d+)?)\s*(块|元|万|亿|%|倍|款|杯|分钟|小时|公里|分|克|g|ml|折)"
)

VS_RE = re.compile(
    r"(.{2,10}?)\s*(?:vs|VS|对比|相比)\s*(.{2,10})"
)

PRICE_PAIR_RE = re.compile(
    r"(原价|以前|外面|平时|门店)\D{0,4}(\d+(?:\.\d+)?)\s*(?:块|元|¥)?.{0,10}(实付|现在|自磨|只要|结果|到手|折后)\D{0,4}(\d+(?:\.\d+)?)"
)


def _find_node_bin() -> str:
    found = shutil.which("node")
    if found:
        return found
    local_nodes = sorted(
        (Path.home() / ".local/share").glob("node-*/bin/node"),
        reverse=True,
    )
    for cand in (*local_nodes, Path("/opt/homebrew/bin/node"), Path("/usr/local/bin/node")):
        if cand.is_file():
            return str(cand)
    return "node"


def _read_overlay_meta(mov_path: Path) -> Dict[str, Any]:
    meta_p = Path(f"{mov_path}.meta.json")
    if meta_p.is_file():
        try:
            return json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"x": 0, "y": 0, "width": 1080, "height": 1920}


def _clean_label_text(raw: str, max_len: int = 22) -> str:
    txt = re.sub(r"^\d+\.\s*", "", str(raw or "")).strip()
    txt = re.sub(r"\s+", " ", txt)
    return txt[:max_len].strip()


def _resolve_sfx(root: Path, sfx_map: Dict[str, Dict[str, Any]], filename: str, default_vol: float) -> Optional[Dict[str, Any]]:
    cfg = sfx_map.get(filename)
    if cfg is not None and not cfg.get("enabled", True):
        return None
    alias_name = LEGACY_SFX_ALIAS.get(filename, filename)
    cfg_alias = sfx_map.get(alias_name)
    if cfg is None and cfg_alias is not None and not cfg_alias.get("enabled", True):
        return None
    active_cfg = cfg if cfg is not None else cfg_alias

    candidates = [
        root / BUILTIN_SFX_REL_DIR / filename,
        root / BUILTIN_SFX_REL_DIR / alias_name,
        root / SFX_REL_DIR / filename,
        root / SFX_REL_DIR / alias_name,
    ]
    sfx_path = next((p for p in candidates if p.is_file()), None)
    if sfx_path is None and (filename in LEGACY_SFX_ALIAS or filename.endswith(".wav")):
        sfx_dir = ensure_sfx_library(root)
        target = sfx_dir / alias_name
        if target.is_file():
            sfx_path = target
    if sfx_path is None:
        return None
    vol = float(active_cfg.get("volume", default_vol)) if active_cfg is not None else default_vol
    if vol <= 0.0:
        return None
    return {"file": str(sfx_path), "volume": vol}


def _infer_icon(text: str, cues: List[tuple[tuple[str, ...], str]], default: str = "idea_bulb") -> str:
    for keywords, icon in cues:
        if any(k in text for k in keywords):
            return icon
    return default


def _extract_doodle_cue(text: str) -> Optional[tuple[str, str]]:
    for keywords, icon, sfx in DOODLE_CUES:
        if any(k in text for k in keywords):
            return icon, sfx
    return None


def _short_punch_text(raw: str, max_len: int = 12) -> str:
    txt = re.sub(r"[，。！？!?,.、：:；;\"'“”‘’()（）]+", " ", str(raw or "")).strip()
    txt = re.sub(r"\s+", " ", txt)
    if len(txt) <= max_len:
        return txt
    return txt[:max_len].strip()


def _slot_is_free(
    occupied: Dict[str, List[tuple[float, float]]],
    zone: str,
    start: float,
    dur: float,
    gap: float,
) -> bool:
    end = start + dur
    zones_to_check = ("full", "top", "right") if zone == "full" else ("full", zone)
    for z in zones_to_check:
        for s0, e0 in occupied.get(z, []):
            if start < e0 + gap and end > s0 - gap:
                return False
    return True


def _occupy_slot(
    occupied: Dict[str, List[tuple[float, float]]],
    zone: str,
    start: float,
    dur: float,
) -> None:
    occupied.setdefault(zone, []).append((start, start + dur))


def build_overlay_schedule(
    bundle: Dict[str, Any],
    timeline: Dict[str, Any],
    render_meta: Dict[str, Any],
    base_dur: float,
    root: Path,
) -> Dict[str, Any]:
    """
    Build a Motion Engine v2 overlay schedule (themed Canvas 2D motion graphics,
    16 procedural illustrations, stat counters, VS contrast cards, kinetic keywords)
    with global anti-overlap slot scheduling and layered procedural SFX.
    """
    visual = bundle.get("visual", {})
    ov_flags = visual.get("overlays", {})
    theme = str(visual.get("motion_preset") or "v1_minimal").strip() or "v1_minimal"
    sfx_map = {s["file"]: s for s in bundle.get("sfx", []) if isinstance(s, dict) and s.get("file")}

    beats = [b for b in bundle.get("script", {}).get("beats", []) if not b.get("disabled")]
    clip_starts = render_meta.get("clip_starts") or []
    clip_durs = render_meta.get("clip_durs") or []
    if len(clip_starts) != len(beats):
        cur = 0.0
        clip_starts = []
        clip_durs = []
        for b in beats:
            d = round(max(0.2, float(b.get("out", 2.0)) - float(b.get("in", 0.0))) / max(0.25, float(b.get("speed", 1.0))), 2)
            clip_starts.append(cur)
            clip_durs.append(d)
            cur = round(cur + d, 2)

    jobs: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []
    sfx_events: List[Dict[str, Any]] = []
    occupied: Dict[str, List[tuple[float, float]]] = {"full": [], "top": [], "right": [], "bh1": []}
    zone_gap = 0.8 if base_dur < 25.0 else 1.8
    captions_all = list(bundle.get("captions") or [])

    def _add_job(
        job: Dict[str, Any],
        start: float,
        zone: str,
        sfx_spec: Optional[tuple[str, float]] = None,
        sfx_offset: float = 0.0,
        max_nudge_s: float = 0.0,
        gap_override: Optional[float] = None,
    ) -> bool:
        dur = round(float(job.get("dur", 3.4)), 2)
        base_st = round(max(0.0, start), 2)
        use_gap = zone_gap if gap_override is None else float(gap_override)
        chosen_st: Optional[float] = None
        if base_st < base_dur - 0.35 and _slot_is_free(occupied, zone, base_st, dur, use_gap):
            chosen_st = base_st
        elif max_nudge_s > 0.0:
            step = 0.5
            n = int(max_nudge_s / step)
            for k in range(1, n + 1):
                cand = round(base_st + k * step, 2)
                if cand + dur > base_dur - 0.4:
                    break
                if _slot_is_free(occupied, zone, cand, dur, use_gap):
                    chosen_st = cand
                    break
        if chosen_st is None:
            return False
        job_with_theme = {**job, "dur": dur, "theme": theme}
        jobs.append(job_with_theme)
        events.append({"filename": job_with_theme["filename"], "start": chosen_st, "dur": dur})
        _occupy_slot(occupied, zone, chosen_st, dur)
        if sfx_spec:
            sname, svol = sfx_spec
            hit = _resolve_sfx(root, sfx_map, sname, svol)
            if hit:
                sfx_events.append({**hit, "start": round(max(0.0, chosen_st + sfx_offset), 2)})
        return True

    # 1. Opening transparent title card (3.6s) + intro whoosh & hook flash shutters
    if ov_flags.get("intro", True) and base_dur >= 3.8:
        intro_title = str(visual.get("intro_title") or bundle.get("story", {}).get("title") or "日常 Vlog").strip()
        intro_sub = str(visual.get("intro_subtitle") or "DAILY VLOG").strip()
        hook_line = str(bundle.get("story", {}).get("hook") or "").strip()
        sub_line = hook_line[:26] if hook_line and hook_line != intro_title else intro_sub
        _add_job(
            {
                "filename": "ov_intro_v2.mov",
                "type": "intro",
                "dur": 3.6,
                "badge": intro_sub[:22] or "DAILY VLOG",
                "title": intro_title[:18],
                "subtitle": sub_line[:26],
            },
            start=0.0,
            zone="full",
            sfx_spec=("whoosh_soft.wav", 0.36),
            sfx_offset=0.12,
        )
        shutter = _resolve_sfx(root, sfx_map, "shutter_click.wav", 0.22)
        if shutter:
            sfx_events.append({**shutter, "start": 1.14})
            sfx_events.append({**shutter, "start": 2.28})

    # 2. Outro reserved early in occupancy map so mid-video cards never clash with ending
    outro_st_reserved: Optional[float] = None
    outro_dur_reserved = 0.0
    if ov_flags.get("outro", True) and base_dur >= 6.0:
        outro_dur_reserved = round(min(5.0, max(2.5, base_dur * 0.25)), 2)
        outro_st_reserved = round(max(0.0, base_dur - outro_dur_reserved), 2)
        _occupy_slot(occupied, "full", outro_st_reserved, outro_dur_reserved)

    # 2b. Priority-0: Explicit Agent / User pre-planned beat.effects (highest priority)
    plan_idx = 0
    for idx, b in enumerate(beats):
        raw_effs = b.get("effects")
        if not raw_effs:
            continue
        eff_list = raw_effs if isinstance(raw_effs, list) else [raw_effs]
        for eff in eff_list:
            if not isinstance(eff, dict):
                continue
            eff_type = str(eff.get("type") or "").strip()
            if not eff_type or eff_type == "speed":
                continue
            eff_dur = round(max(0.6, float(eff.get("dur") or DEFAULT_DUR_BY_TYPE.get(eff_type, 3.4))), 2)
            offset_s = float(eff.get("offset_s", 0.0) or 0.0)
            beat_st = float(clip_starts[idx])
            beat_du = float(clip_durs[idx])
            beat_end = beat_st + beat_du

            # Caption-locked alignment via anchor_text so cards match spoken subtitles tightly
            st_t = beat_st + offset_s
            raw_anchor = eff.get("anchor_text")
            if raw_anchor and captions_all:
                needles = [str(x).strip().lower() for x in (raw_anchor if isinstance(raw_anchor, list) else [raw_anchor]) if str(x).strip()]
                if needles:
                    anchor_off = float(eff.get("anchor_offset_s", 0.0) or 0.0)
                    for cap in captions_all:
                        c_st = float(cap.get("start", 0.0))
                        c_ed = float(cap.get("end", c_st))
                        c_mid = 0.5 * (c_st + c_ed)
                        same_clip = (cap.get("clip_idx") == idx) or (beat_st - 0.15 <= c_mid <= beat_end + 0.15)
                        if not same_clip:
                            continue
                        c_txt = str(cap.get("text") or "").lower()
                        if any(nd in c_txt for nd in needles):
                            st_t = max(beat_st, c_st + anchor_off)
                            break

            st_t = round(max(0.0, min(max(0.0, base_dur - 0.4), st_t)), 2)
            # Keep clip-bound effects from lingering past the current shot into unrelated speech
            if eff.get("clip_bound", True) and eff_type not in ("intro", "outro"):
                max_fit = round(max(0.8, beat_end + 0.12 - st_t), 2)
                eff_dur = min(eff_dur, max_fit)
            if st_t + eff_dur > base_dur - 0.05:
                eff_dur = round(max(0.6, base_dur - 0.05 - st_t), 2)

            if eff_type == "bh1Viewfinder":
                zone = "bh1"
            elif eff_type == "itemTag":
                zone = "right"
            elif eff_type in ("intro", "outro"):
                zone = "full"
            else:
                zone = "top"
            eff_theme = str(eff.get("theme") or theme).strip() or theme
            plan_idx += 1
            job_payload = {
                k: v for k, v in eff.items()
                if k not in ("offset_s", "anchor_text", "anchor_offset_s", "clip_bound", "sfx", "sfx_volume", "force", "filename")
            }
            job_payload["filename"] = str(eff.get("filename") or f"ov_plan_{plan_idx}_{eff_type}.mov")
            job_payload["type"] = eff_type
            job_payload["dur"] = eff_dur
            job_payload["theme"] = eff_theme

            raw_sfx = eff.get("sfx")
            sfx_spec: Optional[tuple[str, float]] = None
            if raw_sfx is False or raw_sfx == "":
                sfx_spec = None
            else:
                sfx_name = str(raw_sfx or DEFAULT_SFX_BY_TYPE.get(eff_type) or "").strip()
                if sfx_name:
                    sfx_spec = (sfx_name, float(eff.get("sfx_volume", 0.26) or 0.26))

            if eff.get("force"):
                jobs.append(job_payload)
                events.append({"filename": job_payload["filename"], "start": st_t, "dur": eff_dur})
                _occupy_slot(occupied, zone, st_t, eff_dur)
                if sfx_spec:
                    hit = _resolve_sfx(root, sfx_map, sfx_spec[0], sfx_spec[1])
                    if hit:
                        sfx_events.append({**hit, "start": st_t})
            else:
                p0_gap = 0.25 if eff.get("anchor_text") or eff.get("compact_gap") else 0.50
                added = _add_job(job_payload, start=st_t, zone=zone, sfx_spec=sfx_spec, max_nudge_s=1.2, gap_override=p0_gap)
                if added:
                    # Preserve per-effect theme override (_add_job sets default theme)
                    jobs[-1]["theme"] = eff_theme

    # 3. Collect distinct non-hook/non-outro chapters for Vlog Timeline Strip & Checkins
    chapter_beats: List[tuple[int, float, str, str]] = []
    seen_ch_scan = set()
    for idx, b in enumerate(beats):
        if b.get("role") in ("hook", "outro"):
            continue
        ch = str(b.get("chapter") or "").strip()
        if not ch or ch in seen_ch_scan or "片头" in ch or "Hook" in ch:
            continue
        seen_ch_scan.add(ch)
        chapter_beats.append((idx, round(float(clip_starts[idx]), 2), ch, str(b.get("note", ""))))

    # 3a. Vlog Timeline Strip on multi-chapter journeys (>= 3 chapters, max 2)
    timeline_claimed_chapters = set()
    if ov_flags.get("vlogStrip", True) and len(chapter_beats) >= 3:
        stops = []
        for s_i, (_, st_t, ch, note) in enumerate(chapter_beats[:4]):
            mm = int(st_t // 60)
            ss = int(st_t % 60)
            stops.append({
                "time": f"{mm:02d}:{ss:02d}",
                "label": _clean_label_text(ch, 6),
                "icon": _infer_icon(ch + " " + note, ITEM_ICON_CUES, default="location_radar"),
            })
        strip_idx = 0
        for ch_pos in (1, 2):
            if ch_pos >= len(chapter_beats):
                continue
            _, st_t, ch, _ = chapter_beats[ch_pos]
            if st_t < 3.6 or st_t > max(4.0, base_dur - 7.0):
                continue
            added = _add_job(
                {
                    "filename": f"ov_route_{strip_idx + 1}.mov",
                    "type": "vlogTimelineStrip",
                    "dur": 3.4,
                    "kicker": "TODAY ROUTE",
                    "stops": stops,
                    "activeIdx": ch_pos,
                },
                start=st_t,
                zone="top",
                sfx_spec=("roast_tick.wav", 0.22),
            )
            if added:
                timeline_claimed_chapters.add(ch)
                strip_idx += 1
                if strip_idx >= 2:
                    break

    # 3b. Chapter checkin badges (top-left, max 5, skip hook/outro & timeline-claimed beats)
    if ov_flags.get("checkin", True):
        loc_idx = 0
        last_loc_t = -10.0
        for _, st_t, ch, note in chapter_beats:
            if ch in timeline_claimed_chapters:
                continue
            if st_t < 3.6 or st_t > max(4.0, base_dur - 7.0) or st_t - last_loc_t < 14.0:
                continue
            main_txt = _clean_label_text(ch, 18)
            sub_txt = _clean_label_text(note.split("：", 1)[-1] or "现场实拍", 18)
            fname = f"ov_loc_{loc_idx + 1}.mov"
            added = _add_job(
                {
                    "filename": fname,
                    "type": "checkin",
                    "dur": 3.5,
                    "mainText": main_txt,
                    "subText": sub_txt or "现场记录",
                },
                start=st_t,
                zone="top",
                sfx_spec=("shutter_click.wav", 0.22),
            )
            if added:
                loc_idx += 1
                last_loc_t = st_t
                if loc_idx >= 5:
                    break

    # 4. Speed-ramp pills (deprecated by default per AGENTS.md)
    if ov_flags.get("speed", False):
        spd_idx = 0
        last_spd_t = -25.0
        for idx, b in enumerate(beats):
            if b.get("role") in ("hook", "outro"):
                continue
            spd = float(b.get("speed", 1.0))
            st_t = round(float(clip_starts[idx]), 2)
            du_t = float(clip_durs[idx])
            if spd < 1.5 or du_t < 1.8 or st_t < 3.0 or st_t > max(4.0, base_dur - 8.0):
                continue
            if st_t - last_spd_t < 24.0:
                continue
            desc = _clean_label_text(str(b.get("note", "")).split("：", 1)[-1] or "快速过场", 10)
            fname = f"ov_spd_{spd_idx + 1}.mov"
            added = _add_job(
                {
                    "filename": fname,
                    "type": "speed",
                    "dur": 2.6,
                    "label": f"{spd:.1f}x {desc}",
                },
                start=st_t,
                zone="right",
                sfx_spec=("pop_bubble.wav", 0.18),
            )
            if added:
                spd_idx += 1
                last_spd_t = st_t
                if spd_idx >= 4:
                    break

    # 5. Prop / dish highlight tags with contextual mini-illustrations (right mid, max 4)
    if ov_flags.get("itemTag", True):
        prop_keywords = ("小米", "Ultra", "iPhone", "eSIM", "咖啡", "瑰夏", "冷萃", "拉花", "手冲", "挂耳", "机车", "特写", "菜单", "面线", "亮点", "展示")
        prop_idx = 0
        last_prop_t = -20.0
        for idx, b in enumerate(beats):
            if b.get("role") in ("hook", "outro"):
                continue
            note = str(b.get("note", ""))
            st_t = round(float(clip_starts[idx]), 2)
            du_t = float(clip_durs[idx])
            if du_t < 2.2 or st_t < 8.0 or st_t > max(9.0, base_dur - 9.0) or st_t - last_prop_t < 22.0:
                continue
            if not any(k in note for k in prop_keywords):
                continue
            parts = note.split("：", 1)
            t1 = _clean_label_text(parts[0] if len(parts) > 1 else note, 14) or "画面亮点"
            t2 = _clean_label_text(parts[1] if len(parts) > 1 else "现场细节记录", 18) or "现场细节"
            icon_kind = _infer_icon(note, ITEM_ICON_CUES, default="idea_bulb")
            fname = f"ov_prop_{prop_idx + 1}.mov"
            added = _add_job(
                {
                    "filename": fname,
                    "type": "itemTag",
                    "dur": 3.4,
                    "title": t1,
                    "sub": t2,
                    "icon": icon_kind,
                },
                start=st_t,
                zone="right",
                sfx_spec=("pop_bubble.wav", 0.24),
            )
            if added:
                prop_idx += 1
                last_prop_t = st_t
                if prop_idx >= 4:
                    break

    captions = bundle.get("captions", []) or []
    min_mid_st = min(6.0, max(3.6, base_dur * 0.22))
    max_mid_st = max(min_mid_st + 0.5, base_dur - min(7.0, base_dur * 0.28))

    # 6. Coffee Review Exclusive Cards (roastMeter / flavorRadar / brewRecipeCard)
    if ov_flags.get("coffeeCards", True) and captions:
        roast_idx = 0
        for c in captions:
            txt = str(c.get("text", "")).strip()
            st_t = round(max(0.0, float(c.get("start", 0.0)) - 0.15), 2)
            if st_t < min_mid_st or st_t > max_mid_st:
                continue
            for kws, lvl, lvl_lbl, r_note in ROAST_LEVEL_CUES:
                if any(k in txt for k in kws):
                    added = _add_job(
                        {
                            "filename": f"ov_roast_{roast_idx + 1}.mov",
                            "type": "roastMeter",
                            "dur": 3.4,
                            "title": "烘焙度实测定位",
                            "level": lvl,
                            "levelLabel": lvl_lbl,
                            "note": r_note,
                            "icon": "coffee_beans_trio",
                        },
                        start=st_t,
                        zone="top",
                        sfx_spec=("roast_tick.wav", 0.24),
                        max_nudge_s=2.5,
                    )
                    if added:
                        roast_idx += 1
                    break
            if roast_idx >= 2:
                break

        brew_idx = 0
        for c in captions:
            txt = str(c.get("text", "")).strip()
            st_t = round(max(0.0, float(c.get("start", 0.0)) - 0.15), 2)
            if st_t < min_mid_st or st_t > max_mid_st:
                continue
            m_temp = BREW_TEMP_RE.search(txt)
            m_dose = BREW_DOSE_RE.search(txt)
            m_ratio = BREW_RATIO_RE.search(txt)
            m_time = BREW_TIME_RE.search(txt)
            cue_count = sum(1 for m in (m_temp, m_dose, m_ratio, m_time) if m)
            if cue_count >= 2 or (m_temp and any(k in txt for k in ("手冲", "冲泡", "萃取", "V60"))):
                params = [
                    {"k": "粉量", "v": f"{m_dose.group(1)}g" if m_dose else "15g"},
                    {"k": "水温", "v": f"{m_temp.group(1)}°C" if m_temp else "92°C"},
                    {"k": "粉水比", "v": m_ratio.group(1).replace("：", ":").replace(" ", "") if m_ratio else "1:15"},
                    {"k": "时长", "v": m_time.group(1).replace("：", ":").replace(" ", "") if m_time else "2:10"},
                ]
                added = _add_job(
                    {
                        "filename": f"ov_brew_{brew_idx + 1}.mov",
                        "type": "brewRecipeCard",
                        "dur": 3.5,
                        "title": "冲煮参数记录",
                        "method": "V60 手冲" if "手冲" in txt or "V60" in txt else "冲泡参考",
                        "params": params,
                        "icon": "pour_over_v60",
                    },
                    start=st_t,
                    zone="top",
                    sfx_spec=("coffee_pour.wav", 0.24),
                    max_nudge_s=2.5,
                )
                if added:
                    brew_idx += 1
                if brew_idx >= 2:
                    break

        radar_idx = 0
        for c in captions:
            txt = str(c.get("text", "")).strip()
            st_t = round(max(0.0, float(c.get("start", 0.0)) - 0.15), 2)
            if st_t < min_mid_st or st_t > max_mid_st:
                continue
            matched = [kw for kw in FLAVOR_KEYWORDS if kw in txt]
            if len(matched) < 2:
                continue
            acid = 86 if any(k in matched for k in ("果酸", "柑橘", "莓果", "明亮")) else 48
            aroma = 88 if any(k in matched for k in ("花香", "柑橘", "风味", "层次")) else 66
            sweet = 84 if any(k in matched for k in ("甜感", "回甘", "顺滑")) else 62
            body = 84 if any(k in matched for k in ("醇厚", "坚果", "巧克力", "可可")) else 54
            bitter = 76 if any(k in matched for k in ("苦", "焦糖", "可可")) else 32
            is_nutty = any(k in matched for k in ("坚果", "巧克力", "可可", "焦糖"))
            added = _add_job(
                {
                    "filename": f"ov_radar_{radar_idx + 1}.mov",
                    "type": "flavorRadar",
                    "dur": 3.6,
                    "title": "实测风味轮廓",
                    "subtitle": "感官维度拆解",
                    "dims": [
                        {"label": "酸度", "score": acid},
                        {"label": "香气", "score": aroma},
                        {"label": "甜感", "score": sweet},
                        {"label": "醇厚", "score": body},
                        {"label": "苦度", "score": bitter},
                    ],
                    "tags": matched[:3],
                    "icon": "nutty_chocolate" if is_nutty else "citrus_berry",
                },
                start=st_t,
                zone="top",
                sfx_spec=("coffee_pour.wav", 0.22),
                max_nudge_s=2.5,
            )
            if added:
                radar_idx += 1
            if radar_idx >= 2:
                break

    # 7. Auto VS Compare cards (contrast moments, max 2)
    if ov_flags.get("statCard", True) and captions:
        vs_idx = 0
        for c in captions:
            txt = str(c.get("text", "")).strip()
            st_t = round(max(0.0, float(c.get("start", 0.0)) - 0.20), 2)
            if st_t < min_mid_st or st_t > max_mid_st:
                continue
            m_price = PRICE_PAIR_RE.search(txt)
            m_vs = VS_RE.search(txt)
            if m_price:
                l_lbl, l_val, r_lbl, r_val = m_price.groups()
                added = _add_job(
                    {
                        "filename": f"ov_vs_{vs_idx + 1}.mov",
                        "type": "vsCompare",
                        "dur": 3.4,
                        "leftTitle": l_lbl[:8],
                        "leftValue": f"¥{l_val}",
                        "rightTitle": r_lbl[:8],
                        "rightValue": f"¥{r_val}",
                        "badge": "VS",
                    },
                    start=st_t,
                    zone="top",
                    sfx_spec=("swoosh_reveal.wav", 0.28),
                )
                if added:
                    vs_idx += 1
            elif m_vs:
                lhs, rhs = m_vs.groups()
                added = _add_job(
                    {
                        "filename": f"ov_vs_{vs_idx + 1}.mov",
                        "type": "vsCompare",
                        "dur": 3.4,
                        "leftTitle": "对比 A",
                        "leftValue": _short_punch_text(lhs, 8),
                        "rightTitle": "对比 B",
                        "rightValue": _short_punch_text(rhs, 8),
                        "badge": "VS",
                    },
                    start=st_t,
                    zone="top",
                    sfx_spec=("swoosh_reveal.wav", 0.28),
                )
                if added:
                    vs_idx += 1
            if vs_idx >= 2:
                break

    # 7. Auto animated StatCounter cards (prices, numbers, percentages, max 4)
    if ov_flags.get("statCard", True) and captions:
        stat_idx = 0
        last_stat_t = -18.0
        for c in captions:
            txt = str(c.get("text", "")).strip()
            st_t = round(max(0.0, float(c.get("start", 0.0)) - 0.25), 2)
            if st_t < min_mid_st or st_t > max_mid_st or st_t - last_stat_t < 15.0:
                continue
            m = STAT_RE.search(txt)
            if not m:
                continue
            yen_num, unit_num, unit_str = m.groups()
            if yen_num is not None:
                val = float(yen_num)
                prefix, suffix, icon = "¥", "", "money_pop"
            else:
                val = float(unit_num)
                if unit_str in ("块", "元"):
                    prefix, suffix, icon = "¥", "", "money_pop"
                elif unit_str == "折":
                    prefix, suffix, icon = "", "折", "money_pop"
                elif unit_str == "分":
                    prefix, suffix, icon = "", "分", "trophy_crown"
                else:
                    prefix, suffix, icon = "", unit_str, "fire_hype"
            decimals = 1 if "." in (yen_num or unit_num or "") else 0
            label_clean = _short_punch_text(txt.replace(m.group(0), ""), 10) or "实测数据"
            added = _add_job(
                {
                    "filename": f"ov_stat_{stat_idx + 1}.mov",
                    "type": "statCounter",
                    "dur": 3.2,
                    "value": val,
                    "decimals": decimals,
                    "prefix": prefix,
                    "suffix": suffix,
                    "label": label_clean,
                    "sublabel": "实测记录",
                    "icon": icon,
                },
                start=st_t,
                zone="top",
                sfx_spec=("coin_chime.wav", 0.26),
            )
            if added:
                stat_idx += 1
                last_stat_t = st_t
                if stat_idx >= 4:
                    break

    # 8. Auto Doodle Illustration callouts (semantic 16-icon engine, max 5)
    if ov_flags.get("doodle", True) and captions:
        doodle_idx = 0
        last_d_t = -16.0
        for c in captions:
            if str(c.get("sticker", "")).strip():
                continue  # Leave explicit user stickers to the sticker slot
            txt = str(c.get("text", "")).strip()
            if len(txt) < 3:
                continue
            st_t = round(float(c.get("start", 0.0)), 2)
            if st_t < min_mid_st or st_t > max_mid_st or st_t - last_d_t < 14.0:
                continue
            cue = _extract_doodle_cue(txt)
            if not cue:
                continue
            icon_kind, sfx_name = cue
            align = "left" if doodle_idx % 2 == 0 else "right"
            added = _add_job(
                {
                    "filename": f"ov_doodle_{doodle_idx + 1}.mov",
                    "type": "doodleCallout",
                    "dur": 3.0,
                    "icon": icon_kind,
                    "text": _short_punch_text(txt, 10),
                    "sub": "",
                    "align": align,
                },
                start=st_t,
                zone="top",
                sfx_spec=(sfx_name, 0.25),
                max_nudge_s=3.5,
            )
            if added:
                doodle_idx += 1
                last_d_t = st_t
                if doodle_idx >= 5:
                    break

    # 9. Explicit stickers / standout quotes -> kinetic KeywordHighlight or themed Sticker
    if ov_flags.get("sticker", True) or ov_flags.get("keywordPop", True):
        explicit_cands = [c for c in captions if str(c.get("sticker", "")).strip()]
        auto_cands = [
            c for c in captions
            if not str(c.get("sticker", "")).strip()
            and float(c.get("start", 0.0)) >= 8.0
            and float(c.get("start", 0.0)) <= max(9.0, base_dur - 9.0)
            and (
                len(str(c.get("text", ""))) >= 5
                and any(k in str(c.get("text", "")) for k in ("居然", "其实", "真的", "终于", "没想到", "厉害", "好喝", "直接", "老板", "哈哈", "怎么", "不是", "还是", "买单"))
            )
        ]
        last_co_t = -18.0
        co_idx = 0
        kw_idx = 0
        for c in explicit_cands + auto_cands:
            is_explicit = bool(str(c.get("sticker", "")).strip())
            st_t = round(float(c.get("start", 0.0)), 2)
            if st_t < min_mid_st or st_t > max_mid_st or st_t - last_co_t < 15.0:
                continue
            txt = str(c.get("sticker", "")).strip() or str(c.get("text", "")).strip()
            if not txt:
                continue
            short_txt = _short_punch_text(txt, 16)
            use_keyword = (
                not is_explicit
                and ov_flags.get("keywordPop", True)
                and kw_idx < 3
                and len(short_txt) <= 8
            )
            if use_keyword:
                added = _add_job(
                    {
                        "filename": f"ov_kw_{kw_idx + 1}.mov",
                        "type": "keywordHighlight",
                        "dur": 2.6,
                        "text": short_txt,
                        "sub": "",
                    },
                    start=st_t,
                    zone="top",
                    sfx_spec=("stamp_thump.wav", 0.24),
                    max_nudge_s=2.5,
                )
                if added:
                    kw_idx += 1
                    last_co_t = st_t
            elif ov_flags.get("sticker", True) and co_idx < 5:
                align = "left" if (co_idx + 1) % 2 == 1 else "right"
                theme_color = "yellow" if (co_idx + 1) % 2 == 1 else "blue"
                stk_dur = min(3.4, max(1.8, base_dur - st_t - 0.1)) if (is_explicit and base_dur < 16.0) else 3.4
                if is_explicit and base_dur < 16.0:
                    # Explicit user stickers on short clips always honor placement inside upper safe zone
                    job_with_theme = {
                        "filename": f"ov_co_{co_idx + 1}.mov",
                        "type": "sticker",
                        "dur": round(stk_dur, 2),
                        "text": txt[:18],
                        "align": align,
                        "themeColor": theme_color,
                        "theme": theme,
                    }
                    jobs.append(job_with_theme)
                    events.append({"filename": job_with_theme["filename"], "start": st_t, "dur": round(stk_dur, 2)})
                    hit = _resolve_sfx(root, sfx_map, "ding_sparkle.wav" if theme_color == "yellow" else "pop_bubble.wav", 0.24)
                    if hit:
                        sfx_events.append({**hit, "start": st_t})
                    added = True
                else:
                    added = _add_job(
                        {
                            "filename": f"ov_co_{co_idx + 1}.mov",
                            "type": "sticker",
                            "dur": round(stk_dur, 2),
                            "text": txt[:18],
                            "align": align,
                            "themeColor": theme_color,
                        },
                        start=st_t,
                        zone="top",
                        sfx_spec=("ding_sparkle.wav" if theme_color == "yellow" else "pop_bubble.wav", 0.24),
                        max_nudge_s=2.5,
                    )
                if added:
                    co_idx += 1
                    last_co_t = st_t
            if co_idx >= 5 and kw_idx >= 3:
                break

    # 10. Transparent frosted outro overlay (5.0s at tail, already reserved in occupancy map)
    if outro_st_reserved is not None:
        outro_txt = str(visual.get("outro_text") or "今日记录完成 · 下期见").strip()
        jobs.append({
            "filename": "ov_outro_v2.mov",
            "type": "outro",
            "theme": theme,
            "dur": outro_dur_reserved,
            "text": outro_txt[:24],
            "subText": "感谢观看 · 真实 Vlog 日常记录",
        })
        events.append({"filename": "ov_outro_v2.mov", "start": outro_st_reserved, "dur": outro_dur_reserved})

    return {
        "jobs": jobs,
        "events": events,
        "sfx_events": sfx_events,
        "progressBar": bool(ov_flags.get("progress", True)),
        "fps": int(round(timeline.get("canvas", {}).get("fps", 30.0))),
        "theme": theme,
    }


def composite_final_with_overlays(
    base_mp4: Path,
    ass_path: Path,
    final_mp4: Path,
    schedule: Dict[str, Any],
    cache_dir: Path,
    log_cb: Optional[Callable[[int, str, str], None]] = None,
) -> Dict[str, Any]:
    """
    Composite Puppeteer transparent overlays + progress bar (Pass 1),
    then burn S4 subtitles + mix layered SFX with graceful fallback (Pass 2).
    """
    base_meta = probe_file(base_mp4)
    base_w = max(2, int(base_meta.get("width") or 1080))
    base_h = max(2, int(base_meta.get("height") or 1920))
    base_dur = max(0.5, float(base_meta.get("video_duration") or base_meta.get("duration") or 10.0))

    cache_dir.mkdir(parents=True, exist_ok=True)
    jobs = schedule.get("jobs", [])
    events = list(schedule.get("events", []))
    sfx_events = list(schedule.get("sfx_events", []))
    want_progress = bool(schedule.get("progressBar", True))

    overlays_rendered = False
    if (jobs or want_progress) and RENDER_OVERLAYS_MJS.is_file():
        if log_cb:
            log_cb(35, "Chrome 渲染 Motion v2 透明动效与插画", f"准备渲染 {len(jobs)} 个透明 QTRLE 贴片（主题 {schedule.get('theme', 'v1_minimal')}）...")
        spec_path = cache_dir / "overlay_spec.json"
        spec_path.write_text(json.dumps({
            "fps": schedule.get("fps", 30),
            "theme": schedule.get("theme", "v1_minimal"),
            "progressBar": want_progress,
            "jobs": jobs,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        res_node = subprocess.run(
            [_find_node_bin(), str(RENDER_OVERLAYS_MJS), str(spec_path), str(cache_dir)],
            capture_output=True,
            text=True,
        )
        if res_node.returncode == 0:
            overlays_rendered = True
        else:
            err_tail = (res_node.stderr or res_node.stdout or "unknown error").strip()[-240:]
            if log_cb:
                log_cb(45, "贴片渲染降级", f"Chrome/Puppeteer 不可用，自动降级为 S4 字幕+音效合成（{err_tail}）")

    valid_events = [ev for ev in events if (cache_dir / ev["filename"]).is_file()]
    progress_png = cache_dir / "progress_bar.png"
    has_progress_png = want_progress and progress_png.is_file()
    fps_int = max(1, int(round(schedule.get("fps", 30))))

    valid_sfx = [
        sx for sx in sfx_events
        if Path(sx["file"]).is_file() and 0.0 <= float(sx.get("start", 0.0)) < base_dur
    ]
    fade_st = max(0.0, base_dur - 1.8)

    def _build_audio_file(out_m4a: Path) -> None:
        cmd_a = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(base_mp4)]
        fc_a: List[str] = []
        a_labels = ["[0:a]"]
        for s_idx, sx in enumerate(valid_sfx, start=1):
            cmd_a.extend(["-i", str(sx["file"])])
            ms = int(round(float(sx["start"]) * 1000))
            vol = max(0.05, min(1.0, float(sx.get("volume", 0.25))))
            lbl = f"[sx_{s_idx}]"
            fc_a.append(f"[{s_idx}:a]adelay={ms}|{ms},volume={vol:.2f}{lbl}")
            a_labels.append(lbl)
        if len(a_labels) > 1:
            fc_a.append(
                f"{''.join(a_labels)}amix=inputs={len(a_labels)}:duration=first:normalize=0,"
                f"afade=t=out:st={fade_st:.2f}:d=1.8,alimiter=limit=0.80:level=disabled[a_out]"
            )
        else:
            fc_a.append(f"[0:a]afade=t=out:st={fade_st:.2f}:d=1.8,alimiter=limit=0.80:level=disabled[a_out]")
        cmd_a.extend([
            "-filter_complex", ";".join(fc_a),
            "-map", "[a_out]",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(out_m4a),
        ])
        res_a = subprocess.run(cmd_a, capture_output=True, text=True)
        if res_a.returncode != 0:
            raise RuntimeError(f"SFX 音频混音失败: {res_a.stderr}")

    sx_scale = base_w / 1080.0
    sy_scale = base_h / 1920.0
    need_scale = (base_w != 1080 or base_h != 1920)
    pb_h = max(4, int(round(6 * sx_scale)))

    # Long videos (>=40s): chunked parallel hardware compositing with per-chunk cache
    if base_dur >= 40.0 and not need_scale:
        if log_cb:
            log_cb(70, "分块并行硬件合成包装层", f"并行合成 {len(valid_events)} 个透明贴片与 S4 字幕...")
        chunk_ovs: List[Dict[str, Any]] = []
        for ev in valid_events:
            mov_p = cache_dir / ev["filename"]
            ov_meta = _read_overlay_meta(mov_p)
            sig_p = Path(f"{mov_p}.sig")
            ov_sig = sig_p.read_text(encoding="utf-8").strip() if sig_p.is_file() else ""
            chunk_ovs.append({
                "path": mov_p,
                "start_s": max(0.0, float(ev.get("start", 0.0))),
                "dur": max(0.2, float(ev.get("dur", 3.4))),
                "x": int(ov_meta.get("x", 0)),
                "y": int(ov_meta.get("y", 0)),
                "sig": ov_sig,
            })
        pb_cfg: Optional[Dict[str, Any]] = None
        if want_progress:
            pb_cfg = (
                {"path": progress_png, "height": pb_h, "total_dur": base_dur}
                if has_progress_png
                else {"height": pb_h, "color": "0xF59E0B@0.92", "total_dur": base_dur}
            )
        composite_chunked_turbo(
            base_video=base_mp4,
            base_dur=base_dur,
            output_mp4=final_mp4,
            cache_dir=cache_dir,
            fps=fps_int,
            overlays=chunk_ovs,
            ass_path=ass_path if Path(ass_path).is_file() else None,
            progress_bar=pb_cfg,
            audio_builder=_build_audio_file,
            mode="master",
            chunk_dur_s=30.0,
            target_w=base_w,
            target_h=base_h,
        )
    else:
        # Short clips (<40s) or non-1080p: single-pass FFmpeg composite (no Pass 1 intermediate file)
        if log_cb:
            log_cb(75, "单遍硬件合成包装层与字幕", f"单遍合成 {len(valid_events)} 个贴片、S4 字幕与 {len(valid_sfx)} 处音效...")
        hw_dec, _ = hw_decode_args({"is_hdr": False}, want_scale_vt=False)
        cmd_sp = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *hw_dec, "-i", str(base_mp4)]
        fc_sp: List[str] = []
        cur_v = "[0:v]"
        idx_in = 1

        for ev in valid_events:
            mov_p = cache_dir / ev["filename"]
            ov_meta = _read_overlay_meta(mov_p)
            ov_x = int(round(int(ov_meta.get("x", 0)) * sx_scale))
            ov_y = int(round(int(ov_meta.get("y", 0)) * sy_scale))
            st_t = max(0.0, float(ev.get("start", 0.0)))
            du_t = max(0.2, float(ev.get("dur", 3.4)))
            if st_t > 0.0:
                cmd_sp.extend(["-itsoffset", f"{st_t:.2f}", "-i", str(mov_p)])
            else:
                cmd_sp.extend(["-i", str(mov_p)])
            src_lbl = f"[{idx_in}:v]"
            if need_scale:
                ow = max(2, int(round(int(ov_meta.get("width", 1080)) * sx_scale)) // 2 * 2)
                oh = max(2, int(round(int(ov_meta.get("height", 1920)) * sy_scale)) // 2 * 2)
                scaled_lbl = f"[ovs_{idx_in}]"
                fc_sp.append(f"[{idx_in}:v]scale={ow}:{oh}{scaled_lbl}")
                src_lbl = scaled_lbl
            nxt_v = f"[vo_{idx_in}]"
            en_t = min(base_dur, st_t + du_t + 0.05)
            fc_sp.append(f"{cur_v}{src_lbl}overlay={ov_x}:{ov_y}:eof_action=pass:enable='between(t,{st_t:.2f},{en_t:.2f})'{nxt_v}")
            cur_v = nxt_v
            idx_in += 1

        if has_progress_png:
            cmd_sp.extend(["-loop", "1", "-t", f"{base_dur:.2f}", "-i", str(progress_png)])
            pb_lbl = f"[{idx_in}:v]"
            if need_scale:
                fc_sp.append(f"[{idx_in}:v]scale={base_w}:{pb_h}[pb_s]")
                pb_lbl = "[pb_s]"
            nxt_v = "[vo_pb]"
            fc_sp.append(f"{cur_v}{pb_lbl}overlay=x='(t/{base_dur:.3f}-1)*W':y=0:shortest=1{nxt_v}")
            cur_v = nxt_v
            idx_in += 1

        escaped_ass = str(ass_path).replace(":", "\\:").replace("'", "\\'")
        if want_progress and not has_progress_png:
            fc_sp.append(
                f"{cur_v}subtitles='{escaped_ass}',"
                f"drawbox=x=0:y=0:w='max(1,floor(iw*t/{base_dur:.3f}))':h={pb_h}:color=0xF59E0B@0.92:t=fill[v_sub]"
            )
        else:
            fc_sp.append(f"{cur_v}subtitles='{escaped_ass}'[v_sub]")

        a_labels = ["[0:a]"]
        for s_idx, sx in enumerate(valid_sfx):
            cmd_sp.extend(["-i", str(sx["file"])])
            ms = int(round(float(sx["start"]) * 1000))
            vol = max(0.05, min(1.0, float(sx.get("volume", 0.25))))
            lbl = f"[sx_{s_idx}]"
            fc_sp.append(f"[{idx_in}:a]adelay={ms}|{ms},volume={vol:.2f}{lbl}")
            a_labels.append(lbl)
            idx_in += 1

        if len(a_labels) > 1:
            fc_sp.append(
                f"{''.join(a_labels)}amix=inputs={len(a_labels)}:duration=first:normalize=0,"
                f"afade=t=out:st={fade_st:.2f}:d=1.8,alimiter=limit=0.80:level=disabled[a_out]"
            )
        else:
            fc_sp.append(f"[0:a]afade=t=out:st={fade_st:.2f}:d=1.8,alimiter=limit=0.80:level=disabled[a_out]")

        cmd_sp.extend([
            "-filter_complex", ";".join(fc_sp),
            "-map", "[v_sub]", "-map", "[a_out]",
            *video_encoder_args("master", fps=fps_int),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(final_mp4),
        ])
        res_sp = subprocess.run(cmd_sp, capture_output=True, text=True)
        if res_sp.returncode != 0:
            raise RuntimeError(f"单遍合片失败: {res_sp.stderr}")

    out_meta = probe_file(final_mp4)
    v_d = float(out_meta.get("video_duration", out_meta["duration"]))
    a_d = float(out_meta.get("audio_duration", 0.0))
    if out_meta.get("has_audio") and abs(v_d - a_d) > 1.0:
        raise RuntimeError(f"成片音画时长不一致（video={v_d:.2f}s vs audio={a_d:.2f}s）")

    return {
        "duration": round(v_d, 2),
        "overlay_count": len(valid_events),
        "sfx_count": len(valid_sfx),
        "overlays_rendered": overlays_rendered,
        "has_progress_bar": has_progress_png or want_progress,
    }


def _merge_intervals(intervals: List[tuple[float, float]]) -> List[tuple[float, float]]:
    if not intervals:
        return []
    ordered = sorted((max(0.0, float(s)), max(0.0, float(e))) for s, e in intervals if e > s)
    merged: List[tuple[float, float]] = []
    for s, e in ordered:
        if not merged or s > merged[-1][1]:
            merged.append((s, e))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
    return merged


def compute_vfx_coverage(
    beats: List[Dict[str, Any]],
    clip_starts: List[float],
    clip_durs: List[float],
    schedule: Dict[str, Any],
    base_dur: float,
) -> Dict[str, float]:
    """Compute merged-interval overlay coverage % and combined VFX+camera-motion coverage %."""
    total = max(0.1, float(base_dur))
    ov_intervals: List[tuple[float, float]] = []
    for ev in schedule.get("events", []):
        st = max(0.0, float(ev.get("start", 0.0)))
        du = max(0.0, float(ev.get("dur", 0.0)))
        ov_intervals.append((st, min(total, st + du)))
    merged_ov = _merge_intervals(ov_intervals)
    ov_sec = sum(e - s for s, e in merged_ov)

    all_intervals = list(merged_ov)
    for idx, b in enumerate(beats):
        if idx >= len(clip_starts) or idx >= len(clip_durs):
            break
        m = str(b.get("motion") or "static").strip()
        has_zoom = b.get("zoom_start") is not None or b.get("zoom_end") is not None or float(b.get("zoom", 1.0) or 1.0) > 1.01
        if m != "static" or has_zoom:
            st = max(0.0, float(clip_starts[idx]))
            ed = min(total, st + float(clip_durs[idx]))
            all_intervals.append((st, ed))
    merged_all = _merge_intervals(all_intervals)
    all_sec = sum(e - s for s, e in merged_all)

    return {
        "duration_s": round(total, 2),
        "overlay_sec": round(ov_sec, 2),
        "overlay_coverage_pct": round(ov_sec / total * 100.0, 1),
        "vfx_and_motion_sec": round(all_sec, 2),
        "vfx_and_motion_pct": round(all_sec / total * 100.0, 1),
    }
