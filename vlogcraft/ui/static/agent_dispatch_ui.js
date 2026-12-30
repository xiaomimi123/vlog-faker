// 审片台「一键派单给 AI 导演」与会话状态实时轮询模块（Sidecar agentapi + ConversationService · 零外链 · 零 Emoji）

let __agentPollTimer = null;

function stopAgentDispatchPolling() {
  if (__agentPollTimer) {
    clearInterval(__agentPollTimer);
    __agentPollTimer = null;
  }
}

function refreshReviewCommentsPaneOnly() {
  if (state.viewMode === 'project' && state.activeTab === 'review') {
    const aside = document.querySelector('.comments-pane');
    if (aside) {
      aside.innerHTML = renderReviewRightAsideInner();
      return;
    }
  }
  renderView();
}

async function syncAgentDispatchStatus(projectId, opts = {}) {
  const pid = projectId || state.projectId;
  if (!pid) return null;
  try {
    const st = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}/reviews/agent-status`);
    if (pid !== state.projectId) return st;
    state.agentDispatch = st;
    state.agentBridge = st.bridge || state.agentBridge;

    if (st.status === 'running') {
      setBgStatus(true, `AI 导演改片中 (${st.resolved_note_count || 0}/${st.note_count || 0})...`);
      ensureAgentDispatchPolling();
    } else {
      stopAgentDispatchPolling();
      if (!state.activeTask) {
        setBgStatus(false, '后台空闲');
      }
      if (st.just_completed) {
        VCApi.toast('AI 导演已完成本轮审稿精修，正在加载最新成片...', 'ok');
        await reloadProjectAfterAgentEdit(st.result_video_rel || '');
        return st;
      }
    }

    if (opts.rerenderPane && (state.reviewRightTab || 'effects') === 'comments') {
      refreshReviewCommentsPaneOnly();
    }
    return st;
  } catch (_) {
    return null;
  }
}

function ensureAgentDispatchPolling() {
  if (__agentPollTimer) return;
  __agentPollTimer = setInterval(async () => {
    if (!state.projectId || state.agentDispatch?.status !== 'running') {
      stopAgentDispatchPolling();
      return;
    }
    const prevSummary = state.agentDispatch?.last_summary || '';
    const prevResolved = state.agentDispatch?.resolved_note_count || 0;
    const st = await syncAgentDispatchStatus(state.projectId, { rerenderPane: false });
    if (!st) return;
    if (
      st.status !== 'running'
      || st.last_summary !== prevSummary
      || (st.resolved_note_count || 0) !== prevResolved
    ) {
      if ((state.reviewRightTab || 'effects') === 'comments') {
        refreshReviewCommentsPaneOnly();
      }
    }
  }, 2600);
}

async function reloadProjectAfterAgentEdit(preferredVideoRel = '') {
  if (!state.projectId) return;
  const pid = state.projectId;
  state.bundle = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}`);
  state.timelineMap = await VCApi.get(`/api/projects/${encodeURIComponent(pid)}/timeline-map`).catch(() => state.timelineMap);
  state.workspace = await VCApi.get('/api/workspace').catch(() => state.workspace);
  const vers = state.bundle.versions || [];
  state.activeVideoRel = preferredVideoRel
    || state.bundle.project.final_mp4_rel
    || vers[0]?.rel_path
    || state.bundle.project.base_mp4_rel
    || state.activeVideoRel;
  renderAll();
}

function setAgentDispatchModel(model) {
  state.agentDispatchModel = model === 'flash' ? 'flash' : 'pro';
  refreshReviewCommentsPaneOnly();
}

function toggleAgentReuseConv(checked) {
  state.agentReuseConv = Boolean(checked);
}

async function copyAgentConversationLink(convId) {
  if (!convId) return;
  await VCApi.copyText(`conversation://${convId}`);
  VCApi.toast('已复制会话标识，可在对话列表中定位查看实时轨迹', 'ok');
}

async function dispatchReviewsToAgent(opts = {}) {
  if (!state.projectId) return;
  const reviews = state.bundle?.reviews || [];
  const openCnt = reviews.filter(r => r.status !== 'resolved').length;
  if (openCnt === 0 && !opts.extraInstruction) {
    VCApi.toast('当前没有待改的审稿意见，请先输入意见', 'error');
    return;
  }
  try {
    setBgStatus(true, '正在向智能体派发修改指令...');
    const res = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/reviews/dispatch`, {
      model: state.agentDispatchModel || 'pro',
      reuse_conversation: state.agentReuseConv !== false,
      force: Boolean(opts.force),
      extra_instruction: opts.extraInstruction || '',
    });
    state.agentDispatch = res;
    state.agentBridge = res.bridge || state.agentBridge;
    setBgStatus(true, `AI 导演改片中 (0/${res.note_count || openCnt})...`);
    ensureAgentDispatchPolling();
    refreshReviewCommentsPaneOnly();
    const modeMsg = res.invoke_mode === 'send-message'
      ? `已续接原智能体会话追加 ${res.note_count} 条修改指令`
      : `已发起智能体改片会话（共 ${res.note_count} 条意见）`;
    VCApi.toast(modeMsg, 'ok');
  } catch (err) {
    setBgStatus(false, '后台空闲');
    VCApi.toast(`派单失败：${err.message}`, 'error');
  }
}

async function submitAndDispatchReview() {
  const text = (state.draft.comment || '').trim();
  if (text) {
    const ok = await submitReview({ silentToast: true, skipDispatch: true });
    if (!ok) return;
  }
  await dispatchReviewsToAgent();
}

function renderAgentDispatchBoxHtml(openCnt) {
  const dp = state.agentDispatch || state.bundle?.agent_dispatch || { status: 'idle' };
  const br = dp.bridge || state.agentBridge || { ready: true, driver: 'conversation_service', supports_multi_turn: false };
  const isRunning = dp.status === 'running';
  const model = state.agentDispatchModel || 'pro';
  const hasPrevConv = Boolean(dp.conversation_id);
  const canMultiTurn = Boolean(br.supports_multi_turn && hasPrevConv);

  const bridgeDotCls = br.ready ? (br.driver === 'agentapi' ? 'ok' : 'ok') : 'warn';
  const bridgeShort = br.driver === 'agentapi'
    ? 'Sidecar 多轮直连'
    : (br.ready ? '本地智能体直连' : '待启用 Sidecar');

  return `
    <div class="agent-dispatch-panel">
      <div class="row-between" style="gap:6px;">
        <div class="row" style="gap:6px;min-width:0;">
          <span class="pub-dot ${bridgeDotCls}"></span>
          <span style="font-size:11.5px;font-weight:700;color:var(--ink);">${esc(bridgeShort)}</span>
          <div class="agent-model-pills">
            <button type="button" class="agent-mpill ${model === 'pro' ? 'active' : ''}" onclick="setAgentDispatchModel('pro')" title="复杂切口/打码/重排剧本推荐使用 Pro">Pro 精修</button>
            <button type="button" class="agent-mpill ${model === 'flash' ? 'active' : ''}" onclick="setAgentDispatchModel('flash')" title="轻量快速调整使用 Flash">Flash 快改</button>
          </div>
        </div>
        ${canMultiTurn ? `
          <label class="row" style="gap:4px;font-size:11px;color:var(--muted);cursor:pointer;flex-shrink:0;" title="勾选后通过 agentapi send-message 发往同一个改片会话，保留上下文记忆">
            <input type="checkbox" ${state.agentReuseConv !== false ? 'checked' : ''} onchange="toggleAgentReuseConv(this.checked)" />
            <span>续接同会话</span>
          </label>
        ` : ''}
      </div>

      ${isRunning ? `
        <div class="agent-run-card running">
          <div class="row-between" style="gap:6px;">
            <div class="row" style="gap:6px;">
              <span class="status-dot running"></span>
              <span style="font-size:12px;font-weight:700;color:var(--accent);">AI 导演正在自动改片并重渲染...</span>
            </div>
            <span class="mono" style="font-size:11px;color:var(--accent);font-weight:700;">
              ${dp.resolved_note_count || 0} / ${dp.note_count || openCnt} 已完成
            </span>
          </div>
          <div class="muted" style="font-size:11.5px;line-height:1.45;">
            ${esc(dp.last_summary || '正在读取审稿意见、修改剧本时间线并渲染新版预览...')}
          </div>
          <div class="row-between" style="padding-top:2px;">
            <span class="dim mono" style="font-size:10.5px;">单号 ${esc(dp.dispatch_id || '')} · ${esc(dp.dispatched_at || '')}</span>
            <div class="row" style="gap:6px;">
              ${dp.conversation_id ? `<button type="button" class="btn btn-subtle btn-sm" style="padding:1px 7px;font-size:10.5px;" onclick="copyAgentConversationLink('${esc(dp.conversation_id)}')">会话 ID</button>` : ''}
              <button type="button" class="btn btn-subtle btn-sm" style="padding:1px 7px;font-size:10.5px;" onclick="syncAgentDispatchStatus(state.projectId,{rerenderPane:true})">立即刷新</button>
            </div>
          </div>
        </div>
      ` : (dp.status === 'completed' && dp.completed_at ? `
        <div class="agent-run-card done">
          <div class="row-between" style="gap:6px;">
            <span style="font-size:11.5px;font-weight:700;color:#166534;">上轮 AI 改片已完成（${esc(dp.completed_at)}）</span>
            <button type="button" class="btn btn-subtle btn-sm" style="padding:1px 7px;font-size:10.5px;" onclick="reloadProjectAfterAgentEdit('${esc(dp.result_video_rel || '')}')">加载最新成片</button>
          </div>
          ${dp.last_summary ? `<div class="muted" style="font-size:11px;line-height:1.4;">${esc(dp.last_summary)}</div>` : ''}
        </div>
      ` : '')}
    </div>
  `;
}
