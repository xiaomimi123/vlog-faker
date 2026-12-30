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

### 2026-12-03 测评口播严禁套用日常 Vlog 模板，建立「快速审稿预览 + 最小测试单元选型」工作流
- **现象 / 踩的坑**：首次处理「5款冻干黑咖横评」测评口播素材时，直接沿用了日常 Vlog（老马不老 / 徐思颖）的慢节奏/开场标题卡与 V1 打卡体系，且初版直接以 1080×1920 最高画质渲染近 6 分钟成片（耗时近 14 分钟）再交付审稿，导致风格不匹配且审稿/修改成本过高。
- **真正原因**：① 测评/带货口播视频与日常叙事 Vlog 在开场钩子、切镜呼吸、产品对比信息密度、花字质感与音效节奏上有本质差异，不能跨品类套模板；② 初稿审稿阶段无需最高画质渲染，动效/封面/美颜等细节也不应每次都重新渲染整条长片来确认。
- **正确做法 / 避坑规则**：① 遇到测评/口播等新视频类型，先拆解用户提供的同品类参考风格视频再定制编排与包装；② 初版整片审稿统一采用**快速预览画质**（如 `720×1280` 或 `540×960`、`ultrafast`、`crf 26`、轻量滤镜近似），确保快速出片供用户审稿，待风格与动效最终拍板后再用原片最高画质正式导出；③ 任何动效、评级贴纸、花字、美颜参数与封面改版，先出 **5–15 秒最小测试单元成品**（或对比展板）供用户选定后再合入全篇。

### 2026-12-04 禁止仅凭 10-bit（10le）像素格式误判 SDR 素材为 HDR
- **现象 / 踩的坑**：将 10-bit 拍摄的 BT.709 SDR 素材（`pix_fmt=yuv420p10le`, `color_transfer=bt709`）送入 `render_timeline` 后，成片整体亮度被大幅压暗约 30%（`YAVG` 从 `145` 跌至 `100`、`YMAX` 被压至 `190`）。
- **真正原因**：`vlogcraft/collect/probe.py` 原判定逻辑为 `color_transfer in (...) or "10le" in pix_fmt`，把所有 10-bit SDR 素材误判为 `is_hdr=True`，从而在 SDR 上错误叠跑了 `zscale=t=linear:npl=100,...,tonemap=hable` 曲线。
- **正确做法 / 避坑规则**：严格以 `color_transfer in ("arib-std-b67", "smpte2084")` 为主判定标准，仅在 `color_transfer` 缺失且 `color_primaries == "bt2020"` 叠加 `10le` 时回退判定 HDR；`bt709` 的 `yuv420p10le` 明确放行为 SDR。

### 2026-12-07 无头 Chrome `about:blank` 无法直接激活 macOS `MobileAsset` 字体，必须使用本地 `@font-face` + `document.fonts.load` 断言
- **现象 / 踩的坑**：在制作 `SUB1–SUB4`（`Lantinghei SC` / `Yuppy SC` / `Yuanti SC` / `Hannotate SC`）动效字幕对比小样时，4 组均通过 `setContent` 在无头 Chrome 中直接写字体名称并仅等待 `document.fonts.ready`，结果联系表视觉复查发现 4 组全部静默回退成了同一款系统默认无衬线字体（`PingFang SC`），完全没有字体区分度。
- **真正原因**：① 苹果预装艺术字体与手写字体存放在 `/System/Library/AssetsV2/com_apple_MobileAsset_Font8/`，无头 Chrome 在 `page.setContent` 的 `about:blank` 上下文中无法按字体名自动激活该沙箱资产；② 未在测宽排版前校验 `document.fonts.load()` 实际加载状态，`document.fonts.ready` 会对未触发的字体直接放行。
- **正确做法 / 避坑规则**：启动本地回环 HTTP 服务（`127.0.0.1:0`，`Content-Type: font/otf`，`Access-Control-Allow-Origin: *`）直接挂载独立 `.otf` 字体（如 `WeibeiSC-Bold.otf`、`YuppySC-Regular.otf`、`WawaSC-Regular.otf`、`LingWaiSC-Medium.otf`），通过 `@font-face` 注入并显式断言 `await document.fonts.load(...)` 返回 `status === 'loaded'` 后再执行 `initLayout()` 逐字测宽与渲染，且每次出小样必须看图验证字形确有区分。

### 2026-12-07 Hook 复用后置素材会导致 `timeline_time_of_word` 误匹配 Beat 1，必须传 `after_s` 章节下界
- **现象 / 踩的坑**：第 4 章「从夯到拉」的星屋终极「夯!!」评级贴纸（`ov_v6_h2.mov`）在 QA 抽帧中于 `160.3s` 抢先闪现 23 帧，压在了开头过渡句「那这五款咖啡喝完之后」上，而在真正的 `188.9s` 台词处反而消失。
- **真正原因**：开场 `Hook A2`（Beat 1）提前复用截取了 `#13` 原素材末尾「可以直接给到它夯」，而第 4 章终评（Beat 67）也落在这同一 `clip_idx=13` 的同一句台词位置；`timeline_time_of_word` 从 `beats[0]` 起顺序扫描且未限制时间下界，命中 Beat 1（`~2.5s`）后，外层 `max(ch4_start, wt - hit_off)` 将其钳位至 `ch4_start`（`159.6s`）导致抢跑。
- **正确做法 / 避坑规则**：凡是支持开场 `Hook` 复用后置素材的非线性剪辑脚本，所有后置章节的 `timeline_time_of_word` 或关键词时间回查函数必须显式传入 `after_s=ch_start` 下界过滤条件，并按 `qa` 实际抽帧核查高光叠层与台词落点是否同帧同步。

### 2026-12-07 1080p 原生叠层必须同步放大 `<canvas>` 后备缓冲，混音 `alimiter` 必须显式关闭 `level` 自动增益
- **现象 / 踩的坑**：① 将 Chrome 特效从 `720×1280` 升级至 `1080×1920` 时，若仅设置 `deviceScaleFactor: 1.5` 而未同步放大 `<canvas>` 的 `width/height` 属性，固定像素缓冲的 Canvas（包括未设 `id="cv"` 的无 ID 画布）仍按 `720×1280` 栅格化再拉伸，导致 1080p 下矢量线框与粒子变虚；② FFmpeg 混音末端使用默认 `alimiter=limit=0.88` 时未禁用自动增益，反而推高瞬时音量导致 `loudnorm` 检测 `input_tp > 0.0 dBTP` 削波。
- **真正原因**：① DOM CSS 元素随 `deviceScaleFactor` 自动高清渲染，但 HTML5 `<canvas>` 像素缓冲区尺寸独立于 DPR，且不同动效模板存在无 `id` 的 `<canvas>`；② FFmpeg `alimiter` 默认开启 `level=enabled`（自动归一化放大输入），会在贴近 `-1 dB` 时把 True Peak 推超 `0.0 dBTP`。
- **正确做法 / 避坑规则**：① 1080p Chrome 叠层必须在 `document.fonts.ready` 后遍历 `document.querySelectorAll('canvas')` 将 `720×1280` 画布重设为 `1080×1920` 并 `ctx.scale(1.5, 1.5)`（`SUB1` 字幕则直接用 `1080×360` 画布 + `ctx.setTransform(1.5, 0, 0, 1.5, 0, 0)`）；② 所有混音管线末端固定写 `alimiter=limit=0.80:level=disabled`，交付前用 `loudnorm=print_format=json` 断言 `input_tp < 0.0`。

### 2026-12-08 剪映专业版 macOS 10.2+ 草稿必须输出 `draft_info.json`、完整伴随引用、零重叠轨道与沙盒内联素材
- **现象 / 踩的坑**：`export_to_jianying_draft` 导出的所有草稿在 macOS 剪映专业版 `10.2.0` 中均显示黑图 `0.0B | 00:00`，点击弹出「无法打开草稿：草稿内容已损坏」。
- **真正原因**：① macOS 剪映 `6.0+`（含 `10.2.0`）使用 `draft_info.json`（及 `.bak`）而非仅 `draft_content.json`，且 `root_meta_info.json` 缓存了 `tm_duration: 0`；② 旧导出器使用 `version: 3000000`、主视频轨设了 `attribute: 1`（隐藏/静音）、缺少 54 类完整 `materials`、缺少 `speeds`/`canvases`/`sound_channel_mappings`/`vocal_separations`/`material_animations`/`placeholder_infos` 伴随 ID（`extra_material_refs`）及 `local_material_id`；③ 含 `xfade` 转场的渲染时间线在同轨上存在 38–57 处相邻视频段重叠（`0.03s–0.45s`），且音频硬写固定 `60.0s` 未按真实时长夹紧；④ macOS 剪映受 App Sandbox 约束（仅默认可读 `~/Movies`），直接指向 `~/Documents/...` 外部路径会被沙盒拦截，同时缺少 `draft_cover.jpg`、`draft_meta_info.json`（`draft_root_path` 应为父目录、`draft_materials` 需登记全部媒体）及 `draft_virtual_store.json` 等侧车文件。
- **正确做法 / 避坑规则**：① 同步输出符合剪映 `10.2.0`（`version: 360000`, `new_version: "75.0.0"`）的 `draft_info.json`、`draft_info.json.bak` 与 `draft_content.json`，保证所有轨道 `attribute: 0`、无片段重叠、伴随 `extra_material_refs` 全闭环；② 导出至剪映目录时自动用 `cp -c`（APFS 零空间克隆）将音视频素材内联到 `<draft_dir>/Resources/media/`；③ 自动提取/转换 `draft_cover.jpg`，补齐 `draft_meta_info.json` 与侧车文件，并原子更新 `root_meta_info.json` 中对应草稿的 `tm_duration`、`draft_timeline_materials_size` 与 `draft_json_file`。

### 2026-12-11 倍速口播必须使用 `-copyts` + 容器绝对时间 `trim/atrim` 并移除单段 `loudnorm`，关键词触发须配同音别名表
- **现象 / 踩的坑**：① 审稿周总口播 `720p` 初版时，全片 25 个口播段中 `1.0x` 段全部正常，唯独全部 4 个 `1.15x` 轻微加速口播段出现明显音画不同步（实测 `price_2` 画面错位 `-493ms`、`cost_summary` 音频滞后 `+260ms`）；② 讲解 4 款咖啡价格阶段，画面顶部只出现了星巴克和瑞幸 2 张价格卡，库迪和古茗整段静默缺失。
- **真正原因**：① 剪切切片采用 `-ss {st} -to {en} -i {src}` 前置输入 seek 时，FFmpeg 将流位置重置到最近关键帧，导致残留的负关键帧 pre-roll 时长被紧接其后的 `setpts=(PTS-STARTPTS)/1.15` 与 `atempo=1.15` 错位压缩，再叠加单段内跑单次 `loudnorm` 的长缓冲延迟，破坏口播唇音同步；② FunASR 原文将「库迪」识别为「酷迪」、将「古茗」识别为「股民」，而 `timeline_time_of_word` 在替换纠偏前直接按原字 `find("库迪")` / `find("古茗")` 匹配，直接返回 `None`。
- **正确做法 / 避坑规则**：① 凡涉及人声加速（或高精度对齐）的剪切片段，统一采用 **两段式 `-copyts` 精剪**：`-ss {max(0,st-2.0)} -i {src} -copyts` 配合视频 `[0:v:0]trim=start={st}:end={en},setpts=(PTS-STARTPTS)/{spd}` 与音频 `[0:a:0]atrim=start={st}:end={en},asetpts=PTS-STARTPTS,{atempo}`，**禁止在单段内跑 `loudnorm`**（统一移至终混合成主轨 `[0:a]` 处理），并用 `60fps` 原片做唇音误差校验断言 `|AV_err| <= 45ms`；② 所有 `timeline_time_of_word` 触发器必须支持同音别名列表（如 `("库迪","酷迪","酷底")`、`("古茗","股民","古民")`）并在产出阶段核查卡片数量齐全。

### 2026-12-14 Apple Silicon M4 全链路渲染百倍提速实践（VideoToolbox × 分块缓存合成 × ROI/QTRLE）
- **现象 / 瓶颈**：4 分钟 `1080×1920` 成品初版全冷启需 `921s`（`239.5s` 切片 + `70.4s` concat 重编码 + `23.5s` 字幕 + `385.6s` 单进程 ProRes 4444 Chrome 叠层 + `174s` 两遍合成），且改 1 句字幕或 1 张贴纸也要从头等十余分钟；FunASR 每次启动还会触发 15–25s 在线 ModelScope 校验，在 M4 上强开 `device="mps"` 反而比 CPU 慢 3.6×（`3.25s` vs `0.90s`）。
- **核心优化与避坑规则**：
  1. **VideoToolbox 零拷贝硬件管线 + PCM 无损拼合**：非 HDR/非旋转 10-bit 4K HEVC 素材用 `-hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld` + `fps=30,scale_vt=...,hwdownload,format=p010le,format=yuv420p` + `bilateral:planes=1` + `h264_videotoolbox`（`-video_track_timescale 30000 -g 60`）+ `-c:a pcm_s16le` 输出 `.mov`，规避 AAC priming 累积漂移，实现 `-f concat -c copy` **`0.26–0.56s`** 无损拼接（提速 >120×）；若片段内含 `color=...:d=d_lock[bg];[bg][fg]overlay=...:shortest=1`（如 `CS2`），背景 `color` 源时长须加 `0.25s` 裕量防 `shortest=1` 少截 1 帧。
  2. **Chrome 透明层并行 + ROI + 静态帧去重 + `QTRLE image2pipe`**：通过 `turbo_overlay_lib.mjs` 并发多 Chrome 实例、仅截取局部 ROI、`image2pipe` 流式写入无损 `qtrle` (`argb`) 避免 disk PNG 与 `concat` 帧数漂移，贴片耗时从 `385.6s` 降至 **`85.1s`**、体积从 `1.9GB` 降至 `~232MB`；本地字体 HTTP 服务必须带 `Connection: close` 并在退出时调用 `server.closeAllConnections()`，否则 Keep-Alive 连接会无限阻塞进程退出。
  3. **分块内容哈希并发合成与分块 `SUB1`**：将主片按 30s 切分（`chunk_compositor.py` + `render_ruan_sub1_turbo.mjs --chunk-dir`）并对每块独立哈希，支持 6 路并发合成 + 并发纯音频混音；改 1 处贴纸与 1 句字幕增量重出仅耗时 **`11.2s`**（**82×**），全缓存重装仅 **`0.44s`**（**>2000×**）。
  4. **分析管线提速**：`probe_file` 增加 `(path, mtime_ns, size)` 线程安全缓存与并发探测；`funasr_engine.py` 自动解析本地 `~/.cache/modelscope` 权重目录跳过联网检查、固定 `device="cpu"`、并发抽 WAV 并持久化片级 ASR 缓存。

### 2026-12-16 严禁 `ffmpeg -f concat -c copy` 混拼不同 `video_track_timescale` 的切片（致开头定格卡顿）
- **现象 / 踩的坑**：`12月15日` 周总版预览成片前 10 秒出现 `3.59s` 画面冻结与 `15fps` 丢帧卡顿，而阮总版完全正常。
- **真正原因**：首轮受沙箱限制触发 CPU `libx264`（默认时基 `1/15360`）缓存了 `141` 条切片，随后增量改用 `h264_videotoolbox`（`-video_track_timescale 30000` 时基 `1/30000`）仅重出修改后的 `b_002.mov`；`ffmpeg -f concat -c copy` 混拼 `1/15360` 与 `1/30000` 时基流，导致 `b_002.mov` PTS 被错倍放大并在拼接点冻结 `3.59s`、后续段降帧卡顿。
- **正确做法 / 避坑规则**：① 在 `hw_accel.py` 中为 `libx264` 分支同样统一加上 `-video_track_timescale {timescale}`（`30000`）；② 将完整编码器参数 `v_enc` 写入每条切片的缓存哈希，确保切换编码器自动失效旧切片；③ 在 `-f concat -c copy` 前用 `ffprobe` 校验所有切片 `v:0` `time_base` 唯一一致，并在 QA 门禁中强制断言 `base_mov` `bad_deltas == 0` 及前 15 秒无连续重复定格帧。

### 2026-12-15 QA 四位小数进位跳帧、`E2` 淡出吃尾音及新增 Turbo 模板漏配 ROI 避坑
- **现象 / 踩的坑**：① 周总精简版初测 `price_roast_lk` 唇音校准突然报错 `+77ms`，但单片段 `7204/7204` 帧严丝合缝且视觉无误；② 实听片尾彩蛋 `.wav` 时发现最后三个字“谁跟你们客气”的尾音被明显压弱截断；③ 节点公式卡 `¥5 / 杯` 在说完“五块”后才慢半拍亮出；④ 长测评新增 `brandInfoCard` / `liveTastePanel` 时需防走全屏截图慢路径。
- **真正原因**：① 帧锁定时间为 `f / 30`（当 `f % 3 == 2` 时尾数为 `.XX6667`），`predict_beat_timings` 中 `round(cur, 4)` 将其向上进位成 `.XX67`（大于真实帧 PTS `+0.000033s`），导致 QA 提取脚本用 `trim=start={clip_start+0.10}` 时跳过该帧，平白多出 `+33.3ms` 假阳性；② `E2` 衔接处混音 `afade=t=out:st=xf_off-0.05:d=0.25` 从 `base_dur - 0.30s` 就开始衰减人声，若末句台词贴底截断会直接被吃尾音；③ 节点弹簧动效需要 `~0.4s` 入场舒展期，卡在词首才启动会滞后嘴型。
- **正确做法 / 避坑规则**：
  1. QA 抽帧与 `SYNC` 检测必须**直接读取最终成片 `FINAL_MP4`**，起始时间按 `round(out_t0 * fps) / fps + offset - 0.001` 计算（杜绝 `.XX67` 跳过当前帧），8 点实测唇音全部稳定在 `<= 43ms`；
  2. 末段实拍衔接 `E2` 时，`end` 必须比末字 token 结束时间戳至少延后 **`>= 0.45s`**；成本公式/价梯等逐节点 `tNodes` 相对 FunASR 关键词提前 **`0.40–0.45s`** 触发；
  3. 超过 `360s`（BGM 母带长度）的长测评必须加测 `359.97/360.00/360.03s` 接缝与 WAV 实听，确认 `-stream_loop -1` 无接缝杂音；
  4. 新增任何 Chrome 动效类型必须同步在 `getLogicalRoi(job)` 与 `frameKeyForJob(job, t)` 注册局部包围盒与静态 `hold` 去重键，保住 Turbo 百倍速度优势。

### 2026-12-23 iPhone HLG (`arib-std-b67`) 严禁使用 `npl=100`，须按 HLG=`300` / PQ=`100` 分流并禁止美颜叠加高光抬升
- **现象 / 踩的坑**：`12月22日` 四国水洗咖啡豆口播成片在白色咖啡袋、背景百叶窗与人脸高光区域出现严重过曝（`IMG_0464.MOV` 同帧实测 iPhone 原片 full-range `YAVG=115 / YHIGH=187`，成片飙升至 `YAVG=172 / YHIGH=249 / YMAX=255`），袋面褶皱与印字几乎泛白消失。
- **真正原因**：① 全局 `zscale=t=linear:npl=100` 本为 PQ (`smpte2084`) 100-nit 基准参数，直接套在 1000-nit 参考峰值的 iPhone HLG (`arib-std-b67`) 上会把线性光强推约 **+1.5 档**，在未加任何调色美颜前就已将 `YAVG` 拉高至 `165.7`、`YHIGH` 拉高至 `238`；② 旧版 `soft_glow` 美颜在此基础上继续四重叠加高光抬升（`screen 0.08` + `curves 0.85→0.89` + `contrast 1.05` + `gamma 1.04`），彻底击穿白场。
- **正确做法 / 避坑规则**：① 所有 HDR→SDR 管线必须按 `color_transfer` 分流——PQ (`smpte2084`) 用 `npl=100`，iPhone HLG (`arib-std-b67` 及默认 10-bit BT.2020) 统一使用 **`npl=300`**；② 室内浅色道具/口播场景采用高光压顶调色预设 `jy_j2_clean`（对应剪映 `色温 -2 / 饱和度 +5 / 亮度 +5 / 高光 -20 / 阴影 -5 / 光感 +10 / 清晰 +5` + `bilateral=sigmaS=3.8:sigmaR=0.042:planes=1` 轻磨皮），确保 `YAVG ~118–128`、`YHIGH <= 198` 且同片空镜与口播统一走相同色彩基线，交付前对比原片抽帧核验高光细节。

### 2026-12-23 日常 Vlog V2 五项高频坑：顶栏挡额头、SDR 灰蒙与粉偏、现场舞曲撞 BGM、QA 标题遮挡与 Puppeteer 挂起
- **现象 / 踩的坑**：① 双层堆叠顶栏 + 奶油卡片在自拍近景中压到主播额头；② 原始 SDR 片段黑场抬高泛灰（`#01 YLOW=43`、`#17 YLOW=73`），而旧版柔光叠加在 YUV `all_mode=screen` 下会把皮肤和背景染粉；③ `#21/#22` 现场舞蹈课本身带清晰伴奏，直接叠加纯伴奏 BGM 会出现两首歌打架；④ QA 联系表用 `drawbox` 盖在画面顶部 `0..34px` 会把单行顶栏裁遮一半；⑤ Node 渲染脚本 `server.close()` 后事件循环仍滞留数分钟不退出。
- **真正原因与正确做法**：
  1. 日常近景一律改用 **单行极简 `vs2_compact_bar`（`y=26..126px @720p`）**，并在 Puppeteer 内断言 `pl.right <= st.left - 4` 与 `row.scrollWidth <= row.clientWidth + 1`，全屏 `VS3` 舞台仅用于无口播全身宽景表演镜；
  2. 采用 **`B2_rosy_porcelain`**：去灰曲线压实黑位（`0.17→0.11`）+ 半分辨率柔光限定亮度通道（`c0_mode=softlight:c0_opacity=0.10:c1_mode=normal:c2_mode=normal`），严禁 `all_mode=screen/softlight`；暗棚 HLG 混剪 SDR 时按实测匹配 `npl=200–220` 与 `gamma`；
  3. 现场舞曲/强音乐片段标注 `duck_bgm_hard: true`，混音包络把外部 BGM 硬压至 **`0.002`（`-54 dB`）**（前后 `0.25s` 过渡）；
  4. QA 联系表顶部文字条一律使用 **`pad=360:674:0:34:color=#0F172A`** 外置增高，完整暴露 100% 视频画面；
  5. 所有 Puppeteer 渲染脚本在 `server.closeAllConnections?.(); server.close();` 之后必须显式调用 **`process.exit(0);`**。
