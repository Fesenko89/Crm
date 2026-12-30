"""Початкові значення довідників. RENAMED: назва в schema.py -> робоча назва."""
V = {'lead_status': [('Кваліфікація', 'qualify', 'main'),
                 ('Новий лід', 'new', 'main'),
                 ('Комунікація з клієнтом', None, 'main'),
                 ('Екскурсія', None, 'main'),
                 ('Тестування', None, 'main'),
                 ('Підписання договору', None, 'main'),
                 ('Оплачено', 'won', 'main'),
                 ('Відмова', 'refused', 'side'),
                 ('Резерв', None, 'side'),
                 ('Питання вирішено', None, 'side'),
                 ('Оплата', None, 'side'),
                 ('Озвучений намір продовжувати співпрацю', None, 'campaign'),
                 ('Направлено договір', None, 'campaign'),
                 ('Утримання', None, 'campaign'),
                 ('Договір підписаний', None, 'campaign'),
                 ('Оплачений', 'campaign_won', 'campaign'),
                 ('Розірвання договору', None, 'campaign')],
 'lead_source': ['Вхідний дзвінок',
                 'Повторне замовлення',
                 'Електронна пошта',
                 'Холодний дзвінок',
                 'Рекомендація клієнта',
                 'Партнери',
                 'Google',
                 'Facebook',
                 'Facebook Messenger',
                 'Instagram',
                 'Instagram Direct',
                 'Telegram',
                 'Viber',
                 'Радіо',
                 'Зовнішня реклама',
                 'Сайт'],
 'lead_reason': ['Нецільовий запит',
                 'Невірно вказаний контакт',
                 'Пошук вакансій',
                 'Пропозиції співпраці',
                 'Помилково залишений контакт',
                 'Інший варіант'],
 'lead_type': ['Школа повного дня', 'Садок', 'Extra Activities', 'Підготовка до школи', 'Табір', 'Мовний табір', 'Діючий клієнт', 'Інші проєкти'],
 'lead_substatus': ['Ідентифікація клієнта',
                    'Відправлена інформація на ознайомлення',
                    'Повторна комунікація',
                    'Не відповідає',
                    'Запланована екскурсія',
                    'Екскурсія проведена',
                    'Екскурсія скасована',
                    'Заплановане тестування',
                    'Тестування проведено',
                    'Направлено договір на ознайомлення',
                    'Договір підписано',
                    'Очікуємо оплати',
                    'Очікує вільного місця'],
 'location': ['Школа Центр', 'Школа Південь', 'Школа Північ', 'Садок Центр', 'Садок Південь', 'Садок Північ', 'Онлайн школа', 'Дистанційне навчання'],
 'academic_year': ['2022-2023', '2023-2024', '2024-2025', '2025-2026', '2026-2027', '2027-2028', '2028-2029'],
 'extra': ['Живопис',
           'Робототехніка',
           'Карате',
           'Футбол',
           'Шахи',
           'Вокал',
           'Гітара',
           'Плавання',
           'Баскетбол',
           'Англійська',
           'Програмування',
           'Театральна майстерня'],
 'sex': ['Жіноча', 'Чоловіча'],
 'client_status': [('Новий клієнт', 'new'), 'Постачальник', ('Постійний клієнт', 'active')],
 'contract_type': ['Школа', 'Садок', 'Табір', 'Додаткова угода'],
 'contract_status': [('Чернетка', 'draft'),
                     ('Відправлено', 'sent'),
                     'На розгляді',
                     ('Підписано', 'signed'),
                     ('Скасовано', 'cancelled'),
                     ('Прострочено', 'overdue'),
                     ('Оплачено', 'paid'),
                     ('Виконано', 'done')],
 'discount_reason': ['Партнерська знижка', 'Друга дитина', 'Третя дитина'],
 'payment_type': [('Повна', 't1'),
                  ('Часткова оплата – 2 транші', 't2'),
                  ('Часткова оплата – 4 транші', 't4'),
                  ('Часткова оплата – 8 траншів', 't8'),
                  ('Часткова оплата – 9 траншів', 't9'),
                  ('Часткова оплата – 12 траншів', 't12'),
                  'Діючі клієнти',
                  'Нові клієнти',
                  ('Індивідуальний графік', 'custom')],
 'pay_method': ['Готівка', 'Безготівковий розрахунок'],
 'proposal_status': [('Чернетка', 'draft'), 'Відправлено', 'Відкрито', 'Переглянуто', 'Виправлено', ('Відхилено', 'refused'), ('Прийнято', 'won')],
 'project_status': [('Не розпочато', 'todo'), 'У процесі', 'В очікуванні', ('Скасовано', 'cancelled'), ('Завершено', 'done')],
 'project_stage': ['Проект реалізований'],
 'expense_cat': ['Закупівлі'],
 'price_cat': ['Школа',
               'Садок',
               'Дошкільна група',
               'Онлайн школа',
               'Дистанційне навчання',
               'Extra Activities',
               'Табори',
               'Додаткові послуги']}
RENAMED = {'sex': {'Дівчинка': 'Жіноча', 'Хлопчик': 'Чоловіча'},
 'client_status': {'Новий': 'Новий клієнт', 'Навчається': 'Постійний клієнт'},
 'payment_type': {'2 транші': 'Часткова оплата – 2 транші',
                  '4 транші': 'Часткова оплата – 4 транші',
                  '8 траншів': 'Часткова оплата – 8 траншів',
                  '9 траншів': 'Часткова оплата – 9 траншів',
                  '12 траншів': 'Часткова оплата – 12 траншів'},
 'project_status': {'У роботі': 'У процесі', 'Призупинено': 'В очікуванні'}}


def apply(con):
    """Один раз приводить довідники наявної бази до значень старої СРМ. Записи не змінюються, зайві значення лише вимикаються."""
    if con.execute("SELECT 1 FROM settings WHERE key='values_v6'").fetchone():
        return
    for lst, vals in V.items():
        have = {r["value"]: dict(r) for r in con.execute("SELECT * FROM lists WHERE list=?", (lst,))}
        for a, b in RENAMED.get(lst, {}).items():
            if a in have and b not in have:
                con.execute("UPDATE lists SET value=? WHERE id=?", (b, have[a]["id"]))
                have[b] = have.pop(a)
        for n, v in enumerate(vals):
            v = (v,) if isinstance(v, str) else v
            code, grp = (*v, None, None)[1:3]
            if v[0] in have:
                con.execute("UPDATE lists SET position=?,active=1,code=coalesce(code,?) WHERE id=?", (n, code, have.pop(v[0])["id"]))
            else:
                con.execute("INSERT INTO lists(list,value,code,grp,position) VALUES(?,?,?,?,?)", (lst, v[0], code, grp, n))
        for n, r in enumerate(have.values()):
            con.execute("UPDATE lists SET position=?,active=? WHERE id=?", (len(vals) + n, 1 if r["code"] else 0, r["id"]))
    for code in ("USD", "EUR"):
        if not con.execute("SELECT 1 FROM currencies WHERE title=? AND deleted_at IS NULL", (code,)).fetchone():
            con.execute("INSERT INTO currencies(title,rate,created_at) VALUES(?,?,datetime('now','localtime'))", (code, "1"))
    con.execute("INSERT INTO settings VALUES('values_v6','1')")
