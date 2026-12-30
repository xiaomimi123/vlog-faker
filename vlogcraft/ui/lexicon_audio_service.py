"""Global domain lexicon (homophone corrections + protected words) & BGM/SFX audio asset manager."""

from __future__ import annotations

import difflib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..collect.probe import probe_file
from ..edit.analyze.funasr_engine import DEFAULT_PROTECTED_WORDS
from ..edit.audio.sfx_synth import ensure_sfx_library
from .catalog_service import DEFAULT_SFX
from .workspace_paths import _read_json_safe, get_workspace_root, rel_to_root

AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac"}

LEXICON_CATEGORIES: List[Tuple[str, str]] = [
    ("coffee", "咖啡测评"),
    ("food", "美食横评"),
    ("vlog", "日常 Vlog"),
    ("general", "通用数码/人名"),
]

DEFAULT_LEXICON_CORRECTIONS: List[Dict[str, str]] = [
    {"wrong": "乐赛", "right": "日晒", "category": "coffee"},
    {"wrong": "热晒", "right": "日晒", "category": "coffee"},
    {"wrong": "乐沙", "right": "日晒", "category": "coffee"},
    {"wrong": "液氧", "right": "厌氧", "category": "coffee"},
    {"wrong": "抑养", "right": "厌氧", "category": "coffee"},
    {"wrong": "艳阳", "right": "厌氧", "category": "coffee"},
    {"wrong": "艳氧", "right": "厌氧", "category": "coffee"},
    {"wrong": "密处理", "right": "蜜处理", "category": "coffee"},
    {"wrong": "秘处理", "right": "蜜处理", "category": "coffee"},
    {"wrong": "秘助理", "right": "蜜处理", "category": "coffee"},
    {"wrong": "丝袍", "right": "湿刨", "category": "coffee"},
    {"wrong": "湿袍", "right": "湿刨", "category": "coffee"},
    {"wrong": "忙测", "right": "盲测", "category": "coffee"},
    {"wrong": "蹭豆", "right": "测豆", "category": "coffee"},
    {"wrong": "浅中红", "right": "浅中烘", "category": "coffee"},
    {"wrong": "甜而不野", "right": "甜而不腻", "category": "food"},
    {"wrong": "飞机铁板手", "right": "馡季铁板烧", "category": "food"},
    {"wrong": "菜屁清单", "right": "菜品清单", "category": "food"},
    {"wrong": "小米奥拓", "right": "小米Ultra", "category": "general"},
    {"wrong": "一线卡", "right": "eSIM卡", "category": "general"},
    {"wrong": "iphone", "right": "iPhone", "category": "general"},
    {"wrong": "剁的", "right": "Duo的", "category": "general"},
    {"wrong": "威look", "right": "Vlog", "category": "vlog"},
    {"wrong": "回lock", "right": "Vlog", "category": "vlog"},
]

DEFAULT_TEMPLATE_BGMS: Dict[str, str] = {
    "koubo-review-v4": "library/bgm/bgm_v2_piano_116bpm_360s.wav",
    "daily-vlog-v2": "library/bgm/tianzhen_dj_inst_320s.wav",
    "laoma-vlog": "library/bgm/tianzhen_dj_inst_320s.wav",
    "xusiying-vlog": "library/bgm/coffee_chill_bgm_400s.wav",
}


def _lexicon_path(base: Path) -> Path:
    return base / "library" / "lexicon.json"


def _default_lexicon_doc() -> Dict[str, Any]:
    return {
        "version": "1.0",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "corrections": [dict(x) for x in DEFAULT_LEXICON_CORRECTIONS],
        "protected_words": list(DEFAULT_PROTECTED_WORDS),
        "template_bgm_map": dict(DEFAULT_TEMPLATE_BGMS),
    }


def get_global_lexicon(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Load global homophone corrections, protected words, and template default BGM map."""
    base = get_workspace_root(root)
    p = _lexicon_path(base)
    raw = _read_json_safe(p, None)
    if not isinstance(raw, dict):
        doc = _default_lexicon_doc()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
    else:
        doc = dict(raw)
        if not isinstance(doc.get("corrections"), list):
            doc["corrections"] = [dict(x) for x in DEFAULT_LEXICON_CORRECTIONS]
        if not isinstance(doc.get("protected_words"), list):
            doc["protected_words"] = list(DEFAULT_PROTECTED_WORDS)
        if not isinstance(doc.get("template_bgm_map"), dict):
            doc["template_bgm_map"] = dict(DEFAULT_TEMPLATE_BGMS)

    doc["categories"] = [{"id": cid, "label": lbl} for cid, lbl in LEXICON_CATEGORIES]
    return doc


def save_global_lexicon(root: Optional[Path | str], payload: Dict[str, Any]) -> Dict[str, Any]:
    """Persist updates to `library/lexicon.json`."""
    base = get_workspace_root(root)
    cur = get_global_lexicon(base)
    valid_cats = {cid for cid, _ in LEXICON_CATEGORIES}

    if "corrections" in payload and isinstance(payload["corrections"], list):
        cleaned_corr: List[Dict[str, str]] = []
        seen_wrong = set()
        for item in payload["corrections"]:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                w, r, cat = str(item[0]).strip(), str(item[1]).strip(), "general"
            elif isinstance(item, dict):
                w = str(item.get("wrong") or "").strip()
                r = str(item.get("right") or "").strip()
                cat = str(item.get("category") or "general").strip()
            else:
                continue
            if not w or not r or w == r or w in seen_wrong:
                continue
            if cat not in valid_cats:
                cat = "general"
            seen_wrong.add(w)
            cleaned_corr.append({"wrong": w, "right": r, "category": cat})
        cur["corrections"] = cleaned_corr

    if "protected_words" in payload and isinstance(payload["protected_words"], list):
        cleaned_pw: List[str] = []
        seen_pw = set()
        for w in payload["protected_words"]:
            s = str(w or "").strip()
            if len(s) >= 2 and s not in seen_pw:
                seen_pw.add(s)
                cleaned_pw.append(s)
        cleaned_pw.sort(key=lambda x: (-len(x), x))
        cur["protected_words"] = cleaned_pw

    if "template_bgm_map" in payload and isinstance(payload["template_bgm_map"], dict):
        tmap = dict(cur.get("template_bgm_map") or {})
        for k, v in payload["template_bgm_map"].items():
            ks = str(k or "").strip()
            vs = str(v or "").strip()
            if ks:
                tmap[ks] = vs
        cur["template_bgm_map"] = tmap

    save_doc = {
        "version": str(cur.get("version") or "1.0"),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "corrections": cur["corrections"],
        "protected_words": cur["protected_words"],
        "template_bgm_map": cur["template_bgm_map"],
    }
    p = _lexicon_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(save_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return get_global_lexicon(base)


def get_effective_corrections_and_protected(
    root: Optional[Path | str] = None,
    extra_corrections: Optional[List[List[str]]] = None,
) -> Tuple[List[List[str]], Tuple[str, ...]]:
    """Merge global lexicon rules with any project-specific corrections for FunASR / caption cleaning."""
    lex = get_global_lexicon(root)
    corr_map: Dict[str, str] = {}
    for item in lex.get("corrections") or []:
        if isinstance(item, dict) and item.get("wrong") and item.get("right"):
            corr_map[str(item["wrong"])] = str(item["right"])
    for pair in (extra_corrections or []):
        if isinstance(pair, (list, tuple)) and len(pair) >= 2 and str(pair[0]).strip():
            corr_map[str(pair[0]).strip()] = str(pair[1]).strip()
    merged_corr = [[k, v] for k, v in corr_map.items()]
    pw_set = set(DEFAULT_PROTECTED_WORDS) | {str(w).strip() for w in (lex.get("protected_words") or []) if len(str(w).strip()) >= 2}
    return merged_corr, tuple(sorted(pw_set, key=len, reverse=True))


def get_audio_library(root: Optional[Path | str] = None) -> Dict[str, Any]:
    """Return full BGM & SFX audio catalog with durations, sizes, and template default bindings."""
    base = get_workspace_root(root)
    lex = get_global_lexicon(base)
    tpl_bgm_map: Dict[str, str] = dict(lex.get("template_bgm_map") or {})

    # 1. BGMs
    bgm_dir = base / "library" / "bgm"
    bgms: List[Dict[str, Any]] = []
    if bgm_dir.is_dir():
        for f in sorted(bgm_dir.iterdir()):
            if not f.is_file() or f.name.startswith(".") or f.suffix.lower() not in AUDIO_EXTS:
                continue
            try:
                meta = probe_file(f)
                dur = round(float(meta.get("duration") or 0.0), 1)
            except Exception:
                dur = 0.0
            rel = rel_to_root(f, base)
            bound_tpls = [tid for tid, b_rel in tpl_bgm_map.items() if b_rel == rel]
            bgms.append({
                "name": f.name,
                "rel_path": rel,
                "duration": dur,
                "size_mb": round(f.stat().st_size / 1024 / 1024, 2),
                "bound_templates": bound_tpls,
            })

    # 2. SFX (ensure core SFX exist)
    sfx_dir = ensure_sfx_library(base)
    sfx_labels = {item["file"]: item["label"] for item in DEFAULT_SFX}
    sfx_vols = {item["file"]: item["volume"] for item in DEFAULT_SFX}
    sfx_list: List[Dict[str, Any]] = []
    if sfx_dir.is_dir():
        for f in sorted(sfx_dir.iterdir()):
            if not f.is_file() or f.name.startswith(".") or f.suffix.lower() not in AUDIO_EXTS:
                continue
            try:
                meta = probe_file(f)
                dur = round(float(meta.get("duration") or 0.0), 2)
            except Exception:
                dur = 0.0
            sfx_list.append({
                "name": f.name,
                "label": sfx_labels.get(f.name, f.stem.replace("_", " ")),
                "rel_path": rel_to_root(f, base),
                "duration": dur,
                "volume": sfx_vols.get(f.name, 0.25),
                "size_kb": round(f.stat().st_size / 1024, 1),
            })

    return {
        "lexicon": lex,
        "bgms": bgms,
        "sfx": sfx_list,
        "template_bgm_map": tpl_bgm_map,
    }


def bind_template_default_bgm(
    root: Optional[Path | str],
    template_id: str,
    bgm_rel: str,
) -> Dict[str, Any]:
    """Bind a default instrumental BGM file to an official template ID."""
    tid = str(template_id or "").strip()
    if not tid:
        raise ValueError("模板 ID 不能为空")
    save_global_lexicon(root, {"template_bgm_map": {tid: str(bgm_rel or "").strip()}})
    return get_audio_library(root)


def learn_corrections_from_caption_edits(
    root: Optional[Path | str],
    old_captions: List[Dict[str, Any]],
    new_captions: List[Dict[str, Any]],
    category: str = "general",
) -> List[Dict[str, str]]:
    """Automatically extract compact typo corrections when a user edits subtitles inline, persisting into library/lexicon.json."""
    if not old_captions or not new_captions:
        return []
    base = get_workspace_root(root)
    lex = get_global_lexicon(base)
    existing_corrs = list(lex.get("corrections") or [])
    known_wrong = {str(x.get("wrong") or "") for x in existing_corrs if isinstance(x, dict)}

    learned: List[Dict[str, str]] = []
    # Match captions by similar start timestamp
    for nc in new_captions:
        ntxt = str(nc.get("text") or "").strip()
        if not ntxt:
            continue
        nst = float(nc.get("start") or 0.0)
        best_old = None
        best_dt = 0.55
        for oc in old_captions:
            dt = abs(float(oc.get("start") or 0.0) - nst)
            if dt < best_dt:
                best_dt = dt
                best_old = oc
        if not best_old:
            continue
        otxt = str(best_old.get("text") or "").strip()
        if not otxt or otxt == ntxt:
            continue

        sm = difflib.SequenceMatcher(None, otxt, ntxt)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "replace":
                continue
            w_seg = otxt[i1:i2].strip()
            r_seg = ntxt[j1:j2].strip()
            if not w_seg or not r_seg or w_seg == r_seg:
                continue
            # Expand 1-char CJK replacement to a 2-char phrase using an adjacent matching character
            if len(w_seg) == 1 and len(r_seg) == 1:
                if i2 < len(otxt) and j2 < len(ntxt) and otxt[i2] == ntxt[j2] and not re.match(r"[\s，。！？,.\?!]", otxt[i2]):
                    w_seg = otxt[i1:i2 + 1]
                    r_seg = ntxt[j1:j2 + 1]
                elif i1 > 0 and j1 > 0 and otxt[i1 - 1] == ntxt[j1 - 1] and not re.match(r"[\s，。！？,.\?!]", otxt[i1 - 1]):
                    w_seg = otxt[i1 - 1:i2]
                    r_seg = ntxt[j1 - 1:j2]
            if not (2 <= len(w_seg) <= 5 and 2 <= len(r_seg) <= 8):
                continue
            if re.search(r"[\s，。！？,.\?!]", w_seg):
                continue
            if w_seg in known_wrong:
                continue
            known_wrong.add(w_seg)
            pair = {"wrong": w_seg, "right": r_seg, "category": category}
            existing_corrs.insert(0, pair)
            learned.append(pair)

    if learned:
        save_global_lexicon(base, {"corrections": existing_corrs})
    return learned
