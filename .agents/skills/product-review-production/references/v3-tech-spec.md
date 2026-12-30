# V3 测评口播技术参数参考手册（Verified Specs）

本手册汇总在 `output/2026-12-03_coffee_koubo/v3` 与 `v3_1080p` 中跑通并验收通过的滤镜链、动效坐标、字体路径与导出编码参数。

---

## 1. G2 棚拍冷瓷清透调色（10-bit BT.709 SDR 安全链）

适用于室内日光/棚拍人像带货与横评素材（严禁在 `yuv420p10le + bt709` SDR 上触发 HDR tonemapping）：

```text
bilateral=sigmaS=4.0:sigmaR=0.048,curves=m='0/0 0.25/0.24 0.55/0.60 0.85/0.89 1/1',eq=contrast=1.05:brightness=0.0:saturation=1.12:gamma=1.05,colorbalance=rs=0.004:rm=0.018:gm=-0.004:bm=0.010:rh=0.008:gh=0.004:bh=0.014,unsharp=5:5:0.36:5:5:0.0
```

## 2. BH1 取景框大头微表情放大（1.00x -> 1.42x）

- **FFmpeg 推镜表达式**（以 `1080×1920` 为例，720p 将 `1080/1920` 换为 `720/1280`）：
  ```text
  z_expr = (1.00+if(lt(t,0.22),0.42*sin(t/0.22*PI/2),0.42))
  scale=w='trunc(1080*(z_expr)/2)*2':h='trunc(1920*(z_expr)/2)*2':eval=frame:flags=lanczos,
  crop=1080:1920:x='(in_w-1080)*fx':y='(in_h-1920)*fy'
  ```
- **Chrome 取景框叠层**：L 型四角边框 + `◉ AF LOCK` + 下方手写情绪签 + 矢量情绪线条（`grimace` 忧郁竖线 / `star` 金色星芒 / `cute` 双色四芒星）。
- **锁脸抽帧核验（必做）**：写作 `fx/fy` 与 `(cx, cy, bw, bh)` 后，必须抽首/中/尾代表帧在 `1.42x` 推镜状态下叠网格确认人脸全程稳居框内；若人物偏上方或走动，调小 `fy` 并修正 `cx/cy`，无清晰正/侧脸的背影镜严禁套用 `BH1`。

## 3. 30fps 实拍同步圆框画中画（Live PiP）

禁止使用单帧截图。从同期人物机位按相同时间窗裁取正方形区域，叠加 `G2` 调色与圆环遮罩渲染为透明 ProRes 4444 `.mov`：

| 分辨率 | 圆形遮罩 (`_pip_mask`) | 描边环 (`_pip_ring`) | 遮罩叠放坐标 `(x:y)` | 描边环坐标 `(x:y)` |
| :--- | :--- | :--- | :--- | :--- |
| `720×1280` | `196×196` | `240×240` | `494:849` | `472:827` |
| `1080×1920` | `294×294` | `360×360` | `741:1274` | `708:1241` |

## 4. 动效字幕（默认 `SUB1`，备选 `SUB2–SUB4`）

### macOS 已实测可直载的 `.otf` 独立字体路径
- **`SUB1` 机械打字机 + 琥珀闪烁光标 + 高亮（推荐默认）**：`WeibeiSC-Bold.otf`
  `/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c745f84f5eb15b1f594d3769dc86146fccee61ff.asset/AssetData/WeibeiSC-Bold.otf`
- **`SUB2` 逐字渐入浮现 + 柔光胶囊**：`YuppySC-Regular.otf`
  `/System/Library/AssetsV2/com_apple_MobileAsset_Font8/b860c3b445cd974141686f9fcfee362886d80bd9.asset/AssetData/YuppySC-Regular.otf`
- **`SUB3` 娃娃体弹跳打字 + 荧光笔底纹**：`WawaSC-Regular.otf`
  `/System/Library/AssetsV2/com_apple_MobileAsset_Font8/37618f984b05fb22375ca0987912653aba363389.asset/AssetData/WawaSC-Regular.otf`
- **`SUB4` 复古手写风 · 咖啡笔记渐显**：`LingWaiSC-Medium.otf`
  `/System/Library/AssetsV2/com_apple_MobileAsset_Font8/78f88149335340bffebcfade41e6a326a865625c.asset/AssetData/LingWaiSC-Medium.otf`

### `SUB1` 核心实现要点
1. 启动本地 ephemeral HTTP 服务（`127.0.0.1:0`，`Content-Type: font/otf`，`Access-Control-Allow-Origin: *`）供 Chrome `@font-face` 加载，并在渲染前断言 `await document.fonts.load('46px "CustomSubFont"', ...)` 返回 `status === 'loaded'` 后再调用 `window.initLayout()`。
2. 逻辑排版尺寸固定：`baseSize = 46px`、`spacing = 1.5px`、`maxW = 640px`（超长自动等比缩字）、`baseY = 140`、`revealSpan = Math.min(cueDur * 0.68, Math.max(0.12, chars.length * 0.068))`。
3. 关键词双色高亮：品牌/正面风味词填充 `#FDE047`（明黄），避雷/负面体验词填充 `#FF6B6B`（珊瑚红），外描边 `7.5px #16110E`；尾部追踪 `7×46` 琥珀竖线光标 `▍`（`5Hz` 闪烁）。
4. 画布尺寸与叠放：
   - 720p：`720×240` 画布，叠于 `overlay=0:970:eof_action=pass`；
   - 1080p：`1080×360` 画布，每帧前执行 `ctx.setTransform(1.5, 0, 0, 1.5, 0, 0)`，叠于 `overlay=0:1455:eof_action=pass`。

## 5. 原生 `1080×1920` Chrome Canvas 放大与防回退规则

- Chrome 启动设 `deviceScaleFactor: 1.5` 后，必须在 `document.fonts.ready` 后遍历**全部 `<canvas>`**（包括无 `id` 画布）：
  ```js
  for (const cv of document.querySelectorAll('canvas')) {
    if (cv.width === 720 && cv.height === 1280) {
      cv.width = 1080;
      cv.height = 1920;
      cv.style.width = '720px';
      cv.style.height = '1280px';
      cv.getContext('2d').scale(1.5, 1.5);
    }
  }
  ```
- 全片 Hook 复用后置台词时，`timeline_time_of_word(..., after_s=ch_start)` 必须加章节时间下界。

## 6. 混音与终版导出编码

- **混音包络**：人声 `loudnorm=I=-15:TP=-1.5:LRA=9`；BGM `loudnorm=I=-14:TP=-1.5:LRA=7,highpass=f=45,equalizer=f=1200:t=q:w=1.2:g=-4.5`，镜头级平滑包络（空镜 `-10.0 dB` / 口播 `-22.0 dB`，`ramp_s=0.35`）；末端强制 `alimiter=limit=0.80:level=disabled`。
- **1080p 终版编码参数**：
  `-c:v libx264 -preset medium -crf 16 -profile:v high -level 4.2 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 256k -ar 48000 -movflags +faststart`

## 7. `E2` 精品杂志 3 秒片尾动画（Editorial Swiss，标配必加）

720p 快速审稿版与 1080p 终版均须在结尾接入 3 秒（`90 frames @ 30fps`）独立片尾动画（`render_outro_e2_720p.mjs` / `render_outro_e2_1080p.mjs`）：
- **视觉规范**：暖黑底 `#0E0C0B` + 暖琥珀顶部晕影 + 四角画框线 + 顶部 `[ EP.xx ]` 英文副标 + SVG 咖啡杯升热气动效 + `Songti SC` 大字标题 + 横向扩展白线 + 暖白扫光 CTA 条 + 末尾 `0.32s` 淡黑。
- **转场与音画接驳**：
  - `xf_dur = 0.25`，`xf_off = floor((base_dur - xf_dur) * 30) / 30`，`total_dur = xf_off + outro_dur`；
  - 视频链：`[v_main][v_e2]xfade=transition=fade:duration=0.25:offset={xf_off},format=yuv420p[v_out]`；
  - 音频链：人声在 `xf_off - 0.05` 淡出 `0.25s` 后 `apad=whole_dur={total_dur}`；在 `xf_off + 0.06` 叠轻量 `whoosh_card_fan.wav`（`volume=0.16`）；BGM 延续至 `total_dur`（`env_expr` 在片尾段自动回归 `-10.0 dB`），末端 `1.30s` `afade=t=out` 后接 `alimiter=limit=0.80:level=disabled`。

---

## 8. `BC2-Top` 顶部真标 2.5D 扇形展牌（开场品牌矩阵动效）

已沉淀注册至 `library/motion_templates/registry.json`（`bc2_top_brand_cards`），官方真标库位于 `library/brand_logos/`：

| 规格维度 | `720×1280` 快速预览 | `1080×1920` 终版导出（`deviceScaleFactor: 1.5`） |
| :--- | :--- | :--- |
| 舞台区位置 | `top: 188px; height: 208px`（人物头顶空白区） | `top: 282px; height: 312px` |
| 单卡尺寸与 Logo 盒 | `150×184px` / Logo 盒 `122×102px` | `225×276px` / Logo 盒 `183×153px` |
| 扇形展开参数 | `spread = 124px`, `rotZ = offset * 6.8°`, `arcY = |offset| * 9px` | `spread = 186px`, 角度同左 |
| 入场弹簧与路径 | `spring(dt, 280, 15)`，从上方 `-95px` 落入 | 从上方 `-142.5px` 落入 |
| 触发与音效 | FunASR 字时间戳触发 + `pop_tag.wav` (`0.30`) + `whoosh_card_fan.wav` (`0.16`) | 同左 |

---

## 9. `CS2` 黑底圆框动态聚光点评（同事/嘉宾去背景点评）

已沉淀注册至 `library/motion_templates/registry.json`（`cs2_circle_spotlight_review`）：

1. **FFmpeg 圆框抗锯齿遮罩与居中追踪裁剪**（以 `720×1280` 为例，`1080p` 按 `1.5×` 缩放至 `720×720 @ (180,510)`）：
   ```text
   # 480x480 1.5px 抗锯齿圆形 Alpha 遮罩
   color=c=black:s=480x480,format=gray,geq=lum='clip(255*(239.5-hypot(X-239.5,Y-239.5))/1.5,0,255)'
   # 圆内缓慢呼吸微推 (1.00x -> 1.055x) + 前景提亮 + 叠入纯黑底 (120, 340)
   crop={w}:{h}:{x_track}:{y_track},scale=480:480:flags=lanczos,
   scale=w='trunc(480*(1+0.055*t/{seg_dur})/2)*2':h='trunc(480*(1+0.055*t/{seg_dur})/2)*2':eval=frame:flags=lanczos,
   crop=480:480:(iw-480)/2:(ih-480)/2,eq=brightness=0.02:contrast=1.05:saturation=1.05,format=rgba
   ```
   > 摇镜镜头须在 `x_track` 写分段线性跟踪表达式（如 `if(lt(t,0.55),280-100*(t/0.55),...)`），保证切入首帧人物即居圆心。
2. **Chrome 叠层排版与动态聚光环**：
   - 上方淡黄大字：`top: 210px`、`112px`、`#FFF4B5`、`letter-spacing: 14px`、`spring(tLoc, 290, 15)` 弹出；
   - 圆框边缘脉冲：切镜前 `0.30s` 围绕圆心 `(360, 580)` 绘制 `r = 240 -> 258px`、`rgba(255,244,181,0.55 -> 0)`、`3.5px` 聚光环；
   - 下方居中白字：`top: 866px`、`40px`、`#FFFFFF`、`font-weight: 800`；切镜点叠轻 `whoosh_card_fan.wav` (`volume=0.16`)。

---

## 10. 中后段核心动效套件（`PC1-Top` / `EM1` / `SB1` / `RC1`）

已沉淀注册至 `library/motion_templates/registry.json`，全部固定于人物头顶安全空白区或右上留白带（`1080×1920` 按 `1.5×` 等比缩放并同步放大 `<canvas>` 缓冲）：

1. **`PC1-Top` 顶部持久多品牌价签横排**：`720p` 放置于 `y=86..260px`（`left = 21 + i * 172px`, 卡片 `162×174px`），配套 `top: 38px` 阶段胶囊；各品牌按 FunASR 同音别名（如 `("库迪","酷迪","酷底")`、`("古茗","股民","古民")`）时间戳依次弹簧弹出 + `1.8s` 发光脉冲，并全程同框保留至价格阶段末尾（如 `1:32` 边界）统一上收。
2. **`EM1` 盲测情绪抓拍套件**：右上 `x=448, y=76px` 暗咖 `liveTastePanel` 随口播点亮打分项；中后段高光吐槽用 `varietySticker`（金色/珊瑚/红框震动 `red_slam`）配 `1.00 -> 1.11–1.12x` 平滑微推进运镜；筹备机械期用 `stepSeriesBadge`（`STEP 01–03`）串联。
3. **`SB1` 顶部 5 杯实时柱状榜**：`720p` 放置于 `x=22, y=56, w=676px`（1080p ×1.5），5 根柱槽按 `bar_h = round((avg / 6.2) * 86px)` 随唱分弹性生长，垫底柱加红色标签、第 1 名加金色 `第1名` 冠标。
4. **`RC1` 揭晓双联卡 / 价梯拆解卡 / 成本公式卡**：`720p` 置于 `x=34..36, y=76..84, w=648..652px`；揭晓双联卡左列盲杯战绩 `➔` 右列真标品牌与名次；价梯与成本公式卡按口播触发 `tNodes` 逐节点弹簧点亮。

## 11. 倍速口播 `-copyts` 零漂移精准裁剪与校验规范

对含人声的片段启用 `speed != 1.0`（如 `1.15x`）或混合多帧率切片时，**严禁使用单段 `-ss {st} -to {en} -i {src}` + 单段 `loudnorm`**（会将关键帧负 PTS 预读区误算进 `setpts` 与 `atempo`，导致 `-493ms` 跳帧与 `+260ms` 音频滞后）：

```text
pre = max(0.0, st - 2.0)
ffmpeg -ss {pre} -i {src} -copyts \
  -filter_complex "
    [0:v:0]trim=start={st}:end={en},setpts=(PTS-STARTPTS)/{spd},scale=...,fps=30,settb=1/30,format=yuv420p[vout];
    [0:a:0]atrim=start={st}:end={en},asetpts=PTS-STARTPTS,atempo={spd},aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[aout]
  "
```

- 单段内严禁跑单次 `loudnorm`；统一直出至终混合成主轨 `[0:a]` 再统一做滤波、EQ、响度归一化与防削波限幅。
- 质检必测：使用 `60fps` 原片（`-copyts`）做帧序列相关 + `1.0x` 纯能量包络重采样对比成片音频，断言所有口播段（尤其 `1.15x` 段）`|AV_err| <= 45ms`。

---

## 12. `CG2` 暖润鲜活调色与人声音色提鲜标准链（替换旧 `G2` 基线）

针对口播室内棚拍与原片偏青灰问题，`CG2` 作为默认定调滤镜；在 Apple Silicon 上对口播片段仅对亮度平面做双边磨皮（`:planes=1`，提速 ~3×），预览与静音空镜直接跳过 `bilateral`：

```text
# CG2_MASTER_VF（1080p 实拍口播）
bilateral=sigmaS=3.5:sigmaR=0.045:planes=1,
curves=m='0/0 0.18/0.15 0.50/0.52 0.84/0.87 1/1',
eq=contrast=1.12:brightness=0.0:saturation=1.26:gamma=1.03,
colorbalance=rs=0.015:gs=0.000:bs=-0.018:rm=0.042:gm=0.006:bm=-0.026:rh=0.020:gh=0.005:bh=-0.018,
unsharp=5:5:0.45:5:5:0.0
```

- **人声提鲜与混音公式**：
  - `[0:a]` 人声主链：`highpass=f=90,equalizer=f=280:t=q:w=1.2:g=-2.0,equalizer=f=3200:t=q:w=1.2:g=3.0,treble=g=2.0:f=7500,loudnorm=I=-13.5:TP=-1.2:LRA=7,volume=1.5dB`。
  - `[1:a]` BGM：`loudnorm=I=-14:TP=-1.5:LRA=7,highpass=f=45,equalizer=f=1200:t=q:w=1.2:g=-4.5`，包络 `broll_db=-10.0` / `speech_db=-23.5`（`ramp_s=0.35s`）。
  - 总混音末端强制 `alimiter=limit=0.82:level=disabled`，实测 `input_tp` 稳定保持在 `-0.8 dBTP` 左右（`< 0 dBTP` 无削波）。

---

## 13. Apple Silicon M4 全链路 Turbo 渲染标准

新建 `1080×1920` / `720×1280` 测评编译脚手架须接入 `vlogcraft/edit/render/` 核心组件（实测 4 分钟成片冷启 `121–126s`、8 分钟成片冷启 `225s`、局部增量修改 `11–60s`）：

1. **确定性时间轴与三路真并发**：先用 `predict_beat_timings(fps=30)` 计算锁帧 `clip_starts` / `clip_durs`，随后并发执行「FFmpeg Beat 片段编译 × 3 路 Chrome 动效渲染（`turbo_overlay_lib.mjs`）× 分块 `SUB1` / `E2`」。
2. **VideoToolbox 零拷贝 + PCM 无损拼接**：非 HDR/非旋转素材通过 `hw_decode_args(..., want_scale_vt=True)` 启用 `videotoolbox_vld` + `scale_vt`（`video_encoder_args` 使用 `-video_track_timescale 30000 -g 60` + `-c:a pcm_s16le`）输出 `.mov`，再用 `ffmpeg -f concat -safe 0 -c copy` 于 `~1s` 内无损拼接基轨。若片段包含 `CS2` `color=...[bg];[bg][circ]overlay=...:shortest=1`，背景 `color` 源时长须加 `0.25s` 余量防少截 1 帧。
3. **ROI + 静态帧去重 + `QTRLE` + 分块内容哈希合成**：所有 Chrome 叠层必须在 `getLogicalRoi(job)` 与 `frameKeyForJob(job, t)` 中声明局部最小包围盒（如 `brandInfoCard`: `{x:0, y:48, width:720, height:170}`；`liveTastePanel`: `{x:420, y:56, width:300, height:320}`）与稳态 `hold` 键；管道直接走 `image2pipe -> qtrle (argb)`；终盘通过 `composite_chunked_turbo` 按 30s 切块（`partition_chunks`）并发合成并与音频混音并行执行。

---

## 14. 三档版本矩阵、`BI1` 卡片与 QA 防误判对齐规范

- **三档时长节奏标准**：
  - **精简版（`~230–245s` / `4m`）**：口播 `1.15x–1.20x`、空镜 `9x–10x`（适配抖音/视频号）。
  - **标准版（`~330–360s` / `5.5–6m`）**：口播 `1.0x–1.15x`、空镜 `4.5x–5.5x`。
  - **深度长测评（`~450–510s` / `7.5–8.5m`）**：口播 `1.0x–1.10x`，释放二次闻香、主理人深度复盘（搭配 `BI1 brandInfoCard`）与扩展彩蛋，保持 16+ 类动效、40+ 叠加层密铺全程不冷场；各版本须写入独立终版 MP4 与独立剪映草稿。
- **防吞音余量与节点提前量**：接在 `E2` `0.25s xfade` 前的末段实拍镜头，`end` 须预留 `>= 0.45s` 尾声空间；`costFormulaCard` / `luckinTierCard` 的 `tNodes` 建议相对关键词提早 `0.40–0.45s` 弹出。
- **QA 精确抽帧与长片 BGM 循环校验**：
  - QA 测唇音必须直接读取交付 `FINAL_MP4`，起始帧边界须按 `round(out_t0 * fps) / fps + 0.10 - 0.001` 计算，避免 `round(cur, 4)` 将 `.XX6667` 进位成 `.XX67` 导致 `trim` 跳过 1 帧制造虚假 `+33.3ms` 误差；
  - 成片超过 `360s` 时，QA 须抽取 `359.97s / 360.00s / 360.03s` 联系表与对应 `.wav` 验证 `-stream_loop -1` 无接缝异响。
