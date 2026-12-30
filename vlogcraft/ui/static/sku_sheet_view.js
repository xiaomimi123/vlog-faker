// 测评 SKU 数据表（一源驱动动效卡片 + 小红书 1080x1440 总结评分图 + 三平台文案参数 · 零外链 · 零 Emoji）

const SKU_STAMPS = ['闭眼入', '推荐', '看口味', '挑人', '避坑'];

async function openSkuSheetModal() {
  if (!state.projectId) return;
  openModal('本期测评 SKU 数据台账（一源联动）', `<div class="muted" style="text-align:center;padding:36px;">正在读取或自动提取本期 SKU 测评表...</div>`);
  try {
    const sheet = await VCApi.get(`/api/projects/${encodeURIComponent(state.projectId)}/sku-sheet`);
    window.__SKU_CTX__ = sheet;
    renderSkuSheetModal();
  } catch (err) {
    openModal('本期测评 SKU 数据台账', `<div class="pub-compliance error">${esc(err.message)}</div>`);
  }
}

function renderSkuSheetModal() {
  const sh = window.__SKU_CTX__;
  if (!sh) return;
  const axes = sh.axes || ['酸度', '香气', '甜感', '醇厚', '干净度'];
  const items = sh.items || [];
  const beats = state.bundle?.script?.beats || [];

  const html = `
    <div class="stack-md" style="gap:11px;">
      <div class="guide-steps-row" style="background:var(--subtle);padding:8px 10px;border-radius:var(--r-sm);border:1px solid var(--border);">
        <div class="guide-step-item"><span class="guide-step-num mono">1</span><span>填好每款名称、价格、票数和结论</span></div>
        <div class="guide-step-item"><span class="guide-step-num mono">2</span><span>点「同步到分镜动效」自动统一卡片字</span></div>
        <div class="guide-step-item"><span class="guide-step-num mono">3</span><span>点「生成小红书总结图」和「同步文案」</span></div>
      </div>

      <div class="row-between" style="flex-wrap:wrap;gap:8px;">
        <div class="row" style="gap:6px;flex:1;min-width:240px;">
          <input class="input" style="flex:1;" value="${esc(sh.title || '')}" placeholder="测评榜单标题" oninput="window.__SKU_CTX__.title=this.value" />
          <select class="select" style="width:118px;" onchange="onSkuCategoryChange(this.value)">
            <option value="coffee" ${sh.category === 'coffee' ? 'selected' : ''}>咖啡盲测</option>
            <option value="food" ${sh.category === 'food' ? 'selected' : ''}>食品/好物横评</option>
          </select>
        </div>
        <button type="button" class="btn btn-subtle btn-sm" onclick="addSkuRow()">${vcIcon('plus', 12)} 新增一款 SKU</button>
      </div>

      <div class="sku-table-wrap">
        ${items.map((it, idx) => `
          <div class="sku-row-card">
            <div class="row-between" style="gap:6px;">
              <div class="row" style="gap:6px;flex:1;min-width:0;">
                <input class="input mono" style="width:66px;padding:4px 7px;font-size:11.5px;" value="${esc(it.code || '')}" placeholder="1号杯" oninput="updateSkuField(${idx},'code',this.value)" />
                <input class="input" style="flex:1;min-width:120px;padding:4px 8px;font-size:12px;font-weight:600;" value="${esc(it.name || '')}" placeholder="产品/豆子名称" oninput="updateSkuField(${idx},'name',this.value)" />
                <input class="input mono" style="width:86px;padding:4px 7px;font-size:11.5px;" value="${esc(it.price || '')}" placeholder="¥价格" oninput="updateSkuField(${idx},'price',this.value)" />
                <input class="input" style="width:118px;padding:4px 7px;font-size:11.5px;" value="${esc(it.spec || '')}" placeholder="处理法/烘焙度" oninput="updateSkuField(${idx},'spec',this.value)" />
              </div>
              <button type="button" class="icon-btn" title="删除此款" onclick="removeSkuRow(${idx})">×</button>
            </div>

            <div class="row-between" style="gap:8px;flex-wrap:wrap;">
              <div class="row" style="gap:6px;flex-wrap:wrap;">
                ${axes.map((ax, ai) => `
                  <label class="sku-score-cell">
                    <span class="dim">${esc(ax)}</span>
                    <input type="number" min="1" max="5" step="0.5" value="${it.scores?.[ai] ?? 4}" onchange="updateSkuScore(${idx},${ai},this.value)" />
                  </label>
                `).join('')}
              </div>
              <div class="row" style="gap:6px;">
                <label class="sku-score-cell">
                  <span class="dim">票数</span>
                  <input type="number" min="0" max="99" value="${it.votes ?? 0}" onchange="updateSkuField(${idx},'votes',Number(this.value)||0)" />
                </label>
                <select class="select" style="width:84px;padding:3px 6px;font-size:11.5px;" onchange="updateSkuField(${idx},'stamp',this.value)">
                  ${SKU_STAMPS.map(st => `<option value="${st}" ${it.stamp === st ? 'selected' : ''}>${st}</option>`).join('')}
                </select>
                <select class="select" style="width:104px;padding:3px 6px;font-size:11px;" onchange="updateSkuField(${idx},'beat_idx',this.value===''?null:Number(this.value))" title="指定绑定到哪一镜（留空则自动匹配）">
                  <option value="">自动匹配镜头</option>
                  ${beats.slice(0, 60).map((_, bi) => `<option value="${bi}" ${it.beat_idx === bi ? 'selected' : ''}>绑定 #${bi + 1} 镜</option>`).join('')}
                </select>
              </div>
            </div>

            <input class="input" style="padding:4px 8px;font-size:11.5px;" value="${esc(it.verdict || '')}" placeholder="一句话实测结论（同步至结论卡与小红书榜单）" oninput="updateSkuField(${idx},'verdict',this.value)" />
          </div>
        `).join('')}
      </div>

      <div class="row-between" style="flex-wrap:wrap;gap:8px;padding-top:6px;border-top:1px solid var(--border);">
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          <button type="button" class="btn btn-subtle btn-sm" onclick="saveSkuSheetOnly()">${vcIcon('save', 12)} 保存表格</button>
          <button type="button" class="btn btn-primary btn-sm" onclick="syncSkuToEffectsUi()">${vcIcon('sparkles', 12)} 同步到分镜动效</button>
          <button type="button" class="btn btn-ghost btn-sm" onclick="exportSkuSummaryCardUi()">${vcIcon('download', 12)} 生成小红书总结图</button>
          <button type="button" class="btn btn-ghost btn-sm" onclick="syncSkuToPublishUi()">${vcIcon('copy', 12)} 同步至三平台文案</button>
        </div>
        ${sh.summary_card_rel ? `
          <button type="button" class="btn btn-subtle btn-sm" onclick="openImageModal('小红书横评总结评分图','${esc(sh.summary_card_rel)}')">查看已生成总结图</button>
        ` : ''}
      </div>
    </div>
  `;
  openModal('本期测评 SKU 数据台账（一源联动）', html);
}

function onSkuCategoryChange(cat) {
  if (!window.__SKU_CTX__) return;
  window.__SKU_CTX__.category = cat;
  window.__SKU_CTX__.axes = cat === 'coffee'
    ? ['酸度', '香气', '甜感', '醇厚', '干净度']
    : ['口感', '鲜香', '弹度', '调味', '性价比'];
  renderSkuSheetModal();
}

function updateSkuField(idx, field, val) {
  if (!window.__SKU_CTX__?.items?.[idx]) return;
  window.__SKU_CTX__.items[idx][field] = val;
}

function updateSkuScore(idx, axisIdx, val) {
  const it = window.__SKU_CTX__?.items?.[idx];
  if (!it) return;
  it.scores = Array.isArray(it.scores) ? [...it.scores] : [4, 4, 4, 4, 4];
  it.scores[axisIdx] = Math.max(1, Math.min(5, Number(val) || 4));
}

function addSkuRow() {
  if (!window.__SKU_CTX__) return;
  const items = window.__SKU_CTX__.items || [];
  items.push({
    code: `${items.length + 1}号`,
    name: `新增款 #${items.length + 1}`,
    price: '',
    spec: '',
    scores: [4, 4, 4, 4, 4],
    votes: 0,
    verdict: '',
    stamp: '推荐',
    beat_idx: null,
  });
  window.__SKU_CTX__.items = items;
  renderSkuSheetModal();
}

function removeSkuRow(idx) {
  if (!window.__SKU_CTX__?.items) return;
  window.__SKU_CTX__.items.splice(idx, 1);
  renderSkuSheetModal();
}

async function saveSkuSheetOnly() {
  if (!window.__SKU_CTX__ || !state.projectId) return null;
  const saved = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/sku-sheet`, window.__SKU_CTX__);
  window.__SKU_CTX__ = saved;
  VCApi.toast(`已保存 ${saved.items.length} 款 SKU 实测数据`, 'ok');
  return saved;
}

async function syncSkuToEffectsUi() {
  try {
    await saveSkuSheetOnly();
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/sku-sheet/sync-effects`, {});
    state.bundle = res.bundle;
    state.effectsDirty = true;
    renderAll();
    renderSkuSheetModal();
    VCApi.toast(`已将 SKU 数据同步至 ${res.updated_beats.length} 个分镜（共 ${res.synced_effects} 处动效卡）`, 'ok');
  } catch (err) {
    VCApi.toast(`同步动效失败：${err.message}`, 'error');
  }
}

async function syncSkuToPublishUi() {
  try {
    await saveSkuSheetOnly();
    await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/sku-sheet/sync-publish`, {});
    state.deliverablesData = null;
    VCApi.toast('已将实测榜单与冠军参数写入三平台发布文案', 'ok');
  } catch (err) {
    VCApi.toast(`同步文案失败：${err.message}`, 'error');
  }
}

function drawSkuSummaryCardCanvas(sheet) {
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1440;
  const ctx = c.getContext('2d');

  // Warm magazine parchment editorial background
  const bg = ctx.createLinearGradient(0, 0, 0, 1440);
  bg.addColorStop(0, '#FAF7F2');
  bg.addColorStop(1, '#F1E8DC');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1080, 1440);

  // Subtle double editorial frame
  ctx.strokeStyle = 'rgba(184, 107, 46, 0.28)';
  ctx.lineWidth = 3;
  ctx.strokeRect(42, 42, 996, 1356);

  // Header band
  ctx.fillStyle = '#1C1917';
  ctx.beginPath();
  ctx.roundRect(72, 76, 260, 46, 23);
  ctx.fill();
  ctx.fillStyle = '#F6C87A';
  ctx.font = '700 22px "PingFang SC", sans-serif';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(sheet.category === 'coffee' ? 'BLIND TASTING · 盲测榜' : 'REAL REVIEW · 实测榜', 96, 99);

  ctx.fillStyle = '#1C1917';
  ctx.font = '900 50px "PingFang SC", sans-serif';
  const titleStr = String(sheet.title || '本期横评实测总榜单').slice(0, 20);
  ctx.fillText(titleStr, 72, 174);

  ctx.fillStyle = '#78716C';
  ctx.font = '600 24px "PingFang SC", sans-serif';
  const axes = sheet.axes || ['酸度', '香气', '甜感', '醇厚', '干净度'];
  ctx.fillText(`五维评定：${axes.join(' / ')}   ·   按实测票数与均分排序`, 72, 228);

  // Ranked SKU Cards
  const ranked = [...(sheet.items || [])].sort((a, b) => {
    const va = Number(a.votes || 0), vb = Number(b.votes || 0);
    if (vb !== va) return vb - va;
    const sa = (a.scores || []).reduce((x, y) => x + Number(y || 0), 0);
    const sb = (b.scores || []).reduce((x, y) => x + Number(y || 0), 0);
    return sb - sa;
  }).slice(0, 6);

  const startY = 276;
  const rowH = Math.min(176, Math.floor(1040 / Math.max(1, ranked.length)) - 14);
  ranked.forEach((it, idx) => {
    const y = startY + idx * (rowH + 14);
    const isTop = idx === 0;
    ctx.fillStyle = isTop ? '#1C1917' : '#FFFFFF';
    ctx.strokeStyle = isTop ? '#F6C87A' : 'rgba(28, 25, 23, 0.10)';
    ctx.lineWidth = isTop ? 3 : 2;
    ctx.beginPath();
    ctx.roundRect(72, y, 936, rowH, 20);
    ctx.fill();
    ctx.stroke();

    // Rank badge
    ctx.fillStyle = isTop ? '#F6C87A' : '#EFE7DC';
    ctx.beginPath();
    ctx.roundRect(96, y + 22, 64, 42, 12);
    ctx.fill();
    ctx.fillStyle = '#1C1917';
    ctx.font = '800 24px monospace';
    ctx.textAlign = 'center';
    ctx.fillText(`#${idx + 1}`, 128, y + 44);

    // Name & Price
    ctx.textAlign = 'left';
    ctx.fillStyle = isTop ? '#FFFFFF' : '#1C1917';
    ctx.font = '800 32px "PingFang SC", sans-serif';
    ctx.fillText(`${it.code || ''} ${it.name || ''}`.trim().slice(0, 18), 180, y + 44);

    const avg = ((it.scores || [4, 4, 4, 4, 4]).reduce((x, y2) => x + Number(y2 || 0), 0) / 5).toFixed(1);
    ctx.fillStyle = isTop ? '#F6C87A' : '#B86B2E';
    ctx.font = '700 23px "PingFang SC", sans-serif';
    const metaRight = [it.price, it.spec, it.votes > 0 ? `${it.votes}票` : '', `均分 ${avg}`].filter(Boolean).join(' · ');
    ctx.fillText(metaRight.slice(0, 32), 180, y + 86);

    // Verdict line
    ctx.fillStyle = isTop ? 'rgba(255,255,255,0.86)' : '#57534E';
    ctx.font = '500 22px "PingFang SC", sans-serif';
    ctx.fillText(String(it.verdict || '表现稳定').slice(0, 34), 180, y + rowH - 28);

    // Stamp pill on right
    const stText = String(it.stamp || '推荐');
    const stCol = stText === '闭眼入' ? '#DC2626' : (stText === '避坑' ? '#64748B' : '#B86B2E');
    ctx.fillStyle = stCol;
    ctx.beginPath();
    ctx.roundRect(850, y + 24, 134, 46, 23);
    ctx.fill();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '800 23px "PingFang SC", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(stText, 917, y + 48);
  });

  // Footer
  ctx.textAlign = 'left';
  ctx.fillStyle = '#78716C';
  ctx.font = '600 22px "PingFang SC", sans-serif';
  ctx.fillText('VlogCraft · 原片实测数据直出 · 保存图片可直接配小红书首图/尾图', 72, 1362);
  return c;
}

async function exportSkuSummaryCardUi() {
  try {
    const saved = await saveSkuSheetOnly();
    const canvas = drawSkuSummaryCardCanvas(saved);
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/sku-sheet/card-png`, {
      png_b64: canvas.toDataURL('image/png'),
    });
    window.__SKU_CTX__.summary_card_rel = res.summary_card_rel;
    renderSkuSheetModal();
    VCApi.toast('已生成 1080×1440 小红书横评总榜单图', 'ok');
    openImageModal('小红书横评总结评分图（1080×1440）', res.summary_card_rel);
  } catch (err) {
    VCApi.toast(`生成总结图失败：${err.message}`, 'error');
  }
}
