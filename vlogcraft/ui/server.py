import http.server
import json
import mimetypes
import os
import re
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Optional

from ..clean import clean_workspace_caches
from ..edit.export.jianying_exporter import export_to_jianying_draft
from ..edit.plan.planner import plan_timeline
from ..edit.render.ffmpeg_renderer import render_timeline
from ..eval.fidelity import evaluate_fidelity
from ..eval.qa_gate import run_project_qa_gate
from ..templates.manager import get_template, list_templates
from .publish_copy import reset_deliverable_publish_copy, save_deliverable_publish_copy
from .studio_service import (
    TASKS,
    add_review_note,
    append_vault_clip_to_project_bundle,
    attach_source_dir_to_project,
    bind_template_default_bgm,
    build_director_handoff_prompt,
    create_project,
    delete_review_note,
    dispatch_project_reviews_to_agent,
    export_project_jianying,
    export_project_short_clip_bundle,
    export_review_markdown,
    extract_clean_bgm_loop,
    generate_story_outline_for_project,
    get_agent_bridge_capabilities,
    get_audio_library,
    get_batch_materials,
    get_global_lexicon,
    get_motion_catalog,
    get_motion_presets,
    get_project_agent_dispatch_status,
    get_project_sku_sheet_bundle,
    get_publish_analytics_board,
    list_effect_assets,
    get_or_create_clip_thumb,
    get_or_create_effect_frame,
    get_or_create_grid_frame,
    get_project_timeline_map,
    get_workspace_overview,
    get_workspace_root,
    list_bgms,
    list_deliverables,
    list_review_notes,
    load_project_bundle,
    recommend_project_shorts_bundle,
    remove_material_from_project,
    run_batch_asr_and_outline_task,
    run_full_produce_task,
    run_funasr_captions_task,
    run_import_task,
    run_mux_final_task,
    run_qa_eval_task,
    run_render_base_task,
    run_sample_chapter_task,
    safe_resolve,
    save_audio_config,
    save_captions,
    save_cover_png,
    save_effect_asset,
    save_global_lexicon,
    save_project_effect_assets,
    save_project_script,
    save_project_sku_sheet,
    save_publish_tracker_entry,
    save_qa_state,
    save_sku_summary_png,
    save_story_outline,
    save_vault_item,
    save_visual_config,
    search_material_vault,
    select_project_storyline,
    set_project_primary_version,
    split_storyline_to_project,
    sync_project_sku_to_effects,
    sync_project_sku_to_publish_copy,
    update_beat_effects,
    update_clip_tags,
    update_review_note,
    upload_material_stream,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


class VlogCraftThreadingServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    workspace_root: Optional[Path] = None

    def handle_error(self, request: Any, client_address: Any) -> None:
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


class VlogCraftHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output concise and clean
        pass

    def end_headers(self) -> None:
        has_cc = any(
            isinstance(h, (bytes, bytearray)) and h.lower().startswith(b"cache-control:")
            for h in getattr(self, "_headers_buffer", [])
        )
        if not has_cc:
            self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    @property
    def root_dir(self) -> Path:
        custom = getattr(self.server, "workspace_root", None)
        return get_workspace_root(custom)

    def translate_path(self, path: str) -> str:
        clean_path = path.split("?")[0].split("#")[0]
        if clean_path in ("", "/"):
            return str(STATIC_DIR / "index.html")
        rel = clean_path.lstrip("/")
        candidate = (STATIC_DIR / rel).resolve()
        if not candidate.is_relative_to(STATIC_DIR.resolve()):
            return str(STATIC_DIR / "index.html")
        return str(candidate)

    def send_json(self, data: Any, status: int = 200) -> None:
        content = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        try:
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_error_json(self, status: int, msg: str) -> None:
        self.send_json({"error": msg}, status=status)

    def _read_json_body(self) -> Dict[str, Any]:
        content_len = int(self.headers.get("Content-Length", 0))
        if content_len <= 0:
            return {}
        raw = self.rfile.read(content_len).decode("utf-8")
        if not raw.strip():
            return {}
        return json.loads(raw)

    def _serve_file(
        self,
        file_path: Path,
        content_type: Optional[str] = None,
        download_name: Optional[str] = None,
    ) -> None:
        if not file_path.is_file():
            self.send_error_json(404, f"文件不存在: {file_path.name}")
            return

        file_size = file_path.stat().st_size
        ctype = content_type or mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        range_hdr = self.headers.get("Range")

        start = 0
        end = file_size - 1
        status = 200

        if range_hdr and file_size > 0:
            m = re.match(r"bytes=(\d*)-(\d*)", range_hdr.strip())
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = int(m.group(2))
                elif m.group(1):
                    end = file_size - 1
                else:
                    # suffix range bytes=-N
                    start = max(0, file_size - end)
                    end = file_size - 1
                end = min(end, file_size - 1)
                if start > end or start >= file_size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.end_headers()
                    return
                status = 206

        length = max(0, end - start + 1)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if download_name:
            safe_ascii = re.sub(r"[^A-Za-z0-9._-]+", "_", download_name).strip("_") or "video.mp4"
            utf8_enc = urllib.parse.quote(download_name, safe="")
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{safe_ascii}"; filename*=UTF-8\'\'{utf8_enc}',
            )
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.end_headers()

        try:
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(64 * 1024, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Filename")
        self.end_headers()

    def do_GET(self) -> None:
        url = urllib.parse.urlparse(self.path)
        path = url.path
        params = urllib.parse.parse_qs(url.query)

        try:
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path == "/api/workspace":
                self.send_json(get_workspace_overview(self.root_dir))
                return
            if path == "/api/agent-bridge":
                force = params.get("force", ["0"])[0] in ("1", "true", "True")
                self.send_json(get_agent_bridge_capabilities(force_refresh=force))
                return
            if path == "/api/motion-presets":
                self.send_json(get_motion_presets(self.root_dir))
                return
            if path == "/api/motion-catalog":
                self.send_json(get_motion_catalog(self.root_dir))
                return
            if path == "/api/effect-assets":
                self.send_json(list_effect_assets(self.root_dir))
                return
            if path == "/api/deliverables":
                self.send_json(list_deliverables(self.root_dir))
                return
            if path == "/api/lexicon-audio":
                self.send_json(get_audio_library(self.root_dir))
                return
            if path == "/api/vault":
                self.send_json(
                    search_material_vault(
                        self.root_dir,
                        query=params.get("q", [""])[0],
                        category=params.get("cat", ["all"])[0],
                        batch=params.get("batch", ["all"])[0],
                        tag=params.get("tag", [""])[0],
                        favorites_only=params.get("fav", ["0"])[0] in ("1", "true", "True"),
                    )
                )
                return
            if path == "/api/publish-board":
                self.send_json(get_publish_analytics_board(self.root_dir))
                return
            if path == "/api/clean-cache":
                keep_recent = int(params.get("keep_recent", ["2"])[0])
                self.send_json(clean_workspace_caches(self.root_dir, keep_recent=keep_recent, dry_run=True))
                return
            if path == "/api/bgms":
                self.send_json(list_bgms(self.root_dir))
                return
            if path == "/api/tasks":
                self.send_json(TASKS.list_all())
                return
            if path.startswith("/api/tasks/"):
                tid = urllib.parse.unquote(path[len("/api/tasks/"):])
                task = TASKS.get(tid)
                if not task:
                    self.send_error_json(404, "任务不存在")
                else:
                    self.send_json(task)
                return
            if path.startswith("/api/materials/"):
                batch = urllib.parse.unquote(path[len("/api/materials/"):])
                self.send_json(get_batch_materials(self.root_dir, batch))
                return
            if path == "/api/thumb":
                batch = params.get("batch", [""])[0]
                fname = params.get("file", [""])[0]
                slot = int(params.get("slot", ["1"])[0])
                jpg = get_or_create_clip_thumb(self.root_dir, batch, fname, slot=slot)
                self._serve_file(jpg, "image/jpeg")
                return
            if path == "/api/effect-frame":
                vpath = params.get("video", [""])[0]
                sec = float(params.get("sec", ["0.0"])[0])
                rot = params.get("rotate_180", ["0"])[0] in ("1", "true", "True")
                color = params.get("color", ["raw"])[0]
                beauty = params.get("beauty", ["none"])[0]
                spotlight = params.get("spotlight", ["none"])[0]
                jpg = get_or_create_effect_frame(
                    self.root_dir,
                    vpath,
                    sec=sec,
                    rotate_180=rot,
                    color_profile=color,
                    beauty_mode=beauty,
                    spotlight_mode=spotlight,
                )
                self._serve_file(jpg, "image/jpeg")
                return
            if path == "/api/frame":
                vpath = params.get("video", [""])[0]
                sec = float(params.get("sec", ["0.0"])[0])
                rot = params.get("rotate_180", ["0"])[0] in ("1", "true", "True")
                grid = params.get("grid", ["1"])[0] in ("1", "true", "True")
                jpg = get_or_create_grid_frame(self.root_dir, vpath, sec=sec, rotate_180=rot, show_grid=grid)
                self._serve_file(jpg, "image/jpeg")
                return
            if path in ("/api/media", "/api/video"):
                raw_p = params.get("path", [""])[0]
                if not raw_p:
                    self.send_error_json(400, "缺少 path 参数")
                    return
                target = safe_resolve(raw_p, self.root_dir)
                dl = params.get("download", ["0"])[0] in ("1", "true", "True")
                self._serve_file(target, download_name=target.name if dl else None)
                return
            if path.startswith("/api/projects/") and path.endswith("/timeline-map"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/timeline-map")])
                self.send_json(get_project_timeline_map(self.root_dir, pid))
                return
            if path.startswith("/api/projects/") and path.endswith("/qa-gate"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/qa-gate")])
                fast = params.get("fast", ["1"])[0] in ("1", "true", "True")
                self.send_json(run_project_qa_gate(self.root_dir, pid, fast=fast))
                return
            if path.startswith("/api/projects/") and path.endswith("/sku-sheet"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/sku-sheet")])
                self.send_json(get_project_sku_sheet_bundle(self.root_dir, pid))
                return
            if path.startswith("/api/projects/") and path.endswith("/shorts"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/shorts")])
                self.send_json(recommend_project_shorts_bundle(self.root_dir, pid))
                return
            if path.startswith("/api/projects/") and path.endswith("/reviews/export"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/reviews/export")])
                include_resolved = params.get("include_resolved", ["0"])[0] in ("1", "true", "True")
                md_text = export_review_markdown(self.root_dir, pid, include_resolved=include_resolved)
                if params.get("format", [""])[0] == "json":
                    self.send_json({"markdown": md_text})
                    return
                content = md_text.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{pid}_review_feedback.md"')
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            if path.startswith("/api/projects/") and path.endswith("/reviews/agent-status"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/reviews/agent-status")])
                self.send_json(get_project_agent_dispatch_status(self.root_dir, pid))
                return
            if path.startswith("/api/projects/") and path.endswith("/reviews"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/reviews")])
                self.send_json({"reviews": list_review_notes(self.root_dir, pid)})
                return
            if path.startswith("/api/projects/") and path.endswith("/handoff"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/handoff")])
                stage = params.get("stage", ["story"])[0]
                self.send_json({"prompt": build_director_handoff_prompt(self.root_dir, pid, stage=stage)})
                return
            if path.startswith("/api/projects/") and path.endswith("/story/export"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):-len("/story/export")])
                bundle = load_project_bundle(self.root_dir, pid)
                sb_rel = bundle["story"].get("storyboard_rel")
                if sb_rel:
                    sb_path = safe_resolve(sb_rel, self.root_dir)
                    md_text = sb_path.read_text(encoding="utf-8")
                else:
                    md_text = f"# {bundle['story']['title']}\n\n{bundle['story']['synopsis']}\n"
                content = md_text.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{pid}_storyboard.md"')
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            if path.startswith("/api/projects/"):
                pid = urllib.parse.unquote(path[len("/api/projects/"):])
                self.send_json(load_project_bundle(self.root_dir, pid))
                return

            # Legacy compatibility routes
            if path == "/api/templates":
                self.send_json(self.handle_get_templates())
                return
            if path == "/api/materials":
                self.send_json(self.handle_get_materials())
                return

            super().do_GET()
        except PermissionError as exc:
            self.send_error_json(403, str(exc))
        except FileNotFoundError as exc:
            self.send_error_json(404, str(exc))
        except ValueError as exc:
            self.send_error_json(400, str(exc))
        except Exception as exc:
            self.send_error_json(500, str(exc))

    def do_POST(self) -> None:
        url = urllib.parse.urlparse(self.path)
        path = url.path
        params = urllib.parse.parse_qs(url.query)

        # Binary streaming upload route handled before JSON body parsing
        m_upload = re.match(r"^/api/projects/([^/]+)/upload-materials$", path)
        if m_upload:
            try:
                pid = urllib.parse.unquote(m_upload.group(1))
                raw_fname = self.headers.get("X-Filename") or params.get("filename", [""])[0]
                fname = urllib.parse.unquote(raw_fname)
                content_len = int(self.headers.get("Content-Length", 0))
                res = upload_material_stream(self.root_dir, pid, fname, self.rfile, content_len)
                self.send_json(res)
            except PermissionError as exc:
                self.send_error_json(403, str(exc))
            except FileNotFoundError as exc:
                self.send_error_json(404, str(exc))
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            except Exception as exc:
                self.send_error_json(500, str(exc))
            return

        try:
            req_data = self._read_json_body()
        except Exception as exc:
            self.send_error_json(400, f"无效的 JSON 请求体: {exc}")
            return

        try:
            if path == "/api/projects":
                bundle = create_project(
                    self.root_dir,
                    req_data.get("project_name", ""),
                    req_data.get("batch_name", ""),
                    template_id=req_data.get("template_id", "laoma-vlog"),
                    title=req_data.get("title", ""),
                    notes=req_data.get("notes", ""),
                )
                self.send_json(bundle)
                return

            if path == "/api/import":
                root = self.root_dir
                task = TASKS.submit(
                    f"导入并建档：{req_data.get('batch_name', '')}",
                    lambda ctx: run_import_task(ctx, root, req_data),
                )
                self.send_json({"task": task})
                return

            if path.startswith("/api/materials/") and path.endswith("/tags"):
                batch = urllib.parse.unquote(path[len("/api/materials/"):-len("/tags")])
                fname = req_data.get("filename", "")
                res = update_clip_tags(self.root_dir, batch, fname, req_data.get("tags", {}))
                self.send_json({"ok": True, "tags": res})
                return

            if path == "/api/effect-assets":
                self.send_json(save_effect_asset(self.root_dir, req_data))
                return
            if path == "/api/lexicon":
                self.send_json(save_global_lexicon(self.root_dir, req_data))
                return
            if path == "/api/audio/bind-template-bgm":
                self.send_json(
                    bind_template_default_bgm(
                        self.root_dir,
                        req_data.get("template_id", ""),
                        req_data.get("bgm_rel", ""),
                    )
                )
                return
            if path == "/api/vault/item":
                self.send_json(save_vault_item(self.root_dir, req_data))
                return
            if path == "/api/publish-board/entry":
                self.send_json(save_publish_tracker_entry(self.root_dir, req_data))
                return
            if path == "/api/clean-cache":
                keep_recent = int(req_data.get("keep_recent", 2))
                dry_run = bool(req_data.get("dry_run", True))
                self.send_json(clean_workspace_caches(self.root_dir, keep_recent=keep_recent, dry_run=dry_run))
                return
            if path == "/api/deliverables/publish-copy":
                res = save_deliverable_publish_copy(
                    self.root_dir,
                    req_data.get("rel_path", ""),
                    platform=req_data.get("platform"),
                    title=req_data.get("title"),
                    desc=req_data.get("desc"),
                    tags=req_data.get("tags"),
                    platforms=req_data.get("platforms"),
                )
                self.send_json({"ok": True, "publish_copy": res})
                return
            if path == "/api/deliverables/publish-copy/reset":
                res = reset_deliverable_publish_copy(self.root_dir, req_data.get("rel_path", ""))
                self.send_json({"ok": True, "publish_copy": res})
                return
            if path == "/api/bgms/extract":
                res = extract_clean_bgm_loop(
                    self.root_dir,
                    req_data.get("src_path", ""),
                    float(req_data.get("start_s", 0.0)),
                    float(req_data.get("end_s", 10.0)),
                    float(req_data.get("target_duration_s", 120.0)),
                    req_data.get("out_name", "custom_bgm_loop"),
                )
                self.send_json(res)
                return

            # Project-scoped routes: /api/projects/<id>/<action>
            m_proj = re.match(r"^/api/projects/([^/]+)/(.+)$", path)
            if m_proj:
                pid = urllib.parse.unquote(m_proj.group(1))
                action = m_proj.group(2)
                root = self.root_dir

                if action == "story":
                    self.send_json(save_story_outline(root, pid, req_data))
                    return
                if action == "story/generate":
                    overwrite = bool(req_data.get("overwrite_script", True))
                    self.send_json(generate_story_outline_for_project(root, pid, overwrite_script=overwrite))
                    return
                if action == "story/asr-generate":
                    task = TASKS.submit(
                        f"补跑 ASR 并生成全篇故事梗概（{pid}）",
                        lambda ctx: run_batch_asr_and_outline_task(ctx, root, pid),
                    )
                    self.send_json({"task": task})
                    return
                if action == "storylines/select":
                    idx = int(req_data.get("index", 0))
                    self.send_json(select_project_storyline(root, pid, idx))
                    return
                if action == "storylines/split":
                    idx = int(req_data.get("index", 0))
                    new_name = req_data.get("new_project_name")
                    self.send_json(split_storyline_to_project(root, pid, idx, new_project_name=new_name))
                    return
                if action == "render-sample":
                    ch = req_data.get("chapter", "")
                    task = TASKS.submit(
                        f"单章试剪定调：{ch}",
                        lambda ctx: run_sample_chapter_task(ctx, root, pid, ch),
                    )
                    self.send_json({"task": task})
                    return
                if action == "audio":
                    self.send_json(save_audio_config(root, pid, req_data))
                    return
                if action == "script":
                    self.send_json(save_project_script(root, pid, req_data))
                    return
                if action == "visual":
                    self.send_json(save_visual_config(root, pid, req_data))
                    return
                if action == "effect-assets":
                    self.send_json(save_project_effect_assets(root, pid, req_data.get("asset_ids", [])))
                    return
                m_beff = re.match(r"^beats/(\d+)/effects$", action)
                if m_beff:
                    beat_idx = int(m_beff.group(1))
                    self.send_json(update_beat_effects(root, pid, beat_idx, req_data.get("effects", [])))
                    return
                if action == "render-base":
                    prev = bool(req_data.get("preview", False))
                    task = TASKS.submit(
                        f"渲染 C4 底片（{pid}）",
                        lambda ctx: run_render_base_task(ctx, root, pid, preview=prev),
                    )
                    self.send_json({"task": task})
                    return
                if action == "captions/transcribe":
                    task = TASKS.submit(
                        f"FunASR 批量逐字识别（{pid}）",
                        lambda ctx: run_funasr_captions_task(ctx, root, pid),
                    )
                    self.send_json({"task": task})
                    return
                if action == "captions":
                    self.send_json(
                        save_captions(
                            root,
                            pid,
                            req_data.get("captions", []),
                            corrections=req_data.get("corrections"),
                            sfx=req_data.get("sfx"),
                        )
                    )
                    return
                if action == "mux":
                    task = TASKS.submit(
                        f"烧录字幕与音效合片（{pid}）",
                        lambda ctx: run_mux_final_task(ctx, root, pid),
                    )
                    self.send_json({"task": task})
                    return
                if action == "cover":
                    self.send_json(
                        save_cover_png(
                            root,
                            pid,
                            req_data.get("clean_png_b64"),
                            req_data.get("safezone_png_b64"),
                            req_data.get("meta", {}),
                        )
                    )
                    return
                if action == "qa":
                    task = TASKS.submit(
                        f"三维量化验收（{pid}）",
                        lambda ctx: run_qa_eval_task(ctx, root, pid),
                    )
                    self.send_json({"task": task})
                    return
                if action == "qa/checks":
                    self.send_json(save_qa_state(root, pid, req_data.get("checks", {})))
                    return
                if action == "attach-source-dir":
                    res = attach_source_dir_to_project(
                        root,
                        pid,
                        req_data.get("source_dir", ""),
                        hardlink=bool(req_data.get("hardlink", True)),
                    )
                    self.send_json(res)
                    return
                if action == "remove-material":
                    res = remove_material_from_project(root, pid, req_data.get("filename", ""))
                    self.send_json(res)
                    return
                if action == "produce":
                    prev = bool(req_data.get("preview", False))
                    run_asr = bool(req_data.get("run_asr", True))
                    lbl = "快速预览出片 (540p)" if prev else "高清终版出片 (1080p)"
                    task = TASKS.submit(
                        f"{lbl}（{pid}）",
                        lambda ctx: run_full_produce_task(ctx, root, pid, preview=prev, run_asr=run_asr),
                    )
                    self.send_json({"task": task})
                    return
                if action == "reviews":
                    self.send_json(add_review_note(root, pid, req_data))
                    return
                if action == "reviews/dispatch":
                    self.send_json(dispatch_project_reviews_to_agent(root, pid, req_data))
                    return
                m_rev_upd = re.match(r"^reviews/([^/]+)/update$", action)
                if m_rev_upd:
                    nid = urllib.parse.unquote(m_rev_upd.group(1))
                    self.send_json(update_review_note(root, pid, nid, req_data))
                    return
                m_rev_del = re.match(r"^reviews/([^/]+)/delete$", action)
                if m_rev_del:
                    nid = urllib.parse.unquote(m_rev_del.group(1))
                    self.send_json(delete_review_note(root, pid, nid))
                    return
                if action == "export-jianying":
                    self.send_json(export_project_jianying(root, pid, draft_name=req_data.get("draft_name")))
                    return
                if action == "versions/primary":
                    self.send_json(set_project_primary_version(root, pid, req_data.get("rel_path", "")))
                    return
                if action == "sku-sheet":
                    self.send_json(save_project_sku_sheet(root, pid, req_data))
                    return
                if action == "sku-sheet/sync-effects":
                    self.send_json(sync_project_sku_to_effects(root, pid))
                    return
                if action == "sku-sheet/sync-publish":
                    self.send_json(sync_project_sku_to_publish_copy(root, pid))
                    return
                if action == "sku-sheet/card-png":
                    self.send_json(save_sku_summary_png(root, pid, req_data.get("png_b64", "")))
                    return
                if action == "vault-append":
                    self.send_json(append_vault_clip_to_project_bundle(root, pid, req_data))
                    return
                if action == "shorts/export":
                    title_lbl = str(req_data.get("title") or "高光切片")
                    task = TASKS.submit(
                        f"导出高光切片：{title_lbl}（{pid}）",
                        lambda ctx: export_project_short_clip_bundle(root, pid, req_data),
                    )
                    self.send_json({"task": task})
                    return

            # Legacy compatibility routes
            if path == "/api/plan":
                self.send_json(self.handle_plan(req_data))
                return
            if path == "/api/render":
                self.send_json(self.handle_render(req_data))
                return
            if path == "/api/eval":
                self.send_json(self.handle_eval(req_data))
                return
            if path == "/api/export-jianying":
                self.send_json(self.handle_export_jianying(req_data))
                return

            self.send_error_json(404, f"API 路由未找到: {path}")
        except PermissionError as exc:
            self.send_error_json(403, str(exc))
        except FileNotFoundError as exc:
            self.send_error_json(404, str(exc))
        except ValueError as exc:
            self.send_error_json(400, str(exc))
        except Exception as exc:
            self.send_error_json(500, str(exc))

    # ---------------- LEGACY HANDLERS ----------------

    def handle_get_templates(self):
        tpls = list_templates(str(self.root_dir / "library" / "templates"))
        res = []
        for t in tpls:
            try:
                full = get_template(t["id"], base_dir=self.root_dir / "library" / "templates")
                sec = full.get("structure", {}).get("sections", [])
                hook_s = next((s for s in sec if s["role"] == "hook"), {})
                body_s = next((s for s in sec if s["role"] == "body"), {})
                t["hook_p50"] = f"{hook_s.get('shot_len_s', {}).get('p50', 1.2)}s"
                t["body_p50"] = f"{body_s.get('shot_len_s', {}).get('p50', 2.0)}s"
            except Exception:
                pass
            res.append(t)
        return res

    def handle_get_materials(self):
        mat_dir = self.root_dir / "library" / "materials"
        if not mat_dir.exists():
            return ["batch_demo"]
        batches = [p.name for p in mat_dir.iterdir() if p.is_dir() and not p.name.startswith(".")]
        return batches if batches else ["batch_demo"]

    def handle_plan(self, data: Dict[str, Any]):
        tpl_id = data.get("template", "xusiying-vlog")
        batch = data.get("batch", "batch_demo")
        duration = float(data.get("duration", 15.0))
        title = data.get("title", "")

        batch_dir = safe_resolve(f"library/materials/{batch}", self.root_dir)
        analysis_file = batch_dir / "analysis.json"
        if not analysis_file.is_file():
            from ..edit.analyze.material_analyzer import analyze_materials
            analyze_materials(batch_dir, output_file=analysis_file)

        tpl_data = get_template(tpl_id, base_dir=self.root_dir / "library" / "templates")
        timeline = plan_timeline(tpl_data, analysis_file, target_duration=duration)
        if title:
            timeline["tracks"]["overlays"] = [{"type": "title_card", "text": title}]

        out_dir = safe_resolve(f"output/project_{batch}", self.root_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "timeline.json", "w", encoding="utf-8") as f:
            json.dump(timeline, f, ensure_ascii=False, indent=2)
        return {"timeline": timeline, "file": str(out_dir / "timeline.json")}

    def handle_render(self, data: Dict[str, Any]):
        timeline = data.get("timeline")
        title = data.get("title")
        out_path = safe_resolve(f"output/web_render/render_{int(os.times().elapsed * 100)}.mp4", self.root_dir)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        return render_timeline(timeline, out_path, preview=False, title=title)

    def handle_eval(self, data: Dict[str, Any]):
        video_p = safe_resolve(data.get("video", ""), self.root_dir)
        tpl = get_template(data.get("template"), base_dir=self.root_dir / "library" / "templates")
        return evaluate_fidelity(video_p, tpl)

    def handle_export_jianying(self, data: Dict[str, Any]):
        timeline = data.get("timeline")
        draft_dir = export_to_jianying_draft(timeline)
        return {"draft_dir": str(draft_dir)}


def run_server(port: int = 8765, workspace_root: Optional[Path] = None) -> None:
    server = VlogCraftThreadingServer(("", port), VlogCraftHandler)
    if workspace_root is not None:
        server.workspace_root = Path(workspace_root).resolve()
    actual_port = server.server_address[1]
    print("==================================================")
    print("VlogCraft Studio Web UI is running at:")
    print(f"http://127.0.0.1:{actual_port}")
    print("==================================================")
    with server:
        server.serve_forever()
