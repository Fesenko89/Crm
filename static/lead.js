'use strict';
// ---------- картка ліда: розташування ----------
Object.assign(SVG, {info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 11v5M12 8v.01', folder: 'M3 6h6l2 2h10v11H3z', users: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M2 20c0-4 3-6 7-6s7 2 7 6M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.5c2.5.8 4 2.5 4 5.5',
  pencil: 'M4 20l1-4L16 5l3 3L8 19zM14 7l3 3', file: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6', trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5', warn: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v6M12 16v.01',
  box: 'M3 5h18v4H3zM5 9v11h14V9M10 13h4', copy: 'M9 9h11v11H9zM5 15H4V4h11v1', link: 'M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1', print: 'M7 9V3h10v6M7 17H4V9h16v8h-3M7 14h10v7H7z',
  phone: 'M5 3h4l2 5-3 2a12 12 0 0 0 6 6l2-3 5 2v4c0 1-1 2-2 2C10 21 3 14 3 5c0-1 1-2 2-2', mail: 'M3 5h18v14H3zM3 6l9 7 9-7', clip: 'M8 12l6-6a3 3 0 0 1 5 5l-9 9a5 5 0 0 1-7-7l8-8', left: 'M15 5l-7 7 7 7', right: 'M9 5l7 7-7 7', close: 'M5 5l14 14M19 5 5 19', chart: 'M4 20V4M4 20h16M8 16v-4M12 16V8M16 16v-6'});
const STAGE = ['#da2859', '#84c225', '#0288d1', '#d81b60', '#0a8f0a', '#00897b', '#7a5bb5', '#5f6b73'];
const plural = (n, a, b, c) => `${n} ${n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? b : c}`;
function ago(s) {
  if (!s) return '-';
  const m = Math.floor((Date.now() - new Date(s.replace(' ', 'T'))) / 60000), d = Math.floor(m / 1440);
  const t = s.length < 11 ? (s === M.today ? 'сьогодні' : m < 0 ? day(s) : plural(Math.max(1, d), 'день', 'дні', 'днів') + ' назад') : m < 1 ? 'щойно' : m < 60 ? plural(m, 'хвилину', 'хвилини', 'хвилин') + ' назад' : m < 1440 ? plural(Math.floor(m / 60), 'годину', 'години', 'годин') + ' назад'
    : d < 31 ? plural(d, 'день', 'дні', 'днів') + ' назад' : d < 365 ? plural(Math.floor(d / 30.4), 'місяць', 'місяці', 'місяців') + ' назад' : plural(Math.floor(d / 365), 'рік', 'роки', 'років') + ' назад';
  return h('span', {class: 'ago', title: s.length < 11 ? day(s) : stamp(s)}, t);
}
const ava = id => h('span', {class: 'ava', 'aria-hidden': 'true'}, id ? userName(id).split(' ').slice(0, 2).map(x => x[0]).join('') : 'С');
function copyText(t) {
  // у локальній мережі без https буфер обміну доступний лише старим способом
  const a = h('textarea', {value: t, style: {position: 'fixed', opacity: 0}}); document.body.append(a); a.select();
  const ok = document.execCommand('copy'); a.remove(); if (ok) return toast('Посилання скопійовано');
  modal('Посилання на ліда', h('input', {readonly: true, value: t, 'aria-label': 'Посилання'}), async () => {}, 'Готово');
}

// Етапи воронки для цього ліда: за дозволеними статусами інтересу або за групою теперішнього статусу
function leadStages(r) {
  const L = M.lists.lead_status, cur = item('lead_status', r.status_id) || {}, ok = M.type_statuses[r.type_id], seen = r._rel.stages;
  const end = s => s.code === 'refused' ? 2 : s.grp === 'side' ? 1 : 0;
  return L.filter(s => s.id === cur.id || (s.active && (ok ? ok.includes(s.id) : cur.grp === 'campaign' ? s.grp === 'campaign' : s.grp !== 'campaign' && (!['Кваліфікація', 'Питання вирішено'].includes(s.value) || s.id in seen))))
    .map((s, i) => [s, i]).sort((a, b) => end(a[0]) - end(b[0]) || a[1] - b[1]).map(x => x[0]);
}

// Стрічка подій: записи співробітників, зміни полів, створення
function leadFeed(r, max, name = 'leads') {
  const E = M.entities[name], KIND = {comment: ['chat', 'Коментар'], call: ['phone', 'Дзвінок'], meeting: ['users', 'Зустріч'], status: ['bolt', '']};
  const val = (f, v) => { if (v == null || v === '') return '-'; if (f.type === 'ref') return 'запис № ' + v; if (f.type === 'money') v /= 100; if (['multi', 'users', 'items'].includes(f.type) && typeof v === 'string') v = JSON.parse(v); const x = show(f, {[f.key]: v}); return x === '' ? '-' : x; };
  const ev = [...(r._rel.activities || []).map(a => ({at: a.at, u: a.user_id, i: KIND[a.kind][0], t: [KIND[a.kind][1] && h('b', {}, KIND[a.kind][1] + '. '), a.call_result_id && tag((item('call_result', a.call_result_id) || {}).value), a.text]})),
    ...(r._rel.changes || []).map(c => { const box = h('div', {class: 'diff', hidden: true}, Object.entries(c.diff).map(([k, v]) => { const f = E.fields.find(x => x.key === k); return f && h('div', {}, f.label + ': ', val(f, v[0]), ' → ', val(f, v[1])); }));
      const b = h('button', {class: 'plus', 'aria-expanded': 'false', 'aria-label': 'Показати зміни', onclick: () => { box.hidden = !box.hidden; b.textContent = box.hidden ? '+' : '−'; b.setAttribute('aria-expanded', String(!box.hidden)); }}, '+');
      return {at: c.at, u: c.user_id, i: 'pencil', t: ['Наступні дані були змінені ', b, box]}; }),
    ...(r._rel.reminders || []).map(x => ({at: x.created_at, u: x.created_by, i: 'bell', t: `Встановлено нове нагадування для ${userName(x.user_id)} на ${stamp(x.at)}`})),
    {at: r.created_at, u: r.created_by, i: 'plus', t: 'Запис створено'}].sort((a, b) => a.at < b.at ? 1 : a.at > b.at ? -1 : 0);
  return h('ul', {class: 'feed'}, (max ? ev.slice(0, max) : ev).map(e => h('li', {}, h('span', {class: 'dot'}, icon(e.i)), h('div', {class: 'mut'}, ago(e.at)), h('div', {class: 'who'}, ava(e.u), userName(e.u) || 'Система'), h('div', {class: 'txt'}, e.t))));
}

async function leadCard(id, q) {
  const E = M.entities.leads, r = await api('leads/' + id), rel = r._rel, w = canE('leads', true), F = k => E.fields.find(f => f.key === k), back = under || '#/leads';
  const link = {lead_id: id, lead_id_label: r._label}, st = r.student_id && {student_id: r.student_id, student_id_label: r.student_id_label}, url = t => `#/leads/${id}${t ? '?tab=' + t : ''}`;
  const put = (o, ok) => async () => { try { await api('leads/' + id, 'PUT', o); toast(ok); } catch (e) { toast(e.message, true); } refresh(); };
  const group = g => E.fields.filter(f => f.g === g).map(f => f.key);

  // --- дії ---
  const convert = then => {
    const go2 = async () => { const x = await api(`leads/${id}/convert`, 'POST'); toast('Учня створено'); if (C().lead_open === 0) return refresh(); await then(x.id); };
    if (!r.child_first) return edit('leads', r, async () => { closeDialogs(); await go2(); }, ['child_last', 'child_first', 'child_birth', 'location_id', 'class_id', 'year_id']);
    confirmBox('Конвертувати в учня', 'Буде створено картку учня і контакт одного з батьків. Дані візьмемо з ліда.', 'Конвертувати', go2);
  };
  const forStudent = async (n, sid) => { const s = await api('students/' + sid); edit(n, {...defaults(n), student_id: sid, student_id_label: s._label, location_id: s.location_id, class_id: s.class_id, year_id: s.year_id,
    ...(n === 'contracts' && {payer_id: s.mother_id || s.father_id || s.guardian_id, payer_id_label: s.mother_id_label || s.father_id_label || s.guardian_id_label})}); };
  // договір і рахунок оформлюють на учня, тому спершу лід стає учнем
  const paper = n => act(async () => { if (st) return forStudent(n, r.student_id); if (!canE('students', true)) throw new Error('Спершу ліда треба конвертувати в учня'); toast('Спершу створимо картку учня'); convert(async sid => { await route(); await forStudent(n, sid); }); });
  const toStatus = s => {
    if (s.id === r.status_id) return;
    if (s.code === 'refused') return edit('leads', {...r, status_id: s.id}, refresh, ['status_id', 'reason_id', 'substatus_id', 'note']);
    put({status_id: s.id}, 'Статус: ' + s.value)();
  };
  const parent = (k, t) => () => edit('parents', k === 'mother' ? {last_name: r.last_name} : {}, async p => { await api('leads/' + id, 'PUT', {[k + '_id']: p}); refresh(); });
  const adds = {proposals: () => edit('proposals', {...defaults('proposals'), ...link}, refresh), invoices: paper('invoices'), contracts: paper('contracts'), tasks: () => edit('tasks', {...defaults('tasks'), ...link}, refresh),
    calls: () => edit('calls', {...defaults('calls'), ...link, phone: r.phone}, refresh), letters: () => edit('letters', {...link, to_email: r.email}, refresh), reminders: () => edit('reminders', {...defaults('reminders'), ...link}, refresh)};

  // --- вкладки ---
  const val = (k, v) => { const x = v === undefined ? show(F(k), r) : v; return x === '' || x == null ? '-' : x; };
  const cell = (t, v, c = '') => h('div', {class: 'lf ' + c}, h('span', {}, t), h('b', {}, v));
  const cellOf = k => F(k) && cell(F(k).label, val(k));
  const set = (t, c, ...x) => h('fieldset', {class: c}, h('legend', {}, t), x);
  const list = (n, title, rows) => () => h('div', {}, canE(n, true) && adds[n] && h('div', {class: 'row', style: {marginBottom: '12px'}}, h('button', {class: 'pri', onclick: adds[n]}, title)),
    rows.length ? grid(n, rows, {cols: COLS(n).filter(f => f.key !== 'lead_id')}) : h('p', {class: 'empty'}, 'Записів не знайдено'));
  const person = (k, t) => () => { const p = rel[k], P = M.entities.parents; return h('div', {}, h('div', {class: 'row', style: {marginBottom: '12px'}}, w && canE('parents', true) && (p ? h('button', {onclick: () => edit('parents', p, refresh)}, 'Змінити') : h('button', {class: 'pri', onclick: parent(k, t)}, 'Додати запис')), p && h('a', {class: 'btn', href: '#/parents/' + p.id}, 'Відкрити картку')),
    p ? h('div', {class: 'lgrid two'}, [...new Set(P.fields.map(f => f.g || ''))].map(g => set(g || t, '', P.fields.filter(f => (f.g || '') === g && f.type !== 'secret').map(f => { const x = show(f, p); return cell(f.label, x === '' ? '-' : x); })))) : h('p', {class: 'empty'}, 'Записів не знайдено')); };

  const info = () => {
    const rem = (rel.reminders || []).filter(x => !x.done).sort((a, b) => a.at < b.at ? -1 : 1)[0], pr = rel.proposals || [];
    const fc = select(Object.entries(F('forecast').choices), r.forecast, '-'); fc.setAttribute('aria-label', 'Прогноз менеджера'); fc.disabled = !w; fc.onchange = () => put({forecast: fc.value || null}, 'Збережено')();
    const it = (i, t, ...v) => h('div', {class: 'act'}, h('span', {class: 'ai'}, icon(i)), h('div', {}, h('span', {class: 'mut'}, t), v));
    const quick = [['proposals', 'pencil', 'Пропозиції'], ['invoices', 'money', 'Рахунки'], ['contracts', 'file', 'Договори'], ['calls', 'phone', 'Дзвінки'], ['letters', 'mail', 'Листи'], ['tasks', 'todo', 'Завдання'], ['reminders', 'bell', 'Нагадування']].filter(x => canE(x[0]));
    return h('div', {class: 'lgrid'},
      set('Інформація про Ліда', '', ['last_name', 'first_name', 'patronymic'].map(cellOf), cell('Телефон ліда', h('a', {href: 'tel:' + r.phone}, r.phone)), ['contact_person', 'location_id', 'class_id', 'year_id'].map(cellOf), cell('Email ліда', r.email ? h('a', {href: 'mailto:' + r.email}, r.email) : '-')),
      set('Налаштування', '', ['type_id', 'substatus_id'].map(cellOf), (item('lead_status', r.status_id) || {}).code === 'refused' && cellOf('reason_id'), cellOf('source_id'), cell('Прикріплений до', r.manager_id ? [ava(r.manager_id), ' ', userName(r.manager_id)] : '-'), cellOf('tags'),
        cell('Дата останньої зміни', ago(rel.changed_at)), cell('Період днів в роботі', String(rel.work_days)), cell('Видно всім', r.public ? 'Так' : 'Ні')),
      set('Взаємодії', '', it('cal', 'Додано', h('b', {}, ago(r.created_at))),
        it('pencil', 'Пропозиція', pr.length ? pr.slice(0, 3).map(p => h('b', {}, h('a', {href: '#/proposals/' + p.id}, p._label))) : h('b', {}, 'Пропозицій не знайдено')),
        it('phone', 'Останній контакт', h('b', {}, ago(rel.last_contact))),
        it('bell', 'Нагадування', rem ? [cell('Опис:', rem.title, 'in'), cell('Дата:', stamp(rem.at), 'in'), cell('Кому:', userName(rem.user_id), 'in')] : r.next_date ? [cell('Опис:', r.next_note || 'Наступний контакт', 'in'), cell('Дата:', day(r.next_date), 'in'), cell('Кому:', userName(r.manager_id) || '-', 'in')] : h('b', {}, 'Немає нагадувань')),
        it('chart', 'Прогноз менеджера', fc), it('clock', 'Робота з лідом', leadFeed(r, 5), h('a', {href: url('work')}, 'Показати все'))),
      set('Налаштовувані поля', '', ['client_kind', 'child_age', 'heard_ids', 'messenger_id'].map(cellOf), E.fields.filter(f => f.custom).map(f => cellOf(f.key)), ['extra_id', 'period_ids'].filter(k => val(k) !== '-').map(k => cellOf(k))),
      set('Додаткова інформація', 'wide', h('div', {class: 'txt'}, [r.extra_info, r.note].filter(Boolean).join('\n\n') || '-')),
      set('Швидкі дії', 'wide', h('div', {class: 'quick'}, quick.map(([k, i, t]) => h('div', {}, h('a', {href: url(k)}, icon(i), t), w && canE(k, true) && h('button', {class: 'pri', title: 'Додати', 'aria-label': 'Додати: ' + t, onclick: adds[k]}, icon('plus')))))));
  };
  const part = g => set(g, '', group(g).map(cellOf));
  const n = k => (rel[k] || []).length, tabs = [['', 'info', 'Інформація', 0, info],
    ['dossier', 'folder', 'Досьє', 0, () => h('div', {class: 'lgrid'}, [...new Set(E.fields.map(f => f.g).filter(Boolean))].map(part))],
    ['doubles', 'users', 'Дублі лідів', n('doubles'), list('leads', '', rel.doubles)],
    ['work', 'bolt', 'Робота з лідом', 0, () => { const x = history('leads', id, [], w); x.querySelector('.log').remove(); x.querySelector('h2').textContent = 'Робота з лідом'; x.append(leadFeed(r)); return x; }],
    canE('proposals') && ['proposals', 'pencil', 'Пропозиції', n('proposals'), list('proposals', 'Нова пропозиція', rel.proposals || [])],
    canE('invoices') && ['invoices', 'money', 'Рахунки', n('invoices'), list('invoices', 'Додати рахунок на оплату', rel.invoices || [])],
    canE('contracts') && ['contracts', 'file', 'Договори', n('contracts'), list('contracts', 'Новий договір', rel.contracts || [])],
    canE('reminders') && ['reminders', 'bell', 'Нагадування', (rel.reminders || []).filter(x => !x.done).length, list('reminders', 'Додати нагадування', rel.reminders || [])],
    canE('parents') && ['mother', 'user', 'Інформація про матір', 0, person('mother', 'Матір')], canE('parents') && ['father', 'user', 'Інформація про батька', 0, person('father', 'Батько')],
    ['child', 'user', 'Учень', 0, () => h('div', {}, w && h('div', {class: 'row', style: {marginBottom: '12px'}}, h('button', {onclick: () => edit('leads', r, refresh, group('Учень'))}, 'Змінити'), st && canE('students') && h('a', {class: 'btn', href: '#/students/' + r.student_id}, 'Відкрити картку учня')), h('div', {class: 'lgrid two'}, part('Учень')))],
    ['utm', 'chart', 'Маркетингова інформація', 0, () => h('div', {class: 'lgrid two'}, part('Маркетингова інформація'))],
    canE('tasks') && ['tasks', 'todo', 'Завдання', n('tasks'), list('tasks', 'Нове завдання', rel.tasks || [])], canE('calls') && ['calls', 'phone', 'Дзвінки', n('calls'), list('calls', 'Додати дзвінок', rel.calls || [])],
    canE('letters') && ['letters', 'mail', 'Листи', n('letters'), list('letters', 'Чернетка листа', rel.letters || [])], ['files', 'clip', 'Вкладення', n('files'), () => filesBox(rel.files, w, {entity: 'leads', entity_id: id})]].filter(Boolean);
  const cur = tabs.find(t => t[0] === (q?.get('tab') || '')) || tabs[0];
  const bar = h('div', {class: 'ltabs', role: 'navigation', 'aria-label': 'Вкладки ліда'}, tabs.map(t => h('a', {href: url(t[0]), class: t === cur ? 'on' : '', 'aria-current': t === cur ? 'page' : null}, icon(t[1]), t[2], t[3] ? h('span', {class: 'cnt'}, t[3]) : '')));
  const roll = d => h('button', {class: 'roll', 'aria-label': d < 0 ? 'Попередні вкладки' : 'Наступні вкладки', onclick: () => bar.scrollBy({left: d * 320, behavior: 'smooth'})}, icon(d < 0 ? 'left' : 'right'));
  const ib = (i, t, c, fn) => h('button', {class: 'li ' + c, title: t, 'aria-label': t, onclick: fn}, icon(i)), refused = M.lists.lead_status.find(s => s.code === 'refused');
  const tools = h('div', {class: 'ltools noprint'}, w && [ib('trash', 'Видалити ліда', 'red', () => confirmBox('Видалити ліда', `«${r._label}» зникне зі списків.`, 'Видалити', async () => { await api('leads/' + id, 'DELETE'); toast('Видалено'); location.hash = back; })),
    ib('warn', r.junk ? 'Зняти позначку «неякісний»' : 'Відмітити як неякісний', 'org' + (r.junk ? ' on' : ''), put({junk: r.junk ? 0 : 1}, r.junk ? 'Позначку знято' : 'Позначено як неякісний')), refused && ib('box', 'Відмітити як програний', 'red', () => toStatus(refused)),
    ib('copy', 'Копіювати', 'vio', () => { const {id: _, _rel, student_id, created_at, ...c} = r; edit('leads', c); })], ib('link', 'Скопіювати посилання', '', () => copyText(location.href.split('#')[0] + url(''))), ib('print', 'Друк', '', () => print()));

  const stages = leadStages(r), at = stages.findIndex(s => s.id === r.status_id), side = s => s.grp === 'side';
  const funnel = h('div', {class: 'funnel', role: 'group', 'aria-label': 'Статус ліда'}, stages.map((s, i) => { const on = i === at || (side(s) ? false : side(stages[at] || {}) ? s.id in rel.stages : i < at), d = rel.stages[s.id];
    return h('button', {class: on ? 'on' : '', disabled: !w, title: s.value + (d != null ? `. Днів у статусі: ${d}` : ''), 'aria-current': i === at ? 'step' : null, style: on ? {background: STAGE[i % STAGE.length]} : {}, onclick: () => toStatus(s)}, h('span', {}, s.value), on && d != null && h('i', {}, h('em', {}, d))); }));
  const page = h('div', {class: 'lcard'},
    h('div', {class: 'lhead'}, h('div', {}, h('h1', {}, `#${id} • ${r._label}`), h('div', {class: 'sub'}, h('span', {}, icon('clock'), 'Створено: ', stamp(r.created_at)), h('span', {}, icon('user'), 'Відповідальний: ', r.manager_id ? [ava(r.manager_id), userName(r.manager_id)] : 'не призначено'))), h('a', {class: 'x noprint', href: back, 'aria-label': 'Закрити', title: 'Закрити'}, icon('close'))),
    h('div', {class: 'lnav'}, roll(-1), bar, roll(1), tools),
    h('div', {class: 'lbody'}, h('div', {class: 'ltags'}, r.junk ? h('span', {class: 'tag bad'}, 'Неякісний') : '', val('tags')),
      h('div', {class: 'lbtns noprint'}, canE('contracts', true) && h('button', {class: 'dark', onclick: adds.contracts}, 'Сформувати договір'), h('span', {class: 'sp'}),
        w && !r.manager_id && h('button', {onclick: put({manager_id: M.user.id}, 'Лід тепер ваш')}, 'Взяти в роботу'), w && h('button', {class: 'out', onclick: () => edit('leads', r)}, icon('pencil'), 'Змінити'),
        r.student_id ? canE('students') && h('a', {class: 'btn conv', href: '#/students/' + r.student_id}, 'Картка учня') : w && canE('students', true) && h('button', {class: 'conv', onclick: () => convert(sid => go('students/' + sid))}, 'Конвертувати в учня')),
      !cur[0] && funnel, cur[4]()));
  page.addEventListener('shown', () => { const a = bar.querySelector('.on'); if (a && a.offsetLeft + a.offsetWidth > bar.clientWidth) bar.scrollLeft = a.offsetLeft - 60; const f = funnel.children[at]; if (f && funnel.scrollWidth > funnel.clientWidth) funnel.scrollLeft = f.offsetLeft - 30; });
  return page;
}
