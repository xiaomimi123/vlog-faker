---
name: product-review-production
description: >-
  End-to-end production workflow for product review, multi-SKU comparison, blind tasting,
  and talking-head recommendation videos (测评、横评、盲测、口播带货) in VlogCraft.
  Use when ingesting review footage (e.g. multi-brand coffee/product tastings), scoring
  highlights for contrast Hooks, accelerating mechanical prep steps, building 30fps live
  circular PiPs, BH1 viewfinder big-head reactions, SUB1 Weibei typewriter subtitles,
  720p fast-review cuts, and native 1080p masters with Cover A and JianYing Pro drafts.
---

# 测评与口播横评全流程生产规范（V3 定稿标准）

本技能沉淀自 [coffee_review_v3_1080p_final.mp4](../../../output/2026-12-03_coffee_koubo/coffee_review_v3_1080p_final.mp4) 与 [coffee_cupping_v3_1080p_final.mp4](../../../output/2026-12-07_coffee_koubo/coffee_cupping_v3_1080p_final.mp4) 实战定稿，适用于**产品测评、多品横评、盲测对比、口播种草/避坑**类素材，严禁直接套用日常叙事 Vlog（`laoma-vlog` / `xusiying-vlog`）的 `V1 / S4 / C4` 模板。默认基线：**`G2` 棚拍冷瓷调色 + `Hook A / S2` 聚光开场 + `BC2-Top` 顶部真标展牌 + `PC1-Top` 顶部持久多品牌价签 + `EM1` 中段情绪抓拍 + `SB1` 顶部实时柱状榜 + `CS2` 黑底圆框动态聚光点评 + `RC1` 真身揭晓/价梯/成本公式卡 + `BH1` 取景框大头 + `SUB1` 魏碑打字机字幕 + `E2` 3 秒精品杂志片尾 + `Cover A` 矩阵封面**。全部技术参数与可复用表达式见 [v3-tech-spec.md](./references/v3-tech-spec.md) 与注册表 `library/motion_templates/registry.json`。

## 阶段 1：全量盘点、10-bit 校正与高光打分
1. **先读历史避坑与动效配方**：查看 [LESSONS.md](../../../docs/LESSONS.md) 与 [MOTION_RECIPES.md](../../../docs/MOTION_RECIPES.md)。
2. **安全探查素材编码**：使用 `probe_file` 批量扫描素材，确认 `10-bit bt709 SDR`（`yuv420p10le` + `color_transfer=bt709`）不被误判为 HDR。
3. **FunASR 逐字转写 + 密集联系表**：运行 `.venv_asr` FunASR 抽取毫秒级字时间戳，按节抽取联系表并逐镜编制 **高光评分表**，筛选：
   - **情绪反差 `Hook A`**：踩雷嫌弃反应 vs 逆转封神推荐（先强反差钩子再接聚光开场）。
   - **微表情锚点**：嗅闻、皱眉、惊喜、瞪眼等适合放 `BH1` 取景框大头放大的特写帧。

## 阶段 2：节奏压缩与高信息密度分镜编排
1. **结构完整 + 机械操作大倍速**：保留「开场介绍 → 分品展示/操作 → 逐一实测/试喝 → 从夯到拉总评 → 终极总榜收尾 → **3 秒 `E2` 精品杂志片尾动画**」完整链路；开盖拧瓶、装粉/装料、倒水搅拌等重复机械动作切作静音 `3.5x–5.5x` 极速串联（常见目标成片压至 `~3:00–3:45`）。**720p 快速审稿版与 1080p 终版均须完整接入 3 秒 `E2` 片尾动画**（`0.25s` `xfade=fade` + `whoosh_card_fan.wav` + BGM 自动托底淡出）。
2. **`BH1` 人脸精准锁框与禁例**：
   - 每个 `BH1` 取景框大头渲染前，必须先抽取首中尾帧叠加网格验证 `(fx, fy, cx, cy, bw, bh)` 确保人脸上镜且全程稳稳锁在 L 角取景框内，**严禁对背影、无人脸或大幅离框走动镜头套用 `BH1`**；
   - 严禁出现**评分胶囊**（如 `高光暴击 9.7分`）和**倍速胶囊**（如 `⚡ 3.0x ...`）；
   - 特写操作镜头中需要带出博主反应时，使用 **30fps 实拍同步圆框画中画（Live PiP）**，禁用静态头像贴图；
   - 仅保留克制的品牌/步骤识别卡（开场多品牌统一优先用 `BC2-Top` 人物头顶空白区官方真标扇形展牌）、高光 3D 大字、章节评级砸落与结尾五级总榜；全篇须保持中后段信息与动效密度（价格对比用 `PC1-Top` 顶部持久横排至本段结束、试喝情绪反转用 `EM1` 实时记分/手写花字配平滑微推进、唱分汇总用 `SB1` 顶部柱状榜、揭晓算账用 `RC1` 双联卡与价梯/公式卡），严禁虎头蛇尾导致中后段平淡；
   - **同事/嘉宾接力点评去背景**：优先采用 **`CS2` 黑底圆框动态聚光点评**（纯黑底 `#000` + 居中 `480px/720px` 抗锯齿圆框 + 100px 网格居中/摇镜追踪 + 上方 `#FFF4B5` 淡黄大字 + 下方粗体白字 + `0.30s` 暖黄聚光环脉冲与 `1.00→1.055x` 微推）。
3. **边界、同音别名触发与倍速 `-copyts` 音画零漂移**：台词切口（含原片 `EOF` 末尾）严格对齐 FunASR 停顿；Hook 复用后置素材时，`timeline_time_of_word` 须传 `after_s=ch_start` 且支持同音别名表防品牌漏触；对口播做轻加速（如 `1.15x`）时必须用 `-ss {pre} -i {src} -copyts` + `trim/atrim` 并关闭单段 `loudnorm`。

## 阶段 3：最小测试单元多选一（先确认再全篇）
对新批次的**大头微表情特效**（如 `BH1–BH4`）、**动效字幕风格**（如 `SUB1–SUB4`）、**调色**（如 `G2`）或**封面排版**（如 `Cover A`），优先截取 **5–15 秒代表性片段**制作 2×2 同屏对比 MP4 与细节联系表供用户拍板；`SUB` 字幕渲染须通过本地回环 HTTP `@font-face` 加载独立 `.otf` 并断言 `document.fonts.load()` 成功后排版。

## 阶段 4：720p 快速审稿成片
使用完整脚本（如 `build_full_v3_720p.py`）渲染 `720×1280`（`ultrafast / crf 23–24`）快速审稿成片；若仅微调叠层或字幕样式，使用 `--overlay-only` 复用已拼接的无字幕基座，秒级出片供用户审节奏、文案与对位。

## 阶段 5：原生 `1080×1920` 最高画质终版 + 封面 + 剪映草稿
用户拍板后执行原生 `1080×1920` 导出：
1. Chrome 叠层与 `SUB1` 字幕升级为原生 `1080×1920` / `1080×360` 矢量绘制（设 `deviceScaleFactor: 1.5` 并同步放大所有 `<canvas>` 后备缓冲 + `ctx.scale(1.5, 1.5)`）；
2. 成片采用 `libx264 -preset medium -crf 16 -profile:v high -level 4.2 -pix_fmt yuv420p bt709` + `aac 256kbps`；混音末端锁定 `alimiter=limit=0.80:level=disabled`；
3. 同步输出 `1080×1440` `Cover A` 封面、`_safezone.png` 核验图与 `export_to_jianying_draft` 剪映专业版草稿。

## 阶段 6：三维度定量与多模态验收
- [ ] **规格与色彩**：核查 `1080×1920`、`diff <= 0.05s`、`Luma YAVG` 通透范围、封面 `1:1` 安全区；
- [ ] **字幕与响度**：`max_norm_len <= 12`、`residual_typos = 0`、`input_tp < 0.0 dBTP`、`1.15x` 等倍速口播段 `|AV_err| <= 45ms`；
- [ ] **视觉、实听与单测**：用 `read_file` 亲眼检查亮点/12 点联系表（无遮挡、无多余胶囊、评级精准落位）并亲耳实听片头/倍速段/终章混音 `.wav`，同时运行 `unittest` 并如实汇报运行范围。
