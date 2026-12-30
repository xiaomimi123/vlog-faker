"""Review notes persistence, Markdown feedback export, and AI Director handoff prompt builder."""

from __future__ import annotations

import base64
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .catalog_service import list_effect_assets
from .workspace_paths import _read_json_safe, get_workspace_root, rel_to_root, safe_resolve


def _reviews_file(proj_dir: Path) -> Path:
    return proj_dir / "review_notes.json"


def list_review_notes(root: Optional[Path | str], project_id: str) -> List[Dict[str, Any]]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    notes = _read_json_safe(_reviews_file(proj_dir), []) or []
    return notes if isinstance(notes, list) else []


def _save_review_notes_list(proj_dir: Path, notes: List[Dict[str, Any]]) -> None:
    _reviews_file(proj_dir).write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")


def add_review_note(root: Optional[Path | str], project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目目录不存在：output/{project_id}")

    comment = str(payload.get("comment") or "").strip()
    if not comment:
        raise ValueError("审稿意见内容不能为空")

    note_id = f"rev_{uuid.uuid4().hex[:8]}"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    snapshot_rel = None
    snap_b64 = payload.get("snapshot_b64")
    if isinstance(snap_b64, str) and snap_b64.strip():
        raw_b64 = snap_b64.split(",", 1)[1] if "," in snap_b64 else snap_b64
        ext = "jpg" if "jpeg" in snap_b64[:40].lower() or "jpg" in snap_b64[:40].lower() else "png"
        shots_dir = proj_dir / "review_shots"
        shots_dir.mkdir(parents=True, exist_ok=True)
        shot_path = shots_dir / f"{note_id}.{ext}"
        try:
            shot_path.write_bytes(base64.b64decode(raw_b64))
            snapshot_rel = rel_to_root(shot_path, base)
        except Exception:
            snapshot_rel = None

    replace_eff_raw = payload.get("replace_effect")
    replace_effect: Optional[Dict[str, Any]] = None
    if isinstance(replace_eff_raw, dict) and (
        replace_eff_raw.get("engine_type") or replace_eff_raw.get("id") or replace_eff_raw.get("name")
    ):
        replace_effect = {
            "id": str(replace_eff_raw.get("id") or ""),
            "code": str(replace_eff_raw.get("code") or ""),
            "name": str(replace_eff_raw.get("name") or ""),
            "engine_type": str(replace_eff_raw.get("engine_type") or ""),
            "theme": str(replace_eff_raw.get("theme") or ""),
            "icon": str(replace_eff_raw.get("icon") or ""),
            "note": str(replace_eff_raw.get("note") or ""),
        }

    scope = "global" if payload.get("scope") == "global" else "clip"
    note: Dict[str, Any] = {
        "id": note_id,
        "created_at": now_str,
        "updated_at": now_str,
        "status": "open",
        "scope": scope,
        "time_s": round(float(payload.get("time_s", 0.0)), 2) if scope == "clip" else None,
        "version_id": str(payload.get("version_id") or ""),
        "beat_idx": payload.get("beat_idx") if scope == "clip" else None,
        "beat_no": payload.get("beat_no") if scope == "clip" else None,
        "src": str(payload.get("src") or "") if scope == "clip" else "",
        "chapter": str(payload.get("chapter") or "") if scope == "clip" else "",
        "trim_range": str(payload.get("trim_range") or "") if scope == "clip" else "",
        "caption_text": str(payload.get("caption_text") or "") if scope == "clip" else "",
        "category": str(payload.get("category") or "剪辑切口"),
        "comment": comment,
        "snapshot_rel": snapshot_rel,
    }
    if replace_effect:
        note["replace_effect"] = replace_effect

    notes = list_review_notes(base, project_id)
    notes.insert(0, note)
    _save_review_notes_list(proj_dir, notes)
    return {"note": note, "reviews": notes}


def update_review_note(
    root: Optional[Path | str],
    project_id: str,
    note_id: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    notes = list_review_notes(base, project_id)
    target = next((n for n in notes if n.get("id") == note_id), None)
    if not target:
        raise FileNotFoundError(f"未找到审稿意见：{note_id}")
    if "status" in payload and payload["status"] in ("open", "resolved"):
        target["status"] = payload["status"]
    if "comment" in payload and str(payload["comment"]).strip():
        target["comment"] = str(payload["comment"]).strip()
    if "category" in payload and str(payload["category"]).strip():
        target["category"] = str(payload["category"]).strip()
    target["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    _save_review_notes_list(proj_dir, notes)
    return {"note": target, "reviews": notes}


def delete_review_note(root: Optional[Path | str], project_id: str, note_id: str) -> Dict[str, Any]:
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    notes = list_review_notes(base, project_id)
    kept = [n for n in notes if n.get("id") != note_id]
    if len(kept) == len(notes):
        raise FileNotFoundError(f"未找到审稿意见：{note_id}")
    _save_review_notes_list(proj_dir, kept)
    return {"ok": True, "reviews": kept}


def export_review_markdown_with_loader(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
    include_resolved: bool = False,
) -> str:
    base = get_workspace_root(root)
    bundle = bundle_loader(base, project_id)
    notes = list_review_notes(base, project_id)
    picked = notes if include_resolved else [n for n in notes if n.get("status", "open") != "resolved"]

    def _fmt_ts(sec: Optional[float]) -> str:
        if sec is None:
            return "整片"
        s = max(0.0, float(sec))
        return f"{int(s // 60):02d}:{s % 60:05.2f}"

    lines = [
        f"# 审稿修改指令 · {bundle['story']['title']} (`{project_id}`)",
        "",
        f"- **项目目录**：`output/{project_id}`",
        f"- **素材批次**：`library/materials/{bundle['project']['material_batch']}`",
        f"- **剧本文件**：`{bundle['project'].get('script_rel') or f'output/{project_id}/{project_id}_script.json'}`",
        f"- **当前成片**：`{bundle['project'].get('final_mp4_rel') or bundle['project'].get('base_mp4_rel') or '待生成'}`",
        f"- **待修改条数**：{len(picked)} 条（共 {len(notes)} 条记录）",
        "",
        "请按照以下审稿意见逐条修改剧本 / 切口 / 字幕 / 动效 / 打码，并重新渲染新版成片与剪映草稿：",
        "",
    ]

    if not picked:
        lines.append("（当前暂无待修改的审稿意见）")
        return "\n".join(lines) + "\n"

    global_notes = [n for n in picked if n.get("scope") == "global"]
    clip_notes = sorted(
        [n for n in picked if n.get("scope") != "global"],
        key=lambda x: float(x.get("time_s") or 0.0),
    )

    if global_notes:
        lines.append("## 一、整片通用意见")
        for i, n in enumerate(global_notes, 1):
            st_lbl = " [已解决]" if n.get("status") == "resolved" else ""
            lines.append(f"{i}. **[{n.get('category', '通用')}]**{st_lbl} {n.get('comment', '')}")
        lines.append("")

    if clip_notes:
        lines.append("## 二、按时间点与片段精修清单")
        for i, n in enumerate(clip_notes, 1):
            ts_str = _fmt_ts(n.get("time_s"))
            beat_str = f"镜头 #{n['beat_no']}" if n.get("beat_no") else "未绑定镜头"
            src_str = f"`{n['src']}`" if n.get("src") else ""
            trim_str = f"（原裁剪 {n['trim_range']}）" if n.get("trim_range") else ""
            ch_str = f" · {n['chapter']}" if n.get("chapter") else ""
            st_lbl = " [已解决]" if n.get("status") == "resolved" else ""
            lines.append(f"### {i}. `{ts_str}` · [{n.get('category', '修改')}]{st_lbl} · {beat_str} {src_str}{trim_str}{ch_str}")
            lines.append(f"- **修改意见**：{n.get('comment', '')}")
            rep = n.get("replace_effect")
            if isinstance(rep, dict) and (rep.get("name") or rep.get("engine_type") or rep.get("code")):
                parts = []
                if rep.get("engine_type"):
                    parts.append(f"type: `{rep['engine_type']}`")
                if rep.get("theme"):
                    parts.append(f"主题: `{rep['theme']}`")
                if rep.get("icon"):
                    parts.append(f"插画: `{rep['icon']}`")
                extra = f"（{'，'.join(parts)}）" if parts else ""
                code_prefix = f"[{rep['code']}] " if rep.get("code") else ""
                lines.append(f"- **指定替换动效**：{code_prefix}{rep.get('name') or rep.get('engine_type')}{extra}")
            if n.get("caption_text"):
                lines.append(f"- **对应字幕**：{n['caption_text']}")
            if n.get("snapshot_rel"):
                lines.append(f"- **参考截帧**：`{n['snapshot_rel']}`")
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def build_director_handoff_prompt_with_loader(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
    stage: str = "story",
) -> str:
    base = get_workspace_root(root)
    bundle = bundle_loader(base, project_id)
    batch = bundle["project"]["material_batch"]
    notes = bundle["project"].get("notes") or ""
    if stage == "review":
        return export_review_markdown_with_loader(base, project_id, bundle_loader, include_resolved=False)

    lines = [
        f"请担任我的 Vlog AI 导演，按项目 AGENTS.md 规范处理任务 `{project_id}`：",
        f"- **任务标题**：{bundle['story']['title']}",
        f"- **素材目录**：`library/materials/{batch}`（共 {bundle['project']['material_clip_count']} 条视频）",
        f"- **输出目录**：`output/{project_id}`",
        f"- **目标风格模板**：`{bundle['project']['template_id']}`",
        f"- **已选效果**：字幕 `{bundle['visual'].get('subtitle_style', 's4_variety')}` / 调色 `{bundle['visual']['color_profile']}` / 美颜 `{bundle['visual'].get('beauty_mode', 'none')}` / 高光特写 `{bundle['visual'].get('spotlight_mode', 'zoom_145')}` / 动效 `{bundle['visual'].get('motion_preset', 'v1_minimal')}`",
    ]
    sel_ids = bundle["visual"].get("selected_assets") or []
    if sel_ids:
        lib_map = {a["id"]: a for a in list_effect_assets(base).get("assets", [])}
        chosen_desc = []
        for aid in sel_ids:
            info = lib_map.get(aid)
            if info:
                ref_str = f"（参考代码 `{info['reference_codes'][0]}`）" if info.get("reference_codes") else ""
                chosen_desc.append(f"[{info['code']}] {info['name']}{ref_str}")
            else:
                chosen_desc.append(aid)
        lines.append(f"- **已选用特效资产库**：{'；'.join(chosen_desc)}")
    if notes:
        lines.append(f"- **补充要求**：{notes}")
    lines.extend([
        "",
        "请完成以下步骤：",
        "1. 检查素材转写与首中尾联系表，找准本批次的核心高光与叙事主线；",
        "2. 编写完整故事梗概与分镜选片台账（`故事线*.md`，第 8 列写明「建议动效」，如 `[roastMeter:浅中烘]`、`[flavorRadar:柑橘果酸,白花香]`、`[brewRecipeCard:15g,92°C,1:15,2:10]`、`[tastingVerdict:果酸干净|闭眼入]`、`[doodleCallout:pour_over_v60:手冲细节]`、`[statCounter:¥68:实付]`、`[keywordHighlight:直接封神]`）并同步写入 `*_script.json` 的 `beat[\"effects\"]`（Motion Engine v2 将按 Priority 0 最高优先级渲染）；",
        "3. 核查隐私打码、倒拍矫正与原片 EOF 切口完整性，准备好后告诉我，我在前端工作台点「刷新同步」即可预览、替换动效并出片审稿。",
    ])
    return "\n".join(lines) + "\n"
