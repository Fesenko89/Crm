"""Вебсервер СРМ. Запуск: python server.py  ->  http://localhost:8625
Приймає з'єднання з цього комп'ютера та локальної мережі."""
import hashlib
import ipaddress
import json
import secrets
import socket
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit

import core
import extra
import more
import plus
from core import Err
from schema import CUSTOM_OK, DATE_KEY, ENTITIES, LEVELS, LISTS, OWN_PERMS, PERMS, WITH_HISTORY

HERE = Path(__file__).resolve().parent
DB = HERE / "data" / "crm.db"
PORT = 8625
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/pages.js": ("pages.js", "text/javascript"), "/setup.js": ("setup.js", "text/javascript"),
          "/admin.js": ("admin.js", "text/javascript"), "/lead.js": ("lead.js", "text/javascript"), "/docs.js": ("docs.js", "text/javascript"), "/public.js": ("public.js", "text/javascript"), "/client": ("public.html", "text/html"),
          "/tools.js": ("tools.js", "text/javascript"), "/glass.css": ("glass.css", "text/css"), "/style.css": ("style.css", "text/css")}
FAILS = {}  # (адреса, логін) -> моменти невдалих спроб входу
DUMMY = core.hash_pass("немає такого користувача")


def host_ok(host, port):
    """Дозволено localhost, ім'я цього комп'ютера або IP-адресу; чужі домени відхиляються."""
    name, _, p = (host or "").lower().rpartition(":")
    if p != str(port):
        return False
    if name in ("localhost", socket.gethostname().lower()):
        return True
    try:
        return ipaddress.ip_address(name).is_private
    except ValueError:
        return False


def lan_ips():
    ips = {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    return sorted(i for i in ips if not i.startswith(("127.", "169.254.")))


def token_hash(t):
    return hashlib.sha256(t.encode()).hexdigest()


def meta(con, user):
    see = lambda fs: [f for f in fs if core.visible(user, f)]
    ents = {k: dict(title=e["title"], one=e["one"], perm=e["perm"], fields=see(e["fields"]), computed=e.get("computed", []), view=e.get("view", {}))
            for k, e in ENTITIES.items()}
    lists = {}
    for r in con.execute("SELECT * FROM lists ORDER BY position,id"):
        lists.setdefault(r["list"], []).append({k: r[k] for k in ("id", "value", "code", "grp", "active", "color", "hours", "user_id")})
    return dict(user={k: user[k] for k in ("id", "login", "name", "role", "is_admin", "perms")}, entities=ents, lists=lists,
                list_titles={k: v[0] for k, v in LISTS.items()}, perms=PERMS, levels=LEVELS, own_perms=OWN_PERMS, history=WITH_HISTORY, settings=more.settings(con) | dict(config=plus.cfg(con)), prefs=plus.prefs(con, user["id"]), dates=DATE_KEY, views={k: [[c, v[0], v[2] if len(v) > 2 else ""] for c, v in d.items() if len(v) < 4 or user["perms"][v[3]] != "none"] for k, d in plus.VIEWS.items()}, calendar=plus.CALENDAR, notify=plus.NOTIFY, can_import=plus.IMPORT if plus.may(con, user, "import_who") else [], can_export=plus.may(con, user, "export_who"), custom_ok=CUSTOM_OK, staff_fields=core.STAFF,
                type_statuses={r["type_id"]: json.loads(r["statuses"]) for r in con.execute("SELECT type_id,statuses FROM type_statuses WHERE deleted_at IS NULL")},
                reports=[dict(key=k, group=r[0], title=r[1]) for k, r in extra.REPORTS.items() if extra.report_allowed(user, k)],
                users=[dict(r) for r in con.execute("SELECT id,name,active FROM users ORDER BY name COLLATE uk")], today=core.today())


class Handler(BaseHTTPRequestHandler):
    server_version = "CRM"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *a):
        pass

    def handle(self):
        ip = self.client_address[0]
        self.server.seen_ip(ip)
        try:
            tls = self.connection.recv(1, socket.MSG_PEEK) == b"\x16"
        except OSError:
            return
        if tls:  # адресу відкрили через https, а сервер працює лише через http
            return self.server.seen_ip(ip, " через https: адресу треба відкрити з http://")
        super().handle()

    def reply(self, code, body, ctype="application/json", headers=()):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for h in headers:
            self.send_header(*h)
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        con = None
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > (15_000_000 if self.path == "/api/files" else 2_000_000):
                self.close_connection = True
                raise Err("Завеликий запит", 413)
            body = self.rfile.read(n)
            port = self.server.server_address[1]
            if not host_ok(self.headers.get("Host"), port) or not ipaddress.ip_address(self.client_address[0]).is_private:
                raise Err("Невідома адреса", 403)
            url = urlsplit(self.path)
            if not url.path.startswith("/api/"):
                page = "/client" if url.path.startswith("/form/") else url.path
                if self.command != "GET" or page not in STATIC:
                    raise Err("Сторінку не знайдено", 404)
                name, ctype = STATIC[page]
                return self.reply(200, (HERE / "static" / name).read_bytes(), ctype)
            data = {}
            if self.command != "GET":
                # інший сайт не може надіслати такий заголовок без дозволу
                if self.headers.get("X-CRM") != "1":
                    raise Err("Запит відхилено", 403)
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    raise Err("Неправильний запит") from None
                if not isinstance(data, dict):
                    raise Err("Неправильний запит")
            con = core.connect(self.server.db)
            path = [p for p in url.path[5:].split("/") if p]
            result, headers = self.route(con, path, dict(parse_qsl(url.query)), data)
            if isinstance(result, tuple):  # файл: (вміст, тип, назва)
                body, ctype, fname = result
                if not fname:  # зображення показується на сторінці
                    return self.reply(200, body, ctype, headers)
                headers = [*headers, ("Content-Disposition", "attachment; filename*=UTF-8''" + quote(fname))]
                return self.reply(200, body, ctype, headers)
            self.reply(200, result, headers=headers)
        except Err as e:
            self.reply(e.code, dict(error=str(e)))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self.reply(500, dict(error="Помилка програми. Дію не виконано"))
        finally:
            if con:
                con.close()

    do_GET = do_POST = do_PUT = do_DELETE = handle_any

    def token(self):
        c = SimpleCookie(self.headers.get("Cookie") or "").get("crm")
        return token_hash(c.value) if c else ""

    def route(self, con, path, q, data):
        m = self.command
        if not plus.ip_ok(con, self.client_address[0]):
            raise Err("Доступ із цієї адреси закрито в «Конфігурації»", 403)
        if path == ["login"] and m == "POST":
            return self.login(con, data)
        if path[:1] == ["public"]:
            return self.public(con, m, path[1:], data)
        auth = self.headers.get("Authorization") or ""
        if auth.startswith("Bearer "):
            if m != "GET":
                raise Err("Ключ API дозволяє лише читання", 403)
            return self.read(con, more.token_user(con, auth[7:]), path, q), ()
        s = con.execute("SELECT user_id FROM sessions WHERE token=? AND expires>?", (self.token(), core.now())).fetchone()
        user = core.load_user(con, s["user_id"]) if s else None
        if not user:
            raise Err("Увійдіть у систему", 401)
        if m == "GET":
            return self.read(con, user, path, q), ()
        with core.tx(con):
            return self.write(con, user, m, path, data), \
                ([("Set-Cookie", "crm=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")] if path == ["logout"] else ())

    def public(self, con, m, path, data):
        """Форма для лідів і кабінет клієнта: без доступу до самої СРМ."""
        ip = self.client_address[0]
        match m, path:
            case "GET", ["form", key]:
                f = more.form_get(con, key)
                return dict(title=f["title"], intro=f["intro"]), ()
            case "POST", ["form", key]:
                with core.tx(con):
                    return more.form_post(con, key, ip, data), ()
            case "POST", ["login"]:
                return self.login(con, data, client=True)
        c = SimpleCookie(self.headers.get("Cookie") or "").get("crmp")
        s = con.execute("""SELECT c.parent_id FROM client_sessions s JOIN clients c ON c.id=s.client_id JOIN parents p ON p.id=c.parent_id
            WHERE token=? AND expires>? AND c.active=1 AND p.deleted_at IS NULL""", (token_hash(c.value) if c else "", core.now())).fetchone()
        if not s:
            raise Err("Увійдіть у кабінет", 401)
        match m, path:
            case "GET", ["me"]:
                return more.client_view(con, s["parent_id"]), ()
            case "POST", ["apply"]:
                with core.tx(con):
                    more.client_apply(con, s["parent_id"], data)
                return dict(ok=True), ()
            case "POST", ["logout"]:
                con.execute("DELETE FROM client_sessions WHERE token=?", (token_hash(c.value),))
                return dict(ok=True), [("Set-Cookie", "crmp=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")]
        raise Err("Не знайдено", 404)

    def login(self, con, data, client=False):
        login, pw = str(data.get("login") or "").strip().lower()[:100], str(data.get("password") or "")[:200]
        key = (self.client_address[0], login, client)
        c = plus.cfg(con)
        recent = [t for t in FAILS.get(key, []) if t > time.time() - 60 * c["block"]]
        if len(recent) >= c["tries"]:
            raise Err(f"Забагато спроб. Зачекайте {c['block']} хв", 429)
        r = con.execute(f"SELECT * FROM {'clients' if client else 'users'} WHERE login=? AND active=1", (login,)).fetchone()
        ok = core.check_pass(pw, r["pass"] if r else DUMMY)
        if not (r and ok):
            if len(FAILS) > 1000:
                FAILS.clear()
            FAILS[key] = recent + [time.time()]
            raise Err("Неправильний логін або пароль", 401)
        FAILS.pop(key, None)
        t = secrets.token_urlsafe(32)
        if client:
            con.execute("INSERT INTO client_sessions VALUES(?,?,?)", (token_hash(t), r["id"], (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")))
            return dict(ok=True), [("Set-Cookie", f"crmp={t}; Path=/; Max-Age=7200; HttpOnly; SameSite=Strict")]
        with core.tx(con):
            con.execute("DELETE FROM sessions WHERE expires<?", (core.now(),))
            con.execute("INSERT INTO sessions VALUES(?,?,?)",
                        (token_hash(t), r["id"], (datetime.now() + timedelta(hours=c["session"])).strftime("%Y-%m-%d %H:%M:%S")))
            core.audit(con, dict(id=r["id"]), "вхід")
        return dict(ok=True), [("Set-Cookie", f"crm={t}; Path=/; Max-Age={3600 * c['session']}; HttpOnly; SameSite=Strict")]

    def num(self, v):
        try:
            return int(v)
        except (ValueError, TypeError):
            raise Err("Не знайдено", 404) from None

    def read(self, con, user, path, q):
        match path:
            case ["me"]:
                return meta(con, user)
            case ["dashboard"]:
                return core.dashboard(con, user) | extra.widgets(con, user)
            case ["calendar"]:
                return core.calendar(con, user, q.get("month", ""), q.get("mine") == "1")
            case ["reports", name]:
                return extra.report(con, user, name, q.get("from"), q.get("to"))
            case ["feed"]:
                return more.feed(con, user)
            case ["staff"]:
                return more.staff(con, user)
            case ["disk"]:
                return more.disk(con, user, Path(self.server.db))
            case ["fields"]:
                return more.custom_fields(con, user)
            case ["tokens"]:
                core.need_admin(user)
                return [dict(r) for r in con.execute("SELECT id,title,user_id,created_at,used_at FROM api_tokens ORDER BY id DESC")]
            case ["profile", i]:
                return plus.profile(con, user, self.num(i), q.get("from"), q.get("to"))
            case ["photo", i]:
                r = extra.file_row(con, user, self.num(i))
                p = self.server.files / r["stored"]
                body = p.read_bytes() if p.is_file() else b""
                if not plus.image_type(body):
                    raise Err("Це не зображення", 404)
                return body, plus.image_type(body), None
            case ["listinfo", key]:
                return plus.list_info(con, user, key)
            case ["dicts"]:
                return plus.dicts(con, user)
            case ["config"]:
                core.need_admin(user)
                return dict(tabs={t: [dict(key=o[0], label=o[1], type=o[2], opt=o[4] if len(o) > 4 else None) for o in rows] for t, rows in plus.CONFIG.items()}, values=plus.cfg(con))
            case ["quick"]:
                return plus.quick(con, user)
            case ["notifications", "stats"]:
                return plus.notify_stats(con, user, self.num(q.get("days", 30)))
            case ["poll"]:
                con.execute("UPDATE users SET seen_at=? WHERE id=? AND coalesce(seen_at,'')<?", (core.now(), user["id"], (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")))
                return extra.poll(con, user)
            case ["search"]:
                return extra.search(con, user, q.get("q", ""))
            case ["notifications"]:
                return extra.notifications(con, user, q.get("unread") == "1", self.num(q.get("before", 0)), q.get("kind", ""), q.get("from", ""), q.get("to", ""))
            case ["birthdays"]:
                return extra.birthdays(con, user, self.num(q.get("month", 0)))
            case ["chat"]:
                return extra.chat_peers(con, user)
            case ["chat", peer]:
                return extra.chat_read(con, user, self.num(peer))
            case ["time"]:
                return extra.time_list(con, user, q.get("from"), q.get("to"), q.get("all") == "1")
            case ["files"]:
                return extra.file_list(con, user)
            case ["file", i]:
                r = extra.file_row(con, user, self.num(i))
                p = self.server.files / r["stored"]
                if not p.is_file():
                    raise Err("Файл не знайдено на диску", 404)
                return p.read_bytes(), "application/octet-stream", r["name"]
            case ["export", name]:
                if not plus.may(con, user, "export_who"):
                    raise Err("Експорт дозволено лише адміністраторам", 403)
                flt = {k[2:]: v for k, v in q.items() if k.startswith("f_")}
                body = extra.export_csv(con, user, name, q.get("q", ""), flt, q.get("sort"), q.get("dir") != "asc")
                return body, "text/csv", f"{ENTITIES[name]['title']} {core.today()}.csv"
            case ["print", name, i]:
                return extra.print_doc(con, user, name, self.num(i), self.num(q.get("template", 0)))
            case ["options", name]:
                return core.options(con, user, name, q.get("q", ""))
            case ["users"]:
                core.need_admin(user)
                return [dict(r) for r in con.execute(f"SELECT id,login,name,role_id,active,created_at,seen_at,(SELECT max(at) FROM audit WHERE user_id=users.id AND action='вхід') login_at,(SELECT t.title FROM time_entries e JOIN tasks t ON t.id=e.task_id WHERE e.user_id=users.id AND e.end IS NULL) task,{','.join(f['key'] for f in core.STAFF)} FROM users ORDER BY name COLLATE uk")]
            case ["roles"]:
                core.need_admin(user)
                return [dict(r, perms=json.loads(r["perms"])) for r in con.execute("SELECT * FROM roles ORDER BY id")]
            case ["audit"]:
                return plus.audit_rows(con, user, q)
            case [name]:
                flt = {k[2:]: v for k, v in q.items() if k.startswith("f_")}
                return core.list_rows(con, user, name, q.get("q", ""), flt, q.get("sort"), q.get("dir") != "asc",
                                      self.num(q.get("page", 1)), self.num(q.get("size", 50)))
            case [name, i]:
                return core.get(con, user, name, self.num(i))
        raise Err("Не знайдено", 404)

    def write(self, con, user, m, path, data):
        match m, path:
            case "POST", ["logout"]:
                con.execute("DELETE FROM sessions WHERE token=?", (self.token(),))
            case "POST", ["password"]:
                r = con.execute("SELECT pass FROM users WHERE id=?", (user["id"],)).fetchone()
                if not core.check_pass(str(data.get("old") or ""), r["pass"]):
                    raise Err("Поточний пароль неправильний")
                con.execute("UPDATE users SET pass=? WHERE id=?", (core.hash_pass(core.check_new_pass(data.get("new"))), user["id"]))
                con.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (user["id"], self.token()))
                core.audit(con, user, "зміна пароля")
            case "PUT", ["prefs", key]:
                plus.save_pref(con, user, key, data)
            case "PUT", ["profile"]:
                plus.save_me(con, user, data)
            case "PUT", ["config"]:
                plus.save_config(con, user, data, self.client_address[0])
            case "PUT", ["photo", name, i]:
                plus.set_photo(con, user, name, self.num(i), data, self.server.files)
            case "POST", ["import", name]:
                return plus.import_rows(con, user, name, data)
            case "POST", ["surveys", i, "answer"]:
                plus.answer(con, user, self.num(i), data)
            case "DELETE", ["lists", i]:
                plus.delete_list(con, user, self.num(i))
            case "PUT", ["dicts", key]:
                plus.list_descr(con, user, key, data)
            case "POST", ["roles"]:
                return dict(id=plus.role_new(con, user, data))
            case "DELETE", ["roles", i]:
                plus.role_delete(con, user, self.num(i))
            case "POST", ["notifications", "read"]:
                con.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL AND (? IS NULL OR id=?)",
                            (core.now(), user["id"], data.get("id"), data.get("id")))
            case "POST", ["chat", peer]:
                extra.chat_send(con, user, self.num(peer), data.get("text"))
            case "POST", ["chat", peer, "read"]:
                extra.chat_seen(con, user, self.num(peer))
            case "POST", ["timer", "start"]:
                extra.timer_start(con, user, data)
            case "POST", ["timer", "stop"]:
                extra.timer_stop(con, user, data)
            case "POST", ["surveys", i, "vote"]:
                extra.vote(con, user, self.num(i), data.get("option"))
            case "POST", ["files"]:
                return dict(id=extra.file_add(con, user, self.server.files, data))
            case "DELETE", ["files", i]:
                r = extra.file_row(con, user, self.num(i), True)
                con.execute("UPDATE files SET deleted_at=? WHERE id=?", (core.now(), r["id"]))
                core.audit(con, user, "файл видалено", r["entity"], r["entity_id"], {"файл": r["name"]})
            case "POST", ["time"]:
                more.time_add(con, user, data)
            case "DELETE", ["time", i]:
                more.time_delete(con, user, self.num(i))
            case "PUT", ["print", name, i]:
                more.save_doc(con, user, name, self.num(i), data.get("blocks"))
            case "POST", ["like", name, i]:
                more.like(con, user, name, self.num(i))
            case "POST", ["seen", name, i]:
                more.seen(con, user, name, self.num(i))
            case "POST", ["vault", i, "reveal"]:
                return more.reveal(con, user, self.num(i))
            case "POST", ["fields"]:
                return dict(id=more.save_custom_field(con, user, data))
            case "PUT", ["fields", i]:
                more.save_custom_field(con, user, data, self.num(i))
            case "POST", ["customlists"]:
                return dict(key=more.save_custom_list(con, user, data))
            case "PUT", ["settings", key]:
                more.save_setting(con, user, key, data)
            case "POST", ["tokens"]:
                return more.token_new(con, user, data)
            case "DELETE", ["tokens", i]:
                core.need_admin(user)
                con.execute("DELETE FROM api_tokens WHERE id=?", (self.num(i),))
                core.audit(con, user, "ключ API видалено")
            case "PUT", ["clients", i]:
                more.client_access(con, user, self.num(i), data)
            case "POST", ["bulk", name]:
                extra.bulk(con, user, name, data)
            case "POST", ["lists"]:
                return dict(id=core.save_list(con, user, data))
            case "PUT", ["lists", i]:
                core.save_list(con, user, data, self.num(i))
            case "POST", ["users"]:
                return dict(id=core.save_user(con, user, data))
            case "PUT", ["users", i]:
                core.save_user(con, user, data, self.num(i))
            case "PUT", ["roles", i]:
                core.save_role(con, user, self.num(i), data.get("perms"))
            case "POST", ["leads", i, "convert"]:
                return dict(id=core.convert_lead(con, user, self.num(i)))
            case "PUT", ["contracts", i, "schedule"]:
                core.set_schedule(con, user, self.num(i), data)
            case "POST", ["installments", i, "invoice"]:
                return dict(id=core.invoice_installment(con, user, self.num(i)))
            case "POST", ["invoices", i, ("issue" | "cancel") as act]:
                core.invoice_state(con, user, self.num(i), act)
            case "POST", [name, i, "activity"]:
                core.add_activity(con, user, name, self.num(i), data)
            case "POST", [name]:
                return dict(id=core.save(con, user, name, data))
            case "PUT", [name, i]:
                core.save(con, user, name, data, self.num(i))
            case "DELETE", [name, i]:
                core.delete(con, user, name, self.num(i))
            case _:
                raise Err("Не знайдено", 404)
        return dict(ok=True)


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # типових 5 замало: браузер кількох людей одразу просить багато файлів
    daemon_threads = True
    allow_reuse_address = False  # у Windows інакше дві копії сядуть на один порт

    def __init__(self, port, db, host="127.0.0.1"):
        super().__init__((host, port), Handler)
        self.db = db
        self.files = Path(db).parent / "files"
        self.ips = set()

    def seen_ip(self, ip, note=""):
        """Перше звернення з кожного комп'ютера видно у вікні програми: зручно перевіряти доступ із мережі."""
        if (ip, note) not in self.ips and len(self.ips) < 1000:
            self.ips.add((ip, note))
            print(f"{core.now()} перше звернення з {ip}{note}", flush=True)

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # браузер просто закрив з'єднання
            super().handle_error(request, client_address)


def background(db):
    """Раз на хвилину: нагадування й тунелі."""
    while True:
        try:
            con = core.connect(db)
            try:
                with core.tx(con):
                    extra.tick(con)
            finally:
                con.close()
        except Exception:
            traceback.print_exc()
        time.sleep(60)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if not DB.exists():
        import seed
        print("Створюю базу з вигаданими даними...")
        seed.build(DB, HERE / "data" / "demo_logins.txt")
    c = core.connect(DB)
    core.init(c)
    c.close()
    srv = Server(PORT, DB, "0.0.0.0")
    threading.Thread(target=background, args=(DB,), daemon=True).start()
    print(f"СРМ працює.\nНа цьому комп'ютері: http://localhost:{PORT}")
    for ip in lan_ips():
        print(f"З інших комп'ютерів мережі: http://{ip}:{PORT}")
    print("Щоб зупинити, закрийте це вікно.", flush=True)
    srv.serve_forever()
