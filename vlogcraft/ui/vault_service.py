"""Cross-batch searchable material & B-Roll/Reaction Vault across library/materials and workspace source dirs."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..collect.probe import probe_file
from .workspace_paths import _read_json_safe, get_workspace_root, rel_to_root, safe_resolve

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v"}
SKIP_SCAN_DIRS = {
    ".git", ".venv", ".venv_asr", ".agents", "__pycache__", "node_modules",
    "library", "output", "vlogcraft", "tests", "docs", "refs", "tools", "bgm", "scripts",
}

PRESET_VAULT_TAGS = [
    "手冲特写",
    "咖啡成品",
    "人物表情包",
    "转场空镜",
    "开箱展示",
    "美食特写",
    "车内镜头",
    "门店门头",
]


def _vault_store_path(base: Path) -> Path:
    return base / "library" / "broll_vault.json"


def _load_vault_store(base: Path) -> Dict[str, Dict[str, Any]]:
    raw = _read_json_safe(_vault_store_path(base), {})
    if isinstance(raw, dict) and isinstance(raw.get("items"), dict):
        return raw["items"]
    return {}


def _save_vault_store(base: Path, items: Dict[str, Dict[str, Any]]) -> None:
    p = _vault_store_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "version": "1.0",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "items": items,
    }
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def _discover_all_material_dirs(base: Path) -> List[Tuple[str, Path]]:
    """Discover both `library/materials/*` batches and workspace raw source directories (e.g. 阮总素材/*)."""
    found: List[Tuple[str, Path]] = []
    seen_resolved = set()

    def _add_dir(label: str, d: Path) -> None:
        res = d.resolve()
        if res in seen_resolved or not d.is_dir():
            return
        vids = [f for f in d.iterdir() if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS]
        if not vids:
            return
        seen_resolved.add(res)
        found.append((label, d))

    mat_root = base / "library" / "materials"
    if mat_root.is_dir():
        for d in sorted(mat_root.iterdir(), key=lambda p: p.name, reverse=True):
            if d.is_dir() and not d.name.startswith("."):
                _add_dir(d.name, d)

    # Also scan top-level and 2nd-level raw material folders (same discovery model as list_source_dirs)
    for d in sorted(base.iterdir(), key=lambda p: p.name):
        if not d.is_dir() or d.name.startswith(".") or d.name in SKIP_SCAN_DIRS:
            continue
        _add_dir(rel_to_root(d, base), d)
        for sub in sorted(d.iterdir(), key=lambda p: p.name, reverse=True):
            if sub.is_dir() and not sub.name.startswith("."):
                _add_dir(rel_to_root(sub, base), sub)

    return found


def _build_global_asr_filename_index(base: Path) -> Dict[str, Dict[str, Any]]:
    """Index clip transcripts from output/*/content_index.json & whisper/funasr JSONs by filename."""
    out_map: Dict[str, Dict[str, Any]] = {}
    out_dir = base / "output"
    if not out_dir.is_dir():
        return out_map

    def _ingest_entries(entries: Any) -> None:
        if not isinstance(entries, list):
            return
        for e in entries:
            if not isinstance(e, dict):
                continue
            fn = str(e.get("filename") or "").strip()
            if not fn:
                continue
            txt = str(e.get("full_text") or "").strip()
            if not txt and isinstance(e.get("segments"), list):
                txt = " ".join(str(s.get("text") or "").strip() for s in e["segments"] if isinstance(s, dict)).strip()
            prev = out_map.get(fn)
            if not prev or len(txt) > len(str(prev.get("full_text") or "")):
                out_map[fn] = {
                    "filename": fn,
                    "duration": float(e.get("duration") or 0.0),
                    "is_hdr": bool(e.get("is_hdr", False)),
                    "full_text": txt,
                }

    for idx_file in sorted(out_dir.glob("*/content_index.json")):
        _ingest_entries(_read_json_safe(idx_file, None))
    return out_map


def _load_batch_index_map(
    base: Path,
    batch_dir: Path,
    global_asr: Dict[str, Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    idx_file = batch_dir / "content_index.json"
    entries = _read_json_safe(idx_file, None)
    if not isinstance(entries, list):
        alt = base / "output" / batch_dir.name / "content_index.json"
        entries = _read_json_safe(alt, None)
    if isinstance(entries, list):
        for e in entries:
            if isinstance(e, dict) and e.get("filename"):
                out[str(e["filename"])] = e
    # Merge fallback transcripts from global output/*/content_index.json
    for fn, g_entry in global_asr.items():
        if fn not in out or not str(out[fn].get("full_text") or "").strip():
            out[fn] = {**(out.get(fn) or {}), **g_entry}
    return out


def search_material_vault(
    root: Optional[Path | str] = None,
    query: str = "",
    category: str = "all",
    batch: str = "all",
    tag: str = "",
    favorites_only: bool = False,
    limit: int = 80,
) -> Dict[str, Any]:
    """Search clips across all `library/materials/*` and workspace raw source dirs by transcript, tags, role, or favorite."""
    base = get_workspace_root(root)
    vault_map = _load_vault_store(base)
    q = str(query or "").strip().lower()
    cat = str(category or "all").strip().lower()
    batch_filter = str(batch or "all").strip()
    tag_filter = str(tag or "").strip()

    all_batches: List[Dict[str, Any]] = []
    matched: List[Dict[str, Any]] = []
    tag_counts: Dict[str, int] = {t: 0 for t in PRESET_VAULT_TAGS}

    total_clips = 0
    indexed_clips = 0
    fav_clips = 0

    global_asr = _build_global_asr_filename_index(base)
    batch_dirs = _discover_all_material_dirs(base)

    for bname, bdir in batch_dirs:
        idx_map = _load_batch_index_map(base, bdir, global_asr)
        tags_map = _read_json_safe(bdir / "clip_tags.json", {}) or {}
        vids = sorted(
            [f for f in bdir.iterdir() if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS],
            key=lambda p: p.name,
        )
        if not vids:
            continue
        all_batches.append({"name": bname, "count": len(vids)})

        for vf in vids:
            total_clips += 1
            rel = rel_to_root(vf, base)
            idx_e = idx_map.get(vf.name, {})
            ctag = tags_map.get(vf.name, {}) if isinstance(tags_map, dict) else {}
            vmeta = vault_map.get(rel, {})

            full_text = str(idx_e.get("full_text") or "").strip()
            if full_text:
                indexed_clips += 1
            is_fav = bool(vmeta.get("favorite", False))
            if is_fav:
                fav_clips += 1

            v_tags = [str(x).strip() for x in (vmeta.get("tags") or []) if str(x).strip()]
            for t in v_tags:
                tag_counts[t] = tag_counts.get(t, 0) + 1

            role = str(ctag.get("role") or ("body" if full_text else "broll"))
            is_dialogue = bool(full_text) or role == "body"
            is_broll = not is_dialogue or role == "broll" or ("转场空镜" in v_tags)
            is_reaction = bool(
                "人物表情包" in v_tags
                or any(k in full_text for k in ("哈哈", "好喝", "难喝", "我的天", "离谱", "惊艳", "封神", "太香"))
            )

            if batch_filter != "all" and bname != batch_filter:
                continue
            if favorites_only and not is_fav:
                continue
            if tag_filter and tag_filter not in v_tags:
                continue
            if cat == "favorite" and not is_fav:
                continue
            if cat == "dialogue" and not is_dialogue:
                continue
            if cat == "broll" and not is_broll:
                continue
            if cat == "reaction" and not is_reaction:
                continue
            if q:
                hay = f"{bname} {vf.name} {full_text} {' '.join(v_tags)} {vmeta.get('note', '')}".lower()
                if q not in hay:
                    continue

            dur = float(idx_e.get("duration") or 0.0)
            is_hdr = bool(idx_e.get("is_hdr", False))
            matched.append({
                "rel_path": rel,
                "batch": bname,
                "filename": vf.name,
                "duration": round(dur, 1),
                "is_hdr": is_hdr,
                "full_text": full_text,
                "role": role,
                "is_dialogue": is_dialogue,
                "is_reaction": is_reaction,
                "favorite": is_fav,
                "tags": v_tags,
                "note": str(vmeta.get("note") or ""),
                "rotate_180": bool(ctag.get("rotate_180", False)),
                "_path": vf,
            })

    matched.sort(key=lambda x: (x["favorite"], bool(x["full_text"]), x["batch"], x["filename"]), reverse=True)
    total_matched = len(matched)
    if limit > 0:
        matched = matched[:limit]

    # Populate missing durations lazily only for the returned page slice (cached via disk ffprobe cache)
    for item in matched:
        vf = item.pop("_path")
        if item["duration"] <= 0.0:
            try:
                pm = probe_file(vf)
                item["duration"] = round(float(pm.get("duration") or 0.0), 1)
                item["is_hdr"] = bool(pm.get("is_hdr", False))
            except Exception:
                pass

    return {
        "summary": {
            "total_clips": total_clips,
            "indexed_clips": indexed_clips,
            "favorite_clips": fav_clips,
            "batch_count": len(all_batches),
            "matched_count": total_matched,
        },
        "batches": all_batches,
        "preset_tags": PRESET_VAULT_TAGS,
        "tag_counts": [{"tag": k, "count": v} for k, v in tag_counts.items()],
        "items": matched,
    }


def save_vault_item(root: Optional[Path | str], payload: Dict[str, Any]) -> Dict[str, Any]:
    """Bookmark or tag a clip inside `library/broll_vault.json`."""
    base = get_workspace_root(root)
    rel_raw = str(payload.get("rel_path") or "").strip()
    if not rel_raw:
        raise ValueError("缺少素材路径 rel_path")
    target = safe_resolve(rel_raw, base)
    if not target.is_file():
        raise FileNotFoundError(f"素材文件不存在: {rel_raw}")
    rel = rel_to_root(target, base)

    store = _load_vault_store(base)
    cur = dict(store.get(rel) or {"favorite": False, "tags": [], "note": ""})
    if "favorite" in payload:
        cur["favorite"] = bool(payload["favorite"])
    if "tags" in payload:
        raw_t = payload["tags"]
        if isinstance(raw_t, str):
            raw_t = [x.strip() for x in re.split(r"[,，\s]+", raw_t) if x.strip()]
        cur["tags"] = list(dict.fromkeys([str(x).strip() for x in (raw_t or []) if str(x).strip()]))
    if "note" in payload:
        cur["note"] = str(payload.get("note") or "").strip()
    cur["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    if not cur["favorite"] and not cur["tags"] and not cur["note"]:
        store.pop(rel, None)
    else:
        store[rel] = cur
    _save_vault_store(base, store)
    return {"ok": True, "rel_path": rel, "item": cur}


def append_vault_clip_to_project(
    root: Optional[Path | str],
    project_id: str,
    payload: Dict[str, Any],
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
) -> Dict[str, Any]:
    """Append a clip from the cross-batch vault directly as a new beat in `project_id`'s script."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"目标项目不存在: {project_id}")

    rel_raw = str(payload.get("rel_path") or "").strip()
    clip_path = safe_resolve(rel_raw, base)
    if not clip_path.is_file():
        raise FileNotFoundError(f"素材不存在: {rel_raw}")
    rel = rel_to_root(clip_path, base)

    try:
        meta = probe_file(clip_path)
        dur = float(meta.get("duration") or 3.0)
    except Exception:
        dur = 3.0

    bundle = bundle_loader(base, project_id)
    script_rel = bundle["project"].get("script_rel")
    script_path = safe_resolve(script_rel, base) if script_rel else (proj_dir / f"{project_id}_script.json")
    script = _read_json_safe(script_path, None) or dict(bundle.get("script") or {"title": project_id, "beats": []})
    beats = list(script.get("beats") or [])

    in_s = max(0.0, float(payload.get("in", 0.0)))
    default_out = min(dur, in_s + 3.5) if not payload.get("keep_audio") else min(dur, in_s + 8.0)
    out_s = min(dur, max(in_s + 0.5, float(payload.get("out", default_out))))

    new_beat: Dict[str, Any] = {
        "src": rel,
        "in": round(in_s, 2),
        "out": round(out_s, 2),
        "speed": float(payload.get("speed", 1.5 if not payload.get("keep_audio") else 1.0)),
        "keep_audio": bool(payload.get("keep_audio", False)),
        "chapter": str(payload.get("chapter") or "素材库补充镜头"),
        "note": str(payload.get("note") or f"从跨批次素材库引用：{clip_path.name}"),
        "effects": [],
    }
    beats.append(new_beat)
    script["beats"] = beats
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "beat_index": len(beats) - 1, "beat_count": len(beats), "bundle": bundle_loader(base, project_id)}
