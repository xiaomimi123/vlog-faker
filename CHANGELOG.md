# 更新日志 (CHANGELOG)

## 2026-12-08

### 前端工作台 V2：进度可视化与片段级审片闭环
- **极简两栏暖白编辑室重构**（左侧纯任务列表 + 顶部 4 步胶囊切换 `1. 素材` → `2. 方案` → `3. 效果与出片` → `4. 审片` + 右上角「刷新」与「交付导出」弹窗），去掉冗余导航与手动保存按钮，选好效果/改完方案自动静默保存，点已出片任务默认直达 Frame.io 式全屏审片台（[index.html](vlogcraft/ui/static/index.html)、[styles.css](vlogcraft/ui/static/styles.css)、[icons.js](vlogcraft/ui/static/icons.js)、[api.js](vlogcraft/ui/static/api.js)、[app.js](vlogcraft/ui/static/app.js)）。
- **新增空任务创建与视频流式上传/管理**（[studio_service.py](vlogcraft/ui/studio_service.py)、[server.py](vlogcraft/ui/server.py)）：支持无素材目录直接建任务、`POST /api/projects/<id>/upload-materials` 分块流式直传本地视频、工作区文件夹硬链接追加及单条移除，并补齐任务进度看板元数据。
- **升级动效与调色画廊**：补齐 `c5_clean_beauty` 车内/室内去黄美颜调色档，新增 `GET /api/motion-presets` 暴露 `V1/P1/P2/P3/P4` 套件并自动挂载 `motion_lab` 实拍四风格对比样片；在前端与 [overlay_composer.py](vlogcraft/edit/render/overlay_composer.py) 彻底默认关闭已废弃的右上角倍速胶囊。
- **一体化出片与片段级审片台**：新增 `POST /api/projects/<id>/produce` 一键串联「底片 → FunASR 字幕 → 透明动效合片 → 归档 `v1/v2` 版本」；新增 `GET /api/projects/<id>/timeline-map` 与 `/api/projects/<id>/reviews*`，实现成片播放器与精确镜头时间轴色块条联动、按 `N` 键自动锁点截帧记意见、点击意见跳播复核及一键复制/导出结构化 Markdown 审稿修改单交给 AI 导演返工。
- **验收与文档**：扩展 [test_ui_workbench.py](tests/test_ui_workbench.py) 新增 V2 端到端测试（全套 `21/21` 通过），并通过 Puppeteer 真实浏览器 6 步交互与零报错核验；同步更新 [README.md](README.md) 及设计/实施文档（[docs/specs/2026-12-08-workbench-v2-design.md](docs/specs/2026-12-08-workbench-v2-design.md)、[docs/plans/2026-12-08-workbench-v2.md](docs/plans/2026-12-08-workbench-v2.md)）。

## 2026-12-02

### 规范同步与隐私防护
- **加固 `.gitignore` 防误推规则**：新增 `*素材/` 与 `*.docx` 过滤规则，彻底屏蔽不含 `vlog` 字样的个人实拍素材目录（如 `12月1号素材/`）及 Word 台账文档。
- **同步项目工作流规范**（[AGENTS.md](AGENTS.md)、[SKILL.md](.agents/skills/vlog-daily-production/SKILL.md)、[LESSONS.md](docs/LESSONS.md)）：明确彻底停用右上角 `N× ⏩` 倍速胶囊以避免与播放器 UI 冲突，并严禁豁免原片文件末尾（`EOF`）切口语义完整性检查。

## 2026-11-26

### 修复与优化
- **修复前端台账解析 3 处结构性缺陷**（[studio_service.py](vlogcraft/ui/studio_service.py)、[test_ui_workbench.py](tests/test_ui_workbench.py)）：
  - 修复 `_parse_trim_from_advice` 误把 `保留 0–22s` 等明确起止区间当成目标时长范围均摊切割的问题，并收紧 `_snap_trim_to_speech_bounds` 边界重叠容差，确保 `IMG_0113` 完整保留 `0.0 -> 22.08s` 核心复盘结论。
  - 在 `_parse_storyline_ledger_md` 新增「二选一」互斥备选自动去重逻辑：检测到 `与 0116 二选一` 等标记时自动将次选版置为 `optional`（`keep=False`），彻底消除双结尾口播连播扎堆。
  - 在 `_build_beats_from_storyline` 识别「留少许现场鼓声 / 非洲鼓点 / 欢呼声 / 保留原声」等提示，为高光表演空镜保留真实原声（`keep_audio=True`）并默认按 `1.0x` 原速播放不强制静音加速。

## 2026-11-25

### 新增与优化
- **正式落地「暖白编辑室」VlogCraft Studio 七阶段前端工作台（方案 A：零构建原生前后端）**：
  - 新增 [studio_service.py](vlogcraft/ui/studio_service.py) 与升级 [server.py](vlogcraft/ui/server.py)（`ThreadingHTTPServer`、HTTP `Range 206` 音视频流、路径穿越防护、后台异步任务队列与实时日志）。
  - 重构 [vlogcraft/ui/static/](vlogcraft/ui/static/)（`index.html`、`styles.css`、`icons.js`、`api.js`、`app.js`）：采用左侧 `240px` 纵向流水线导航与全站零 Emoji 单色 SVG 图标体系，完整打通「01 素材导入与三帧建档 -> 02 全篇故事梗概与单章试剪 -> 03 纯伴奏 BGM 与镜头级包络混音 -> 04 100px 坐标网格拖拽拉框打码 -> 05 C4 底片渲染与 V1/S4 动效开关 -> 06 FunASR 字幕精校（`≤12` 字校验）与合片 -> 07 D1 双安全区 `1080×1440` 封面导出、剪映草稿导出与三维量化验收」。
  - 新增 [test_ui_workbench.py](tests/test_ui_workbench.py) 覆盖沙箱化工作台生命周期、HTTP 端到端接口、安全防护、真实项目只读加载及静态资源零 Emoji / 零外链校验，并更新 [README.md](README.md)。
  - 优化左侧「当前制作项目」列表分组与素材绑定提示：默认仅展示整集完整项目（并标明绑定的整批素材目录与总条数），将历史分段试剪与早期实验目录归入 `archived_projects`（按需勾选展开）。
  - 修复新批次导入建档后阶段 02 仅生成 12 镜占位大纲的问题：新增基于全量拍摄时间线自动分幕聚类、同源 ASR 缓存复用、超短废帧剔除与完整全篇故事梗概自动生成（`generate_story_outline_for_project`），并在阶段 02 增加「智能生成梗概与分幕」与「补跑 FunASR 并生成大纲」入口。
  - 升级阶段 02 为**多剧本/故事线工作台**：支持自动发现并解析源目录 `故事线*.md` 台账（或按跨日拍摄自动拆分为多条故事线），完整呈现「故事线 A / B 切换栏 + 时间线分幕故事卡片 + 全量素材画面与剪辑建议明细表 + 剪辑与隐私要点」，并支持一键将任意故事线拆建为独立项目。
  - 精简前端操作动线为 **5 步极简流程**（`01 导入素材` → `02 故事与剧本` → `03 生成视频与包装` → `04 字幕与合片` → `05 封面与交付`）：砍掉重度专业页面「03 混音包络波形」与「04 100px 坐标拉框分镜」，将配乐收敛为单行 BGM 下拉选择，自动由引擎套用平滑混音与安全区护栏。
  - 修复 02→03 跳转时沿用旧项目包装标题及缺少「根据剧本生成视频」主操作动线的问题：静态文件增加 `Cache-Control: no-store`，切换/生成剧本同步刷新 `visual.intro_title` 与 `cover.headline`，按台账剪辑建议自动裁剪镜头时长，并在步骤 03 置顶「根据当前剧本生成视频」主卡与底片播放器。
  - 修复工作台调用 `get_template()` 时误传不存在的关键字参数 `templates_dir` 导致步骤 03 生成底片视频、02 单章试剪、05 质检与剪映导出失败的问题（统一更正为 `base_dir`，并加固相对 `material_dir` 解析与补充端到端 `ffmpeg` 底片渲染单测）。
  - **根治底片音画错位与丢画面 Bug（Phase 1）**：扩展 [probe.py](vlogcraft/collect/probe.py) 返回分流时长 `video_duration`/`audio_duration`；重写 [ffmpeg_renderer.py](vlogcraft/edit/render/ffmpeg_renderer.py) `_stitch_group_xfade`，移除 `settb=AVTB`，改为按帧率锁齐音视频同帧边界时长（`fps/settb=1/{fps}/trim/atrim`）与帧对齐 `offset`，并在分组拼接及成片出口增设音画时长差与缩水强校验护栏；同时清空工作台底片阶段丑陋的默认黄色 ASS 章节裸字。
  - **接入 Antigravity 旗舰成片管线（Phase 2）**：在 [studio_service.py](vlogcraft/ui/studio_service.py) 新增 ASR 语音边界智能吸附（`_snap_trim_to_speech_bounds`）、倒拍关键字识别与 FunASR 口癖废词清理；新增通用 Chrome/Puppeteer V1/S4 透明 ProRes 4444 动效贴片生成器 [render_overlays.mjs](vlogcraft/edit/render/render_overlays.mjs) 与合成器 [overlay_composer.py](vlogcraft/edit/render/overlay_composer.py)，打通步骤 04「透明开场卡 + 打卡条 + 倍速胶囊 + 道具标签 + 手写吐槽贴纸 + 顶部进度条 + 轻音效 + S4 字幕」双 Pass 精品合片。

## 2026-11-24

### 新增与优化
- **全篇终版 V2 精修交付（`S4` 圆体吐槽花字 + `C4` 鲜活调色 + `V1` 实用特效 + `D1` 强钩子封面 + FunASR 中文专用引擎全量重识别）**：
  - `vlogcraft/edit/render/ffmpeg_renderer.py` 新增 `COLOR_PROFILES["c4_vivid"]` 鲜活通透调色档与 `generate_ass_subtitles(..., style_preset="s4_variety")` 综艺圆体（`Yuanti SC` + `#3B2314` 描边 + `MarginV=440`），并在 `tests/test_vlogcraft.py` 增补单测（10/10 通过）。
  - 使用 `.venv_asr` 中部署的中文专用语音引擎 **FunASR SeACo-Paraformer-Large + FSMN-VAD + CT-Punc** 对 32 段口播全量重识别并逐句精校 `FUNASR_CORRECTIONS` 词表（补齐此前 Whisper 整段漏识的 `IMG_0050` 大肠吐槽、`00后`、萝卜干细节与毫秒级人声边界）。
  - 产出精修总片 `full_vlog_v2_final.mp4`（`395.70s`、`451.5MB`、`141` 条 `≤12` 字字幕、`-16.6 LUFS`）、`D1` 定稿封面 `cover_ep01_D1_final.png`（附 `_safezone.png`）、配套剪映草稿 `2026-11-24_全篇终版V2_S4C4V1_FunASR精校`，并将上述选定标准同步固化至 `AGENTS.md`、`.agents/skills/vlog-daily-production/` 与 `docs/LESSONS.md`。
- **接入 FunASR 毫秒级字时间戳字幕引擎、多档预设调色与《阮总 Vlog · 馡季铁板烧》定稿交付**：
  - 新增 [funasr_engine.py](vlogcraft/edit/analyze/funasr_engine.py)（基于独立 Python 3.11 `.venv_asr` 环境中的阿里 `paraformer-zh` + `ct-punc`），实现一次加载模型批量转写与逐字毫秒级起止时间戳切分（`split_timestamped_text`，严格 `≤12` 字、绝不把句间静音均摊进字幕），显著降低错别字与时间滞留。
  - `ffmpeg_renderer.py` 新增 `COLOR_PROFILES` 多档调色预设（`vlog_warm`、`black_gold`、`fuji_film`、`appetite_pop`），并补充对应单元测试（10/10 通过）。
  - 完成 `11月24阮总vlog素材` 四维（调色/字幕/特效/封面）小样对比评测（`output/2026-11-24_ruanzong_vlog/lab_compare/`），并按选定组合「**调色 D（食欲鲜亮通透风）+ 字幕 S3（高级磨砂黑胶囊底 + 香槟金高亮）+ 特效 E2（电影氛围全套包装）+ 封面 C2（三格强钩子拼图）**」渲染输出最终定稿 `ruanzong_final.mp4`（116.50s）、封面 `ruanzong_cover_C2.jpg` 与剪映草稿 `2026-11-24_阮总Vlog_馡季铁板烧定稿版`。
  - 涉及文件：`vlogcraft/edit/analyze/funasr_engine.py`、`vlogcraft/edit/render/ffmpeg_renderer.py`、`tests/test_vlogcraft.py`、`output/2026-11-24_ruanzong_vlog/`、`docs/LESSONS.md`
- **沉淀已认可的全篇日常 Vlog 剪辑框架为项目规则与生产技能（`/learn`）**：
  - 将 `11月20号vlog素材` 全篇实践并获确认通过的工作流、审美标准与技术避坑固化为两层定制配置，供后续新批次素材（如 `11月23号vlog素材/`、`11月24阮总vlog素材/`）直接复用：
    - 工作区常驻规则：[AGENTS.md](AGENTS.md)（7 条硬规范：先盘素材定故事、转场空镜倍速静音串联、100px 网格坐标打码与倒拍矫正、HLG `hable` 调色与透明 ProRes 贴片、干净纯伴奏与镜头级平滑混音、中性 Whisper 提示词与 `≤12` 字抖音安全区字幕、剪映草稿及三维度多模态自检）。
    - 工作区生产技能：[SKILL.md](.agents/skills/vlog-daily-production/SKILL.md) 与 [technical-spec.md](.agents/skills/vlog-daily-production/references/technical-spec.md)（7 阶段标准 SOP、脚本模板、混音与字幕参数速查）。
  - 根目录旧版 `SKILL.md` 保持原样未动。
- **全篇五段无缝串联总版（`full_vlog_final.mp4`，`395.70s` / `77` 镜）与引擎层级归约加固**：
  - `vlogcraft/edit/render/ffmpeg_renderer.py` 将多段分块拼接升级为 `while len(cur_items) > 1` 层级归约并同步追踪每镜精确起始时间 `clip_starts` / `clip_durs`，彻底消除长片多转场累计帧率/AAC 舍入导致片尾字幕漂移。
  - 将已逐段定稿的第一段（开小米 Ultra 出发）+ 第二段（5 分钟办 eSIM）+ 第三段精简版（到公司打卡上商务车，不含砸手机闲聊）+ 第四段（老厦门四物番鸭面线）+ 第五段（买单返程与电梯爆笑收官）整合为完整 `EP.01` 成片，配 436.9s 无演唱电音伴奏 `library/bgm/tianzhen_dj_inst_440s.wav`、全套隐私马赛克与 180° 校正、138 条 `≤12` 字精校字幕及剪映草稿 `2026-11-24_全篇终版_小周的Vlog日常EP01`。
- **第三、四、五段无缝合并精剪版（过滤车内砸手机闲聊，强化上车→下车空间呼应）**：
  - 按标注反馈彻底剔除第三段车内“淘宝杀熟”“600播放砸手机”“车载香薰”片段（`IMG_0034`–`0036`），仅保留第三段前半程（公司打卡→电梯约饭宣布开拍→下地库上黑色商务 MPV `IMG_0033`→车窗赶路 `IMG_0037`），直接衔接第四段推门下同款黑色商务车抵店（`IMG_0038`）及第五段买单返程爆笑收官。
  - 产出 320s 无缝伴奏 `library/bgm/tianzhen_dj_inst_320s.wav`、合并成片 `output/2026-11-24_stage345_merged/stage345_final.mp4` 及剪映草稿 `2026-11-24_第三四五段合并_打卡干饭收官精剪版`。
- **第一阶段「10:21 开小米 Ultra 出发」独立精剪版成片**：
  - 保留 `IMG_0006` 电梯下行、`IMG_0007` 地库、`IMG_0009` 上车点火（`2.5x`）、`IMG_0010` 城市路面（`3.0x`）、`IMG_0012` 跨海大桥（`4.0x`）、`IMG_0013` 高架（`3.5x`）与 `IMG_0014` 林荫道（`3.0x`）等全部过场空镜，穿插 `IMG_0008`（`10:21` 开场并采用 4 时段动态追踪马赛克严密遮盖两车车牌）与 `IMG_0011`（本人介绍车载有声书日常）两段原声。
  - 产出 `output/2026-11-24_stage1_departure/stage1_final.mp4` 及剪映草稿 `2026-11-24_第一阶段_开小米Ultra出发精剪版`。
- **第三、四、五段独立精剪版成片与 203.6s 节拍对齐长版纯伴奏**：
  - 生成 203.6s 无缝循环电音纯伴奏 `library/bgm/tianzhen_dj_inst_200s.wav`，沿用第二阶段全部标准（结构性过场空镜 `1.5x–3.0x` 静音快放与镜头级平滑包络、中频人声让位 EQ、玻璃墙公司名牌/手机淘宝账号/收银台二维码局部马赛克、剔除敏感金额与杂口语、`≤12` 字抖音安全区精校字幕与定制透明片头片尾）。
  - 产出三段成片 `stage3_final.mp4`、`stage4_final.mp4`、`stage5_final.mp4` 及三份对应剪映专业版草稿。
  - 涉及文件：`output/2026-11-24_stages_345/`、`library/bgm/tianzhen_dj_inst_200s.wav`
- **混音架构升级与第二阶段 BGM 替换（彻底消除抽吸与杂音粘连）**：
  - 将第二阶段配乐替换为 `bgm/天真的橡皮dj.mp3` 尾段（`263.69s` 起 16 小节节拍对齐零人声循环母带 `library/bgm/tianzhen_dj_inst.wav`），摆脱此前 AI 人声剥离版 BGM 自带环境杂音残影的问题。
  - `ffmpeg_renderer.py` 新增 `_merge_voice_intervals` 与 `_build_bgm_envelope_expr`，用「镜头级 `0.45s` 平滑音量包络（静音空镜 `-9.5 dB` / 说话段 `-23.0 dB`）+ BGM 中频人声区让位 EQ（`1200Hz -4.5dB`）+ 去掉拉高商场底噪的语音压缩器」替代短释放 `sidechaincompress`，显著拉开人声与伴奏层次。
  - 涉及文件：`vlogcraft/edit/render/ffmpeg_renderer.py`、`tests/test_vlogcraft.py`、`output/2026-11-24_esim_story/build_esim_story.py`、`docs/LESSONS.md`
- **局部隐私像素马赛克（`mosaic`）、180° 倒拍自动校正（`rotate_180`）与 `4.0x` 倍速/单镜头静音 BGM 自动抬升**：
  - `script_planner.py` 与 `timeline.schema.json` 新增 `rotate_180`、`mosaic`（支持 `{x, y, w, h, block_size, start_s, end_s}` 坐标与时间窗）与 `keep_audio` 字段透传；放宽 `speed` 上限至 `4.0x` 并修正 `cut` 转场 `duration_ms = 0`。
  - `ffmpeg_renderer.py` 新增 `_build_atempo_chain` 链式音频变速（突破 FFmpeg `atempo <= 2.0` 限制）、`_build_mosaic_fc` 分辨率自适应马赛克滤镜链、单镜头静音注入 `anullsrc` 以触发 `sidechaincompress` 在加速空镜段自动抬升 BGM，并修复全静音时间线走 `loudnorm` 引发 `NaN/+-Inf` 崩溃的边界问题。
  - `jianying_exporter.py` 同步修正变速片段的 `source_timerange` 时长与静音片段 `volume=0.0`。
- **第二阶段「移动营业厅 5 分钟换 eSIM」精剪独立版**：
  - 保留进电梯、走商场、扫码录单、电子签字、激活等待、出厅回望招牌与返程走廊等时空连贯空镜并做 `1.8x~3.0x` 静音快放；对员工工牌、身份证、手机条码、签字手写姓名及 `+86` 副号（按显现时间窗）全部精确打码；倒拍画面 `IMG_0023`/`0024` 自动 `180°` 翻转正立。
  - 涉及文件：`vlogcraft/schemas/timeline.schema.json`、`vlogcraft/edit/plan/script_planner.py`、`vlogcraft/edit/render/ffmpeg_renderer.py`、`vlogcraft/edit/export/jianying_exporter.py`、`tests/test_vlogcraft.py`、`output/2026-11-24_esim_story/`

## 2026-11-22

### 新增与优化
- **变速不变调（`speed`）与字幕时间轴自动同步**：
  - `script_planner.py` 与 `ffmpeg_renderer.py` 正式打通 `speed` 参数（`setpts=PTS/speed` + `atempo=speed` 变速不变调），支持对啰嗦铺垫镜头做 `1.2x~1.25x` 轻快提速，并按 `1/speed` 同步缩放字幕时间戳。
  - 涉及文件：`vlogcraft/edit/plan/script_planner.py`、`vlogcraft/edit/render/ffmpeg_renderer.py`
- **基于高光评分的长镜头智能分剪（`highlight_scorer.py`）**：
  - 借鉴 `VideoHighlighter` / `cutclaw` 多因子镜头评分，新增连续帧抽样分析（曝光、色彩饱和度、稳定度），将长对话拆分为 3~6s 高光短镜头接力，剔除抖动废帧并保持人声连贯。
  - 涉及文件：`vlogcraft/edit/analyze/highlight_scorer.py`

## 2026-11-21

### 新增与优化
- **原生竖屏透明片头/片尾动效组件（`motion_html.mjs`）**：脱离横屏科技风模板，基于本机 Chrome 无头渲染 `1080×1920` 透明悬浮片头（`小周的Vlog日常`）与透明片尾（`今日记录完成 · 下期见`），不遮挡底层实拍画面。
- **抖音安全区实时字幕 & 《老马不老》BGM 动态闪避**：
  - 采用 `whisper-cli --max-len 14 --split-on-word` 生成短语级实时跟随字幕，经专有词表纠错后上移至抖音安全区（`MarginV=440px`），彻底避开左下角文案遮挡。
  - 使用 `demucs` 从《老马不老》原片分离并归一化 `-14.8 LUFS` 纯伴奏 BGM，在 `ffmpeg_renderer.py` 接入 `sidechaincompress` 动态人声压低与 `amix=normalize=0`（空镜/片头响亮、说话自动让路）。
  - 涉及文件：`vlogcraft/edit/render/motion_html.mjs`、`vlogcraft/edit/render/ffmpeg_renderer.py`、`library/bgm/laoma_bgm_clean.wav`

## 2026-11-20

### 新增与优化
- **集成 `overlay-studio` 透明动效层与双主题全流程精剪**：
  - 引入 `refs/overlay-studio`（Vite + React + Chromium 透明帧渲染与内置可商用 SFX 音效库），支持导出带 Alpha 通道的 ProRes 4444 MOV 动效层（顶栏 `chapter-bar` 章节导航、开场 `blur-text` 主题大标、`checklist` 流程卡、`stat-proof` 数字实证卡、`pin-board` 要点卡与单行纠错高亮 `caption-track`）无损叠合到底片。
  - 新增 98 BPM 轻快暖调日常 Vlog BGM（参考老马不老风格压低 `-20.5dB` 托底），并确立“先产出故事大纲 + 20 秒样片验收，通过后再全量出片”的标准工作流。
- **画质调色、音频降噪、平滑转场与全套标题/字幕精修升级**：
  - **暖通透调色**：`ffmpeg_renderer.py` 保持 `tonemap=hable` 保护 iPhone HLG 高光不炸，叠加柔和暖色调色（`eq=contrast=1.05:saturation=1.12:gamma=1.02` + `colorbalance`），肤色与美食更通透自然。
  - **背景音降噪**：新增 `highpass=85Hz + lowpass=11kHz + afftdn` FFT 自适应降噪与轻度人声压缩，再统一 `-14.5 LUFS` 响度，显著抑制车内胎噪、空调风声与环境底噪。
  - **真正平滑转场**：实现两级分块 `xfade`（视频交叉叠化/白闪）+ `acrossfade`（音频交叉淡化）拼接，并精确计算重叠偏移同步校正字幕时间轴，避免字幕漂移。
  - **标题、章节与对话字幕**：`script_planner.py` 自动从 `content_index.json` 映射清洗后的对话字幕、开场大标题与章节标题卡，采用 `Hiragino Sans GB` 冬青黑体渲染，并同步导出到剪映草稿文本轨。
  - 涉及文件：`vlogcraft/edit/render/ffmpeg_renderer.py`、`vlogcraft/edit/plan/script_planner.py`、`vlogcraft/edit/export/jianying_exporter.py`、`docs/LESSONS.md`
- **内容驱动叙事剪辑流水线（全量转写 + 画面接触表 + 脚本编排）**：
  - 新增 `vlogcraft/edit/analyze/content_indexer.py` 与 CLI `vlogcraft edit index`，支持通过本机 `whisper-cli`（Metal 加速）批量生成带句级时间戳的中文逐字稿（`transcripts.md` / `content_index.json`）及 HDR 映射后的 6×3 画面接触表。
  - 新增 `vlogcraft/edit/plan/script_planner.py` 与 CLI `vlogcraft edit plan --script <story_script.json>`，以完整故事主题与对话为骨架，按不同博主风格模板（紧凑 vs 从容）差异化裁剪留白、运镜和转场，避免机械压缩丢掉核心内容。
  - 沉淀 `docs/LESSONS.md` 记录“记录型 Vlog 必须先理解文案与画面再编排”的核心避坑准则，并新增对应单元测试（6/6 通过）。
  - 涉及文件：`vlogcraft/edit/analyze/content_indexer.py`、`vlogcraft/edit/plan/script_planner.py`、`vlogcraft/cli.py`、`tests/test_vlogcraft.py`、`docs/LESSONS.md`
- **记录型日常 Vlog 编排模式（`--mode chronological`）**：按拍摄先后顺序串联全天素材，优先沿人声停顿切分完整对话，并根据博主风格模板（如徐思盈 vs 老马不老）差异化控制节奏与随机成片时长。
  - 涉及文件：`vlogcraft/edit/plan/planner.py`、`vlogcraft/cli.py`
- **人声频段静音停顿并发分析**：`analyze_materials` 改用 250Hz–3400Hz 带通人声检测 + 多线程并发，快速切分不截断说话的自然候选段。
  - 涉及文件：`vlogcraft/edit/analyze/material_analyzer.py`
- **HDR→SDR 自动色调映射与同期声保留**：`probe_file` 新增旋转方向、色彩传输（HLG/PQ）与音轨探测；`ffmpeg_renderer` 自动为 iPhone 10-bit HLG HDR 素材执行 `zscale + tonemap` 避免发灰过曝，支持保留原片同期声（切点 40ms 微淡入淡出防爆音 + `-14 LUFS` 响度规范化），并支持 `pan-left`/`pan-right` 运镜与 4 线程并行切片渲染。
  - 涉及文件：`vlogcraft/collect/probe.py`、`vlogcraft/edit/render/ffmpeg_renderer.py`
- **剪映草稿导出修复**：通过 `probe_file` 写入源视频真实总时长与旋转后的竖屏显示宽高，避免多段复用同一素材时草稿时长不足。
  - 涉及文件：`vlogcraft/edit/export/jianying_exporter.py`
- **单元测试补充**：新增记录型编排顺序校验与剪映草稿真实时长测试（5/5 通过）。
  - 涉及文件：`tests/test_vlogcraft.py`
