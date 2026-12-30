"""Друга частина правил: сповіщення, чат, облік часу, файли, друк, голосування, цілі, тунелі, звіти."""
import base64
import csv
import io
import json
import re
import secrets
from datetime import date, datetime, timedelta

import core
from core import Err, need, now, scope, today
from schema import ENTITIES, GROUPS, PERMS

SYSTEM = dict(id=None, name="Програма", is_admin=1, perms={**dict.fromkeys(PERMS, "write"), "personal": "write", "settings": "write"})
MAX_FILE = 10 * 1024 * 1024
LIVE = "('signed','paid','done','overdue')"  # договори, що враховуються у звітах


# ---------- сповіщення ----------
NOTIFY_OK = [lambda con, uid, kind: True]  # особисті налаштування сповіщень, підставляє plus.py


def notify(con, uid, text, link=None, by=None):
    if uid and uid != by and NOTIFY_OK[0](con, uid, (link or "").split("/")[0]):
        con.execute("INSERT INTO notifications(user_id,text,link,at) VALUES(?,?,?,?)", (uid, text[:300], link, now()))


def after_task(con, user, i, old, new, diff):
    link, who = f"tasks/{i}", set()
    if "assignee_id" in diff:
        who.add(new["assignee_id"])
        notify(con, new["assignee_id"], f"Вам призначено завдання: {new['title']}", link, user["id"])
    if diff.get("watchers"):
        for u in set(json.loads(new["watchers"])) - set(json.loads((old or {}).get("watchers") or "[]")) - who:
            notify(con, u, f"Ви спостерігаєте за завданням: {new['title']}", link, user["id"])
    if old and "status_id" in diff and core.lcode(con, new["status_id"]) == "done":
        notify(con, old["created_by"], f"Завдання виконано: {new['title']}", link, user["id"])


def after_lead(con, user, i, old, new, diff):
    if "manager_id" in diff:
        notify(con, new["manager_id"], f"Вам передано ліда: {new['first_name']} {new.get('last_name') or ''}", f"leads/{i}", user["id"])


def after_announcement(con, user, i, old, new, diff):
    if not old:
        who = json.loads(new.get("who") or "[]")
        for r in con.execute("SELECT id FROM users WHERE active=1").fetchall():
            if who and r["id"] not in who:
                continue
            notify(con, r["id"], f"Оголошення: {new['title']}", f"announcements/{i}", user["id"])


def after_activity(con, user, name, row, text):
    who = {row.get("manager_id"), row.get("assignee_id"), row.get("created_by")} if name in ("tasks", "leads", "projects") else set()
    for u in who - {None}:
        notify(con, u, f"{user['name']}: новий запис у «{row['_label']}»", f"{name}/{row['id']}", user["id"])


core.AFTER.update(tasks=after_task, leads=after_lead, announcements=after_announcement, activity=after_activity)


def notifications(con, user, unread=False, before=0, kind="", a="", b=""):
    more, args = "", []
    if a:
        more, args = more + " AND date(at)>=?", args + [core.parse_date(a)]
    if b:
        more, args = more + " AND date(at)<=?", args + [core.parse_date(b)]
    if kind:
        more, args = more + " AND (link=? OR link LIKE ?)", args + [kind, re.sub(r"[^a-z_]", "", kind) + "/%"]
    return [dict(r) for r in con.execute(f"SELECT * FROM notifications WHERE user_id=? {'AND read_at IS NULL' if unread else ''}{more} AND (?=0 OR id<?) ORDER BY id DESC LIMIT 50", (user["id"], *args, before, before))]


def poll(con, user):
    """Лічильники для меню й шапки."""
    one = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    u, p, out = user["id"], user["perms"], {}
    out["bell"] = one("SELECT count(*) FROM notifications WHERE user_id=? AND read_at IS NULL", u)
    out["chat"] = one("""SELECT count(*) FROM messages m WHERE m.from_id<>? AND (m.to_id IN (0,?) OR m.to_id IN (SELECT -id FROM chat_groups g WHERE deleted_at IS NULL
        AND (created_by=? OR EXISTS(SELECT 1 FROM json_each(g.members) WHERE value=?)))) AND m.id>coalesce((SELECT last_id FROM chat_reads r
        WHERE r.user_id=? AND r.peer=CASE WHEN m.to_id<=0 THEN m.to_id ELSE m.from_id END),0)""", u, u, u, u, u)
    out["todo"] = one("SELECT count(*) FROM todo WHERE deleted_at IS NULL AND coalesce(user_id,created_by)=? AND coalesce(done,0)=0", u)
    out["reminders"] = one("SELECT count(*) FROM reminders WHERE deleted_at IS NULL AND user_id=? AND coalesce(done,0)=0 AND at<=?", u, now())
    if p["leads"] != "none":
        w, a = scope(user, "leads")
        out["qualify"] = one(f"SELECT count(*) FROM leads t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND s.code='qualify' AND {w}", *a)
    if p["tasks"] != "none":
        out["tasks"] = one("SELECT count(*) FROM tasks t JOIN lists s ON s.id=t.status_id WHERE t.deleted_at IS NULL AND coalesce(s.code,'')<>'done' AND t.assignee_id=?", u)
    r = con.execute("SELECT e.id,e.start,e.task_id,t.title FROM time_entries e LEFT JOIN tasks t ON t.id=e.task_id WHERE e.user_id=? AND e.end IS NULL", (u,)).fetchone()
    out["timer"] = dict(r, seconds=max(0, int((datetime.now() - datetime.fromisoformat(r["start"])).total_seconds()))) if r else None
    return out


# ---------- перевірки нових розділів ----------
def period_rule(a, b):
    def rule(con, old, new, vals):
        if new.get(a) and new.get(b) and new[b] < new[a]:
            raise Err("Кінцева дата раніше за початкову")
    return rule


def rule_survey(con, old, new, vals):
    period_rule("start", "end")(con, old, new, vals)
    if len(survey_options(new)) < 2:
        raise Err("Додайте щонайменше два варіанти, кожен з нового рядка")
    if old and (new["options"] != old["options"] or new.get("anonymous") != old.get("anonymous")) and con.execute(
            "SELECT 1 FROM votes WHERE survey_id=?", (old["id"],)).fetchone():
        raise Err("Уже є голоси, тому варіанти й анонімність змінити не можна")


def rule_department(con, old, new, vals):
    seen, p = {old["id"]} if old else set(), new.get("parent_id")
    while p:
        if p in seen:
            raise Err("Підрозділ не може підпорядковуватися сам собі")
        seen.add(p)
        r = con.execute("SELECT parent_id FROM departments WHERE id=?", (p,)).fetchone()
        p = r and r["parent_id"]


def rule_tunnel(con, old, new, vals):
    if new["from_id"] == new["to_id"]:
        raise Err("Статуси мають бути різними")
    if core.lcode(con, new["to_id"]) == "refused":
        raise Err("У «Відмову» автоматично переводити не можна: для неї потрібна причина")


def rule_reminder(con, old, new, vals):
    if old and new["at"] != old["at"]:
        vals["sent"] = 0


def rule_waybill(con, old, new, vals):
    if new.get("invoice_id") and con.execute("SELECT student_id FROM invoices WHERE id=?", (new["invoice_id"],)).fetchone()[0] != new["student_id"]:
        raise Err("Рахунок належить іншому учню")


core.RULES.update(proposals=period_rule("date", "open_till"), projects=period_rule("start", "due"), goals=period_rule("start", "end"),
                  orders=period_rule("start", "end"), surveys=rule_survey, departments=rule_department, tunnels=rule_tunnel,
                  reminders=rule_reminder, waybills=rule_waybill)


# ---------- голосування, проєкти, цілі ----------
def survey_options(s):
    return [x.strip() for x in s["options"].splitlines() if x.strip()]


def survey_card(con, user, s):
    votes = con.execute("SELECT v.option,v.user_id,u.name FROM votes v JOIN users u ON u.id=v.user_id WHERE survey_id=?", (s["id"],)).fetchall()
    who = json.loads(s["voters"]) if isinstance(s["voters"], str) else s["voters"] or []
    return dict(open=s["start"] <= today() and (not s["end"] or s["end"] >= today()) and not s["closed"] and (not who or user["id"] in who),
                mine=next((v["option"] for v in votes if v["user_id"] == user["id"]), None),
                results=[dict(name=o, value=sum(v["option"] == n for v in votes), who=[] if s["anonymous"] else [v["name"] for v in votes if v["option"] == n])
                         for n, o in enumerate(survey_options(s))])


def vote(con, user, i, n):
    s = core.raw(con, user, "surveys", i)
    c = survey_card(con, user, s)
    if not c["open"]:
        raise Err("Голосування зараз закрите")
    if not isinstance(n, int) or not 0 <= n < len(c["results"]):
        raise Err("Виберіть варіант")
    con.execute("INSERT INTO votes VALUES(?,?,?,?) ON CONFLICT DO UPDATE SET option=excluded.option,at=excluded.at", (i, user["id"], n, now()))


def project_progress(con, r):
    a, b = con.execute("SELECT count(*),sum(coalesce(s.code,'')='done') FROM tasks t JOIN lists s ON s.id=t.status_id WHERE t.project_id=? AND t.deleted_at IS NULL", (r["id"],)).fetchone()
    return dict(progress=r["by_hand"] if r.get("by_hand") is not None else round(100 * b / a) if a else 0)


def goal_progress(con, r):
    m, a = r["manager_id"], [r["start"], r["end"]]
    if m:
        a.append(m)

    def f(col):
        t = col.split(".")[0] + "." if "." in col else ""
        s = f" AND {col}=?" if m else ""
        if r["kind"] in ("contracts", "contract_sum", "paid") and r.get("ctype_id"):
            s += f" AND {t}type_id={int(r['ctype_id'])}"
        if r.get("tag_id"):
            s += f" AND EXISTS(SELECT 1 FROM json_each({t}tags) WHERE value={int(r['tag_id'])})"
        return s
    v = con.execute({
        "leads": "SELECT count(*) FROM leads WHERE deleted_at IS NULL AND date(created_at) BETWEEN ? AND ?" + f("manager_id"),
        "converted": "SELECT count(*) FROM leads WHERE deleted_at IS NULL AND student_id IS NOT NULL AND date(created_at) BETWEEN ? AND ?" + f("manager_id"),
        "contracts": f"SELECT count(*) FROM contracts c JOIN lists s ON s.id=c.status_id WHERE deleted_at IS NULL AND s.code IN {LIVE} AND c.date BETWEEN ? AND ?" + f("c.manager_id"),
        "contract_sum": f"SELECT sum(total)/100 FROM contracts c JOIN lists s ON s.id=c.status_id WHERE deleted_at IS NULL AND s.code IN {LIVE} AND c.date BETWEEN ? AND ?" + f("c.manager_id"),
        "paid": "SELECT sum(p.amount)/100 FROM v_payments p LEFT JOIN contracts c ON c.id=p.contract_id WHERE p.deleted_at IS NULL AND p.date BETWEEN ? AND ?" + f("c.manager_id"),
    }[r["kind"]], a).fetchone()[0] or 0
    return dict(done=v, percent=round(100 * v / r["target"]))


core.EXTEND["surveys"] = survey_card
core.EXTEND["tasks"] = lambda con, user, t: dict(time=[dict(r) for r in con.execute(
    "SELECT * FROM time_entries WHERE task_id=? ORDER BY id DESC LIMIT 100", (t["id"],))])
core.PY.update(projects=project_progress, goals=goal_progress)


# ---------- чат ----------
def chat_member(con, user, gid):
    if not con.execute("SELECT 1 FROM chat_groups g WHERE id=? AND deleted_at IS NULL AND (created_by=? OR EXISTS(SELECT 1 FROM json_each(g.members) WHERE value=?))",
                       (gid, user["id"], user["id"])).fetchone():
        raise Err("Групу не знайдено", 404)


def chat_peers(con, user):
    out, u = [], user["id"]
    for pid, name in [(0, "Загальний чат")] + [(r["id"], r["name"]) for r in con.execute(
            """SELECT -id id,title name FROM chat_groups g WHERE deleted_at IS NULL AND (created_by=? OR EXISTS(SELECT 1 FROM json_each(g.members) WHERE value=?))
               UNION ALL SELECT id,name FROM (SELECT id,name FROM users WHERE active=1 AND id<>? ORDER BY name COLLATE uk)""", (u, u, u)).fetchall()]:
        cond, a = (f"to_id={int(pid)}", []) if pid <= 0 else ("to_id=? AND from_id=?", [u, pid])
        n = con.execute(f"SELECT count(*) FROM messages WHERE {cond} AND from_id<>? AND id>coalesce((SELECT last_id FROM chat_reads WHERE user_id=? AND peer=?),0)",
                        (*a, u, u, pid)).fetchone()[0]
        out.append(dict(id=pid, name=name, unread=n))
    return out


def chat_read(con, user, peer):
    u = user["id"]
    if peer < 0:
        chat_member(con, user, -peer)
    cond, a = (f"to_id={int(peer)}", ()) if peer <= 0 else ("(to_id=? AND from_id=?) OR (to_id=? AND from_id=?)", (u, peer, peer, u))
    return [dict(r) for r in con.execute(f"SELECT * FROM messages WHERE {cond} ORDER BY id DESC LIMIT 200", a)][::-1]


def chat_send(con, user, peer, text):
    text = str(text or "").strip()[:4000]
    if not text:
        raise Err("Напишіть повідомлення")
    if peer < 0:
        chat_member(con, user, -peer)
    if peer > 0 and not con.execute("SELECT 1 FROM users WHERE id=? AND active=1", (peer,)).fetchone():
        raise Err("Співробітника не знайдено", 404)
    con.execute("INSERT INTO messages(from_id,to_id,text,at) VALUES(?,?,?,?)", (user["id"], peer, text, now()))


def chat_seen(con, user, peer):
    last = max([m["id"] for m in chat_read(con, user, peer)], default=0)
    con.execute("INSERT INTO chat_reads VALUES(?,?,?) ON CONFLICT DO UPDATE SET last_id=max(last_id,excluded.last_id)", (user["id"], peer, last))


# ---------- облік часу ----------
def timer_start(con, user, data):
    if core.CFG[0](con).get("timer_switch"):  # Конфігурація: новий таймер зупиняє попередній
        con.execute("UPDATE time_entries SET end=? WHERE user_id=? AND end IS NULL", (now(), user["id"]))
    if con.execute("SELECT 1 FROM time_entries WHERE user_id=? AND end IS NULL", (user["id"],)).fetchone():
        raise Err("Таймер уже працює")
    t = data.get("task_id")
    if t:
        core.raw(con, user, "tasks", int(t))
    con.execute("INSERT INTO time_entries(user_id,task_id,start,note) VALUES(?,?,?,?)", (user["id"], t or None, now(), str(data.get("note") or "")[:500]))


def timer_stop(con, user, data):
    n = con.execute("UPDATE time_entries SET end=?,note=coalesce(nullif(?,''),note) WHERE user_id=? AND end IS NULL",
                    (now(), str(data.get("note") or "")[:500], user["id"])).rowcount
    if not n:
        raise Err("Таймер не запущено")


def time_list(con, user, a, b, everyone):
    core.parse_date(a), core.parse_date(b)
    if everyone:
        core.need_admin(user)
    lab = lambda n, c: f"(SELECT {ENTITIES[n]['label'].format(t='z.')} FROM {n} z WHERE z.id=t.{c})" if user["perms"][ENTITIES[n]["perm"]] != "none" else "NULL"
    return [dict(r) for r in con.execute(f"""SELECT e.*,t.title,t.student_id,t.project_id,{lab('students', 'student_id')} student,{lab('projects', 'project_id')} project,round((julianday(coalesce(e.end,?))-julianday(e.start))*24,2) hours FROM time_entries e
        LEFT JOIN tasks t ON t.id=e.task_id WHERE date(e.start) BETWEEN ? AND ? {'' if everyone else 'AND e.user_id=?'} ORDER BY e.id DESC LIMIT 1000""",
        (now(), a, b, *(() if everyone else (user["id"],))))]


# ---------- файли ----------
def file_access(con, user, ent, i, write=False):
    if ent:
        need(user, core.entity(ent)["perm"], write)
        core.raw(con, user, ent, i)
    else:
        need(user, "company", write)


def file_add(con, user, folder, data):
    ent, i = data.get("entity") or None, data.get("entity_id")
    file_access(con, user, ent, i, True)
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", str(data.get("name") or "")).strip(". ")[-150:]
    if not name:
        raise Err("Файл без назви")
    try:
        blob = base64.b64decode(data.get("data") or "", validate=True)
    except ValueError:
        raise Err("Файл пошкоджено") from None
    if not blob:
        raise Err("Файл порожній")
    if len(blob) > MAX_FILE:
        raise Err("Файл більший за 10 МБ")
    folder.mkdir(parents=True, exist_ok=True)
    stored = secrets.token_hex(16)
    (folder / stored).write_bytes(blob)
    n = con.execute("INSERT INTO files(entity,entity_id,name,size,stored,created_at,created_by) VALUES(?,?,?,?,?,?,?)",
                    (ent, i if ent else None, name, len(blob), stored, now(), user["id"])).lastrowid
    core.audit(con, user, "файл додано", ent, i, {"файл": name})
    return n


def file_row(con, user, i, write=False):
    r = con.execute("SELECT * FROM files WHERE id=? AND deleted_at IS NULL", (i,)).fetchone()
    if not r:
        raise Err("Файл не знайдено", 404)
    file_access(con, user, r["entity"], r["entity_id"], write)
    return r


def file_list(con, user):
    """Файли компанії та файли записів, які користувач має право бачити."""
    out = []
    for r in con.execute("SELECT id,entity,entity_id,name,size,created_at,created_by FROM files WHERE deleted_at IS NULL ORDER BY id DESC LIMIT 500").fetchall():
        try:
            file_access(con, user, r["entity"], r["entity_id"])
            out.append(dict(r))
        except Err:
            pass
    return out


# ---------- значення текстом: вивантаження й друк ----------
def text_value(con, f, r):
    v = r.get(f["key"])
    if v is None or v == "" or v == []:
        return ""
    t = f["type"]
    if t == "money":
        return f"{v:,.2f}".replace(",", " ").replace(".", ",")
    if t == "date":
        return f"{v[8:10]}.{v[5:7]}.{v[:4]}"
    if t == "datetime":
        return f"{v[8:10]}.{v[5:7]}.{v[:4]} {v[11:]}"
    if t == "bool":
        return "Так" if v else "Ні"
    if t == "list":
        return core.lval(con, v)
    if t == "multi":
        return ", ".join(core.lval(con, x) for x in v)
    if t in ("user", "users"):
        ids = [v] if t == "user" else v
        return ", ".join((con.execute("SELECT name FROM users WHERE id=?", (x,)).fetchone() or [""])[0] for x in ids)
    if t == "ref":
        return r.get(f["key"] + "_label") or ""
    if t == "choice":
        return f["choices"].get(v, "")
    if t == "items":
        return "; ".join(f"{i['n']} x {i['q']:g}" for i in v)
    if t == "secret":
        return "приховано"
    if t == "questions":
        return "; ".join(i["q"] for i in v)
    if t == "checklist":
        return "; ".join(("[x] " if i["d"] else "[ ] ") + i["t"] for i in v)
    return str(v)


def export_csv(con, user, name, q, filters, sort, desc):
    e = core.entity(name)
    rows = core.list_rows(con, user, name, q, filters, sort, desc, 1, 50000, cap=50000)["rows"]
    fields = [f for f in core.all_fields(e) if core.visible(user, f)]
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    fields = [f for f in fields if f["key"] != "created_at"]
    w.writerow(["ID"] + [f["label"] for f in fields] + ["Створено"])
    # апостроф перед = + - @ не дає Excel сприйняти чужий текст як формулу
    safe = lambda f, s: "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") and f["type"] not in ("money", "number", "phone") else s
    for r in rows:
        w.writerow([r["id"]] + [safe(f, text_value(con, f, r)) for f in fields] + [r["created_at"]])
    core.audit(con, user, "вивантаження", name, None, {"рядків": len(rows)})
    return ("\ufeff" + out.getvalue()).encode()


def print_doc(con, user, name, i, tid=None):
    row = core.get(con, user, name, i)
    tpl = con.execute("SELECT id,title,body FROM templates WHERE kind=? AND deleted_at IS NULL ORDER BY id", (name,)).fetchall()
    if not tpl:
        raise Err("Для цього розділу немає шаблонів. Додайте їх у «Шаблони документів»")
    t = next((x for x in tpl if x["id"] == tid), tpl[0])
    norm = lambda s: re.sub(r",\s*(грн|%)$", "", s).strip().casefold()
    index = lambda fs: {norm(f[k]): f for k in ("was", "label") for f in fs if k in f and core.visible(user, f)}  # шаблони розуміють і попередні назви полів
    fields = index(core.all_fields(core.entity(name)))
    kept = None if tid or user["perms"]["students"] == "none" else con.execute("SELECT body,at FROM doc_texts WHERE entity=? AND entity_id=?", (name, i)).fetchone()
    cache = {}

    def value(m):
        a, _, b = m.group(1).partition(":")
        f = fields.get(norm(a))
        if norm(m.group(1)) == "сьогодні":
            return f"{date.today():%d.%m.%Y}"
        if norm(a) == "компанія" and b:
            key = dict(назва="company", iban="iban", єдрпоу="edrpou", мфо="mfo", підписант="signer", адреса="address", телефон="phone").get(norm(b))
            return str(core.CFG[0](con).get(key) or "") or "________"
        if norm(a) == "позиції":
            return "\n{{ПОЗИЦІЇ}}\n"
        if not f:
            return "________"
        if not b:
            return text_value(con, f, row) or "________"
        if f["type"] == "list" and f["list"] == "company":
            c = con.execute("SELECT * FROM companies WHERE company_id=? AND deleted_at IS NULL", (row.get(f["key"]),)).fetchone()
            g = next((x for x in ENTITIES["companies"]["fields"] if norm(x["label"]) == norm(b)), None)
            return (text_value(con, g, dict(c)) if c and g else "") or "________"
        if f["type"] != "ref" or not row.get(f["key"]) or user["perms"][ENTITIES[f["ref"]]["perm"]] == "none":
            return "________"
        if f["key"] not in cache:
            try:
                cache[f["key"]] = core.present(con, f["ref"], [core.raw(con, user, f["ref"], row[f["key"]])], user)[0]
            except Err:
                cache[f["key"]] = {}
        g = index(core.all_fields(ENTITIES[f["ref"]])).get(norm(b))
        return (text_value(con, g, cache[f["key"]]) if g else "") or "________"

    items = row.get("items") or []
    total = next((f["target"] for f in core.entity(name)["fields"] if f["type"] == "items"), None)
    stale = kept and con.execute("SELECT 1 FROM audit WHERE entity=? AND entity_id=? AND action='зміна' AND at>?", (name, i, kept["at"])).fetchone()
    return dict(blocks=json.loads(kept["body"]) if kept else None, stale=bool(stale), title=row["_label"], text=re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", value, t["body"]), items=items, total=row.get(total) if total else None,
                templates=[dict(id=x["id"], title=x["title"]) for x in tpl], template=t["id"])


# ---------- пошук і масові дії ----------
def search(con, user, q):
    if len(q.strip()) < 2:
        return []
    out = []
    for n in ("students", "leads", "parents", "contracts", "invoices", "proposals", "tasks", "projects", "articles"):
        if user["perms"][ENTITIES[n]["perm"]] != "none":
            out += [dict(entity=n, id=r["id"], label=r["_label"], hint=r.get("student_id_label") or r.get("phone") or "")
                    for r in core.list_rows(con, user, n, q=q, size=5)["rows"]]
    return out


def bulk_one(con, user, name, data, i):
    if data.get("delete"):
        return core.delete(con, user, name, i)
    if data.get("act") and name == "invoices":
        return core.invoice_state(con, user, i, "issue" if data["act"] == "issue" else "cancel")
    vals, row = dict(data.get("set") or {}), core.raw(con, user, name, i)
    kinds = {f["key"]: f["type"] for f in core.entity(name)["fields"]}
    for op in ("add", "remove"):
        for k, ids in (data.get(op) or {}).items():
            if kinds.get(k) not in ("multi", "users") or not isinstance(ids, list):
                raise Err("Неправильна дія")
            cur = set(vals.get(k) or json.loads(row[k] or "[]"))
            vals[k] = sorted(cur | set(ids) if op == "add" else cur - set(ids))
    if data.get("pct") is not None:
        if name not in ("prices", "products") or not isinstance(data["pct"], (int, float)) or not -99 <= data["pct"] <= 1000 or not data["pct"]:
            raise Err("Вкажіть відсоток від -99 до 1000")
        vals["price"] = str(round((row["price"] or 0) * (100 + data["pct"]) / 100) / 100)
    core.save(con, user, name, vals, i)
    if name == "leads" and data.get("student"):  # прив'язати ліда до наявного учня
        core.raw(con, user, "students", data["student"])
        con.execute("UPDATE leads SET student_id=? WHERE id=?", (data["student"], i))
        core.audit(con, user, "Прив'язано до учня", "leads", i, dict(student_id=[row["student_id"], data["student"]]))
    if name == "leads" and vals.get("manager_id"):  # разом із лідом передаються його пропозиції, нагадування й завдання
        also = data.get("cascade") or []
        if "reminders" in also:
            con.execute("UPDATE reminders SET user_id=? WHERE deleted_at IS NULL AND lead_id=?", (vals["manager_id"], i))
        for ent, field in (("proposals", "manager_id"), ("tasks", "assignee_id")):
            if ent in also:
                core.need(user, ENTITIES[ent]["perm"], True)
                for r in con.execute(f"SELECT id FROM {ent} WHERE deleted_at IS NULL AND lead_id=?", (i,)).fetchall():
                    core.save(con, user, ent, {field: vals["manager_id"]}, r["id"])
    if name == "projects" and data.get("tasks_done"):
        core.need(user, "tasks", True)
        done = core.lid(con, "task_status", "done")
        for r in con.execute("SELECT id FROM tasks WHERE deleted_at IS NULL AND project_id=? AND status_id<>?", (i, done)).fetchall():
            core.save(con, user, "tasks", dict(status_id=done), r["id"])
        con.execute("UPDATE time_entries SET end=? WHERE end IS NULL AND task_id IN (SELECT id FROM tasks WHERE project_id=?)", (now(), i))
    if data.get("notify") and name == "projects":
        for u in {row["manager_id"], *json.loads(row["members"] or "[]")} - {None}:
            notify(con, u, f"Статус проєкту «{row['title']}»: {core.lval(con, vals.get('status_id'))}", f"projects/{i}", user["id"])


def bulk(con, user, name, data):
    ids = data.get("ids")
    if not isinstance(ids, list) or not 0 < len(ids) <= 500 or not all(isinstance(i, int) for i in ids):
        raise Err("Виберіть записи")
    for i in ids:
        try:
            bulk_one(con, user, name, data, i)
        except Err as e:
            raise Err(f"Нічого не змінено. Запис № {i}: {e}", e.code) from None


# ---------- фонові дії раз на хвилину ----------
def tick(con):
    for r in con.execute("SELECT * FROM reminders WHERE deleted_at IS NULL AND coalesce(sent,0)=0 AND coalesce(done,0)=0 AND datetime(at,'-'||coalesce(before,'0')||' minutes')<=?", (now(),)).fetchall():
        notify(con, r["user_id"], f"Нагадування: {r['title']}", f"reminders/{r['id']}")
        con.execute("UPDATE reminders SET sent=1 WHERE id=?", (r["id"],))
    moved = set()
    for t in con.execute("SELECT * FROM tunnels WHERE deleted_at IS NULL AND active=1 ORDER BY id").fetchall():
        edge = (datetime.now() - timedelta(hours=t["hours"])).strftime("%Y-%m-%d %H:%M:%S")
        for l in con.execute("""SELECT id,manager_id,status_id FROM leads l WHERE deleted_at IS NULL AND status_id=?
                AND (SELECT max(at) FROM lead_stages g WHERE g.lead_id=l.id)<=?""", (t["from_id"], edge)).fetchall():
            if l["id"] in moved:
                continue
            moved.add(l["id"])
            con.execute("UPDATE leads SET status_id=? WHERE id=?", (t["to_id"], l["id"]))
            con.execute("INSERT INTO lead_stages(lead_id,status_id,at) VALUES(?,?,?)", (l["id"], t["to_id"], now()))
            core.log(con, SYSTEM, "leads", l["id"], "status", f"{core.lval(con, t['from_id'])} → {core.lval(con, t['to_id'])} (тунель «{t['title']}»)")
            notify(con, l["manager_id"], f"Тунель «{t['title']}» змінив статус ліда", f"leads/{l['id']}")


# ---------- додаткові віджети огляду ----------
def widgets(con, user):
    p, out, d = user["perms"], {}, date.today()
    if p["leads"] != "none":
        w, a = scope(user, "leads")
        out["weeks"] = core.lead_weeks(con, w, a, (d - timedelta(83)).isoformat(), d.isoformat())
        out["funnel"] = [dict(name=r[0], value=r[1]) for r in con.execute(f"""SELECT s.value,(SELECT count(*) FROM leads t WHERE t.status_id=s.id AND t.deleted_at IS NULL AND {w})
            FROM lists s WHERE s.list='lead_status' AND s.grp='main' AND s.active=1 ORDER BY s.position""", a)]
    if p["finance"] != "none":
        out["invoices"] = {r[0]: [r[1], r[2] / 100] for r in con.execute("SELECT status,count(*),sum(amount-paid) FROM v_invoices WHERE deleted_at IS NULL GROUP BY 1")}
    if p["students"] != "none":
        out["birthdays"] = birthdays(con, user, None)[:8]
    if p["company"] != "none":
        out["announcements"] = core.list_rows(con, user, "announcements", sort="date", size=3)["rows"]
    if p["goals"] != "none":
        out["goals"] = [g for g in core.list_rows(con, user, "goals", sort="end", size=50)["rows"] if g["start"] <= today() <= g["end"]][:5]
    out["reminders_own"] = core.list_rows(con, user, "reminders", filters=dict(done="0"), sort="at", desc=False, size=6)["rows"]
    if user["is_admin"]:
        out["activity"] = [dict(r) for r in con.execute("SELECT at,user_id,action,entity,entity_id FROM audit ORDER BY id DESC LIMIT 8")]
    return out


def birthdays(con, user, month):
    need(user, "students")
    d, out = date.today(), []
    for ent, kind in (("students", "Учень"), ("parents", "Батьки"), ("staff", "Співробітник")):
        for r in con.execute("SELECT id,birth,name n FROM users WHERE active=1 AND birth IS NOT NULL" if ent == "staff" else
                             f"SELECT id,birth,{ENTITIES[ent]['label'].format(t='')} n FROM {ent} WHERE deleted_at IS NULL AND birth IS NOT NULL").fetchall():
            m, day = int(r["birth"][5:7]), int(r["birth"][8:])
            if month and m != month:
                continue
            nxt = None
            for y in (d.year, d.year + 1):
                x = date(y, m, day if (m, day) != (2, 29) or y % 4 == 0 else 28)
                if x >= d:
                    nxt = x
                    break
            left = (nxt - d).days
            if month or left <= 30:
                out.append(dict(entity=ent, kind=kind, id=r["id"], name=r["n"], birth=r["birth"], next=nxt.isoformat(), left=left, age=nxt.year - int(r["birth"][:4])))
    return sorted(out, key=lambda x: (x["birth"][5:], x["name"]) if month else (x["left"], x["name"]))


# ---------- звіти ----------
def rep_multi(c):
    st = c.q("SELECT id,value FROM lists WHERE list='lead_status' AND active=1 ORDER BY position")
    rows = []
    for t in c.q("SELECT id,value FROM lists WHERE list='lead_type' ORDER BY position") + [dict(id=None, value="Не вказано")]:
        n = [c.one(f"SELECT count(*) FROM leads t WHERE {c.lw} AND t.type_id IS ? AND t.status_id=?", *c.la, t["id"], s["id"]) for s in st]
        if sum(n):
            rows.append([t["value"], sum(n), *n])
    return [dict(title="Ліди за інтересами та статусами", heads=["Інтерес", "Усього"] + [s["value"] for s in st], rows=rows)]


def rep_leads(c):
    won = "sum(t.student_id IS NOT NULL OR s.code IN ('won','campaign_won'))"
    out = []
    for title, col, name in (("За відповідальними", "manager_id", "(SELECT name FROM users WHERE id=t.manager_id)"), ("За джерелами", "source_id", "(SELECT value FROM lists WHERE id=t.source_id)"),
                             ("За школами", "location_id", "(SELECT value FROM lists WHERE id=t.location_id)"), ("За інтересами", "type_id", "(SELECT value FROM lists WHERE id=t.type_id)")):
        out.append(dict(title=title, heads=[title[3:].capitalize(), "Лідів", "Стали учнями або оплатили", "Відмови", "Конверсія, %"], rows=[
            [r[0] or "Не вказано", r[1], r[2], r[3], round(100 * r[2] / r[1])] for r in c.q(
                f"SELECT {name},count(*),{won},sum(coalesce(s.code,'')='refused') FROM leads t JOIN lists s ON s.id=t.status_id WHERE {c.lw} GROUP BY t.{col} ORDER BY 2 DESC", *c.la)]))
    return out


def rep_campaign(c):
    st = c.q("SELECT value,(SELECT count(*) FROM leads t WHERE t.status_id=s.id AND " + c.lw + ") n FROM lists s WHERE list='lead_status' AND grp='campaign' ORDER BY position", *c.la)
    return [dict(title="Передпідписна кампанія: ліди за статусами", kind="bars", rows=[[r[0], r[1]] for r in st])]


def rep_perspective(c):
    rows = c.q(f"""SELECT s.value,count(*),sum(coalesce(t.amount,0)),sum(t.next_date IS NOT NULL),sum(t.next_date<'{today()}') FROM leads t JOIN lists s ON s.id=t.status_id
        WHERE {c.lw} AND coalesce(s.code,'') NOT IN ('won','refused','campaign_won') GROUP BY s.id ORDER BY s.position""", *c.la)
    return [dict(title="Ліди в роботі", heads=["Статус", "Лідів", "Очікувана сума, грн", "Із запланованим контактом", "Контакт прострочено"], rows=[[r[0], r[1], r[2] / 100, r[3], r[4]] for r in rows],
                 note="Очікувана сума береться з поля ліда «Сума пропозиції».")]


def rep_camps(c):
    return [dict(title="Договори на табори", heads=["Школа", "Договорів", "Сума, грн", "Оплачено, грн"], rows=[[r[0] or "Не вказано", r[1], r[2] / 100, r[3] / 100] for r in c.q(
        f"""SELECT (SELECT value FROM lists WHERE id=t.location_id),count(*),sum(total),sum(paid) FROM v_contracts t JOIN lists s ON s.id=t.status_id JOIN lists k ON k.id=t.type_id
        WHERE t.deleted_at IS NULL AND s.code IN {LIVE} AND k.value LIKE '%Таб%' AND t.date BETWEEN ? AND ? GROUP BY t.location_id ORDER BY 2 DESC""", c.a, c.b)])]


def rep_proposals(c):
    return [dict(title=t, heads=[h, "Пропозицій", "Сума, грн"], rows=[[r[0] or "Не вказано", r[1], r[2] / 100] for r in c.q(
        f"SELECT {n},count(*),sum(total) FROM proposals t WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 3 DESC", c.a, c.b)])
        for t, h, n in (("За статусами", "Статус", "(SELECT value FROM lists WHERE id=t.status_id)"), ("За менеджерами", "Менеджер", "(SELECT name FROM users WHERE id=t.manager_id)"))]


def item_sums(c):
    by = {}
    for table, cond in (("contracts", f"status_id IN (SELECT id FROM lists WHERE list='contract_status' AND code IN {LIVE})"), ("invoices", "state='issued' AND contract_id IS NULL")):
        for r in c.q(f"SELECT items FROM {table} WHERE deleted_at IS NULL AND items IS NOT NULL AND {cond} AND date BETWEEN ? AND ?", c.a, c.b):
            for i in json.loads(r[0]):
                g = by.setdefault(i["n"], [0, 0])
                g[0] += i["q"]
                g[1] += core.items_total([i])
    return sorted(by.items(), key=lambda x: -x[1][1])


def rep_items(c):
    rows = item_sums(c)
    total, acc, out = sum(v[1] for _, v in rows), 0, []
    for n, (q, s) in rows:
        cls = "A" if acc < .8 * total else "B" if acc < .95 * total else "C"
        acc += s
        out.append([n, round(q, 3), s / 100, round(100 * s / total, 1), cls])
    return [dict(title="Послуги за сумою (ABC)", heads=["Послуга", "Кількість", "Сума, грн", "Частка, %", "Група"], rows=out,
                 note="Враховано позиції діючих договорів і рахунків без договору. A: перші 80% суми, B: наступні 15%, C: решта. Знижка на весь договір не враховується.")]


def rep_income(c):
    inc = dict(tuple(r) for r in c.q("SELECT substr(date,1,7),sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1", c.a, c.b))
    exp = dict(tuple(r) for r in c.q("SELECT substr(date,1,7),sum(amount) FROM expenses WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1", c.a, c.b))
    rows = [[f"{m[5:]}.{m[:4]}", inc.get(m, 0) / 100, exp.get(m, 0) / 100, (inc.get(m, 0) - exp.get(m, 0)) / 100] for m in sorted(set(inc) | set(exp))]
    if rows:
        rows.append(["Разом", sum(inc.values()) / 100, sum(exp.values()) / 100, (sum(inc.values()) - sum(exp.values())) / 100])
    return [dict(title="Прибутки й витрати за місяцями", heads=["Місяць", "Надходження, грн", "Витрати, грн", "Різниця, грн"], rows=rows)]


def rep_expenses(c):
    g = lambda n: [[r[0] or "Не вказано", r[1] / 100] for r in c.q(f"SELECT {n},sum(amount) FROM expenses t WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 2 DESC", c.a, c.b)]
    return [dict(title="Витрати за категоріями, грн", kind="bars", money=True, rows=g("(SELECT value FROM lists WHERE id=t.cat_id)")),
            dict(title="Витрати за школами, грн", kind="bars", money=True, rows=g("(SELECT value FROM lists WHERE id=t.location_id)"))]


def rep_invoices(c):
    ch = next(f for f in ENTITIES["invoices"]["computed"] if f["key"] == "status")["choices"]
    return [dict(title="Створені рахунки за місяцями", heads=["Місяць", "Рахунків", "На суму, грн", "Оплачено, грн", "Залишок, грн"], rows=[
        [f"{r[0][5:]}.{r[0][:4]}", r[1], r[2] / 100, r[3] / 100, (r[2] - r[3]) / 100] for r in c.q(
            "SELECT substr(date,1,7),count(*),sum(amount),sum(paid) FROM v_invoices WHERE deleted_at IS NULL AND state='issued' AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 1", c.a, c.b)]),
        dict(title="За статусами", heads=["Статус", "Рахунків", "На суму, грн"], rows=[[ch[r[0]], r[1], r[2] / 100] for r in c.q(
            "SELECT status,count(*),sum(amount) FROM v_invoices WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 2 DESC", c.a, c.b)])]


def rep_romi(c):
    rows = []
    for s in c.q("SELECT id,value FROM lists WHERE list='lead_source' ORDER BY position") + [dict(id=None, value="Не вказано")]:
        leads, won = c.con.execute(f"SELECT count(*),sum(t.student_id IS NOT NULL) FROM leads t WHERE {c.lw} AND t.source_id IS ?", (*c.la, s["id"])).fetchone()
        cost = c.one("SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND in_romi=1 AND source_id IS ? AND date BETWEEN ? AND ?", s["id"], c.a, c.b)
        inc = c.one(f"SELECT sum(amount) FROM v_payments WHERE deleted_at IS NULL AND student_id IN (SELECT t.student_id FROM leads t WHERE {c.lw} AND t.source_id IS ? AND t.student_id IS NOT NULL)", *c.la, s["id"])
        if leads or cost:
            won = won or 0
            rows.append([s["value"], leads, won, cost / 100, round(cost / leads / 100, 2) if leads and cost else "", round(cost / won / 100, 2) if won and cost else "", inc / 100, f"{round(100 * (inc - cost) / cost)}%" if cost else ""])
    return [dict(title="Реклама за джерелами", heads=["Джерело", "Лідів", "Стали учнями", "Витрати, грн", "Ціна ліда, грн", "Ціна учня (CAC), грн", "Оплати цих учнів, грн", "ROMI"], rows=rows,
                 note="Беруться витрати з позначкою «Враховувати в рентабельності реклами», ліди за період і всі оплати учнів, створених із цих лідів.")]


def rep_ltv(c):
    n, s = c.con.execute("SELECT count(DISTINCT student_id),sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ?", (c.a, c.b)).fetchone()
    m = c.q("SELECT substr(date,1,7),count(DISTINCT student_id),sum(amount) FROM v_payments WHERE deleted_at IS NULL AND date BETWEEN ? AND ? GROUP BY 1 ORDER BY 1", c.a, c.b)
    an, al = c.con.execute("SELECT count(DISTINCT student_id),sum(amount) FROM v_payments WHERE deleted_at IS NULL").fetchone()
    return [dict(title="Дохід на учня", heads=["Показник", "Значення, грн"], rows=[["У середньому на учня за період", round((s or 0) / n / 100, 2) if n else 0], ["У середньому на учня за весь час (LTV)", round((al or 0) / an / 100, 2) if an else 0]]),
            dict(title="ARPU за місяцями", heads=["Місяць", "Учнів платили", "Оплачено, грн", "На учня, грн"], rows=[[f"{r[0][5:]}.{r[0][:4]}", r[1], r[2] / 100, round(r[2] / r[1] / 100, 2)] for r in m])]


def rep_groups(c):
    return [dict(title="Загальна сума за статусами учнів", heads=["Статус учня", "Учнів", "Договорів", "Сума договорів, грн", "Оплачено, грн"], rows=[[r[0] or "Не вказано", r[1], r[2], (r[3] or 0) / 100, (r[4] or 0) / 100] for r in c.q(
        f"""SELECT (SELECT value FROM lists WHERE id=st.status_id),count(DISTINCT st.id),count(k.id),sum(k.total),sum(k.paid) FROM students st LEFT JOIN
        (SELECT v.* FROM v_contracts v JOIN lists s ON s.id=v.status_id WHERE v.deleted_at IS NULL AND s.code IN {LIVE} AND v.date BETWEEN ? AND ?) k ON k.student_id=st.id
        WHERE st.deleted_at IS NULL GROUP BY st.status_id ORDER BY 4 DESC""", c.a, c.b)])]


def rep_calls(c):
    base = "FROM calls t WHERE deleted_at IS NULL AND date(at) BETWEEN ? AND ?"
    return [dict(title="За співробітниками", heads=["Співробітник", "Усього", "Вхідні", "Вихідні", "Пропущені", "Хвилин"], rows=[[r[0] or "Не вказано", *list(r)[1:]] for r in c.q(
        f"SELECT (SELECT name FROM users WHERE id=manager_id),count(*),sum(direction='in'),sum(direction='out'),sum(direction='missed'),sum(coalesce(minutes,0)) {base} GROUP BY 1 ORDER BY 2 DESC", c.a, c.b)]),
        dict(title="За результатами", kind="bars", rows=[[r[0] or "Не вказано", r[1]] for r in c.q(f"SELECT (SELECT value FROM lists WHERE id=result_id),count(*) {base} GROUP BY 1 ORDER BY 2 DESC", c.a, c.b)]),
        dict(title="Вхідні та пропущені за годинами", kind="bars", rows=[[f"{r[0]}:00", r[1]] for r in c.q(f"SELECT substr(at,12,2),count(*) {base} AND direction<>'out' GROUP BY 1 ORDER BY 1", c.a, c.b)])]


def rep_response(c):
    by = {}
    for r in c.q(f"""SELECT (SELECT name FROM users WHERE id=t.manager_id) n,(julianday(min(a.at))-julianday(t.created_at))*24 h FROM leads t LEFT JOIN activities a
            ON a.entity='leads' AND a.entity_id=t.id AND a.kind IN ('call','meeting','comment') AND a.at>=t.created_at WHERE {c.lw} GROUP BY t.id""", *c.la):
        by.setdefault(r["n"] or "Не призначено", []).append(r["h"])
    rows = []
    for n, h in sorted(by.items()):
        x = sorted(v for v in h if v is not None)
        rows.append([n, len(h), len(x), round(sum(x) / len(x), 1) if x else "", round(x[len(x) // 2], 1) if x else "", len(h) - len(x)])
    return [dict(title="Швидкість першої відповіді ліду", heads=["Відповідальний", "Лідів", "З відповіддю", "У середньому, год", "Медіана, год", "Без відповіді"], rows=rows,
                 note="Відповіддю вважається перший дзвінок, зустріч або коментар в історії ліда.")]


def rep_staff(c):
    q = lambda sql, u: c.one(sql, u, c.a, c.b)
    rows = []
    for u in c.q("SELECT id,name FROM users WHERE active=1 ORDER BY name COLLATE uk"):
        i = u["id"]
        rows.append([u["name"], q("SELECT count(*) FROM leads WHERE deleted_at IS NULL AND manager_id=? AND date(created_at) BETWEEN ? AND ?", i),
                     q("SELECT count(*) FROM activities WHERE user_id=? AND kind<>'status' AND date(at) BETWEEN ? AND ?", i),
                     q(f"SELECT count(*) FROM contracts t JOIN lists s ON s.id=t.status_id WHERE deleted_at IS NULL AND s.code IN {LIVE} AND manager_id=? AND date BETWEEN ? AND ?", i),
                     q(f"SELECT sum(total) FROM contracts t JOIN lists s ON s.id=t.status_id WHERE deleted_at IS NULL AND s.code IN {LIVE} AND manager_id=? AND date BETWEEN ? AND ?", i) / 100,
                     q("SELECT count(*) FROM tasks t JOIN lists s ON s.id=t.status_id WHERE deleted_at IS NULL AND s.code='done' AND assignee_id=? AND date(created_at) BETWEEN ? AND ?", i),
                     q("SELECT count(*) FROM audit WHERE user_id=? AND date(at) BETWEEN ? AND ?", i)])
    return [dict(title="Ефективність співробітників", heads=["Співробітник", "Нові ліди", "Дзвінки й зустрічі", "Договори", "Сума договорів, грн", "Виконані завдання", "Дій у програмі"], rows=rows)]


def rep_worktime(c):
    return [dict(title="Робочий час", heads=["Співробітник", "Записів", "Днів", "Годин"], rows=[list(r) for r in c.q(
        """SELECT (SELECT name FROM users WHERE id=user_id),count(*),count(DISTINCT date(start)),round(sum(julianday(end)-julianday(start))*24,1) FROM time_entries
        WHERE end IS NOT NULL AND date(start) BETWEEN ? AND ? GROUP BY user_id ORDER BY 4 DESC""", c.a, c.b)])]


def rep_tasks(c):
    st = c.q("SELECT id,value FROM lists WHERE list='task_status' ORDER BY position")
    rows = []
    for u in c.q("SELECT id,name FROM users ORDER BY name COLLATE uk") + [dict(id=None, name="Не призначено")]:
        n = [c.one("SELECT count(*) FROM tasks WHERE deleted_at IS NULL AND assignee_id IS ? AND status_id=? AND date(created_at) BETWEEN ? AND ?", u["id"], s["id"], c.a, c.b) for s in st]
        if sum(n):
            late = c.one("SELECT count(*) FROM tasks t JOIN lists s ON s.id=t.status_id WHERE deleted_at IS NULL AND assignee_id IS ? AND due<? AND coalesce(s.code,'')<>'done' AND date(created_at) BETWEEN ? AND ?", u["id"], today(), c.a, c.b)
            rows.append([u["name"], sum(n), *n, late])
    return [dict(title="Завдання за виконавцями", heads=["Виконавець", "Усього"] + [s["value"] for s in st] + ["Прострочено"], rows=rows)]


def rep_projects(c):
    rows = core.list_rows(c.con, c.user, "projects", size=1000)["rows"]
    return [dict(title="Проекти", heads=["Проект", "Статус", "Завдань", "Виконано, %", "Витрачено часу, год", "Витрати, грн"], rows=[
        [r["_label"], core.lval(c.con, r["status_id"]), c.one("SELECT count(*) FROM tasks WHERE deleted_at IS NULL AND project_id=?", r["id"]), r["progress"],
         round(c.one("SELECT sum(julianday(e.end)-julianday(e.start))*24 FROM time_entries e JOIN tasks t ON t.id=e.task_id WHERE t.project_id=? AND e.end IS NOT NULL", r["id"]), 1),
         c.one("SELECT sum(amount) FROM expenses WHERE deleted_at IS NULL AND project_id=?", r["id"]) / 100] for r in rows if not r["no_stats"]], note="Показано всі проєкти, період не враховується.")]


# код: (група, назва, функція, потрібні права). Функція None означає звіт із core.report
REPORTS = {
    "funnel": ("Продажі", "Воронка продажів", None, ["leads"]), "multi": ("Продажі", "Мультиворонка", rep_multi, ["leads"]),
    "leads": ("Продажі", "Ліди", rep_leads, ["leads"]), "campaign": ("Продажі", "Передпідписна кампанія", rep_campaign, ["leads"]),
    "perspective": ("Продажі", "Перспектива", rep_perspective, ["leads"]), "locations": ("Продажі", "Підсумки за школами", None, ["leads", "students", "contracts", "finance"]),
    "contracts": ("Продажі", "Нові договори", None, ["contracts"]), "camps": ("Продажі", "Табори", rep_camps, ["contracts"]),
    "proposals": ("Продажі", "Пропозиції", rep_proposals, ["proposals"]), "items": ("Продажі", "Послуги, ABC", rep_items, ["contracts", "finance"]),
    "payments": ("Фінанси", "Оплати й борги", None, ["finance"]), "income": ("Фінанси", "Прибутки й витрати", rep_income, ["finance", "expenses"]),
    "expenses": ("Фінанси", "Витрати", rep_expenses, ["expenses"]), "invoices": ("Фінанси", "Рахунки", rep_invoices, ["finance"]),
    "groups": ("Фінанси", "Суми за статусами учнів", rep_groups, ["students", "contracts", "finance"]),
    "romi": ("Рентабельність", "Реклама: CAC і ROMI", rep_romi, ["leads", "finance", "expenses"]), "ltv": ("Рентабельність", "Дохід на учня: LTV, ARPU", rep_ltv, ["finance"]),
    "calls": ("Комунікації", "Статистика дзвінків", rep_calls, ["calls"]), "response": ("Комунікації", "Швидкість відповіді ліду", rep_response, ["leads"]),
    "staff": ("Кадри", "Ефективність співробітників", rep_staff, ["admin"]), "worktime": ("Кадри", "Робочий час", rep_worktime, ["admin"]),
    "tasks": ("Проекти", "Завдання", rep_tasks, ["tasks"]), "projects": ("Проекти", "Проекти", rep_projects, ["projects", "expenses"]),
}


def report_allowed(user, key):
    if user["perms"]["reports"] == "none":
        return False
    own_ok = key in ("funnel", "multi", "leads", "campaign", "perspective", "response", "weekly", "lost", "utm", "heard")  # ці звіти самі обмежуються «своїми» лідами
    return all(user["is_admin"] if p == "admin" else user["perms"][p] in (("own", "read", "write") if own_ok else ("read", "write")) for p in REPORTS[key][3])


def report(con, user, name, a, b):
    if name not in REPORTS:
        raise Err("Звіт не знайдено", 404)
    if not report_allowed(user, name):
        raise Err("Недостатньо прав", 403)
    if not REPORTS[name][2]:
        return core.report(con, user, name, a, b)
    core.parse_date(a, "Період"), core.parse_date(b, "Період")
    if a > b:
        raise Err("Початок періоду пізніше за кінець")

    class C:
        pass
    c = C()
    c.con, c.user, c.a, c.b = con, user, a, b
    c.q = lambda sql, *x: con.execute(sql, x).fetchall()
    c.one = lambda sql, *x: con.execute(sql, x).fetchone()[0] or 0
    if user["perms"]["leads"] != "none":
        w, x = scope(user, "leads")
        c.lw, c.la = f"t.deleted_at IS NULL AND date(t.created_at) BETWEEN ? AND ? AND {w}", [a, b, *x]
    return dict(sections=REPORTS[name][2](c))
