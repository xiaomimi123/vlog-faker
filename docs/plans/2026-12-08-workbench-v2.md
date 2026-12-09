# VlogCraft Studio V2 工作台实施计划

**Goal:** 将 VlogCraft 前端工作台升级为轻量流畅的 6 步「进度可视化 + 动效选型 + 片段级审片意见」工作台，打通与本地 AI 导演的双向闭环（方案 A）。

**Architecture:** 延续零构建原生前后端（Python `ThreadingHTTPServer` + 原生 HTML/CSS/JS），在 `studio_service.py` / `server.py` 增量扩展空任务创建、流式素材上传与移除、动效套件预设、一键出片流水线、精确时间轴映射与审稿意见 CRUD/导出接口；前端按 6 步主线重构 `index.html`、`styles.css`、`icons.js`、`api.js`、`app.js`，并保持全部旧路由与已有项目目录向后兼容。

**Tech Stack:** Python 3, FFmpeg, Vanilla JS/CSS, unittest

**Spec:** [docs/specs/2026-12-08-workbench-v2-design.md](../specs/2026-12-08-workbench-v2-design.md)

## Global Constraints
- 全站零 Emoji、零外部 CDN 链接（由 `test_static_assets_zero_emoji_and_zero_external_cdn` 强校验）。
- 彻底停用右上角 `N× ⏩` 倍速胶囊（前端无入口，后端 `overlay_composer.py` 默认关闭）。
- 所有文件读写与流式上传严格经 `safe_resolve` 限制在工作区根目录内，上传文件仅允许视频扩展名。
- 保留现有 `output/*` 项目与全部历史 API 路由兼容。

## Review Focus
- 空任务创建（尚无任何素材）时，加载项目、切换步骤 02–06 均不崩溃且给出清晰引导。
- 大视频文件上传必须按 chunk 流式写入磁盘，避免整文件读入内存；文件名清洗防止路径穿越。
- 已有旧项目（无 `render_meta.json` 或无 `versions`）打开 06 审片台时，自动按脚本时长降级估算时间轴映射并兼容单版本播放。
- 审稿意见自动截帧与 `review_notes.json` 持久化在刷新或重启服务后完整保留，导出 Markdown 包含精确时间点、镜头号、原素材、裁剪区间与对应字幕。
- 停用倍速胶囊后 `build_overlay_schedule` 与既有 `test_speech_boundary_snap_and_mux_with_overlays` 全部通过。

---

### Task 1: 后端服务层与 HTTP 接口增量扩展
**Files:**
- Modify: `vlogcraft/edit/render/overlay_composer.py`
- Modify: `vlogcraft/ui/studio_service.py`
- Modify: `vlogcraft/ui/server.py`
- Test: `tests/test_ui_workbench.py`

**Interfaces:**
- Produces:
  - `get_motion_presets(root) -> Dict[str, Any]`
  - `upload_material_stream(root, project_id, filename, stream, length) -> Dict[str, Any]`
  - `attach_source_dir_to_project(root, project_id, source_dir, hardlink=True) -> Dict[str, Any]`
  - `remove_material_from_project(root, project_id, filename) -> Dict[str, Any]`
  - `run_full_produce_task(ctx, root, project_id, preview=False, run_asr=True) -> Dict[str, Any]`
  - `get_project_timeline_map(root, project_id) -> Dict[str, Any]`
  - `list_review_notes(root, project_id) / add_review_note(...) / update_review_note(...) / delete_review_note(...) / export_review_markdown(...)`

### Task 2: 暖白编辑室 6 步前端重构与片段级审片台
**Files:**
- Modify: `vlogcraft/ui/static/icons.js`
- Modify: `vlogcraft/ui/static/api.js`
- Modify: `vlogcraft/ui/static/styles.css`
- Modify: `vlogcraft/ui/static/index.html`
- Modify: `vlogcraft/ui/static/app.js`

### Task 3: 自动化单测与回归验证
**Files:**
- Modify: `tests/test_ui_workbench.py`
- Run: `.venv/bin/python -m unittest tests/test_vlogcraft.py tests/test_ui_workbench.py -v`

### Task 4: 本地真实服务启动与页面交互实测 + 文档同步
**Files:**
- Modify: `CHANGELOG.md`
- Modify: `README.md`
