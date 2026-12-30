---
name: vlogcraft
description: 双品类短视频（测评口播 V4 & 日常 Vlog V2）自动化剪辑引擎与可视化审片工作台。支持 FunASR 词级均衡断行字幕、Motion Engine v2 透明动效、Apple Silicon 分块硬件加速渲染、自动化质检门禁、剪映草稿打包及三平台发布文案。
---

# VlogCraft · 双品类视频自动化剪辑与审片工作台

核心定位：**一套引擎同时驱动「口播测评横评（V4 标准）」与「第一人称日常 Vlog（V2 标准）」全流程创作——从素材转写盘点、前置动效策划、720p 快速审稿预览、前端可视化改特效/改字幕，到原生 1080p 终版、双安全区封面、剪映草稿与抖音/小红书/视频号三平台合规文案交付。**

- 测评/横评/盲测专项流程详见：[product-review-production](.agents/skills/product-review-production/SKILL.md)
- 日常记录型 Vlog 专项流程详见：[vlog-daily-production](.agents/skills/vlog-daily-production/SKILL.md)
- 历史踩坑与铁律详见：[AGENTS.md](AGENTS.md) 与 [docs/LESSONS.md](docs/LESSONS.md)

---

## 常用命令速查

```bash
# 1. 启动/重启常驻前端工作台（本机 http://127.0.0.1:8765 + 局域网同步访问）
bash scripts/studio_daemon.sh start
bash scripts/studio_daemon.sh status

# 2. 查看内置双品类与博主风格模板
PYTHONPATH=. .venv/bin/python -m vlogcraft template list

# 3. 导入素材并生成全量转写 + 联系表
PYTHONPATH=. .venv/bin/python -m vlogcraft collect materials <素材目录> --batch <批次名>
PYTHONPATH=. .venv/bin/python -m vlogcraft edit index --batch <批次名>

# 4. 基于分镜脚本规划与渲染（--preview 快速审稿 / 默认 1080p 终版）
PYTHONPATH=. .venv/bin/python -m vlogcraft edit plan --template koubo-review-v4 --script <script.json> --project <项目名>
PYTHONPATH=. .venv/bin/python -m vlogcraft edit render output/<项目名>/timeline.json --preview

# 5. 一键运行 8 项硬指标自动化质检门禁（分辨率/音画同步/TruePeak/字幕<=12字/FX覆盖率/防过曝）
PYTHONPATH=. .venv/bin/python -m vlogcraft qa <项目名>

# 6. 导出 macOS 沙盒内联素材剪映专业版草稿
PYTHONPATH=. .venv/bin/python -m vlogcraft edit export-jianying output/<项目名>/timeline.json --project <草稿名>

# 7. 安全清理已定稿历史项目的中间无损渲染缓存（100% 保护成片、封面、脚本与资产库样片）
PYTHONPATH=. .venv/bin/python -m vlogcraft clean --dry-run
PYTHONPATH=. .venv/bin/python -m vlogcraft clean --keep-recent 2
```
