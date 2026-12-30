# VlogCraft · 双品类短视频自动化剪辑引擎与审片工作台 (v3.0)

面向 **产品测评/盲测口播（V4 标准）** 与 **日常叙事 Vlog（V2 标准）** 的全链路本地 AI 视频创作系统，专为 Apple Silicon (`VideoToolbox` + 多路 Chrome `QTRLE` ROI 透明层 + 30s 分块内容哈希合成) 深度优化。

## 核心架构

- **`vlogcraft/collect/`**：线程安全 + 磁盘持久化 `ffprobe` 规格探测（精准区分 10-bit BT.709 SDR、iPhone HLG `arib-std-b67` 与 PQ `smpte2084`）。
- **`vlogcraft/edit/analyze/`**：`.venv_asr` 阿里 `FunASR` SeACo-Paraformer-Large 毫秒级字时间戳抽取，内置领域保护词表（`PROTECTED_WORDS`）+ `Intl.Segmenter` + 动态规划（DP）均衡断行（严格 `<= 12` 字、零跨行拆词）。
- **`vlogcraft/edit/render/`**：
  - `ffmpeg_renderer.py`：两段式 `-copyts` 零唇音漂移切片、HLG `npl=300` / PQ `npl=100` 防过曝映射、`jy_j2_clean` / `b2_rosy_porcelain` / `c4_vivid` 调色美颜、镜头级平滑 BGM 包络（含 `duck_bgm_hard` `-54 dB` 现场音乐避让）与 `alimiter=limit=0.80:level=disabled` 真峰值保护；
  - `motion_engine/` & `overlay_composer.py`：7 套视觉主题（含 `luxe_glass` Apple 液态玻璃与 `editorial_receipt` 手账小票）× 17 类动效组件（含 `bh1Viewfinder` 大头锁脸、`reactionIsland` 灵动岛）× 32 类动态矢量插画，支持 `beat["effects"]` 前置策划与字幕锚点锁帧；
  - `hw_accel.py` & `chunk_compositor.py`：30s 分块内容哈希并发合成，单处贴纸或单句字幕修改仅增量重编对应分块。
- **`vlogcraft/edit/export/`**：兼容 macOS 剪映专业版 `10.2+ / 11.x` 的零重叠多轨草稿导出（APFS `cp -c` 零额外空间内联素材至 `Resources/`，彻底绕开 App Sandbox 缺媒限制）。
- **`vlogcraft/eval/qa_gate.py` & `vlogcraft/clean.py`**：8 项硬指标自动化成片质检门禁，以及 100% 保护成片与资产库样片的安全中间缓存瘦身器。
- **`vlogcraft/ui/`**：零构建、零外链、零 Emoji 暖白编辑室 Web 工作台（`1. 素材` → `2. 方案` → `3. 效果与出片` → `4. 审片（本镜特效 / 分镜导航 / 字幕精修 / 审稿意见）`，以及全局 `特效资产库` 与含 **抖音 / 小红书 / 微信视频号** 合规校验的 `成片时间线`）。

---

## 快速启动与常用命令

```bash
# 常驻启动 Web 工作台（自动守护重启，支持本机与局域网访问）
bash scripts/studio_daemon.sh start

# 查看模板列表（koubo-review-v4 / daily-vlog-v2 / laoma-vlog / xusiying-vlog）
PYTHONPATH=. .venv/bin/python -m vlogcraft template list

# 对指定项目执行 8 项量化质检门禁
PYTHONPATH=. .venv/bin/python -m vlogcraft qa 2026-12-24_coffee_koubo

# 预览或执行历史中间渲染缓存清理
PYTHONPATH=. .venv/bin/python -m vlogcraft clean --dry-run
PYTHONPATH=. .venv/bin/python -m vlogcraft clean --keep-recent 2

# 运行全量单元测试
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -q
```
