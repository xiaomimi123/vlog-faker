// 审片台双版本 A/B 同步对比与交付主版本切换台（左右双屏 + 单屏卷帘拉杆 · 零外链 · 零 Emoji）

function openAbCompareModal() {
  const b = state.bundle;
  if (!b) return;
  const vers = (state.timelineMap?.versions?.length ? state.timelineMap.versions : b.versions) || [];
  if (vers.length < 2) {
    VCApi.toast('当前项目只有 1 个成片版本，产出新版预览或终版后即可 A/B 对比', 'error');
    return;
  }
  window.__AB_CTX__ = {
    vers,
    relA: vers[0].rel_path,
    relB: vers[1].rel_path,
    mode: 'side', // 'side' | 'curtain'
    audioSide: 'A', // 'A' | 'B'
    split: 50,
    rate: 1.0,
    playing: false,
  };
  renderAbCompareModal();
}

function renderAbCompareModal() {
  const ctx = window.__AB_CTX__;
  if (!ctx) return;
  const urlA = `/api/media?path=${encodeURIComponent(ctx.relA)}`;
  const urlB = `/api/media?path=${encodeURIComponent(ctx.relB)}`;
  const optHtml = (sel) => ctx.vers.map(v =>
    `<option value="${esc(v.rel_path)}" ${v.rel_path === sel ? 'selected' : ''}>${esc(v.id)} · ${esc(v.label)}</option>`
  ).join('');

  const html = `
    <div class="stack-md" style="gap:10px;">
      <div class="dim" style="font-size:11.5px;background:var(--subtle);padding:6px 10px;border-radius:var(--r-sm);">
        操作：上方选好 A / B 两个版本 → 点「同步播放」或切「卷帘拉杆」拖滑块看画质/字幕差异 → 满意哪版直接点右下角「设为交付主版」。
      </div>
      <div class="row-between" style="flex-wrap:wrap;gap:8px;">
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          <span class="deliv-badge bench">A 版</span>
          <select class="select" style="width:172px;padding:4px 8px;font-size:12px;" onchange="setAbVersion('A', this.value)">${optHtml(ctx.relA)}</select>
          <span class="deliv-badge koubo">B 版</span>
          <select class="select" style="width:172px;padding:4px 8px;font-size:12px;" onchange="setAbVersion('B', this.value)">${optHtml(ctx.relB)}</select>
        </div>
        <div class="row" style="gap:6px;">
          <div class="agent-model-pills">
            <button type="button" class="agent-mpill ${ctx.mode === 'side' ? 'active' : ''}" onclick="setAbMode('side')">左右双屏</button>
            <button type="button" class="agent-mpill ${ctx.mode === 'curtain' ? 'active' : ''}" onclick="setAbMode('curtain')">卷帘拉杆</button>
          </div>
          <div class="agent-model-pills">
            <button type="button" class="agent-mpill ${ctx.audioSide === 'A' ? 'active' : ''}" onclick="setAbAudioSide('A')">听 A 声</button>
            <button type="button" class="agent-mpill ${ctx.audioSide === 'B' ? 'active' : ''}" onclick="setAbAudioSide('B')">听 B 声</button>
          </div>
        </div>
      </div>

      ${ctx.mode === 'side' ? `
        <div class="ab-side-grid">
          <div class="ab-video-wrap">
            <span class="ab-corner-tag a">A 版</span>
            <video id="abVidA" playsinline preload="auto" src="${urlA}"></video>
          </div>
          <div class="ab-video-wrap">
            <span class="ab-corner-tag b">B 版</span>
            <video id="abVidB" playsinline preload="auto" src="${urlB}"></video>
          </div>
        </div>
      ` : `
        <div class="ab-curtain-stage">
          <div class="ab-curtain-box">
            <video id="abVidB" playsinline preload="auto" src="${urlB}" class="ab-curtain-vid"></video>
            <video id="abVidA" playsinline preload="auto" src="${urlA}" class="ab-curtain-vid ab-curtain-top" style="clip-path:inset(0 ${100 - ctx.split}% 0 0);"></video>
            <div id="abCurtainLine" class="ab-curtain-line" style="left:${ctx.split}%;"></div>
            <span class="ab-corner-tag a" style="left:10px;">A 版（左）</span>
            <span class="ab-corner-tag b" style="right:10px;left:auto;">B 版（右）</span>
          </div>
          <input type="range" min="5" max="95" value="${ctx.split}" class="ab-curtain-slider" oninput="onAbCurtainSlide(this.value)" />
        </div>
      `}

      <div class="ab-transport">
        <button id="abPlayBtn" type="button" class="btn btn-primary btn-sm" onclick="toggleAbPlay()">${vcIcon('play', 12)} 同步播放</button>
        <input id="abScrub" type="range" min="0" max="100" step="0.1" value="0" style="flex:1;" oninput="onAbScrub(this.value)" />
        <span id="abTimeLbl" class="mono muted" style="font-size:11.5px;min-width:94px;text-align:right;">00:00.0 / 00:00.0</span>
        <button id="abRateBtn" type="button" class="btn btn-subtle btn-sm mono" onclick="cycleAbRate()">${ctx.rate}x</button>
      </div>

      <div class="row-between" style="padding-top:6px;border-top:1px solid var(--border);flex-wrap:wrap;gap:8px;">
        <span class="dim" style="font-size:11.5px;">双轨时间码锁步同步，可随时切换 A/B 音频监听与主交付版本</span>
        <div class="row" style="gap:6px;">
          <button type="button" class="btn btn-subtle btn-sm" onclick="promoteAbPrimary('A')">将 A 设为交付主版</button>
          <button type="button" class="btn btn-primary btn-sm" onclick="promoteAbPrimary('B')">将 B 设为交付主版</button>
        </div>
      </div>
    </div>
  `;
  openModal('A/B 双版本同步对比台', html);
  setTimeout(bindAbVideos, 30);
}

function bindAbVideos() {
  const ctx = window.__AB_CTX__;
  const va = document.getElementById('abVidA');
  const vb = document.getElementById('abVidB');
  if (!ctx || !va || !vb) return;

  va.muted = ctx.audioSide !== 'A';
  vb.muted = ctx.audioSide !== 'B';
  va.playbackRate = ctx.rate;
  vb.playbackRate = ctx.rate;

  const syncUi = () => {
    const dur = Math.max(0.1, Number(va.duration || vb.duration || 0.1));
    const cur = Number(va.currentTime || 0);
    const scrub = document.getElementById('abScrub');
    if (scrub) {
      scrub.max = dur.toFixed(1);
      scrub.value = cur.toFixed(1);
    }
    const lbl = document.getElementById('abTimeLbl');
    if (lbl) lbl.textContent = `${fmtTimeExact(cur)} / ${fmtTimeExact(dur)}`;
    if (!va.paused && Math.abs(vb.currentTime - cur) > 0.14) {
      try { vb.currentTime = cur; } catch (_) {}
    }
  };
  va.ontimeupdate = syncUi;
  va.onloadedmetadata = syncUi;
  va.onended = () => {
    vb.pause();
    ctx.playing = false;
    const btn = document.getElementById('abPlayBtn');
    if (btn) btn.innerHTML = `${vcIcon('play', 12)} 同步播放`;
  };
}

function toggleAbPlay() {
  const ctx = window.__AB_CTX__;
  const va = document.getElementById('abVidA');
  const vb = document.getElementById('abVidB');
  if (!ctx || !va || !vb) return;
  if (va.paused) {
    try { vb.currentTime = va.currentTime; } catch (_) {}
    Promise.all([va.play().catch(() => {}), vb.play().catch(() => {})]);
    ctx.playing = true;
    const btn = document.getElementById('abPlayBtn');
    if (btn) btn.textContent = '暂停';
  } else {
    va.pause();
    vb.pause();
    ctx.playing = false;
    const btn = document.getElementById('abPlayBtn');
    if (btn) btn.innerHTML = `${vcIcon('play', 12)} 同步播放`;
  }
}

function onAbScrub(val) {
  const t = Number(val || 0);
  const va = document.getElementById('abVidA');
  const vb = document.getElementById('abVidB');
  if (va) try { va.currentTime = t; } catch (_) {}
  if (vb) try { vb.currentTime = t; } catch (_) {}
}

function onAbCurtainSlide(val) {
  const v = Math.max(5, Math.min(95, Number(val) || 50));
  if (window.__AB_CTX__) window.__AB_CTX__.split = v;
  const va = document.getElementById('abVidA');
  const ln = document.getElementById('abCurtainLine');
  if (va) va.style.clipPath = `inset(0 ${100 - v}% 0 0)`;
  if (ln) ln.style.left = `${v}%`;
}

function setAbVersion(side, rel) {
  if (!window.__AB_CTX__) return;
  if (side === 'A') window.__AB_CTX__.relA = rel;
  else window.__AB_CTX__.relB = rel;
  renderAbCompareModal();
}

function setAbMode(mode) {
  if (!window.__AB_CTX__) return;
  window.__AB_CTX__.mode = mode;
  renderAbCompareModal();
}

function setAbAudioSide(side) {
  if (!window.__AB_CTX__) return;
  window.__AB_CTX__.audioSide = side;
  const va = document.getElementById('abVidA');
  const vb = document.getElementById('abVidB');
  if (va) va.muted = side !== 'A';
  if (vb) vb.muted = side !== 'B';
  renderAbCompareModal();
}

function cycleAbRate() {
  const ctx = window.__AB_CTX__;
  if (!ctx) return;
  const rates = [1.0, 1.5, 0.75];
  ctx.rate = rates[(rates.indexOf(ctx.rate) + 1) % rates.length];
  const va = document.getElementById('abVidA');
  const vb = document.getElementById('abVidB');
  if (va) va.playbackRate = ctx.rate;
  if (vb) vb.playbackRate = ctx.rate;
  const btn = document.getElementById('abRateBtn');
  if (btn) btn.textContent = `${ctx.rate}x`;
}

async function promoteAbPrimary(side) {
  const ctx = window.__AB_CTX__;
  if (!ctx || !state.projectId) return;
  const rel = side === 'A' ? ctx.relA : ctx.relB;
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/versions/primary`, { rel_path: rel });
    state.activeVideoRel = rel;
    closeModal();
    renderAll();
    VCApi.toast(`已将 ${side} 版设为当前项目的主交付版本`, 'ok');
  } catch (err) {
    VCApi.toast(`切换主版本失败：${err.message}`, 'error');
  }
}
