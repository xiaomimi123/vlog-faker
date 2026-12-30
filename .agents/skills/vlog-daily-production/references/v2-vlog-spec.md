# 日常 Vlog V2 标杆技术规范（VS2 单行零挡脸奶油手账 × VS3 霓虹律动 × B2 去灰冷白皮美颜）

本规范配合 [SKILL.md](../SKILL.md) 使用，沉淀自用户拍板定版的日常 Vlog V2 标杆成片 [vlog_1223_v3_1080p_final.mp4](../../../../output/2026-12-23_vlog/vlog_1223_v3_1080p_final.mp4)（`12月23号vlog`《阮阮的日常vlog：带女儿上我的爵士舞课，结果她跳得比我还好》）。

---

## 一、双品类隔离总表：日常 Vlog V2 vs 测评口播 V4（严禁混用）

| 维度 | **日常 Vlog V2 标准**（本规范） | **测评 / 口播 V4 标准**（`product-review-production`） |
| :--- | :--- | :--- |
| **适用题材** | 亲子日常、探店打卡、旅行周末、跳舞/运动记录 | 产品测评、多 SKU 横评、盲测对比、口播带货 |
| **叙事视角** | **主角第一人称 POV（「我」）**，标题如 `阮阮的日常vlog` | 主理人评测视角，强反差 Hook + 从夯到拉总评 |
| **默认目标时长** | **`~2:45–3:10`**（含 3s 独立片尾） | 精简 `~4m` / 标准 `~5.5–6m` / 深度长评 `~7.5–8.5m` |
| **动效与包装** | **`VS2` 单行零挡脸奶油手账 + 高能段 `VS3` 霓虹律动舞台** | **`S4` 潮玩积木弹出 3D 动效**（17 类卡片 + `BH1` 大头） |
| **美颜与调色** | **`B2` 少女粉嫩冷白皮去灰美颜（`B2_rosy_porcelain`）** | **`J2` 剪映防过曝调色与无感轻磨皮（`jy_j2_clean`）** |
| **HDR→SDR 分流** | HLG 暗室内景按亮场匹配 **`npl=200–220`** + 温和 `gamma` | 浅色棚拍 HLG **`npl=300`** / PQ **`npl=100`** |
| **字幕样式** | **`S4` 综艺圆体（`Yuanti SC` + 暖棕描边）** | **`SUB1` 魏碑打字机（`WeibeiSC-Bold`）** |
| **片尾动画** | **3.0s `VS2` 奶油手账片尾**（`0.25s xfade` + `whoosh_soft.wav`） | **3.0s `E2` 精品杂志片尾**（`0.25s xfade` + `whoosh_card_fan.wav`） |
| **封面规范** | **`D1` 第一人称强钩子 + `B2` 调色**（`1:1` 安全区） | **`Cover A`（`S4` 3D 排版 + `J2` 调色 + 睁眼正视帧）** |

> [!IMPORTANT]
> 接到新批次素材时，必须先做品类判别：日常记录走 **Vlog V2**，口播测评走 **口播 V4**，严禁跨品类套用卡片、字幕、美颜或片尾模板。

---

## 二、叙事节奏与分镜结构

1. **第一人称主线**：开场标题与全部顶栏文案必须站在主角「我」的口吻叙述（如 `带女儿去上我的舞课`、`轮到我先上场热身`、`课后竟被女儿反教了`、`实话实说今天踩雷了`）。
2. **紧凑节奏（`~2:45–3:10`）**：
   - `Hook`（`~3.6s`）：4 段静音高光快切（如合舞、独舞、美食、反转彩蛋）+ `opening_vs2` 奶油 3D 标题卡；
   - `3–4` 个生活推进章节：结构性空镜（地库、电梯、步行、拌饭、逛商场）保留并 **`1.4x–4.0x` 静音加速**；高能表现段（跳舞、舞台、运动）`1.0x` 保留现场原声与轻微动态运镜（`solo_drop` / `duet_b` 等）；
   - `Outro`（`3.0s`）：独立渲染 `VS2` 奶油手账片尾动画，经 `0.25s xfade=fade` 无缝衔接。
3. **有效动效占比**：正片有效叠层覆盖率 **`>= 75%`**（标杆实测 `98.76%`，含片尾 `98.93%`），且**严禁出现倍速胶囊、打分角标胶囊与静态人物头像 PiP**。

---

## 三、叠层架构（零挡脸 + 高能切换 + 3s 片尾）

1. **开场标题卡（`opening_vs2`，`0.0–3.6s`，`y=310..580 @720p`）**：
   - `#FFFBF2` 奶白圆角手账卡 + 薄荷绿和纸胶带 + 粉黄双阶投影，标题固定主角专属名（如 `阮阮的日常vlog`）。
2. **日常段单行极简奶油条（`vs2_compact_bar`，`y=26..126px @720p` / `y=39..189px @1080p`）**：
   - **彻底取消双层堆叠顶栏 + 大卡片**，杜绝遮挡自拍近景额头与五官；
   - 左侧胶囊 `[圆点] 主标（Weibei 21px） | 第一人称副标（Wawa 15.5px）`，右侧章节进度胶囊 `01 · 赴课 / 02 · 跳舞 / 03 · 干饭 / 04 · 回家`；
   - 支持 4 套柔和配色：`pink` / `mint` / `butter` / `coral`；
   - Puppeteer 渲染前强制断言 `pl.right <= st.left - 4` 且 `row.scrollWidth <= row.clientWidth + 1`，确保全片**零溢出、零双行换行**。
3. **高能全身表演段（`vs3_dance_stage`，仅限全身宽景无口播字幕片段）**：
   - 全屏脉冲霓虹渐变边框 + 集成式 `DANCE ENERGY` 顶条（`top: 30px`）+ 8 柱实时动态 EQ + `top: 90px` 霓虹动效主标 + 底部高光吐槽横幅（`bottom: 140px`）；
   - `1080p` 导出时（`--scale 1.5`），须遍历放大 `<canvas>` 内部缓冲尺寸为 `1080×1920` 并执行 `ctx.scale(1.5, 1.5)`。
4. **独立 3.0s 奶油手账片尾动画（`render_outro_vlog_3s.mjs`，`90f @30fps`）**：
   - 柔和奶白→樱花粉渐变底 + 圆点纹理 + `<canvas>` 飘浮星光/爱心/音符粒子；
   - 薄荷绿和纸胶带主卡：`阮阮的日常vlog` + 一句总结 + 粉色脉冲胶囊 `点赞 · 收藏 · 评论` + `Thanks for watching · 下期见` + 左右斜贴手账贴纸；
   - 末尾 `0.35s` 柔和淡出至浅粉奶白；主片经 **`0.25s xfade=fade`** 接入，同时播放 `whoosh_soft.wav`。

---

## 四、`B2` 少女粉嫩冷白皮去灰美颜与 HLG 亮度匹配

1. **SDR 去灰冷白皮主链（`B2_rosy_porcelain`）**：
   ```text
   format=yuv420p,
   bilateral=sigmaS=5.2:sigmaR=0.050:planes=1,format=yuv420p,split[b1][b2];
   [b2]scale=iw/2:ih/2:flags=bilinear,gblur=sigma=4.5,scale=iw*2:ih*2:flags=bilinear,format=yuv420p[bs];
   [b1][bs]blend=c0_mode=softlight:c0_opacity=0.10:c1_mode=normal:c2_mode=normal,
   curves=m='0/0 0.17/0.11 0.38/0.40 0.58/0.62 0.82/0.82 1/0.96',
   eq=contrast=1.04:brightness=0.0:saturation=1.16:gamma=1.00,
   colorbalance=rs=-0.006:bs=0.008:rm=0.014:gm=-0.006:bm=0.010:rh=-0.008:gh=-0.002:bh=0.014,
   unsharp=7:7:0.22:7:7:0.0
   ```
   - 快速预览模式（`--mode preview`）用 `sigmaS=4.2` 提速，终版（`--mode master`）用 `sigmaS=5.2`。
   - **关键防偏色约束**：`blend` 必须仅作用于亮度通道（`c0_mode=softlight:c0_opacity=0.10:c1_mode=normal:c2_mode=normal`），严禁 `all_mode=screen/softlight` 导致粉紫偏色。
2. **HLG→SDR 室内外混合亮度匹配**：
   - 当批次中个别暗调室内舞室 HLG（`arib-std-b67`）片段与普通 SDR 片段混剪时，在 `B2` 之前先按实测亮度匹配（如 `#21` 暗棚：`npl=200 + eq=gamma=1.20`；`#22` 正常棚：`npl=220 + eq=gamma=1.08`）。
3. **输出色彩标签**：所有编码器输出前强制接 `setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv` 并显式写入 `-color_primaries bt709 -color_trc bt709 -colorspace bt709 -video_track_timescale 30000`。

---

## 五、音频混音与零拆词 `S4` 圆体字幕

1. **字幕管线**：FunASR 逐字时间戳 → `CORRECTIONS` 同音纠错 → `Intl.Segmenter('zh-CN', { granularity: 'word' })` + `PROTECTED_WORDS` 词表保护 → DP 均衡断行（单行严格 `<= 12` 字）→ `generate_ass_subtitles(..., style_preset="s4_variety")`（`Yuanti SC` + 暖棕描边 `#3B2314`）。
2. **BGM 包络与现场音乐避让**：
   - 选用干净录音室纯伴奏 WAV（`tianzhen_dj_inst_320s.wav`），口播段 `-22.5 dB`、纯空镜 `-9.0 dB`、`0.40s` 平滑斜坡、`1200Hz -4.5 dB` 人声挖空；
   - **现场舞曲/强音乐片段（`duck_bgm_hard: true`）**：BGM 硬压至 **`0.002`（`-54 dB`）**（前后留 `0.25s` 过渡），彻底杜绝双首音乐打架；
   - **片尾衔接**：末段实拍 `out` 比最后语音 token 延后 `>= 0.45s`，在 3s 片尾抬升 BGM 至 `-9.0 dB` 并于最后 `1.30s` 平滑淡出，末端固定 **`alimiter=limit=0.80:level=disabled`**。

---

## 六、封面标准（`D1` 双安全区）与验收规范

- **`D1` 竖版封面（`1080×1440` 3:4）**：挑选高张力无打码帧，套用 `HLG/B2` 去灰美颜，写第一人称强反差大白话钩子（如 `带女儿来上我的舞蹈课 / 结果她跳得比我还好？`），全部文字严格落在 `1:1` 核心安全区（`x: 76–1004, y: 180–1260`），同步导出 `_safezone.png`。
- **QA 抽帧联系表防遮挡规范**：联系表顶部标签栏必须使用 **`pad=360:674:0:34:color=#0F172A`** 外置增高，严禁用 `drawbox` 覆盖视频帧顶部区域挡住单行 `VS2` 顶栏核查。
- **Puppeteer 退出规范**：全部 Node 渲染脚本在 `server.closeAllConnections?.(); server.close();` 后必须显式追加 `process.exit(0);` 防止事件循环滞留挂起。

---

## 七、已验真标杆参考文件

- 分镜脚本：[vlog_1223_v3_script.json](../../../../output/2026-12-23_vlog/v3_final_cut/vlog_1223_v3_script.json)
- 主构建管线：[build_vlog_1223_v3.py](../../../../output/2026-12-23_vlog/v3_final_cut/build_vlog_1223_v3.py)
- 叠层渲染器（单行 `VS2` + `VS3` 舞台）：[render_vlog_v3_overlays.mjs](../../../../output/2026-12-23_vlog/v3_final_cut/render_vlog_v3_overlays.mjs)
- 3s 独立片尾动画：[render_outro_vlog_3s.mjs](../../../../output/2026-12-23_vlog/v3_final_cut/render_outro_vlog_3s.mjs)
- `B2` 第一人称 `D1` 封面：[render_cover_1223_d1.mjs](../../../../output/2026-12-23_vlog/v1_b_tier/render_cover_1223_d1.mjs)
- 美颜实验室对照：[build_beauty_lab.py](../../../../output/2026-12-23_vlog/beauty_color_lab/build_beauty_lab.py)
