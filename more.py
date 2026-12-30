"""Третя частина правил: власні поля, бізнес-процеси, повторення, склад, валюти, податки, сховище, кабінет клієнта, форми, решта звітів."""
import base64
import ctypes
import hashlib
import json
import secrets
import sys
import time
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

import core
import extra
from core import Err, now, today
from extra import LIVE, SYSTEM, notify
from schema import CUSTOM_OK, ENTITIES, LISTS

BASE_LISTS = set(LISTS)
FIELD_TYPES = dict(text="Рядок", textarea="Довгий текст", number="Ціле число", money="Сума, грн", date="Дата", bool="Так або ні", list="Вибір зі списку", multi="Кілька значень зі списку", phone="Телефон", email="Ел. пошта")


# ---------- налаштування, власні поля та списки ----------
def init(con):
    for s in ("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)",
              "CREATE TABLE IF NOT EXISTS custom_lists(id INTEGER PRIMARY KEY, title TEXT NOT NULL)",
              """CREATE TABLE IF NOT EXISTS custom_fields(id INTEGER PRIMARY KEY, entity TEXT NOT NULL, label TEXT NOT NULL, type TEXT NOT NULL, list TEXT, grp TEXT,
                 in_table INTEGER NOT NULL DEFAULT 0, filter INTEGER NOT NULL DEFAULT 0, sens INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1)""",
              "CREATE TABLE IF NOT EXISTS likes(entity TEXT, entity_id INTEGER, user_id INTEGER, PRIMARY KEY(entity,entity_id,user_id))",
              "CREATE TABLE IF NOT EXISTS views(entity TEXT, entity_id INTEGER, user_id INTEGER, at TEXT, PRIMARY KEY(entity,entity_id,user_id))",
              "CREATE TABLE IF NOT EXISTS api_tokens(id INTEGER PRIMARY KEY, title TEXT NOT NULL, token TEXT NOT NULL UNIQUE, user_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, used_at TEXT)",
              "CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL UNIQUE REFERENCES parents(id), login TEXT NOT NULL UNIQUE, pass TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)",
              "CREATE TABLE IF NOT EXISTS client_sessions(token TEXT PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), expires TEXT NOT NULL)"):
        con.execute(s)
    have = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
    for f in core.STAFF:
        if f["key"] not in have:
            con.execute(f"ALTER TABLE users ADD COLUMN {f['key']} {'INTEGER' if f['type'] == 'list' else 'TEXT'}")
    if "tag" not in {r["name"] for r in con.execute("PRAGMA table_info(time_entries)")}:
        con.execute("ALTER TABLE time_entries ADD COLUMN tag TEXT")
    load_custom(con)


def load_custom(con):
    for k in [k for k in LISTS if k not in BASE_LISTS]:
        del LISTS[k]
    for r in con.execute("SELECT * FROM custom_lists").fetchall():
        LISTS[f"u{r['id']}"] = (r["title"], [])
    by = {}
    for r in con.execute("SELECT * FROM custom_fields WHERE active=1 ORDER BY id").fetchall():
        f = dict(key=f"cf_{r['id']}", label=r["label"], type=r["type"], g=r["grp"] or "Настроювані поля", custom=True)
        f.update({k: v for k, v in dict(list=r["list"], table=bool(r["in_table"]), filter=bool(r["filter"]), sens=bool(r["sens"])).items() if v})
        by.setdefault(r["entity"], []).append(f)
    for n in CUSTOM_OK:
        ENTITIES[n]["fields"] = [f for f in ENTITIES[n]["fields"] if not f.get("custom")] + by.get(n, [])


core.INIT.append(init)
core.INIT.append(lambda con: con.execute("""CREATE TABLE IF NOT EXISTS doc_texts(entity TEXT, entity_id INTEGER, body TEXT NOT NULL, at TEXT NOT NULL,
    user_id INTEGER, PRIMARY KEY(entity,entity_id))"""))


def save_doc(con, user, name, i, blocks):
    """Текст документа, змінений вручну. Зберігаються лише абзаци й прості ознаки тексту, без HTML."""
    if name not in ("contracts", "invoices", "proposals", "waybills", "orders", "outgoing", "applications"):
        raise Err("Розділ не має документів", 404)
    core.need(user, ENTITIES[name]["perm"], write=True)
    core.raw(con, user, name, i)
    if not blocks:
        con.execute("DELETE FROM doc_texts WHERE entity=? AND entity_id=?", (name, i))
        return core.audit(con, user, "документ заповнено з шаблону", name, i)
    if not isinstance(blocks, list) or len(blocks) > 3000:
        raise Err("Завеликий документ")
    out = []
    for b in blocks:
        try:
            runs = [{"s": str(r["s"])[:20000], **{k: 1 for k in "biu" if r.get(k)}} for r in b.get("r", [])]
            out.append(dict(t=b["t"] if b["t"] in ("h", "p", "items") else "p", a=b.get("a") if b.get("a") in ("center", "right", "justify") else "", r=runs))
        except (AttributeError, KeyError, TypeError):
            raise Err("Документ не прочитано")
    body = json.dumps(out, ensure_ascii=False)
    if len(body) > 500_000:
        raise Err("Завеликий документ")
    con.execute("INSERT INTO doc_texts VALUES(?,?,?,?,?) ON CONFLICT DO UPDATE SET body=excluded.body,at=excluded.at,user_id=excluded.user_id", (name, i, body, core.now(), user["id"]))
    core.audit(con, user, "документ змінено", name, i)


def save_custom_list(con, user, data):
    core.need_admin(user)
    t = str(data.get("title") or "").strip()[:100]
    if not t or t.casefold() in {v[0].casefold() for v in LISTS.values()}:
        raise Err("Введіть нову назву довідника")
    i = con.execute("INSERT INTO custom_lists(title) VALUES(?)", (t,)).lastrowid
    core.audit(con, user, "новий довідник", None, None, {"назва": t})
    load_custom(con)
    return f"u{i}"


def custom_fields(con, user):
    core.need_admin(user)
    return dict(rows=[dict(r) for r in con.execute("SELECT * FROM custom_fields ORDER BY entity,id")], types=FIELD_TYPES, entities=CUSTOM_OK)


def save_custom_field(con, user, data, i=None):
    core.need_admin(user)
    old = con.execute("SELECT * FROM custom_fields WHERE id=?", (i,)).fetchone() if i else None
    if i and not old:
        raise Err("Поле не знайдено", 404)
    g = lambda k, d=None: data.get(k, old[k] if old else d)
    ent, typ, lst = (old["entity"], old["type"], old["list"]) if old else (data.get("entity"), data.get("type"), data.get("list") or None)
    label = str(g("label") or "").strip()[:100]
    if ent not in CUSTOM_OK or typ not in FIELD_TYPES:
        raise Err("Виберіть розділ і тип поля")
    if not label or any(f["label"].casefold() == label.casefold() and f["key"] != f"cf_{i}" for f in core.all_fields(ENTITIES[ent])):
        raise Err("Введіть назву, якої в розділі ще немає")
    if typ in ("list", "multi") and lst not in LISTS:
        raise Err("Виберіть довідник для списку")
    flag = lambda k: int(bool(g(k, 1 if k == "active" else 0)))
    vals = (label, str(g("grp") or "").strip()[:60] or None, flag("in_table"), int(flag("filter") and typ in ("list", "multi", "bool")), flag("sens"), flag("active"))
    if old:
        con.execute("UPDATE custom_fields SET label=?,grp=?,in_table=?,filter=?,sens=?,active=? WHERE id=?", (*vals, i))
    else:
        i = con.execute("INSERT INTO custom_fields(label,grp,in_table,filter,sens,active,entity,type,list) VALUES(?,?,?,?,?,?,?,?,?)",
                        (*vals, ent, typ, lst if typ in ("list", "multi") else None)).lastrowid
        con.execute(f"ALTER TABLE {ent} ADD COLUMN cf_{i} {'INTEGER' if typ in core.INT_TYPES else 'TEXT'}")
    core.audit(con, user, "настроюване поле", ent, None, {"поле": label})
    load_custom(con)
    return i


SETTINGS = {"menu", "theme", "dash", "quick", "client"}


def settings(con):
    return {r["key"]: json.loads(r["value"]) for r in con.execute("SELECT * FROM settings")}


def save_setting(con, user, key, value):
    core.need_admin(user)
    s = json.dumps(value, ensure_ascii=False)
    if key not in SETTINGS or not isinstance(value, dict) or len(s) > 20000:
        raise Err("Неправильне налаштування")
    con.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT DO UPDATE SET value=excluded.value", (key, s))
    core.audit(con, user, "налаштування", None, None, {"розділ": key})


# ---------- сховище паролів: шифрування Windows (DPAPI) ----------
class _Blob(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint32), ("p", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data, enc):
    if sys.platform != "win32":
        raise Err("Сховище паролів працює лише у Windows")
    buf = ctypes.create_string_buffer(data, len(data))
    a, b = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _Blob()
    fn = getattr(ctypes.windll.crypt32, "CryptProtectData" if enc else "CryptUnprotectData")
    if not fn(ctypes.byref(a), None, None, None, None, 1, ctypes.byref(b)):
        raise Err("Пароль не розшифровано: його збережено під іншим користувачем Windows або на іншому комп'ютері")
    try:
        return ctypes.string_at(b.p, b.n)
    finally:
        free = ctypes.windll.kernel32.LocalFree
        free.argtypes = [ctypes.c_void_p]
        free(ctypes.cast(b.p, ctypes.c_void_p))


core.SECRET["enc"] = lambda s: base64.b64encode(_dpapi(s.encode(), True)).decode()


def reveal(con, user, i):
    r = core.raw(con, user, "vault", i)
    if not r["pass"]:
        raise Err("Пароль не збережено")
    core.audit(con, user, "перегляд пароля", "vault", i)
    return dict(value=_dpapi(base64.b64decode(r["pass"]), False).decode())


# ---------- валюта, податки ----------
def rate_of(s, label="Курс"):
    try:
        d = Decimal(str(s).replace(",", ".").replace(" ", ""))
        if not d.is_finite() or not 0 < d < 10 ** 6:
            raise InvalidOperation
        return d
    except InvalidOperation:
        raise Err(f"{label}: неправильне число") from None


def pre_currency(con, user, old, new, vals):
    if new.get("currency_id"):
        if not new.get("cur_amount"):
            raise Err("Вкажіть суму у валюті")
        if not new.get("rate"):
            vals["rate"] = new["rate"] = con.execute("SELECT rate FROM currencies WHERE id=?", (new["currency_id"],)).fetchone()[0]
        vals["amount"] = int((new["cur_amount"] * rate_of(new["rate"])).quantize(Decimal(1), "ROUND_HALF_UP"))


def pre_currencies(con, user, old, new, vals):
    if new.get("rate"):
        rate_of(new["rate"])


def tax_in(field):
    def calc(con, r):
        t = con.execute("SELECT rate FROM taxes WHERE id=?", (r["tax_id"],)).fetchone() if r.get("tax_id") else None
        return dict(tax=round(r[field] * t[0] / (100 + t[0])) if t and r[field] else None)
    return calc


core.PY.update(contracts=tax_in("total"), invoices=tax_in("amount"), proposals=tax_in("total"), waybills=tax_in("total"), expenses=tax_in("amount"))


# ---------- повторення ----------
def shift(d, how, n=1):
    d = date.fromisoformat(d)
    return (d + timedelta(dict(week=7, week2=14)[how] * n) if how.startswith("week") else core.add_months(d, dict(month=1, month2=2, quarter=3, half=6, year=12)[how] * n)).isoformat()


def pre_repeat(base):
    def pre(con, user, old, new, vals):
        if not new.get("repeat"):
            vals["repeat_next"] = None
        elif not old or old.get("repeat") != new["repeat"] or old.get(base) != new.get(base):
            if new.get("repeat_left") is None:
                raise Err("Вкажіть, скільки разів повторити")
            if new.get("contract_id"):
                raise Err("Рахунки за договором створюються з графіка платежів, повторення для них не потрібне")
            if not new.get(base):
                raise Err("Для повторення вкажіть дату")
            vals["repeat_next"] = shift(new[base], new["repeat"])
    return pre


def pre_expenses(con, user, old, new, vals):
    pre_currency(con, user, old, new, vals)
    pre_repeat("date")(con, user, old, new, vals)


def pre_tasks(con, user, old, new, vals):
    pre_repeat("due")(con, user, old, new, vals)
    seen, p = {old["id"]} if old else set(), new.get("parent_id")
    while p:
        if p in seen:
            raise Err("Завдання не може бути підзадачею самого себе")
        seen.add(p)
        r = con.execute("SELECT parent_id FROM tasks WHERE id=?", (p,)).fetchone()
        p = r and r[0]


def repeat_tick(con):
    for name in ("invoices", "expenses", "tasks"):
        for r in con.execute(f"SELECT * FROM {name} WHERE deleted_at IS NULL AND repeat IS NOT NULL AND repeat_left>0 AND repeat_next<=? ORDER BY id LIMIT 50", (today(),)).fetchall():
            r = dict(r)
            nxt, left = r["repeat_next"], r["repeat_left"]
            while left > 0 and nxt <= today():
                skip = {"id", "number", "state", "repeat", "repeat_left", "repeat_next", "created_at", "created_by", "deleted_at"}
                c = {k: v for k, v in r.items() if k not in skip}
                if name == "tasks":
                    c.update(status_id=core.lid(con, "task_status", "todo"), due=nxt, start=None,
                             checklist=json.dumps([dict(i, d=False) for i in json.loads(r["checklist"] or "[]")], ensure_ascii=False))
                else:
                    c["date"] = nxt
                if name == "invoices":
                    c["number"] = core.next_number(con, "invoices", "Р", nxt)
                    c["due"] = (date.fromisoformat(nxt) + (date.fromisoformat(r["due"]) - date.fromisoformat(r["date"]))).isoformat()
                c.update(created_at=now(), created_by=r["created_by"])
                n = con.execute(f"INSERT INTO {name}({','.join(c)}) VALUES({','.join('?' * len(c))})", tuple(c.values())).lastrowid
                core.audit(con, SYSTEM, "повторення", name, n)
                notify(con, r.get("assignee_id") or r.get("manager_id") or r["created_by"], f"Створено за розкладом: {ENTITIES[name]['one']} {c.get('number') or c.get('title') or ''}", f"{name}/{n}")
                left, nxt = left - 1, shift(nxt, r["repeat"])
            con.execute(f"UPDATE {name} SET repeat_left=?,repeat_next=? WHERE id=?", (left, nxt, r["id"]))
    for r in con.execute("SELECT * FROM goals WHERE deleted_at IS NULL AND repeat IS NOT NULL AND coalesce(cycles,2)>1 AND end<?", (today(),)).fetchall():
        c = {k: r[k] for k in r.keys() if k not in ("id", "created_at", "deleted_at", "told")}
        c["cycles"] = c["cycles"] and c["cycles"] - 1
        a, b = c["start"], c["end"]
        while b < today():
            whole = date.fromisoformat(b) + timedelta(1)  # кінець місяця лишається кінцем місяця
            a, b = shift(a, r["repeat"]), (date.fromisoformat(shift(whole.isoformat(), r["repeat"])) - timedelta(1)).isoformat()
        c.update(start=a, end=b, created_at=now())
        con.execute(f"INSERT INTO goals({','.join(c)}) VALUES({','.join('?' * len(c))})", tuple(c.values()))
        con.execute("UPDATE goals SET repeat=NULL WHERE id=?", (r["id"],))


_tick = extra.tick


def tick(con):
    _tick(con)
    repeat_tick(con)
    con.execute("DELETE FROM client_sessions WHERE expires<?", (now(),))


extra.tick = tick


# ---------- бізнес-процеси ----------
def run_processes(con, user, name, i, old, new, diff):
    if user["id"] is None or name not in ("leads", "contracts", "tasks", "proposals", "projects"):
        return  # дії самої програми не запускають правила вдруге
    event = "status" if old and "status_id" in diff else "create" if not old else None
    if not event:
        return
    for p in con.execute("SELECT * FROM processes WHERE deleted_at IS NULL AND active=1 AND section=? AND event=? ORDER BY id", (name, event)).fetchall():
        if p["s_" + name] and p["s_" + name] != new["status_id"]:
            continue
        boss = "assignee_id" if name == "tasks" else "manager_id"
        who = p["user_id"] or new.get(boss) or user["id"]
        label = con.execute(f"SELECT {ENTITIES[name]['label'].format(t='')} FROM {name} WHERE id=?", (i,)).fetchone()[0]
        text = f"{p['text'] or p['title']}: {label}"[:300]
        if p["action"] == "task":
            link = {"leads": dict(lead_id=i), "projects": dict(project_id=i), "tasks": dict(parent_id=i)}.get(name) or dict(student_id=new.get("student_id"))
            core.save(con, SYSTEM, "tasks", dict(title=text, assignee_id=who, due=(date.today() + timedelta(p["days"] or 0)).isoformat(), descr=f"Створено правилом «{p['title']}»", **link))
        elif p["action"] == "notify":
            notify(con, who, text, f"{name}/{i}")
        elif p["action"] == "manager" and p["user_id"]:
            core.save(con, SYSTEM, name, {boss: p["user_id"]}, i)
        elif p["action"] == "tag" and p["tag_id"] and any(f["key"] == "tags" for f in ENTITIES[name]["fields"]):
            cur = json.loads(con.execute(f"SELECT tags FROM {name} WHERE id=?", (i,)).fetchone()[0] or "[]")
            core.save(con, SYSTEM, name, dict(tags=sorted({*cur, p["tag_id"]})), i)


core.AFTER["*"] = run_processes


def rule_processes(con, old, new, vals):
    need = {"manager": ("user_id", "Вкажіть, кого призначити"), "tag": ("tag_id", "Вкажіть тег")}.get(new["action"])
    if need and not new.get(need[0]):
        raise Err(need[1])


def pre_leads(con, user, old, new, vals):
    t = new.get("type_id")
    if t and (old and (new["status_id"] != old["status_id"])):
        r = con.execute("SELECT statuses FROM type_statuses WHERE type_id=? AND deleted_at IS NULL", (t,)).fetchone()
        if r and new["status_id"] not in json.loads(r[0]):
            raise Err("Для цього інтересу такий статус не дозволено")


# ---------- склад ----------
SIGN = "CASE kind WHEN 'in' THEN qty WHEN 'back' THEN qty ELSE -qty END"


def stock(con, pid, store=None):
    return con.execute(f"SELECT coalesce(sum({SIGN}),0) FROM moves WHERE deleted_at IS NULL AND product_id=?" + (" AND store_id=?" if store else ""), (pid, store) if store else (pid,)).fetchone()[0]


def rule_moves(con, old, new, vals):
    if old and any(new.get(k) != old[k] for k in ("kind", "product_id", "store_id", "qty", "price")):
        raise Err("Щоб змінити товар, кількість або ціну, видаліть запис і створіть новий")
    if not old and new["kind"] in ("sale", "off") and stock(con, new["product_id"], new["store_id"]) < new["qty"]:
        raise Err(f"На складі лише {stock(con, new['product_id'], new['store_id'])}")
    if not old and not new.get("price") and new["kind"] in ("in", "sale", "back"):
        r = con.execute("SELECT cost,price FROM products WHERE id=?", (new["product_id"],)).fetchone()
        vals["price"] = r["cost" if new["kind"] == "in" else "price"]


def del_moves(con, user, old):
    if old["kind"] in ("in", "back") and stock(con, old["product_id"], old["store_id"]) < old["qty"]:
        raise Err("Не можна видалити: цей товар уже продано або списано")


# ---------- новини, база знань ----------
def pre_posts(con, user, old, new, vals):
    if old and old["created_by"] != user["id"] and not user["is_admin"]:
        raise Err("Змінити новину може лише її автор або адміністратор", 403)


def del_posts(con, user, old):
    pre_posts(con, user, old, old, {})


def social(name):
    def ext(con, user, row):
        i = row["id"]
        return dict(likes=con.execute("SELECT count(*) FROM likes WHERE entity=? AND entity_id=?", (name, i)).fetchone()[0],
                    liked=bool(con.execute("SELECT 1 FROM likes WHERE entity=? AND entity_id=? AND user_id=?", (name, i, user["id"])).fetchone()),
                    views=con.execute("SELECT count(*) FROM views WHERE entity=? AND entity_id=?", (name, i)).fetchone()[0])
    return ext


def like(con, user, name, i):
    if name not in ("posts", "articles", "announcements"):
        raise Err("Не знайдено", 404)
    core.raw(con, user, name, i)
    if not con.execute("DELETE FROM likes WHERE entity=? AND entity_id=? AND user_id=?", (name, i, user["id"])).rowcount:
        con.execute("INSERT INTO likes VALUES(?,?,?)", (name, i, user["id"]))


def seen(con, user, name, i):
    if name not in ("articles", "announcements"):
        raise Err("Не знайдено", 404)
    core.raw(con, user, name, i)
    con.execute("INSERT OR IGNORE INTO views VALUES(?,?,?,?)", (name, i, user["id"], now()))


def feed(con, user):
    rows = core.list_rows(con, user, "posts", size=100)["rows"]
    for r in rows:
        r.update(social("posts")(con, user, r))
        r["comments"] = [dict(x) for x in con.execute("SELECT user_id,text,at FROM activities WHERE entity='posts' AND entity_id=? ORDER BY id", (r["id"],))]
    return sorted(rows, key=lambda r: (not r["pinned"], -r["id"]))


# ---------- розсилки (лише підготовка) ----------
def sms_people(con, r):
    num = lambda k: r.get(k)
    if r["audience"] == "staff":
        return con.execute("SELECT count(DISTINCT phone) FROM users WHERE active=1 AND phone IS NOT NULL").fetchone()[0]
    if r["audience"] == "leads":
        c = [(k, num(v)) for k, v in (("status_id", "lead_status_id"), ("source_id", "source_id"), ("location_id", "location_id"), ("class_id", "class_id")) if num(v)]
        sql = "SELECT DISTINCT phone FROM leads WHERE deleted_at IS NULL AND phone IS NOT NULL"
    else:
        c = [(k, num(v)) for k, v in (("s.status_id", "client_status_id"), ("s.location_id", "location_id"), ("s.class_id", "class_id")) if num(v)]
        sql = "SELECT DISTINCT p.phone FROM students s JOIN parents p ON p.id IN (s.mother_id,s.father_id,s.guardian_id) WHERE s.deleted_at IS NULL AND p.deleted_at IS NULL AND p.phone IS NOT NULL"
    if r.get("tag_id"):
        sql += f" AND EXISTS(SELECT 1 FROM json_each({'' if r['audience'] == 'leads' else 's.'}tags) WHERE value={int(r['tag_id'])})"
    return len(con.execute(sql + "".join(f" AND {k}=?" for k, _ in c), [v for _, v in c]).fetchall())


core.PY.update(sms=lambda con, r: dict(recipients=sms_people(con, r)), products=lambda con, r: dict(qty=stock(con, r["id"])))


# ---------- інші перевірки ----------
def unique(table, key, text):
    def rule(con, old, new, vals):
        if con.execute(f"SELECT 1 FROM {table} WHERE {key}=? AND deleted_at IS NULL AND id IS NOT ?", (new[key], old and old["id"])).fetchone():
            raise Err(text)
    return rule


def pre_forms(con, user, old, new, vals):
    if not old:
        vals["key"] = secrets.token_urlsafe(9)


core.PRE.update(payments=pre_currency, currencies=pre_currencies, invoices=pre_repeat("date"), expenses=pre_expenses, tasks=pre_tasks, leads=pre_leads, posts=pre_posts, forms=pre_forms)
core.DEL.update(moves=del_moves, posts=del_posts)
core.RULES.update(moves=rule_moves, processes=rule_processes, companies=unique("companies", "company_id", "Реквізити цієї юрособи вже є"),
                  type_statuses=unique("type_statuses", "type_id", "Правило для цього інтересу вже є"))
_time = core.EXTEND["tasks"]
core.EXTEND.update(posts=social("posts"), articles=social("articles"), announcements=social("announcements"))


def siblings(con, user, row):
    p = [row[k] for k in ("mother_id", "father_id", "guardian_id") if row.get(k)]
    if not p:
        return dict(siblings=[])
    q = ",".join("?" * len(p))
    rows = con.execute(f"SELECT t.*,{ENTITIES['students']['label'].format(t='t.')} _label FROM students t WHERE deleted_at IS NULL AND id<>? AND (mother_id IN ({q}) OR father_id IN ({q}) OR guardian_id IN ({q}))",
                       (row["id"], *p, *p, *p)).fetchall()
    return dict(siblings=core.present(con, "students", rows, user))


core.EXTEND["students"] = siblings


def parent_card(con, user, row):
    r = con.execute("SELECT login,active FROM clients WHERE parent_id=?", (row["id"],)).fetchone()
    return dict(client=dict(r) if r else None)


core.EXTEND["parents"] = parent_card


def lead_card(con, user, row):
    """Те, що картка ліда показує понад його поля: дублі, дні у статусах, зміни, рахунки й договори учня."""
    i, can = row["id"], lambda p: user["perms"][p] != "none"
    w, a = core.scope(user, "leads")
    rows = con.execute(f"SELECT t.*,{ENTITIES['leads']['label'].format(t='t.')} _label FROM leads t WHERE t.deleted_at IS NULL AND t.id<>? AND {w} "
                       "AND ((t.phone<>'' AND t.phone=?) OR (t.email<>'' AND fold(t.email)=fold(?))) ORDER BY t.id DESC LIMIT 100",
                       (i, *a, row["phone"], row["email"])).fetchall()
    out = dict(doubles=core.present(con, "leads", rows, user))
    now = datetime.now()
    since = lambda s, e=now: max(0, (e - datetime.fromisoformat(s)).days)
    st = con.execute("SELECT status_id,at FROM lead_stages WHERE lead_id=? ORDER BY at,id", (i,)).fetchall()
    days = {}
    for n, r in enumerate(st):
        end = datetime.fromisoformat(st[n + 1]["at"]) if n + 1 < len(st) else now
        days[r["status_id"]] = days.get(r["status_id"], 0) + since(r["at"], end)
    out["stages"] = days
    out["work_days"] = since(row["created_at"])
    log = con.execute("SELECT max(at) FROM audit WHERE entity='leads' AND entity_id=? AND action='зміна'", (i,)).fetchone()[0]
    out["changed_at"] = max([log or ""] + [r["at"] for r in st] + [row["created_at"]])
    r = con.execute("SELECT max(at) FROM activities WHERE entity='leads' AND entity_id=? AND kind IN ('call','meeting')", (i,)).fetchone()[0]
    out["last_contact"] = max(filter(None, (r, row.get("last_contact"))), default=None)
    if row.get("student_id"):
        for n in ("contracts", "invoices"):
            if can(ENTITIES[n]["perm"]):
                out[n] = core.list_rows(con, user, n, filters=dict(student_id=row["student_id"]), size=200)["rows"]
    if can("students"):
        for k in ("mother", "father"):
            r = con.execute(f"SELECT t.*,{ENTITIES['parents']['label'].format(t='t.')} _label FROM parents t WHERE id=? AND deleted_at IS NULL", (row.get(k + "_id"),)).fetchone()
            out[k] = core.present(con, "parents", [r], user)[0] if r else None
    return out


core.EXTEND["leads"] = lead_card


# ---------- робочий час, файли, співробітники ----------
def time_add(con, user, data):
    a, b = (core.clean(con, dict(type="datetime", label=l), data.get(k)) for k, l in (("start", "Початок"), ("end", "Кінець")))
    if not a or not b or b <= a:
        raise Err("Кінець має бути пізніше за початок")
    if b > now()[:16] or (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() > 86400:
        raise Err("Запис не може бути в майбутньому або довшим за добу")
    t = data.get("task_id") or None
    if t:
        core.raw(con, user, "tasks", int(t))
    con.execute("INSERT INTO time_entries(user_id,task_id,start,end,note,tag) VALUES(?,?,?,?,?,?)", (user["id"], t, a + ":00", b + ":00", str(data.get("note") or "")[:500], str(data.get("tag") or "")[:60] or None))


def time_delete(con, user, i):
    if not con.execute("DELETE FROM time_entries WHERE id=? AND user_id=? AND end IS NOT NULL", (i, user["id"])).rowcount:
        raise Err("Запис не знайдено", 404)
    core.audit(con, user, "видалено запис часу")


def disk(con, user, db):
    core.need_admin(user)
    rows = con.execute("SELECT entity,count(*) n,sum(size) s FROM files WHERE deleted_at IS NULL GROUP BY entity ORDER BY 3 DESC").fetchall()
    return dict(db=sum(p.stat().st_size for p in db.parent.glob(db.name + "*")), rows=[dict(r) for r in rows])


def staff(con, user):
    return [dict(r) for r in con.execute("""SELECT u.id,u.name,u.phone,u.email,u.ext,u.post,u.birth,u.messengers,r.name role,u.seen_at,
        (SELECT group_concat(title,', ') FROM departments d WHERE d.deleted_at IS NULL AND (d.head_id=u.id OR EXISTS(SELECT 1 FROM json_each(d.members) WHERE value=u.id))) dep
        FROM users u JOIN roles r ON r.id=u.role_id WHERE u.active=1 ORDER BY u.name COLLATE uk""")]


# ---------- ключі API (лише читання) ----------
def token_new(con, user, data):
    core.need_admin(user)
    t, u = str(data.get("title") or "").strip()[:100], con.execute("SELECT id FROM users WHERE id=? AND active=1", (data.get("user_id"),)).fetchone()
    if not t or not u:
        raise Err("Вкажіть назву і користувача")
    k = "crm_" + secrets.token_urlsafe(32)
    con.execute("INSERT INTO api_tokens(title,token,user_id,created_at) VALUES(?,?,?,?)", (t, hashlib.sha256(k.encode()).hexdigest(), u["id"], now()))
    core.audit(con, user, "новий ключ API", None, None, {"назва": t})
    return dict(token=k)


def token_user(con, k):
    r = con.execute("SELECT id,user_id FROM api_tokens WHERE token=?", (hashlib.sha256(k.encode()).hexdigest(),)).fetchone()
    if not r:
        raise Err("Неправильний ключ API", 401)
    con.execute("UPDATE api_tokens SET used_at=? WHERE id=?", (now(), r["id"]))
    return core.load_user(con, r["user_id"])


# ---------- форма для лідів ----------
HITS = {}


def form_get(con, key):
    r = con.execute("SELECT * FROM forms WHERE key=? AND active=1 AND deleted_at IS NULL", (key,)).fetchone()
    if not r:
        raise Err("Форму вимкнено або не знайдено", 404)
    return r


def form_post(con, key, ip, data):
    f = form_get(con, key)
    recent = [t for t in HITS.get(ip, []) if t > time.time() - 3600]
    if len(recent) >= 20:
        raise Err("Забагато заявок. Спробуйте пізніше", 429)
    if not data.get("agree"):
        raise Err("Потрібна згода на обробку даних")
    d = {k: str(data.get(k) or "")[:200] for k in ("last_name", "first_name", "phone", "email", "child_first", "child_age", "extra_info")}
    d.update({k: f[k] for k in ("type_id", "source_id", "location_id", "manager_id")}, tags=json.loads(f["tags"] or "[]"))
    i = core.save(con, SYSTEM, "leads", {k: v for k, v in d.items() if v})
    con.execute("UPDATE leads SET form_id=? WHERE id=?", (f["id"], i))
    if len(HITS) > 5000:
        HITS.clear()
    HITS[ip] = recent + [time.time()]
    core.log(con, SYSTEM, "leads", i, "status", f"Заявка з форми «{f['title']}»")
    notify(con, f["manager_id"], f"Нова заявка з форми: {d['first_name']}", f"leads/{i}")
    return dict(thanks=f["thanks"] or "Дякуємо! Ми зв'яжемося з вами.")


# ---------- кабінет клієнта ----------
def client_access(con, user, pid, data):
    core.need_admin(user)
    core.raw(con, user, "parents", pid)
    login = str(data.get("login") or "").strip().lower()
    if not core.re.fullmatch(r"[a-z0-9._@+-]{3,60}", login):
        raise Err("Логін: від 3 символів, латинські літери, цифри, . _ @ + -")
    if con.execute("SELECT 1 FROM clients WHERE login=? AND parent_id<>?", (login, pid)).fetchone():
        raise Err("Такий логін уже є")
    old = con.execute("SELECT * FROM clients WHERE parent_id=?", (pid,)).fetchone()
    pw = core.hash_pass(core.check_new_pass(data.get("password"))) if data.get("password") or not old else old["pass"]
    con.execute("INSERT INTO clients(parent_id,login,pass,active) VALUES(?,?,?,?) ON CONFLICT(parent_id) DO UPDATE SET login=excluded.login,pass=excluded.pass,active=excluded.active",
                (pid, login, pw, int(bool(data.get("active", 1)))))
    con.execute("DELETE FROM client_sessions WHERE client_id=(SELECT id FROM clients WHERE parent_id=?)", (pid,))
    core.audit(con, user, "доступ клієнта", "parents", pid, {"логін": login, "увімкнено": bool(data.get("active", 1))})


def client_view(con, pid):
    """Лише те, що стосується самого платника: його договори й рахунки та його діти."""
    q = lambda s, *a: [dict(r) for r in con.execute(s, a)]
    ch = {k: v for k, v in next(f for f in ENTITIES["invoices"]["computed"] if f["key"] == "status")["choices"].items()}
    kids = q(f"SELECT s.id,{ENTITIES['students']['label'].format(t='s.')} name,(SELECT value FROM lists WHERE id=location_id) location,(SELECT value FROM lists WHERE id=class_id) class FROM students s WHERE deleted_at IS NULL AND ? IN (mother_id,father_id,guardian_id)", pid)
    cons = q("""SELECT c.id,number,date,total/100.0 total,paid/100.0 paid,s.value status FROM v_contracts c JOIN lists s ON s.id=c.status_id WHERE c.deleted_at IS NULL AND coalesce(c.hide_client,0)=0 AND payer_id=? AND coalesce(s.code,'')<>'draft' ORDER BY date DESC""", pid)
    for c in cons:
        c["schedule"] = [dict(due=r["due"], amount=r["amount"], status=ch.get(r["status"], "Заплановано")) for r in core.schedule(con, c.pop("id"))]
    ids = [k["id"] for k in kids]
    inv = q(f"""SELECT number,date,due,amount/100.0 amount,paid/100.0 paid,status,purpose FROM v_invoices i WHERE deleted_at IS NULL AND state='issued'
        AND ((contract_id IS NOT NULL AND (SELECT payer_id FROM contracts WHERE id=i.contract_id)=?) OR (contract_id IS NULL AND student_id IN ({','.join('?' * len(ids)) or 'NULL'}))) ORDER BY date DESC""", pid, *ids)
    for r in inv:
        r["code"], r["status"] = r["status"], ch[r["status"]]
    hide = settings(con).get("client", {}).get("hidden", [])
    out = dict(hidden=hide, name=con.execute(f"SELECT {ENTITIES['parents']['label'].format(t='')} FROM parents WHERE id=?", (pid,)).fetchone()[0], kids=kids, contracts=cons, invoices=inv,
                news=q("SELECT title,date,text FROM announcements WHERE deleted_at IS NULL AND for_clients=1 AND date<=? AND (coalesce(client_groups,'[]')='[]' OR EXISTS(SELECT 1 FROM json_each(client_groups) j JOIN students s ON s.status_id=j.value WHERE s.deleted_at IS NULL AND ? IN (s.mother_id,s.father_id,s.guardian_id))) ORDER BY date DESC LIMIT 20", today(), pid),
                articles=q("SELECT title,text FROM articles WHERE deleted_at IS NULL AND for_clients=1 AND coalesce(off,0)=0 ORDER BY id DESC LIMIT 50"),
                applications=q("SELECT number,title,date,text,approved FROM applications WHERE deleted_at IS NULL AND parent_id=? ORDER BY id DESC LIMIT 50", pid))
    mine = f"student_id IN ({','.join('?' * len(ids)) or 'NULL'})"
    out["tasks"] = q(f"SELECT title,due,(SELECT value FROM lists WHERE id=status_id) status FROM tasks WHERE deleted_at IS NULL AND client_see=1 AND {mine} ORDER BY due LIMIT 100", *ids)
    out["projects"] = []
    for r in con.execute(f"SELECT * FROM projects WHERE deleted_at IS NULL AND client_see=1 AND {mine} ORDER BY id DESC LIMIT 50", ids).fetchall():
        out["projects"].append(dict(title=r["title"], due=r["due"], status=core.lval(con, r["status_id"]), progress=extra.project_progress(con, dict(r))["progress"],
                                    hours=(con.execute("SELECT round(sum(julianday(e.end)-julianday(e.start))*24,1) FROM time_entries e JOIN tasks t ON t.id=e.task_id WHERE t.project_id=?", (r["id"],)).fetchone()[0] or 0) if r["client_time"] else None,
                                    tasks=q("SELECT title,(SELECT value FROM lists WHERE id=status_id) status FROM tasks WHERE deleted_at IS NULL AND project_id=? ORDER BY id LIMIT 100", r["id"]) if r["client_tasks"] else []))
    return out | {k: [] for k in ("contracts", "invoices", "news", "articles", "applications", "tasks", "projects") if k in hide}


def client_apply(con, pid, data):
    kids = [r[0] for r in con.execute("SELECT id FROM students WHERE deleted_at IS NULL AND ? IN (mother_id,father_id,guardian_id)", (pid,))]
    if data.get("student_id") not in kids:
        raise Err("Виберіть дитину")
    if con.execute("SELECT count(*) FROM applications WHERE parent_id=? AND created_at>=?", (pid, today())).fetchone()[0] >= 20:
        raise Err("Забагато заяв за день", 429)
    if not str(data.get("text") or "").strip():
        raise Err("Напишіть текст заяви")
    i = core.save(con, SYSTEM, "applications", dict(title=str(data.get("title") or "")[:200], text=str(data["text"])[:5000], date=today(), student_id=data["student_id"], parent_id=pid))
    notify(con, con.execute("SELECT manager_id FROM students WHERE id=?", (data["student_id"],)).fetchone()[0], "Нова заява з кабінету клієнта", f"applications/{i}")


# ---------- решта звітів ----------
def T(title, heads, rows, note=None):
    return dict(title=title, heads=heads, rows=[list(r) for r in rows], **({"note": note} if note else {}))


def B(title, rows, money=False):
    return dict(title=title, kind="bars", money=money, rows=[[r[0] or "Не вказано", r[1] or 0] for r in rows])


L = lambda col: f"(SELECT value FROM lists WHERE id={col})"
U = lambda col: f"(SELECT name FROM users WHERE id={col})"
CT = f"FROM v_contracts t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code IN {LIVE} AND t.date BETWEEN ? AND ?"
PAY = "FROM v_payments t WHERE t.deleted_at IS NULL AND t.date BETWEEN ? AND ?"
MON = "substr(t.date,6,2)||'.'||substr(t.date,1,4)"
pc = lambda a, b: f"{round(100 * a / b)}%" if b else ""


def r_weekly(c):
    st = c.q("SELECT id,value FROM lists WHERE list='lead_status' AND grp='main' AND active=1 ORDER BY position")
    w = "date(t.created_at,'-6 days','weekday 1')"
    by = {}
    for r in c.q(f"SELECT {w} w,g.status_id s,count(DISTINCT t.id) n FROM leads t JOIN lead_stages g ON g.lead_id=t.id WHERE {c.lw} GROUP BY 1,2", *c.la):
        by.setdefault(r["w"], {})[r["s"]] = r["n"]
    return [T("Воронка по тижнях", ["Тиждень від"] + [s["value"] for s in st], [[f"{k[8:]}.{k[5:7]}.{k[:4]}"] + [v.get(s["id"], 0) for s in st] for k, v in sorted(by.items())], "Скільки лідів, створених за тиждень, побували на кожному етапі.")]


def r_lost(c):
    q = lambda n: c.q(f"SELECT {n},count(*) FROM leads t JOIN lists s ON s.id=t.status_id WHERE {c.lw} AND s.code='refused' GROUP BY 1 ORDER BY 2 DESC", *c.la)
    return [B("Причини відмов", q(L("t.reason_id"))), B("Відмови за відповідальними", q(U("t.manager_id"))), B("Відмови за джерелами", q(L("t.source_id")))]


def r_utm(c):
    return [T(f"За {k}", [k, "Лідів", "Стали учнями"], c.q(f"SELECT coalesce(t.{k},'Не вказано'),count(*),sum(t.student_id IS NOT NULL) FROM leads t WHERE {c.lw} GROUP BY 1 ORDER BY 2 DESC LIMIT 100", *c.la)) for k in ("utm_source", "utm_campaign")]


def r_heard(c):
    return [B(t, c.q(f"SELECT {L('j.value')},count(*) FROM leads t,json_each(t.{k}) j WHERE {c.lw} GROUP BY 1 ORDER BY 2 DESC", *c.la)) for t, k in (("Звідки дізналися про школу", "heard_ids"), ("Періоди проведення", "period_ids"), ("Теги лідів", "tags"))]


def r_dyn(c):
    return [T("Динаміка виставлених рахунків", ["Місяць", "Рахунків", "Сума, грн", "Середній рахунок, грн", "Оплачено, %"], [[r[0], r[1], r[2] / 100, round(r[2] / r[1] / 100, 2), pc(r[3], r[2])] for r in c.q(
        f"SELECT {MON},count(*),sum(amount),sum(paid) FROM v_invoices t WHERE deleted_at IS NULL AND state='issued' AND date BETWEEN ? AND ? GROUP BY substr(date,1,7) ORDER BY substr(date,1,7)", c.a, c.b)])]


def r_clients(c):
    return [T("Оплати за клієнтами", ["Учень", "Платежів", "Оплачено, грн", "Останній платіж"], [[r[0], r[1], r[2] / 100, f"{r[3][8:]}.{r[3][5:7]}.{r[3][:4]}"] for r in c.q(
        f"SELECT (SELECT {ENTITIES['students']['label'].format(t='z.')} FROM students z WHERE z.id=t.student_id),count(*),sum(amount),max(date) {PAY} GROUP BY t.student_id ORDER BY 3 DESC LIMIT 500", c.a, c.b)])]


def r_rfm(c):
    rows = c.q(f"SELECT t.student_id i,(SELECT {ENTITIES['students']['label'].format(t='z.')} FROM students z WHERE z.id=t.student_id) n,julianday(?)-julianday(max(date)) r,count(*) f,sum(amount) m {PAY} GROUP BY 1", c.b, c.a, c.b)

    def score(key, rev=False):
        o = sorted(rows, key=lambda x: x[key], reverse=rev)
        vals = [x[key] for x in o]
        return {x["i"]: min(3, 1 + 3 * vals.index(x[key]) // len(vals)) for x in o}
    if not rows:
        return [T("RFM", ["Учень"], [])]
    R, F_, M_ = score("r", True), score("f"), score("m")
    seg = lambda r, f, m: "Найкращі" if r + f + m >= 8 else "Під загрозою" if r == 1 and f + m >= 5 else "Неактивні" if r == 1 else "Звичайні"
    out = sorted(([x["n"], int(x["r"]), x["f"], x["m"] / 100, f"{R[x['i']]}{F_[x['i']]}{M_[x['i']]}", seg(R[x["i"]], F_[x["i"]], M_[x["i"]])] for x in rows), key=lambda x: (-sum(map(int, x[4])), x[0]))
    cnt = {}
    for x in out:
        cnt[x[5]] = cnt.get(x[5], 0) + 1
    return [B("Групи клієнтів", sorted(cnt.items(), key=lambda x: -x[1])), T("RFM: давність, частота, сума", ["Учень", "Днів від платежу", "Платежів", "Сума, грн", "Оцінка", "Група"], out, "Кожен показник має оцінку від 1 до 3; 333 означає недавні, часті й великі оплати.")]


def r_crr(c):
    ys = c.q("SELECT id,value FROM lists WHERE list='academic_year' ORDER BY value")
    who = {y["id"]: {r[0] for r in c.q(f"SELECT DISTINCT t.student_id FROM contracts t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code IN {LIVE} AND t.year_id=?", y["id"])} for y in ys}
    rows = [[y["value"], len(who[y["id"]]), len(who[p["id"]] & who[y["id"]]), len(who[y["id"]] - who[p["id"]]), pc(len(who[p["id"]] & who[y["id"]]), len(who[p["id"]]))] for p, y in zip(ys, ys[1:])]
    return [T("Утримання учнів (CRR)", ["Академічний рік", "Учнів із договором", "Продовжили навчання", "Нові", "Утримання"], rows, "Порівняння з попереднім академічним роком. Вибраний період не враховується.")]


def r_roas(c):
    inc = extra.rep_romi(c)[0]["rows"]
    cost, rev, won = sum(r[3] for r in inc), sum(r[6] for r in inc), sum(r[2] for r in inc)
    n, s = c.con.execute("SELECT count(DISTINCT student_id),sum(amount) FROM v_payments WHERE deleted_at IS NULL").fetchone()
    ltv, cac = (s or 0) / n / 100 if n else 0, cost / won if won and cost else 0
    allx = c.one("SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND date BETWEEN ? AND ?", c.a, c.b) / 100
    alli = c.one(f"SELECT sum(amount) {PAY}", c.a, c.b) / 100
    return [T("Показники рентабельності", ["Показник", "Значення"], [["Витрати на рекламу, грн", cost], ["Оплати учнів із реклами та інших джерел, грн", rev], ["ROAS (оплати / реклама)", pc(rev, cost)], ["CAC, грн", round(cac, 2)], ["LTV, грн", round(ltv, 2)],
              ["LTV / CAC", str(round(ltv / cac, 1)).replace(".", ",") if cac else ""], ["ROI ((надходження − витрати) / витрати)", pc(alli - allx, allx)]])]


def r_methods(c):
    return [T("Оплати за місяцями і способами", ["Місяць", "Спосіб", "Платежів", "Сума, грн"], [[r[0], r[1], r[2], r[3] / 100] for r in c.q(f"SELECT {MON},{L('method_id')},count(*),sum(amount) {PAY} GROUP BY substr(date,1,7),method_id ORDER BY substr(date,1,7)", c.a, c.b)])]


def r_contract_sum(c):
    f = lambda t, n: T(t, ["Назва", "Договорів", "Сума, грн", "Сплачено, грн"], [[r[0] or "Не вказано", r[1], r[2] / 100, r[3] / 100] for r in c.q(f"SELECT {n},count(*),sum(t.total),sum(t.paid) {CT} GROUP BY 1 ORDER BY 3 DESC", c.a, c.b)])
    return [f("За менеджерами", U("t.manager_id")), f("За юрособами", L("t.company_id")), f("За класами", L("t.class_id")), f("За пакетами", L("t.package_id")), f("За типом оплати", L("t.payment_type_id"))]


def r_cstatus(c):
    return [B("Договори за статусами", c.q(f"SELECT {L('status_id')},count(*) FROM contracts WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 2 DESC", c.a, c.b)),
            T("Не повернули оригінал", ["Договір", "Дата"], [[r[0], f"{r[1][8:]}.{r[1][5:7]}.{r[1][:4]}"] for r in c.q(f"SELECT t.number,t.date {CT} AND coalesce(t.original_received,0)=0 ORDER BY t.date LIMIT 300", c.a, c.b)])]


def r_discounts(c):
    return [T("Надані знижки", ["Вид знижки", "Договорів", "Знижка на суму, грн"], [[r[0] or "Не вказано", r[1], r[2] / 100] for r in c.q(f"SELECT {L('t.discount_reason_id')},count(*),sum(t.price-t.total) {CT} AND t.price>t.total GROUP BY 1 ORDER BY 3 DESC", c.a, c.b)])]


def r_plan(c):
    rows = c.q("""SELECT substr(s.due,1,7) m,count(*) n,sum(s.amount) a,sum(CASE WHEN s.invoice_id IS NULL THEN s.amount ELSE 0 END) f FROM installments s JOIN contracts t ON t.id=s.contract_id JOIN lists k ON k.id=t.status_id
        WHERE t.deleted_at IS NULL AND coalesce(k.code,'') NOT IN ('draft','cancelled') AND s.due>=? GROUP BY 1 ORDER BY 1""", today()[:8] + "01")
    return [T("Очікувані платежі за графіками", ["Місяць", "Платежів", "Сума, грн", "Рахунок ще не виставлено, грн"], [[f"{r[0][5:]}.{r[0][:4]}", r[1], r[2] / 100, r[3] / 100] for r in rows], "Від поточного місяця, вибраний період не враховується.")]


def r_tax(c):
    x = lambda t, col, name, cond="": c.q(f"SELECT x.title,'{name}',sum(t.{col}),sum(1.0*t.{col}*x.rate/(100+x.rate)) FROM {t} t JOIN taxes x ON x.id=t.tax_id WHERE t.deleted_at IS NULL {cond} AND t.date BETWEEN ? AND ? GROUP BY x.id", c.a, c.b)
    return [T("Податки у складі сум", ["Податок", "Звідки", "Сума, грн", "Податок, грн"], [[r[0], r[1], r[2] / 100, round(r[3] / 100, 2)] for r in x("invoices", "amount", "Виставлені рахунки", "AND state='issued'") + x("expenses", "amount", "Витрати")])]


def r_pricecat(c):
    cat = {r[0]: r[1] for r in c.q(f"SELECT title,{L('cat_id')} FROM prices")}
    by = {}
    for n, (q, s) in extra.item_sums(c):
        g = by.setdefault(cat.get(n) or "Не з прайсу", [0, 0])
        g[0] += q
        g[1] += s
    return [T("За категоріями прайсу", ["Категорія", "Кількість", "Сума, грн"], [[k, round(v[0], 3), v[1] / 100] for k, v in sorted(by.items(), key=lambda x: -x[1][1])])]


def r_students(c):
    f = lambda t, n: B(t, c.q(f"SELECT {n},count(*) FROM students t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code='active' GROUP BY 1 ORDER BY 2 DESC"))
    return [f("Учні за школами", L("t.location_id")), f("Учні за класами", L("t.class_id")), f("Учні за статтю", L("t.sex_id")),
            B("Extra Activities", c.q(f"SELECT {L('j.value')},count(*) FROM students t,json_each(t.extra_ids) j WHERE t.deleted_at IS NULL GROUP BY 1 ORDER BY 2 DESC"))]


def r_aikom(c):
    return [T("AIKOM: рух учнів", ["Місяць", "Зараховано", "Відраховано"], c.q("""SELECT substr(m,6,2)||'.'||substr(m,1,4),sum(i),sum(o) FROM (SELECT substr(aikom_in,1,7) m,1 i,0 o FROM students WHERE deleted_at IS NULL AND aikom_in BETWEEN ? AND ?
        UNION ALL SELECT substr(aikom_out,1,7),0,1 FROM students WHERE deleted_at IS NULL AND aikom_out BETWEEN ? AND ?) GROUP BY m ORDER BY m""", c.a, c.b, c.a, c.b)),
        B("Не внесено в AIKOM, за школами", c.q(f"SELECT {L('t.location_id')},count(*) FROM students t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code='active' AND aikom_in IS NULL GROUP BY 1 ORDER BY 2 DESC"))]


def r_stock(c):
    rows = c.q("SELECT id,title,sku,coalesce(cost,0) cost,min_qty FROM products WHERE deleted_at IS NULL ORDER BY title COLLATE uk")
    out = [[r["title"], r["sku"] or "", n := stock(c.con, r["id"]), n * r["cost"] / 100, "Замовити" if r["min_qty"] is not None and n <= r["min_qty"] else ""] for r in rows]
    return [T("Залишки на сьогодні", ["Товар", "Артикул", "Залишок", "Собівартість залишку, грн", "Поповнення"], out),
            T("За складами", ["Склад", "Товар", "Залишок"], c.q(f"SELECT {L('store_id')},(SELECT title FROM products WHERE id=product_id),sum({SIGN}) n FROM moves WHERE deleted_at IS NULL GROUP BY store_id,product_id HAVING n<>0 ORDER BY 1,2"))]


def r_trade(c):
    rows = c.q("""SELECT p.title,sum(CASE kind WHEN 'in' THEN qty END),sum(CASE kind WHEN 'sale' THEN qty WHEN 'back' THEN -qty END),sum(CASE kind WHEN 'off' THEN qty END),
        sum(CASE kind WHEN 'sale' THEN qty*coalesce(m.price,0) WHEN 'back' THEN -qty*coalesce(m.price,0) END),sum(CASE kind WHEN 'sale' THEN qty*coalesce(p.cost,0) WHEN 'back' THEN -qty*coalesce(p.cost,0) END)
        FROM moves m JOIN products p ON p.id=m.product_id WHERE m.deleted_at IS NULL AND m.date BETWEEN ? AND ? GROUP BY p.id ORDER BY 5 DESC""", c.a, c.b)
    return [T("Продаж товарів", ["Товар", "Надійшло", "Продано", "Списано", "Виручка, грн", "Прибуток, грн"], [[r[0], r[1] or 0, r[2] or 0, r[3] or 0, (r[4] or 0) / 100, ((r[4] or 0) - (r[5] or 0)) / 100] for r in rows], "Прибуток рахується за поточною собівартістю товару.")]


def r_activity(c):
    return [B("Дії за співробітниками", c.q(f"SELECT {U('user_id')},count(*) FROM audit WHERE user_id IS NOT NULL AND date(at) BETWEEN ? AND ? GROUP BY user_id ORDER BY 2 DESC", c.a, c.b)),
            T("За днями", ["Дата", "Співробітник", "Перша дія", "Остання дія", "Дій", "Входів"], [[f"{r[0][8:]}.{r[0][5:7]}.{r[0][:4]}", *list(r)[1:]] for r in c.q(
                f"SELECT date(at),{U('user_id')},substr(min(at),12,5),substr(max(at),12,5),count(*),sum(action='вхід') FROM audit WHERE user_id IS NOT NULL AND date(at) BETWEEN ? AND ? GROUP BY date(at),user_id ORDER BY 1 DESC LIMIT 500", c.a, c.b)])]


def r_hr(c):
    return [B("Співробітники за ролями", c.q("SELECT r.name,count(*) FROM users u JOIN roles r ON r.id=u.role_id WHERE u.active=1 GROUP BY 1 ORDER BY 2 DESC")),
            B("За підрозділами", c.q("SELECT d.title,json_array_length(coalesce(d.members,'[]')) FROM departments d WHERE deleted_at IS NULL ORDER BY 2 DESC")),
            T("Накази за період", ["Наказ", "Працівник", "Підписано"], [[r[0], r[1] or "", "Так" if r[2] else "Ні"] for r in c.q(f"SELECT number||' '||title,{U('employee_id')},signed FROM orders WHERE deleted_at IS NULL AND date BETWEEN ? AND ?", c.a, c.b)])]


def r_kb(c):
    return [T("База знань", ["Стаття", "Автор", "Переглянули", "Вподобали", "Коментарів"], c.q(f"""SELECT title,coalesce({U('created_by')},''),(SELECT count(*) FROM views v WHERE v.entity='articles' AND v.entity_id=t.id),
        (SELECT count(*) FROM likes v WHERE v.entity='articles' AND v.entity_id=t.id),(SELECT count(*) FROM activities v WHERE v.entity='articles' AND v.entity_id=t.id) FROM articles t WHERE deleted_at IS NULL ORDER BY 3 DESC,1"""), "Показники за весь час.")]


def r_chat(c):
    return [B("Повідомлення в чаті", c.q(f"SELECT {U('from_id')},count(*) FROM messages WHERE date(at) BETWEEN ? AND ? GROUP BY from_id ORDER BY 2 DESC", c.a, c.b)),
            B("Коментарі, дзвінки й зустрічі в картках", c.q(f"SELECT {U('user_id')},count(*) FROM activities WHERE kind<>'status' AND date(at) BETWEEN ? AND ? GROUP BY user_id ORDER BY 2 DESC", c.a, c.b))]


def r_results(c):
    return [T("Результати дзвінків за співробітниками", ["Співробітник", "Результат", "Дзвінків"], [[r[0] or "Не вказано", r[1] or "Не вказано", r[2]] for r in c.q(f"SELECT {U('manager_id')},{L('result_id')},count(*) FROM calls WHERE deleted_at IS NULL AND date(at) BETWEEN ? AND ? GROUP BY 1,2 ORDER BY 1,3 DESC", c.a, c.b)])]


def r_ptasks(c):
    return [T("Завдання в проєктах", ["Проект", "Завдання", "Виконавець", "Статус", "План, год", "Факт, год"], [[r[0], r[1], r[2] or "", r[3], r[4] or 0, round(r[5] or 0, 1)] for r in c.q(
        f"""SELECT p.title,t.title,{U('t.assignee_id')},{L('t.status_id')},t.hours_plan,(SELECT sum(julianday(end)-julianday(start))*24 FROM time_entries e WHERE e.task_id=t.id AND e.end IS NOT NULL)
        FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.deleted_at IS NULL AND p.deleted_at IS NULL AND coalesce(p.no_stats,0)=0 ORDER BY p.title COLLATE uk,t.id LIMIT 1000""")], "Усі проєкти, вибраний період не враховується.")]


extra.REPORTS.update({
    "weekly": ("Продажі", "Воронка по тижнях", r_weekly, ["leads"]), "lost": ("Продажі", "Відмови", r_lost, ["leads"]),
    "csum": ("Продажі", "Договори: підсумки", r_contract_sum, ["contracts"]), "cstatus": ("Продажі", "Договори: статуси й оригінали", r_cstatus, ["contracts"]),
    "discounts": ("Продажі", "Знижки", r_discounts, ["contracts"]), "pricecat": ("Продажі", "За категоріями прайсу", r_pricecat, ["contracts", "finance", "prices"]),
    "utm": ("Маркетинг", "UTM-мітки", r_utm, ["leads"]), "heard": ("Маркетинг", "Звідки дізналися, теги", r_heard, ["leads"]),
    "dyn": ("Фінанси", "Динаміка рахунків", r_dyn, ["finance"]), "clients": ("Фінанси", "За клієнтами", r_clients, ["finance", "students"]),
    "methods": ("Фінанси", "Способи оплати", r_methods, ["finance"]), "plan": ("Фінанси", "Очікувані платежі", r_plan, ["contracts", "finance"]), "tax": ("Фінанси", "Податки", r_tax, ["finance", "expenses"]),
    "roas": ("Рентабельність", "ROAS, ROI, LTV / CAC", r_roas, ["leads", "finance", "expenses"]), "crr": ("Рентабельність", "Утримання учнів (CRR)", r_crr, ["contracts"]),
    "rfm": ("Рентабельність", "RFM-аналіз", r_rfm, ["finance", "students"]), "students": ("Учні", "Склад учнів", r_students, ["students"]), "aikom": ("Учні", "AIKOM", r_aikom, ["students"]),
    "stock": ("Склад", "Залишки товарів", r_stock, ["stock"]), "trade": ("Склад", "Продаж товарів", r_trade, ["stock"]),
    "results": ("Комунікації", "Результати дзвінків", r_results, ["calls"]), "chat": ("Комунікації", "Чат і коментарі", r_chat, ["admin"]),
    "activity": ("Кадри", "Моніторинг активності", r_activity, ["admin"]), "hr": ("Кадри", "Персонал", r_hr, ["admin"]), "kb": ("Кадри", "База знань", r_kb, ["company"]),
    "ptasks": ("Проекти", "Завдання в проєктах", r_ptasks, ["projects", "tasks"]),
})
_order = ["Продажі", "Маркетинг", "Фінанси", "Рентабельність", "Учні", "Склад", "Комунікації", "Кадри", "Проекти"]
_sorted = sorted(extra.REPORTS.items(), key=lambda x: _order.index(x[1][0]))
extra.REPORTS.clear()
extra.REPORTS.update(_sorted)
