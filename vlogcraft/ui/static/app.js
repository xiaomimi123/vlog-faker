// VlogCraft · 极简暖白进度与审片工作台（零构建、零外链、零 Emoji）

const TABS = [
  { id: 'footage', num: '1', label: '素材' },
  { id: 'plan', num: '2', label: '方案' },
  { id: 'effects', num: '3', label: '效果与出片' },
  { id: 'review', num: '4', label: '审片' },
];

const QUICK_CATS = ['剪辑切口', '字幕错字', '隐私打码', '动效贴纸', '声音BGM', '其他'];

const state = {
  workspace: null,
  projectId: null,
  bundle: null,
  batchData: null,
  timelineMap: null,
  activeTab: 'review',
  showArchived: false,

  // Upload & Attach
  showAttachDir: false,
  attachDir: '',
  attachCustom: '',
  uploadState: null,

  // Active Background Tasks
  activeTask: null, // { kind, data }
  outlineRunning: false,

  // View 3: Effects Studio (5 categories + interactive before/after slider)
  effectCategory: 'color', // subtitle | color | beauty | spotlight | motion
  compareSplit: 50,
  previewBeatIdx: -1,

  // Review Studio
  activeVideoRel: '',
  playbackRate: 1.0,
  curTime: 0,
  curSegIdx: 0,
  draft: {
    scope: 'clip',
    category: '剪辑切口',
    comment: '',
    time_s: 0,
    beat_idx: null,
    beat_no: null,
    src: '',
    chapter: '',
    trim_range: '',
    caption_text: '',
    snapshot_b64: '',
  },

  // Cover preview cache (used inside Export modal)
  coverImages: { top: null, bottom: null },
};

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function fmtTime(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const m = Math.floor(s / 60);
  const r = Math.floor(s % 60);
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

function fmtTimeExact(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const m = Math.floor(s / 60);
  const r = (s % 60).toFixed(1).padStart(4, '0');
  return `${String(m).padStart(2, '0')}:${r}`;
}

function getBeatSrcRel(beat) {
  if (!beat || !state.bundle) return '';
  const src = beat.src || '';
  if (src.includes('/')) return src;
  const matDir = state.bundle.script?.material_dir || `library/materials/${state.bundle.project.material_batch}`;
  return matDir ? `${matDir.replace(/\/$/, '')}/${src}` : src;
}

function setBgStatus(running, label) {
  const dot = document.getElementById('bgTaskDot');
  const lbl = document.getElementById('bgTaskLabel');
  if (dot) dot.className = running ? 'status-dot running' : 'status-dot';
  if (lbl) lbl.textContent = label || (running ? '后台处理中...' : '后台空闲');
}

// ---------------- INIT & PROJECT SELECTION ----------------

async function initApp() {
  document.getElementById('btnNewTask').innerHTML = `${vcIcon('plus', 14)} 新建任务`;
  window.addEventListener('keydown', onKeyDown);

  try {
    state.workspace = await VCApi.get('/api/workspace');
    if (state.workspace.source_dirs?.length) {
      state.attachDir = state.workspace.source_dirs[0].rel_path;
    }
    const projects = state.workspace.projects || [];
    if (projects.length) {
      await selectTask(projects[0].id, { smartTab: true });
    } else {
      renderAll();
    }
  } catch (err) {
    VCApi.toast(`加载失败：${err.message}`, 'error');
    renderAll();
  }
}

function onKeyDown(evt) {
  if (state.activeTab !== 'review') return;
  const tag = (evt.target?.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
  if (evt.key === 'n' || evt.key === 'N') {
    evt.preventDefault();
    lockReviewMoment(true);
  }
}

function pickSmartTab(bundle) {
  if (!bundle) return 'footage';
  if (bundle.project.final_mp4_rel || bundle.project.base_mp4_rel) return 'review';
  if (bundle.story.synopsis || (bundle.story.ledger || []).length || (bundle.script?.beats || []).length) return 'effects';
  if ((bundle.project.material_clip_count || 0) > 0) return 'plan';
  return 'footage';
}

async function selectTask(pid, opts = {}) {
  try {
    state.projectId = pid;
    state.bundle = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}`);
    const batch = state.bundle.project.material_batch || '';
    state.batchData = batch
      ? await VCApi.get(`/api/materials/${encodeURIComponent(batch)}`).catch(() => ({ batch, count: 0, total_duration: 0, clips: [] }))
      : { batch: '', count: 0, total_duration: 0, clips: [] };
    state.timelineMap = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}/timeline-map`).catch(() => null);

    const vers = state.bundle.versions || [];
    state.activeVideoRel = state.bundle.project.final_mp4_rel || vers[0]?.rel_path || state.bundle.project.base_mp4_rel || '';
    state.curTime = 0;
    state.curSegIdx = (state.timelineMap?.segments?.length) ? 0 : -1;
    state.previewBeatIdx = -1;
    state.compareSplit = 50;
    resetDraftToSegment(state.timelineMap?.segments?.[0] || null);

    if (opts.tab) state.activeTab = opts.tab;
    else if (opts.smartTab) state.activeTab = pickSmartTab(state.bundle);

    renderAll();
  } catch (err) {
    VCApi.toast(`切换任务失败：${err.message}`, 'error');
  }
}

async function syncWorkspace(showToast = true) {
  try {
    state.workspace = await VCApi.get('/api/workspace');
    if (state.projectId) {
      await selectTask(state.projectId, { smartTab: false });
    } else {
      renderAll();
    }
    if (showToast) VCApi.toast('已同步最新进度', 'ok');
  } catch (err) {
    VCApi.toast(`同步失败：${err.message}`, 'error');
  }
}

function switchTab(tabId) {
  state.activeTab = tabId;
  renderTopBar();
  renderView();
}

function toggleArchivedList() {
  state.showArchived = !state.showArchived;
  renderTaskRail();
}

function renderAll() {
  renderTaskRail();
  renderTopBar();
  renderView();
}

// ---------------- LEFT TASK RAIL ----------------

function renderTaskRail() {
  const listEl = document.getElementById('taskList');
  const archBtn = document.getElementById('archivedBtn');
  const projects = state.workspace?.projects || [];
  const archived = state.workspace?.archived_projects || [];

  if (archBtn) {
    if (archived.length > 0) {
      archBtn.classList.remove('hidden');
      archBtn.textContent = state.showArchived ? `收起历史草稿 (${archived.length})` : `查看历史草稿 (${archived.length})`;
    } else {
      archBtn.classList.add('hidden');
    }
  }

  const shown = state.showArchived ? [...projects, ...archived] : projects;
  if (!shown.length) {
    listEl.innerHTML = '<div class="dim" style="padding:20px 10px;text-align:center;font-size:12px;">点击上方「新建任务」开始</div>';
    return;
  }

  listEl.innerHTML = shown.map(p => {
    const active = p.id === state.projectId;
    let statusText = '待加素材';
    if (p.has_final) statusText = '已出片';
    else if (p.has_base) statusText = '已有底片';
    else if (p.has_story) statusText = '已有方案';
    else if (p.material_clip_count > 0) statusText = `${p.material_clip_count} 条素材`;

    return `
      <button class="task-item ${active ? 'active' : ''}" onclick="selectTask('${esc(p.id)}', { smartTab: true })">
        <div class="task-item-title truncate">${esc(p.title)}</div>
        <div class="task-item-meta">
          <span>${esc(statusText)}</span>
          ${p.open_review_count > 0 ? `<span class="pill-count mono">${p.open_review_count} 待改</span>` : ''}
        </div>
      </button>
    `;
  }).join('');
}

// ---------------- TOP BAR ----------------

function renderTopBar() {
  const bar = document.getElementById('topBar');
  if (!state.bundle) {
    bar.innerHTML = `
      <div class="topbar-title muted">欢迎使用 VlogCraft</div>
      <div></div>
      <div class="topbar-right">
        <button class="btn btn-primary btn-sm" onclick="openNewTaskModal()">${vcIcon('plus', 12)} 新建任务</button>
      </div>
    `;
    return;
  }

  const sd = state.bundle.project.stage_done || {};
  const doneByTab = {
    footage: Boolean(sd['2']),
    plan: Boolean(sd['3']),
    effects: Boolean(sd['5']),
    review: Boolean(sd['6']),
  };
  const openRevs = state.bundle.reviews_summary?.open || 0;

  bar.innerHTML = `
    <div class="topbar-title truncate">${esc(state.bundle.story.title)}</div>

    <div class="step-tabs">
      ${TABS.map(t => {
        const active = t.id === state.activeTab;
        const done = doneByTab[t.id];
        const badge = (t.id === 'review' && openRevs > 0) ? ` · ${openRevs}` : '';
        return `
          <button class="step-tab ${active ? 'active' : (done ? 'done' : '')}" onclick="switchTab('${t.id}')">
            <span class="step-dot"></span>
            <span>${t.num}. ${t.label}${badge}</span>
          </button>
        `;
      }).join('')}
    </div>

    <div class="topbar-right">
      <button class="btn btn-subtle btn-sm" onclick="syncWorkspace(true)" title="同步 AI 导演的最新改动">
        ${vcIcon('rotateCw', 13)} 刷新
      </button>
      <button class="btn btn-ghost btn-sm" onclick="openExportModal()">
        ${vcIcon('download', 13)} 交付导出
      </button>
    </div>
  `;
}

// ---------------- MAIN VIEW ROUTER ----------------

function renderView() {
  const el = document.getElementById('stageView');
  if (!state.bundle) {
    el.style.padding = '24px 28px';
    el.innerHTML = `
      <div class="container-md" style="padding-top:80px;text-align:center;">
        <div style="font-size:20px;font-weight:700;margin-bottom:8px;">从新建一个 Vlog 任务开始</div>
        <div class="muted" style="margin-bottom:20px;">放进素材 → AI 出方案 → 选效果出片 → 边看片边留审稿意见</div>
        <button class="btn btn-primary" onclick="openNewTaskModal()">${vcIcon('plus', 14)} 新建第一个任务</button>
      </div>
    `;
    return;
  }

  if (state.activeTab === 'review') {
    el.style.padding = '0';
    el.innerHTML = renderReviewView();
    setTimeout(bindReviewPlayer, 0);
  } else {
    el.style.padding = '24px 28px';
    if (state.activeTab === 'footage') el.innerHTML = renderFootageView();
    else if (state.activeTab === 'plan') el.innerHTML = renderPlanView();
    else if (state.activeTab === 'effects') el.innerHTML = renderEffectsView();
  }
}

// ---------------- VIEW 1: FOOTAGE ----------------

function renderFootageView() {
  const bd = state.batchData || { count: 0, total_duration: 0, clips: [] };
  const clips = bd.clips || [];
  const srcDirs = state.workspace?.source_dirs || [];
  const up = state.uploadState;

  return `
    <div class="container-lg stack-lg">
      <!-- Clean Dropzone -->
      <div
        id="dropzone"
        class="dropzone"
        onclick="document.getElementById('filePicker').click()"
        ondragover="event.preventDefault();this.classList.add('dragover')"
        ondragleave="this.classList.remove('dragover')"
        ondrop="onDropFiles(event)"
      >
        <input id="filePicker" type="file" multiple accept=".mp4,.mov,.mkv,.m4v,video/*" class="hidden" onchange="uploadFiles(this.files)" />
        <div style="color:var(--accent);margin-bottom:6px;">${vcIcon('upload', 22)}</div>
        <div style="font-size:14px;font-weight:600;">把视频拖到这里，或点击选择本地文件</div>
        <div class="muted" style="font-size:12px;margin-top:4px;">支持 .mov / .mp4 多选直传，随时追加</div>
      </div>

      ${up ? `
        <div class="card stack-sm" style="padding:14px 18px;">
          <div class="row-between">
            <span style="font-weight:500;">正在上传 (${up.index}/${up.total})：${esc(up.name)}</span>
            <span class="mono muted">${up.pct}%</span>
          </div>
          <div class="progress-track"><div class="progress-fill" style="width:${up.pct}%"></div></div>
        </div>
      ` : ''}

      <!-- Quiet Link Existing Folder Option -->
      <div class="row-between">
        <div class="row">
          <span style="font-weight:600;">已加入素材（${clips.length} 条 · ${fmtTime(bd.total_duration)}）</span>
          <button class="btn btn-subtle btn-sm" onclick="state.showAttachDir=!state.showAttachDir;renderView()">
            ${vcIcon('folder', 12)} ${state.showAttachDir ? '收起' : '关联本机已有文件夹'}
          </button>
        </div>
        <div class="row">
          <button class="btn btn-ghost btn-sm" onclick="copyHandoff('story')" ${clips.length === 0 ? 'disabled' : ''}>
            ${vcIcon('copy', 12)} 交给 AI 出方案
          </button>
          <button class="btn btn-primary btn-sm" onclick="switchTab('plan')" ${clips.length === 0 ? 'disabled' : ''}>
            下一步：看方案 ${vcIcon('arrowRight', 12)}
          </button>
        </div>
      </div>

      ${state.showAttachDir ? `
        <div class="card row" style="padding:14px 16px;">
          <select class="select" style="flex:1;min-width:220px;" onchange="state.attachDir=this.value;renderView()">
            ${srcDirs.map(d => `<option value="${esc(d.rel_path)}" ${state.attachDir === d.rel_path ? 'selected' : ''}>${esc(d.name)}（${d.clip_count} 条）</option>`).join('')}
            <option value="__custom__" ${state.attachDir === '__custom__' ? 'selected' : ''}>手动输入文件夹路径...</option>
          </select>
          ${state.attachDir === '__custom__' ? `<input class="input mono" style="width:200px;" value="${esc(state.attachCustom)}" placeholder="例如：12月1号素材" oninput="state.attachCustom=this.value" />` : ''}
          <button class="btn btn-primary btn-sm" onclick="attachFolder()">秒级关联</button>
        </div>
      ` : ''}

      <!-- Minimal 4-Column Thumbnail Wall -->
      ${clips.length === 0 ? `
        <div class="muted" style="text-align:center;padding:48px 0;">还没有素材，拖入几段日常拍摄视频即可开始。</div>
      ` : `
        <div class="clip-grid">
          ${clips.map(c => `
            <div class="clip-tile" onclick="openVideoModal('${esc(c.filename)}','${esc(c.rel_path)}')">
              <div class="clip-thumb">
                <img loading="lazy" src="/api/thumb?batch=${encodeURIComponent(bd.batch)}&file=${encodeURIComponent(c.filename)}&slot=1" alt="${esc(c.filename)}" />
                <span class="clip-dur mono">${c.duration}s</span>
                <button class="clip-rm" title="移除" onclick="event.stopPropagation();removeClip('${esc(c.filename)}')">×</button>
              </div>
              <div class="clip-meta">
                <div class="mono truncate" style="font-size:11.5px;font-weight:600;">${esc(c.filename)}</div>
                <div class="dim truncate" style="font-size:11px;margin-top:2px;">${esc(c.full_text || '环境画面')}</div>
              </div>
            </div>
          `).join('')}
        </div>
      `}
    </div>
  `;
}

function onDropFiles(evt) {
  evt.preventDefault();
  evt.currentTarget.classList.remove('dragover');
  if (evt.dataTransfer?.files?.length) uploadFiles(evt.dataTransfer.files);
}

async function uploadFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length || !state.projectId) return;
  let okCnt = 0;
  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    state.uploadState = { name: f.name, index: i + 1, total: files.length, pct: 0 };
    renderView();
    try {
      await VCApi.uploadFile(
        `/api/projects/${encodeURIComponent(state.projectId)}/upload-materials`,
        f,
        pct => { state.uploadState = { name: f.name, index: i + 1, total: files.length, pct }; renderView(); }
      );
      okCnt += 1;
    } catch (err) {
      VCApi.toast(`${f.name} 上传失败：${err.message}`, 'error');
    }
  }
  state.uploadState = null;
  if (okCnt > 0) {
    VCApi.toast(`已加入 ${okCnt} 条素材`, 'ok');
    await syncWorkspace(false);
  } else {
    renderView();
  }
}

async function attachFolder() {
  const dir = state.attachDir === '__custom__' ? state.attachCustom.trim() : state.attachDir;
  if (!dir) return VCApi.toast('请先选择文件夹', 'error');
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/attach-source-dir`, {
      source_dir: dir,
      hardlink: true,
    });
    state.showAttachDir = false;
    VCApi.toast(`已关联 ${res.added} 条新素材`, 'ok');
    await syncWorkspace(false);
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function removeClip(filename) {
  if (!confirm(`从当前任务移除「${filename}」？`)) return;
  try {
    await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/remove-material`, { filename });
    VCApi.toast(`已移除 ${filename}`, 'ok');
    await syncWorkspace(false);
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- VIEW 2: STORY & PLAN ----------------

function renderPlanView() {
  const b = state.bundle;
  const story = b.story;
  const storylines = story.storylines || [];
  const activeIdx = Number(story.active_storyline_idx || 0);
  const sections = story.sections || [];
  const ledger = story.ledger || [];
  const beats = b.script?.beats || [];
  const batchName = b.project.material_batch || '';
  const hasPlan = Boolean(story.synopsis || ledger.length || beats.length);

  if (!hasPlan) {
    return `
      <div class="container-md" style="padding-top:64px;text-align:center;">
        <div style="font-size:18px;font-weight:700;margin-bottom:8px;">还没有生成剪辑方案与故事梗概</div>
        <div class="muted" style="margin-bottom:24px;">推荐发给本地 AI 导演看画面找高光写故事，或先本地快速生成一个初版框架。</div>
        <div class="row" style="justify-content:center;gap:12px;">
          <button class="btn btn-primary" onclick="copyHandoff('story')">${vcIcon('copy', 13)} 复制指令给 AI 导演挑高光</button>
          <button class="btn btn-ghost" onclick="generateBasicPlan()">${vcIcon('sparkles', 13)} 本地快速生成初版</button>
        </div>
      </div>
    `;
  }

  return `
    <div class="container-md stack-lg">
      <!-- Storyline Switcher (only when multiple storylines exist) -->
      ${storylines.length > 1 ? `
        <div class="row-between">
          <div class="row">
            ${storylines.map((sl, si) => `
              <button class="btn btn-sm ${si === activeIdx ? 'btn-primary' : 'btn-ghost'}" onclick="pickStoryline(${si})">${esc(sl.label)}</button>
            `).join('')}
          </div>
          <button class="btn btn-subtle btn-sm" onclick="splitStoryline()">拆成独立任务</button>
        </div>
      ` : ''}

      <!-- Clean Story Overview Card (auto-saves on blur) -->
      <section class="card stack-md">
        <div class="row-between">
          <span class="muted" style="font-size:11.5px;">故事梗概 · 预计成片 <span class="mono">${fmtTime(b.project.est_duration)}</span></span>
          <div class="row">
            <button class="btn btn-subtle btn-sm" onclick="copyHandoff('story')">${vcIcon('copy', 12)} 发给 AI 优化</button>
            <button class="btn btn-primary btn-sm" onclick="switchTab('effects')">下一步：选效果 ${vcIcon('arrowRight', 12)}</button>
          </div>
        </div>

        <div>
          <input class="story-title-input" value="${esc(story.title)}" placeholder="成片标题" onblur="onStoryFieldBlur('title', this.value)" />
          <input class="story-hook-input" value="${esc(story.hook)}" placeholder="一句话开场钩子（点击直接输入，失焦自动保存）" onblur="onStoryFieldBlur('hook', this.value)" />
        </div>

        ${sections.length > 0 ? `
          <div class="stack-sm" style="padding-top:6px;">
            ${sections.map(sec => `
              <div style="padding:10px 14px;background:var(--subtle);border-radius:var(--r-md);">
                <div class="row-between" style="margin-bottom:4px;">
                  <span style="font-weight:600;font-size:12.5px;">${esc(sec.name)}</span>
                  ${sec.range ? `<span class="mono dim" style="font-size:11px;">${esc(sec.range)}</span>` : ''}
                </div>
                ${(sec.bullets || []).map(bl => `<div class="muted" style="font-size:12px;line-height:1.6;">· ${esc(bl)}</div>`).join('')}
              </div>
            `).join('')}
          </div>
        ` : `<div class="muted" style="font-size:13px;line-height:1.7;">${esc(story.synopsis)}</div>`}
      </section>

      <!-- Clean Shot Stream -->
      <section class="stack-sm">
        <div class="row-between">
          <span style="font-weight:600;">分镜方案（点缩略图直接播原片）</span>
          <span class="muted mono" style="font-size:11.5px;">${ledger.length ? `保留 ${ledger.filter(r => r.keep).length} / ${ledger.length} 条` : `共 ${beats.filter(x => !x.disabled).length} 镜`}</span>
        </div>

        ${ledger.length > 0 ? ledger.map((row, idx) => {
          const relV = `library/materials/${batchName}/${row.filename}`;
          return `
            <div class="shot-row ${row.keep ? '' : 'dropped'}">
              <input type="checkbox" ${row.keep ? 'checked' : ''} onchange="toggleLedgerKeep(${idx}, this.checked)" title="保留或跳过此片段" />
              <div class="shot-thumb" onclick="openVideoModal('${esc(row.filename)}','${esc(relV)}')">
                <img loading="lazy" src="/api/thumb?batch=${encodeURIComponent(batchName)}&file=${encodeURIComponent(row.filename)}&slot=1" alt="${esc(row.filename)}" />
                <span class="shot-thumb-play">${vcIcon('play', 13)}</span>
              </div>
              <div style="flex:1;min-width:0;">
                <div class="row" style="gap:8px;">
                  <span class="mono" style="font-weight:600;font-size:12px;">${esc(row.filename)}</span>
                  <span class="mono dim" style="font-size:11px;">${esc(row.duration_str || (row.duration + 's'))}</span>
                  <span class="dim" style="font-size:11px;">${esc(row.clip_type)}</span>
                </div>
                <div class="truncate" style="font-size:12.5px;margin-top:2px;">${esc(row.visual || row.dialogue || row.advice)}</div>
                ${row.advice ? `<div class="muted truncate" style="font-size:11.5px;">${esc(row.advice)}</div>` : ''}
              </div>
            </div>
          `;
        }).join('') : beats.map((bt, bi) => {
          const relV = getBeatSrcRel(bt);
          const fname = (bt.src || '').split('/').pop();
          return `
            <div class="shot-row ${bt.disabled ? 'dropped' : ''}">
              <span class="mono dim" style="width:28px;font-size:11px;">#${bi + 1}</span>
              <div class="shot-thumb" onclick="openVideoModal('#${bi + 1} ${esc(fname)}','${esc(relV)}')">
                <img loading="lazy" src="/api/frame?video=${encodeURIComponent(relV)}&sec=${Number(bt.in || 0).toFixed(2)}&rotate_180=${bt.rotate_180 ? 1 : 0}&grid=0" alt="${esc(fname)}" />
                <span class="shot-thumb-play">${vcIcon('play', 13)}</span>
              </div>
              <div style="flex:1;min-width:0;">
                <div class="row" style="gap:8px;">
                  <span class="mono" style="font-weight:600;font-size:12px;">${esc(fname)}</span>
                  <span class="mono dim" style="font-size:11px;">${Number(bt.in || 0).toFixed(1)}s–${Number(bt.out || 0).toFixed(1)}s · ${Number(bt.speed || 1)}x</span>
                  ${bt.chapter ? `<span class="dim" style="font-size:11px;">${esc(bt.chapter)}</span>` : ''}
                </div>
                <div class="truncate" style="font-size:12.5px;margin-top:2px;">${esc(bt.note || '正片镜头')}</div>
              </div>
            </div>
          `;
        }).join('')}
      </section>
    </div>
  `;
}

async function generateBasicPlan() {
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/story/generate`, {});
    renderAll();
    VCApi.toast('已生成基础故事与分镜方案', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function pickStoryline(idx) {
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/storylines/select`, { index: idx });
    renderAll();
    VCApi.toast(`已切换至：${state.bundle.story.title}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function splitStoryline() {
  const sl = (state.bundle?.story?.storylines || [])[state.bundle?.story?.active_storyline_idx || 0];
  const name = prompt('输入新任务名称：', `${state.projectId}_${sl?.id || 'line'}`);
  if (!name || !name.trim()) return;
  try {
    const nb = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/storylines/split`, {
      index: state.bundle.story.active_storyline_idx || 0,
      new_project_name: name.trim(),
    });
    await syncWorkspace(false);
    await selectTask(nb.project.id, { tab: 'plan' });
    VCApi.toast(`已拆出独立任务：${nb.story.title}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function onStoryFieldBlur(field, val) {
  if (state.bundle.story[field] === val) return;
  state.bundle.story[field] = val;
  await autoSaveStory();
}

async function toggleLedgerKeep(idx, keep) {
  state.bundle.story.ledger[idx].keep = keep;
  renderView();
  await autoSaveStory();
}

async function autoSaveStory() {
  const b = state.bundle;
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/story`, {
      title: b.story.title,
      hook: b.story.hook,
      synopsis: b.story.synopsis,
      acts: b.story.acts,
      sections: b.story.sections,
      ledger: b.story.ledger,
      editing_notes: b.story.editing_notes,
      dropped_clips: b.story.dropped_clips,
      template_id: b.project.template_id,
    });
    renderTaskRail();
    renderTopBar();
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

// ---------------- VIEW 3: 5-CATEGORY EFFECTS & LIVE BEFORE/AFTER COMPARISON ----------------

const EFFECT_CATEGORIES = [
  { id: 'subtitle', label: '1. 字幕特效' },
  { id: 'color', label: '2. 画面调色' },
  { id: 'beauty', label: '3. 人物美颜' },
  { id: 'spotlight', label: '4. 高光特写' },
  { id: 'motion', label: '5. 包装与音乐' },
];

function pickPreviewBeat(enabledBeats) {
  if (!enabledBeats.length) return { idx: -1, beat: null };
  if (state.previewBeatIdx >= 0 && state.previewBeatIdx < enabledBeats.length) {
    return { idx: state.previewBeatIdx, beat: enabledBeats[state.previewBeatIdx] };
  }
  // Prefer a portrait talking shot (non-hook, keep_audio) so color/beauty/spotlight comparisons look meaningful
  const talkIdx = enabledBeats.findIndex(bt => bt.role !== 'hook' && bt.keep_audio !== false);
  const idx = talkIdx >= 0 ? talkIdx : 0;
  state.previewBeatIdx = idx;
  return { idx, beat: enabledBeats[idx] };
}

function pickPreviewTarget(enabledBeats) {
  if (enabledBeats.length) {
    const { idx, beat } = pickPreviewBeat(enabledBeats);
    if (beat) {
      return {
        idx,
        video: getBeatSrcRel(beat),
        sec: ((Number(beat.in || 0) + Number(beat.out || 2)) / 2).toFixed(2),
        rotate_180: Boolean(beat.rotate_180),
        beat,
      };
    }
  }
  const clips = state.batchData?.clips || [];
  if (clips.length) {
    const clip = clips.find(c => (c.full_text || '').trim().length > 0) || clips[0];
    const sec = Math.min(2.0, Math.max(0.5, Number(clip.duration || 4) / 2)).toFixed(2);
    return {
      idx: -1,
      video: clip.rel_path,
      sec,
      rotate_180: Boolean(clip.rotate_180),
      beat: null,
    };
  }
  const fallbackVideo = state.bundle?.project?.final_mp4_rel || state.bundle?.project?.base_mp4_rel || '';
  if (fallbackVideo) {
    return {
      idx: -1,
      video: fallbackVideo,
      sec: '5.00',
      rotate_180: false,
      beat: null,
    };
  }
  return null;
}

function buildEffectFrameUrl(target, opts = {}) {
  if (!target) return '';
  const rel = target.video || getBeatSrcRel(target);
  if (!rel) return '';
  const mid = target.sec || ((Number(target.in || 0) + Number(target.out || 2)) / 2).toFixed(2);
  const q = new URLSearchParams({
    video: rel,
    sec: mid,
    rotate_180: target.rotate_180 ? '1' : '0',
    color: opts.color || 'raw',
    beauty: opts.beauty || 'none',
    spotlight: opts.spotlight || 'none',
  });
  return `/api/effect-frame?${q.toString()}`;
}

function buildFallbackFrameUrl(target) {
  if (!target) return '';
  const rel = target.video || getBeatSrcRel(target);
  if (!rel) return '';
  const mid = target.sec || ((Number(target.in || 0) + Number(target.out || 2)) / 2).toFixed(2);
  const q = new URLSearchParams({
    video: rel,
    sec: mid,
    rotate_180: target.rotate_180 ? '1' : '0',
  });
  return `/api/frame?${q.toString()}`;
}

function renderEffectsView() {
  const b = state.bundle;
  const vis = b.visual;
  const ov = vis.overlays || {};
  const audio = b.audio;
  const ws = state.workspace || {};
  const subStyles = ws.subtitle_styles || [];
  const colors = ws.color_profiles || [];
  const beauties = ws.beauty_presets || [];
  const spotlights = ws.spotlight_presets || [];
  const motions = ws.motion_presets || [];
  const bgms = ws.bgms || [];
  const cmpAssets = ws.compare_assets || {};

  const activeSub = subStyles.find(x => x.id === (vis.subtitle_style || 's4_variety')) || subStyles[0] || { id: 's4_variety', name: 'S4 综艺圆体' };
  const activeColor = colors.find(x => x.id === vis.color_profile) || colors[0] || { id: 'c4_vivid', name: 'C4 鲜活通透' };
  const activeBeauty = beauties.find(x => x.id === (vis.beauty_mode || 'none')) || beauties[0] || { id: 'none', name: '关闭美颜' };
  const activeSpot = spotlights.find(x => x.id === (vis.spotlight_mode || 'zoom_145')) || spotlights[0] || { id: 'zoom_145', name: '1.45x 推近' };
  const activeMotion = motions.find(x => x.id === (vis.motion_preset || 'v1_minimal')) || motions[0] || { id: 'v1_minimal', accent: '#B85A17', name: 'V1 克制实用' };

  const enabledBeats = (b.script?.beats || []).filter(bt => !bt.disabled);
  const pvTarget = pickPreviewTarget(enabledBeats);
  const pvIdx = pvTarget ? pvTarget.idx : -1;
  const cat = state.effectCategory || 'color';

  // Compute exact Before & After real FFmpeg frame URLs + labels based on active category
  let beforeLabel = '原片';
  let afterLabel = '效果';
  let beforeUrl = buildEffectFrameUrl(pvTarget, { color: 'raw', beauty: 'none', spotlight: 'none' });
  let afterUrl = beforeUrl;
  let showSubAfter = false;
  let showMotionAfter = false;

  if (cat === 'color') {
    beforeLabel = '原片未调色';
    afterLabel = activeColor.name.replace('（默认）', '');
    beforeUrl = buildEffectFrameUrl(pvTarget, { color: 'raw' });
    afterUrl = buildEffectFrameUrl(pvTarget, { color: activeColor.id });
  } else if (cat === 'beauty') {
    beforeLabel = '原画人像';
    afterLabel = activeBeauty.id === 'none' ? '关闭美颜' : activeBeauty.name.replace('（推荐）', '');
    beforeUrl = buildEffectFrameUrl(pvTarget, { color: 'raw', beauty: 'none' });
    afterUrl = buildEffectFrameUrl(pvTarget, { color: 'raw', beauty: activeBeauty.id });
  } else if (cat === 'spotlight') {
    beforeLabel = '常规景别';
    afterLabel = activeSpot.id === 'none' ? '常规景别' : activeSpot.name;
    beforeUrl = buildEffectFrameUrl(pvTarget, { color: activeColor.id, spotlight: 'none' });
    afterUrl = buildEffectFrameUrl(pvTarget, { color: activeColor.id, spotlight: activeSpot.id });
  } else if (cat === 'subtitle') {
    beforeLabel = '无字幕原画';
    afterLabel = activeSub.name.replace('（默认）', '');
    beforeUrl = buildEffectFrameUrl(pvTarget, { color: activeColor.id });
    afterUrl = beforeUrl;
    showSubAfter = true;
  } else {
    beforeLabel = '纯净底片';
    afterLabel = activeMotion.name.replace('（推荐默认）', '');
    beforeUrl = buildEffectFrameUrl(pvTarget, { color: activeColor.id });
    afterUrl = beforeUrl;
    showMotionAfter = true;
  }

  const subClsMap = { s4_variety: 'sub-s4', k6_bold_pop: 'sub-k6', s3_frosted_gold: 'sub-s3', default: 'sub-default' };
  const richCap = (b.captions || []).find(c => (c.text || '').trim().length >= 6);
  const sampleSubLine = richCap?.text || '居然这么顺滑，一眼看懂';
  const catAsset = cmpAssets[cat] || {};
  const hasRealLabCompare = Boolean(catAsset.video_rel || catAsset.board_rel || (cat === 'motion' && (ws.lab_demos || []).length));

  const ovChips = [
    ['intro', '透明片头'],
    ['checkin', '地点打卡'],
    ['itemTag', '物品标签'],
    ['sticker', '吐槽贴纸'],
    ['progress', '顶部进度线'],
    ['outro', '透明片尾'],
  ];

  const isProducing = state.activeTask && state.activeTask.status === 'running';
  const hasFinal = Boolean(b.project.final_mp4_rel);
  const split = state.compareSplit;
  const fallbackFrameUrl = buildFallbackFrameUrl(pvTarget);
  const backendStale = !Array.isArray(ws.beauty_presets) || !ws.beauty_presets.length;

  // Render ONLY the currently selected category options on the left (clean & zero scroll fatigue)
  let categoryBodyHtml = '';
  if (cat === 'subtitle') {
    categoryBodyHtml = `
      <div class="choice-grid">
        ${subStyles.map(s => {
          const sel = (vis.subtitle_style || 's4_variety') === s.id;
          return `
            <button class="choice-card ${sel ? 'selected' : ''}" onclick="setEffectField('subtitle_style','${esc(s.id)}')">
              <div class="row-between">
                <span style="font-weight:600;font-size:12.5px;">${esc(s.name.replace('（默认）', ''))}</span>
                <span class="dim" style="font-size:10.5px;">${esc(s.tag || '')}</span>
              </div>
              <div class="muted" style="font-size:11.5px;margin-top:5px;line-height:1.45;">${esc(s.desc)}</div>
            </button>
          `;
        }).join('')}
      </div>
    `;
  } else if (cat === 'color') {
    categoryBodyHtml = `
      <div class="choice-grid">
        ${colors.map(c => {
          const sel = vis.color_profile === c.id;
          return `
            <button class="choice-card ${sel ? 'selected' : ''}" onclick="setEffectField('color_profile','${esc(c.id)}')">
              <div class="row" style="gap:7px;">
                <span class="swatch-dot" style="background:${esc(c.swatch || '#B85A17')};"></span>
                <span style="font-weight:600;font-size:12.5px;">${esc(c.name.replace('（默认）', ''))}</span>
              </div>
              <div class="muted" style="font-size:11.5px;margin-top:5px;line-height:1.45;">${esc(c.desc)}</div>
            </button>
          `;
        }).join('')}
      </div>
    `;
  } else if (cat === 'beauty') {
    categoryBodyHtml = `
      <div class="choice-grid">
        ${beauties.map(bt => {
          const sel = (vis.beauty_mode || 'none') === bt.id;
          return `
            <button class="choice-card ${sel ? 'selected' : ''}" onclick="setEffectField('beauty_mode','${esc(bt.id)}')">
              <div class="row-between">
                <span style="font-weight:600;font-size:12.5px;">${esc(bt.name.replace('（推荐）', ''))}</span>
                <span class="dim" style="font-size:10.5px;">${esc(bt.tag || '')}</span>
              </div>
              <div class="muted" style="font-size:11.5px;margin-top:5px;line-height:1.45;">${esc(bt.desc)}</div>
            </button>
          `;
        }).join('')}
      </div>
    `;
  } else if (cat === 'spotlight') {
    categoryBodyHtml = `
      <div class="choice-grid">
        ${spotlights.map(sp => {
          const sel = (vis.spotlight_mode || 'zoom_145') === sp.id;
          return `
            <button class="choice-card ${sel ? 'selected' : ''}" onclick="setEffectField('spotlight_mode','${esc(sp.id)}')">
              <div class="row-between">
                <span style="font-weight:600;font-size:12.5px;">${esc(sp.name)}</span>
                <span class="dim" style="font-size:10.5px;">${esc(sp.tag || '')}</span>
              </div>
              <div class="muted" style="font-size:11.5px;margin-top:5px;line-height:1.45;">${esc(sp.desc)}</div>
            </button>
          `;
        }).join('')}
      </div>
    `;
  } else {
    categoryBodyHtml = `
      <div class="stack-md">
        <div class="choice-grid">
          ${motions.map(m => {
            const sel = (vis.motion_preset || 'v1_minimal') === m.id;
            return `
              <button class="choice-card ${sel ? 'selected' : ''}" onclick="setEffectField('motion_preset','${esc(m.id)}')">
                <div class="row-between">
                  <div class="row" style="gap:7px;">
                    <span class="swatch-dot" style="background:${esc(m.accent)};"></span>
                    <span style="font-weight:600;font-size:12.5px;">${esc(m.name.replace('（推荐默认）', ''))}</span>
                  </div>
                  <span class="dim" style="font-size:10.5px;">${esc(m.tag)}</span>
                </div>
                <div class="muted" style="font-size:11px;margin-top:4px;line-height:1.45;">${esc(m.desc)}</div>
              </button>
            `;
          }).join('')}
        </div>
        <div class="row">
          ${ovChips.map(([k, lbl]) => `
            <button class="toggle-chip ${ov[k] ? 'on' : ''}" onclick="toggleOverlayChip('${k}')">
              ${ov[k] ? vcIcon('check', 11) : ''} ${lbl}
            </button>
          `).join('')}
        </div>
        <div class="stack-sm" style="padding-top:6px;border-top:1px solid var(--border);">
          <div class="row-between">
            <span style="font-weight:600;font-size:12.5px;">背景音乐（自动压低人声段）</span>
          </div>
          <select class="select" onchange="setBgmPath(this.value)">
            <option value="">不添加背景音乐</option>
            ${bgms.map(m => `<option value="${esc(m.rel_path)}" ${(audio.bgm_path === m.rel_path || (audio.bgm_path || '').endsWith('/' + m.name)) ? 'selected' : ''}>${esc(m.name)}（${m.duration}s）</option>`).join('')}
          </select>
          ${audio.bgm_path ? `<audio controls style="width:100%;height:30px;" src="/api/media?path=${encodeURIComponent(audio.bgm_path)}"></audio>` : ''}
        </div>
      </div>
    `;
  }

  return `
    <div class="container-lg effects-grid">
      <!-- Left: Crisp 5-Category Selector + Active Summary -->
      <div class="stack-md">
        <section class="card stack-md">
          <div class="eff-tabs">
            ${EFFECT_CATEGORIES.map(ec => `
              <button class="eff-tab ${cat === ec.id ? 'active' : ''}" onclick="setEffectCategory('${ec.id}')">${ec.label}</button>
            `).join('')}
          </div>

          <div class="row-between">
            <span class="muted" style="font-size:12px;">点击任意模板，右侧立即呈现真实前后对比图（自动保存）</span>
            ${hasRealLabCompare ? `<button class="btn btn-subtle btn-sm" onclick="openCategoryLabCompare('${cat}')">${vcIcon('play', 11)} 看实拍多方案对比</button>` : ''}
          </div>

          ${categoryBodyHtml}
        </section>

        <!-- Quiet Active Selection Summary -->
        <div class="eff-summary-row">
          <button class="eff-summary-pill" onclick="setEffectCategory('subtitle')">字幕：<strong>${esc(activeSub.name.replace('（默认）', ''))}</strong></button>
          <button class="eff-summary-pill" onclick="setEffectCategory('color')">调色：<strong>${esc(activeColor.name.replace('（默认）', ''))}</strong></button>
          <button class="eff-summary-pill" onclick="setEffectCategory('beauty')">美颜：<strong>${esc(activeBeauty.name.replace('（推荐）', ''))}</strong></button>
          <button class="eff-summary-pill" onclick="setEffectCategory('spotlight')">特写：<strong>${esc(activeSpot.name)}</strong></button>
          <button class="eff-summary-pill" onclick="setEffectCategory('motion')">包装：<strong>${esc(activeMotion.name.replace('（推荐默认）', ''))}</strong></button>
        </div>
      </div>

      <!-- Right: Real Interactive Before/After Comparison + One-Click Produce -->
      <aside class="card stack-md" style="position:sticky;top:0;">
        <div class="row-between">
          <span style="font-weight:600;font-size:12.5px;">前后效果对比</span>
          ${enabledBeats.length > 1 ? `
            <select class="select" style="width:155px;padding:4px 8px;font-size:11px;" onchange="changePreviewBeat(this.value)" title="切换对比参考镜头">
              ${enabledBeats.slice(0, 30).map((bt, bi) => `<option value="${bi}" ${bi === pvIdx ? 'selected' : ''}>#${bi + 1} ${esc((bt.src || '').split('/').pop())}</option>`).join('')}
            </select>
          ` : ''}
        </div>

        <!-- Draggable Split Comparison Canvas -->
        <div class="compare-stage">
          <!-- AFTER layer (Right side / full background) -->
          <div class="compare-layer">
            ${afterUrl ? `<img src="${afterUrl}" alt="效果后" onerror="onCompareImgError(this,'${esc(fallbackFrameUrl)}')" />` : ''}
            ${showSubAfter ? `
              <div class="sub-preview-wrap">
                <span class="${subClsMap[activeSub.id] || 'sub-s4'}">${esc(sampleSubLine)}</span>
              </div>
            ` : ''}
            ${showMotionAfter ? `
              ${ov.progress ? `<div style="position:absolute;top:0;left:0;right:0;height:4px;background:rgba(255,255,255,0.25);z-index:4;"><div style="width:62%;height:100%;background:${esc(activeMotion.accent)};"></div></div>` : ''}
              ${ov.checkin ? `<div style="position:absolute;top:38px;left:12px;padding:3px 8px;border-radius:5px;background:rgba(0,0,0,0.52);color:#fff;font-size:10px;border-left:2px solid ${esc(activeMotion.accent)};z-index:4;">时间地点打卡</div>` : ''}
              ${ov.sticker ? '<div style="position:absolute;left:50%;transform:translateX(-50%) rotate(-2deg);top:76px;padding:3px 8px;border-radius:6px;background:#FEF08A;border:1.5px solid #3B2314;color:#1F1915;font-weight:700;font-size:10px;white-space:nowrap;z-index:4;">高光吐槽贴纸</div>' : ''}
              ${ov.intro ? `<div style="position:absolute;top:126px;left:14px;right:14px;text-align:center;color:#fff;font-weight:700;font-size:13px;text-shadow:0 2px 8px rgba(0,0,0,0.75);z-index:4;">${esc(vis.intro_title || b.story.title)}</div>` : ''}
              ${ov.itemTag ? `<div style="position:absolute;right:10px;top:50%;padding:4px 8px;border-radius:5px;background:rgba(0,0,0,0.52);border-left:2px solid ${esc(activeMotion.accent)};color:#fff;font-size:10px;z-index:4;">物品标签</div>` : ''}
            ` : ''}
          </div>

          <!-- BEFORE layer (Left clipped side) -->
          <div id="compareBeforeLayer" class="compare-layer" style="clip-path:inset(0 ${100 - split}% 0 0);">
            ${beforeUrl ? `<img src="${beforeUrl}" alt="原片对比" onerror="onCompareImgError(this,'${esc(fallbackFrameUrl)}')" />` : ''}
          </div>

          <!-- Labels & Drag Handle -->
          <span class="compare-badge left">${esc(beforeLabel)}</span>
          <span class="compare-badge right">${esc(afterLabel)}</span>
          <div id="compareDivider" class="compare-divider" style="left:${split}%;">
            <div class="compare-knob">&lt;&gt;</div>
          </div>
          <input class="compare-range" type="range" min="5" max="95" value="${split}" oninput="onCompareSlide(this.value)" aria-label="拖动对比前后效果" />
        </div>

        <div id="compareStaleNotice" style="${backendStale ? '' : 'display:none;'}padding:8px 10px;border-radius:8px;background:#FEF3C7;color:#92400E;font-size:11.5px;line-height:1.5;">
          检测到本地后台服务还是旧进程（尚未加载新版效果对比接口）。请在终端按 Ctrl+C 停止旧服务，重新运行 <code>.venv/bin/python -m vlogcraft ui --port 8765</code> 后刷新页面。
        </div>

        <div class="dim" style="text-align:center;font-size:11px;">左右拖动中间滑块，实时对比原片与效果</div>

        ${isProducing ? `
          <div class="stack-sm">
            <div class="row-between" style="font-size:12px;">
              <span style="font-weight:600;">${esc(state.activeTask.step || '正在出片...')}</span>
              <span class="mono muted">${state.activeTask.progress || 0}%</span>
            </div>
            <div class="progress-track"><div class="progress-fill" style="width:${state.activeTask.progress || 0}%"></div></div>
          </div>
        ` : `
          <div class="stack-sm">
            <button class="btn btn-primary" style="width:100%;padding:11px;" onclick="startProduce(false)" ${enabledBeats.length === 0 ? 'disabled' : ''}>
              ${vcIcon('film', 14)} 一键生成高清成片 (1080p)
            </button>
            <button class="btn btn-ghost btn-sm" style="width:100%;" onclick="startProduce(true)" ${enabledBeats.length === 0 ? 'disabled' : ''}>
              快速出 540p 预览版
            </button>
            ${hasFinal ? `
              <button class="btn btn-subtle btn-sm" style="width:100%;" onclick="switchTab('review')">
                已有成片，直接去审片 ${vcIcon('arrowRight', 12)}
              </button>
            ` : ''}
          </div>
        `}
      </aside>
    </div>
  `;
}

function setEffectCategory(cat) {
  state.effectCategory = cat;
  renderView();
}

function changePreviewBeat(idxStr) {
  state.previewBeatIdx = parseInt(idxStr, 10);
  renderView();
}

function onCompareSlide(val) {
  const pct = Math.max(5, Math.min(95, Number(val) || 50));
  state.compareSplit = pct;
  const beforeEl = document.getElementById('compareBeforeLayer');
  const divEl = document.getElementById('compareDivider');
  if (beforeEl) beforeEl.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
  if (divEl) divEl.style.left = `${pct}%`;
}

function onCompareImgError(imgEl, fallbackUrl) {
  if (!imgEl) return;
  imgEl.onerror = null;
  if (fallbackUrl && !imgEl.dataset.fallbackUsed) {
    imgEl.dataset.fallbackUsed = '1';
    imgEl.src = fallbackUrl;
  }
  const notice = document.getElementById('compareStaleNotice');
  if (notice) notice.style.display = 'block';
}

async function autoSavePackaging() {
  try {
    await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/audio`, {
      bgm_path: state.bundle.audio.bgm_path || '',
      gain_db: state.bundle.audio.gain_db ?? -9.5,
      speech_gain_db: state.bundle.audio.speech_gain_db ?? -23.0,
    });
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/visual`, state.bundle.visual);
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

async function setEffectField(field, value) {
  state.bundle.visual[field] = value;
  renderView();
  await autoSavePackaging();
}

async function toggleOverlayChip(key) {
  state.bundle.visual.overlays[key] = !state.bundle.visual.overlays[key];
  renderView();
  await autoSavePackaging();
}

async function setBgmPath(rel) {
  state.bundle.audio.bgm_path = rel;
  renderView();
  await autoSavePackaging();
}

function openCategoryLabCompare(cat) {
  if (cat === 'motion') {
    openMotionDemosModal();
    return;
  }
  const asset = (state.workspace?.compare_assets || {})[cat] || {};
  const titleMap = {
    subtitle: '字幕四方案实拍对比图',
    color: '画面调色四方案实拍对比图',
    beauty: '人物美颜实拍前后对比视频',
    spotlight: '高光人物特写 4 风格对比',
  };
  if (asset.video_rel) {
    openVideoModal(titleMap[cat] || '实拍对比视频', asset.video_rel);
  } else if (asset.board_rel) {
    openImageModal(titleMap[cat] || '实拍对比展板', asset.board_rel);
  }
}

async function startProduce(preview = false) {
  await autoSavePackaging();
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/produce`, {
      preview,
      run_asr: true,
    });
    state.activeTask = res.task;
    setBgStatus(true, preview ? '正在生成预览...' : '正在高清出片...');
    renderView();
    VCApi.pollTask(
      res.task.id,
      t => { state.activeTask = t; setBgStatus(true, `${t.step || '出片中'} ${t.progress || 0}%`); if (state.activeTab === 'effects') renderView(); },
      async () => {
        state.activeTask = null;
        setBgStatus(false, '后台空闲');
        VCApi.toast('成片已就绪，已为您打开审片台', 'ok');
        await syncWorkspace(false);
        switchTab('review');
      },
      t => {
        state.activeTask = null;
        setBgStatus(false, '出片出错');
        VCApi.toast(t.error || '出片失败', 'error');
        renderView();
      }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

function openMotionDemosModal() {
  const demos = state.workspace?.lab_demos || [];
  openModal('动效四风格实拍对比', `
    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;">
      ${demos.map(d => `
        <div class="clip-tile" onclick="${d.video_rel ? `openVideoModal('${esc(d.label)} · 四风格对比','${esc(d.video_rel)}')` : ''}">
          <div class="clip-thumb">
            ${d.board_rel ? `<img src="/api/media?path=${encodeURIComponent(d.board_rel)}" alt="${esc(d.label)}" />` : ''}
          </div>
          <div class="clip-meta row-between">
            <span style="font-weight:600;font-size:12px;">${esc(d.label)}</span>
            ${vcIcon('play', 12)}
          </div>
        </div>
      `).join('')}
    </div>
  `);
}

// ---------------- VIEW 4: MINIMAL CINEMA REVIEW STUDIO ----------------

function renderReviewView() {
  const b = state.bundle;
  const tmap = state.timelineMap || { duration: b.project.est_duration || 0, segments: [], versions: b.versions || [] };
  const segs = tmap.segments || [];
  const totalDur = Math.max(0.1, Number(tmap.duration) || 0.1);
  const vers = tmap.versions?.length ? tmap.versions : (b.versions || []);
  const videoRel = state.activeVideoRel || tmap.video_rel || b.project.final_mp4_rel || b.project.base_mp4_rel || '';
  const reviews = b.reviews || [];
  const openCnt = reviews.filter(r => r.status !== 'resolved').length;
  const curSeg = segs[state.curSegIdx] || segs[0] || null;
  const d = state.draft;

  if (!videoRel) {
    return `
      <div class="container-md" style="padding-top:88px;text-align:center;">
        <div style="font-size:18px;font-weight:700;margin-bottom:8px;">当前任务还没有成片</div>
        <div class="muted" style="margin-bottom:20px;">去选好色调动效点一键出片，或等 AI 导演渲好后点右上角「刷新」。</div>
        <button class="btn btn-primary" onclick="switchTab('effects')">去选效果并出片</button>
      </div>
    `;
  }

  return `
    <div class="review-stage">
      <!-- Left Cinema & Clean Segment Bar -->
      <section class="cinema-pane">
        <div class="row-between">
          <div class="row">
            ${vers.length > 1 ? `
              <select class="select" style="width:170px;padding:5px 10px;font-size:12px;" onchange="switchVersion(this.value)">
                ${vers.map(v => `<option value="${esc(v.rel_path)}" ${v.rel_path === videoRel ? 'selected' : ''}>${esc(v.id)} · ${esc(v.label)}</option>`).join('')}
              </select>
            ` : `<span class="muted" style="font-size:12px;">${esc(vers[0]?.label || '当前成片')}</span>`}
          </div>
          <div class="row">
            <button class="btn btn-subtle btn-sm mono" onclick="cycleReviewSpeed()">${state.playbackRate}x</button>
            <button class="btn btn-subtle btn-sm" onclick="stepReviewSeg(-1)" title="上一镜">${vcIcon('skipBack', 12)}</button>
            <button class="btn btn-subtle btn-sm" onclick="stepReviewSeg(1)" title="下一镜">${vcIcon('skipForward', 12)}</button>
          </div>
        </div>

        <div class="cinema-box">
          <video id="reviewPlayer" controls preload="metadata" crossorigin="anonymous" src="/api/media?path=${encodeURIComponent(videoRel)}"></video>
        </div>

        <!-- Clean Segment Timeline -->
        <div>
          <div id="tlBar" class="timeline-bar">
            <div id="tlHead" class="tl-head" style="left:${Math.min(100, (state.curTime / totalDur) * 100)}%;"></div>
            ${segs.map((seg, si) => {
              const pct = Math.max(0.7, (seg.tl_dur / totalDur) * 100);
              return `<button class="tl-seg ${seg.keep_audio ? '' : 'broll'} ${si === state.curSegIdx ? 'active' : ''}" data-seg="${si}" style="width:${pct}%;" title="#${seg.beat_no} ${esc(seg.src)} (${fmtTime(seg.tl_start)})" onclick="seekReview(${seg.tl_start}, true)"></button>`;
            }).join('')}
          </div>

          ${reviews.some(r => r.scope !== 'global' && r.time_s != null) ? `
            <div class="tl-pins">
              ${reviews.filter(r => r.scope !== 'global' && r.time_s != null).map(r => {
                const left = Math.max(0.5, Math.min(99.5, (Number(r.time_s) / totalDur) * 100));
                return `<button class="tl-pin ${r.status === 'resolved' ? 'resolved' : ''}" style="left:${left}%;" title="${fmtTime(r.time_s)} ${esc(r.comment)}" onclick="seekReview(${Math.max(0, Number(r.time_s) - 0.8)}, true)"></button>`;
              }).join('')}
            </div>
          ` : ''}

          <div class="row-between" style="margin-top:8px;font-size:12px;">
            <div id="hudSeg" class="row truncate" style="gap:8px;flex:1;min-width:0;">
              ${curSeg ? `
                <span class="mono" style="font-weight:600;color:var(--accent);">#${curSeg.beat_no}</span>
                <span class="mono" style="font-weight:600;">${esc(curSeg.src)}</span>
                <span class="muted truncate">${esc(curSeg.caption_preview || curSeg.chapter || '')}</span>
              ` : '<span class="muted">点击时间轴色块快速跳镜</span>'}
            </div>
            <span id="hudTime" class="mono muted">${fmtTimeExact(state.curTime)} / ${fmtTimeExact(totalDur)}</span>
          </div>
        </div>
      </section>

      <!-- Right Clean Comment Thread -->
      <aside class="comments-pane">
        <div class="comments-head">
          <div class="row" style="gap:6px;">
            <span style="font-weight:600;font-size:13.5px;">审稿意见</span>
            ${openCnt > 0 ? `<span class="pill-count mono">${openCnt} 待改</span>` : '<span class="dim" style="font-size:11.5px;">全部已处理</span>'}
          </div>
          <div class="row" style="gap:4px;">
            <button class="btn btn-primary btn-sm" onclick="copyReviewHandoff()" ${openCnt === 0 ? 'disabled' : ''}>
              ${vcIcon('copy', 12)} 复制给 AI 修改
            </button>
            <a class="icon-btn" title="下载 Markdown" href="/api/projects/${encodeURIComponent(state.projectId)}/reviews/export" target="_blank">${vcIcon('download', 13)}</a>
          </div>
        </div>

        <div class="comments-list">
          ${reviews.length === 0 ? `
            <div class="muted" style="text-align:center;padding:56px 16px;font-size:12.5px;line-height:1.8;">
              看片时在下方直接打字回车，<br/>会自动记住当前秒数和对应镜头。
            </div>
          ` : reviews.map(r => {
            const isRes = r.status === 'resolved';
            return `
              <div class="comment-item ${isRes ? 'resolved' : ''}">
                <div class="row-between">
                  <div class="row" style="gap:6px;">
                    ${r.scope === 'global'
                      ? '<span class="muted" style="font-size:11px;font-weight:600;">整片意见</span>'
                      : `<button class="ts-btn mono" onclick="seekReview(${Math.max(0, Number(r.time_s) - 0.8)}, true)">${vcIcon('play', 9)} ${fmtTime(r.time_s)}</button>`}
                    ${r.beat_no ? `<span class="mono muted" style="font-size:11px;">#${r.beat_no} ${esc(r.src)}</span>` : ''}
                  </div>
                  <div class="row" style="gap:2px;">
                    <button class="icon-btn" title="${isRes ? '重新打开' : '标记已解决'}" onclick="toggleReviewStatus('${esc(r.id)}','${isRes ? 'open' : 'resolved'}')">${vcIcon('check', 13)}</button>
                    <button class="icon-btn" title="删除" onclick="deleteReview('${esc(r.id)}')">×</button>
                  </div>
                </div>
                <div style="display:flex;gap:10px;align-items:flex-start;">
                  ${r.snapshot_rel ? `<img class="comment-shot" src="/api/media?path=${encodeURIComponent(r.snapshot_rel)}" alt="截帧" onclick="openImageModal('截帧 ${fmtTime(r.time_s)}','${esc(r.snapshot_rel)}')" />` : ''}
                  <div style="flex:1;min-width:0;">
                    <div style="font-size:12.5px;line-height:1.55;">${esc(r.comment)}</div>
                    <div class="dim" style="font-size:11px;margin-top:3px;">${esc(r.category)}${r.caption_text ? ' · ' + esc(r.caption_text) : ''}</div>
                  </div>
                </div>
              </div>
            `;
          }).join('')}
        </div>

        <!-- Pinned Chat-Style Composer -->
        <div class="composer">
          <div class="composer-ctx">
            <span id="composerCtxLabel" class="mono" style="color:var(--accent);font-weight:600;">
              ${d.scope === 'global' ? '整片通用意见' : `${fmtTime(d.time_s)} · ${d.beat_no ? '#' + d.beat_no + ' ' + esc(d.src) : '当前时间点'}`}
            </span>
            <button class="btn btn-subtle btn-sm" style="padding:2px 6px;font-size:11px;" onclick="toggleDraftScope()">
              ${d.scope === 'global' ? '改回绑定片段' : '改为整片意见'}
            </button>
          </div>

          <div class="cat-row">
            ${QUICK_CATS.map(cat => `
              <button class="cat-tag ${d.category === cat ? 'active' : ''}" onclick="state.draft.category='${esc(cat)}';renderComposerCats()">${esc(cat)}</button>
            `).join('')}
          </div>

          <div style="display:flex;gap:8px;align-items:flex-end;">
            <textarea
              id="commentBox"
              class="textarea"
              rows="2"
              placeholder="播到哪里直接输入修改意见，按回车发送..."
              onfocus="lockReviewMoment(false)"
              oninput="state.draft.comment=this.value"
              onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();submitReview();}"
            >${esc(d.comment)}</textarea>
            <button class="btn btn-primary" style="height:40px;padding:0 14px;flex-shrink:0;" onclick="submitReview()">发送</button>
          </div>
        </div>
      </aside>
    </div>
  `;
}

function resetDraftToSegment(seg) {
  if (seg) {
    state.draft.time_s = seg.tl_start || 0;
    state.draft.beat_idx = seg.idx;
    state.draft.beat_no = seg.beat_no;
    state.draft.src = seg.src;
    state.draft.chapter = seg.chapter || '';
    state.draft.trim_range = `${seg.in_s}s-${seg.out_s}s`;
    state.draft.caption_text = seg.caption_preview || '';
  } else {
    state.draft.time_s = 0;
    state.draft.beat_idx = null;
    state.draft.beat_no = null;
    state.draft.src = '';
    state.draft.chapter = '';
    state.draft.trim_range = '';
    state.draft.caption_text = '';
  }
  state.draft.snapshot_b64 = '';
}

function findSegAt(t) {
  const segs = state.timelineMap?.segments || [];
  if (!segs.length) return { idx: -1, seg: null };
  for (let i = 0; i < segs.length; i++) {
    if (t >= segs[i].tl_start - 0.02 && t < segs[i].tl_end + 0.02) return { idx: i, seg: segs[i] };
  }
  const idx = t >= segs[segs.length - 1].tl_start ? segs.length - 1 : 0;
  return { idx, seg: segs[idx] };
}

function findCapAt(t) {
  const caps = state.timelineMap?.captions || state.bundle?.captions || [];
  const hit = caps.find(c => t >= Number(c.start) - 0.1 && t <= Number(c.end) + 0.15);
  return hit ? hit.text : '';
}

function bindReviewPlayer() {
  const v = document.getElementById('reviewPlayer');
  if (!v) return;
  v.playbackRate = state.playbackRate;

  const tick = () => {
    const t = Number(v.currentTime || 0);
    state.curTime = t;
    const dur = Math.max(0.1, Number(state.timelineMap?.duration || v.duration || 0.1));
    const { idx, seg } = findSegAt(t);
    const cap = findCapAt(t);

    const head = document.getElementById('tlHead');
    if (head) head.style.left = `${Math.min(100, (t / dur) * 100)}%`;

    const hudTime = document.getElementById('hudTime');
    if (hudTime) hudTime.textContent = `${fmtTimeExact(t)} / ${fmtTimeExact(dur)}`;

    if (idx !== state.curSegIdx) {
      state.curSegIdx = idx;
      const bar = document.getElementById('tlBar');
      if (bar) {
        bar.querySelectorAll('.tl-seg').forEach(el => el.classList.toggle('active', Number(el.dataset.seg) === idx));
      }
    }

    const hudSeg = document.getElementById('hudSeg');
    if (hudSeg && seg) {
      hudSeg.innerHTML = `
        <span class="mono" style="font-weight:600;color:var(--accent);">#${seg.beat_no}</span>
        <span class="mono" style="font-weight:600;">${esc(seg.src)}</span>
        <span class="muted truncate">${esc(cap || seg.caption_preview || seg.chapter || '')}</span>
      `;
    }

    // Keep unlocked composer context gently synced while scrubbing
    if (state.draft.scope === 'clip' && document.activeElement?.id !== 'commentBox') {
      state.draft.time_s = Number(t.toFixed(2));
      if (seg) {
        state.draft.beat_idx = idx;
        state.draft.beat_no = seg.beat_no;
        state.draft.src = seg.src;
        state.draft.chapter = seg.chapter || '';
        state.draft.trim_range = `${seg.in_s}s-${seg.out_s}s`;
        state.draft.caption_text = cap || seg.caption_preview || '';
      }
      const ctxEl = document.getElementById('composerCtxLabel');
      if (ctxEl) {
        ctxEl.textContent = `${fmtTime(t)} · ${seg ? '#' + seg.beat_no + ' ' + seg.src : '当前时间点'}`;
      }
    }
  };

  v.ontimeupdate = tick;
  v.onseeked = tick;
  v.onloadedmetadata = tick;
}

function captureFrame(v) {
  if (!v || !v.videoWidth || !v.videoHeight) return '';
  try {
    const scale = Math.min(1, 240 / v.videoWidth);
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(v.videoWidth * scale));
    c.height = Math.max(1, Math.round(v.videoHeight * scale));
    c.getContext('2d').drawImage(v, 0, 0, c.width, c.height);
    return c.toDataURL('image/jpeg', 0.76);
  } catch (_) {
    return '';
  }
}

function lockReviewMoment(shouldFocus = false) {
  const v = document.getElementById('reviewPlayer');
  if (v) {
    v.pause();
    const t = Number(v.currentTime || 0);
    const { idx, seg } = findSegAt(t);
    const cap = findCapAt(t);
    state.draft.time_s = Number(t.toFixed(2));
    state.draft.beat_idx = idx >= 0 ? idx : null;
    state.draft.beat_no = seg ? seg.beat_no : null;
    state.draft.src = seg ? seg.src : '';
    state.draft.chapter = seg ? seg.chapter : '';
    state.draft.trim_range = seg ? `${seg.in_s}s-${seg.out_s}s` : '';
    state.draft.caption_text = cap || (seg?.caption_preview || '');
    state.draft.snapshot_b64 = captureFrame(v);
    const ctxEl = document.getElementById('composerCtxLabel');
    if (ctxEl && state.draft.scope === 'clip') {
      ctxEl.textContent = `${fmtTime(t)} · ${seg ? '#' + seg.beat_no + ' ' + seg.src : '当前时间点'}`;
    }
  }
  if (shouldFocus) {
    const box = document.getElementById('commentBox');
    if (box) box.focus();
  }
}

function toggleDraftScope() {
  state.draft.scope = state.draft.scope === 'global' ? 'clip' : 'global';
  renderView();
}

function renderComposerCats() {
  document.querySelectorAll('.cat-tag').forEach(btn => {
    btn.classList.toggle('active', btn.textContent === state.draft.category);
  });
}

function seekReview(sec, play = false) {
  const v = document.getElementById('reviewPlayer');
  if (!v) return;
  v.currentTime = Math.max(0, Number(sec) || 0);
  if (play) v.play().catch(() => {});
}

function cycleReviewSpeed() {
  const rates = [1.0, 1.5, 0.75];
  const next = rates[(rates.indexOf(state.playbackRate) + 1) % rates.length];
  state.playbackRate = next;
  const v = document.getElementById('reviewPlayer');
  if (v) v.playbackRate = next;
  renderView();
}

function stepReviewSeg(delta) {
  const segs = state.timelineMap?.segments || [];
  if (!segs.length) return;
  const nxt = Math.max(0, Math.min(segs.length - 1, (state.curSegIdx >= 0 ? state.curSegIdx : 0) + delta));
  seekReview(segs[nxt].tl_start, true);
}

function switchVersion(rel) {
  state.activeVideoRel = rel;
  state.curTime = 0;
  renderView();
}

async function submitReview() {
  const text = (state.draft.comment || '').trim();
  if (!text) return;
  const d = state.draft;
  const curVer = (state.timelineMap?.versions || state.bundle?.versions || []).find(v => v.rel_path === state.activeVideoRel);
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/reviews`, {
      scope: d.scope,
      category: d.category,
      comment: text,
      time_s: d.time_s,
      version_id: curVer?.id || '',
      beat_idx: d.beat_idx,
      beat_no: d.beat_no,
      src: d.src,
      chapter: d.chapter,
      trim_range: d.trim_range,
      caption_text: d.caption_text,
      snapshot_b64: d.snapshot_b64,
    });
    state.bundle.reviews = res.reviews;
    const open = res.reviews.filter(r => r.status !== 'resolved').length;
    state.bundle.reviews_summary = { total: res.reviews.length, open, resolved: res.reviews.length - open };
    state.draft.comment = '';
    state.draft.snapshot_b64 = '';
    VCApi.toast('已记下这条审稿意见', 'ok');
    renderTaskRail();
    renderTopBar();
    renderView();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function toggleReviewStatus(id, status) {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/reviews/${encodeURIComponent(id)}/update`, { status });
    state.bundle.reviews = res.reviews;
    const open = res.reviews.filter(r => r.status !== 'resolved').length;
    state.bundle.reviews_summary = { total: res.reviews.length, open, resolved: res.reviews.length - open };
    renderTaskRail();
    renderTopBar();
    renderView();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function deleteReview(id) {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/reviews/${encodeURIComponent(id)}/delete`, {});
    state.bundle.reviews = res.reviews;
    const open = res.reviews.filter(r => r.status !== 'resolved').length;
    state.bundle.reviews_summary = { total: res.reviews.length, open, resolved: res.reviews.length - open };
    renderTaskRail();
    renderTopBar();
    renderView();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function copyReviewHandoff() {
  try {
    const res = await VCApi.get(`/api/projects/${encodeURIComponent(state.projectId)}/reviews/export?format=json`);
    const ok = await VCApi.copyText(res.markdown || '');
    if (ok) VCApi.toast('已复制审稿修改单，直接发给 AI 导演即可', 'ok');
    else openModal('复制以下修改单发给 AI 导演', `<textarea class="textarea mono" rows="12" readonly>${esc(res.markdown || '')}</textarea>`);
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function copyHandoff(stage = 'story') {
  try {
    const res = await VCApi.get(`/api/projects/${encodeURIComponent(state.projectId)}/handoff?stage=${encodeURIComponent(stage)}`);
    const ok = await VCApi.copyText(res.prompt || '');
    if (ok) VCApi.toast('已复制指令，直接发给本地 AI 导演即可', 'ok');
    else openModal('复制以下指令发给 AI 导演', `<textarea class="textarea mono" rows="10" readonly>${esc(res.prompt || '')}</textarea>`);
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- MODALS: NEW TASK, EXPORT & DELIVERY, BACKGROUND TASKS ----------------

function openNewTaskModal() {
  const tpls = state.workspace?.templates || [];
  openModal('新建剪辑任务', `
    <div class="stack-md">
      <div>
        <label class="label">任务名称</label>
        <input id="newTaskName" class="input" placeholder="例如：12月8日 探店日常" autofocus onkeydown="if(event.key==='Enter')confirmCreateTask()" />
      </div>
      <div>
        <label class="label">节奏风格</label>
        <select id="newTaskTpl" class="select">
          ${tpls.map(t => `<option value="${esc(t.id)}">${esc(t.name)}（平均 ${t.body_p50}s/镜）</option>`).join('')}
        </select>
      </div>
      <div>
        <label class="label">给 AI 导演的备注（可选）</label>
        <input id="newTaskNotes" class="input" placeholder="例如：突出人物反差与现场声音" onkeydown="if(event.key==='Enter')confirmCreateTask()" />
      </div>
      <div class="row-between" style="padding-top:6px;">
        <span class="dim" style="font-size:11.5px;">创建后可直接拖入视频素材</span>
        <button class="btn btn-primary" onclick="confirmCreateTask()">创建并添加素材</button>
      </div>
    </div>
  `);
  setTimeout(() => document.getElementById('newTaskName')?.focus(), 40);
}

async function confirmCreateTask() {
  const name = (document.getElementById('newTaskName')?.value || '').trim();
  const tpl = document.getElementById('newTaskTpl')?.value || 'laoma-vlog';
  const notes = (document.getElementById('newTaskNotes')?.value || '').trim();
  if (!name) return VCApi.toast('请输入任务名称', 'error');
  try {
    const bundle = await VCApi.post('/api/projects', {
      project_name: name,
      title: name,
      batch_name: '',
      template_id: tpl,
      notes,
    });
    closeModal();
    state.workspace = await VCApi.get('/api/workspace');
    await selectTask(bundle.project.id, { tab: 'footage' });
    VCApi.toast(`已创建任务：${bundle.story.title}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

function openExportModal() {
  const b = state.bundle;
  if (!b) return;
  const cover = b.cover || {};
  const beats = b.script?.beats || [];
  openModal('交付与导出', `
    <div class="stack-lg">
      <!-- JianYing -->
      <div class="row-between" style="padding:12px 14px;background:var(--subtle);border-radius:var(--r-md);">
        <div>
          <div style="font-weight:600;">剪映专业版草稿</div>
          <div class="muted" style="font-size:11.5px;">自动打包本地素材（macOS 沙盒零缺媒）</div>
        </div>
        <button class="btn btn-primary btn-sm" onclick="doExportJianYing()">${vcIcon('scissors', 12)} 一键导出</button>
      </div>

      <!-- Cover -->
      <div class="stack-sm" style="padding:14px;background:var(--subtle);border-radius:var(--r-md);">
        <div class="row-between">
          <span style="font-weight:600;">竖版封面（1080×1440）</span>
          <button class="btn btn-ghost btn-sm" onclick="doExportCover()">${vcIcon('download', 12)} 导出高清封面</button>
        </div>
        <input class="input" style="background:var(--surface);" value="${esc(cover.headline || b.story.title)}" placeholder="封面强钩子主标题" oninput="state.bundle.cover.headline=this.value;drawModalCover()" />
        <select class="select" style="background:var(--surface);" onchange="loadModalCoverFrame(this.value)">
          <option value="">选择封面底图镜头...</option>
          ${beats.map((bt, bi) => `<option value="${bi}" ${cover.top_frame === String(bi) ? 'selected' : ''}>#${bi + 1} ${esc((bt.src || '').split('/').pop())}</option>`).join('')}
        </select>
        <div style="display:flex;justify-content:center;padding-top:4px;">
          <canvas id="modalCoverCanvas" width="180" height="240" style="border-radius:8px;border:1px solid var(--border-strong);"></canvas>
        </div>
      </div>

      <!-- Quick Re-mux Subtitles -->
      <div class="row-between" style="padding:12px 14px;background:var(--subtle);border-radius:var(--r-md);">
        <div>
          <div style="font-weight:600;">重新识别字幕 / 重烧贴片</div>
          <div class="muted" style="font-size:11.5px;">当前共 ${(b.captions || []).length} 条字幕 · 跳过底片快速重烧</div>
        </div>
        <div class="row">
          <button class="btn btn-ghost btn-sm" onclick="quickRunAsr()">识别字幕</button>
          <button class="btn btn-ghost btn-sm" onclick="quickRemux()" ${!b.project.base_mp4_rel ? 'disabled' : ''}>仅重烧合片</button>
        </div>
      </div>
    </div>
  `);
  setTimeout(drawModalCover, 20);
}

async function doExportJianYing() {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/export-jianying`, {});
    VCApi.toast(`已导出剪映草稿：${res.draft_dir}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

function loadModalCoverFrame(biStr) {
  if (biStr === '') { state.coverImages.top = null; drawModalCover(); return; }
  const bt = state.bundle.script.beats[parseInt(biStr, 10)];
  if (!bt) return;
  state.bundle.cover.top_frame = biStr;
  const img = new Image();
  img.onload = () => { state.coverImages.top = img; drawModalCover(); };
  img.src = `/api/frame?video=${encodeURIComponent(getBeatSrcRel(bt))}&sec=${((Number(bt.in) + Number(bt.out)) / 2).toFixed(2)}&rotate_180=${bt.rotate_180 ? 1 : 0}&grid=0`;
}

function drawCover(canvas, safezone) {
  const W = canvas.width, H = canvas.height, s = W / 1080;
  const ctx = canvas.getContext('2d');
  const cov = state.bundle.cover || {};
  ctx.clearRect(0, 0, W, H);
  if (state.coverImages.top) {
    const img = state.coverImages.top;
    const ir = img.width / img.height, dr = W / H;
    let sx = 0, sy = 0, sw = img.width, sh = img.height;
    if (ir > dr) { sw = img.height * dr; sx = (img.width - sw) / 2; }
    else { sh = img.width / dr; sy = (img.height - sh) / 2; }
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, W, H);
  } else {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#2F2924'); g.addColorStop(1, '#6B3418');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
  ctx.fillStyle = 'rgba(20, 16, 13, 0.68)';
  ctx.beginPath();
  ctx.roundRect(96 * s, 480 * s, 888 * s, 360 * s, 30 * s);
  ctx.fill();
  ctx.textAlign = 'center';
  ctx.fillStyle = '#FFFFFF';
  ctx.font = `800 ${Math.round(62 * s)}px "PingFang SC", sans-serif`;
  const txt = cov.headline || state.bundle.story.title || '';
  const maxW = 800 * s, lines = [];
  let ln = '';
  for (const ch of txt) {
    if (ctx.measureText(ln + ch).width > maxW && ln) { lines.push(ln); ln = ch; }
    else ln += ch;
  }
  if (ln) lines.push(ln);
  lines.slice(0, 3).forEach((l, i) => ctx.fillText(l, W / 2, 620 * s + i * 80 * s));
  if (safezone) {
    ctx.strokeStyle = '#10B981'; ctx.lineWidth = Math.max(1.5, 4 * s);
    ctx.strokeRect(76 * s, 180 * s, 928 * s, 1080 * s);
  }
}

function drawModalCover() {
  const c = document.getElementById('modalCoverCanvas');
  if (c && state.bundle) drawCover(c, true);
}

async function doExportCover() {
  const c1 = document.createElement('canvas'); c1.width = 1080; c1.height = 1440; drawCover(c1, false);
  const c2 = document.createElement('canvas'); c2.width = 1080; c2.height = 1440; drawCover(c2, true);
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/cover`, {
      clean_png_b64: c1.toDataURL('image/png'),
      safezone_png_b64: c2.toDataURL('image/png'),
      meta: state.bundle.cover,
    });
    VCApi.toast('已导出 1080×1440 高清封面与安全区图', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function quickRunAsr() {
  closeModal();
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/captions/transcribe`, {});
    setBgStatus(true, '正在识别字幕...');
    VCApi.pollTask(
      res.task.id,
      t => setBgStatus(true, `${t.step || '识别中'} ${t.progress || 0}%`),
      async t => { setBgStatus(false, '后台空闲'); VCApi.toast(`已识别 ${t.result?.count || 0} 条字幕`, 'ok'); await syncWorkspace(false); },
      t => { setBgStatus(false, '后台空闲'); VCApi.toast(t.error || '识别失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function quickRemux() {
  closeModal();
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/mux`, {});
    setBgStatus(true, '正在重烧合片...');
    VCApi.pollTask(
      res.task.id,
      t => setBgStatus(true, `${t.step || '合片中'} ${t.progress || 0}%`),
      async () => { setBgStatus(false, '后台空闲'); VCApi.toast('已完成重烧合片', 'ok'); await syncWorkspace(false); switchTab('review'); },
      t => { setBgStatus(false, '后台空闲'); VCApi.toast(t.error || '合片失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function openTasksModal() {
  const tasks = await VCApi.get('/api/tasks').catch(() => []);
  openModal('后台任务进度', tasks.length === 0
    ? '<div class="muted" style="text-align:center;padding:24px;">暂无后台任务</div>'
    : tasks.map(t => `
      <div style="padding:12px;background:var(--subtle);border-radius:var(--r-md);" class="stack-sm">
        <div class="row-between">
          <span style="font-weight:600;">${esc(t.name)}</span>
          <span class="mono muted" style="font-size:11px;">${esc(t.status)} · ${t.progress || 0}%</span>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${t.progress || 0}%"></div></div>
        <div class="mono dim" style="font-size:11px;max-height:80px;overflow-y:auto;">${(t.logs || []).slice(-3).map(esc).join('<br>')}</div>
      </div>
    `).join(''));
}

function openModal(title, html) {
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('modalBody').innerHTML = html;
  document.getElementById('modalBackdrop').classList.remove('hidden');
  document.getElementById('appModal').classList.remove('hidden');
}

function openVideoModal(title, relPath) {
  openModal(title, `<video class="modal-video" controls autoplay src="/api/media?path=${encodeURIComponent(relPath)}"></video>`);
}

function openImageModal(title, relPath) {
  openModal(title, `<img src="/api/media?path=${encodeURIComponent(relPath)}" alt="${esc(title)}" style="width:100%;max-height:70vh;object-fit:contain;border-radius:8px;background:#141210;" />`);
}

function closeModal() {
  document.getElementById('modalBackdrop').classList.add('hidden');
  document.getElementById('appModal').classList.add('hidden');
  document.getElementById('modalBody').innerHTML = '';
}

window.addEventListener('DOMContentLoaded', initApp);
