---
name: vlogcraft
description: Vlog 风格复刻与自动化剪辑引擎。支持对标博主风格拆解、模板固化、用户实拍/口播素材编排、FFmpeg 滤镜链高清渲染（推拉运镜、调色、开场打字标题卡、语音自动字幕）、剪映草稿一键导出以及 Web 可视化操作界面。
---

# VlogCraft · Vlog 风格复刻与自动化剪辑 Skill

本 Skill 为用户提供一站式的日常 Vlog 风格复刻与自动化剪辑能力。
核心定位：**把对标博主的剪辑风格拆成可量化的参数并固化成模板；用户提供实拍素材后，一键自动编排并渲染出同款风格的高清成片，或导出剪映草稿供精修。**

---

## 核心能力与工作流

```
① 风格拆解 (Replicate) ──► ② 模板库 (Templates) ──► ③ 自动编排 (Plan) ──► ④ 视频渲染 (Render) / 剪映导出 (Export)
                                                                 ▲
                                                                 │
                                                       用户实拍与口播素材 (Materials)
```

1. **对标风格复刻**：分析对标博主（如徐思盈、老马不老等）的多条代表作，提取镜头时长分布（P10/P50/P90）、Hook/Body/Outro 节奏划分、运镜与转场比例，固化为 `style.json`。
2. **素材智能切片**：自动对实拍素材做切镜与候选片段提取，支持口播原声检测与语音停顿断句。
3. **视觉风格增强**：
   - **运镜**：平滑动态推镜头（Push-in 放大 6%）、拉镜头（Pull-out）；
   - **调色**：自动施加 Vlog 氛围感对比度与饱和度调色（`contrast=1.06:saturation=1.12`）；
   - **开场标题卡**：首段 3~5 秒自动烧录打字机动效大标题（Typewriter Title Card）；
   - **转场**：支持白闪（Fadewhite）、黑场（Fadeblack）、叠化与硬切。
4. **剪映草稿导出**：一键导出原生剪映专业版（JianYing Pro）工程草稿，保留所有镜头分段、音频轨与字幕，方便人工二次精修。
5. **Web 可视化操作界面**：启动本地 Web UI，在浏览器中拖拽、预览时间线分镜卡片、一键渲染并在线播放。

---

## 常用命令与交互指引

### 1. 启动 Web 可视化工作台（最推荐给最终客户）
```bash
python3 -m vlogcraft ui --port 8765
```
启动后在浏览器打开 `http://127.0.0.1:8765`，即可使用完整的图形化界面。

### 2. 查看当前可用模板
```bash
python3 -m vlogcraft template list
```
内置已入库模板：
- `xusiying-vlog`：紧凑、快节奏日常 Vlog（Hook P50 = 1.17s，Body P50 = 1.67s）
- `laoma-vlog`：从容、叙事稳健型 Vlog（Hook P50 = 1.27s，Body P50 = 2.40s）

### 3. 导入用户实拍素材
```bash
python3 -m vlogcraft collect materials <素材文件夹路径> --batch <批次名>
```

### 4. 自动编排与生成时间线
```bash
python3 -m vlogcraft edit plan --template <模板名> --batch <批次名> --duration <目标秒数>
```

### 5. 一键渲染输出 MP4 成片
```bash
python3 -m vlogcraft edit render output/<项目名>/timeline.json
```

### 6. 一键导出剪映草稿工程
```bash
python3 -m vlogcraft edit export-jianying output/<项目名>/timeline.json --project <草稿名>
```

### 7. 保真度闭环评估打分
```bash
python3 -m vlogcraft eval output/<项目名>/final.mp4 --template <模板名>
```
