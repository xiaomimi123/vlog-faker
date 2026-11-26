# VlogCraft · Vlog 风格复刻与自动化剪辑系统

基于开发文档 `docs/开发文档_v0.1.md` 实现的 vlog 风格复刻与自动化剪辑渲染引擎。

## 核心架构与模块

```
┌──────────────┐   ┌──────────────┐   ┌──────────────────┐   ┌──────────────┐
│ ① 视频采集     │──►│ ② 风格复刻     │──►│ ③ 自动化剪辑        │──►│ ④ 模板库       │
│ 对标视频 + 素材 │   │ 拆解 → 模板     │   │ 素材分析→编排→渲染   │   │ 存储/版本/复用  │
└──────────────┘   └──────────────┘   └──────────────────┘   └──────┬───────┘
                          ▲                                         │
                          └───────── 保真度评估回环 ◄─────────────────┘
```

- **`vlogcraft/schemas/`**：`style.schema.json`、`timeline.schema.json` 与数据校验器。
- **`vlogcraft/collect/`**：`ffprobe` 视频规格探测与对标视频/素材导入规范化。
- **`vlogcraft/replicate/`**：FFmpeg 高性能场景切镜、音频响度与停顿分析、多视频特征聚合与 Markdown 拆解报告生成。
- **`vlogcraft/edit/`**：
  - `analyze/`：用户实拍素材并发分析，支持按人声频段静音停顿切分候选段、`content_indexer.py`（本地 `whisper-cli` 全量带时间戳中文转写 + 6×3 画面接触表生成），以及 `funasr_engine.py`（阿里 `FunASR` Paraformer 毫秒级逐字时间戳批量对齐与 `≤12` 字短句切分）。
  - `plan/`：节奏与叙事编排，支持 `shuffle`（混剪）、`chronological`（记录型日常 Vlog 按拍摄时间顺序）以及 `--script`（基于 `story_script.json` 的内容驱动叙事编排，支持单镜头 `speed` 最高 `4.0x`、`keep_audio`、`rotate_180`、`mosaic` 局部时间窗打码）。
  - `render/`：纯 FFmpeg 多线程滤镜链渲染引擎，支持自动 HDR(HLG/PQ)→SDR 色调映射、多档预设调色（`COLOR_PROFILES`：`vlog_warm` / `black_gold` / `fuji_film` / `appetite_pop`）、倒拍 180° 翻转、像素级马赛克遮挡、画幅居中自适应、推拉/横摇动态运镜、保留同期声（自动降噪、微淡入淡出、链式 `atempo` 变速、静音空镜段自动抬升 BGM）、ASS 样式字幕烧录、响度规范化与精确 `clip_starts` / `clip_durs` 导出。
  - `export/`：一键导出剪映专业版（JianYing Pro）草稿工程，自动探测源文件真实时长与竖屏宽高。
- **`vlogcraft/templates/`**：模板库管理、版本化与索引检索。
- **`vlogcraft/eval/`**：成片指标再拆解与保真度打分报告（KS 距离与中位数对比）。

---

## 常用命令速查

```bash
# 1. 查看已有模板
python3 -m vlogcraft template list

# 2. 导入对标视频并入库
python3 -m vlogcraft collect ref <视频或目录路径> --blogger <博主标识>

# 3. 聚合生成风格模板与拆解报告
python3 -m vlogcraft replicate build --blogger <博主标识> --name <模板名>

# 4. 导入用户素材并做全量内容索引（逐字稿 + 画面接触表）
python3 -m vlogcraft collect materials <素材目录> --batch <批次名>
python3 -m vlogcraft edit index --batch <批次名>

# 5. 基于脚本或模板规划时间线（推荐先基于逐字稿与画面编写 story_script.json）
python3 -m vlogcraft edit plan --template <模板名> --script <story_script.json> --project <项目名>
# 或自动规划：python3 -m vlogcraft edit plan --template <模板名> --batch <批次名> --mode chronological

# 6. 一键渲染输出 MP4 成片 & 导出剪映草稿
python3 -m vlogcraft edit render output/<项目名>/timeline.json
python3 -m vlogcraft edit export-jianying output/<项目名>/timeline.json --project <草稿名>

# 7. 保真度闭环评估打分
python3 -m vlogcraft eval output/<项目名>/final.mp4 --template <模板名>

# 8. 启动暖白编辑室前端工作台（默认 http://127.0.0.1:8765）
python3 -m vlogcraft ui --port 8765
```

---

## 前端操作工作台（VlogCraft Studio）

基于 `vlogcraft/ui/server.py` + `vlogcraft/ui/studio_service.py` 与零构建静态前端 `vlogcraft/ui/static/`（`暖白编辑室` 主题、零 Emoji 单色 SVG 图标）提供精简的 5 步极简制作流程（底层自动沿用 Hable HDR、C4 鲜活、平滑包络混音与 S4 安全区护栏）：
1. **01 导入素材**：选择源目录硬链接入库、`ffprobe` 规格探测、可选语音初筛、首中尾三帧联系表与倒拍/隐私/封面打标。
2. **02 故事与剧本**：自动识别多故事线剧本（或按跨日拆分）并一键拆建独立项目，完整呈现时间线故事梗概、全量素材选片表（保留/剔除）与剪辑隐私提醒，支持单章试剪。
3. **03 生成视频与包装**：在顶部确认当前剧本并一键生成纯净 C4 调色底片视频（540p 预览 / 1080p 高清，自动锁齐音画帧边界并做时长校验），下拉选择干净纯伴奏 BGM（自动平滑包络混音）、调色预设（默认 `c4_vivid`）、开场/片尾文案与 V1/S4 贴片开关，支持实时预览与 9:16 排版核对。
4. **04 字幕与合片**：FunASR 批量逐字识别 + 口癖清理、`≤12` 字校对与一键智能断行、折叠式专名纠偏词表，一键合片自动调用 Chrome/Puppeteer 渲染透明 V1/S4 动效贴片、顶部进度条、轻音效与 S4 字幕输出 `*_final.mp4`。
5. **05 封面与交付**：`1080×1440` D1 双安全区封面导出（同步生成 `_safezone` 核验图）、终版成片播放、剪映草稿导出与一键质检。

---

## 已入库模板及特征

1. **`xusiying-vlog` (徐思盈)**
   - 画幅：9:16 (1080×1920)
   - 节奏特征：Hook 段 P50 = 1.17s（快节奏吸睛），Body 段 P50 = 1.67s（中位镜头短而紧凑，平均时长 3.08s）
   - 响度基准：-13.4 LUFS

2. **`laoma-vlog` (老马不老)**
   - 画幅：9:16 (1080×1920)
   - 节奏特征：Hook 段 P50 = 1.27s（开场同样紧凑），Body 段 P50 = 2.40s（叙事更从容稳健，平均时长 3.74s）
   - 响度基准：-13.6 LUFS
