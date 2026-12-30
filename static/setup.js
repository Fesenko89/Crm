'use strict';
// ---------- налаштування: довідники, ролі, співробітники, «Конфігурація», меню ----------
const reload = async () => { M = await api('me'); refresh(); };
const actCell = (...x) => h('div', {class: 'row nw opt'}, x);
const ob = (i, t, fn, c = '', off) => h('button', {class: 'li ' + c, title: t, 'aria-label': t, disabled: off, onclick: fn}, icon(i));
const tbl = (heads, rows, none = 'Записів не знайдено') => rows.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, heads.map(t => h('th', {}, t)))), h('tbody', {}, rows.map(r => h('tr', {}, r.map(c => h('td', {}, c))))))) : h('p', {class: 'empty'}, none);

// сторінка довідника: [заголовок, кнопка, стовпці, поля форми]; стовпці й поля ті самі
const LP = {
  contract_type: ['Типи договорів', 'Новий тип договору', [['value', 'Імʼя'], ['used', 'Усього договорів']], []],
  contract_status: ['Статуси договорів', 'Новий статус', [['id', 'ID'], ['value', 'Імʼя'], ['pos', 'Порядок'], ['used', 'Усього договорів']], ['color', 'pos']],
  lead_source: ['Джерела лідів', 'Нове джерело', [['id', 'ID'], ['value', 'Джерело'], ['pos', 'Порядок'], ['logo', 'Логотип'], ['descr', 'Кампанії'], ['used', 'Всього лідів']], ['pos', ['descr', 'Кампанії'], ['color', 'Колір логотипа']]],
  lead_status: ['Статуси лідів', 'Новий статус', [['id', 'ID'], ['value', 'Статус'], ['pos', 'Порядок'], ['used', 'Всього лідів'], ['types', 'Інтерес ліда'], ['hours', 'Інтервал прострочення, год']], ['color', 'pos', 'hours', 'grp', 'types']],
  lead_reason: ['Причини', 'Нова причина', [['id', 'ID'], ['value', 'Імʼя'], ['logo', 'Значок'], ['used', 'Всього лідів']], [['color', 'Колір значка']]],
  client_status: ['Статус клієнта', 'Додати нову групу учнів', [['n', '№'], ['value', 'Назва'], ['user_id', 'Персональний менеджер']], ['user_id']],
  expense_cat: ['Категорії витрат', 'Нова категорія', [['n', '№'], ['value', 'Імʼя'], ['descr', 'Опис']], [['descr', 'Опис категорії']]],
  pay_method: ['Способи оплати', 'Новий спосіб оплати', [['n', '№'], ['value', 'Назва способу оплати'], ['descr', 'Банківські рахунки / Опис'], ['active', 'Активно']], [['descr', 'Банківські рахунки / Опис']]],
  task_status: ['Статуси завдань', 'Новий статус', [['value', 'Статус'], ['pos', 'Порядок']], ['color', 'pos']], task_type: ['Типи задач', 'Додати тип', [['value', 'Тип задачі'], ['used', 'Всього задач']], []],
  project_stage: ['Стадії проекту', 'Нова стадія проекту', [['value', 'Стадія проекту'], ['pos', 'Порядок']], ['color', 'pos']], call_result: ['Картка дзвінка: результати', 'Додати результат', [['n', '№'], ['value', 'Назва'], ['color', 'Колір']], ['color']],
  tag: ['Теги', 'Додати тег', [['n', '№'], ['value', 'Назва'], ['where', 'Розділ'], ['used', 'Використовуються']], ['color']], price_cat: ['Категорії позицій', 'Нова категорія', [['n', '№'], ['value', 'Назва категорії'], ['used', 'Позицій']], []], kb_cat: ['Категорії бази знань', 'Нова категорія', [['n', '№'], ['value', 'Назва'], ['used', 'Статей']], []],
};
const GRP = [['main', 'Вступ'], ['side', 'Відмова й резерв'], ['campaign', 'Передпідписна кампанія']];
async function lists(key) {
  if (!key) return dictsPage(null, new URLSearchParams());
  const d = await api('listinfo/' + key), [title, btn, cols, fs] = LP[key] || [d.title, 'Додати значення', [['id', 'ID'], ['value', 'Назва'], ['descr', 'Опис'], ['pos', 'Порядок'], ['used', 'Використовується']], ['descr', 'color', 'pos']], n = d.rows.length;
  const typesOf = x => Object.entries(M.type_statuses).filter(([, s]) => s.includes(x.id)).map(([t]) => item('lead_type', +t)?.value).filter(Boolean);
  const save = async (id, b) => { const r = await api('lists' + (id ? '/' + id : ''), id ? 'PUT' : 'POST', b); return id || r.id; }, conf = key === 'lead_status' ? 'Ліди' : key === 'task_status' ? 'Завдання' : key === 'client_status' ? 'Учні' : '';
  const form = x => {
    const g = {}, i = h('input', {value: x?.value || ''}), body = h('div', {class: 'fields'}, L1(key === 'task_type' || !LP[key] ? 'Назва' : cols.find(c => c[0] === 'value')[1], i, 1)), has1 = k => (fs.find(f => (f[0]?.length > 1 ? f[0] : f) === k) || '') , lab = (k, t) => { const f = has1(k); return Array.isArray(f) ? f[1] : t; }, on = k => !!has1(k);
    if (on('grp') && !x?.code) { const s = select(GRP, x?.grp || 'main'); g.grp = () => s.value; body.append(L1('Воронка', s)); }
    if (on('color')) { const c = h('input', {type: 'color', value: x?.color || '#30b261'}), [w, u] = ck('Власний колір', !!x?.color, v => { c.disabled = !v; }); c.disabled = !x?.color; g.color = () => u.checked ? c.value : null; body.append(L1(lab('color', 'Колір'), c), w); }
    if (on('pos')) { const p = h('input', {type: 'number', min: 1, max: n + 1, value: x ? d.rows.indexOf(x) + 1 : n + 1}); g.pos = () => +p.value || n + 1; body.append(L1('Порядок', p)); }
    if (on('hours')) { const p = h('input', {type: 'number', min: 0, max: 8760, value: x?.hours ?? ''}); g.hours = () => p.value; body.append(L1('Часовий інтервал для відображення прострочених, годин', p)); }
    if (on('user_id')) { const s = select(M.users.filter(u => u.active || u.id === x?.user_id).map(u => [u.id, u.name]), x?.user_id, 'Не призначено'); g.user_id = () => s.value; body.append(L1('Персональний менеджер', s)); }
    if (on('descr')) { const t = h('textarea', {value: x?.descr || ''}); g.descr = () => t.value; body.append(L1(lab('descr', 'Опис'), t, 1)); }
    if (key === 'pay_method' && !x?.code) { const [w, c] = ck('Активно', x ? x.active : 1); g.active = () => c.checked; body.append(w); }
    modal(x ? 'Змінити: ' + x.value : btn, body, async () => { await save(x?.id, {list: key, value: i.value, ...Object.fromEntries(Object.entries(g).map(([k, f]) => [k, f()]))}); toast('Збережено'); await reload(); });
  };
  const cell = {id: x => x.id, n: (x, i) => i + 1, value: x => x.active ? h('button', {class: 'lnk', onclick: () => form(x)}, x.color && !cols.some(c => c[0] === 'logo') ? h('i', {class: 'dotc', style: {background: x.color}}) : '', x.value) : h('span', {class: 'mut'}, x.value + ' (вимкнено)'), pos: (x, i) => i + 1, used: x => x.used && d.main ? h('a', {href: `#/${d.main}?${listFilter(d.main, key)}=${x.id}`}, x.used) : x.used, descr: x => x.descr || '-', user_id: x => userName(x.user_id) || '-',
    hours: x => x.hours || '-', active: x => x.active ? h('span', {class: 'tag good'}, 'Так') : h('span', {class: 'tag'}, 'Ні'), types: x => typesOf(x).join(', ') || 'Усі', where: () => d.where.join(', '), color: x => x.color ? h('i', {class: 'dotc', style: {background: x.color}}) : '-', logo: x => h('span', {class: 'ava', style: {background: x.color || null, color: x.color ? '#fff' : null}}, x.value[0])};
  const own = key.startsWith('u') && /^u\d+$/.test(key);
  return h('div', {}, headRow(title), h('div', {class: 'card tool'}, h('button', {class: 'pri', onclick: () => form()}, icon('pluso'), btn), conf && h('a', {class: 'btn', href: '#/config?tab=' + conf}, 'Налаштування'), h('a', {class: 'btn', href: '#/import/lists-' + key}, 'Імпорт'), own && h('button', {onclick: () => { const t = h('textarea', {value: d.descr || ''}); modal('Опис довідника', L1('Опис', t), async () => { await api('dicts/' + key, 'PUT', {descr: t.value}); refresh(); }); }}, 'Опис'), h('span', {class: 'sp'}), h('a', {class: 'btn', href: '#/dicts'}, 'Усі довідники')),
    h('div', {class: 'card'}, d.descr && h('p', {class: 'mut'}, d.descr), tbl([...cols.map(c => c[1]), 'Опції'], d.rows.map((x, i) => [...cols.map(([k]) => cell[k](x, i)), actCell(ob('up', 'Вище: ' + x.value, act(async () => { await save(x.id, {move: -1}); await reload(); }), '', !i), ob('down', 'Нижче: ' + x.value, act(async () => { await save(x.id, {move: 1}); await reload(); }), '', i === n - 1), ob('pencil', 'Змінити: ' + x.value, () => form(x)),
      x.code ? h('span', {class: 'mut', title: 'На це значення спираються правила програми: його можна перейменувати, але не видалити'}, 'Системне') : [ob(x.active ? 'close' : 'check', (x.active ? 'Вимкнути: ' : 'Увімкнути: ') + x.value, act(async () => { await save(x.id, {active: !x.active}); await reload(); })), ob('trash', 'Видалити: ' + x.value, () => confirmBox('Видалити значення', `«${x.value}» буде видалено з довідника остаточно.`, 'Видалити', async () => { await api('lists/' + x.id, 'DELETE'); toast('Видалено'); await reload(); }), 'red', x.used > 0)])]))));
}
const listFilter = (ent, key) => { const f = M.entities[ent].fields.find(x => x.list === key); return 'f_' + (f ? f.key : 'status_id'); };
async function dictsPage(_, q) {
  const own = q.get('own') === '1', all = await api('dicts'), rows = own ? all.filter(x => x.custom) : all;
  const add = () => { const i = h('input', {}), t = h('textarea', {}); modal(own ? 'Додати універсальний список' : 'Додати довідник', h('div', {class: 'fields'}, L1('Назва', i, 1), L1('Опис', t, 1)), async () => { const r = await api('customlists', 'POST', {title: i.value}); if (t.value.trim()) await api('dicts/' + r.key, 'PUT', {descr: t.value}); M = await api('me'); go('lists/' + r.key); }); };
  const imp = () => { const s = select(rows.map(x => [x.key, x.title]), rows[0]?.key); modal('Імпорт довідників', L1('Довідник', s), async () => go('import/lists-' + s.value), 'Далі'); };
  return h('div', {}, headRow(own ? 'Універсальні списки' : 'Довідники'), h('div', {class: 'card tool'}, h('button', {class: 'pri', onclick: add}, icon('pluso'), own ? 'Додати універсальний список' : 'Додати довідник'), !own && h('button', {onclick: imp}, icon('upload'), ' Імпорт довідників')), h('div', {class: 'card'}, own && h('p', {class: 'mut'}, 'Щоб список зʼявився в картках, додайте поле цього типу в «Настроюваних полях».'),
    tbl(['ID', 'Назва', 'Опис', own ? 'Відноситься до' : 'Значення'], rows.map((x, i) => [i + 1, h('a', {href: '#/lists/' + x.key}, x.title), x.descr || (own ? '-' : x.where.join(', ') || '-'), own ? x.where.join(', ') || '-' : x.n]), 'Власних списків ще немає')));
}

// ---------- ролі ----------
async function roles(id) {
  const rs = await api('roles');
  if (!id) return h('div', {}, headRow('Ролі'), h('div', {class: 'card tool'}, h('button', {class: 'pri', onclick: () => go('roles/new')}, icon('pluso'), 'Нова роль')), h('div', {class: 'card'}, tbl(['№', 'Назва ролі', 'Опції'], rs.map(r => [r.id, h('a', {href: '#/roles/' + r.id}, r.name), actCell(ob('pencil', 'Змінити: ' + r.name, () => go('roles/' + r.id)), !r.is_admin && ob('trash', 'Видалити: ' + r.name, () => confirmBox('Видалити роль', `Роль «${r.name}» буде видалено.`, 'Видалити', async () => { await api('roles/' + r.id, 'DELETE'); toast('Видалено'); refresh(); }), 'red'))]))));
  const r = rs.find(x => x.id === +id), n = h('input', {value: r?.name || '', disabled: !!r}), cp = select(rs.filter(x => !x.is_admin).map(x => [x.id, x.name]), '', 'Без прав'), sel = {}; if (id !== 'new' && !r) throw new Error('Роль не знайдено');
  const paint = p => tbl(['Розділ', 'Доступ'], Object.entries(M.perms).map(([k, t]) => { const s = sel[k] = select(Object.entries(M.levels).filter(([v]) => v !== 'own' || M.own_perms.includes(k)), p?.[k] || 'none'); s.disabled = !!r?.is_admin; s.setAttribute('aria-label', t); return [t, s]; })), box1 = h('div', {}, paint(r?.perms)); cp.onchange = () => box1.replaceChildren(paint(rs.find(x => x.id === +cp.value)?.perms));
  return h('div', {}, headRow(r ? 'Роль: ' + r.name : 'Нова роль'), h('div', {class: 'card narrow'}, h('div', {class: 'fields'}, L1('Назва ролі', n), !r && L1('Скопіювати права з ролі', cp)), h('div', {style: {marginTop: '16px'}}, box1), r?.is_admin && h('p', {class: 'mut'}, 'Адміністратор завжди має повний доступ.'), h('div', {class: 'row', style: {marginTop: '14px'}}, h('button', {onclick: () => go('roles')}, 'Закрити'), !r?.is_admin && h('button', {class: 'pri', onclick: act(async () => {
    const i = r?.id || (await api('roles', 'POST', {name: n.value})).id; await api('roles/' + i, 'PUT', {perms: Object.fromEntries(Object.entries(sel).map(([k, s]) => [k, s.value]))}); go('roles'); }, 'Збережено')}, 'Зберегти'))));
}

// ---------- співробітники ----------
async function users(id, q) {
  const [us, rs] = await Promise.all([api('users'), api('roles')]), role = x => rs.find(r => r.id === x.role_id);
  if (id) {
    const u = id === 'new' ? {active: 1} : us.find(x => x.id === +id); if (!u) throw new Error('Співробітника не знайдено');
    const inp = (t, v, p) => { const i = h('input', {value: v || '', ...p}); return [L1(t, i), i]; }, [a, n] = inp('Прізвище і Імʼя *', u.name), [b, l] = inp('Логін *', u.login, {autocomplete: 'off'}), [c, p] = inp(u.id ? 'Новий пароль (якщо треба змінити)' : 'Пароль, від 10 символів *', '', {type: 'password', autocomplete: 'new-password'});
    const r = select(rs.map(x => [x.id, x.name]), u.role_id, u.id ? null : 'Виберіть'), [aw, k] = ck('Активний: може входити', u.active), g = {}, sf = M.staff_fields.map(f => { const x = field(f, u[f.key], u); g[f.key] = x[1]; return x[0]; });
    return h('div', {}, headRow(u.id ? 'Співробітник: ' + u.name : 'Новий співробітник'), h('div', {class: 'card'}, h('div', {class: 'fields'}, a, b, L1('Роль *', r), c, sf, aw), h('div', {class: 'row', style: {marginTop: '16px'}}, h('button', {onclick: () => go('users')}, 'Закрити'), h('button', {class: 'pri', onclick: act(async () => {
      await api('users' + (u.id ? '/' + u.id : ''), u.id ? 'PUT' : 'POST', {name: n.value, login: l.value, role_id: +r.value, active: k.checked, ...Object.fromEntries(Object.entries(g).map(([x, y]) => [x, y()])), ...(p.value ? {password: p.value} : {})}); M = await api('me'); go('users'); }, 'Збережено')}, 'Зберегти'), u.id && h('a', {class: 'btn', href: '#/profile/' + u.id}, 'Профіль і показники'))));
  }
  const fr = q.get('role') || '', on = q.get('all') !== '1', set = o => { for (const k in o) o[k] ? q.set(k, o[k]) : q.delete(k); go('users' + (String(q) ? '?' + q : '')); }, s = select(rs.map(x => [x.id, x.name]), fr, 'Роль'); s.setAttribute('aria-label', 'Роль'); s.onchange = () => set({role: s.value});
  const live = u => u.seen_at && Date.now() - new Date(u.seen_at.replace(' ', 'T')) < 3 * 60000, rows = us.filter(u => (!fr || u.role_id === +fr) && (!on || u.active));
  return h('div', {}, headRow('Співробітники'), h('div', {class: 'card tool'}, h('div', {class: 'filters'}, h('button', {class: 'pri', onclick: () => go('users/new')}, icon('pluso'), 'Новий співробітник'), h('a', {class: 'btn', href: '#/roles'}, 'Ролі'), h('span', {class: 'sp'}), ibtn('nofilter', 'Очистити фільтри', () => go('users'))), h('div', {class: 'flt'}, s, ck('Виключати неактивні', on, v => set({all: v ? '' : 1}))[0])),
    h('div', {class: 'card'}, tbl(['№', 'Прізвище і Імʼя', 'Адміністратор', 'Роль', 'Ел. пошта', 'Телефон', 'Внутрішній номер', 'Останній вхід', 'Увімкнене завдання', 'Онлайн', 'Активний', 'Дата створення', 'Дата звільнення/вимкнення профілю', 'Опції'], rows.map(u => [u.id, h('a', {href: '#/users/' + u.id}, u.name), role(u)?.is_admin ? 'Так' : 'Ні', role(u)?.name, u.email, u.phone, u.ext, u.login_at ? stamp(u.login_at) : '-', u.task || '-', h('span', {class: 'tag ' + (live(u) ? 'good' : '')}, live(u) ? 'Онлайн' : 'Офлайн'), h('span', {class: 'tag ' + (u.active ? 'good' : '')}, u.active ? 'Так' : 'Ні'), day(u.created_at || ''), day(u.fired || ''),
      actCell(ob('pencil', 'Змінити: ' + u.name, () => go('users/' + u.id)), ob('eye', 'Профіль: ' + u.name, () => go('profile/' + u.id)))]))));
}

// ---------- журнал операцій ----------
async function audit(_, q) {
  const ent = q.get('entity') || '', d = await api('audit?' + q), set = o => { for (const k in o) o[k] ? q.set(k, o[k]) : q.delete(k); if (!('page' in o)) q.delete('page'); go('audit?' + q); }, adm = M.user.is_admin, pages = Math.max(1, Math.ceil(d.total / 100));
  const title = n => (M.entities[n] || {}).title || {lists: 'Довідники', users: 'Співробітники', roles: 'Ролі'}[n] || '-', sel = (o, k, t) => { const s = select(o, q.get(k), t); s.setAttribute('aria-label', t); if (s.value) s.className = 'set'; s.onchange = () => set({[k]: s.value}); return s; };
  const det = (e, x) => { if (!x) return ''; const o = JSON.parse(x), F = Object.fromEntries((M.entities[e]?.fields || []).map(f => [f.key, f])), v = (f, x1) => { if (x1 == null || x1 === '') return 'порожньо'; if (!f) return String(x1); if (f.type === 'money') return money(x1 / 100); if (f.type === 'ref' || f.type === 'photo') return '№ ' + x1; if (['checklist', 'questions', 'items'].includes(f.type)) return 'оновлено'; if (['multi', 'users'].includes(f.type) && typeof x1 === 'string') x1 = JSON.parse(x1); const s = show(f, {[f.key]: x1}); return s instanceof Node ? s.textContent : s; };
    return Object.entries(o).map(([k, y]) => Array.isArray(y) ? `${F[k]?.label || k}: ${v(F[k], y[0])} → ${v(F[k], y[1])}` : `${M.perms[k] || k}: ${M.levels[y] || (y === true ? 'так' : y === false ? 'ні' : y)}`).join('; '); };
  const act1 = r => `${title(r.entity)}: ${r.action}`;
  return h('div', {}, headRow(ent && M.entities[ent] ? 'Журнал операцій: ' + M.entities[ent].title : 'Журнал операцій'), h('div', {class: 'card tool'}, ent && M.entities[ent] && h('a', {class: 'btn', href: '#/' + ent}, 'Повернутись назад'), h('div', {class: 'flt'}, periodSel('Період', q.get('from'), q.get('to'), (a, b) => set({from: a, to: b})), sel(M.users.map(u => [u.id, u.name]), 'user', 'Працівник'), adm && sel(Object.entries(M.entities).map(([k, e]) => [k, e.title]).concat([['users', 'Співробітники'], ['lists', 'Довідники'], ['roles', 'Ролі']]), 'entity', 'Розділ'), adm && d.actions.length > 0 && sel(d.actions.map(a => [a, a]), 'action', 'Тип'))),
    h('div', {class: 'card'}, tbl(['Опис', 'Дата', 'Працівник', 'Тип'], d.rows.map(r => [[r.entity_id && M.entities[r.entity] ? h('a', {href: `#/${r.entity}/${r.entity_id}`}, `${title(r.entity)} № ${r.entity_id}`) : title(r.entity), h('div', {class: 'mut'}, det(r.entity, r.details))], stamp(r.at), userName(r.user_id) || 'Система', r.action])), h('div', {class: 'pager'}, h('span', {class: 'mut'}, `Записів: ${d.total}. Сторінка ${d.page} з ${pages}`), h('button', {class: 'page', disabled: d.page <= 1, onclick: () => set({page: d.page - 1})}, 'Попередня'), h('button', {class: 'page', disabled: d.page >= pages, onclick: () => set({page: d.page + 1})}, 'Наступна'))));
}

// ---------- «Конфігурація» ----------
const picture = f => new Promise((ok, no) => { const u = new FileReader(); u.onerror = () => no(new Error('Файл не прочитано')); u.onload = () => { const i = new Image(); i.onerror = () => no(new Error('Потрібне зображення PNG або JPG')); i.onload = () => { const k = Math.min(1, 500 / Math.max(i.width, i.height)), c = h('canvas', {width: Math.round(i.width * k), height: Math.round(i.height * k)}); c.getContext('2d').drawImage(i, 0, 0, c.width, c.height); ok(c.toDataURL('image/png')); }; i.src = u.result; }; u.readAsDataURL(f); });
async function configPage(_, q) {
  const d = await api('config'), names = Object.keys(d.tabs), cur = names.includes(q.get('tab')) ? q.get('tab') : names[0], g = {}, V = d.values;
  const ctl = o => {
    const v = V[o.key], many = (opts, on) => { const s = new Set(on), b = h('div', {class: 'chips flat'}, opts.map(([k, t]) => { const [w, c] = ck(t, s.has(k)); c.value = k; return w; })); return [b, () => [...b.querySelectorAll('input:checked')].map(c => opts.find(x => String(x[0]) === c.value)[0])]; };
    if (o.type === 'bool') { const [w, c] = ck(o.label, v); w.classList.add('w'); return [w, () => c.checked]; }
    let el, get;
    if (o.type === 'choice') el = select(Object.entries(o.opt), v); else if (o.type === 'list') el = select(listOpts(o.opt, v), v, 'Не вибрано'); else if (o.type === 'color') el = h('input', {type: 'color', value: v}); else if (o.type === 'number') el = h('input', {type: 'number', min: o.opt[0], max: o.opt[1], value: v});
    else if (o.type === 'users') [el, get] = many(M.users.filter(u => u.active).map(u => [u.id, u.name]), v); else if (o.type === 'fields') [el, get] = many(M.entities[o.opt].fields.filter(f => !f.readonly && !['bool', 'photo'].includes(f.type)).map(f => [f.key, f.label]), v); else if (o.type === 'kinds') [el, get] = many(Object.entries(M.calendar), v); else if (o.type === 'notify') [el, get] = many(Object.entries(M.notify), v);
    else if (o.type === 'image') { let val = v; const img = h('img', {class: 'logo1', alt: '', src: v || null, hidden: !v}), f = h('input', {type: 'file', accept: 'image/png,image/jpeg', 'aria-label': o.label}); f.onchange = async () => { try { val = await picture(f.files[0]); img.src = val; img.hidden = false; } catch (e) { toast(e.message, true); } }; el = h('div', {class: 'row'}, img, f, h('button', {type: 'button', class: 'sm', onclick: () => { val = ''; img.hidden = true; f.value = ''; }}, 'Прибрати')); get = () => val; }
    else el = h('input', {value: v || ''});
    const wide = ['users', 'fields', 'kinds', 'notify', 'image'].includes(o.type); return [h(wide ? 'div' : 'label', {class: 'fl' + (wide || String(v).length > 60 ? ' w' : '')}, h('span', {}, o.label), el), get || (() => el.value)];
  };
  const body = d.tabs[cur].map(o => { const [w, f] = ctl(o); g[o.key] = f; return w; }), save = act(async () => { await api('config', 'PUT', Object.fromEntries(Object.entries(g).map(([k, f]) => [k, f()]))); await start(); }, 'Налаштування збережено');
  const off = ['Пошта', 'SMS', 'Телефонія', 'Месенджери', 'Вчасно', 'Укрпошта', 'Платіжні системи'];
  return h('div', {}, headRow('Конфігурація'), sideTabs([...names.map(n => ['Налаштування', 'config?tab=' + encodeURIComponent(n), n, 0, n === cur]), ...off.map(n => ['Не підключено', 'channels', n, 0, false])], h('div', {class: 'card'}, h('h2', {}, cur), h('div', {class: 'fields'}, body), h('button', {class: 'pri', style: {marginTop: '18px'}, onclick: save}, 'Зберегти'))));
}

// ---------- меню, дашборди, тема ----------
const QUICK = ['tasks', 'letters', 'leads', 'todo', 'notes', 'projects', 'proposals', 'invoices', 'students', 'contracts', 'expenses', 'calls', 'events', 'reminders'], MAKE = {letters: 'Лист', todo: 'Мої завдання', invoices: 'Рахунок', students: 'Учень'};
async function menusPage(kind = 'main') {
  const T = {main: 'Головне меню', setup: 'Меню налаштувань', quick: 'Оперативне меню', fixed: 'Фіксований блок', client: 'Клієнтське меню'}, menu = M.settings.menu || {}, put = async (k, v) => { await api('settings/' + k, 'PUT', v); await start(); }; let body, save;
  const flat = (all, hid, note) => { const s = new Set(hid), b = h('div', {class: 'chips flat col'}, all.map(([k, t]) => ck(t, !s.has(k), on => on ? s.delete(k) : s.add(k))[0])); return [h('div', {}, h('p', {class: 'mut'}, note), b), () => [...s]]; };
  if (kind === 'main' || kind === 'setup') {
    const hid = new Set(menu.hidden || []), full = MENU(true).filter(g => (g[3] === 'wide') === (kind === 'setup')), order = menu.order || [], gs = kind === 'main' ? [...full].sort((a, b) => (order.indexOf(a[1]) + 1 || 99) - (order.indexOf(b[1]) + 1 || 99)) : full, el = h('div', {}), keep = new Set(['menus/main', 'menus/setup', 'config']);
    const paint = () => el.replaceChildren(...gs.map((g, i) => { const mv = d => () => { [gs[i], gs[i + d]] = [gs[i + d], gs[i]]; paint(); }; return h('div', {class: 'dsec'}, h('div', {class: 'row'}, h('b', {}, g[1]), kind === 'main' && [ob('up', 'Вище: ' + g[1], mv(-1), '', !i), ob('down', 'Нижче: ' + g[1], mv(1), '', i === gs.length - 1)]), Array.isArray(g[2]) && h('div', {class: 'chips flat', style: {marginTop: '6px'}}, g[2].map(l => { const [w, c] = ck(l[1], !hid.has(l[0]), on => on ? hid.delete(l[0]) : hid.add(l[0])); c.disabled = keep.has(l[0]); return w; }))); })); paint();
    body = h('div', {}, h('p', {class: 'mut'}, 'Знятий пункт зникає з меню в усіх. Права доступу це не змінює.'), el); save = () => put('menu', {...menu, hidden: [...hid], order: kind === 'main' ? gs.map(g => g[1]) : order});
  } else if (kind === 'quick') { const [b, get] = flat(QUICK.filter(n => M.entities[n]).map(n => [n, MAKE[n] || M.entities[n].one]), M.settings.quick?.hidden || [], 'Що пропонує кнопка «Створити» вгорі.'); body = b; save = () => put('quick', {hidden: get()}); }
  else if (kind === 'fixed') { const [b, get] = flat([['projects', 'Проекти'], ['hot', '«Палаючі» завдання'], ['important', '«Важливі» завдання']], menu.fixed || [], 'Значки під лінією внизу бічного меню.'); body = b; save = () => put('menu', {...menu, fixed: get()}); }
  else { const [b, get] = flat([['invoices', 'Рахунки'], ['contracts', 'Договори'], ['news', 'Оголошення'], ['articles', 'Корисна інформація'], ['applications', 'Заяви'], ['projects', 'Проекти'], ['tasks', 'Завдання']], M.settings.client?.hidden || [], 'Що бачить клієнт у своєму кабінеті.'); body = b; save = () => put('client', {hidden: get()}); }
  return h('div', {}, headRow(T[kind]), h('div', {class: 'card tabbed'}, tabRow(Object.entries(T).map(([k, t]) => ['menus/' + k, t, 0, k === kind])), body, h('button', {class: 'pri', style: {marginTop: '16px'}, onclick: act(save, 'Меню збережено')}, 'Зберегти')));
}
async function dashPresets() {
  const rs = await api('roles'), off = r => M.settings.dash?.[r.name] || [];
  const form = r => { const cs = Object.entries(WIDGETS).map(([k, t]) => { const [w, c] = ck(t, !off(r).includes(k)); c.value = k; return w; }), b = h('div', {class: 'chips flat col'}, cs); modal('Пресет дашборду: ' + r.name, b, async () => { await api('settings/dash', 'PUT', {...(M.settings.dash || {}), [r.name]: [...b.querySelectorAll('input')].filter(c => !c.checked).map(c => c.value)}); toast('Збережено'); await reload(); }); };
  return h('div', {}, headRow('Пресети дашбордів'), h('div', {class: 'card'}, h('p', {class: 'mut'}, 'Пресет діє, доки співробітник сам не змінить свій дашборд.'), tbl(['Доступно для', 'Віджетів', 'Опції'], rs.map(r => [h('button', {class: 'lnk', onclick: () => form(r)}, r.name), `${Object.keys(WIDGETS).length - off(r).length} з ${Object.keys(WIDGETS).length}`, actCell(ob('pencil', 'Змінити: ' + r.name, () => form(r)))]))));
}
async function themePage() {
  const cur = M.settings.theme?.name || 'old';
  return h('div', {}, headRow('Стиль теми'), h('div', {class: 'card'}, h('div', {class: 'tiles'}, Object.entries(THEMES).map(([k, [t, a, b]]) => h('button', {class: 'thm' + (k === cur ? ' on' : ''), 'aria-pressed': String(k === cur), onclick: act(async () => { await api('settings/theme', 'PUT', {name: k}); await start(); }, 'Тему змінено')}, h('span', {class: 'row nw', style: {gap: 0}}, h('i', {style: {background: a}}), h('i', {style: {background: b}})), t)))));
}
async function modulesPage() {
  const menu = M.settings.menu || {}, hid = new Set(menu.hidden || []), rows = MENU(true).filter(g => g[3] !== 'wide').flatMap(g => Array.isArray(g[2]) ? g[2].map(l => [g[1], l]) : []);
  return h('div', {}, headRow('Конструктор модулів'), h('div', {class: 'card'}, h('p', {class: 'mut'}, 'Вимкнений модуль зникає з меню в усіх, його дані зберігаються. Нові поля для модулів додаються в «Настроюваних полях».'), tbl(['Модуль', 'Розділ меню', 'Статус', ''], rows.map(([g, l]) => { const on = !hid.has(l[0]); return [h('a', {href: '#/' + l[0]}, l[1]), g, h('span', {class: 'tag ' + (on ? 'good' : '')}, on ? 'Увімкнено' : 'Вимкнено'), h('button', {class: 'sm', onclick: act(async () => { on ? hid.add(l[0]) : hid.delete(l[0]); await api('settings/menu', 'PUT', {...menu, hidden: [...hid]}); await start(); }, 'Збережено')}, on ? 'Вимкнути' : 'Увімкнути')]; }))));
}
