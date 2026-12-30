# V4 测评与口播技术参数参考手册（Verified V4 Standard）

本手册沉淀自 `output/2026-12-22_coffee_koubo/coffee_1222_v3_std_1080p_final.mp4`（原生 `1080×1920@30fps`、`356.37s`、`8.84 Mbps`、`88.84%` FX 覆盖率、`-14.11 LUFS / -1.08 dBTP`、`0` 错字、`0` 高光过曝）实战定稿，在继承 [v3-tech-spec.md](./v3-tech-spec.md) M4 Turbo 并发管线、`-copyts` 零漂移精剪、`BH1` 锁脸、`E2` 片尾与剪映草稿内联能力的基础上，全面升级为 **V4 口播标准**。

核心源码参考：`output/2026-12-22_coffee_koubo/shared_v3/`（`coffee_common.py`、`render_overlays_turbo.mjs`、`render_sub1_turbo.mjs`、`render_cover_1222.mjs`、`qa_verify.py`）及全局引擎 `vlogcraft/edit/render/ffmpeg_renderer.py`。

---

## 1. HDR / HLG → SDR 安全分流规范（根治高光过曝）

所有 HDR 素材必须依据 `probe_file` 返回的 `color_transfer` 严格分流，**严禁对 iPhone HLG (`arib-std-b67`) 使用 `npl=100`**（会导致未调色前即过曝 +1.5 档）：

| 素材色彩特征 | `is_hdr` | 色调映射链 |
| :--- | :---: | :--- |
| iPhone HLG (`arib-std-b67`) 或默认 10-bit BT.2020 | `True` | `zscale=t=linear:npl=300,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p` |
| PQ (`smpte2084`) | `True` | `zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p` |
| 10-bit BT.709 SDR (`yuv420p10le + bt709`) | `False` | 跳过 tonemap，直接 `format=yuv420p`（可启用 `scale_vt` 硬件零拷贝） |

- **必写 BT.709 VUI 标签**：每个切片 `[vout]` 末端须加 `setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,format=yuv420p`，终版编码携带 `-color_primaries bt709 -color_trc bt709 -colorspace bt709`。

---

## 2. `J2` 剪映防过曝调色与无感轻磨皮（V4 默认色彩基线）

对应剪映专业版已验证调色参数：**`色温 -2、色调 0、饱和度 +5、亮度 +5、对比度 0、高光 -20、阴影 -5、光感 +10、锐化 0、清晰 +5`**。全局已注册至 `vlogcraft/edit/render/ffmpeg_renderer.py` 的 `COLOR_PROFILES["jy_j2_clean"]`。

```text
# JY_J1_VF（静音加速空镜与闪回基底，无双边磨皮，保持全片色彩 100% 统一不跳色）
curves=m='0/0 0.14/0.155 0.36/0.40 0.54/0.58 0.74/0.74 0.88/0.855 1/0.96',
eq=contrast=1.00:brightness=0.005:saturation=1.22:gamma=1.00,
colorbalance=rs=0.000:rm=0.008:gm=-0.002:bm=0.004:rh=-0.010:gh=0.000:bh=0.014,
unsharp=9:9:0.22:9:9:0.0

# JY_J2_VF（实拍口播默认：先保边轻磨皮再接 JY_J1_VF；preview 阶段 sigmaS=3.2，master 阶段 sigmaS=3.8）
bilateral=sigmaS=3.8:sigmaR=0.042:planes=1,
curves=m='0/0 0.14/0.155 0.36/0.40 0.54/0.58 0.74/0.74 0.88/0.855 1/0.96',
eq=contrast=1.00:brightness=0.005:saturation=1.22:gamma=1.00,
colorbalance=rs=0.000:rm=0.008:gm=-0.002:bm=0.004:rh=-0.010:gh=0.000:bh=0.014,
unsharp=9:9:0.22:9:9:0.0
```

- **高光安全红线**：严禁叠加全图 `screen` 滤色美颜或曲线高光上抬（`0.85→0.89`）。交付成片在室内浅色道具/白墙场景的 full-range 实测须满足 **`YAVG ≈ 115–135`、`YHIGH <= 200`**，确保白色包装印字、褶皱与背景格栅 100% 清晰保留。
- **全片色彩连续性**：静音加速空镜（`keep_audio=False`）与黑白闪回基底统一复用 `JY_J1_VF`（跳过 `bilateral` 保速度与道具锐度），严禁口播用 `J2` 而空镜混用旧 `CG2` 造成切镜偏暖跳色。

---

## 3. `S4` 潮玩积木弹出 3D 动效体系（Toybox Dopamine 3D）

V4 全面升级传统扁平/深色卡片为 **`S4` 潮玩积木弹出 3D 体系**（参考实现 `shared_v3/render_overlays_turbo.mjs`，已覆盖 17 类完整测评口播模板）：

- **视觉语言**：
  - 积木底板：`#FFFDF7` 暖奶白实底 + `3.2–3.8px solid #18181B` 粗黑描边；
  - 立体挤出投影：多阶硬质 3D 偏移阴影（`0 4px 0 #18181B, 0 9px 0 <主题多巴胺色>, 0 13px 0 #18181B, 0 18px 26px rgba(0,0,0,0.34)`）；
  - 3D 弹簧动效：`perspective(1100px)` 配合 `rotateX / rotateY / scale` 阻尼过冲入场；
  - 多巴胺色系：`#FFE600` 明黄、`#FF5A36` 活力橘红、`#0EA5E9` 电光蓝、`#7C3AED` 潮玩紫、`#10B981` 薄荷绿。
- **Headless Chrome 渲染避坑铁律**：
  1. **严禁渐变裁字叠加粗描边**：`-webkit-background-clip: text` 与厚 `-webkit-text-stroke` 同用会导致 Chrome 输出纯黑实心字；一律改用**高饱和纯色 `color` + `-webkit-text-stroke` + `paint-order: stroke fill` + 多阶 3D `text-shadow`**；
  2. **ROI 阴影扩边**：所有模板 `getLogicalRoi(job)` 的宽/高必须相对卡片本体多预留 **`+24px`**，避免底部/右侧 3D 硬投影被裁切；
  3. **全 `<canvas>` 原生 1080p 矢量放大**：`deviceScaleFactor: 1.5` 模式下必须遍历 `document.querySelectorAll('canvas')`（含卡片内嵌的 `210×190` 风味雷达画布），同步放大其像素缓冲 `×1.5` 并 `ctx.scale(1.5, 1.5)`。
- **17 类标配组件**：`hookOpen`、`processFourCards`、`roastCorrectionCard`、`bh1Viewfinder`、`stepSeriesBadge`、`vsCompareCard`、`brewRecipeCard`、`varietySticker`、`brandInfoCard`、`keywordImpact3D`、`flavorRadarCard`、`rewardTierCards`、`liveBlindPanel`、`flashbackFrame`、`revealMethodCard`、`scoreBoardRack`、`methodCheatSheet`。
- **动效覆盖率门禁**：全片纯 Chrome 叠层覆盖率及总 FX 覆盖率（含 `BH1` / 闪回 / 推镜）均须 **`>= 70%`**（标杆实测 `88.74% / 88.84%`）；仍严格禁止倍速胶囊、数字打分胶囊与静态人物贴图。

---

## 4. 词级零拆词 `SUB1` 魏碑打字机字幕

针对中文口播“完整词语被跨行硬拆”的痛点，V4 字幕管线改为**四步词级均衡断行**（参考 `coffee_common.py` `build_sub1_cues`）：

1. **自然从句聚类**：按句末标点与 `>= 480ms` 声学气口停顿将 FunASR token 聚成完整从句；
2. **整句纠偏与碎渣过滤**：在完整从句上执行 `CORRECTIONS` 同音纠偏（避免跨行拆散专名漏纠）并清除残缺孤字碎渣；
3. **原子词切分 + 领域专名保护**：将 `PROTECTED_WORDS`（咖啡产区/豆名/固定梗，如 `哥斯达黎加`、`耶加雪菲`、`肯尼亚AA`、`破渣捞渣`、`浅中烘焙`）替换为占位符后，通过 `Node Intl.Segmenter('zh-CN', { granularity: 'word' })` 批量切分原子词再还原；
4. **DP 均衡断行（严格 `<= 12` 字/行）**：`_balanced_wrap_tokens(tokens, max_chars=12)` 仅在原子词边界换行，最小化行长方差并对 `<= 2` 字孤尾施加高惩罚（`+120`），再按字符比例线性分配行内时间窗，保证 `max_sub_norm_len <= 12` 且 **0 拆词**。

---

## 5. 伏笔闪回与分级口语过滤规范

- **黑白复古双镜头伏笔闪回**：高潮揭晓/抓包处可回切前置伏笔镜头，施加 `FLASHBACK_VF`（暖棕黑白去色 + `vignette=angle=PI/4`）+ 电话带通人声（`highpass=f=220,lowpass=f=4200,volume=1.08`）+ S4 `flashbackFrame` 顶部复古标记条与黄框。
- **硬粗口红线与轻口语弱化**：
  - 硬粗口必须写入 `FORBIDDEN_WINDOWS` 并在 `validate_beats_safety` 强制拦截；注意 FunASR 粗口时间戳可能滞后发声字头 `~1.0–1.5s`，须实听原声并留足前导安全边界；
  - 用户允许保留氛围感的轻微口语（如 `这么屌`、`这么牛逼`），保留原声并由 `CORRECTIONS` 在字幕层弱化为 `这么绝`、`这么牛`。

---

## 6. `Cover A`（`S4 3D + J2`）封面标准

- 画布：`1080×1440`（3:4 竖版），同步输出 `_safezone.png` 核验图并转为 `draft_cover.jpg` 写入剪映草稿；
- 底图：强制人工抽多帧挑选**睁眼正视镜头 + 核心产品同框**的高清帧，施加完整 `npl=300 + J2` 滤镜链（严禁使用闭眼帧或过曝底图）；
- 排版：`WeibeiSC-Bold.otf` 本地 HTTP `@font-face` + `document.fonts.load` 断言，S4 潮玩 3D 顶部白胶囊 + 底部强钩子 3D 粗描边大字 + 明黄 3D 副标胶囊，全部主体与文字严格落在 **`1:1` 核心安全区（`x: 76–1004, y: 180–1260`）**。

---

## 7. V4 终版交付验收门禁清单

1. **规格与色彩**：`1080×1920@30.0`，`av_diff <= 0.05s`，`color_space / color_transfer / color_primaries` 均为 `bt709`，主场景 full-range `YHIGH <= 200` 无白场裁切；
2. **音频与混音**：`-14 LUFS` 区间，`input_tp < 0.0 dBTP`（末端 `alimiter=limit=0.80:level=disabled`），实听片头 / 关键切口 / 伏笔闪回 / 片尾 `E2` `.wav` 确认无半截话、无硬粗口泄露、无吞尾音；
3. **字幕与动效**：`max_sub_norm_len <= 12`、`residual_typos = 0`、无跨行拆词；`overlay_coverage_pct >= 70%`、`total_fx_coverage_pct >= 70%`；`clip_time_bases == ["1/30000"]`、`base_bad_deltas == 0`、`first15s_max_dup_run <= 2`；
4. **多模态抽帧与单测**：用 `read_file` 亲眼核验封面 + 安全区 + 4 张 QA 联系表（`0–12s`、`12pt`、`16pt 高光`、`BH1+闪回`），并确保 `.venv/bin/python -m unittest discover -s tests` 全绿通过。
