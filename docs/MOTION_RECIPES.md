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
- **核心规范**：Act 4 头顶安全区三件套——盲杯战绩 `➔` 官方真标揭晓双联卡（第 3 杯联动 `BH1`）、瑞幸 `¥9.9 ➔ ¥10.9 ➔ 加浓≈¥17` 三阶价格拆解卡、以及 `¥50(100g) ÷ 10g/杯 = ¥5/杯` 成本公式卡，均按口播逐节点弹簧点亮。
- **已验真参考**：`tu6_rc1_reveal_cost.mp4`。
