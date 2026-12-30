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
  railCollapsed: false,
  taskQuery: '',
  planShotFilter: 'all', // 'all' | 'effects' | 'dialogue' | 'broll'
  reviewShotFilter: 'all', // 'all' | 'effects' | 'dialogue' | 'broll'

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

  // Global Reusable Effect & Motion Asset Library + New Global Centers
  viewMode: 'project', // 'project' | 'assets' | 'deliverables' | 'lexicon' | 'vault' | 'publish'
  lexiconAudioData: null,
  lexiconSubTab: 'lexicon',
  lexiconCatFilter: 'all',
  vaultData: null,
  vaultQuery: '',
  vaultCat: 'all',
  vaultBatch: 'all',
  vaultTag: '',
  publishBoardData: null,
  publishBoardTab: 'list',
  publishCalMonth: new Date().toISOString().slice(0, 7),
  deliverablesData: null,
  delivTier: 'final', // 'final' | 'all' | 'preview'
  delivCat: 'all', // 'all' | 'koubo' | 'vlog'
  delivOrder: 'desc', // 'desc' | 'asc'
  delivQuery: '',
  assetSubView: 'starter', // 'starter' | 'illustrations' | 'components'
  starterScene: 'all', // 'all' | 'people' | 'data' | 'tag' | 'flow' | 'coffee'
  illuGroup: 'all', // 'all' | 'coffee' | 'vlog' | 'general'
  assetGroup: 'all',
  assetStatus: 'all', // 'all' | 'approved' | 'candidate'
  assetQuery: '',

  // Review Studio
  reviewRightTab: 'effects', // 'effects' | 'captions' | 'shots' | 'comments'
  agentDispatch: null,
  agentBridge: null,
  agentDispatchModel: 'pro',
  agentReuseConv: true,
  captionFilter: 'all', // 'all' | 'shot' | 'over12'
  captionQuery: '',
  captionsDirty: false,
  curCapIdx: -1,
  editingEffKey: '', // `${beatIdx}_${effIdx}` when inline editing copy
  effectsDirty: false,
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
    replace_effect: null,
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
  document.getElementById('btnNewTask').innerHTML = `${vcIcon('plus', 14)} 新建剪辑任务`;
  const assetLibInner = document.getElementById('btnAssetLibInner');
  if (assetLibInner) assetLibInner.innerHTML = `${vcIcon('layers', 14)} 特效资产库`;
  const delivInner = document.getElementById('btnDeliverablesInner');
  if (delivInner) delivInner.innerHTML = `${vcIcon('film', 14)} 成片时间线`;
  const pubBoardInner = document.getElementById('btnPublishBoardInner');
  if (pubBoardInner) pubBoardInner.innerHTML = `${vcIcon('clock', 14)} 发布与复盘`;
  const vaultInner = document.getElementById('btnVaultInner');
  if (vaultInner) vaultInner.innerHTML = `${vcIcon('search', 14)} 素材检索库`;
  const lexInner = document.getElementById('btnLexiconInner');
  if (lexInner) lexInner.innerHTML = `${vcIcon('music', 14)} 词库与音频`;
  const collapseBtn = document.getElementById('btnCollapseRail');
  if (collapseBtn) collapseBtn.innerHTML = vcIcon('panelLeft', 15);
  const searchIcon = document.getElementById('railSearchIcon');
  if (searchIcon) searchIcon.innerHTML = vcIcon('search', 13);
  const cleanIcon = document.getElementById('cacheCleanIcon');
  if (cleanIcon) cleanIcon.innerHTML = vcIcon('sliders', 12);
  window.addEventListener('keydown', onKeyDown);

  try {
    state.workspace = await VCApi.get('/api/workspace');
    state.agentBridge = await VCApi.get('/api/agent-bridge').catch(() => null);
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
  if (state.viewMode !== 'project' || state.activeTab !== 'review') return;
  const tag = (evt.target?.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
  if (evt.key === 'n' || evt.key === 'N') {
    evt.preventDefault();
    setReviewRightTab('comments');
    setTimeout(() => lockReviewMoment(true), 20);
  } else if (evt.key === '[') {
    evt.preventDefault();
    stepReviewSeg(-1);
  } else if (evt.key === ']') {
    evt.preventDefault();
    stepReviewSeg(1);
  }
}

function toggleRailCollapsed() {
  state.railCollapsed = !state.railCollapsed;
  const shell = document.getElementById('appShell');
  if (shell) shell.classList.toggle('rail-collapsed', state.railCollapsed);
  renderTopBar();
}

function onTaskSearchInput(val) {
  state.taskQuery = val || '';
  renderTaskRail();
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
    state.viewMode = 'project';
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
    state.curCapIdx = -1;
    state.captionsDirty = false;
    state.agentDispatch = state.bundle.agent_dispatch || { status: 'idle' };
    if (typeof syncAgentDispatchStatus === 'function') {
      syncAgentDispatchStatus(pid, { rerenderPane: true });
    }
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
    state.agentBridge = await VCApi.get('/api/agent-bridge').catch(() => null);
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
  state.viewMode = 'project';
  state.activeTab = tabId;
  renderAll();
}

function openAssetLibrary(group = null) {
  if (group) state.assetGroup = group;
  state.viewMode = 'assets';
  renderAll();
}

async function openDeliverablesView(forceRefresh = false) {
  state.viewMode = 'deliverables';
  renderAll();
  if (!state.deliverablesData || forceRefresh) {
    try {
      state.deliverablesData = await VCApi.get('/api/deliverables');
      renderAll();
      if (forceRefresh) VCApi.toast('已刷新成片列表', 'ok');
    } catch (err) {
      VCApi.toast(`加载成片列表失败：${err.message}`, 'error');
    }
  }
}

function exitAssetLibrary() {
  state.viewMode = 'project';
  renderAll();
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
  const assetBtn = document.getElementById('btnAssetLib');
  const assetCnt = document.getElementById('assetLibCount');
  const totalBadge = document.getElementById('projectTotalBadge');
  if (assetBtn) assetBtn.classList.toggle('active', state.viewMode === 'assets');
  if (assetCnt) assetCnt.textContent = String(state.workspace?.effect_assets?.total || 0);
  const delivBtn = document.getElementById('btnDeliverables');
  const delivCnt = document.getElementById('deliverablesCount');
  if (delivBtn) delivBtn.classList.toggle('active', state.viewMode === 'deliverables');
  const pubBoardBtn = document.getElementById('btnPublishBoard');
  if (pubBoardBtn) pubBoardBtn.classList.toggle('active', state.viewMode === 'publish');
  const vaultBtn = document.getElementById('btnVault');
  if (vaultBtn) vaultBtn.classList.toggle('active', state.viewMode === 'vault');
  const lexBtn = document.getElementById('btnLexicon');
  if (lexBtn) lexBtn.classList.toggle('active', state.viewMode === 'lexicon');
  if (delivCnt) {
    const cnt = state.deliverablesData?.summary?.finals_count ?? state.workspace?.deliverables_summary?.finals_count ?? 0;
    delivCnt.textContent = String(cnt);
  }
  const projects = state.workspace?.projects || [];
  const archived = state.workspace?.archived_projects || [];
  if (totalBadge) totalBadge.textContent = `${projects.length} 项`;

  if (archBtn) {
    if (archived.length > 0) {
      archBtn.classList.remove('hidden');
      archBtn.textContent = state.showArchived ? `收起历史草稿 (${archived.length})` : `查看历史草稿 (${archived.length})`;
    } else {
      archBtn.classList.add('hidden');
    }
  }

  const baseList = state.showArchived ? [...projects, ...archived] : projects;
  const q = (state.taskQuery || '').trim().toLowerCase();
  const shown = q
    ? baseList.filter(p => `${p.title} ${p.id} ${p.date_short || ''} ${p.category_label || ''}`.toLowerCase().includes(q))
    : baseList;

  if (!shown.length) {
    listEl.innerHTML = `<div class="dim" style="padding:20px 10px;text-align:center;font-size:12px;">${q ? '没有匹配的项目' : '点击上方「新建剪辑任务」开始'}</div>`;
    return;
  }

  listEl.innerHTML = shown.map(p => {
    const active = state.viewMode === 'project' && p.id === state.projectId;
    let statusText = '待加素材';
    let dotCls = '';
    if (p.has_final) { statusText = '已出片'; dotCls = 'final'; }
    else if (p.has_base) { statusText = '已有底片'; dotCls = 'plan'; }
    else if (p.has_story) { statusText = '已有方案'; dotCls = 'plan'; }
    else if (p.material_clip_count > 0) { statusText = `${p.material_clip_count} 条素材`; }
    const durStr = p.est_duration > 0 ? ` · ${fmtTime(p.est_duration)}` : '';
    const catShort = p.category === 'vlog' ? 'Vlog' : '测评';

    return `
      <button class="task-item ${active ? 'active' : ''}" title="${esc(p.title)} (${esc(p.id)})" onclick="selectTask('${esc(p.id)}', { smartTab: true })">
        <div class="task-item-title">${esc(p.title)}</div>
        <div class="task-item-meta">
          <span class="task-meta-left">
            ${p.date_short ? `<span class="mono dim">${esc(p.date_short)}</span>` : ''}
            <span class="task-cat-tag ${p.category === 'vlog' ? 'vlog' : ''}">${catShort}</span>
            <span class="task-status-dot ${dotCls}"></span>
            <span class="truncate">${esc(statusText)}${esc(durStr)}</span>
          </span>
          ${p.open_review_count > 0 ? `<span class="pill-count mono">${p.open_review_count} 待改</span>` : ''}
        </div>
      </button>
    `;
  }).join('');
}

// ---------------- TOP BAR ----------------

async function openCurrentProjectPublishModal() {
  if (!state.projectId) return;
  if (!state.deliverablesData) {
    try {
      state.deliverablesData = await VCApi.get('/api/deliverables');
    } catch (err) {
      VCApi.toast(`加载发布文案失败：${err.message}`, 'error');
      return;
    }
  }
  const items = state.deliverablesData?.items || [];
  const hit = items.find(x => x.project_dir === state.projectId && x.tier === 'final')
    || items.find(x => x.project_dir === state.projectId);
  if (hit) {
    openDeliverablePublishModal(hit.rel_path, 'douyin');
  } else {
    openDeliverablesView();
  }
}

function renderTopBar() {
  const bar = document.getElementById('topBar');
  const expandBtn = state.railCollapsed
    ? `<button class="icon-btn" onclick="toggleRailCollapsed()" title="展开侧边栏">${vcIcon('panelLeft', 15)}</button>`
    : '';

  if (state.viewMode === 'deliverables') {
    const s = state.deliverablesData?.summary || state.workspace?.deliverables_summary || { finals_count: 0 };
    bar.innerHTML = `
      <div class="topbar-left">
        ${expandBtn}
        <span class="topbar-title">成片时间线</span>
        <span class="pill-count mono">${s.finals_count || 0} 部成片</span>
      </div>
      <div class="topbar-center"></div>
      <div class="topbar-right">
        ${state.bundle ? `<button class="btn btn-ghost btn-sm" onclick="exitAssetLibrary()">${vcIcon('arrowRight', 12)} 返回当前项目</button>` : ''}
        <button class="btn btn-subtle btn-sm" onclick="openDeliverablesView(true)">${vcIcon('rotateCw', 12)} 刷新列表</button>
      </div>
    `;
    return;
  }
  if (state.viewMode === 'lexicon') {
    bar.innerHTML = `
      <div class="topbar-left">
        ${expandBtn}
        <span class="topbar-title">专属词库与音频资产中心</span>
      </div>
      <div class="topbar-center"></div>
      <div class="topbar-right">
        ${state.bundle ? `<button class="btn btn-ghost btn-sm" onclick="exitAssetLibrary()">${vcIcon('arrowRight', 12)} 返回当前项目</button>` : ''}
        <button class="btn btn-subtle btn-sm" onclick="openLexiconAudioView(true)">${vcIcon('rotateCw', 12)} 刷新</button>
      </div>
    `;
    return;
  }
  if (state.viewMode === 'vault') {
    const cnt = state.vaultData?.summary?.total_clips || 0;
    bar.innerHTML = `
      <div class="topbar-left">
        ${expandBtn}
        <span class="topbar-title">跨批次万能素材检索库</span>
        <span class="pill-count mono">${cnt} 条原素材</span>
      </div>
      <div class="topbar-center"></div>
      <div class="topbar-right">
        ${state.bundle ? `<button class="btn btn-ghost btn-sm" onclick="exitAssetLibrary()">${vcIcon('arrowRight', 12)} 返回当前项目</button>` : ''}
        <button class="btn btn-subtle btn-sm" onclick="openVaultView(true)">${vcIcon('rotateCw', 12)} 刷新检索</button>
      </div>
    `;
    return;
  }
  if (state.viewMode === 'publish') {
    const finals = state.publishBoardData?.summary?.total_finals || 0;
    bar.innerHTML = `
      <div class="topbar-left">
        ${expandBtn}
        <span class="topbar-title">发布排期日历与爆款复盘看板</span>
        <span class="pill-count mono">${finals} 部成片</span>
      </div>
      <div class="topbar-center"></div>
      <div class="topbar-right">
        ${state.bundle ? `<button class="btn btn-ghost btn-sm" onclick="exitAssetLibrary()">${vcIcon('arrowRight', 12)} 返回当前项目</button>` : ''}
        <button class="btn btn-subtle btn-sm" onclick="openPublishBoardView(true)">${vcIcon('rotateCw', 12)} 刷新数据</button>
      </div>
    `;
    return;
  }
  if (state.viewMode === 'assets') {
    const total = state.workspace?.effect_assets?.total || 0;
    const compCnt = state.workspace?.motion_catalog?.components?.length || 17;
    bar.innerHTML = `
      <div class="topbar-left">
        ${expandBtn}
        <span class="topbar-title">可复用特效与动效资产库</span>
        <span class="pill-count mono">${compCnt} 常用 · ${total} 归档</span>
      </div>
      <div class="topbar-center"></div>
      <div class="topbar-right">
        ${state.bundle ? `<button class="btn btn-ghost btn-sm" onclick="exitAssetLibrary()">${vcIcon('arrowRight', 12)} 返回当前项目</button>` : ''}
        <button class="btn btn-ghost btn-sm" onclick="openAddAssetModal()">${vcIcon('plus', 12)} 归档新资产</button>
        <button class="btn btn-subtle btn-sm" onclick="syncWorkspace(true)">${vcIcon('rotateCw', 12)} 刷新</button>
      </div>
    `;
    return;
  }
  if (!state.bundle) {
    bar.innerHTML = `
      <div class="topbar-left">
        ${expandBtn}
        <span class="topbar-title muted">欢迎使用 VlogCraft</span>
      </div>
      <div class="topbar-center"></div>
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
  const hasFinalVideo = Boolean(state.bundle.project.final_mp4_rel);
  const pInfo = (state.workspace?.projects || []).find(x => x.id === state.projectId);
  const catLbl = pInfo?.category_label || (String(state.projectId).toLowerCase().includes('vlog') ? '日常 Vlog' : '口播测评');

  bar.innerHTML = `
    <div class="topbar-left">
      ${expandBtn}
      <span class="topbar-title truncate" title="${esc(state.bundle.story.title)}">${esc(state.bundle.story.title)}</span>
      <span class="plan-stat-pill" style="flex-shrink:0;">${esc(catLbl)}</span>
    </div>

    <div class="topbar-center">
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
    </div>

    <div class="topbar-right">
      <button class="btn btn-subtle btn-sm" onclick="syncWorkspace(true)" title="同步 AI 导演的最新改动">
        ${vcIcon('rotateCw', 13)} 刷新
      </button>
      ${hasFinalVideo ? `
        <button class="btn btn-ghost btn-sm" onclick="openCurrentProjectPublishModal()" title="查看或编辑抖音/小红书/视频号发布文案">
          ${vcIcon('copy', 12)} 发布文案
        </button>
      ` : ''}
      <button class="btn btn-ghost btn-sm" onclick="openExportModal()">
        ${vcIcon('download', 13)} 交付导出
      </button>
    </div>
  `;
}

// ---------------- MAIN VIEW ROUTER ----------------

function renderView() {
  const el = document.getElementById('stageView');
  if (state.viewMode === 'deliverables') {
    el.style.padding = '22px 28px';
    el.innerHTML = renderDeliverablesView();
    return;
  }
  if (state.viewMode === 'lexicon') {
    el.style.padding = '22px 28px';
    el.innerHTML = renderLexiconAudioView();
    return;
  }
  if (state.viewMode === 'vault') {
    el.style.padding = '22px 28px';
    el.innerHTML = renderVaultView();
    return;
  }
  if (state.viewMode === 'publish') {
    el.style.padding = '22px 28px';
    el.innerHTML = renderPublishBoardView();
    return;
  }
  if (state.viewMode === 'assets') {
    el.style.padding = '22px 28px';
    el.innerHTML = renderAssetLibraryView();
    return;
  }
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
  const voicedCnt = clips.filter(c => (c.full_text || '').trim().length > 0).length;

  return `
    <div class="container-lg stack-md">
      <!-- Adaptive Dropzone: Hero when empty, Compact Single-Row Bar when clips exist -->
      ${clips.length === 0 ? `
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
      ` : `
        <div
          id="dropzone"
          class="dropzone dropzone-compact"
          onclick="document.getElementById('filePicker').click()"
          ondragover="event.preventDefault();this.classList.add('dragover')"
          ondragleave="this.classList.remove('dragover')"
          ondrop="onDropFiles(event)"
        >
          <input id="filePicker" type="file" multiple accept=".mp4,.mov,.mkv,.m4v,video/*" class="hidden" onchange="uploadFiles(this.files)" />
          <div class="row" style="gap:10px;">
            <span style="color:var(--accent);display:inline-flex;">${vcIcon('upload', 17)}</span>
            <div>
              <span style="font-size:13px;font-weight:600;">继续追加视频素材</span>
              <span class="muted" style="font-size:12px;margin-left:8px;">拖拽 .mov / .mp4 到此处，或点击浏览文件</span>
            </div>
          </div>
          <div class="row" style="gap:8px;" onclick="event.stopPropagation()">
            <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('filePicker').click()">
              ${vcIcon('plus', 12)} 选择本地视频
            </button>
            <button type="button" class="btn btn-ghost btn-sm" onclick="state.showAttachDir=!state.showAttachDir;renderView()">
              ${vcIcon('folder', 12)} ${state.showAttachDir ? '收起目录选择' : '关联本机已有文件夹'}
            </button>
          </div>
        </div>
      `}

      ${up ? `
        <div class="card stack-sm" style="padding:14px 18px;">
          <div class="row-between">
            <span style="font-weight:500;">正在上传 (${up.index}/${up.total})：${esc(up.name)}</span>
            <span class="mono muted">${up.pct}%</span>
          </div>
          <div class="progress-track"><div class="progress-fill" style="width:${up.pct}%"></div></div>
        </div>
      ` : ''}

      <!-- Toolbar & Stats -->
      <div class="row-between">
        <div class="row" style="gap:8px;">
          <span style="font-weight:600;font-size:13.5px;">已加入素材</span>
          <span class="plan-stat-pill">共 <strong>${clips.length}</strong> 条</span>
          <span class="plan-stat-pill">总长 <strong class="mono">${fmtTime(bd.total_duration)}</strong></span>
          ${clips.length > 0 ? `<span class="plan-stat-pill">含口播 <strong>${voicedCnt}</strong> 条</span>` : ''}
          ${clips.length === 0 ? `
            <button class="btn btn-ghost btn-sm" onclick="state.showAttachDir=!state.showAttachDir;renderView()">
              ${vcIcon('folder', 12)} ${state.showAttachDir ? '收起' : '关联本机已有文件夹'}
            </button>
          ` : ''}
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

      <!-- Portrait-Friendly Thumbnail Wall with 2-Line ASR Preview -->
      ${clips.length === 0 ? `
        <div class="muted" style="text-align:center;padding:48px 0;">还没有素材，拖入几段日常拍摄视频或关联已有文件夹即可开始。</div>
      ` : `
        <div class="clip-grid">
          ${clips.map((c, ci) => {
            const hasSpeech = (c.full_text || '').trim().length > 0;
            const roleTxt = `${hasSpeech ? '口播' : '空镜'}${c.is_hdr ? ' · HDR' : ''}`;
            return `
              <div class="clip-tile" onclick="openVideoModal('${esc(c.filename)}','${esc(c.rel_path)}')">
                <div class="clip-thumb">
                  <img loading="${ci < 12 ? 'eager' : 'lazy'}" src="/api/thumb?batch=${encodeURIComponent(bd.batch)}&file=${encodeURIComponent(c.filename)}&slot=1" alt="${esc(c.filename)}" />
                  <span class="clip-role-badge">${esc(roleTxt)}</span>
                  <span class="clip-dur mono">${c.duration}s</span>
                  <button class="clip-rm" title="移除" onclick="event.stopPropagation();removeClip('${esc(c.filename)}')">×</button>
                </div>
                <div class="clip-meta">
                  <div class="row-between" style="gap:6px;">
                    <span class="mono truncate" style="font-size:12px;font-weight:700;">${esc(c.filename)}</span>
                    <span class="dim mono" style="font-size:10.5px;">#${ci + 1}</span>
                  </div>
                  <div class="clip-snippet" title="${esc(c.full_text || '环境画面 / 过场空镜')}">${esc(c.full_text || '环境画面 / 过场空镜')}</div>
                </div>
              </div>
            `;
          }).join('')}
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

  const activeBeatsCnt = beats.filter(x => !x.disabled).length;
  const totalEffsCnt = beats.reduce((acc, x) => acc + (Array.isArray(x.effects) ? x.effects.length : 0), 0);
  const synopsisLines = String(story.synopsis || '')
    .split(/\n+/)
    .map(l => l.trim())
    .filter(Boolean);
  const sf = state.planShotFilter || 'all';
  const compMap = getCatalogCompMap();

  return `
    <div class="container-lg stack-lg">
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

      <!-- Clean Editorial Story Overview Card -->
      <section class="card stack-md">
        <div class="row-between">
          <div class="plan-stat-pills">
            <span class="plan-stat-pill">预计成片 <strong class="mono">${fmtTime(b.project.est_duration)}</strong></span>
            <span class="plan-stat-pill">分镜镜头 <strong>${activeBeatsCnt || ledger.filter(r => r.keep).length}</strong> 镜</span>
            <span class="plan-stat-pill">前置动效 <strong>${totalEffsCnt}</strong> 处</span>
            ${b.project.material_clip_count ? `<span class="plan-stat-pill">源素材 <strong>${b.project.material_clip_count}</strong> 条</span>` : ''}
          </div>
          <div class="row">
            <button class="btn btn-ghost btn-sm" onclick="copyHandoff('story')">${vcIcon('copy', 12)} 发给 AI 优化方案</button>
            <button class="btn btn-primary btn-sm" onclick="switchTab('effects')">下一步：选效果 ${vcIcon('arrowRight', 12)}</button>
          </div>
        </div>

        <div class="story-edit-group">
          <input class="story-title-input" value="${esc(story.title)}" placeholder="点击输入成片主标题" onblur="onStoryFieldBlur('title', this.value)" />
          <div class="story-hook-box">
            <span class="story-hook-tag">开场钩子</span>
            <input class="story-hook-input" value="${esc(story.hook)}" placeholder="点击输入一句话反差/悬念钩子（失焦自动保存）" onblur="onStoryFieldBlur('hook', this.value)" />
          </div>
        </div>

        ${sections.length > 0 ? `
          <div class="story-sections-grid" style="padding-top:4px;">
            ${sections.map(sec => `
              <div style="padding:11px 14px;background:var(--subtle);border:1px solid var(--border);border-radius:var(--r-md);">
                <div class="row-between" style="margin-bottom:5px;">
                  <span style="font-weight:700;font-size:12.5px;">${esc(sec.name)}</span>
                  ${sec.range ? `<span class="mono dim" style="font-size:11px;">${esc(sec.range)}</span>` : ''}
                </div>
                ${(sec.bullets || []).slice(0, 4).map(bl => `<div class="muted" style="font-size:12px;line-height:1.58;">· ${esc(bl)}</div>`).join('')}
              </div>
            `).join('')}
          </div>
        ` : (synopsisLines.length ? `
          <div class="story-synopsis-box">
            ${synopsisLines.map(ln => `<div>${esc(ln)}</div>`).join('')}
          </div>
        ` : '')}
      </section>

      <!-- Clean Filterable Shot Stream -->
      <section class="stack-sm">
        <div class="row-between" style="flex-wrap:wrap;gap:8px;">
          <div class="row" style="gap:8px;">
            <span style="font-weight:700;font-size:13.5px;">分镜编排明细</span>
            <span class="muted" style="font-size:11.5px;">点击缩略图可播原素材，支持直接给单镜配动效</span>
          </div>
          ${!ledger.length && beats.length > 0 ? `
            <div class="scene-chips">
              ${[
                ['all', `全部 (${beats.length})`],
                ['effects', `已配动效 (${beats.filter(x => (x.effects || []).length > 0).length})`],
                ['dialogue', `口播 (${beats.filter(x => x.keep_audio !== false).length})`],
                ['broll', `空镜 (${beats.filter(x => x.keep_audio === false).length})`],
              ].map(([fid, flbl]) => `
                <button type="button" class="scene-chip ${sf === fid ? 'active' : ''}" onclick="state.planShotFilter='${fid}';renderView()">${flbl}</button>
              `).join('')}
            </div>
          ` : `
            <span class="muted mono" style="font-size:11.5px;">保留 ${ledger.filter(r => r.keep).length} / ${ledger.length} 条</span>
          `}
        </div>

        ${ledger.length > 0 ? ledger.map((row, idx) => {
          const relV = `${b.script?.material_dir || ('library/materials/' + batchName)}/${row.filename}`;
          const rowEffs = Array.isArray(row.effects) ? row.effects : [];
          return `
            <div class="shot-row ${row.keep ? '' : 'dropped'}">
              <input type="checkbox" ${row.keep ? 'checked' : ''} onchange="toggleLedgerKeep(${idx}, this.checked)" title="保留或跳过此片段" />
              <div class="shot-thumb" onclick="openVideoModal('${esc(row.filename)}','${esc(relV)}')">
                <img loading="lazy" src="/api/thumb?batch=${encodeURIComponent(batchName)}&file=${encodeURIComponent(row.filename)}&slot=1" alt="${esc(row.filename)}" />
                <span class="shot-thumb-play">${vcIcon('play', 13)}</span>
              </div>
              <div style="flex:1;min-width:0;">
                <div class="row" style="gap:8px;">
                  <span class="mono" style="font-weight:700;font-size:12px;">${esc(row.filename)}</span>
                  <span class="mono dim" style="font-size:11px;">${esc(row.duration_str || (row.duration + 's'))}</span>
                  <span class="plan-stat-pill" style="padding:1px 7px;font-size:10.5px;">${esc(row.clip_type)}</span>
                </div>
                <div style="font-size:12.5px;margin-top:3px;">${esc(row.visual || row.dialogue || row.advice)}</div>
                ${row.advice ? `<div class="muted truncate" style="font-size:11.5px;">${esc(row.advice)}</div>` : ''}
                ${rowEffs.length ? `
                  <div class="eff-pill-row">
                    ${rowEffs.map(ef => `<span class="beat-eff-pill">${esc(formatBeatEffectLabel(ef, compMap))}</span>`).join('')}
                  </div>
                ` : ''}
              </div>
            </div>
          `;
        }).join('') : beats.map((bt, bi) => {
          const bEffs = Array.isArray(bt.effects) ? bt.effects : [];
          if (sf === 'effects' && !bEffs.length) return '';
          if (sf === 'dialogue' && bt.keep_audio === false) return '';
          if (sf === 'broll' && bt.keep_audio !== false) return '';
          const relV = getBeatSrcRel(bt);
          const fname = (bt.src || '').split('/').pop();
          const capHit = (b.captions || []).find(c => Number(c.clip_idx) === bi)?.text || '';
          return `
            <div class="shot-row ${bt.disabled ? 'dropped' : ''}">
              <span class="mono dim" style="width:32px;font-size:11.5px;font-weight:600;">#${bi + 1}</span>
              <div class="shot-thumb" onclick="openVideoModal('#${bi + 1} ${esc(fname)}','${esc(relV)}')">
                <img loading="lazy" src="/api/thumb?batch=${encodeURIComponent(batchName)}&file=${encodeURIComponent(fname)}&slot=1" onerror="this.onerror=null;this.src='/api/frame?video=${encodeURIComponent(relV)}&sec=${Number(bt.in || 0).toFixed(2)}&rotate_180=${bt.rotate_180 ? 1 : 0}&grid=0'" alt="${esc(fname)}" />
                <span class="shot-thumb-play">${vcIcon('play', 13)}</span>
              </div>
              <div style="flex:1;min-width:0;">
                <div class="row-between" style="gap:8px;">
                  <div class="row" style="gap:7px;min-width:0;">
                    <span class="mono" style="font-weight:700;font-size:12px;">${esc(fname)}</span>
                    <span class="mono muted" style="font-size:11px;">${Number(bt.in || 0).toFixed(1)}s–${Number(bt.out || 0).toFixed(1)}s · ${Number(bt.speed || 1)}x</span>
                    <span class="plan-stat-pill" style="padding:1px 7px;font-size:10px;">${bt.keep_audio === false ? '静音空镜' : '同期口播'}</span>
                    ${bt.chapter ? `<span class="dim truncate" style="font-size:11px;">${esc(bt.chapter)}</span>` : ''}
                  </div>
                  <button class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:11px;flex-shrink:0;" onclick="openEffectPickerModal({mode:'beat',beatIdx:${bi}})">+ 配动效</button>
                </div>
                <div class="truncate" style="font-size:12.5px;margin-top:3px;">${esc(capHit || bt.note || '正片镜头')}</div>
                ${bEffs.length ? `
                  <div class="eff-pill-row">
                    ${bEffs.map((ef, ei) => `
                      <span class="beat-eff-pill">
                        <span>${esc(formatBeatEffectLabel(ef, compMap))}</span>
                        <button class="asset-sel-pill-x" title="移除此动效" onclick="removeBeatEffect(${bi},${ei})">×</button>
                      </span>
                    `).join('')}
                  </div>
                ` : ''}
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
    ['doodle', '趣味插画'],
    ['statCard', '数字卡片'],
    ['keywordPop', '金句花字'],
    ['coffeeCards', '咖啡测评卡'],
    ['vlogStrip', 'Vlog行程轴'],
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

        <!-- Quiet 5-Column Active Selection Summary -->
        <div class="eff-summary-row">
          <button class="eff-summary-pill ${cat === 'subtitle' ? 'active' : ''}" onclick="setEffectCategory('subtitle')"><span>字幕样式</span><strong>${esc(activeSub.name.replace('（默认）', ''))}</strong></button>
          <button class="eff-summary-pill ${cat === 'color' ? 'active' : ''}" onclick="setEffectCategory('color')"><span>画面调色</span><strong>${esc(activeColor.name.replace('（默认）', ''))}</strong></button>
          <button class="eff-summary-pill ${cat === 'beauty' ? 'active' : ''}" onclick="setEffectCategory('beauty')"><span>人物美颜</span><strong>${esc(activeBeauty.name.replace('（推荐）', '').replace('（原画质感）', ''))}</strong></button>
          <button class="eff-summary-pill ${cat === 'spotlight' ? 'active' : ''}" onclick="setEffectCategory('spotlight')"><span>高光特写</span><strong>${esc(activeSpot.name)}</strong></button>
          <button class="eff-summary-pill ${cat === 'motion' ? 'active' : ''}" onclick="setEffectCategory('motion')"><span>动效主题</span><strong>${esc(activeMotion.name.replace('（推荐默认）', ''))}</strong></button>
        </div>

        <!-- Selected Reusable Assets From Asset Library -->
        ${renderSelectedAssetsBox()}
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
            ${enabledBeats.length === 0 ? `<div class="muted" style="font-size:11.5px;text-align:center;padding:4px 6px;background:var(--subtle);border-radius:6px;">请先在「1. 素材 / 2. 方案」生成分镜后再出片</div>` : ''}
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

// ---------------- VIEW 4: VERTICAL-FIRST CINEMA REVIEW STUDIO ----------------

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
  const beats = b.script?.beats || [];
  const totalEffs = beats.reduce((acc, x) => acc + (Array.isArray(x.effects) ? x.effects.length : 0), 0);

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
      <!-- Left Vertical Theater & Multi-Cue Timeline Dock -->
      <section class="cinema-pane">
        <div class="cinema-toolbar">
          <div class="row" style="gap:5px;flex-wrap:nowrap;min-width:0;">
            ${vers.length > 1 ? `
              <select class="select" style="width:136px;min-width:136px;flex-shrink:0;padding:3.5px 7px;font-size:11.5px;background:var(--subtle);" onchange="switchVersion(this.value)">
                ${vers.map(v => `<option value="${esc(v.rel_path)}" ${v.rel_path === videoRel ? 'selected' : ''}>${esc(v.id)} · ${esc(v.label)}</option>`).join('')}
              </select>
              <button class="btn btn-subtle btn-sm" style="padding:3.5px 7px;white-space:nowrap;flex-shrink:0;" onclick="openAbCompareModal()" title="左右双屏或卷帘拉杆同步对比两个版本">${vcIcon('sliders', 11)} A/B</button>
            ` : `<span class="plan-stat-pill"><strong>${esc(vers[0]?.label || '当前成片')}</strong></span>`}
            ${segs.length > 0 ? `<span id="hudShotCounter" class="plan-stat-pill mono" style="white-space:nowrap;flex-shrink:0;"><strong>#${curSeg ? curSeg.beat_no : 1}</strong>/${segs.length}</span>` : ''}
          </div>
          <div class="row" style="gap:5px;flex-wrap:nowrap;flex-shrink:0;">
            <div class="transport-group">
              <button class="btn btn-subtle btn-sm" style="padding:3px 7px;" onclick="stepReviewSeg(-1)" title="上一镜 (快捷键 [)" aria-label="上一镜">${vcIcon('skipBack', 12)}</button>
              <button id="btnReviewRate" class="btn btn-subtle btn-sm mono" style="padding:3px 7px;" onclick="cycleReviewSpeed()" title="切换播放倍速">${state.playbackRate}x</button>
              <button class="btn btn-subtle btn-sm" style="padding:3px 7px;" onclick="stepReviewSeg(1)" title="下一镜 (快捷键 ])" aria-label="下一镜">${vcIcon('skipForward', 12)}</button>
            </div>
            <button class="btn btn-ghost btn-sm" style="padding:3.5px 7px;white-space:nowrap;" onclick="openQaGateModal(true)" title="成片八维量化质检">
              ${vcIcon('shieldCheck', 12)} 质检
            </button>
            <button class="btn btn-ghost btn-sm" style="padding:3.5px 7px;white-space:nowrap;" onclick="setReviewRightTab('comments');setTimeout(()=>lockReviewMoment(true),20);" title="暂停并截帧记录审稿意见 (快捷键 N)">
              ${vcIcon('camera', 12)} 记意见
            </button>
          </div>
        </div>

        <div class="cinema-box">
          <video id="reviewPlayer" controls preload="auto" crossorigin="anonymous" poster="/api/frame?video=${encodeURIComponent(videoRel)}&sec=0.8&grid=0" src="/api/media?path=${encodeURIComponent(videoRel)}"></video>
        </div>

        <!-- Multi-Cue Segment Timeline Dock -->
        <div class="timeline-dock">
          <div class="tl-ruler mono">
            <span>00:00</span>
            <span>${fmtTime(totalDur * 0.25)}</span>
            <span>${fmtTime(totalDur * 0.50)}</span>
            <span>${fmtTime(totalDur * 0.75)}</span>
            <span>${fmtTime(totalDur)}</span>
          </div>

          <div id="tlBar" class="timeline-bar">
            <div id="tlHead" class="tl-head" style="left:${Math.min(100, (state.curTime / totalDur) * 100)}%;"></div>
            ${segs.map((seg, si) => {
              const pct = Math.max(0.6, (seg.tl_dur / totalDur) * 100);
              const roleCls = seg.role === 'hook' ? 'hook' : (seg.keep_audio ? '' : 'broll');
              const effCls = (seg.effects_count || 0) > 0 ? 'has-eff' : '';
              return `<button class="tl-seg ${roleCls} ${effCls} ${si === state.curSegIdx ? 'active' : ''}" data-seg="${si}" style="width:${pct}%;" title="#${seg.beat_no} ${esc(seg.src)} (${fmtTime(seg.tl_start)})${seg.effects_count ? ' · ' + seg.effects_count + '处特效' : ''}" onclick="seekReview(${seg.tl_start}, true)"></button>`;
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

          <div class="row-between" style="font-size:12px;">
            <div id="hudSeg" class="row truncate" style="gap:8px;flex:1;min-width:0;">
              ${curSeg ? `
                <span class="mono" style="font-weight:700;color:var(--accent);">#${curSeg.beat_no}</span>
                <span class="mono" style="font-weight:600;">${esc(curSeg.src)}</span>
                <span class="muted truncate">${esc(curSeg.caption_preview || curSeg.chapter || '')}</span>
              ` : '<span class="muted">拖动视频进度条审阅画面</span>'}
            </div>
            <span id="hudTime" class="mono muted">${fmtTimeExact(state.curTime)} / ${fmtTimeExact(totalDur)}</span>
          </div>
        </div>
      </section>

      <!-- Right 3-Tab Inspector: 本镜特效 | 分镜列表 | 审稿意见 -->
      <aside class="comments-pane">
        ${renderReviewRightAsideInner()}
      </aside>
    </div>
  `;
}

function renderReviewRightTabsHtml() {
  const rTab = state.reviewRightTab || 'effects';
  const beats = state.bundle?.script?.beats || [];
  const segs = state.timelineMap?.segments || [];
  const activeSeg = segs[state.curSegIdx] || segs[0];
  const curBeatIdx = activeSeg ? Number(activeSeg.idx) : 0;
  const curBeat = beats[curBeatIdx] || null;
  const curEffCnt = Array.isArray(curBeat?.effects) ? curBeat.effects.length : 0;
  const capsCnt = (state.bundle?.captions?.length || state.timelineMap?.captions?.length || 0);
  const openCnt = (state.bundle?.reviews || []).filter(r => r.status !== 'resolved').length;
  return `
    <div class="review-right-tabs">
      <button type="button" class="rr-tab ${rTab === 'effects' ? 'active' : ''}" onclick="setReviewRightTab('effects')">
        ${vcIcon('layers', 11)} 特效 (${curEffCnt})
      </button>
      <button type="button" class="rr-tab ${rTab === 'captions' ? 'active' : ''}" onclick="setReviewRightTab('captions')">
        ${vcIcon('type', 11)} 字幕 (${capsCnt})
      </button>
      <button type="button" class="rr-tab ${rTab === 'shots' ? 'active' : ''}" onclick="setReviewRightTab('shots')">
        ${vcIcon('list', 11)} 分镜 (${segs.length})
      </button>
      <button type="button" class="rr-tab ${rTab === 'comments' ? 'active' : ''}" onclick="setReviewRightTab('comments')">
        ${vcIcon('messageSquare', 11)} 意见 (${openCnt})
      </button>
    </div>
  `;
}

function renderReviewShotsListPane() {
  const segs = state.timelineMap?.segments || [];
  const beats = state.bundle?.script?.beats || [];
  const compMap = getCatalogCompMap();
  const rf = state.reviewShotFilter || 'all';
  const effSegCnt = segs.filter(s => (beats[s.idx]?.effects || []).length > 0).length;

  const filtered = segs.filter(s => {
    const bEffs = beats[s.idx]?.effects || [];
    if (rf === 'effects') return bEffs.length > 0;
    if (rf === 'dialogue') return s.keep_audio !== false;
    if (rf === 'broll') return s.keep_audio === false;
    return true;
  });

  return `
    <div class="comments-head" style="padding:10px 12px;">
      <div class="scene-chips">
        ${[
          ['all', `全部 (${segs.length})`],
          ['effects', `含特效 (${effSegCnt})`],
          ['dialogue', '口播'],
          ['broll', '空镜'],
        ].map(([fid, flbl]) => `
          <button type="button" class="scene-chip ${rf === fid ? 'active' : ''}" style="height:25px;padding:0 9px;font-size:11px;" onclick="setReviewShotFilter('${fid}')">${flbl}</button>
        `).join('')}
      </div>
    </div>
    <div id="reviewShotNavList" class="comments-list" style="padding:10px 12px;gap:6px;">
      ${filtered.length === 0 ? `<div class="muted" style="text-align:center;padding:36px 12px;">没有符合筛选的分镜</div>` : filtered.map(s => {
        const isCur = s.idx === (segs[state.curSegIdx]?.idx ?? 0);
        const bEffs = Array.isArray(beats[s.idx]?.effects) ? beats[s.idx].effects : [];
        return `
          <button type="button" class="review-shot-nav-item ${isCur ? 'active' : ''}" data-seg-idx="${s.idx}" onclick="seekReview(${s.tl_start}, true)">
            <span class="mono" style="font-weight:700;font-size:11.5px;color:var(--accent);width:32px;flex-shrink:0;">#${s.beat_no}</span>
            <div style="flex:1;min-width:0;">
              <div class="row-between" style="gap:6px;">
                <span class="truncate" style="font-size:12px;font-weight:600;">${esc(s.caption_preview || s.chapter || s.src)}</span>
                <span class="mono dim" style="font-size:10.5px;flex-shrink:0;">${fmtTime(s.tl_start)}</span>
              </div>
              <div class="row" style="gap:5px;margin-top:2px;">
                <span class="mono muted" style="font-size:10.5px;">${esc(s.src)} · ${s.tl_dur}s</span>
                ${!s.keep_audio ? '<span class="dim" style="font-size:10px;">空镜</span>' : ''}
                ${bEffs.slice(0, 2).map(ef => `<span class="beat-eff-pill" style="padding:0.5px 6px;font-size:10px;">${esc(compMap.get(ef.type)?.name || ef.type)}</span>`).join('')}
              </div>
            </div>
          </button>
        `;
      }).join('')}
    </div>
  `;
}

function renderReviewCommentsPane() {
  const b = state.bundle;
  const reviews = b.reviews || [];
  const openCnt = reviews.filter(r => r.status !== 'resolved').length;
  const d = state.draft;
  const dp = state.agentDispatch || b.agent_dispatch || { status: 'idle' };
  const isRunning = dp.status === 'running';
  return `
    <div class="comments-head">
      <div class="row" style="gap:6px;">
        <span style="font-weight:600;font-size:13px;">审稿意见</span>
        ${openCnt > 0 ? `<span class="pill-count mono">${openCnt} 待改</span>` : '<span class="dim" style="font-size:11.5px;">全部已处理</span>'}
      </div>
      <div class="row" style="gap:4px;">
        <button class="btn btn-primary btn-sm" onclick="dispatchReviewsToAgent()" ${openCnt === 0 || isRunning ? 'disabled' : ''} title="直接通过本地智能体桥自动修改剧本并重渲染新版成片">
          ${vcIcon('sparkles', 12)} ${isRunning ? 'AI 改片中...' : `一键派给 AI 改 (${openCnt})`}
        </button>
        <button class="icon-btn" title="复制审稿指令到剪贴板（备用）" onclick="copyReviewHandoff()" ${openCnt === 0 ? 'disabled' : ''}>${vcIcon('copy', 13)}</button>
        <a class="icon-btn" title="下载 Markdown" href="/api/projects/${encodeURIComponent(state.projectId)}/reviews/export" target="_blank">${vcIcon('download', 13)}</a>
      </div>
    </div>
    ${typeof renderAgentDispatchBoxHtml === 'function' ? renderAgentDispatchBoxHtml(openCnt) : ''}

    <div class="comments-list">
      ${reviews.length === 0 ? `
        <div class="muted" style="text-align:center;padding:56px 16px;font-size:12.5px;line-height:1.8;">
          看片时在下方直接打字回车（或按快捷键 N），<br/>会自动记住当前秒数、截帧和对应镜头。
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
                ${r.replace_effect ? `
                  <div class="eff-pill-row" style="margin-top:4px;">
                    <span class="beat-eff-pill replace-badge">替换目标：${esc(r.replace_effect.name || r.replace_effect.engine_type || '')}</span>
                  </div>
                ` : ''}
                <div class="dim" style="font-size:11px;margin-top:3px;">${esc(r.category)}${r.caption_text ? ' · ' + esc(r.caption_text) : ''}</div>
              </div>
            </div>
          </div>
        `;
      }).join('')}
    </div>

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

      <div class="composer-replace-row">
        ${d.replace_effect ? `
          <span class="beat-eff-pill replace-badge" style="max-width:100%;">
            <span class="truncate">替换动效：${esc(d.replace_effect.name || d.replace_effect.engine_type || '')}</span>
            <button class="asset-sel-pill-x" title="清除替换目标" onclick="clearDraftReplaceEffect()">×</button>
          </span>
        ` : `
          <button class="btn btn-subtle btn-sm" style="padding:3px 9px;font-size:11px;" onclick="openEffectPickerModal({mode:'review'})">
            ${vcIcon('layers', 11)} 指定替换动效
          </button>
        `}
      </div>

      <div style="display:flex;gap:6px;align-items:flex-end;">
        <textarea
          id="commentBox"
          class="textarea"
          rows="2"
          placeholder="输入修改意见：回车记入清单，Cmd+回车直接派给 AI 修改..."
          onfocus="lockReviewMoment(false)"
          oninput="state.draft.comment=this.value"
          onkeydown="if(event.key==='Enter'&&(event.metaKey||event.ctrlKey)){event.preventDefault();submitAndDispatchReview();}else if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();submitReview();}"
        >${esc(d.comment)}</textarea>
        <div class="stack-sm" style="gap:4px;flex-shrink:0;">
          <button class="btn btn-subtle btn-sm" style="height:26px;padding:0 10px;" onclick="submitReview()" title="先记入待改清单，攒齐多条再统一派单">记入清单</button>
          <button class="btn btn-primary btn-sm" style="height:28px;padding:0 10px;" onclick="submitAndDispatchReview()" ${isRunning ? 'disabled' : ''} title="记录本条意见并立即发给智能体自动改片 (快捷键 Cmd/Ctrl+Enter)">发给 AI 改</button>
        </div>
      </div>
    </div>
  `;
}

function renderReviewRightAsideInner() {
  const rTab = state.reviewRightTab || 'effects';
  let bodyHtml = '';
  if (rTab === 'effects') bodyHtml = renderCurrentShotEffectsPane();
  else if (rTab === 'captions') bodyHtml = renderReviewCaptionsPane();
  else if (rTab === 'shots') bodyHtml = renderReviewShotsListPane();
  else bodyHtml = renderReviewCommentsPane();
  return `${renderReviewRightTabsHtml()}${bodyHtml}`;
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

    const capIdx = typeof findCapIdxAt === 'function' ? findCapIdxAt(t) : -1;
    if (capIdx !== state.curCapIdx) {
      state.curCapIdx = capIdx;
      if (typeof syncActiveCaptionRowInDom === 'function') {
        syncActiveCaptionRowInDom(capIdx);
      }
    }

    if (idx !== state.curSegIdx) {
      state.curSegIdx = idx;
      const bar = document.getElementById('tlBar');
      if (bar) {
        bar.querySelectorAll('.tl-seg').forEach(el => el.classList.toggle('active', Number(el.dataset.seg) === idx));
      }
      const shotCtr = document.getElementById('hudShotCounter');
      if (shotCtr && seg) {
        shotCtr.innerHTML = `<strong>#${seg.beat_no}</strong>/${(state.timelineMap?.segments || []).length}`;
      }
      const rTabNow = state.reviewRightTab || 'effects';
      if (rTabNow === 'effects' && !state.editingEffKey) {
        refreshShotEffectsPaneOnly();
      } else if (rTabNow === 'shots') {
        document.querySelectorAll('#reviewShotNavList .review-shot-nav-item').forEach(el => {
          el.classList.toggle('active', Number(el.dataset.segIdx) === (seg ? seg.idx : idx));
        });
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
  v.onloadedmetadata = () => {
    if (state.curTime > 0.05 && Math.abs(v.currentTime - state.curTime) > 0.2) {
      try { v.currentTime = state.curTime; } catch (_) {}
    }
    tick();
  };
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
  const targetT = Math.max(0, Number(sec) || 0);
  state.curTime = targetT;
  const { idx, seg } = findSegAt(targetT);
  if (idx >= 0) {
    state.curSegIdx = idx;
    const bar = document.getElementById('tlBar');
    if (bar) bar.querySelectorAll('.tl-seg').forEach(el => el.classList.toggle('active', Number(el.dataset.seg) === idx));
    const shotCtr = document.getElementById('hudShotCounter');
    if (shotCtr && seg) shotCtr.innerHTML = `<strong>#${seg.beat_no}</strong>/${(state.timelineMap?.segments || []).length}`;
    document.querySelectorAll('#reviewShotNavList .review-shot-nav-item').forEach(el => {
      el.classList.toggle('active', Number(el.dataset.segIdx) === (seg ? seg.idx : idx));
    });
  }
  const v = document.getElementById('reviewPlayer');
  if (!v) return;
  try { v.currentTime = targetT; } catch (_) {}
  if (play) v.play().catch(() => {});
}

function cycleReviewSpeed() {
  const rates = [1.0, 1.5, 0.75];
  const next = rates[(rates.indexOf(state.playbackRate) + 1) % rates.length];
  state.playbackRate = next;
  const v = document.getElementById('reviewPlayer');
  if (v) v.playbackRate = next;
  const rateBtn = document.getElementById('btnReviewRate');
  if (rateBtn) rateBtn.textContent = `${next}x`;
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

async function submitReview(opts = {}) {
  const text = (state.draft.comment || '').trim();
  if (!text) return false;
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
      replace_effect: d.replace_effect || null,
    });
    state.bundle.reviews = res.reviews;
    const open = res.reviews.filter(r => r.status !== 'resolved').length;
    state.bundle.reviews_summary = { total: res.reviews.length, open, resolved: res.reviews.length - open };
    state.draft.comment = '';
    state.draft.snapshot_b64 = '';
    state.draft.replace_effect = null;
    if (!opts.silentToast) {
      VCApi.toast('已记入待改清单（点「一键派给 AI 改」即可自动执行）', 'ok');
    }
    renderTaskRail();
    renderTopBar();
    if (typeof refreshReviewCommentsPaneOnly === 'function') {
      refreshReviewCommentsPaneOnly();
    } else {
      renderView();
    }
    return true;
  } catch (err) {
    VCApi.toast(err.message, 'error');
    return false;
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
    if (typeof refreshReviewCommentsPaneOnly === 'function') {
      refreshReviewCommentsPaneOnly();
    } else {
      renderView();
    }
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
    if (typeof refreshReviewCommentsPaneOnly === 'function') {
      refreshReviewCommentsPaneOnly();
    } else {
      renderView();
    }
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
          <span style="font-weight:600;">竖版杂志封面（1080×1440 双安全区）</span>
          <button class="btn btn-ghost btn-sm" onclick="doExportCover()">${vcIcon('download', 12)} 导出高清封面</button>
        </div>
        <div class="row" style="gap:8px;">
          <input class="input" style="background:var(--surface);width:170px;" value="${esc(cover.kicker || 'REVIEW LAB')}" placeholder="栏目副标" oninput="state.bundle.cover.kicker=this.value;drawModalCover()" />
          <input class="input" style="background:var(--surface);flex:1;" value="${esc(cover.headline || b.story.title)}" placeholder="封面强钩子主标题（支持竖线 | 手动换行）" oninput="state.bundle.cover.headline=this.value;drawModalCover()" />
        </div>
        <select class="select" style="background:var(--surface);" onchange="loadModalCoverFrame(this.value)">
          <option value="">选择封面底图镜头...</option>
          ${beats.map((bt, bi) => `<option value="${bi}" ${cover.top_frame === String(bi) ? 'selected' : ''}>#${bi + 1} ${esc((bt.src || '').split('/').pop())}</option>`).join('')}
        </select>
        <div style="display:flex;justify-content:center;padding-top:4px;">
          <canvas id="modalCoverCanvas" width="216" height="288" style="border-radius:8px;border:1px solid var(--border-strong);"></canvas>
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
    setBgStatus(true, '正在重烧预览...');
    VCApi.pollTask(
      res.task.id,
      t => setBgStatus(true, `${t.step || '合片中'} ${t.progress || 0}%`),
      async () => {
        state.effectsDirty = false;
        setBgStatus(false, '后台空闲');
        VCApi.toast('预览已更新到最新版本', 'ok');
        await syncWorkspace(false);
        state.activeVideoRel = '';
        switchTab('review');
      },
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
  const body = document.getElementById('modalBody');
  body.querySelectorAll('video').forEach(v => { try { v.pause(); v.removeAttribute('src'); v.load(); } catch (_) {} });
  document.getElementById('modalBackdrop').classList.add('hidden');
  document.getElementById('appModal').classList.add('hidden');
  body.innerHTML = '';
}

// ---------------- VIEW 6: DELIVERABLES TIMELINE ----------------

function setDelivFilter(key, val) {
  state[key] = val;
  if (state.viewMode === 'deliverables') {
    const el = document.getElementById('stageView');
    if (el) {
      el.innerHTML = renderDeliverablesView();
      if (key === 'delivQuery') {
        const inp = el.querySelector('.deliv-toolbar input');
        if (inp) {
          inp.focus();
          const len = inp.value.length;
          try { inp.setSelectionRange(len, len); } catch (_) {}
        }
      }
    }
  }
}

function toggleDelivOrder() {
  state.delivOrder = state.delivOrder === 'desc' ? 'asc' : 'desc';
  setDelivFilter('delivOrder', state.delivOrder);
}

function setDelivModalRate(rate) {
  const v = document.getElementById('delivModalVideo');
  if (v) v.playbackRate = Number(rate) || 1.0;
  document.querySelectorAll('.deliv-rate-btn').forEach(b => {
    b.classList.toggle('active', Number(b.dataset.rate) === Number(rate));
  });
}

function openDeliverablePlayerModal(relPath) {
  const it = (state.deliverablesData?.items || []).find(x => x.rel_path === relPath);
  if (!it) {
    openVideoModal(relPath, relPath);
    return;
  }
  const dlUrl = `/api/media?path=${encodeURIComponent(it.rel_path)}&download=1`;
  const mediaUrl = `/api/media?path=${encodeURIComponent(it.rel_path)}`;
  openModal(it.title, `
    <div class="stack-md">
      <div class="deliv-modal-stage">
        <video id="delivModalVideo" class="deliv-modal-player" controls autoplay playsinline preload="metadata" src="${mediaUrl}"></video>
      </div>
      <div class="row-between" style="flex-wrap:wrap;gap:10px;">
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          <span class="deliv-badge ${it.category === 'vlog' ? 'vlog' : 'koubo'}">${esc(it.category_label)}</span>
          <span class="deliv-badge">${it.tier === 'final' ? '正式终版' : '审稿预览'}</span>
          ${it.standard_badge ? `<span class="deliv-badge bench">${esc(it.standard_badge)}</span>` : ''}
          <span class="muted mono" style="font-size:11.5px;">${it.width}×${it.height} · ${fmtTime(it.duration)} · ${it.size_mb} MB</span>
        </div>
        <div class="row" style="gap:6px;">
          ${[1, 1.25, 1.5, 2].map(r => `<button class="btn btn-subtle btn-sm deliv-rate-btn ${r === 1 ? 'active' : ''}" data-rate="${r}" onclick="setDelivModalRate(${r})">${r}x</button>`).join('')}
          <button class="btn btn-subtle btn-sm" onclick="openDeliverablePublishModal('${esc(it.rel_path)}','douyin')">${vcIcon('copy', 12)} 三平台文案</button>
          <a class="btn btn-primary btn-sm" href="${dlUrl}" download="${esc(it.filename)}">${vcIcon('download', 13)} 下载该视频</a>
        </div>
      </div>
      <div class="dim mono" style="font-size:11px;word-break:break-all;">${esc(it.rel_path)}</div>
    </div>
  `);
}

function renderDeliverablesView() {
  if (!state.deliverablesData) {
    return `<div class="container-lg" style="padding:60px 0;text-align:center;"><div class="muted">正在扫描本地成片并生成时间线…</div></div>`;
  }
  const s = state.deliverablesData.summary || {};
  const allItems = state.deliverablesData.items || [];
  const q = (state.delivQuery || '').trim().toLowerCase();

  const knownProjectIds = new Set([
    ...(state.workspace?.projects || []).map(p => p.id),
    ...(state.workspace?.archived_projects || []).map(p => p.id),
  ]);

  const filtered = allItems.filter(it => {
    if (state.delivTier !== 'all' && it.tier !== state.delivTier) return false;
    if (state.delivCat !== 'all' && it.category !== state.delivCat) return false;
    if (q) {
      const hay = `${it.date} ${it.title} ${it.filename} ${it.project_dir} ${it.standard_badge || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  filtered.sort((a, b) => {
    const cmp = a.date.localeCompare(b.date) || (a.mtime_ts - b.mtime_ts);
    return state.delivOrder === 'desc' ? -cmp : cmp;
  });

  const groups = [];
  const byDate = new Map();
  for (const it of filtered) {
    if (!byDate.has(it.date)) {
      const g = { date: it.date, items: [] };
      byDate.set(it.date, g);
      groups.push(g);
    }
    byDate.get(it.date).items.push(it);
  }

  return `
    <div class="container-lg stack-lg">
      <div class="deliv-stats">
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.finals_count ?? 0}</div><div class="deliv-stat-lbl">正式成片（去重）</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.koubo_finals ?? 0}</div><div class="deliv-stat-lbl">口播测评终版</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.vlog_finals ?? 0}</div><div class="deliv-stat-lbl">日常 Vlog 终版</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.previews_count ?? 0}</div><div class="deliv-stat-lbl">审稿预览片</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.finals_size_gb ?? 0} GB</div><div class="deliv-stat-lbl" title="成片总体积（含预览共 ${s.total_size_gb ?? 0} GB）">成片体积（含预览 ${s.total_size_gb ?? 0}G）</div></div>
      </div>

      <div class="deliv-toolbar">
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          ${[['final', '正式成片'], ['all', '全部含预览'], ['preview', '仅预览片']].map(([k, lbl]) =>
            `<button class="scene-chip ${state.delivTier === k ? 'active' : ''}" onclick="setDelivFilter('delivTier','${k}')">${lbl}</button>`
          ).join('')}
          <span class="deliv-sep"></span>
          ${[['all', '全部品类'], ['koubo', '口播测评'], ['vlog', '日常 Vlog']].map(([k, lbl]) =>
            `<button class="scene-chip ${state.delivCat === k ? 'active' : ''}" onclick="setDelivFilter('delivCat','${k}')">${lbl}</button>`
          ).join('')}
        </div>
        <div class="row" style="gap:8px;flex-wrap:wrap;">
          <input class="input" style="width:220px;padding:6px 10px;" placeholder="搜索日期、标题或文件名…" value="${esc(state.delivQuery)}" oninput="setDelivFilter('delivQuery', this.value)" />
          <button class="btn btn-subtle btn-sm" onclick="toggleDelivOrder()">${vcIcon('clock', 12)} ${state.delivOrder === 'desc' ? '最新优先' : '时间正序'}</button>
        </div>
      </div>

      ${!groups.length ? `<div class="card" style="padding:48px 20px;text-align:center;"><div class="muted">没有符合筛选条件的视频</div></div>` : `
        <div class="deliv-timeline">
          ${groups.map(g => {
            const fc = g.items.filter(x => x.tier === 'final').length;
            const pc = g.items.filter(x => x.tier === 'preview').length;
            const tag = [fc ? `${fc} 成片` : '', pc ? `${pc} 预览` : ''].filter(Boolean).join(' · ');
            return `
              <section class="deliv-day">
                <div class="deliv-day-head">
                  <span class="deliv-day-dot"></span>
                  <span class="deliv-day-date mono">${esc(g.date)}</span>
                  <span class="pill-count mono">${esc(tag)}</span>
                </div>
                <div class="deliv-grid ${g.items.length === 1 ? 'single-item' : ''}">
                  ${g.items.map(it => {
                    const poster = it.cover_rel
                      ? `/api/media?path=${encodeURIComponent(it.cover_rel)}`
                      : `/api/frame?video=${encodeURIComponent(it.rel_path)}&sec=4&grid=0`;
                    const dlUrl = `/api/media?path=${encodeURIComponent(it.rel_path)}&download=1`;
                    const covDl = it.cover_rel ? `/api/media?path=${encodeURIComponent(it.cover_rel)}&download=1` : '';
                    const resTag = it.width >= 1080 ? '1080p' : `${it.width}p`;
                    const hasProj = knownProjectIds.has(it.project_dir);
                    return `
                      <article class="deliv-card">
                        <div class="deliv-poster" onclick="openDeliverablePlayerModal('${esc(it.rel_path)}')">
                          <img loading="lazy" src="${poster}" alt="${esc(it.title)}" />
                          <span class="deliv-play-btn">${vcIcon('play', 20)}</span>
                          <span class="deliv-res mono">${esc(resTag)}</span>
                          <span class="deliv-dur mono">${fmtTime(it.duration)}</span>
                        </div>
                        <div class="deliv-body">
                          <div class="deliv-badges">
                            <span class="deliv-badge ${it.category === 'vlog' ? 'vlog' : 'koubo'}">${esc(it.category_label)}</span>
                            <span class="deliv-badge ${it.tier === 'final' ? 'final' : 'preview'}">${it.tier === 'final' ? '终版' : '预览'}</span>
                            ${it.standard_badge ? `<span class="deliv-badge bench">${esc(it.standard_badge)}</span>` : ''}
                          </div>
                          <div class="deliv-title" title="${esc(it.title)}">${esc(it.title)}</div>
                          <div class="deliv-file mono truncate" title="${esc(it.filename)}">${esc(it.filename)}</div>
                          <div class="deliv-meta mono">${it.size_mb} MB · ${esc(it.mtime_str)}</div>
                          <div class="deliv-pub-bar">
                            ${[['douyin', '抖音'], ['xiaohongshu', '小红书'], ['shipinhao', '视频号']].map(([pk, plbl]) => {
                              const st = it.publish_copy?.[pk]?.validation?.status || 'ok';
                              return `<button type="button" class="pub-pill ${st}" onclick="openDeliverablePublishModal('${esc(it.rel_path)}','${pk}')" title="查看/复制${plbl}标题介绍标签"><span class="pub-dot ${st}"></span>${plbl}</button>`;
                            }).join('')}
                            ${it.publish_copy?.customized ? `<span class="dim" style="font-size:10px;margin-left:auto;">已自定义</span>` : ''}
                          </div>
                          <div class="deliv-actions">
                            <button class="btn btn-primary btn-sm" onclick="openDeliverablePlayerModal('${esc(it.rel_path)}')">${vcIcon('play', 12)} 观看</button>
                            <button class="btn btn-ghost btn-sm" onclick="openDeliverablePublishModal('${esc(it.rel_path)}','douyin')">${vcIcon('copy', 12)} 文案</button>
                            <a class="btn btn-ghost btn-sm" href="${dlUrl}" download="${esc(it.filename)}">${vcIcon('download', 12)} 下载</a>
                            ${covDl ? `<a class="btn btn-ghost btn-sm" href="${covDl}" download>封面</a>` : ''}
                            ${hasProj ? `<button class="btn btn-ghost btn-sm" onclick="selectTask('${esc(it.project_dir)}', { smartTab: true })">进项目</button>` : ''}
                          </div>
                        </div>
                      </article>
                    `;
                  }).join('')}
                </div>
              </section>
            `;
          }).join('')}
        </div>
      `}
    </div>
  `;
}

// ---------------- VIEW 5: REUSABLE EFFECT & MOTION ASSET LIBRARY ----------------

function getAssetLibraryData() {
  return state.workspace?.effect_assets || { total: 0, groups: [], assets: [] };
}

function getSelectedAssetIds() {
  return state.bundle?.visual?.selected_assets || [];
}

function renderSelectedAssetsBox() {
  const lib = getAssetLibraryData();
  const byId = new Map((lib.assets || []).map(a => [a.id, a]));
  const selIds = getSelectedAssetIds();
  return `
    <section class="card stack-sm">
      <div class="row-between">
        <div class="row" style="gap:8px;">
          ${vcIcon('layers', 14)}
          <span style="font-weight:600;font-size:12.5px;">已选可复用特效资产</span>
          <span class="pill-count mono">${selIds.length}</span>
        </div>
        <div class="row" style="gap:6px;">
          ${selIds.length ? `<button class="btn btn-subtle btn-sm" onclick="copySelectedAssetsPrompt()">${vcIcon('copy', 11)} 复制组合指令</button>` : ''}
          <button class="btn btn-primary btn-sm" onclick="openAssetLibrary()">${vcIcon('layers', 11)} 从特效资产库挑选</button>
        </div>
      </div>
      ${selIds.length === 0
        ? `<div class="muted" style="font-size:11.5px;">暂未绑定专项特效资产。点击右侧「从特效资产库挑选」，可浏览过往 S1 小票卡片、S3 综艺弹跳字幕、BH1 大头框、CS2 圆框聚光、E2 片尾等全部实拍动效并一键选用。</div>`
        : `
          <div class="asset-pill-list">
            ${selIds.map(aid => {
              const info = byId.get(aid);
              const label = info ? `[${info.code}] ${info.name}` : aid;
              return `
                <span class="asset-sel-pill" onclick="openAssetDetailModal('${esc(aid)}')">
                  <span>${esc(label)}</span>
                  <button class="asset-sel-pill-x" title="移出当前任务" onclick="event.stopPropagation();toggleProjectAsset('${esc(aid)}')">×</button>
                </span>
              `;
            }).join('')}
          </div>
        `}
    </section>
  `;
}

function filterEffectAssets() {
  const lib = getAssetLibraryData();
  const q = (state.assetQuery || '').trim().toLowerCase();
  return (lib.assets || []).filter(a => {
    if (state.assetGroup !== 'all' && a.group !== state.assetGroup) return false;
    if (state.assetStatus !== 'all' && a.status !== state.assetStatus) return false;
    if (q) {
      const hay = `${a.id} ${a.code} ${a.name} ${a.group_label} ${a.summary} ${(a.tags || []).join(' ')}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderAssetGridHtml(items) {
  if (!items.length) {
    return `
      <div class="card" style="padding:42px 24px;text-align:center;">
        <div style="font-weight:600;font-size:13.5px;margin-bottom:6px;">没有找到匹配的特效资产</div>
        <div class="muted" style="font-size:12px;">可切换分类、状态筛选或清空搜索关键词</div>
      </div>
    `;
  }
  const selSet = new Set(getSelectedAssetIds());
  const hasProj = Boolean(state.bundle);
  return `
    <div class="asset-grid">
      ${items.map(a => {
        const picked = selSet.has(a.id);
        const statusCls = a.status === 'approved' ? 'asset-status-ok' : 'asset-status-cand';
        const statusLbl = a.status === 'approved' ? '已定稿' : '候选用例';
        const thumbAction = a.sample_rel
          ? `openVideoModal('${esc(a.code + ' · ' + a.name)}','${esc(a.sample_rel)}')`
          : (a.sheet_rel ? `openImageModal('${esc(a.code + ' · ' + a.name)}','${esc(a.sheet_rel)}')` : `openAssetDetailModal('${esc(a.id)}')`);
        return `
          <article class="asset-card ${picked ? 'picked' : ''}">
            <div class="asset-thumb" onclick="${thumbAction}">
              ${a.sheet_rel
                ? `<img src="/api/media?path=${encodeURIComponent(a.sheet_rel)}" alt="${esc(a.name)}" loading="lazy" />`
                : `<div class="asset-thumb-empty">${vcIcon('film', 24)}<span>${esc(a.code)}</span></div>`}
              <span class="asset-group-badge">${esc(a.group_label)}</span>
              ${a.sample_rel ? `<span class="asset-play-badge">${vcIcon('play', 10)} 实播效果</span>` : ''}
            </div>
            <div class="asset-body">
              <div class="row-between" style="gap:6px;">
                <div class="row" style="gap:6px;min-width:0;">
                  <span class="asset-code mono">${esc(a.code)}</span>
                  <span class="truncate" style="font-weight:600;font-size:13px;" title="${esc(a.name)}">${esc(a.name)}</span>
                </div>
                <span class="${statusCls}" style="flex-shrink:0;">${statusLbl}</span>
              </div>
              <div class="asset-summary">${esc(a.summary)}</div>
              ${(a.tags || []).length ? `
                <div class="asset-tags">
                  ${a.tags.slice(0, 4).map(tg => `<span class="asset-tag">${esc(tg)}</span>`).join('')}
                </div>
              ` : ''}
              <div class="asset-actions">
                ${hasProj ? `
                  <div class="row" style="gap:4px;">
                    <button class="btn ${picked ? 'btn-primary' : 'btn-subtle'} btn-sm" onclick="toggleProjectAsset('${esc(a.id)}')">
                      ${picked ? `${vcIcon('check', 11)} 已选用` : `${vcIcon('plus', 11)} 选用`}
                    </button>
                    <button class="btn btn-subtle btn-sm" onclick="sendAssetToReviewReplace('${esc(a.id)}')" title="带着此动效去审片页提出替换意见">替换建议</button>
                  </div>
                ` : `
                  <span class="dim" style="font-size:11px;">${esc(a.approved_at || '')}</span>
                `}
                <div class="row" style="gap:5px;">
                  ${a.compare_rel ? `<button class="btn btn-ghost btn-sm" onclick="openVideoModal('${esc(a.code + ' · 同屏对比')}','${esc(a.compare_rel)}')" title="打开多方案同屏对比视频">对比</button>` : ''}
                  <button class="btn btn-ghost btn-sm" onclick="openAssetDetailModal('${esc(a.id)}')">详情</button>
                </div>
              </div>
            </div>
          </article>
        `;
      }).join('')}
    </div>
  `;
}

function renderIllustrationsWallHtml() {
  const cat = state.workspace?.motion_catalog || { illustrations: [], sheets: {} };
  const grp = state.illuGroup || 'all';
  const list = (cat.illustrations || []).filter(it => grp === 'all' || it.group === grp);
  const sheets = cat.sheets || {};
  const grpNames = { all: '全部 (32)', coffee: '咖啡测评 (10)', vlog: '日常 Vlog (6)', general: '通用情绪 (16)' };
  const lblMap = { coffee: '咖啡', vlog: 'Vlog', general: '通用' };
  return `
    <div class="stack-md">
      <section class="card stack-md">
        <div class="row-between" style="flex-wrap:wrap;gap:8px;">
          <div class="row" style="gap:6px;flex-wrap:wrap;">
            ${Object.entries(grpNames).map(([gid, lbl]) => `
              <button class="cat-tag ${grp === gid ? 'active' : ''}" onclick="state.illuGroup='${gid}';renderView()">${lbl}</button>
            `).join('')}
          </div>
          <span class="muted" style="font-size:11.5px;">点击任意插画 ID 可复制，写分镜 [doodleCallout:图标ID:文案] 或在审稿中指定使用</span>
        </div>
        <div class="illu-sheets-row">
          ${sheets.coffee_vlog_16 ? `
            <div class="illu-sheet-card" onclick="openImageModal('咖啡测评 × Vlog 专属 16 类插画','${esc(sheets.coffee_vlog_16)}')">
              <img src="/api/media?path=${encodeURIComponent(sheets.coffee_vlog_16)}" alt="咖啡与Vlog 16类插画" />
              <div class="illu-sheet-cap">咖啡测评 × Vlog 专属 16 类插画（点击放大）</div>
            </div>
          ` : ''}
          ${sheets.general_16 ? `
            <div class="illu-sheet-card" onclick="openImageModal('通用情绪与打卡 16 类插画','${esc(sheets.general_16)}')">
              <img src="/api/media?path=${encodeURIComponent(sheets.general_16)}" alt="通用 16类插画" />
              <div class="illu-sheet-cap">通用情绪与打卡 16 类插画（点击放大）</div>
            </div>
          ` : ''}
        </div>
      </section>

      <div class="illu-chip-grid">
        ${list.map(it => `
          <button class="illu-chip-card" onclick="copyIllustrationId('${esc(it.id)}','${esc(it.label)}')">
            <div class="row-between" style="width:100%;">
              <span class="asset-code mono" style="font-size:10px;">${lblMap[it.group] || '通用'}</span>
              <span class="dim" style="font-size:10px;">点击复制</span>
            </div>
            <div style="font-weight:600;font-size:12.5px;margin-top:4px;text-align:left;">${esc(it.label)}</div>
            <div class="mono muted" style="font-size:10.5px;text-align:left;">${esc(it.id)}</div>
          </button>
        `).join('')}
      </div>
    </div>
  `;
}

function renderAssetLibraryView() {
  const lib = getAssetLibraryData();
  const groups = lib.groups || [];
  const items = filterEffectAssets();
  const selIds = getSelectedAssetIds();
  const byId = new Map((lib.assets || []).map(a => [a.id, a]));
  const subView = state.assetSubView || 'starter';
  const catComps = state.workspace?.motion_catalog?.components || [];

  return `
    <div class="container-lg stack-md">
      <section class="card stack-md">
        <div class="row-between" style="flex-wrap:wrap;gap:10px;">
          <div class="row" style="gap:6px;flex-wrap:wrap;">
            <button class="btn ${subView === 'starter' ? 'btn-primary' : 'btn-subtle'} btn-sm" onclick="state.assetSubView='starter';renderView()">常用特效模板（推荐 · ${catComps.length}）</button>
            <button class="btn ${subView === 'illustrations' ? 'btn-primary' : 'btn-subtle'} btn-sm" onclick="state.assetSubView='illustrations';renderView()">32 类动态插画</button>
            <button class="btn ${subView === 'components' ? 'btn-primary' : 'btn-subtle'} btn-sm" onclick="state.assetSubView='components';renderView()">历史归档资产 (${lib.total || 0})</button>
          </div>
          ${subView === 'components' ? `
            <input class="asset-search" type="search" value="${esc(state.assetQuery)}" placeholder="搜索代码 / 名称 / 标签..." oninput="setAssetQuery(this.value)" />
          ` : `
            ${state.bundle ? `<span class="plan-stat-pill">当前操作项目：<strong>${esc(state.bundle.story.title.slice(0, 18))}</strong></span>` : ''}
          `}
        </div>
        ${subView === 'starter' ? `
          <div class="scene-chips">
            ${getSceneTabs().map(sc => `
              <button type="button" class="scene-chip ${(state.starterScene || 'all') === sc.id ? 'active' : ''}" onclick="state.starterScene='${sc.id}';renderView()">${sc.label}</button>
            `).join('')}
          </div>
        ` : ''}
        ${subView === 'components' ? `
          <div class="asset-toolbar">
            <div class="asset-group-tabs">
              <button class="cat-tag ${state.assetGroup === 'all' ? 'active' : ''}" onclick="setAssetGroup('all')">全部 (${lib.total || 0})</button>
              ${groups.map(g => `
                <button class="cat-tag ${state.assetGroup === g.id ? 'active' : ''}" onclick="setAssetGroup('${esc(g.id)}')">
                  ${esc(g.label)} (${g.count})
                </button>
              `).join('')}
            </div>
            <div class="asset-filter-right">
              <div class="row" style="gap:4px;">
                <button class="cat-tag ${state.assetStatus === 'all' ? 'active' : ''}" onclick="setAssetStatus('all')">全部状态</button>
                <button class="cat-tag ${state.assetStatus === 'approved' ? 'active' : ''}" onclick="setAssetStatus('approved')">已定稿</button>
                <button class="cat-tag ${state.assetStatus === 'candidate' ? 'active' : ''}" onclick="setAssetStatus('candidate')">候选</button>
              </div>
            </div>
          </div>
        ` : ''}
      </section>

      ${subView === 'starter' ? renderStarterTemplatesHtml() : (subView === 'illustrations' ? renderIllustrationsWallHtml() : `
        <div id="assetGridContainer">
          ${renderAssetGridHtml(items)}
        </div>
      `)}
    </div>
  `;
}

function getSceneTabs() {
  return [
    { id: 'all', label: '全部常用' },
    { id: 'people', label: '人物高光' },
    { id: 'data', label: '数据/结论' },
    { id: 'tag', label: '对比/标签' },
    { id: 'flow', label: '节奏/片头尾' },
    { id: 'coffee', label: '咖啡专用' },
  ];
}

function getCatalogCompMap() {
  const m = new Map();
  (state.workspace?.motion_catalog?.components || []).forEach(c => m.set(c.type, c));
  return m;
}

function getCatalogThemeMap() {
  const m = new Map();
  (state.workspace?.motion_catalog?.themes || []).forEach(t => m.set(t.id, t));
  return m;
}

function getEffectPrimaryText(ef) {
  if (!ef || typeof ef !== 'object') return '';
  if (ef.type === 'statCounter') return String(ef.label || `${ef.prefix || ''}${ef.value ?? ''}${ef.suffix || ''}`);
  if (ef.type === 'vsCompare') return `${ef.leftTitle || '左'} VS ${ef.rightTitle || '右'}`;
  if (ef.type === 'tastingVerdict') return String(ef.summary || ef.title || '');
  if (ef.type === 'bh1Viewfinder') return String(ef.tag || ef.title || '高光名场面');
  if (ef.type === 'reactionIsland') return String(ef.text || ef.kicker || '');
  if (ef.type === 'itemTag') return String(ef.title || ef.text || '');
  if (ef.type === 'vlogTimelineStrip') return String(ef.kicker || '行程进度轴');
  return String(ef.text || ef.title || ef.label || ef.summary || ef.levelLabel || '');
}

function getEffectPrimaryKey(type) {
  if (['bh1Viewfinder'].includes(type)) return 'tag';
  if (['doodleCallout', 'keywordHighlight', 'sticker', 'reactionIsland', 'outro'].includes(type)) return 'text';
  if (['tastingVerdict'].includes(type)) return 'summary';
  if (['statCounter'].includes(type)) return 'label';
  if (['checkin'].includes(type)) return 'mainText';
  return 'title';
}

function getCurrentShotContext() {
  const segs = state.timelineMap?.segments || [];
  const seg = segs[state.curSegIdx] || segs[0] || null;
  const beatIdx = seg ? Number(seg.idx) : 0;
  const beat = state.bundle?.script?.beats?.[beatIdx] || null;
  const cap = findCapAt(state.curTime) || seg?.caption_preview || '';
  return { seg, beatIdx, beat, cap: String(cap || '').trim() };
}

function setReviewRightTab(tab) {
  state.reviewRightTab = tab;
  state.editingEffKey = '';
  const aside = document.querySelector('.comments-pane');
  if (aside && state.viewMode === 'project' && state.activeTab === 'review') {
    aside.innerHTML = renderReviewRightAsideInner();
  } else {
    renderView();
  }
}

function setReviewShotFilter(fid) {
  state.reviewShotFilter = fid;
  const aside = document.querySelector('.comments-pane');
  if (aside && state.viewMode === 'project' && state.activeTab === 'review') {
    aside.innerHTML = renderReviewRightAsideInner();
  } else {
    renderView();
  }
}

function renderCurrentShotEffectsPane() {
  const { seg, beatIdx, beat, cap } = getCurrentShotContext();
  const compMap = getCatalogCompMap();
  const themeMap = getCatalogThemeMap();
  const effs = Array.isArray(beat?.effects) ? beat.effects : [];
  const defaultTheme = state.bundle?.visual?.motion_preset || 'luxe_glass';
  const quickPicks = [
    ['bh1Viewfinder', '人物大头聚焦', '框脸放大表情高光'],
    ['reactionIsland', '灵动岛吐槽条', '顶部波形内心 OS'],
    ['statCounter', '数据数字卡', '突出价格/款数/时长'],
    ['itemTag', '右侧浮标标签', '轻巧标注单品或步骤'],
  ];

  return `
    <div id="shotEffectsPane" class="comments-list" style="gap:10px;padding:12px;">
      <div class="shot-ctx-banner">
        <div class="row-between" style="gap:6px;">
          <span class="mono" style="font-size:11.5px;font-weight:700;color:var(--accent);">
            ${seg ? `第 #${seg.beat_no} 镜 · ${esc(seg.chapter || '正片')}` : '当前镜头'}
          </span>
          <span class="dim mono" style="font-size:11px;">${seg ? `${esc(seg.src)} · ${fmtTime(seg.tl_start)}` : fmtTime(state.curTime)}</span>
        </div>
        <div class="shot-ctx-caption">
          <span class="dim" style="font-size:11px;">口播字幕：</span>${esc(cap || beat?.note || '此镜头为动作/过场画面')}
        </div>
      </div>

      ${effs.length === 0 ? `
        <div class="card stack-sm" style="padding:14px 13px;border-style:dashed;">
          <div class="row-between">
            <span style="font-weight:700;font-size:12.5px;">这一镜还没有配特效</span>
            <span class="dim" style="font-size:11px;">点选下方高频模板快速添加</span>
          </div>
          <div class="quick-eff-grid">
            ${quickPicks.map(([qType, qName, qDesc]) => `
              <button type="button" class="quick-eff-btn" onclick="openEffectPickerModal({mode:'beat',beatIdx:${beatIdx},preselectType:'${qType}'})">
                <span style="font-weight:700;font-size:12px;color:var(--accent);">+ ${qName}</span>
                <span class="muted" style="font-size:10.5px;">${qDesc}</span>
              </button>
            `).join('')}
          </div>
          <button type="button" class="btn btn-primary btn-sm" style="width:100%;margin-top:2px;" onclick="openEffectPickerModal({mode:'beat',beatIdx:${beatIdx}})">
            浏览全部 17 款特效模板...
          </button>
        </div>
      ` : effs.map((ef, ei) => {
        const comp = compMap.get(ef.type) || { name: ef.raw_type || ef.type || '特效', preview_rel: null, scene_label: '', code: 'FX' };
        const th = themeMap.get(ef.theme || defaultTheme) || { name: '液态玻璃', accent: '#F6C87A' };
        const key = `${beatIdx}_${ei}`;
        const isEditing = state.editingEffKey === key;
        const pText = getEffectPrimaryText(ef);
        const subText = ef.sub || ef.sublabel || ef.audience || '';
        return `
          <div class="shot-eff-card">
            <div class="shot-eff-top">
              ${comp.preview_rel
                ? `<img class="shot-eff-thumb" src="/api/media?path=${encodeURIComponent(comp.preview_rel)}" alt="${esc(comp.name)}" />`
                : `<div class="shot-eff-thumb picker-thumb-empty" style="height:62px;">${esc(comp.code || 'FX')}</div>`}
              <div style="flex:1;min-width:0;">
                <div class="row-between" style="gap:6px;">
                  <span style="font-weight:700;font-size:12.5px;">${esc(comp.name)}</span>
                  <span class="theme-dot" title="${esc(th.name)}" style="background:${esc(th.accent)};"></span>
                </div>
                <div class="truncate" style="font-size:12px;color:var(--ink);margin-top:2px;">${esc(pText || '（默认文案）')}</div>
                ${subText ? `<div class="dim truncate" style="font-size:10.5px;margin-top:1px;">${esc(subText)}</div>` : ''}
              </div>
            </div>
            ${isEditing ? `
              <div class="shot-eff-inline-edit">
                <div class="row-between">
                  <label style="font-size:11px;font-weight:600;">卡片文字</label>
                  ${cap ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:1px 6px;font-size:10.5px;color:var(--accent);" onclick="fillInlineEditFromCaption()">填入本镜字幕</button>` : ''}
                </div>
                <input id="inlineEffMain" class="input" value="${esc(pText)}" placeholder="输入卡片主文字" />
                <input id="inlineEffSub" class="input" value="${esc(subText)}" placeholder="补充小字（可留空）" />
                <div class="row" style="gap:6px;justify-content:flex-end;">
                  <button type="button" class="btn btn-subtle btn-sm" onclick="state.editingEffKey='';refreshShotEffectsPaneOnly();">取消</button>
                  <button type="button" class="btn btn-primary btn-sm" onclick="saveInlineBeatEffect(${beatIdx}, ${ei})">保存</button>
                </div>
              </div>
            ` : `
              <div class="shot-eff-actions">
                <button type="button" class="btn btn-subtle btn-sm" onclick="state.editingEffKey='${key}';refreshShotEffectsPaneOnly();">改文案</button>
                <button type="button" class="btn btn-subtle btn-sm" onclick="openEffectPickerModal({mode:'replace_beat',beatIdx:${beatIdx},effIdx:${ei}})">换特效</button>
                <button type="button" class="btn btn-ghost btn-sm" style="color:var(--danger,#b91c1c);margin-left:auto;" onclick="removeBeatEffect(${beatIdx},${ei})">删掉</button>
              </div>
            `}
          </div>
        `;
      }).join('')}
    </div>

    <div class="shot-eff-footer">
      ${state.effectsDirty ? `<div class="dirty-remux-hint">已修改特效或文字，点下面按钮即可刷新成片预览</div>` : ''}
      <div class="row" style="gap:8px;">
        ${effs.length > 0 ? `<button type="button" class="btn btn-ghost btn-sm" style="flex:1;" onclick="openEffectPickerModal({mode:'beat',beatIdx:${beatIdx}})">+ 再加一个特效</button>` : ''}
        <button type="button" class="btn ${state.effectsDirty ? 'btn-primary' : 'btn-ghost'} btn-sm" style="flex:1;" onclick="quickRemux()">一键重新生成预览</button>
      </div>
      <button type="button" class="btn btn-subtle btn-sm" style="font-size:11px;color:var(--muted);" onclick="setReviewRightTab('comments')">
        想让 AI 调整剪辑节奏或字幕？切到「意见」留言
      </button>
    </div>
  `;
}

function refreshShotEffectsPaneOnly() {
  if (state.viewMode !== 'project' || state.activeTab !== 'review') return;
  if ((state.reviewRightTab || 'effects') !== 'effects') return;
  const aside = document.querySelector('.comments-pane');
  if (!aside) return;
  aside.innerHTML = renderReviewRightAsideInner();
}

function fillInlineEditFromCaption() {
  const { cap } = getCurrentShotContext();
  const inp = document.getElementById('inlineEffMain');
  if (inp && cap) {
    inp.value = cap;
    inp.focus();
  }
}

async function saveInlineBeatEffect(beatIdx, effIdx) {
  const bt = state.bundle?.script?.beats?.[beatIdx];
  if (!bt) return;
  const mainVal = document.getElementById('inlineEffMain')?.value.trim() || '';
  const subVal = document.getElementById('inlineEffSub')?.value.trim() || '';
  const curEffs = Array.isArray(bt.effects) ? [...bt.effects] : [];
  const target = { ...(curEffs[effIdx] || {}) };
  if (mainVal) {
    const pk = getEffectPrimaryKey(target.type);
    target[pk] = mainVal;
  }
  if (target.type === 'statCounter') target.sublabel = subVal;
  else if (target.type === 'tastingVerdict') target.audience = subVal;
  else target.sub = subVal;
  curEffs[effIdx] = target;
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/beats/${beatIdx}/effects`, { effects: curEffs });
    state.editingEffKey = '';
    state.effectsDirty = true;
    refreshShotEffectsPaneOnly();
    VCApi.toast('文案已保存，点「一键重新生成预览」查看效果', 'ok');
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

function renderStarterTemplatesHtml() {
  const cat = state.workspace?.motion_catalog || { components: [] };
  const sc = state.starterScene || 'all';
  const comps = (cat.components || []).filter(c => sc === 'all' || c.scene === sc);
  const { beatIdx, seg } = getCurrentShotContext();
  return `
    <div class="starter-grid">
      ${comps.map(c => `
        <article class="starter-card">
          <div class="starter-thumb" onclick="${c.preview_rel ? `openImageModal('${esc(c.name)}','${esc(c.preview_rel)}')` : ''}">
            ${c.preview_rel
              ? `<img src="/api/media?path=${encodeURIComponent(c.preview_rel)}" alt="${esc(c.name)}" loading="lazy" />`
              : `<div class="picker-thumb-empty" style="height:100%;">${esc(c.name)}</div>`}
            <span class="asset-group-badge">${esc(c.scene_label || '常用')}</span>
          </div>
          <div class="starter-body">
            <div style="font-weight:700;font-size:13.5px;">${esc(c.name)}</div>
            <div class="starter-when">${esc(c.when_to_use || c.desc)}</div>
            <div class="row" style="gap:6px;margin-top:4px;">
              ${state.bundle
                ? `<button type="button" class="btn btn-primary btn-sm" style="flex:1;" onclick="applyStarterToCurrentShot('${esc(c.type)}')">用到第 #${seg ? seg.beat_no : (beatIdx + 1)} 镜</button>`
                : `<span class="dim" style="font-size:11px;">先在左侧选一个视频任务即可一键使用</span>`}
              ${c.sample_rel
                ? `<button type="button" class="btn btn-ghost btn-sm" onclick="openVideoModal('${esc(c.name)} · 样片','${esc(c.sample_rel)}')">看样片</button>`
                : (c.preview_rel ? `<button type="button" class="btn btn-ghost btn-sm" onclick="openImageModal('${esc(c.name)} · 预览','${esc(c.preview_rel)}')">查看大图</button>` : '')}
            </div>
          </div>
        </article>
      `).join('')}
    </div>
  `;
}

function applyStarterToCurrentShot(compType) {
  if (!state.bundle) {
    VCApi.toast('请先在左侧选择一个视频任务', 'error');
    return;
  }
  const { beatIdx } = getCurrentShotContext();
  state.viewMode = 'project';
  state.activeTab = 'review';
  state.reviewRightTab = 'effects';
  renderAll();
  setTimeout(() => {
    openEffectPickerModal({ mode: 'beat', beatIdx, preselectType: compType });
  }, 60);
}

function formatBeatEffectLabel(ef, compMap = null) {
  if (!ef || typeof ef !== 'object') return '';
  const cmap = compMap || getCatalogCompMap();
  const typeName = cmap.get(ef.type)?.name || ef.raw_type || ef.type || '';
  const detail = ef.title || ef.text || ef.label || ef.levelLabel || ef.summary || ef.icon || '';
  return detail ? `${typeName} · ${String(detail).slice(0, 14)}` : typeName;
}

async function copyIllustrationId(id, label) {
  const cue = `[doodleCallout:${id}:${label}]`;
  await VCApi.copyText(cue);
  VCApi.toast(`已复制插画指令：${cue}`, 'ok');
}

function clearDraftReplaceEffect() {
  state.draft.replace_effect = null;
  renderView();
}

function sendAssetToReviewReplace(assetId) {
  if (!state.projectId || !state.bundle) {
    VCApi.toast('请先选择一个任务', 'error');
    return;
  }
  const a = (getAssetLibraryData().assets || []).find(x => x.id === assetId);
  if (!a) return;
  state.draft.replace_effect = {
    id: a.id,
    code: a.code,
    name: a.name,
    engine_type: a.engine_type || '',
    theme: state.bundle?.visual?.motion_preset || 'v1_minimal',
    icon: a.default_props?.icon || '',
    note: '',
  };
  if (!state.draft.comment.trim()) {
    state.draft.comment = `将此处动效替换为 [${a.code}] ${a.name}`;
  }
  state.draft.category = '动效包装';
  state.viewMode = 'project';
  state.activeTab = 'review';
  renderAll();
  VCApi.toast(`已带入审稿替换目标：${a.name}`, 'ok');
}

function openEffectPickerModal(opts = {}) {
  const mode = opts.mode || 'review';
  const beatIdx = opts.beatIdx;
  const effIdx = opts.effIdx;
  const preselectType = opts.preselectType || '';
  const cat = state.workspace?.motion_catalog || { components: [], themes: [], illustrations: [] };
  const comps = cat.components || [];
  const themes = cat.themes || [];
  const illus = cat.illustrations || [];
  const defaultTheme = state.bundle?.visual?.motion_preset || 'luxe_glass';
  const { cap } = getCurrentShotContext();

  window.__PICKER_CTX__ = { mode, beatIdx, effIdx, scene: 'all', theme: defaultTheme };
  const titleMap = {
    beat: `给第 #${(beatIdx ?? 0) + 1} 镜加个特效`,
    replace_beat: `替换第 #${(beatIdx ?? 0) + 1} 镜的特效`,
    review: '选择想替换成的特效',
  };
  const btnMap = {
    beat: '添加到这一镜',
    replace_beat: '确认替换此特效',
    review: '带入审稿意见',
  };

  openModal(titleMap[mode] || '选择特效模板', `
    <div class="stack-md" style="gap:12px;">
      <div class="scene-chips" id="pickerSceneChips" style="flex-shrink:0;">
          ${getSceneTabs().map(sc => `
            <button type="button" class="scene-chip ${sc.id === 'all' ? 'active' : ''}" data-scene="${sc.id}" onclick="filterPickerScene('${sc.id}')">${sc.label}</button>
          `).join('')}
        </div>

      <div class="picker-grid" id="pickerGrid">
        ${comps.map((c, ci) => `
          <button type="button" class="picker-card" data-ci="${ci}" data-scene="${esc(c.scene || 'people')}" onclick="selectPickerComponent(${ci})">
            ${c.preview_rel
              ? `<img src="/api/media?path=${encodeURIComponent(c.preview_rel)}" alt="${esc(c.name)}" />`
              : `<div class="picker-thumb-empty">${esc(c.name)}</div>`}
            <div style="padding:8px 9px;">
              <div style="font-weight:700;font-size:12.5px;color:var(--ink);">${esc(c.name)}</div>
              <div class="muted" style="font-size:10.5px;margin-top:2px;line-height:1.35;">${esc(c.when_to_use || c.desc)}</div>
            </div>
          </button>
        `).join('')}
      </div>

      <div class="stack-sm" style="padding-top:10px;border-top:1px solid var(--border);">
        <div class="stack-sm">
          <label style="font-size:11.5px;font-weight:600;">第 2 步 · 选风格颜色</label>
          <div class="theme-swatch-row" id="pickerThemeRow">
            ${themes.map(t => `
              <button type="button" class="theme-swatch ${t.id === defaultTheme ? 'active' : ''}" data-tid="${esc(t.id)}" onclick="selectPickerTheme('${esc(t.id)}')">
                <span class="theme-dot" style="background:${esc(t.accent)};"></span>
                <span>${esc(t.name)}</span>
              </button>
            `).join('')}
          </div>
        </div>

        <div class="stack-sm">
          <div class="row-between">
            <label style="font-size:11.5px;font-weight:600;">第 3 步 · 填写展示文字</label>
            ${cap ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:1px 8px;font-size:11px;color:var(--accent);" onclick="fillPickerFromCaption()">一键填入本镜字幕</button>` : ''}
          </div>
          <div class="row" style="gap:8px;">
            <input id="pickerText" class="input" style="flex:1.4;" placeholder="${cap ? '本镜字幕：' + esc(cap) : '如：第一锅开测 / 太香了'}" />
            <input id="pickerSubText" class="input" style="flex:1;" placeholder="补充小字（可留空）" />
          </div>
        </div>

        <details class="picker-details">
          <summary>高级选项：更换小插画（默认已自动配好）</summary>
          <select id="pickerIcon" class="select" style="margin-top:8px;">
            <option value="">自动匹配最合适的小插画</option>
            ${illus.map(it => `<option value="${esc(it.id)}">${esc(it.label)}</option>`).join('')}
          </select>
        </details>

        <div class="row-between" style="padding-top:4px;">
          <span id="pickerSelectedHint" class="muted" style="font-size:11.5px;">请先点选上方任意特效卡片</span>
          <button id="pickerConfirmBtn" class="btn btn-primary btn-sm" disabled onclick="confirmPickerSelection()">${btnMap[mode] || '确认应用'}</button>
        </div>
      </div>
    </div>
  `);
  window.__PICKER_SEL_IDX__ = -1;
  if (preselectType) {
    const pIdx = comps.findIndex(c => c.type === preselectType);
    if (pIdx >= 0) selectPickerComponent(pIdx);
  }
}

function filterPickerScene(sceneId) {
  if (window.__PICKER_CTX__) window.__PICKER_CTX__.scene = sceneId;
  document.querySelectorAll('#pickerSceneChips .scene-chip').forEach(el => {
    el.classList.toggle('active', el.dataset.scene === sceneId);
  });
  document.querySelectorAll('#pickerGrid .picker-card').forEach(el => {
    const show = sceneId === 'all' || el.dataset.scene === sceneId;
    el.style.display = show ? '' : 'none';
  });
}

function selectPickerTheme(themeId) {
  if (window.__PICKER_CTX__) window.__PICKER_CTX__.theme = themeId;
  document.querySelectorAll('#pickerThemeRow .theme-swatch').forEach(el => {
    el.classList.toggle('active', el.dataset.tid === themeId);
  });
}

function fillPickerFromCaption() {
  const { cap } = getCurrentShotContext();
  const inp = document.getElementById('pickerText');
  if (inp && cap) {
    inp.value = cap;
    inp.focus();
  }
}

function selectPickerComponent(idx) {
  const comps = state.workspace?.motion_catalog?.components || [];
  const c = comps[idx];
  if (!c) return;
  window.__PICKER_SEL_IDX__ = idx;
  document.querySelectorAll('.picker-card').forEach(el => {
    el.classList.toggle('selected', Number(el.dataset.ci) === idx);
  });
  const hint = document.getElementById('pickerSelectedHint');
  if (hint) hint.textContent = `已选：${c.name}（${c.scene_label || '常用'}）`;
  const btn = document.getElementById('pickerConfirmBtn');
  if (btn) btn.disabled = false;
  const iconSel = document.getElementById('pickerIcon');
  if (iconSel && c.default_props?.icon) iconSel.value = c.default_props.icon;
}

async function confirmPickerSelection() {
  const ctx = window.__PICKER_CTX__ || {};
  const comps = state.workspace?.motion_catalog?.components || [];
  const c = comps[window.__PICKER_SEL_IDX__];
  if (!c) return;
  const theme = ctx.theme || state.bundle?.visual?.motion_preset || 'luxe_glass';
  const icon = document.getElementById('pickerIcon')?.value || '';
  const customTxt = document.getElementById('pickerText')?.value.trim() || '';
  const customSub = document.getElementById('pickerSubText')?.value.trim() || '';

  const buildEffObj = (existing = {}) => {
    const eff = { ...(c.default_props || {}), type: c.type, theme, dur: existing.dur || c.default_dur || 3.2 };
    if (existing.anchor_text) eff.anchor_text = existing.anchor_text;
    if (icon) eff.icon = icon;
    if (customTxt) eff[getEffectPrimaryKey(c.type)] = customTxt;
    if (customSub) {
      if (c.type === 'statCounter') eff.sublabel = customSub;
      else if (c.type === 'tastingVerdict') eff.audience = customSub;
      else eff.sub = customSub;
    }
    return eff;
  };

  if ((ctx.mode === 'beat' || ctx.mode === 'replace_beat') && ctx.beatIdx != null) {
    const bt = state.bundle?.script?.beats?.[ctx.beatIdx];
    if (!bt) return;
    const prevList = Array.isArray(bt.effects) ? [...bt.effects] : [];
    if (ctx.mode === 'replace_beat' && ctx.effIdx != null && prevList[ctx.effIdx]) {
      prevList[ctx.effIdx] = buildEffObj(prevList[ctx.effIdx]);
    } else {
      prevList.push(buildEffObj({}));
    }
    try {
      state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/beats/${ctx.beatIdx}/effects`, { effects: prevList });
      state.effectsDirty = true;
      state.editingEffKey = '';
      closeModal();
      if (state.activeTab === 'review') refreshShotEffectsPaneOnly();
      else renderView();
      VCApi.toast(`${ctx.mode === 'replace_beat' ? '已替换' : '已添加'}「${c.name}」，点「一键重新生成预览」查看效果`, 'ok');
    } catch (err) {
      VCApi.toast(`保存失败：${err.message}`, 'error');
    }
  } else {
    state.draft.replace_effect = {
      id: c.type,
      code: c.code,
      name: c.name,
      engine_type: c.type,
      theme,
      icon,
      note: customTxt,
    };
    if (!state.draft.comment.trim()) {
      state.draft.comment = `将此处动效替换为「${c.name}」${customTxt ? '（文案：' + customTxt + '）' : ''}`;
    }
    state.draft.category = '动效贴纸';
    closeModal();
    renderView();
    VCApi.toast(`已指定替换动效：${c.name}`, 'ok');
  }
}

async function removeBeatEffect(beatIdx, effIdx) {
  const bt = state.bundle?.script?.beats?.[beatIdx];
  if (!bt) return;
  const nextEffs = (Array.isArray(bt.effects) ? bt.effects : []).filter((_, i) => i !== effIdx);
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/beats/${beatIdx}/effects`, { effects: nextEffs });
    state.effectsDirty = true;
    state.editingEffKey = '';
    if (state.activeTab === 'review') refreshShotEffectsPaneOnly();
    else renderView();
    VCApi.toast('已删掉此特效，点「一键重新生成预览」查看效果', 'ok');
  } catch (err) {
    VCApi.toast(`移除失败：${err.message}`, 'error');
  }
}

function setAssetGroup(grp) {
  state.assetGroup = grp;
  renderView();
}

function setAssetStatus(st) {
  state.assetStatus = st;
  renderView();
}

function setAssetQuery(val) {
  state.assetQuery = val;
  const gridEl = document.getElementById('assetGridContainer');
  if (gridEl) gridEl.innerHTML = renderAssetGridHtml(filterEffectAssets());
}

async function toggleProjectAsset(assetId) {
  if (!state.projectId || !state.bundle) {
    VCApi.toast('请先在左侧选择或新建一个任务', 'error');
    return;
  }
  const cur = [...getSelectedAssetIds()];
  const idx = cur.indexOf(assetId);
  const added = idx === -1;
  if (added) cur.push(assetId);
  else cur.splice(idx, 1);

  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/effect-assets`, { asset_ids: cur });
    VCApi.toast(added ? '已加入当前任务特效组合' : '已从当前任务移出', 'ok');
    renderView();
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

async function copySelectedAssetsPrompt() {
  const lib = getAssetLibraryData();
  const byId = new Map((lib.assets || []).map(a => [a.id, a]));
  const selIds = getSelectedAssetIds();
  if (!selIds.length) {
    VCApi.toast('尚未选择任何特效资产', 'error');
    return;
  }
  const lines = ['请按以下已选定的「特效资产库」模板执行本片制作：'];
  selIds.forEach((aid, i) => {
    const a = byId.get(aid);
    if (!a) { lines.push(`${i + 1}. ${aid}`); return; }
    const refs = (a.reference_codes || []).join(', ');
    lines.push(`${i + 1}. [${a.code}] ${a.name}（${a.group_label}）${refs ? ` -> 复用脚本: ${refs}` : ''}`);
  });
  await VCApi.copyText(lines.join('\n'));
  VCApi.toast('已复制特效组合复用指令', 'ok');
}

function openAssetDetailModal(assetId) {
  const lib = getAssetLibraryData();
  const a = (lib.assets || []).find(x => x.id === assetId);
  if (!a) return;
  const picked = getSelectedAssetIds().includes(a.id);
  const hasProj = Boolean(state.bundle);
  const nextStatus = a.status === 'approved' ? 'candidate' : 'approved';
  const nextLbl = a.status === 'approved' ? '改为候选用例' : '设为已定稿资产';

  openModal(`[${a.code}] ${a.name}`, `
    <div class="stack-md">
      ${a.sample_rel ? `<video class="modal-video" controls autoplay loop src="/api/media?path=${encodeURIComponent(a.sample_rel)}"></video>` : ''}
      ${!a.sample_rel && a.sheet_rel ? `<img src="/api/media?path=${encodeURIComponent(a.sheet_rel)}" alt="${esc(a.name)}" style="width:100%;max-height:46vh;object-fit:contain;border-radius:8px;background:#141210;" />` : ''}

      <div class="row-between" style="flex-wrap:wrap;gap:8px;">
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          <span class="asset-code mono">${esc(a.code)}</span>
          <span class="${a.status === 'approved' ? 'asset-status-ok' : 'asset-status-cand'}">${a.status === 'approved' ? '已定稿' : '候选用例'}</span>
          <span class="tag">${esc(a.group_label)}</span>
          ${a.approved_at ? `<span class="dim mono" style="font-size:11px;">${esc(a.approved_at)}</span>` : ''}
        </div>
        <div class="row" style="gap:6px;">
          ${a.sheet_rel ? `<button class="btn btn-subtle btn-sm" onclick="openImageModal('${esc(a.code + ' 联系表')}','${esc(a.sheet_rel)}')">查看高清联系表</button>` : ''}
          ${a.compare_rel ? `<button class="btn btn-subtle btn-sm" onclick="openVideoModal('${esc(a.code + ' 同屏对比')}','${esc(a.compare_rel)}')">同屏对比视频</button>` : ''}
        </div>
      </div>

      <div style="font-size:12.5px;line-height:1.6;">${esc(a.summary)}</div>

      ${(a.rules || []).length ? `
        <div class="stack-sm">
          <div style="font-weight:600;font-size:12px;">设计规范与落地约束</div>
          <ul style="margin:0;padding-left:18px;font-size:11.5px;color:var(--muted);line-height:1.6;">
            ${a.rules.map(r => `<li>${esc(r)}</li>`).join('')}
          </ul>
        </div>
      ` : ''}

      ${(a.reference_codes || []).length ? `
        <div class="stack-sm">
          <div style="font-weight:600;font-size:12px;">关联渲染脚本 / 代码资产</div>
          <div class="asset-detail-code mono">${esc(a.reference_codes.join('\n'))}</div>
        </div>
      ` : ''}

      <div class="row-between" style="padding-top:8px;border-top:1px solid var(--border);flex-wrap:wrap;gap:8px;">
        <div class="row" style="gap:6px;">
          <button class="btn btn-ghost btn-sm" onclick="toggleAssetApproval('${esc(a.id)}','${nextStatus}')">${nextLbl}</button>
          <button class="btn btn-subtle btn-sm" onclick="copySingleAssetPrompt('${esc(a.id)}')">${vcIcon('copy', 11)} 复制复用指令</button>
        </div>
        ${hasProj ? `
          <button class="btn ${picked ? 'btn-subtle' : 'btn-primary'} btn-sm" onclick="toggleProjectAsset('${esc(a.id)}');closeModal();">
            ${picked ? '从当前任务移出' : '选用至当前任务'}
          </button>
        ` : ''}
      </div>
    </div>
  `);
}

async function copySingleAssetPrompt(assetId) {
  const a = (getAssetLibraryData().assets || []).find(x => x.id === assetId);
  if (!a) return;
  const refs = (a.reference_codes || []).join(', ');
  const msg = `请复用特效资产 [${a.code}] ${a.name}（分类：${a.group_label}）。${refs ? `参考实现：${refs}。` : ''}${a.summary ? `风格说明：${a.summary}` : ''}`;
  await VCApi.copyText(msg);
  VCApi.toast('已复制资产复用指令', 'ok');
}

async function toggleAssetApproval(assetId, nextStatus) {
  try {
    const res = await VCApi.post('/api/effect-assets', { id: assetId, status: nextStatus });
    if (state.workspace) state.workspace.effect_assets = res;
    renderTaskRail();
    if (state.viewMode === 'assets') renderView();
    openAssetDetailModal(assetId);
    VCApi.toast(nextStatus === 'approved' ? '已标记为已定稿资产' : '已切换为候选用例', 'ok');
  } catch (err) {
    VCApi.toast(`更新失败：${err.message}`, 'error');
  }
}

function openAddAssetModal() {
  const groups = getAssetLibraryData().groups || [];
  openModal('归档新特效 / 动效资产', `
    <div class="stack-md">
      <div class="row" style="gap:10px;">
        <div class="stack-sm" style="flex:0.9;">
          <label style="font-size:12px;font-weight:600;">资产代号 (如 S6-Cyber)</label>
          <input id="newAssetCode" class="input" placeholder="如 S1-Receipt / BH2" />
        </div>
        <div class="stack-sm" style="flex:1.4;">
          <label style="font-size:12px;font-weight:600;">资产名称</label>
          <input id="newAssetName" class="input" placeholder="如 咖啡热敏小票弹窗" />
        </div>
      </div>
      <div class="row" style="gap:10px;">
        <div class="stack-sm" style="flex:1;">
          <label style="font-size:12px;font-weight:600;">所属分类</label>
          <select id="newAssetGroup" class="select">
            ${groups.map(g => `<option value="${esc(g.id)}">${esc(g.label)}</option>`).join('')}
          </select>
        </div>
        <div class="stack-sm" style="flex:1;">
          <label style="font-size:12px;font-weight:600;">资产状态</label>
          <select id="newAssetStatus" class="select">
            <option value="approved">已定稿资产</option>
            <option value="candidate">候选用例</option>
          </select>
        </div>
      </div>
      <div class="stack-sm">
        <label style="font-size:12px;font-weight:600;">设计风格与适用场景说明</label>
        <textarea id="newAssetSummary" class="textarea" rows="2" placeholder="描述动效节奏、字体配色、适用片段..."></textarea>
      </div>
      <div class="stack-sm">
        <label style="font-size:12px;font-weight:600;">标签（逗号分隔）</label>
        <input id="newAssetTags" class="input" placeholder="如 测评卡片, 热敏纸, 1080p" />
      </div>
      <div class="stack-sm">
        <label style="font-size:12px;font-weight:600;">实播样片路径（工作区相对路径，可选）</label>
        <input id="newAssetSample" class="input mono" placeholder="如 output/2026-12-18_materials/v3/style_lab/style_S1_receipt.mp4" />
      </div>
      <div class="stack-sm">
        <label style="font-size:12px;font-weight:600;">联系表截图路径（可选）</label>
        <input id="newAssetSheet" class="input mono" placeholder="如 output/2026-12-18_materials/v3/style_lab/style_lab_5styles_sheet.jpg" />
      </div>
      <div class="stack-sm">
        <label style="font-size:12px;font-weight:600;">渲染脚本路径（可选）</label>
        <input id="newAssetRef" class="input mono" placeholder="如 library/motion_templates/s1_receipt_cards.mjs" />
      </div>
      <div class="row-between">
        <span class="dim" style="font-size:11px;">提交后将写入 library/motion_templates/registry.json</span>
        <button class="btn btn-primary" onclick="submitNewAsset()">保存并入库</button>
      </div>
    </div>
  `);
}

async function submitNewAsset() {
  const name = document.getElementById('newAssetName')?.value.trim();
  if (!name) {
    VCApi.toast('请填写资产名称', 'error');
    return;
  }
  try {
    const res = await VCApi.post('/api/effect-assets', {
      code: document.getElementById('newAssetCode')?.value.trim(),
      name,
      group: document.getElementById('newAssetGroup')?.value || 'cards',
      status: document.getElementById('newAssetStatus')?.value || 'approved',
      summary: document.getElementById('newAssetSummary')?.value.trim(),
      tags: document.getElementById('newAssetTags')?.value.trim(),
      verified_sample: document.getElementById('newAssetSample')?.value.trim(),
      verified_sheet: document.getElementById('newAssetSheet')?.value.trim(),
      reference_code: document.getElementById('newAssetRef')?.value.trim(),
    });
    if (state.workspace) state.workspace.effect_assets = res;
    closeModal();
    renderAll();
    VCApi.toast('新特效资产已入库', 'ok');
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

window.addEventListener('DOMContentLoaded', initApp);
