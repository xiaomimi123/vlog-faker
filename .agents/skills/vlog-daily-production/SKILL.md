---
name: vlog-daily-production
description: >-
  End-to-end daily Vlog production workflow for this workspace using VlogCraft.
  Use when ingesting a new batch of raw Vlog footage (e.g., 11月23号vlog素材, 11月24阮总vlog素材),
  creating story outlines, planning multi-stage or full-day Vlog timelines, applying coordinate-grid
  privacy mosaics and beat-locked instrumental BGM, burning zero-drift subtitles, or exporting JianYing Pro drafts.
---

# 日常 Vlog 全篇生产工作流（VlogCraft 标准作业指南）

本技能固化了已在终版 V2 [full_vlog_v2_final.mp4](../../../output/2026-11-24_full_vlog/full_vlog_v2_final.mp4) 验证通过的 7 阶段日常 Vlog 剪辑生产流水线（`S4 综艺花字 + C4 鲜活调色 + V1 实用特效 + D1 强钩子封面 + FunASR 精校`）。所有底层参数与可直接复用的滤镜/词表模板见 [technical-spec.md](./references/technical-spec.md)。

## 阶段 1：全量素材盘点与视听建档
1. **先读历史经验**：查看 [docs/LESSONS.md](../../../docs/LESSONS.md)，避免重踩编码、字幕和混音坑。
2. **技术元信息探查**：使用 `probe_file` / `ffprobe` 批量扫描素材目录，记录每条 `.MOV`/`.mp4` 的时长、分辨率、旋转角、是否 `arib-std-b67`（HLG HDR）。
3. **全量中文 ASR 初筛**：优先调用 `transcribe_clips_with_funasr`（`.venv_asr` + Paraformer-Large + CT-Punc）生成带精准毫秒级时间戳的台词清单。
4. **视觉联系表建档**：为素材按首/中/尾抽取缩略帧拼成联系表，用 `read_file` 看图识别画面主体、倒置画面（`rotate_180`）、隐私风险与无马赛克高清封面候选帧。

## 阶段 2：故事梗概输出与人工拍板
1. 将零散素材按时间和事件串成清晰章节（Hook 快切 + 多幕日常推进 + 收尾彩蛋/下期预告）。
2. 为每个素材明确标注角色定位：**核心台词 / 笑点高光 / 结构空镜（建议 1.5x–4.0x 静音保留）/ 建议删除的灌水与敏感片段**。
3. 输出简洁的故事梗概与剪辑建议文档（`.md` 或 `.docx`），**等待用户确认故事线与删减范围后再写剪辑脚本**；多章节长片建议先剪最具代表性的 1 段（约 40–80s）给用户定调。

## 阶段 3：准备干净纯伴奏 BGM
1. 优先复用库中已按节拍对齐的纯伴奏无缝循环（如 `library/bgm/tianzhen_dj_inst_*.wav`，依成片时长选用对应长度并保证 BGM 时长 > 目标视频时长）。
2. 如用户指定新歌且含人声，按 [technical-spec.md](./references/technical-spec.md) 方法定位纯伴奏乐句、测算 BPM 拍点，用 `acrossfade=d=0.025` 做无缝循环并归一化至 `-14 LUFS`。

## 阶段 4：隐私坐标量测与分镜脚本编写
1. **坐标网格量测**：对所有需要打码的镜头，先从源片段裁帧叠加 `100px` 坐标网格图，用 `read_file` 读图确认精确 `(x, y, w, h)` 与开始/结束局部时间 `start_s / end_s`；移动物体拆成多段重叠 `0.1s` 的递进框。
2. **编写 `*_script.json` 与构建脚本**（参考范本 [build_full_vlog.py](../../../output/2026-11-24_full_vlog/build_full_vlog.py)）：
   - 开头放 `3` 个静音高频高光 `hook` 镜头（每镜约 `1.0–1.5s`，`cut` 硬切）；
   - 每个结构过渡空镜设 `keep_audio: false` 与 `1.2x–4.0x` 倍速；
   - 口播保留原声 `keep_audio: true`（视节奏微调 `1.0x–1.15x`），剔除断句边界的杂音、电话号与敏感数字；
   - 倒拍镜头标 `"rotate_180": true`。

## 阶段 5：C4 底片分级渲染与模块化 V1/S4 透明动效
1. **基础底片分级渲染（`C4`）**：通过 `build_timeline_from_script(..., include_captions=False)` 生成时间线，设 `tl["color_profile"] = "c4_vivid"`，显式设置 `bgm` 的 `gain_db` / `speech_gain_db` 后调用 `render_timeline(tl, base_mp4, preview=False)`，并保存精确 `clip_starts`、`clip_durs` 至 `*_render_meta.json`。
2. **渲染模块化 V1/S4 透明动效**：参照 [render_v2_overlays.mjs](../../../output/2026-11-24_full_vlog/render_v2_overlays.mjs) 通过 Chrome/Puppeteer 渲染 `1080×1920` 透明 ProRes 4444 `.mov`：开场标题微白闪（`3.6s`）、章节时间地点打卡（每章 `1` 个）、3–5 处道具/菜品签、高光金句上方 `Hannotate SC` 吐槽贴纸（`top: 232px`）、`5.0s` 透明片尾及 `progress_bar.png` 进度微线（已停用右上角倍速胶囊）。

## 阶段 6：FunASR 逐字重识别、S4 圆体字幕与音效合片
1. 仅对 `keep_audio: true` 且非 `hook`/`outro` 片段调用 `transcribe_clips_with_funasr(..., max_chars=12, loudnorm_audio=True, use_vad=True)` 获取精确口播起止，结合 `clip_starts[idx]` 与品牌/方言 `FUNASR_CORRECTIONS` 逐句核对（单行 `<= 12` 字）。
2. 调用 `generate_ass_subtitles(captions, ass_path, 1080, 1920, style_preset="s4_variety")` 生成 `Yuanti SC` 圆体+暖棕描边抖音安全区（`MarginV=440`）字幕文件。
3. 两段式合片（参考 [build_full_vlog_v2.py](../../../output/2026-11-24_full_vlog/build_full_vlog_v2.py)）：先叠入透明 `.mov` 与顶部滑行进度条，再烧录 `.ass` 并混入轻音量分层 SFX（`whoosh-soft` / `shutter` / `click` / `pop-light` / `sparkle`，片尾 `1.8s` 音频淡出 + `alimiter=limit=0.90`）。

## 阶段 7：强钩子双安全区封面、剪映草稿与三维度验收
1. **生成强钩子高清封面（默认 `D1` 风格）**：从无马赛克高光帧（或双场景对切）提炼「大白话反差/悬念/数字对比」钩子文案，确保全部文案与主体在 **`1:1` 核心安全区（`x: 76–1004, y: 180–1260`）** 内，同步导出干净图 + `_safezone.png` 核验图。
2. **导出剪映草稿**：回写 `captions` 至 `*_timeline.json`，调用 `export_to_jianying_draft(tl, draft_name=...)` 导出。
3. **三维度验收**：
   - [ ] **视觉复查**：抽取全片 12 点联系表 + 逐窗检查 `mosaic` / `rotate_180` / V1&S4 贴片位置 / C4 色彩；
   - [ ] **音频实听**：抽取片头、高光金句、片尾淡出 `.wav` 用 `read_file` 实听确认 SFX 与混音自然，并逐段核查所有 `keep_audio: true` 片段首尾（含原片 `EOF` 末尾）切口，确保语义完整无半截话；
   - [ ] **量化与单测**：`loudnorm` 核查响度、`max_chars <= 12`、`.venv/bin/python -m unittest tests/test_vlogcraft.py` 全过。

## 跨品类与快速迭代补充规范（必读）
1. **品类对标**：非日常 Vlog 题材（如产品测评、纯口播带货）禁止直接套用 `laoma-vlog` / `xusiying-vlog` 模板，必须先分析同品类参考视频提取节奏、花字、动效与声音配比。
2. **三段式渲染节奏**：① 动效/美颜/封面/评级贴纸改版先出 **5–15 秒最小测试单元** 供用户确认；② 初版整片审稿用 **快速预览画质**（`preview=True` 或 `720p + ultrafast + crf 26`）秒级出片审稿；③ 风格与动效全数拍板后，再跑原片最高画质终版导出。
