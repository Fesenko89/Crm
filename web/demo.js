'use strict';
// Демоверсія для GitHub Pages: серверна частина (Python) працює у фоновому потоці браузера.
// Запити до /api/ не йдуть у мережу, їх обробляє web/worker.js.
(() => {
  const ROLE = 'crm.demo_role', role = localStorage.getItem(ROLE) || 'admin';
  const worker = new Worker('web/worker.js', {type: 'module'}), wait = new Map();
  let n = 0, failed = '';
  const fail = t => {
    failed = t;
    const s = document.querySelector('#demo-step');
    if (s) s.textContent = t;
    for (const [, r] of wait) r({code: 503, type: 'application/json', body: new TextEncoder().encode(JSON.stringify({error: t}))});
    wait.clear();
  };
  worker.onerror = () => fail('Демоверсія не запустилася. Оновіть сторінку або відкрийте її в новішому браузері.');
  worker.onmessage = ({data: d}) => {
    if (d.step) { const s = document.querySelector('#demo-step'); if (s) s.textContent = d.step; }
    else if (d.fail) fail('Демоверсія не запустилася: ' + d.fail);
    else { wait.get(d.id)?.(d); wait.delete(d.id); }
  };
  const call = msg => new Promise(ok => { if (failed) return ok({code: 503, type: 'application/json', body: new TextEncoder().encode(JSON.stringify({error: failed}))}); wait.set(++n, ok); worker.postMessage({id: n, ...msg}); });
  worker.postMessage({start: role});

  const real = window.fetch.bind(window), isApi = u => typeof u === 'string' && u.startsWith('/api/');
  const ask = async (url, o = {}) => { const d = await call({method: o.method || 'GET', url, body: o.body || ''}); return {r: new Response(d.body, {status: d.code, headers: {'Content-Type': d.type}}), name: d.name}; };
  window.fetch = async (u, o) => isApi(u) ? (await ask(u, o)).r : real(u, o);

  // зображення
  const set = Element.prototype.setAttribute;
  Element.prototype.setAttribute = function (k, v) {
    if (k === 'src' && this.tagName === 'IMG' && isApi(v)) { ask(v).then(async ({r}) => { if (r.ok) set.call(this, 'src', URL.createObjectURL(await r.blob())); }); return; }
    set.call(this, k, v);
  };
  // файли та експорт
  addEventListener('click', async e => {
    const a = e.target.closest?.('a[href^="/api/"]');
    if (!a) return;
    e.preventDefault();
    const {r, name} = await ask(a.getAttribute('href'));
    if (!r.ok) return alert((await r.json()).error);
    const x = document.createElement('a');
    x.href = URL.createObjectURL(await r.blob()); x.download = name || 'file'; x.click();
    setTimeout(() => URL.revokeObjectURL(x.href), 10000);
  }, true);

  // панель демоверсії
  const el = (t, p, ...k) => { const e = Object.assign(document.createElement(t), p); e.append(...k); return e; };
  const sel = el('select', {onchange: () => { localStorage.setItem(ROLE, sel.value); location.reload(); }},
    ...[['admin', 'Адміністратор'], ['manager1', 'Менеджер'], ['marketing', 'Маркетинг'], ['teacher', 'Співробітник']].map(([v, t]) => el('option', {value: v, selected: v === role}, t)));
  const reset = el('button', {type: 'button', onclick: async () => { if (!confirm('Стерти ваші зміни й почати з початкових вигаданих даних?')) return; await call({reset: true}); location.reload(); }}, 'Почати заново');
  document.body.append(el('details', {className: 'demo-bar'}, el('summary', {}, 'Демоверсія'),
    el('div', {}, el('span', {}, 'Дані вигадані. Ваші зміни зберігаються лише в цьому браузері, інші їх не бачать. Не вносьте справжніх даних.'),
      el('label', {}, 'Дивитися як: ', sel), el('span', {}, 'Пароль для всіх входів: demo'), reset)));
})();
