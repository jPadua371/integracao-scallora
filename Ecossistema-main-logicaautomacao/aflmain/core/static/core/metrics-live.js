(function () {
  if (!('WebSocket' in window)) return;
  const scheme = window.location.protocol === 'https:' ? 'wss://' : 'ws://';
  const endpoint = scheme + window.location.host + '/ws/metrics/';
  let socket = null;
  let retry = 1000;
  let reconnectTimer = null;
  let reloadTimer = null;
  let manuallyClosed = false;

  function connect() {
    if (document.visibilityState === 'hidden' || manuallyClosed) return;
    try { socket = new WebSocket(endpoint); } catch (_) { schedule(); return; }
    socket.addEventListener('open', function () { retry = 1000; });
    socket.addEventListener('message', function (event) {
      let data;
      try { data = JSON.parse(event.data); } catch (_) { return; }
      if (data.type !== 'metrics.changed') return;
      window.dispatchEvent(new CustomEvent('scallora:metrics-changed', {detail: data.payload || {}}));
      const editing = document.activeElement && /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName);
      if (document.visibilityState === 'visible' && !editing && !reloadTimer) {
        reloadTimer = window.setTimeout(function () { window.location.reload(); }, 1200);
      }
    });
    socket.addEventListener('close', schedule);
    socket.addEventListener('error', function () { try { socket.close(); } catch (_) {} });
  }

  function schedule() {
    if (manuallyClosed || reconnectTimer) return;
    reconnectTimer = window.setTimeout(function () {
      reconnectTimer = null;
      retry = Math.min(retry * 2, 30000);
      connect();
    }, retry);
  }

  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible' && (!socket || socket.readyState > 1)) connect();
  });
  window.addEventListener('beforeunload', function () { manuallyClosed = true; if (socket) socket.close(); });
  connect();
})();
