'use strict';
// ---------- основа ----------
let M = null; // опис розділів, довідники, користувач
const $ = s => document.querySelector(s);
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'class') e.className = v;
    else if (k === 'style') Object.assign(e.style, v);
    else if (k === 'value') e.value = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false).map(x => x instanceof Node ? x : String(x)));
  return e;
}
async function api(path, method = 'GET', body) {
  let r;
  try {
    r = await fetch('/api/' + path, method === 'GET' ? {} : {method, headers: {'X-CRM': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  } catch { throw new Error('Немає зв\'язку з програмою. Перевірте, чи вона запущена'); }
  const d = await r.json();
  if (r.status === 401 && path !== 'login') { M = null; closeDialogs(); login(); }
  if (!r.ok) throw new Error(d.error || 'Помилка');
  return d;
}
function toast(t, bad) {
  const d = h('div', {class: 'glass' + (bad ? ' bad' : '')}, t), box = $('#toast');
  try { if (box.matches(':popover-open')) box.hidePopover(); box.showPopover(); } catch { /* старий браузер: повідомлення просто на сторінці */ }
  box.append(d);
  setTimeout(() => { d.remove(); if (!box.children.length) try { box.hidePopover(); } catch { /* так само */ } }, bad ? 6000 : 2500);
}
const closeDialogs = () => document.querySelectorAll('dialog').forEach(d => { d.close(); d.remove(); });
const SVG = {home: 'M3 11 12 4l9 7M5 10v10h14V10', user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4 20c0-4 4-6 8-6s8 2 8 6', bolt: 'M13 3 5 14h6l-1 7 8-11h-6z', money: 'M4 6h16v12H4zM4 10h16M8 14h3',
  list: 'M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2', house: 'M4 21V5h10v16M14 10h6v11M7 9h4M7 13h4M7 17h4M2 21h20', apps: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  gear: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6M12 2v4M12 18v4M2 12h4M18 12h4M5 5l2.8 2.8M16.2 16.2 19 19M5 19l2.8-2.8M16.2 7.8 19 5', chat: 'M4 5h16v11H9l-5 4z', bell: 'M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4',
  todo: 'M4 4h16v16H4zM8 12l3 3 5-6', clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2', plus: 'M12 5v14M5 12h14', menu: 'M4 6h16M4 12h16M4 18h16', cal: 'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4'};
function icon(n) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', SVG[n]); s.append(p); return s;
}
// кнопка з випадним меню; build повертає вміст
function dropdown(btn, build, cls = '') {
  const w = h('div', {class: 'pos ' + cls}, btn), close = () => { w.querySelector('.drop')?.remove(); btn.setAttribute('aria-expanded', 'false'); };
  btn.setAttribute('aria-expanded', 'false');
  btn.addEventListener('click', () => { if (w.querySelector('.drop')) return close(); document.querySelectorAll('.pos>.drop').forEach(x => x.remove()); w.append(h('div', {class: 'drop glass'}, build(close))); btn.setAttribute('aria-expanded', 'true'); });
  w.addEventListener('focusout', e => { if (e.relatedTarget && !w.contains(e.relatedTarget)) close(); });
  w.addEventListener('keydown', e => { if (e.key === 'Escape' && w.querySelector('.drop')) { e.preventDefault(); close(); btn.focus(); } });
  return w;
}
addEventListener('mousedown', e => document.querySelectorAll('.pos>.drop').forEach(d => { if (!d.parentNode.contains(e.target)) d.remove(); }));
const store = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem('crm.' + k)); localStorage.setItem('crm.' + k, JSON.stringify(v)); } catch { return null; } };
// дія кнопки: блокує повторне натискання, показує помилку
const act = (fn, ok) => async ev => {
  const b = ev.currentTarget; b.disabled = true;
  try { if (await fn() !== false && ok) toast(ok); } catch (e) { toast(e.message, true); }
  b.disabled = false;
};
const money = v => v == null ? '' : v.toLocaleString('uk-UA', {minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2});
const day = s => s ? s.slice(8, 10) + '.' + s.slice(5, 7) + '.' + s.slice(0, 4) : '';
const stamp = s => day(s) + ' ' + s.slice(11, 16);
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const can = (perm, write) => { const p = M.user.perms[perm]; return p !== 'none' && !(write && p === 'read'); };
const canE = (name, write) => can(M.entities[name].perm, write);
const item = (list, id) => (M.lists[list] || []).find(x => x.id === id);
const userName = id => (M.users.find(u => u.id === id) || {}).name || '';
const TONE = {won: 'good', paid: 'good', active: 'good', campaign_won: 'good', done: 'good', refused: 'bad', cancelled: '', overdue: 'bad', signed: 'info', partial: 'warn', unpaid: 'info', new: 'info', sent: 'warn'};
const tag = (text, code) => text ? h('span', {class: 'tag ' + (TONE[code] || '')}, text) : '';
function show(f, r) {
  const v = r[f.key];
  if (f.type === 'ref') return v ? (r[f.key + '_label'] && canE(f.ref) ? h('a', {href: `#/${f.ref}/${v}`}, r[f.key + '_label']) : r[f.key + '_label'] || 'Немає доступу') : '';
  if (v == null || v === '') return '';
  switch (f.type) {
    case 'money': return money(v);
    case 'date': return day(v);
    case 'datetime': return stamp(v);
    case 'secret': return v ? 'Збережено' : '';
    case 'multi': return v.length ? h('span', {}, v.map(x => ltag(item(f.list, x)))) : '';
    case 'photo': return h('img', {class: 'pic', src: '/api/photo/' + v, alt: f.label});
    case 'questions': return v.length ? 'Запитань: ' + v.length : '';
    case 'users': return v.map(userName).join(', ');
    case 'items': return v.map(i => `${i.n}: ${i.q} × ${money(i.p)}${i.d ? `, знижка ${i.d}%` : ''}`).join('\n');
    case 'bool': return v ? 'Так' : 'Ні';
    case 'user': return userName(v);
    case 'choice': return tag(f.choices[v], v);
    case 'list': { const x = item(f.list, v); return x ? (/status/.test(f.list) ? ltag(x) : x.value) : ''; }
    case 'checklist': return v.length ? `${v.filter(x => x.d).length} з ${v.length}` : '';
    default: return String(v);
  }
}

// ---------- вхід і оболонка ----------
function login() {
  const err = h('div', {class: 'err', hidden: true, role: 'alert'});
  const l = h('input', {name: 'username', autocomplete: 'username', required: true}), p = h('input', {type: 'password', autocomplete: 'current-password', required: true});
  $('#app').replaceChildren(h('form', {class: 'card login', onsubmit: async e => {
    e.preventDefault();
    try { await api('login', 'POST', {login: l.value, password: p.value}); await start(); } catch (x) { err.textContent = x.message; err.hidden = false; }
  }}, h('h1', {style: {marginBottom: '18px'}}, 'СРМ'), err, h('label', {class: 'fl'}, h('span', {}, 'Логін'), l),
  h('label', {class: 'fl'}, h('span', {}, 'Пароль'), p), h('button', {class: 'pri'}, 'Увійти')));
  l.focus();
}
const MENU = all => {
  // порядок і назви розділів ['#', 'Назва'] = підзаголовок у меню
  const E = (n, t) => canE(n) && [n, t || M.entities[n].title], q = M.lists.lead_status.find(s => s.code === 'qualify'), adm = M.user.is_admin, H = t => ['#', t], cf = (tab, t) => ['config?tab=' + tab, t], tp = (k, t) => ['templates?f_kind=' + k, t];
  return [['screen', 'Дашборди', ''], can('students') && ['users', 'Учні', 'students'],
    ['bolt', 'Активності', [E('calls', 'Бінотел'), ['calendar', 'Календар'], ['todo', 'Мої завдання', 'todo'], ['reminders', 'Нагадування', 'reminders'], ['chat', 'Повідомлення', 'chat'], E('letters', 'Пошта'), ['notifications', 'Сповіщення', 'bell'], ['notes', 'Нотатки'], canE('posts') && ['feed', 'Стрічка новин']]],
    ['dollar', 'Продажі', [can('students') && ['birthdays', 'День народження клієнтів'], E('contracts'), q && can('leads') && [`leads?f_status_id=${q.id}`, 'Кваліфікація лідів', 'qualify'], E('leads'), E('waybills'), E('payments'), E('prices'), E('proposals'), E('invoices'), E('parents'), E('products'), E('moves')]],
    ['layers', 'Проекти', [E('tasks'), E('projects'), canE('blocks') && ['manage', 'Управління задачами'], E('milestones')]],
    ['copy', 'Додатки', [E('sms'), ['channels', 'Зовнішні служби']]],
    ['case', 'Компанія', [E('articles'), E('expenses'), E('surveys', 'Голосування'), M.reports.length && ['reports', 'Звіти'], E('announcements'), H('Службові документи'), E('outgoing', 'Вихідна кореспонденція'), E('shipments', 'Відправка документів Укрпошта'), E('orders', 'Накази'), E('applications', 'Заяви'),
      H('Утиліти'), can('company') && ['files', 'Файли'], adm && ['disk', 'Використання диска'], PRINT.some(n => canE(n)) && ['batch', 'Експорт в PDF'], E('vault', 'Сховище паролів'), H('Команда'), E('goals', 'Цілі'), E('departments', 'Структура компанії'), ['staff', 'Співробітники'], ['time', 'Мій робочий час'], adm && ['time?all=1', 'Весь робочий час']]],
    adm && ['gear', 'Налаштування', [['##', 'Продажі'], H('Договори'), ['lists/contract_type', 'Тип договору'], ['lists/contract_status', 'Статуси договору'], H('Ліди'), ['lists/lead_source', 'Джерела'], cf('Ліди', 'Налаштування'), ['lists/lead_status', 'Статуси'], ['lists/lead_reason', 'Причини'], ['type_statuses', 'Інтерес ліда'], ['forms', 'Форма на сайті'], ['channels?s=leadmail', 'Email інтеграція'], ['tunnels', 'Тунелі продаж'],
      H('Учні'), ['lists/client_status', 'Статус клієнта'], cf('Учні', 'Налаштування'), H('Фінанси'), ['currencies', 'Валюта'], ['lists/expense_cat', 'Категорії витрат'], ['companies', 'Мультикомпанія'], cf('Фінанси: рахунки', 'Налаштування'), ['taxes', 'Податкові ставки'], ['channels?s=pay', 'Платіжні системи'], ['lists/pay_method', 'Способи оплати'],
      ['##', 'Проекти'], H('Завдання'), cf('Завдання', 'Налаштування'), ['lists/task_status', 'Статуси завдань'], ['lists/task_type', 'Типи задач'], ['groups', 'Групи доступу до завдань'], H('Проекти'), ['lists/project_stage', 'Стадії проектів'],
      ['##', 'Додатки'], ['processes', 'Бізнес процеси'], ['lists/call_result', 'Картка дзвінка'], H('Чат'), E('replies', 'Готові відповіді'), H('Email-клієнт'), ['channels?s=mail', 'Налаштування'], ['channels?s=servers', 'Поштові сервери'], H('Розсилки'), ['msg_templates?f_kind=sms', 'SMS-розсилки'],
      ['##', 'Компанія'], ['roles', 'Ролі'], ['users', 'Співробітники'], ['departments?set=1', 'Структура компанії'], H('Шаблони'), tp('contracts', 'Шаблони договорів'), ['task_templates', 'Шаблони задач'], tp('outgoing', 'Шаблони вихідної кореспонденції'), tp('proposals', 'Шаблони пропозицій'), tp('invoices', 'Шаблони рахунків на оплату'), tp('orders', 'Шаблони наказів'), tp('waybills', 'Шаблони накладних'), ['msg_templates?f_kind=email', 'Шаблони ел. листів'], tp('applications', 'Шаблони заяв'),
      ['##', 'Системні'], ['dicts', 'Довідники'], ['audit', 'Журнал операцій'], ['api', 'Ключі API'], ['modules', 'Конструктор модулів'], ['fields', 'Настроювані поля'], ['presets', 'Пресети дашбордів'], ['theme', 'Стиль теми'], ['lists/tag', 'Теги'], ['dicts?own=1', 'Універсальні списки'], H('Налаштування меню'), ['menus/main', 'Головне меню'], ['menus/setup', 'Меню налаштувань'], ['menus/quick', 'Оперативне меню'], ['menus/fixed', 'Фіксований блок'], ['menus/client', 'Клієнтське меню'], H('Конфігурація'), ['config', 'Конфігурація']], 'wide']]
    .filter(Boolean).map(([i, t, x, w]) => [i, t, Array.isArray(x) ? x.filter(Boolean) : x, w]).map(x => [x[0], x[1], !Array.isArray(x[2]) ? x[2] : x[2].filter(l => all ? l[0][0] !== '#' : !(M.settings.menu?.hidden || []).includes(l[0])), x[3]])
    .map(x => [x[0], x[1], Array.isArray(x[2]) ? x[2].filter((l, i, a) => l[0] !== '#' || (a[i + 1] && a[i + 1][0][0] !== '#')).filter((l, i, a) => l[0] !== '##' || (a[i + 1] && a[i + 1][0] !== '##')) : x[2], x[3]]).filter(x => x[2].length || x[2] === '')
    .sort((a, b) => { const o = all ? [] : M.settings.menu?.order || []; return (o.indexOf(a[1]) + 1 || 99) - (o.indexOf(b[1]) + 1 || 99); });
};
let counts = {}, pollTimer;
function paintCounts() {
  document.querySelectorAll('[data-c]').forEach(e => { const n = counts[e.dataset.c] || 0; e.hidden = !n; e.textContent = n > 9999 ? '9999+' : n; });
  document.querySelectorAll('nav .sum').forEach(e => { const n = e.dataset.s.split(' ').reduce((a, k) => a + (counts[k] || 0), 0); e.hidden = !n; e.textContent = n; });
  const t = $('#timer'); if (t) t.textContent = counts.timer ? `${Math.floor(counts.timer.seconds / 3600)}:${String(Math.floor(counts.timer.seconds / 60) % 60).padStart(2, '0')}` : '';
}
async function poll() { if (!M || document.hidden) return; try { counts = await api('poll'); paintCounts(); } catch { /* спробуємо наступного разу */ } }
function timerMenu(close) {
  const run = (p, note) => act(async () => { await api('timer/' + p, 'POST', {note: note.value}); close(); await poll(); if (location.hash.startsWith('#/time')) refresh(); }, p === 'start' ? 'Час пішов' : 'Час записано');
  const n = h('input', {placeholder: 'Чим займаєтесь', 'aria-label': 'Примітка'});
  return [h('div', {style: {padding: '8px'}}, counts.timer ? h('p', {}, 'Почато: ' + stamp(counts.timer.start), counts.timer.title && h('div', {}, counts.timer.title)) : '', n, h('button', {class: 'pri', style: {marginTop: '8px'}, onclick: run(counts.timer ? 'stop' : 'start', n)}, counts.timer ? 'Зупинити' : 'Почати')), h('a', {href: '#/time', onclick: close}, 'Мій робочий час')];
}
async function start() {
  M = await api('me'); applyTheme();
  const badge = c => h('span', {class: 'n', 'data-c': c, hidden: true}), ib = (i, t, c, href) => h('a', {class: 't', href, title: t, 'aria-label': t}, icon(i), c && badge(c));
  const make = QUICK.filter(n => canE(n, true) && !(M.settings.quick?.hidden || []).includes(n));
  const nav = h('nav', {'aria-label': 'Розділи'}, MENU().map(([i, t, x, wide], n, all) => {
    if (!Array.isArray(x)) return h('div', {class: 'g', 'data-k': x}, h('a', {href: '#/' + x, title: t, 'aria-label': t, onclick: () => nav.classList.remove('open')}, icon(i), h('span', {}, t)));
    const link = ([k, l, c]) => k === '#' ? h('i', {}, l) : h('a', {href: '#/' + k}, l, c && h('span', {class: 'cnt', 'data-c': c, hidden: true}));
    const g = h('div', {class: 'g' + (n > all.length / 2 ? ' up' : ''), 'data-k': x.map(l => l[0].split('?')[0]).join(' ')}, h('button', {'aria-expanded': 'false', 'aria-label': t, onclick: () => { const o = g.classList.toggle('open'); g.firstChild.setAttribute('aria-expanded', o); nav.querySelectorAll('.g.open').forEach(y => { if (y !== g) y.classList.remove('open'); }); }}, icon(i), h('span', {}, t)),
      h('div', {class: 'fly' + (wide ? ' wide' : ''), onclick: e => { if (e.target.closest('a')) { g.classList.remove('open'); nav.classList.remove('open'); document.activeElement.blur(); } }}, h('b', {}, t), wide ? x.reduce((a, l) => { if (l[0] === '##') a.push(h('div', {}, h('u', {}, l[1]))); else (a.at(-1) || a[a.push(h('div')) - 1]).append(link(l)); return a; }, []) : x.map(link)));
    const sums = x.map(l => l[2]).filter(Boolean); if (sums.length) g.firstChild.append(h('span', {class: 'cnt sum', 'data-s': sums.join(' '), hidden: true}));
    return g;
  }));
  nav.append(...pinned());
  addEventListener('mousedown', e => { if (!nav.contains(e.target)) nav.querySelectorAll('.g.open').forEach(g => g.classList.remove('open')); });
  const found = h('div', {class: 'drop glass', hidden: true}); let st, sq = 0;
  const find = h('input', {type: 'search', placeholder: 'Пошук', 'aria-label': 'Пошук по всій СРМ', oninput: () => { clearTimeout(st); st = setTimeout(async () => {
    const n = ++sq, v = find.value.trim(); if (v.length < 2) { found.hidden = true; return; }
    try { const rows = await api('search?q=' + encodeURIComponent(v)); if (n !== sq) return;
      found.replaceChildren(...(rows.length ? rows.map(o => h('a', {href: `#/${o.entity}/${o.id}`, onclick: () => { found.hidden = true; find.value = ''; }}, o.label, h('div', {class: 'mut'}, M.entities[o.entity].one + (o.hint ? ', ' + o.hint : '')))) : [h('div', {class: 'empty', style: {padding: '10px'}}, 'Нічого не знайдено')])); found.hidden = false;
    } catch (e) { toast(e.message, true); } }, 250); }});
  const clock = h('span', {class: 'clock'}), tick = () => { clock.textContent = new Date().toLocaleTimeString('uk-UA', {hour: '2-digit', minute: '2-digit'}); }; tick();
  $('#app').replaceChildren(h('div', {id: 'top'}, h('button', {class: 't', id: 'menu', 'aria-label': 'Меню', onclick: () => nav.classList.toggle('open')}, icon('menu')), h('a', {class: 'logo', href: '#/', title: C().title || 'СРМ'}, C().title || 'СРМ'),
    dropdown(h('button', {class: 't', 'aria-label': 'Створити'}, icon('plus'), h('span', {class: 'word'}, 'Створити')), close => make.map(n => h('button', {onclick: () => { close(); edit(n, defaults(n)); }}, MAKE[n] || M.entities[n].one)), 'l'), M.reports.length && ib('chart', 'Звіти', '', '#/reports'),
    h('div', {class: 'find', onfocusout: e => { if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) found.hidden = true; }, onkeydown: e => { if (e.key === 'Escape') found.hidden = true; }}, find, found), canE('posts') && ib('news', 'Свіжі новини', '', '#/feed'), ib('chat', 'Чат', 'chat', '#/chat'), ib('todo', 'Мої завдання', 'todo', '#/todo'), h('span', {class: 'ib2'}, ib('people', 'Консультант', '', '#/consultant')), ib('note', 'Нотатки', '', '#/notes'), canE('letters') && ib('mail', 'Вхідна пошта', '', '#/letters'), ib('bell', 'Сповіщення', 'bell', '#/notifications'), h('span', {class: 'sp'}), h('span', {class: 'demo'}, 'Вигадані дані'),
    clock,
    h('div', {class: 'tm'}, dropdown(h('button', {class: 't', 'aria-label': 'Облік часу', title: 'Облік часу'}, icon('clock'), h('span', {id: 'timer'})), timerMenu)),
    dropdown(h('button', {class: 't', 'aria-label': 'Мій профіль'}, icon('user'), h('span', {class: 'uname'}, M.user.name)), close => [h('div', {style: {padding: '8px 12px'}}, h('b', {}, M.user.name), h('div', {class: 'mut'}, M.user.role)), h('a', {href: '#/profile/' + M.user.id, onclick: close}, 'Мій профіль'), h('a', {href: '#/me', onclick: close}, 'Змінити профіль'), h('a', {href: '#/time', onclick: close}, 'Мій робочий час'), M.user.is_admin && h('a', {href: '#/time?all=1', onclick: close}, 'Весь робочий час'),
      h('button', {onclick: () => { close(); password(); }}, 'Змінити пароль'), h('button', {onclick: act(async () => { await api('logout', 'POST'); M = null; clearInterval(pollTimer); login(); })}, 'Вийти')])),
  h('div', {class: 'shell'}, nav, h('main', {id: 'main'})));
  clearInterval(pollTimer); pollTimer = setInterval(() => { tick(); poll(); }, 30000); poll();
  const first = M.prefs.start ?? C().start; if (first && !location.hash.slice(2) && !shownHash) location.hash = '#/' + first; else { shownHash = null; route(); }
}
const from = {}; // останній вигляд кожного списку
let turn = 0, live; // live: таймер відкритої сторінки
// ---------- вікна і форми ----------
function modal(title, body, submit, label = 'Зберегти') {
  const err = h('div', {class: 'err', hidden: true, role: 'alert'}), ok = h('button', {class: 'pri'}, label);
  const d = h('dialog', {'aria-label': title, onclose: () => d.remove()}, h('form', {novalidate: true, onsubmit: async e => {
    e.preventDefault(); ok.disabled = true; err.hidden = true;
    try { await submit(); d.close(); } catch (x) { err.textContent = x.message; err.hidden = false; err.scrollIntoView({block: 'center'}); }
    ok.disabled = false;
  }}, h('div', {class: 't'}, title), h('div', {class: 'b'}, err, body), h('div', {class: 'f'}, h('button', {type: 'button', onclick: () => d.close()}, 'Скасувати'), ok)));
  document.body.append(d); d.showModal();
  return d;
}
const confirmBox = (title, text, label, fn) => modal(title, h('p', {}, text), fn, label);
function select(opts, value, empty) {
  const s = h('select', {}, empty != null && h('option', {value: ''}, empty), opts.map(([v, t]) => h('option', {value: v}, t)));
  s.value = value ?? ''; return s;
}
const listOpts = (list, cur) => (M.lists[list] || []).filter(x => x.active || x.id === cur).map(x => [x.id, x.value]);
function refInput(name, id, label) {
  let val = id || null, timer, seq = 0;
  const inp = h('input', {type: 'text', placeholder: 'Почніть вводити', value: label || '', autocomplete: 'off'}), box = h('div', {class: 'opts', hidden: true});
  let shown = label || '';
  const load = async () => {
    const n = ++seq;
    try {
      const r = await api(`options/${name}?q=` + encodeURIComponent(inp.value === shown ? '' : inp.value));
      if (n !== seq) return;
      box.replaceChildren(...(r.length ? r.map(o => h('button', {type: 'button', onclick: () => { val = o.id; inp.value = shown = o.label; box.hidden = true; }},
        o.label, ' ', h('span', {class: 'mut'}, /^\d{4}-/.test(o.hint) ? day(o.hint) : o.hint))) : [h('div', {class: 'empty', style: {padding: '9px'}}, 'Нічого не знайдено')]));
      box.hidden = false;
    } catch (e) { toast(e.message, true); }
  };
  inp.addEventListener('focus', load);
  inp.addEventListener('input', () => { val = null; clearTimeout(timer); timer = setTimeout(load, 200); });
  const w = h('div', {class: 'ref', onfocusout: e => { if (!w.contains(e.relatedTarget)) { box.hidden = true; if (!val) inp.value = shown = ''; } }}, inp, box);
  // Safari/Chrome: щоб клік по варіанту не закрив список раніше
  box.addEventListener('mousedown', e => e.preventDefault());
  return [w, () => val];
}
function checklist(items) {
  const box = h('div', {}), add = (t = '', d = false) => {
    const c = h('input', {type: 'checkbox', 'aria-label': 'Виконано'}); c.checked = d;
    const r = h('div', {class: 'row', style: {flexWrap: 'nowrap', marginBottom: '6px'}}, c, h('input', {type: 'text', value: t, 'aria-label': 'Пункт'}), h('button', {type: 'button', class: 'sm', onclick: () => r.remove()}, 'Прибрати'));
    box.append(r);
  };
  items.forEach(i => add(i.t, i.d));
  return [h('div', {}, box, h('button', {type: 'button', class: 'sm', onclick: () => add()}, 'Додати пункт')),
    () => [...box.children].map(r => ({d: r.children[0].checked, t: r.children[1].value}))];
}
function chips(opts, v) {
  const on = new Set(v || []), box = h('div', {class: 'chips'}, opts.map(([k, t]) => { const c = h('input', {type: 'checkbox', value: k}); c.checked = on.has(k); return h('label', {}, c, t); }));
  return [box, () => [...box.querySelectorAll('input')].filter(c => c.checked).map(c => +c.value)];
}
function itemsInput(v) {
  const num = x => parseFloat(String(x).replace(/\s/g, '').replace(',', '.')) || 0, body = h('tbody', {}), sum = h('div', {class: 'sumbox'});
  const read = () => [...body.children].map(r => { const i = r.querySelectorAll('input'); return {n: i[0].value, q: i[1].value, p: i[2].value, d: i[3].value || 0}; });
  const calc = () => { const r = read(), one = i => Math.round(num(i.q) * num(i.p) * (100 - num(i.d))) / 100, all = r.reduce((s, i) => s + num(i.q) * num(i.p), 0), tot = Math.round(r.reduce((s, i) => s + num(i.q) * num(i.p) * (100 - num(i.d)), 0)) / 100;
    [...body.children].forEach((x, n) => { x.querySelector('.sm.n').textContent = money(one(r[n])); }); sum.replaceChildren(h('div', {}, 'Підсумок: ', money(Math.round(all * 100) / 100)), h('div', {}, 'Знижка: -', money(Math.round((all - tot) * 100) / 100)), h('div', {}, 'Разом: ', money(tot), ' грн')); };
  const add = (i = {q: 1}) => { const s = h('td', {class: 'n sm'}), f = (k, t) => h('td', {}, h('input', {value: i[k] ?? '', 'aria-label': t, oninput: calc, inputmode: k === 'n' ? null : 'decimal'})), r = h('tr', {}, f('n', 'Позиція'), f('q', 'Кількість'), f('p', 'Ціна'), f('d', 'Знижка, %'), s, h('td', {}, h('button', {type: 'button', class: 'sm', onclick: () => { r.remove(); calc(); }}, 'Прибрати'))); body.append(r); calc(); };
  (v || []).forEach(add); calc();
  const pick = h('select', {'aria-label': 'Додати з прайсу', style: {width: 'auto'}, hidden: true}, h('option', {value: ''}, 'Додати з прайсу'));
  if (can('prices')) api('prices?size=1000&sort=title&dir=asc').then(d => { pick.append(...d.rows.map(p => h('option', {value: p.id}, `${p.title}, ${money(p.price)} грн`))); pick.hidden = !d.rows.length; pick.onchange = () => { const p = d.rows.find(x => x.id === +pick.value); pick.value = ''; if (p) add({n: p.title, q: 1, p: p.price, d: p.discount || 0}); }; }).catch(() => {});
  return [h('div', {}, h('div', {class: 'scroll'}, h('table', {class: 'items'}, h('thead', {}, h('tr', {}, ['Позиція', 'К-сть', 'Вартість, грн', 'Знижка, %', 'Сума, грн', ''].map(t => h('th', {}, t)))), body)), h('div', {class: 'row', style: {marginTop: '8px'}}, h('button', {type: 'button', class: 'sm', onclick: () => add()}, 'Додати рядок'), pick, h('span', {style: {flex: 1}}), sum)), read];
}
function field(f, v, rec) {
  let el, get;
  switch (f.type) {
    case 'list': el = select(listOpts(f.list, v), v, f.required && v ? null : 'Не вибрано'); break;
    case 'user': el = select(M.users.filter(u => u.active || u.id === v).map(u => [u.id, u.name]), v, 'Не призначено'); break;
    case 'ref': [el, get] = refInput(f.ref, v, rec[f.key + '_label']); break;
    case 'choice': el = select(Object.entries(f.choices), v, f.required && v ? null : 'Не вибрано'); break;
    case 'multi': [el, get] = chips((M.lists[f.list] || []).filter(x => x.active || (v || []).includes(x.id)).map(x => [x.id, x.value]), v); break;
    case 'users': [el, get] = chips(M.users.filter(u => u.active || (v || []).includes(u.id)).map(u => [u.id, u.name]), v); break;
    case 'items': [el, get] = itemsInput(v); break;
    case 'datetime': el = h('input', {type: 'datetime-local', value: (v || '').replace(' ', 'T')}); break;
    case 'bool': el = h('input', {type: 'checkbox'}); el.checked = !!v; get = () => el.checked; break;
    case 'checklist': [el, get] = checklist(v || []); break;
    case 'questions': [el, get] = questionsInput(v); break;
    case 'textarea': el = h('textarea', {value: v}); break;
    case 'date': el = h('input', {type: 'date', value: v}); break;
    case 'secret': el = h('input', {type: 'password', autocomplete: 'new-password', placeholder: v ? 'Збережено. Введіть новий, щоб змінити' : ''}); break;
    case 'number': el = h('input', {type: 'number', min: f.min, max: f.max, value: v}); break;
    case 'money': el = h('input', {inputmode: 'decimal', value: v}); break;
    default: el = h('input', {type: f.type === 'phone' ? 'tel' : 'text', value: v});
  }
  const name = f.required ? [h('i', {class: 'req'}, '* '), f.label] : f.label;
  const wrap = f.type === 'bool' ? h('label', {class: 'ck'}, el, name)
    : h(['checklist', 'items', 'multi', 'users', 'questions'].includes(f.type) ? 'div' : 'label', {class: 'fl' + (['textarea', 'checklist', 'items', 'questions'].includes(f.type) ? ' w' : '')}, h('span', {}, name), el);
  return [wrap, get || (() => el.value)];
}
// ці розділи в попередній СРМ відкривали форму окремою сторінкою, решта вікном
const PAGE_FORM = new Set(['students', 'announcements', 'articles', 'surveys', 'goals', 'forms', 'templates', 'task_templates', 'orders', 'outgoing', 'shipments', 'applications', 'msg_templates']);
function edit(name, rec = {}, done, only) {
  if ((M.entities[name].view.form || PAGE_FORM.has(name)) && !only) { openForm(name, rec, done); return; }
  const E = M.entities[name], get = {};
  const fs = E.fields.filter(f => !f.readonly && f.type !== 'photo' && (!only || only.includes(f.key)) && (f.type !== 'ref' || canE(f.ref)) && !(f.sens && M.user.perms.sensitive !== 'write')), groups = [...new Set(fs.map(f => f.g || ''))].sort((a, b) => (a ? 1 : 0) - (b ? 1 : 0));
  const body = h('div', {class: 'fields'}, groups.map(g => [g && !only && h('h3', {}, g), fs.filter(f => (f.g || '') === g).map(f => {
    const [w, get1] = field(f, rec[f.key], rec); get[f.key] = get1; return w;
  })]), name in {contracts: 1, invoices: 1} && !only && h('p', {class: 'mut w'}, 'Якщо додати позиції, сума порахується з них.'));
  modal(rec.id ? `${E.one}: ${rec._label}` : E.view.new || `${E.one}: новий запис`, body, async () => {
    const data = {};
    for (const k in get) data[k] = get[k]();
    const r = await api(rec.id ? `${name}/${rec.id}` : name, rec.id ? 'PUT' : 'POST', data);
    toast('Збережено');
    if (done) await done(rec.id || r.id); else if (rec.id) refresh(); else go(`${name}/${r.id}`);
  });
}
const defaults = name => {
  const t = M.today, me = M.user.id, code = (l, c) => (M.lists[l].find(x => x.code === c) || {}).id, now = `${t} ${new Date().toTimeString().slice(0, 5)}`, d = {date: t, manager_id: me}, c = C();
  return {leads: {status_id: c.lead_status || code('lead_status', 'new'), type_id: c.lead_type, source_id: c.lead_source, public: c.lead_public, manager_id: (c.lead_auto || []).length ? null : me}, tasks: {status_id: c.task_status || code('task_status', 'todo'), priority_id: c.task_priority, start: t, assignee_id: me}, events: {start: now, kind: 'meet'}, blocks: {manager_id: me, start: t}, plans: {date: t, kind: 'plan'}, letters: {text: M.prefs.sign ? '\n\n' + M.prefs.sign : ''}, contracts: {...d, status_id: code('contract_status', 'draft')}, invoices: {...d, due: shift(t, c.inv_days ?? 7), purpose: c.inv_purpose, note: c.inv_note}, payments: {date: t}, students: {manager_id: me},
    proposals: {...d, open_till: shift(t, c.prop_days ?? 14), status_id: code('proposal_status', 'draft')}, waybills: d, expenses: {date: t}, projects: {start: t, manager_id: me, status_id: code('project_status', 'todo')}, calls: {at: now, manager_id: me}, goals: {start: t}, announcements: {date: t}, surveys: {start: t},
    orders: {date: t}, outgoing: d, shipments: d, applications: {date: t}, todo: {date: t}, reminders: {at: now, user_id: me}, tunnels: {active: 1}, products: {}, moves: {date: t, kind: 'sale', store_id: (M.lists.store.find(x => x.active) || {}).id, qty: 1}, currencies: {date: t}, sms: {date: t, audience: 'students'}, posts: {}, processes: {event: 'create', action: 'task', section: 'leads'}}[name] || {};
};
function password() {
  const mk = (t, a) => { const i = h('input', {type: 'password', autocomplete: a}); return [h('label', {class: 'fl w'}, h('span', {}, t), i), i]; };
  const [a, x] = mk('Поточний пароль', 'current-password'), [b, y] = mk('Новий пароль, від 10 символів', 'new-password');
  modal('Зміна пароля', h('div', {class: 'fields'}, a, b), async () => { await api('password', 'POST', {old: x.value, new: y.value}); toast('Пароль змінено'); });
}

// ---------- таблиці ----------
const COLS = name => {
  const E = M.entities[name], all = [...E.fields, ...E.computed];
  if (!E.view.cols) return all.filter(f => f.table);
  return [...E.view.cols.map(c => { const [k, t] = Array.isArray(c) ? c : [c], f = all.find(x => x.key === k); return f && (t ? {...f, label: t} : f); }).filter(Boolean), ...all.filter(f => f.custom && f.table)];
};
// статус у рядку списку змінюється одразу, без відкриття картки
function statusCell(name, r, f) {
  const x = item(f.list, r[f.key]); if (!x) return '';
  if (!canE(name, true)) return ltag(x);
  const b = h('button', {class: 'tag st ' + (TONE[x.code] || ''), title: 'Змінити статус', style: x.color ? {borderColor: x.color, background: x.color + '22'} : {}}, x.value), ok = name === 'leads' && M.type_statuses[r.type_id];
  const w = dropdown(b, close => listOpts(f.list, r[f.key]).filter(([id]) => id !== r[f.key] && (!ok || ok.includes(id))).map(([id, t]) => h('button', {onclick: async () => {
    close(); if (item(f.list, id).code === 'refused' && name === 'leads') return edit(name, {...r, status_id: id}, refresh, ['status_id', 'reason_id', 'substatus_id', 'note']);
    try { await api(`${name}/${r.id}`, 'PUT', {[f.key]: id}); toast('Статус: ' + t); } catch (e) { toast(e.message, true); } refresh();
  }}, t)));
  b.addEventListener('click', () => { const d = w.querySelector('.drop'); if (!d) return; const p = b.getBoundingClientRect(), H = Math.min(d.scrollHeight + 14, innerHeight * .6); Object.assign(d.style, {position: 'fixed', left: Math.min(p.left, innerWidth - 230) + 'px', top: (p.bottom + H > innerHeight ? Math.max(8, p.top - H) : p.bottom + 4) + 'px', maxHeight: '60vh'}); addEventListener('scroll', () => d.remove(), {once: true}); });
  return w;
}
function grid(name, rows, {cols, sort, dir, onsort, pick, cur} = {}) {
  cols = cols || COLS(name);
  if (!rows.length) return h('p', {class: 'empty'}, 'Записів не знайдено');
  const lead = ['leads', 'students', 'parents'].includes(name), num = f => ['money', 'number'].includes(f.type) ? 'n' : '';
  const th = (k, t, c) => h('th', {class: c, 'aria-sort': sort === k ? (dir === 'asc' ? 'ascending' : 'descending') : null},
    onsort ? h('button', {onclick: () => onsort(k)}, t, h('span', {class: 'srt', 'aria-hidden': 'true'}, sort === k ? (dir === 'asc' ? '▲' : '▼') : '⇅')) : t);
  return h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, pick && h('th', {}, h('input', {type: 'checkbox', 'aria-label': 'Вибрати всі', onchange: e => pick(null, e.target.checked)})), th('id', '№'), lead && th('_label', "Ім'я"), cols.map(f => th(f.key, f.label, num(f))))),
    h('tbody', {}, rows.map(r => {
      const url = name === 'payments' ? `invoices/${r.invoice_id}` : `${name}/${r.id}`;
      const main = t => h('a', {href: '#/' + url}, t);
      return h('tr', {class: 'go' + (r.id === cur ? ' cur' : ''), onclick: e => { if (!e.target.closest('a,button,input') && !String(getSelection())) go(url); }},
        pick && h('td', {}, h('input', {type: 'checkbox', class: 'pk', value: r.id, 'aria-label': 'Вибрати: ' + r._label, onchange: e => pick(r.id, e.target.checked)})), h('td', {}, main(r.id)),
        lead && h('td', {}, main(r._label)), cols.map((f, i) => h('td', {class: num(f)}, f.key === 'status_id' ? statusCell(name, r, f) : f.type === 'bool' ? (r[f.key] ? h('span', {class: 'tag good'}, 'Так') : h('span', {class: 'mut'}, 'Ні')) : !lead && !i && f.type !== 'ref' ? main(show(f, r) || r._label) : f.type === 'user' && r[f.key] ? [ava(r[f.key]), ' ', userName(r[f.key])]
          : f.type === 'textarea' ? String(r[f.key] || '').slice(0, 90) : show(f, r))));
    }))));
}
const headRow = t => h('div', {class: 'head'}, h('h1', {}, t), h('span', {class: 'sp'}), h('span', {class: 'crumbs'}, h('a', {href: '#/'}, 'Дашборди'), ' / ' + t));
const has = x => Array.isArray(x) ? x.some(has) : x != null && x !== false && x !== '';
const head = (t, ...x) => h('div', {}, headRow(t), has(x) && h('div', {class: 'card tool'}, x));
const ibtn = (i, t, fn, c = '') => h('button', {class: 'sq ' + c, title: t, 'aria-label': t, onclick: fn}, icon(i));
const tabRow = rows => h('div', {class: 'ltabs', role: 'navigation', 'aria-label': 'Вкладки'}, rows.map(([url, t, n, on]) => h('a', {href: '#/' + url, class: on ? 'on' : '', 'aria-current': on ? 'page' : null}, t, n ? h('span', {class: 'cnt'}, n) : '')));
// ---------- дошка ----------
async function board(name, q) {
  const E = M.entities[name], isL = name === 'leads', L = BOARD[name], grp = q.get('grp') || 'main', w = canE(name, true), okS = isL && M.type_statuses[q.get('f_type_id')], sts = M.lists[L].filter(s => s.active && (!isL || s.grp === grp) && (!okS || okS.includes(s.id))), lim = (isL ? C().lead_board : name === 'tasks' ? C().task_board : 0) || 40, srt = isL && C().lead_sort || 'id';
  const set = o => { for (const k in o) o[k] ? q.set(k, o[k]) : q.delete(k); go(name + '?' + q); };
  const flt = E.fields.filter(f => f.filter && f.key !== 'status_id' && ['list', 'user', 'bool'].includes(f.type)).slice(0, 5), extra = [...q].filter(([k]) => k.startsWith('f_')).map(([k, v]) => `&${k}=${encodeURIComponent(v)}`).join('');
  const data = await Promise.all(sts.map(s => api(`${name}?size=${lim}&sort=${srt}&dir=${srt === 'id' ? 'desc' : 'asc'}&f_status_id=${s.id}${extra}`)));
  const move = async (r, to) => {
    if (r.status_id === to) return;
    if (isL && item(L, to).code === 'refused') return edit(name, {...r, status_id: to}, refresh, ['status_id', 'reason_id', 'substatus_id', 'note']);
    try { await api(`${name}/${r.id}`, 'PUT', {status_id: to}); toast('Переміщено: ' + item(L, to).value); } catch (e) { toast(e.message, true); }
    refresh();
  };
  const all = M.lists[L].filter(s => s.active).map(s => [s.id, s.value]), due = r => isL ? r.next_date : r.due, closed = r => ['done', 'cancelled', 'won', 'refused'].includes(item(L, r.status_id).code);
  const cardOf = r => {
    const s = select(all, r.status_id), d = due(r), late = d && d < M.today && !closed(r); s.setAttribute('aria-label', 'Статус'); s.onchange = () => { const v = +s.value; s.value = r.status_id; move(r, v); };
    return h('div', {class: 'lead', draggable: w, ondragstart: e => e.dataTransfer.setData('text/plain', JSON.stringify({id: r.id}))},
      h('a', {href: `#/${name}/${r.id}`, draggable: 'false'}, isL ? r._label : r.title || r._label), r.child_first && h('div', {}, 'Дитина: ' + r.child_first), (r.hot || r.important) && h('div', {}, r.hot ? h('span', {class: 'tag bad'}, 'Палаюче') : '', r.important ? h('span', {class: 'tag warn'}, 'Важливе') : ''),
      h('div', {class: 'mut'}, (isL ? [(item('lead_type', r.type_id) || {}).value, (item('location', r.location_id) || {}).value] : [r.lead_id_label || r.student_id_label, r.total && money(r.total) + ' грн', userName(r.assignee_id || r.manager_id)]).filter(Boolean).join(', ')),
      r.progress != null && h('div', {class: 'mut'}, `Виконано: ${r.progress}%`), d && h('div', {class: late ? 'neg' : 'mut'}, `${late ? 'Прострочено' : isL ? 'Контакт' : 'До'}: ${day(d)}`), w && s);
  };
  const by = new Map(data.flatMap(d => d.rows).map(r => [r.id, r]));
  const sel = (o, k, cur, t) => { const s = select(o, cur, t); s.setAttribute('aria-label', t || 'Воронка'); s.onchange = () => set({[k]: s.value}); return s; };
  return h('div', {}, head(E.title, w && h('button', {class: 'pri', onclick: () => edit(name, defaults(name))}, icon('pluso'), E.view.new || 'Додати'), h('button', {class: 'blue', onclick: () => go(name + '?view=table')}, icon('list'), 'Таблиця')),
    h('div', {class: 'filters'}, isL && sel([['main', 'Вступ'], ['side', 'Відмова й резерв'], ['campaign', 'Передпідписна кампанія']], 'grp', grp, null), flt.map(f => sel(f.type === 'user' ? M.users.map(u => [u.id, u.name]) : f.type === 'bool' ? [['1', 'Так'], ['0', 'Ні']] : listOpts(f.list), 'f_' + f.key, q.get('f_' + f.key), f.label + ': усі'))),
    h('div', {class: 'board'}, sts.map((s, i) => {
      const c = h('div', {class: 'col', ondragover: e => { e.preventDefault(); c.classList.add('over'); }, ondragleave: e => { if (!c.contains(e.relatedTarget)) c.classList.remove('over'); },
        ondrop: e => { e.preventDefault(); c.classList.remove('over'); try { const r = by.get(JSON.parse(e.dataTransfer.getData('text/plain')).id); if (r) move(r, s.id); } catch { /* перетягнуто щось інше */ } }},
      h('h3', {style: s.color ? {background: s.color} : {}}, s.value, h('span', {}, data[i].total)), h('div', {class: 'list'}, data[i].rows.map(cardOf), data[i].total > data[i].rows.length && h('a', {href: `#/${name}?view=table&f_status_id=${s.id}${extra}`}, `Показати всі ${data[i].total}`)));
      return c;
    })));
}

// ---------- картка запису ----------
const REL = {tasks: 'parent_id', products: 'product_id', students: 'student_id', leads: 'lead_id', projects: 'project_id', contracts: 'contract_id', invoices: 'invoice_id'};
const PRINT = ['contracts', 'invoices', 'proposals', 'waybills', 'orders', 'outgoing', 'applications'];
// Кнопки картки; спільні для всіх видів карток
function actions(name, r, w) {
  const E = M.entities[name], id = r.id, btn = [];
  const code = f => (item(E.fields.find(x => x.key === f).list, r[f]) || {}).code;
  const post = (p, b) => async () => { await api(p, 'POST', b); refresh(); };
  if (name === 'leads' && w && !r.student_id && can('students', true)) btn.push(h('button', {class: 'pri', onclick: () => confirmBox('Перетворити на учня', 'Буде створено картку учня і контакт одного з батьків. Дані візьмемо з ліда.', 'Перетворити',
    async () => { const x = await api(`leads/${id}/convert`, 'POST'); toast('Учня створено'); go('students/' + x.id); })}, 'Перетворити на учня'));
  if (name === 'students' && w) for (const [k, t] of [['mother_id', 'Додати матір'], ['father_id', 'Додати батька']]) if (!r[k])
    btn.push(h('button', {onclick: () => edit('parents', {}, async p => { await api('students/' + id, 'PUT', {[k]: p}); refresh(); })}, t));
  if (name === 'students' && can('contracts', true)) btn.push(h('button', {class: 'pri', onclick: () => edit('contracts', {...defaults('contracts'), student_id: id, student_id_label: r._label,
    payer_id: r.mother_id || r.father_id || r.guardian_id, payer_id_label: r.mother_id_label || r.father_id_label || r.guardian_id_label, location_id: r.location_id, class_id: r.class_id, year_id: r.year_id})}, 'Новий договір'));
  if (name === 'invoices' && w) {
    if (r.state === 'draft') btn.push(h('button', {class: 'pri', onclick: act(post(`invoices/${id}/issue`), 'Рахунок виставлено')}, 'Виставити'));
    if (r.state === 'issued' && r.paid < r.amount) btn.push(h('button', {class: 'pri', onclick: () => edit('payments', {date: M.today, invoice_id: id, invoice_id_label: r.number, amount: Math.round((r.amount - r.paid) * 100) / 100,
      method_id: (M.lists.pay_method.find(x => x.active) || {}).id}, refresh, ['date', 'amount', 'method_id', 'transaction_ref', 'note', 'invoice_id'])}, 'Внести оплату'));
    if (r.state !== 'cancelled' && !r.paid) btn.push(h('button', {class: 'bad', onclick: () => confirmBox('Скасувати рахунок', `Рахунок ${r.number} буде скасовано. Повернути його не можна, але за графіком можна виставити новий.`, 'Скасувати рахунок', post(`invoices/${id}/cancel`))}, 'Скасувати рахунок'));
  }
  if (['leads', 'students'].includes(name) && can('tasks', true)) btn.push(h('button', {onclick: () => edit('tasks', {...defaults('tasks'), [name === 'leads' ? 'lead_id' : 'student_id']: id, [(name === 'leads' ? 'lead_id' : 'student_id') + '_label']: r._label}, refresh)}, 'Нове завдання'));
  if (w) btn.push(h('button', {onclick: () => edit(name, r)}, 'Змінити'));
  if (w && (name !== 'invoices' || r.state === 'draft')) btn.push(h('button', {class: 'bad', onclick: () => confirmBox('Видалити запис', `«${r._label}» зникне зі списків.`, 'Видалити', async () => { await api(`${name}/${id}`, 'DELETE'); toast('Видалено'); go(name); })}, 'Видалити'));
  if (PRINT.includes(name)) btn.push(h('button', {onclick: () => go(`print/${name}/${id}`)}, 'Друк'));
  if (name === 'tasks' && !C().no_timer) btn.push(h('button', {onclick: act(async () => { await api('timer/start', 'POST', {task_id: id}); poll(); refresh(); }, 'Час пішов')}, 'Почати роботу'));
  btn.push(...moreButtons(name, r, w));
  return btn;
}
async function card(name, id, q) {
  if (name === 'leads') return leadCard(id, q);
  if (name === 'students') return studentCard(id, q);
  if (name === 'tasks') return taskCard(id, q);
  if (name === 'projects') return projectCard(id, q);
  if (DOCS[name]) return docCard(name, id, q);
  const E = M.entities[name], r = await api(`${name}/${id}`), rel = r._rel, w = canE(name, true);
  const btn = actions(name, r, w), code = f => (item(E.fields.find(x => x.key === f).list, r[f]) || {}).code;
  const all = [...E.fields, ...E.computed].filter(f => !['checklist', 'photo', 'questions'].includes(f.type)), dlOf = (fs, empty) => h('dl', {}, fs.map(f => [f, show(f, r)]).filter(x => empty || x[1] !== '').map(([f, v]) => [h('dt', {}, f.label), h('dd', {}, v === '' ? h('span', {class: 'mut'}, 'Не вказано') : v)]));
  const right = [];
  if (name === 'contracts') right.push(scheduleBox(r, rel.schedule, code('status_id')));
  if (name === 'surveys') right.push(r.options ? voteBox(id, rel) : '', ...questionsBox(id, rel));
  if (['articles', 'announcements'].includes(name)) right.push(box('Обкладинка', r.cover_id ? h('img', {class: 'cover', src: '/api/photo/' + r.cover_id, alt: ''}) : '', photoBtn(name, r, 'cover_id', w, 'Додати обкладинку')));
  if (name === 'tasks' && r.checklist.length) right.push(h('div', {class: 'card'}, h('h2', {}, 'Чек-лист'), r.checklist.map((x, i) => {
    const c = h('input', {type: 'checkbox', disabled: !w}); c.checked = x.d;
    c.onchange = async () => { r.checklist[i].d = c.checked; try { await api('tasks/' + id, 'PUT', {checklist: r.checklist}); } catch (e) { c.checked = r.checklist[i].d = !c.checked; toast(e.message, true); } };
    return h('label', {class: 'row'}, c, x.t);
  })));
  if (rel.time) right.push(h('div', {class: 'card'}, h('h2', {}, 'Витрачений час'), simple(['Хто', 'Початок', 'Кінець', 'Примітка'], rel.time.map(t => [userName(t.user_id), stamp(t.start), t.end ? stamp(t.end) : 'Триває', t.note]))));
  if (rel.activities && !r.no_comments) right.push(history(name, id, rel.activities, w || ['announcements', 'articles'].includes(name)));
  const tabs = [['', 'Загальне', null, () => h('div', {class: right.length ? 'cols' : ''}, h('div', {class: 'card'}, dlOf(all.filter(f => !f.g || name === 'contracts')), h('p', {class: 'mut'}, 'Створено: ' + stamp(r.created_at) + (r.created_by && !(r.hide_name && !M.user.is_admin) ? ', ' + userName(r.created_by) : ''))), right.length ? h('div', {}, right) : ''), 'Картка']];
  if (name !== 'contracts') for (const g of new Set(all.map(f => f.g).filter(Boolean))) tabs.push(['g:' + g, g, null, () => h('div', {class: 'card'}, h('h2', {}, g), dlOf(all.filter(f => f.g === g), true)), 'Картка']);
  if (name === 'students' && can('finance')) tabs.push(['fin', 'Фінансовий звіт', null, () => { const n = k => (rel[k] || []), inv = n('invoices').filter(x => x.state === 'issued'), sm = (a, k) => a.reduce((s, x) => s + Math.round((x[k] || 0) * 100), 0) / 100, i = sm(inv, 'amount'), p = sm(inv, 'paid');
    return h('div', {class: 'card'}, h('h2', {}, 'Фінансовий звіт'), simple(['Показник', 'Сума, грн'], [['Виставлено рахунків', money(i)], ['Оплачено', money(p)], ['Залишок', money(Math.round((i - p) * 100) / 100)], ['Прострочено', money(sm(inv.filter(x => x.status === 'overdue'), 'amount') - sm(inv.filter(x => x.status === 'overdue'), 'paid'))], ...(rel.expenses ? [['Витрати на учня', money(sm(rel.expenses, 'amount'))]] : [])])); }, "Пов'язане"]);
  for (const k in rel) if (M.entities[k] && Array.isArray(rel[k])) tabs.push([k, name === 'tasks' && k === 'tasks' ? 'Підзадачі' : name === 'parents' && k === 'students' ? 'Діти' : M.entities[k].title, rel[k].length, () => {
    const pre = {...defaults(k), [REL[name]]: id, [REL[name] + '_label']: r._label};
    if (['contracts', 'invoices'].includes(name)) Object.assign(pre, {student_id: r.student_id, student_id_label: r.student_id_label});
    if (name === 'contracts') pre.company_id = r.company_id;
    if (k === 'contracts') Object.assign(pre, {payer_id: r.mother_id || r.father_id || r.guardian_id, payer_id_label: r.mother_id_label || r.father_id_label || r.guardian_id_label, location_id: r.location_id, class_id: r.class_id, year_id: r.year_id});
    if (name === 'invoices' && k === 'payments') return paymentsBox(rel.payments, w);
    return h('div', {class: 'card'}, h('div', {class: 'row', style: {marginBottom: '12px'}}, h('h2', {style: {margin: 0, flex: 1}}, M.entities[k].title), REL[name] && canE(k, true) && !['payments', 'leads'].includes(k) && h('button', {class: 'pri sm', onclick: () => edit(k, pre, refresh)}, 'Додати')), grid(k, rel[k], {cols: COLS(k).filter(f => f.key !== REL[name])}));
  }, "Пов'язане"]);
  if (rel.siblings?.length) tabs.push(['sib', "Пов'язані особи", rel.siblings.length, () => h('div', {class: 'card'}, h('h2', {}, 'Брати й сестри'), grid('students', rel.siblings)), "Пов'язане"]);
  if (rel.files) tabs.push(['files', 'Файли', rel.files.length, () => filesBox(rel.files, w, {entity: name, entity_id: id}), "Пов'язане"]);
  const cur = tabs.find(t => t[0] === (q?.get('tab') || '')) || tabs[0], bodyEl = cur[3]();
  return h('div', {}, head(r._label, btn), tabs.length < 2 ? bodyEl : h('div', {class: 'card tabbed'}, tabRow(tabs.map(t => [`${name}/${id}${t[0] ? '?tab=' + encodeURIComponent(t[0]) : ''}`, t[1], t[2], t === cur])), bodyEl));
}
// вкладки ліворуч: [група, адреса, назва, кількість, відкрита]
function sideTabs(rows, body) {
  let g = null;
  return h('div', {class: 'side'}, h('div', {class: 'card tabs noprint'}, rows.map(([grp, url, t, n, on]) => { const top = grp !== g && h('b', {}, grp); g = grp; return [top, h('a', {href: '#/' + url, class: on ? 'on' : '', 'aria-current': on ? 'page' : null}, t, n ? h('span', {}, n) : '')]; })), h('div', {}, body));
}
function history(name, id, rows, w) {
  const KIND = {comment: 'Коментар', call: 'Дзвінок', meeting: 'Зустріч', status: 'Зміна'};
  const k = select([['comment', 'Коментар'], ['call', 'Дзвінок'], ['meeting', 'Зустріч']], 'comment'), res = select(listOpts('call_result'), '', 'Результат дзвінка'), t = h('textarea', {placeholder: 'Що сталося', 'aria-label': 'Текст'});
  const rep = h('select', {'aria-label': 'Готова відповідь', hidden: true}, h('option', {value: ''}, 'Готова відповідь'));
  if (w && canE('replies')) api('replies?size=200&sort=title&dir=asc').then(d => { rep.append(...d.rows.map(x => h('option', {value: x.id}, x.title))); rep.hidden = !d.rows.length; rep.onchange = () => { const x = d.rows.find(y => y.id === +rep.value); rep.value = ''; if (x) t.value = (t.value ? t.value + '\n' : '') + x.text; }; }).catch(() => {});
  k.setAttribute('aria-label', 'Тип запису'); res.setAttribute('aria-label', 'Результат дзвінка'); res.hidden = true; k.onchange = () => { res.hidden = k.value !== 'call'; };
  return h('div', {class: 'card'}, h('h2', {}, 'Історія'), w && h('div', {}, h('div', {class: 'row', style: {flexWrap: 'nowrap', marginBottom: '8px'}}, k, res, rep), t,
    h('button', {class: 'pri', style: {marginTop: '8px'}, onclick: act(async () => { await api(`${name}/${id}/activity`, 'POST', {kind: k.value, text: t.value, call_result_id: res.value}); refresh(); }, 'Додано')}, 'Додати запис')),
  h('ul', {class: 'log'}, rows.map(a => h('li', {}, h('div', {class: 'mut'}, `${stamp(a.at)}, ${userName(a.user_id)}, ${KIND[a.kind]}`, a.call_result_id && [' ', tag((item('call_result', a.call_result_id) || {}).value)]), a.text && h('div', {class: 'txt'}, a.text)))));
}
function paymentsBox(rows, w) {
  return h('div', {class: 'card'}, h('h2', {}, 'Платежі'), rows.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, ['Дата', 'Спосіб', 'Транзакція'].map(t => h('th', {}, t)), h('th', {class: 'n'}, 'Сума, грн'), h('th'))),
    h('tbody', {}, rows.map(p => h('tr', {}, h('td', {}, day(p.date)), h('td', {}, (item('pay_method', p.method_id) || {}).value), h('td', {}, p.transaction_ref), h('td', {class: 'n'}, money(p.amount)),
      h('td', {}, w && h('button', {class: 'sm bad', onclick: () => confirmBox('Видалити платіж', `Платіж на ${money(p.amount)} грн буде видалено, борг за рахунком зросте.`, 'Видалити', async () => { await api('payments/' + p.id, 'DELETE'); refresh(); })}, 'Видалити'))))))) : h('p', {class: 'empty'}, 'Оплат ще немає'));
}
function scheduleBox(c, rows, code) {
  const w = can('contracts', true), fin = can('finance', true) && !['draft', 'cancelled'].includes(code), ST = M.entities.invoices.computed.find(f => f.key === 'status');
  const n = +(((item('payment_type', c.payment_type_id) || {}).code || '').match(/^t(\d+)$/) || [])[1] || 1;
  const gen = () => {
    const d = h('input', {type: 'date', value: rows.length ? rows[0].due : c.study_start || c.start || c.date}), k = h('input', {type: 'number', min: 1, max: 60, value: rows.filter(r => !r.invoice_id).length || n});
    modal('Рівні платежі щомісяця', h('div', {class: 'fields'}, h('label', {class: 'fl'}, h('span', {}, 'Перший платіж'), d), h('label', {class: 'fl'}, h('span', {}, 'Кількість платежів'), k)),
      async () => { await api(`contracts/${c.id}/schedule`, 'PUT', {first_due: d.value, count: +k.value}); refresh(); }, 'Сформувати');
  };
  const own = () => {
    const box = h('div', {}), fixed = rows.filter(r => r.invoice_id).reduce((s, r) => s + Math.round(r.amount * 100), 0), left = Math.round(c.total * 100) - fixed, info = h('p', {class: 'mut'});
    const num = v => Math.round((parseFloat(String(v).replace(/\s/g, '').replace(',', '.')) || 0) * 100);
    const read = () => [...box.children].map(r => ({due: r.children[0].value, amount: r.children[1].value}));
    const calc = () => { const s = read().reduce((a, r) => a + num(r.amount), 0); info.textContent = `Потрібно: ${money(left / 100)} грн. Розподілено: ${money(s / 100)} грн.` + (s === left ? '' : ` Різниця: ${money((left - s) / 100)} грн.`); };
    const add = (due, a) => { const r = h('div', {class: 'row', style: {flexWrap: 'nowrap', marginBottom: '6px'}}, h('input', {type: 'date', value: due, 'aria-label': 'Строк'}), h('input', {inputmode: 'decimal', value: a, 'aria-label': 'Сума', oninput: calc}), h('button', {type: 'button', class: 'sm', onclick: () => { r.remove(); calc(); }}, 'Прибрати')); box.append(r); };
    rows.filter(r => !r.invoice_id).forEach(r => add(r.due, r.amount)); if (!box.children.length && left) add(M.today, left / 100); calc();
    modal('Свій графік', h('div', {}, info, box, h('button', {type: 'button', class: 'sm', onclick: () => { add('', ''); calc(); }}, 'Додати платіж')), async () => { await api(`contracts/${c.id}/schedule`, 'PUT', {rows: read()}); refresh(); });
  };
  return h('div', {class: 'card'}, h('div', {class: 'row', style: {marginBottom: '10px'}}, h('h2', {style: {margin: 0, flex: 1}}, 'Графік платежів'), w && code !== 'cancelled' && [h('button', {class: 'sm', onclick: gen}, 'Рівні платежі'), h('button', {class: 'sm', onclick: own}, 'Свій графік')]),
    code === 'draft' && h('p', {class: 'mut'}, 'Рахунки можна виставляти, коли договір уже не чернетка.'),
    rows.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, 'Строк'), h('th', {class: 'n'}, 'Сума, грн'), h('th', {}, 'Рахунок'))), h('tbody', {}, rows.map(r => h('tr', {}, h('td', {}, day(r.due)), h('td', {class: 'n'}, money(r.amount)),
      h('td', {}, r.invoice_id ? [can('finance') ? h('a', {href: '#/invoices/' + r.invoice_id}, r.number) : r.number, ' ', tag(ST.choices[r.status], r.status)] : fin ? h('button', {class: 'sm', onclick: act(async () => { await api(`installments/${r.id}/invoice`, 'POST'); refresh(); }, 'Рахунок виставлено')}, 'Виставити рахунок') : h('span', {class: 'mut'}, 'Не виставлено'))))))) : h('p', {class: 'empty'}, 'Графік ще не складено'));
}

addEventListener('DOMContentLoaded', () => start().catch(e => { if (!$('#top') && !$('.login')) $('#app').replaceChildren(h('div', {class: 'err'}, e.message)); }));
