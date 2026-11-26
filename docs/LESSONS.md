# 踩坑与纠错记录 (LESSONS)

### 2026-11-20 记录型 Vlog 绝不能跳过内容理解直接机械抽帧
- **现象 / 踩的坑**：首次处理 47.6 分钟的日常实拍 Vlog 素材时，仅用声学静音检测切分并机械抽取 28 段 2~4 秒碎片，强行压缩成 1 分多钟成片，导致核心主题与完整对话全部丢失，且混入了地库走动、多余产品特写等杂乱画面。
- **真正原因**：跳过了「全量语音转写（ASR）+ 画面接触表理解 → 提炼主题与叙事脚本 → 按脚本套用风格」的内容驱动流程，把记录型叙事 Vlog 当成了纯 BGM 短平快混剪。
- **正确做法 / 避坑规则**：处理任何带同期声/叙事性的 Vlog 素材，必须先运行 `vlogcraft edit index` 生成全量带时间戳逐字稿 + 画面接触表，先看懂内容、剔除杂乱画面、提炼故事主题与完整分镜脚本，再由 `script_planner` 按目标博主风格（紧凑 vs 从容）落地时间线与渲染。

### 2026-11-20 iPhone HLG HDR 调色切忌使用 `tonemap=mobius` 叠加提亮
- **现象 / 踩的坑**：将 HDR→SDR 色调映射从 `hable` 改为 `mobius:desat=0.2` 并叠加 `brightness=0.03:gamma=1.04` 后，样片抽帧出现严重高光过曝（手机屏幕、白墙、人脸高光全部泛白）。
- **真正原因**：iPhone HLG (`arib-std-b67`) 经 `zscale=t=linear:npl=100` 转换后高光动态范围大，`mobius` 曲线在未降增益的情况下叠加提亮会直接裁切亮部细节。
- **正确做法 / 避坑规则**：iPhone HLG 素材固定使用 `tonemap=hable:desat=0` 保护高光，再叠加温和的暖色调色（`eq=contrast=1.05:brightness=0.0:saturation=1.12:gamma=1.02,colorbalance=rm=0.025:gm=0.01:bm=-0.02`），且每次改调色参数后必须抽帧目视验收。

### 2026-11-24 禁用带 AI 分离残影的 BGM，改用镜头级平滑包络替代底噪敏感型 sidechaincompress
- **现象 / 踩的坑**：使用 `demucs` 从带说话的对标视频中剥离伴奏作为 BGM，并在营业厅/商场等较高环境底噪对话中叠加 `sidechaincompress` + `acompressor` 后，成片听感出现明显的“BGM 与背景杂音粘连、停顿处抽吸起伏、人声不够立体”。
- **真正原因**：① `demucs` 会把原视频里的环境声、混响和分离相位水声全部留在伴奏轨中；② `sidechaincompress`（`-28dB` 阈值 + `280ms` 释放）会被商场 `-25dB` 底噪频繁误触发；③ `acompressor` 会反向抬高人声间隙的商场底噪，且 BGM 未在 `300Hz–3kHz` 人声核心频段做衰减让位。
- **正确做法 / 避坑规则**：优先使用原始干净纯音乐母带（或从原生曲目无演唱段落按节拍无缝循环提取）；混音统一采用 `_merge_voice_intervals` + `_build_bgm_envelope_expr` 镜头级平滑音量包络（静音加速空镜 `-9.5dB`、说话段压低至 `-23dB`）+ BGM 人声区 EQ 让位，并避免对嘈杂环境同期声使用高增益压缩器。

### 2026-11-24 弃用 Whisper Small 段级线性均摊字幕，改用 FunASR 毫秒级字时间戳与渲染真实偏移
- **现象 / 踩的坑**：使用 `whisper-cli` + `ggml-small.bin` 对带车内胎噪、铁板滋滋声或南方口音的口播进行识别时，频繁出现近音错别字（如「馡季铁板烧」→「最佳飞机铁板手」「菜品清单」→「菜屁清单」）；同时段级粗时间戳叠加按字数线性均摊时长，导致 3 秒的句子挂屏 6 秒，且未对齐 `xfade` 真实耗时造成字幕滞后/提前弹出。
- **真正原因**：① `ggml-small.bin` 中文口语与专名识别能力有限；② Whisper 段级时间包含句首/句尾静音与句间停顿；③ 未直接复用 `render_timeline` 返回的实际 `clip_starts` / `clip_durs`。
- **正确做法 / 避坑规则**：正式成片字幕统一采用 `funasr_engine.py`（`paraformer-zh` + `ct-punc`，短口播切片开启 `loudnorm` 并关闭 VAD 防止弱声字头被吞）获取逐字毫秒级起止点，结合 `render_timeline` 导出的 `clip_starts` / `clip_durs` 做零漂移对齐，并在烧录前抽听原声核对关键专名与断句。

### 2026-11-24 封面避免“堆砌花哨”与“平庸自嗨”，必须「强钩子文案 × 高级克制排版 × 双安全区」
- **现象 / 踩的坑**：初版封面用红橙胶囊+Emoji+粗黑描边显得网感杂乱，且混入带马赛克废帧；第二版去花哨后文案变成“厦门老板的日常”等陈述句，缺少点击诱因；且初版未显式标出平台裁剪/底部播放量遮挡安全区。
- **真正原因**：封面同时承担“信息流 1.7 秒钩子”和“账号高级审美名片”双重职责——视觉必须极简克制、画面选零马赛克高清场景，而文案必须用大白话反差/悬念/数字对比制造好奇失衡。
- **正确做法 / 避坑规则**：采用「双场景对切/留白排版 + 片内 100% 真实大白话反差钩子（如 `开小米Ultra请客，居然只花68块吃面线？`）」，全部文字和核心视觉落在 `1:1` 核心安全区（`1080×1440` 画布下 `x: 76–1004, y: 180–1260`），并同步渲染 `_safezone.png` 与 3 列手机小图模拟实测。

### 2026-11-25 封装后端 API 前必须核对签名并覆盖真实端到端任务测试
- **现象 / 踩的坑**：UI 服务层 `studio_service.py` 与 `server.py` 多处调用 `get_template(..., templates_dir=...)`，但 `vlogcraft/templates/manager.py` 中实际参数名为 `base_dir`，导致工作台在步骤 03 点「生成视频」时在 15% 处直接报错失败；且 `get_workspace_overview` 中的 `except Exception` 静默吞掉了该参数错误，前期单测又仅测了状态 CRUD 与 HTTP 路由，未实际跑通 `run_render_base_task`。
- **真正原因**：① 跨模块调用未核对目标函数真实参数名；② `try/except Exception` 兜底掩盖了配置读取异常；③ 缺少包含真实 `ffmpeg` 渲染的端到端异步任务单测。
- **正确做法 / 避坑规则**：调用内部模块函数前用 `inspect.signature` 核对参数签名；避免大范围无日志 `except Exception` 吞错；对核心渲染/导出的后端任务函数（如 `run_render_base_task`、`run_sample_chapter_task`）必须编写沙箱端到端实跑测试验证。

### 2026-11-25 FFmpeg xfade 拼接严禁使用 `settb=AVTB` 与容器时长计算 `offset`
- **现象 / 踩的坑**：前端 49 镜混剪（含 `1.13s` `cut` 快切与 `fadewhite` 转场）预期总长 `295.0s`，渲染后的 `*_base.mp4` 视频流被截断缩水成 `118.7s`，而音轨仍沿原节奏走完，导致后半段出现「画面早已跳到结尾总结，声音还在放前面对话」的严重音画错位。
- **真正原因**：① 单个片段 AAC 编码帧对齐导致**音频流/容器时长（`1.130s`）比视频流真实时长（`1.100s`）长 ~30ms**；② `_stitch_group_xfade` 用容器 `format.duration` 计算 `offset`，且同组含转场时给 `cut` 强加 `0.06s` 微淡化，使 `offset = 1.070s` 落在 `1.100s` 视频末帧之后；③ 叠加 `settb=AVTB`，FFmpeg `xfade` 直接错过转场点丢弃整段视频，而 `acrossfade` 音频未丢。
- **正确做法 / 避坑规则**：`probe_file` 显式返回 `video_duration` / `audio_duration`；`_stitch_group_xfade` 内使用 `fps={fps_int},settb=1/{fps_int},trim=duration={d_i},setpts=PTS-STARTPTS` 与音频 `atrim/asetpts` 严格锁齐同一帧边界时长，`safe_d` 按帧对齐且严格小于相邻段时长；`render_timeline` 末尾强制校验 `abs(video_duration - audio_duration) <= 1.0` 且 `video_duration >= expected_total * 0.88`。
