window.VCApi = {
  async request(url, opts = {}) {
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `请求失败 (${res.status})`);
    }
    return data;
  },

  get(url) {
    return this.request(url, { method: 'GET' });
  },

  post(url, body = {}) {
    return this.request(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  },

  toast(msg, kind = 'default') {
    const stack = document.getElementById('toastStack');
    if (!stack) return;
    const el = document.createElement('div');
    el.className = `toast ${kind}`;
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3400);
  },

  pollTask(taskId, onTick, onDone, onError) {
    const timer = setInterval(async () => {
      try {
        const t = await this.get(`/api/tasks/${encodeURIComponent(taskId)}`);
        if (onTick) onTick(t);
        if (t.status === 'done') {
          clearInterval(timer);
          if (onDone) onDone(t);
        } else if (t.status === 'error') {
          clearInterval(timer);
          if (onError) onError(t);
        }
      } catch (err) {
        clearInterval(timer);
        if (onError) onError({ error: err.message });
      }
    }, 900);
    return timer;
  },
};
