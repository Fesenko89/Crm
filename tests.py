"""Перевірки СРМ на окремій тимчасовій базі. Запуск: python tests.py"""
import http.client
import json
import tempfile
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path

import core
import extra
import more
import seed
import server

TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
DB = Path(TMP.name) / "t.db"
T = date.today().isoformat()


class Client:
    def __init__(self, port, login=None, pw=None):
        self.port, self.cookie = port, ""
        if login:
            assert self("POST", "login", dict(login=login, password=pw))[0] == 200

    def __call__(self, m, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        h = {"X-CRM": "1", "Cookie": self.cookie} | (headers or {})
        c.request(m, "/api/" + path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse()
        if r.getheader("Set-Cookie"):
            self.cookie = r.getheader("Set-Cookie").split(";")[0]
        raw = r.read()
        d = json.loads(raw) if (r.getheader("Content-Type") or "").startswith("application/json") else raw
        c.close()
        return r.status, d


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f = Path(TMP.name) / "logins.txt"
        seed.build(DB, f)
        pw = dict(l.split(": ")[1].split(" / ") for l in f.read_text(encoding="utf-8").splitlines() if " / " in l)
        cls.srv = server.Server(0, DB)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]
        cls.c = {k: Client(cls.port, k, v) for k, v in pw.items()}
        cls.a = cls.c["admin"]
        cls.L = cls.a("GET", "me")[1]["lists"]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def li(self, lst, code=None):
        return next(x["id"] for x in self.L[lst] if not code or x["code"] == code)

    def ok(self, r):
        self.assertEqual(r[0], 200, r[1])
        return r[1]

    def bad(self, r, code=400):
        self.assertEqual(r[0], code, r[1])
        return r[1]["error"]

    def contract(self, price="1000", **kw):
        s = self.ok(self.a("POST", "students", dict(first_name="Тест")))["id"]
        d = dict(date=T, student_id=s, type_id=self.li("contract_type"), price=price, status_id=self.li("contract_status", "signed")) | kw
        return s, self.ok(self.a("POST", "contracts", d))["id"]

    def test_all_pages_read(self):
        for p in ("dashboard", "calendar?month=" + T[:7], "leads", "students", "parents", "contracts", "invoices", "payments", "tasks", "users", "roles", "audit",
                  "options/students?q=%D0%B0", *(f"reports/{r}?from=2020-01-01&to={T}" for r in ("funnel", "locations", "contracts", "payments"))):
            self.ok(self.a("GET", p))

    def test_security(self):
        self.bad(Client(self.port)("GET", "leads"), 401)
        self.bad(self.a("POST", "leads", dict(first_name="x"), {"X-CRM": "0"}), 403)
        self.bad(self.a("GET", "leads", headers={"Host": "evil.example"}), 403)
        self.bad(self.a("GET", "leads", headers={"Host": f"8.8.8.8:{self.port}"}), 403)
        self.ok(self.a("GET", "leads", headers={"Host": f"192.168.1.5:{self.port}"}))
        x = Client(self.port)
        for _ in range(5):
            self.bad(x("POST", "login", dict(login="nobody", password="x")), 401)
        self.bad(x("POST", "login", dict(login="nobody", password="x")), 429)

    def test_roles(self):
        t, m, o = self.c["teacher"], self.c["marketing"], self.c["online"]
        for p in ("leads", "contracts", "invoices", "payments", "users", "audit", f"reports/payments?from={T}&to={T}"):
            self.bad(t("GET", p), 403)
        self.bad(t("POST", "students", dict(first_name="x")), 403)
        self.ok(m("GET", "leads"))
        self.bad(m("POST", "leads", dict(first_name="x", phone="0000000000")), 403)
        self.bad(m("GET", f"reports/locations?from={T}&to={T}"), 403)
        self.bad(m("PUT", "roles/2", dict(perms={})), 403)
        self.assertEqual(self.ok(o("GET", "leads"))["total"], 0)
        i = self.ok(o("POST", "leads", dict(first_name="Свій", phone="0000000001")))["id"]
        self.assertEqual(self.ok(o("GET", "leads"))["total"], 1)
        self.ok(o("GET", f"leads/{i}"))
        self.bad(o("GET", "leads/1"), 404)
        self.bad(o("PUT", "leads/1", dict(note="x")), 404)

    def test_lead_flow(self):
        i = self.ok(self.a("POST", "leads", dict(first_name="Мама", last_name="Їжакевич", phone="000 123 45 67", child_first="Дитя")))["id"]
        self.assertEqual(self.ok(self.a("GET", f"leads/{i}"))["phone"], "+380001234567")
        self.assertEqual(self.ok(self.a("GET", "leads?q=%D1%97%D0%B6%D0%B0%D0%BA"))["total"], 1)  # «їжак» малими
        self.bad(self.a("PUT", f"leads/{i}", dict(status_id=self.li("lead_status", "refused"))))
        self.ok(self.a("PUT", f"leads/{i}", dict(status_id=self.li("lead_status", "refused"), reason_id=self.li("lead_reason"))))
        self.ok(self.a("POST", f"leads/{i}/activity", dict(kind="call", call_result_id=self.li("call_result"))))
        self.assertEqual(len(self.ok(self.a("GET", f"leads/{i}"))["_rel"]["activities"]), 2)
        s = self.ok(self.a("POST", f"leads/{i}/convert"))["id"]
        self.bad(self.a("POST", f"leads/{i}/convert"))
        g = self.ok(self.a("GET", f"students/{s}"))["guardian_id"]
        j = self.ok(self.a("POST", "leads", dict(first_name="Мама", phone="+380001234567", child_first="Друге")))["id"]
        s2 = self.ok(self.a("POST", f"leads/{j}/convert"))["id"]
        self.assertEqual(self.ok(self.a("GET", f"students/{s2}"))["guardian_id"], g)  # той самий контакт
        self.bad(self.a("DELETE", f"parents/{g}"))

    def test_money(self):
        s, c = self.contract("1000,01", discount=10)
        self.assertEqual(self.ok(self.a("GET", f"contracts/{c}"))["total"], 900.01)
        self.ok(self.a("PUT", f"contracts/{c}/schedule", dict(first_due="2026-01-31", count=4)))
        sch = self.ok(self.a("GET", f"contracts/{c}"))["_rel"]["schedule"]
        self.assertEqual(sum(round(x["amount"] * 100) for x in sch), 90001)
        self.assertEqual(sch[1]["due"], "2026-02-28")
        self.bad(self.a("PUT", f"contracts/{c}/schedule", dict(rows=[dict(due=T, amount="900")])))
        self.ok(self.a("PUT", f"contracts/{c}/schedule", dict(rows=[dict(due=T, amount="400,01"), dict(due=T, amount=500)])))
        sch = self.ok(self.a("GET", f"contracts/{c}"))["_rel"]["schedule"]
        inv = [self.ok(self.a("POST", f"installments/{x['id']}/invoice"))["id"] for x in sch]
        self.bad(self.a("POST", f"installments/{sch[0]['id']}/invoice"))
        self.bad(self.a("PUT", f"contracts/{c}", dict(price=5)))
        self.bad(self.a("DELETE", f"contracts/{c}"))
        self.bad(self.a("DELETE", f"students/{s}"))
        pay = lambda i, a: self.a("POST", "payments", dict(invoice_id=i, date=T, amount=a, method_id=self.li("pay_method")))
        st = lambda i: self.ok(self.a("GET", f"invoices/{i}"))["status"]
        cs = lambda: next(x["code"] for x in self.L["contract_status"] if x["id"] == self.ok(self.a("GET", f"contracts/{c}"))["status_id"])
        amt = [self.ok(self.a("GET", f"invoices/{i}"))["amount"] for i in inv]
        self.bad(pay(inv[0], amt[0] + .01))
        self.bad(pay(inv[0], -5))
        self.ok(pay(inv[0], 100))
        self.assertEqual(st(inv[0]), "partial")
        self.bad(self.a("POST", f"invoices/{inv[0]}/cancel"))
        self.bad(self.a("PUT", f"invoices/{inv[0]}", dict(amount=1)))
        self.ok(pay(inv[0], round(amt[0] - 100, 2)))
        self.assertEqual((st(inv[0]), cs()), ("paid", "signed"))
        p = self.ok(pay(inv[1], amt[1]))["id"]
        self.assertEqual(cs(), "paid")
        self.ok(self.a("DELETE", f"payments/{p}"))
        self.assertEqual((st(inv[1]), cs()), ("unpaid", "signed"))
        self.bad(self.a("PUT", f"contracts/{c}", dict(status_id=self.li("contract_status", "cancelled"))))
        self.ok(self.a("POST", f"invoices/{inv[1]}/cancel"))
        self.ok(self.a("PUT", f"contracts/{c}", dict(status_id=self.li("contract_status", "cancelled"))))

    def test_overdue_and_draft(self):
        s, c = self.contract()
        old = (date.today() - timedelta(10)).isoformat()
        i = self.ok(self.a("POST", "invoices", dict(date=old, due=old, student_id=s, contract_id=c, amount=10)))["id"]
        self.assertEqual(self.ok(self.a("GET", f"invoices/{i}"))["status"], "draft")
        self.bad(self.a("POST", "payments", dict(invoice_id=i, date=T, amount=5, method_id=self.li("pay_method"))))
        self.ok(self.a("POST", f"invoices/{i}/issue"))
        self.assertEqual(self.ok(self.a("GET", f"invoices/{i}"))["status"], "overdue")
        self.bad(self.a("POST", "invoices", dict(date=T, due=old, student_id=s, amount=10)))
        self.bad(self.a("POST", "invoices", dict(date=T, due=T, student_id=1, contract_id=c, amount=10)))

    def test_reports_match_data(self):
        r = self.ok(self.a("GET", f"reports/payments?from=2020-01-01&to={T}"))
        rows = self.ok(self.a("GET", "payments?size=1000"))["rows"]
        self.assertAlmostEqual(r["total"], sum(x["amount"] for x in rows), 2)
        inv = self.ok(self.a("GET", "invoices?size=1000&f_status=overdue"))["rows"]
        self.assertAlmostEqual(r["debt"], sum(x["amount"] - x["paid"] for x in inv), 2)
        loc = self.ok(self.a("GET", f"reports/locations?from=2020-01-01&to={T}"))["rows"]
        self.assertAlmostEqual(sum(x["paid"] for x in loc), r["total"], 2)
        self.assertAlmostEqual(sum(x["debt"] for x in loc), r["debt"], 2)
        f = self.ok(self.a("GET", f"reports/funnel?from=2020-01-01&to={T}"))
        v = [x["value"] for x in f["steps"]]
        self.assertEqual(v, sorted(v, reverse=True))
        self.assertEqual(sum(w["value"] for w in self.ok(self.a("GET", f"reports/funnel?from={(date.today() - timedelta(200)).isoformat()}&to={T}"))["weeks"]), f["total"])

    def test_settings(self):
        self.bad(self.a("PUT", f"lists/{self.li('lead_status', 'new')}", dict(active=False)))
        i = self.ok(self.a("POST", "lists", dict(list="location", value="Нова школа")))["id"]
        self.bad(self.a("POST", "lists", dict(list="location", value="нова ШКОЛА")))
        self.ok(self.a("PUT", f"lists/{i}", dict(active=False)))
        self.bad(self.a("PUT", "users/1", dict(active=False)))
        self.bad(self.a("POST", "users", dict(login="short", name="x", role_id=1, password="123")))
        self.bad(self.a("POST", "leads", dict(first_name="x", phone="0000000000", location_id=self.li("class"))))

    def test_bad_input(self):
        self.bad(self.a("GET", "nothing"), 404)
        self.bad(self.a("GET", "leads/abc"), 404)
        self.ok(self.a("GET", "leads?q=%25&sort=;drop&f_evil=1"))
        self.bad(self.a("POST", "students", dict(first_name="x", birth="2020-13-01")))
        self.bad(self.a("GET", "calendar?month=2026-99"))
        self.bad(self.a("GET", "reports/funnel"))

    # ---------- розділи другої версії ----------
    def new(self, name, who=None, **d):
        return self.ok((who or self.a)("POST", name, d))["id"]

    def uid(self, login):
        return next(u["id"] for u in self.a("GET", "users")[1] if u["login"] == login)

    def test_items_total(self):
        i = self.new("proposals", date=T, title="Тест", items=[dict(n="А", q="2", p="100,50", d=10), dict(n="Б", q=1.5, p=10, d=0), dict(n=" ", q=1, p=5)])
        r = self.ok(self.a("GET", f"proposals/{i}"))
        self.assertEqual((r["total"], len(r["items"]), r["number"][:2]), (195.9, 2, "П-"))
        self.assertEqual(item_code(self.L, "proposal_status", r["status_id"]), "draft")
        for bad in ([], [dict(n="А", q=0, p=1)], [dict(n="А", q=1, p=-5)], [dict(n="А", q=1, p=5, d=101)], [dict(n="А", q="nan", p=5)], "x"):
            self.assertEqual(self.a("POST", "proposals", dict(date=T, title="Т", items=bad))[0], 400, bad)
        p = self.ok(self.a("GET", f"print/proposals/{i}"))
        self.assertIn("195,90", p["text"])
        self.assertNotIn("{{Т", p["text"])

    def test_all_entities(self):
        """Кожен розділ відкривається, вивантажується і поважає права."""
        for n, e in core.ENTITIES.items():
            self.ok(self.a("GET", n + "?sort=id"))
            code, body = self.a("GET", "export/" + n)
            self.assertEqual((code, body[:3]), (200, b"\xef\xbb\xbf"), n)
            for who, c in self.c.items():
                lv = c("GET", "me")[1]["user"]["perms"][e["perm"]]
                self.assertEqual(c("GET", n)[0], 403 if lv == "none" else 200, (who, n))
                self.assertEqual(c("GET", "export/" + n)[0], 403 if lv == "none" else 200, (who, n))
        self.assertNotEqual(self.a("GET", "leads")[1]["total"], 0)

    def test_export_formula(self):
        self.new("notes", title="=1+1", text="x")
        self.assertIn("'=1+1", self.a("GET", "export/notes")[1].decode())

    def test_personal(self):
        m = self.c["manager1"]
        i = self.new("notes", m, title="Таємна")
        for path in (f"notes/{i}",):
            self.assertIn(self.a("GET", path)[0], (403, 404))
        self.assertIn(self.a("PUT", f"notes/{i}", dict(title="х"))[0], (403, 404))
        self.assertNotIn("Таємна", str(self.a("GET", "notes")[1]))

    def test_sensitive(self):
        m, a = self.c["manager1"], self.a
        i = self.new("parents", last_name="Тест", first_name="Паспорт", phone="+380500000099", ipn="1234567890")
        self.assertEqual(a("GET", f"parents/{i}")[1]["ipn"], "1234567890")
        self.assertNotIn("1234567890", str(m("GET", f"parents/{i}")[1]) + str(m("GET", "parents?q=1234567890")[1]))
        self.assertNotIn("1234567890", m("GET", "export/parents")[1].decode())
        self.assertEqual(m("GET", "parents?q=1234567890")[1]["total"], 0)
        self.assertEqual(m("PUT", f"parents/{i}", dict(ipn="1"))[0], 403)
        self.assertNotIn("ipn", [f["key"] for f in m("GET", "me")[1]["entities"]["parents"]["fields"]])
        self.ok(a("PUT", f"parents/{i}", dict(ipn="0987654321")))
        self.assertNotIn("0987654321", str(a("GET", "audit")[1]))
        # сортування за прихованим полем не має видавати порядок
        self.assertEqual(m("GET", "parents?sort=ipn")[1]["rows"], m("GET", "parents")[1]["rows"])

    def test_files(self):
        import base64
        st = self.a("GET", "students")[1]["rows"][0]["id"]
        i = self.ok(self.a("POST", "files", dict(entity="students", entity_id=st, name="../../зло<>.txt", data=base64.b64encode(b"abc").decode())))["id"]
        self.assertEqual(self.a("GET", f"file/{i}"), (200, b"abc"))
        self.assertNotIn("/", self.a("GET", f"students/{st}")[1]["_rel"]["files"][0]["name"])
        self.assertEqual(self.c["marketing"]("GET", f"file/{i}")[0], self.c["marketing"]("GET", f"students/{st}")[0])
        self.assertEqual(self.a("POST", "files", dict(entity="students", entity_id=st, name="a", data="%%%"))[0], 400)
        self.ok(self.a("DELETE", f"files/{i}"))
        self.assertEqual(self.a("GET", f"file/{i}")[0], 404)

    def test_chat(self):
        a, m, o = self.a, self.c["manager1"], self.c["manager2"]
        self.ok(a("POST", f"chat/{self.uid('manager1')}", dict(text="лише тобі")))
        n = m("GET", "poll")[1]["chat"]
        self.assertGreater(n, 0)
        self.assertIn("лише тобі", str(m("GET", f"chat/{self.uid('admin')}")[1]))
        for p in ("chat/0", f"chat/{self.uid('admin')}", f"chat/{self.uid('manager1')}"):
            self.assertNotIn("лише тобі", str(o("GET", p)[1]))
        self.ok(m("POST", f"chat/{self.uid('admin')}/read"))
        self.assertEqual(m("GET", "poll")[1]["chat"], n - 1)

    def test_vote_and_timer(self):
        a, m = self.a, self.c["manager1"]
        i = self.new("surveys", title="Т", options="так\nні", start=T, anonymous=True)
        self.ok(m("POST", f"surveys/{i}/vote", dict(option=0)))
        self.ok(m("POST", f"surveys/{i}/vote", dict(option=1)))
        r = a("GET", f"surveys/{i}")[1]["_rel"]
        self.assertEqual([(x["value"], x["who"]) for x in r["results"]], [(0, []), (1, [])])
        self.assertEqual(m("POST", f"surveys/{i}/vote", dict(option=5))[0], 400)
        self.assertEqual(a("PUT", f"surveys/{i}", dict(anonymous=False))[0], 400)
        self.assertEqual(a("POST", "surveys", dict(title="Т", options="один", start=T))[0], 400)
        self.ok(m("POST", "timer/start", {}))
        self.assertEqual(m("POST", "timer/start", {})[0], 400)
        self.assertIsNotNone(m("GET", "poll")[1]["timer"])
        self.ok(m("POST", "timer/stop", dict(note="готово")))
        self.assertEqual(m("POST", "timer/stop", {})[0], 400)
        self.assertEqual(m("GET", f"time?from={T}&to={T}&all=1")[0], 403)

    def test_tasks_notify_and_bulk(self):
        a, m, uid = self.a, self.c["manager1"], self.uid("manager1")
        before = m("GET", "poll")[1]["bell"]
        t = [self.new("tasks", title=f"Т{n}", assignee_id=uid) for n in range(2)]
        self.assertEqual(m("GET", "poll")[1]["bell"], before + 2)
        done = self.li("task_status", "done")
        self.assertEqual(a("POST", "bulk/tasks", dict(ids=[t[0], 10 ** 6], set=dict(status_id=done)))[0], 404)
        self.assertNotEqual(a("GET", f"tasks/{t[0]}")[1]["status_id"], done)
        self.ok(a("POST", "bulk/tasks", dict(ids=t, set=dict(status_id=done))))
        self.assertEqual({a("GET", f"tasks/{x}")[1]["status_id"] for x in t}, {done})
        w = self.new("tasks", title="Спостереження", assignee_id=self.uid("admin"), watchers=[self.uid("teacher")])
        self.ok(self.c["teacher"]("GET", f"tasks/{w}"))
        self.assertIn(self.c["online"]("GET", f"tasks/{w}")[0], (403, 404))

    def test_tick(self):
        ls = [x["id"] for x in self.L["lead_status"] if x["grp"] == "main" and not x["code"]]
        i = self.new("leads", first_name="Тунель", phone="+380500000011", status_id=ls[0])
        self.new("tunnels", title="Т", from_id=ls[0], hours=5, to_id=ls[1], active=True)
        self.assertEqual(self.a("POST", "tunnels", dict(title="Т", from_id=ls[0], hours=5, to_id=self.li("lead_status", "refused")))[0], 400)
        r = self.new("reminders", title="Згадай", at="2020-01-01T10:00", user_id=self.uid("admin"))
        con = core.connect(DB)
        with core.tx(con):
            extra.tick(con)
        self.assertEqual(self.a("GET", f"leads/{i}")[1]["status_id"], ls[0])
        con.execute("UPDATE lead_stages SET at='2020-01-01 10:00:00' WHERE lead_id=?", (i,))
        with core.tx(con):
            extra.tick(con)
            extra.tick(con)
        self.assertEqual(self.a("GET", f"leads/{i}")[1]["status_id"], ls[1])
        con.close()
        self.assertEqual(sum(x["link"] == f"reminders/{r}" for x in self.a("GET", "notifications")[1]), 1)

    def test_reports(self):
        ks = [r["key"] for r in self.a("GET", "me")[1]["reports"]]
        self.assertEqual(set(ks), set(extra.REPORTS))
        for c in self.c.values():
            ok = {r["key"] for r in c("GET", "me")[1]["reports"]}
            for k in ks:
                self.assertEqual(c("GET", f"reports/{k}?from=2025-01-01&to={T}")[0], 200 if k in ok else 403, k)
        # прибутки й витрати сходяться з таблицями
        inc = self.a("GET", f"reports/income?from=2020-01-01&to={T}")[1]["sections"][0]["rows"][-1]
        exp = sum(r["amount"] for r in self.a("GET", "expenses?size=1000")[1]["rows"] if r["date"] <= T)
        pay = sum(r["amount"] for r in self.a("GET", "payments?size=1000")[1]["rows"] if r["date"] <= T)
        self.assertAlmostEqual(inc[1], pay, 2)
        self.assertAlmostEqual(inc[2], exp, 2)

    def test_ref_scope(self):
        """Не можна послатися на чужий запис, якого не видно."""
        x = self.new("leads", first_name="Чужий", phone="+380500000012", manager_id=self.uid("manager2"))
        n = 0
        for c in self.c.values():
            p = c("GET", "me")[1]["user"]["perms"]
            if p["leads"] == "own" and c("GET", f"leads/{x}")[0] != 200:
                n += 1
                self.assertEqual(c("POST", "reminders", dict(title="Т", at=T + " 10:00", user_id=c("GET", "me")[1]["user"]["id"], lead_id=x))[0], 400)
                self.assertNotIn("Чужий", str(c("GET", "search?q=%D0%A7%D1%83%D0%B6%D0%B8%D0%B9")[1]))
        self.assertGreater(n, 0)


    # ---------- розділи третьої версії ----------
    def test_z_stock(self):
        a, st = self.a, self.li("store")
        p = self.new("products", title="Кубик", cost=10, price=25, min_qty=2)
        mv = lambda k, q: a("POST", "moves", dict(date=T, kind=k, product_id=p, store_id=st, qty=q))
        i = self.ok(mv("in", 5))["id"]
        self.assertEqual(mv("sale", 6)[0], 400)
        s1 = self.ok(mv("sale", 4))["id"]
        self.assertEqual(a("GET", f"products/{p}")[1]["qty"], 1)
        self.assertEqual(a("GET", f"moves/{s1}")[1]["price"], 25)
        self.assertEqual(a("DELETE", f"moves/{i}")[0], 400)
        self.assertEqual(a("PUT", f"moves/{s1}", dict(qty=1))[0], 400)
        r = a("GET", f"reports/trade?from={T}&to={T}")[1]["sections"][0]["rows"]
        self.assertIn(["Кубик", 5, 4, 0, 100, 60], r)

    def test_z_currency_tax(self):
        a = self.a
        cur = self.new("currencies", title="TST", rate="41,5")
        cat = self.li("expense_cat")
        e = self.new("expenses", title="В", cat_id=cat, date=T, currency_id=cur, cur_amount=100)
        self.assertEqual(a("GET", f"expenses/{e}")[1]["amount"], 4150)
        self.assertEqual(a("POST", "expenses", dict(title="В", cat_id=cat, date=T, currency_id=cur))[0], 400)
        self.assertEqual(a("POST", "currencies", dict(title="X", rate="-1"))[0], 400)
        t = self.new("taxes", title="20", rate=20)
        e = self.new("expenses", title="В", cat_id=cat, date=T, amount=120, tax_id=t)
        self.assertEqual(a("GET", f"expenses/{e}")[1]["tax"], 20)

    def test_z_repeat(self):
        st = self.a("GET", "students")[1]["rows"][0]["id"]
        i = self.new("invoices", date="2025-01-31", due="2025-02-05", student_id=st, amount=100, purpose="Повтор-тест", repeat="month", repeat_left=2)
        self.assertEqual(self.a("POST", "invoices", dict(date=T, due=T, student_id=st, amount=1, repeat="month"))[0], 400)
        con = core.connect(DB)
        for _ in range(2):
            with core.tx(con):
                extra.tick(con)
        rows = con.execute("SELECT date,due,state,repeat FROM invoices WHERE purpose='Повтор-тест' ORDER BY id").fetchall()
        self.assertEqual([tuple(r) for r in rows], [("2025-01-31", "2025-02-05", "draft", "month"), ("2025-02-28", "2025-03-05", "draft", None), ("2025-03-28", "2025-04-02", "draft", None)])
        self.assertEqual(con.execute("SELECT repeat_left FROM invoices WHERE id=?", (i,)).fetchone()[0], 0)
        con.close()

    def test_z_process(self):
        a, uid = self.a, self.uid("manager2")
        tag = self.li("tag")
        for x in (dict(action="task", text="Подзвонити!", days=2, user_id=uid), dict(action="tag", tag_id=tag)):
            self.new("processes", title="П", active=True, section="leads", event="create", **x)
        self.assertEqual(a("POST", "processes", dict(title="П", section="leads", event="create", action="tag"))[0], 400)
        i = self.new("leads", first_name="Процес", phone="+380500000077")
        r = a("GET", f"leads/{i}")[1]
        self.assertEqual(r["tags"], [tag])
        self.assertEqual([(t["assignee_id"], t["due"]) for t in r["_rel"]["tasks"]], [(uid, (date.today() + timedelta(2)).isoformat())])
        for p in a("GET", "processes")[1]["rows"]:
            self.ok(a("DELETE", f"processes/{p['id']}"))

    def test_z_custom_fields(self):
        a, m = self.a, self.c["manager1"]
        k = self.ok(a("POST", "customlists", dict(title="Мій список")))["key"]
        v = self.ok(a("POST", "lists", dict(list=k, value="Перше")))["id"]
        f1 = self.ok(a("POST", "fields", dict(entity="contracts", label="Моє поле", type="list", list=k, filter=True, in_table=True)))["id"]
        f2 = self.ok(a("POST", "fields", dict(entity="students", label="Секрет", type="text", sens=True)))["id"]
        self.assertEqual(a("POST", "fields", dict(entity="students", label="Секрет", type="text"))[0], 400)
        self.assertEqual(m("POST", "fields", dict(entity="students", label="Ще", type="text"))[0], 403)
        c = a("GET", "contracts")[1]["rows"][0]["id"]
        self.ok(a("PUT", f"contracts/{c}", {f"cf_{f1}": v}))
        self.assertEqual([r["id"] for r in a("GET", f"contracts?f_cf_{f1}={v}")[1]["rows"]], [c])
        s = a("GET", "students")[1]["rows"][0]["id"]
        self.ok(a("PUT", f"students/{s}", {f"cf_{f2}": "таємно-77"}))
        self.assertNotIn("таємно-77", str(m("GET", f"students/{s}")[1]))
        self.ok(a("PUT", f"fields/{f2}", dict(active=False)))
        self.assertNotIn(f"cf_{f2}", [f["key"] for f in a("GET", "me")[1]["entities"]["students"]["fields"]])

    def test_z_vault(self):
        a = self.a
        i = self.new("vault", title="Сайт", login="x", **{"pass": "Дуже-Таємно-55"})
        self.assertIs(a("GET", f"vault/{i}")[1]["pass"], True)
        self.ok(a("PUT", f"vault/{i}", {"title": "Сайт 2", "pass": ""}))
        self.assertEqual(self.ok(a("POST", f"vault/{i}/reveal"))["value"], "Дуже-Таємно-55")
        con = core.connect(DB)
        self.assertNotIn("Дуже", con.execute("SELECT pass FROM vault WHERE id=?", (i,)).fetchone()[0])
        con.close()
        self.ok(a("PUT", f"vault/{i}", {"pass": "Інший-пароль"}))
        self.assertNotIn("Дуже", a("GET", "export/vault")[1].decode() + str(a("GET", "audit")[1]) + str(a("GET", "vault")[1]))
        self.assertEqual(self.c["manager1"]("POST", f"vault/{i}/reveal")[0], 403)

    def test_z_portal(self):
        a = self.a
        c = next(r for r in a("GET", "contracts?size=1000")[1]["rows"] if r["payer_id"] and r["paid"])
        self.ok(a("PUT", f"clients/{c['payer_id']}", dict(login="mama.test", password="client-pass-1", active=True)))
        p = Client(self.port)
        self.assertEqual(p("GET", "public/me")[0], 401)
        self.assertEqual(p("POST", "public/login", dict(login="mama.test", password="wrong-pass-00"))[0], 401)
        self.ok(p("POST", "public/login", dict(login="mama.test", password="client-pass-1")))
        d = self.ok(p("GET", "public/me"))
        self.assertIn(c["number"], [x["number"] for x in d["contracts"]])
        own = {r["number"] for r in a("GET", "contracts?size=1000")[1]["rows"] if r["payer_id"] == c["payer_id"]}
        self.assertLessEqual({x["number"] for x in d["contracts"]}, own)
        for path in ("me", "leads", "students", f"students/{c['student_id']}", "audit", "chat/0"):
            self.assertEqual(p("GET", path)[0], 401, path)
        alien = next(s["id"] for s in a("GET", "students?size=200")[1]["rows"] if s["id"] not in [k["id"] for k in d["kids"]])
        self.assertEqual(p("POST", "public/apply", dict(student_id=alien, title="Т", text="т"))[0], 400)
        if d["kids"]:
            self.ok(p("POST", "public/apply", dict(student_id=d["kids"][0]["id"], title="Т", text="т")))
        self.assertEqual(self.c["manager1"]("PUT", f"clients/{c['payer_id']}", dict(login="x.y", password="client-pass-1"))[0], 403)
        self.ok(a("PUT", f"clients/{c['payer_id']}", dict(login="mama.test", active=False)))
        self.assertEqual(p("GET", "public/me")[0], 401)

    def test_z_form(self):
        i = self.new("forms", title="Ф")
        k, p = self.a("GET", f"forms/{i}")[1]["key"], Client(self.port)
        body = dict(first_name="Гість", phone="0501112233", agree="on", manager_id=1, status_id=1)
        self.assertEqual(p("POST", f"public/form/{k}", body)[0], 404)  # нова форма вимкнена
        self.ok(self.a("PUT", f"forms/{i}", dict(active=True)))
        self.assertEqual(p("POST", f"public/form/{k}", dict(body, agree=""))[0], 400)
        self.ok(p("POST", f"public/form/{k}", body))
        r = next(x for x in self.a("GET", "leads")[1]["rows"] if x["first_name"] == "Гість")
        self.assertEqual((r["phone"], r["status_id"]), ("+380501112233", self.li("lead_status", "new")))

    def test_z_api_token(self):
        k = self.ok(self.a("POST", "tokens", dict(title="Т", user_id=self.uid("marketing"))))["token"]
        p, hd = Client(self.port), {"Authorization": "Bearer " + k}
        self.assertEqual(p("GET", "leads", headers=hd)[0], 200)
        self.assertEqual(p("GET", "students", headers=hd)[0], 403)
        self.assertEqual(p("POST", "leads", dict(first_name="x"), hd)[0], 403)
        self.assertEqual(p("GET", "leads", headers={"Authorization": "Bearer x"})[0], 401)

    def test_z_groups_and_chat(self):
        a, t, o = self.a, self.c["teacher"], self.c["online"]
        i = self.new("tasks", title="Чуже", assignee_id=self.uid("teacher"))
        self.assertEqual(o("GET", f"tasks/{i}")[0], 404)
        g = self.new("groups", title="Г", members=[self.uid("teacher"), self.uid("online")])
        self.assertEqual(o("GET", f"tasks/{i}")[0], 200)
        n = self.new("notes", t, title="Особисте")
        self.assertEqual(o("GET", f"notes/{n}")[0], 404)
        self.ok(a("DELETE", f"groups/{g}"))
        self.assertEqual(o("GET", f"tasks/{i}")[0], 404)
        c = self.new("chat_groups", t, title="Група", members=[self.uid("online")])
        self.ok(t("POST", f"chat/-{c}", dict(text="для групи")))
        self.assertIn("для групи", str(o("GET", f"chat/-{c}")[1]))
        self.assertEqual(self.c["marketing"]("GET", f"chat/-{c}")[0], 404)
        self.assertEqual(self.c["marketing"]("POST", f"chat/-{c}", dict(text="х"))[0], 404)

    def test_z_feed_misc(self):
        t, o = self.c["teacher"], self.c["online"]
        p = self.new("posts", t, text="Новина")
        self.assertEqual(o("PUT", f"posts/{p}", dict(text="х"))[0], 403)
        self.assertEqual(o("DELETE", f"posts/{p}")[0], 403)
        self.ok(o("POST", f"like/posts/{p}"))
        self.ok(o("POST", f"posts/{p}/activity", dict(kind="comment", text="Клас")))
        r = next(x for x in t("GET", "feed")[1] if x["id"] == p)
        self.assertEqual((r["likes"], r["liked"], len(r["comments"])), (1, False, 1))
        x = self.new("tasks", title="А")
        y = self.new("tasks", title="Б", parent_id=x)
        self.assertEqual(self.a("PUT", f"tasks/{x}", dict(parent_id=y))[0], 400)
        s = self.new("sms", title="С", audience="students", text="т")
        self.assertGreater(self.a("GET", f"sms/{s}")[1]["recipients"], 0)
        self.assertEqual(o("PUT", "settings/theme", dict(name="blue"))[0], 403)
        self.ok(o("POST", "time", dict(start="2025-01-01T10:00", end="2025-01-01T12:30")))
        self.assertEqual(o("GET", "time?from=2025-01-01&to=2025-01-01")[1][0]["hours"], 2.5)
        self.assertEqual(o("POST", "time", dict(start="2025-01-01T10:00", end="2025-01-01T09:30"))[0], 400)

    def test_z_documents(self):
        """Власний текст документа, приховані договори, опис форм."""
        a, me = self.a, self.a("GET", "me")[1]
        for n, e in me["entities"].items():
            keys = {f["key"] for f in e["fields"]}
            flat = [k for col in (e["view"].get("form") or []) for x in col for k in (x if isinstance(x, list) else [x])]
            self.assertTrue(set(k for k in flat if k in keys or k.islower()) <= keys, n)
            self.assertEqual(len(flat), len(set(flat)), n)
        i = a("GET", "contracts?size=1")[1]["rows"][0]["id"]
        base = a("GET", f"print/contracts/{i}")[1]
        self.assertFalse(base["blocks"])
        self.assertNotIn("{{", json.dumps(base, ensure_ascii=False).replace("{{ПОЗИЦІЇ}}", "").replace("{{позиції}}", ""))
        bl = [dict(t="h", a="center", r=[dict(s="<b>Мій</b> договір", b=1, x="зайве")]), dict(t="script", a="url(x)", r=[dict(s="Текст")]), dict(t="items", a="", r=[])]
        self.assertEqual(a("PUT", f"print/contracts/{i}", dict(blocks=bl))[0], 200)
        d = a("GET", f"print/contracts/{i}")[1]
        self.assertEqual(d["blocks"], [dict(t="h", a="center", r=[dict(s="<b>Мій</b> договір", b=1)]), dict(t="p", a="", r=[dict(s="Текст")]), dict(t="items", a="", r=[])])
        self.assertFalse(d["stale"])
        self.assertFalse(a("GET", f"print/contracts/{i}?template={d['template']}")[1]["blocks"])
        for bad in ("текст", [1], [dict(t="p", r=[1])], [{}]):
            self.assertEqual(a("PUT", f"print/contracts/{i}", dict(blocks=bad))[0], 400, bad)
        self.assertEqual(a("PUT", "print/leads/1", dict(blocks=bl))[0], 404)
        self.assertEqual(a("PUT", "print/contracts/999999", dict(blocks=bl))[0], 404)
        self.assertEqual(self.c["marketing"]("PUT", f"print/contracts/{i}", dict(blocks=bl))[0], 403)
        self.assertIn("changes", a("GET", f"contracts/{i}")[1]["_rel"])
        self.assertEqual(a("PUT", f"print/contracts/{i}", dict(blocks=None))[0], 200)
        self.assertFalse(a("GET", f"print/contracts/{i}")[1]["blocks"])

    def test_z_lead_card(self):
        a = self.a
        st = {x["value"]: x["id"] for x in a("GET", "me")[1]["lists"]["lead_status"]}
        m = self.new("parents", first_name="Олена", phone="+380507770001")
        i = self.new("leads", first_name="Олена", phone="+380507770001", child_first="Лев", status_id=st["Новий лід"], mother_id=m)
        j = self.new("leads", first_name="Інша", phone="+380507770001", status_id=st["Новий лід"])
        self.ok(a("PUT", f"leads/{i}", dict(status_id=st["Екскурсія"], forecast="won")))
        self.assertEqual(a("PUT", f"leads/{i}", dict(forecast="хтозна"))[0], 400)
        r = a("GET", f"leads/{i}")[1]["_rel"]
        self.assertEqual([x["id"] for x in r["doubles"]], [j])
        self.assertEqual(r["stages"], {str(st["Новий лід"]): 0, str(st["Екскурсія"]): 0})
        self.assertEqual(r["changes"][0]["diff"], {"forecast": [None, "won"]})
        self.assertEqual((r["mother"]["id"], r["father"], r["work_days"]), (m, None, 0))
        s = self.ok(a("POST", f"leads/{i}/convert"))["id"]  # мати вже вказана: удруге як контакт не додається
        x = a("GET", f"students/{s}")[1]
        self.assertEqual((x["mother_id"], x["guardian_id"]), (m, None))
        r = self.c["marketing"]("GET", f"leads/{i}")[1]["_rel"]  # без права на учнів і фінанси
        for k in ("mother", "contracts", "invoices"):
            self.assertNotIn(k, r)
        self.assertEqual(self.c["online"]("GET", f"leads/{i}")[0], 404)

    # ---------- налаштування, довідники, масові дії ----------
    def test_y_config(self):
        a = self.a
        d = self.ok(a("GET", "config"))
        self.assertIn("Ліди", d["tabs"])
        self.ok(a("PUT", "config", dict(inv_days=9)))
        self.assertEqual(self.ok(a("GET", "config"))["values"]["inv_days"], 9)
        self.assertEqual(a("PUT", "config", dict(inv_days="багато"))[0], 400)
        self.assertEqual(self.c["manager1"]("PUT", "config", dict(inv_days=1))[0], 403)
        self.assertEqual(self.c["manager1"]("GET", "config")[0], 403)
        self.ok(a("PUT", "prefs/rows", dict(value="100")))
        self.assertEqual(self.ok(a("GET", "me"))["prefs"]["rows"], "100")
        self.assertEqual(a("PUT", "prefs/other", dict(value=1))[0], 400)

    def test_y_lists(self):
        a, m = self.a, self.c["manager1"]
        i = self.ok(a("POST", "lists", dict(list="tag", value="Проба", color="#112233", pos=1)))["id"]
        d = self.ok(a("GET", "listinfo/tag"))
        self.assertEqual((d["rows"][0]["id"], d["rows"][0]["color"]), (i, "#112233"))
        lead = self.new("leads", last_name="Списковий", first_name="А", phone="+380000000771", status_id=self.li("lead_status", "new"), manager_id=self.uid("manager1"), tags=[i])
        self.assertEqual(a("DELETE", f"lists/{i}")[0], 400)
        self.ok(a("PUT", f"leads/{lead}", dict(tags=[])))
        self.assertEqual(m("DELETE", f"lists/{i}")[0], 403)
        self.ok(a("DELETE", f"lists/{i}"))
        self.assertEqual(a("DELETE", f"lists/{self.li('lead_status', 'new')}")[0], 400)

    def test_y_bulk_leads(self):
        a = self.a
        m1, m2 = self.uid("manager1"), self.uid("manager2")
        ids = [self.new("leads", last_name=f"Масовий{n}", first_name="Б", phone=f"+38000000078{n}", status_id=self.li("lead_status", "new"), manager_id=m1) for n in range(2)]
        t = self.new("tasks", title="Для ліда", lead_id=ids[0], assignee_id=m1)
        st = self.ok(a("GET", "students?size=1"))["rows"][0]["id"]
        self.ok(a("POST", "bulk/leads", dict(ids=ids, set=dict(manager_id=m2), cascade=["tasks"])))
        self.assertEqual(self.ok(a("GET", f"tasks/{t}"))["assignee_id"], m2)
        self.assertEqual(self.ok(a("GET", f"leads/{ids[1]}"))["manager_id"], m2)
        self.ok(a("POST", "bulk/leads", dict(ids=ids, student=st)))
        self.assertEqual(self.ok(a("GET", f"leads/{ids[0]}"))["student_id"], st)
        self.assertIn(a("POST", "bulk/leads", dict(ids=ids, student=10 ** 6))[0], (400, 404))
        self.assertIn(self.c["teacher"]("POST", "bulk/leads", dict(ids=ids, delete=True))[0], (403, 404))

    def test_y_filters(self):
        a = self.a
        s = [self.li("lead_status", "new"), self.li("lead_status", "refused")]
        n = [self.ok(a("GET", f"leads?size=1&f_status_id={x}"))["total"] for x in s]
        self.assertEqual(self.ok(a("GET", f"leads?size=1&f_status_id={s[0]},{s[1]}"))["total"], sum(n))
        for name, vs in self.ok(a("GET", "me"))["views"].items():
            for v in vs:
                self.ok(a("GET", f"{name}?size=5&f_view={v[0]}"))
        self.assertEqual(a("GET", "leads?f_view=1%27")[0], 400)

    def test_y_import(self):
        a = self.a
        rows = [["Прізвище", "Ім'я ліда", "Телефон ліда", "Щось"], ["Імпортний", "Вася", "+380000000791", "x"], ["Поганий", "Рядок", "не телефон", ""]]
        before = self.ok(a("GET", "leads?size=1"))["total"]
        d = self.ok(a("POST", "import/leads", dict(rows=rows, dry=True)))
        self.assertEqual((d["ok"], d["failed"], d["skipped"]), (1, 1, ["Щось"]))
        self.assertEqual(self.ok(a("GET", "leads?size=1"))["total"], before)
        self.ok(a("POST", "import/leads", dict(rows=rows, dry=False)))
        self.assertEqual(self.ok(a("GET", "leads?size=1"))["total"], before + 1)
        self.assertEqual(self.c["teacher"]("POST", "import/leads", dict(rows=rows, dry=True))[0], 403)

    def test_y_roles(self):
        a = self.a
        i = self.ok(a("POST", "roles", dict(name="Тимчасова")))["id"]
        self.ok(a("DELETE", f"roles/{i}"))
        used = next(r["id"] for r in self.ok(a("GET", "roles")) if r["is_admin"])
        self.assertEqual(a("DELETE", f"roles/{used}")[0], 400)

    def test_y_audit_and_profile(self):
        a, m = self.a, self.c["manager1"]
        self.new("leads", last_name="Журнальний", first_name="В", phone="+380000000795", status_id=self.li("lead_status", "new"))
        d = self.ok(a("GET", "audit?entity=leads"))
        self.assertTrue(d["rows"] and all(r["entity"] == "leads" for r in d["rows"]))
        self.assertEqual(m("GET", "audit")[0], 403)
        self.ok(m("GET", f"profile/{self.uid('manager1')}?from={T}&to={T}"))
        self.assertEqual(m("GET", f"profile/{self.uid('admin')}?from={T}&to={T}")[0], 403)

    def test_y_calendar(self):
        a = self.a
        s = self.new("events", title="Зустріч", start=T + " 10:00", end=T + " 11:00")
        ev = self.ok(a("GET", "calendar?month=" + T[:7]))
        self.assertTrue(any(e["entity"] == "events" and e["id"] == s for e in ev))
        self.assertTrue(all(isinstance(e["text"], str) for e in ev))
        self.assertLessEqual(len(self.ok(a("GET", "calendar?mine=1&month=" + T[:7]))), len(ev))


    # ---------- додаткові перевірки ----------
    def test_y_more_filters(self):
        a = self.a
        s, c = self.contract(price="1500")
        n = lambda q: self.ok(a("GET", q))["total"]
        self.assertEqual(n("students?size=1&f_view=none") + n("students?size=1&f_view=i_no") >= n("students?size=1&f_view=none,i_no"), True)
        self.assertLess(n("students?size=1&f_view=mine,j_yes,p_yes"), n("students?size=1"))
        self.assertEqual(a("GET", "students?f_view=none,1%27")[0], 400)
        self.bad(self.c["marketing"]("GET", "students?f_view=i_late"), 403) if self.c["marketing"]("GET", "students")[0] == 403 else self.bad(self.c["marketing"]("GET", "students?f_view=i_late"))
        st = self.li("lead_status", "new")
        i = self.new("leads", last_name="Мітка", first_name="А", phone="+380000000811", status_id=st, utm_source="Google_ads%", contacted=True)
        self.assertEqual(n("leads?f_utm_source=google_ads%25"), 1)
        self.assertEqual(n("leads?f_utm_source=x%25y"), 0)
        self.assertEqual(self.ok(a("GET", f"leads/{i}"))["last_contact"], T)
        t = self.new("tunnels", title="Тунель", from_id=st, to_id=self.li("lead_status", "qualify"), hours=5, active=True)
        self.assertEqual(n(f"leads?size=1&f_in_tunnel={t}"), n(f"leads?size=1&f_status_id={st}"))
        self.assertEqual(n("invoices?size=1&f_pay=999999"), 0)
        self.assertEqual(n("payments?size=1&f_company=999999"), 0)
        p = self.new("projects", title="Прихований", hide_tasks=True)
        self.new("tasks", title="У прихованому", project_id=p)
        self.assertEqual(n("tasks?size=1") - n("tasks?size=1&f_shown=1"), 1)
        self.ok(a("GET", f"notifications?kind=tasks&from={T}&to={T}"))

    def test_y_more_docs(self):
        a = self.a
        s, c = self.contract(price="1234.50")
        lead = self.new("leads", last_name="Контактна", first_name="Ніна", phone="+380000000812", city="Київ", status_id=self.li("lead_status", "new"))
        x = self.ok(a("GET", f"proposals/{self.new('proposals', title='П', date=T, lead_id=lead, items=[dict(n='Послуга', q=1, p=100, d=0)])}"))
        self.assertEqual((x["phone"], x["city"], x["contact"]), ("+380000000812", "Київ", "Контактна Ніна"))
        self.ok(a("PUT", "config", dict(inv_words=True, inv_debt=True, inv_show_pays=True, inv_terms="Оплата за 5 днів", abc_a=70)))
        i = self.new("invoices", student_id=s, date=T, due=T, amount="1234.50", client_note="Дякуємо")
        d = dict(self.ok(a("GET", f"print/invoices/{i}"))["more"])
        self.assertEqual(d["Сума словами"], "Одна тисяча двісті тридцять чотири гривні 50 коп.")
        self.assertEqual((d["Умови"], d["Примітка"]), ("Оплата за 5 днів", "Дякуємо"))
        self.ok(a("PUT", "config", dict(inv_words=False, inv_debt=False, inv_show_pays=False, inv_terms="", abc_a=80)))
        self.bad(a("PUT", "config", dict(pdf_head="red;x")))
        e = self.new("expenses", title="Книжки", date=T, amount="300", cat_id=self.li("expense_cat"), student_id=s, auto_inv=True)
        inv = self.ok(a("GET", f"expenses/{e}"))["invoice_id"]
        self.assertEqual(self.ok(a("GET", f"invoices/{inv}"))["amount"], 300)
        import plus
        self.assertEqual([plus.words(x) for x in (0, 100, 2100, 1100000, 200000000)], ["Нуль гривень 00 коп.", "Одна гривня 00 коп.", "Двадцять одна гривня 00 коп.", "Одинадцять тисяч гривень 00 коп.", "Два мільйони гривень 00 коп."])

    def test_y_more_rules(self):
        a, m = self.a, self.c["manager1"]
        self.ok(a("PUT", "config", dict(export_who="admin", import_who="admin", task_need_due=True, task_only_creator=True, lead_lock=True, lead_remind=2)))
        try:
            self.bad(m("GET", "export/leads"), 403)
            self.assertEqual(a("GET", "export/leads")[0], 200)
            self.assertEqual((self.ok(m("GET", "me"))["can_import"], self.ok(m("GET", "me"))["can_export"]), ([], False))
            self.bad(m("POST", "import/leads", dict(rows=[["Телефон"], ["1"]], dry=True)), 403)
            self.bad(a("POST", "tasks", dict(title="Без строку")))
            t = self.new("tasks", title="Зі строком", due=T, assignee_id=self.uid("manager1"))
            self.bad(m("PUT", f"tasks/{t}", dict(status_id=self.li("task_status", "done"))))
            self.ok(a("PUT", f"tasks/{t}", dict(status_id=self.li("task_status", "done"))))
            i = self.new("leads", last_name="Замок", first_name="А", child_first="Б", phone="+380000000813", status_id=self.li("lead_status", "new"), manager_id=self.uid("manager1"))
            self.assertEqual(len(self.ok(m("GET", f"leads/{i}"))["_rel"]["reminders"]), 1)
            self.ok(a("POST", f"leads/{i}/convert"))
            self.bad(m("PUT", f"leads/{i}", dict(city="Львів")))
        finally:
            self.ok(a("PUT", "config", dict(export_who="all", import_who="all", task_need_due=False, task_only_creator=False, lead_lock=False, lead_remind=0)))

    def test_y_more_client(self):
        a = self.a
        s, c = self.contract()
        pid = self.new("parents", first_name="Ганна", phone="+380507770055")
        self.ok(a("PUT", f"students/{s}", dict(mother_id=pid)))
        self.ok(a("PUT", f"clients/{pid}", dict(login="mama.projects", password="client-pass-2", active=True)))
        self.new("projects", title="Невидимий", student_id=s)
        p = self.new("projects", title="Видимий", student_id=s, client_see=True, by_hand=40)
        self.new("tasks", title="Внутрішнє", student_id=s, project_id=p)
        self.new("tasks", title="Для батьків", student_id=s, client_see=True)
        k = Client(self.port)
        self.ok(k("POST", "public/login", dict(login="mama.projects", password="client-pass-2")))
        d = self.ok(k("GET", "public/me"))
        self.assertEqual([(x["title"], x["progress"], x["tasks"], x["hours"]) for x in d["projects"]], [("Видимий", 40, [], None)])
        self.assertEqual([x["title"] for x in d["tasks"]], ["Для батьків"])
        self.assertIn("time", self.ok(a("GET", f"projects/{p}"))["_rel"])


def item_code(lists, name, i):
    return next(x["code"] for x in lists[name] if x["id"] == i)


if __name__ == "__main__":
    unittest.main()
