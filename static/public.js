'use strict';
// Форма для лідів (/form/код) і кабінет клієнта (/client)
const h = (tag, p, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(p || {})) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'class') e.className = v; else e.setAttribute(k, v === true ? '' : v); } e.append(...kids.flat(9).filter(x => x != null && x !== false)); return e; };
const root = document.querySelector('#pub'), day = s => s ? s.split('-').reverse().join('.') : '', money = v => v.toLocaleString('uk-UA', {maximumFractionDigits: 2}) + ' грн';
async function api(p, body) { const r = await fetch('/api/public/' + p, body ? {method: 'POST', headers: {'X-CRM': '1'}, body: JSON.stringify(body)} : {}), d = await r.json(); if (!r.ok) throw Object.assign(new Error(d.error), {code: r.status}); return d; }
const inp = (name, label, p) => h('label', {class: 'fl'}, h('span', {}, label), h(p?.area ? 'textarea' : 'input', {name, ...p, area: null}));
function form(title, intro, fields, button, send) {
  const err = h('div', {class: 'err', hidden: true, role: 'alert'}), b = h('button', {class: 'pri'}, button);
  return h('form', {class: 'card login', onsubmit: async e => { e.preventDefault(); b.disabled = true; err.hidden = true; try { await send(Object.fromEntries(new FormData(e.target))); } catch (x) { err.textContent = x.message; err.hidden = false; } b.disabled = false; }}, h('h1', {}, title), h('p', {class: 'txt'}, intro || ''), err, fields, b);
}
async function lead(key) {
  const f = await api('form/' + key);
  root.replaceChildren(form(f.title, f.intro, [inp('first_name', "Ваше ім'я *", {required: true}), inp('last_name', 'Прізвище'), inp('phone', 'Телефон *', {type: 'tel', required: true}), inp('email', 'Ел. пошта', {type: 'email'}), inp('child_first', "Ім'я дитини"), inp('child_age', 'Вік дитини'), inp('extra_info', 'Коментар', {area: 1}),
    h('p', {}, h('label', {class: 'row'}, h('input', {type: 'checkbox', name: 'agree', required: true}), 'Даю згоду на обробку моїх даних'))], 'Надіслати', async d => { const r = await api('form/' + key, d); root.replaceChildren(h('div', {class: 'card login'}, h('h1', {}, r.thanks))); }));
}
const table = (heads, rows) => rows.length ? h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, heads.map(t => h('th', {}, t)))), h('tbody', {}, rows.map(r => h('tr', {}, r.map(c => h('td', {}, c))))))) : h('p', {class: 'empty'}, 'Поки порожньо');
const box = (t, ...x) => h('div', {class: 'card'}, h('h2', {}, t), x);
async function client() {
  let d;
  try { d = await api('me'); } catch (e) { if (e.code !== 401) throw e; return root.replaceChildren(form('Кабінет клієнта', 'Логін і пароль видає школа.', [inp('login', 'Логін', {autocomplete: 'username', required: true}), inp('password', 'Пароль', {type: 'password', autocomplete: 'current-password', required: true})], 'Увійти', async v => { await api('login', v); await client(); })); }
  const kid = h('select', {name: 'student_id'}, d.kids.map(k => h('option', {value: k.id}, k.name)));
  root.replaceChildren(h('main', {class: 'client'}, h('div', {class: 'head'}, h('h1', {}, d.name), h('span', {class: 'sp'}), h('button', {onclick: async () => { await api('logout', {}); client(); }}, 'Вийти')),
    box('Діти', table(["Ім'я", 'Школа', 'Клас'], d.kids.map(k => [k.name, k.location, k.class]))), d.hidden.includes('invoices') ? null : box('Рахунки', table(['Номер', 'Дата', 'Оплатити до', 'Сума', 'Сплачено', 'Стан'], d.invoices.map(i => [i.number, day(i.date), day(i.due), money(i.amount), money(i.paid), i.status]))),
    d.hidden.includes('contracts') ? null : box('Договори', d.contracts.length ? d.contracts.map(c => h('details', {}, h('summary', {}, `${c.number} від ${day(c.date)}: ${money(c.total)}, сплачено ${money(c.paid)}, ${c.status}`), table(['Строк', 'Сума', 'Стан'], c.schedule.map(s => [day(s.due), money(s.amount), s.status])))) : h('p', {class: 'empty'}, 'Поки порожньо')),
    d.projects.length ? box('Проекти', d.projects.map(p => h('details', {}, h('summary', {}, `${p.title}: ${p.status}, виконано ${p.progress}%` + (p.due ? `, до ${day(p.due)}` : '') + (p.hours != null ? `, витрачено ${p.hours} год` : '')), p.tasks.length ? table(['Завдання', 'Стан'], p.tasks.map(t => [t.title, t.status])) : null))) : null,
    d.tasks.length ? box('Завдання', table(['Завдання', 'Строк', 'Стан'], d.tasks.map(t => [t.title, day(t.due), t.status]))) : null,
    d.news.length ? box('Оголошення', d.news.map(n => h('div', {}, h('b', {}, n.title), h('span', {class: 'mut'}, ' ' + day(n.date)), h('p', {class: 'txt'}, n.text)))) : null, d.articles.length ? box('Корисна інформація', d.articles.map(n => h('details', {}, h('summary', {}, n.title), h('p', {class: 'txt'}, n.text)))) : null,
    d.hidden.includes('applications') ? null : box('Заяви', table(['Номер', 'Дата', 'Тема', 'Стан'], d.applications.map(a => [a.number, day(a.date), a.title, a.approved ? 'Погоджено' : 'На розгляді'])), d.kids.length ? h('details', {}, h('summary', {}, 'Подати заяву'), form('Нова заява', '', [h('label', {class: 'fl'}, h('span', {}, 'Дитина'), kid), inp('title', 'Тема', {required: true}), inp('text', 'Текст', {area: 1, required: true})], 'Подати', async v => { await api('apply', {...v, student_id: +v.student_id}); await client(); })) : null)));
}
(location.pathname.startsWith('/form/') ? lead(location.pathname.slice(6)) : client()).catch(e => root.replaceChildren(h('div', {class: 'card login'}, e.message)));
