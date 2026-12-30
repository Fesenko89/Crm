'use strict';
// ---------- огляд ----------
const WIDGETS = {stats: 'Коротка статистика', reminders: "Зв'язатися сьогодні", tasks: 'Мої завдання', overdue: 'Прострочені рахунки', weeks: 'Звіт по новим лідам', funnel: 'Мультиворонка продажів', invoices: 'Огляд рахунків', goals: 'Цілі', birthdays: 'Дні народження, найближчі 30 днів', announcements: 'Оголошення', reminders_own: 'Мої нагадування', activity: 'Остання активність'};
const box = (t, ...x) => h('div', {class: 'card'}, h('h2', {}, t), x);
async function dashboard() {
  const d = await api('dashboard'), off = store('dash.off') || M.settings.dash?.[M.user.role] || [], on = k => !off.includes(k), st = (v, t) => v == null ? '' : h('div', {class: 'stat'}, h('b', {}, v), h('span', {}, t));
  const F = (n, ...k) => [...M.entities[n].fields, ...M.entities[n].computed].filter(f => k.includes(f.key)), W = (k, make) => d[k] != null && on(k) ? box(WIDGETS[k], make(d[k])) : '';
  const inv = () => { const ch = M.entities.invoices.computed.find(f => f.key === 'status').choices; return simple(['Статус', 'Рахунків', 'Залишок, грн'], Object.entries(d.invoices).map(([k, v]) => [tag(ch[k], k), v[0], money(v[1])])); };
  const setup = () => { const c = Object.entries(WIDGETS).filter(([k]) => k === 'stats' || d[k] != null).map(([k, t]) => { const i = h('input', {type: 'checkbox', value: k}); i.checked = on(k); return h('label', {class: 'row'}, i, t); });
    modal('Що показувати в огляді', h('div', {}, c), async () => { store('dash.off', c.map(x => x.firstChild).filter(i => !i.checked).map(i => i.value)); refresh(); }); };
  return h('div', {}, head('Дашборди', h('button', {class: 'pri', onclick: setup}, icon('gear'), 'Налаштувати')),
    on('stats') && h('div', {class: 'stats'}, st(d.leads_month, 'Нових лідів цього місяця'), st(d.contracts_month, 'Договорів цього місяця'), st(d.students_active, 'Учнів навчається'), st(d.paid_month == null ? null : money(d.paid_month), 'Оплачено цього місяця, грн'), st(d.overdue_sum == null ? null : money(d.overdue_sum), 'Прострочений борг, грн')),
    h('div', {class: 'grid'}, W('reminders', r => grid('leads', r, {cols: F('leads', 'phone', 'next_date', 'next_note')})), W('tasks', r => grid('tasks', r, {cols: F('tasks', 'title', 'due', 'status_id')})),
      W('weeks', weekChart), W('funnel', r => bars(r)), W('overdue', r => grid('invoices', r, {cols: F('invoices', 'number', 'student_id', 'due', 'amount', 'paid')})), W('invoices', inv),
      W('goals', r => r.length ? r.map(g => h('div', {}, h('a', {href: '#/goals/' + g.id}, g.title), h('span', {class: 'mut'}, ` ${money(g.done)} з ${money(g.target)}, ${g.percent}%`), h('div', {class: 'meter'}, h('i', {style: {width: Math.min(100, g.percent) + '%'}})))) : h('p', {class: 'empty'}, 'Чинних цілей немає')),
      W('birthdays', bdays), W('announcements', r => r.length ? r.map(a => h('div', {style: {marginBottom: '10px'}}, h('a', {href: '#/announcements/' + a.id}, a.title), h('div', {class: 'mut'}, day(a.date)))) : h('p', {class: 'empty'}, 'Оголошень немає')),
      W('reminders_own', r => grid('reminders', r, {cols: F('reminders', 'title', 'at')})),
      W('activity', r => h('ul', {class: 'log', style: {margin: 0}}, r.map(a => h('li', {}, h('span', {class: 'mut'}, stamp(a.at) + ' '), `${userName(a.user_id)}: ${a.action}${M.entities[a.entity] ? ', ' + M.entities[a.entity].title + ' № ' + a.entity_id : ''}`))))));
}
const weekChart = ws => { const top = Math.max(1, ...ws.map(w => w.value));
  return [h('div', {class: 'mut'}, `Найбільше за тиждень: ${Math.max(0, ...ws.map(w => w.value))}`), h('div', {class: 'vbars'}, ws.map(w => h('div', {title: `Тиждень від ${day(w.name)}: ${w.value}`}, h('i', {style: {height: w.value / top * 100 + '%'}})))),
    h('div', {class: 'axis'}, h('span', {}, day(ws[0]?.name)), h('span', {}, day(ws.at(-1)?.name))), h('details', {style: {marginTop: '10px'}}, h('summary', {}, 'Таблицею'), simple(['Тиждень від', 'Лідів'], ws.map(w => [day(w.name), w.value])))]; };
const bdays = r => r.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, ['Дата', 'Хто', '', 'Виповнюється'].map(t => h('th', {}, t)))), h('tbody', {}, r.map(b => h('tr', {}, h('td', {}, day(b.next)), h('td', {}, b.entity === 'staff' ? b.name : h('a', {href: `#/${b.entity}/${b.id}`}, b.name)), h('td', {}, b.kind), h('td', {}, b.age)))))) : h('p', {class: 'empty'}, 'Немає');

async function chat(peer = '0') {
  const id = +peer || 0, log = h('div', {class: 'chat', role: 'log', 'aria-label': 'Повідомлення'}), t = h('textarea', {placeholder: 'Повідомлення. Enter надсилає, Shift+Enter переносить рядок', 'aria-label': 'Повідомлення', style: {minHeight: '50px'}});
  let last = -1;
  const load = async () => { const rows = await api('chat/' + id), n = rows.at(-1)?.id || 0; if (n === last) return; last = n;
    log.replaceChildren(...(rows.length ? rows.map(m => h('div', {class: m.from_id === M.user.id ? 'me' : ''}, h('div', {class: 'mut'}, `${m.from_id === M.user.id ? 'Ви' : userName(m.from_id)}, ${stamp(m.at)}`), h('div', {class: 'txt'}, m.text))) : [h('p', {class: 'empty'}, 'Повідомлень ще немає')])); log.scrollTop = 1e9; await api(`chat/${id}/read`, 'POST'); poll(); };
  await load(); const peers = await api('chat');
  if (!peers.some(p => p.id === id)) throw new Error('Співробітника не знайдено');
  live = setInterval(() => { if (!document.hidden) load().catch(() => {}); }, 4000);
  const send = async () => { if (!t.value.trim()) return; try { await api('chat/' + id, 'POST', {text: t.value}); t.value = ''; await load(); } catch (e) { toast(e.message, true); } };
  t.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } });
  const v = h('div', {}, head('Чат співробітників', h('button', {onclick: () => edit('chat_groups', {}, async () => refresh())}, 'Нова група'), id < 0 && h('button', {onclick: () => go('chat_groups/' + -id)}, 'Про групу')), sideTabs(peers.map(p => ['Розмови', 'chat/' + p.id, p.name, p.id === id ? 0 : p.unread, p.id === id]), h('div', {class: 'card'}, h('h2', {}, peers.find(p => p.id === id).name), log, h('div', {class: 'row nw', style: {marginTop: '12px'}}, t, h('button', {class: 'pri', onclick: send}, 'Надіслати')))));
  v.addEventListener('shown', () => { log.scrollTop = 1e9; }); return v;
}
async function birthdays(_, q) {
  const m = q.get('m') || '0', rows = await api('birthdays?month=' + m), s = select([['0', 'Найближчі 30 днів'], ...Array.from({length: 12}, (_, i) => [String(i + 1), new Date(2026, i, 1).toLocaleDateString('uk-UA', {month: 'long'})])], m);
  s.setAttribute('aria-label', 'Період'); s.onchange = () => go('birthdays?m=' + s.value);
  return h('div', {}, head('Дні народження клієнтів'), h('div', {class: 'filters'}, s), h('div', {class: 'card'}, bdays(rows)));
}

// ---------- компанія ----------
function filesBox(rows, w, target) {
  const inp = h('input', {type: 'file', multiple: true, 'aria-label': 'Вибрати файли'});
  const up = act(async () => {
    if (!inp.files.length) throw new Error('Виберіть файл');
    for (const f of inp.files) {
      if (f.size > 10 * 1024 * 1024) throw new Error(`Файл «${f.name}» більший за 10 МБ`);
      const url = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error('Файл не прочитано')); r.readAsDataURL(f); });
      await api('files', 'POST', {...target, name: f.name, data: url.slice(url.indexOf(',') + 1)});
    }
    refresh();
  }, 'Файли додано');
  const size = n => n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' КБ' : (n / 1048576).toFixed(1).replace('.', ',') + ' МБ';
  return box('Файли', w && h('div', {class: 'row', style: {marginBottom: '12px'}}, inp, h('button', {class: 'pri sm', onclick: up}, 'Завантажити')), rows.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, ['Файл', 'Розмір', 'Додано', ...(target ? [] : ['Де']), ''].map(t => h('th', {}, t)))), h('tbody', {}, rows.map(f => h('tr', {}, h('td', {}, h('a', {href: '/api/file/' + f.id}, f.name)), h('td', {}, size(f.size)), h('td', {}, `${stamp(f.created_at)}, ${userName(f.created_by)}`),
    !target && h('td', {}, f.entity ? h('a', {href: `#/${f.entity}/${f.entity_id}`}, `${M.entities[f.entity].one} № ${f.entity_id}`) : 'Компанія'), h('td', {}, (w && (target || !f.entity)) && h('button', {class: 'sm bad', onclick: () => confirmBox('Видалити файл', `«${f.name}» зникне зі списку.`, 'Видалити', async () => { await api('files/' + f.id, 'DELETE'); refresh(); })}, 'Видалити'))))))) : h('p', {class: 'empty'}, 'Файлів немає'));
}
async function filesPage() {
  const rows = await api('files'), w = can('company', true), b = filesBox(rows, w, null);
  return h('div', {}, head('Файли'), h('p', {class: 'mut'}, 'Спільні файли компанії та файли з карток, які ви маєте право бачити. До 10 МБ кожен.'), b);
}
function voteBox(id, rel) {
  const all = rel.results.reduce((s, r) => s + r.value, 0);
  return box('Голоси: ' + all, bars(rel.results, x => x, r => all ? ` (${Math.round(r.value / all * 100)}%)` : ''), rel.results.some(r => r.who.length) && h('p', {class: 'mut'}, rel.results.filter(r => r.who.length).map(r => `${r.name}: ${r.who.join(', ')}`).join('. ')),
    rel.open ? h('div', {class: 'row', style: {marginTop: '12px'}}, rel.results.map((r, i) => h('button', {class: rel.mine === i ? 'pri' : '', 'aria-pressed': String(rel.mine === i), onclick: act(async () => { await api(`surveys/${id}/vote`, 'POST', {option: i}); refresh(); }, 'Голос зараховано')}, r.name))) : h('p', {class: 'mut'}, 'Голосування зараз закрите.'));
}
function channels() {
  const L = [['Телефонія Binotel', 'Дзвінки поки записуються вручну в «Активності → Телефонія».', 'Ключ і секрет API з кабінету Binotel'], ['Пошта', 'Можна готувати чернетки в «Активності → Пошта», але вони не надсилаються.', 'Адреса, сервер і пароль застосунку поштової скриньки'], ['SMS-розсилки', 'Можна готувати розсилки й бачити кількість отримувачів, але вони не надсилаються.', 'Договір і ключ SMS-сервісу, наприклад TurboSMS'],
    ['Instagram і Facebook', 'Повідомлення й дописи не завантажуються.', 'Сторінка компанії та доступ розробника Meta'], ['Viber і Telegram', 'Чати з клієнтами не завантажуються.', 'Токен бота Telegram, комерційний акаунт Viber'], ['Вчасно', 'Договори й рахунки не надсилаються на підпис.', 'Токен API компанії у «Вчасно»'],
    ['Укрпошта', 'Відправлення записуються вручну в «Компанія → Відправка документів».', 'Ключі API Укрпошти'], ['Форми на сайті', 'Форма працює в локальній мережі, якщо її ввімкнути в «Налаштування → Форми для лідів».', 'Адреса СРМ, доступна з інтернету']];
  return h('div', {}, head('Додатки'), h('div', {class: 'note'}, 'Ці служби ще не підключено. Програма нічого не надсилає назовні й нічого з них не отримує.'), h('div', {class: 'card scroll'}, h('table', {}, h('thead', {}, h('tr', {}, ['Служба', 'Стан', 'Як працює зараз', 'Що потрібно для підключення'].map(t => h('th', {}, t)))), h('tbody', {}, L.map(([a, b, c]) => h('tr', {}, h('td', {}, h('b', {}, a)), h('td', {}, h('span', {class: 'tag'}, 'Не підключено')), h('td', {}, b), h('td', {}, c)))))));
}
function paper(p, ...kids) {
  const c = C(), e = h('div', p, ...kids); for (const [k, v] of [['--ph', c.pdf_head], ['--pht', c.pdf_head_text], ['--pb', c.pdf_border], ['--plw', (c.pdf_logo_w || 160) + 'px']]) if (v) e.style.setProperty(k, v);
  return e;
}
function sheet(d) {
  const items = () => d.items.length ? h('table', {}, h('thead', {}, h('tr', {}, ['№', 'Назва', 'Кількість', 'Ціна, грн', 'Знижка, %', 'Сума, грн'].map(t => h('th', {}, t)))), h('tbody', {}, d.items.map((i, n) => h('tr', {}, h('td', {}, n + 1), h('td', {}, i.n), h('td', {class: 'n'}, i.q), h('td', {class: 'n'}, money(i.p)), h('td', {class: 'n'}, i.d), h('td', {class: 'n'}, money(Math.round(i.q * i.p * (100 - i.d)) / 100)))))) : '';
  const c = C(), im = (u, k) => u ? h('img', {class: k, src: u, alt: ''}) : '', st = {fontSize: (c.pdf_size || 15) + 'px'}, top = c.pdf_logo ? im(c.logo, 'plogo') : '', foot = [d.more?.length > 0 && h('div', {class: 'pmore'}, d.more.map(([t, v]) => h('p', {}, h('b', {}, t + ': '), v))), d.stamp !== false && im(c.pdf_stamp, 'pstamp'), c.pdf_foot && h('footer', {}, c.pdf_foot)];
  if (!d.edit) return paper({class: 'psheet'}, h('div', {class: 'sheet', style: st}, top, sheet({...d, edit: 1}).children.length ? [...sheet({...d, edit: 1}).childNodes] : '', foot));
  if (d.blocks) return h('div', {class: 'sheet'}, d.blocks.map(b => b.t === 'items' ? items() : h(b.t === 'h' ? 'h1' : 'p', {style: b.a ? {textAlign: b.a} : {}}, b.r.map(x => ['b', 'i', 'u'].reduce((n, k) => x[k] ? h(k, {}, n) : n, x.s)))));
  return h('div', {class: 'sheet'}, d.text.split('\n').map(l => l.trim() === '{{ПОЗИЦІЇ}}' ? items() : l.startsWith('# ') ? h('h1', {}, l.slice(2)) : h('p', {}, l)));
}
async function printPage(name, q, id) {
  const d = await api(`print/${name}/${id}?template=${q.get('t') || 0}`), s = select(d.templates.map(t => [t.id, t.title]), d.template); s.setAttribute('aria-label', 'Шаблон'); s.onchange = () => go(`print/${name}/${id}?t=${s.value}`);
  return h('div', {}, h('div', {class: 'filters noprint'}, h('button', {onclick: () => go(`${name}/${id}`)}, 'До картки'), s, h('button', {class: 'pri', style: {maxWidth: 'none'}, onclick: () => print()}, 'Друкувати або зберегти в PDF')),
    sheet(d));
}

// ---------- звіти ----------
const bars = (rows, fmt = x => x, note) => { const max = Math.max(1, ...rows.map(r => r.value)); return rows.length ? h('div', {class: 'bars'}, rows.map((r, i) => [h('span', {}, r.name), h('div', {class: 'bar', title: `${r.name}: ${fmt(r.value)}`}, h('i', {style: {width: r.value / max * 100 + '%'}})), h('span', {class: 'v'}, fmt(r.value), note && h('span', {class: 'mut'}, note(r, i)))])) : h('p', {class: 'empty'}, 'Немає даних'); };
const simple = (heads, rows) => { const num = heads.map((_, i) => i > 0 && rows.some(r => typeof r[i] === 'number' || /^-?[\d\s\u00a0]+(,\d+)?%?$/.test(r[i])));
  return rows.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, heads.map((t, i) => h('th', {class: num[i] ? 'n' : ''}, t)))), h('tbody', {}, rows.map(r => h('tr', {}, r.map((c, i) => h('td', {class: num[i] ? 'n' : ''}, typeof c === 'number' ? money(c) : c))))))) : h('p', {class: 'empty'}, 'Немає даних'); };
async function reports(name, q) {
  if (!M.reports.length) throw new Error('Для вашої ролі звітів немає');
  name = name || M.reports[0].key;
  const back = new Date(+M.today.slice(0, 4), +M.today.slice(5, 7) - 6, 1), a = q.get('from') || iso(back), b = q.get('to') || M.today, R = M.reports.find(r => r.key === name);
  const d = await api(`reports/${name}?from=${a}&to=${b}`), i1 = h('input', {type: 'date', value: a, 'aria-label': 'Від'}), i2 = h('input', {type: 'date', value: b, 'aria-label': 'До'});
  let body;
  if (d.sections) body = d.sections.map(s => box(s.title, s.kind === 'bars' ? bars(s.rows.map(([n, v]) => ({name: n, value: v})), s.money ? money : undefined) : simple(s.heads, s.rows), s.note && h('p', {class: 'mut'}, s.note)));
  else if (name === 'funnel') {
    const s0 = d.steps[0]?.value || 0;
    body = h('div', {class: 'grid'}, box('Скільки лідів дійшло до кожного етапу', bars(d.steps, x => x, r => s0 ? ` (${Math.round(r.value / s0 * 100)}%)` : ''), h('p', {class: 'mut'}, `Лідів за період: ${d.total}. Відсоток рахується від першого етапу; ліди передпідписної кампанії сюди не входять.`)),
      box('Нові ліди по тижнях', weekChart(d.weeks)), box('Джерела', bars(d.sources)), box('Причини відмов', bars(d.reasons)));
  } else if (name === 'locations') {
    const sum = k => d.rows.reduce((s, r) => s + r[k], 0), line = r => [r.name, r.leads, r.students, r.contracts, money(r.sum), money(r.paid), money(r.debt)];
    body = box('Підсумки за школами', simple(['Школа', 'Нові ліди', 'Навчається зараз', 'Договори', 'Сума договорів, грн', 'Оплачено, грн', 'Борг зараз, грн'], d.rows.length ? [...d.rows.map(line), line({name: 'Разом', ...Object.fromEntries(['leads', 'students', 'contracts', 'sum', 'paid', 'debt'].map(k => [k, Math.round(sum(k) * 100) / 100]))})] : []));
  } else if (name === 'contracts') {
    body = h('div', {}, h('div', {class: 'stats'}, h('div', {class: 'stat'}, h('b', {}, d.rows.length), h('span', {}, 'Договорів')), h('div', {class: 'stat'}, h('b', {}, money(d.total)), h('span', {}, 'На суму, грн'))),
      box('За типами', simple(['Тип', 'Договорів', 'Сума, грн'], d.by_type.map(r => [r.name, r.count, money(r.sum)]))), box('Перелік', grid('contracts', d.rows)));
  } else {
    body = h('div', {}, h('div', {class: 'stats'}, h('div', {class: 'stat'}, h('b', {}, money(d.total)), h('span', {}, 'Оплачено за період, грн')), h('div', {class: 'stat'}, h('b', {}, money(d.debt)), h('span', {}, 'Прострочений борг зараз, грн'))),
      h('div', {class: 'grid', style: {marginBottom: '16px'}}, box('Оплати за місяцями, грн', bars(d.months.map(m => ({...m, name: m.name.slice(5) + '.' + m.name.slice(0, 4)})), money)), box('Способи оплати', simple(['Спосіб', 'Платежів', 'Сума, грн'], d.methods.map(m => [m.name, m.count, money(m.sum)])))),
      box('Боржники', simple(['Учень', 'Рахунків', 'Борг, грн', 'Прострочено з', 'Днів'], d.debts.map(x => [can('students') ? h('a', {href: '#/students/' + x.student_id}, x.name) : x.name, x.count, money(x.sum), day(x.since), x.days]))));
  }
  return h('div', {}, head('Звіти'), sideTabs(M.reports.map(r => [r.group, `reports/${r.key}?from=${a}&to=${b}`, r.title, 0, r.key === name]), h('div', {}, h('div', {class: 'filters'}, h('h2', {style: {margin: 0, maxWidth: 'none'}}, R?.title), h('span', {class: 'sp'}), i1, i2, h('button', {onclick: () => go(`reports/${name}?from=${i1.value}&to=${i2.value}`)}, 'Показати'), h('button', {onclick: () => print()}, 'Друк')), body)));
}
