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

### 2026-11-27 废弃右上角倍速胶囊并建立跨方案动效可视化选型机制
- **现象 / 踩的坑**：成片右上角叠加 `2.2× ⏩` 加速胶囊在播放器预览时与右上角音量条视觉冲突，且单一固定风格（手写荧光吐槽贴纸 + 圆角黑底打卡卡）难以满足不同题材 Vlog 的审美偏好。
- **真正原因**：未在动效叠加前先隔离实拍场景做多风格同框横向对比，且在播放器 UI 易遮挡的右上角放置非必要装饰角标。
- **正确做法 / 避坑规则**：① 彻底停用右上角 `N× ⏩` 加速胶囊；② 每次尝试新视觉动效体系前，先在 `motion_lab` 同一实拍场景下同步输出多风格（`P1` Python 手绘 / `P2` Motion 流体 / `P3` WebGL2 3D玻璃 / `P4` 光影纪实）四合一对比视频与展板供用户拍板；③ Headless Chrome 截取 WebGL2 透明层时必须配置 `{ alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true }` 并同步 `gl.flush()`，否则截屏画布会全透丢失内容。

### 2026-12-01 原素材文件末尾（EOF）切口必须核查句子语义完整性并实听确认
- **现象 / 踩的坑**：`12月1号` 成片 `08s–12s` 处（`IMG_0254.MOV` `2.93s–9.35s`）出现“别人面对你这副样子的时候是多么——”话未说完即被切掉，跳接下一镜头“豆浆也给她点”。
- **真正原因**：① 原片 `IMG_0254.MOV` 拍摄者在说话未完时提前按下停止键，本身是一条半截 NG 尾音；② 切口脚本在校验 `keep_audio: true` 片段边界时豁免了靠近文件末尾（`EOF`）的撞字告警，且初轮自检未全量逐段试听所有对话衔接点。
- **正确做法 / 避坑规则**：① 禁止豁免 `EOF` 处切口检查，若原片在说话中途停止录制，必须回退到上一完整停顿句截断或改作 `keep_audio: false` 静音空镜；② 交付前必须逐段核查每个 `keep_audio: true` 片段的首尾台词与原声（尤其是首尾 `3s` 切口），确保每一句均语义完整、无半截话或生硬跳剪。

### 2026-12-02 车内暖黄去黄美颜标定、K6 无框花字与 1.45× 动态锁脸推近及帧锁拼接规范
- **现象 / 踩的坑**：① 车内米黄内饰叠加 `c4_vivid` 暖红偏与 `unsharp` 会让人物肤色偏黄并放大眼下暗沉；② 静态 `1.12×` 全段裁切毫无推近视觉冲击；③ 49 镜多段 `concat -c copy` 累计 AAC 帧填充造成音画漂移 `0.58s`，而动态奇数-偶数缩放会改变 `SAR` 触发 `concat` 滤镜失败。
- **真正原因**：未校正 `8200K` 白平衡与保边双边磨皮；未在重音发声瞬时做幅度 `≥ 1.40×` 且锁人脸中心 `(crop_x, crop_y)` 的景别跳变；无转场 `concat` 未做流级裁切锁帧及 `setsar=1`。
- **正确做法 / 避坑规则**：① 室内/车内偏黄人像优先用 `c5_clean_beauty`（`colortemperature=8200:mix=0.75:pl=1.0` + 轻蓝补偿 + `bilateral=sigmaS=5.0:sigmaR=0.038:planes=1`）；② 情绪爆发与破冰瞬间使用 `zoom_start → zoom_end`（`1.40×–1.52×` 锁脸中心 `crop_x/crop_y`）配合无底板 `K6` 三层描边纯花字 + 重音音效；③ `_stitch_group_xfade` 无论是否含转场均统一执行 `setsar=1,trim/atrim` 锁齐单帧边界。

### 2026-12-03 macOS 剪映专业版 11.x 草稿导出 0.0B/00:00 与空轨道根因
- **现象 / 踩的坑**：通过旧版 `export_to_jianying_draft` 导出的草稿在 macOS 剪映专业版 `11.8` 草稿箱显示黑框 `0.0B | 00:00`，打开后无任何画面、音频或字幕轨道。
- **真正原因**：① macOS 剪映 11.x 索引 `root_meta_info.json` 读取的是 `draft_info.json` 与 `draft_cover.jpg`，而非旧版 Windows 的 `draft_content.json`；② 原导出器将主视频轨错设为 `"attribute": 1`（隐藏/禁用位掩码，正常态必须为 `0`），且缺失 `version: 360000`、`extra_material_refs`、`draft_materials` 素材箱与 `draft_virtual_store.json`；③ 剪映后台未退出时会内存缓存旧 `root_meta_info.json`，原位覆盖同名旧文件夹退出时会被旧内存写回覆盖。
- **正确做法 / 避坑规则**：① 统一同时写出兼容 macOS 11.x 的 `draft_info.json`、`draft_info.json.bak`、`draft_content.json`、`draft_cover.jpg`、`draft_meta_info.json`（含 `tm_duration`、`draft_timeline_materials_size_`、`draft_materials`）与 `draft_virtual_store.json`；② 所有可见轨道固定 `attribute=0`，并按时间贪心分轨（`_pack_into_lanes`）确保同轨无重叠，同时传入完整画中画、BGM、配音、音效与字幕轨道；③ 若剪映运行期间曾经见过旧损坏草稿，修复后需让用户 `Cmd + Q` 完全退出剪映再重启（或导出新草稿名如 `*_精修版` 避开内存回写缓存）。

### 2026-12-03 macOS 剪映沙盒权限边界导致工作区媒体报“暂无访问权限 / 媒体缺失”
- **现象 / 踩的坑**：草稿成功加载出全部轨道和 `02:55` 时长后，时间轴上的 `~/Documents` 源视频、贴片和音频仍全部飘红显示“暂无访问权限”，播放器报错 `Unsupported Media`。
- **真正原因**：macOS 版剪映专业版启用了 `com.apple.security.app-sandbox`，仅持有 `com.apple.security.assets.movies.read-write`（即 `~/Movies` 目录读写权限），无权直接访问用户 `~/Documents` 下的任意文件夹。
- **正确做法 / 避坑规则**：`export_to_jianying_draft` 默认启用 `bundle_media=True`（`material_save_mode=1`），使用 APFS `cp -c`（Copy-on-Write 零额外占用克隆，非 APFS 时回退 `shutil.copy2`）将全部视频、透明贴片 `.mov`、配音和音效打包进草稿内部 `Resources/local/`，并将 `draft_info.json` 与 `draft_meta_info.json` 内所有素材路径统一切换到 `Resources/local/`，彻底免除手动“链接媒体”。
