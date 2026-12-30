---
name: vlog-daily-production
description: >-
  End-to-end daily Vlog production workflow for this workspace using VlogCraft.
  Use when ingesting a new batch of raw Vlog footage (e.g., 11月23号vlog素材, 11月24阮总vlog素材),
  creating story outlines, planning multi-stage or full-day Vlog timelines, applying coordinate-grid
  privacy mosaics and beat-locked instrumental BGM, burning zero-drift subtitles, or exporting JianYing Pro drafts.
---

# 日常 Vlog 全篇生产工作流（Vlog V2 定稿标准）

本技能已升级至 **日常 Vlog V2 标准**，沉淀自标杆成片 [vlog_1223_v3_1080p_final.mp4](../../../output/2026-12-23_vlog/vlog_1223_v3_1080p_final.mp4)（《阮阮的日常vlog：带女儿上我的爵士舞课，结果她跳得比我还好》），**与测评/口播 V4 标准（`product-review-production`）严格区分、严禁混用**。完整 V2 参数见 [v2-vlog-spec.md](./references/v2-vlog-spec.md)（历史 V1 基线 [full_vlog_v2_final.mp4](../../../output/2026-11-24_full_vlog/full_vlog_v2_final.mp4) 及参数保留于 [technical-spec.md](./references/technical-spec.md) 供兼容查阅）。

**Vlog V2 默认基线**：**主角第一人称 POV（「我」）+ `~2:45–3:10` 紧凑节奏 + `B2` 少女粉嫩冷白皮去灰美颜（`B2_rosy_porcelain`）+ 单行极简零挡脸 `VS2` 奶油手账顶栏（`y=26..126px @720p`）+ 高能全身段 `VS3` 霓虹律动舞台（`active_fx_pct >= 75%`）+ 现场音乐 `duck_bgm_hard`（`-54 dB`）避让 + `Intl.Segmenter` 零拆词 `S4` 圆体字幕 + 独立 3.0s `VS2` 奶油手账片尾动画（`0.25s xfade`）+ `D1` `B2` 第一人称双安全区封面**。

## 阶段 1：全量素材盘点与视听建档
1. **先读历史经验**：查看 [docs/LESSONS.md](../../../docs/LESSONS.md)，避免重踩编码、字幕和混音坑。
2. **技术元信息探查**：使用 `probe_file` / `ffprobe` 批量扫描素材目录，记录每条 `.MOV`/`.mp4` 的时长、分辨率、旋转角、是否 `arib-std-b67`（HLG HDR）。
3. **全量中文 ASR 初筛**：优先调用 `transcribe_clips_with_funasr`（`.venv_asr` + Paraformer-Large + CT-Punc）生成带精准毫秒级时间戳的台词清单。
4. **视觉联系表建档**：为素材按首/中/尾抽取缩略帧拼成联系表，用 `read_file` 看图识别画面主体、倒置画面（`rotate_180`）、隐私风险与无马赛克高清封面候选帧。

## 阶段 2：故事梗概输出与人工拍板
1. 将零散素材按时间和事件串成清晰章节（Hook 快切 + 多幕日常推进 + 收尾彩蛋/下期预告）。
2. 为每个素材明确标注角色定位：**核心台词 / 笑点高光 / 结构空镜（建议 1.5x–4.0x 静音保留）/ 建议删除的灌水与敏感片段**，并在台账第 8 列同步标注前置动效/插画建议（写入 `beat["effects"]` 按 Priority 0 渲染，如 `[vlogTimelineStrip:1]`、`[doodleCallout:store_awning:探店打卡]`、`[doodleCallout:concert_glowstick:现场氛围]`、`[statCounter:¥68:实付]`、`[keywordHighlight:真香]`）。
3. 输出简洁的故事梗概与剪辑建议文档（`.md` 或 `.docx`），**等待用户确认故事线、动效方案与删减范围后再写剪辑脚本**；多章节长片建议先剪最具代表性的 1 段（约 40–80s）给用户定调。若工作台审稿导出中附带 `- **指定替换动效**：`，二轮精修须按指定组件、主题与插画直接替换对应 `beat["effects"]`。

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

## 阶段 5：B2 去灰冷白皮美颜与 VS2/VS3 混合零挡脸动效
1. **第一人称底片与 `B2` 去灰美颜**：按主角「我」视角编排 `*_script.json`（参考 [vlog_1223_v3_script.json](../../../output/2026-12-23_vlog/v3_final_cut/vlog_1223_v3_script.json) 与 [build_vlog_1223_v3.py](../../../output/2026-12-23_vlog/v3_final_cut/build_vlog_1223_v3.py)）；全片统一接入 `B2_rosy_porcelain` 去灰冷白皮美颜链（预览 `sigmaS=4.2` / 终版 `sigmaS=5.2`，`blend` 仅作用于亮度通道 `c0_mode=softlight:c0_opacity=0.10:c1_mode=normal:c2_mode=normal`）；若混入暗调室内 HLG（`arib-std-b67`）片段，先做亮度匹配（`npl=200–220` + 温和 `gamma`）再进 `B2`，并显式写入 `bt709` VUI 标签与 `30000` 时基。
2. **渲染 `VS2` 单行零挡脸 + `VS3` 高能霓虹 + 3.0s 片尾动画**：
   - 开场 `opening_vs2`（`3.6s`）使用主角专属 Vlog 标题（如 `阮阮的日常vlog`）；
   - 日常片段一律采用 **单行极简 `vs2_compact_bar`（`y=26..126px @720p`）**，取消双层堆叠卡片，渲染前断言无溢出、零双行换行、零挡额头/人脸（参照 [render_vlog_v3_overlays.mjs](../../../output/2026-12-23_vlog/v3_final_cut/render_vlog_v3_overlays.mjs)）；
   - 跳舞/运动/舞台等无口播全身宽景高能段切全屏 **`vs3_dance_stage`** 霓虹律动舞台（`1080p` 下同步放大 `<canvas>` 至 `1080×1920`）；
   - 使用 [render_outro_vlog_3s.mjs](../../../output/2026-12-23_vlog/v3_final_cut/render_outro_vlog_3s.mjs) 独立生成 **3.0s（`90f @30fps`）`VS2` 奶油手账片尾 MP4**，经 `0.25s xfade=fade` 接入主片（全脚本末尾必须 `process.exit(0);`）。

## 阶段 6：FunASR 零拆词 S4 圆体字幕与音乐避让混音
1. 仅对 `keep_audio: true` 且非 `hook`/`dance`/`outro` 片段提取逐字时间戳，经 `CORRECTIONS` 纠错、`Intl.Segmenter('zh-CN', { granularity: 'word' })` + `PROTECTED_WORDS` 词表保护与 DP 均衡断行（单行严格 `<= 12` 字），再调用 `generate_ass_subtitles(cues, ass_path, 1080, 1920, style_preset="s4_variety")` 烧录 `Yuanti SC` 圆体字幕。
2. 混音使用干净录音室纯伴奏（空镜 `-9.0 dB` / 口播 `-22.5 dB`、`1200Hz -4.5 dB` 挖空），**现场强音乐/舞曲片段必须设 `duck_bgm_hard: true` 硬压 BGM 至 `0.002`（`-54 dB`）** 防止双曲打架；末段实拍 `out` 比末尾语音 token 延后 `>= 0.45s`，片尾抬升 BGM 并于最后 `1.30s` 平滑淡出，末端统一 **`alimiter=limit=0.80:level=disabled`**。

## 阶段 7：D1 第一人称封面、剪映草稿与三维度验收
1. **生成 `D1` 强钩子双安全区封面**：从无马赛克高光帧套用 `B2` 美颜（参照 [render_cover_1223_d1.mjs](../../../output/2026-12-23_vlog/v1_b_tier/render_cover_1223_d1.mjs)），提炼第一人称反差钩子文案，确保全部文字与主体落在 **`1:1` 核心安全区（`x: 76–1004, y: 180–1260`）** 内，同步导出干净图 + `_safezone.png` 核验图。
2. **导出剪映草稿**：将主片切片 + 3s 独立片尾 MP4 一并写入 `tl["tracks"]["video"]`，调用 `export_to_jianying_draft(tl, draft_name=..., cover_image=...)` 导出（独立命名，不覆盖历史版本与口播草稿）。
3. **三维度验收**：
   - [ ] **视觉复查**：抽取 `0–10s`、`12pt` 与高光 QA 联系表（**必须用 `pad=360:674:0:34:color=#0F172A` 外置标题栏**，防止遮挡顶部单行 `VS2` 条）检查 `B2` 去灰美颜、零挡脸、零换行、`VS3` `<canvas>` 锐度与 `3s` 片尾淡出；
   - [ ] **音频实听**：抽取片头、现场音乐/舞曲切口、中段评价、片尾 `xfade` + `3s` 淡出 `.wav` 用 `read_file` 实听确认无双 BGM 打架、无半截话、无吞尾音；
   - [ ] **量化与单测**：`bt709` 色彩标签齐全、`tb=1/30000`、`av_diff <= 0.05s`、`input_tp < 0.0 dBTP`、`active_fx_pct >= 75%`、`max_chars <= 12`、`.venv/bin/python -m unittest tests/test_vlogcraft.py` 全过。

## 跨品类与快速迭代补充规范（必读）
1. **品类对标**：非日常 Vlog 题材（如产品测评、纯口播带货）禁止直接套用 `laoma-vlog` / `xusiying-vlog` 模板，必须先分析同品类参考视频提取节奏、花字、动效与声音配比。
2. **三段式渲染节奏**：① 动效/美颜/封面/评级贴纸改版先出 **5–15 秒最小测试单元** 供用户确认；② 初版整片审稿用 **快速预览画质**（`preview=True` 或 `720p + ultrafast + crf 26`）秒级出片审稿；③ 风格与动效全数拍板后，再跑原片最高画质终版导出。
