import base64
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..collect.probe import probe_file
from ..edit.analyze.content_indexer import build_contact_sheets, transcribe_with_whisper_cli
from ..edit.analyze.funasr_engine import transcribe_clips_with_funasr
from ..edit.export.jianying_exporter import export_to_jianying_draft
from ..edit.plan.script_planner import build_timeline_from_script
from ..edit.render.ffmpeg_renderer import COLOR_PROFILES, generate_ass_subtitles, render_timeline
from ..edit.render.overlay_composer import build_overlay_schedule, composite_final_with_overlays
from ..eval.fidelity import evaluate_fidelity
from ..templates.manager import get_template, list_templates

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac"}
SKIP_SCAN_DIRS = {
    ".git", ".venv", ".venv_asr", ".agents", "__pycache__", "node_modules",
    "library", "output", "vlogcraft", "tests", "docs", "refs", "tools", "bgm",
}
SKIP_OUTPUT_DIRS = {"web_render", "jianying_drafts", "m0_smoke", "project_batch_demo"}

DEFAULT_CORRECTIONS: List[List[str]] = [
    ["小米奥拓", "小米Ultra"],
    ["一线卡", "eSIM卡"],
    ["iphone", "iPhone"],
    ["剁的", "Duo的"],
    ["威look", "Vlog"],
    ["回lock", "Vlog"],
    ["飞机铁板手", "馡季铁板烧"],
    ["菜屁清单", "菜品清单"],
]

DEFAULT_DROP_EXACT = {
    "呃", "嗯", "啊", "哎", "羊", "我", "了了", "对", "好", "是", "好吧", "我靠", "不是我",
}

DEFAULT_SFX: List[Dict[str, Any]] = [
    {"file": "whoosh-soft.mp3", "label": "开场 / 白闪转场", "volume": 0.45, "enabled": True},
    {"file": "shutter.mp3", "label": "章节时间地点打卡", "volume": 0.32, "enabled": True},
    {"file": "click.mp3", "label": "倍速胶囊弹出", "volume": 0.28, "enabled": True},
    {"file": "pop-light.mp3", "label": "道具 / 菜品标签", "volume": 0.26, "enabled": True},
    {"file": "sparkle.mp3", "label": "高光吐槽贴纸", "volume": 0.25, "enabled": True},
]

HLG_TONEMAP_FILTER = (
    "zscale=t=linear:npl=100,format=gbrpf32le,"
    "zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
    "zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
)


def get_workspace_root(root: Optional[Path | str] = None) -> Path:
    if root is not None:
        return Path(root).resolve()
    return Path.cwd().resolve()


def safe_resolve(path_input: str | Path, root: Optional[Path | str] = None) -> Path:
    """Resolve a path and ensure it stays strictly inside the workspace root."""
    base = get_workspace_root(root)
    raw = Path(path_input)
    resolved = raw.resolve() if raw.is_absolute() else (base / raw).resolve()
    if not resolved.is_relative_to(base):
        raise PermissionError(f"Access outside workspace root is forbidden: {path_input}")
    return resolved


def rel_to_root(path: Path, root: Optional[Path | str] = None) -> str:
    base = get_workspace_root(root)
    try:
        return str(path.resolve().relative_to(base))
    except ValueError:
        return str(path)


class TaskContext:
    def __init__(self, manager: "TaskManager", task_id: str):
        self._manager = manager
        self.task_id = task_id

    def update(
        self,
        progress: Optional[int] = None,
        step: Optional[str] = None,
        log: Optional[str] = None,
    ) -> None:
        self._manager._update_task(self.task_id, progress=progress, step=step, log=log)


class TaskManager:
    """Thread-safe background task registry for long-running FFmpeg / FunASR jobs."""

    def __init__(self):
        self._lock = threading.Lock()
        self._tasks: Dict[str, Dict[str, Any]] = {}

    def _update_task(
        self,
        task_id: str,
        progress: Optional[int] = None,
        step: Optional[str] = None,
        log: Optional[str] = None,
        status: Optional[str] = None,
        result: Any = None,
        error: Optional[str] = None,
    ) -> None:
        with self._lock:
            t = self._tasks.get(task_id)
            if not t:
                return
            if progress is not None:
                t["progress"] = max(0, min(100, int(progress)))
            if step is not None:
                t["step"] = step
            if log:
                ts = datetime.now().strftime("%H:%M:%S")
                t["logs"].append(f"[{ts}] {log}")
                if len(t["logs"]) > 200:
                    t["logs"] = t["logs"][-200:]
            if status is not None:
                t["status"] = status
            if result is not None:
                t["result"] = result
            if error is not None:
                t["error"] = error
            t["updated_at"] = time.time()

    def submit(self, name: str, fn: Callable[[TaskContext], Any]) -> Dict[str, Any]:
        task_id = uuid.uuid4().hex[:10]
        now = time.time()
        ts = datetime.now().strftime("%H:%M:%S")
        record = {
            "id": task_id,
            "name": name,
            "status": "running",
            "progress": 5,
            "step": "已提交后台队列",
            "logs": [f"[{ts}] 任务启动：{name}"],
            "result": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        with self._lock:
            self._tasks[task_id] = record

        ctx = TaskContext(self, task_id)

        def runner():
            try:
                res = fn(ctx)
                self._update_task(
                    task_id,
                    progress=100,
                    step="已完成",
                    log="任务执行成功",
                    status="done",
                    result=res,
                )
            except Exception as exc:
                self._update_task(
                    task_id,
                    step="执行失败",
                    log=f"错误：{exc}",
                    status="error",
                    error=str(exc),
                )

        th = threading.Thread(target=runner, daemon=True)
        th.start()
        return self.get(task_id)

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            t = self._tasks.get(task_id)
            return json.loads(json.dumps(t)) if t else None

    def list_all(self) -> List[Dict[str, Any]]:
        with self._lock:
            items = sorted(self._tasks.values(), key=lambda x: x["created_at"], reverse=True)
            return json.loads(json.dumps(items[:30]))


TASKS = TaskManager()


# ---------------- DISCOVERY & WORKSPACE OVERVIEW ----------------

def list_source_dirs(root: Optional[Path | str] = None) -> List[Dict[str, Any]]:
    base = get_workspace_root(root)
    res: List[Dict[str, Any]] = []
    for item in sorted(base.iterdir()):
        if not item.is_dir() or item.name.startswith(".") or item.name in SKIP_SCAN_DIRS:
            continue
        clips = [
            f for f in item.iterdir()
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS
        ]
        if clips:
            res.append({
                "name": item.name,
                "rel_path": item.name,
                "clip_count": len(clips),
            })
    return res


def list_material_batches(root: Optional[Path | str] = None) -> List[Dict[str, Any]]:
    base = get_workspace_root(root)
    mat_root = base / "library" / "materials"
    if not mat_root.exists():
        return []
    out: List[Dict[str, Any]] = []
    for d in sorted(mat_root.iterdir(), reverse=True):
        if not d.is_dir() or d.name.startswith("."):
            continue
        clips = [
            f for f in d.iterdir()
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS
        ]
        sheets_dir = d / "sheets"
        sheet_files = sorted(sheets_dir.glob("*.jpg")) if sheets_dir.is_dir() else []
        out.append({
            "name": d.name,
            "clip_count": len(clips),
            "has_index": (d / "content_index.json").is_file(),
            "has_analysis": (d / "analysis.json").is_file(),
            "sheet_count": len(sheet_files),
            "sheets": [rel_to_root(s, base) for s in sheet_files],
        })
    return out


def _pick_first(proj_dir: Path, patterns: List[str], exclude_sub: str = "") -> Optional[Path]:
    for pat in patterns:
        cands = [
            p for p in proj_dir.glob(pat)
            if p.is_file() and (not exclude_sub or exclude_sub not in p.name)
        ]
        if cands:
            cands.sort(key=lambda p: (len(p.name), p.stat().st_mtime), reverse=True)
            return cands[0]
    return None


def _find_project_files(proj_dir: Path) -> Dict[str, Optional[Path]]:
    # Prefer v2 files if present, otherwise newest matching artifact
    script_file = _pick_first(proj_dir, ["*_script.json", "story_script.json"])
    timeline_file = _pick_first(proj_dir, ["*v2_timeline.json", "*_timeline.json", "timeline.json"])
    storyboard_file = _pick_first(proj_dir, ["*_storyboard.md", "storyboard.md"])
    render_meta_file = _pick_first(proj_dir, ["*v2_render_meta.json", "*_render_meta.json", "render_meta.json"])
    base_mp4 = _pick_first(proj_dir, ["*v2_base.mp4", "*_base.mp4", "base.mp4"])
    final_mp4 = _pick_first(proj_dir, ["*v2_final.mp4", "*_final.mp4", "final.mp4"], exclude_sub="_base")
    ass_file = _pick_first(proj_dir, ["*v2.ass", "*.ass"])
    captions_file = _pick_first(proj_dir, ["captions_final.json", "captions.json"])
    cover_clean = _pick_first(proj_dir, ["cover_*final.png", "cover_D1.png", "*cover*.png", "*cover*.jpg"], exclude_sub="safezone")
    cover_safe = _pick_first(proj_dir, ["*safezone.png", "*safezone.jpg"])
    qa_contact = _pick_first(proj_dir, ["qa*_contact.jpg", "qa_contact.jpg"])
    return {
        "script": script_file,
        "timeline": timeline_file,
        "storyboard": storyboard_file,
        "render_meta": render_meta_file,
        "base_mp4": base_mp4,
        "final_mp4": final_mp4,
        "ass": ass_file,
        "captions": captions_file,
        "cover_clean": cover_clean,
        "cover_safe": cover_safe,
        "qa_contact": qa_contact,
    }


HISTORICAL_DRAFT_PATTERNS = (
    "stage", "esim_story", "_v2", "_v3", "v4_plan", "_story",
    "_laoma", "_xusiying", "_test", "_audit", "_polish_lab",
)


def _is_historical_draft(dir_name: str, has_state: bool) -> bool:
    """Distinguish intermediate stage/experiment drafts from full-episode projects."""
    if has_state:
        return False
    low = dir_name.lower()
    if low == "2026-11-21_final":
        return True
    return any(pat in low for pat in HISTORICAL_DRAFT_PATTERNS)


def list_projects(root: Optional[Path | str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
    base = get_workspace_root(root)
    out_root = base / "output"
    if not out_root.exists():
        return []
    batch_counts = {b["name"]: b["clip_count"] for b in list_material_batches(base)}
    projects: List[Dict[str, Any]] = []
    for d in sorted(out_root.iterdir(), reverse=True):
        if not d.is_dir() or d.name.startswith(".") or d.name in SKIP_OUTPUT_DIRS:
            continue
        files = _find_project_files(d)
        state_file = d / "workbench_state.json"
        has_state = state_file.is_file()
        if not any([files["script"], files["timeline"], files["final_mp4"], has_state]):
            continue
        is_archived = _is_historical_draft(d.name, has_state)
        if not include_archived and is_archived:
            continue

        title = d.name
        mat_batch = ""
        if has_state:
            try:
                st = json.loads(state_file.read_text(encoding="utf-8"))
                title = st.get("story", {}).get("title") or title
                mat_batch = st.get("material_batch") or ""
            except Exception:
                pass
        if files["script"]:
            try:
                sc = json.loads(files["script"].read_text(encoding="utf-8"))
                if title == d.name:
                    title = sc.get("title") or title
                if not mat_batch and sc.get("material_dir"):
                    mat_batch = Path(sc["material_dir"]).name
            except Exception:
                pass

        projects.append({
            "id": d.name,
            "title": title,
            "material_batch": mat_batch,
            "material_clip_count": batch_counts.get(mat_batch, 0),
            "has_script": bool(files["script"]),
            "has_base": bool(files["base_mp4"]),
            "has_final": bool(files["final_mp4"]),
            "has_cover": bool(files["cover_clean"]),
            "is_archived": is_archived,
            "has_state": has_state,
            "priority": 1 if files["script"] else 0,
        })
    projects.sort(
        key=lambda p: (
            not p["is_archived"],
            p["has_state"],
            1 if "full_vlog" in p["id"] else 0,
            p["priority"],
            p["id"],
        ),
        reverse=True,
    )
    return projects


def list_bgms(root: Optional[Path | str] = None) -> List[Dict[str, Any]]:
    base = get_workspace_root(root)
    bgm_dir = base / "library" / "bgm"
    if not bgm_dir.exists():
        return []
    cache_file = bgm_dir / ".bgm_cache.json"
    cache: Dict[str, Dict[str, Any]] = {}
    if cache_file.is_file():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    items: List[Dict[str, Any]] = []
    dirty = False
    for f in sorted(bgm_dir.iterdir()):
        if not f.is_file() or f.name.startswith(".") or f.suffix.lower() not in AUDIO_EXTS:
            continue
        mtime = f.stat().st_mtime
        cached = cache.get(f.name)
        if cached and abs(cached.get("mtime", 0) - mtime) < 1e-3:
            dur = cached["duration"]
        else:
            try:
                meta = probe_file(f)
                dur = round(float(meta.get("duration", 0.0)), 2)
            except Exception:
                dur = 0.0
            cache[f.name] = {"mtime": mtime, "duration": dur}
            dirty = True
        items.append({
            "name": f.name,
            "rel_path": rel_to_root(f, base),
            "duration": dur,
            "lufs": -14.0,
        })
    if dirty:
        try:
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return items


def get_workspace_overview(root: Optional[Path | str] = None) -> Dict[str, Any]:
    base = get_workspace_root(root)
    tpls = list_templates(str(base / "library" / "templates"))
    enriched_tpls = []
    for t in tpls:
        item = dict(t)
        try:
            full = get_template(t["id"], base_dir=base / "library" / "templates")
            secs = full.get("structure", {}).get("sections", [])
            hook_s = next((s for s in secs if s.get("role") == "hook"), {})
            body_s = next((s for s in secs if s.get("role") == "body"), {})
            item["hook_p50"] = hook_s.get("shot_len_s", {}).get("p50", 1.2)
            item["body_p50"] = body_s.get("shot_len_s", {}).get("p50", 2.0)
            item["lufs"] = full.get("audio", {}).get("target_lufs", -13.6)
        except Exception:
            item["hook_p50"] = 1.2
            item["body_p50"] = 2.0
            item["lufs"] = -13.6
        enriched_tpls.append(item)

    all_projects = list_projects(base, include_archived=True)
    return {
        "workspace_root": str(base),
        "source_dirs": list_source_dirs(base),
        "batches": list_material_batches(base),
        "projects": [p for p in all_projects if not p["is_archived"]],
        "archived_projects": [p for p in all_projects if p["is_archived"]],
        "templates": enriched_tpls,
        "bgms": list_bgms(base),
        "color_profiles": [
            {"id": "c4_vivid", "name": "C4 鲜活通透（默认）", "desc": "sat 1.22 · con 1.08 · 美食与人像通透立体"},
            {"id": "vlog_warm", "name": "Vlog 暖调基础", "desc": "sat 1.12 · 柔和日常记录"},
            {"id": "appetite_pop", "name": "食欲鲜亮", "desc": "sat 1.24 · 突出菜品与暖色质感"},
            {"id": "fuji_film", "name": "富士胶片微暖", "desc": "轻微曲线对比与胶片色调，适合扫街探店"},
            {"id": "black_gold", "name": "黑金夜景", "desc": "冷暖高反差，适合夜拍与灯光场景"},
        ],
    }


# ---------------- PROJECT BUNDLE LOAD & SAVE ----------------

def _read_json_safe(path: Optional[Path], default: Any = None) -> Any:
    if not path or not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _parse_ass_captions(ass_path: Optional[Path]) -> List[Dict[str, Any]]:
    if not ass_path or not ass_path.is_file():
        return []
    out: List[Dict[str, Any]] = []
    text = ass_path.read_text(encoding="utf-8", errors="ignore")

    def parse_t(ts: str) -> float:
        parts = ts.strip().split(":")
        if len(parts) != 3:
            return 0.0
        return round(int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]), 2)

    for line in text.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(",", 9)
        if len(parts) < 10:
            continue
        style = parts[3].strip()
        if style != "Default":
            continue
        txt = re.sub(r"\{[^}]*\}", "", parts[9]).replace("\\N", " ").strip()
        if not txt:
            continue
        out.append({
            "start": parse_t(parts[1]),
            "end": parse_t(parts[2]),
            "text": txt,
            "sticker": "",
        })
    return out


def _parse_storyboard_md(md_path: Optional[Path]) -> Tuple[str, List[Dict[str, Any]]]:
    if not md_path or not md_path.is_file():
        return "", []
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    synopsis_lines: List[str] = []
    acts: List[Dict[str, Any]] = []
    for line in raw.splitlines():
        s = line.strip()
        if s.startswith(">"):
            synopsis_lines.append(s.lstrip("> ").replace("**", ""))
        elif s.startswith("|") and not s.startswith("|---") and not s.startswith("| 章节"):
            cols = [c.strip().replace("**", "").replace("`", "") for c in s.strip("|").split("|")]
            if len(cols) >= 4:
                acts.append({
                    "name": cols[0],
                    "range": cols[1],
                    "narrative": cols[2],
                    "privacy": cols[3],
                })
    return "\n".join(synopsis_lines).strip(), acts


def _build_acts_from_script(
    script: Dict[str, Any],
    md_acts: List[Dict[str, Any]],
    state_acts_meta: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    beats = script.get("beats", [])
    groups: List[Dict[str, Any]] = []
    by_name: Dict[str, Dict[str, Any]] = {}
    meta_list = state_acts_meta or []
    for idx, b in enumerate(beats):
        ch = b.get("chapter") or "未分组"
        if ch not in by_name:
            st_match = next((m for m in meta_list if m.get("name") == ch), None)
            md_match = next((m for m in md_acts if ch in m["name"] or m["name"] in ch), None)
            meta_src = st_match or md_match or {}
            grp = {
                "name": ch,
                "range": meta_src.get("range", ""),
                "narrative": meta_src.get("narrative", ""),
                "privacy": meta_src.get("privacy", ""),
                "est_dur": 0.0,
                "shots": [],
            }
            by_name[ch] = grp
            groups.append(grp)
        dur = max(0.2, float(b.get("out", 2.0)) - float(b.get("in", 0.0))) / max(0.25, float(b.get("speed", 1.0)))
        by_name[ch]["est_dur"] = round(by_name[ch]["est_dur"] + dur, 2)
        by_name[ch]["shots"].append({
            "beat_idx": idx,
            "src": Path(b.get("src", "")).name,
            "role": b.get("role", "body"),
            "speed": float(b.get("speed", 1.0)),
            "keep_audio": bool(b.get("keep_audio", True)),
            "rotate_180": bool(b.get("rotate_180", False)),
            "mosaic_count": len(b.get("mosaic", [])),
            "note": b.get("note", ""),
            "keep": not bool(b.get("disabled", False)),
        })
    return groups


_WHISPER_HALLUCINATIONS = (
    "谢谢观看", "感谢观看", "谢谢收看", "多谢收看", "请不吝点赞",
    "订阅、转发、打赏支持明镜与点点栏目", "请记住订阅我们的频道",
    "字幕由", "字幕制作", "中文字幕",
    "以下是简体中文日常vlog对话", "保留自然口语和标点", "MING PAO",
)


def _clean_asr_segments(segments: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], str]:
    clean_segs: List[Dict[str, Any]] = []
    for s in segments or []:
        txt = (s.get("text") or "").strip()
        if not txt:
            continue
        if any(h in txt for h in _WHISPER_HALLUCINATIONS) and len(txt) <= 36:
            continue
        clean_segs.append({
            "start": float(s.get("start", 0.0)),
            "end": float(s.get("end", 0.0)),
            "text": txt,
        })
    full_text = " ".join(s["text"] for s in clean_segs).strip()
    return clean_segs, full_text


def _find_cached_asr_map(
    root: Path,
    exclude_batch: str = "",
) -> Tuple[Dict[Tuple[int, int], Dict[str, Any]], Dict[Tuple[str, float], Dict[str, Any]]]:
    by_inode: Dict[Tuple[int, int], Dict[str, Any]] = {}
    by_name_dur: Dict[Tuple[str, float], Dict[str, Any]] = {}
    mat_root = root / "library" / "materials"
    if not mat_root.is_dir():
        return by_inode, by_name_dur

    for bdir in mat_root.iterdir():
        if not bdir.is_dir() or bdir.name == exclude_batch:
            continue
        idx_file = bdir / "content_index.json"
        if not idx_file.is_file():
            continue
        entries = _read_json_safe(idx_file, [])
        if not isinstance(entries, list):
            continue
        for e in entries:
            segs, full_txt = _clean_asr_segments(e.get("segments", []))
            if not full_txt and e.get("full_text"):
                raw_ft = str(e.get("full_text", "")).strip()
                if not any(h in raw_ft for h in _WHISPER_HALLUCINATIONS):
                    full_txt = raw_ft
            if not full_txt:
                continue
            payload = {
                "segments": segs,
                "segment_count": len(segs),
                "full_text": full_txt,
            }
            fname = e.get("filename", "")
            dur_key = (fname, round(float(e.get("duration", 0.0)), 1))
            by_name_dur.setdefault(dur_key, payload)
            fpath = Path(e.get("file", ""))
            if not fpath.is_file() and fname:
                fpath = bdir / fname
            if fpath.is_file():
                try:
                    st = fpath.stat()
                    by_inode.setdefault((st.st_ino, st.st_size), payload)
                except OSError:
                    pass
    return by_inode, by_name_dur


def _backfill_batch_asr_from_cache(root: Path, batch_name: str) -> List[Dict[str, Any]]:
    batch_dir = safe_resolve(f"library/materials/{batch_name}", root)
    idx_file = batch_dir / "content_index.json"
    entries = _read_json_safe(idx_file, None)
    if not isinstance(entries, list) or not entries:
        entries = []
        for f in sorted(batch_dir.iterdir()):
            if not f.is_file() or f.name.startswith(".") or f.suffix.lower() not in VIDEO_EXTS:
                continue
            try:
                meta = probe_file(f)
                dur = round(float(meta.get("duration", 0.0)), 2)
                is_hdr = bool(meta.get("is_hdr", False))
                has_audio = bool(meta.get("has_audio", False))
            except Exception:
                dur, is_hdr, has_audio = 0.0, False, True
            entries.append({
                "index": len(entries) + 1,
                "file": str(f),
                "filename": f.name,
                "duration": dur,
                "is_hdr": is_hdr,
                "has_audio": has_audio,
                "segment_count": 0,
                "full_text": "",
                "segments": [],
            })

    by_inode, by_name_dur = _find_cached_asr_map(root, exclude_batch=batch_name)
    dirty = not idx_file.is_file()
    for e in entries:
        segs, clean_ft = _clean_asr_segments(e.get("segments", []))
        if clean_ft != (e.get("full_text") or "").strip():
            e["segments"] = segs
            e["segment_count"] = len(segs)
            e["full_text"] = clean_ft
            dirty = True
        if e.get("full_text"):
            continue
        fpath = Path(e.get("file", ""))
        if not fpath.is_file():
            fpath = batch_dir / e.get("filename", "")
        cached = None
        if fpath.is_file():
            try:
                st = fpath.stat()
                cached = by_inode.get((st.st_ino, st.st_size))
            except OSError:
                pass
        if not cached:
            cached = by_name_dur.get((e.get("filename", ""), round(float(e.get("duration", 0.0)), 1)))
        if cached:
            e["segments"] = cached["segments"]
            e["segment_count"] = cached["segment_count"]
            e["full_text"] = cached["full_text"]
            dirty = True

    if dirty and entries:
        idx_file.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    return entries


def _extract_topic_hint(texts: List[str], fallback: str) -> str:
    joined = " ".join(texts)
    for kw, label in [
        ("加班", "周日加班"), ("咖啡", "国际咖啡展"), ("杯测", "咖啡杯测"),
        ("医院", "陪爸爸去医院"), ("体检", "医院复查"), ("吃药", "拿药叮嘱"),
        ("会议", "会议"), ("会展", "会展中心"), ("茶", "茶室"),
        ("面", "吃面"), ("饭", "干饭"), ("铁板", "铁板烧"),
        ("车", "乘车出行"), ("eSIM", "办理eSIM"), ("机场", "机场出行"), ("酒店", "酒店"),
    ]:
        if kw in joined:
            return label
    for t in texts:
        clause = re.split(r"[，,。？！?!；;]", t)[0].strip()
        if 3 <= len(clause) <= 10:
            return clause
    return fallback


def _clean_md_inline(s: str) -> str:
    return s.replace("**", "").replace("`", "").strip()


def _resolve_batch_clip_name(raw_name: str, batch_files_map: Dict[str, str]) -> str:
    stem_or_name = _clean_md_inline(raw_name)
    if stem_or_name in batch_files_map:
        return batch_files_map[stem_or_name]
    stem = Path(stem_or_name).stem
    if stem in batch_files_map:
        return batch_files_map[stem]
    return stem_or_name


def _find_storyline_md_files(root: Path, mat_batch: str, proj_dir: Optional[Path] = None) -> List[Path]:
    """Locate curated storyline ledger markdown files for the given material batch."""
    candidates_dirs: List[Path] = []
    if proj_dir and proj_dir.is_dir():
        candidates_dirs.append(proj_dir)
    mat_dir = root / "library" / "materials" / mat_batch
    if mat_dir.is_dir():
        candidates_dirs.append(mat_dir)
        bmeta = _read_json_safe(mat_dir / "batch_meta.json", {}) or {}
        if bmeta.get("source_dir"):
            try:
                sdir = safe_resolve(bmeta["source_dir"], root)
                if sdir.is_dir():
                    candidates_dirs.append(sdir)
            except PermissionError:
                pass

    # Fallback: scan workspace source directories whose video filenames match this batch
    batch_stems = {
        f.stem for f in mat_dir.iterdir()
        if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS
    } if mat_dir.is_dir() else set()

    if batch_stems:
        for d in sorted(root.iterdir()):
            if not d.is_dir() or d.name.startswith(".") or d.name in SKIP_SCAN_DIRS or d in candidates_dirs:
                continue
            md_here = list(d.glob("故事线*.md")) + list(d.glob("*故事梗概*.md"))
            if not md_here:
                continue
            dir_stems = {
                f.stem for f in d.iterdir()
                if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS
            }
            if dir_stems and len(batch_stems & dir_stems) >= max(1, int(len(batch_stems) * 0.4)):
                candidates_dirs.append(d)

    found: List[Path] = []
    seen_names: set[str] = set()
    for d in candidates_dirs:
        mds = sorted(
            [p for p in d.glob("*.md") if ("故事线" in p.name or "故事梗概" in p.name)],
            key=lambda p: p.name,
        )
        for p in mds:
            if p.name not in seen_names:
                found.append(p)
                seen_names.add(p.name)
    return found


def _parse_storyline_ledger_md(
    md_path: Path,
    root: Path,
    batch_files_map: Dict[str, str],
    batch_durations: Dict[str, float],
    tags_map: Dict[str, Any],
) -> Dict[str, Any]:
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    lines = raw.splitlines()
    title = md_path.stem
    meta_line = ""
    sections: List[Dict[str, Any]] = []
    ledger: List[Dict[str, Any]] = []
    editing_notes: List[str] = []

    mode = ""
    cur_sec: Optional[Dict[str, Any]] = None

    for ln in lines:
        s = ln.strip()
        if not s or s == "---":
            continue
        if s.startswith("# ") and not title_found_flag(lines, s):
            pass
        if s.startswith("# "):
            title = _clean_md_inline(s[2:])
            continue
        if s.startswith("拍摄日期：") or s.startswith("拍摄时间："):
            meta_line = _clean_md_inline(s)
            continue
        if s.startswith("## "):
            h2 = _clean_md_inline(s[3:])
            if "故事梗概" in h2 or h2.startswith("一、"):
                mode = "sec"
            elif "台账" in h2 or "明细表" in h2 or h2.startswith("二、"):
                mode = "table"
            elif "要点" in h2 or "提醒" in h2 or h2.startswith("三、"):
                mode = "notes"
            continue

        if mode == "sec":
            if s.startswith("### "):
                heading = _clean_md_inline(s[4:])
                m_rng = re.search(r"[（(]([^（）()]*IMG_[^（）()]+)[）)]$", heading)
                rng = m_rng.group(1) if m_rng else ""
                clean_head = re.sub(r"[（(][^（）()]*IMG_[^（）()]+[）)]$", "", heading).strip()
                cur_sec = {"name": clean_head, "range": rng, "bullets": [], "narrative": ""}
                sections.append(cur_sec)
            elif s.startswith("- ") and cur_sec is not None:
                cur_sec["bullets"].append(_clean_md_inline(s[2:]))
        elif mode == "table" and s.startswith("|"):
            if s.startswith("|---") or s.startswith("| :---") or s.startswith("| 编号"):
                continue
            cols = [_clean_md_inline(c) for c in s.strip("|").split("|")]
            if len(cols) >= 7:
                no, raw_fn, dur_s, ctype, visual, dialogue, advice = cols[:7]
                resolved_fn = _resolve_batch_clip_name(raw_fn, batch_files_map)
                is_video = Path(resolved_fn).suffix.lower() in VIDEO_EXTS
                is_drop = (
                    advice.startswith("剔除")
                    or "废片" in ctype
                    or "(NG)" in ctype
                    or ctype.startswith("NG")
                    or not is_video
                )
                is_opt = (not is_drop) and advice.startswith("备选")
                status = "drop" if is_drop else ("optional" if is_opt else "keep")
                real_dur = batch_durations.get(resolved_fn)
                if not real_dur:
                    m_d = re.search(r"([\d.]+)\s*s", dur_s)
                    real_dur = float(m_d.group(1)) if m_d else 0.0
                tinfo = tags_map.get(resolved_fn, {})
                ledger.append({
                    "no": no,
                    "filename": resolved_fn,
                    "duration": round(float(real_dur), 2),
                    "duration_str": dur_s,
                    "clip_type": ctype,
                    "visual": visual,
                    "dialogue": dialogue,
                    "advice": advice,
                    "status": status,
                    "keep": status != "drop",
                    "rotate_180": bool(tinfo.get("rotate_180", False)),
                    "privacy": bool(tinfo.get("privacy", False)) or ("打码" in advice),
                })
        elif mode == "notes":
            if re.match(r"^\d+\.\s+", s) or s.startswith("- "):
                editing_notes.append(_clean_md_inline(re.sub(r"^\d+\.\s+|^-\s+", "", s)))

    for sec in sections:
        sec["narrative"] = "\n".join(sec["bullets"])

    # Auto-disable secondary mutually-exclusive alternatives (e.g. "与 0116 二选一")
    kept_by_stem = {Path(r["filename"]).stem: r for r in ledger if r.get("keep")}
    for r in ledger:
        if not r.get("keep"):
            continue
        adv = r.get("advice", "")
        if "二选一" not in adv:
            continue
        m_ref = re.search(r"与\s*(?:IMG_)?(\d{3,5})\s*二选一", adv)
        ref_exists = False
        if m_ref:
            ref_num = m_ref.group(1)
            cur_stem = Path(r["filename"]).stem
            ref_exists = any(
                stem != cur_stem
                and (stem == ref_num or stem.endswith(f"_{ref_num}") or stem.endswith(ref_num))
                and kept_r.get("keep")
                for stem, kept_r in kept_by_stem.items()
            )
        if ref_exists or ("备选 B" in adv or "口播 B" in adv):
            r["status"] = "optional"
            r["keep"] = False

    # Short label for storyline switcher
    label = title.split("Vlog")[0].strip().rstrip("·").strip() or md_path.stem
    dropped_clips = [
        {"src": r["filename"], "reason": f"{r['clip_type']}：{r['visual'][:40]}", "action": r["advice"] or "剔除"}
        for r in ledger if r["status"] == "drop"
    ]

    # Pick candidate hook
    hook = ""
    for r in ledger:
        if any(k in r["advice"] for k in ("笑点", "核弹", "Hook", "核心开场", "必留")):
            m_q = re.search(r"“([^”]{6,28})”", r["dialogue"])
            if m_q:
                hook = m_q.group(1)
                break
    if not hook and sections:
        hook = sections[0]["name"]

    synopsis_parts = [meta_line] if meta_line else []
    for sec in sections:
        rng_txt = f"（{sec['range']}）" if sec["range"] else ""
        synopsis_parts.append(f"【{sec['name']}{rng_txt}】\n" + "\n".join(f"- {b}" for b in sec["bullets"]))

    return {
        "id": md_path.stem,
        "label": label,
        "title": title,
        "meta_line": meta_line,
        "source_md": rel_to_root(md_path, root),
        "hook": hook,
        "synopsis": "\n\n".join(synopsis_parts).strip(),
        "sections": sections,
        "ledger": ledger,
        "editing_notes": editing_notes,
        "dropped_clips": dropped_clips,
    }


def title_found_flag(lines: List[str], s: str) -> bool:
    return False


def _match_section_for_clip(filename: str, sections: List[Dict[str, Any]]) -> str:
    stem = Path(filename).stem
    m_num = re.search(r"(\d+)$", stem)
    num = int(m_num.group(1)) if m_num else None
    for sec in sections:
        rng = sec.get("range", "")
        nums = [int(x) for x in re.findall(r"(?:IMG_)?(\d{3,5})", rng)]
        if num is not None and len(nums) >= 2 and nums[0] <= num <= nums[-1]:
            return sec["name"]
        if stem in rng:
            return sec["name"]
    return sections[0]["name"] if sections else "日常主体"


def _clean_story_title(title: str) -> str:
    cleaned = re.sub(r"\s*故事梗概与(?:全量)?台账\s*$", "", str(title or "")).strip()
    return cleaned or str(title or "")


def _parse_trim_from_advice(advice: str, full_dur: float, speed: float) -> Tuple[float, float]:
    """Parse trim window or target duration hints from ledger advice."""
    dur = max(0.8, float(full_dur))
    spd = max(0.5, float(speed))
    adv = str(advice or "")

    # 1. Explicit slice range like "0-20s" or "6–14s" (distinguished from target durations like "取 3–4s" / "压缩到 ~55–65s")
    m_rng = re.search(r"`?(\d+(?:\.\d+)?)\s*[–\-~]\s*(\d+(?:\.\d+)?)s", adv)
    if m_rng:
        prefix_ctx = adv[max(0, m_rng.start() - 12):m_rng.start()]
        s0 = float(m_rng.group(1))
        e0 = float(m_rng.group(2))
        is_approx = bool(re.search(r"(?:压缩到|约|大概)\s*~?\s*$", prefix_ctx))
        is_explicit = (
            s0 == 0.0
            or bool(re.search(r"(?:中段|截|片段|第)", prefix_ctx))
            or ((e0 - s0) >= 4.0 and not bool(re.search(r"(?:取|备选|保留)\s*$", prefix_ctx)))
        )
        if not is_approx and is_explicit and e0 > s0 + 0.5 and e0 <= dur + 0.5:
            return round(s0, 2), round(min(dur, e0), 2)

    # 2. Tail slice like "保留后 8s" / "尾段 3s"
    m_tail = re.search(r"(?:保留后|尾段)\s*(\d+(?:\.\d+)?)\s*s", adv)
    if m_tail:
        span = min(dur, float(m_tail.group(1)) * spd)
        return round(max(0.0, dur - span), 2), round(dur, 2)

    # 3. Head slice like "取前 2s" / "前 8s"
    m_head = re.search(r"(?:取前|前)\s*(\d+(?:\.\d+)?)\s*s", adv)
    if m_head:
        span = min(dur, float(m_head.group(1)) * spd)
        return 0.0, round(max(0.8, span), 2)

    # 4. Target duration like "取 3–4s" / "保留 2.5s" / "备选 2s"
    m_dur_rng = re.search(r"(?:保留|取|备选)\s*(\d+(?:\.\d+)?)\s*(?:[–\-~]\s*(\d+(?:\.\d+)?))?\s*s", adv)
    if m_dur_rng:
        lo = float(m_dur_rng.group(1))
        hi = float(m_dur_rng.group(2)) if m_dur_rng.group(2) else lo
        target_src = ((lo + hi) / 2.0) * spd
        if target_src < dur - 0.6:
            start_s = round(max(0.0, (dur - target_src) * 0.25), 2)
            end_s = round(min(dur, start_s + max(1.0, target_src)), 2)
            return start_s, end_s

    return 0.0, round(dur, 2)


def _snap_trim_to_speech_bounds(
    start_s: float,
    end_s: float,
    dur: float,
    segments: List[Dict[str, Any]],
) -> Tuple[float, float]:
    """Snap a dialogue clip's trim window to natural ASR speech boundaries without clipping words."""
    valid = []
    for seg in (segments or []):
        try:
            s0 = float(seg.get("start", 0.0))
            e0 = float(seg.get("end", s0))
            if e0 > s0 + 0.08:
                valid.append((s0, e0))
        except (TypeError, ValueError):
            continue
    if not valid:
        return round(start_s, 2), round(end_s, 2)

    valid.sort(key=lambda x: x[0])
    is_trimmed = (start_s > 0.05) or (end_s < dur - 0.05)
    if is_trimmed:
        overlapping = [v for v in valid if v[1] > start_s + 0.35 and v[0] < end_s - 0.35]
        if not overlapping:
            mid = (start_s + end_s) / 2.0
            closest = min(valid, key=lambda v: abs(((v[0] + v[1]) / 2.0) - mid))
            overlapping = [closest]
        snapped_in = max(0.0, overlapping[0][0] - 0.22)
        snapped_out = min(dur, overlapping[-1][1] + 0.28)
        if snapped_out - snapped_in >= 0.8:
            return round(snapped_in, 2), round(snapped_out, 2)
        return round(start_s, 2), round(end_s, 2)

    # Full clip kept: trim excessive leading/trailing silence (>1.8s)
    new_in = start_s
    new_out = end_s
    if valid[0][0] > 1.8:
        new_in = max(0.0, valid[0][0] - 0.35)
    if dur - valid[-1][1] > 1.8:
        new_out = min(dur, valid[-1][1] + 0.35)
    if new_out - new_in >= 0.8:
        return round(new_in, 2), round(new_out, 2)
    return round(start_s, 2), round(end_s, 2)


def _build_beats_from_storyline(
    storyline: Dict[str, Any],
    entries_by_file: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    ledger = storyline.get("ledger", [])
    sections = storyline.get("sections", [])
    video_rows = [r for r in ledger if Path(r.get("filename", "")).suffix.lower() in VIDEO_EXTS and r.get("duration", 0) > 0]
    if not video_rows:
        return []

    beats: List[Dict[str, Any]] = []
    # Pick up to 3 hook highlights from kept rows
    hook_rows = [r for r in video_rows if r.get("keep") and any(k in r.get("advice", "") for k in ("笑点", "核弹", "核心", "必留", "高颜值", "保留"))]
    picks = [hook_rows[0], hook_rows[len(hook_rows) // 2], hook_rows[-1]] if len(hook_rows) >= 3 else video_rows[:3]
    for hi, hr in enumerate(picks):
        d = float(hr.get("duration", 3.0))
        h_in = round(min(max(0.0, d * 0.2), max(0.0, d - 1.5)), 2)
        h_out = round(min(d, h_in + 1.5), 2)
        beats.append({
            "chapter": "全篇统一片头（Hook 快切）",
            "chapter_start": hi == 0,
            "role": "hook",
            "src": hr["filename"],
            "in": h_in,
            "out": max(round(h_in + 0.8, 2), h_out),
            "speed": 1.33,
            "dialogue": False,
            "keep_audio": False,
            "rotate_180": bool(hr.get("rotate_180", False)),
            "motion": "static",
            "transition": "cut",
            "note": f"开场快切 {hi + 1}：{hr.get('visual', hr['filename'])[:24]}",
        })

    prev_ch = ""
    for r in video_rows:
        ch = _match_section_for_clip(r["filename"], sections)
        is_ch_start = ch != prev_ch
        prev_ch = ch
        adv = r.get("advice", "")
        ctype = r.get("clip_type", "")
        m_spd = re.search(r"([\d.]+)\s*x", adv)
        spd = float(m_spd.group(1)) if m_spd else (1.5 if "空镜" in ctype else 1.05)
        spd = max(0.5, min(4.0, spd))
        is_broll = ("静音" in adv) or ("空镜" in ctype and "对话" not in ctype and "自述" not in ctype)
        want_ambient_audio = (
            "静音" not in adv
            and (
                any(k in adv for k in ("留少许现场", "现场鼓声", "保留原声", "留原声", "留现场声"))
                or any(k in str(r.get("dialogue", "")) for k in ("非洲鼓声", "鼓点", "欢呼声", "现场歌舞"))
            )
        )
        keep_audio = (not is_broll) or want_ambient_audio
        if want_ambient_audio and not m_spd:
            spd = 1.0
        c_in, c_out = _parse_trim_from_advice(adv, float(r["duration"]), spd)
        if not is_broll and keep_audio and entries_by_file:
            segs = entries_by_file.get(r["filename"], {}).get("segments", [])
            c_in, c_out = _snap_trim_to_speech_bounds(c_in, c_out, float(r["duration"]), segs)
        rot_hint = adv + " " + str(r.get("visual", ""))
        is_rot = bool(r.get("rotate_180", False)) or any(k in rot_hint for k in ("倒置", "倒拍", "180", "翻转"))
        beats.append({
            "chapter": ch,
            "chapter_start": is_ch_start,
            "role": "body",
            "src": r["filename"],
            "in": c_in,
            "out": c_out,
            "speed": spd,
            "dialogue": not is_broll,
            "keep_audio": keep_audio,
            "rotate_180": is_rot,
            "disabled": not bool(r.get("keep", True)),
            "motion": "static",
            "transition": "fadewhite" if is_ch_start else ("dissolve" if is_broll else "cut"),
            "note": f"{ctype}：{r.get('visual', '')[:28]}",
        })
    return beats


def generate_story_outline_for_project(
    root: Optional[Path | str],
    project_id: str,
    overwrite_script: bool = True,
    active_storyline_idx: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate multi-storyline outlines (from curated .md ledgers or date clustering) for a batch."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    files = _find_project_files(proj_dir)
    state = _read_json_safe(proj_dir / "workbench_state.json", {}) or {}
    script = _read_json_safe(files["script"], {}) or {}

    mat_dir_str = state.get("material_batch") or script.get("material_dir", "")
    mat_batch = Path(mat_dir_str).name if mat_dir_str else ""
    if not mat_batch:
        raise ValueError("当前项目未绑定素材批次")

    mat_dir = safe_resolve(f"library/materials/{mat_batch}", base)
    entries = _backfill_batch_asr_from_cache(base, mat_batch)
    if not entries:
        raise ValueError(f"素材批次 {mat_batch} 下暂无可用视频")

    tags_map = _read_json_safe(mat_dir / "clip_tags.json", {}) or {}
    batch_files_map: Dict[str, str] = {}
    batch_durations: Dict[str, float] = {}
    for e in entries:
        fn = e["filename"]
        batch_files_map[fn] = fn
        batch_files_map[Path(fn).stem] = fn
        batch_durations[fn] = float(e.get("duration", 0.0))

    # 1. Prefer curated storyline .md ledgers when present (e.g. 故事线A & 故事线B)
    md_files = _find_storyline_md_files(base, mat_batch, proj_dir=proj_dir)
    storylines: List[Dict[str, Any]] = []
    if md_files:
        for md_p in md_files:
            sl = _parse_storyline_ledger_md(md_p, base, batch_files_map, batch_durations, tags_map)
            if sl["sections"] or sl["ledger"]:
                storylines.append(sl)

    # 2. Fallback: build storylines automatically by shooting date & time gaps
    if not storylines:
        enriched: List[Dict[str, Any]] = []
        for e in entries:
            fname = e["filename"]
            fpath = mat_dir / fname
            try:
                mtime = fpath.stat().st_mtime if fpath.is_file() else 0.0
            except OSError:
                mtime = 0.0
            dt = datetime.fromtimestamp(mtime) if mtime > 0 else datetime.now()
            _, clean_txt = _clean_asr_segments(e.get("segments", []))
            if not clean_txt and e.get("full_text"):
                raw_ft = str(e.get("full_text", "")).strip()
                if not any(h in raw_ft for h in _WHISPER_HALLUCINATIONS):
                    clean_txt = raw_ft
            tinfo = tags_map.get(fname, {})
            enriched.append({
                **e,
                "mtime": mtime,
                "dt": dt,
                "clean_text": clean_txt,
                "rotate_180": bool(tinfo.get("rotate_180", False)),
                "privacy": bool(tinfo.get("privacy", False)),
                "cover_candidate": bool(tinfo.get("cover_candidate", False)),
            })
        enriched.sort(key=lambda x: (x["mtime"], x["filename"]))

        day_groups: List[List[Dict[str, Any]]] = []
        for c in enriched:
            if not day_groups or c["dt"].date() != day_groups[-1][0]["dt"].date():
                day_groups.append([c])
            else:
                day_groups[-1].append(c)

        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for di, dclips in enumerate(day_groups):
            tag_let = letters[di] if di < len(letters) else str(di + 1)
            day_str = dclips[0]["dt"].strftime("%m月%d日")
            clusters: List[List[Dict[str, Any]]] = []
            for c in dclips:
                if float(c["duration"]) < 1.2 and len(c["clean_text"]) < 3:
                    continue
                if not clusters or abs(c["mtime"] - clusters[-1][-1]["mtime"]) >= 600:
                    clusters.append([c])
                else:
                    clusters[-1].append(c)
            if len(clusters) == 1 and len(dclips) > 16:
                chunk_sz = max(8, (len(dclips) + 3) // 4)
                valid_d = [c for c in dclips if not (float(c["duration"]) < 1.2 and len(c["clean_text"]) < 3)]
                clusters = [valid_d[i:i + chunk_sz] for i in range(0, len(valid_d), chunk_sz)]

            sections: List[Dict[str, Any]] = []
            for si, cl in enumerate(clusters, 1):
                texts = [c["clean_text"] for c in cl if len(c["clean_text"]) >= 3]
                topic = _extract_topic_hint(texts, f"第{si}段记录")
                tspan = f"{cl[0]['dt'].strftime('%H:%M')} – {cl[-1]['dt'].strftime('%H:%M')}"
                rng = f"{Path(cl[0]['filename']).stem} ~ {Path(cl[-1]['filename']).stem}"
                bullets = [f"「{c['clean_text'][:36]}」（{c['filename']}）" for c in cl if len(c["clean_text"]) >= 3][:4]
                if not bullets:
                    bullets = [f"共 {len(cl)} 条环境与过场空镜"]
                sections.append({
                    "name": f"{si}. {tspan} {topic}",
                    "range": rng,
                    "bullets": bullets,
                    "narrative": "\n".join(bullets),
                })

            ledger: List[Dict[str, Any]] = []
            dropped_clips: List[Dict[str, str]] = []
            for idx_r, c in enumerate(dclips, 1):
                dur = float(c["duration"])
                has_sp = len(c["clean_text"]) >= 3
                is_short = dur < 1.2 and not has_sp
                status = "drop" if is_short else "keep"
                ctype = "冗余废片" if is_short else ("口播对话" if has_sp else "动作空镜")
                advice = "剔除（<1.2s 无有效人声）" if is_short else ("保留" if has_sp else "保留（静音 1.5x–2.0x）")
                if is_short:
                    dropped_clips.append({"src": c["filename"], "reason": f"时长仅 {dur}s 且无口播", "action": "建议剔除"})
                ledger.append({
                    "no": f"{idx_r:02d}",
                    "filename": c["filename"],
                    "duration": round(dur, 2),
                    "duration_str": f"{dur}s",
                    "clip_type": ctype,
                    "visual": f"实拍素材 {c['filename']}",
                    "dialogue": c["clean_text"] or "环境音",
                    "advice": advice,
                    "status": status,
                    "keep": status != "drop",
                    "rotate_180": c["rotate_180"],
                    "privacy": c["privacy"],
                })

            tot_min = round(sum(float(c["duration"]) for c in dclips) / 60.0, 1)
            main_topic = _extract_topic_hint([c["clean_text"] for c in dclips if c["clean_text"]], "日常记录")
            label = f"故事线 {tag_let} · {day_str} {main_topic}"
            syn = f"拍摄日期：{dclips[0]['dt'].strftime('%Y-%m-%d')}（{dclips[0]['dt'].strftime('%H:%M')}–{dclips[-1]['dt'].strftime('%H:%M')}） | 素材总量：{len(dclips)} 条（共 {tot_min} 分钟）\n\n" + "\n\n".join(
                f"【{s['name']}（{s['range']}）】\n" + "\n".join(f"- {b}" for b in s["bullets"]) for s in sections
            )
            hook_cand = next((c["clean_text"][:28] for c in dclips if len(c["clean_text"]) >= 6), "")
            storylines.append({
                "id": f"storyline_{tag_let.lower()}",
                "label": label,
                "title": f"{label} Vlog",
                "meta_line": f"拍摄日期：{dclips[0]['dt'].strftime('%Y-%m-%d')} | 素材总量：{len(dclips)} 条（共 {tot_min} 分钟）",
                "source_md": None,
                "hook": hook_cand,
                "synopsis": syn,
                "sections": sections,
                "ledger": ledger,
                "editing_notes": [
                    f"可直接剔除的极短废片：{len(dropped_clips)} 条" if dropped_clips else "本故事线暂无不足 1.2s 的废片",
                    "建议保留结构空镜并设 1.5x–2.0x 静音配 BGM，确保空间衔接连贯。",
                ],
                "dropped_clips": dropped_clips,
            })

    cur_idx = active_storyline_idx if active_storyline_idx is not None else int(state.get("active_storyline_idx", 0))
    cur_idx = max(0, min(len(storylines) - 1, cur_idx))
    active_sl = storylines[cur_idx]

    existing_title = state.get("story", {}).get("title", "")
    final_title = active_sl["title"]
    if len(storylines) == 1 and existing_title and not existing_title.endswith("日常 Vlog"):
        final_title = existing_title

    entries_by_file = {e["filename"]: e for e in entries}
    beats = _build_beats_from_storyline(active_sl, entries_by_file=entries_by_file)
    if overwrite_script or not script.get("beats"):
        script_path = files["script"] or (proj_dir / f"{project_id}_script.json")
        script_data = {
            "title": final_title,
            "material_dir": f"library/materials/{mat_batch}",
            "beats": beats,
        }
        script_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")

    acts_meta = [
        {
            "name": sec["name"],
            "range": sec.get("range", ""),
            "narrative": sec.get("narrative", ""),
            "privacy": "",
        }
        for sec in active_sl.get("sections", [])
    ]

    clean_title = _clean_story_title(final_title)
    _save_state_patch(proj_dir, {
        "active_storyline_idx": cur_idx,
        "storylines": storylines,
        "story": {
            "title": final_title,
            "hook": active_sl["hook"],
            "synopsis": active_sl["synopsis"],
            "acts_meta": acts_meta,
            "dropped_clips": active_sl.get("dropped_clips", []),
        },
        "visual": {
            "intro_title": clean_title,
        },
        "cover": {
            "headline": active_sl["hook"] or clean_title,
        },
    })
    bundle = load_project_bundle(base, project_id)
    save_story_outline(base, project_id, {
        "title": final_title,
        "hook": active_sl["hook"],
        "synopsis": active_sl["synopsis"],
        "acts": bundle["story"]["acts"],
        "dropped_clips": active_sl.get("dropped_clips", []),
        "template_id": bundle["project"]["template_id"],
    })
    return load_project_bundle(base, project_id)


def select_project_storyline(root: Optional[Path | str], project_id: str, storyline_idx: int) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    files = _find_project_files(proj_dir)
    state = _read_json_safe(proj_dir / "workbench_state.json", {}) or {}
    storylines = state.get("storylines", [])
    if not storylines:
        return generate_story_outline_for_project(base, project_id, overwrite_script=True, active_storyline_idx=storyline_idx)

    idx = max(0, min(len(storylines) - 1, int(storyline_idx)))
    sl = storylines[idx]
    mat_batch = state.get("material_batch") or ""
    entries_by_file = {}
    if mat_batch:
        idx_entries = _read_json_safe(base / "library" / "materials" / mat_batch / "content_index.json", []) or []
        entries_by_file = {e["filename"]: e for e in idx_entries if isinstance(e, dict) and e.get("filename")}
    beats = _build_beats_from_storyline(sl, entries_by_file=entries_by_file)
    script_path = files["script"] or (proj_dir / f"{project_id}_script.json")
    script_path.write_text(json.dumps({
        "title": sl["title"],
        "material_dir": f"library/materials/{mat_batch}",
        "beats": beats,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    acts_meta = [
        {"name": sec["name"], "range": sec.get("range", ""), "narrative": sec.get("narrative", ""), "privacy": ""}
        for sec in sl.get("sections", [])
    ]
    clean_title = _clean_story_title(sl["title"])
    _save_state_patch(proj_dir, {
        "active_storyline_idx": idx,
        "story": {
            "title": sl["title"],
            "hook": sl.get("hook", ""),
            "synopsis": sl.get("synopsis", ""),
            "acts_meta": acts_meta,
            "dropped_clips": sl.get("dropped_clips", []),
        },
        "visual": {
            "intro_title": clean_title,
        },
        "cover": {
            "headline": sl.get("hook") or clean_title,
        },
    })
    return load_project_bundle(base, project_id)


def split_storyline_to_project(
    root: Optional[Path | str],
    project_id: str,
    storyline_idx: int,
    new_project_name: Optional[str] = None,
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    src_bundle = load_project_bundle(base, project_id)
    storylines = src_bundle["story"].get("storylines", [])
    if not storylines:
        raise ValueError("当前项目暂无可拆分的故事线")
    idx = max(0, min(len(storylines) - 1, int(storyline_idx)))
    sl = storylines[idx]

    raw_name = new_project_name or f"{project_id}_line{idx + 1}"
    clean_id = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "_", raw_name.strip())
    new_dir = safe_resolve(f"output/{clean_id}", base)
    new_dir.mkdir(parents=True, exist_ok=True)

    mat_batch = src_bundle["project"]["material_batch"]
    entries_by_file = {}
    if mat_batch:
        idx_entries = _read_json_safe(base / "library" / "materials" / mat_batch / "content_index.json", []) or []
        entries_by_file = {e["filename"]: e for e in idx_entries if isinstance(e, dict) and e.get("filename")}
    beats = _build_beats_from_storyline(sl, entries_by_file=entries_by_file)
    (new_dir / f"{clean_id}_script.json").write_text(json.dumps({
        "title": sl["title"],
        "material_dir": f"library/materials/{mat_batch}",
        "beats": beats,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    acts_meta = [
        {"name": sec["name"], "range": sec.get("range", ""), "narrative": sec.get("narrative", ""), "privacy": ""}
        for sec in sl.get("sections", [])
    ]
    state_payload = {
        "template_id": src_bundle["project"]["template_id"],
        "material_batch": mat_batch,
        "active_storyline_idx": 0,
        "storylines": [sl],
        "story": {
            "title": sl["title"],
            "hook": sl.get("hook", ""),
            "synopsis": sl.get("synopsis", ""),
            "acts_meta": acts_meta,
            "dropped_clips": sl.get("dropped_clips", []),
        },
        "audio": src_bundle["audio"],
        "visual": {**src_bundle["visual"], "intro_title": sl["title"]},
        "captions": [],
        "corrections": src_bundle["corrections"],
        "sfx": src_bundle["sfx"],
        "cover": {**src_bundle["cover"], "headline": sl.get("hook") or sl["title"]},
        "qa": {"checks": {"v_contact": False, "v_mosaic": False, "v_rotate": False, "a_intro": False, "a_dialogue": False, "a_outro": False}, "metrics": {}},
    }
    (new_dir / "workbench_state.json").write_text(json.dumps(state_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return load_project_bundle(base, clean_id)


def create_project(
    root: Optional[Path | str],
    project_name: str,
    batch_name: str,
    template_id: str = "laoma-vlog",
    title: str = "",
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    clean_id = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "_", project_name.strip())
    if not clean_id:
        raise ValueError("项目名称不能为空")
    proj_dir = safe_resolve(f"output/{clean_id}", base)
    proj_dir.mkdir(parents=True, exist_ok=True)

    mat_dir = safe_resolve(f"library/materials/{batch_name}", base)
    if not mat_dir.is_dir():
        mat_dir.mkdir(parents=True, exist_ok=True)

    proj_title = title.strip() or f"{clean_id} 日常 Vlog"
    script_path = proj_dir / f"{clean_id}_script.json"
    if not script_path.is_file():
        script_data = {
            "title": proj_title,
            "material_dir": f"library/materials/{batch_name}",
            "beats": [],
        }
        script_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")

    state_file = proj_dir / "workbench_state.json"
    if not state_file.is_file():
        state = {
            "template_id": template_id,
            "material_batch": batch_name,
            "story": {
                "title": proj_title,
                "hook": "",
                "synopsis": "",
                "dropped_clips": [],
            },
            "audio": {
                "bgm_path": "library/bgm/tianzhen_dj_inst_200s.wav",
                "gain_db": -9.5,
                "speech_gain_db": -23.0,
            },
            "visual": {
                "color_profile": "c4_vivid",
                "overlays": {
                    "intro": True,
                    "checkin": True,
                    "speed": True,
                    "itemTag": True,
                    "sticker": True,
                    "progress": True,
                    "outro": True,
                },
                "intro_title": proj_title,
                "intro_subtitle": "VLOG",
                "outro_text": "今日记录完成 · 下期见",
            },
            "captions": [],
            "corrections": DEFAULT_CORRECTIONS,
            "sfx": DEFAULT_SFX,
            "cover": {
                "headline": proj_title,
                "kicker": "DAILY VLOG",
                "top_frame": None,
                "bottom_frame": None,
                "split_mode": False,
                "safezone": True,
            },
            "qa": {
                "checks": {
                    "v_contact": False,
                    "v_mosaic": False,
                    "v_rotate": False,
                    "a_intro": False,
                    "a_dialogue": False,
                    "a_outro": False,
                },
                "metrics": {},
            },
        }
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # Auto-generate full story synopsis & multi-act structure from the whole batch
    try:
        return generate_story_outline_for_project(base, clean_id, overwrite_script=True)
    except Exception:
        return load_project_bundle(base, clean_id)


def _save_state_patch(proj_dir: Path, patch: Dict[str, Any]) -> Dict[str, Any]:
    state_file = proj_dir / "workbench_state.json"
    cur = _read_json_safe(state_file, {}) or {}
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(cur.get(k), dict):
            cur[k].update(v)
        else:
            cur[k] = v
    state_file.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    return cur


def load_project_bundle(root: Optional[Path | str], project_id: str) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目目录不存在: output/{project_id}")

    files = _find_project_files(proj_dir)
    state = _read_json_safe(proj_dir / "workbench_state.json", {}) or {}
    script = _read_json_safe(files["script"], {"title": project_id, "material_dir": "", "beats": []})
    timeline = _read_json_safe(files["timeline"], {}) or {}
    render_meta = _read_json_safe(files["render_meta"], {}) or {}
    md_synopsis, md_acts = _parse_storyboard_md(files["storyboard"])

    # Resolve material batch name
    mat_dir_str = state.get("material_batch") or script.get("material_dir", "")
    mat_batch = Path(mat_dir_str).name if mat_dir_str else ""
    if not mat_batch and (base / "library" / "materials" / "2026-11-20").is_dir():
        mat_batch = "2026-11-20"

    # Story section
    st_story = state.get("story", {})
    acts = _build_acts_from_script(script, md_acts, state_acts_meta=st_story.get("acts_meta"))
    batch_asr_count = 0
    batch_total_count = 0
    if mat_batch and (base / "library" / "materials" / mat_batch).is_dir():
        idx_entries = _read_json_safe(base / "library" / "materials" / mat_batch / "content_index.json", None)
        if isinstance(idx_entries, list):
            batch_total_count = len(idx_entries)
            batch_asr_count = sum(1 for e in idx_entries if e.get("full_text"))

    default_synopsis = md_synopsis or (
        f"全篇共 {len(script.get('beats', []))} 个分镜镜头，串联 {len(acts)} 个章节："
        + " -> ".join(a["name"] for a in acts)
        if acts else ""
    )
    storylines = state.get("storylines", [])
    active_idx = int(state.get("active_storyline_idx", 0)) if storylines else 0
    active_sl = storylines[active_idx] if (0 <= active_idx < len(storylines)) else {}

    story = {
        "title": st_story.get("title") or script.get("title") or project_id,
        "hook": st_story.get("hook", ""),
        "synopsis": st_story.get("synopsis") or default_synopsis,
        "acts": acts,
        "dropped_clips": st_story.get("dropped_clips", []),
        "storyboard_rel": rel_to_root(files["storyboard"], base) if files["storyboard"] else None,
        "asr_clip_count": batch_asr_count,
        "total_clip_count": batch_total_count,
        "storylines": storylines,
        "active_storyline_idx": active_idx,
        "meta_line": active_sl.get("meta_line", ""),
        "sections": active_sl.get("sections", []),
        "ledger": active_sl.get("ledger", []),
        "editing_notes": active_sl.get("editing_notes", []),
    }

    # Audio section
    tl_audio = next((a for a in timeline.get("tracks", {}).get("audio", []) if a.get("role") == "bgm"), {})
    st_audio = state.get("audio", {})
    bgm_src = st_audio.get("bgm_path") or tl_audio.get("src") or ""
    if bgm_src and Path(bgm_src).is_absolute():
        bgm_src = rel_to_root(Path(bgm_src), base)
    audio = {
        "bgm_path": bgm_src,
        "gain_db": float(st_audio.get("gain_db", tl_audio.get("gain_db", -9.5))),
        "speech_gain_db": float(st_audio.get("speech_gain_db", tl_audio.get("speech_gain_db", -23.0))),
    }

    # Visual section
    st_vis = state.get("visual", {})
    visual = {
        "color_profile": st_vis.get("color_profile") or timeline.get("color_profile") or "c4_vivid",
        "overlays": st_vis.get("overlays") or {
            "intro": True, "checkin": True, "speed": True,
            "itemTag": True, "sticker": True, "progress": True, "outro": True,
        },
        "intro_title": st_vis.get("intro_title") or story["title"],
        "intro_subtitle": st_vis.get("intro_subtitle", "DAILY VLOG"),
        "outro_text": st_vis.get("outro_text", "今日记录完成 · 下期见"),
    }

    # Captions section
    captions = state.get("captions")
    if captions is None:
        raw_caps = _read_json_safe(files["captions"], None)
        if isinstance(raw_caps, list):
            captions = raw_caps
        elif timeline.get("tracks", {}).get("captions"):
            captions = timeline["tracks"]["captions"]
        else:
            captions = _parse_ass_captions(files["ass"])

    # Normalize caption fields
    norm_captions = []
    for c in (captions or []):
        norm_captions.append({
            "start": round(float(c.get("start", 0.0)), 2),
            "end": round(float(c.get("end", 0.5)), 2),
            "text": str(c.get("text", "")),
            "sticker": str(c.get("sticker", "")),
            "clip_idx": c.get("clip_idx"),
        })

    # Cover section
    st_cover = state.get("cover", {})
    cover = {
        "headline": st_cover.get("headline") or story["hook"] or story["title"],
        "kicker": st_cover.get("kicker", "DAILY VLOG"),
        "top_frame": st_cover.get("top_frame"),
        "bottom_frame": st_cover.get("bottom_frame"),
        "split_mode": bool(st_cover.get("split_mode", False)),
        "safezone": bool(st_cover.get("safezone", True)),
        "exported_clean": rel_to_root(files["cover_clean"], base) if files["cover_clean"] else None,
        "exported_safezone": rel_to_root(files["cover_safe"], base) if files["cover_safe"] else None,
    }

    # QA section
    st_qa = state.get("qa", {})
    audio_slices_dir = proj_dir / "qa_audio"
    audio_slices = []
    if audio_slices_dir.is_dir():
        for w in sorted(audio_slices_dir.glob("*.wav")):
            audio_slices.append({"name": w.stem, "rel_path": rel_to_root(w, base)})

    qa = {
        "checks": st_qa.get("checks", {
            "v_contact": False, "v_mosaic": False, "v_rotate": False,
            "a_intro": False, "a_dialogue": False, "a_outro": False,
        }),
        "metrics": st_qa.get("metrics", {}),
        "qa_contact_rel": rel_to_root(files["qa_contact"], base) if files["qa_contact"] else None,
        "audio_slices": audio_slices,
    }

    # Estimate total duration from enabled beats when render_meta isn't present
    enabled_beats = [bt for bt in script.get("beats", []) if not bt.get("disabled")]
    active_est_dur = sum(
        max(0.2, float(bt.get("out", 2.0)) - float(bt.get("in", 0.0))) / max(0.25, float(bt.get("speed", 1.0)))
        for bt in enabled_beats
    )
    est_dur = float(render_meta.get("duration") or timeline.get("duration") or active_est_dur)
    sample_mp4 = _pick_first(proj_dir, ["sample_*.mp4"])
    rendered_sl_id = state.get("rendered_storyline_id")
    cur_sl_id = active_sl.get("id") if active_sl else None
    base_matches = bool(files["base_mp4"]) and (
        rendered_sl_id is None or cur_sl_id is None or rendered_sl_id == cur_sl_id
    )

    return {
        "project": {
            "id": project_id,
            "template_id": state.get("template_id", "laoma-vlog"),
            "material_batch": mat_batch,
            "script_rel": rel_to_root(files["script"], base) if files["script"] else None,
            "timeline_rel": rel_to_root(files["timeline"], base) if files["timeline"] else None,
            "base_mp4_rel": rel_to_root(files["base_mp4"], base) if files["base_mp4"] else None,
            "base_matches_storyline": base_matches,
            "active_beat_count": len(enabled_beats),
            "final_mp4_rel": rel_to_root(files["final_mp4"], base) if files["final_mp4"] else None,
            "sample_mp4_rel": rel_to_root(sample_mp4, base) if sample_mp4 else None,
            "ass_rel": rel_to_root(files["ass"], base) if files["ass"] else None,
            "est_duration": round(est_dur, 2),
        },
        "story": story,
        "audio": audio,
        "script": script,
        "render_meta": render_meta,
        "visual": visual,
        "captions": norm_captions,
        "corrections": state.get("corrections") or DEFAULT_CORRECTIONS,
        "sfx": state.get("sfx") or DEFAULT_SFX,
        "cover": cover,
        "qa": qa,
    }


def save_story_outline(root: Optional[Path | str], project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    files = _find_project_files(proj_dir)

    story_patch = {
        "title": payload.get("title", ""),
        "hook": payload.get("hook", ""),
        "synopsis": payload.get("synopsis", ""),
        "dropped_clips": payload.get("dropped_clips", []),
        "acts_meta": [
            {
                "name": a.get("name", ""),
                "range": a.get("range", ""),
                "narrative": a.get("narrative", ""),
                "privacy": a.get("privacy", ""),
            }
            for a in payload.get("acts", [])
        ],
    }
    state_cur = _read_json_safe(proj_dir / "workbench_state.json", {}) or {}
    storylines = state_cur.get("storylines", [])
    active_idx = int(state_cur.get("active_storyline_idx", 0))
    patch: Dict[str, Any] = {"story": story_patch}
    if 0 <= active_idx < len(storylines):
        sl = dict(storylines[active_idx])
        sl["title"] = story_patch["title"] or sl.get("title", "")
        sl["hook"] = story_patch["hook"]
        sl["synopsis"] = story_patch["synopsis"]
        if payload.get("sections") is not None:
            sl["sections"] = payload["sections"]
        if payload.get("ledger") is not None:
            sl["ledger"] = payload["ledger"]
        if payload.get("editing_notes") is not None:
            sl["editing_notes"] = payload["editing_notes"]
        sl["dropped_clips"] = story_patch["dropped_clips"]
        storylines[active_idx] = sl
        patch["storylines"] = storylines
    if payload.get("template_id"):
        patch["template_id"] = payload["template_id"]
    _save_state_patch(proj_dir, patch)

    # Sync ledger keep/drop status + title back to script
    if files["script"] and files["script"].is_file():
        script = _read_json_safe(files["script"], {}) or {}
        if story_patch["title"]:
            script["title"] = story_patch["title"]
        if isinstance(payload.get("ledger"), list):
            keep_by_file = {r.get("filename"): bool(r.get("keep", True)) for r in payload["ledger"]}
            for bt in script.get("beats", []):
                if bt.get("role") != "hook" and bt.get("src") in keep_by_file:
                    bt["disabled"] = not keep_by_file[bt["src"]]
        disabled_map = payload.get("beat_keep_map")
        if isinstance(disabled_map, dict):
            for idx_str, keep in disabled_map.items():
                idx = int(idx_str)
                if 0 <= idx < len(script.get("beats", [])):
                    script["beats"][idx]["disabled"] = not bool(keep)
        files["script"].write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write human-readable storyboard markdown
    md_path = files["storyboard"] or (proj_dir / f"{project_id}_storyboard.md")
    lines = [
        f"# {story_patch['title'] or project_id}\n",
        f"> **一句话钩子**：{story_patch['hook']}\n" if story_patch["hook"] else "",
        f"> **全篇故事梗概**：{story_patch['synopsis']}\n" if story_patch["synopsis"] else "",
        "\n## 分幕结构\n",
        "| 章节 | 原素材范围 | 核心叙事与关键衔接 | 画面校正与隐私 |\n",
        "|---|---|---|---|\n",
    ]
    for a in payload.get("acts", []):
        lines.append(
            f"| **{a.get('name','')}** | {a.get('range','')} | {a.get('narrative','')} | {a.get('privacy','')} |\n"
        )
    if story_patch["dropped_clips"]:
        lines.append("\n## 已剔除灌水与敏感片段\n")
        for d in story_patch["dropped_clips"]:
            lines.append(f"- `{d.get('src','')}`：{d.get('reason','')}（{d.get('action','剔除')}）\n")
    md_path.write_text("".join(lines), encoding="utf-8")
    return load_project_bundle(base, project_id)


def save_audio_config(root: Optional[Path | str], project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    audio_patch = {
        "bgm_path": payload.get("bgm_path", ""),
        "gain_db": float(payload.get("gain_db", -9.5)),
        "speech_gain_db": float(payload.get("speech_gain_db", -23.0)),
    }
    _save_state_patch(proj_dir, {"audio": audio_patch})

    files = _find_project_files(proj_dir)
    if files["timeline"] and files["timeline"].is_file():
        tl = _read_json_safe(files["timeline"], {}) or {}
        audio_tracks = tl.setdefault("tracks", {}).setdefault("audio", [])
        bgm_abs = str(safe_resolve(audio_patch["bgm_path"], base)) if audio_patch["bgm_path"] else ""
        bgm_entry = next((a for a in audio_tracks if a.get("role") == "bgm"), None)
        if bgm_entry:
            if bgm_abs:
                bgm_entry["src"] = bgm_abs
            bgm_entry["gain_db"] = audio_patch["gain_db"]
            bgm_entry["speech_gain_db"] = audio_patch["speech_gain_db"]
        elif bgm_abs:
            audio_tracks.append({
                "src": bgm_abs,
                "start": 0.0,
                "in": 0.0,
                "out": float(tl.get("duration", 60.0)),
                "gain_db": audio_patch["gain_db"],
                "speech_gain_db": audio_patch["speech_gain_db"],
                "duck": True,
                "role": "bgm",
            })
        files["timeline"].write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding="utf-8")

    return load_project_bundle(base, project_id)


def save_project_script(root: Optional[Path | str], project_id: str, script_data: Dict[str, Any]) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    files = _find_project_files(proj_dir)
    script_path = files["script"] or (proj_dir / f"{project_id}_script.json")
    script_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return load_project_bundle(base, project_id)


def save_visual_config(root: Optional[Path | str], project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    vis_patch = {
        "color_profile": payload.get("color_profile", "c4_vivid"),
        "overlays": payload.get("overlays", {}),
        "intro_title": payload.get("intro_title", ""),
        "intro_subtitle": payload.get("intro_subtitle", ""),
        "outro_text": payload.get("outro_text", ""),
    }
    if vis_patch["color_profile"] not in COLOR_PROFILES:
        vis_patch["color_profile"] = "c4_vivid"
    _save_state_patch(proj_dir, {"visual": vis_patch})
    return load_project_bundle(base, project_id)


def save_captions(
    root: Optional[Path | str],
    project_id: str,
    captions: List[Dict[str, Any]],
    corrections: Optional[List[List[str]]] = None,
    sfx: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    patch: Dict[str, Any] = {"captions": captions}
    if corrections is not None:
        patch["corrections"] = corrections
    if sfx is not None:
        patch["sfx"] = sfx
    _save_state_patch(proj_dir, patch)

    files = _find_project_files(proj_dir)
    ass_path = files["ass"] or (proj_dir / f"{project_id}.ass")
    generate_ass_subtitles(captions, ass_path, 1080, 1920, style_preset="s4_variety")

    if files["timeline"] and files["timeline"].is_file():
        tl = _read_json_safe(files["timeline"], {}) or {}
        tl.setdefault("tracks", {})["captions"] = captions
        files["timeline"].write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding="utf-8")

    return load_project_bundle(base, project_id)


def save_cover_png(
    root: Optional[Path | str],
    project_id: str,
    clean_b64: Optional[str],
    safezone_b64: Optional[str],
    meta: Dict[str, Any],
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)

    def decode_write(b64_str: Optional[str], dest: Path):
        if not b64_str:
            return
        if "," in b64_str:
            b64_str = b64_str.split(",", 1)[1]
        dest.write_bytes(base64.b64decode(b64_str))

    clean_path = proj_dir / "cover_D1_final.png"
    safe_path = proj_dir / "cover_D1_final_safezone.png"
    decode_write(clean_b64, clean_path)
    decode_write(safezone_b64, safe_path)

    _save_state_patch(proj_dir, {"cover": meta})
    return load_project_bundle(base, project_id)


def save_qa_state(root: Optional[Path | str], project_id: str, checks: Dict[str, bool]) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    _save_state_patch(proj_dir, {"qa": {"checks": checks}})
    return load_project_bundle(base, project_id)


# ---------------- STAGE 01 & STAGE 04 VISUAL FRAME HELPERS ----------------

def get_batch_materials(root: Optional[Path | str], batch_name: str) -> Dict[str, Any]:
    base = get_workspace_root(root)
    batch_dir = safe_resolve(f"library/materials/{batch_name}", base)
    if not batch_dir.is_dir():
        raise FileNotFoundError(f"素材批次不存在: library/materials/{batch_name}")

    tags_file = batch_dir / "clip_tags.json"
    tags_map = _read_json_safe(tags_file, {}) or {}
    idx_file = batch_dir / "content_index.json"
    entries = _read_json_safe(idx_file, None)

    clips_out: List[Dict[str, Any]] = []
    if isinstance(entries, list) and entries:
        for e in entries:
            fname = e["filename"]
            t = tags_map.get(fname, {})
            clips_out.append({
                "filename": fname,
                "rel_path": f"library/materials/{batch_name}/{fname}",
                "duration": round(float(e.get("duration", 0.0)), 2),
                "is_hdr": bool(e.get("is_hdr", False)),
                "has_audio": bool(e.get("has_audio", False)),
                "full_text": e.get("full_text", ""),
                "segment_count": int(e.get("segment_count", 0)),
                "rotate_180": bool(t.get("rotate_180", False)),
                "privacy": bool(t.get("privacy", False)),
                "cover_candidate": bool(t.get("cover_candidate", False)),
                "role": t.get("role", "body" if e.get("full_text") else "broll"),
            })
    else:
        files = sorted(
            f for f in batch_dir.iterdir()
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS
        )
        for f in files:
            try:
                meta = probe_file(f)
                dur = round(float(meta.get("duration", 0.0)), 2)
                is_hdr = bool(meta.get("is_hdr", False))
                has_audio = bool(meta.get("has_audio", False))
            except Exception:
                dur, is_hdr, has_audio = 0.0, False, True
            t = tags_map.get(f.name, {})
            clips_out.append({
                "filename": f.name,
                "rel_path": f"library/materials/{batch_name}/{f.name}",
                "duration": dur,
                "is_hdr": is_hdr,
                "has_audio": has_audio,
                "full_text": "",
                "segment_count": 0,
                "rotate_180": bool(t.get("rotate_180", False)),
                "privacy": bool(t.get("privacy", False)),
                "cover_candidate": bool(t.get("cover_candidate", False)),
                "role": t.get("role", "body"),
            })

    total_dur = round(sum(c["duration"] for c in clips_out), 1)
    hdr_count = sum(1 for c in clips_out if c["is_hdr"])
    privacy_count = sum(1 for c in clips_out if c["privacy"])
    rotate_count = sum(1 for c in clips_out if c["rotate_180"])
    cover_count = sum(1 for c in clips_out if c["cover_candidate"])

    return {
        "batch": batch_name,
        "count": len(clips_out),
        "total_duration": total_dur,
        "hdr_count": hdr_count,
        "privacy_count": privacy_count,
        "rotate_count": rotate_count,
        "cover_count": cover_count,
        "has_index": idx_file.is_file(),
        "clips": clips_out,
    }


def update_clip_tags(
    root: Optional[Path | str],
    batch_name: str,
    filename: str,
    tags: Dict[str, Any],
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    batch_dir = safe_resolve(f"library/materials/{batch_name}", base)
    tags_file = batch_dir / "clip_tags.json"
    all_tags = _read_json_safe(tags_file, {}) or {}
    cur = all_tags.get(filename, {})
    for k in ("rotate_180", "privacy", "cover_candidate", "role"):
        if k in tags:
            cur[k] = tags[k]
    all_tags[filename] = cur
    tags_file.write_text(json.dumps(all_tags, ensure_ascii=False, indent=2), encoding="utf-8")
    return cur


def get_or_create_clip_thumb(
    root: Optional[Path | str],
    batch_name: str,
    filename: str,
    slot: int = 1,
) -> Path:
    base = get_workspace_root(root)
    src = safe_resolve(f"library/materials/{batch_name}/{filename}", base)
    if not src.is_file():
        raise FileNotFoundError(f"素材不存在: {filename}")
    slot = max(0, min(2, int(slot)))
    thumb_dir = src.parent / ".thumbs"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    out_jpg = thumb_dir / f"{src.stem}_s{slot}.jpg"
    if out_jpg.is_file() and out_jpg.stat().st_size > 0:
        return out_jpg

    meta = probe_file(src)
    dur = max(0.5, float(meta.get("duration", 1.0)))
    ratios = [0.10, 0.50, 0.88]
    seek = round(min(max(0.1, dur * ratios[slot]), max(0.1, dur - 0.15)), 2)

    filters = ["scale=180:320:force_original_aspect_ratio=increase,crop=180:320"]
    if meta.get("is_hdr"):
        filters.append(HLG_TONEMAP_FILTER)

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(seek), "-i", str(src),
        "-vframes", "1", "-vf", ",".join(filters),
        "-q:v", "5", str(out_jpg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_jpg.is_file():
        raise RuntimeError(f"生成缩略图失败: {res.stderr}")
    return out_jpg


def get_or_create_grid_frame(
    root: Optional[Path | str],
    video_path: str | Path,
    sec: float = 0.0,
    rotate_180: bool = False,
    show_grid: bool = True,
) -> Path:
    base = get_workspace_root(root)
    src = safe_resolve(video_path, base)
    if not src.is_file():
        raise FileNotFoundError(f"视频文件不存在: {video_path}")

    cache_dir = base / "output" / ".frame_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = f"{src.stem}_{round(float(sec), 2):.2f}_r{int(rotate_180)}_g{int(show_grid)}.jpg"
    out_jpg = cache_dir / key
    if out_jpg.is_file() and out_jpg.stat().st_size > 0:
        return out_jpg

    meta = probe_file(src)
    filters = ["scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"]
    if meta.get("is_hdr"):
        filters.append(HLG_TONEMAP_FILTER)
    if rotate_180:
        filters.append("hflip,vflip")
    if show_grid:
        filters.append("drawgrid=w=100:h=100:t=2:c=yellow@0.55")
    filters.append("scale=540:960")

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, float(sec)):.2f}", "-i", str(src),
        "-vframes", "1", "-vf", ",".join(filters),
        "-q:v", "4", str(out_jpg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_jpg.is_file():
        raise RuntimeError(f"抽帧失败: {res.stderr}")
    return out_jpg


# ---------------- STAGE 03 BGM EXTRACTION ----------------

def extract_clean_bgm_loop(
    root: Optional[Path | str],
    src_path: str,
    start_s: float,
    end_s: float,
    target_duration_s: float,
    out_name: str,
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    src = safe_resolve(src_path, base)
    if not src.is_file():
        raise FileNotFoundError(f"源音频不存在: {src_path}")
    clean_name = re.sub(r"[^0-9A-Za-z_\-]", "_", Path(out_name).stem)
    if not clean_name:
        raise ValueError("输出文件名无效")
    out_wav = safe_resolve(f"library/bgm/{clean_name}.wav", base)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    phrase_dur = max(2.0, float(end_s) - float(start_s))
    target_dur = max(phrase_dur, float(target_duration_s))
    loops = max(1, int((target_dur // max(0.5, phrase_dur - 0.025)) + 1))

    import tempfile
    with tempfile.TemporaryDirectory(prefix="vlogcraft_bgm_") as tmp:
        phrase_wav = Path(tmp) / "phrase.wav"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{float(start_s):.3f}", "-t", f"{phrase_dur:.3f}",
            "-i", str(src), "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(phrase_wav),
        ], check=True)

        if loops == 1:
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(phrase_wav), "-t", f"{target_dur:.3f}",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=7",
                "-c:a", "pcm_s16le", str(out_wav),
            ], check=True)
        else:
            inputs = []
            fc = []
            for i in range(loops):
                inputs.extend(["-i", str(phrase_wav)])
            cur_lbl = "[0:a]"
            for i in range(1, loops):
                nxt_lbl = f"[m{i}]"
                fc.append(f"{cur_lbl}[{i}:a]acrossfade=d=0.025:c1=tri:c2=tri{nxt_lbl}")
                cur_lbl = nxt_lbl
            fc.append(f"{cur_lbl}atrim=0:{target_dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=7[out]")
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                *inputs, "-filter_complex", ";".join(fc),
                "-map", "[out]", "-c:a", "pcm_s16le", str(out_wav),
            ], check=True)

    meta = probe_file(out_wav)
    return {
        "name": out_wav.name,
        "rel_path": rel_to_root(out_wav, base),
        "duration": round(float(meta.get("duration", 0.0)), 2),
    }


# ---------------- ASYNC PIPELINE TASKS ----------------

def run_import_task(ctx: TaskContext, root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    src_dir_str = payload.get("source_dir", "").strip()
    batch_name = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "_", payload.get("batch_name", "").strip())
    template_id = payload.get("template_id", "laoma-vlog")
    use_hardlink = bool(payload.get("hardlink", True))
    run_asr = bool(payload.get("run_asr", False))
    project_name = payload.get("project_name", "").strip() or batch_name

    if not src_dir_str or not batch_name:
        raise ValueError("源素材目录与目标批次名均不能为空")

    src_dir = safe_resolve(src_dir_str, root)
    if not src_dir.is_dir():
        raise FileNotFoundError(f"源素材目录不存在: {src_dir_str}")

    dest_dir = safe_resolve(f"library/materials/{batch_name}", root)
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "batch_meta.json").write_text(
        json.dumps({"source_dir": rel_to_root(src_dir, root)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    ctx.update(progress=15, step="01. 正在入库素材", log=f"扫描目录 {rel_to_root(src_dir, root)} ...")
    src_files = sorted(
        f for f in src_dir.iterdir()
        if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in VIDEO_EXTS
    )
    if not src_files:
        raise RuntimeError("所选源目录下未找到视频文件")

    imported = 0
    for f in src_files:
        dst = dest_dir / f.name
        if not dst.exists():
            if use_hardlink:
                try:
                    dst.hardlink_to(f)
                except OSError:
                    shutil.copy2(f, dst)
            else:
                shutil.copy2(f, dst)
            imported += 1
    ctx.update(progress=30, step="02. ffprobe 规格探测", log=f"入库 {len(src_files)} 条素材（新增 {imported} 条），开始探查 HDR/旋转角...")

    entries: List[Dict[str, Any]] = []
    for idx, f in enumerate(sorted(dest_dir.iterdir()), 1):
        if not f.is_file() or f.name.startswith(".") or f.suffix.lower() not in VIDEO_EXTS:
            continue
        meta = probe_file(f)
        entries.append({
            "index": len(entries) + 1,
            "file": str(f),
            "filename": f.name,
            "duration": round(float(meta.get("duration", 0.0)), 2),
            "is_hdr": bool(meta.get("is_hdr", False)),
            "has_audio": bool(meta.get("has_audio", False)),
            "segment_count": 0,
            "full_text": "",
            "segments": [],
        })

    if run_asr:
        ctx.update(progress=55, step="03. ASR 中文转写初筛", log="正在执行语音转写（FunASR 优先）...")
        audio_clips = [e for e in entries if e["has_audio"]]
        if audio_clips:
            try:
                cues_list = transcribe_clips_with_funasr(
                    [{"src": e["file"], "speed": 1.0} for e in audio_clips],
                    max_chars=28,
                )
                for e, cues in zip(audio_clips, cues_list):
                    e["segments"] = cues
                    e["segment_count"] = len(cues)
                    e["full_text"] = " ".join(c["text"] for c in cues)
            except Exception as fun_err:
                ctx.update(log=f"FunASR 不可用（{fun_err}），降级使用 whisper-cli...")
                for e in audio_clips:
                    segs = transcribe_with_whisper_cli(e["file"])
                    e["segments"] = segs
                    e["segment_count"] = len(segs)
                    e["full_text"] = " ".join(s["text"] for s in segs)
    else:
        ctx.update(progress=60, step="03. 匹配同源 ASR 缓存", log="未勾选实时全量 ASR，正在自动复用工作区同源转写缓存...")

    (dest_dir / "content_index.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    entries = _backfill_batch_asr_from_cache(root, batch_name)
    cached_hits = sum(1 for e in entries if e.get("full_text"))
    if not run_asr:
        ctx.update(log=f"同源 ASR 缓存命中 {cached_hits}/{len(entries)} 条")

    ctx.update(progress=80, step="04. 生成三帧联系表", log="正在生成 6×3 画面联系表...")
    video_paths = [Path(e["file"]) for e in entries]
    sheets = build_contact_sheets(video_paths, dest_dir / "sheets")
    ctx.update(progress=92, step="初始化项目工作区", log=f"联系表生成 {len(sheets)} 张，创建项目 {project_name}...")

    create_project(root, project_name, batch_name, template_id=template_id)
    return {
        "batch": batch_name,
        "project_id": project_name,
        "count": len(entries),
        "sheets": [rel_to_root(s, root) for s in sheets],
    }


def run_sample_chapter_task(ctx: TaskContext, root: Path, project_id: str, chapter_name: str) -> Dict[str, Any]:
    bundle = load_project_bundle(root, project_id)
    proj_dir = safe_resolve(f"output/{project_id}", root)
    script = bundle["script"]
    beats = [b for b in script.get("beats", []) if b.get("chapter") == chapter_name and not b.get("disabled")]
    if not beats:
        raise ValueError(f"章节「{chapter_name}」下没有可用镜头")

    ctx.update(progress=25, step="编排章节试剪时间线", log=f"抽取章节「{chapter_name}」共 {len(beats)} 个镜头...")
    mat_dir_raw = script.get("material_dir", "")
    mat_dir_abs = str(safe_resolve(mat_dir_raw, root)) if mat_dir_raw else ""
    sub_script = {
        "title": f"{bundle['story']['title']} · {chapter_name}",
        "material_dir": mat_dir_abs,
        "beats": beats,
    }
    tpl = get_template(bundle["project"]["template_id"], base_dir=root / "library" / "templates")
    bgm = bundle["audio"].get("bgm_path")
    bgm_abs = str(safe_resolve(bgm, root)) if bgm else None
    tl = build_timeline_from_script(sub_script, tpl, bgm_file=bgm_abs, include_captions=False)
    tl["color_profile"] = bundle["visual"].get("color_profile", "c4_vivid")
    tl["tracks"]["overlays"] = []
    tl["title"] = ""
    for a in tl.get("tracks", {}).get("audio", []):
        if a.get("role") == "bgm":
            a["gain_db"] = bundle["audio"]["gain_db"]
            a["speech_gain_db"] = bundle["audio"]["speech_gain_db"]

    sample_out = proj_dir / f"sample_{int(time.time())}.mp4"
    ctx.update(progress=55, step="预览渲染中", log=f"以 540×960 预览模式渲染章节样片...")
    res = render_timeline(tl, sample_out, preview=True)
    return {
        "sample_mp4_rel": rel_to_root(sample_out, root),
        "duration": round(float(res["duration"]), 2),
    }


def run_batch_asr_and_outline_task(ctx: TaskContext, root: Path, project_id: str) -> Dict[str, Any]:
    bundle = load_project_bundle(root, project_id)
    mat_batch = bundle["project"].get("material_batch", "")
    if not mat_batch:
        raise ValueError("当前项目未绑定素材批次")
    mat_dir = safe_resolve(f"library/materials/{mat_batch}", root)

    ctx.update(progress=15, step="01. 检查同源转写缓存", log=f"正在扫描批次 {mat_batch}...")
    entries = _backfill_batch_asr_from_cache(root, mat_batch)
    missing = [e for e in entries if e.get("has_audio") and not e.get("full_text")]

    if missing:
        ctx.update(progress=35, step="02. FunASR 批量转写中", log=f"对 {len(missing)} 条未转写素材运行 FunASR 中文初筛...")
        try:
            cues_list = transcribe_clips_with_funasr(
                [{"src": e["file"], "speed": 1.0} for e in missing],
                max_chars=28,
            )
            for e, cues in zip(missing, cues_list):
                e["segments"] = cues
                e["segment_count"] = len(cues)
                e["full_text"] = " ".join(c["text"] for c in cues)
        except Exception as fun_err:
            ctx.update(log=f"FunASR 不可用（{fun_err}），降级使用 whisper-cli...")
            for e in missing:
                segs = transcribe_with_whisper_cli(e["file"])
                e["segments"] = segs
                e["segment_count"] = len(segs)
                e["full_text"] = " ".join(s["text"] for s in segs)

        (mat_dir / "content_index.json").write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        ctx.update(progress=70, step="02. 全部素材已带转写", log="所有含音轨素材均已有转写文本，跳过重复识别")

    ctx.update(progress=85, step="03. 生成全篇故事梗概与分幕", log="按拍摄时间线与口播内容生成完整大纲...")
    out_bundle = generate_story_outline_for_project(root, project_id, overwrite_script=True)
    return {
        "project_id": project_id,
        "acts": len(out_bundle["story"]["acts"]),
        "beats": len(out_bundle["script"]["beats"]),
    }


def run_render_base_task(
    ctx: TaskContext,
    root: Path,
    project_id: str,
    preview: bool = False,
) -> Dict[str, Any]:
    bundle = load_project_bundle(root, project_id)
    proj_dir = safe_resolve(f"output/{project_id}", root)
    script = dict(bundle["script"])
    if script.get("material_dir"):
        script["material_dir"] = str(safe_resolve(script["material_dir"], root))
    script["beats"] = [b for b in script.get("beats", []) if not b.get("disabled")]
    if not script["beats"]:
        raise ValueError("脚本内没有可渲染镜头")

    ctx.update(progress=15, step="构建时间线", log=f"按模板 {bundle['project']['template_id']} 生成时间线...")
    tpl = get_template(bundle["project"]["template_id"], base_dir=root / "library" / "templates")
    bgm = bundle["audio"].get("bgm_path")
    bgm_abs = str(safe_resolve(bgm, root)) if bgm else None
    tl = build_timeline_from_script(script, tpl, bgm_file=bgm_abs, include_captions=False)
    tl["color_profile"] = bundle["visual"].get("color_profile", "c4_vivid")
    tl["tracks"]["overlays"] = []
    tl["title"] = ""
    for a in tl.get("tracks", {}).get("audio", []):
        if a.get("role") == "bgm":
            a["gain_db"] = bundle["audio"]["gain_db"]
            a["speech_gain_db"] = bundle["audio"]["speech_gain_db"]

    base_mp4 = proj_dir / f"{project_id}_base.mp4"
    meta_json = proj_dir / f"{project_id}_render_meta.json"
    tl_json = proj_dir / f"{project_id}_timeline.json"

    ctx.update(progress=40, step="FFmpeg 底片渲染中", log=f"执行 Hable + {tl['color_profile']} 渲染（preview={preview}）...")
    res = render_timeline(tl, base_mp4, preview=preview)
    render_meta = {
        "duration": res["duration"],
        "clip_starts": res.get("clip_starts", []),
        "clip_durs": res.get("clip_durs", []),
    }
    meta_json.write_text(json.dumps(render_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    tl_json.write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding="utf-8")

    st_cur = _read_json_safe(proj_dir / "workbench_state.json", {}) or {}
    sls = st_cur.get("storylines", [])
    a_idx = int(st_cur.get("active_storyline_idx", 0))
    sl_id = sls[a_idx]["id"] if (0 <= a_idx < len(sls)) else project_id
    _save_state_patch(proj_dir, {"rendered_storyline_id": sl_id})

    ctx.update(progress=95, step="底片就绪", log=f"底片完成：{base_mp4.name} ({res['duration']:.2f}s)")
    return {
        "base_mp4_rel": rel_to_root(base_mp4, root),
        "duration": round(float(res["duration"]), 2),
    }


def run_funasr_captions_task(ctx: TaskContext, root: Path, project_id: str) -> Dict[str, Any]:
    bundle = load_project_bundle(root, project_id)
    proj_dir = safe_resolve(f"output/{project_id}", root)
    script = bundle["script"]
    beats = [b for b in script.get("beats", []) if not b.get("disabled")]
    mat_dir = safe_resolve(script.get("material_dir", f"library/materials/{bundle['project']['material_batch']}"), root)

    clip_starts = bundle["render_meta"].get("clip_starts") or []
    clip_durs = bundle["render_meta"].get("clip_durs") or []

    # Fallback cumulative offsets if base has not been rendered yet
    if len(clip_starts) != len(beats):
        cur = 0.0
        clip_starts = []
        clip_durs = []
        for b in beats:
            d = round(max(0.2, float(b["out"]) - float(b["in"])) / max(0.25, float(b.get("speed", 1.0))), 2)
            clip_starts.append(cur)
            clip_durs.append(d)
            cur = round(cur + d, 2)

    specs = []
    indices = []
    for idx, b in enumerate(beats):
        if not b.get("keep_audio", True) or b.get("role") in ("hook", "outro"):
            continue
        src_p = Path(b["src"])
        if not src_p.is_absolute():
            src_p = (mat_dir / src_p).resolve()
        if not src_p.is_file():
            continue
        specs.append({
            "src": str(src_p),
            "in": float(b["in"]),
            "out": float(b["out"]),
            "speed": float(b.get("speed", 1.0)),
        })
        indices.append(idx)

    if not specs:
        raise ValueError("没有保留原声（keep_audio: true）的口播镜头")

    ctx.update(progress=30, step="FunASR 模型识别中", log=f"单次加载 Paraformer-Large 批量识别 {len(specs)} 条口播镜头...")
    corrections = [(pair[0], pair[1]) for pair in bundle["corrections"] if len(pair) >= 2]
    cues_list = transcribe_clips_with_funasr(
        specs,
        max_chars=12,
        loudnorm_audio=True,
        use_vad=True,
        corrections=corrections,
    )

    raw_captions: List[Dict[str, Any]] = []
    tot_dur = float(bundle["render_meta"].get("duration") or (clip_starts[-1] + clip_durs[-1] if clip_starts else 0.0))
    outro_on = bool(bundle.get("visual", {}).get("overlays", {}).get("outro", True))
    max_cap_end = (tot_dur - 5.05) if (outro_on and tot_dur > 10.0) else max(tot_dur, 9999.0)

    for idx, cues in zip(indices, cues_list):
        tl_st = float(clip_starts[idx])
        tl_du = float(clip_durs[idx])
        for c in cues:
            txt = str(c.get("text", "")).strip(" ,，.。、;；:：-")
            if not txt or txt in DEFAULT_DROP_EXACT:
                continue
            if len(txt) > 12:
                parts = [p.strip() for p in re.split(r"[，,、；;]", txt) if p.strip()]
                if not parts or any(len(p) > 12 for p in parts):
                    mid = len(txt) // 2
                    parts = [txt[:mid], txt[mid:]]
            else:
                parts = [txt]

            s0 = round(tl_st + float(c["start"]), 2)
            e0 = round(min(max_cap_end, tl_st + tl_du, tl_st + float(c["end"])), 2)
            if e0 <= s0 + 0.12:
                continue
            tot_c = max(1, sum(len(p) for p in parts))
            cur = s0
            span = e0 - s0
            for p in parts:
                dur_p = span * (len(p) / tot_c)
                nxt = min(e0, round(cur + max(0.25, dur_p), 2))
                if nxt > cur + 0.12:
                    raw_captions.append({
                        "start": round(cur, 2),
                        "end": nxt,
                        "text": p[:12],
                        "sticker": "",
                        "clip_idx": idx,
                    })
                cur = nxt

    captions: List[Dict[str, Any]] = []
    for cap in raw_captions:
        if captions and cap["text"] == captions[-1]["text"] and cap["start"] - captions[-1]["end"] < 0.8:
            captions[-1]["end"] = cap["end"]
            continue
        if captions and cap["start"] < captions[-1]["end"]:
            cap["start"] = captions[-1]["end"]
        if cap["end"] > cap["start"] + 0.12:
            captions.append(cap)

    ctx.update(progress=90, step="写入 S4 字幕文件", log=f"清洗精校出 {len(captions)} 条 ≤12 字字幕，正在保存...")
    save_captions(root, project_id, captions)
    return {"count": len(captions)}


def run_mux_final_task(ctx: TaskContext, root: Path, project_id: str) -> Dict[str, Any]:
    bundle = load_project_bundle(root, project_id)
    proj_dir = safe_resolve(f"output/{project_id}", root)
    files = _find_project_files(proj_dir)
    base_mp4 = files["base_mp4"]
    if not base_mp4 or not base_mp4.is_file():
        raise FileNotFoundError("尚未根据当前剧本生成底片视频，请先在「03 生成视频与包装」点击生成视频")

    ass_path = files["ass"] or (proj_dir / f"{project_id}.ass")
    generate_ass_subtitles(bundle["captions"], ass_path, 1080, 1920, style_preset="s4_variety")

    final_mp4 = proj_dir / f"{project_id}_final.mp4"
    base_meta = probe_file(base_mp4)
    base_dur = float(base_meta.get("video_duration") or base_meta.get("duration") or 10.0)
    timeline = _read_json_safe(files["timeline"], {}) or {}

    ctx.update(progress=15, step="编排 V1/S4 包装与音效", log=f"依据 {base_mp4.name} ({base_dur:.2f}s) 规划透明动效与轻音效...")
    schedule = build_overlay_schedule(bundle, timeline, bundle["render_meta"], base_dur, root)

    mux_res = composite_final_with_overlays(
        base_mp4=base_mp4,
        ass_path=ass_path,
        final_mp4=final_mp4,
        schedule=schedule,
        cache_dir=proj_dir / "overlays_cache",
        log_cb=lambda p, st, lg: ctx.update(progress=p, step=st, log=lg),
    )

    out_meta = probe_file(final_mp4)
    ctx.update(
        progress=98,
        step="合片完成",
        log=(
            f"生成终版 {final_mp4.name} ({out_meta['duration']:.2f}s，"
            f"叠加 {mux_res['overlay_count']} 组透明贴片 + {mux_res['sfx_count']} 处音效)"
        ),
    )
    return {
        "final_mp4_rel": rel_to_root(final_mp4, root),
        "duration": round(float(out_meta["duration"]), 2),
        "overlay_count": mux_res["overlay_count"],
        "sfx_count": mux_res["sfx_count"],
    }


def run_qa_eval_task(ctx: TaskContext, root: Path, project_id: str) -> Dict[str, Any]:
    bundle = load_project_bundle(root, project_id)
    proj_dir = safe_resolve(f"output/{project_id}", root)
    files = _find_project_files(proj_dir)
    target_mp4 = files["final_mp4"] or files["base_mp4"]
    if not target_mp4 or not target_mp4.is_file():
        raise FileNotFoundError("未找到成片 *_final.mp4 或底片 *_base.mp4")

    ctx.update(progress=20, step="检测成片响度", log=f"正在运行 FFmpeg loudnorm 积分响度检测...")
    res_ln = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(target_mp4), "-af", "loudnorm=print_format=summary", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    lufs_match = re.search(r"Input Integrated:\s*([-\d.]+)\s*LUFS", res_ln.stderr)
    integrated_lufs = float(lufs_match.group(1)) if lufs_match else -14.0

    ctx.update(progress=45, step="评估风格保真度", log=f"对标模板 {bundle['project']['template_id']}...")
    tpl = get_template(bundle["project"]["template_id"], base_dir=root / "library" / "templates")
    eval_res = evaluate_fidelity(target_mp4, tpl)

    # Extract 12-point contact sheet for visual QA
    ctx.update(progress=65, step="生成 12 点联系表", log="抽取全片 12 点质检联系表 qa_contact.jpg...")
    meta = probe_file(target_mp4)
    dur = max(1.0, float(meta["duration"]))
    qa_contact = proj_dir / "qa_contact.jpg"
    fps_rate = 12.0 / dur
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(target_mp4),
        "-vf", f"fps={fps_rate:.5f},scale=270:480,tile=6x2:margin=4:padding=4",
        "-frames:v", "1", "-q:v", "3", str(qa_contact),
    ], check=True)

    # Extract 3 audio slices (intro, middle dialogue, outro) for browser listening
    ctx.update(progress=85, step="导出音频实听切片", log="导出片头、中段、片尾 3 段 .wav 切片...")
    audio_dir = proj_dir / "qa_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    slice_points = [
        ("01_intro", 0.0, min(6.0, dur)),
        ("02_middle", max(0.0, dur * 0.45), min(6.0, dur * 0.5)),
        ("03_outro", max(0.0, dur - 6.0), min(6.0, dur)),
    ]
    for name, st, ln in slice_points:
        wav = audio_dir / f"{name}.wav"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{st:.2f}", "-t", f"{max(0.5, ln):.2f}",
            "-i", str(target_mp4), "-vn", "-c:a", "pcm_s16le", str(wav),
        ], check=True)

    max_cap_len = max((len(c.get("text", "")) for c in bundle["captions"]), default=0)
    metrics = {
        "lufs": integrated_lufs,
        "max_caption_chars": max_cap_len,
        "caption_count": len(bundle["captions"]),
        "fidelity_score": eval_res["score"],
        "fidelity_status": eval_res["status"],
        "duration": round(dur, 2),
    }
    _save_state_patch(proj_dir, {"qa": {"metrics": metrics}})
    return metrics


def export_project_jianying(
    root: Optional[Path | str],
    project_id: str,
    draft_name: Optional[str] = None,
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    files = _find_project_files(proj_dir)
    tl_file = files["timeline"]
    if not tl_file or not tl_file.is_file():
        bundle = load_project_bundle(base, project_id)
        tpl = get_template(bundle["project"]["template_id"], base_dir=base / "library" / "templates")
        bgm = bundle["audio"].get("bgm_path")
        bgm_abs = str(safe_resolve(bgm, base)) if bgm else None
        sc_copy = dict(bundle["script"])
        if sc_copy.get("material_dir"):
            sc_copy["material_dir"] = str(safe_resolve(sc_copy["material_dir"], base))
        tl = build_timeline_from_script(sc_copy, tpl, bgm_file=bgm_abs, include_captions=False)
        tl.setdefault("tracks", {})["captions"] = bundle["captions"]
        tl_file = proj_dir / f"{project_id}_timeline.json"
        tl_file.write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding="utf-8")

    name = draft_name or f"{project_id}_VlogCraft"
    draft_dir = export_to_jianying_draft(tl_file, draft_name=name)
    return {"draft_dir": str(draft_dir)}
