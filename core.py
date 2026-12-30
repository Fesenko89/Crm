"""База даних і правила СРМ (без HTTP)."""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from schema import DATE_KEY, ENTITIES, JOURNAL, LEVELS, LISTS, OWN_PERMS, PERMS, ROLES, TEMPLATES, WITH_HISTORY


class Err(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


INT_TYPES = {"number", "money", "bool", "list", "ref", "user", "photo"}
JSON_TYPES = {"checklist", "items", "multi", "users", "questions"}
RULES = {}  # розділ -> перевірка перед записом (додаткові правила лежать в extra.py)
AFTER = {}  # розділ -> дія після запису
EXTEND = {}  # розділ -> доповнення картки
PY = {}  # розділ -> обчислювані показники
FILTERS = {}  # розділ -> {фільтр: функція(користувач, значення) -> (умова, параметри)}
PRE = {}  # розділ -> доповнення значень перед перевіркою обов'язкових полів
DEL = {}  # розділ -> перевірка перед видаленням
INIT = []  # що зробити після створення таблиць
CFG = [lambda con: {}]  # читання сторінки «Конфігурація», підставляє plus.py
SECRET = {}  # шифрування паролів сховища
ALPHA = {c: i for i, c in enumerate("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя")}


def _uk_key(s):
    return [(1, ALPHA[c]) if c in ALPHA else (0, ord(c)) for c in (s or "").casefold()]


def _uk_cmp(a, b):
    a, b = _uk_key(a), _uk_key(b)
    return (a > b) - (a < b)


def connect(path):
    con = sqlite3.connect(path, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.create_function("fold", 1, lambda s: str(s).casefold() if s is not None else "", deterministic=True)
    con.create_collation("uk", _uk_cmp)
    con.execute("PRAGMA foreign_keys=ON")
    return con


def today():
    return date.today().isoformat()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init(con):
    con.execute("PRAGMA journal_mode=WAL")
    ddl = ["""CREATE TABLE IF NOT EXISTS roles(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
              is_admin INTEGER NOT NULL DEFAULT 0, perms TEXT NOT NULL)""",
           """CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
              role_id INTEGER NOT NULL REFERENCES roles(id), pass TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)""",
           """CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
              expires TEXT NOT NULL)""",
           """CREATE TABLE IF NOT EXISTS lists(id INTEGER PRIMARY KEY, list TEXT NOT NULL, value TEXT NOT NULL,
              code TEXT, grp TEXT, position INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1)""",
           """CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT NOT NULL, user_id INTEGER, action TEXT NOT NULL,
              entity TEXT, entity_id INTEGER, details TEXT)"""]
    for name, e in ENTITIES.items():
        cols = []
        for f in e["fields"]:
            c = f'{f["key"]} {"INTEGER" if f["type"] in INT_TYPES else "TEXT"}'
            ref = {"list": "lists", "user": "users"}.get(f["type"]) or f.get("ref")
            cols.append(c + (f" REFERENCES {ref}(id)" if ref else ""))
        if name == "invoices":
            cols.append("state TEXT NOT NULL DEFAULT 'draft'")
        ddl.append(f"CREATE TABLE IF NOT EXISTS {name}(id INTEGER PRIMARY KEY, {', '.join(cols)}, "
                   "created_at TEXT NOT NULL, created_by INTEGER REFERENCES users(id), deleted_at TEXT)")
    ddl += ["""CREATE TABLE IF NOT EXISTS installments(id INTEGER PRIMARY KEY, contract_id INTEGER NOT NULL REFERENCES contracts(id),
               due TEXT NOT NULL, amount INTEGER NOT NULL, invoice_id INTEGER REFERENCES invoices(id))""",
            """CREATE TABLE IF NOT EXISTS activities(id INTEGER PRIMARY KEY, entity TEXT NOT NULL, entity_id INTEGER NOT NULL,
               kind TEXT NOT NULL, text TEXT, call_result_id INTEGER REFERENCES lists(id), user_id INTEGER, at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS lead_stages(id INTEGER PRIMARY KEY, lead_id INTEGER NOT NULL REFERENCES leads(id),
               status_id INTEGER NOT NULL REFERENCES lists(id), at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, entity TEXT, entity_id INTEGER, name TEXT NOT NULL, size INTEGER NOT NULL,
               stored TEXT NOT NULL, created_at TEXT NOT NULL, created_by INTEGER, deleted_at TEXT)""",
            """CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, from_id INTEGER NOT NULL, to_id INTEGER NOT NULL DEFAULT 0,
               text TEXT NOT NULL, at TEXT NOT NULL)""",
            "CREATE TABLE IF NOT EXISTS chat_reads(user_id INTEGER, peer INTEGER, last_id INTEGER, PRIMARY KEY(user_id,peer))",
            """CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, text TEXT NOT NULL, link TEXT,
               at TEXT NOT NULL, read_at TEXT)""",
            """CREATE TABLE IF NOT EXISTS time_entries(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, task_id INTEGER REFERENCES tasks(id),
               start TEXT NOT NULL, end TEXT, note TEXT)""",
            "CREATE TABLE IF NOT EXISTS votes(survey_id INTEGER, user_id INTEGER, option INTEGER NOT NULL, at TEXT NOT NULL, PRIMARY KEY(survey_id,user_id))"]
    for s in ddl:
        con.execute(s)
    # нові поля зі schema.py додаються до наявної бази
    for name, e in ENTITIES.items():
        have = {r["name"] for r in con.execute(f"PRAGMA table_info({name})")}
        for f in e["fields"]:
            if f["key"] not in have:
                con.execute(f'ALTER TABLE {name} ADD COLUMN {f["key"]} {"INTEGER" if f["type"] in INT_TYPES else "TEXT"}')
    for v in ("v_contracts", "v_payments", "v_invoices"):
        con.execute(f"DROP VIEW IF EXISTS {v}")
    con.execute("""CREATE VIEW v_invoices AS SELECT x.*, CASE
        WHEN state='draft' THEN 'draft' WHEN state='cancelled' THEN 'cancelled' WHEN paid>=amount THEN 'paid'
        WHEN due<date('now','localtime') THEN 'overdue' WHEN paid>0 THEN 'partial' ELSE 'unpaid' END AS status
        FROM (SELECT i.*, (SELECT coalesce(sum(p.amount),0) FROM payments p WHERE p.invoice_id=i.id AND p.deleted_at IS NULL) AS paid
              FROM invoices i) x""")
    con.execute("""CREATE VIEW v_contracts AS SELECT c.*, (SELECT coalesce(sum(p.amount),0) FROM payments p
        JOIN invoices i ON i.id=p.invoice_id WHERE i.contract_id=c.id AND i.deleted_at IS NULL AND p.deleted_at IS NULL) AS paid
        FROM contracts c""")
    con.execute("""CREATE VIEW v_payments AS SELECT p.*, i.student_id, i.contract_id FROM payments p
        JOIN invoices i ON i.id=p.invoice_id""")
    for ix in ("activities(entity,entity_id)", "lead_stages(lead_id)", "payments(invoice_id)", "invoices(contract_id)",
               "installments(contract_id)", "lists(list)", "notifications(user_id,read_at)", "files(entity,entity_id)",
               "calls(at)", "messages(to_id,from_id)"):
        con.execute(f"CREATE INDEX IF NOT EXISTS ix_{re.sub(r'[^a-z_]', '_', ix)} ON {ix}")
    if not con.execute("SELECT 1 FROM roles").fetchone():
        for n, a, p in ROLES:
            con.execute("INSERT INTO roles(name,is_admin,perms) VALUES(?,?,?)", (n, a, json.dumps(p)))
    defaults = {n: p for n, _, p in ROLES}
    for x in con.execute("SELECT * FROM roles").fetchall():
        have = json.loads(x["perms"])
        if set(have) != set(PERMS):  # нові права для ролей, створених у попередній версії
            full = {k: have.get(k, "write" if x["is_admin"] else defaults.get(x["name"], {}).get(k, "none")) for k in PERMS}
            con.execute("UPDATE roles SET perms=? WHERE id=?", (json.dumps(full), x["id"]))
    if not con.execute("SELECT 1 FROM templates").fetchone():
        con.executemany("INSERT INTO templates(title,kind,body,created_at) VALUES(?,?,?,?)", [(*t, now()) for t in TEMPLATES])
    for key, (_, vals) in LISTS.items():
        if con.execute("SELECT 1 FROM lists WHERE list=?", (key,)).fetchone():
            continue
        for i, v in enumerate(vals):
            v = (v,) if isinstance(v, str) else v
            v = v + (None,) * (3 - len(v))
            con.execute("INSERT INTO lists(list,value,code,grp,position) VALUES(?,?,?,?,?)", (key, *v, i))
    for fn in INIT:
        fn(con)


class tx:
    def __init__(self, con):
        self.con = con

    def __enter__(self):
        self.con.execute("BEGIN IMMEDIATE")

    def __exit__(self, t, *_):
        self.con.execute("ROLLBACK" if t else "COMMIT")


# ---------- користувачі ----------
def hash_pass(p, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.scrypt(p.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex()


def check_pass(p, stored):
    return hmac.compare_digest(hash_pass(p, stored.split("$")[0]), stored)


def check_new_pass(p):
    if not isinstance(p, str) or len(p) < 10:
        raise Err("Пароль має містити щонайменше 10 символів")
    return p


def load_user(con, uid):
    r = con.execute("""SELECT u.id,u.login,u.name,u.active,u.role_id,r.name role,r.is_admin,r.perms FROM users u
                       JOIN roles r ON r.id=u.role_id WHERE u.id=?""", (uid,)).fetchone()
    if not r or not r["active"]:
        return None
    u = dict(r)
    u["perms"] = dict.fromkeys(PERMS, "write") if r["is_admin"] else {**dict.fromkeys(PERMS, "none"), **json.loads(r["perms"])}
    u["perms"]["personal"] = "own"  # особисті записи кожен бачить лише свої, навіть адміністратор
    u["perms"]["settings"] = "write" if r["is_admin"] else "none"
    # колеги з груп доступу: за рівня «Лише свої» видно й їхні записи
    u["mates"] = [x[0] for x in con.execute("""SELECT DISTINCT m.value FROM groups g, json_each(g.members) m WHERE g.deleted_at IS NULL
        AND EXISTS(SELECT 1 FROM json_each(g.members) WHERE value=?)""", (uid,)) if x[0] != uid]
    return u


def need(user, perm, write=False):
    lvl = user["perms"].get(perm, "none")
    if lvl == "none" or (write and lvl == "read"):
        raise Err("Недостатньо прав", 403)
    return lvl


def need_admin(user):
    if not user["is_admin"]:
        raise Err("Доступно лише адміністратору", 403)


def scope(user, entity, t="t."):
    """SQL-умова видимості записів для користувача."""
    e = ENTITIES[entity]
    if need(user, e["perm"]) == "own":
        kinds = {f["key"]: f["type"] for f in e["fields"]}
        ids = [user["id"]] + (user.get("mates", []) if e["perm"] in OWN_PERMS else [])
        qs = ",".join("?" * len(ids))
        return "(" + " OR ".join([f"EXISTS(SELECT 1 FROM json_each({t}{k}) WHERE value IN ({qs}))" if kinds.get(k) == "users" else f"{t}{k} IN ({qs})"
                                  for k in e["own"]] + ([f"{t}public=1"] if entity in ("leads", "events", "tasks") else [])) + ")", ids * len(e["own"])
    if entity == "announcements" and not user["is_admin"]:
        return f"({t}who IS NULL OR {t}created_by=? OR EXISTS(SELECT 1 FROM json_each({t}who) WHERE value=?))", [user["id"], user["id"]]
    return "1=1", []


def audit(con, user, action, entity=None, eid=None, details=None):
    con.execute("INSERT INTO audit(at,user_id,action,entity,entity_id,details) VALUES(?,?,?,?,?,?)",
                (now(), user and user["id"], action, entity, eid,
                 json.dumps(details, ensure_ascii=False) if details else None))


# ---------- довідники ----------
def lid(con, lst, code):
    r = con.execute("SELECT id FROM lists WHERE list=? AND code=?", (lst, code)).fetchone()
    return r and r["id"]


def lcode(con, i):
    r = con.execute("SELECT code FROM lists WHERE id=?", (i,)).fetchone() if i else None
    return r and r["code"]


def lval(con, i):
    r = con.execute("SELECT value FROM lists WHERE id=?", (i,)).fetchone() if i else None
    return r["value"] if r else "не вказано"


# ---------- перевірка значень ----------
def kop(v):
    try:
        d = Decimal(str(v).replace("\u00a0", "").replace(" ", "").replace(",", "."))
        if not d.is_finite() or abs(d) > 10 ** 10:
            raise InvalidOperation
    except InvalidOperation:
        raise Err("Неправильна сума") from None
    return int((d * 100).quantize(Decimal(1), ROUND_HALF_UP))


def parse_date(v, label="Дата"):
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", v):
            raise ValueError
        date.fromisoformat(v)
        return v
    except (ValueError, TypeError):
        raise Err(f"{label}: неправильна дата") from None


def items_total(items):
    return sum(int((Decimal(str(i["q"])) * i["p"] * (100 - i["d"]) / 100).quantize(Decimal(1), ROUND_HALF_UP)) for i in items)


def clean_items(label, v):
    if not isinstance(v, list) or len(v) > 100:
        raise Err(f"{label}: неправильний формат")
    out = []
    for i in v:
        if not isinstance(i, dict) or not str(i.get("n") or "").strip():
            continue
        try:
            q, d = Decimal(str(i.get("q", 1)).replace(",", ".")), int(i.get("d") or 0)
        except (InvalidOperation, ValueError, TypeError):
            raise Err(f"{label}: неправильна кількість або знижка") from None
        p = kop(i.get("p") or 0)
        if not q.is_finite() or not 0 < q <= 100000 or not 0 <= d <= 100 or p < 0:
            raise Err(f"{label}: перевірте кількість, ціну і знижку")
        out.append(dict(n=str(i["n"]).strip()[:300], q=float(round(q, 3)), p=p, d=d))
    return out


def clean(con, f, v, user=None):
    t, label = f["type"], f["label"]
    if t == "bool":
        return int(bool(v))
    if isinstance(v, str):
        v = v.strip()
    if v is None or v == "" or v == []:
        return None
    if t == "date":
        return parse_date(v, label)
    if t == "datetime":
        v = str(v).replace("T", " ")[:16]
        try:
            return datetime.strptime(v, "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M")
        except ValueError:
            raise Err(f"{label}: неправильний час") from None
    if t == "choice":
        if v not in f["choices"]:
            raise Err(f"{label}: такого значення немає")
        return v
    if t == "items":
        v = clean_items(label, v)
        return json.dumps(v, ensure_ascii=False) if v else None
    if t in ("multi", "users"):
        if not isinstance(v, list) or len(v) > 200:
            raise Err(f"{label}: неправильний формат")
        one = dict(f, type="list" if t == "multi" else "user")
        v = sorted({clean(con, one, x) for x in v if x})
        return json.dumps(v) if v else None
    if t == "questions":
        if not isinstance(v, list) or len(v) > 50:
            raise Err(f"{label}: неправильний формат")
        out = []
        for x in v:
            q = str(x.get("q") or "").strip()[:300] if isinstance(x, dict) else ""
            if not q:
                continue
            kind, opts = x.get("kind"), [str(o).strip()[:200] for o in (x.get("opts") or [])[:30] if str(o).strip()]
            if kind not in ("one", "many", "text") or kind != "text" and len(opts) < 2:
                raise Err(f"Запитання «{q}»: додайте щонайменше два варіанти")
            out.append(dict(q=q, kind=kind, opts=[] if kind == "text" else opts))
        return json.dumps(out, ensure_ascii=False) if out else None
    if t == "money":
        v = kop(v)
        if v <= 0:
            raise Err(f"{label}: сума має бути більшою за нуль")
        return v
    if t == "checklist":
        if not isinstance(v, list):
            raise Err(f"{label}: неправильний формат")
        items = [dict(t=str(i.get("t", "")).strip()[:300], d=bool(i.get("d"))) for i in v[:100] if isinstance(i, dict)]
        return json.dumps([i for i in items if i["t"]], ensure_ascii=False)
    if t in INT_TYPES:
        try:
            v = int(v)
        except (ValueError, TypeError):
            raise Err(f"{label}: потрібне число") from None
        if t == "number" and not f.get("min", v) <= v <= f.get("max", v):
            raise Err(f"{label}: від {f['min']} до {f['max']}")
        q = {"list": ("SELECT 1 FROM lists WHERE id=? AND list=?", (v, f.get("list"))),
             "user": ("SELECT 1 FROM users WHERE id=?", (v,)),
             "ref": (f"SELECT 1 FROM {f.get('ref')} WHERE id=? AND deleted_at IS NULL", (v,))}.get(t)
        if t == "ref" and user:  # послатися можна лише на запис, який користувач має право бачити
            w, a = scope(user, f["ref"], "")
            q = (q[0] + " AND " + w, (v, *a))
        if q and not con.execute(*q).fetchone():
            raise Err(f"{label}: такого значення немає")
        return v
    if t == "secret":
        return SECRET["enc"](str(v)[:1000])
    v = str(v)[:20000 if t == "textarea" else 5000]
    if t == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        raise Err(f"{label}: неправильна адреса")
    if t == "phone":
        digits = re.sub(r"\D", "", v)
        if not 9 <= len(digits) <= 15:
            raise Err(f"{label}: неправильний номер")
        if len(digits) == 10 and digits[0] == "0":
            digits = "38" + digits
        v = "+" + digits
    return v


# ---------- читання ----------
def entity(name):
    if name not in ENTITIES:
        raise Err("Розділ не знайдено", 404)
    return ENTITIES[name]


def all_fields(e):
    return e["fields"] + e.get("computed", [])


def visible(user, f):
    return not f.get("sens") or user["perms"].get("sensitive", "none") != "none"


def present(con, name, rows, user):
    """Рядки бази -> відповідь: гривні замість копійок, назви пов'язаних записів."""
    e = ENTITIES[name]
    out = [dict(r) for r in rows]
    if name in PY:
        for r in out:
            r.update(PY[name](con, r))
    for f in all_fields(e):
        k = f["key"]
        if not visible(user, f):
            for r in out:
                r.pop(k, None)
        elif f["type"] == "money":
            for r in out:
                r[k] = None if r[k] is None else r[k] / 100
        elif f["type"] == "secret":
            for r in out:
                r[k] = bool(r[k])
        elif f["type"] in JSON_TYPES:
            for r in out:
                r[k] = json.loads(r[k]) if r[k] else []
                if f["type"] == "items":
                    r[k] = [dict(i, p=i["p"] / 100) for i in r[k]]
        elif f["type"] == "ref":
            ids = {r[k] for r in out if r.get(k)}
            names = {}
            if ids and user["perms"][ENTITIES[f["ref"]]["perm"]] != "none":
                lab = ENTITIES[f["ref"]]["label"].format(t="")
                names = {x[0]: x[1] for x in con.execute(
                    f"SELECT id,{lab} FROM {f['ref']} WHERE id IN ({','.join('?' * len(ids))})", tuple(ids))}
            for r in out:
                r[k + "_label"] = names.get(r.get(k))
    for r in out:
        r.pop("deleted_at", None)
    return out


def list_rows(con, user, name, q="", filters=None, sort=None, desc=True, page=1, size=50, cap=1000):
    e = entity(name)
    w, a = scope(user, name)
    where, args = ["t.deleted_at IS NULL", w], list(a)
    if q:
        cols = [f"t.{f['key']}" for f in e["fields"] if f["type"] in ("text", "phone", "email") and not f["key"].startswith("utm") and visible(user, f)]
        cols.append("(" + e["label"].format(t="t.") + ")")
        for f in e["fields"]:
            if f["type"] == "ref" and f["ref"] in ("students", "invoices") and user["perms"][ENTITIES[f["ref"]]["perm"]] != "none":
                cols.append(f"(SELECT {ENTITIES[f['ref']]['label'].format(t='z.')} FROM {f['ref']} z WHERE z.id=t.{f['key']})")
        for word in q.casefold().split()[:5]:
            word = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where.append("(" + " OR ".join(f"fold({c}) LIKE ? ESCAPE '\\'" for c in cols) + ")")
            args += [f"%{word}%"] * len(cols)
    fields = {f["key"]: f for f in all_fields(e) if visible(user, f) and not f.get("py") and f["type"] != "secret"}
    dk = DATE_KEY.get(name) or ("date" if "date" in fields else "created_at")
    for k, v in (filters or {}).items():
        if k in ("from", "to"):
            if v:
                col = "(SELECT created_at FROM students z WHERE z.id=t.student_id)" if name == "leads" and CFG[0](con).get("lead_date") == "converted" else f"t.{dk}"
                where.append(f"substr({col},1,10){'>=' if k == 'from' else '<='}?")
                args.append(parse_date(v, "Період"))
        elif k in FILTERS.get(name, {}) and v != "":
            sql, more = FILTERS[name][k](user, v)
            where.append(sql)
            args += more
        elif k in fields and fields[k]["type"] in ("list", "user", "multi", "users") and "," in str(v):  # кілька значень одразу
            ids = [int(x) for x in str(v).split(",") if x.isdigit()][:200]
            q_ = ",".join("?" * len(ids)) or "NULL"
            where.append(f"EXISTS(SELECT 1 FROM json_each(t.{k}) WHERE value IN ({q_}))" if fields[k]["type"] in ("multi", "users") else f"t.{k} IN ({q_})" if "null" not in str(v) else f"(t.{k} IS NULL OR t.{k} IN ({q_}))")
            args += ids
        elif k in fields and v == "any":
            where.append(f"t.{k} IS NOT NULL")
        elif k in fields and v != "" and v != "null" and fields[k]["type"] in ("multi", "users"):
            where.append(f"EXISTS(SELECT 1 FROM json_each(t.{k}) WHERE value=CAST(? AS INTEGER))")
            args.append(v)
        elif k in fields and fields[k]["type"] == "bool" and v in ("0", 0):
            where.append(f"coalesce(t.{k},0)=0")
        elif k in fields and v != "":
            where.append(f"t.{k} IS NULL" if v == "null" else f"t.{k}=?")
            if v != "null":
                args.append(v)
    src = f"FROM {e.get('src', name)} t WHERE " + " AND ".join(where)
    total = con.execute("SELECT count(*) " + src, args).fetchone()[0]
    order = "t.id"
    if sort == "_label":
        order = "(" + e["label"].format(t="t.") + ") COLLATE uk"
    elif sort in fields:
        f = fields[sort]
        order = f"t.{sort}" + (" COLLATE uk" if f["type"] == "text" else "")
        if f["type"] == "list":
            order = f"(SELECT position FROM lists WHERE id=t.{sort})"
        elif f["type"] == "ref":
            order = f"(SELECT {ENTITIES[f['ref']]['label'].format(t='z.')} FROM {f['ref']} z WHERE z.id=t.{sort}) COLLATE uk"
        elif f["type"] == "user":
            order = f"(SELECT name FROM users WHERE id=t.{sort}) COLLATE uk"
    d = "DESC" if desc else "ASC"
    size = max(1, min(size, cap))
    rows = con.execute(f"SELECT t.*, {e['label'].format(t='t.')} AS _label {src} ORDER BY {order} {d}, t.id {d} LIMIT ? OFFSET ?",
                       (*args, size, (max(page, 1) - 1) * size)).fetchall()
    return dict(rows=present(con, name, rows, user), total=total, page=page, size=size)


def raw(con, user, name, i):
    e = entity(name)
    w, a = scope(user, name)
    r = con.execute(f"SELECT t.*, {e['label'].format(t='t.')} AS _label FROM {e.get('src', name)} t "
                    f"WHERE t.id=? AND t.deleted_at IS NULL AND {w}", (i, *a)).fetchone()
    if not r:
        raise Err("Запис не знайдено", 404)
    return dict(r)


def get(con, user, name, i):
    row = present(con, name, [raw(con, user, name, i)], user)[0]
    can = lambda p: user["perms"][p] != "none"
    sub = lambda n, **flt: list_rows(con, user, n, filters=flt, size=200)["rows"]
    rel = {}
    if name in WITH_HISTORY:
        rel["activities"] = [dict(r) for r in con.execute(
            "SELECT * FROM activities WHERE entity=? AND entity_id=? ORDER BY at DESC, id DESC LIMIT 300", (name, i))]
    related = dict(proposals=["reminders"], expenses=["reminders"], blocks=["tasks"], leads=["tasks", "proposals", "calls", "reminders", "events", "letters"],
                   students=["contracts", "invoices", "payments", "proposals", "waybills", "tasks", "projects", "leads", "calls", "expenses",
                             "applications", "outgoing", "shipments", "letters", "moves", "vault", "reminders", "events"],
                   projects=["tasks", "milestones", "expenses", "invoices", "notes"], contracts=["invoices", "reminders"], invoices=["payments", "waybills", "reminders"], tasks=["tasks"], products=["moves"])
    for n in related.get(name, []):
        if can(ENTITIES[n]["perm"]):
            rel[n] = sub(n, **{entity(name)["one_key"]: i})
    if name == "parents":
        rows = con.execute(f"SELECT t.*, {ENTITIES['students']['label'].format(t='t.')} AS _label FROM students t "
                           "WHERE deleted_at IS NULL AND ? IN (mother_id,father_id,guardian_id,trusted1_id,trusted2_id)", (i,)).fetchall()
        rel["students"] = present(con, "students", rows, user)
    if name == "contracts":
        rel["schedule"] = schedule(con, i)
    if name in JOURNAL:
        rel["changes"] = changes(con, name, i)
    if name in EXTEND:
        rel.update(EXTEND[name](con, user, row))
    if name != "templates":
        rel["files"] = [dict(r) for r in con.execute(
            "SELECT id,name,size,created_at,created_by FROM files WHERE entity=? AND entity_id=? AND deleted_at IS NULL ORDER BY id DESC", (name, i))]
    row["_rel"] = rel
    return row


def changes(con, name, i):
    out = []
    for r in con.execute("SELECT at,user_id,details FROM audit WHERE entity=? AND entity_id=? AND action='зміна' ORDER BY id DESC LIMIT 200", (name, i)):
        d = json.loads(r["details"] or "{}")
        if name in WITH_HISTORY:
            d.pop("status_id", None)  # зміна статусу вже є в історії
        if d:
            out.append(dict(at=r["at"], user_id=r["user_id"], diff=d))
    return out


def options(con, user, name, q):
    rows = list_rows(con, user, name, q=q, sort="_label", desc=False, size=20)["rows"]
    extra = {"students": "birth", "parents": "phone", "leads": "phone", "invoices": "student_id_label",
             "contracts": "student_id_label"}.get(name)
    return [dict(id=r["id"], label=r["_label"], hint=r.get(extra) or "") for r in rows]


# ---------- запис ----------
def next_number(con, table, letter, day):
    c, k = CFG[0](con), dict(invoices="inv", contracts="con", proposals="prop", waybills="way").get(table)
    letter = c.get(f"{k}_prefix") or letter
    pre = f"{letter}-" if c.get(f"{k}_format") == "plain" else f"{letter}-{day[:4]}-"
    n = con.execute(f"SELECT max(CAST(substr(number,{len(pre) + 1}) AS INTEGER)) FROM {table} WHERE number LIKE ? AND substr(number,{len(pre) + 1}) NOT LIKE '%-%'",
                    (pre + "%",)).fetchone()[0] or 0
    return f"{pre}{max(n + 1, int(c.get(f'{k}_next') or 1)):04d}"


def log(con, user, ent, i, kind, text, call_result=None):
    con.execute("INSERT INTO activities(entity,entity_id,kind,text,call_result_id,user_id,at) VALUES(?,?,?,?,?,?,?)",
                (ent, i, kind, text, call_result, user["id"], now()))


def save(con, user, name, data, i=None):
    """Створити або змінити запис. Викликати всередині tx()."""
    e = entity(name)
    need(user, e["perm"], write=True)
    old = raw(con, user, name, i) if i else None
    if name == "payments" and old:
        raise Err("Платіж не редагується: видаліть його і внесіть правильний")
    vals = {}
    for f in e["fields"]:
        if f["key"] in data and not f.get("readonly"):
            if not visible(user, f) or (f.get("sens") and user["perms"]["sensitive"] == "read"):
                raise Err("Недостатньо прав на чутливі дані", 403)
            if f["type"] == "secret" and not isinstance(data[f["key"]], str) or f["type"] == "secret" and old and not data[f["key"]]:
                continue  # порожнє поле не змінює збережений пароль
            same = old and f["type"] == "ref" and str(data[f["key"]] or "") == str(old[f["key"]] or "")
            vals[f["key"]] = old[f["key"]] if same else clean(con, f, data[f["key"]], user)
    if not old:
        code = dict(leads="new", tasks="todo", contracts="draft", proposals="draft", projects="todo").get(name)
        if code and not data.get("status_id"):
            vals["status_id"] = lid(con, e_list(e, "status_id"), code)
        own = "assignee_id" if name == "tasks" else "manager_id"
        if any(f["key"] == own for f in e["fields"]) and own not in data:
            vals[own] = user["id"]
        for f in e["fields"]:
            if f.get("auto"):
                vals[f["key"]] = next_number(con, name, f["auto"], vals.get("date") or today())
    new = {**(old or {}), **vals}
    for f in e["fields"]:
        if f["type"] == "items" and new.get(f["key"]):
            new[f["target"]] = vals[f["target"]] = items_total(json.loads(new[f["key"]]))
            if vals[f["target"]] <= 0:
                raise Err("Сума за позиціями має бути більшою за нуль")
    if name in PRE:
        PRE[name](con, user, old, new, vals)
        new.update(vals)
    for f in e["fields"]:
        if f.get("required") and not f.get("readonly") and new.get(f["key"]) is None:
            raise Err(f"Заповніть поле «{f['label']}»")
    rules = globals().get("rule_" + name) or RULES.get(name)
    if rules:
        rules(con, old, new, vals)
    if old:
        diff = {k: v for k, v in vals.items() if old.get(k) != v}
        if diff:
            con.execute(f"UPDATE {name} SET {','.join(k + '=?' for k in diff)} WHERE id=?", (*diff.values(), i))
            audit(con, user, "зміна", name, i, {
                k: ["приховано", "змінено"] if any(f["key"] == k and (f.get("sens") or f["type"] == "secret") for f in e["fields"]) else [old.get(k), v] for k, v in diff.items()})
    else:
        diff = vals
        vals.update(created_at=now(), created_by=user["id"])
        i = con.execute(f"INSERT INTO {name}({','.join(vals)}) VALUES({','.join('?' * len(vals))})",
                        tuple(vals.values())).lastrowid
        audit(con, user, "створення", name, i)
    if name == "leads" and "status_id" in diff:
        con.execute("INSERT INTO lead_stages(lead_id,status_id,at) VALUES(?,?,?)", (i, new["status_id"], now()))
    if old and name in WITH_HISTORY and "status_id" in diff:
        log(con, user, name, i, "status", f"{lval(con, old['status_id'])} → {lval(con, new['status_id'])}")
    if name == "contracts":
        refresh_contract(con, user, i)
    if name == "payments":
        inv = con.execute("SELECT contract_id FROM invoices WHERE id=?", (new["invoice_id"],)).fetchone()
        refresh_contract(con, user, inv["contract_id"])
    if name in AFTER:
        AFTER[name](con, user, i, old, new, diff)
    if "*" in AFTER:
        AFTER["*"](con, user, name, i, old, new, diff)
    return i


def e_list(e, key):
    return next(f["list"] for f in e["fields"] if f["key"] == key)


def rule_leads(con, old, new, vals):
    if lcode(con, new["status_id"]) == "refused" and not new.get("reason_id"):
        raise Err("Для відмови вкажіть причину")


def rule_students(con, old, new, vals):
    p = [new[k] for k in ("mother_id", "father_id", "guardian_id", "trusted1_id", "trusted2_id") if new.get(k)]
    if len(p) != len(set(p)):
        raise Err("Одну людину вказано двічі серед батьків")


def rule_contracts(con, old, new, vals):
    if new.get("start") and new.get("end") and new["end"] < new["start"]:
        raise Err("Закінчення дії раніше за початок")
    total = int((Decimal(new["price"]) * (100 - (new.get("discount") or 0)) / 100).quantize(Decimal(1), ROUND_HALF_UP))
    if total <= 0:
        raise Err("Сума до сплати має бути більшою за нуль")
    vals["total"] = total
    if not old:
        vals["number"] = next_number(con, "contracts", "Д", new["date"])
        return
    i = old["id"]
    if new.get("main_id") == i:
        raise Err("Договір не може бути основним сам для себе")
    live = con.execute("SELECT 1 FROM invoices WHERE contract_id=? AND state<>'cancelled' AND deleted_at IS NULL", (i,)).fetchone()
    if live and new["student_id"] != old["student_id"]:
        raise Err("За договором є рахунки, тому учня змінити не можна")
    if total != old["total"]:
        if con.execute("SELECT 1 FROM installments WHERE contract_id=? AND invoice_id IS NOT NULL", (i,)).fetchone():
            raise Err("За графіком уже є рахунки. Щоб змінити суму, спершу скасуйте їх")
        con.execute("DELETE FROM installments WHERE contract_id=?", (i,))
    if new["status_id"] != old["status_id"] and lcode(con, new["status_id"]) == "cancelled" and con.execute(
            "SELECT 1 FROM v_invoices WHERE contract_id=? AND deleted_at IS NULL AND state<>'cancelled' AND paid=0", (i,)).fetchone():
        raise Err("Спершу скасуйте неоплачені рахунки за цим договором")


def rule_invoices(con, old, new, vals):
    if new["due"] < new["date"]:
        raise Err("Строк оплати раніше за дату рахунку")
    if new.get("contract_id"):
        c = con.execute("SELECT student_id,company_id FROM contracts WHERE id=?", (new["contract_id"],)).fetchone()
        if c["student_id"] != new["student_id"]:
            raise Err("Договір належить іншому учню")
        if not new.get("company_id"):
            vals["company_id"] = c["company_id"]
    if not old:
        vals["number"] = next_number(con, "invoices", "Р", new["date"])
        return
    if old["state"] != "draft" and any(new[k] != old[k] for k in ("student_id", "contract_id", "amount", "date", "company_id", "items")):
        raise Err("У виставленому рахунку можна змінити лише строк, призначення і примітку")


def rule_payments(con, old, new, vals):
    r = con.execute("SELECT * FROM v_invoices WHERE id=?", (new["invoice_id"],)).fetchone()
    if r["state"] != "issued":
        raise Err("Оплату можна внести лише за виставленим рахунком")
    if new["date"] > today():
        raise Err("Дата платежу ще не настала")
    left = r["amount"] - r["paid"]
    if new["amount"] > left:
        raise Err(f"Сума більша за залишок за рахунком ({left / 100:.2f} грн)")


def refresh_contract(con, user, i):
    """Підписаний договір стає «Оплачено» після повної оплати і повертається назад, якщо платіж видалено."""
    if not i:
        return
    c = con.execute("SELECT total,paid,status_id FROM v_contracts WHERE id=?", (i,)).fetchone()
    code = lcode(con, c["status_id"])
    to = "paid" if c["paid"] >= c["total"] and code in ("signed", "overdue") else \
         "signed" if c["paid"] < c["total"] and code == "paid" else None
    if to:
        sid = lid(con, "contract_status", to)
        con.execute("UPDATE contracts SET status_id=? WHERE id=?", (sid, i))
        log(con, user, "contracts", i, "status", f"{lval(con, c['status_id'])} → {lval(con, sid)} (автоматично)")


def delete(con, user, name, i):
    need(user, entity(name)["perm"], write=True)
    old = raw(con, user, name, i)
    links = dict(
        students=[(n, "student_id=?") for n in ("contracts", "invoices", "proposals", "waybills", "applications")],
        parents=[("students", "? IN (mother_id,father_id,guardian_id,trusted1_id,trusted2_id)"), ("contracts", "payer_id=?")],
        projects=[("tasks", "project_id=?"), ("expenses", "project_id=?"), ("milestones", "project_id=?")], tasks=[("tasks", "parent_id=?")],
        products=[("moves", "product_id=?")], currencies=[("payments", "currency_id=?"), ("expenses", "currency_id=?")],
        taxes=[(n, "tax_id=?") for n in ("contracts", "invoices", "proposals", "waybills", "expenses")], milestones=[("tasks", "milestone_id=?")], departments=[("departments", "parent_id=?")],
        invoices=[("waybills", "invoice_id=?")],
        contracts=[("invoices", "contract_id=? AND state<>'cancelled'"), ("contracts", "main_id=?")])
    for table, cond in links.get(name, []):
        if con.execute(f"SELECT 1 FROM {table} WHERE deleted_at IS NULL AND {cond}", (i,)).fetchone():
            raise Err(f"Не можна видалити: є пов'язані записи в розділі «{ENTITIES[table]['title']}»")
    if name in DEL:
        DEL[name](con, user, old)
    if name == "invoices" and old["state"] != "draft":
        raise Err("Виставлений рахунок не видаляється, його можна лише скасувати")
    con.execute(f"UPDATE {name} SET deleted_at=? WHERE id=?", (now(), i))
    if name == "invoices":
        con.execute("UPDATE installments SET invoice_id=NULL WHERE invoice_id=?", (i,))
    audit(con, user, "видалення", name, i, {"запис": old["_label"]})
    if name == "payments":
        refresh_contract(con, user, old["contract_id"])


def add_activity(con, user, name, i, data):
    if name not in WITH_HISTORY:
        raise Err("Розділ не має історії", 404)
    need(user, ENTITIES[name]["perm"], write=name not in ("announcements", "articles", "posts"))
    row = raw(con, user, name, i)
    kind = data.get("kind")
    if kind not in ("comment", "call", "meeting"):
        raise Err("Невідомий тип запису")
    text = str(data.get("text") or "").strip()[:5000]
    res = clean(con, dict(type="list", label="Результат дзвінка", list="call_result"), data.get("call_result_id")) if kind == "call" else None
    if not text and not res:
        raise Err("Напишіть текст")
    log(con, user, name, i, kind, text, res)
    if "activity" in AFTER:
        AFTER["activity"](con, user, name, row, text)


def convert_lead(con, user, i):
    need(user, "leads", write=True)
    need(user, "students", write=True)
    l = raw(con, user, "leads", i)
    if l["student_id"]:
        raise Err("Цього ліда вже перетворено на учня")
    if not l["child_first"]:
        raise Err("Спершу заповніть ім'я дитини")
    # ті самі батьки вже можуть бути в базі (друга дитина)
    p = con.execute("SELECT id FROM parents WHERE phone=? AND fold(first_name)=fold(?) AND deleted_at IS NULL",
                    (l["phone"], l["first_name"])).fetchone()
    pid = p["id"] if p else save(con, user, "parents", {k: l[k] for k in ("last_name", "first_name", "patronymic", "phone", "email")})
    sid = save(con, user, "students", dict(
        last_name=l["child_last"] or l["last_name"], first_name=l["child_first"], birth=l["child_birth"], mother_id=l["mother_id"], father_id=l["father_id"],
        guardian_id=None if pid in (l["mother_id"], l["father_id"]) else pid,
        location_id=l["location_id"], class_id=l["class_id"], year_id=l["year_id"], manager_id=l["manager_id"],
        status_id=lid(con, "client_status", "new")))
    con.execute("UPDATE leads SET student_id=? WHERE id=?", (sid, i))
    if CFG[0](con).get("lead_won") and lcode(con, l["status_id"]) not in ("won", "campaign_won"):
        save(con, user, "leads", dict(status_id=lid(con, "lead_status", "won")), i)
    log(con, user, "leads", i, "status", "Перетворено на учня")
    log(con, user, "students", sid, "status", "Створено з ліда")
    audit(con, user, "перетворення", "leads", i, {"учень": sid})
    return sid


# ---------- графік і рахунки ----------
def schedule(con, cid):
    return [dict(r, amount=r["amount"] / 100) for r in con.execute(
        """SELECT s.id,s.due,s.amount,s.invoice_id,i.number,i.status FROM installments s
           LEFT JOIN v_invoices i ON i.id=s.invoice_id WHERE s.contract_id=? ORDER BY s.due,s.id""", (cid,))]


def add_months(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def set_schedule(con, user, cid, data):
    """rows: свій графік; або first_due + count: рівні транші щомісяця. Рядки з рахунками не змінюються."""
    need(user, "contracts", write=True)
    c = raw(con, user, "contracts", cid)
    fixed = con.execute("SELECT coalesce(sum(amount),0) FROM installments WHERE contract_id=? AND invoice_id IS NOT NULL", (cid,)).fetchone()[0]
    left = c["total"] - fixed
    if "rows" in data:
        if not isinstance(data["rows"], list) or len(data["rows"]) > 60:
            raise Err("Неправильний графік")
        rows = [(parse_date(r.get("due"), "Строк"), kop(r.get("amount") or 0)) for r in data["rows"]]
        if any(a <= 0 for _, a in rows):
            raise Err("Сума кожного платежу має бути більшою за нуль")
        if sum(a for _, a in rows) != left:
            raise Err(f"Сума графіка має дорівнювати {left / 100:.2f} грн")
    else:
        if left <= 0:
            raise Err("На всю суму вже є рахунки")
        first = date.fromisoformat(parse_date(data.get("first_due"), "Перший платіж"))
        n = data.get("count")
        if not isinstance(n, int) or not 1 <= n <= 60:
            raise Err("Кількість платежів: від 1 до 60")
        base, rest = divmod(left, n)
        if not base:
            raise Err("Замала сума для такої кількості платежів")
        rows = [(add_months(first, k).isoformat(), base + (rest if k == n - 1 else 0)) for k in range(n)]
    con.execute("DELETE FROM installments WHERE contract_id=? AND invoice_id IS NULL", (cid,))
    con.executemany("INSERT INTO installments(contract_id,due,amount) VALUES(?,?,?)", [(cid, *r) for r in rows])
    audit(con, user, "графік платежів", "contracts", cid)


def invoice_installment(con, user, iid):
    need(user, "finance", write=True)
    s = con.execute("SELECT * FROM installments WHERE id=?", (iid,)).fetchone()
    if not s:
        raise Err("Платіж графіка не знайдено", 404)
    c = raw(con, user, "contracts", s["contract_id"])
    if s["invoice_id"]:
        raise Err("Рахунок за цим платежем уже є")
    if lcode(con, c["status_id"]) in ("draft", "cancelled"):
        raise Err("Договір ще чернетка або скасований, рахунок виставити не можна")
    inv = save(con, user, "invoices", dict(
        date=min(today(), s["due"]), due=s["due"], student_id=c["student_id"], contract_id=c["id"], company_id=c["company_id"],
        amount=str(Decimal(s["amount"]) / 100), purpose=f"Оплата за договором {c['number']} від {date.fromisoformat(c['date']):%d.%m.%Y}"))
    con.execute("UPDATE invoices SET state='issued' WHERE id=?", (inv,))
    con.execute("UPDATE installments SET invoice_id=? WHERE id=?", (inv, iid))
    return inv


def invoice_state(con, user, i, action):
    need(user, "finance", write=True)
    r = raw(con, user, "invoices", i)
    if action == "issue":
        if r["state"] != "draft":
            raise Err("Виставити можна лише чернетку")
        to = "issued"
    else:
        if r["state"] == "cancelled":
            raise Err("Рахунок уже скасовано")
        if r["paid"]:
            raise Err("За рахунком є оплата, тому скасувати його не можна")
        to = "cancelled"
        con.execute("UPDATE installments SET invoice_id=NULL WHERE invoice_id=?", (i,))
    con.execute("UPDATE invoices SET state=? WHERE id=?", (to, i))
    audit(con, user, "рахунок виставлено" if to == "issued" else "рахунок скасовано", "invoices", i)


# ---------- огляд, календар, звіти ----------
def dashboard(con, user):
    p, d, out = user["perms"], today(), {}
    month = d[:7] + "-01"
    one = lambda sql, *a: con.execute(sql, a).fetchone()[0] or 0
    if p["leads"] != "none":
        w, a = scope(user, "leads")
        out["leads_month"] = one(f"SELECT count(*) FROM leads t WHERE deleted_at IS NULL AND created_at>=? AND {w}", month, *a)
        rows = con.execute(f"""SELECT t.*, {ENTITIES['leads']['label'].format(t='t.')} _label FROM leads t JOIN lists s ON s.id=t.status_id
            WHERE t.deleted_at IS NULL AND t.next_date<=? AND coalesce(s.code,'') NOT IN ('won','refused','campaign_won') AND {w}
            ORDER BY t.next_date LIMIT 15""", (d, *a)).fetchall()
        out["reminders"] = present(con, "leads", rows, user)
    if p["students"] != "none":
        out["students_active"] = one("SELECT count(*) FROM students t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code='active'")
    if p["contracts"] != "none":
        out["contracts_month"] = one("""SELECT count(*) FROM contracts t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL
            AND t.date>=? AND t.date<=? AND s.code IN ('signed','paid','done','overdue')""", month, d)
    if p["finance"] != "none":
        out["paid_month"] = one("SELECT sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date>=?", month) / 100
        out["overdue_sum"] = one("SELECT sum(amount-paid) FROM v_invoices WHERE deleted_at IS NULL AND status='overdue'") / 100
        out["overdue"] = list_rows(con, user, "invoices", filters={"status": "overdue"}, sort="due", desc=False, size=8)["rows"]
    if p["tasks"] != "none":
        rows = con.execute(f"""SELECT t.*, title _label FROM tasks t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL
            AND coalesce(s.code,'')<>'done' AND (t.assignee_id=? OR (t.assignee_id IS NULL AND t.created_by=?))
            ORDER BY t.due IS NULL, t.due LIMIT 10""", (user["id"], user["id"])).fetchall()
        out["tasks"] = present(con, "tasks", rows, user)
    return out


def calendar(con, user, month, mine=False):
    parse_date(month + "-01", "Місяць")
    a, b, p, out = month + "-01", month + "-31", user["perms"], []
    if p["tasks"] != "none":
        w, x = scope(user, "tasks")
        out += [dict(r) for r in con.execute(f"SELECT due date,'tasks' entity,id,title text FROM tasks t WHERE deleted_at IS NULL AND due BETWEEN ? AND ? AND {w}", (a, b, *x))]
    if p["leads"] != "none":
        w, x = scope(user, "leads")
        out += [dict(r) for r in con.execute(f"""SELECT next_date date,'leads' entity,id,{ENTITIES['leads']['label'].format(t='t.')}||coalesce(': '||next_note,'') text
            FROM leads t WHERE deleted_at IS NULL AND next_date BETWEEN ? AND ? AND {w}""", (a, b, *x))]
    if p["finance"] != "none":
        out += [dict(r) for r in con.execute("""SELECT due date,'invoices' entity,id,number||', '||((amount-paid)/100)||' грн' text FROM v_invoices
            WHERE deleted_at IS NULL AND status IN ('unpaid','partial','overdue') AND due BETWEEN ? AND ?""", (a, b))]
    if p["students"] != "none":
        last = monthrange(int(month[:4]), int(month[5:]))[1]
        for r in con.execute(f"SELECT id,birth,{ENTITIES['students']['label'].format(t='')} n FROM students WHERE deleted_at IS NULL AND substr(birth,6,2)=?", (month[5:],)):
            out.append(dict(date=f"{month}-{min(int(r['birth'][8:]), last):02d}", entity="birthday", id=r["id"], text=r["n"]))
    for table, col, perm, cond in (("projects", "due", "projects", ""), ("proposals", "open_till", "proposals", ""), ("contracts", "end", "contracts", ""), ("moves", "date", "stock", "")):
        if p[perm] != "none":
            out += [dict(r) for r in con.execute(f"SELECT t.{col} date,'{table}' entity,id,{ENTITIES[table]['label'].format(t='t.')} text FROM {table} t WHERE deleted_at IS NULL AND t.{col} BETWEEN ? AND ?", (a, b))]
    w, x = scope(user, "events")
    out += [dict(r) for r in con.execute(f"""SELECT substr(start,1,10) date,'events' entity,id,substr(start,12,5)||' '||title text,color,substr(start,12,5) time FROM events t
        WHERE deleted_at IS NULL AND substr(start,1,10) BETWEEN ? AND ? AND {w}""", (a, b, *x))]
    for table, col in (("reminders", "at"), ("todo", "date")):
        w, x = scope(user, table)
        out += [dict(r) for r in con.execute(f"""SELECT substr({col},1,10) date,'{table}' entity,id,title text FROM {table} t
            WHERE deleted_at IS NULL AND coalesce(done,0)=0 AND substr({col},1,10) BETWEEN ? AND ? AND {w}""", (a, b, *x))]
    if mine:
        who = dict(tasks="assignee_id", leads="manager_id", projects="manager_id", proposals="manager_id", contracts="manager_id", invoices="manager_id")
        ok = {t: {r[0] for r in con.execute(f"SELECT id FROM {t} WHERE {c}=?", (user["id"],))} for t, c in who.items()}
        out = [r for r in out if r["entity"] not in ("birthday", "moves") and (r["entity"] not in ok or r["id"] in ok[r["entity"]])]
    return sorted(out, key=lambda r: (r["date"], r["entity"]))


def lead_weeks(con, w, x, a, b):
    weeks, d = [], date.fromisoformat(a)
    d -= timedelta(d.weekday())
    per = dict(con.execute(f"""SELECT date(t.created_at,'-6 days','weekday 1'),count(*) FROM leads t WHERE t.deleted_at IS NULL
        AND date(t.created_at) BETWEEN ? AND ? AND {w} GROUP BY 1""", (a, b, *x)).fetchall())
    while d.isoformat() <= b and len(weeks) < 110:
        weeks.append(dict(name=d.isoformat(), value=per.get(d.isoformat(), 0)))
        d += timedelta(7)
    return weeks


def report(con, user, name, a, b):
    need(user, "reports")
    parse_date(a, "Період"), parse_date(b, "Період")
    if a > b:
        raise Err("Початок періоду пізніше за кінець")
    if name == "funnel":
        w, x = scope(user, "leads")
        base = f"FROM leads t WHERE t.deleted_at IS NULL AND date(t.created_at) BETWEEN ? AND ? AND {w}"
        args = (a, b, *x)
        stages = con.execute("SELECT id,value,position FROM lists WHERE list='lead_status' AND grp='main' AND active=1 ORDER BY position").fetchall()
        # ліди основної воронки: ті, що хоч раз були на її етапі; береться найдальший досягнутий етап
        best = [r[0] for r in con.execute(f"""SELECT (SELECT max(s.position) FROM lead_stages g JOIN lists s ON s.id=g.status_id
            WHERE g.lead_id=t.id AND s.grp='main') {base}""", args) if r[0] is not None]
        steps = [dict(name=s["value"], value=sum(x >= s["position"] for x in best)) for s in stages]
        weeks = lead_weeks(con, w, x, a, b)
        grp = lambda col: [dict(name=r[0] or "Не вказано", value=r[1]) for r in con.execute(
            f"SELECT (SELECT value FROM lists WHERE id=t.{col}),count(*) {base} GROUP BY t.{col} ORDER BY 2 DESC", args)]
        ref = [dict(name=r[0], value=r[1]) for r in con.execute(
            f"""SELECT (SELECT value FROM lists WHERE id=t.reason_id),count(*) {base} AND t.reason_id IS NOT NULL
                AND t.status_id=(SELECT id FROM lists WHERE list='lead_status' AND code='refused') GROUP BY t.reason_id ORDER BY 2 DESC""", args)]
        return dict(steps=steps, weeks=weeks, sources=grp("source_id"), reasons=ref,
                    total=con.execute("SELECT count(*) " + base, args).fetchone()[0])
    if name == "locations":
        for p in ("leads", "students", "contracts", "finance"):
            if need(user, p) == "own":
                raise Err("Недостатньо прав", 403)
        rows = []
        for r in con.execute("SELECT id,value FROM lists WHERE list='location' ORDER BY position").fetchall() + [dict(id=None, value="Не вказано")]:
            q = lambda sql, *z: con.execute(sql, z).fetchone()[0] or 0
            i = r["id"]
            row = dict(name=r["value"],
                       leads=q("SELECT count(*) FROM leads WHERE deleted_at IS NULL AND location_id IS ? AND date(created_at) BETWEEN ? AND ?", i, a, b),
                       students=q("SELECT count(*) FROM students t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code='active' AND t.location_id IS ?", i),
                       contracts=q("SELECT count(*) FROM contracts t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code IN ('signed','paid','done','overdue') AND t.location_id IS ? AND t.date BETWEEN ? AND ?", i, a, b),
                       sum=q("SELECT sum(total) FROM contracts t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code IN ('signed','paid','done','overdue') AND t.location_id IS ? AND t.date BETWEEN ? AND ?", i, a, b) / 100,
                       paid=q("SELECT sum(p.amount) FROM v_payments p LEFT JOIN contracts c ON c.id=p.contract_id LEFT JOIN students s ON s.id=p.student_id WHERE p.deleted_at IS NULL AND coalesce(c.location_id,s.location_id) IS ? AND p.date BETWEEN ? AND ?", i, a, b) / 100,
                       debt=q("SELECT sum(v.amount-v.paid) FROM v_invoices v LEFT JOIN contracts c ON c.id=v.contract_id LEFT JOIN students s ON s.id=v.student_id WHERE v.deleted_at IS NULL AND v.status='overdue' AND coalesce(c.location_id,s.location_id) IS ?", i) / 100)
            if any(v for k, v in row.items() if k != "name"):
                rows.append(row)
        return dict(rows=rows)
    if name == "contracts":
        need(user, "contracts")
        rows = con.execute("""SELECT t.*, t.number _label FROM v_contracts t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL
            AND s.code IN ('signed','paid','done','overdue') AND t.date BETWEEN ? AND ? ORDER BY t.date DESC, t.id DESC""", (a, b)).fetchall()
        by = {}
        for r in rows:
            g = by.setdefault(lval(con, r["type_id"]), [0, 0])
            g[0] += 1
            g[1] += r["total"]
        return dict(rows=present(con, "contracts", rows, user), total=sum(r["total"] for r in rows) / 100,
                    by_type=[dict(name=k, count=v[0], sum=v[1] / 100) for k, v in sorted(by.items(), key=lambda z: -z[1][1])])
    if name == "payments":
        need(user, "finance")
        months = [dict(name=r[0], value=r[1] / 100) for r in con.execute(
            "SELECT substr(date,1,7),sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 1", (a, b))]
        methods = [dict(name=r[0], count=r[1], sum=r[2] / 100) for r in con.execute(
            "SELECT (SELECT value FROM lists WHERE id=method_id),count(*),sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY method_id ORDER BY 3 DESC", (a, b))]
        debts = []
        for r in con.execute("""SELECT student_id,count(*) n,sum(amount-paid) s,min(due) d FROM v_invoices WHERE deleted_at IS NULL AND status='overdue'
                                GROUP BY student_id ORDER BY s DESC""").fetchall():
            n = con.execute(f"SELECT {ENTITIES['students']['label'].format(t='')} FROM students WHERE id=?", (r["student_id"],)).fetchone()[0]
            debts.append(dict(student_id=r["student_id"], name=n, count=r["n"], sum=r["s"] / 100, since=r["d"],
                              days=(date.today() - date.fromisoformat(r["d"])).days))
        return dict(months=months, methods=methods, debts=debts, total=round(sum(m["value"] for m in months), 2),
                    debt=round(sum(d["sum"] for d in debts), 2))
    raise Err("Звіт не знайдено", 404)


# ---------- налаштування ----------
def save_list(con, user, data, i=None):
    need_admin(user)
    old = con.execute("SELECT * FROM lists WHERE id=?", (i,)).fetchone() if i else None
    if i and not old:
        raise Err("Значення не знайдено", 404)
    lst = old["list"] if old else data.get("list")
    if lst not in LISTS:
        raise Err("Довідник не знайдено", 404)
    value = str(data.get("value", old["value"] if old else "")).strip()[:200]
    if not value:
        raise Err("Введіть назву")
    if con.execute("SELECT 1 FROM lists WHERE list=? AND fold(value)=fold(?) AND id IS NOT ?", (lst, value, i)).fetchone():
        raise Err("Таке значення вже є")
    active = int(bool(data.get("active", old["active"] if old else 1)))
    if old and old["code"] and not active:
        raise Err("Це значення потрібне програмі: його можна перейменувати, але не вимкнути")
    grp = data.get("grp", old["grp"] if old else None)
    if lst == "lead_status":
        grp = grp or "main"
        if grp not in ("main", "side", "campaign"):
            raise Err("Невідома воронка")
        if old and old["code"] and grp != old["grp"]:
            raise Err("Для цього статусу воронку змінити не можна")
    if old:
        con.execute("UPDATE lists SET value=?,active=?,grp=? WHERE id=?", (value, active, grp, i))
        if data.get("move") in (-1, 1):
            ids = [r["id"] for r in con.execute("SELECT id FROM lists WHERE list=? ORDER BY position,id", (lst,))]
            k = ids.index(i)
            j = k + data["move"]
            if 0 <= j < len(ids):
                ids[k], ids[j] = ids[j], ids[k]
            con.executemany("UPDATE lists SET position=? WHERE id=?", [(n, x) for n, x in enumerate(ids)])
    else:
        pos = con.execute("SELECT coalesce(max(position),0)+1 FROM lists WHERE list=?", (lst,)).fetchone()[0]
        i = con.execute("INSERT INTO lists(list,value,grp,position) VALUES(?,?,?,?)", (lst, value, grp, pos)).lastrowid
    if isinstance(data.get("pos"), int) and not isinstance(data["pos"], bool):
        ids = [r["id"] for r in con.execute("SELECT id FROM lists WHERE list=? ORDER BY position,id", (lst,)) if r["id"] != i]
        ids.insert(max(0, data["pos"] - 1), i)
        con.executemany("UPDATE lists SET position=? WHERE id=?", [(n, x) for n, x in enumerate(ids)])
    more = {}
    if "color" in data:
        more["color"] = data["color"] if re.fullmatch(r"#[0-9a-f]{6}", str(data["color"] or "")) else None
    if "descr" in data:
        more["descr"] = str(data["descr"] or "").strip()[:500] or None
    if "hours" in data:
        more["hours"] = clean(con, dict(type="number", label="Інтервал, годин", min=0, max=8760), data["hours"])
    if "user_id" in data:
        more["user_id"] = clean(con, dict(type="user", label="Менеджер"), data["user_id"])
    if more:
        con.execute(f"UPDATE lists SET {','.join(k + '=?' for k in more)} WHERE id=?", (*more.values(), i))
    audit(con, user, "довідник", "lists", i, {"значення": value})
    return i


STAFF = [dict(key=k, label=l, type=t, **x) for k, l, t, x in (
    ("phone", "Телефон", "phone", {}), ("email", "Ел. пошта", "email", {}), ("ext", "Внутрішній номер", "text", {}), ("post", "Посада", "text", {}),
    ("phone2", "Додатковий телефон", "phone", {}), ("patronymic", "По батькові", "text", {}), ("facebook", "Facebook", "text", {}), ("linkedin", "LinkedIn", "text", {}), ("telegram", "Telegram", "text", {}), ("viber", "Viber", "text", {}), ("whatsapp", "WhatsApp", "text", {}), ("discounts", "К-сть додаткових знижок на місяць", "number", dict(min=0, max=1000)), ("kids", "Діти", "text", {}), ("fired", "Дата звільнення", "date", {}), ("birth", "Дата народження", "date", {}), ("sex_id", "Стать", "list", dict(list="sex")), ("messengers", "Месенджери", "text", {}))]


def save_user(con, user, data, i=None):
    need_admin(user)
    old = con.execute("SELECT * FROM users WHERE id=?", (i,)).fetchone() if i else None
    if i and not old:
        raise Err("Користувача не знайдено", 404)
    g = lambda k: data.get(k, old[k] if old else None)
    login, name = str(g("login") or "").strip().lower(), str(g("name") or "").strip()
    if not re.fullmatch(r"[a-z0-9._@-]{3,60}", login):
        raise Err("Логін: від 3 символів, латинські літери, цифри, . _ @ -")
    if not name:
        raise Err("Введіть ім'я")
    role = con.execute("SELECT * FROM roles WHERE id=?", (g("role_id"),)).fetchone()
    if not role:
        raise Err("Виберіть роль")
    if con.execute("SELECT 1 FROM users WHERE login=? AND id IS NOT ?", (login, i)).fetchone():
        raise Err("Такий логін уже є")
    active = int(bool(data.get("active", old["active"] if old else 1)))
    if i == user["id"] and (not active or not role["is_admin"]):
        raise Err("Не можна вимкнути себе або зняти з себе права адміністратора")
    extra = {}
    for f in STAFF:
        if f["key"] in data:
            extra[f["key"]] = clean(con, f, data[f["key"]])
    pw = data.get("password")
    if pw or not old:
        pw = hash_pass(check_new_pass(pw))
    if old:
        con.execute("UPDATE users SET login=?,name=?,role_id=?,active=?,pass=? WHERE id=?", (login, name, role["id"], active, pw or old["pass"], i))
        if pw or not active:
            con.execute("DELETE FROM sessions WHERE user_id=?", (i,))
    else:
        i = con.execute("INSERT INTO users(login,name,role_id,active,pass) VALUES(?,?,?,?,?)", (login, name, role["id"], active, pw)).lastrowid
    if extra:
        con.execute(f"UPDATE users SET {','.join(k + '=?' for k in extra)} WHERE id=?", (*extra.values(), i))
    audit(con, user, "користувач", "users", i, {"логін": login, "роль": role["name"], "активний": active, "новий пароль": bool(pw)})
    return i


def save_role(con, user, i, perms):
    need_admin(user)
    r = con.execute("SELECT * FROM roles WHERE id=?", (i,)).fetchone()
    if not r:
        raise Err("Роль не знайдено", 404)
    if r["is_admin"]:
        raise Err("Права адміністратора не змінюються")
    if not isinstance(perms, dict) or set(perms) != set(PERMS) or any(
            v not in LEVELS or (v == "own" and k not in OWN_PERMS) for k, v in perms.items()):
        raise Err("Неправильні права")
    con.execute("UPDATE roles SET perms=? WHERE id=?", (json.dumps(perms), i))
    audit(con, user, "права ролі", "roles", i, {"роль": r["name"], **perms})
