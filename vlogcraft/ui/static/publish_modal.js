// 三平台发布文案弹窗模块（抖音 / 小红书 / 微信视频号 · 零外链 · 零 Emoji）

const PUB_PLATFORMS = ['douyin', 'xiaohongshu', 'shipinhao'];
const PUB_FORBIDDEN = [
  '第一名', '全国第一', '全网第一', '最佳', '最高级', '国家级', '绝对', '全网唯一',
  '稳赚', '根治', '加微信', '加V', 'V我', '私信进群', '私信拉群', '留手机号',
];

function getPlatformRulesMap() {
  return state.deliverablesData?.platform_rules || {
    douyin: {
      id: 'douyin', name: '抖音', short_name: '抖音',
      title_label: '视频标题 / 首行钩子', title_max: 30, title_ideal: '15-25字',
      desc_label: '视频简介（发布描述）', desc_max: 300, desc_fold: 55,
      desc_hint: '建议 50-120 字直给看点，结尾留问题促评论',
      tag_min: 2, tag_max: 4, tag_format: '#tag',
      rules_summary: '标题建议<=30字 · 简介50-120字直给钩子 · 推荐 2-4 个 #话题 · 禁用极限词',
    },
    xiaohongshu: {
      id: 'xiaohongshu', name: '小红书', short_name: '小红书',
      title_label: '笔记标题（硬限20字）', title_max: 20, title_ideal: '<=20字',
      desc_label: '笔记正文（短句分段）', desc_max: 1000, desc_fold: 120,
      desc_hint: '多空行分段 + 干货总结 + 首尾自然埋搜索关键词',
      tag_min: 3, tag_max: 5, tag_format: '#tag',
      rules_summary: '标题硬限<=20字 · 正文短句空行分段埋关键词 · 推荐 3-5 个 #话题 · 禁极限词与导流',
    },
    shipinhao: {
      id: 'shipinhao', name: '微信视频号', short_name: '视频号',
      title_label: '短标题（硬限16字·禁逗号/#）', title_max: 16, title_ideal: '6-16字',
      desc_label: '视频描述（前55字防折叠）', desc_max: 1000, desc_fold: 55,
      desc_hint: '超过约55字自动折叠，核心看点放前两行',
      tag_min: 1, tag_max: 3, tag_format: '#tag#', forbid_comma: true, forbid_hash: true,
      rules_summary: '短标题<=16字且严禁逗号与#号 · 描述前55字防折叠 · 推荐 1-3 个 #话题# · 禁站外导流',
    },
  };
}

function formatPubTags(plat, tags) {
  const fmt = getPlatformRulesMap()[plat]?.tag_format || '#tag';
  const clean = (tags || []).map(t => String(t || '').trim().replace(/^[#＃]+|[#＃]+$/g, '')).filter(Boolean);
  return clean.map(t => fmt === '#tag#' ? `#${t}#` : `#${t}`).join(' ');
}

function formatPubFullText(plat, data) {
  const title = String(data.title || '').trim();
  const desc = String(data.desc || '').trim();
  const tagStr = formatPubTags(plat, data.tags || []);
  return [title, desc, tagStr].filter(Boolean).join(plat === 'xiaohongshu' ? '\n\n' : '\n');
}

function validatePubCopyClient(plat, data) {
  const r = getPlatformRulesMap()[plat];
  const title = String(data.title || '').trim();
  const desc = String(data.desc || '').trim();
  const tags = (data.tags || []).filter(Boolean);
  const issues = [];
  if (!title.length) issues.push({ level: 'error', msg: '标题不能为空' });
  else if (title.length > r.title_max) issues.push({ level: 'error', msg: `标题超长：当前 ${title.length} 字，上限 ${r.title_max} 字` });
  if (r.forbid_comma && (title.includes(',') || title.includes('，'))) {
    issues.push({ level: 'error', msg: '视频号短标题严禁包含逗号（可改用空格或竖线）' });
  }
  if (r.forbid_hash && (title.includes('#') || title.includes('＃'))) {
    issues.push({ level: 'error', msg: '视频号短标题严禁包含 # 号' });
  }
  if (desc.length > r.desc_max) issues.push({ level: 'error', msg: `简介/描述超长：当前 ${desc.length} 字，上限 ${r.desc_max} 字` });
  else if (!desc.length) issues.push({ level: 'warn', msg: '建议补充简介/描述文案，有利于搜索与推荐' });
  if (tags.length < r.tag_min || tags.length > r.tag_max) {
    issues.push({ level: 'warn', msg: `话题建议 ${r.tag_min}-${r.tag_max} 个，当前 ${tags.length} 个` });
  }
  const combined = `${title}\n${desc}\n${tags.join(' ')}`;
  const hits = PUB_FORBIDDEN.filter(w => combined.includes(w));
  if (hits.length) issues.push({ level: 'warn', msg: `检测到疑似违禁/导流词：${hits.join('、')}` });
  const status = issues.some(i => i.level === 'error') ? 'error' : (issues.some(i => i.level === 'warn') ? 'warn' : 'ok');
  return { status, title_len: title.length, desc_len: desc.length, tag_count: tags.length, issues };
}

function openDeliverablePublishModal(relPath, initialPlatform = 'douyin') {
  const it = (state.deliverablesData?.items || []).find(x => x.rel_path === relPath);
  if (!it) {
    VCApi.toast('未找到该成片记录', 'error');
    return;
  }
  const srcCopy = it.publish_copy || {};
  const draft = {};
  PUB_PLATFORMS.forEach(p => {
    const d = srcCopy[p] || {};
    draft[p] = {
      title: String(d.title || ''),
      desc: String(d.desc || ''),
      tags: Array.isArray(d.tags) ? [...d.tags] : [],
    };
  });
  window.__PUB_CTX__ = {
    relPath,
    title: it.title,
    platform: PUB_PLATFORMS.includes(initialPlatform) ? initialPlatform : 'douyin',
    customized: Boolean(srcCopy.customized),
    dirty: false,
    draft,
  };
  renderPubModalBody();
}

function renderPubModalBody() {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  const rules = getPlatformRulesMap();
  const p = ctx.platform;
  const r = rules[p];
  const d = ctx.draft[p];
  const v = validatePubCopyClient(p, d);
  const foldHit = d.desc.length > (r.desc_fold || 55);

  const tabsHtml = PUB_PLATFORMS.map(pk => {
    const pv = validatePubCopyClient(pk, ctx.draft[pk]);
    return `
      <button type="button" class="pub-tab ${pk === p ? 'active' : ''}" onclick="switchPubTab('${pk}')">
        <span class="pub-dot ${pv.status}"></span>
        <span>${esc(rules[pk].name)}</span>
      </button>
    `;
  }).join('');

  const html = `
    <div class="stack-md" style="gap:11px;">
      <div class="muted truncate" style="font-size:12px;">对应视频：${esc(ctx.title)}</div>
      <div class="pub-tabs">${tabsHtml}</div>
      <div class="pub-rule-bar">
        <span class="mono" style="font-weight:700;color:var(--accent);font-size:11px;">${esc(r.short_name)}规则</span>
        <span style="font-size:11.5px;color:var(--ink);">${esc(r.rules_summary)}</span>
      </div>

      <div class="stack-sm">
        <div class="row-between">
          <label style="font-size:12px;font-weight:600;">${esc(r.title_label)}</label>
          <div class="row" style="gap:8px;">
            <span id="pubTitleCounter" class="pub-counter mono ${v.title_len > r.title_max || v.title_len === 0 ? 'error' : 'ok'}">${v.title_len} / ${r.title_max} 字</span>
            <button type="button" class="btn btn-subtle btn-sm" style="padding:2px 8px;font-size:11px;" onclick="copyPubField('title')">复制标题</button>
          </div>
        </div>
        <input id="pubTitleInput" class="input" value="${esc(d.title)}" placeholder="输入适合${esc(r.name)}的标题..." oninput="onPubFieldInput('title', this.value)" />
      </div>

      <div class="stack-sm">
        <div class="row-between">
          <label style="font-size:12px;font-weight:600;">${esc(r.desc_label)}</label>
          <div class="row" style="gap:8px;">
            <span id="pubDescCounter" class="pub-counter mono ${v.desc_len > r.desc_max ? 'error' : (foldHit && p !== 'xiaohongshu' ? 'warn' : 'ok')}">
              ${v.desc_len} / ${r.desc_max} 字${p !== 'xiaohongshu' ? ` (前${r.desc_fold}字免折叠)` : ''}
            </span>
            <button type="button" class="btn btn-subtle btn-sm" style="padding:2px 8px;font-size:11px;" onclick="copyPubField('desc')">复制介绍</button>
          </div>
        </div>
        <textarea id="pubDescInput" class="textarea" rows="5" placeholder="${esc(r.desc_hint)}" oninput="onPubFieldInput('desc', this.value)">${esc(d.desc)}</textarea>
        <div class="dim" style="font-size:11px;">${esc(r.desc_hint)}</div>
      </div>

      <div class="stack-sm">
        <div class="row-between">
          <label style="font-size:12px;font-weight:600;">话题标签（格式：${esc(r.tag_format)}）</label>
          <div class="row" style="gap:8px;">
            <span id="pubTagCounter" class="pub-counter mono ${v.tag_count < r.tag_min || v.tag_count > r.tag_max ? 'warn' : 'ok'}">${v.tag_count} / 建议 ${r.tag_min}-${r.tag_max} 个</span>
            <button type="button" class="btn btn-subtle btn-sm" style="padding:2px 8px;font-size:11px;" onclick="copyPubField('tags')">复制标签</button>
          </div>
        </div>
        <div class="pub-tag-wrap" id="pubTagWrap">
          ${d.tags.map((t, ti) => `
            <span class="pub-tag-chip">
              <span>${esc(r.tag_format === '#tag#' ? `#${t}#` : `#${t}`)}</span>
              <button type="button" class="asset-sel-pill-x" onclick="removePubTag(${ti})">×</button>
            </span>
          `).join('')}
          <input id="pubNewTagInput" class="pub-tag-input" placeholder="+ 输入标签按回车" onkeydown="if(event.key==='Enter'){event.preventDefault();addPubTag(this.value);}" />
        </div>
      </div>

      <div id="pubComplianceBox" class="pub-compliance ${v.status}">
        ${v.issues.length === 0
          ? '全部符合本平台发布规范，可直接复制发布。'
          : v.issues.map(it => `<div>${it.level === 'error' ? '[需修正] ' : '[提示] '}${esc(it.msg)}</div>`).join('')}
      </div>

      <div class="row-between" style="flex-wrap:wrap;gap:8px;padding-top:6px;border-top:1px solid var(--border);">
        <div class="row" style="gap:6px;">
          <button type="button" class="btn btn-primary btn-sm" onclick="copyPubFull('${p}')">${vcIcon('copy', 12)} 一键复制本平台文案</button>
          <button type="button" class="btn btn-subtle btn-sm" onclick="copyPubAllThree()">复制三平台打包</button>
        </div>
        <div class="row" style="gap:6px;">
          ${ctx.customized ? `<button type="button" class="btn btn-ghost btn-sm" onclick="resetPubCopy()">恢复推荐</button>` : ''}
          <button type="button" class="btn ${ctx.dirty ? 'btn-primary' : 'btn-subtle'} btn-sm" onclick="savePubCopy()">保存修改</button>
        </div>
      </div>
    </div>
  `;
  openModal('三平台发布文案（抖音 / 小红书 / 视频号）', html);
}

function switchPubTab(plat) {
  if (!window.__PUB_CTX__ || !PUB_PLATFORMS.includes(plat)) return;
  window.__PUB_CTX__.platform = plat;
  renderPubModalBody();
}

function refreshPubLiveValidation() {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  const p = ctx.platform;
  const r = getPlatformRulesMap()[p];
  const d = ctx.draft[p];
  const v = validatePubCopyClient(p, d);
  const foldHit = d.desc.length > (r.desc_fold || 55);
  const tc = document.getElementById('pubTitleCounter');
  if (tc) {
    tc.textContent = `${v.title_len} / ${r.title_max} 字`;
    tc.className = `pub-counter mono ${v.title_len > r.title_max || v.title_len === 0 ? 'error' : 'ok'}`;
  }
  const dc = document.getElementById('pubDescCounter');
  if (dc) {
    dc.textContent = `${v.desc_len} / ${r.desc_max} 字${p !== 'xiaohongshu' ? ` (前${r.desc_fold}字免折叠)` : ''}`;
    dc.className = `pub-counter mono ${v.desc_len > r.desc_max ? 'error' : (foldHit && p !== 'xiaohongshu' ? 'warn' : 'ok')}`;
  }
  const gc = document.getElementById('pubTagCounter');
  if (gc) {
    gc.textContent = `${v.tag_count} / 建议 ${r.tag_min}-${r.tag_max} 个`;
    gc.className = `pub-counter mono ${v.tag_count < r.tag_min || v.tag_count > r.tag_max ? 'warn' : 'ok'}`;
  }
  const box = document.getElementById('pubComplianceBox');
  if (box) {
    box.className = `pub-compliance ${v.status}`;
    box.innerHTML = v.issues.length === 0
      ? '全部符合本平台发布规范，可直接复制发布。'
      : v.issues.map(it => `<div>${it.level === 'error' ? '[需修正] ' : '[提示] '}${esc(it.msg)}</div>`).join('');
  }
}

function onPubFieldInput(field, val) {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  ctx.draft[ctx.platform][field] = val;
  ctx.dirty = true;
  refreshPubLiveValidation();
}

function addPubTag(raw) {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  const clean = String(raw || '').trim().replace(/^[#＃]+|[#＃]+$/g, '').replace(/\s+/g, '');
  if (!clean) return;
  const tags = ctx.draft[ctx.platform].tags;
  if (!tags.includes(clean)) {
    tags.push(clean);
    ctx.dirty = true;
  }
  renderPubModalBody();
}

function removePubTag(idx) {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  ctx.draft[ctx.platform].tags.splice(idx, 1);
  ctx.dirty = true;
  renderPubModalBody();
}

async function copyPubField(field) {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  const p = ctx.platform;
  const d = ctx.draft[p];
  const txt = field === 'title' ? d.title.trim() : (field === 'desc' ? d.desc.trim() : formatPubTags(p, d.tags));
  if (!txt) { VCApi.toast('当前内容为空', 'error'); return; }
  await VCApi.copyText(txt);
  const label = field === 'title' ? '标题' : (field === 'desc' ? '介绍' : '标签');
  VCApi.toast(`已复制${getPlatformRulesMap()[p].short_name}${label}`, 'ok');
}

async function copyPubFull(plat) {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  const txt = formatPubFullText(plat, ctx.draft[plat]);
  await VCApi.copyText(txt);
  VCApi.toast(`已复制${getPlatformRulesMap()[plat].name}完整发布文案`, 'ok');
}

async function copyPubAllThree() {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  const rules = getPlatformRulesMap();
  const blocks = PUB_PLATFORMS.map(pk => `【${rules[pk].name}】\n${formatPubFullText(pk, ctx.draft[pk])}`);
  await VCApi.copyText(blocks.join('\n\n----------------\n\n'));
  VCApi.toast('已复制三平台打包文案', 'ok');
}

async function savePubCopy() {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  try {
    const res = await VCApi.post('/api/deliverables/publish-copy', {
      rel_path: ctx.relPath,
      platforms: ctx.draft,
    });
    const it = (state.deliverablesData?.items || []).find(x => x.rel_path === ctx.relPath);
    if (it && res.publish_copy) it.publish_copy = res.publish_copy;
    ctx.customized = true;
    ctx.dirty = false;
    renderView();
    renderPubModalBody();
    VCApi.toast('已保存三平台发布文案', 'ok');
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

async function resetPubCopy() {
  const ctx = window.__PUB_CTX__;
  if (!ctx) return;
  try {
    const res = await VCApi.post('/api/deliverables/publish-copy/reset', { rel_path: ctx.relPath });
    const it = (state.deliverablesData?.items || []).find(x => x.rel_path === ctx.relPath);
    if (it && res.publish_copy) {
      it.publish_copy = res.publish_copy;
      PUB_PLATFORMS.forEach(pk => {
        const pd = res.publish_copy[pk] || {};
        ctx.draft[pk] = { title: pd.title || '', desc: pd.desc || '', tags: [...(pd.tags || [])] };
      });
    }
    ctx.customized = false;
    ctx.dirty = false;
    renderView();
    renderPubModalBody();
    VCApi.toast('已恢复系统推荐文案', 'ok');
  } catch (err) {
    VCApi.toast(`重置失败：${err.message}`, 'error');
  }
}
