"""Наповнення нової бази вигаданими даними. Імена, телефони та пошта несправжні:
код оператора 00 не існує, домен example.com зарезервований для прикладів."""
import os
import random
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path

import core
import extra  # noqa: F401  реєструє правила додаткових розділів
import more  # noqa: F401

SUR = ["Вербовий", "Калиновий", "Липовий", "Ясеновий", "Кленовий", "Березовий", "Дубовий", "Грабовий", "Тополевий", "Барвінковий",
       "Волошковий", "Маковий", "Ромашковий", "Соняшний", "Зоряний", "Хмаровий", "Вітряний", "Громовий", "Сніговий", "Озерний"]
MEN = ["Андрій", "Богдан", "Віталій", "Дмитро", "Євген", "Іван", "Максим", "Назар", "Олег", "Роман", "Сергій", "Тарас"]
WOM = ["Анна", "Вікторія", "Галина", "Дарина", "Ірина", "Катерина", "Людмила", "Марія", "Наталія", "Оксана", "Софія", "Юлія"]
USERS = [("admin", "Адміністратор Демо", "Адміністратор"), ("manager1", "Менеджер Перший", "Менеджер з продажу"),
         ("manager2", "Менеджер Другий", "Менеджер з продажу"), ("marketing", "Маркетолог Демо", "Маркетинг"),
         ("teacher", "Співробітник Демо", "Співробітник"), ("online", "Онлайн Демо", "Онлайн школа")]
R = random.Random(42)


def fem(s):
    return s[:-2] + "а"


def build(db, logins):
    db = Path(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    tmp = db.with_suffix(".new")
    tmp.unlink(missing_ok=True)
    con = core.connect(tmp)
    core.init(con)
    con.execute("PRAGMA journal_mode=DELETE")
    lines = ["Тестові входи до СРМ з вигаданими даними. Паролі випадкові, створені для цієї бази.", ""]
    with core.tx(con):
        for login, name, role in USERS:
            pw = secrets.token_urlsafe(9)
            rid = con.execute("SELECT id FROM roles WHERE name=?", (role,)).fetchone()[0]
            con.execute("INSERT INTO users(login,name,role_id,pass) VALUES(?,?,?,?)", (login, name, rid, core.hash_pass(pw)))
            lines.append(f"{role}: {login} / {pw}")
        fill(con)
        fill_more(con)
        fill_v3(con)
    con.close()
    Path(logins).write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, db)


def fill(con):
    today = date.today()
    users = {r["login"]: core.load_user(con, r["id"]) for r in con.execute("SELECT id,login FROM users").fetchall()}
    mgrs = [users["manager1"], users["manager2"]]
    ids = lambda lst, grp=None: [r[0] for r in con.execute(
        "SELECT id FROM lists WHERE list=? AND (? IS NULL OR grp=?) ORDER BY position", (lst, grp, grp))]
    L = {k: ids(k) for k in ("lead_source", "lead_type", "location", "class", "lead_reason", "messenger", "company", "pay_method",
                             "discount_reason", "package", "sex", "call_result", "academic_year", "priority", "task_status", "contract_type")}
    main, camp = ids("lead_status", "main"), ids("lead_status", "campaign")
    refused = core.lid(con, "lead_status", "refused")
    phone = lambda: f"+38000{R.randint(1000000, 9999999)}"
    iso = lambda d: d.isoformat()

    def person(child=False):
        girl, s = R.random() < .5, R.choice(SUR)
        return dict(last_name=fem(s) if girl else s, first_name=R.choice(WOM if girl else MEN)), girl, s

    def back(table, i, d):
        con.execute(f"UPDATE {table} SET created_at=? WHERE id=?", (f"{d} {R.randint(9, 17):02d}:{R.randint(0, 59):02d}:00", i))

    for n in range(140):
        u = R.choice(mgrs)
        born = today - timedelta(R.randint(0, 180))
        p, _, s = person()
        c, girl, _ = person()
        k = R.random()
        level = 1 + min(5, int(R.expovariate(.55))) if k < .9 else 0
        path = main[1:level + 1] if level else main[:1]
        lost = level and level < 6 and R.random() < .35
        if n % 14 == 0:
            path, lost = camp[:R.randint(1, 4)], False
        i = core.save(con, u, "leads", dict(
            **p, phone=phone(), email=f"lead{n + 1}@example.com", child_last=fem(s) if girl else s, child_first=c["first_name"],
            child_birth=iso(today - timedelta(R.randint(1100, 5800))), type_id=R.choice(L["lead_type"][:4]), status_id=path[0],
            source_id=R.choice(L["lead_source"]), location_id=R.choice(L["location"][:7]), class_id=R.choice(L["class"]),
            year_id=L["academic_year"][4], messenger_id=R.choice(L["messenger"]), manager_id=u["id"]))
        d = born
        con.execute("DELETE FROM lead_stages WHERE lead_id=?", (i,))
        for st in path + ([refused] if lost else []):
            con.execute("INSERT INTO lead_stages(lead_id,status_id,at) VALUES(?,?,?)", (i, st, f"{iso(d)} 12:00:00"))
            d = min(today, d + timedelta(R.randint(1, 9)))
        last = refused if lost else path[-1]
        open_ = not lost and last != main[6]
        con.execute("UPDATE leads SET status_id=?,reason_id=?,next_date=?,next_note=? WHERE id=?",
                    (last, R.choice(L["lead_reason"]) if lost else None, iso(today + timedelta(R.randint(-4, 14))) if open_ else None,
                     R.choice(["Зателефонувати", "Уточнити дату екскурсії", "Надіслати умови", "Нагадати про тестування"]) if open_ else None, i))
        back("leads", i, iso(born))
        if R.random() < .7:
            con.execute("INSERT INTO activities(entity,entity_id,kind,text,call_result_id,user_id,at) VALUES('leads',?,'call',?,?,?,?)",
                        (i, "Перша розмова з родиною (приклад)", R.choice(L["call_result"]), u["id"], f"{iso(min(today, born + timedelta(1)))} 11:00:00"))

    active = core.lid(con, "client_status", "active")
    for n in range(60):
        u = R.choice(mgrs)
        s = R.choice(SUR)
        mom = core.save(con, u, "parents", dict(last_name=fem(s), first_name=R.choice(WOM), phone=phone(), email=f"mama{n + 1}@example.com",
                                               profession=R.choice(["ІТ", "Медицина", "Торгівля", "Освіта", "Будівництво"])))
        dad = core.save(con, u, "parents", dict(last_name=s, first_name=R.choice(MEN), phone=phone(), email=f"tato{n + 1}@example.com")) if R.random() < .7 else None
        for kid in range(2 if n % 9 == 0 else 1):
            girl = R.random() < .5
            cls = R.randrange(len(L["class"]))
            loc = R.choice(L["location"][:7])
            st = core.save(con, u, "students", dict(
                last_name=fem(s) if girl else s, first_name=R.choice(WOM if girl else MEN), sex_id=L["sex"][0 if girl else 1],
                birth=iso(today - timedelta(365 * (3 + cls) + R.randint(0, 360))), location_id=loc, class_id=L["class"][cls],
                year_id=L["academic_year"][4], status_id=active, manager_id=u["id"], mother_id=mom, father_id=dad,
                cert_added=R.random() < .8, score_ua=R.randint(6, 12), score_math=R.randint(6, 12), score_en=R.randint(6, 12)))
            signed = today - timedelta(R.randint(5, 200))
            code = R.choice(["t1", "t2", "t4", "t9", "t9"])
            c = core.save(con, u, "contracts", dict(
                date=iso(signed), student_id=st, payer_id=mom, year_id=L["academic_year"][4], type_id=L["contract_type"][1 if cls < 4 else 0],
                company_id=R.choice(L["company"][:4]), location_id=loc, class_id=L["class"][cls], package_id=R.choice(L["package"]),
                price=R.choice([180000, 240000, 310000, 365000]), discount=10 if kid else 0, discount_reason_id=L["discount_reason"][0] if kid else None,
                payment_type_id=core.lid(con, "payment_type", code), start=iso(signed), end=iso(signed + timedelta(300)), manager_id=u["id"],
                status_id=core.lid(con, "contract_status", "signed" if R.random() < .88 else R.choice(["draft", "sent"])),
                original_received=R.random() < .7))
            back("students", st, iso(signed))
            back("contracts", c, iso(signed))
            core.set_schedule(con, u, c, dict(first_due=iso(signed + timedelta(7)), count=int(code[1:])))
            if core.lcode(con, con.execute("SELECT status_id FROM contracts WHERE id=?", (c,)).fetchone()[0]) != "signed":
                continue
            for it in con.execute("SELECT * FROM installments WHERE contract_id=? ORDER BY due", (c,)).fetchall():
                due = date.fromisoformat(it["due"])
                if due > today + timedelta(20):
                    break
                inv = core.invoice_installment(con, u, it["id"])
                day = max(signed, due - timedelta(14))
                con.execute("UPDATE invoices SET date=? WHERE id=?", (iso(min(day, today)), inv))
                k = R.random()
                if due <= today and k < .93:
                    con.execute("SAVEPOINT p")
                    core.save(con, u, "payments", dict(
                        invoice_id=inv, date=iso(max(signed, due - timedelta(R.randint(0, 6)))), method_id=L["pay_method"][0 if R.random() < .85 else 1],
                        amount=it["amount"] / 100 if k < .88 else round(it["amount"] / 200)))
                    con.execute("RELEASE p")
    for n, t in enumerate(["Підготувати день відкритих дверей", "Оновити прайс на 27-28 н.р.", "Перевірити оригінали договорів",
                           "Зателефонувати боржникам", "Скласти графік екскурсій", "Підсумувати тестування", "Узгодити табір",
                           "Надіслати нагадування про оплату", "Оновити опис на сайті", "Підготувати звіт за місяць"] * 2):
        by = users["admin"]
        who = R.choice([users[k] for k in ("manager1", "manager2", "marketing", "teacher", "admin")])
        core.save(con, by, "tasks", dict(
            title=t if n < 10 else t + " (повторно)", status_id=R.choice(L["task_status"]), priority_id=R.choice(L["priority"]),
            start=iso(today - timedelta(3)), due=iso(today + timedelta(R.randint(-3, 18))), assignee_id=who["id"],
            checklist=[dict(t="Зібрати дані", d=True), dict(t="Погодити з керівником", d=False)] if n % 3 == 0 else []))
    con.execute("DELETE FROM audit")


def fill_more(con):
    """Вигадані дані для розділів другої версії."""
    r, today = random.Random(7), date.today()
    iso = lambda d: d.isoformat()
    day = lambda a, b: iso(today + timedelta(r.randint(a, b)))
    users = {x["login"]: core.load_user(con, x["id"]) for x in con.execute("SELECT id,login FROM users").fetchall()}
    admin = users.get("admin") or next(u for u in users.values() if u["is_admin"])
    staff = list(users.values())
    ids = lambda lst: [x[0] for x in con.execute("SELECT id FROM lists WHERE list=? AND active=1 ORDER BY position", (lst,))]
    L = {k: ids(k) for k in ("tag", "heard", "extra", "price_cat", "unit", "proposal_status", "expense_cat", "project_status", "project_stage", "task_type", "kb_cat",
                             "mail_status", "todo_kind", "call_result", "location", "lead_source", "pay_method", "company")}
    add = lambda name, **d: core.save(con, admin, name, d)
    leads = con.execute("SELECT id,phone,manager_id FROM leads WHERE deleted_at IS NULL").fetchall()
    kids = con.execute("SELECT id,mother_id FROM students WHERE deleted_at IS NULL").fetchall()
    for x in leads:
        con.execute("UPDATE leads SET tags=?,heard_ids=?,amount=? WHERE id=?", (f"[{r.choice(L['tag'])}]" if r.random() < .3 else None, f"[{r.choice(L['heard'])}]", r.choice([180000, 240000, 310000]) * 100, x["id"]))
    for x in kids:
        con.execute("UPDATE students SET extra_ids=?,food=?,security_note=? WHERE id=?", (f"[{r.choice(L['extra'])}]" if r.random() < .5 else None, "Без горіхів (приклад)" if r.random() < .15 else None, "Лише батькам (приклад)", x["id"]))
    # ліди, що вже стали учнями: пов'язати частину для звітів про рекламу
    won = core.lid(con, "lead_status", "won")
    for x, k in zip(con.execute("SELECT id FROM leads WHERE status_id=? AND student_id IS NULL", (won,)).fetchall(), kids):
        con.execute("UPDATE leads SET student_id=? WHERE id=?", (k["id"], x["id"]))
    price = [("Навчання, місяць", 26000, 13), ("Садок, місяць", 21000, 1), ("Preschool, місяць", 18500, 4), ("Дистанційне навчання, рік", 48000, 11), ("Онлайн школа, місяць", 9500, 6),
             ("Живопис, 8 занять", 2400, 3), ("Робототехніка, 8 занять", 3200, 3), ("Шахи, 8 занять", 2000, 3), ("Табір, зміна", 14500, 16), ("Харчування, місяць", 5200, 9)]
    for t, p, c in price:
        add("prices", title=t, price=p, cat_id=L["price_cat"][c % len(L["price_cat"])], unit_id=L["unit"][0])
    pick = lambda: [dict(n=t, q=r.randint(1, 9), p=p, d=r.choice([0, 0, 5, 10])) for t, p, _ in r.sample(price, r.randint(1, 3))]
    for n in range(18):
        x = r.choice(leads)
        add("proposals", date=day(-90, 0), title="Пропозиція навчання (приклад)", lead_id=x["id"], open_till=day(1, 30), items=pick(), status_id=r.choice(L["proposal_status"]), manager_id=x["manager_id"])
    for x in con.execute("SELECT id,price FROM contracts ORDER BY id LIMIT 30").fetchall():  # позиції в суму договору
        con.execute("UPDATE contracts SET items=? WHERE id=?", (f'[{{"n":"{r.choice(price)[0]}","q":1.0,"p":{x["price"]},"d":0}}]', x["id"]))
    for x in con.execute("SELECT id,student_id,amount FROM v_invoices WHERE status='paid' ORDER BY id LIMIT 12").fetchall():
        add("waybills", date=day(-60, 0), student_id=x["student_id"], invoice_id=x["id"], method_id=L["pay_method"][0], signed=r.random() < .7, items=[dict(n="Освітні послуги", q=1, p=x["amount"] / 100)])
    for n in range(60):
        ad = r.random() < .4
        add("expenses", title="Реклама (приклад)" if ad else "Витрати школи (приклад)", cat_id=L["expense_cat"][0], date=day(-180, 0), amount=r.randint(8, 160) * 500,
            location_id=r.choice(L["location"][:7]), company_id=L["company"][0], source_id=r.choice(L["lead_source"][6:14]) if ad else None, in_romi=ad, campaign="Осінній набір" if ad else None)
    projects = [add("projects", title=t, status_id=L["project_status"][s], stage_id=r.choice(L["project_stage"]), start=day(-40, -5), due=day(10, 80), manager_id=r.choice(staff)["id"], members=[u["id"] for u in r.sample(staff, 3)])
                for t, s in (("День відкритих дверей", 1), ("Літній табір", 0), ("Оновлення сайту", 1), ("Набір 27-28 н.р.", 1))]
    for x in con.execute("SELECT id FROM tasks").fetchall():
        con.execute("UPDATE tasks SET type_id=?,project_id=?,hot=?,important=? WHERE id=?", (r.choice(L["task_type"]), r.choice(projects + [None]), r.random() < .2, r.random() < .3, x["id"]))
    for n in range(80):
        x, w = r.choice(leads), r.choice(["in", "in", "out", "out", "missed"])
        add("calls", at=f"{day(-60, 0)} {r.randint(9, 17):02d}:{r.randint(0, 59):02d}", direction=w, phone=x["phone"], lead_id=x["id"], manager_id=x["manager_id"], minutes=0 if w == "missed" else r.randint(1, 14),
            result_id=None if w == "missed" else r.choice(L["call_result"]))
    q0, q1 = date(today.year, (today.month - 1) // 3 * 3 + 1, 1), core.add_months(date(today.year, (today.month - 1) // 3 * 3 + 1, 1), 3) - timedelta(1)
    for t, k, v in (("Нові ліди за квартал", "leads", 90), ("Договори за квартал", "contracts", 40), ("Оплати за квартал", "paid", 6000000)):
        add("goals", title=t, kind=k, target=v, start=iso(q0), end=iso(q1), manager_id=None)
    add("announcements", title="Вітаємо в новій СРМ", date=iso(today), text="Це приклад оголошення. Його бачать усі співробітники.")
    add("announcements", title="Графік на свята (приклад)", date=day(-5, -2), text="Тут може бути графік роботи шкіл.")
    for t, c in (("Як провести екскурсію", 1), ("Відповіді на заперечення щодо ціни", 3), ("Документи для зарахування", 0), ("Супровід дітей з інклюзією", 2)):
        add("articles", title=t + " (приклад)", cat_id=L["kb_cat"][c], text="Приклад статті бази знань.\n\n1. Перший крок.\n2. Другий крок.\n3. Третій крок.")
    add("surveys", title="Коли провести командну зустріч?", options="Понеділок\nСереда\nП'ятниця", start=iso(today), end=day(7, 14), anonymous=False)
    top = add("departments", title="Дирекція", head_id=admin["id"], members=[admin["id"]])
    for t, m in (("Відділ продажів", ["manager1", "manager2"]), ("Маркетинг", ["marketing"]), ("Викладачі", ["teacher", "online"])):
        m = [users[k]["id"] for k in m if k in users]
        add("departments", title=t, parent_id=top, head_id=m[0] if m else None, members=m)
    for t in ("Про відпустку (приклад)", "Про призначення (приклад)"):
        add("orders", title=t, date=day(-30, 0), employee_id=r.choice(staff)["id"], signed=r.random() < .5, text="Текст наказу для прикладу.")
    for n in range(4):
        k = r.choice(kids)
        add("outgoing", title="Лист батькам (приклад)", date=day(-30, 0), student_id=k["id"], recipient="Батьки учня", status_id=r.choice(L["mail_status"]), text="Текст листа для прикладу.")
        add("shipments", title="Договір поштою (приклад)", date=day(-30, 0), student_id=k["id"], recipient="Батьки учня", ttn=f"00000000000{n:02d}", status_id=r.choice(L["mail_status"]))
        add("applications", title="Заява про зарахування (приклад)", date=day(-60, 0), student_id=k["id"], parent_id=k["mother_id"], approved=r.random() < .6, text="Прошу зарахувати мою дитину до закладу.")
    st = {x["value"]: x["id"] for x in con.execute("SELECT id,value FROM lists WHERE list='lead_status'")}
    if "Екскурсія" in st and "Комунікація з клієнтом" in st:
        add("tunnels", title="Нагадати після екскурсії (приклад)", from_id=st["Екскурсія"], hours=72, to_id=st["Комунікація з клієнтом"], active=False)
    for u in staff:
        for t, d in (("Переглянути нові ліди", 0), ("Підготувати звіт", 3)):
            core.save(con, u, "todo", dict(title=t, kind_id=L["todo_kind"][0], date=day(d, d)))
        core.save(con, u, "notes", dict(title="Перша нотатка", text="Нотатки бачите лише ви."))
    con.execute("INSERT INTO messages(from_id,to_id,text,at) VALUES(?,0,?,?)", (admin["id"], "Вітаю! Це загальний чат, його бачать усі.", core.now()))
    for n in range(25):
        s = datetime.combine(today - timedelta(r.randint(1, 25)), datetime.min.time()) + timedelta(hours=r.randint(9, 13))
        con.execute("INSERT INTO time_entries(user_id,start,end,note) VALUES(?,?,?,'Приклад')", (r.choice(staff)["id"], str(s), str(s + timedelta(minutes=r.randint(30, 260)))))
    con.execute("DELETE FROM notifications")
    con.execute("DELETE FROM audit WHERE user_id=? AND action='створення' AND at>=?", (admin["id"], core.now()[:15]))


def fill_v3(con):
    """Вигадані дані для розділів третьої версії. Правила, форми й доступ клієнтів створюються вимкненими."""
    r, t = random.Random(9), date.today()
    day = lambda a, b: (t + timedelta(r.randint(a, b))).isoformat()
    admin = core.load_user(con, con.execute("SELECT u.id FROM users u JOIN roles r ON r.id=u.role_id WHERE r.is_admin=1 AND u.active=1 ORDER BY u.id").fetchone()[0])
    one = lambda lst: con.execute("SELECT id FROM lists WHERE list=? AND active=1 ORDER BY position", (lst,)).fetchone()[0]
    add = lambda name, **d: core.save(con, admin, name, d)
    for c, x in (("USD", "41,50"), ("EUR", "45,20")):
        add("currencies", title=c, rate=x, date=t.isoformat())
    add("taxes", title="ПДВ 20%", rate=20)
    add("taxes", title="Без ПДВ", rate=0)
    c0 = one("company")
    add("companies", company_id=c0, full_name="ТОВ «Приклад Освіта»", edrpou="00000000", iban="UA000000000000000000000000000", signer="Прикладний П. П.", signer_post="Директор")
    kids = [x[0] for x in con.execute("SELECT id FROM students WHERE deleted_at IS NULL ORDER BY id LIMIT 30")]
    for title, cost, price in (("Шкільна форма, комплект", 1400, 2100), ("Футболка з логотипом", 220, 390), ("Щоденник", 65, 120), ("Рюкзак", 700, 1150)):
        p = add("products", title=title, cost=cost, price=price, min_qty=10, unit_id=con.execute("SELECT id FROM lists WHERE list='unit' ORDER BY position DESC").fetchone()[0])
        add("moves", date=day(-90, -61), kind="in", product_id=p, store_id=one("store"), qty=40)
        for _ in range(6):
            add("moves", date=day(-60, 0), kind="sale", product_id=p, store_id=one("store"), qty=r.randint(1, 6), student_id=r.choice(kids))
    add("posts", text="Вітаємо! Це стрічка новин: тут можна ділитися новинами, коментувати й ставити вподобання.", pinned=True)
    for a, b in (("Ціна навчання", "Дякуємо за запитання! Надішлемо актуальні ціни після короткої розмови."), ("Запис на екскурсію", "Запрошуємо на екскурсію. Який день і час вам зручні?")):
        add("replies", title=a, topic="Ліди", text=b + " (приклад)")
    m = add("msg_templates", title="Нагадування про оплату (приклад)", kind="sms", text="Нагадуємо про оплату навчання.")
    add("msg_templates", title="Вітальний лист (приклад)", kind="email", subject="Вітаємо", text="Вітаємо у школі!")
    add("sms", title="Нагадування (приклад)", audience="students", template_id=m, text="Нагадуємо про оплату навчання.", date=t.isoformat())
    add("task_templates", title="Новий учень (приклад)", days=5, descr="Документи й знайомство", checklist=[dict(t=x, d=False) for x in ("Зібрати документи", "Додати в AIKOM", "Познайомити з класом")])
    pr = con.execute("SELECT id FROM projects WHERE deleted_at IS NULL ORDER BY id").fetchone()
    if pr:
        for x, d in (("Підготовка", 10), ("Проведення", 30)):
            add("milestones", title=x, project_id=pr[0], due=day(d, d + 5))
    add("processes", title="Подзвонити новому ліду (приклад)", active=False, section="leads", event="create", action="task", text="Подзвонити", days=1)
    add("forms", title="Запис на екскурсію (приклад)", active=False, intro="Залиште контакти, і ми передзвонимо.")
