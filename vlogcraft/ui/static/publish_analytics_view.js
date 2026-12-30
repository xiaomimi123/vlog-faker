// 全局视图：发布排期日历与爆款复盘看板 + 一键「一鱼多吃」高光切片器（零外链 · 零 Emoji）

const TRACK_PLAT_LABELS = { douyin: '抖音', xiaohongshu: '小红书', shipinhao: '视频号' };
const TRACK_STATUS_LABELS = { draft: '待发', scheduled: '已排期', published: '已发布' };

async function openPublishBoardView(forceRefresh = false) {
  state.viewMode = 'publish';
  renderAll();
  if (!state.publishBoardData || forceRefresh) {
    try {
      state.publishBoardData = await VCApi.get('/api/publish-board');
      renderAll();
      if (forceRefresh) VCApi.toast('已刷新发布排期与复盘数据', 'ok');
    } catch (err) {
      VCApi.toast(`加载发布看板失败：${err.message}`, 'error');
    }
  }
}

function setPublishBoardTab(tab) {
  state.publishBoardTab = tab;
  renderView();
}

async function copyDirectorInsightsPrompt() {
  const txt = state.publishBoardData?.insights_prompt || '';
  if (!txt) return;
  await VCApi.copyText(txt);
  VCApi.toast('已复制本账号复盘洞察，可直接粘贴给 AI 导演作为下期选题参考', 'ok');
}

function openPublishTrackerEditModal(relPath) {
  const row = (state.publishBoardData?.items || []).find(x => x.rel_path === relPath);
  if (!row) return;
  window.__PT_CTX__ = {
    relPath,
    title: row.title,
    hook_note: row.hook_note || row.title,
    platforms: JSON.parse(JSON.stringify(row.platforms || {})),
  };
  renderPublishTrackerModalBody();
}

function renderPublishTrackerModalBody() {
  const ctx = window.__PT_CTX__;
  if (!ctx) return;
  const html = `
    <div class="stack-md" style="gap:11px;">
      <div class="muted truncate" style="font-size:12px;">成片：${esc(ctx.title)}</div>
      <div>
        <label class="label">开场钩子 / 复盘标题标签</label>
        <input class="input" value="${esc(ctx.hook_note)}" placeholder="记录这条片子的核心开场钩子，用于爆款复盘归因" oninput="window.__PT_CTX__.hook_note=this.value" />
      </div>

      ${['douyin', 'xiaohongshu', 'shipinhao'].map(pk => {
        const pd = ctx.platforms[pk] || {};
        return `
          <div class="sku-row-card" style="gap:8px;">
            <div class="row-between">
              <span style="font-weight:700;font-size:12.5px;">${TRACK_PLAT_LABELS[pk]}</span>
              <div class="row" style="gap:6px;">
                <select class="select" style="width:94px;padding:3px 6px;font-size:11.5px;" onchange="window.__PT_CTX__.platforms['${pk}'].status=this.value">
                  ${['draft', 'scheduled', 'published'].map(st => `<option value="${st}" ${pd.status === st ? 'selected' : ''}>${TRACK_STATUS_LABELS[st]}</option>`).join('')}
                </select>
                <input class="input mono" style="width:132px;padding:3px 7px;font-size:11.5px;" type="date" value="${esc(pd.publish_date || '')}" onchange="window.__PT_CTX__.platforms['${pk}'].publish_date=this.value" />
              </div>
            </div>
            <div class="row" style="gap:6px;flex-wrap:wrap;">
              <label class="sku-score-cell"><span class="dim">播放</span><input type="number" min="0" style="width:72px;" value="${pd.views || 0}" onchange="window.__PT_CTX__.platforms['${pk}'].views=Number(this.value)||0" /></label>
              <label class="sku-score-cell"><span class="dim">完播%</span><input type="number" min="0" max="100" step="0.1" style="width:58px;" value="${pd.completion_rate || 0}" onchange="window.__PT_CTX__.platforms['${pk}'].completion_rate=Number(this.value)||0" /></label>
              <label class="sku-score-cell"><span class="dim">点赞</span><input type="number" min="0" style="width:58px;" value="${pd.likes || 0}" onchange="window.__PT_CTX__.platforms['${pk}'].likes=Number(this.value)||0" /></label>
              <label class="sku-score-cell"><span class="dim">收藏</span><input type="number" min="0" style="width:58px;" value="${pd.saves || 0}" onchange="window.__PT_CTX__.platforms['${pk}'].saves=Number(this.value)||0" /></label>
              <label class="sku-score-cell"><span class="dim">评论</span><input type="number" min="0" style="width:54px;" value="${pd.comments || 0}" onchange="window.__PT_CTX__.platforms['${pk}'].comments=Number(this.value)||0" /></label>
            </div>
            <input class="input" style="padding:4px 8px;font-size:11.5px;" value="${esc(pd.url || '')}" placeholder="粘贴平台作品链接（可选）" oninput="window.__PT_CTX__.platforms['${pk}'].url=this.value" />
          </div>
        `;
      }).join('')}

      <div class="row-between" style="padding-top:4px;">
        <span class="dim" style="font-size:11px;">保存后将自动更新排期日历与账号爆款复盘洞察</span>
        <button type="button" class="btn btn-primary btn-sm" onclick="savePublishTrackerModal()">保存排期与数据</button>
      </div>
    </div>
  `;
  openModal('三平台排期与流量复盘录入', html);
}

async function savePublishTrackerModal() {
  const ctx = window.__PT_CTX__;
  if (!ctx) return;
  try {
    state.publishBoardData = await VCApi.post('/api/publish-board/entry', {
      rel_path: ctx.relPath,
      hook_note: ctx.hook_note,
      platforms: ctx.platforms,
    });
    closeModal();
    renderAll();
    VCApi.toast('已保存三平台排期与复盘数据', 'ok');
  } catch (err) {
    VCApi.toast(`保存失败：${err.message}`, 'error');
  }
}

function renderPublishCalendarHtml(events) {
  const ym = state.publishCalMonth || new Date().toISOString().slice(0, 7);
  const [yStr, mStr] = ym.split('-');
  const year = Number(yStr);
  const month = Number(mStr);
  const firstDow = new Date(year, month - 1, 1).getDay();
  const daysInMonth = new Date(year, month, 0).getDate();

  const evByDay = new Map();
  (events || []).forEach(ev => {
    if (String(ev.date || '').startsWith(ym)) {
      const d = Number(ev.date.slice(8, 10));
      if (!evByDay.has(d)) evByDay.set(d, []);
      evByDay.get(d).push(ev);
    }
  });

  const shiftMonth = (delta) => {
    const dt = new Date(year, month - 1 + delta, 1);
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}`;
  };

  const cells = [];
  for (let i = 0; i < firstDow; i++) cells.push(`<div class="cal-cell empty"></div>`);
  for (let d = 1; d <= daysInMonth; d++) {
    const evs = evByDay.get(d) || [];
    cells.push(`
      <div class="cal-cell">
        <div class="cal-day-num mono">${d}</div>
        <div class="stack-sm" style="gap:3px;">
          ${evs.map(ev => `
            <button type="button" class="cal-ev-pill ${ev.status}" onclick="openPublishTrackerEditModal('${esc(ev.rel_path)}')" title="${esc(ev.title)}">
              <span>${TRACK_PLAT_LABELS[ev.platform] || ev.platform}</span>
              <span class="truncate">${esc(ev.title)}</span>
            </button>
          `).join('')}
        </div>
      </div>
    `);
  }

  return `
    <section class="card stack-md">
      <div class="row-between">
        <div class="row" style="gap:8px;">
          <button type="button" class="btn btn-subtle btn-sm" onclick="state.publishCalMonth='${shiftMonth(-1)}';renderView()">上月</button>
          <span class="mono" style="font-weight:700;font-size:14px;">${esc(ym)} 发布排期日历</span>
          <button type="button" class="btn btn-subtle btn-sm" onclick="state.publishCalMonth='${shiftMonth(1)}';renderView()">下月</button>
        </div>
        <span class="dim" style="font-size:11.5px;">点击任意条目可编辑排期或录入播放数据</span>
      </div>
      <div class="cal-weekdays">
        ${['日', '一', '二', '三', '四', '五', '六'].map(w => `<div>周${w}</div>`).join('')}
      </div>
      <div class="cal-grid">${cells.join('')}</div>
    </section>
  `;
}

function renderPublishBoardView() {
  const data = state.publishBoardData;
  if (!data) {
    return `<div class="container-lg" style="padding:60px 0;text-align:center;"><div class="muted">正在汇总全量成片发布排期与复盘数据...</div></div>`;
  }
  const s = data.summary || {};
  const cats = data.category_breakdown || [];
  const items = data.items || [];
  const sub = state.publishBoardTab || 'list';

  return `
    <div class="container-lg stack-lg">
      ${typeof renderGuideStripHtml === 'function' ? renderGuideStripHtml('publish', '发布排期与复盘看板怎么用？（管住三平台发布 + 让 AI 越剪越懂流量）', [
        '在下方列表点任意成片的「录数据」，勾选抖音/小红书/视频号发布日期，发完后填入播放与完播率',
        '切到「月历排期视图」可一眼看清整月每天发了哪条片、还有哪条没排期',
        '点「切短视频」可一键把长测评裁成 30-45 秒引流切片；点「复制爆款规律」喂给 AI 写下期脚本',
      ], items.length ? `<button type="button" class="btn btn-primary btn-sm" style="padding:2px 9px;font-size:11px;" onclick="openPublishTrackerEditModal('${esc(items[0].rel_path)}')">给最新成片排期 / 录数据</button>` : '') : ''}
      <div class="deliv-stats">
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.total_finals ?? 0}</div><div class="deliv-stat-lbl">正式成片总数</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.published_slots ?? 0}</div><div class="deliv-stat-lbl">三平台已发布</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.scheduled_slots ?? 0}</div><div class="deliv-stat-lbl">已排期待发</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${(s.total_views || 0).toLocaleString()}</div><div class="deliv-stat-lbl">累计记录播放</div></div>
        <div class="deliv-stat"><div class="deliv-stat-val mono">${s.avg_completion_rate ?? 0}%</div><div class="deliv-stat-lbl">平均完播率</div></div>
      </div>

      <!-- Category & Hook Insights Card -->
      <section class="card stack-sm" style="padding:14px 16px;">
        <div class="row-between" style="flex-wrap:wrap;gap:8px;">
          <div class="row" style="gap:10px;flex-wrap:wrap;">
            <span style="font-weight:700;font-size:13.5px;">品类复盘对比与高转化洞察</span>
            ${cats.map(c => `
              <span class="plan-stat-pill">
                ${esc(c.label)} <strong>${c.count}</strong> 部 · 均播 <strong class="mono">${(c.avg_views || 0).toLocaleString()}</strong> · 完播 <strong class="mono">${c.avg_completion_rate}%</strong>
              </span>
            `).join('')}
          </div>
          <button type="button" class="btn btn-primary btn-sm" onclick="copyDirectorInsightsPrompt()">${vcIcon('copy', 12)} 复制爆款规律给 AI 导演</button>
        </div>
      </section>

      <div class="row-between">
        <div class="scene-chips">
          <button type="button" class="scene-chip ${sub === 'list' ? 'active' : ''}" onclick="setPublishBoardTab('list')">三平台状态与数据台账 (${items.length})</button>
          <button type="button" class="scene-chip ${sub === 'calendar' ? 'active' : ''}" onclick="setPublishBoardTab('calendar')">月历排期视图 (${(data.calendar_events || []).length})</button>
        </div>
        <span class="dim" style="font-size:11.5px;">点击任意成片可录入排期/播放数据，或一键导出 30-50s 引流高光切片</span>
      </div>

      ${sub === 'calendar' ? renderPublishCalendarHtml(data.calendar_events || []) : `
        <div class="stack-sm">
          ${items.map(it => `
            <div class="pub-board-row">
              <div style="flex:1;min-width:220px;">
                <div class="row" style="gap:6px;flex-wrap:wrap;">
                  <span class="mono dim" style="font-size:11px;">${esc(it.date)}</span>
                  <span class="deliv-badge ${it.category === 'vlog' ? 'vlog' : 'koubo'}">${esc(it.category_label)}</span>
                  <span style="font-weight:700;font-size:13px;">${esc(it.title)}</span>
                </div>
                <div class="muted truncate" style="font-size:11.5px;margin-top:3px;">
                  钩子：${esc(it.hook_note)} · 时长 ${fmtTime(it.duration)}
                  ${it.total_views > 0 ? ` · 播放 ${it.total_views.toLocaleString()} · 完播 ${it.avg_completion_rate}% · 互动 ${it.total_engagement}` : ''}
                </div>
              </div>

              <div class="row" style="gap:6px;flex-wrap:wrap;">
                ${['douyin', 'xiaohongshu', 'shipinhao'].map(pk => {
                  const pe = it.platforms?.[pk] || { status: 'draft' };
                  const dotCls = pe.status === 'published' ? 'ok' : (pe.status === 'scheduled' ? 'warn' : '');
                  return `
                    <button type="button" class="pub-pill" onclick="openPublishTrackerEditModal('${esc(it.rel_path)}')" title="点击修改${TRACK_PLAT_LABELS[pk]}排期或录入数据">
                      <span class="pub-dot ${dotCls}"></span>
                      <span>${TRACK_PLAT_LABELS[pk]}·${TRACK_STATUS_LABELS[pe.status] || '待发'}</span>
                    </button>
                  `;
                }).join('')}
              </div>

              <div class="row" style="gap:6px;flex-shrink:0;">
                <button type="button" class="btn btn-subtle btn-sm" onclick="openPublishTrackerEditModal('${esc(it.rel_path)}')">录数据</button>
                ${it.project_dir ? `
                  <button type="button" class="btn btn-ghost btn-sm" onclick="openShortsClipperModal('${esc(it.project_dir)}')">
                    ${vcIcon('scissors', 12)} 切短视频${it.shorts_count ? ` (${it.shorts_count})` : ''}
                  </button>
                ` : ''}
              </div>
            </div>
          `).join('')}
        </div>
      `}
    </div>
  `;
}

// ---------------- ONE-CLICK HIGHLIGHT SHORTS CLIPPER MODAL ----------------

async function openShortsClipperModal(projectId) {
  const pid = projectId || state.projectId;
  if (!pid) return;
  openModal('一鱼多吃 · 高光引流切片器', `<div class="muted" style="text-align:center;padding:36px;">正在分析分镜动效密度并推荐 3 条黄金短视频切片...</div>`);
  try {
    const res = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}/shorts`);
    window.__SHORTS_CTX__ = res;
    renderShortsClipperModal();
  } catch (err) {
    openModal('一鱼多吃 · 高光引流切片器', `<div class="pub-compliance error">${esc(err.message)}</div>`);
  }
}

function renderShortsClipperModal() {
  const ctx = window.__SHORTS_CTX__;
  if (!ctx) return;
  const props = ctx.proposals || [];
  const existing = ctx.existing_shorts || [];

  const html = `
    <div class="stack-md" style="gap:11px;">
      <div class="row-between">
        <span class="muted truncate" style="font-size:12px;">源成片：${esc(ctx.title)}（总长 ${fmtTime(ctx.duration)}）</span>
        <span class="pill-count mono">已产出 ${existing.length} 条切片</span>
      </div>

      <div class="stack-sm">
        <div style="font-weight:700;font-size:12.5px;">智能推荐高光切片方案（可直接微调起止秒数一键导出）</div>
        ${props.map((p, idx) => `
          <div class="sku-row-card">
            <div class="row-between" style="gap:8px;">
              <input id="shortTitle_${idx}" class="input" style="flex:1;padding:4px 8px;font-size:12px;font-weight:600;" value="${esc(p.title)}" />
              <div class="row" style="gap:5px;flex-shrink:0;">
                <input id="shortStart_${idx}" class="input mono" style="width:68px;padding:4px 6px;font-size:11.5px;" type="number" step="0.5" value="${p.start_s}" />
                <span class="dim">s -</span>
                <input id="shortEnd_${idx}" class="input mono" style="width:68px;padding:4px 6px;font-size:11.5px;" type="number" step="0.5" value="${p.end_s}" />
                <span class="dim">s</span>
                <button type="button" class="btn btn-primary btn-sm" onclick="exportOneShortProposal(${idx})">${vcIcon('scissors', 12)} 导出切片</button>
              </div>
            </div>
            <div class="muted" style="font-size:11px;">${esc(p.reason)}</div>
          </div>
        `).join('')}
      </div>

      ${existing.length > 0 ? `
        <div class="stack-sm" style="padding-top:6px;border-top:1px solid var(--border);">
          <div style="font-weight:700;font-size:12.5px;">已导出的衍生短视频切片（output/${esc(ctx.project_id)}/shorts）</div>
          ${existing.map(sh => `
            <div class="qa-check-row">
              <div class="row" style="gap:8px;min-width:0;">
                <span class="mono truncate" style="font-size:12px;font-weight:600;">${esc(sh.filename)}</span>
                <span class="dim mono" style="font-size:11px;">${fmtTime(sh.duration)} · ${sh.size_mb} MB</span>
              </div>
              <div class="row" style="gap:6px;flex-shrink:0;">
                <button type="button" class="btn btn-subtle btn-sm" onclick="openVideoModal('${esc(sh.filename)}','${esc(sh.rel_path)}')">${vcIcon('play', 11)} 预览</button>
                <a class="btn btn-ghost btn-sm" href="/api/media?path=${encodeURIComponent(sh.rel_path)}&download=1" download="${esc(sh.filename)}">下载</a>
              </div>
            </div>
          `).join('')}
        </div>
      ` : ''}
    </div>
  `;
  openModal('一鱼多吃 · 高光引流切片器', html);
}

async function exportOneShortProposal(idx) {
  const ctx = window.__SHORTS_CTX__;
  if (!ctx) return;
  const title = (document.getElementById(`shortTitle_${idx}`)?.value || `short_${idx + 1}`).trim();
  const startS = Number(document.getElementById(`shortStart_${idx}`)?.value || 0);
  const endS = Number(document.getElementById(`shortEnd_${idx}`)?.value || 35);
  try {
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(ctx.project_id)}/shorts/export`, {
      title,
      start_s: startS,
      end_s: endS,
      video_rel: ctx.video_rel,
    });
    setBgStatus(true, `正在导出切片：${title}...`);
    VCApi.toast(`已开始后台导出切片：${title}`, 'ok');
    VCApi.pollTask(
      res.task.id,
      t => setBgStatus(true, `${t.step || '切片导出中'} ${t.progress || 0}%`),
      async () => {
        setBgStatus(false, '后台空闲');
        VCApi.toast(`高光切片「${title}」导出完成！`, 'ok');
        await openShortsClipperModal(ctx.project_id);
      },
      t => {
        setBgStatus(false, '后台空闲');
        VCApi.toast(`切片失败：${t.error || '未知错误'}`, 'error');
      }
    );
  } catch (err) {
    VCApi.toast(`启动切片失败：${err.message}`, 'error');
  }
}
