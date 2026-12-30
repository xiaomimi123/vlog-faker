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

# 测评与口播横评全流程生产规范（V4 定稿标准）

本技能已升级至 **V4 口播标准**，沉淀自 [coffee_1222_v3_std_1080p_final.mp4](../../../output/2026-12-22_coffee_koubo/coffee_1222_v3_std_1080p_final.mp4)（并兼容历史 V3 标杆 [coffee_review_v3_1080p_final.mp4](../../../output/2026-12-03_coffee_koubo/coffee_review_v3_1080p_final.mp4)、[coffee_zhou_v3_compact_1080p_final.mp4](../../../output/2026-12-10_coffee_koubo/coffee_zhou_v3_compact_1080p_final.mp4) 与 [coffee_zhou_v3_long_1080p_final.mp4](../../../output/2026-12-10_coffee_koubo/coffee_zhou_v3_long_1080p_final.mp4)），适用于**产品测评、多品横评、盲测对比、口播种草/避坑**类素材，严禁直接套用日常叙事 Vlog（`laoma-vlog` / `xusiying-vlog`）的 `V1 / S4 / C4` 模板。

**V4 默认基线**：**HLG (`npl=300`) / PQ (`npl=100`) 安全分流 + `J2` 剪映防过曝调色与无感轻磨皮（`jy_j2_clean`，空镜同色基线 `J1` 不跳色）+ `S4` 潮玩积木弹出 3D 动效体系（17 类组件，全片 FX 覆盖率 `>= 70%`）+ 词级零拆词 `SUB1` 魏碑打字机字幕（`Intl.Segmenter` + `PROTECTED_WORDS` + DP 均衡断行）+ 人声 `3.2kHz/-13.5 LUFS` 提鲜 + `BH1` 取景框大头 + 黑白伏笔双镜闪回 + `E2` 3 秒精品杂志片尾 + `Cover A (S4 3D + J2)` 双安全区封面**。全部 V4 技术参数见 [v4-tech-spec.md](./references/v4-tech-spec.md)（历史 V3 细节见 [v3-tech-spec.md](./references/v3-tech-spec.md) 与 `library/motion_templates/registry.json`）。

## 阶段 1：全量盘点、10-bit 校正与高光打分
1. **先读历史避坑与动效配方**：查看 [LESSONS.md](../../../docs/LESSONS.md) 与 [MOTION_RECIPES.md](../../../docs/MOTION_RECIPES.md)。
2. **安全探查素材编码与 HDR 分流**：使用 `probe_file` 批量扫描素材，确认 `10-bit bt709 SDR`（`yuv420p10le` + `color_transfer=bt709`）不被误判为 HDR；真 HDR 素材严格按 **`arib-std-b67` (HLG) → `npl=300`**、**`smpte2084` (PQ) → `npl=100`** 分流，禁止对 iPhone HLG 使用 `npl=100`。
3. **FunASR 逐字转写 + 密集联系表**：运行 `.venv_asr` FunASR 抽取毫秒级字时间戳，按节抽取联系表并逐镜编制 **高光评分表**，筛选：
   - **情绪反差 `Hook A`**：踩雷嫌弃反应 vs 逆转封神推荐（先强反差钩子再接聚光开场）。
   - **微表情锚点**：嗅闻、皱眉、惊喜、瞪眼等适合放 `BH1` 取景框大头放大的特写帧。
4. **第一步同步规划分镜级动效与插画（`beat.effects` 前置策划）**：在输出梗概与选片台账的同时，直接为高光镜头写入第 8 列「建议动效」与 `*_script.json` 的 `beat["effects"]` 数组（Motion Engine v2 按 **Priority 0 最高优先级**执行，先于自动关键词推断）：
   - 咖啡专属：`[roastMeter:浅中烘]`、`[flavorRadar:柑橘果酸,白花香]`、`[brewRecipeCard:15g,92°C,1:15,2:10]`、`[tastingVerdict:果酸干净|闭眼入]`；
   - 通用高光：`[statCounter:¥68:实付]`、`[vsCompare:¥32|¥5]`、`[doodleCallout:pour_over_v60:手冲细节]`、`[keywordHighlight:直接封神]`；
   - 前端工作台审稿导出含 `- **指定替换动效**：` 的意见时，须按指定 `type / theme / icon` 精确更新对应 `beat["effects"]` 后增量重出。

## 阶段 2：节奏压缩与高信息密度分镜编排
1. **三档时长版本矩阵与防覆盖规范**：保留「开场介绍 → 分品展示/操作 → 逐一实测/试喝 → 从夯到拉总评 → 终极总榜收尾 → **3 秒 `E2` 精品杂志片尾动画**」完整链路；同一主角产出多档时长时，必须独立输出命名与独立剪映草稿名，**严禁覆盖既有成片**：
   - **精简干货版（`*_compact_1080p_final.mp4`，`~3:50–4:05` / `230–245s`）**：抖音/视频号高完播，口播 `1.15x–1.20x`、开箱/倒水/搅拌等重复机械动作切静音 `9x–10x` 极速串联，直奔价格、核心金句与总榜结论；
   - **标准完整版（`*_1080p_final.mp4`，`~5:30–6:00` / `330–360s`）**：常规全流程完整记录，口播 `1.0x–1.15x`、机械空镜 `3.5x–5.5x`；
   - **深度长测评版（`*_long_1080p_final.mp4`，`~7:30–8:30` / `450–510s`）**：B 站/小红书/YouTube 深度横评，口播 `1.0x–1.10x`，释放完整二次闻香、主理人逐杯风味深度拆解与片尾群像彩蛋，**并全量穿插全库 16+ 类动效（含 `BI1` 品牌风味解析卡、`EM1 liveTastePanel`、多段 `topPill` 与 16+ 处头顶 `varietySticker`）确保全程高能无冷场**。
   - **片尾淡出防吃音余量**：接在 `E2` `0.25s` `xfade` 前的最后一段实拍/彩蛋，`end` 须比末尾语音 token 结束时间延后 **`>= 0.45s`**，防止 `afade` 提前 `0.30s` 吞掉尾音。
   - **720p 快速审稿版与 1080p 终版均须完整接入 3 秒 `E2` 片尾动画**（`0.25s` `xfade=fade` + `whoosh_card_fan.wav` + BGM 自动托底淡出）。
2. **`BH1` 人脸精准锁框与禁例**：
   - 每个 `BH1` 取景框大头渲染前，必须先抽取首中尾帧叠加网格验证 `(fx, fy, cx, cy, bw, bh)` 确保人脸上镜且全程稳稳锁在 L 角取景框内，**严禁对背影、无人脸或大幅离框走动镜头套用 `BH1`**；
   - 严禁出现**评分胶囊**（如 `高光暴击 9.7分`）和**倍速胶囊**（如 `⚡ 3.0x ...`）；
   - 特写操作镜头中需要带出博主反应时，使用 **30fps 实拍同步圆框画中画（Live PiP）**，禁用静态头像贴图；
   - 仅保留克制的品牌/步骤识别卡（开场多品牌统一优先用 `BC2-Top` 人物头顶空白区官方真标扇形展牌）、高光 3D 大字、章节评级砸落与结尾五级总榜；全篇须保持中后段信息与动效密度（价格对比用 `PC1-Top` 顶部持久横排至本段结束、试喝情绪反转用 `EM1` 实时记分/手写花字配平滑微推进、唱分汇总用 `SB1` 顶部柱状榜、深度风味复盘配 `BI1 brandInfoCard`、揭晓算账用 `RC1` 双联卡与价梯/公式卡，节点 `tNodes` 相对口播词提前 `0.40–0.45s` 对嘴），严禁虎头蛇尾导致中后段平淡；
   - **同事/嘉宾接力点评去背景**：优先采用 **`CS2` 黑底圆框动态聚光点评**（纯黑底 `#000` + 居中 `480px/720px` 抗锯齿圆框 + 100px 网格居中/摇镜追踪 + 上方 `#FFF4B5` 淡黄大字 + 下方粗体白字 + `0.30s` 暖黄聚光环脉冲与 `1.00→1.055x` 微推）。
3. **边界、同音别名触发与倍速 `-copyts` 音画零漂移**：台词切口（含原片 `EOF` 末尾）严格对齐 FunASR 停顿；Hook 复用后置素材时，`timeline_time_of_word` 须传 `after_s=ch_start` 且支持同音别名表防品牌漏触；对口播做轻加速（如 `1.15x`）时必须用 `-ss {pre} -i {src} -copyts` + `trim/atrim` 并关闭单段 `loudnorm`。

## 阶段 3：最小测试单元多选一（先确认再全篇）
对新批次的**大头微表情特效**（如 `BH1–BH4`）、**动效风格**（默认 `S4` 潮玩积木 3D，如需改风格先出 5 选 1 展板）、**动效字幕风格**（默认词级零拆词 `SUB1`）、**调色与美颜**（默认 `J2` `jy_j2_clean` 防过曝调色 + 轻磨皮，如需调整须先出同帧含原片参考的对比小样）或**封面排版**（`Cover A` 须抽多帧挑睁眼正视帧），优先截取 **5–15 秒代表性片段**制作同屏对比 MP4 与细节联系表供用户拍板；`SUB` 字幕渲染须通过本地回环 HTTP `@font-face` 加载独立 `.otf` 并断言 `document.fonts.load()` 成功后排版。

## 阶段 4：720p 快速审稿成片（Turbo 预览模式）
使用统一 Turbo 引擎脚本（`--mode preview`，复用 `hw_accel.py` + `chunk_compositor.py` + `turbo_overlay_lib.mjs` 三路并发渲染与内容哈希分块缓存）在 1–2 分钟级输出 `720×1280` 审稿成片；微调单句字幕或单张贴纸直接重跑，仅重编命中修改的 30s 分块与叠层。

## 阶段 5：原生 `1080×1920` Turbo 最高画质终版 + 封面 + 剪映草稿
用户拍板后切 `--mode master` 执行原生 `1080×1920` 导出：
1. **Apple Silicon M4 Turbo 并行流水线**：`predict_beat_timings(fps=30)` 确定性锁帧时间轴 → 并发运行「HLG `npl=300` / SDR 零拷贝 + **`J2` 防过曝调色轻磨皮**（空镜同走 `J1` 基线防跳色，末端写入 `bt709` VUI 标签）+ PCM 音频封装（`concat -c copy <5s`） × 3 路 Chrome `S4` 3D 动效 ROI（+24px 阴影扩边）/去重/`QTRLE` 透明层 × 词级零拆词分块 `SUB1` / `E2`（`deviceScaleFactor: 1.5` 同步放大全部 `<canvas>` 含嵌入式雷达画布）」→ 30s 分块内容哈希并发合成与并发纯音频混音；
2. **人声提鲜与混音标准**：口播段用 `highpass=f=90` + `280Hz -2dB` + `3.2kHz +3dB` + `treble +2dB@7500` + `loudnorm I=-13.5:TP=-1.2:LRA=7` + `+1.5dB`，BGM 按 `broll=-10.0dB / speech=-23.5dB`（`1200Hz -4.5dB` 挖空），混音末端强制 `alimiter=limit=0.80:level=disabled`；
3. **随片交付**：先生成 `1080×1440` `Cover A (S4 3D + J2)` 封面与 `_safezone.png` 核验图，再执行 `export_to_jianying_draft` 同步写入剪映专业版草稿及 `draft_cover.jpg`（不同版本独立命名）。

## 阶段 6：三维度定量与多模态验收
- [ ] **规格、色彩与高光安全**：核查 `1080×1920@30.0`、`av_diff <= 0.05s`、`bt709` 三项色彩标签齐全；主场景 full-range 实测 **`YHIGH <= 200`**（无白袋/百叶窗/人脸过曝裁白）、封面睁眼且严落 `1:1` 安全区；
- [ ] **字幕、动效密度、响度与防跳帧校验**：`max_norm_len <= 12`、`residual_typos = 0`、无跨行拆词；**`overlay_coverage_pct >= 70%` / `total_fx_coverage_pct >= 70%`**；`input_tp < 0.0 dBTP`、`clip_time_bases=["1/30000"]`、`base_bad_deltas=0`、`first15s_max_dup_run <= 2`；直接对交付 `FINAL_MP4` 用 `round(out_t0 * fps) / fps + offset - 0.001` 防跳帧校验唇音 `|AV_err| <= 45ms`；
- [ ] **视觉、实听与单测**：用 `read_file` 亲眼检查封面 + 安全区 + 4 张 QA 联系表（`0–12s`、`12pt`、`16pt 高光`、`BH1+闪回`；长片 `>360s` 含 `360s` 接缝帧），并亲耳实听片头/中段/切口/伏笔闪回/片尾 `E2` `.wav`（确认无半截话/无硬粗口/无吞尾音），同时运行 `unittest` 全绿后如实汇报。
