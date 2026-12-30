// 全局视图：跨批次万能素材检索库（全文搜台词 + B-Roll/表情包收藏 + 一键引用到当前项目 · 零外链 · 零 Emoji）

async function openVaultView(forceRefresh = false) {
  state.viewMode = 'vault';
  renderAll();
  if (!state.vaultData || forceRefresh) {
    await fetchVaultResults();
  }
}

async function fetchVaultResults() {
  const q = encodeURIComponent(state.vaultQuery || '');
  const cat = encodeURIComponent(state.vaultCat || 'all');
  const batch = encodeURIComponent(state.vaultBatch || 'all');
  const tag = encodeURIComponent(state.vaultTag || '');
  try {
    state.vaultData = await VCApi.get(`/api/vault?q=${q}&cat=${cat}&batch=${batch}&tag=${tag}`);
    if (state.viewMode === 'vault') renderAll();
  } catch (err) {
    VCApi.toast(`检索素材库失败：${err.message}`, 'error');
  }
}

let __vaultSearchTimer = null;
function onVaultSearchInput(val) {
  state.vaultQuery = val || '';
  clearTimeout(__vaultSearchTimer);
  __vaultSearchTimer = setTimeout(fetchVaultResults, 260);
}

function setVaultFilter(key, val) {
  state[key] = val;
  fetchVaultResults();
}

async function toggleVaultFavorite(relPath, nextFav) {
  try {
    await VCApi.post('/api/vault/item', { rel_path: relPath, favorite: Boolean(nextFav) });
    VCApi.toast(nextFav ? '已收藏到万能素材库' : '已移出收藏夹', 'ok');
    await fetchVaultResults();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

function openVaultTagModal(relPath) {
  const it = (state.vaultData?.items || []).find(x => x.rel_path === relPath);
  if (!it) return;
  const presets = state.vaultData?.preset_tags || [];
  const curTags = new Set(it.tags || []);
  openModal(`标注万能素材 · ${it.filename}`, `
    <div class="stack-md">
      <div class="muted mono" style="font-size:11.5px;">${esc(it.rel_path)}</div>
      <div class="stack-sm">
        <label class="label">快捷标签（点击多选）</label>
        <div class="scene-chips" id="vaultPresetTagChips">
          ${presets.map(t => `
            <button type="button" class="scene-chip ${curTags.has(t) ? 'active' : ''}" onclick="this.classList.toggle('active')">${esc(t)}</button>
          `).join('')}
        </div>
      </div>
      <div>
        <label class="label">自定义标签（空格或逗号分隔）</label>
        <input id="vaultExtraTags" class="input" value="${esc((it.tags || []).filter(t => !presets.includes(t)).join(' '))}" placeholder="例如：阮总皱眉 手冲倒水" />
      </div>
      <div>
        <label class="label">画面备注</label>
        <input id="vaultNoteInput" class="input" value="${esc(it.note || '')}" placeholder="例如：光线很正，适合做咖啡开场空镜" />
      </div>
      <div class="row-between">
        <label class="row" style="gap:6px;font-size:12px;cursor:pointer;">
          <input id="vaultFavChk" type="checkbox" ${it.favorite ? 'checked' : ''} />
          <span>置顶收藏为万能空镜 / 表情包</span>
        </label>
        <button type="button" class="btn btn-primary btn-sm" onclick="submitVaultItemTags('${esc(it.rel_path)}')">保存标注</button>
      </div>
    </div>
  `);
}

async function submitVaultItemTags(relPath) {
  const activePresets = Array.from(document.querySelectorAll('#vaultPresetTagChips .scene-chip.active')).map(el => el.textContent.trim());
  const extraRaw = (document.getElementById('vaultExtraTags')?.value || '').trim();
  const extra = extraRaw ? extraRaw.split(/[,，\s]+/).filter(Boolean) : [];
  const tags = Array.from(new Set([...activePresets, ...extra]));
  const note = (document.getElementById('vaultNoteInput')?.value || '').trim();
  const fav = Boolean(document.getElementById('vaultFavChk')?.checked);
  try {
    await VCApi.post('/api/vault/item', { rel_path: relPath, tags, note, favorite: fav });
    closeModal();
    VCApi.toast('已更新万能素材标签', 'ok');
    await fetchVaultResults();
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function appendVaultClipToCurrentProject(relPath, isDialogue) {
  if (!state.projectId) {
    VCApi.toast('请先在左侧选中一个目标剪辑项目', 'error');
    return;
  }
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/vault-append`, {
      rel_path: relPath,
      keep_audio: Boolean(isDialogue),
    });
    state.bundle = res.bundle;
    VCApi.toast(`已插入到项目「${state.bundle.story.title}」第 #${res.beat_count} 镜`, 'ok');
  } catch (err) {
    VCApi.toast(`引用失败：${err.message}`, 'error');
  }
}

function renderVaultView() {
  const data = state.vaultData;
  if (!data) {
    return `<div class="container-lg" style="padding:60px 0;text-align:center;"><div class="muted">正在扫描全库素材与转写索引...</div></div>`;
  }
  const s = data.summary || {};
  const items = data.items || [];
  const batches = data.batches || [];
  const presets = data.preset_tags || [];
  const curProjTitle = state.bundle?.story?.title || state.projectId || '';

  return `
    <div class="container-lg stack-lg">
      ${typeof renderGuideStripHtml === 'function' ? renderGuideStripHtml('vault', '跨批次素材检索库怎么用？（像搜聊天记录一样搜所有拍过的视频）', [
        '在下方搜索框输入一句台词（如「咖啡」「好喝」）或点「空镜/高光反应」秒找旧镜头',
        '点卡片右上角星星可收藏进万能库，点铅笔可打标签（如「手冲特写」「阮总表情包」）',
        curProjTitle ? `点「引用到当前项目」会把镜头直接追加到《${curProjTitle.slice(0, 14)}》分镜末尾` : '先在左侧点选一个项目，即可把找到的镜头一键引用进剧本',
      ], curProjTitle ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:11px;" onclick="switchTab('plan')">查看目标项目方案</button>` : '') : ''}
      <div class="deliv-stats" style="grid-template-columns:repeat(4,1fr);">
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.total_clips ?? 0}</div><div class="deliv-stat-lbl">全库原素材总数</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.indexed_clips ?? 0}</div><div class="deliv-stat-lbl">支持台词全文检索</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.favorite_clips ?? 0}</div><div class="deliv-stat-lbl">万能收藏库（空镜/反应）</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.batch_count ?? 0}</div><div class="deliv-stat-lbl">历史拍摄批次</div></div>
      </div>

      <div class="card stack-sm" style="padding:12px 14px;">
        <div class="row-between" style="flex-wrap:wrap;gap:8px;">
          <div class="row" style="gap:6px;flex-wrap:wrap;">
            ${[
              ['all', '全部素材'],
              ['favorite', `已收藏 (${s.favorite_clips ?? 0})`],
              ['dialogue', '口播片段'],
              ['broll', '空镜素材'],
              ['reaction', '高光反应'],
            ].map(([k, lbl]) => `
              <button type="button" class="scene-chip ${(state.vaultCat || 'all') === k ? 'active' : ''}" onclick="setVaultFilter('vaultCat','${k}')">${lbl}</button>
            `).join('')}
          </div>
          <div class="row" style="gap:8px;flex-wrap:wrap;">
            <select class="select" style="width:170px;padding:5px 8px;font-size:12px;" onchange="setVaultFilter('vaultBatch', this.value)">
              <option value="all" ${(state.vaultBatch || 'all') === 'all' ? 'selected' : ''}>全部拍摄批次</option>
              ${batches.map(b => `<option value="${esc(b.name)}" ${state.vaultBatch === b.name ? 'selected' : ''}>${esc(b.name)} (${b.count})</option>`).join('')}
            </select>
            <input class="input" style="width:230px;padding:5px 10px;" type="search" placeholder="搜台词关键词、文件名或标签..." value="${esc(state.vaultQuery || '')}" oninput="onVaultSearchInput(this.value)" />
          </div>
        </div>

        <div class="scene-chips" style="padding-top:2px;">
          <button type="button" class="scene-chip ${!(state.vaultTag || '') ? 'active' : ''}" style="height:23px;font-size:11px;" onclick="setVaultFilter('vaultTag','')">全部标签</button>
          ${presets.map(t => `
            <button type="button" class="scene-chip ${state.vaultTag === t ? 'active' : ''}" style="height:23px;font-size:11px;" onclick="setVaultFilter('vaultTag', state.vaultTag==='${esc(t)}'?'':'${esc(t)}')">${esc(t)}</button>
          `).join('')}
        </div>
      </div>

      ${items.length === 0 ? `
        <div class="card" style="padding:48px 20px;text-align:center;"><div class="muted">没有符合检索条件的素材片段</div></div>
      ` : `
        <div class="vault-grid">
          ${items.map(it => `
            <article class="vault-card ${it.favorite ? 'fav' : ''}">
              <div class="vault-thumb" onclick="openVideoModal('${esc(it.batch)} / ${esc(it.filename)}','${esc(it.rel_path)}')">
                <img loading="lazy" src="/api/thumb?batch=${encodeURIComponent(it.batch)}&file=${encodeURIComponent(it.filename)}&slot=1" alt="${esc(it.filename)}" />
                <span class="shot-thumb-play">${vcIcon('play', 16)}</span>
                <span class="deliv-res mono">${esc(String(it.batch || '').split('/').pop().slice(0, 12))}</span>
                <span class="deliv-dur mono">${fmtTime(it.duration)}</span>
              </div>
              <div class="vault-body">
                <div class="row-between" style="gap:6px;">
                  <span class="mono truncate" style="font-weight:700;font-size:12px;">${esc(it.filename)}</span>
                  <div class="row" style="gap:3px;flex-shrink:0;">
                    <button type="button" class="icon-btn ${it.favorite ? 'vault-star-on' : ''}" title="${it.favorite ? '取消收藏' : '收藏到万能库'}" onclick="toggleVaultFavorite('${esc(it.rel_path)}', ${!it.favorite})">${vcIcon('star', 13)}</button>
                    <button type="button" class="icon-btn" title="打标签 / 写备注" onclick="openVaultTagModal('${esc(it.rel_path)}')">${vcIcon('edit', 12)}</button>
                  </div>
                </div>
                <div class="vault-text">${esc(it.note || it.full_text || (it.is_dialogue ? '口播片段（暂无转写）' : '环境空镜素材'))}</div>
                ${(it.tags || []).length ? `
                  <div class="eff-pill-row" style="margin-top:2px;">
                    ${it.tags.slice(0, 3).map(tg => `<span class="beat-eff-pill" style="font-size:10px;padding:1px 6px;">${esc(tg)}</span>`).join('')}
                  </div>
                ` : ''}
                <div class="row-between" style="margin-top:auto;padding-top:6px;">
                  <span class="plan-stat-pill" style="padding:1px 7px;font-size:10px;">${it.is_dialogue ? '口播' : '空镜'}</span>
                  <button type="button" class="btn btn-subtle btn-sm" style="padding:3px 8px;font-size:11px;" onclick="appendVaultClipToCurrentProject('${esc(it.rel_path)}', ${it.is_dialogue})" title="${curProjTitle ? '追加到项目：' + esc(curProjTitle) : '请先选定项目'}">
                    ${vcIcon('plus', 11)} 引用到当前项目
                  </button>
                </div>
              </div>
            </article>
          `).join('')}
        </div>
      `}
    </div>
  `;
}
