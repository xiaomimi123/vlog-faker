// VlogCraft Studio · 五步极简暖白编辑室工作台（零外部依赖、零 Emoji）

const STAGES = [
  { id: 1, code: '01', name: '导入素材', sub: '选目录建档 · 联系表预览' },
  { id: 2, code: '02', name: '故事与剧本', sub: '多故事线 · 梗概与选片' },
  { id: 3, code: '03', name: '生成视频与包装', sub: '按剧本生成视频 · 配乐调色' },
  { id: 4, code: '04', name: '字幕与合片', sub: 'FunASR 识别 · 校对 · 合片' },
  { id: 5, code: '05', name: '封面与交付', sub: '竖版封面 · 剪映 · 质检' },
];

const state = {
  workspace: null,
  activeStage: 1,
  projectId: null,
  bundle: null,

  // Step 1: Import & Materials
  showImportWizard: false,
  importForm: {
    source_dir: '',
    custom_dir: '',
    batch_name: '2026-11-25_daily_vlog',
    project_name: '2026-11-25_daily_vlog',
    template_id: 'laoma-vlog',
    hardlink: true,
    run_asr: false,
  },
  importTask: null,
  selectedBatch: '',
  batchData: null,
  materialFilter: 'all',
  selectedClipIdx: 0,

  // Step 2: Story & Ledger
  sampleChapter: '',
  sampleTask: null,
  outlineTask: null,
  ledgerFilter: 'all',
  showRawSynopsis: false,

  // Step 3: Packaging & Base Render
  renderBaseTask: null,
  showPackagingMockup: false,

  // Step 4: Captions & Final Mux
  asrTask: null,
  muxTask: null,
  showCorrections: false,
  newCorrSrc: '',
  newCorrDst: '',

  // Step 5: Cover & Delivery
  coverFeedMode: false,
  coverImages: { top: null, bottom: null },
  qaTask: null,

  // Global Sidebar & Drawers
  showArchivedProjects: false,
  activeDrawer: null,
  tasksList: [],
};

function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function fmtTime(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const m = Math.floor(s / 60);
  const r = (s % 60).toFixed(2).padStart(5, '0');
  return `${String(m).padStart(2, '0')}:${r}`;
}

function getBeatSrcRel(beat) {
  if (!beat || !state.bundle) return '';
  const src = beat.src || '';
  if (src.includes('/')) return src;
  const matDir = state.bundle.script.material_dir || `library/materials/${state.bundle.project.material_batch}`;
  return matDir ? `${matDir.replace(/\/$/, '')}/${src}` : src;
}

// ---------------- INIT & PROJECT LOADING ----------------

async function initApp() {
  document.getElementById('btnNewBatch').innerHTML = `${vcIcon('plus', 14)} 新建批次 / 导入素材`;
  document.getElementById('icoSliders').innerHTML = vcIcon('sliders', 14);
  document.getElementById('icoTerminal').innerHTML = vcIcon('terminal', 14);

  try {
    state.workspace = await VCApi.get('/api/workspace');
    if (state.workspace.source_dirs?.length) {
      state.importForm.source_dir = state.workspace.source_dirs[0].rel_path;
    }
    const projects = state.workspace.projects || [];
    if (projects.length) {
      state.projectId = projects[0].id;
    } else {
      state.showImportWizard = true;
    }
    renderProjectSelector();
    if (state.projectId) {
      await loadProject(state.projectId);
    } else if (state.workspace.batches?.length) {
      await loadBatchMaterials(state.workspace.batches[0].name);
      renderAll();
    } else {
      renderAll();
    }
  } catch (err) {
    VCApi.toast(`初始化失败：${err.message}`, 'error');
    renderAll();
  }
}

async function refreshWorkspace() {
  state.workspace = await VCApi.get('/api/workspace');
  renderProjectSelector();
}

function onToggleArchived(checked) {
  state.showArchivedProjects = Boolean(checked);
  renderProjectSelector();
}

function renderProjectSelector() {
  const sel = document.getElementById('projectSelect');
  const bindEl = document.getElementById('projectBindingInfo');
  const archWrap = document.getElementById('archivedToggleWrap');
  const archLbl = document.getElementById('archivedToggleLabel');
  const projects = state.workspace?.projects || [];
  const archived = state.workspace?.archived_projects || [];

  if (archWrap) {
    if (archived.length > 0) {
      archWrap.classList.remove('hidden');
      if (archLbl) archLbl.textContent = `显示历史分段草稿 (${archived.length})`;
    } else {
      archWrap.classList.add('hidden');
    }
  }

  if (!projects.length && (!state.showArchivedProjects || !archived.length)) {
    sel.innerHTML = '<option value="">暂无整集项目（请先导入素材）</option>';
    if (bindEl) bindEl.textContent = '';
    return;
  }

  const fmtOpt = p => {
    const cnt = p.material_clip_count ? ` (${p.material_clip_count}条)` : '';
    return `<option value="${esc(p.id)}" ${p.id === state.projectId ? 'selected' : ''}>${esc(p.id)} · ${esc(p.title.slice(0, 16))}${cnt}</option>`;
  };

  let html = projects.map(fmtOpt).join('');
  if (state.showArchivedProjects && archived.length) {
    html += `<optgroup label="历史分段与实验草稿">${archived.map(fmtOpt).join('')}</optgroup>`;
  }
  sel.innerHTML = html;

  const cur = [...projects, ...archived].find(p => p.id === state.projectId) || projects[0];
  if (bindEl && cur) {
    bindEl.textContent = cur.material_batch
      ? `绑定素材：${cur.material_batch}（共 ${cur.material_clip_count || 0} 条）`
      : '';
  }
}

async function onSelectProject(pid) {
  if (!pid) return;
  await loadProject(pid);
}

async function loadProject(pid) {
  try {
    state.projectId = pid;
    state.bundle = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}`);
    const acts = state.bundle.story?.acts || [];
    state.sampleChapter = acts[0]?.name || '';
    const batch = state.bundle.project?.material_batch || state.workspace?.batches?.[0]?.name || '';
    if (batch) {
      await loadBatchMaterials(batch);
    }
    const tplBadge = document.getElementById('tplBadge');
    if (tplBadge) tplBadge.textContent = (state.bundle.project.template_id || 'laoma').replace('-vlog', '');
    renderProjectSelector();
    renderAll();
  } catch (err) {
    VCApi.toast(`加载项目失败：${err.message}`, 'error');
  }
}

async function loadBatchMaterials(batchName) {
  state.selectedBatch = batchName;
  state.selectedClipIdx = 0;
  try {
    state.batchData = await VCApi.get(`/api/materials/${encodeURIComponent(batchName)}`);
  } catch (err) {
    state.batchData = null;
  }
}

function renderAll() {
  renderNav();
  renderHeader();
  renderStage();
}

function goStage(id) {
  state.activeStage = id;
  renderAll();
}

function openImportWizard() {
  state.activeStage = 1;
  state.showImportWizard = true;
  renderAll();
}

// ---------------- NAVIGATION & HEADER ----------------

function renderNav() {
  const nav = document.getElementById('verticalNav');
  const p = state.bundle?.project;
  const doneMap = {
    1: Boolean(state.batchData?.count),
    2: Boolean(state.bundle?.story?.synopsis),
    3: Boolean(p?.base_mp4_rel),
    4: Boolean(state.bundle?.captions?.length && p?.final_mp4_rel),
    5: Boolean(p?.final_mp4_rel && state.bundle?.cover?.exported_clean),
  };

  nav.innerHTML = STAGES.map(s => {
    const active = s.id === state.activeStage;
    const done = doneMap[s.id];
    const badgeBg = active ? 'var(--brand)' : (done ? 'var(--ok-soft)' : 'var(--bg-hover)');
    const badgeFg = active ? '#FFFFFF' : (done ? 'var(--ok)' : 'var(--ink-muted)');
    return `
      <button class="nav-item ${active ? 'active' : ''}" onclick="goStage(${s.id})">
        <span class="nav-badge mono" style="background:${badgeBg};color:${badgeFg};">
          ${done && !active ? vcIcon('check', 13) : s.code}
        </span>
        <span style="min-width:0;flex:1;">
          <span style="display:block;font-size:12px;font-weight:600;" class="truncate">${s.name}</span>
          <span style="display:block;font-size:10px;" class="dim truncate">${s.sub}</span>
        </span>
      </button>
    `;
  }).join('');
}

function renderHeader() {
  const s = STAGES.find(x => x.id === state.activeStage) || STAGES[0];
  const p = state.bundle?.project;
  const baseReady = Boolean(p?.base_mp4_rel && p?.base_matches_storyline);
  const step3Primary = baseReady
    ? `<button class="btn btn-primary" onclick="goStage(4)">下一步：字幕与合片 ${vcIcon('arrowRight', 13)}</button>`
    : `<button class="btn btn-primary" onclick="startRenderBase(true)">${vcIcon('play', 13)} 根据剧本生成视频 (预览)</button>`;

  const actionsByStage = {
    1: `
      <button class="btn btn-secondary" onclick="state.showImportWizard=!state.showImportWizard;renderStage()">
        ${state.showImportWizard ? '收起导入面板' : '导入新素材'}
      </button>
      <button class="btn btn-primary" onclick="goStage(2)">下一步：故事与剧本 ${vcIcon('arrowRight', 13)}</button>
    `,
    2: `
      <button class="btn btn-secondary" onclick="saveStoryOutline()">${vcIcon('save', 13)} 保存勾选与梗概</button>
      <button class="btn btn-primary" onclick="saveStoryOutline(true)">保存剧本，去生成视频 ${vcIcon('arrowRight', 13)}</button>
    `,
    3: `
      <button class="btn btn-secondary" onclick="savePackagingConfig()">${vcIcon('save', 13)} 保存包装设置</button>
      ${step3Primary}
    `,
    4: `
      <button class="btn btn-secondary" onclick="saveCaptionsToServer()">${vcIcon('save', 13)} 保存字幕</button>
      <button class="btn btn-primary" onclick="startMuxFinal()">一键合成终版成片</button>
    `,
    5: `
      <button class="btn btn-secondary" onclick="exportJianYing()">${vcIcon('scissors', 13)} 导出剪映草稿</button>
      <button class="btn btn-primary" onclick="startQaEval()">${vcIcon('shieldCheck', 13)} 一键质检</button>
    `,
  };

  document.getElementById('pageHeader').innerHTML = `
    <div class="header-left">
      <span class="tag tag-neutral mono" style="font-size:11px;">${s.code}</span>
      <span style="font-size:14px;font-weight:600;">${s.name}</span>
      <span class="dim">·</span>
      <span class="muted truncate" style="font-size:12px;">${s.sub}</span>
    </div>
    <div class="header-actions">${actionsByStage[state.activeStage] || ''}</div>
  `;
}

function renderStage() {
  const el = document.getElementById('stageContainer');
  if (state.activeStage === 1) el.innerHTML = renderStage1();
  else if (state.activeStage === 2) el.innerHTML = renderStage2();
  else if (state.activeStage === 3) el.innerHTML = renderStage3();
  else if (state.activeStage === 4) el.innerHTML = renderStage4();
  else if (state.activeStage === 5) { el.innerHTML = renderStage5(); setTimeout(renderCoverCanvasPreview, 0); }
}

// ---------------- STEP 01: IMPORT & MATERIALS ----------------

function renderStage1() {
  const srcDirs = state.workspace?.source_dirs || [];
  const batches = state.workspace?.batches || [];
  const bd = state.batchData || { count: 0, total_duration: 0, hdr_count: 0, privacy_count: 0, rotate_count: 0, cover_count: 0, clips: [] };
  const clips = bd.clips || [];
  const filtered = clips.filter(c => {
    if (state.materialFilter === 'all') return true;
    if (state.materialFilter === 'dialogue') return Boolean(c.full_text) || c.has_audio;
    if (state.materialFilter === 'privacy') return c.privacy;
    if (state.materialFilter === 'rotate') return c.rotate_180;
    if (state.materialFilter === 'cover') return c.cover_candidate;
    return true;
  });
  const selClip = clips[state.selectedClipIdx] || filtered[0] || null;
  const impTask = state.importTask;

  return `
    <div class="stack-lg">
      ${state.showImportWizard ? `
        <section class="surface pad-lg stack-md">
          <div class="row-between" style="padding-bottom:10px;border-bottom:1px solid var(--border-soft);">
            <div>
              <div style="font-size:14px;font-weight:600;">导入新素材并自动生成故事大纲</div>
              <div class="muted" style="font-size:12px;">选择源文件夹 -> 填写项目名 -> 自动探测规格、生成三帧联系表并整理故事剧本</div>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="state.showImportWizard=false;renderStage()">收起</button>
          </div>

          <div class="grid-3">
            <div class="stack-sm">
              <label class="field-label">1. 选择原始素材文件夹</label>
              <select class="select" onchange="state.importForm.source_dir=this.value;renderStage()">
                ${srcDirs.map(d => `<option value="${esc(d.rel_path)}" ${state.importForm.source_dir === d.rel_path ? 'selected' : ''}>${esc(d.name)}（${d.clip_count} 条）</option>`).join('')}
                <option value="__custom__" ${state.importForm.source_dir === '__custom__' ? 'selected' : ''}>手动输入文件夹路径...</option>
              </select>
              ${state.importForm.source_dir === '__custom__' ? `
                <input class="input input-white mono" value="${esc(state.importForm.custom_dir)}" placeholder="例如：11月25日vlog素材" oninput="state.importForm.custom_dir=this.value" />
              ` : ''}
            </div>

            <div class="stack-sm">
              <label class="field-label">2. 命名本项目与对标风格</label>
              <input class="input mono" value="${esc(state.importForm.batch_name)}" placeholder="例如：2026-11-25_daily_vlog" oninput="state.importForm.batch_name=this.value;state.importForm.project_name=this.value" />
              <select class="select" onchange="state.importForm.template_id=this.value">
                ${(state.workspace?.templates || []).map(t => `<option value="${esc(t.id)}" ${state.importForm.template_id === t.id ? 'selected' : ''}>风格模板：${esc(t.name)}</option>`).join('')}
              </select>
            </div>

            <div class="stack-sm" style="justify-content:space-between;">
              <div class="stack-sm">
                <label class="field-label">3. 导入选项</label>
                <label class="row-gap" style="cursor:pointer;font-size:12px;">
                  <input type="checkbox" ${state.importForm.hardlink ? 'checked' : ''} onchange="state.importForm.hardlink=this.checked" />
                  <span>硬链接入库（省空间，秒级完成）</span>
                </label>
                <label class="row-gap" style="cursor:pointer;font-size:12px;">
                  <input type="checkbox" ${state.importForm.run_asr ? 'checked' : ''} onchange="state.importForm.run_asr=this.checked" />
                  <span>立即执行全量中文语音识别</span>
                </label>
              </div>
              <button class="btn btn-primary btn-full" onclick="startImportBatch()" ${impTask && impTask.status === 'running' ? 'disabled' : ''}>
                ${vcIcon('rotateCw', 13)} ${impTask && impTask.status === 'running' ? '正在导入建档...' : '开始导入并建档'}
              </button>
            </div>
          </div>

          ${impTask ? `
            <div class="subtle pad-md stack-sm">
              <div class="row-between">
                <span style="font-weight:600;">${esc(impTask.step || '执行中')}</span>
                <span class="mono muted">${impTask.progress || 0}%</span>
              </div>
              <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${impTask.progress || 0}%"></div></div>
              <div class="mono muted" style="font-size:11px;max-height:64px;overflow-y:auto;">${(impTask.logs || []).slice(-3).map(esc).join('<br>')}</div>
            </div>
          ` : ''}
        </section>
      ` : ''}

      <!-- Compact Summary Strip -->
      <div class="surface pad-md row-between">
        <div class="row-gap">
          <span style="font-weight:600;">素材批次：</span>
          <select class="select" style="width:220px;" onchange="onChangeBatch(this.value)">
            ${batches.map(b => `<option value="${esc(b.name)}" ${b.name === state.selectedBatch ? 'selected' : ''}>${esc(b.name)}（${b.clip_count} 条）</option>`).join('')}
          </select>
          <span class="tag tag-neutral mono">总长 ${fmtTime(bd.total_duration)}</span>
          <span class="tag tag-info mono">HDR ${bd.hdr_count}/${bd.count}</span>
          ${bd.privacy_count ? `<span class="tag tag-warn mono">隐私 ${bd.privacy_count}</span>` : ''}
          ${bd.rotate_count ? `<span class="tag tag-neutral mono">倒拍 ${bd.rotate_count}</span>` : ''}
        </div>
        <span class="muted mono" style="font-size:11px;">共 ${bd.count} 条原始素材</span>
      </div>

      <div class="grid-12">
        <div class="col-8 surface pad-md stack-md">
          <div class="row-between">
            <div class="row-gap">
              ${[
                ['all', `全部 (${clips.length})`],
                ['dialogue', '含人声'],
                ['privacy', '隐私标记'],
                ['rotate', '倒拍'],
                ['cover', '封面候选'],
              ].map(([k, lbl]) => `
                <button class="btn btn-sm ${state.materialFilter === k ? 'btn-primary' : 'btn-secondary'}" onclick="state.materialFilter='${k}';renderStage()">${lbl}</button>
              `).join('')}
            </div>
            <span class="muted" style="font-size:11px;">点击素材卡可预览原片并打标</span>
          </div>

          ${filtered.length === 0 ? '<div class="subtle pad-lg muted" style="text-align:center;">当前筛选下暂无素材</div>' : `
            <div class="grid-2 scroll-y">
              ${filtered.map(c => {
                const realIdx = clips.indexOf(c);
                const active = selClip && selClip.filename === c.filename;
                return `
                  <div onclick="state.selectedClipIdx=${realIdx};renderStage()" class="subtle pad-sm stack-sm ${active ? 'card-active' : ''}" style="cursor:pointer;">
                    <div class="thumb-strip">
                      ${[0, 1, 2].map(slot => `
                        <div class="thumb-cell">
                          <img loading="lazy" src="/api/thumb?batch=${encodeURIComponent(state.selectedBatch)}&file=${encodeURIComponent(c.filename)}&slot=${slot}" alt="${esc(c.filename)}" />
                          <span class="thumb-lbl mono">${slot === 0 ? '首' : slot === 1 ? '中' : '尾'}</span>
                        </div>
                      `).join('')}
                    </div>
                    <div class="row-between">
                      <span class="mono" style="font-weight:600;">${esc(c.filename)}</span>
                      <span class="mono muted" style="font-size:11px;">${c.duration}s</span>
                    </div>
                    <div class="muted truncate" style="font-size:11px;">${esc(c.full_text || '（无语音 / 环境空镜）')}</div>
                    <div class="row-gap" style="gap:5px;">
                      ${c.rotate_180 ? `<span class="tag tag-neutral">${vcIcon('rotateCw', 10)} 倒拍</span>` : ''}
                      ${c.privacy ? `<span class="tag tag-warn">${vcIcon('alert', 10)} 隐私</span>` : ''}
                      ${c.cover_candidate ? `<span class="tag tag-ok">${vcIcon('star', 10)} 封面</span>` : ''}
                    </div>
                  </div>
                `;
              }).join('')}
            </div>
          `}
        </div>

        <div class="col-4 surface pad-md stack-md" style="height:fit-content;">
          ${selClip ? `
            <div class="row-between" style="padding-bottom:8px;border-bottom:1px solid var(--border-soft);">
              <span class="mono" style="font-size:14px;font-weight:600;">${esc(selClip.filename)}</span>
              <span class="mono muted" style="font-size:11px;">${selClip.duration}s · ${selClip.is_hdr ? 'HDR' : 'SDR'}</span>
            </div>

            <video class="preview-player" controls preload="metadata" src="/api/media?path=${encodeURIComponent(selClip.rel_path)}" style="max-height:280px;"></video>

            <div class="subtle pad-sm stack-sm">
              <div style="font-weight:600;font-size:12px;">转写内容</div>
              <div style="font-size:12px;line-height:1.6;">${esc(selClip.full_text || '暂无语音转写')}</div>
            </div>

            <div class="subtle pad-sm stack-sm">
              <div style="font-weight:600;font-size:12px;">快捷打标</div>
              <label class="row-between" style="cursor:pointer;">
                <span>画面倒拍（自动翻转 180°）</span>
                <input type="checkbox" ${selClip.rotate_180 ? 'checked' : ''} onchange="toggleClipTag('${esc(selClip.filename)}','rotate_180',this.checked)" />
              </label>
              <label class="row-between" style="cursor:pointer;">
                <span>包含隐私信息（车牌 / 二维码）</span>
                <input type="checkbox" ${selClip.privacy ? 'checked' : ''} onchange="toggleClipTag('${esc(selClip.filename)}','privacy',this.checked)" />
              </label>
              <label class="row-between" style="cursor:pointer;">
                <span>适合做封面图</span>
                <input type="checkbox" ${selClip.cover_candidate ? 'checked' : ''} onchange="toggleClipTag('${esc(selClip.filename)}','cover_candidate',this.checked)" />
              </label>
            </div>
          ` : '<div class="muted pad-lg">请选择左侧素材查看详情</div>'}
        </div>
      </div>
    </div>
  `;
}

async function onChangeBatch(batchName) {
  await loadBatchMaterials(batchName);
  renderStage();
}

async function toggleClipTag(filename, key, val) {
  try {
    await VCApi.post(`/api/materials/${encodeURIComponent(state.selectedBatch)}/tags`, {
      filename,
      tags: { [key]: val },
    });
    await loadBatchMaterials(state.selectedBatch);
    renderStage();
    VCApi.toast('已保存标记', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startImportBatch() {
  const f = state.importForm;
  const srcDir = f.source_dir === '__custom__' ? f.custom_dir.trim() : f.source_dir;
  if (!srcDir || !f.batch_name.trim()) {
    VCApi.toast('请先选择源文件夹并填写名称', 'error');
    return;
  }
  try {
    const res = await VCApi.post('/api/import', {
      source_dir: srcDir,
      batch_name: f.batch_name.trim(),
      project_name: f.project_name.trim() || f.batch_name.trim(),
      template_id: f.template_id,
      hardlink: f.hardlink,
      run_asr: f.run_asr,
    });
    state.importTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.importTask = t; renderStage(); },
      async (t) => {
        state.importTask = null;
        state.showImportWizard = false;
        VCApi.toast(`导入完成：共 ${t.result?.count || 0} 条素材`, 'ok');
        await refreshWorkspace();
        if (t.result?.project_id) {
          await loadProject(t.result.project_id);
        } else {
          renderStage();
        }
      },
      (t) => {
        state.importTask = t;
        VCApi.toast(`导入失败：${t.error}`, 'error');
        renderStage();
      }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- STEP 02: STORY & LEDGER ----------------

function renderStage2() {
  const b = state.bundle;
  if (!b) return '<div class="surface pad-lg muted">请先在顶部选择或创建一个项目。</div>';
  const story = b.story;
  const acts = story.acts || [];
  const storylines = story.storylines || [];
  const activeSlIdx = Number(story.active_storyline_idx || 0);
  const sections = story.sections || [];
  const ledger = story.ledger || [];
  const editingNotes = story.editing_notes || [];

  const tpl = (state.workspace?.templates || []).find(t => t.id === b.project.template_id) || {};
  const totalShots = (b.script?.beats || []).filter(x => !x.disabled).length;
  const asrCnt = Number(story.asr_clip_count || 0);
  const totCnt = Number(story.total_clip_count || 0);
  const lowAsr = totCnt > 0 && asrCnt === 0 && storylines.length === 0;

  const filteredLedger = ledger.filter(r => {
    if (state.ledgerFilter === 'all') return true;
    return r.status === state.ledgerFilter;
  });

  const keepCount = ledger.filter(r => r.keep).length;
  const dropCount = ledger.filter(r => !r.keep).length;

  return `
    <div class="stack-lg">
      ${lowAsr || state.outlineTask ? `
        <div class="surface pad-md row-between" style="border-color:var(--warn);background:var(--warn-soft);">
          <div style="flex:1;min-width:260px;">
            <div style="font-weight:600;color:var(--warn);">
              ${state.outlineTask ? esc(state.outlineTask.step || '正在识别语音并整理故事...') : `当前批次（${totCnt} 条素材）暂无语音转写`}
            </div>
            <div class="muted" style="font-size:12px;">
              ${state.outlineTask
                ? `进度 ${state.outlineTask.progress || 0}% · ${(state.outlineTask.logs || []).slice(-1)[0] || ''}`
                : '可先按拍摄时间线直接生成剧本框架，或点击右侧补跑语音识别后自动整理故事。'}
            </div>
          </div>
          <div class="row-gap">
            <button class="btn btn-secondary btn-sm" onclick="regenerateStoryOutline()">生成故事线</button>
            <button class="btn btn-primary btn-sm" onclick="startAsrAndOutline()" ${state.outlineTask && state.outlineTask.status === 'running' ? 'disabled' : ''}>补跑识别并生成</button>
          </div>
        </div>
      ` : ''}

      ${storylines.length > 0 ? `
        <section class="surface pad-md stack-sm">
          <div class="row-between">
            <div>
              <span style="font-weight:600;">故事线剧本选择（共 ${storylines.length} 个剧本）</span>
              <span class="muted" style="font-size:11px;margin-left:8px;">不同主题已自动拆为独立剧本，可直接切换或拆成单独项目</span>
            </div>
            <div class="row-gap">
              <button class="btn btn-secondary btn-sm" onclick="splitActiveStoryline()">
                ${vcIcon('scissors', 12)} 拆成独立项目
              </button>
              <button class="btn btn-secondary btn-sm" onclick="regenerateStoryOutline()">
                ${vcIcon('rotateCw', 12)} 重新整理
              </button>
            </div>
          </div>
          <div class="row-gap" style="align-items:stretch;">
            ${storylines.map((sl, si) => {
              const isAct = si === activeSlIdx;
              return `
                <button class="storyline-tab ${isAct ? 'active' : ''}" onclick="switchStoryline(${si})">
                  <div class="row-between">
                    <span style="font-weight:600;font-size:12px;color:${isAct ? 'var(--brand)' : 'var(--ink-main)'};">${esc(sl.label)}</span>
                    <span class="tag ${isAct ? 'tag-brand' : 'tag-neutral'} mono">${(sl.ledger || []).length} 条</span>
                  </div>
                  <div class="muted truncate" style="font-size:11px;margin-top:3px;">${esc(sl.meta_line || sl.title)}</div>
                </button>
              `;
            }).join('')}
          </div>
        </section>
      ` : ''}

      <!-- Section 1: Narrative Storyline -->
      <section class="surface pad-lg stack-md">
        <div class="row-between" style="padding-bottom:10px;border-bottom:1px solid var(--border-soft);">
          <div>
            <div style="font-size:14px;font-weight:600;">一、故事梗概（按时间线）</div>
            <div class="muted" style="font-size:12px;">${esc(story.meta_line || `当前共 ${totalShots} 镜`)}</div>
          </div>
          <div class="row-gap">
            ${storylines.length === 0 ? `<button class="btn btn-secondary btn-sm" onclick="regenerateStoryOutline()">${vcIcon('rotateCw', 13)} 重新生成梗概</button>` : ''}
            <button class="btn btn-secondary btn-sm" onclick="state.showRawSynopsis=!state.showRawSynopsis;renderStage()">
              ${state.showRawSynopsis ? '收起文本编辑' : '编辑全文'}
            </button>
            <a class="btn btn-secondary btn-sm" href="/api/projects/${encodeURIComponent(state.projectId)}/story/export" target="_blank">
              ${vcIcon('download', 13)} 导出 .md
            </a>
          </div>
        </div>

        <div class="grid-2">
          <div>
            <label class="field-label">成片标题</label>
            <input class="input" value="${esc(story.title)}" oninput="state.bundle.story.title=this.value" />
          </div>
          <div>
            <label class="field-label">一句话开场钩子</label>
            <input class="input" value="${esc(story.hook)}" placeholder="用于片头吸睛与封面主标题" oninput="state.bundle.story.hook=this.value" />
          </div>
        </div>

        ${sections.length > 0 ? `
          <div class="stack-sm">
            ${sections.map(sec => `
              <div class="subtle pad-md stack-sm">
                <div class="row-between">
                  <span style="font-weight:600;font-size:13px;">${esc(sec.name)}</span>
                  ${sec.range ? `<span class="tag tag-neutral mono">${esc(sec.range)}</span>` : ''}
                </div>
                <div class="stack-sm" style="gap:4px;">
                  ${(sec.bullets || []).map(bl => `<div style="font-size:12px;line-height:1.65;">· ${esc(bl)}</div>`).join('')}
                </div>
              </div>
            `).join('')}
          </div>
        ` : ''}

        ${(state.showRawSynopsis || sections.length === 0) ? `
          <div>
            <label class="field-label">故事梗概全文</label>
            <textarea class="textarea" rows="5" oninput="state.bundle.story.synopsis=this.value">${esc(story.synopsis)}</textarea>
          </div>
        ` : ''}
      </section>

      <!-- Section 2: Footage Ledger -->
      ${ledger.length > 0 ? `
        <section class="surface pad-md stack-md">
          <div class="row-between">
            <div class="row-gap">
              <span style="font-size:14px;font-weight:600;">二、全量素材选片表（${ledger.length} 条）</span>
              <span class="tag tag-ok mono">保留 ${keepCount}</span>
              <span class="tag tag-danger mono">剔除 ${dropCount}</span>
            </div>
            <div class="row-gap">
              ${[
                ['all', `全部 (${ledger.length})`],
                ['keep', `建议保留 (${ledger.filter(r => r.status === 'keep').length})`],
                ['optional', `备选 (${ledger.filter(r => r.status === 'optional').length})`],
                ['drop', `废片剔除 (${ledger.filter(r => r.status === 'drop').length})`],
              ].map(([fk, fl]) => `
                <button class="btn btn-sm ${state.ledgerFilter === fk ? 'btn-primary' : 'btn-secondary'}" onclick="state.ledgerFilter='${fk}';renderStage()">${fl}</button>
              `).join('')}
            </div>
          </div>

          <div class="ledger-table-wrap">
            <table class="ledger-table">
              <thead>
                <tr>
                  <th style="width:42px;">保留</th>
                  <th style="width:44px;">编号</th>
                  <th style="width:118px;">素材 / 时长</th>
                  <th style="width:105px;">类型</th>
                  <th>画面内容</th>
                  <th style="width:25%;">核心台词</th>
                  <th style="width:22%;">剪辑建议</th>
                </tr>
              </thead>
              <tbody>
                ${filteredLedger.map(row => {
                  const realIdx = ledger.indexOf(row);
                  const typeTag = row.status === 'drop' ? 'tag-danger' : (row.status === 'optional' ? 'tag-warn' : 'tag-info');
                  return `
                    <tr class="${row.keep ? '' : 'row-drop'}">
                      <td><input type="checkbox" ${row.keep ? 'checked' : ''} onchange="state.bundle.story.ledger[${realIdx}].keep=this.checked;renderStage()" /></td>
                      <td class="mono muted">${esc(row.no)}</td>
                      <td>
                        <div class="mono" style="font-weight:600;">${esc(row.filename)}</div>
                        <div class="mono muted" style="font-size:11px;">${esc(row.duration_str || (row.duration + 's'))}</div>
                      </td>
                      <td><span class="tag ${typeTag}">${esc(row.clip_type)}</span></td>
                      <td>${esc(row.visual)}</td>
                      <td class="muted">${esc(row.dialogue)}</td>
                      <td>${esc(row.advice)}</td>
                    </tr>
                  `;
                }).join('')}
              </tbody>
            </table>
          </div>
        </section>
      ` : ''}

      <!-- Section 3: Editing Notes + Style & Quick Sample -->
      <div class="grid-12">
        <div class="col-8 surface pad-md stack-sm">
          <div style="font-weight:600;font-size:13px;">三、剪辑与隐私提醒</div>
          ${editingNotes.length > 0 ? editingNotes.map((n, ni) => `
            <div class="subtle pad-sm" style="font-size:12px;line-height:1.6;">
              <span class="mono" style="font-weight:600;color:var(--brand);margin-right:6px;">${ni + 1}.</span>${esc(n)}
            </div>
          `).join('') : '<div class="muted" style="font-size:12px;">按上方选片表勾选需要保留的片段即可进入下一步包装出片。</div>'}
        </div>

        <div class="col-4 surface pad-md stack-md" style="height:fit-content;">
          <div class="stack-sm">
            <div style="font-weight:600;">剪辑节奏风格</div>
            <select class="select" onchange="state.bundle.project.template_id=this.value;renderStage()">
              ${(state.workspace?.templates || []).map(t => `<option value="${esc(t.id)}" ${t.id === b.project.template_id ? 'selected' : ''}>${esc(t.name)}（平均 ${t.body_p50}s/镜）</option>`).join('')}
            </select>
            <div class="row-between muted mono" style="font-size:11px;padding-top:4px;">
              <span>模板参考：${tpl.body_p50 || 2.0}s/镜</span>
              <span>预估成片：${fmtTime(b.project.est_duration)}</span>
            </div>
          </div>

          ${acts.length > 0 ? `
            <div class="divider"></div>
            <div class="stack-sm">
              <div style="font-weight:600;">试剪一段看效果（可选）</div>
              <div class="row-gap">
                <select class="select" style="flex:1;" onchange="state.sampleChapter=this.value">
                  ${acts.map(a => `<option value="${esc(a.name)}" ${a.name === state.sampleChapter ? 'selected' : ''}>${esc(a.name)}</option>`).join('')}
                </select>
                <button class="btn btn-secondary btn-sm" onclick="startSampleChapter(state.sampleChapter)">${vcIcon('play', 12)} 试剪</button>
              </div>
              ${state.sampleTask ? `
                <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${state.sampleTask.progress || 0}%"></div></div>
                <div class="row-between">
                  <span class="muted" style="font-size:11px;">${esc(state.sampleTask.step || '')}</span>
                  ${state.sampleTask.result?.sample_mp4_rel ? `<button class="btn btn-primary btn-sm" onclick="openVideoModal('试剪样片','${esc(state.sampleTask.result.sample_mp4_rel)}')">播放</button>` : ''}
                </div>
              ` : ''}
            </div>
          ` : ''}
        </div>
      </div>
    </div>
  `;
}

async function switchStoryline(idx) {
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/storylines/select`, { index: idx });
    state.ledgerFilter = 'all';
    state.sampleChapter = state.bundle.story?.acts?.[0]?.name || '';
    renderAll();
    VCApi.toast(`已切换至：${state.bundle.story.title}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function splitActiveStoryline() {
  const sl = (state.bundle?.story?.storylines || [])[state.bundle?.story?.active_storyline_idx || 0];
  const defaultName = `${state.projectId}_${sl?.id || 'line'}`;
  const newName = prompt('为拆分出的独立项目输入名称：', defaultName);
  if (!newName || !newName.trim()) return;
  try {
    const newBundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/storylines/split`, {
      index: state.bundle.story.active_storyline_idx || 0,
      new_project_name: newName.trim(),
    });
    await refreshWorkspace();
    state.projectId = newBundle.project.id;
    state.bundle = newBundle;
    renderAll();
    VCApi.toast(`已拆建独立项目：${newBundle.project.id}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function regenerateStoryOutline() {
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/story/generate`, {});
    state.sampleChapter = state.bundle.story?.acts?.[0]?.name || '';
    renderAll();
    VCApi.toast('已重新生成故事梗概与选片表', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startAsrAndOutline() {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/story/asr-generate`, {});
    state.outlineTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.outlineTask = t; renderStage(); },
      async () => {
        state.outlineTask = null;
        VCApi.toast('语音识别并生成剧本完成', 'ok');
        await loadProject(state.projectId);
      },
      (t) => { state.outlineTask = t; renderStage(); VCApi.toast(t.error || '生成失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function saveStoryOutline(goNext = false) {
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
    VCApi.toast('已保存故事与选片设置', 'ok');
    if (goNext) goStage(3); else renderAll();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startSampleChapter(chapterName) {
  if (!chapterName) return;
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/render-sample`, { chapter: chapterName });
    state.sampleTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.sampleTask = t; renderStage(); },
      (t) => {
        state.sampleTask = t;
        renderStage();
        VCApi.toast('试剪完成', 'ok');
        if (t.result?.sample_mp4_rel) openVideoModal(`试剪样片：${chapterName}`, t.result.sample_mp4_rel);
      },
      (t) => { state.sampleTask = t; renderStage(); VCApi.toast(t.error || '试剪失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- STEP 03: GENERATE BASE VIDEO & PACKAGING ----------------

function renderStage3() {
  const b = state.bundle;
  if (!b) return '<div class="surface pad-lg muted">请先选择项目。</div>';
  const vis = b.visual;
  const ov = vis.overlays || {};
  const audio = b.audio;
  const bgms = state.workspace?.bgms || [];
  const profiles = state.workspace?.color_profiles || [];
  const enabledBeats = (b.script?.beats || []).filter(bt => !bt.disabled);
  const firstBeat = enabledBeats[0] || (b.script?.beats || [])[0];
  const bgUrl = firstBeat ? `/api/frame?video=${encodeURIComponent(getBeatSrcRel(firstBeat))}&sec=${firstBeat.in || 0}&rotate_180=${firstBeat.rotate_180 ? 1 : 0}&grid=0` : '';
  const hasBase = Boolean(b.project.base_mp4_rel);
  const baseFresh = Boolean(hasBase && b.project.base_matches_storyline);
  const showPlayer = hasBase && !state.showPackagingMockup;

  const ovDefs = [
    ['intro', '开场透明标题卡（3.6s）'],
    ['checkin', '章节时间地点打卡标'],
    ['speed', '加速空镜倍速胶囊'],
    ['itemTag', '右侧物品 / 菜品标签'],
    ['sticker', '金句上方手写吐槽贴纸'],
    ['progress', '顶部全片进度微线'],
    ['outro', '片尾透明引导浮层（5.0s）'],
  ];

  return `
    <div class="stack-lg">
      <!-- Top Action Banner: Generate Video from Script -->
      <section class="surface pad-md stack-sm" style="border-color:${baseFresh ? 'var(--ok)' : 'var(--brand)'};">
        <div class="row-between">
          <div style="flex:1;min-width:260px;">
            <div class="row-gap">
              <span style="font-size:14px;font-weight:600;">根据当前剧本生成视频</span>
              <span class="tag ${baseFresh ? 'tag-ok' : (hasBase ? 'tag-warn' : 'tag-brand')}">
                ${baseFresh ? '已生成最新视频底片' : (hasBase ? '剧本已切换/调整，建议重新生成' : '待生成视频')}
              </span>
            </div>
            <div class="muted" style="font-size:12px;margin-top:3px;">
              当前剧本：<strong style="color:var(--ink-main);">${esc(b.story.title)}</strong> · 已启用 <span class="mono">${b.project.active_beat_count ?? enabledBeats.length}</span> 个镜头 · 预计成片 <span class="mono">${fmtTime(b.project.est_duration)}</span>
            </div>
          </div>
          <div class="row-gap">
            <button class="btn btn-secondary" onclick="startRenderBase(true)" ${state.renderBaseTask && state.renderBaseTask.status === 'running' ? 'disabled' : ''}>
              ${vcIcon('play', 13)} 快速生成预览视频 (540p)
            </button>
            <button class="btn btn-primary" onclick="startRenderBase(false)" ${state.renderBaseTask && state.renderBaseTask.status === 'running' ? 'disabled' : ''}>
              高清生成底片 (1080p)
            </button>
            ${hasBase ? `<button class="btn btn-secondary" onclick="goStage(4)">去字幕合片 ${vcIcon('arrowRight', 13)}</button>` : ''}
          </div>
        </div>

        ${state.renderBaseTask ? `
          <div class="subtle pad-sm stack-sm">
            <div class="row-between"><span style="font-weight:600;">${esc(state.renderBaseTask.step || '')}</span><span class="mono">${state.renderBaseTask.progress || 0}%</span></div>
            <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${state.renderBaseTask.progress || 0}%"></div></div>
            <div class="mono muted" style="font-size:11px;">${(state.renderBaseTask.logs || []).slice(-2).map(esc).join('<br>')}</div>
          </div>
        ` : ''}
      </section>

      <div class="grid-12">
        <div class="col-7 stack-md">
          <!-- Simple BGM Selector -->
          <div class="surface pad-md stack-sm">
            <div class="row-between">
              <span style="font-weight:600;">1. 背景纯伴奏（自动平滑混音，人声清晰不抢话）</span>
              <span class="tag tag-ok">自动音量包络</span>
            </div>
            <select class="select" onchange="state.bundle.audio.bgm_path=this.value;renderStage()">
              <option value="">-- 不添加背景音乐 --</option>
              ${bgms.map(m => `<option value="${esc(m.rel_path)}" ${(audio.bgm_path === m.rel_path || (audio.bgm_path || '').endsWith('/' + m.name)) ? 'selected' : ''}>${esc(m.name)}（${m.duration}s）</option>`).join('')}
            </select>
            ${audio.bgm_path ? `<audio controls style="width:100%;height:32px;" src="/api/media?path=${encodeURIComponent(audio.bgm_path)}"></audio>` : ''}
          </div>

          <!-- Color Presets -->
          <div class="surface pad-md stack-sm">
            <div class="row-between">
              <span style="font-weight:600;">2. 画面调色风格</span>
              <span class="tag tag-ok">自动 HDR 防过曝还原</span>
            </div>
            <div class="grid-3">
              ${profiles.map(p => {
                const active = vis.color_profile === p.id;
                return `
                  <div onclick="state.bundle.visual.color_profile='${esc(p.id)}';renderStage()" class="subtle pad-sm stack-sm ${active ? 'card-active' : ''}" style="cursor:pointer;">
                    <div class="row-between">
                      <span style="font-weight:600;">${esc(p.name)}</span>
                      ${active ? `<span style="color:var(--brand);">${vcIcon('check', 13)}</span>` : ''}
                    </div>
                    <div class="dim" style="font-size:11px;">${esc(p.desc)}</div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>

          <!-- Overlay Copy & Toggles -->
          <div class="surface pad-md stack-sm">
            <span style="font-weight:600;">3. 片头片尾与画面贴纸包装</span>
            <div class="grid-2">
              <div>
                <label class="field-label">开场透明标题卡文字</label>
                <input class="input" value="${esc(vis.intro_title)}" oninput="state.bundle.visual.intro_title=this.value" />
              </div>
              <div>
                <label class="field-label">片尾引导文案</label>
                <input class="input" value="${esc(vis.outro_text)}" oninput="state.bundle.visual.outro_text=this.value" />
              </div>
            </div>
            <div class="grid-2">
              ${ovDefs.map(([k, lbl]) => `
                <label class="subtle pad-sm row-between" style="cursor:pointer;">
                  <span>${lbl}</span>
                  <input type="checkbox" ${ov[k] ? 'checked' : ''} onchange="state.bundle.visual.overlays['${k}']=this.checked;renderStage()" />
                </label>
              `).join('')}
            </div>
          </div>
        </div>

        <!-- Right: Generated Base Video Player or 9:16 Mockup -->
        <div class="col-5 surface pad-lg stack-md" style="align-items:center;">
          <div class="row-between" style="width:100%;">
            <span style="font-weight:600;">${showPlayer ? '已生成视频底片预览' : '当前剧本包装示意图（9:16）'}</span>
            ${hasBase ? `
              <button class="btn btn-secondary btn-sm" onclick="state.showPackagingMockup=!state.showPackagingMockup;renderStage()">
                ${showPlayer ? '查看包装示意' : '播放生成视频'}
              </button>
            ` : `<span class="tag tag-neutral mono">${esc(vis.color_profile)}</span>`}
          </div>

          ${showPlayer ? `
            <div class="stack-sm" style="width:100%;">
              <video class="preview-player" controls preload="metadata" src="/api/media?path=${encodeURIComponent(b.project.base_mp4_rel)}&t=${Date.now()}"></video>
              <div class="mono muted" style="font-size:11px;">底片文件：${esc(b.project.base_mp4_rel)}</div>
            </div>
          ` : `
            <div class="canvas-916" style="width:270px;height:480px;cursor:default;">
              ${bgUrl ? `<img class="bg-frame" src="${bgUrl}" alt="底片预览" />` : ''}
              <div style="position:absolute;inset:0;background:linear-gradient(180deg, rgba(0,0,0,0.20) 0%, rgba(0,0,0,0.05) 50%, rgba(0,0,0,0.32) 100%);"></div>
              ${ov.progress ? '<div style="position:absolute;top:0;left:0;right:0;height:5px;background:rgba(255,255,255,0.25);"><div style="width:65%;height:100%;background:#FCD34D;"></div></div>' : ''}
              ${ov.checkin ? '<div style="position:absolute;top:16px;left:12px;padding:4px 9px;border-radius:6px;background:rgba(0,0,0,0.52);color:#fff;font-size:10px;border:1px solid rgba(255,255,255,0.18);">打卡时间地点标</div>' : ''}
              ${ov.speed ? '<div style="position:absolute;top:16px;right:12px;padding:2px 8px;border-radius:999px;background:#FBBF24;color:#1A140F;font-weight:700;font-size:10px;">2.0x</div>' : ''}
              ${ov.sticker ? '<div style="position:absolute;left:50%;transform:translateX(-50%) rotate(-2deg);top:62px;padding:4px 10px;border-radius:8px;background:#FEF08A;border:2px solid #3B2314;color:#1F1915;font-weight:700;font-size:11px;white-space:nowrap;">高光吐槽贴纸位置</div>' : ''}
              ${ov.intro ? `<div style="position:absolute;top:120px;left:14px;right:14px;text-align:center;color:#fff;font-weight:700;font-size:13px;text-shadow:0 2px 8px rgba(0,0,0,0.7);">${esc(vis.intro_title)}</div>` : ''}
              ${ov.itemTag ? '<div style="position:absolute;right:12px;top:48%;padding:5px 9px;border-radius:6px;background:rgba(0,0,0,0.55);border-left:3px solid #FBBF24;color:#fff;font-size:10px;">物品 / 标签</div>' : ''}
              <div style="position:absolute;left:12px;right:12px;bottom:106px;text-align:center;">
                <span class="s4-sub-text" style="font-size:14px;font-weight:700;">口播字幕显示区</span>
              </div>
              <div style="position:absolute;left:0;right:0;bottom:0;height:90px;border-top:1px dashed rgba(255,255,255,0.28);background:rgba(0,0,0,0.25);display:flex;align-items:flex-end;padding:8px;font-size:10px;color:rgba(255,255,255,0.7);">
                抖音底部点赞文案安全区
              </div>
            </div>
          `}
        </div>
      </div>
    </div>
  `;
}

async function savePackagingConfig() {
  try {
    await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/audio`, {
      bgm_path: state.bundle.audio.bgm_path || '',
      gain_db: state.bundle.audio.gain_db ?? -9.5,
      speech_gain_db: state.bundle.audio.speech_gain_db ?? -23.0,
    });
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/visual`, state.bundle.visual);
    VCApi.toast('配乐与画面包装已保存', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startRenderBase(preview = false) {
  try {
    await savePackagingConfig();
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/render-base`, { preview });
    state.renderBaseTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.renderBaseTask = t; renderStage(); },
      async () => {
        state.renderBaseTask = null;
        VCApi.toast('底片渲染完成', 'ok');
        await loadProject(state.projectId);
      },
      (t) => { state.renderBaseTask = t; renderStage(); VCApi.toast(t.error || '底片渲染失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- STEP 04: CAPTIONS & FINAL MUX ----------------

function renderStage4() {
  const b = state.bundle;
  if (!b) return '<div class="surface pad-lg muted">请先选择项目。</div>';
  const caps = b.captions || [];
  const corrs = b.corrections || [];
  const overCount = caps.filter(c => (c.text || '').length > 12).length;

  return `
    <div class="stack-lg">
      ${!b.project.base_mp4_rel ? `
        <div class="surface pad-md row-between" style="border-color:var(--warn);background:var(--warn-soft);">
          <div>
            <div style="font-weight:600;color:var(--warn);">尚未根据当前剧本生成底片视频</div>
            <div class="muted" style="font-size:12px;">请先返回「03 生成视频与包装」点击生成底片视频，再进行字幕合片。</div>
          </div>
          <button class="btn btn-primary btn-sm" onclick="goStage(3)">返回 03 生成视频</button>
        </div>
      ` : ''}
      <div class="grid-12">
      <div class="col-8 surface pad-md stack-md">
        <div class="row-between">
          <div class="row-gap">
            <span style="font-weight:600;">口播字幕校对（共 ${caps.length} 条）</span>
            <span class="tag ${overCount > 0 ? 'tag-danger' : 'tag-ok'}">
              ${overCount > 0 ? `${overCount} 条超过 12 字` : '字数全部合格'}
            </span>
          </div>
          <div class="row-gap">
            <button class="btn btn-primary btn-sm" onclick="startFunAsrTranscribe()">FunASR 自动识别</button>
            <button class="btn btn-secondary btn-sm" onclick="splitOverLengthCaptions()">一键智能断行</button>
            <button class="btn btn-secondary btn-sm" onclick="addCaptionRow()">+ 加一行</button>
          </div>
        </div>

        ${state.asrTask ? `
          <div class="subtle pad-sm stack-sm">
            <div class="row-between"><span>${esc(state.asrTask.step || '')}</span><span class="mono">${state.asrTask.progress || 0}%</span></div>
            <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${state.asrTask.progress || 0}%"></div></div>
          </div>
        ` : ''}

        <div class="stack-sm scroll-y">
          ${caps.length === 0 ? '<div class="subtle pad-lg muted" style="text-align:center;">暂无字幕，点击上方「FunASR 自动识别」即可按口播时间轴精准生成。</div>' : ''}
          ${caps.map((c, idx) => {
            const len = (c.text || '').length;
            const over = len > 12;
            return `
              <div class="subtle pad-sm stack-sm" style="${over ? 'border-color:var(--danger);' : ''}">
                <div class="row-between mono muted" style="font-size:11px;">
                  <div class="row-gap">
                    <span>#${idx + 1}</span>
                    <input class="input input-white mono" style="width:70px;padding:2px 6px;" type="number" step="0.05" value="${c.start}" onchange="state.bundle.captions[${idx}].start=parseFloat(this.value)||0" />
                    <span>-></span>
                    <input class="input input-white mono" style="width:70px;padding:2px 6px;" type="number" step="0.05" value="${c.end}" onchange="state.bundle.captions[${idx}].end=parseFloat(this.value)||0" />
                  </div>
                  <div class="row-gap">
                    <span style="color:${over ? 'var(--danger)' : 'var(--ok)'};font-weight:600;">${len} / 12 字</span>
                    <button class="btn btn-danger-ghost btn-sm" onclick="state.bundle.captions.splice(${idx},1);renderStage()">删除</button>
                  </div>
                </div>
                <div class="row-gap">
                  <input class="input input-white" style="flex:1;min-width:200px;font-weight:500;" value="${esc(c.text)}" oninput="onEditCaption(${idx},this.value)" />
                  <input class="input input-white" style="width:180px;" value="${esc(c.sticker || '')}" placeholder="金句吐槽贴纸（可选）" oninput="state.bundle.captions[${idx}].sticker=this.value" />
                </div>
              </div>
            `;
          }).join('')}
        </div>

        <div>
          <button class="btn btn-secondary btn-sm" onclick="state.showCorrections=!state.showCorrections;renderStage()">
            ${state.showCorrections ? '收起专名批量纠偏' : '展开专名批量纠偏词表'}
          </button>
          ${state.showCorrections ? `
            <div class="subtle pad-md stack-sm" style="margin-top:8px;">
              <div class="row-between">
                <span style="font-weight:600;">常用错字批量替换</span>
                <button class="btn btn-secondary btn-sm" onclick="applyCorrectionsBatch()">一键批量替换</button>
              </div>
              <div class="row-gap">
                ${corrs.map((p, pi) => `
                  <span class="tag tag-neutral mono">
                    ${esc(p[0])} -> ${esc(p[1])}
                    <span style="cursor:pointer;margin-left:4px;color:var(--danger);" onclick="state.bundle.corrections.splice(${pi},1);renderStage()">x</span>
                  </span>
                `).join('')}
              </div>
              <div class="row-gap">
                <input class="input input-white mono" style="width:140px;" value="${esc(state.newCorrSrc)}" placeholder="错别字" oninput="state.newCorrSrc=this.value" />
                <input class="input input-white mono" style="width:140px;" value="${esc(state.newCorrDst)}" placeholder="正确词" oninput="state.newCorrDst=this.value" />
                <button class="btn btn-secondary btn-sm" onclick="addCorrectionRule()">+ 添加</button>
              </div>
            </div>
          ` : ''}
        </div>
      </div>

      <div class="col-4 stack-md">
        <div class="surface pad-md stack-sm">
          <div style="font-weight:600;">自动字幕与音效配置</div>
          <div class="subtle pad-sm stack-sm" style="font-size:12px;">
            <div>· 字体：综艺圆体 + 暖棕描边（自动避让抖音底部遮挡区）</div>
            <div>· 音效：已内置转场、打卡、吐槽贴纸轻音量分层音效</div>
          </div>
          ${b.project.final_mp4_rel ? `
            <button class="btn btn-secondary btn-full" onclick="openVideoModal('当前成片预览','${esc(b.project.final_mp4_rel)}')">
              ${vcIcon('play', 13)} 预览已合成成片
            </button>
          ` : ''}
        </div>

        ${state.muxTask ? `
          <div class="surface pad-md stack-sm">
            <div class="row-between"><span style="font-weight:600;">${esc(state.muxTask.step || '')}</span><span class="mono">${state.muxTask.progress || 0}%</span></div>
            <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${state.muxTask.progress || 0}%"></div></div>
          </div>
        ` : ''}
      </div>
    </div>
    </div>
  `;
}

function onEditCaption(idx, val) {
  state.bundle.captions[idx].text = val;
  renderStage();
}

function addCaptionRow() {
  const caps = state.bundle.captions;
  const lastEnd = caps.length ? Number(caps[caps.length - 1].end) : 0;
  caps.push({ start: Number((lastEnd + 0.2).toFixed(2)), end: Number((lastEnd + 1.8).toFixed(2)), text: '新字幕文本', sticker: '' });
  renderStage();
}

function splitOverLengthCaptions() {
  const out = [];
  for (const c of state.bundle.captions) {
    const txt = (c.text || '').trim();
    if (txt.length <= 12) {
      out.push(c);
      continue;
    }
    const mid = Math.ceil(txt.length / 2);
    const tMid = Number((c.start + (c.end - c.start) * (mid / txt.length)).toFixed(2));
    out.push({ start: c.start, end: tMid, text: txt.slice(0, mid), sticker: c.sticker || '' });
    out.push({ start: tMid, end: c.end, text: txt.slice(mid), sticker: '' });
  }
  state.bundle.captions = out;
  renderStage();
  VCApi.toast('已对超长字幕执行断行拆分', 'ok');
}

function addCorrectionRule() {
  if (!state.newCorrSrc.trim() || !state.newCorrDst.trim()) return;
  state.bundle.corrections.push([state.newCorrSrc.trim(), state.newCorrDst.trim()]);
  state.newCorrSrc = '';
  state.newCorrDst = '';
  renderStage();
}

function applyCorrectionsBatch() {
  const corrs = state.bundle.corrections || [];
  let changed = 0;
  state.bundle.captions.forEach(c => {
    let t = c.text || '';
    corrs.forEach(([src, dst]) => {
      if (src && t.includes(src)) {
        t = t.split(src).join(dst);
        changed += 1;
      }
    });
    c.text = t;
  });
  renderStage();
  VCApi.toast(`已替换 ${changed} 处`, 'ok');
}

async function saveCaptionsToServer() {
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/captions`, {
      captions: state.bundle.captions,
      corrections: state.bundle.corrections,
      sfx: state.bundle.sfx,
    });
    VCApi.toast('字幕已保存', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startFunAsrTranscribe() {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/captions/transcribe`, {});
    state.asrTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.asrTask = t; renderStage(); },
      async (t) => {
        state.asrTask = null;
        VCApi.toast(`字幕识别完成（${t.result?.count || 0} 条）`, 'ok');
        await loadProject(state.projectId);
      },
      (t) => { state.asrTask = t; renderStage(); VCApi.toast(t.error || '识别失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startMuxFinal() {
  try {
    await saveCaptionsToServer();
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/mux`, {});
    state.muxTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.muxTask = t; renderStage(); },
      async () => {
        state.muxTask = null;
        VCApi.toast('终版成片已合成', 'ok');
        await loadProject(state.projectId);
        goStage(5);
      },
      (t) => { state.muxTask = t; renderStage(); VCApi.toast(t.error || '合片失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- STEP 05: COVER & DELIVERY ----------------

function renderStage5() {
  const b = state.bundle;
  if (!b) return '<div class="surface pad-lg muted">请先选择项目。</div>';
  const cover = b.cover;
  const qa = b.qa;
  const checks = qa.checks || {};
  const metrics = qa.metrics || {};
  const beats = b.script?.beats || [];
  const doneCount = Object.values(checks).filter(Boolean).length;
  const totalCount = Object.keys(checks).length;

  return `
    <div class="stack-lg">
      ${!b.project.base_mp4_rel ? `
        <div class="surface pad-md row-between" style="border-color:var(--warn);background:var(--warn-soft);">
          <div>
            <div style="font-weight:600;color:var(--warn);">尚未根据当前剧本生成底片视频</div>
            <div class="muted" style="font-size:12px;">请先返回「03 生成视频与包装」点击生成底片视频，再进行字幕合片。</div>
          </div>
          <button class="btn btn-primary btn-sm" onclick="goStage(3)">返回 03 生成视频</button>
        </div>
      ` : ''}
      <div class="grid-12">
      <!-- Left: Vertical Cover -->
      <div class="col-6 surface pad-md stack-md">
        <div class="row-between">
          <span style="font-weight:600;">竖版封面制作（1080×1440）</span>
          <div class="row-gap">
            <label class="row-gap muted" style="cursor:pointer;font-size:11px;">
              <input type="checkbox" ${cover.split_mode ? 'checked' : ''} onchange="state.bundle.cover.split_mode=this.checked;renderCoverCanvasPreview()" />
              上下双图拼接
            </label>
            <label class="row-gap muted" style="cursor:pointer;font-size:11px;">
              <input type="checkbox" ${cover.safezone ? 'checked' : ''} onchange="state.bundle.cover.safezone=this.checked;renderCoverCanvasPreview()" />
              安全区线
            </label>
            <button class="btn btn-secondary btn-sm" onclick="state.coverFeedMode=!state.coverFeedMode;renderStage()">
              ${vcIcon('smartphone', 12)} ${state.coverFeedMode ? '返回编辑' : '主页小图预览'}
            </button>
          </div>
        </div>

        <div class="grid-2">
          <div>
            <label class="field-label">封面主标题</label>
            <input class="input" value="${esc(cover.headline)}" oninput="state.bundle.cover.headline=this.value;renderCoverCanvasPreview()" />
          </div>
          <div>
            <label class="field-label">顶部小标</label>
            <input class="input mono" value="${esc(cover.kicker)}" oninput="state.bundle.cover.kicker=this.value;renderCoverCanvasPreview()" />
          </div>
        </div>

        <div class="grid-2">
          <div>
            <label class="field-label">选择主画面镜头</label>
            <select class="select" onchange="loadCoverFrame('top', this.value)">
              <option value="">-- 默认渐变背景或选镜头 --</option>
              ${beats.map((bt, bi) => `<option value="${bi}" ${cover.top_frame === String(bi) ? 'selected' : ''}>#${bi + 1} ${esc(bt.src)} ${esc(bt.note || '')}</option>`).join('')}
            </select>
          </div>
          <div>
            <label class="field-label">第二对比镜头（双图模式）</label>
            <select class="select" onchange="loadCoverFrame('bottom', this.value)">
              <option value="">-- 选择第二画面 --</option>
              ${beats.map((bt, bi) => `<option value="${bi}" ${cover.bottom_frame === String(bi) ? 'selected' : ''}>#${bi + 1} ${esc(bt.src)} ${esc(bt.note || '')}</option>`).join('')}
            </select>
          </div>
        </div>

        ${!state.coverFeedMode ? `
          <div style="display:flex;justify-content:center;padding:4px 0;">
            <canvas id="coverPreviewCanvas" width="270" height="360" style="border-radius:10px;border:1px solid var(--border-strong);box-shadow:0 8px 24px rgba(31,25,21,0.12);"></canvas>
          </div>
        ` : `
          <div class="subtle pad-md stack-sm">
            <div class="muted" style="font-size:11px;text-align:center;">3 列主页小图展示效果</div>
            <div class="grid-3">
              <div style="aspect-ratio:3/4;border-radius:8px;overflow:hidden;border:2px solid var(--brand);display:flex;align-items:center;justify-content:center;background:#2C2621;padding:6px;text-align:center;">
                <span style="color:#fff;font-size:10px;font-weight:700;line-height:1.3;">${esc(cover.headline)}</span>
              </div>
              <div class="surface muted" style="aspect-ratio:3/4;display:flex;align-items:center;justify-content:center;font-size:11px;">往期作品</div>
              <div class="surface muted" style="aspect-ratio:3/4;display:flex;align-items:center;justify-content:center;font-size:11px;">往期作品</div>
            </div>
          </div>
        `}

        <div class="row-between">
          <span class="muted mono" style="font-size:11px;">${cover.exported_clean ? `已保存：${esc(cover.exported_clean)}` : '1:1 转发安全区保护'}</span>
          <button class="btn btn-primary" onclick="exportCoverFiles()">${vcIcon('download', 13)} 导出高清封面</button>
        </div>
      </div>

      <!-- Right: Final Player & QA -->
      <div class="col-6 stack-md">
        <div class="surface pad-md row-between">
          <div>
            <div style="font-weight:600;">成片质检与保真度评分</div>
            <div class="muted mono" style="font-size:11px;">响度 ${metrics.lufs ?? '-'} LUFS · 字幕最长 ${metrics.max_caption_chars ?? '-'} 字</div>
          </div>
          <div style="text-align:right;">
            <div class="mono" style="font-size:24px;font-weight:700;color:var(--ok);">${metrics.fidelity_score ?? '--'}<span class="muted" style="font-size:12px;font-weight:400;">/100</span></div>
            <div class="mono" style="font-size:10px;color:var(--ok);">${esc(metrics.fidelity_status || '点击右上角一键质检')}</div>
          </div>
        </div>

        ${state.qaTask ? `
          <div class="surface pad-md stack-sm">
            <div class="row-between"><span>${esc(state.qaTask.step || '')}</span><span class="mono">${state.qaTask.progress || 0}%</span></div>
            <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${state.qaTask.progress || 0}%"></div></div>
          </div>
        ` : ''}

        ${b.project.final_mp4_rel ? `
          <div class="surface pad-md stack-sm">
            <div class="row-between">
              <span style="font-weight:600;">终版成片播放</span>
              <span class="mono muted" style="font-size:11px;">${esc(b.project.final_mp4_rel)}</span>
            </div>
            <video class="preview-player" controls preload="metadata" src="/api/media?path=${encodeURIComponent(b.project.final_mp4_rel)}" style="max-height:260px;"></video>
          </div>
        ` : ''}

        <div class="surface pad-md stack-sm">
          <div class="row-between">
            <span style="font-weight:600;">交付抽检清单（${doneCount} / ${totalCount}）</span>
            <span class="tag ${doneCount === totalCount ? 'tag-ok' : 'tag-brand'}">${doneCount === totalCount ? '可发布' : '待确认'}</span>
          </div>

          ${qa.qa_contact_rel ? `
            <a href="/api/media?path=${encodeURIComponent(qa.qa_contact_rel)}" target="_blank" class="subtle pad-sm row-between">
              <span>查看成片 12 点质检联系表</span>
              <span class="mono">${esc(qa.qa_contact_rel)}</span>
            </a>
          ` : ''}

          ${[
            ['v_contact', '画面抽帧正常（无黑帧、字幕贴纸不挡脸）'],
            ['v_mosaic', '隐私遮挡到位，倒拍镜头方向正确'],
            ['v_rotate', '色彩通透自然，无过曝泛白'],
            ['a_intro', '片头与音乐衔接自然'],
            ['a_dialogue', '口播清晰，背景音乐音量适中'],
            ['a_outro', '片尾音频平滑淡出收口'],
          ].map(([k, lbl], idx) => {
            const slice = idx >= 3 ? (qa.audio_slices || [])[idx - 3] : null;
            return `
              <div class="subtle pad-sm row-between">
                <label class="row-gap" style="cursor:pointer;">
                  <input type="checkbox" ${checks[k] ? 'checked' : ''} onchange="toggleQaCheck('${k}', this.checked)" />
                  <span>${lbl}</span>
                </label>
                ${slice ? `<audio controls style="height:26px;width:160px;" src="/api/media?path=${encodeURIComponent(slice.rel_path)}"></audio>` : ''}
              </div>
            `;
          }).join('')}
        </div>
      </div>
    </div>
  `;
}

function loadCoverFrame(slot, beatIdxStr) {
  if (beatIdxStr === '') {
    state.coverImages[slot] = null;
    state.bundle.cover[`${slot}_frame`] = null;
    renderCoverCanvasPreview();
    return;
  }
  const bi = parseInt(beatIdxStr, 10);
  const beat = state.bundle.script.beats[bi];
  if (!beat) return;
  state.bundle.cover[`${slot}_frame`] = String(bi);
  const rel = getBeatSrcRel(beat);
  const sec = ((Number(beat.in) + Number(beat.out)) / 2).toFixed(2);
  const img = new Image();
  img.onload = () => {
    state.coverImages[slot] = img;
    renderCoverCanvasPreview();
  };
  img.src = `/api/frame?video=${encodeURIComponent(rel)}&sec=${sec}&rotate_180=${beat.rotate_180 ? 1 : 0}&grid=0`;
}

function drawCoverToCanvas(canvas, showSafeZone) {
  const W = canvas.width;
  const H = canvas.height;
  const scale = W / 1080;
  const ctx = canvas.getContext('2d');
  const cover = state.bundle.cover;

  const drawCropped = (img, dx, dy, dw, dh) => {
    if (!img) return false;
    const ir = img.width / img.height;
    const dr = dw / dh;
    let sx = 0, sy = 0, sw = img.width, sh = img.height;
    if (ir > dr) {
      sw = img.height * dr;
      sx = (img.width - sw) / 2;
    } else {
      sh = img.width / dr;
      sy = (img.height - sh) / 2;
    }
    ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
    return true;
  };

  ctx.clearRect(0, 0, W, H);
  if (cover.split_mode) {
    if (!drawCropped(state.coverImages.top, 0, 0, W, H / 2)) {
      const g1 = ctx.createLinearGradient(0, 0, 0, H / 2);
      g1.addColorStop(0, '#332E2A'); g1.addColorStop(1, '#4A433D');
      ctx.fillStyle = g1; ctx.fillRect(0, 0, W, H / 2);
    }
    if (!drawCropped(state.coverImages.bottom || state.coverImages.top, 0, H / 2, W, H / 2)) {
      const g2 = ctx.createLinearGradient(0, H / 2, 0, H);
      g2.addColorStop(0, '#7C2D12'); g2.addColorStop(1, '#431407');
      ctx.fillStyle = g2; ctx.fillRect(0, H / 2, W, H / 2);
    }
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, H / 2 - 2 * scale, W, 4 * scale);
  } else {
    if (!drawCropped(state.coverImages.top, 0, 0, W, H)) {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, '#2F2924'); g.addColorStop(1, '#6B3418');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    }
  }

  const vig = ctx.createLinearGradient(0, 0, 0, H);
  vig.addColorStop(0, 'rgba(0,0,0,0.15)');
  vig.addColorStop(0.5, 'rgba(0,0,0,0.28)');
  vig.addColorStop(1, 'rgba(0,0,0,0.35)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  const cardX = 96 * scale;
  const cardW = 888 * scale;
  const cardY = 470 * scale;
  const cardH = 380 * scale;
  ctx.fillStyle = 'rgba(20, 16, 13, 0.72)';
  ctx.beginPath();
  ctx.roundRect(cardX, cardY, cardW, cardH, 32 * scale);
  ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.22)';
  ctx.lineWidth = Math.max(1, 3 * scale);
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.fillStyle = '#FCD34D';
  ctx.font = `700 ${Math.round(34 * scale)}px "SF Mono", Menlo, sans-serif`;
  ctx.fillText((cover.kicker || 'DAILY VLOG').toUpperCase(), W / 2, cardY + 86 * scale);

  ctx.fillStyle = '#FFFFFF';
  ctx.font = `800 ${Math.round(64 * scale)}px "PingFang SC", sans-serif`;
  const text = cover.headline || '';
  const maxLineW = cardW - 72 * scale;
  const lines = [];
  let line = '';
  for (const ch of text) {
    const test = line + ch;
    if (ctx.measureText(test).width > maxLineW && line) {
      lines.push(line);
      line = ch;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  const startY = cardY + 178 * scale;
  lines.slice(0, 3).forEach((ln, li) => {
    ctx.fillText(ln, W / 2, startY + li * 82 * scale);
  });

  if (showSafeZone) {
    ctx.fillStyle = 'rgba(220, 38, 38, 0.25)';
    ctx.fillRect(0, 0, W, 130 * scale);
    ctx.fillRect(0, 1270 * scale, W, 170 * scale);
    ctx.strokeStyle = '#10B981';
    ctx.lineWidth = Math.max(1.5, 4 * scale);
    ctx.strokeRect(76 * scale, 180 * scale, 928 * scale, 1080 * scale);
    ctx.fillStyle = '#10B981';
    ctx.font = `700 ${Math.round(28 * scale)}px monospace`;
    ctx.textAlign = 'left';
    ctx.fillText('1:1 SAFE ZONE (76-1004, 180-1260)', 84 * scale, 170 * scale);
  }
}

function renderCoverCanvasPreview() {
  const c = document.getElementById('coverPreviewCanvas');
  if (!c || !state.bundle) return;
  drawCoverToCanvas(c, Boolean(state.bundle.cover.safezone));
}

async function exportCoverFiles() {
  const cleanCanvas = document.createElement('canvas');
  cleanCanvas.width = 1080;
  cleanCanvas.height = 1440;
  drawCoverToCanvas(cleanCanvas, false);

  const safeCanvas = document.createElement('canvas');
  safeCanvas.width = 1080;
  safeCanvas.height = 1440;
  drawCoverToCanvas(safeCanvas, true);

  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/cover`, {
      clean_png_b64: cleanCanvas.toDataURL('image/png'),
      safezone_png_b64: safeCanvas.toDataURL('image/png'),
      meta: state.bundle.cover,
    });
    renderAll();
    VCApi.toast('已导出 1080×1440 封面与安全区核验图', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function toggleQaCheck(key, val) {
  state.bundle.qa.checks[key] = val;
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/qa/checks`, {
      checks: state.bundle.qa.checks,
    });
    renderStage();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function startQaEval() {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/qa`, {});
    state.qaTask = res.task;
    renderStage();
    VCApi.pollTask(
      res.task.id,
      (t) => { state.qaTask = t; renderStage(); },
      async () => {
        state.qaTask = null;
        VCApi.toast('成片质检完成', 'ok');
        await loadProject(state.projectId);
      },
      (t) => { state.qaTask = t; renderStage(); VCApi.toast(t.error || '质检失败', 'error'); }
    );
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function exportJianYing() {
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/export-jianying`, {});
    VCApi.toast(`剪映草稿已导出：${res.draft_dir}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

// ---------------- DRAWERS & MODAL ----------------

async function toggleDrawer(kind) {
  state.activeDrawer = kind;
  document.getElementById('drawerBackdrop').classList.remove('hidden');
  document.getElementById('sideDrawer').classList.remove('hidden');
  const title = document.getElementById('drawerTitle');
  const body = document.getElementById('drawerBody');

  if (kind === 'templates') {
    title.textContent = '风格模板库';
    const tpls = state.workspace?.templates || [];
    const curTpl = state.bundle?.project?.template_id || '';
    body.innerHTML = tpls.map(t => `
      <div class="subtle pad-md stack-sm">
        <div class="row-between">
          <span style="font-weight:600;">${esc(t.name)}</span>
          ${t.id === curTpl ? '<span class="tag tag-brand">当前使用</span>' : `<span class="mono dim" style="font-size:11px;">v${esc(t.version || 1)}</span>`}
        </div>
        <div class="muted" style="font-size:12px;">${esc(t.description || '')}</div>
        <div class="grid-3 mono" style="font-size:11px;">
          <div class="surface pad-sm">Hook P50<br><strong>${t.hook_p50}s</strong></div>
          <div class="surface pad-sm">Body P50<br><strong>${t.body_p50}s</strong></div>
          <div class="surface pad-sm">响度基准<br><strong>${t.lufs} LUFS</strong></div>
        </div>
      </div>
    `).join('');
  } else {
    title.textContent = '后台任务日志';
    try {
      state.tasksList = await VCApi.get('/api/tasks');
    } catch (e) {
      state.tasksList = [];
    }
    if (!state.tasksList.length) {
      body.innerHTML = '<div class="subtle pad-lg muted" style="text-align:center;">暂无任务记录</div>';
      return;
    }
    body.innerHTML = state.tasksList.map(t => `
      <div class="subtle pad-md stack-sm">
        <div class="row-between">
          <span style="font-weight:600;">${esc(t.name)}</span>
          <span class="tag ${t.status === 'done' ? 'tag-ok' : (t.status === 'error' ? 'tag-danger' : 'tag-brand')}">${esc(t.status)}</span>
        </div>
        <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${t.progress || 0}%"></div></div>
        <div class="mono muted" style="font-size:11px;max-height:110px;overflow-y:auto;">${(t.logs || []).join('<br>')}</div>
      </div>
    `).join('');
  }
}

function closeDrawer() {
  state.activeDrawer = null;
  document.getElementById('drawerBackdrop').classList.add('hidden');
  document.getElementById('sideDrawer').classList.add('hidden');
}

function openVideoModal(title, relPath) {
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('modalBody').innerHTML = `
    <video class="preview-player" controls autoplay src="/api/media?path=${encodeURIComponent(relPath)}"></video>
    <div class="mono muted" style="font-size:11px;">文件：${esc(relPath)}</div>
  `;
  document.getElementById('modalBackdrop').classList.remove('hidden');
  document.getElementById('previewModal').classList.remove('hidden');
}

function closeModal() {
  document.getElementById('modalBackdrop').classList.add('hidden');
  document.getElementById('previewModal').classList.add('hidden');
  document.getElementById('modalBody').innerHTML = '';
}

window.addEventListener('DOMContentLoaded', initApp);
