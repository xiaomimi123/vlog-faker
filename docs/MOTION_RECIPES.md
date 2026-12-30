# 高阶程序化动效与镜头配方库（Motion Recipes）

本指南融合以下四个开源项目的核心动效骨架，并全部适配为本项目 **Chrome 确定性帧时钟（`window.setFrameTime(t)` → ProRes 4444 Alpha）+ FFmpeg 帧级滤镜** 可直接运行的工程规范：
- `vibe-motion/skills`（`disney-animation-rule-skill`、`light-spotlight-render`、`fisheye-motion`）
- `heygen-com/hyperframes-launches`（确定性 HTML/Canvas/SVG 时钟 + 音画瞬态踩点）
- `Vincentwei1021/video-shotcraft`（`card-stack`、`highlighter-wipe`、`kinetic-3d-impact` 等镜头配方卡）
- `motionface.cc`（高频 UI 动效组件化采集与复刻）

---

## 一、物理运动铁律（源自 `disney-animation-rule-skill`）

**严禁使用僵硬的匀速线性插值或单调 `easeOut` 缩放**。所有入场与撞击必须由以下三要素构成：

1. **阻尼谐振弹簧求解器（Damped Harmonic Spring）**：
   ```js
   function spring(t, stiffness = 240, damping = 16, mass = 1) {
     if (t <= 0) return 0;
     const w0 = Math.sqrt(stiffness / mass);
     const zeta = damping / (2 * Math.sqrt(stiffness * mass));
     if (zeta < 1) {
       const wd = w0 * Math.sqrt(1 - zeta * zeta);
       return 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * t));
     }
     return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
   }
   ```
   - 推荐阻尼比 `ζ ≈ 0.42–0.55`（产生约 `10%–18%` 自然过冲回弹），彻底告别机械贴片感。

2. **挤压与拉伸（Squash & Stretch，面积守恒）**：
   - 大字砸落或卡片弹跳瞬间，使用 `scaleX * scaleY ≈ 1.0`：砸地压缩帧 `scaleX = 1.14, scaleY = 0.88`，回弹过冲帧 `scaleX = 0.94, scaleY = 1.07`，随后回稳 `1.00`。

3. **错峰与次级跟随（Stagger & Follow-Through）**：
   - 标题/金句必须拆分为逐字或逐词 `span`，按 `stagger = 40–55ms` 依次触发弹簧；
   - 次级元素（装饰线、星芒粒子、金属扫光）延后主体 `80–160ms` 触发，形成层次波浪感。

---

## 二、高光聚焦与镜头配方卡（`light-spotlight` + `video-shotcraft`）

### 1. `card-stack` 2.5D 扇形展卡（开场产品矩阵引入）
- **结构**：多张实拍产品卡从底部弹簧升起堆叠成一摞，再以 `rotateZ(-18° ~ +18°)`、`translateX` 与景深微缩（`scale 0.92 ~ 1.04`）顺次扇形展开，随后向中收拢退出，配合连续翻牌清脆音效。

### 2. `light-spotlight-focus` 聚光灯 + SVG 折线指向（高光产品/评级聚焦）
- **层 1（环境压暗 + 聚光灯锥）**：使用全屏 `<canvas>` 绘制轻柔暗角遮罩（中心高光区完全透明，外围压暗 `rgba(8,8,12,0.34)`），再叠加 `globalCompositeOperation = 'screen'` 的摆动暖金径向光束直射目标瓶身坐标 `(targetX, targetY)`。
- **层 2（SVG 动态折线指引）**：从标签起点向瓶身目标点绘制折线 `<path>`，通过动画化 `stroke-dashoffset` 在 `220ms` 内“画”出指示线，并在末端点亮呼吸光圈。

### 3. `kinetic-3d-impact` 立体挤出字 + 扫光 + 粒子爆发
- **多层立体挤出**：用 4–6 层错位 `text-shadow` 构成真实 3D 厚底挤出（而非单薄 2px 黑边），内层叠加斜向 CSS `linear-gradient` 扫光（Sheen Sweep）在入场后 `120ms–420ms` 横掠文字表面。
- **Canvas 2D 星芒粒子**：Peak Impact 帧瞬间在锚点生成 18–26 颗随机初速度、带阻尼衰减与四芒星绘制函数的暖金/白亮微粒，持续 `550ms` 自然消散。

### 4. `highlighter-wipe` 手绘荧光笔扫底
- 核心关键词下方放置不规则圆角荧光色块，按 `clip-path: inset(0 (1-p)*100% 0 0)` 在 `260ms` 内自左向右抹开高亮。

---

## 三、FFmpeg 弹性推镜与音画瞬态踩点（`hyperframes-launches`）

- 在高光爆发起始点 `t_hit`（如口播刚说出「夯」「拉到底」前 `0.05s`）：
  - **相机弹性推镜 + 180ms 微震**：
    - 在 `crop` 缩放因子中叠加 `if(between(t,t0,t0+0.45), 1 + 0.08*(1-exp(-9*(t-t0))*cos(22*(t-t0))), ...)` 产生瞬间推近过冲；
    - 叠加 `x` / `y` 方向 `±6px * exp(-18*(t-t0)) * sin(55*(t-t0))` 的高阻尼微震；
  - **音画毫秒踩点**：低频 Sub-thump + 高亮铃音的瞬态峰严格对齐 `t_hit + 0.04s`（即字体刚刚撞击到最大过冲帧的瞬间）。

---

## 四、已定稿评测口播动效模板库（Approved Templates）

> 机器可读注册表：`library/motion_templates/registry.json` ｜ 已验真官方品牌标：`library/brand_logos/`

### 1. `BC2-Top` 顶部真标 2.5D 扇形展牌（开场多品牌矩阵）
- **适用场景**：开场提到多个品牌/竞品名称（如「星巴克、瑞幸、库迪、古茗」），需要同步弹出官方品牌认知而不遮挡主播人物与手持道具。
- **核心规范**：
  1. **官方真标**：必须从各品牌官网 CDN 或权威矢量库获取官方真标（已沉淀 `starbucks.png`、`luckin.png`、`cotti_alt.png`、`goodme.png` 至 `library/brand_logos/`），并先用 `read_file` 看图验真后嵌入卡片；严禁手绘近似假标。
  2. **头顶空白区零遮挡**：展牌整体固定于人物头顶上方干净空白区（`720×1280` 下 `top: 188px, height: 208px`，卡片约 `150×184px`；`1080×1920` 等比 ×1.5），从上方 `-95px` 轻落入位，严禁从底部飞入压脸/压道具，且不加剧透型价格胶囊或倍速胶囊。
  3. **逐字踩点与动态重排**：按 FunASR 精确字时间戳（如 `1.64s / 2.18s / 2.76s / 3.74s`）依次触发弹簧飞入（`stiffness=280, damping=15`、`rotY=-24deg -> 0`），随在场卡片数 `activeCount` 实时重算扇形角度（`offset * 6.8deg`）、弧度高度（`|offset| * 9px`）与横距（`offset * 124px`），并匹配 `pop_tag.wav`（`volume=0.30`）+ `whoosh_card_fan.wav`（`volume=0.16`）。
- **已验真参考**：`output/2026-12-10_coffee_koubo/test_units/render_tu_v2_overlays.mjs`（`bc2TopHtml`）、样片 `tu1_v2_bc2_top_logos.mp4`、联系表 `tu1_v2_sheet.jpg`。

### 2. `CS2` 黑底圆框动态聚光点评（人物点评高光去背景）
- **适用场景**：多同事/嘉宾接力点评环节，背景为杂乱办公区/茶水间时，既要彻底保证背景纯粹干净，又要突出发言人物情绪与核心评价词。
- **视觉版式**：
  1. **纯黑画布 + 居中抗锯齿圆框**：全屏纯黑 `#000000`；居中圆形实拍窗（`720p` 直径 `480px` 位于 `(120, 340)`，圆心 `(360, 580)`；`1080p` 直径 `720px` 位于 `(180, 510)`），使用 `1.5px` 抗锯齿渐变遮罩与前景轻提亮（`eq=brightness=0.02:contrast=1.05:saturation=1.05`）。
  2. **网格量框 + 摇镜追踪**：裁剪前必须抽 `100px` 坐标网格确认人脸与肩部稳居圆框中央；若起镜有摇镜移动，必须编写分段线性 `x(t)` 追踪表达式，确保切入首帧人物即完整居中。
  3. **上方淡黄大字 + 下方极简白字**：圆框正上方（`720p top: 210px`）放置 `112px` 淡黄（`#FFF4B5`）大字间距提炼关键词（如 `有 果 酸` / `记 忆 点`）；圆框正下方（`720p top: 866px`）放置居中粗体无衬线白字字幕（`40px #FFFFFF`）。
- **动态细节（`CS2` 专属）**：每次切入发言人瞬间同步触发三项轻量动态——① 淡黄大字弹簧弹出（`stiffness=290, damping=15`）；② 圆框外沿 `0.30s` 暖黄聚光环脉冲扫过（`rgba(255,244,181,0.55->0)`）；③ 圆内人物全程缓慢呼吸微推（`1.00x -> 1.055x`），切镜配轻 `whoosh_card_fan.wav`（`volume=0.16`）。
- **已验真参考**：`output/2026-12-10_coffee_koubo/test_units/render_tu_v2_overlays.mjs`（`circleRefOverlayHtml`）、`build_test_units_v2.py`、样片 `tu2_v2_cs2_dynamic_circle.mp4`、联系表 `tu2_v2_sheet.jpg`。

### 3. `PC1-Top` 顶部多品牌持久价签横排（价格实付对比）
- **核心规范**：人物头顶留白区（`720p`: `y=86..260px`，`left = 21 + i * 172px`，`162×174px`）一字横排 4 张圆角白卡；每卡携带官方真标、品牌主题色大号实付价与明细角标；依据带同音别名的 FunASR 时间戳逐张弹簧飞入 + `1.8s` 高亮脉冲，**全程持续同框至本段结束**（如 `1:32`）统一上收退场。
- **已验真参考**：`output/2026-12-10_coffee_koubo/test_units_v3/render_tu_v3_overlays.mjs`、`tu3_pc1_top_prices.mp4`。

### 4. `EM1` 中段盲测情绪抓拍套件（实测互动）
- **核心规范**：由右上实时记分面板（`liveTastePanel`）、顶部留白区倾斜手写风吐槽贴纸（`varietySticker`，含普通高光与红框微震动 `red_slam` 两种节奏）以及 `1.00x -> 1.11–1.12x` 平滑微推进表情镜组成，与 `stepSeriesBadge`（`STEP 01–03`）搭配消除中段平淡感。
- **已验真参考**：`tu4_em1_emotion_capture.mp4`、`tu_v3_overview_sheet.jpg`。

### 5. `SB1` 顶部 5 杯实时柱状均分榜（唱分汇总）
- **核心规范**：头顶留白区（`720p`: `x=22, y=56, w=676px`）暗咖面板展示 `1号–5号` 柱槽，按口播逐根向上弹簧生长（`stiffness=230, damping=14`），垫底配红标、夺冠配金色冠标，唱分阶段若启 `1.15x` 须配 `-copyts` 精剪确保声画严丝合缝。
- **已验真参考**：`tu5_sb1_scoreboard_rack.mp4`。

### 6. `RC1` 真身揭晓双联卡 / 价梯拆解卡 / 成本公式卡（终盘算账）
- **核心规范**：Act 4 头顶安全区三件套——盲杯战绩 `➔` 官方真标揭晓双联卡（第 3 杯联动 `BH1`）、瑞幸 `¥9.9 ➔ ¥10.9 ➔ 加浓≈¥17` 三阶价格拆解卡、以及 `¥50(100g) ÷ 10g/杯 = ¥5/杯` 成本公式卡，均按口播逐节点弹簧点亮（节点触发宜相对关键词提前 `0.40s–0.45s` 对嘴）。
- **已验真参考**：`tu6_rc1_reveal_cost.mp4`。

### 7. `BI1` 品牌风味深度解析卡（主理人复盘专用 `brandInfoCard`）
- **核心规范**：适用于中后段或长测评版本中主理人逐款总结口感/风味差异时的顶部留白提示卡。支持 `topcenter`（`720p top: 84px`）或 `topright`（`right: 24px, top: 92px`）布局，深灰磨砂底 + 品牌强调色描边 + 可选官方真标图盒（自磨自有款可隐藏图标）+ 白色结论主标题 + 明黄副标题；Turbo 渲染器须配置 `logical_roi [0, 48, 720, 170]` 与静态 `hold` 帧去重。
- **已验真参考**：`output/2026-12-10_coffee_koubo/ruan_v3_compact_1080p/render_ruan_overlays_turbo.mjs`、`output/2026-12-10_coffee_koubo/zhou_v3_long_1080p/master/qa/qa_zhou_long_spot_brandinfo.png`。

### 8. `CG2` 暖润鲜活调色 + 人声音色提鲜混音配方
- **调色滤镜（`CG2_MASTER_VF`）**：`bilateral=sigmaS=3.5:sigmaR=0.045:planes=1`（M4 仅滤镜亮度平面提速 3×；预览与静音空镜跳过双边）+ 温和提亮对比曲线 `0/0 0.18/0.15 0.50/0.52 0.84/0.87 1/1` + `eq=contrast=1.12:saturation=1.26:gamma=1.03` + `colorbalance=rs=0.015:bs=-0.018:rm=0.042:gm=0.006:bm=-0.026:rh=0.020:gh=0.005:bh=-0.018` + `unsharp=5:5:0.45`，彻底纠正棚拍偏青灰质感。
- **人声提鲜链**：`highpass=f=90,equalizer=f=280:t=q:w=1.2:g=-2.0,equalizer=f=3200:t=q:w=1.2:g=3.0,treble=g=2.0:f=7500,loudnorm=I=-13.5:TP=-1.2:LRA=7,volume=1.5dB`，配 BGM `1200Hz -4.5dB` 挖空、`speech_db=-23.5` 与末端 `alimiter=limit=0.82:level=disabled`。

### 9. 横评三档时长与动效密度速查
| 版本档位 | 适用平台 | 目标时长 | 口播 / 空镜倍率 | 关键结构与保留方式 |
| :--- | :--- | :--- | :--- | :--- |
| **精简干货版 (`compact`)** | 抖音 / 视频号完播 | `230–245s` (`~4m`) | 口播 `1.15–1.20x` / 空镜 `9–10x` | 直出价格、名场面与总榜；独立归档不覆盖标准版 |
| **标准完整版 (`standard`)** | 通用多平台正片 | `330–360s` (`5.5–6m`) | 口播 `1.0–1.15x` / 空镜 `4.5–5.5x` | 完整流程 + 核心梗 + 全部主章动效 |
| **深度长测评 (`long`)** | B站 / 小红书 / 深度粉 | `450–510s` (`7.5–8.5m`) | 口播 `1.0–1.10x` / 空镜 `3.5–5.5x` | 释放闻香辩论、主理人深度复盘（`BI1`）与三连彩蛋，全库 16+ 类动效密铺全程 |

---

## 五、Motion & Illustration Engine v2（自动化全品类通用引擎）

借鉴 `doorlessai/explainer-video` 的确定性纯代码渲染思路，将 VlogCraft 默认自动化剪辑叠层引擎升级至 **Canvas 2D 原生 `1080×1920` 程序化动效与动态插画管线**（`vlogcraft/edit/render/motion_engine/`）：

- **5 套差异化视觉主题**（对应工作台 `motion_preset`）：
  - `v1_minimal`：现代编辑风（阻尼弹簧 + 雷达打卡 + 琥珀金高光）
  - `p1_handdrawn`：手绘纸感花字（暖纸锯齿卡 + 和纸胶带 + 荧光笔擦除 + 手绘红圈 + 实测红章）
  - `p2_fluid`：活力综艺弹跳（反相位果冻弹簧 + 3D 立体描边字 + 漫画爆框 + 速度线与彩带）
  - `p3_glass3d`：液态玻璃科技（磨砂深蓝玻璃 + 顶部镜面高光 + 动态斜向扫光 + HUD 网格）
  - `p4_cinematic`：35mm 电影纪实（胶片齿孔 + 香槟金细线 + 宋体排版 + REC 取景框）
- **11 类叠层模板**：升级 `intro` / `checkin` / `itemTag` / `sticker` / `outro` / `speed`（默认禁用），新增 `doodleCallout`、`statCounter`（滚轮计数）、`vsCompare`（双卡对比撞击）、`keywordHighlight`（3D 撞击 + 手绘红圈）、`chapterBanner`。
- **16 类动态矢量插画**（`illustrations.mjs`）：`coffee_steam`、`food_sparkle`、`money_pop`、`car_ride`、`shock_bolt`、`question_pop`、`laugh_burst`、`fire_hype`、`heart_bloom`、`sweat_awkward`、`idea_bulb`、`location_radar`、`camera_frame`、`trophy_crown`、`warning_tape`、`thumbs_up`。
- **零依赖 48kHz 立体声 SFX 库**（`vlogcraft/edit/audio/sfx_synth.py` → `library/sfx/`）：内置 10 个程序化音效（扫风、翻卡、气泡、星芒、快门、重音、马克笔、金币、弹跳、揭晓），混音末端统一 `alimiter=limit=0.80:level=disabled`。
- **语义排期与 ReadCheck 质检**：`overlay_composer.py` 按字幕/画面关键词自动触发数字卡、VS 对比卡、趣味插画与金句花字，并通过分区槽位（`full`/`top`/`right`）防重叠；`render_overlays.mjs` 在峰值帧自动执行 `window.__VLOG_READCHECK__` 边界防裁切检测。

### 咖啡测评 × 日常 Vlog 专属扩展包（`CV-Pack`）
- **新增 16 类动态矢量插画**（总计 **32 类**）：
  - **咖啡测评（10 类）**：`pour_over_v60`、`coffee_beans_trio`、`espresso_crema`、`freeze_dried_jar`、`iced_americano`、`citrus_berry`、`nutty_chocolate`、`blind_cup_mystery`、`latte_art_heart`、`coffee_grinder`。
  - **日常 Vlog（6 类）**：`concert_glowstick`、`vlog_day_clock`、`store_awning`、`unbox_gift`、`shopping_bag`、`mood_sun_cloud`。
- **新增 5 类专属动画组件**（总计 **16 类**，均约束在顶部安全区 `y: 94..478`）：
  1. `flavorRadar`：五维风味雷达图（酸度/香气/甜感/醇厚/苦度）+ 错峰风味标签胶囊。
  2. `roastMeter`：极浅 → 浅烘 → 中烘 → 中深 → 深烘渐变标尺 + 咖啡豆弹簧滑针。
  3. `brewRecipeCard`：V60 手冲参数卡（粉量 / 水温 / 粉水比 / 时长依次弹入）。
  4. `tastingVerdict`：盲测文字结论卡 + 适合人群胶囊 + 回弹圆章（禁数字评分胶囊）。
  5. `vlogTimelineStrip`：多章一日行程轴（渐进连线 + 当前站点动态图标脉冲）。
- **新增 2 个程序化 SFX**（总计 **12 个**）：`coffee_pour.wav`（手冲注水）、`roast_tick.wav`（拨盘咔哒声）。

---

## 六、V4 口播视觉与防过曝调色配方（`S4` 潮玩 3D × `J2` 剪映防过曝调色）

沉淀自 `2026-12-22` 四国水洗咖啡豆盲测终版（[coffee_1222_v3_std_1080p_final.mp4](../output/2026-12-22_coffee_koubo/coffee_1222_v3_std_1080p_final.mp4)，完整规范见 [v4-tech-spec.md](../.agents/skills/product-review-production/references/v4-tech-spec.md)），作为新批次测评/口播默认基线：

1. **HLG/PQ 分流 + `J2` 防过曝调色（`COLOR_PROFILES["jy_j2_clean"]`）**：
   - iPhone HLG (`arib-std-b67`) 统一使用 `npl=300`（PQ 保留 `npl=100`）；
   - 复刻剪映参数 `色温 -2 / 饱和度 +5 / 亮度 +5 / 高光 -20 / 阴影 -5 / 光感 +10 / 清晰 +5` + `bilateral=sigmaS=3.8:sigmaR=0.042:planes=1` 无感轻磨皮（静音空镜走同色基线 `J1` 防跳色），确保浅色包装/白墙/百叶窗 `YHIGH <= 200` 零裁白。
2. **`S4` 潮玩积木弹出 3D 动效（Toybox Dopamine 3D）**：
   - `#FFFDF7` 奶白积木块 + `3.2–3.8px solid #18181B` 粗黑描边 + 多阶多巴胺 3D 硬投影 + `perspective(1100px)` 弹性弹出，覆盖 17 类组件（全片 FX 覆盖率 `>= 70%`）；
   - 标题禁 `-webkit-background-clip:text` 配粗描边（改纯亮色填充 + `paint-order: stroke fill`），ROI 扩边 `+24px`，`1080p` 遍历放大所有 `<canvas>`（含嵌入式风味雷达画布）。
3. **词级零拆词 `SUB1` 魏碑打字机**：`Intl.Segmenter('zh-CN', { granularity: 'word' })` + `PROTECTED_WORDS` + DP 均衡断行（`<= 12` 字/行，杜绝完整词语跨行拆分）。
4. **已验真参考**：`output/2026-12-22_coffee_koubo/shared_v3/coffee_common.py`、`render_overlays_turbo.mjs`、`render_cover_1222.mjs`、`qa_verify.py`。

---

## 七、日常 Vlog V2 视觉与去灰美颜配方（`VS2` 单行零挡脸 × `VS3` 霓虹律动 × `B2` 冷白皮去灰）

沉淀自 `2026-12-23` 《阮阮的日常vlog：带女儿上我的爵士舞课，结果她跳得比我还好》终版（[vlog_1223_v3_1080p_final.mp4](../output/2026-12-23_vlog/vlog_1223_v3_1080p_final.mp4)，完整规范见 [v2-vlog-spec.md](../.agents/skills/vlog-daily-production/references/v2-vlog-spec.md)），**专门服务日常记录类 Vlog，与上方第六节口播 V4 严格区分**：

| 维度 | **口播 / 测评 V4** | **日常 Vlog V2** |
| :--- | :--- | :--- |
| 视觉风格 | `S4` 潮玩积木弹出 3D | `VS2` 单行极简奶油手账 + 高能段 `VS3` 霓虹律动 |
| 美颜调色 | `J2` 剪映防过曝调色轻磨皮 | `B2` 少女粉嫩冷白皮去灰美颜（`B2_rosy_porcelain`） |
| 顶栏位置 | 顶部多组件卡片 + `BH1` 大头 | 单行零挡脸 `y=26..126px @720p`（断言无溢出换行） |
| 字幕 / 片尾 | `SUB1` 魏碑打字机 + 3s `E2` 杂志片尾 | `S4` `Yuanti SC` 圆体 + 3s `VS2` 奶油手账片尾 |
| 封面模板 | `Cover A`（`S4` 3D + `J2`） | `D1` 第一人称钩子（`B2` + `1:1` 安全区） |

1. **`B2_rosy_porcelain` 去灰冷白皮滤镜链**：`bilateral=sigmaS=5.2:sigmaR=0.050:planes=1`（预览 `4.2`）+ 半分辨率纯亮度 `softlight 0.10`（`c1/c2=normal` 防偏粉）+ 去灰曲线 `0/0 0.17/0.11 0.38/0.40 0.58/0.62 0.82/0.82 1/0.96` + `eq=contrast=1.04:saturation=1.16` + 粉嫩冷白 `colorbalance` + `unsharp=7:7:0.22:7:7:0.0`。
2. **`VS2` 单行极简条 + `VS3` 霓虹舞台 + 3s `VS2` 奶油手账片尾**：日常自拍严控 `y=26..126px @720p` 零挡脸；全身表演段切 `VS3` 全屏霓虹边框 + 动态 EQ；片尾独立 90 帧 `outro_ruan_3s_*.mp4` 经 `0.25s xfade=fade` + `whoosh_soft.wav` 接入。
3. **已验真参考**：`output/2026-12-23_vlog/v3_final_cut/build_vlog_1223_v3.py`、`render_vlog_v3_overlays.mjs`、`render_outro_vlog_3s.mjs`、`output/2026-12-23_vlog/v1_b_tier/render_cover_1223_d1.mjs`。
