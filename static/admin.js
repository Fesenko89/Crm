'use strict';
// ---------- стрічка новин ----------
const likeBtn = (n, id, r) => h('button', {class: 'sm', 'aria-pressed': String(r.liked), onclick: act(async () => { await api(`like/${n}/${id}`, 'POST'); refresh(); })}, (r.liked ? 'Вподобано' : 'Подобається') + (r.likes ? `: ${r.likes}` : ''));
async function feedPage() {
  const rows = await api('feed'), w = can('feed', true), t = h('textarea', {placeholder: 'Що нового?', 'aria-label': 'Нова новина'});
  return h('div', {}, head('Стрічка новин'), h('div', {class: 'narrow'}, w && h('div', {class: 'card'}, t, h('button', {class: 'pri', style: {marginTop: '8px'}, onclick: act(async () => { await api('posts', 'POST', {text: t.value}); refresh(); }, 'Опубліковано')}, 'Опублікувати')), rows.map(p => {
    const c = h('input', {placeholder: 'Коментар', 'aria-label': 'Коментар'}), mine = p.created_by === M.user.id || M.user.is_admin;
    return h('div', {class: 'card'}, h('div', {class: 'row'}, h('b', {}, userName(p.created_by)), h('span', {class: 'mut'}, stamp(p.created_at)), p.pinned ? h('span', {class: 'tag info'}, 'Закріплено') : '', h('span', {style: {flex: 1}}), mine && w && [h('button', {class: 'sm', onclick: () => edit('posts', p, refresh)}, 'Змінити'), h('button', {class: 'sm bad', onclick: () => confirmBox('Видалити новину', 'Новина зникне зі стрічки.', 'Видалити', async () => { await api('posts/' + p.id, 'DELETE'); refresh(); })}, 'Видалити')]),
      h('p', {class: 'txt'}, p.text), likeBtn('posts', p.id, p), h('ul', {class: 'log'}, p.comments.map(x => h('li', {}, h('b', {}, userName(x.user_id)), h('span', {class: 'mut'}, ' ' + stamp(x.at)), h('div', {class: 'txt'}, x.text)))), h('form', {class: 'row nw', onsubmit: async e => { e.preventDefault(); try { await api(`posts/${p.id}/activity`, 'POST', {kind: 'comment', text: c.value}); refresh(); } catch (x) { toast(x.message, true); } }}, c, h('button', {}, 'Додати')));
  }), !rows.length && h('p', {class: 'empty'}, 'Новин ще немає')));
}
async function staffPage() {
  const rows = await api('staff');
  return h('div', {}, head('Співробітники'), h('div', {class: 'card'}, simple(["Ім'я", 'Посада', 'Підрозділ', 'Телефон', 'Внутрішній', 'Ел. пошта', 'Месенджери', 'Роль'], rows.map(r => [r.name, r.post, r.dep, r.phone, r.ext, r.email, r.messengers, r.role]))));
}
// ---------- пакетний друк ----------
async function batchPage(_, q) {
  const names = PRINT.filter(n => canE(n)), n = names.includes(q.get('n')) ? q.get('n') : names[0]; if (!n) throw new Error('Немає розділів для друку');
  const a = q.get('from') || M.today.slice(0, 8) + '01', b = q.get('to') || M.today, E = M.entities[n], sf = [...E.fields, ...E.computed].find(f => ['status_id', 'status'].includes(f.key)), s0 = q.get('s') || '';
  const s1 = select(names.map(x => [x, M.entities[x].title]), n), i1 = h('input', {type: 'date', value: a, 'aria-label': 'Від'}), i2 = h('input', {type: 'date', value: b, 'aria-label': 'До'}), st = sf && select(sf.type === 'choice' ? Object.entries(sf.choices) : listOpts(sf.list), s0, 'Статус: усі'), out = h('div', {});
  s1.setAttribute('aria-label', 'Тип документа'); if (st) st.setAttribute('aria-label', 'Статус'); s1.onchange = () => go('batch?n=' + s1.value);
  const show1 = act(async () => {
    const rows = (await api(`${n}?size=1000&sort=date&dir=asc${st?.value ? `&f_${sf.key}=${st.value}` : ''}`)).rows.filter(r => r.date >= i1.value && r.date <= i2.value);
    if (rows.length > 100) throw new Error(`Знайдено ${rows.length}. Звузьте період: за раз можна надрукувати до 100`);
    out.replaceChildren(h('p', {class: 'noprint'}, rows.length ? `Документів: ${rows.length}` : 'За цей період документів немає'));
    for (const r of rows) out.append(sheet(await api(`print/${n}/${r.id}`)));
  });
  return h('div', {}, head('Експорт у PDF'), h('div', {class: 'filters noprint'}, s1, i1, i2, st, h('button', {onclick: show1}, 'Показати документи'), h('button', {class: 'pri', style: {maxWidth: 'none'}, onclick: () => print()}, 'Друкувати або зберегти в PDF')), out);
}
async function diskPage() {
  const d = await api('disk'), mb = n => (n / 1048576).toFixed(2).replace('.', ',') + ' МБ';
  return h('div', {}, head('Використання диска'), box(`База даних: ${mb(d.db)}`, simple(['Де файли', 'Файлів', 'Розмір'], d.rows.map(r => [M.entities[r.entity]?.title || 'Компанія', r.n, mb(r.s)]))));
}
// ---------- налаштування ----------
async function fieldsPage() {
  const d = await api('fields'), save = async (id, b) => { await api('fields' + (id ? '/' + id : ''), id ? 'PUT' : 'POST', b); M = await api('me'); refresh(); };
  const form = x => {
    const e = select(d.entities.map(k => [k, M.entities[k].title]), x?.entity || d.entities[0]), t = select(Object.entries(d.types), x?.type || 'text'), l = select(Object.entries(M.list_titles), x?.list, 'Виберіть довідник'), n = h('input', {value: x?.label || ''}), g = h('input', {value: x?.grp || '', placeholder: 'Настроювані поля'});
    const ck = (k, t1) => { const c = h('input', {type: 'checkbox'}); c.checked = !!x?.[k]; return [h('label', {class: 'ck'}, c, t1), c]; }, [w1, c1] = ck('in_table', 'Показувати в таблиці'), [w2, c2] = ck('filter', 'Фільтр (для списків і «Так або ні»)'), [w3, c3] = ck('sens', 'Чутливе поле');
    const L = (a, b) => h('label', {class: 'fl'}, h('span', {}, a), b), ll = L('Довідник', l), upd = () => { ll.hidden = !['list', 'multi'].includes(t.value); }; t.onchange = upd; upd(); if (x) e.disabled = t.disabled = l.disabled = true;
    modal(x ? 'Змінити поле' : 'Нове поле', h('div', {class: 'fields'}, L('Розділ', e), L('Назва', n), L('Тип', t), ll, L('Вкладка картки', g), w1, w2, w3), () => save(x?.id, {entity: e.value, label: n.value, type: t.value, list: l.value, grp: g.value, in_table: c1.checked, filter: c2.checked, sens: c3.checked}));
  };
  return h('div', {}, head('Настроювані поля', h('button', {class: 'pri', onclick: () => form()}, 'Додати поле')), h('div', {class: 'card'}, d.rows.length ? simple(['Розділ', 'Назва', 'Тип', 'Вкладка', 'Стан', ''], d.rows.map(x => [M.entities[x.entity].title, x.label, d.types[x.type], x.grp || 'Настроювані поля', x.active ? 'Увімкнено' : 'Вимкнено', h('div', {class: 'row'}, h('button', {class: 'sm', onclick: () => form(x)}, 'Змінити'), h('button', {class: 'sm', onclick: act(() => save(x.id, {active: !x.active}))}, x.active ? 'Вимкнути' : 'Увімкнути'))])) : h('p', {class: 'empty'}, 'Власних полів ще немає'), h('p', {class: 'mut'}, 'Вимкнене поле зникає з карток, але його дані зберігаються.')));
}
const THEMES = {old: ['Як у старій СРМ', '#1f88e5', '#00c485', '#00ab74'], blue: ['Синя', '#1f4e9e', '#2a5fb8', '#1f4e9e'], violet: ['Фіолетова', '#5b3fa8', '#6d4fc0', '#5b3fa8'], dark: ['Графітова', '#263238', '#37474f', '#263238'], wine: ['Бордова', '#8a1c3b', '#9c2b4b', '#7a1732']};
function applyTheme() { const t = THEMES[M.settings.theme?.name] || THEMES.old, s = document.documentElement.style; s.setProperty('--blue', t[1]); s.setProperty('--green', t[2]); s.setProperty('--green2', t[3]); }
async function apiPage() {
  const rows = await api('tokens');
  const add = () => { const t = h('input', {}), u = select(M.users.filter(x => x.active).map(x => [x.id, x.name]), M.user.id); modal('Новий ключ API', h('div', {class: 'fields'}, h('label', {class: 'fl'}, h('span', {}, 'Назва'), t), h('label', {class: 'fl'}, h('span', {}, 'Права якого користувача'), u)), async () => { const r = await api('tokens', 'POST', {title: t.value, user_id: +u.value}); await refresh(); setTimeout(() => modal('Ключ створено', h('div', {}, h('p', {}, 'Скопіюйте ключ зараз, більше його не буде показано.'), h('input', {readonly: true, value: r.token, 'aria-label': 'Ключ'})), async () => {}, 'Готово'), 50); }, 'Створити'); };
  return h('div', {}, head('API', h('button', {class: 'pri', onclick: add}, 'Новий ключ')), h('div', {class: 'card'}, h('p', {}, 'Ключ дає іншій програмі змогу лише читати дані з правами вибраного користувача. Приклад: GET /api/leads із заголовком Authorization: Bearer КЛЮЧ.'), simple(['Назва', 'Користувач', 'Створено', 'Останнє звернення', ''], rows.map(r => [r.title, userName(r.user_id), stamp(r.created_at), r.used_at ? stamp(r.used_at) : 'Не було', h('button', {class: 'sm bad', onclick: () => confirmBox('Видалити ключ', `Програма з ключем «${r.title}» втратить доступ.`, 'Видалити', async () => { await api('tokens/' + r.id, 'DELETE'); refresh(); })}, 'Видалити')]))));
}
function clientAccess(r) {
  const c = r._rel.client, l = h('input', {value: c?.login || r.email || '', autocomplete: 'off'}), p = h('input', {type: 'password', autocomplete: 'new-password'}), a = h('input', {type: 'checkbox'}); a.checked = c ? !!c.active : true;
  modal('Доступ до кабінету клієнта', h('div', {}, h('p', {class: 'mut'}, `Адреса кабінету: ${location.origin}/client. Клієнт бачить своїх дітей, свої договори, рахунки, оголошення для клієнтів і може подати заяву.`), h('div', {class: 'fields'}, h('label', {class: 'fl'}, h('span', {}, 'Логін'), l), h('label', {class: 'fl'}, h('span', {}, c ? 'Новий пароль (якщо треба змінити)' : 'Пароль, від 10 символів'), p), h('label', {class: 'ck'}, a, 'Доступ увімкнено'))), async () => { await api('clients/' + r.id, 'PUT', {login: l.value, password: p.value, active: a.checked}); toast('Збережено'); refresh(); });
}
// Кнопки картки, які залежать від розділу
function moreButtons(name, r, w) {
  const id = r.id, b = [], add = (t, fn, c) => b.push(h('button', {class: c || '', onclick: fn}, t)), st = {student_id: r.student_id, student_id_label: r.student_id_label};
  if (name === 'proposals' && r.student_id && canE('invoices', true)) add('Створити рахунок', () => edit('invoices', {...defaults('invoices'), ...st, items: r.items, tax_id: r.tax_id, tax_id_label: r.tax_id_label, purpose: r.title}));
  if (name === 'proposals' && r.student_id && canE('contracts', true)) add('Створити договір', () => edit('contracts', {...defaults('contracts'), ...st, items: r.items, tax_id: r.tax_id, tax_id_label: r.tax_id_label}));
  if (name === 'invoices' && canE('waybills', true)) add('Створити накладну', () => edit('waybills', {...defaults('waybills'), ...st, invoice_id: id, invoice_id_label: r.number, items: r.items.length ? r.items : [{n: r.purpose || 'Послуги', q: 1, p: r.amount, d: 0}]}));
  if (name === 'task_templates' && canE('tasks', true)) add('Створити завдання', () => { const d = new Date(M.today + 'T12:00'); d.setDate(d.getDate() + (r.days || 0)); edit('tasks', {...defaults('tasks'), title: r.title, descr: r.descr, checklist: r.checklist, type_id: r.type_id, priority_id: r.priority_id, due: iso(d)}); }, 'pri');
  if (name === 'vault' && r.pass) add('Показати пароль', act(async () => { const v = await api(`vault/${id}/reveal`, 'POST'); modal(r.title, h('div', {}, h('p', {class: 'mut'}, 'Перегляд записано в журнал дій.'), h('input', {readonly: true, value: v.value, 'aria-label': 'Пароль'})), async () => {}, 'Готово'); }), 'pri');
  if (name === 'forms') add('Показати адресу форми', () => modal('Адреса форми', h('div', {}, h('p', {}, r.active ? 'Форма працює в локальній мережі.' : 'Форму вимкнено. Щоб вона запрацювала, увімкніть її кнопкою «Змінити».'), h('input', {readonly: true, value: `${location.origin}/form/${r.key}`, 'aria-label': 'Адреса'})), async () => {}, 'Готово'));
  if (['sms', 'letters'].includes(name)) { const x = h('button', {disabled: true, title: 'Службу не підключено'}, 'Надіслати'); b.push(x, h('span', {class: 'tag warn'}, 'Надсилання вимкнено')); }
  if (name === 'parents' && M.user.is_admin) add(r._rel.client ? (r._rel.client.active ? 'Кабінет: увімкнено' : 'Кабінет: вимкнено') : 'Відкрити кабінет клієнта', () => clientAccess(r));
  if (['articles', 'announcements'].includes(name)) { b.push(likeBtn(name, id, r._rel), h('span', {class: 'mut'}, `Переглянули: ${r._rel.views}`)); api(`seen/${name}/${id}`, 'POST').catch(() => {}); }
  if (w && !['payments', 'posts', 'vault', 'companies', 'type_statuses'].includes(name)) add('Копіювати', () => { const {id: _, _rel, number, student_id: s, created_at, ...c} = r; if (name !== 'leads') c.student_id = s; edit(name, c); });
  return b;
}
