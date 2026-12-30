// 审片台「字幕精修」第 4 标签页 + 八维量化质检弹窗 + 缓存安全瘦身面板（零外链 · 零 Emoji）

function countCaptionChars(text) {
  return String(text || '').replace(/\s+/g, '').length;
}

function getEditableCaptionsList() {
  if (!state.bundle) return [];
  if (!Array.isArray(state.bundle.captions) || state.bundle.captions.length === 0) {
    const tCaps = state.timelineMap?.captions || [];
    if (tCaps.length > 0) {
      state.bundle.captions = tCaps.map(c => ({ ...c }));
    } else {
      state.bundle.captions = [];
    }
  }
  return state.bundle.captions;
}

function findCapIdxAt(t) {
  const caps = getEditableCaptionsList();
  for (let i = 0; i < caps.length; i++) {
    if (t >= Number(caps[i].start) - 0.08 && t <= Number(caps[i].end) + 0.12) {
      return i;
    }
  }
  return -1;
}

function syncActiveCaptionRowInDom(activeIdx) {
  if (state.viewMode !== 'project' || state.activeTab !== 'review') return;
  if ((state.reviewRightTab || 'effects') !== 'captions') return;
  const listEl = document.getElementById('reviewCaptionsList');
  if (!listEl) return;
  const focused = document.activeElement;
  const isTypingCap = focused && focused.classList && focused.classList.contains('cap-edit-input');
  listEl.querySelectorAll('.cap-cue-card').forEach(card => {
    const ci = Number(card.dataset.capIdx);
    const hit = ci === activeIdx;
    card.classList.toggle('active', hit);
    if (hit && !isTypingCap) {
      card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
  });
}

function setCaptionFilter(fid) {
  state.captionFilter = fid;
  const aside = document.querySelector('.comments-pane');
  if (aside && state.viewMode === 'project' && state.activeTab === 'review') {
    aside.innerHTML = renderReviewRightAsideInner();
  }
}

function onCaptionSearchInput(val) {
  state.captionQuery = val || '';
  const aside = document.querySelector('.comments-pane');
  if (aside && state.viewMode === 'project' && state.activeTab === 'review') {
    aside.innerHTML = renderReviewRightAsideInner();
    const inp = document.getElementById('captionSearchBox');
    if (inp) {
      inp.focus();
      const len = inp.value.length;
      try { inp.setSelectionRange(len, len); } catch (_) {}
    }
  }
}

function onCaptionInlineInput(idx, val) {
  const caps = getEditableCaptionsList();
  if (!caps[idx]) return;
  caps[idx].text = val;
  state.captionsDirty = true;
  if (state.timelineMap && Array.isArray(state.timelineMap.captions) && state.timelineMap.captions[idx]) {
    state.timelineMap.captions[idx].text = val;
  }
  const cnt = countCaptionChars(val);
  const badge = document.getElementById(`capLenBadge_${idx}`);
  if (badge) {
    badge.textContent = `${cnt}/12`;
    badge.className = `cap-len-badge mono ${cnt > 12 ? 'over' : 'ok'}`;
  }
  const saveBtn = document.getElementById('btnSaveCaptionsOnly');
  if (saveBtn) saveBtn.classList.add('btn-primary');
}

function splitLongCaptionCue(idx) {
  const caps = getEditableCaptionsList();
  const item = caps[idx];
  if (!item) return;
  const txt = String(item.text || '').trim();
  if (txt.length < 4) return;
  const mid = Math.ceil(txt.length / 2);
  const leftTxt = txt.slice(0, mid).trim();
  const rightTxt = txt.slice(mid).trim();
  const st = Number(item.start || 0);
  const ed = Math.max(st + 0.4, Number(item.end || st + 1.2));
  const midTime = Number(((st + ed) / 2).toFixed(2));
  const firstCue = { ...item, end: midTime, text: leftTxt };
  const secondCue = { ...item, start: midTime, end: ed, text: rightTxt };
  caps.splice(idx, 1, firstCue, secondCue);
  if (state.timelineMap && Array.isArray(state.timelineMap.captions)) {
    state.timelineMap.captions = caps.map(c => ({ ...c }));
  }
  state.captionsDirty = true;
  setReviewRightTab('captions');
  VCApi.toast('已按时间中点拆为两句短字幕', 'ok');
}

async function saveEditedCaptions(andRemux = false) {
  const caps = getEditableCaptionsList();
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/captions`, {
      captions: caps,
    });
    state.captionsDirty = false;
    if (andRemux) {
      VCApi.toast('字幕已保存，开始重烧成片预览...', 'ok');
      await quickRemux();
    } else {
      setReviewRightTab('captions');
      const learned = state.bundle?.learned_corrections || [];
      if (learned.length > 0) {
        const preview = learned.slice(0, 2).map(x => `${x.wrong}->${x.right}`).join('、');
        VCApi.toast(`已保存字幕，AI 已自动记住纠错（${preview}），后续视频自动生效`, 'ok');
      } else {
        VCApi.toast(`已保存 ${caps.length} 条字幕并同步更新 .ass 文件`, 'ok');
      }
    }
  } catch (err) {
    VCApi.toast(`保存字幕失败：${err.message}`, 'error');
  }
}

function renderReviewCaptionsPane() {
  const caps = getEditableCaptionsList();
  const cf = state.captionFilter || 'all';
  const q = String(state.captionQuery || '').trim().toLowerCase();
  const segs = state.timelineMap?.segments || [];
  const curSeg = segs[state.curSegIdx] || segs[0] || null;
  const overCnt = caps.filter(c => countCaptionChars(c.text) > 12).length;
  const activeCapIdx = findCapIdxAt(state.curTime);

  const indexed = caps.map((c, idx) => ({ c, idx }));
  const filtered = indexed.filter(({ c }) => {
    const cLen = countCaptionChars(c.text);
    if (cf === 'over12' && cLen <= 12) return false;
    if (cf === 'shot' && curSeg) {
      const st = Number(c.start || 0);
      if (st < curSeg.tl_start - 0.15 || st > curSeg.tl_end + 0.15) return false;
    }
    if (q && !String(c.text || '').toLowerCase().includes(q)) return false;
    return true;
  });

  return `
    <div class="comments-head" style="padding:10px 12px;flex-direction:column;align-items:stretch;gap:8px;">
      <div class="row-between" style="gap:6px;">
        <div class="scene-chips">
          ${[
            ['all', `全部 (${caps.length})`],
            ['shot', '当前镜'],
            ['over12', `超12字 (${overCnt})`],
          ].map(([fid, flbl]) => `
            <button type="button" class="scene-chip ${cf === fid ? 'active' : ''}" style="height:24px;padding:0 8px;font-size:11px;" onclick="setCaptionFilter('${fid}')">${flbl}</button>
          `).join('')}
        </div>
        <button type="button" class="btn btn-subtle btn-sm" style="padding:2px 8px;font-size:11px;" onclick="quickRunAsr()" title="使用 FunASR 重新识别口播字幕">重跑识别</button>
      </div>
      <input
        id="captionSearchBox"
        class="input"
        style="height:29px;padding:4px 9px;font-size:12px;"
        type="search"
        placeholder="搜索台词或同音错字..."
        value="${esc(state.captionQuery || '')}"
        oninput="onCaptionSearchInput(this.value)"
      />
    </div>

    <div id="reviewCaptionsList" class="comments-list" style="padding:10px 12px;gap:7px;">
      ${caps.length === 0 ? `
        <div class="muted" style="text-align:center;padding:44px 16px;font-size:12.5px;line-height:1.75;">
          当前项目还没有字幕数据。<br/>可点击右上角「重跑识别」自动提取逐句时间轴字幕。
        </div>
      ` : (filtered.length === 0 ? `
        <div class="muted" style="text-align:center;padding:36px 12px;">没有匹配的字幕行</div>
      ` : filtered.map(({ c, idx }) => {
        const cLen = countCaptionChars(c.text);
        const isOver = cLen > 12;
        const isAct = idx === activeCapIdx;
        return `
          <div class="cap-cue-card ${isAct ? 'active' : ''}" data-cap-idx="${idx}">
            <div class="row-between" style="gap:6px;">
              <button type="button" class="ts-btn mono" onclick="seekReview(${Number(c.start || 0)}, true)" title="跳到该句试听">
                ${vcIcon('play', 9)} ${fmtTimeExact(c.start)} - ${fmtTimeExact(c.end)}
              </button>
              <div class="row" style="gap:5px;">
                ${isOver ? `<button type="button" class="btn btn-subtle btn-sm" style="padding:1px 6px;font-size:10px;" onclick="splitLongCaptionCue(${idx})">拆成两句</button>` : ''}
                <span id="capLenBadge_${idx}" class="cap-len-badge mono ${isOver ? 'over' : 'ok'}">${cLen}/12</span>
              </div>
            </div>
            <input
              class="input cap-edit-input"
              value="${esc(c.text || '')}"
              placeholder="输入精修字幕（单行建议 <= 12 字）"
              onfocus="seekReview(${Number(c.start || 0)}, false)"
              oninput="onCaptionInlineInput(${idx}, this.value)"
            />
          </div>
        `;
      }).join(''))}
    </div>

    <div class="shot-eff-footer">
      ${state.captionsDirty ? `<div class="dirty-remux-hint">字幕已修改，保存后可一键重烧预览核对画面</div>` : ''}
      <div class="row" style="gap:8px;">
        <button id="btnSaveCaptionsOnly" type="button" class="btn ${state.captionsDirty ? 'btn-primary' : 'btn-subtle'} btn-sm" style="flex:1;" onclick="saveEditedCaptions(false)">
          ${vcIcon('save', 12)} 保存字幕
        </button>
        <button type="button" class="btn btn-ghost btn-sm" style="flex:1;" onclick="saveEditedCaptions(true)" ${!state.bundle?.project?.base_mp4_rel && !state.bundle?.project?.final_mp4_rel ? 'disabled' : ''}>
          保存并重烧预览
        </button>
      </div>
    </div>
  `;
}

// ---------------- 8-DIMENSION AUTOMATED QA GATE MODAL ----------------

async function openQaGateModal(fast = true) {
  if (!state.projectId) return;
  openModal('成片八维量化质检（QA Gate）', `
    <div class="muted" style="text-align:center;padding:32px 12px;">
      正在对当前成片执行${fast ? '快速五维' : '全量八维（含 LUFS 真峰值与亮度防爆）'}检测...
    </div>
  `);
  try {
    const res = await VCApi.get(`/api/projects/${encodeURIComponent(state.projectId)}/qa-gate?fast=${fast ? 1 : 0}`);
    const checks = res.checks || [];
    const hasSubIssue = checks.some(c => (c.id === 'subtitle_len' || c.id === 'subtitle_typos') && !c.ok);
    openModal('成片八维量化质检（QA Gate）', `
      <div class="stack-md">
        <div class="qa-score-banner ${res.passed ? 'ok' : 'warn'}">
          <div>
            <div style="font-size:15px;font-weight:700;">
              ${res.passed ? '全部达标 · 可正式交付' : '存在待优化项 · 建议精修后交付'}
            </div>
            <div class="mono" style="font-size:11.5px;opacity:0.86;margin-top:2px;">${esc(res.video_rel || '')}</div>
          </div>
          <div class="mono" style="font-size:24px;font-weight:800;">${res.score}<span style="font-size:12px;font-weight:600;"> / 100</span></div>
        </div>

        <div class="stack-sm" style="gap:6px;">
          ${checks.map(c => `
            <div class="qa-check-row">
              <div class="row" style="gap:8px;min-width:0;">
                <span class="pub-dot ${c.ok ? 'ok' : 'error'}"></span>
                <span style="font-size:12.5px;font-weight:600;">${esc(c.label)}</span>
              </div>
              <span class="mono ${c.ok ? 'muted' : ''}" style="font-size:11.5px;${c.ok ? '' : 'color:#b91c1c;font-weight:700;'}">${esc(c.value)}</span>
            </div>
          `).join('')}
        </div>

        <div class="row-between" style="padding-top:6px;border-top:1px solid var(--border);">
          <div class="row" style="gap:6px;">
            ${fast ? `
              <button type="button" class="btn btn-subtle btn-sm" onclick="openQaGateModal(false)">
                运行深度八维检测（含响度/防过曝/防卡顿）
              </button>
            ` : '<span class="dim" style="font-size:11.5px;">已完成全部 8 项音画硬指标扫描</span>'}
          </div>
          <div class="row" style="gap:6px;">
            ${hasSubIssue ? `
              <button type="button" class="btn btn-primary btn-sm" onclick="closeModal();setReviewRightTab('captions');">
                去字幕栏修正
              </button>
            ` : ''}
            <button type="button" class="btn btn-ghost btn-sm" onclick="closeModal()">关闭</button>
          </div>
        </div>
      </div>
    `);
  } catch (err) {
    openModal('成片八维量化质检（QA Gate）', `
      <div class="pub-compliance error">${esc(err.message)}</div>
    `);
  }
}

// ---------------- SAFE INTERMEDIATE CACHE CLEANER MODAL ----------------

async function openCacheCleanerModal(keepRecent = 2) {
  openModal('中间渲染缓存安全瘦身', `
    <div class="muted" style="text-align:center;padding:28px 12px;">正在扫描历史项目可释放的中间缓存...</div>
  `);
  try {
    const res = await VCApi.get(`/api/clean-cache?keep_recent=${Number(keepRecent)}`);
    renderCacheCleanerModalBody(res);
  } catch (err) {
    openModal('中间渲染缓存安全瘦身', `<div class="pub-compliance error">${esc(err.message)}</div>`);
  }
}

function renderCacheCleanerModalBody(res) {
  const kr = Number(res.keep_recent ?? 2);
  const byProj = res.by_project || [];
  openModal('中间渲染缓存安全瘦身', `
    <div class="stack-md">
      <div class="pub-compliance ok">
        100% 永久保护所有正式成片、720p 预览片、封面图、剧本/字幕 JSON、故事大纲与特效资产库样片；仅清理已定稿历史老项目的无损贴片块与单镜切片缓存。
      </div>

      <div class="row-between" style="padding:10px 12px;background:var(--subtle);border-radius:var(--r-md);">
        <div>
          <div style="font-size:12.5px;font-weight:600;">保留最近活跃项目完整分块缓存</div>
          <div class="dim" style="font-size:11px;">当前保护：${esc((res.kept_recent_projects || []).join('、') || '无')}</div>
        </div>
        <select class="select" style="width:116px;" onchange="openCacheCleanerModal(this.value)">
          ${[1, 2, 3, 5].map(n => `<option value="${n}" ${n === kr ? 'selected' : ''}>最近 ${n} 个项目</option>`).join('')}
        </select>
      </div>

      <div class="qa-score-banner ${res.file_count > 0 ? 'warn' : 'ok'}">
        <div>
          <div style="font-size:14px;font-weight:700;">
            ${res.file_count > 0 ? `可安全释放 ${res.reclaimed_gb} GB 磁盘空间` : '工作区非常干净，暂无冗余历史缓存'}
          </div>
          <div class="mono" style="font-size:11.5px;opacity:0.85;">共检测到 ${res.file_count} 个可再生中间缓存文件</div>
        </div>
        <div class="mono" style="font-size:20px;font-weight:800;">${res.reclaimed_gb} GB</div>
      </div>

      ${byProj.length > 0 ? `
        <div class="stack-sm" style="max-height:200px;overflow-y:auto;gap:5px;">
          ${byProj.map(p => `
            <div class="qa-check-row">
              <span class="mono" style="font-size:12px;font-weight:600;">${esc(p.project)}</span>
              <span class="mono muted" style="font-size:11.5px;">${p.files} 个缓存文件 · ${p.size_mb} MB</span>
            </div>
          `).join('')}
        </div>
      ` : ''}

      <div class="row-between" style="padding-top:6px;border-top:1px solid var(--border);">
        <span class="dim" style="font-size:11px;">清理后如需重改老项目，引擎会自动按需重建缓存</span>
        <div class="row" style="gap:8px;">
          <button type="button" class="btn btn-ghost btn-sm" onclick="closeModal()">关闭</button>
          <button type="button" class="btn btn-primary btn-sm" onclick="executeCacheClean(${kr})" ${res.file_count === 0 ? 'disabled' : ''}>
            ${vcIcon('trash', 12)} 一键安全释放
          </button>
        </div>
      </div>
    </div>
  `);
}

async function executeCacheClean(keepRecent) {
  try {
    const res = await VCApi.post('/api/clean-cache', {
      keep_recent: Number(keepRecent),
      dry_run: false,
    });
    VCApi.toast(`已安全释放 ${res.reclaimed_gb} GB（共清理 ${res.file_count} 个中间缓存文件）`, 'ok');
    openCacheCleanerModal(keepRecent);
  } catch (err) {
    VCApi.toast(`清理失败：${err.message}`, 'error');
  }
}
