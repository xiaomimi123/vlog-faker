// 交互式「新手使用指南」与大白话三步引导条组件（零外链 · 零 Emoji）

function isGuideDismissed(key) {
  try { return localStorage.getItem(`vc_guide_hide_${key}`) === '1'; } catch (_) { return false; }
}

function dismissGuideStrip(key) {
  try { localStorage.setItem(`vc_guide_hide_${key}`, '1'); } catch (_) {}
  const el = document.getElementById(`guideStrip_${key}`);
  if (el) el.remove();
}

function renderGuideStripHtml(key, title, steps, actionHtml = '') {
  if (isGuideDismissed(key)) return '';
  return `
    <div id="guideStrip_${esc(key)}" class="guide-strip">
      <div class="row-between" style="gap:8px;">
        <div class="row" style="gap:6px;">
          <span class="guide-badge">怎么用</span>
          <span style="font-weight:700;font-size:12.5px;color:var(--ink);">${esc(title)}</span>
        </div>
        <div class="row" style="gap:6px;">
          ${actionHtml}
          <button type="button" class="btn btn-subtle btn-sm" style="padding:2px 8px;font-size:11px;" onclick="dismissGuideStrip('${esc(key)}')">我知道了</button>
        </div>
      </div>
      <div class="guide-steps-row">
        ${steps.map((st, idx) => `
          <div class="guide-step-item">
            <span class="guide-step-num mono">${idx + 1}</span>
            <span>${esc(st)}</span>
          </div>
        `).join('')}
      </div>
    </div>
  `;
}

function resetAllGuides() {
  try {
    ['lexicon', 'vault', 'publish', 'sku', 'ab'].forEach(k => localStorage.removeItem(`vc_guide_hide_${k}`));
  } catch (_) {}
  VCApi.toast('已重新显示各页面顶部操作引导', 'ok');
  closeModal();
  renderView();
}

function jumpToGuideTarget(target) {
  closeModal();
  if (target === 'lexicon') { openLexiconAudioView(); return; }
  if (target === 'vault') { openVaultView(); return; }
  if (target === 'publish') { openPublishBoardView(); return; }
  if (target === 'sku') {
    if (!state.projectId) { VCApi.toast('请先在左侧点击一个剪辑项目', 'error'); return; }
    switchTab('plan');
    setTimeout(openSkuSheetModal, 120);
    return;
  }
  if (target === 'ab') {
    if (!state.projectId) { VCApi.toast('请先在左侧点击一个有成片的项目', 'error'); return; }
    switchTab('review');
    setTimeout(openAbCompareModal, 150);
    return;
  }
  if (target === 'dispatch') {
    if (!state.projectId) { VCApi.toast('请先在左侧点击一个有成片的项目', 'error'); return; }
    switchTab('review');
    setTimeout(() => setReviewRightTab('comments'), 120);
    return;
  }
  if (target === 'shorts') {
    if (!state.projectId) { openPublishBoardView(); return; }
    openShortsClipperModal(state.projectId);
  }
}

function openWorkbenchGuideModal() {
  const scenarios = [
    {
      target: 'dispatch',
      tag: '审片改片',
      title: '看片发现问题，直接让 AI 自动改',
      when: '有切口不顺、想加马赛克、想换节奏或补动效时用',
      steps: '点左侧项目 → 顶部「4. 审片」→ 右侧「意见」→ 播到问题处打字点「发给 AI 改」',
      btn: '去审片派单',
    },
    {
      target: 'ab',
      tag: '版本对比',
      title: '对比新旧两版成片，定哪版做终版',
      when: 'AI 改出新版或有「1080p 终版 / 720p 预览」想逐帧对比时用',
      steps: '进「4. 审片」→ 点视频上方「A/B」按钮 → 切左右双屏或卷帘拉杆 → 点「设为交付主版」',
      btn: '打开 A/B 对比',
    },
    {
      target: 'sku',
      tag: '咖啡/美食横评',
      title: '填一次测评表，自动同步卡片 + 小红书榜单图',
      when: '多款咖啡盲测/肉丸横评，防止嘴上说的和动效卡片字数打架',
      steps: '进「2. 方案」→ 点「测评 SKU 表」→ 填价格/票数/结论 → 一键同步动效与生成小红书图',
      btn: '打开 SKU 表格',
    },
    {
      target: 'lexicon',
      tag: '越剪越准',
      title: '永久记住专业词与错别字 + 试听配乐',
      when: '老是把「日晒」识别成「热晒」，或想试听换默认 BGM 时用',
      steps: '点左侧「词库与音频」→ 填「错词 → 正词」点添加，或切音频页试听并绑定模板默认配乐',
      btn: '打开词库与音频',
    },
    {
      target: 'vault',
      tag: '跨期找镜头',
      title: '按一句话搜遍所有旧素材，收藏万能空镜',
      when: '剪新片想借用以前拍的手冲特写、转场空镜或阮总表情包时用',
      steps: '点左侧「素材检索库」→ 输关键词（如“咖啡”）→ 点星标收藏，或点「引用到当前项目」',
      btn: '打开素材检索库',
    },
    {
      target: 'publish',
      tag: '运营复盘 + 切片',
      title: '管三平台排期、记爆款数据、一键切短视频',
      when: '成片做完准备发抖音/小红书/视频号，或把 5 分钟长片拆成 45 秒引流切片时用',
      steps: '点左侧「发布与复盘」→ 点「录数据」记排期播放，或点「切短视频」一键裁 3 条高光切片',
      btn: '打开发布与复盘',
    },
  ];

  openModal('VlogCraft 工作台 · 1 分钟上手地图', `
    <div class="stack-md" style="gap:10px;">
      <div class="pub-compliance ok" style="font-weight:500;">
        日常主线只需记住顶部 4 步：<strong>1. 放素材 → 2. 看方案 → 3. 选效果出片 → 4. 审片改片</strong>。下面 6 个工具都是按需使用的效率外挂，需要哪项直接点右侧按钮跳转：
      </div>
      <div class="stack-sm" style="gap:7px;">
        ${scenarios.map(sc => `
          <div class="guide-scenario-card">
            <div style="flex:1;min-width:0;">
              <div class="row" style="gap:6px;">
                <span class="guide-badge">${esc(sc.tag)}</span>
                <span style="font-weight:700;font-size:13px;">${esc(sc.title)}</span>
              </div>
              <div class="muted" style="font-size:11.5px;margin-top:3px;">适用：${esc(sc.when)}</div>
              <div style="font-size:11.5px;color:var(--ink);margin-top:2px;">操作：${esc(sc.steps)}</div>
            </div>
            <button type="button" class="btn btn-primary btn-sm" style="flex-shrink:0;" onclick="jumpToGuideTarget('${sc.target}')">${esc(sc.btn)}</button>
          </div>
        `).join('')}
      </div>
      <div class="row-between" style="padding-top:4px;">
        <button type="button" class="btn btn-subtle btn-sm" onclick="resetAllGuides()">重新显示各页顶部引导条</button>
        <button type="button" class="btn btn-ghost btn-sm" onclick="closeModal()">关闭</button>
      </div>
    </div>
  `);
}
