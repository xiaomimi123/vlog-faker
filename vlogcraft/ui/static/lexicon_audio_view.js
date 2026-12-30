// 全局视图：专属词库（错字替换 + 防拆词）与音频资产中心（BGM / SFX 试听、循环截取、模板绑定 · 零外链 · 零 Emoji）

async function openLexiconAudioView(forceRefresh = false) {
  state.viewMode = 'lexicon';
  renderAll();
  if (!state.lexiconAudioData || forceRefresh) {
    try {
      state.lexiconAudioData = await VCApi.get('/api/lexicon-audio');
      renderAll();
      if (forceRefresh) VCApi.toast('已刷新词库与音频资产', 'ok');
    } catch (err) {
      VCApi.toast(`加载词库与音频失败：${err.message}`, 'error');
    }
  }
}

function setLexiconSubTab(tab) {
  state.lexiconSubTab = tab;
  renderView();
}

function setLexiconCatFilter(cat) {
  state.lexiconCatFilter = cat;
  renderView();
}

async function addLexiconCorrection() {
  const wrong = (document.getElementById('lexWrongInput')?.value || '').trim();
  const right = (document.getElementById('lexRightInput')?.value || '').trim();
  const cat = document.getElementById('lexCatSelect')?.value || 'coffee';
  if (!wrong || !right) {
    VCApi.toast('请同时填写错词和正确写法', 'error');
    return;
  }
  const lex = state.lexiconAudioData?.lexicon;
  if (!lex) return;
  const list = [...(lex.corrections || [])];
  const existsIdx = list.findIndex(x => x.wrong === wrong);
  if (existsIdx >= 0) list[existsIdx] = { wrong, right, category: cat };
  else list.unshift({ wrong, right, category: cat });
  try {
    const saved = await VCApi.post('/api/lexicon', { corrections: list });
    state.lexiconAudioData.lexicon = saved;
    renderView();
    VCApi.toast(`已入库纠错规则：${wrong} -> ${right}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function removeLexiconCorrection(wrongKey) {
  const lex = state.lexiconAudioData?.lexicon;
  if (!lex) return;
  const list = (lex.corrections || []).filter(x => x.wrong !== wrongKey);
  try {
    const saved = await VCApi.post('/api/lexicon', { corrections: list });
    state.lexiconAudioData.lexicon = saved;
    renderView();
    VCApi.toast('已移除纠错规则', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function addProtectedWord(rawVal) {
  const w = String(rawVal || '').trim();
  if (w.length < 2) {
    VCApi.toast('防拆词至少需要 2 个字', 'error');
    return;
  }
  const lex = state.lexiconAudioData?.lexicon;
  if (!lex) return;
  const list = [...(lex.protected_words || [])];
  if (!list.includes(w)) list.unshift(w);
  try {
    const saved = await VCApi.post('/api/lexicon', { protected_words: list });
    state.lexiconAudioData.lexicon = saved;
    renderView();
    VCApi.toast(`已加入零拆词保护：${w}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function removeProtectedWord(word) {
  const lex = state.lexiconAudioData?.lexicon;
  if (!lex) return;
  const list = (lex.protected_words || []).filter(x => x !== word);
  try {
    const saved = await VCApi.post('/api/lexicon', { protected_words: list });
    state.lexiconAudioData.lexicon = saved;
    renderView();
    VCApi.toast(`已移除保护词：${word}`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

async function bindTemplateDefaultBgmUi(templateId, bgmRel) {
  try {
    state.lexiconAudioData = await VCApi.post('/api/audio/bind-template-bgm', {
      template_id: templateId,
      bgm_rel: bgmRel,
    });
    renderView();
    VCApi.toast(`已将 ${bgmRel.split('/').pop()} 设为 ${templateId} 默认伴奏`, 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}

function playSfxPreview(relPath) {
  if (window.__vcSfxAudio) {
    try { window.__vcSfxAudio.pause(); } catch (_) {}
  }
  const audio = new Audio(`/api/media?path=${encodeURIComponent(relPath)}`);
  window.__vcSfxAudio = audio;
  audio.play().catch(() => VCApi.toast('浏览器阻止了音频自动播放，请再次点击', 'error'));
}

async function extractCleanBgmLoopUi() {
  const pickPath = (document.getElementById('bgmExtPick')?.value || '').trim();
  const customPath = (document.getElementById('bgmExtSrc')?.value || '').trim();
  const srcPath = customPath || pickPath;
  const startS = Number(document.getElementById('bgmExtStart')?.value || 0);
  const endS = Number(document.getElementById('bgmExtEnd')?.value || 12);
  const targetDur = Number(document.getElementById('bgmExtDur')?.value || 240);
  const outName = (document.getElementById('bgmExtName')?.value || 'studio_loop_bgm').trim();
  if (!srcPath) {
    VCApi.toast('请先在下拉框选择一个源音频/视频文件', 'error');
    return;
  }
  try {
    const res = await VCApi.post('/api/bgms/extract', {
      src_path: srcPath,
      start_s: startS,
      end_s: endS,
      target_duration_s: targetDur,
      out_name: outName,
    });
    VCApi.toast(`已生成无缝循环伴奏：${res.name || outName}`, 'ok');
    await openLexiconAudioView(true);
  } catch (err) {
    VCApi.toast(`截取失败：${err.message}`, 'error');
  }
}

function renderLexiconAudioView() {
  const data = state.lexiconAudioData;
  if (!data) {
    return `<div class="container-lg" style="padding:60px 0;text-align:center;"><div class="muted">正在加载专属词库与音频资产...</div></div>`;
  }
  const sub = state.lexiconSubTab || 'lexicon';
  const lex = data.lexicon || {};
  const corrs = lex.corrections || [];
  const pws = lex.protected_words || [];
  const cats = lex.categories || [];
  const bgms = data.bgms || [];
  const sfx = data.sfx || [];
  const catFilter = state.lexiconCatFilter || 'all';
  const catLabelMap = Object.fromEntries(cats.map(c => [c.id, c.label]));

  const filteredCorrs = catFilter === 'all'
    ? corrs
    : corrs.filter(c => c.category === catFilter);

  return `
    <div class="container-lg stack-lg">
      ${typeof renderGuideStripHtml === 'function' ? renderGuideStripHtml('lexicon', '词库与音频中心怎么用？（一次配置，以后所有新片自动生效）', [
        '在左侧填入字幕常识别错的词（如「热晒 → 日晒」）点添加，下次自动纠错',
        '右侧输入不想被断成两行的专词（如「浅中烘焙」），确保字幕不拆词',
        '切到「BGM 与 SFX 试听台」可直接试听配乐，并设为口播或 Vlog 默认伴奏',
      ]) : ''}
      <div class="deliv-stats" style="grid-template-columns:repeat(4,1fr);">
        <div class="deliv-stat"><div class="deliv-stat-val mono">${corrs.length}</div><div class="deliv-stat-lbl">同音错词自动纠正</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${pws.length}</div><div class="deliv-stat-lbl">零拆词领域保护词</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${bgms.length}</div><div class="deliv-stat-lbl">纯伴奏 BGM 曲库</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${sfx.length}</div><div class="deliv-stat-lbl">分层合成音效 SFX</div></div>
      </div>

      <div class="row-between" style="flex-wrap:wrap;gap:10px;">
        <div class="scene-chips">
          <button type="button" class="scene-chip ${sub === 'lexicon' ? 'active' : ''}" onclick="setLexiconSubTab('lexicon')">专属纠错与防拆词典</button>
          <button type="button" class="scene-chip ${sub === 'audio' ? 'active' : ''}" onclick="setLexiconSubTab('audio')">BGM 伴奏与 SFX 音效试听台</button>
        </div>
        <span class="dim" style="font-size:11.5px;">FunASR 转写与新建项目自动读取此处配置 · 持久化于 library/lexicon.json</span>
      </div>

      ${sub === 'lexicon' ? `
        <div class="grid-2" style="align-items:start;">
          <!-- Left: Homophone Corrections -->
          <section class="card stack-md">
            <div class="row-between">
              <div>
                <div style="font-weight:700;font-size:14px;">口播高频错词自动替换表</div>
                <div class="muted" style="font-size:11.5px;">咖啡术语、品牌名、方言同音字一次录入，全项目通用</div>
              </div>
              <span class="pill-count mono">${filteredCorrs.length} 条</span>
            </div>

            <div class="row" style="gap:6px;flex-wrap:wrap;">
              <input id="lexWrongInput" class="input" style="flex:1;min-width:100px;" placeholder="识别错词（如：热晒）" />
              <span class="muted">→</span>
              <input id="lexRightInput" class="input" style="flex:1;min-width:100px;" placeholder="正确写法（如：日晒）" onkeydown="if(event.key==='Enter')addLexiconCorrection()" />
              <select id="lexCatSelect" class="select" style="width:110px;">
                ${cats.map(c => `<option value="${esc(c.id)}">${esc(c.label)}</option>`).join('')}
              </select>
              <button type="button" class="btn btn-primary btn-sm" onclick="addLexiconCorrection()">${vcIcon('plus', 12)} 添加</button>
            </div>

            <div class="scene-chips">
              <button type="button" class="scene-chip ${catFilter === 'all' ? 'active' : ''}" style="height:24px;font-size:11px;" onclick="setLexiconCatFilter('all')">全部 (${corrs.length})</button>
              ${cats.map(c => {
                const cnt = corrs.filter(x => x.category === c.id).length;
                return `<button type="button" class="scene-chip ${catFilter === c.id ? 'active' : ''}" style="height:24px;font-size:11px;" onclick="setLexiconCatFilter('${esc(c.id)}')">${esc(c.label)} (${cnt})</button>`;
              }).join('')}
            </div>

            <div class="stack-sm" style="max-height:420px;overflow-y:auto;gap:5px;">
              ${filteredCorrs.map(c => `
                <div class="qa-check-row" style="padding:6px 10px;">
                  <div class="row" style="gap:8px;min-width:0;">
                    <span class="mono" style="color:#b91c1c;text-decoration:line-through;font-size:12px;">${esc(c.wrong)}</span>
                    <span class="dim">→</span>
                    <span style="font-weight:700;color:#166534;font-size:12.5px;">${esc(c.right)}</span>
                    <span class="plan-stat-pill" style="padding:1px 6px;font-size:10px;">${esc(catLabelMap[c.category] || c.category)}</span>
                  </div>
                  <button type="button" class="icon-btn" title="删除规则" onclick="removeLexiconCorrection('${esc(c.wrong)}')">×</button>
                </div>
              `).join('')}
            </div>
          </section>

          <!-- Right: Zero-Split Protected Words -->
          <section class="card stack-md">
            <div class="row-between">
              <div>
                <div style="font-weight:700;font-size:14px;">字幕零拆词保护词库（DP 均衡断行）</div>
                <div class="muted" style="font-size:11.5px;">确保专业名词永远保持在同一行字幕内，绝不跨行腰斩</div>
              </div>
              <span class="pill-count mono">${pws.length} 词</span>
            </div>

            <div class="row" style="gap:8px;">
              <input id="lexProtectedInput" class="input" style="flex:1;" placeholder="输入新保护词按回车（如：水洗瑰夏、手打牛肉丸）" onkeydown="if(event.key==='Enter'){addProtectedWord(this.value);this.value='';}" />
              <button type="button" class="btn btn-primary btn-sm" onclick="const el=document.getElementById('lexProtectedInput');addProtectedWord(el.value);el.value='';">加入词库</button>
            </div>

            <div class="lex-chip-cloud">
              ${pws.map(w => `
                <span class="pub-tag-chip">
                  <span>${esc(w)}</span>
                  <button type="button" class="asset-sel-pill-x" title="移除" onclick="removeProtectedWord('${esc(w)}')">×</button>
                </span>
              `).join('')}
            </div>
          </section>
        </div>
      ` : `
        <!-- Audio Center: BGM + Loop Extractor + SFX -->
        <section class="card stack-md">
          <div class="row-between">
            <div>
              <div style="font-weight:700;font-size:14px;">纯伴奏 BGM 曲库（library/bgm）</div>
              <div class="muted" style="font-size:11.5px;">支持在线试听，并可直接绑定为「口播 V4」或「日常 Vlog V2」新建任务的默认配乐</div>
            </div>
            <span class="pill-count mono">${bgms.length} 首</span>
          </div>

          <div class="stack-sm">
            ${bgms.map(b => `
              <div class="audio-lib-row">
                <div style="min-width:210px;flex:1;">
                  <div style="font-weight:700;font-size:12.5px;">${esc(b.name)}</div>
                  <div class="row" style="gap:6px;margin-top:3px;flex-wrap:wrap;">
                    <span class="mono muted" style="font-size:11px;">${fmtTime(b.duration)} · ${b.size_mb} MB</span>
                    ${(b.bound_templates || []).map(tid => `<span class="deliv-badge bench" style="font-size:10px;">${esc(tid)} 默认</span>`).join('')}
                  </div>
                </div>
                <audio controls preload="none" style="height:32px;width:240px;" src="/api/media?path=${encodeURIComponent(b.rel_path)}"></audio>
                <div class="row" style="gap:5px;flex-shrink:0;">
                  <button type="button" class="btn btn-subtle btn-sm" onclick="bindTemplateDefaultBgmUi('koubo-review-v4','${esc(b.rel_path)}')">绑给口播 V4</button>
                  <button type="button" class="btn btn-subtle btn-sm" onclick="bindTemplateDefaultBgmUi('daily-vlog-v2','${esc(b.rel_path)}')">绑给 Vlog V2</button>
                </div>
              </div>
            `).join('')}
          </div>

          <div class="stack-sm" style="padding:12px;background:var(--subtle);border-radius:var(--r-md);border:1px solid var(--border);">
            <div style="font-weight:700;font-size:12.5px;">从已有音频/视频截取无缝循环 BGM（自动 25ms 渐变衔接 + 响度统一）</div>
            <div class="row" style="gap:8px;flex-wrap:wrap;">
              <select id="bgmExtPick" class="select" style="flex:2;min-width:210px;background:var(--surface);">
                <option value="">选择已有曲目或当前项目素材...</option>
                ${bgms.map(b => `<option value="${esc(b.rel_path)}">[伴奏] ${esc(b.name)} (${fmtTime(b.duration)})</option>`).join('')}
                ${(state.batchData?.clips || []).slice(0, 20).map(c => `<option value="${esc(c.rel_path)}">[当前素材] ${esc(c.filename)} (${fmtTime(c.duration)})</option>`).join('')}
              </select>
              <input id="bgmExtSrc" class="input" style="flex:1;min-width:150px;background:var(--surface);" placeholder="或手动填路径（可选）" />
              <label class="sku-score-cell"><span class="dim">从</span><input id="bgmExtStart" type="number" step="0.5" value="0" style="width:48px;" /><span class="dim">秒</span></label>
              <label class="sku-score-cell"><span class="dim">到</span><input id="bgmExtEnd" type="number" step="0.5" value="16" style="width:48px;" /><span class="dim">秒</span></label>
              <label class="sku-score-cell"><span class="dim">总长</span><input id="bgmExtDur" type="number" value="240" style="width:52px;" /><span class="dim">秒</span></label>
              <input id="bgmExtName" class="input" style="width:136px;background:var(--surface);" value="custom_loop_bgm" placeholder="保存名称" />
              <button type="button" class="btn btn-primary btn-sm" onclick="extractCleanBgmLoopUi()">生成循环伴奏</button>
            </div>
          </div>
        </section>

        <section class="card stack-md">
          <div class="row-between">
            <div>
              <div style="font-weight:700;font-size:14px;">分层音效库（library/sfx）</div>
              <div class="muted" style="font-size:11.5px;">点击任意音效卡片即可即时试听，动效引擎按事件类型自动匹配触发</div>
            </div>
            <span class="pill-count mono">${sfx.length} 组</span>
          </div>
          <div class="sfx-grid">
            ${sfx.map(s => `
              <button type="button" class="sfx-tile" onclick="playSfxPreview('${esc(s.rel_path)}')">
                <div class="row-between">
                  <span style="font-weight:700;font-size:12.5px;color:var(--ink);">${esc(s.label)}</span>
                  <span style="color:var(--accent);">${vcIcon('play', 12)}</span>
                </div>
                <div class="row-between" style="margin-top:4px;">
                  <span class="mono dim" style="font-size:10.5px;">${esc(s.name)}</span>
                  <span class="mono muted" style="font-size:10.5px;">${s.duration}s</span>
                </div>
              </button>
            `).join('')}
          </div>
        </section>
      `}
    </div>
  `;
}
