/*
 * errorlog-client.js : capture des erreurs cote navigateur (React ou JS pur), sans dependance.
 *
 *   <script src="/static/errorlog-client.js"
        data-url="https://logs.example.com" data-service="shop-web"></script>
 *
 * Capte : window.onerror, promesses rejetees, appels fetch en echec (reseau ou HTTP >= 400).
 * Ajoute un en-tete X-Request-ID a chaque fetch : meme identifiant cote front, API et base de donnees.
 * API manuelle : ErrorLog.capture(error, { component: 'ui/Cart', context: {...} })
 */
(function () {
  var s = document.currentScript || {};
  var d = (s.dataset || {});
  var cfg = window.ErrorLogConfig || {};
  var URL_ = (cfg.url || d.url || '').replace(/\/$/, '');
  var SERVICE = cfg.service || d.service || 'web';
  var ENDPOINT = URL_ + '/api/ingest/browser';
  var sent = [], realFetch = window.fetch ? window.fetch.bind(window) : null;

  function rid() {
    var a = new Uint8Array(8);
    (window.crypto || {}).getRandomValues ? crypto.getRandomValues(a) : a.forEach(function (_, i) { a[i] = Math.random() * 256; });
    return Array.prototype.map.call(a, function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
  }

  function send(rec) {

    var now = Date.now();
    sent = sent.filter(function (t) { return now - t < 60000; });
    if (sent.length >= 30 || !realFetch) return; // anti-boucle : 30 erreurs / minute max
    sent.push(now);
    rec.service = SERVICE;
    rec.source = rec.source || 'frontend';
    rec.endpoint = rec.endpoint || location.pathname;
    rec.context = Object.assign({
      page: location.origin + location.pathname,
      userAgent: navigator.userAgent
    }, rec.context || {});
    try {
      realFetch(ENDPOINT, {
        method: 'POST', keepalive: true,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(rec)
      }).catch(function () { });
    } catch (e) { /* ne jamais casser l'application */ }
  }

  function capture(err, opts) {
    opts = opts || {};
    err = err || {};
    send({
      level: opts.level || 'ERROR',
      component: opts.component || 'ui' + location.pathname,
      message: (err.name ? err.name + ': ' : '') + (err.message || String(err)),
      stack_trace: err.stack || null,
      request_id: opts.request_id,
      context: opts.context
    });
  }

  window.addEventListener('error', function (e) {
    if (!e.error && !e.message) return; // erreurs de chargement de ressources
    capture(e.error || new Error(e.message), {
      component: 'window.onerror',
      context: { file: e.filename, line: e.lineno, col: e.colno }
    });
  });

  window.addEventListener('unhandledrejection', function (e) {
    var r = e.reason;
    capture(r instanceof Error ? r : new Error(typeof r === 'string' ? r : JSON.stringify(r)),
      { component: 'unhandledrejection' });
  });

  if (realFetch) {
    window.fetch = function (input, init) {
      var url = typeof input === 'string' ? input : (input && input.url) || '';
      if (url.indexOf('/api/ingest') !== -1) return realFetch(input, init); // pas de boucle
      var id = rid();
      init = Object.assign({}, init);
      try {
        var h = new Headers(init.headers || (input && input.headers) || {});
        if (!h.has('X-Request-ID')) h.set('X-Request-ID', id); else id = h.get('X-Request-ID');
        init.headers = h;
      } catch (e) { /* en-tetes non modifiables : on continue sans correlation */ }
      var method = (init.method || (input && input.method) || 'GET').toUpperCase();
      var path = url.replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      return realFetch(input, init).then(function (res) {
        if (res.status >= 400) {
          send({
            level: res.status >= 500 ? 'ERROR' : 'WARN', component: 'ui/ApiClient', request_id: id,
            message: 'Request failed: ' + method + ' ' + path + ' -> ' + res.status,
            http_status: res.status, endpoint: path
          });
        }
        return res;
      }, function (err) {
        send({
          level: 'ERROR', component: 'ui/ApiClient', request_id: id, endpoint: path,
          message: 'Network error: ' + method + ' ' + path + ' (' + (err && err.message) + ')',
          stack_trace: err && err.stack
        });
        throw err;
      });
    };
  }

  window.ErrorLog = { capture: capture, send: send };
})();
