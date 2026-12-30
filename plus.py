"""Четверта частина правил: «Конфігурація», імпорт, показники співробітників, огляди, обчислювані стовпці й решта звітів."""
import json
import re
import sqlite3
from datetime import date, datetime, timedelta

import core
import extra
import more
import values
from core import Err, need, now, scope, today
from extra import LIVE, notify
from schema import DATE_KEY, ENTITIES, LISTS

# ---------- сторінка «Конфігурація» ----------
# вкладка: [(ключ, назва, тип, типове значення, варіанти або довідник)]
CONFIG = {
    "Первинне налаштування": [("title", "Назва СРМ у шапці", "text", "СРМ"), ("logo", "Логотип для документів", "image", ""), ("start", "Стартова сторінка", "choice", "", {"": "Дашборди", "leads": "Ліди", "students": "Учні", "todo": "Мої завдання", "calendar": "Календар", "tasks": "Завдання"}),
                              ("rows", "Рядків у списках", "choice", "50", {"25": "25", "50": "50", "100": "100"})],
    "Інформація про компанію": [("company", "Назва компанії", "text", ""), ("iban", "IBAN", "text", ""), ("edrpou", "ЄДРПОУ", "text", ""), ("mfo", "МФО", "text", ""), ("signer", "Підписант", "text", ""), ("address", "Адреса", "text", ""), ("phone", "Телефон", "text", "")],
    "Безпека": [("tries", "Спроб пароля до блокування", "number", 5, (3, 20)), ("block", "Блокувати на, хвилин", "number", 10, (1, 1440)), ("session", "Сеанс діє, годин", "number", 12, (1, 168)), ("ips", "Дозволені IP-адреси через кому (порожньо: уся локальна мережа)", "text", "")],
    "PDF": [("pdf_logo", "Друкувати логотип", "bool", 1), ("pdf_size", "Розмір шрифту", "number", 15, (10, 22)), ("pdf_stamp", "Печатка і підпис", "image", ""), ("pdf_foot", "Текст унизу документа", "text", "")],
    "Фінанси: рахунки": [("inv_prefix", "Префікс номера", "text", "Р"), ("inv_next", "Наступний номер не менше", "number", 1, (1, 10 ** 6)), ("inv_format", "Формат номера", "choice", "year", dict(year="Р-2026-0001", plain="Р-0001")), ("inv_days", "Строк оплати, днів", "number", 7, (0, 365)),
                         ("inv_purpose", "Призначення платежу за замовчуванням", "text", ""), ("inv_note", "Примітка за замовчуванням", "text", ""), ("inv_task", "Створювати завдання менеджеру після оплати", "bool", 0)],
    "Фінанси: договори": [("con_prefix", "Префікс номера", "text", "Д"), ("con_next", "Наступний номер не менше", "number", 1, (1, 10 ** 6)), ("con_format", "Формат номера", "choice", "year", dict(year="Д-2026-0001", plain="Д-0001")), ("con_end", "Дата закінчення обов'язкова", "bool", 0)],
    "Фінанси: пропозиції й накладні": [("prop_prefix", "Префікс пропозицій", "text", "П"), ("prop_next", "Наступний номер пропозиції не менше", "number", 1, (1, 10 ** 6)), ("prop_format", "Формат номера пропозиції", "choice", "year", dict(year="П-2026-0001", plain="П-0001")),
                                       ("prop_days", "Пропозиція діє, днів", "number", 14, (0, 365)), ("way_prefix", "Префікс накладних", "text", "Н"), ("way_next", "Наступний номер накладної не менше", "number", 1, (1, 10 ** 6)), ("way_format", "Формат номера накладної", "choice", "year", dict(year="Н-2026-0001", plain="Н-0001"))],
    "Ліди": [("lead_type", "Інтерес за замовчуванням", "list", None, "lead_type"), ("lead_source", "Джерело за замовчуванням", "list", None, "lead_source"), ("lead_status", "Статус за замовчуванням", "list", None, "lead_status"),
             ("lead_seq", "Статуси лише послідовно, без перескакування", "bool", 0), ("lead_nodup", "Забороняти дублікати за телефоном", "bool", 0), ("lead_won", "Після перетворення на учня ставити статус «Оплачено»", "bool", 0), ("lead_open", "Після перетворення відкривати картку учня", "bool", 1),
             ("lead_public", "Нові ліди видно всім", "bool", 0), ("lead_auto", "Рівномірно розподіляти нових лідів без відповідального між", "users", []), ("lead_required", "Обов'язкові поля ліда", "fields", [], "leads"),
             ("lead_sla", "Прострочений, якщо немає відповіді за, годин (0: не стежити)", "number", 0, (0, 8760)), ("lead_board", "Карток у колонці канбану", "number", 40, (10, 200)), ("lead_sort", "Сортування канбану", "choice", "id", dict(id="Нові спочатку", next_date="За нагадуванням", last_contact="За останнім контактом"))],
    "Учні": [("parent_phone", "Телефон батьків має бути унікальним", "bool", 0), ("parent_email", "Пошта батьків має бути унікальною", "bool", 0), ("student_nodel", "Забороняти видалення учнів", "bool", 0)],
    "Завдання": [("task_status", "Статус за замовчуванням", "list", None, "task_status"), ("task_priority", "Пріоритет за замовчуванням", "list", None, "priority"), ("task_late", "Статус для прострочених завдань", "list", None, "task_status"),
                 ("task_check", "Не завершувати завдання з невиконаним чек-листом", "bool", 0), ("timer_switch", "Новий таймер зупиняє попередній", "bool", 0), ("no_sub", "Вимкнути підзадачі", "bool", 0), ("no_timer", "Вимкнути таймери в завданнях", "bool", 0), ("task_board", "Карток у колонці канбану", "number", 40, (10, 200))],
    "Календар": [("cal_off", "Не показувати в календарі", "kinds", [])],
    "Склад": [("stock_minus", "Дозволити продаж, коли товару не вистачає", "bool", 0)],
    "Сповіщення": [("notify_off", "Вимкнути для всіх", "notify", [])],
}
CONFIG["Інформація про компанію"] += [("zip", "Поштовий індекс", "text", ""), ("city", "Місто", "text", ""), ("region", "Область", "text", ""), ("country", "Країна", "text", "Україна"), ("tax_system", "Система оподаткування", "text", "")]
CONFIG["PDF"] += [("pdf_logo_w", "Ширина логотипу, px", "number", 160, (40, 600)), ("pdf_head", "Колір шапки таблиці", "color", "#eef2f6"), ("pdf_head_text", "Колір тексту шапки таблиці", "color", "#22303c"), ("pdf_border", "Колір рамки таблиці", "color", "#9aa7b3"),
                  ("pdf_stamp_on", "Друкувати печатку в", "choice", "all", {"all": "Усіх документах", "contracts": "Лише договорах", "invoices": "Лише рахунках", "none": "Не друкувати"})]
CONFIG["Фінанси: рахунки"] += [("inv_words", "Сума словами в документі", "bool", 0), ("inv_show_status", "Показувати статус у документі", "bool", 0), ("inv_show_pays", "Показувати платежі в документі", "bool", 0), ("inv_debt", "Показувати борг клієнта в документі", "bool", 0),
                               ("inv_manager", "Показувати відповідального менеджера в документі", "bool", 0), ("inv_terms", "Умови за замовчуванням", "text", ""), ("inv_client_note", "Примітка клієнта за замовчуванням", "text", "")]
CONFIG["Ліди"] += [("lead_date", "Фільтр «Період» рахує дату", "choice", "created", dict(created="Створення ліда", converted="Перетворення на учня")), ("lead_lock", "Заборонити редагувати ліда після перетворення (крім адміністратора)", "bool", 0),
                   ("lead_remind", "Нагадати менеджеру про нового ліда через, годин (0: ні)", "number", 0, (0, 720))]
CONFIG["Завдання"] += [("task_need_due", "Поле «Виконати до» обов'язкове", "bool", 0), ("task_only_creator", "Завершує завдання лише той, хто створив (або адміністратор)", "bool", 0), ("task_creator_watch", "Автор стає спостерігачем", "bool", 0), ("task_timer_status", "Статус після запуску таймера", "list", None, "task_status")]
CONFIG["Календар"] += [("cal_view", "Вигляд за замовчуванням", "choice", "month", dict(month="Місяць", week="Тиждень", day="День", list="Список")), ("cal_first", "Перший день тижня", "choice", "mon", dict(mon="Понеділок", sun="Неділя"))]
CONFIG["Звіти"] = [("abc_a", "ABC: група A, до % виручки", "number", 80, (1, 99)), ("abc_b", "ABC: група B, до % виручки", "number", 95, (2, 100))]
CONFIG["Системні"] = [("export_who", "Кнопка «Експорт»", "choice", "all", dict(all="Усім, хто бачить розділ", admin="Лише адміністраторам")), ("import_who", "Імпорт таблиць", "choice", "all", dict(all="Усім, хто може змінювати розділ", admin="Лише адміністраторам")),
                      ("keep_audit", "Видаляти записи журналу старші за, днів (0: зберігати все)", "number", 0, (0, 3650)), ("keep_rem", "Видаляти виконані нагадування старші за, днів (0: зберігати все)", "number", 0, (0, 3650))]
CALENDAR = dict(events="Події", tasks="Завдання", projects="Проекти", todo="Особисте завдання", proposals="Пропозиції", invoices="Рахунки", contracts="Договори", moves="Переміщення", reminders="Нагадування", leads="Контакти з лідами", birthday="Дні народження")
NOTIFY = dict(tasks="Завдання", leads="Ліди", contracts="Договори", projects="Проекти", proposals="Пропозиції", invoices="Рахунки", announcements="Оголошення", surveys="Голосування", reminders="Нагадування", events="Календар", posts="Стрічка новин", expenses="Витрати", applications="Заяви")
OPTS = {o[0]: o for rows in CONFIG.values() for o in rows}
PREFS = {"notify", "presets", "start", "rows", "cal", "sign"}


def init(con):
    for table, cols in dict(lists=("color TEXT", "descr TEXT", "hours INTEGER", "user_id INTEGER"), users=("created_at TEXT", "seen_at TEXT"), custom_lists=("descr TEXT", "entity TEXT")).items():
        have = {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}
        for c in cols:
            if c.split()[0] not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {c}")
    con.execute("CREATE TABLE IF NOT EXISTS user_prefs(user_id INTEGER, key TEXT, value TEXT NOT NULL, PRIMARY KEY(user_id,key))")
    con.execute("CREATE TABLE IF NOT EXISTS answers(survey_id INTEGER, user_id INTEGER, q INTEGER, value TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY(survey_id,user_id,q))")
    con.execute("CREATE TABLE IF NOT EXISTS rate_log(id INTEGER PRIMARY KEY, currency_id INTEGER NOT NULL, rate TEXT, buy TEXT, sell TEXT, user_id INTEGER, at TEXT NOT NULL)")
    con.execute("UPDATE users SET created_at=coalesce((SELECT min(at) FROM audit WHERE entity='users' AND entity_id=users.id),(SELECT min(at) FROM audit),?) WHERE created_at IS NULL", (now(),))
    values.apply(con)
    if not con.execute("SELECT 1 FROM settings WHERE key='roi_split'").fetchone():  # раніше ROI і ROMI вмикала одна позначка
        con.execute("UPDATE expenses SET in_roi=in_romi WHERE in_roi IS NULL")
        con.execute("INSERT INTO settings VALUES('roi_split','true')")
    for ix in ("proposals(lead_id)", "calls(lead_id)", "reminders(lead_id)", "tasks(parent_id)", "tasks(project_id)", "invoices(student_id)", "contracts(student_id)", "audit(entity,entity_id)", "time_entries(task_id)"):
        con.execute(f"CREATE INDEX IF NOT EXISTS ix_{re.sub(r'[^a-z_]', '_', ix)} ON {ix}")


core.INIT.append(init)


def cfg(con):
    r = con.execute("SELECT value FROM settings WHERE key='config'").fetchone()
    return {k: o[3] for k, o in OPTS.items()} | (json.loads(r[0]) if r else {})


core.CFG[0] = cfg


def may(con, user, key):
    return bool(user["is_admin"]) or cfg(con)[key] != "admin"


def save_config(con, user, data, ip):
    core.need_admin(user)
    cur = cfg(con)
    for k, v in data.items():
        if k not in OPTS:
            raise Err("Невідоме налаштування")
        _, label, t, base, *x = OPTS[k]
        x = x[0] if x else None
        if t == "bool":
            v = int(bool(v))
        elif t == "number":
            v = core.clean(con, dict(type="number", label=label, min=x[0], max=x[1]), v)
            v = base if v is None else v
        elif t == "choice":
            if v not in x:
                raise Err(f"{label}: такого значення немає")
        elif t == "list":
            v = core.clean(con, dict(type="list", label=label, list=x), v)
        elif t == "users":
            v = json.loads(core.clean(con, dict(type="users", label=label), v) or "[]")
        elif t in ("fields", "kinds", "notify"):
            ok = {f["key"] for f in ENTITIES[x]["fields"] if not f.get("readonly")} if t == "fields" else CALENDAR if t == "kinds" else NOTIFY
            if not isinstance(v, list) or not all(i in ok for i in v):
                raise Err(f"{label}: такого значення немає")
        elif t == "image":
            if v and not (isinstance(v, str) and len(v) < 220_000 and re.fullmatch(r"data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+", v)):
                raise Err(f"{label}: потрібне зображення PNG або JPG до 150 КБ")
        elif t == "color":
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v or "")):
                raise Err(f"{label}: колір у вигляді #rrggbb")
        else:
            v = str(v or "").strip()[:300]
        if k.endswith("_prefix") and not re.fullmatch(r"[^\s%_\-']{1,8}", v):
            raise Err(f"{label}: від 1 до 8 знаків без пробілів і дефісів")
        if k == "ips" and v:
            ips = [i.strip() for i in v.split(",") if i.strip()]
            if not all(re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", i) for i in ips):
                raise Err(f"{label}: перевірте адреси")
            if ip not in ips and not ip.startswith("127."):
                raise Err(f"Додайте до списку і свою адресу {ip}, інакше ви втратите доступ")
            v = ", ".join(ips)
        cur[k] = v
    con.execute("INSERT INTO settings VALUES('config',?) ON CONFLICT DO UPDATE SET value=excluded.value", (json.dumps(cur, ensure_ascii=False),))
    core.audit(con, user, "конфігурація", None, None, {OPTS[k][1]: "змінено" if OPTS[k][2] == "image" else str(cur[k])[:200] for k in data})


def ip_ok(con, ip):
    ips = cfg(con)["ips"]
    return not ips or ip.startswith("127.") or ip in [i.strip() for i in ips.split(",")]


# ---------- особисті налаштування ----------
def prefs(con, uid):
    return {r["key"]: json.loads(r["value"]) for r in con.execute("SELECT key,value FROM user_prefs WHERE user_id=?", (uid,))}


def save_pref(con, user, key, data):
    s = json.dumps(data.get("value"), ensure_ascii=False)
    if key not in PREFS or len(s) > 20000:
        raise Err("Неправильне налаштування")
    con.execute("INSERT INTO user_prefs VALUES(?,?,?) ON CONFLICT DO UPDATE SET value=excluded.value", (user["id"], key, s))


def notify_ok(con, uid, kind):
    if kind in cfg(con)["notify_off"]:
        return False
    r = con.execute("SELECT value FROM user_prefs WHERE user_id=? AND key='notify'", (uid,)).fetchone()
    return not r or kind not in (json.loads(r[0]) or [])


extra.NOTIFY_OK[0] = notify_ok
MY = ("phone", "phone2", "email", "birth", "sex_id", "messengers", "kids")


def save_me(con, user, data):
    vals = {f["key"]: core.clean(con, f, data[f["key"]]) for f in core.STAFF if f["key"] in MY and f["key"] in data}
    if vals:
        con.execute(f"UPDATE users SET {','.join(k + '=?' for k in vals)} WHERE id=?", (*vals.values(), user["id"]))
        core.audit(con, user, "профіль", "users", user["id"])


def profile(con, user, uid, a, b):
    if uid != user["id"]:
        core.need_admin(user)
    core.parse_date(a), core.parse_date(b)
    u = con.execute(f"SELECT u.id,u.name,u.login,u.created_at,u.active,r.name role,{','.join('u.' + f['key'] for f in core.STAFF)} FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=?", (uid,)).fetchone()
    if not u:
        raise Err("Співробітника не знайдено", 404)
    p, one = user["perms"], lambda s, *x: con.execute(s, x).fetchone()[0] or 0
    c = lambda t, cond, day="created_at", who="manager_id": one(f"SELECT count(*) FROM {t} t WHERE deleted_at IS NULL AND {who}=? AND date({day}) BETWEEN ? AND ? {cond}", uid, a, b)
    acts = lambda k: one("SELECT count(*) FROM activities WHERE user_id=? AND kind=? AND date(at) BETWEEN ? AND ?", uid, k, a, b)
    done = "AND status_id IN (SELECT id FROM lists WHERE list='task_status' AND code='done')"
    boxes = [x for r in con.execute("SELECT checklist FROM tasks WHERE deleted_at IS NULL AND assignee_id=? AND date(created_at) BETWEEN ? AND ? AND checklist IS NOT NULL", (uid, a, b)) for x in json.loads(r[0])]
    rows = [("leads", "Лідів створено", c("leads", "", who="created_by")), ("leads", "Лідів у роботі", c("leads", "")), ("leads", "Лідів конвертовано", c("leads", "AND student_id IS NOT NULL")),
            ("proposals", "Пропозицій", c("proposals", "", "date")), ("finance", "Рахунків", c("invoices", "", "date")), ("contracts", "Договорів", c("contracts", "", "date")),
            ("tasks", "Завдань призначено", c("tasks", "", who="assignee_id")), ("tasks", "Завдань виконано", c("tasks", done, who="assignee_id")), ("tasks", "Чек-боксів виконано", f"{sum(x['d'] for x in boxes)} з {len(boxes)}"),
            ("projects", "Проектів", c("projects", "")), ("expenses", "Витрат внесено", c("expenses", "", "date", "created_by")), ("personal", "Зустрічей", acts("meeting") + one("SELECT count(*) FROM events WHERE deleted_at IS NULL AND created_by=? AND kind='meet' AND date(start) BETWEEN ? AND ?", uid, a, b)),
            ("calls", "Дзвінків", c("calls", "", "at") + acts("call")), ("personal", "Годин роботи", round(one("SELECT sum(julianday(end)-julianday(start))*24 FROM time_entries WHERE user_id=? AND end IS NOT NULL AND date(start) BETWEEN ? AND ?", uid, a, b), 1))]
    out = dict(user=dict(u), kpi=[dict(name=n, value=v) for perm, n, v in rows if p[perm] != "none"])
    if p["projects"] != "none":
        out["projects"] = [r for r in core.list_rows(con, user, "projects", size=500)["rows"] if uid == r["manager_id"] or uid in r["members"]]
    if p["goals"] != "none":
        out["goals"] = core.list_rows(con, user, "goals", filters=dict(manager_id=uid), size=100)["rows"]
    out["plans"] = [dict(r) for r in con.execute("SELECT id,date,kind,title,text FROM plans WHERE deleted_at IS NULL AND created_by=? AND date BETWEEN ? AND ? ORDER BY date DESC,id DESC", (uid, a, b))]
    out["time"] = [dict(r) for r in con.execute("SELECT date(start) day,round(sum(julianday(end)-julianday(start))*24,2) hours,count(*) n FROM time_entries WHERE user_id=? AND end IS NOT NULL AND date(start) BETWEEN ? AND ? GROUP BY 1 ORDER BY 1 DESC", (uid, a, b))]
    out["files"] = [dict(r) for r in con.execute("SELECT id,name,size,created_at,created_by FROM files WHERE entity='staff' AND entity_id=? AND deleted_at IS NULL ORDER BY id DESC", (uid,))]
    return out


# файли співробітника бачить він сам і адміністратор
_access = extra.file_access


def file_access(con, user, ent, i, write=False):
    if ent == "staff":
        if i != user["id"] or not con.execute("SELECT 1 FROM users WHERE id=?", (i,)).fetchone():
            core.need_admin(user)
        return
    _access(con, user, ent, i, write)


extra.file_access = file_access
MAGIC = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"RIFF": "image/webp"}
PHOTO = dict(students="photo_id", announcements="cover_id", articles="cover_id")


def image_type(blob):
    return next((t for m, t in MAGIC.items() if blob.startswith(m)), None)


def set_photo(con, user, name, i, data, folder):
    if name not in PHOTO:
        raise Err("Не знайдено", 404)
    need(user, ENTITIES[name]["perm"], True)
    core.raw(con, user, name, i)
    f = data.get("file")
    if f:
        r = extra.file_row(con, user, f)
        if (r["entity"], r["entity_id"]) != (name, i) or not image_type((folder / r["stored"]).read_bytes()[:12]):
            raise Err("Потрібне зображення PNG, JPG або WebP")
    con.execute(f"UPDATE {name} SET {PHOTO[name]}=? WHERE id=?", (f or None, i))
    core.audit(con, user, "зображення змінено", name, i)


# ---------- правила з «Конфігурації» ----------
def after(name, fn):
    old = core.PRE.get(name)

    def both(con, user, was, new, vals):
        if old:
            old(con, user, was, new, vals)
            new.update(vals)
        fn(con, user, was, new, vals, cfg(con))
    core.PRE[name] = both


def pre_leads(con, user, old, new, vals, c):
    if vals.get("contacted"):
        vals.update(last_contact=today(), contacted=0)
    if old and old["student_id"] and c["lead_lock"] and user["id"] is not None and not user["is_admin"]:
        raise Err("Ліда вже перетворено на учня, редагування закрито в «Конфігурації»")
    if not old:
        for k, s in (("type_id", "lead_type"), ("source_id", "lead_source")):
            if c[s] and not new.get(k) and k not in vals:
                vals[k] = c[s]
        if c["lead_public"] and "public" not in vals:
            vals["public"] = 1
        if c["lead_auto"] and not new.get("manager_id"):
            since = (date.today() - timedelta(30)).isoformat()
            n = {u: con.execute("SELECT count(*) FROM leads WHERE deleted_at IS NULL AND manager_id=? AND created_at>=?", (u, since)).fetchone()[0]
                 for u in c["lead_auto"] if con.execute("SELECT 1 FROM users WHERE id=? AND active=1", (u,)).fetchone()}
            if n:
                vals["manager_id"] = min(n, key=lambda u: (n[u], u))
    if user["id"] is None:
        return  # форма на сайті й бізнес-процеси
    if c["lead_nodup"] and new.get("phone") and (not old or old["phone"] != new["phone"]):
        r = con.execute("SELECT id FROM leads WHERE deleted_at IS NULL AND phone=? AND id IS NOT ?", (new["phone"], old and old["id"])).fetchone()
        if r:
            raise Err(f"Лід із таким телефоном уже є: № {r[0]}")
    if c["lead_seq"] and old and new["status_id"] != old["status_id"]:
        ids = [r[0] for r in con.execute("SELECT id FROM lists WHERE list='lead_status' AND grp='main' AND active=1 ORDER BY position,id")]
        if old["status_id"] in ids and new["status_id"] in ids and ids.index(new["status_id"]) > ids.index(old["status_id"]) + 1:
            raise Err("Статуси треба проходити по черзі: наступний «" + core.lval(con, ids[ids.index(old["status_id"]) + 1]) + "»")
    for f in ENTITIES["leads"]["fields"]:
        if f["key"] in c["lead_required"] and (not old or f["key"] in vals) and new.get(f["key"]) in (None, 0, "[]"):
            raise Err(f"Заповніть поле «{f['label']}»")


def pre_parents(con, user, old, new, vals, c):
    for k, s, t in (("phone", "parent_phone", "телефоном"), ("email", "parent_email", "поштою")):
        if c[s] and new.get(k) and (not old or old[k] != new[k]) and con.execute(f"SELECT 1 FROM parents WHERE deleted_at IS NULL AND fold({k})=fold(?) AND id IS NOT ?", (new[k], old and old["id"])).fetchone():
            raise Err(f"Контакт із таким {t} уже є" if k == "phone" else "Контакт із такою поштою вже є")


def pre_tasks(con, user, old, new, vals, c):
    if user["id"] is not None:
        if c["task_need_due"] and not new.get("due") and (not old or "due" in vals):
            raise Err("Заповніть поле «Виконати до»")
        if old and c["task_only_creator"] and not user["is_admin"] and old["created_by"] not in (None, user["id"]) and new["status_id"] != old["status_id"] and core.lcode(con, new["status_id"]) == "done":
            raise Err("Завершити завдання може лише той, хто його створив")
        if not old and c["task_creator_watch"]:
            w = json.loads(new.get("watchers") or "[]")
            vals["watchers"] = json.dumps(w if user["id"] in w else w + [user["id"]])
    if old and new.get("status_id") == old["status_id"]:
        return
    done = core.lcode(con, new.get("status_id")) == "done"
    if done and c["task_check"] and any(not x["d"] for x in json.loads(new.get("checklist") or "[]")):
        raise Err("Спершу виконайте всі пункти чек-листа")
    vals["done_at"] = now()[:16] if done else None


def pre_todo(con, user, old, new, vals, c):
    if bool(new.get("done")) != bool(old and old["done"]):
        vals["done_at"] = now()[:16] if new.get("done") else None


def pre_contracts(con, user, old, new, vals, c):
    if c["con_end"] and not new.get("end") and (not old or "end" in vals):
        raise Err("Заповніть поле «Дата закінчення»")


def pre_proposals(con, user, old, new, vals, c):
    """Контактні дані підтягуються з ліда або з картки учня, якщо їх не ввели."""
    src = None if old else con.execute("SELECT * FROM leads WHERE id=?", (new["lead_id"],)).fetchone() if new.get("lead_id") else con.execute("SELECT * FROM students WHERE id=?", (new["student_id"],)).fetchone() if new.get("student_id") else None
    if src:
        for k in ("phone", "email", "address", "city", "region", "country", "zip"):
            if not new.get(k) and k in src.keys() and src[k]:
                vals[k] = src[k]
        if not new.get("contact"):
            vals["contact"] = " ".join(x for x in (src["last_name"], src["first_name"]) if x)


def pre_invoices(con, user, old, new, vals, c):
    if not old:
        for k, s in (("terms", "inv_terms"), ("client_note", "inv_client_note")):
            if c[s] and not new.get(k):
                vals[k] = c[s]


def pre_events(con, user, old, new, vals, c):
    if new.get("start") and new.get("end") and new["end"] < new["start"]:
        raise Err("Кінець події раніше за початок")


def pre_currencies(con, user, old, new, vals, c):
    for k, t in (("buy", "Курс покупки"), ("sell", "Курс продажу")):
        if vals.get(k):
            more.rate_of(vals[k], t)


for _n, _f in dict(leads=pre_leads, parents=pre_parents, tasks=pre_tasks, todo=pre_todo, contracts=pre_contracts, events=pre_events, currencies=pre_currencies, proposals=pre_proposals, invoices=pre_invoices).items():
    after(_n, _f)


def del_students(con, user, old):
    if cfg(con)["student_nodel"]:
        raise Err("Видалення учнів заборонено в «Конфігурації». Вимкніть учня замість видалення")


core.DEL["students"] = del_students
_moves = core.RULES["moves"]


def rule_moves(con, old, new, vals):
    try:
        _moves(con, old, new, vals)
    except Err as e:
        if not str(e).startswith("На складі лише") or not cfg(con)["stock_minus"]:
            raise


core.RULES["moves"] = rule_moves


def after_payments(con, user, i, old, new, diff):
    if old or not cfg(con)["inv_task"]:
        return
    r = con.execute("SELECT i.number,i.student_id,coalesce(i.manager_id,c.manager_id) m FROM invoices i LEFT JOIN contracts c ON c.id=i.contract_id WHERE i.id=?", (new["invoice_id"],)).fetchone()
    core.save(con, extra.SYSTEM, "tasks", dict(title=f"Перевірити оплату за рахунком {r['number']}", student_id=r["student_id"], assignee_id=r["m"] or user["id"], due=today()))


def after_currencies(con, user, i, old, new, diff):
    if {"rate", "buy", "sell"} & set(diff):
        con.execute("INSERT INTO rate_log(currency_id,rate,buy,sell,user_id,at) VALUES(?,?,?,?,?,?)", (i, new.get("rate"), new.get("buy"), new.get("sell"), user["id"], now()))


def after_events(con, user, i, old, new, diff):
    if diff.get("users"):
        for u in set(json.loads(diff["users"])) - set(json.loads((old or {}).get("users") or "[]")):
            notify(con, u, f"Вас запрошено на подію: {new['title']}, {new['start'][8:10]}.{new['start'][5:7]} {new['start'][11:16]}", f"events/{i}", user["id"])


core.AFTER.update(payments=after_payments, currencies=after_currencies, events=after_events)


core.EXTEND["projects"] = lambda con, user, r: dict(time=[dict(x) for x in con.execute("""SELECT e.*,t.title,round((julianday(coalesce(e.end,?))-julianday(e.start))*24,2) hours FROM time_entries e
    JOIN tasks t ON t.id=e.task_id WHERE t.deleted_at IS NULL AND t.project_id=? ORDER BY e.id DESC LIMIT 500""", (now(), r["id"]))])


def then(name, fn):
    old = core.AFTER.get(name)

    def both(con, user, i, was, new, diff):
        if old:
            old(con, user, i, was, new, diff)
        fn(con, user, i, was, new, diff)
    core.AFTER[name] = both


def after_leads(con, user, i, old, new, diff):
    h = cfg(con)["lead_remind"]
    if not old and h and new.get("manager_id"):
        core.save(con, extra.SYSTEM, "reminders", dict(title="Зв'язатися з новим лідом", at=(datetime.now() + timedelta(hours=h)).isoformat(sep=" ")[:16], user_id=new["manager_id"], lead_id=i))


def after_expenses(con, user, i, old, new, diff):
    if old or not new.get("auto_inv") or not new.get("student_id") or new.get("invoice_id"):
        return
    n = core.save(con, extra.SYSTEM, "invoices", dict(student_id=new["student_id"], date=new["date"], due=(date.fromisoformat(new["date"]) + timedelta(cfg(con)["inv_days"])).isoformat(), amount=new["amount"] / 100, purpose=new.get("title") or "Відшкодування витрат", company_id=new.get("company_id"), project_id=new.get("project_id")))
    con.execute("UPDATE expenses SET invoice_id=?,billable=1 WHERE id=?", (n, i))


then("leads", after_leads)
then("expenses", after_expenses)
_timer = extra.timer_start


def timer_start(con, user, data):
    _timer(con, user, data)
    s, t = cfg(con)["task_timer_status"], data.get("task_id")
    if s and t and con.execute("SELECT 1 FROM tasks t JOIN lists l ON l.id=t.status_id WHERE t.id=? AND coalesce(l.code,'')<>'done' AND l.id<>?", (int(t), s)).fetchone():
        core.save(con, extra.SYSTEM, "tasks", dict(status_id=s), int(t))


extra.timer_start = timer_start
core.EXTEND["currencies"] = lambda con, user, r: dict(rates=[dict(x) for x in con.execute("SELECT * FROM rate_log WHERE currency_id=? ORDER BY id DESC LIMIT 200", (r["id"],))])
_tick = extra.tick


def goals_tick(con):
    for r in con.execute("SELECT * FROM goals WHERE deleted_at IS NULL AND manager_id IS NOT NULL AND start<=? AND (tell_start=1 OR tell_done=1 OR tell_fail=1) AND end>=? LIMIT 500", (today(), (date.today() - timedelta(7)).isoformat())).fetchall():
        told, ok = r["told"] or "", extra.goal_progress(con, dict(r))["percent"] >= 100
        for k, on, text in (("s", r["tell_start"], "Почалася мета"), ("d", r["tell_done"] and ok, "Мету досягнуто"), ("f", r["tell_fail"] and not ok and r["end"] < today(), "Мету не досягнуто")):
            if on and k not in told:
                told += k
                notify(con, r["manager_id"], f"{text}: {r['title']}", f"goals/{r['id']}")
        con.execute("UPDATE goals SET told=? WHERE id=?", (told, r["id"]))


def tick(con):
    _tick(con)
    c = cfg(con)
    goals_tick(con)
    if c["keep_audit"]:
        con.execute("DELETE FROM audit WHERE at<?", ((date.today() - timedelta(c["keep_audit"])).isoformat(),))
    if c["keep_rem"]:
        con.execute("UPDATE reminders SET deleted_at=? WHERE deleted_at IS NULL AND done=1 AND at<?", (now(), (date.today() - timedelta(c["keep_rem"])).isoformat()))
    s = c["task_late"]
    if s:
        for r in con.execute("SELECT t.id FROM tasks t JOIN lists l ON l.id=t.status_id WHERE t.deleted_at IS NULL AND due<? AND coalesce(l.code,'')<>'done' AND status_id<>? LIMIT 200", (today(), s)).fetchall():
            core.save(con, extra.SYSTEM, "tasks", dict(status_id=s), r["id"])


extra.tick = tick


# ---------- опитування з кількома запитаннями ----------
_survey = core.EXTEND["surveys"]


def survey_card(con, user, s):
    out = _survey(con, user, s)
    qs = s["questions"] if isinstance(s["questions"], list) else json.loads(s["questions"] or "[]")
    rows = [dict(r, value=json.loads(r["value"])) for r in con.execute("SELECT * FROM answers WHERE survey_id=?", (s["id"],))]
    out["more"] = [dict(q, mine=next((r["value"] for r in rows if r["q"] == n and r["user_id"] == user["id"]), None), total=sum(r["q"] == n for r in rows),
                        results=[dict(name=o, value=sum(k in (r["value"] if isinstance(r["value"], list) else [r["value"]]) for r in rows if r["q"] == n)) for k, o in enumerate(q["opts"])],
                        texts=[r["value"] for r in rows if r["q"] == n] if q["kind"] == "text" and (user["is_admin"] or s["created_by"] == user["id"]) else []) for n, q in enumerate(qs)]
    return out


core.EXTEND["surveys"] = survey_card


def answer(con, user, i, data):
    s = core.raw(con, user, "surveys", i)
    qs = json.loads(s["questions"] or "[]")
    if not _survey(con, user, s)["open"]:
        raise Err("Голосування зараз закрите")
    n, v = data.get("q"), data.get("value")
    if not isinstance(n, int) or not 0 <= n < len(qs):
        raise Err("Запитання не знайдено")
    ok = lambda x: isinstance(x, int) and not isinstance(x, bool) and 0 <= x < len(qs[n]["opts"])
    if qs[n]["kind"] == "text":
        v = str(v or "").strip()[:2000]
    elif qs[n]["kind"] == "one" and not ok(v) or qs[n]["kind"] == "many" and not (isinstance(v, list) and v and all(map(ok, v))):
        raise Err("Виберіть варіант")
    if v == "":
        raise Err("Напишіть відповідь")
    con.execute("INSERT INTO answers VALUES(?,?,?,?,?) ON CONFLICT DO UPDATE SET value=excluded.value,at=excluded.at", (i, user["id"], n, json.dumps(v, ensure_ascii=False), now()))


def rule_survey(con, old, new, vals, _r=core.RULES["surveys"]):
    _r(con, old, new, vals)
    if old and new.get("questions") != old.get("questions") and con.execute("SELECT 1 FROM answers WHERE survey_id=?", (old["id"],)).fetchone():
        raise Err("Уже є відповіді, тому запитання змінити не можна")


core.RULES["surveys"] = rule_survey


# ---------- обчислювані стовпці списків ----------
def calc(name):
    def deco(fn):
        old = core.PY.get(name)
        core.PY[name] = (lambda con, r: {**old(con, r), **fn(con, r)}) if old else fn
        return fn
    return deco


def Q(con, sql, *a):
    r = con.execute(sql, a).fetchone()
    return r and r[0]


FILL = ("first_name", "last_name", "phone", "email", "type_id", "source_id", "manager_id", "location_id", "class_id", "year_id", "child_first", "child_birth", "messenger_id", "heard_ids", "next_date")


@calc("leads")
def _(con, r):
    i, end = r["id"], Q(con, "SELECT min(at) FROM lead_stages g JOIN lists s ON s.id=g.status_id WHERE lead_id=? AND s.code IN ('won','refused','campaign_won')", r["id"])
    st = con.execute("SELECT code,hours FROM lists WHERE id=?", (r["status_id"],)).fetchone()
    late, ago = False, lambda s: (datetime.now() - datetime.fromisoformat(s)).total_seconds() / 3600
    if st["code"] not in ("won", "refused", "campaign_won"):
        sla = cfg(con)["lead_sla"]
        late = bool(r["next_date"] and r["next_date"] < today() or st["hours"] and ago(Q(con, "SELECT max(at) FROM lead_stages WHERE lead_id=?", i) or r["created_at"]) > st["hours"]
                    or sla and ago(r["created_at"]) > sla and not Q(con, "SELECT 1 FROM activities WHERE entity='leads' AND entity_id=? AND kind IN ('call','meeting','comment')", i))
        end = None
    s = r["student_id"]
    tun = con.execute("SELECT title FROM tunnels WHERE deleted_at IS NULL AND active=1 AND from_id=? LIMIT 1", (r["status_id"],)).fetchone()
    return dict(tunnel=tun and tun[0], late=late, n_prop=Q(con, "SELECT count(*) FROM proposals WHERE deleted_at IS NULL AND lead_id=?", i), n_inv=Q(con, "SELECT count(*) FROM invoices WHERE deleted_at IS NULL AND student_id=?", s) if s else 0,
                conv_at=s and Q(con, "SELECT substr(created_at,1,10) FROM students WHERE id=?", s), fill=round(100 * sum(r.get(k) not in (None, "", "[]") for k in FILL) / len(FILL)),
                days=max(0, (datetime.fromisoformat(end or now()) - datetime.fromisoformat(r["created_at"])).days))


@calc("students")
def _(con, r):
    i, out = r["id"], {}
    par = {k: con.execute("SELECT * FROM parents WHERE id=? AND deleted_at IS NULL", (r[k],)).fetchone() if r[k] else None for k in ("mother_id", "father_id")}
    m, f = par.values()
    g = lambda p, k: p[k] if p else None
    ids = [x for x in (r["mother_id"], r["father_id"], r["guardian_id"]) if x]
    q = ",".join("?" * len(ids))
    kin = con.execute(f"SELECT first_name FROM students WHERE deleted_at IS NULL AND id<>? AND (mother_id IN ({q}) OR father_id IN ({q}) OR guardian_id IN ({q})) LIMIT 5", (i, *ids, *ids, *ids)).fetchall() if ids else []
    ev = con.execute("SELECT start,title FROM events WHERE deleted_at IS NULL AND public=1 AND student_id=? AND start>=? ORDER BY start LIMIT 1", (i, now()[:16])).fetchone()
    last = Q(con, "SELECT max(x) FROM (SELECT max(at) x FROM calls WHERE deleted_at IS NULL AND student_id=? UNION ALL SELECT max(at) FROM activities WHERE entity='students' AND entity_id=? AND kind IN ('call','meeting','comment'))", i, i)
    out.update(on=not r["off"], m_phone2=g(m, "phone"), m_email2=g(m, "email"), f_work=g(f, "workplace"), f_prof=g(f, "profession"), m_phone=g(m, "phone"), m_work=g(m, "workplace"), m_prof=g(m, "profession"), m_email=g(m, "email"), f_phone=g(f, "phone"), f_email=g(f, "email"), kin=", ".join(x[0] for x in kin), last_contact=last and last[:10],
               last_contract=Q(con, "SELECT number FROM contracts WHERE deleted_at IS NULL AND student_id=? ORDER BY date DESC,id DESC LIMIT 1", i), near=f"{ev[0][8:10]}.{ev[0][5:7]} {ev[1]}" if ev else None)
    return out


n_files = lambda con, name, i: Q(con, "SELECT count(*) FROM files WHERE deleted_at IS NULL AND entity=? AND entity_id=?", name, i)
calc("contracts")(lambda con, r: dict(vchasno=NOT_SENT, n_files=n_files(con, "contracts", r["id"])))
NOT_SENT = "Не відправлений"  # сервіс «Вчасно» не підключено


@calc("expenses")
def _(con, r):
    out = dict(n_files=n_files(con, "expenses", r["id"]), payer=payer(con, r["student_id"]) if r["student_id"] else None)
    for k in [x for x in ("romi", "roi") if r["in_" + x] and r["source_id"]]:  # оплати учнів, які прийшли з цього джерела того ж місяця
        got = Q(con, "SELECT sum(p.amount) FROM v_payments p JOIN leads l ON l.student_id=p.student_id WHERE p.deleted_at IS NULL AND l.deleted_at IS NULL AND l.source_id=? AND substr(l.created_at,1,7)=?", r["source_id"], r["date"][:7]) or 0
        cost = Q(con, f"SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND in_{k}=1 AND source_id=? AND substr(date,1,7)=?", r["source_id"], r["date"][:7])
        out[k] = more.pc(got - cost, cost)
    return out


calc("outgoing")(lambda con, r: dict(vchasno=NOT_SENT))
calc("shipments")(lambda con, r: dict(payer=payer(con, r["student_id"]) if r["student_id"] else None))
calc("sms")(lambda con, r: dict(state="Не надіслано: службу не підключено", whom=dict(students="Клієнти", leads="Ліди", staff="Співробітники").get(r["audience"])))
calc("prices")(lambda con, r: dict(net=round(r["price"] * (100 - (r["discount"] or 0)) / 100), cur="UAH"))
PAYER = f"SELECT {ENTITIES['parents']['label'].format(t='p.')} FROM parents p WHERE p.id="


def payer(con, student, contract=None):
    return contract and Q(con, PAYER + "(SELECT payer_id FROM contracts WHERE id=?)", contract) or Q(con, PAYER + "(SELECT coalesce(guardian_id,mother_id,father_id) FROM students WHERE id=?)", student)


calc("invoices")(lambda con, r: dict(year=int(r["date"][:4]), paid_at=Q(con, "SELECT max(date) FROM payments WHERE deleted_at IS NULL AND invoice_id=?", r["id"]), payer=payer(con, r["student_id"], r["contract_id"]), vchasno=NOT_SENT,
                                         offer=Q(con, "SELECT number FROM proposals WHERE id=coalesce(?,(SELECT proposal_id FROM contracts WHERE id=?))", r["proposal_id"], r["contract_id"])))
calc("waybills")(lambda con, r: dict(vchasno=NOT_SENT, payer=payer(con, r["student_id"])))


@calc("payments")
def _(con, r):
    i = con.execute("SELECT student_id,contract_id,company_id FROM invoices WHERE id=?", (r["invoice_id"],)).fetchone()
    return dict(student_id=i["student_id"], payer=payer(con, i["student_id"], i["contract_id"]), company=i["company_id"] and core.lval(con, i["company_id"]), in_cur=r["amount"])


calc("proposals")(lambda con, r: dict(company=Q(con, "SELECT value FROM lists WHERE id=coalesce(?,(SELECT company_id FROM contracts WHERE deleted_at IS NULL AND proposal_id=?))", r["company_id"], r["id"]), contract=Q(con, "SELECT number FROM contracts WHERE deleted_at IS NULL AND proposal_id=?", r["id"]), invoice=Q(con, "SELECT i.number FROM invoices i JOIN contracts c ON c.id=i.contract_id WHERE i.deleted_at IS NULL AND c.proposal_id=? ORDER BY i.id LIMIT 1", r["id"])))
HOURS = "SELECT round(sum(julianday(coalesce(e.end,datetime('now','localtime')))-julianday(e.start))*24,1) FROM time_entries e"


@calc("tasks")
def _(con, r):
    ch = json.loads(r["checklist"] or "[]")
    return dict(chk=f"{sum(x['d'] for x in ch)} з {len(ch)}" if ch else "", hours=Q(con, HOURS + " WHERE e.task_id=?", r["id"]) or 0, n_sub=Q(con, "SELECT count(*) FROM tasks WHERE deleted_at IS NULL AND parent_id=?", r["id"]),
                n_new=Q(con, "SELECT count(*) FROM activities WHERE entity='tasks' AND entity_id=? AND kind='comment' AND at>=?", r["id"], (date.today() - timedelta(3)).isoformat()))


calc("projects")(lambda con, r: dict(hours=Q(con, HOURS + " JOIN tasks t ON t.id=e.task_id WHERE t.project_id=?", r["id"]) or 0, costs=Q(con, "SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND project_id=?", r["id"]) or 0))
CHANGED = lambda con, n, r: (Q(con, "SELECT max(at) FROM audit WHERE entity=? AND entity_id=? AND action IN ('створення','зміна')", n, r["id"]) or r["created_at"])[:10]
calc("articles")(lambda con, r: dict(on=not r["off"], changed=CHANGED(con, "articles", r), views=Q(con, "SELECT count(*) FROM views WHERE entity='articles' AND entity_id=?", r["id"]), likes=Q(con, "SELECT count(*) FROM likes WHERE entity='articles' AND entity_id=?", r["id"])))
calc("surveys")(lambda con, r: dict(on=not r["closed"] and (not r["end"] or r["end"] >= today()), n_q=1 + len(json.loads(r["questions"] or "[]")), n_u=len(json.loads(r["voters"] or "[]")) or Q(con, "SELECT count(*) FROM users WHERE active=1")))
calc("templates")(lambda con, r: dict(changed=CHANGED(con, "templates", r)))


@calc("calls")
def _(con, r):
    tail = "%" + re.sub(r"\D", "", r["phone"])[-9:]
    for t, name, kind in (("parents", ENTITIES["parents"]["label"], "Батьки"), ("leads", ENTITIES["leads"]["label"], "Лід")):
        x = con.execute(f"SELECT {name.format(t='')} FROM {t} WHERE deleted_at IS NULL AND phone LIKE ? LIMIT 1", (tail,)).fetchone()
        if x:
            return dict(contact=x[0], ckind=kind, rel="Клієнт" if kind == "Батьки" or r["student_id"] else "Потенційний клієнт")
    return dict(contact=None, ckind="Невідомий", rel=None)


ABOUT = [(f["key"], f["ref"], f["label"]) for f in ENTITIES["reminders"]["fields"] if f["type"] == "ref"]


@calc("reminders")
def _(con, r):
    for k, ent, t in ABOUT:
        if r.get(k):
            return dict(about=f"{t} № {r[k]}")
    return dict(about="Особисте")


# ---------- додаткові фільтри списків, ----------
code = lambda c: f"t.status_id IN (SELECT id FROM lists WHERE code='{c}')"
VIEWS = {
    "leads": dict(junk=("Неякісні", "t.junk=1"), lost=("Програні", code("refused")), public=("Видно всім", "t.public=1"), today=("Зв'язалися сьогодні", "(t.last_contact=:d OR EXISTS(SELECT 1 FROM activities a WHERE a.entity='leads' AND a.entity_id=t.id AND a.kind IN ('call','meeting') AND date(a.at)=:d))"),
                  new=("Створені сьогодні", "date(t.created_at)=:d"), free=("Не призначено відповідального", "t.manager_id IS NULL"), noremind=("Без нагадувань", "t.next_date IS NULL")),
    "students": {"mine": ("Мої учні", "t.manager_id=:u"), "on": ("Не показувати неактивних", "coalesce(t.off,0)=0"), "none": ("Без договорів", "NOT EXISTS(SELECT 1 FROM contracts c WHERE c.student_id=t.id AND c.deleted_at IS NULL)", "Типи договорів", "contracts"),
                 **{f"k{n}": (f"Договори по типу {v}", f"EXISTS(SELECT 1 FROM contracts c JOIN lists l ON l.id=c.type_id WHERE c.student_id=t.id AND c.deleted_at IS NULL AND l.value='{v}')", "Типи договорів", "contracts") for n, v in enumerate(("Школа", "Садок", "Табір", "Додаткова угода"))}},
    "contracts": dict(over=("Закінчився термін дії", "t.end<:d"), free=("Договір без обмеження по часу", "t.end IS NULL")),
    "invoices": dict(draft=("Не відправлено", "t.state='draft'"), nopay=("Рахунок без оплати", "t.state='issued' AND t.paid=0"), repeat=("Повторюваний рахунок", "t.repeat IS NOT NULL"), disc=("Зі знижкою", "EXISTS(SELECT 1 FROM json_each(coalesce(t.items,'[]')) j WHERE json_extract(j.value,'$.d')>0)")),
    "proposals": dict(over=("Минув", "t.open_till<:d"), leads=("Прив'язані контакти", "t.lead_id IS NOT NULL"), clients=("Прив'язані клієнти", "t.student_id IS NOT NULL")),
    "tasks": dict(made=("Завдання, створені мною", "t.created_by=:u"), mine=("Завдань, закріплено за мною", "t.assignee_id=:u"), watch=("Завдання, де я спостерігач", "EXISTS(SELECT 1 FROM json_each(coalesce(t.watchers,'[]')) WHERE value=:u)"), free=("Не призначений", "t.assignee_id IS NULL"), repeat=("Повторювана", "t.repeat IS NOT NULL")),
    "projects": dict(mine=("Мої проекти", "(t.manager_id=:u OR EXISTS(SELECT 1 FROM json_each(coalesce(t.members,'[]')) WHERE value=:u))")),
    "expenses": dict(bill=("Оплачуваний", "(t.billable=1 OR t.invoice_id IS NOT NULL)"), nobill=("Не оплачуваний", "coalesce(t.billable,0)=0 AND t.invoice_id IS NULL"), repeat=("Повторюваний", "t.repeat IS NOT NULL"), roi=("Враховано в ROI", "t.in_roi=1"), noroi=("Не враховано в ROI", "coalesce(t.in_roi,0)=0"), romi=("Враховано в ROMI", "t.in_romi=1")),
    "calls": dict(ok=("Виключити неуспішні", "t.direction<>'missed'")),
    "prices": dict(on=("Не виводити вимкнені", "coalesce(t.off,0)=0")),
    "notes": dict(task=("Нотатки завдань", "t.task_id IS NOT NULL")),
}


_has = lambda table, alias, cond="1=1": f"EXISTS(SELECT 1 FROM {table} {alias} WHERE {alias}.student_id=t.id AND {alias}.deleted_at IS NULL AND {cond})"
_st = lambda c, *codes: f"{c}.status_id IN (SELECT id FROM lists WHERE code IN ({','.join(repr(x) for x in codes)}))"
VIEWS["students"].update(
    i_no=("Без рахунків", "NOT " + _has("invoices", "x"), "Рахунки на оплату", "finance"), i_open=("Є неоплачені", _has("v_invoices", "x", "x.state='issued' AND x.paid<x.amount"), "Рахунки на оплату", "finance"),
    i_late=("Є прострочені", _has("v_invoices", "x", "x.state='issued' AND x.paid<x.amount AND x.due<:d"), "Рахунки на оплату", "finance"), i_paid=("Усе оплачено", _has("invoices", "x") + " AND NOT " + _has("v_invoices", "x", "x.state='issued' AND x.paid<x.amount"), "Рахунки на оплату", "finance"),
    j_yes=("Є проекти", _has("projects", "x"), "Проекти", "projects"), j_open=("Є незавершені", _has("projects", "x", "NOT " + _st("x", "done", "cancelled")), "Проекти", "projects"), j_no=("Без проектів", "NOT " + _has("projects", "x"), "Проекти", "projects"),
    p_yes=("Є пропозиції", _has("proposals", "x"), "Пропозиції", "proposals"), p_open=("Є чинні", _has("proposals", "x", "(x.open_till IS NULL OR x.open_till>=:d)"), "Пропозиції", "proposals"), p_no=("Без пропозицій", "NOT " + _has("proposals", "x"), "Пропозиції", "proposals"))
VIEWS["tasks"].update({f"r_{k}": (t, f"t.{k}_id IS NOT NULL", "За зв'язком") for k, t in dict(lead="Лід", student="Учень", project="Проект", block="Блок").items()}, r_no=("Без зв'язку", "coalesce(t.lead_id,t.student_id,t.project_id,t.block_id) IS NULL", "За зв'язком"))


def view_filter(name):
    def fn(user, v):
        out = []
        for one in str(v).split(",")[:10]:
            x = VIEWS[name].get(one)
            if not x or len(x) > 3 and user["perms"][x[3]] == "none":
                raise Err("Невідомий фільтр")
            out.append("(" + re.sub(r"(?<![:\w]):([du])\b", lambda m: f"'{today()}'" if m[1] == "d" else str(int(user["id"])), x[1]) + ")")
        return " AND ".join(out), []
    return fn


for _n in VIEWS:
    core.FILTERS.setdefault(_n, {})["view"] = view_filter(_n)


def in_list(sql):
    def fn(user, v):
        ids = [int(x) for x in str(v).split(",") if x.isdigit()][:200]
        return sql.replace("??", ",".join("?" * len(ids)) or "NULL"), ids * sql.count("??")
    return fn


def like(key):
    return lambda user, v: (f"fold(t.{key}) LIKE ? ESCAPE '\\'", ["%" + re.sub(r"([\\%_])", r"\\\1", str(v).casefold()) + "%"])


for _n, _k, _s in (("leads", "in_tunnel", "t.status_id IN (SELECT from_id FROM tunnels WHERE deleted_at IS NULL AND id IN (??))"),
                   ("invoices", "pay", "(EXISTS(SELECT 1 FROM payments p WHERE p.deleted_at IS NULL AND p.invoice_id=t.id AND p.method_id IN (??)) OR EXISTS(SELECT 1 FROM json_each(coalesce(t.methods,'[]')) WHERE value IN (??)))"),
                   ("payments", "company", "EXISTS(SELECT 1 FROM invoices i WHERE i.id=t.invoice_id AND i.company_id IN (??))")):
    core.FILTERS.setdefault(_n, {})[_k] = in_list(_s)
for _k in ("utm_source", "utm_medium", "utm_campaign", "utm_content"):
    core.FILTERS["leads"][_k] = like(_k)
core.FILTERS["tasks"]["shown"] = lambda user, v: ("NOT EXISTS(SELECT 1 FROM projects p WHERE p.id=t.project_id AND p.hide_tasks=1)", [])


# ---------- друк: сума словами й додаткові рядки рахунку ----------
def words(kop):
    n, k = divmod(int(kop), 100)
    if n >= 10 ** 9:
        return f"{n} грн {k:02d} коп."
    ones = ["", "один", "два", "три", "чотири", "п'ять", "шість", "сім", "вісім", "дев'ять", "десять", "одинадцять", "дванадцять", "тринадцять", "чотирнадцять", "п'ятнадцять", "шістнадцять", "сімнадцять", "вісімнадцять", "дев'ятнадцять"]
    tens = ["", "", "двадцять", "тридцять", "сорок", "п'ятдесят", "шістдесят", "сімдесят", "вісімдесят", "дев'яносто"]
    hund = ["", "сто", "двісті", "триста", "чотириста", "п'ятсот", "шістсот", "сімсот", "вісімсот", "дев'ятсот"]
    form = lambda x, a, b, c: c if 10 < x % 100 < 20 else a if x % 10 == 1 else b if x % 10 in (2, 3, 4) else c
    out = []
    for size, names in ((10 ** 6, ("мільйон", "мільйони", "мільйонів")), (1000, ("тисяча", "тисячі", "тисяч")), (1, ("гривня", "гривні", "гривень"))):
        x, n = divmod(n, size)
        if x:
            r = x % 100
            low = [ones[r]] if r < 20 else [tens[r // 10], ones[r % 10]]
            if size < 10 ** 6:
                low = [dict(один="одна", два="дві").get(w, w) for w in low]
            out += [hund[x // 100], *low]
        if x or size == 1:
            out.append(form(x, *names))
    s = " ".join(w for w in out if w)
    s = "нуль " + s if kop < 100 else s
    return s[0].upper() + s[1:] + f" {k:02d} коп."


_print = extra.print_doc


def print_doc(con, user, name, i, tid=None):
    row = core.raw(con, user, name, i)
    if not tid and row.get("template_id") and not Q(con, "SELECT 1 FROM doc_texts WHERE entity=? AND entity_id=?", name, i):
        tid = Q(con, "SELECT id FROM templates WHERE id=? AND kind=? AND deleted_at IS NULL", row["template_id"], name)
    d, c = _print(con, user, name, i, tid), cfg(con)
    if row.get("hide_items"):
        d["items"] = []
    d["stamp"], out = c["pdf_stamp_on"] in ("all", name), []
    if name == "invoices":
        m = lambda v: f"{v / 100:,.2f}".replace(",", " ").replace(".", ",") + " грн"
        r = con.execute("SELECT * FROM v_invoices WHERE id=?", (i,)).fetchone()
        if c["inv_words"]:
            out.append(["Сума словами", words(row["amount"])])
        if c["inv_show_status"]:
            out.append(["Статус", next(f for f in ENTITIES["invoices"]["computed"] if f["key"] == "status")["choices"].get(r["status"], "")])
        if c["inv_show_pays"]:
            out += [[f"Оплата {p['date'][8:10]}.{p['date'][5:7]}.{p['date'][:4]}", m(p["amount"])] for p in con.execute("SELECT date,amount FROM payments WHERE deleted_at IS NULL AND invoice_id=? ORDER BY date", (i,))]
        if c["inv_debt"]:
            out.append(["Борг клієнта", m(Q(con, "SELECT sum(amount-paid) FROM v_invoices WHERE deleted_at IS NULL AND state='issued' AND student_id=?", row["student_id"]) or 0)])
        if c["inv_manager"] and row["manager_id"]:
            out.append(["Відповідальний менеджер", core.con_name(con, row["manager_id"])])
        out += [[t, row[k]] for k, t in (("client_note", "Примітка"), ("terms", "Умови")) if row.get(k)]
    return d | dict(more=out)


extra.print_doc = print_doc


# ---------- довідники ----------
def uses(lst):
    return [(n, f["key"], f["type"]) for n, e in ENTITIES.items() for f in e["fields"] if f.get("list") == lst]


def list_info(con, user, lst):
    core.need_admin(user)
    if lst not in LISTS:
        raise Err("Довідник не знайдено", 404)
    rows = [dict(r, used=0) for r in con.execute("SELECT * FROM lists WHERE list=? ORDER BY position,id", (lst,))]
    where, total = [], {}
    for n, k, t in uses(lst):
        src = f"SELECT {k} v FROM {n} WHERE deleted_at IS NULL AND {k} IS NOT NULL" if t == "list" else f"SELECT j.value v FROM {n},json_each({n}.{k}) j WHERE deleted_at IS NULL"
        got = dict(con.execute(f"SELECT v,count(*) FROM ({src}) GROUP BY v").fetchall())
        where.append(ENTITIES[n]["title"])
        for v, c in got.items():
            total[v] = total.get(v, 0) + c
    for r in rows:
        r["used"] = total.get(r["id"], 0)
    d = con.execute("SELECT descr FROM custom_lists WHERE 'u'||id=?", (lst,)).fetchone()
    return dict(rows=rows, title=LISTS[lst][0], where=sorted(set(where)), descr=d and d[0], main=next((n for n, k, t in uses(lst) if n in ("leads", "contracts", "students", "tasks", "projects", "expenses")), None))


def dicts(con, user):
    core.need_admin(user)
    n, d = dict(con.execute("SELECT list,count(*) FROM lists GROUP BY list").fetchall()), {f"u{r['id']}": dict(r) for r in con.execute("SELECT * FROM custom_lists")}
    return [dict(key=k, title=v[0], n=n.get(k, 0), custom=k in d, descr=d.get(k, {}).get("descr"), where=sorted({ENTITIES[x[0]]["title"] for x in uses(k)})) for k, v in LISTS.items()]


def delete_list(con, user, i):
    core.need_admin(user)
    r = con.execute("SELECT * FROM lists WHERE id=?", (i,)).fetchone()
    if not r:
        raise Err("Значення не знайдено", 404)
    if r["code"]:
        raise Err("Це значення потрібне програмі, видалити його не можна")
    if next(x["used"] for x in list_info(con, user, r["list"])["rows"] if x["id"] == i) or i in [v for v in cfg(con).values() if isinstance(v, int) and not isinstance(v, bool) and v > 40]:
        raise Err("Значення використовується. Вимкніть його замість видалення")
    try:
        con.execute("DELETE FROM lists WHERE id=?", (i,))
    except sqlite3.IntegrityError:
        raise Err("Значення є в історії записів. Вимкніть його замість видалення") from None
    core.audit(con, user, "довідник: видалено", "lists", i, {"значення": r["value"]})


def list_descr(con, user, key, data):
    core.need_admin(user)
    if not con.execute("UPDATE custom_lists SET descr=? WHERE 'u'||id=?", (str(data.get("descr") or "").strip()[:500], key)).rowcount:
        raise Err("Опис можна додати лише до власного довідника")


# ---------- ролі ----------
def role_new(con, user, data):
    core.need_admin(user)
    n = str(data.get("name") or "").strip()[:60]
    if not n or con.execute("SELECT 1 FROM roles WHERE fold(name)=fold(?)", (n,)).fetchone():
        raise Err("Введіть нову назву ролі")
    base = con.execute("SELECT perms FROM roles WHERE id=? AND is_admin=0", (data.get("copy"),)).fetchone()
    i = con.execute("INSERT INTO roles(name,is_admin,perms) VALUES(?,0,?)", (n, base[0] if base else json.dumps(dict.fromkeys(core.PERMS, "none")))).lastrowid
    core.audit(con, user, "нова роль", "roles", i, {"роль": n})
    return i


def role_delete(con, user, i):
    core.need_admin(user)
    r = con.execute("SELECT * FROM roles WHERE id=?", (i,)).fetchone()
    if not r or r["is_admin"]:
        raise Err("Цю роль видалити не можна")
    if con.execute("SELECT 1 FROM users WHERE role_id=?", (i,)).fetchone():
        raise Err("Роль призначено співробітникам. Спершу змініть їм роль")
    con.execute("DELETE FROM roles WHERE id=?", (i,))
    core.audit(con, user, "роль видалено", "roles", i, {"роль": r["name"]})


# ---------- імпорт із таблиці ----------
IMPORT = ("leads", "students", "parents", "prices", "products", "expenses")


def import_value(con, user, f, s):
    t, s = f["type"], str(s or "").strip()
    low = s.casefold()
    if not s:
        return None
    if t == "date" or t == "datetime":
        m = re.match(r"(\d{1,2})[./](\d{1,2})[./](\d{4})(.*)", s)
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}{m[4]}" if m else s
    if t == "bool":
        return low in ("так", "1", "true", "yes", "+", "увімкнено")
    if t in ("list", "multi"):
        out = []
        for x in [s] if t == "list" else re.split(r"[,;]", s):
            r = con.execute("SELECT id FROM lists WHERE list=? AND fold(value)=fold(?)", (f["list"], x.strip())).fetchone()
            if not r:
                raise Err(f"{f['label']}: у довіднику немає «{x.strip()}»")
            out.append(r[0])
        return out[0] if t == "list" else out
    if t == "user":
        r = con.execute("SELECT id FROM users WHERE fold(name)=fold(?)", (s,)).fetchone()
        if not r:
            raise Err(f"{f['label']}: немає співробітника «{s}»")
        return r[0]
    if t == "choice":
        r = next((k for k, v in f["choices"].items() if v.casefold() == low), None)
        if not r:
            raise Err(f"{f['label']}: немає значення «{s}»")
        return r
    if t == "ref":
        w, a = scope(user, f["ref"], "t.")
        r = con.execute(f"SELECT id FROM {f['ref']} t WHERE deleted_at IS NULL AND fold({ENTITIES[f['ref']]['label'].format(t='t.')})=fold(?) AND {w}", (s, *a)).fetchall()
        if len(r) != 1:
            raise Err(f"{f['label']}: «{s}» " + ("не знайдено" if not r else "є кілька разів"))
        return r[0][0]
    return s


def import_rows(con, user, name, data):
    rows, dry = data.get("rows"), bool(data.get("dry"))
    if not isinstance(rows, list) or not 2 <= len(rows) <= 2001 or not all(isinstance(r, list) for r in rows):
        raise Err("Потрібна таблиця: перший рядок із назвами стовпців, далі до 2000 рядків")
    lst = name[6:] if name.startswith("lists-") else None
    if lst:
        core.need_admin(user)
    elif name not in IMPORT:
        raise Err("Для цього розділу імпорту немає", 404)
    else:
        need(user, ENTITIES[name]["perm"], True)
        if not may(con, user, "import_who"):
            raise Err("Імпорт дозволено лише адміністраторам", 403)
    heads, errors, ok = [str(x or "").strip().casefold().lstrip("\ufeff") for x in rows[0]], [], 0
    cols = {}
    if not lst:
        skip = ("items", "checklist", "users", "secret", "questions", "photo")
        fs = [f for f in ENTITIES[name]["fields"] if not f.get("readonly") and f["type"] not in skip and core.visible(user, f)]
        for n, t in enumerate(heads):
            f = next((f for f in fs if t in (f["label"].casefold(), re.sub(r",\s*(грн|%)$", "", f["label"]).casefold(), str(f.get("was", "")).casefold())), None)
            if f and f not in cols.values():
                cols[n] = f
        if not cols:
            raise Err("Жодна назва стовпця не збігається з полями розділу. Візьміть зразок")
    con.execute("SAVEPOINT whole")
    for n, r in enumerate(rows[1:], 2):
        if not any(str(x or "").strip() for x in r):
            continue
        con.execute("SAVEPOINT one")
        try:
            if lst:
                core.save_list(con, user, dict(list=lst, value=r[0], **(dict(descr=r[1]) if len(r) > 1 else {})))
            else:
                core.save(con, user, name, {f["key"]: import_value(con, user, f, r[k] if k < len(r) else "") for k, f in cols.items() if k < len(r) and str(r[k] or "").strip()})
            ok += 1
        except Err as e:
            con.execute("ROLLBACK TO one")
            errors.append(dict(row=n, text=str(e)))
        con.execute("RELEASE one")
    if dry:
        con.execute("ROLLBACK TO whole")
    con.execute("RELEASE whole")
    if not dry and ok:
        core.audit(con, user, "імпорт", None if lst else name, None, {"рядків": ok})
    return dict(ok=ok, errors=errors[:200], failed=len(errors), columns=[f["label"] for f in cols.values()], skipped=[str(rows[0][n]) for n, t in enumerate(heads) if t and not lst and n not in cols])


# ---------- журнал операцій, швидкі списки, активність ----------
def audit_rows(con, user, q):
    ent = q.get("entity") or None
    if ent in ("projects", "tasks", "articles"):
        if need(user, ENTITIES[ent]["perm"]) == "own":
            raise Err("Недостатньо прав", 403)
    else:
        core.need_admin(user)
    c, a = ["1=1"], []
    for k, s in (("entity", "entity=?"), ("user", "user_id=?"), ("action", "action=?"), ("from", "date(at)>=?"), ("to", "date(at)<=?")):
        if q.get(k):
            c.append(s)
            a.append(core.parse_date(q[k], "Дата") if k in ("from", "to") else q[k])
    w, page = " AND ".join(c), max(1, int(q["page"]) if str(q.get("page", "")).isdigit() else 1)
    return dict(rows=[dict(r) for r in con.execute(f"SELECT * FROM audit WHERE {w} ORDER BY id DESC LIMIT 100 OFFSET ?", (*a, (page - 1) * 100))], total=Q(con, f"SELECT count(*) FROM audit WHERE {w}", *a), page=page,
                actions=[r[0] for r in con.execute("SELECT DISTINCT action FROM audit ORDER BY 1")] if user["is_admin"] else [])


def quick(con, user):
    out, p, u = {}, user["perms"], user["id"]
    if p["tasks"] != "none":
        w, a = scope(user, "tasks")
        for k in ("hot", "important"):
            out[k] = [dict(r) for r in con.execute(f"SELECT t.id,t.title,t.due FROM tasks t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND t.{k}=1 AND coalesce(s.code,'')<>'done' AND {w} ORDER BY t.due IS NULL,t.due LIMIT 15", a)]
    if p["projects"] != "none":
        out["projects"] = [dict(r) for r in con.execute("SELECT t.id,t.title,t.due FROM projects t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND coalesce(s.code,'') NOT IN ('done','cancelled') AND (t.manager_id=? OR EXISTS(SELECT 1 FROM json_each(t.members) WHERE value=?)) ORDER BY t.due IS NULL,t.due LIMIT 15", (u, u))]
    return out


def notify_stats(con, user, days):
    since = (date.today() - timedelta(min(max(days, 7), 365) - 1)).isoformat()
    by = lambda col: [dict(name=r[0], value=r[1]) for r in con.execute(f"SELECT {col},count(*) FROM notifications WHERE user_id=? AND at>=? GROUP BY 1 ORDER BY 1", (user["id"], since))]
    got, days_ = dict((x["name"], x["value"]) for x in by("date(at)")), []
    d = date.fromisoformat(since)
    while d <= date.today():
        days_.append(dict(name=d.isoformat(), value=got.get(d.isoformat(), 0)))
        d += timedelta(1)
    kinds = {}
    for x in by("CASE WHEN instr(link,'/')>0 THEN substr(link,1,instr(link,'/')-1) ELSE '' END"):
        kinds[NOTIFY.get(x["name"], "Інше")] = kinds.get(NOTIFY.get(x["name"], "Інше"), 0) + x["value"]
    return dict(days=days_, kinds=[dict(name=k, value=v) for k, v in sorted(kinds.items(), key=lambda x: -x[1])], unread=Q(con, "SELECT count(*) FROM notifications WHERE user_id=? AND read_at IS NULL", user["id"]))


# ---------- звіти, яких ще не було ----------
T, B, L, U = more.T, more.B, more.L, more.U


def r_lead_staff(c):
    st = c.q("SELECT id,value FROM lists WHERE list='lead_status' AND active=1 ORDER BY position")
    rows = []
    for u in c.q("SELECT id,name FROM users ORDER BY name COLLATE uk") + [dict(id=None, name="Не призначено")]:
        n = dict(c.con.execute(f"SELECT t.status_id,count(*) FROM leads t WHERE {c.lw} AND t.manager_id IS ? GROUP BY 1", (*c.la, u["id"])).fetchall())
        if n:
            rows.append([u["name"], sum(n.values()), *(n.get(s["id"], 0) for s in st)])
    return [T("Ліди за співробітниками й статусами", ["Відповідальний", "Усього"] + [s["value"] for s in st], rows)]


def r_missed(c):
    rows = c.q("SELECT at,phone,manager_id FROM calls WHERE deleted_at IS NULL AND direction='missed' AND date(at) BETWEEN ? AND ? ORDER BY at DESC", c.a, c.b)
    back = [Q(c.con, "SELECT min(at) FROM calls WHERE deleted_at IS NULL AND direction<>'missed' AND phone=? AND at>?", r["phone"], r["at"]) for r in rows]
    st = lambda s: f"{s[8:10]}.{s[5:7]}.{s[:4]} {s[11:16]}"
    return [B("Втрачені дзвінки", [["Передзвонили", sum(map(bool, back))], ["Не передзвонили", len(back) - sum(map(bool, back))]]),
            T("Перелік", ["Коли", "Номер", "Співробітник", "Зв'язалися"], [[st(r["at"]), r["phone"], core.con_name(c.con, r["manager_id"]), st(b) if b else "Ні"] for r, b in zip(rows, back)])]


core.con_name = lambda con, i: Q(con, "SELECT name FROM users WHERE id=?", i) or ""


def r_workcal(c):
    a = max(date.fromisoformat(c.a), date.fromisoformat(c.b) - timedelta(30))
    days = [(a + timedelta(n)).isoformat() for n in range((date.fromisoformat(c.b) - a).days + 1)]
    by = {}
    for r in c.q("SELECT user_id u,date(start) d,round(sum(julianday(end)-julianday(start))*24,1) h FROM time_entries WHERE end IS NOT NULL AND date(start) BETWEEN ? AND ? GROUP BY 1,2", days[0], c.b):
        by.setdefault(core.con_name(c.con, r["u"]), {})[r["d"]] = r["h"]
    return [T("Календар робочого часу, годин", ["Співробітник", "Разом"] + [d[8:] + "." + d[5:7] for d in days], [[n, round(sum(v.values()), 1), *(v.get(d, "") for d in days)] for n, v in sorted(by.items())], "Показано до 31 дня до кінця вибраного періоду.")]


def r_freetime(c):
    return [T("Незалежний робочий час (без завдання)", ["Співробітник", "Записів", "Годин", "Тег"], c.q(f"SELECT {U('user_id')},count(*),round(sum(julianday(end)-julianday(start))*24,1),coalesce(tag,'Без тегу') FROM time_entries WHERE end IS NOT NULL AND task_id IS NULL AND date(start) BETWEEN ? AND ? GROUP BY user_id,tag ORDER BY 3 DESC", c.a, c.b))]


def sales(c):
    return c.q("""SELECT p.title n,sum(CASE kind WHEN 'sale' THEN qty ELSE -qty END) q,sum((CASE kind WHEN 'sale' THEN qty ELSE -qty END)*coalesce(m.price,0)) s,sum((CASE kind WHEN 'sale' THEN qty ELSE -qty END)*coalesce(p.cost,0)) c
        FROM moves m JOIN products p ON p.id=m.product_id WHERE m.deleted_at IS NULL AND m.kind IN ('sale','back') AND m.date BETWEEN ? AND ? GROUP BY p.id ORDER BY 3 DESC""", c.a, c.b)


def r_margin(c):
    return [T("Маржа по собівартості", ["Товар", "Продано", "Виручка, грн", "Собівартість, грн", "Маржа, грн", "Маржа"], [[r["n"], r["q"], r["s"] / 100, r["c"] / 100, (r["s"] - r["c"]) / 100, more.pc(r["s"] - r["c"], r["s"])] for r in sales(c)])]


def r_abc(c):
    rows, acc, out, lim = [r for r in sales(c) if r["s"] > 0], 0, [], [cfg(c.con)[k] / 100 for k in ("abc_a", "abc_b")]
    total = sum(r["s"] for r in rows)
    for r in rows:
        k = "A" if acc < lim[0] * total else "B" if acc < lim[1] * total else "C"
        acc += r["s"]
        out.append([r["n"], r["q"], r["s"] / 100, more.pc(r["s"], total), k])
    return [T("ABC-аналіз торгівлі", ["Товар", "Продано", "Виручка, грн", "Частка", "Група"], out, f"A: перші {lim[0]:.0%} виручки, B: далі до {lim[1]:.0%}, C: решта.")]


def r_overview(c):
    rows = c.q(f"""SELECT t.id,t.title,{U('t.assignee_id')} who,{L('t.status_id')} st,t.created_at,t.start,t.due,t.done_at,(SELECT count(*) FROM activities a WHERE a.entity='tasks' AND a.entity_id=t.id AND a.kind='comment') com,
        (SELECT count(*) FROM files f WHERE f.entity='tasks' AND f.entity_id=t.id AND f.deleted_at IS NULL) fil,(SELECT round(sum(julianday(end)-julianday(start))*24,1) FROM time_entries e WHERE e.task_id=t.id AND e.end IS NOT NULL) h
        FROM tasks t WHERE t.deleted_at IS NULL AND date(t.created_at) BETWEEN ? AND ? ORDER BY who COLLATE uk,t.due LIMIT 1000""", c.a, c.b)
    d = lambda s: f"{s[8:10]}.{s[5:7]}.{s[:4]}" if s else ""
    late = lambda r: "Так" if r["due"] and (r["done_at"] or now())[:10] <= r["due"] and r["done_at"] else "Ні" if r["due"] and (r["done_at"] or today())[:10] > r["due"] else ""
    return [T("Огляд завдань", ["Співробітник", "Завдання", "Статус", "Створено", "Початок", "Виконати до", "Завершено", "Вчасно", "Коментарів", "Файлів", "Годин"],
              [[r["who"] or "Не призначено", r["title"], r["st"], d(r["created_at"]), d(r["start"]), d(r["due"]), d(r["done_at"]), late(r), r["com"], r["fil"], r["h"] or 0] for r in rows])]


def months(a, b):
    y, m = int(a[:4]), int(a[5:7])
    while f"{y}-{m:02d}" <= b[:7] and y < 2100:
        yield f"{y}-{m:02d}"
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)


def r_metric(k, title, note):
    def rep(c):
        out = []
        for m in list(months(c.a, c.b))[-24:]:
            a, b = max(m + "-01", c.a), min(m + "-31", c.b)
            one = lambda s, *x: Q(c.con, s, *x) or 0
            pay = one("SELECT sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ?", a, b) / 100
            n = one("SELECT count(DISTINCT student_id) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ?", a, b)
            cost = one("SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND date BETWEEN ? AND ?", a, b) / 100
            ads = one("SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND in_romi=1 AND date BETWEEN ? AND ?", a, b) / 100
            won = one("SELECT count(*) FROM students WHERE deleted_at IS NULL AND date(created_at) BETWEEN ? AND ?", a, b)
            newpay = one("SELECT sum(amount) FROM v_payments p JOIN students s ON s.id=p.student_id WHERE p.deleted_at IS NULL AND date(s.created_at) BETWEEN ? AND ?", a, b) / 100
            r = lambda x, y, p=False: (round(100 * x / y, 1) if p else round(x / y, 2)) if y else ""
            row = dict(arpu=(pay, n, r(pay, n)), cac=(ads, won, r(ads, won)), roi=(pay, cost, r(pay - cost, cost, True)), romi=(newpay, ads, r(newpay - ads, ads, True)), roasm=(newpay, ads, r(newpay, ads, True)))[k]
            out.append([f"{m[5:]}.{m[:4]}", *row])
        heads = dict(arpu=["Оплачено, грн", "Учнів платили", "ARPU, грн"], cac=["Реклама, грн", "Нових учнів", "CAC, грн"], roi=["Надходження, грн", "Витрати, грн", "ROI, %"], romi=["Оплати нових учнів, грн", "Реклама, грн", "ROMI, %"], roasm=["Оплати нових учнів, грн", "Реклама, грн", "ROAS, %"])[k]
        return [T(title, ["Місяць"] + heads, out, note)]
    return rep


def r_cost(c):
    return [T("Маржа по ціні закупки", ["Товар", "Продано", "Закупка, грн", "Виручка, грн", "Маржа, грн", "Націнка"], [[r["n"], r["q"], r["c"] / 100, r["s"] / 100, (r["s"] - r["c"]) / 100, more.pc(r["s"] - r["c"], r["c"])] for r in sales(c)])]


def r_callload(c):
    n = dict(c.con.execute("SELECT CAST(substr(at,12,2) AS INTEGER),count(*) FROM calls WHERE deleted_at IS NULL AND direction IN ('in','missed') AND date(at) BETWEEN ? AND ? GROUP BY 1", (c.a, c.b)).fetchall())
    w = dict(c.con.execute("SELECT CAST(strftime('%w',at) AS INTEGER),count(*) FROM calls WHERE deleted_at IS NULL AND direction IN ('in','missed') AND date(at) BETWEEN ? AND ? GROUP BY 1", (c.a, c.b)).fetchall())
    return [B("Вхідні дзвінки за годинами", [[f"{x:02d}:00", n.get(x, 0)] for x in range(7, 22)]), B("Вхідні дзвінки за днями тижня", [[t, w.get(x, 0)] for x, t in ((1, "Понеділок"), (2, "Вівторок"), (3, "Середа"), (4, "Четвер"), (5, "П'ятниця"), (6, "Субота"), (0, "Неділя"))])]


def r_callstaff(c):
    return [T("Статистика дзвінків співробітників", ["Співробітник", "Усього", "Вхідні", "Вихідні", "Пропущені", "Хвилин"], c.q(f"""SELECT coalesce({U('manager_id')},'Не вказано'),count(*),sum(direction='in'),sum(direction='out'),sum(direction='missed'),coalesce(sum(minutes),0)
        FROM calls WHERE deleted_at IS NULL AND date(at) BETWEEN ? AND ? GROUP BY manager_id ORDER BY 2 DESC""", c.a, c.b))]


def r_invpay(c):
    who = ENTITIES["students"]["label"].format(t="s.")
    d = lambda s: f"{s[8:10]}.{s[5:7]}.{s[:4]}"
    return [T("Оплати за рахунками", ["Рахунок №", "Учень", "Дата платежу", "Спосіб платежу", "Сума рахунку, грн", "Оплачено, грн"], [[r[0], r[1] or "", d(r[2]), r[3] or "", r[4] / 100, r[5] / 100] for r in c.con.execute(
        f"SELECT i.number,{who},p.date,{L('p.method_id')},i.amount,p.amount FROM payments p JOIN invoices i ON i.id=p.invoice_id LEFT JOIN students s ON s.id=i.student_id WHERE p.deleted_at IS NULL AND i.deleted_at IS NULL AND p.date BETWEEN ? AND ? ORDER BY p.date DESC,p.id DESC LIMIT 2000", (c.a, c.b))])]


R = extra.REPORTS
R.update({
    "cost": ("Торгівля", "Маржа по ціні закупки", r_cost, ["stock"]), "callload": ("Комунікації", "Завантаженість вхідними дзвінками", r_callload, ["calls"]), "callstaff": ("Комунікації", "Статистика дзвінків співробітників", r_callstaff, ["calls"]),
    "invpay": ("Продажі", "Оплати за рахунками", r_invpay, ["finance", "students"]),
    "arpu": ("Рентабельність", "ARPU", r_metric("arpu", "ARPU: дохід на учня", "Сума оплат за місяць, поділена на кількість учнів, які платили."), ["finance"]),
    "cac": ("Рентабельність", "CAC", r_metric("cac", "CAC: ціна нового учня", "Витрати з позначкою «Враховувати в рентабельності реклами», поділені на кількість нових учнів місяця."), ["finance", "expenses", "students"]),
    "roasm": ("Рентабельність", "ROAS", r_metric("roasm", "ROAS: віддача реклами", "Усі оплати учнів, створених цього місяця, поділені на рекламні витрати."), ["finance", "expenses", "students"]),
    "roi": ("Рентабельність", "ROI", r_metric("roi", "ROI", "(Надходження − усі витрати) / витрати."), ["finance", "expenses"]),
    "romim": ("Рентабельність", "ROMI", r_metric("romi", "ROMI", "(Оплати нових учнів − реклама) / реклама."), ["finance", "expenses", "students"]),
    "lead_staff": ("Продажі", "Статистика за співробітниками", r_lead_staff, ["leads"]), "missed": ("Комунікації", "Статистика по втраченим", r_missed, ["calls"]),
    "margin": ("Торгівля", "Маржа по собівартості", r_margin, ["stock"]), "abc": ("Торгівля", "ABC торгівлі", r_abc, ["stock"]),
    "workcal": ("Кадри", "Календар робочого часу", r_workcal, ["admin"]), "freetime": ("Кадри", "Незалежний робочий час", r_freetime, ["admin"]), "overview": ("Проекти", "Огляд завдань", r_overview, ["tasks"])})
# групи, назви й порядок звітів звіти, яких там не було, стоять у кінці груп
_TREE = {
    "Рентабельність": dict(arpu="ARPU", cac="CAC", crr="CRR", ltv="LTV", roas="LTV / CAC", roasm="ROAS", roi="ROI", romim="ROMI", romi="Реклама за джерелами"),
    "Фінанси": dict(expenses="Витрати", csum="Договори", groups="Загальна сума за групами клієнтів", payments="Загальний дохід", income="Прибутки / Витрати", methods="Способи оплати (Транзакції)", plan="Очікувані платежі", tax="Податки"),
    "Продажі": dict(weekly="Воронка продажів по тижнях", dyn="Динаміка рахунків", clients="Звіт за клієнтами", pricecat="Звіт за прайсами послуг", proposals="Звіт за пропозиціями", leads="Ліди", multi="Мультиворонка продажів", invpay="Оплати за рахунками", campaign="Передпідписна-вступна кампанія",
                   perspective="Перспектива", contracts="Підписані контракти нові", locations="Підсумкові дані за юнітами", invoices="Створені рахунки", camps="Табори", items="ABC - звіт послуги", rfm="RFM - звіт", funnel="Воронка продажів", lead_staff="Статистика за співробітниками",
                   lost="Відмови", cstatus="Договори: статуси й оригінали", discounts="Знижки", utm="UTM-мітки", heard="Звідки дізналися, теги"),
    "Торгівля": dict(margin="Маржа по собівартості", cost="Маржа по ціні закупки", stock="Склад / Позиція / Залишок", trade="Товари", abc="ABC - аналіз торгівлі"),
    "Комунікації": dict(callload="Завантаженість вхідними дзвінками", calls="Загальна статистика дзвінків", callstaff="Статистика дзвінків співробітників", results="Статистика за результатами дзвінка", missed="Статистика по втраченим", chat="Чат і коментарі", response="Швидкість першої відповіді ліду"),
    "Кадри": dict(kb="База знань", staff="Ефективність співробітників", workcal="Календар робочого часу", activity="Моніторинг активності", freetime="Незалежний робочий час", worktime="Робочий час", hr="HR звіт"),
    "Проекти": dict(tasks="Звіт за завданнями", ptasks="Звіт за завданнями в проектах", projects="Звіт за проектами", overview="Огляд завдань"),
    "Інші звіти": dict(students="Склад учнів", aikom="AIKOM")}
_rows = [(k, (g, t, *R[k][2:])) for g, d in _TREE.items() for k, t in d.items()]
assert {k for k, _ in _rows} == set(R), set(R) ^ {k for k, _ in _rows}
R.clear()
R.update(_rows)
_allowed = extra.report_allowed


def report_allowed(user, key):
    if key == "lead_staff":
        return user["perms"]["reports"] != "none" and user["perms"]["leads"] != "none"
    return _allowed(user, key)


extra.report_allowed = report_allowed
