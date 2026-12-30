"""Direct review-to-agent dispatch & live conversation tracking (Sidecar `agentapi` + `ConversationService`)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .reviews_service import list_review_notes
from .workspace_paths import _read_json_safe, get_workspace_root, safe_resolve

SIDECAR_ID = "vlogcraft-studio"
_UUID_RE = re.compile(r"\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b", re.I)

_SIDECAR_STATUS_CACHE: Dict[str, Any] = {"ts": 0.0, "data": {"discovered": False, "enabled": False, "status": "UNKNOWN", "last_error": ""}}


def _dispatch_file(proj_dir: Path) -> Path:
    return proj_dir / "agent_dispatch.json"


def _ls_post_json(
    service_path: str,
    payload: Dict[str, Any],
    csrf_header: str = "x-antigravity-csrf-token",
    timeout: float = 6.0,
) -> Dict[str, Any]:
    """Send a Connect HTTP+JSON POST request to the local Antigravity Language Server (bypassing proxies)."""
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr or not csrf:
        raise RuntimeError("未检测到本地 Antigravity 语言服务环境变量（请通过 Sidecar 或 Antigravity 终端启动服务）")
    url = f"http://{addr}/{service_path.lstrip('/')}"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            csrf_header: csrf,
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}


def _query_sidecar_live_state(force: bool = False) -> Dict[str, Any]:
    now = time.time()
    if not force and (now - float(_SIDECAR_STATUS_CACHE["ts"])) < 5.0:
        return dict(_SIDECAR_STATUS_CACHE["data"])
    info = {"discovered": False, "enabled": False, "status": "UNKNOWN", "last_error": ""}
    if os.environ.get("ANTIGRAVITY_LS_ADDRESS") and os.environ.get("ANTIGRAVITY_CSRF_TOKEN"):
        try:
            res = _ls_post_json(
                "exa.language_server_pb.LanguageServerService/GetSidecars",
                {},
                csrf_header="x-codeium-csrf-token",
                timeout=3.0,
            )
            for item in (res.get("sidecars") or []):
                if isinstance(item, dict) and item.get("sidecarId") == SIDECAR_ID:
                    ucfg = item.get("userConfig") if isinstance(item.get("userConfig"), dict) else {}
                    info = {
                        "discovered": True,
                        "enabled": bool(ucfg.get("enabled", False)),
                        "status": str(item.get("status") or "UNKNOWN"),
                        "last_error": str(item.get("lastError") or ""),
                    }
                    break
        except Exception:
            pass
    _SIDECAR_STATUS_CACHE["ts"] = now
    _SIDECAR_STATUS_CACHE["data"] = info
    return dict(info)


def get_agent_bridge_capabilities(force_refresh: bool = False) -> Dict[str, Any]:
    """Inspect available local Antigravity dispatch drivers (`agentapi` CLI vs `ConversationService` RPC)."""
    agentapi_bin = shutil.which("agentapi")
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    ls_csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    ls_ready = bool(ls_addr and ls_csrf)
    sidecar_managed = os.environ.get("VLOGCRAFT_SIDECAR_MANAGED") == "1"
    use_sidecar_agentapi = bool(sidecar_managed and agentapi_bin)
    sc_state = _query_sidecar_live_state(force=force_refresh)

    if use_sidecar_agentapi:
        driver = "agentapi"
        driver_label = "Sidecar 常驻直连（支持多轮会话续改）"
    elif ls_ready:
        driver = "conversation_service"
        driver_label = "本地智能体直连（启用 Sidecar 可解锁多轮续改）"
    elif agentapi_bin:
        driver = "agentapi"
        driver_label = "agentapi 直连"
    else:
        driver = "offline"
        driver_label = "离线模式（请启用 Sidecar 或复制指令）"

    return {
        "ready": bool(use_sidecar_agentapi or ls_ready or agentapi_bin),
        "driver": driver,
        "driver_label": driver_label,
        "supports_multi_turn": use_sidecar_agentapi,
        "ls_rpc_ready": ls_ready,
        "sidecar_managed": sidecar_managed,
        "sidecar_id": SIDECAR_ID,
        "sidecar_discovered": sc_state["discovered"],
        "sidecar_enabled": sc_state["enabled"],
        "sidecar_status": sc_state["status"],
        "sidecar_last_error": sc_state["last_error"],
    }


def _collect_project_media_baseline(base: Path, bundle: Dict[str, Any]) -> Tuple[float, int, str]:
    vid_rel = bundle["project"].get("final_mp4_rel") or bundle["project"].get("base_mp4_rel") or ""
    mtime = 0.0
    if vid_rel:
        try:
            vp = safe_resolve(vid_rel, base)
            if vp.is_file():
                mtime = float(vp.stat().st_mtime)
        except Exception:
            mtime = 0.0
    proj_dir = safe_resolve(f"output/{bundle['project']['id']}", base)
    for mp4 in proj_dir.rglob("*.mp4"):
        try:
            mtime = max(mtime, float(mp4.stat().st_mtime))
        except OSError:
            pass
    vers_cnt = len(bundle.get("versions") or [])
    return mtime, vers_cnt, vid_rel


def build_autonomous_dispatch_prompt(
    base: Path,
    project_id: str,
    bundle: Dict[str, Any],
    notes: List[Dict[str, Any]],
    dispatch_id: str,
    extra_instruction: str = "",
    is_followup: bool = False,
) -> str:
    """Build a self-contained closed-loop execution prompt for the local AI Director agent."""
    script_rel = bundle["project"].get("script_rel") or f"output/{project_id}/{project_id}_script.json"
    cur_video = bundle["project"].get("final_mp4_rel") or bundle["project"].get("base_mp4_rel") or "待渲染"
    batch_name = bundle["project"].get("material_batch") or ""

    def _fmt_ts(sec: Any) -> str:
        if sec is None:
            return "整片"
        s = max(0.0, float(sec))
        return f"{int(s // 60):02d}:{s % 60:05.2f}"

    header = (
        f"[VlogCraft 审稿派单 · {dispatch_id}] "
        + ("请在本项目既有上下文基础上继续执行新一轮审片精修：" if is_followup else "请担任 VlogCraft AI 导演，按工作区 AGENTS.md 规范自动完成以下审片修改并闭环回写状态：")
    )
    lines = [
        header,
        "",
        "## 一、项目上下文与目标路径",
        f"- **工作区根目录**：`{base}`",
        f"- **项目 ID / 目录**：`{project_id}` (`output/{project_id}`)",
        f"- **项目标题**：{bundle['story'].get('title') or project_id}",
        f"- **素材目录**：`library/materials/{batch_name}`",
        f"- **剧本文件**：`{script_rel}`",
        f"- **工作台状态文件**：`output/{project_id}/workbench_state.json`",
        f"- **当前审阅视频**：`{cur_video}`",
        f"- **审稿记录文件**：`output/{project_id}/review_notes.json`",
        f"- **派单状态文件**：`output/{project_id}/agent_dispatch.json`",
        "",
        f"## 二、本轮待执行修改清单（共 {len(notes)} 条）",
    ]

    if not notes and extra_instruction:
        lines.append(f"1. **[附加指令]** {extra_instruction}")
    else:
        for idx, n in enumerate(notes, 1):
            nid = n.get("id", "")
            scope_lbl = "整片通用" if n.get("scope") == "global" else f"`{_fmt_ts(n.get('time_s'))}`"
            beat_lbl = f" · 镜头 #{n['beat_no']}" if n.get("beat_no") else ""
            src_lbl = f" `{n['src']}`" if n.get("src") else ""
            trim_lbl = f"（原裁剪 {n['trim_range']}）" if n.get("trim_range") else ""
            lines.append(f"### {idx}. [{n.get('category', '精修')}] {scope_lbl}{beat_lbl}{src_lbl}{trim_lbl}  *(ID: `{nid}`)*")
            lines.append(f"- **用户修改要求**：{n.get('comment', '')}")
            rep = n.get("replace_effect")
            if isinstance(rep, dict) and (rep.get("name") or rep.get("engine_type")):
                lines.append(
                    f"- **指定替换动效**：`{rep.get('engine_type') or rep.get('code')}`"
                    f"（名称：{rep.get('name', '')}，主题：`{rep.get('theme', '')}`，插画：`{rep.get('icon', '')}`）"
                )
            if n.get("caption_text"):
                lines.append(f"- **对应台词字幕**：{n['caption_text']}")
            if n.get("snapshot_rel"):
                lines.append(f"- **现场参考截帧**：`{n['snapshot_rel']}`（涉及画面遮挡/打码/构图时请先用 `read_file` 查看）")
            lines.append("")

        if extra_instruction:
            lines.extend([
                "### 补充全局说明",
                f"- {extra_instruction}",
                "",
            ])

    note_ids_json = json.dumps([n.get("id") for n in notes if n.get("id")], ensure_ascii=False)
    lines.extend([
        "## 三、自动执行与前端闭环协议（必须逐项完成）",
        "1. **精准修改配置**：按上述意见修改对应的剧本切口/动效（`*_script.json`）、字幕（`workbench_state.json` 的 `captions` 与 `.ass`）或隐私打码坐标（打码前务必叠加 100px 坐标网格核准）。",
        "2. **快速渲染新版预览（保留历史版本）**：渲染新版审稿预览 `.mp4`（默认使用快速 `720p`/`540p` 预览配置以加速反馈，除非意见明确要求导出 `1080p` 终版），并将新生成的视频追加/置顶写入 `output/"
        + f"{project_id}/workbench_state.json` 的 `versions` 数组（不要删除旧版 `.mp4`）。",
        f"3. **回写审稿意见状态**：修改并渲染验证通过后，更新 `output/{project_id}/review_notes.json`，将本轮已处理的意见 ID `{note_ids_json}` 的 `\"status\"` 设为 `\"resolved\"`。若有无法自动处理的条目，保留 `\"open\"` 并在下方 summary 说明原因。",
        "4. **Agent 自主沉淀与维护（无需人工填表）**：若本轮修正了高频错别字或专词，顺手运行 `python -m vlogcraft lexicon add <错词> <正词>` 写入全局词库；若需借用往期空镜/人物表情包，直接运行 `python -m vlogcraft vault search <关键词>` 检索；若是多款测评且修改了价格/票数/结论，同步更新 `sku_sheet.json` 并运行 `python -m vlogcraft sku sync " + project_id + "`。",
        f"5. **回写派单完成标记**：最后更新 `output/{project_id}/agent_dispatch.json`，将 `\"status\"` 设为 `\"completed\"`，写入 `\"completed_at\"`、`\"result_video_rel\"`（新版视频相对工作区路径）以及简明中文修改摘要 `\"last_summary\"`，以便前端审片台自动刷新切换到新版成片。",
    ])
    return "\n".join(lines).strip() + "\n"


def _invoke_agentapi_cli(
    agentapi_bin: str,
    prompt: str,
    title: str = "",
    model: str = "pro",
    reuse_conv_id: Optional[str] = None,
) -> Tuple[str, str]:
    """Invoke `agentapi` inside an Antigravity Sidecar; returns `(conversation_id, mode)`."""
    model_arg = model if model in ("flash_lite", "flash", "pro") else "pro"
    if reuse_conv_id:
        attempts = [
            [agentapi_bin, "send-message", "--as-user", f"--model={model_arg}", reuse_conv_id, prompt],
            [agentapi_bin, "send-message", "--as-user", reuse_conv_id, prompt],
            [agentapi_bin, "send-message", reuse_conv_id, prompt],
        ]
        last_err = ""
        for cmd in attempts:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if res.returncode == 0:
                return reuse_conv_id, "send-message"
            last_err = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"agentapi send-message 调用失败: {last_err}")

    title_flags = [f"--title={title}"] if title else []
    attempts = [
        [agentapi_bin, "new-conversation", f"--model={model_arg}", *title_flags, prompt],
        [agentapi_bin, "new-conversation", f"--model={model_arg}", prompt],
        [agentapi_bin, "new-conversation", prompt],
    ]
    last_err = ""
    for cmd in attempts:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if res.returncode == 0:
            combined = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
            try:
                parsed = json.loads(combined)
                if isinstance(parsed, dict):
                    cid = parsed.get("conversationId") or (parsed.get("conversation") or {}).get("id") or parsed.get("id")
                    if cid:
                        return str(cid), "new-conversation"
            except Exception:
                pass
            m_uuid = _UUID_RE.search(combined)
            if m_uuid:
                return m_uuid.group(1), "new-conversation"
            # Fallback: look up most recent conversation via ConversationService if LS env is available
            if os.environ.get("ANTIGRAVITY_LS_ADDRESS") and os.environ.get("ANTIGRAVITY_CSRF_TOKEN"):
                try:
                    listed = _ls_post_json("product.v1.ConversationService/ListConversations", {"pageSize": 5})
                    convs = listed.get("conversations") or []
                    if convs and isinstance(convs[0], dict) and convs[0].get("id"):
                        return str(convs[0]["id"]), "new-conversation"
                except Exception:
                    pass
            return "", "new-conversation"
        last_err = (res.stderr or res.stdout or "").strip()
    raise RuntimeError(f"agentapi new-conversation 调用失败: {last_err}")


def _invoke_conversation_service_create(
    prompt: str,
    title: str,
    project_id: str,
    dispatch_id: str,
    model: str = "pro",
) -> Tuple[str, str]:
    """Fallback direct RPC via local `ConversationService/CreateConversation`."""
    model_arg = model if model in ("flash_lite", "flash", "pro") else "pro"
    req_body: Dict[str, Any] = {
        "title": title,
        "model": model_arg,
        "tags": ["vlogcraft-review", project_id, dispatch_id],
        "prompt": [{"text": prompt}],
    }
    agy_proj = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
    if agy_proj:
        req_body["projectId"] = agy_proj
    resp = _ls_post_json("product.v1.ConversationService/CreateConversation", req_body, timeout=10.0)
    conv = resp.get("conversation") if isinstance(resp.get("conversation"), dict) else {}
    cid = str(conv.get("id") or "")
    if not cid:
        raise RuntimeError("ConversationService 未返回有效的会话 ID")
    return cid, "create-conversation"


def dispatch_reviews_to_agent(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Callable[[Path, str], Dict[str, Any]],
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Package open review notes for `project_id` and dispatch directly to the local Antigravity agent."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"项目不存在: {project_id}")

    req = payload or {}
    cur_status = get_agent_dispatch_status(base, project_id, bundle_loader=bundle_loader)
    if cur_status.get("status") == "running" and not req.get("force"):
        raise ValueError("当前已有 AI 导演任务正在改片中，请等待本轮完成后再派单（或勾选强制重派）")

    all_notes = list_review_notes(base, project_id)
    open_notes = [n for n in all_notes if n.get("status", "open") != "resolved"]
    req_ids = [str(x).strip() for x in (req.get("note_ids") or []) if str(x).strip()]
    if req_ids:
        id_set = set(req_ids)
        target_notes = [n for n in open_notes if n.get("id") in id_set]
    else:
        target_notes = open_notes

    extra_instruction = str(req.get("extra_instruction") or "").strip()
    if not target_notes and not extra_instruction:
        raise ValueError("当前没有待处理的审稿意见，请先输入修改意见后再派单")

    caps = get_agent_bridge_capabilities()
    if not caps["ready"]:
        raise RuntimeError(
            "当前服务尚未连接本地 Antigravity 智能体桥：请在聊天卡片中启用 VlogCraft Sidecar，或通过 Antigravity 启动服务"
        )

    bundle = bundle_loader(base, project_id)
    dispatch_id = f"dsp_{uuid.uuid4().hex[:8]}"
    model = str(req.get("model") or "pro").strip()
    if model not in ("flash_lite", "flash", "pro"):
        model = "pro"

    prev_conv_id = str(cur_status.get("conversation_id") or "").strip()
    want_reuse = bool(req.get("reuse_conversation", True))
    agentapi_bin = shutil.which("agentapi")
    use_sidecar_agentapi = bool(caps["driver"] == "agentapi" and agentapi_bin)
    can_reuse = bool(caps["supports_multi_turn"] and want_reuse and prev_conv_id)

    prompt = build_autonomous_dispatch_prompt(
        base,
        project_id,
        bundle,
        target_notes,
        dispatch_id=dispatch_id,
        extra_instruction=extra_instruction,
        is_followup=can_reuse,
    )

    story_title = str(bundle.get("story", {}).get("title") or project_id).strip()
    conv_title = f"审片精修 · {story_title[:24]} ({len(target_notes)}条)"

    if use_sidecar_agentapi:
        try:
            conv_id, invoke_mode = _invoke_agentapi_cli(
                agentapi_bin,
                prompt,
                title=conv_title,
                model=model,
                reuse_conv_id=prev_conv_id if can_reuse else None,
            )
            driver_used = "agentapi"
        except Exception:
            if can_reuse:
                conv_id, invoke_mode = _invoke_agentapi_cli(
                    agentapi_bin, prompt, title=conv_title, model=model, reuse_conv_id=None
                )
                driver_used = "agentapi"
            elif caps["ls_rpc_ready"]:
                conv_id, invoke_mode = _invoke_conversation_service_create(
                    prompt=prompt, title=conv_title, project_id=project_id, dispatch_id=dispatch_id, model=model
                )
                driver_used = "conversation_service"
            else:
                raise
    else:
        conv_id, invoke_mode = _invoke_conversation_service_create(
            prompt=prompt,
            title=conv_title,
            project_id=project_id,
            dispatch_id=dispatch_id,
            model=model,
        )
        driver_used = "conversation_service"

    base_mtime, base_vers_cnt, base_vid_rel = _collect_project_media_baseline(base, bundle)
    now_ts = time.time()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prev_hist = list(cur_status.get("history") or [])[:9]

    record: Dict[str, Any] = {
        "project_id": project_id,
        "dispatch_id": dispatch_id,
        "status": "running",
        "driver": driver_used,
        "invoke_mode": invoke_mode,
        "model": model,
        "conversation_id": conv_id,
        "conversation_uri": f"conversation://{conv_id}" if conv_id else "",
        "title": conv_title,
        "dispatched_at": now_str,
        "dispatched_ts": now_ts,
        "completed_at": "",
        "note_ids": [n.get("id") for n in target_notes if n.get("id")],
        "note_count": len(target_notes),
        "baseline_mp4_mtime": base_mtime,
        "baseline_versions_count": base_vers_cnt,
        "baseline_video_rel": base_vid_rel,
        "result_video_rel": "",
        "run_state": "RUN_STATE_RUNNING",
        "last_summary": f"已向智能体派发 {len(target_notes)} 条审稿修改指令，正在读取项目并精修渲染...",
        "last_error": "",
        "history": [
            {
                "dispatch_id": dispatch_id,
                "conversation_id": conv_id,
                "dispatched_at": now_str,
                "note_count": len(target_notes),
                "mode": invoke_mode,
                "model": model,
            },
            *prev_hist,
        ],
    }
    _dispatch_file(proj_dir).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    record["bridge"] = caps
    return record


def get_agent_dispatch_status(
    root: Optional[Path | str],
    project_id: str,
    bundle_loader: Optional[Callable[[Path, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Read current agent dispatch state for `project_id`, polling live `GetConversation` & deliverable freshness."""
    base = get_workspace_root(root)
    proj_dir = safe_resolve(f"output/{project_id}", base)
    dfile = _dispatch_file(proj_dir)
    state: Dict[str, Any] = _read_json_safe(dfile, None) or {
        "project_id": project_id,
        "dispatch_id": "",
        "status": "idle",
        "driver": "",
        "invoke_mode": "",
        "model": "pro",
        "conversation_id": "",
        "conversation_uri": "",
        "dispatched_at": "",
        "completed_at": "",
        "note_ids": [],
        "note_count": 0,
        "result_video_rel": "",
        "run_state": "RUN_STATE_IDLE",
        "last_summary": "",
        "last_error": "",
        "history": [],
    }

    caps = get_agent_bridge_capabilities()
    just_completed = False

    if state.get("status") == "running":
        conv_id = str(state.get("conversation_id") or "").strip()
        elapsed_s = max(0.0, time.time() - float(state.get("dispatched_ts") or 0.0))
        dirty = False

        # 1. Check live runState via ConversationService RPC or `agentapi get-conversation-metadata`
        conv_obj: Dict[str, Any] = {}
        if conv_id and caps["ls_rpc_ready"]:
            try:
                resp = _ls_post_json(
                    "product.v1.ConversationService/GetConversation",
                    {"conversationId": conv_id},
                    timeout=4.0,
                )
                conv_obj = resp.get("conversation") if isinstance(resp.get("conversation"), dict) else resp
            except urllib.error.HTTPError as exc:
                if exc.code == 404 and elapsed_s >= 10.0:
                    state["status"] = "error"
                    state["last_error"] = "目标智能体会话不存在或已被删除"
                    dirty = True
            except Exception:
                pass
        elif conv_id and shutil.which("agentapi"):
            try:
                res_m = subprocess.run(
                    [str(shutil.which("agentapi")), "get-conversation-metadata", conv_id],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if res_m.returncode == 0 and res_m.stdout.strip():
                    parsed_m = json.loads(res_m.stdout.strip())
                    conv_obj = parsed_m.get("conversation") if isinstance(parsed_m.get("conversation"), dict) else parsed_m
            except Exception:
                pass

        if conv_obj:
            c_state = conv_obj.get("state") if isinstance(conv_obj.get("state"), dict) else {}
            run_st = str(c_state.get("runState") or conv_obj.get("runState") or "")
            summary = str(c_state.get("summary") or conv_obj.get("summary") or "").strip()
            if run_st and run_st != state.get("run_state"):
                state["run_state"] = run_st
                dirty = True
            if summary and summary != state.get("last_summary"):
                state["last_summary"] = summary
                dirty = True
            if run_st in ("RUN_STATE_IDLE", "RUN_STATE_CANCELLING") and elapsed_s >= 3.0:
                state["status"] = "completed"
                state["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                just_completed = True
                dirty = True

        # 2. Check deliverable & review-note freshness (handles sidecar runs even if GetConversation wasn't polled)
        notes_now = list_review_notes(base, project_id)
        tracked_ids = set(state.get("note_ids") or [])
        resolved_cnt = sum(
            1 for n in notes_now if n.get("id") in tracked_ids and n.get("status") == "resolved"
        )
        state["resolved_note_count"] = resolved_cnt

        if bundle_loader is not None:
            try:
                b_now = bundle_loader(base, project_id)
                cur_mtime, cur_vers_cnt, cur_vid_rel = _collect_project_media_baseline(base, b_now)
                base_mtime = float(state.get("baseline_mp4_mtime") or 0.0)
                base_vers = int(state.get("baseline_versions_count") or 0)
                new_video = (cur_mtime > base_mtime + 0.5) or (cur_vers_cnt > base_vers)
                if new_video and cur_vid_rel and not state.get("result_video_rel"):
                    state["result_video_rel"] = cur_vid_rel
                    dirty = True
                if (
                    state.get("status") == "running"
                    and tracked_ids
                    and resolved_cnt >= len(tracked_ids)
                    and new_video
                    and elapsed_s >= 3.0
                ):
                    state["status"] = "completed"
                    state["run_state"] = "RUN_STATE_IDLE"
                    state["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    just_completed = True
                    dirty = True
            except Exception:
                pass

        if just_completed and not state.get("last_summary"):
            state["last_summary"] = "智能体已完成本轮审稿精修，请刷新查看最新成片与意见状态。"

        if dirty:
            try:
                dfile.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError:
                pass

    out = dict(state)
    out["just_completed"] = just_completed
    out["bridge"] = caps
    return out
