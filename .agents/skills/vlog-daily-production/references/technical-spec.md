# 日常 Vlog 全篇生产技术参数手册

本手册配合 [SKILL.md](../SKILL.md) 使用，所有参数均提取自已完成验收的 [full_vlog_final.mp4](../../../../output/2026-11-24_full_vlog/full_vlog_final.mp4) 及当前引擎代码。

---

## 一、`script.json` 节点字段与多时间窗马赛克示例

完整结构模板可参考 [full_vlog_script.json](../../../../output/2026-11-24_full_vlog/full_vlog_script.json) 与 [timeline.schema.json](../../../../vlogcraft/schemas/timeline.schema.json)。

### 1. 常用节点类型

```json
{
  "title": "片名：章节副标题",
  "material_dir": "library/materials/YYYY-MM-DD",
  "beats": [
    {
      "chapter": "片头快切",
      "role": "hook",
      "src": "IMG_0009.MOV",
      "in": 0.8,
      "out": 2.4,
      "speed": 1.33,
      "dialogue": false,
      "keep_audio": false,
      "motion": "static",
      "transition": "cut",
      "note": "静音高光快切"
    },
    {
      "chapter": "营业厅办理",
      "role": "body",
      "src": "IMG_0024.MOV",
      "in": 0.2,
      "out": 1.55,
      "speed": 1.125,
      "dialogue": false,
      "keep_audio": false,
      "rotate_180": true,
      "motion": "static",
      "transition": "cut",
      "note": "倒拍画面自动 180° 翻转"
    }
  ]
}
```

### 2. 多时间窗递进 `mosaic` 示例（1080×1920 竖屏坐标）

当车牌、手写签名或人脸随镜头发生位移时，拆成多个起止局部时间 `start_s / end_s`（相对该片段变速后或入点起的片段内时间 `t`）重合 `0.1s` 的递进框盒；靠近画面左/右边界时直接延长至 `x=0` 或画幅边沿：

```json
"mosaic": [
  { "x": 380, "y": 540, "w": 320, "h": 190, "block_size": 18, "start_s": 3.6, "end_s": 4.4 },
  { "x": 320, "y": 580, "w": 340, "h": 220, "block_size": 18, "start_s": 4.3, "end_s": 5.1 },
  { "x": 260, "y": 640, "w": 340, "h": 220, "block_size": 18, "start_s": 5.0, "end_s": 5.8 },
  { "x": 0,   "y": 700, "w": 480, "h": 240, "block_size": 18, "start_s": 5.7, "end_s": 6.5 },
  { "x": 0,   "y": 530, "w": 210, "h": 250, "block_size": 18, "start_s": 3.6, "end_s": 6.0 }
]
```

### 3. 100px 坐标网格测量命令模板

先抽目标帧叠黄线百像素网格，再用 `read_file` 看图量坐标：

```bash
ffmpeg -y -hide_banner -loglevel error \
  -ss <sec> -i <src.MOV> -frames:v 1 \
  -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,drawgrid=w=100:h=100:t=2:c=yellow@0.5" \
  grid_check.png
```

---

## 二、视觉滤镜链、转场与透明动效

### 1. HLG HDR → SDR 与 `C4` 鲜活通透调色（`ffmpeg_renderer.py` 已内置）
- **HDR Tone-mapping**（遇到 `arib-std-b67` / PQ 素材时自动触发）：
  `zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p`
- **默认终版 `c4_vivid`（对应 `C4` 鲜活通透调色）**：
  `eq=contrast=1.08:brightness=0.0:saturation=1.22:gamma=1.04,colorbalance=rm=0.035:gm=0.015:bm=-0.018:rh=0.015:gh=0.01:bh=-0.01,unsharp=5:5:0.45:5:5:0.0`
- **禁止项**：严禁使用 `tonemap=mobius` 或正值 `brightness`，极易导致高亮屏显与人脸反光死白。

### 2. 转场约定
- **同幕紧接节奏**：使用 `cut`（硬切，`duration_ms=0`）或 `dissolve`（叠化）。
- **跨幕空间/时间大切换**：使用 `fadewhite`（白闪过渡）。

### 3. 原生透明动效渲染（ProRes 4444 `.mov`）
使用本地 Chrome + Puppeteer 渲染带 Alpha 通道的 `1080×1920` 透明叠加层（脚本：[motion_html.mjs](../../../../vlogcraft/edit/render/motion_html.mjs)）：

```bash
node vlogcraft/edit/render/motion_html.mjs <template.html> <out.mov> <durationSec> 30
```

- 常用时长：开场标题卡 `3.6` 秒，结尾引导浮层 `5.0` 秒。
- 网页模板需定义 `window.setFrameTime(t)` 由逐帧截屏脚本驱动时间线，输出编码为 `prores_ks -profile:v 4444 -pix_fmt yuva444p10le`。
- 合入主视频时在末尾叠加微弱转场音效 `refs/overlay-studio/motion-playground/public/sfx-default/whoosh-soft.mp3`（`adelay=250|250,volume=0.45`），并以 `afade=t=out` 做 `1.8s` 音频淡出 + `alimiter=limit=0.90`。

---

## 三、BGM 资产库与镜头级混音参数

### 1. 现有可复用干净纯伴奏 WAV（`library/bgm/`，均已做 -14 LUFS 归一化）

| 文件名 | 精确时长 | 适用成片长度 |
| :--- | :---: | :--- |
| [tianzhen_dj_inst.wav](../../../../library/bgm/tianzhen_dj_inst.wav) | `86.97s` | 1 分钟左右单章小片 |
| [tianzhen_dj_inst_200s.wav](../../../../library/bgm/tianzhen_dj_inst_200s.wav) | `203.63s` | 2–3 分钟分段成片 |
| [tianzhen_dj_inst_320s.wav](../../../../library/bgm/tianzhen_dj_inst_320s.wav) | `320.29s` | 4–5 分钟多章合集 |
| [tianzhen_dj_inst_440s.wav](../../../../library/bgm/tianzhen_dj_inst_440s.wav) | `436.95s` | 6–7 分钟全天完整版 |

### 2. 新歌纯伴奏提取规范
- 优先使用干净录音室纯伴奏；如原曲含演唱，定位曲末或间奏纯伴奏乐句（如 `天真的橡皮dj.mp3` 自 `263.695s` 起的 16 小节乐句 `29.165s`），按鼓点/小节对齐裁剪后，使用 FFmpeg `acrossfade=d=0.025` 首尾拼接延长至略大于目标成片总长，再用 `loudnorm=I=-14:TP=-1.5:LRA=7` 统一响度。

### 3. 镜头级平滑混音参数（[ffmpeg_renderer.py](../../../../vlogcraft/edit/render/ffmpeg_renderer.py)）
- **音量包络**：`_merge_voice_intervals(..., gap_merge_s=0.6)` + `_build_bgm_envelope_expr(..., ramp_s=0.45)`
  - 默认纯空镜 `gain_db = -9.5`（如整片空镜占比极高且对话少，可调至 `-7.5`）
  - 默认口播段 `speech_gain_db = -23.0`
- **BGM 人声区让位 EQ**：`loudnorm=I=-14:TP=-1.5:LRA=7,highpass=f=45,equalizer=f=1200:t=q:w=1.2:g=-4.5,treble=g=-1.5`
- **原声降噪链（无压限抬底噪）**：`highpass=f=90,lowpass=f=10500,afftdn=nf=-22:nr=14:tn=1`
- **安全保护**：
  - 渲染引擎内部混音结尾：`alimiter=limit=0.95`（合片叠加片头 SFX 时终端限幅：`alimiter=limit=0.90`）；
  - 当所有镜头均设 `keep_audio: false` 时，引擎自动通过 `any_clip_audio` 开关跳过 `loudnorm`，避免纯静音触发 `NaN/+-Inf` 编码崩溃。

---

## 四、FunASR 中文专用识别、S4 字幕安全区与强钩子封面规范

完整范本见 [build_full_vlog_v2.py](../../../../output/2026-11-24_full_vlog/build_full_vlog_v2.py) 与 [render_v2_overlays.mjs](../../../../output/2026-11-24_full_vlog/render_v2_overlays.mjs)。

### 1. FunASR 批量转写（默认主力，替代纯 Whisper 中文识别）

```python
from vlogcraft.edit.analyze.funasr_engine import transcribe_clips_with_funasr
results = transcribe_clips_with_funasr(clip_specs, max_chars=12, loudnorm_audio=True, use_vad=True)
```

- 底层自动调用 `.venv_asr` 中的 `paraformer-zh`（`speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch`）+ `fsmn-vad` + `ct-punc`，**单次加载模型批处理全片**并输出逐字毫秒级起止点（不跨静音拖尾）。
- 如需降级使用 `whisper-cli`，仍必须保持中性提示词 `--prompt "以下是简体中文日常vlog对话。"`。

### 2. `S4` 综艺圆体 + 吐槽贴纸参数
1. **底层对话字幕**：调用 `generate_ass_subtitles(captions, ass_path, 1080, 1920, style_preset="s4_variety")`，自动应用 `Yuanti SC`、`Fontsize=46`、暖棕描边 `&H0014233B`（`#3B2314`）、抖音安全区 `MarginV=440`，单行严格 `<= 12` 字且不切碎连续英文词。
2. **高光吐槽花字贴纸**：在金句/笑点上方的留白区域（`top: 232px`）叠入 `Hannotate SC` 黄/蓝荧光卡（`#FEF08A` / `#BAE6FD`），配轻音量 `sparkle.mp3` / `pop-light.mp3`（`volume=0.25–0.26`）。

### 3. `D1` 强钩子封面与双安全区（`1080×1440` `3:4`）
- **文案**：从片内真实事件提炼大白话反差/悬念/数字钩子（参考 [render_grounded_covers.mjs](../../../../output/2026-11-24_polish_lab/render_grounded_covers.mjs)）；
- **安全区硬红线**：
  - 顶部平台禁区：`y: 0–130px`；底部播放量/点赞遮挡禁区：`y: 1270–1440px`；
  - `3:4` 封面安全区：`x: 76–1004, y: 130–1270`；
  - **`1:1` 转发/朋友圈核心安全区**：**`x: 76–1004, y: 180–1260`**（全部主标题与核心画面必须落在内，同步生成 `_safezone.png` 与 3 列手机小图实测核验）。

---

## 五、剪映导出与交付验收命令

1. **导出剪映专业版草稿**（[jianying_exporter.py](../../../../vlogcraft/edit/export/jianying_exporter.py)）：
   ```python
   draft_dir = export_to_jianying_draft(tl, draft_name="YYYY-MM-DD_项目标题")
   ```
2. **全片积分响度抽检**：
   ```bash
   ffmpeg -hide_banner -i <final.mp4> -af loudnorm=print_format=summary -f null -
   ```
3. **引擎单测回归**：
   ```bash
   PYTHONPATH=. .venv/bin/python -m unittest tests/test_vlogcraft.py
   ```
