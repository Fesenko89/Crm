"""Опис даних СРМ: розділи, поля, довідники, ролі.

З цього файлу будується база, перевірка введених даних і форми на екрані.
Щоб додати поле, допишіть рядок у потрібний розділ і перезапустіть програму.
"""
import values


def F(key, label, type="text", **kw):
    return dict(key=key, label=label, type=type, **kw)


PERSON = [
    F("last_name", "Прізвище", table=False),
    F("first_name", "Ім'я", required=True, table=False),
    F("patronymic", "По батькові", table=False),
]
NAME_SQL = "trim(coalesce({t}last_name,'')||' '||coalesce({t}first_name,'')||' '||coalesce({t}patronymic,''))"

# perm: яке право з ролі керує розділом; own: поля, за якими запис вважається «своїм»
ENTITIES = {
    "leads": dict(
        title="Ліди", one="Лід", perm="leads", own=["manager_id", "created_by"], label=NAME_SQL,
        fields=PERSON + [
            F("phone", "Телефон", "phone", required=True, table=True),
            F("email", "Ел. пошта", "email"),
            F("child_last", "Прізвище дитини"),
            F("child_first", "Ім'я дитини", table=True),
            F("child_birth", "Дата народження дитини", "date"),
            F("type_id", "Інтерес", "list", list="lead_type", table=True, filter=True),
            F("status_id", "Статус", "list", list="lead_status", required=True, table=True, filter=True),
            F("substatus_id", "Підстатус", "list", list="lead_substatus"),
            F("reason_id", "Причина відмови", "list", list="lead_reason", filter=True),
            F("source_id", "Джерело", "list", list="lead_source", table=True, filter=True),
            F("location_id", "Школа", "list", list="location", table=True, filter=True),
            F("class_id", "Клас", "list", list="class"),
            F("year_id", "Академічний рік", "list", list="academic_year", filter=True),
            F("extra_id", "Extra Activities", "list", list="extra"),
            F("messenger_id", "Месенджер", "list", list="messenger"),
            F("manager_id", "Відповідальний", "user", table=True, filter=True),
            F("next_date", "Наступний контакт", "date", table=True),
            F("next_note", "Нагадування"),
            F("forecast", "Прогноз менеджера"),
            F("utm_source", "utm_source"), F("utm_medium", "utm_medium"),
            F("utm_campaign", "utm_campaign"), F("utm_content", "utm_content"),
            F("note", "Примітка", "textarea"),
            F("student_id", "Учень", "ref", ref="students", readonly=True),
        ]),
    "students": dict(
        title="Учні", one="Учень", perm="students", label=NAME_SQL,
        fields=PERSON + [
            F("sex_id", "Стать", "list", list="sex"),
            F("birth", "Дата народження", "date", table=True),
            F("location_id", "Школа", "list", list="location", table=True, filter=True),
            F("class_id", "Клас", "list", list="class", table=True, filter=True),
            F("year_id", "Академічний рік", "list", list="academic_year", filter=True),
            F("status_id", "Статус", "list", list="client_status", table=True, filter=True),
            F("manager_id", "Менеджер", "user", table=True, filter=True),
            F("mother_id", "Мати", "ref", ref="parents", table=True),
            F("father_id", "Батько", "ref", ref="parents"),
            F("guardian_id", "Інший представник", "ref", ref="parents"),
            F("cert_added", "Свідоцтво про народження додано", "bool"),
            F("address", "Адреса"),
            F("score_ua", "Оцінка: українська", "number", min=0, max=12),
            F("score_math", "Оцінка: математика", "number", min=0, max=12),
            F("score_en", "Оцінка: англійська", "number", min=0, max=12),
            F("score_psy", "Висновок психолога"),
            F("aikom_in", "Зараховано в AIKOM", "date"),
            F("aikom_out", "Відраховано з AIKOM", "date"),
            F("note", "Примітка", "textarea"),
        ]),
    "parents": dict(
        title="Батьки", one="Контакт", perm="students", label=NAME_SQL,
        fields=PERSON + [
            F("phone", "Телефон", "phone", table=True),
            F("email", "Ел. пошта", "email", table=True),
            F("birth", "Дата народження", "date"),
            F("workplace", "Місце роботи", table=True),
            F("profession", "Сфера діяльності", table=True),
            F("interests", "Інтереси"),
            F("address", "Адреса"),
            F("note", "Примітка", "textarea"),
        ]),
    "contracts": dict(
        title="Договори", one="Договір", perm="contracts", label="{t}number", src="v_contracts",
        fields=[
            F("number", "Номер", readonly=True, table=True),
            F("date", "Дата договору", "date", required=True, table=True),
            F("student_id", "Учень", "ref", ref="students", required=True, table=True),
            F("payer_id", "Платник", "ref", ref="parents"),
            F("year_id", "Академічний рік", "list", list="academic_year", filter=True),
            F("type_id", "Тип", "list", list="contract_type", required=True, table=True, filter=True),
            F("subtype_id", "Підтип", "list", list="contract_subtype"),
            F("main_id", "Основний договір", "ref", ref="contracts"),
            F("company_id", "Юрособа", "list", list="company", filter=True),
            F("location_id", "Школа", "list", list="location", table=True, filter=True),
            F("class_id", "Клас", "list", list="class"),
            F("package_id", "Пакет", "list", list="package"),
            F("price", "Вартість, грн", "money", required=True),
            F("discount", "Знижка, %", "number", min=0, max=100),
            F("discount_reason_id", "Вид знижки", "list", list="discount_reason"),
            F("total", "До сплати, грн", "money", readonly=True, table=True),
            F("payment_type_id", "Тип оплати", "list", list="payment_type"),
            F("start", "Початок дії", "date"),
            F("end", "Закінчення дії", "date"),
            F("study_start", "Старт навчання", "date"),
            F("status_id", "Статус", "list", list="contract_status", required=True, table=True, filter=True),
            F("manager_id", "Менеджер", "user", filter=True),
            F("original_received", "Оригінал отримано", "bool"),
            F("note", "Примітка", "textarea"),
        ],
        computed=[F("paid", "Сплачено, грн", "money", table=True)]),
    "invoices": dict(
        title="Рахунки", one="Рахунок", perm="finance", label="{t}number", src="v_invoices",
        fields=[
            F("number", "Номер", readonly=True, table=True),
            F("date", "Дата", "date", required=True, table=True),
            F("student_id", "Учень", "ref", ref="students", required=True, table=True),
            F("contract_id", "Договір", "ref", ref="contracts", table=True),
            F("company_id", "Юрособа", "list", list="company", filter=True),
            F("due", "Оплатити до", "date", required=True, table=True),
            F("amount", "Сума, грн", "money", required=True, table=True),
            F("purpose", "Призначення платежу"),
            F("note", "Примітка", "textarea"),
        ],
        computed=[F("paid", "Сплачено, грн", "money", table=True),
                  F("status", "Статус", "choice", table=True, filter=True, choices=dict(
                      draft="Чернетка", unpaid="Неоплачено", partial="Частково оплачено",
                      overdue="Прострочено", paid="Сплачено", cancelled="Скасовано"))]),
    "payments": dict(
        title="Платежі", one="Платіж", perm="finance", label="'№ '||{t}id", src="v_payments",
        fields=[
            F("invoice_id", "Рахунок", "ref", ref="invoices", required=True, table=True),
            F("date", "Дата", "date", required=True, table=True),
            F("amount", "Сума, грн", "money", required=True, table=True),
            F("method_id", "Спосіб оплати", "list", list="pay_method", required=True, table=True, filter=True),
            F("transaction_ref", "Номер транзакції", table=True),
            F("note", "Примітка", "textarea"),
        ],
        computed=[F("student_id", "Учень", "ref", ref="students", table=True)]),
    "tasks": dict(
        title="Завдання", one="Завдання", perm="tasks", own=["assignee_id", "created_by"], label="{t}title",
        fields=[
            F("title", "Назва", required=True, table=True),
            F("descr", "Опис", "textarea"),
            F("status_id", "Статус", "list", list="task_status", required=True, table=True, filter=True),
            F("priority_id", "Пріоритет", "list", list="priority", table=True, filter=True),
            F("start", "Початок", "date"),
            F("due", "Виконати до", "date", table=True),
            F("assignee_id", "Виконавець", "user", table=True, filter=True),
            F("lead_id", "Лід", "ref", ref="leads"),
            F("student_id", "Учень", "ref", ref="students"),
            F("checklist", "Чек-лист", "checklist"),
        ]),
}

# Рядок довідника: "Назва" або ("Назва", код) або ("Назва", код, група).
# Код мають лише значення, на які спирається логіка програми.
LISTS = {
    "lead_status": ("Статуси лідів", [
        ("Кваліфікація", "qualify", "main"), ("Новий лід", "new", "main"),
        ("Комунікація з клієнтом", None, "main"), ("Екскурсія", None, "main"),
        ("Тестування", None, "main"), ("Підписання договору", None, "main"),
        ("Оплачено", "won", "main"), ("Відмова", "refused", "side"),
        ("Резерв", None, "side"), ("Питання вирішено", None, "side"),
        ("Озвучений намір", None, "campaign"), ("Направлено договір", None, "campaign"),
        ("Утримання", None, "campaign"), ("Договір підписаний", None, "campaign"),
        ("Оплачений", "campaign_won", "campaign"), ("Розірвання договору", None, "campaign")]),
    "lead_substatus": ("Підстатуси лідів", ["Ідентифікація клієнта", "Відправлена інформація на ознайомлення", "Повторна комунікація", "Не відповідає", "Запланована екскурсія", "Екскурсія проведена", "Екскурсія скасована", "Заплановане тестування", "Тестування проведено", "Направлено договір на ознайомлення", "Договір підписано", "Очікуємо оплати", "Очікує вільного місця"]),
    "lead_reason": ("Причини відмови", [
        "Дорого", "Обрали іншу школу", "Далеко", "Не підходить концепція", "Переїзд родини",
        "Не підходять умови договору", "Не актуально", "Відмова з боку школи", "Нецільовий запит",
        "Невірний контакт", "Пошук вакансій", "Пропозиція співпраці", "Інше"]),
    "lead_source": ("Джерела", ["Вхідний дзвінок", "Повторне замовлення", "Електронна пошта", "Холодний дзвінок", "Рекомендація клієнта", "Партнери", "Google", "Facebook", "Facebook Messenger", "Instagram", "Instagram Direct", "Telegram", "Viber", "Радіо", "Зовнішня реклама", "Сайт"]),
    "lead_type": ("Інтереси лідів", ["Школа повного дня", "Садок", "Extra Activities", "Підготовка до школи", "Табір", "Мовний табір", "Діючий клієнт", "Інші проєкти"]),
    "location": ("Школи та локації", ["Школа Центр", "Школа Південь", "Школа Північ", "Садок Центр", "Садок Південь", "Садок Північ", "Онлайн школа", "Дистанційне навчання"]),
    "class": ("Класи та групи", ["Молодша група", "Середня група", "Старша група", "Preschool"]
              + [str(n) for n in range(1, 12)]),
    "academic_year": ("Академічні роки", ["2025-2026", "2026-2027", "2027-2028", "2028-2029"]),
    "extra": ("Extra Activities", ["Живопис", "Робототехніка", "Карате", "Футбол", "Шахи", "Вокал", "Гітара", "Плавання", "Баскетбол", "Англійська", "Програмування", "Театральна майстерня"]),
    "messenger": ("Месенджери", ["Viber", "Telegram", "WhatsApp", "Instagram", "Messenger"]),
    "sex": ("Стать", ["Дівчинка", "Хлопчик"]),
    "client_status": ("Статуси учнів", [("Навчається", "active"), "Новий", "Академічна пауза", "Випускник", "Вибув"]),
    "contract_type": ("Типи договорів", ["Школа", "Садок", "Табір", "Додаткова угода"]),
    "contract_subtype": ("Підтипи договорів", [
        "Школа", "Садок", "Preschool", "Табір", "Extra Activities", "Онлайн школа", "Додаткова угода"]),
    "contract_status": ("Статуси договорів", [
        ("Чернетка", "draft"), ("Відправлено", "sent"), ("На розгляді", None), ("Підписано", "signed"),
        ("Прострочено", "overdue"), ("Оплачено", "paid"), ("Виконано", "done"), ("Скасовано", "cancelled")]),
    "company": ("Юрособи", ["ТОВ «Приклад Освіта»", "ПЗО «Приклад Школа»", "ПЗО «Приклад Садок»",
                            "ДП «Приклад Ліцей»", "ТОВ «Приклад Дозвілля»"]),
    "package": ("Пакети", ["Basic", "Мінімальний", "Середній", "Максимальний"]),
    "discount_reason": ("Види знижок", ["Друга дитина", "Третя дитина", "Партнерська знижка"]),
    # код t<N> = кількість траншів у графіку
    "payment_type": ("Типи оплати", [
        ("Повна", "t1"), ("2 транші", "t2"), ("4 транші", "t4"), ("8 траншів", "t8"), ("9 траншів", "t9"),
        ("12 траншів", "t12"), ("Індивідуальний графік", "custom")]),
    "pay_method": ("Способи оплати", ["Безготівковий розрахунок", "Готівка"]),
    "call_result": ("Результати дзвінків", [
        "Передзвонити пізніше", "Недодзвон", "Нецільовий дзвінок", "Консультація по продукту",
        "Запис на екскурсію", "Запис на тестування", "Запис на пробні дні", "Запит по клубах",
        "Нагадування про оплату", "Підтвердження оплати", "Відмова"]),
    "task_status": ("Статуси завдань", [
        ("Не розпочато", "todo"), "В ході виконання", "Тестування", "В очікуванні", ("Завершене", "done")]),
    "priority": ("Пріоритети", ["Низький", "Середній", "Високий"]),
}

PERMS = dict(leads="Ліди", students="Учні й батьки", contracts="Договори",
             finance="Рахунки й платежі", tasks="Завдання", reports="Звіти")
LEVELS = dict(none="Немає доступу", own="Лише свої", read="Перегляд", write="Повний")
OWN_PERMS = ("leads", "tasks")  # де можливий рівень «Лише свої»

ROLES = [
    ("Адміністратор", 1, dict.fromkeys(PERMS, "write")),
    ("Менеджер з продажу", 0, dict(leads="write", students="write", contracts="write", finance="write", tasks="own", reports="read")),
    ("Менеджер з продажу з дописами", 0, dict(leads="write", students="write", contracts="write", finance="write", tasks="own", reports="read")),
    ("Маркетинг", 0, dict(leads="read", students="none", contracts="none", finance="none", tasks="own", reports="read")),
    ("Співробітник", 0, dict(leads="none", students="read", contracts="none", finance="none", tasks="own", reports="none")),
    ("Онлайн школа", 0, dict(leads="own", students="read", contracts="none", finance="none", tasks="own", reports="none")),
]


# ====================================================================
# Версія 2: решта розділів старої СРМ
# ====================================================================
def _add(entity, *fields):
    ENTITIES[entity]["fields"].extend(fields)


def E(title, one, perm, label, fields, **kw):
    return dict(title=title, one=one, perm=perm, label=label, fields=fields, **kw)


# sens=True: поле видно лише ролям із правом «Чутливі дані»
_add("leads",
     F("child2_first", "Друга дитина: ім'я"), F("child2_birth", "Друга дитина: дата народження", "date"),
     F("child2_class_id", "Друга дитина: клас", "list", list="class"),
     F("child2_location_id", "Друга дитина: школа", "list", list="location"),
     F("tags", "Теги", "multi", list="tag", filter=True), F("heard_ids", "Звідки про нас дізналися", "multi", list="heard"),
     F("period_ids", "Період проведення", "multi", list="season"), F("amount", "Сума пропозиції, грн", "money"),
     F("city", "Місто"), F("address", "Адреса"), F("website", "Веб-сайт"))
_add("students",
     F("tags", "Теги", "multi", list="tag", filter=True), F("extra_ids", "Extra Activities", "multi", list="extra", filter=True),
     F("entry_class_id", "Клас, до якого вступає", "list", list="class"),
     F("trusted1_id", "Довірена особа", "ref", ref="parents"), F("trusted2_id", "Друга довірена особа", "ref", ref="parents"),
     F("security", "Особливі вимоги безпеки", "bool"), F("security_note", "Кому можна віддавати дитину", "textarea"),
     F("case_number", "Номер особової справи"), F("cert_number", "Свідоцтво про народження", sens=True),
     F("food", "Харчові особливості", "textarea", sens=True), F("chronic", "Хронічні захворювання", "textarea", sens=True),
     F("medical", "Медичні особливості", "textarea", sens=True), F("psy_portrait", "Психологічний портрет", "textarea", sens=True))
_add("parents",
     F("messenger_id", "Месенджер", "list", list="messenger"), F("sport", "Улюблений вид спорту"),
     F("preschool_kids", "Є діти дошкільного віку", "bool"), F("career_day", "Готові розповісти дітям про професію", "bool"),
     F("passport", "Серія і номер паспорта", sens=True), F("passport_id", "ID-картка", sens=True),
     F("passport_record", "Номер запису", sens=True), F("passport_date", "Дата видачі", "date", sens=True),
     F("passport_by", "Ким виданий", sens=True), F("ipn", "РНОКПП (ІПН)", sens=True), F("iban", "IBAN", sens=True))
_add("contracts", F("items", "Позиції", "items", target="price"), F("tags", "Теги", "multi", list="tag", filter=True),
     F("signed", "Підписано обома сторонами", "bool"))
_add("invoices", F("items", "Позиції", "items", target="amount"), F("tags", "Теги", "multi", list="tag", filter=True),
     F("manager_id", "Менеджер", "user", filter=True))
_add("tasks",
     F("type_id", "Тип задачі", "list", list="task_type", filter=True), F("project_id", "Проект", "ref", ref="projects"),
     F("watchers", "Спостерігачі", "users"), F("tags", "Теги", "multi", list="tag", filter=True),
     F("hot", "Палаюче", "bool", filter=True), F("important", "Важливе", "bool", filter=True))
ENTITIES["tasks"]["own"] = ["assignee_id", "created_by", "watchers"]

ENTITIES.update(
    proposals=E("Пропозиції", "Пропозиція", "proposals", "{t}number", [
        F("number", "Номер", readonly=True, auto="П", table=True), F("date", "Дата", "date", required=True, table=True),
        F("title", "Тема", required=True, table=True), F("lead_id", "Лід", "ref", ref="leads", table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("open_till", "Відкрито до", "date", table=True),
        F("items", "Позиції", "items", target="total", required=True), F("total", "Разом, грн", "money", readonly=True, table=True),
        F("status_id", "Статус", "list", list="proposal_status", required=True, table=True, filter=True),
        F("manager_id", "Менеджер", "user", table=True, filter=True), F("tags", "Теги", "multi", list="tag"), F("note", "Примітка", "textarea")]),
    prices=E("Прайси", "Позиція прайсу", "prices", "{t}title", [
        F("title", "Назва", required=True, table=True), F("cat_id", "Категорія", "list", list="price_cat", table=True, filter=True),
        F("price", "Вартість, грн", "money", required=True, table=True), F("discount", "Знижка, %", "number", min=0, max=100, table=True),
        F("unit_id", "Одиниця", "list", list="unit", table=True), F("descr", "Повний опис", "textarea")]),
    waybills=E("Накладні", "Накладна", "finance", "{t}number", [
        F("number", "Номер", readonly=True, auto="Н", table=True), F("date", "Дата", "date", required=True, table=True),
        F("student_id", "Учень", "ref", ref="students", required=True, table=True), F("invoice_id", "Рахунок", "ref", ref="invoices", table=True),
        F("method_id", "Спосіб оплати", "list", list="pay_method"), F("items", "Позиції", "items", target="total", required=True),
        F("total", "Сума, грн", "money", readonly=True, table=True), F("signed", "Підписана", "bool", table=True, filter=True),
        F("manager_id", "Менеджер", "user", table=True, filter=True), F("tags", "Теги", "multi", list="tag"), F("note", "Примітка", "textarea")]),
    expenses=E("Витрати", "Витрата", "expenses", "{t}title", [
        F("title", "Назва", required=True, table=True), F("cat_id", "Категорія", "list", list="expense_cat", required=True, table=True, filter=True),
        F("date", "Дата", "date", required=True, table=True), F("amount", "Сума, грн", "money", required=True, table=True),
        F("company_id", "Юрособа", "list", list="company", filter=True), F("location_id", "Школа", "list", list="location", table=True, filter=True),
        F("method_id", "Спосіб оплати", "list", list="pay_method"), F("reg_number", "Реєстраційний номер"),
        F("student_id", "Учень", "ref", ref="students"), F("project_id", "Проект", "ref", ref="projects"),
        F("source_id", "Джерело лідів", "list", list="lead_source", table=True, filter=True), F("campaign", "Рекламна кампанія"),
        F("in_romi", "Враховувати в рентабельності реклами", "bool", filter=True), F("note", "Примітка", "textarea")]),
    projects=E("Проекти", "Проект", "projects", "{t}title", [
        F("title", "Назва", required=True, table=True), F("student_id", "Учень", "ref", ref="students"),
        F("status_id", "Статус", "list", list="project_status", required=True, table=True, filter=True),
        F("stage_id", "Стадія", "list", list="project_stage", table=True, filter=True), F("start", "Початок", "date", table=True),
        F("due", "Виконати до", "date", table=True), F("budget", "Загальна сума, грн", "money"), F("manager_id", "Керівник", "user", table=True, filter=True),
        F("members", "Учасники", "users", table=True), F("tags", "Теги", "multi", list="tag"), F("descr", "Опис", "textarea")],
        computed=[F("progress", "Виконано, %", "number", py=True, table=True)]),
    calls=E("Телефонія", "Дзвінок", "calls", "{t}phone", [
        F("at", "Час дзвінка", "datetime", required=True, table=True), F("direction", "Напрям", "choice", required=True, table=True, filter=True, choices=dict(
            **{"in": "Вхідний", "out": "Вихідний", "missed": "Пропущений"})),
        F("phone", "Номер", "phone", required=True, table=True), F("lead_id", "Лід", "ref", ref="leads", table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("manager_id", "Співробітник", "user", table=True, filter=True),
        F("minutes", "Тривалість, хв", "number", min=0, max=600, table=True),
        F("result_id", "Результат", "list", list="call_result", table=True, filter=True), F("note", "Коментар", "textarea")]),
    goals=E("Цілі", "Ціль", "goals", "{t}title", [
        F("title", "Тема", required=True, table=True), F("kind", "Тип", "choice", required=True, table=True, filter=True, choices=dict(
            leads="Нові ліди", converted="Ліди, що стали учнями", contracts="Кількість договорів", contract_sum="Сума договорів, грн", paid="Оплати, грн")),
        F("target", "Скільки досягти", "number", required=True, min=1, max=10 ** 10, table=True), F("manager_id", "Працівник", "user", table=True, filter=True),
        F("start", "Початок", "date", required=True, table=True), F("end", "Закінчення", "date", required=True, table=True), F("descr", "Опис", "textarea")],
        computed=[F("done", "Досягнуто", "number", py=True, table=True), F("percent", "Прогрес, %", "number", py=True, table=True)]),
    announcements=E("Оголошення", "Оголошення", "company", "{t}title", [
        F("title", "Тема", required=True, table=True), F("date", "Дата", "date", required=True, table=True), F("text", "Повідомлення", "textarea", required=True)]),
    articles=E("База знань", "Стаття", "company", "{t}title", [
        F("title", "Назва", required=True, table=True), F("cat_id", "Категорія", "list", list="kb_cat", table=True, filter=True), F("text", "Текст", "textarea", required=True)]),
    surveys=E("Голосування", "Опитування", "company", "{t}title", [
        F("title", "Тема", required=True, table=True), F("descr", "Опис", "textarea"),
        F("options", "Варіанти, кожен з нового рядка", "textarea", required=True),
        F("start", "Початок", "date", required=True, table=True), F("end", "Кінець", "date", table=True), F("anonymous", "Анонімне", "bool", table=True)]),
    departments=E("Структура компанії", "Підрозділ", "company", "{t}title", [
        F("title", "Назва", required=True, table=True), F("head_id", "Керівник", "user", table=True), F("parent_id", "Підпорядковано", "ref", ref="departments", table=True),
        F("members", "Працівники", "users", table=True), F("descr", "Додаткова інформація", "textarea")]),
    orders=E("Накази", "Наказ", "docs", "{t}number", [
        F("number", "Номер", readonly=True, auto="НК", table=True), F("title", "Назва", required=True, table=True), F("date", "Дата", "date", required=True, table=True),
        F("start", "Дата початку", "date"), F("end", "Дата закінчення", "date"), F("employee_id", "Працівник", "user", table=True, filter=True),
        F("signed", "Підписано", "bool", table=True, filter=True), F("text", "Текст", "textarea")]),
    outgoing=E("Вихідна кореспонденція", "Лист", "docs", "{t}number", [
        F("number", "Номер", readonly=True, auto="ВК", table=True), F("title", "Назва", required=True, table=True), F("date", "Дата", "date", required=True, table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("recipient", "Одержувач", table=True),
        F("status_id", "Статус", "list", list="mail_status", table=True, filter=True), F("manager_id", "Менеджер", "user", table=True), F("text", "Текст", "textarea")]),
    shipments=E("Відправка документів Укрпошта", "Відправлення", "docs", "{t}title", [
        F("title", "Назва", required=True, table=True), F("date", "Дата", "date", required=True, table=True), F("ttn", "Номер відстеження", table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("recipient", "Одержувач"), F("address", "Адреса"),
        F("status_id", "Статус", "list", list="mail_status", table=True, filter=True), F("manager_id", "Менеджер", "user", table=True), F("note", "Опис вкладення", "textarea")]),
    applications=E("Заяви", "Заява", "docs", "{t}number", [
        F("number", "Номер", readonly=True, auto="З", table=True), F("title", "Назва", required=True, table=True), F("date", "Дата", "date", required=True, table=True),
        F("student_id", "Учень", "ref", ref="students", required=True, table=True), F("parent_id", "Заявник", "ref", ref="parents", table=True),
        F("approved", "Погоджено", "bool", table=True, filter=True), F("text", "Текст", "textarea")]),
    templates=E("Шаблони документів", "Шаблон", "docs", "{t}title", [
        F("title", "Назва", required=True, table=True), F("kind", "Для чого", "choice", required=True, table=True, filter=True, choices=dict(
            contracts="Договори", invoices="Рахунки", proposals="Пропозиції", waybills="Накладні", orders="Накази", outgoing="Вихідна кореспонденція", applications="Заяви")),
        F("body", "Текст шаблону", "textarea", required=True)]),
    tunnels=E("Тунелі продажів", "Тунель", "settings", "{t}title", [
        F("title", "Назва", required=True, table=True), F("from_id", "Якщо лід у статусі", "list", list="lead_status", required=True, table=True),
        F("hours", "Стільки годин", "number", required=True, min=1, max=8760, table=True),
        F("to_id", "Перевести у статус", "list", list="lead_status", required=True, table=True), F("active", "Увімкнено", "bool", table=True)]),
    todo=E("Мої завдання", "Особисте завдання", "personal", "{t}title", [
        F("title", "Назва", required=True, table=True), F("kind_id", "Вид", "list", list="todo_kind", table=True, filter=True),
        F("date", "Дата", "date", table=True), F("done", "Виконано", "bool", table=True, filter=True), F("note", "Опис", "textarea")], own=["created_by"]),
    notes=E("Нотатки", "Нотатка", "personal", "{t}title", [
        F("title", "Назва", required=True, table=True), F("text", "Текст", "textarea")], own=["created_by"]),
    reminders=E("Нагадування", "Нагадування", "personal", "{t}title", [
        F("title", "Про що нагадати", required=True, table=True), F("at", "Коли", "datetime", required=True, table=True), F("user_id", "Кому", "user", required=True, table=True),
        F("lead_id", "Лід", "ref", ref="leads", table=True), F("student_id", "Учень", "ref", ref="students", table=True),
        F("done", "Виконано", "bool", table=True, filter=True), F("sent", "Надіслано", "bool", readonly=True)], own=["user_id", "created_by"]),
)

# Вкладки картки й розділи форми. Решта полів потрапляє у «Загальне».
GROUPS = {
    "leads": {"Дитина": ["child_last", "child_first", "child_birth", "location_id", "class_id", "year_id", "child2_first", "child2_birth", "child2_class_id", "child2_location_id"],
              "Контакти": ["phone", "email", "messenger_id", "city", "address", "website"],
              "Заняття й табори": ["extra_id", "period_ids"],
              "Маркетингова інформація": ["heard_ids", "utm_source", "utm_medium", "utm_campaign", "utm_content"]},
    "students": {"Батьки та довірені особи": ["mother_id", "father_id", "guardian_id", "trusted1_id", "trusted2_id"],
                 "Вступ": ["entry_class_id", "score_ua", "score_math", "score_en", "score_psy"], "Extra Activities": ["extra_ids"],
                 "Медична інформація та харчування": ["food", "chronic", "medical"], "Психологічний портрет": ["psy_portrait"],
                 "Безпека": ["security", "security_note"], "Юридична інформація": ["address", "case_number", "cert_added", "cert_number"],
                 "AIKOM": ["aikom_in", "aikom_out"]},
    "parents": {"Анкета": ["birth", "workplace", "profession", "interests", "sport", "preschool_kids", "career_day"],
                "Паспортні дані та реквізити": ["passport", "passport_id", "passport_record", "passport_date", "passport_by", "ipn", "iban"]},
    "contracts": {"Навчання": ["year_id", "location_id", "class_id", "study_start", "start", "end"],
                  "Вартість": ["package_id", "items", "price", "discount", "discount_reason_id", "total", "payment_type_id"]},
}
for _n, _g in GROUPS.items():
    for _title, _keys in _g.items():
        for _f in ENTITIES[_n]["fields"]:
            if _f["key"] in _keys:
                _f["g"] = _title

LISTS.update({
    "tag": ("Теги", ["VIP", "Терміново", "Друга дитина", "Партнери", "Пільга", "Повторне звернення"]),
    "heard": ("Звідки дізналися", ["Рекомендація", "Соцмережі", "Google", "Зовнішня реклама", "Подія", "Живу поруч", "Інше"]),
    "season": ("Періоди проведення", ["Зима", "Весна", "Літо", "Осінь"]),
    "price_cat": ("Категорії прайсу", ["Школа", "Садок", "Дошкільна група", "Онлайн школа", "Дистанційне навчання", "Extra Activities", "Табори", "Додаткові послуги"]),
    "unit": ("Одиниці виміру", ["послуга", "місяць", "заняття", "рік", "шт."]),
    "proposal_status": ("Статуси пропозицій", [("Чернетка", "draft"), "Відправлено", "Переглянуто", ("Прийнято", "won"), ("Відхилено", "refused")]),
    "expense_cat": ("Категорії витрат", ["Реклама", "Зарплата", "Оренда", "Комунальні послуги", "Харчування", "Матеріали", "Ремонт", "Інше"]),
    "project_status": ("Статуси проєктів", [("Не розпочато", "todo"), "У роботі", "Призупинено", ("Завершено", "done"), ("Скасовано", "cancelled")]),
    "project_stage": ("Стадії проєктів", ["Підготовка", "Планування", "Виконання", "Підсумки"]),
    "task_type": ("Типи задач", ["Загальна", "Дзвінок", "Зустріч", "Документи", "Маркетинг"]),
    "kb_cat": ("Категорії бази знань", ["Юридичне", "Кейси", "Про інклюзію", "Заперечення", "Загальне"]),
    "mail_status": ("Статуси відправлень", ["Готується", "Відправлено", ("Отримано", "done"), "Повернулося"]),
    "todo_kind": ("Види особистих завдань", ["Персональні завдання", "Нагадування", "Зустріч"]),
})

PERMS.update(proposals="Пропозиції", prices="Прайси", expenses="Витрати", projects="Проекти", calls="Телефонія", docs="Службові документи",
             company="Компанія: оголошення, база знань, структура", goals="Цілі", sensitive="Чутливі дані: паспорти, ІПН, IBAN, медичне")
_NEW = {
    "Адміністратор": dict.fromkeys(PERMS, "write"),
    "Менеджер з продажу": dict(proposals="write", prices="read", expenses="none", projects="write", calls="write", docs="write", company="read", goals="read", sensitive="none"),
    "Маркетинг": dict(proposals="none", prices="read", expenses="write", projects="write", calls="none", docs="none", company="write", goals="read", sensitive="none"),
    "Співробітник": dict(proposals="none", prices="none", expenses="none", projects="read", calls="none", docs="none", company="read", goals="none", sensitive="none"),
}
_NEW["Менеджер з продажу з дописами"], _NEW["Онлайн школа"] = _NEW["Менеджер з продажу"], _NEW["Співробітник"]
for _n, _a, _p in ROLES:
    _p.update(_NEW[_n])

# Записи, до яких можна писати коментарі
WITH_HISTORY = ("leads", "students", "contracts", "tasks", "projects", "proposals", "announcements", "articles")

# Шаблони для друку. {{Назва поля}} підставляється із запису, {{Учень: Поле}} із пов'язаного запису,
# {{Позиції}} стає таблицею, рядок з # стає заголовком.
TEMPLATES = [
    ("Договір (зразок)", "contracts", "# ДОГОВІР № {{Номер}}\n\nДата: {{Дата договору}}\n\n{{Юрособа}} (далі Виконавець) та {{Платник}} (далі Замовник) уклали цей договір.\n\n1. Виконавець надає освітні послуги учню {{Учень}}, дата народження {{Учень: Дата народження}}, у закладі {{Школа}}, клас {{Клас}}, академічний рік {{Академічний рік}}.\n\n2. Вартість послуг: {{До сплати}} грн. Порядок оплати: {{Тип оплати}}.\n\n{{Позиції}}\n\n3. Договір діє з {{Початок дії}} до {{Закінчення дії}}.\n\nВиконавець: ____________________\n\nЗамовник: ____________________  {{Платник}}, тел. {{Платник: Телефон}}\n\nЦе зразок. Перед використанням текст має перевірити юрист."),
    ("Рахунок", "invoices", "# РАХУНОК НА ОПЛАТУ № {{Номер}}\n\nДата: {{Дата}}\nПостачальник: {{Юрособа}}\nУчень: {{Учень}}\nДоговір: {{Договір}}\n\n{{Позиції}}\n\nДо сплати: {{Сума}} грн\nОплатити до: {{Оплатити до}}\nПризначення платежу: {{Призначення платежу}}"),
    ("Пропозиція", "proposals", "# ПРОПОЗИЦІЯ № {{Номер}}\n\n{{Тема}}\n\nДата: {{Дата}}. Діє до: {{Відкрито до}}\n\n{{Позиції}}\n\nРазом: {{Разом}} грн\n\nВаш менеджер: {{Менеджер}}"),
    ("Накладна", "waybills", "# НАКЛАДНА № {{Номер}}\n\nДата: {{Дата}}\nОдержувач: {{Учень}}\nРахунок: {{Рахунок}}\n\n{{Позиції}}\n\nСума: {{Сума}} грн\n\nВідпустив ____________________    Отримав ____________________"),
    ("Наказ", "orders", "# НАКАЗ № {{Номер}}\n\n{{Дата}}\n\n{{Назва}}\n\n{{Текст}}\n\nКерівник ____________________"),
    ("Лист", "outgoing", "Вих. № {{Номер}} від {{Дата}}\n\nКому: {{Одержувач}}\n\n{{Назва}}\n\n{{Текст}}\n\nЗ повагою, {{Менеджер}}"),
    ("Заява", "applications", "Від: {{Заявник}}\n\n# ЗАЯВА\n\n{{Текст}}\n\nУчень: {{Учень}}, клас {{Учень: Клас}}\n\n{{Дата}}    ____________________"),
]


# ====================================================================
# Версія 3: решта функцій старої СРМ
# ====================================================================
REPEAT = dict(week="Тиждень", week2="2 Тижні", month="1 Місяць", month2="2 Місяці", quarter="3 Місяці", half="6 Місяців", year="1 Рік")
RF = [F("repeat", "Повторювати", "choice", choices=REPEAT), F("repeat_left", "Скільки разів повторити", "number", min=0, max=120),
      F("repeat_next", "Наступне повторення", "date", readonly=True)]
CUR = [F("currency_id", "Валюта, якщо не гривня", "ref", ref="currencies"), F("cur_amount", "Сума у валюті", "money"), F("rate", "Курс")]
_add("leads", F("contact_person", "Контактна особа"), F("last_contact", "Дата останнього контакту", "date"), F("child_age", "Вік дитини"),
     F("public", "Видно всім співробітникам", "bool"), F("extra_info", "Додаткова інформація", "textarea"))
_add("parents", F("org_name", "Назва платника"), F("edrpou", "ЄДРПОУ"), F("org_iban", "Рахунок IBAN платника"), F("mfo", "МФО"), F("signer", "Підписант"),
     F("signer_post", "Посада підписанта"), F("sign_email", "Ел. пошта для документів", "email"), F("extra_contacts", "Додаткові контакти", "textarea"))
_add("contracts", F("tax_id", "Податок", "ref", ref="taxes"))
_add("invoices", F("tax_id", "Податок", "ref", ref="taxes"), *RF)
_add("proposals", F("tax_id", "Податок", "ref", ref="taxes"))
_add("waybills", F("tax_id", "Податок", "ref", ref="taxes"))
_add("payments", *CUR)
_add("expenses", *CUR, *RF, F("tax_id", "Податок", "ref", ref="taxes"))
_add("tasks", F("parent_id", "Батьківське завдання", "ref", ref="tasks"), F("milestone_id", "Етап", "ref", ref="milestones"), F("hours_plan", "Планові години", "number", min=0, max=10000), *RF)
_add("projects", F("pay_kind", "Тип оплати", "choice", choices=dict(fixed="Фіксована сума", hours="За години", none="Без оплати")),
     F("hour_price", "Вартість години, грн", "money"), F("hours_plan", "Планові години", "number", min=0, max=100000), F("hot", "Палаючий", "bool", filter=True), F("important", "Важливий", "bool", filter=True))
_add("goals", F("ctype_id", "Тип договору", "list", list="contract_type"), F("tag_id", "Тег", "list", list="tag"), F("repeat", "Повторювати", "choice", choices=REPEAT))
_add("announcements", F("for_clients", "Показати клієнтам у кабінеті", "bool", table=True), F("hide_name", "Не показувати моє ім'я", "bool"))
_add("articles", F("off", "Вимкнено", "bool", table=True, filter=True), F("for_clients", "Показати клієнтам у кабінеті", "bool"))
_add("surveys", F("voters", "Хто може голосувати (порожньо: усі)", "users"), F("closed", "Вимкнено", "bool", table=True))
_add("reminders", F("before", "Нагадати заздалегідь", "choice", choices={"5": "За 5 хв", "10": "За 10 хв", "15": "За 15 хв", "30": "За 30 хв", "60": "За годину"}),
     F("priority_id", "Пріоритет", "list", list="priority", table=True), F("note", "Опис", "textarea"))
for _n in ("contracts", "invoices", "proposals", "waybills", "expenses"):
    ENTITIES[_n].setdefault("computed", []).append(F("tax", "Податок у сумі, грн", "money", py=True))
for _n, _keys in {"parents": ["org_name", "edrpou", "org_iban", "mfo", "signer", "signer_post", "sign_email", "extra_contacts"],
                  "payments": ["currency_id", "cur_amount", "rate"], "expenses": ["currency_id", "cur_amount", "rate"]}.items():
    for _f in ENTITIES[_n]["fields"]:
        if _f["key"] in _keys:
            _f["g"] = "Реквізити платника" if _n == "parents" else "Валюта"
for _n in ("invoices", "expenses", "tasks"):
    for _f in ENTITIES[_n]["fields"]:
        if _f["key"].startswith("repeat"):
            _f["g"] = "Повторення"

ENTITIES.update(
    posts=E("Стрічка новин", "Новина", "feed", "substr({t}text,1,60)", [F("text", "Що нового", "textarea", required=True, table=True), F("pinned", "Закріпити", "bool", table=True)]),
    replies=E("Готові відповіді", "Готова відповідь", "company", "{t}title", [
        F("title", "Назва", required=True, table=True), F("topic", "Тема", table=True), F("text", "Текст", "textarea", required=True)]),
    msg_templates=E("Шаблони повідомлень", "Шаблон повідомлення", "mailing", "{t}title", [
        F("title", "Назва", required=True, table=True), F("kind", "Для чого", "choice", required=True, table=True, filter=True, choices=dict(email="Лист", sms="SMS")),
        F("subject", "Тема листа"), F("text", "Текст", "textarea", required=True)]),
    sms=E("SMS-розсилки", "SMS-розсилка", "mailing", "{t}title", [
        F("title", "Ім'я розсилки", required=True, table=True), F("audience", "Кому", "choice", required=True, table=True, filter=True, choices=dict(students="Батькам учнів", leads="Лідам")),
        F("client_status_id", "Статус учня", "list", list="client_status"), F("location_id", "Школа", "list", list="location", table=True),
        F("class_id", "Клас", "list", list="class"), F("lead_status_id", "Статус ліда", "list", list="lead_status"), F("source_id", "Джерело ліда", "list", list="lead_source"),
        F("template_id", "Шаблон", "ref", ref="msg_templates"), F("text", "Текст", "textarea", required=True), F("date", "Дата", "date", table=True)],
        computed=[F("recipients", "Отримувачів", "number", py=True, table=True)]),
    letters=E("Листи", "Чернетка листа", "mailing", "{t}subject", [
        F("subject", "Тема", required=True, table=True), F("to_email", "Кому", "email", required=True, table=True), F("lead_id", "Лід", "ref", ref="leads", table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("template_id", "Шаблон", "ref", ref="msg_templates"), F("text", "Текст", "textarea", required=True)]),
    task_templates=E("Шаблони задач", "Шаблон задачі", "projects", "{t}title", [
        F("title", "Назва", required=True, table=True), F("type_id", "Тип задачі", "list", list="task_type", table=True), F("priority_id", "Пріоритет", "list", list="priority"),
        F("days", "Виконати за днів", "number", min=0, max=365, table=True), F("descr", "Опис", "textarea"), F("checklist", "Чек-лист", "checklist")]),
    milestones=E("Етапи проєктів", "Етап", "projects", "{t}title", [
        F("title", "Назва", required=True, table=True), F("project_id", "Проект", "ref", ref="projects", required=True, table=True),
        F("due", "Завершити до", "date", table=True), F("done", "Завершено", "bool", table=True, filter=True), F("descr", "Опис", "textarea")]),
    products=E("Товари", "Товар", "stock", "{t}title", [
        F("title", "Назва", required=True, table=True), F("sku", "Артикул", table=True), F("unit_id", "Одиниця", "list", list="unit", table=True),
        F("cost", "Собівартість, грн", "money", table=True), F("price", "Ціна продажу, грн", "money", table=True), F("min_qty", "Мінімальний залишок", "number", min=0, max=10 ** 6, table=True), F("note", "Примітка", "textarea")],
        computed=[F("qty", "Залишок", "number", py=True, table=True)]),
    moves=E("Рух товарів", "Рух товару", "stock", "{t}number", [
        F("number", "Номер", readonly=True, auto="Т", table=True), F("date", "Дата", "date", required=True, table=True),
        F("kind", "Операція", "choice", required=True, table=True, filter=True, choices=dict(**{"in": "Надходження", "sale": "Продаж", "back": "Повернення", "off": "Списання"})),
        F("product_id", "Товар", "ref", ref="products", required=True, table=True), F("store_id", "Склад", "list", list="store", required=True, table=True, filter=True),
        F("qty", "Кількість", "number", required=True, min=1, max=10 ** 6, table=True), F("price", "Ціна за одиницю, грн", "money", table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("note", "Примітка", "textarea")]),
    vault=E("Сховище паролів", "Запис сховища", "vault", "{t}title", [
        F("title", "Назва", required=True, table=True), F("login", "Логін", table=True), F("pass", "Пароль", "secret", sens2=True), F("url", "Адреса сайту", table=True),
        F("student_id", "Учень", "ref", ref="students", table=True), F("note", "Примітка", "textarea")]),
    currencies=E("Валюти", "Валюта", "prices", "{t}title", [
        F("title", "Код", required=True, table=True), F("rate", "Курс до гривні", required=True, table=True), F("date", "Дата курсу", "date", table=True)]),
    taxes=E("Податки", "Податок", "prices", "{t}title", [F("title", "Назва", required=True, table=True), F("rate", "Ставка, %", "number", required=True, min=0, max=100, table=True)]),
    companies=E("Реквізити юросіб", "Реквізити юрособи", "docs", "{t}full_name", [
        F("company_id", "Юрособа", "list", list="company", required=True, table=True), F("full_name", "Повна назва", required=True, table=True), F("edrpou", "ЄДРПОУ", table=True),
        F("iban", "IBAN", table=True), F("bank", "Банк"), F("address", "Адреса"), F("signer", "Підписант", table=True), F("signer_post", "Посада підписанта"), F("phone", "Телефон", "phone"), F("email", "Ел. пошта", "email")]),
    chat_groups=E("Групи чату", "Група чату", "personal", "{t}title", [F("title", "Назва", required=True, table=True), F("members", "Учасники", "users", required=True, table=True)], own=["created_by", "members"]),
    groups=E("Групи доступу", "Група доступу", "settings", "{t}title", [
        F("title", "Назва", required=True, table=True), F("members", "Учасники бачать записи одне одного", "users", required=True, table=True)]),
    type_statuses=E("Статуси за інтересом", "Правило статусів", "settings", "'№ '||{t}id", [
        F("type_id", "Інтерес ліда", "list", list="lead_type", required=True, table=True), F("statuses", "Дозволені статуси", "multi", list="lead_status", required=True, table=True)]),
    forms=E("Форми для лідів", "Форма", "settings", "{t}title", [
        F("title", "Заголовок", required=True, table=True), F("key", "Код форми", readonly=True), F("active", "Увімкнено", "bool", table=True), F("intro", "Текст над формою", "textarea"),
        F("thanks", "Текст після надсилання"), F("type_id", "Інтерес", "list", list="lead_type", table=True), F("source_id", "Джерело", "list", list="lead_source", table=True),
        F("location_id", "Школа", "list", list="location"), F("manager_id", "Відповідальний", "user", table=True), F("tags", "Теги", "multi", list="tag")]),
    processes=E("Бізнес-процеси", "Правило", "settings", "{t}title", [
        F("title", "Назва", required=True, table=True), F("active", "Увімкнено", "bool", table=True, filter=True),
        F("section", "Розділ", "choice", required=True, table=True, choices=dict(leads="Ліди", contracts="Договори", tasks="Завдання", proposals="Пропозиції", projects="Проекти")),
        F("event", "Коли", "choice", required=True, table=True, choices=dict(create="Створено запис", status="Змінено статус")),
        *[F("s_" + n, f"Новий статус: {t}", "list", list=l) for n, t, l in (("leads", "ліди", "lead_status"), ("contracts", "договори", "contract_status"),
          ("tasks", "завдання", "task_status"), ("proposals", "пропозиції", "proposal_status"), ("projects", "проєкти", "project_status"))],
        F("action", "Що зробити", "choice", required=True, table=True, choices=dict(task="Створити завдання", notify="Надіслати сповіщення", manager="Призначити відповідального", tag="Додати тег")),
        F("text", "Текст завдання або сповіщення"), F("days", "Строк завдання, днів", "number", min=0, max=365), F("user_id", "Кому (порожньо: відповідальному)", "user", table=True),
        F("tag_id", "Тег", "list", list="tag"), F("descr", "Опис", "textarea")]),
)
LISTS["store"] = ("Склади", ["Основний склад"])
PERMS.update(feed="Стрічка новин", mailing="Листи та SMS", stock="Склад", vault="Сховище паролів")
for _n, _a, _p in ROLES:
    _p.update(dict.fromkeys(("feed", "mailing", "stock", "vault"), "write") if _a else dict(
        feed="write", mailing="write" if _n == "Маркетинг" else "read" if _n.startswith("Менеджер") else "none", stock="read" if _n.startswith("Менеджер") else "none", vault="none"))
WITH_HISTORY += ("posts",)
# Розділи, до яких адміністратор може додавати власні поля
CUSTOM_OK = ("leads", "students", "parents", "contracts", "invoices", "proposals", "tasks", "projects", "expenses", "calls", "orders", "outgoing", "applications", "products")

# Картка й форма ліда: ті самі назви та блоки
_add("leads", F("client_kind", "Тип", "choice", choices=dict(outer="Зовнішній клієнт", inner="Внутрішній клієнт"), filter=True),
     F("mother_id", "Матір", "ref", ref="parents"), F("father_id", "Батько", "ref", ref="parents"), F("junk", "Неякісний", "bool", filter=True))
LEAD_FORM = {
    "Інформація про Ліда": dict(last_name="Прізвище", first_name="Ім'я ліда", patronymic="По-батькові", phone="Телефон ліда", contact_person=None, location_id=None,
                                class_id=None, year_id=None, email="Email ліда"),
    "Налаштування": dict(type_id="Інтерес ліда", status_id=None, substatus_id=None, reason_id=None, source_id="Джерело ліда", manager_id="Прикріплений до", tags=None, public="Видно всім",
                         junk=None, next_date=None, next_note=None, last_contact=None, forecast=None, amount=None),
    "Налаштовувані поля": dict(client_kind=None, child_age=None, heard_ids="Звідки про нас дізналися", messenger_id="Яким месенджером Ви користуєтеся найбільше", extra_id=None, period_ids=None),
    "Додаткова інформація": dict(extra_info=None, note=None, city=None, address=None, website=None),
    "Учень": dict(child_last=None, child_first=None, child_birth=None, child2_first=None, child2_birth=None, child2_class_id=None, child2_location_id=None, mother_id=None, father_id=None),
    "Маркетингова інформація": dict(utm_source=None, utm_medium=None, utm_campaign=None, utm_content=None)}
_by = {f["key"]: dict(f) for f in ENTITIES["leads"]["fields"]}  # копії: ПІБ спільні з учнями й батьками
_by["forecast"].update(type="choice", choices=dict(won="Виграний", lost="Програний"))
_order = [k for g in LEAD_FORM.values() for k in g]
for _t, _g in LEAD_FORM.items():
    for _k, _label in _g.items():
        _by[_k].update(g=_t, label=_label or _by[_k]["label"], was=_by[_k]["label"])
ENTITIES["leads"]["fields"] = [_by[k] for k in _order] + [f for k, f in _by.items() if k not in _order]

_add("contracts", F("title", "Заголовок"), F("proposal_id", "Комерційна пропозиція", "ref", ref="proposals"), F("hide_client", "Приховати для клієнта", "bool"),
     F("child_no", "Яка дитина в родині", "choice", choices={"1": "1 дитина", "2": "2-га дитина", "3": "3-тя дитина", "4": "3+ дитина"}))

# Вигляд розділів: заголовок, кнопка створення, стовпці списку й поля форми в тому порядку, що був у попередній СРМ.
# cols: поле або (поле, назва). form: ліва й права колонки сторінки редагування; вкладений список = поля в одному рядку; решта полів іде праворуч.
VIEW = dict(
    leads=dict(new="Новий лід", cols=["phone", "email", "tags", "manager_id", "status_id", ("next_date", "Нагадування"), ("last_contact", "Останній контакт"), "source_id", "type_id",
               "substatus_id", "location_id", "class_id", "year_id", "child_first", "forecast"]),
    students=dict(new="Новий учень", cols=["phone_hint", ("manager_id", "Персональний менеджер"), ("status_id", "Статус клієнта"), ("mother_id", "ПІП матері"), ("father_id", "ПІП батька"), "location_id", "class_id",
                  ("birth", "День народження"), ("security", "Безпека"), ("cert_added", "Документ свідоцтва додано"), ("aikom_in", "Дата зарахування до AIKOM"), "tags"]),
    contracts=dict(new="Новий договір", cols=["title", ("student_id", "Клієнт"), ("payer_id", "Реквізити"), ("type_id", "Тип договору"), ("total", "Сума договору"), ("start", "Дата початку"), ("end", "Дата закінчення"), "tags",
                   ("manager_id", "Відповідальний менеджер"), ("signed", "Підпис"), "original_received", "status_id", ("number", "Номер договору"), "date", ("company_id", "Мультикомпанія"), "payment_type_id"],
                   form=[["hide_client", "year_id", "student_id", "payer_id", "proposal_id", "title", ("price", "Сума договору"), ["start", "end"], "payment_type_id", ["discount", "discount_reason_id"], "tax_id", "status_id",
                          ["signed", "original_received"]],
                         ["manager_id", "type_id", ("subtype_id", "Підтип договору"), ("package_id", "Пакетна пропозиція"), "company_id", ("location_id", "Локація"), "class_id", "child_no", ("study_start", "Дата старту навчання"),
                          "main_id", "tags", "date"]]),
    invoices=dict(title="Рахунки на оплату", new="Додати рахунок на оплату", cols=[("number", "Рахунок №"), "amount", ("date", "Дата створення"), ("student_id", "Клієнт"), "contract_id", "tags", "due",
                  ("manager_id", "Відповідальний менеджер"), "status", ("company_id", "Мультикомпанія"), "paid"],
                  form=[["student_id", "contract_id", ["date", "due"], "company_id", "amount", "tax_id"], ["manager_id", ["repeat", "repeat_left"], "tags", "purpose"]]),
    proposals=dict(new="Нова пропозиція", cols=[("number", "Пропозиція №"), "title", ("lead_id", "Для"), ("student_id", "Клієнт"), ("total", "Разом"), "date", "open_till", "tags", ("manager_id", "Відповідальний менеджер"), "status_id"],
                   form=[["title", "lead_id", "student_id", ["date", "open_till"]], ["status_id", "manager_id", "tax_id", "tags"]]),
    payments=dict(cols=[("invoice_id", "Рахунок №"), ("method_id", "Спосіб платежу"), ("transaction_ref", "Транзакція ID"), "amount", "date"]),
    waybills=dict(new="Нова накладна", cols=[("number", "Накладна №"), ("date", "Дата накладної"), "signed", ("invoice_id", "Рахунок №"), "method_id", ("student_id", "Клієнт"), "total", "tags", ("manager_id", "Відповідальний менеджер")],
                  form=[["student_id", "invoice_id", ["date", "method_id"]], ["manager_id", "tax_id", "tags", "signed"]]),
    tasks=dict(new="Нове завдання", cols=[("title", "Назва задачі"), "status_id", ("start", "Дата початку"), "due", ("assignee_id", "Виконавці"), "watchers", "tags", "priority_id", "type_id"]),
    projects=dict(new="Додати проект", cols=[("title", "Назва проекту"), ("student_id", "Клієнт"), "pay_kind", "tags", ("progress", "Прогрес"), ("start", "Дата початку"), "due", ("members", "Учасники проекту"), "status_id", ("stage_id", "Стадія проекту")],
                  form=[["title", "student_id", ["pay_kind", "status_id"], "budget", ["hour_price", "hours_plan"], "members", ["start", "due"]], ["manager_id", "stage_id", "tags", ["hot", "important"]]]),
    expenses=dict(new="Додати витрати", cols=[("cat_id", "Категорія"), "amount", "date", "title", ("student_id", "Клієнт"), "project_id", "reg_number", "method_id", ("source_id", "Джерело"), ("campaign", "Кампанія"), ("company_id", "Мультикомпанія")],
                  form=[["title", "note", ["cat_id", "date"], "amount", ["student_id", "company_id"], "project_id", "location_id"], [["method_id", "reg_number"], ["currency_id", "cur_amount"], "rate", ["repeat", "repeat_left"], "tax_id", "in_romi", "source_id", "campaign"]]),
    prices=dict(new="Нова позиція", cols=["title", "descr", "price", "discount", ("unit_id", "Одиниці виміру"), ("cat_id", "Назва категорії")]),
    announcements=dict(new="Нове оголошення"), articles=dict(title="База знань", new="Нова стаття"), surveys=dict(title="Голосування", new="Нове опитування"),
    goals=dict(title="Відстеження цілей", new="Нова мета"), orders=dict(new="Додати новий наказ"), calls=dict(title="IP-телефонія"), departments=dict(new="Додати підрозділ"))
VIEW["students"]["cols"].remove("phone_hint")
_RENAME = dict(contracts=dict(number="Номер договору", date="Дата договору", type_id="Тип договору", subtype_id="Підтип договору", student_id="Клієнт", payer_id="Реквізити", company_id="Мультикомпанія", manager_id="Відповідальний менеджер", price="Сума договору, грн",
                              package_id="Пакетна пропозиція", location_id="Локація", start="Дата початку", end="Дата закінчення", study_start="Дата старту навчання", signed="Підпис", note="Опис"),
               invoices=dict(number="Рахунок №", date="Дата рахунку", due="Оплатити до", student_id="Клієнт", company_id="Мультикомпанія", manager_id="Відповідальний менеджер"),
               proposals=dict(number="Пропозиція №", lead_id="Для (лід)", student_id="Для (учень)", manager_id="Відповідальний менеджер"), waybills=dict(student_id="Клієнт", manager_id="Відповідальний менеджер", date="Дата накладної"),
               students=dict(patronymic="По батькові", status_id="Статус клієнта", manager_id="Персональний менеджер", guardian_id="Реквізити (платник)"), tasks=dict(title="Назва задачі", start="Дата початку"),
               projects=dict(title="Назва проекту", student_id="Клієнт", stage_id="Стадія проекту", members="Учасники проекту", start="Дата початку"),
               expenses=dict(cat_id="Категорія витрати", date="Дата витрати", student_id="Клієнт", company_id="Мультикомпанія", source_id="Джерело ліда"))
for _n, _r in _RENAME.items():  # was: стара назва, її й далі розуміють шаблони документів
    ENTITIES[_n]["fields"] = [dict(f, label=_r[f["key"]], was=f.get("was", f["label"])) if f["key"] in _r else f for f in ENTITIES[_n]["fields"]]
for _n, _v in VIEW.items():
    if "title" in _v:
        ENTITIES[_n]["title"] = _v["title"]
    ENTITIES[_n]["view"] = _v
# ===== поля й розділи =====
PAGE_COLORS = {"": "Без кольору", "#30b261": "Зелений", "#1f88e5": "Синій", "#e0a030": "Жовтий", "#d9534f": "Червоний", "#7e57c2": "Фіолетовий", "#607d8b": "Сірий"}
_col = lambda: F("color", "Колір", "choice", choices={k: v for k, v in PAGE_COLORS.items() if k})
_made = lambda t="Дата створення": F("created_at", t, "datetime", table=True)
_py = lambda k, t, typ="text": F(k, t, typ, py=True)
_add("students", F("off", "Вимкнено", "bool", filter=True), F("photo_id", "Фото", "photo", readonly=True), F("notes_text", "Нотатки", "textarea"))
_add("expenses", F("manager_id", "Прикріплений до", "user", filter=True), F("invoice_id", "Рахунок на оплату", "ref", ref="invoices"))
_add("prices", F("off", "Вимкнено", "bool", filter=True))
_add("companies", F("off", "Вимкнено", "bool"))
_add("announcements", F("who", "Видимість (порожньо: усі)", "users"), F("cover_id", "Обкладинка", "photo", readonly=True))
_add("articles", F("cover_id", "Обкладинка", "photo", readonly=True))
_add("notes", F("task_id", "Завдання", "ref", ref="tasks", table=True), _col())
_add("todo", F("done_at", "Коли виконано", "datetime", readonly=True))
_add("surveys", F("questions", "Додаткові запитання", "questions"))
_add("tasks", F("block_id", "Блок", "ref", ref="blocks"), F("done_at", "Дата завершення", "datetime", readonly=True))
_add("reminders", F("contract_id", "Договір", "ref", ref="contracts"), F("invoice_id", "Рахунок", "ref", ref="invoices"), F("proposal_id", "Пропозиція", "ref", ref="proposals"), F("expense_id", "Витрата", "ref", ref="expenses"),
     F("task_id", "Завдання", "ref", ref="tasks"))
_add("currencies", F("name", "Назва"), F("symbol", "Символ", table=True), F("buy", "Курс покупки", table=True), F("sell", "Курс продажу", table=True), F("off", "Вимкнено", "bool", table=True))
_add("replies", F("messenger_id", "Месенджер", "list", list="messenger", table=True, filter=True))
_add("processes", F("comment", "Примітка для колег", "textarea"))
_add("sms", F("tag_id", "Тег", "list", list="tag"), F("send_at", "Запланувати на", "datetime", table=True), F("channel", "Канал", "choice", choices=dict(sms="SMS", viber="Viber"), table=True, filter=True))
for _f in ENTITIES["sms"]["fields"]:
    if _f["key"] == "audience":
        _f["choices"] = dict(students="Батькам учнів", leads="Лідам", staff="Співробітникам")
ENTITIES.update(
    events=E("Події", "Подія", "personal", "{t}title", [
        F("title", "Назва події", required=True, table=True), F("start", "Початок", "datetime", required=True, table=True), F("end", "Кінець", "datetime", table=True), F("kind", "Вид", "choice", choices=dict(meet="Зустріч", tour="Екскурсія", test="Тестування", other="Інше"), table=True, filter=True),
        F("place", "Місце", table=True), F("users", "Учасники", "users", table=True), F("public", "Публічна подія: видно всім", "bool", table=True), F("lead_id", "Лід", "ref", ref="leads", table=True), F("student_id", "Учень", "ref", ref="students", table=True), _col(), F("descr", "Опис", "textarea")],
        own=["created_by", "users"]),
    plans=E("Плани та Звіти", "План або звіт", "personal", "{t}title", [
        F("date", "Дата", "date", required=True, table=True), F("kind", "Вид", "choice", required=True, choices=dict(plan="План", report="Звіт"), table=True, filter=True), F("title", "Тема", required=True, table=True), F("text", "Текст", "textarea", required=True)], own=["created_by"]),
    blocks=E("Блоки завдань", "Блок", "tasks", "{t}title", [
        F("title", "Назва блоку", required=True, table=True), F("manager_id", "Відповідальний", "user", table=True, filter=True), F("members", "Виконавці", "users", table=True), F("watchers", "Спостерігачі", "users", table=True), F("start", "Початок", "date", table=True),
        F("due", "Виконати до", "date", table=True), _col(), F("descr", "Опис", "textarea")], own=["created_by", "manager_id", "members", "watchers"]))
for _n, _c in dict(
        leads=[_made("Додано"), _py("tunnel", "Тунелі продаж"), _py("late", "Прострочений", "bool"), _py("n_prop", "Пропозиції", "number"), _py("n_inv", "Рахунки", "number"), _py("conv_at", "Дата конвертації", "date"), _py("fill", "Заповненість досьє, %", "number"), _py("days", "Період днів в роботі", "number")],
        students=[_made(), _py("last_contact", "Останній контакт", "date"), _py("last_contract", "Крайній договір"), _py("near", "Найближча подія"), _py("kin", "Пов'язані особи"), _py("m_phone", "Номер телефону матері", "phone"), _py("m_work", "Місце роботи"), _py("m_prof", "Сфера діяльності"),
                  _py("m_email", "Пошта матері"), _py("on", "Включено", "bool"), _py("m_phone2", "Номер телефону матері", "phone"), _py("m_email2", "Електронна пошта матері"), _py("f_work", "Місце роботи батька"), _py("f_prof", "Сфера діяльності батька"), _py("f_phone", "Телефон батька", "phone"), _py("f_email", "Пошта батька")],
        contracts=[_py("n_files", "Вкладення", "number"), _py("vchasno", "Статус Вчасно")], expenses=[_py("n_files", "Квитанція", "number"), _py("payer", "Реквізити"), _py("romi", "ROMI"), _py("roi", "ROI")], prices=[_py("net", "Ціна зі знижкою", "money"), _py("cur", "Валюта")],
        invoices=[_py("year", "Рік", "number"), _py("paid_at", "Дата оплати", "date"), _py("payer", "Реквізити"), _py("offer", "Пропозиція"), _py("vchasno", "Статус Вчасно")], payments=[_py("payer", "Реквізити"), _py("company", "Мультикомпанія"), _py("in_cur", "Сума в валюті рахунку", "money")],
        proposals=[_made("Сформовано"), _py("contract", "Договір"), _py("invoice", "Рахунок №"), _py("company", "Мультикомпанія")], waybills=[_py("payer", "Реквізити"), _made("Створений"), _py("vchasno", "Статус Вчасно")], calls=[_py("contact", "Контакт"), _py("rel", "Звʼязок із клієнтом"), _py("ckind", "Категорія контакту")],
        tasks=[_made(), F("created_by", "Ким створена", "user"), _py("chk", "Чек-листи"), _py("n_new", "Новий коментар", "number"), _py("hours", "Витрачено часу, год", "number"), _py("n_sub", "Підзадачі", "number")],
        projects=[_py("hours", "Загальний робочий час, год", "number"), _py("costs", "Сумарні витрати, грн", "money")], reminders=[_py("about", "Відноситься до")],
        articles=[F("created_by", "Автор", "user"), _made(), _py("views", "Перегляди", "number"), _py("likes", "Лайки", "number"), _py("changed", "Дата оновлення", "date"), _py("on", "Статус", "bool")], surveys=[_py("n_q", "Всього питань", "number"), _py("n_u", "Всього учасників", "number"), _made(), _py("on", "Активність", "bool")],
        companies=[_made("Додано")], templates=[_made(), _py("changed", "Дата оновлення", "date")], task_templates=[F("created_by", "Додав", "user"), _made()], applications=[_made()]).items():
    ENTITIES[_n].setdefault("computed", []).extend(_c)
# стовпці списків: ті самі, у тому самому порядку
for _n, _k in dict(
        leads=["patronymic", ("last_name", "Прізвище"), ("student_id", "Учень"), ("email", "Ел. пошта"), ("phone", "Телефон"), "tags", ("manager_id", "Прикріплений до"), "status_id", ("source_id", "Джерело"), ("next_date", "Нагадування"), ("last_contact", "Останній контакт"), "created_at", "late", "n_prop", "n_inv", "conv_at", ("fill", "Заповненість досьє"),
               "period_ids", "client_kind", ("extra_id", "Extra Activities"), "heard_ids", "messenger_id", "type_id", ("tunnel", "Тунелі продаж"), ("substatus_id", "Підстатус"), ("location_id", "Школа"), ("class_id", "Клас"), ("utm_content", "Додаткові параметри (utm_content)"), ("utm_campaign", "Рекламна компанія (utm_campaign)"),
               ("utm_medium", "Тип трафіку (utm_medium)"), ("utm_source", "Джерело трафіку (utm_source)"), "year_id", ("reason_id", "Причина"), "extra_info", "days", ("forecast", "Прогноз менеджера")],
        students=[("m_email", "Основна ел. пошта"), "notes_text", ("m_phone", "Телефон"), ("on", "Включено"), ("manager_id", "Персональний менеджер"), ("status_id", "Статус клієнта"), "last_contact", "last_contract", "near", "created_at", "kin", ("mother_id", "ПІП матері"), "m_phone2", "m_work", ("m_prof", "Сфера професійної діяльності"),
                  ("m_email2", "Електронна пошта матері"), ("father_id", "ПІП батька"), ("f_phone", "Номер телефону батька"), "f_work", "f_prof", ("f_email", "Електронна пошта батька"), ("location_id", "Школа"), "class_id", ("birth", "День народження"), ("security", "Безпека"), ("cert_added", "Документ свідоцтва додано"), ("aikom_in", "Дата зарахування до AIKOM")],
        contracts=["title", ("student_id", "Клієнт"), ("payer_id", "Реквізити"), ("type_id", "Тип договору"), ("total", "Сума договору"), ("proposal_id", "Пропозиція"), ("start", "Дата початку"), ("end", "Дата закінчення"), "tags", ("manager_id", "Відповідальний менеджер"), ("signed", "Підпис"), ("original_received", "Оригінал отримано"), "status_id",
                   "n_files", ("number", "Номер договору"), ("date", "Дата договору"), ("company_id", "Мультикомпанія"), ("payment_type_id", "Тип оплати"), "vchasno"],
        invoices=[("number", "Рахунок №"), ("amount", "Сума"), "year", ("date", "Дата створення"), "paid_at", ("student_id", "Клієнт"), "payer", "offer", "tags", ("due", "Оплатити до"), ("manager_id", "Відповідальний менеджер"), "status", ("company_id", "Мультикомпанія"), "vchasno"],
        proposals=[("number", "Пропозиція №"), "title", ("lead_id", "Для"), ("student_id", "Реквізити"), ("total", "Разом"), "date", "open_till", "tags", "created_at", "contract", "invoice", ("manager_id", "Відповідальний менеджер"), "status_id", "company"],
        payments=[("invoice_id", "Рахунок №"), ("method_id", "Спосіб платежу"), ("transaction_ref", "Транзакція ID"), ("student_id", "Клієнт"), "payer", ("cur_amount", "Сума в валюті оплати"), ("rate", "Курс валюти"), "in_cur", "date", "company"],
        waybills=[("number", "Накладна №"), ("date", "Дата накладної"), ("signed", "Підписана"), ("invoice_id", "Рахунок №"), ("method_id", "Спосіб оплати"), ("student_id", "Клієнт"), "payer", ("total", "Сума"), "tags", ("manager_id", "Відповідальний менеджер"), "created_at", "vchasno"],
        tasks=[("title", "Назва задачі"), "chk", "n_new", "hot", "important", "status_id", ("start", "Дата початку"), "due", "done_at", "created_by", ("assignee_id", "Виконавці"), "watchers", "tags", "priority_id", ("hours", "Витрачено часу"), "n_sub"],
        projects=[("title", "Назва проекту"), "hot", "important", ("student_id", "Клієнт"), "pay_kind", "tags", ("progress", "Прогрес"), ("hours", "Загальний робочий час"), ("costs", "Сумарні витрати"), ("start", "Дата початку"), "due", ("members", "Учасники проекту"), "status_id", ("stage_id", "Стадія проекту")],
        expenses=[("cat_id", "Категорія"), ("amount", "Сума"), ("date", "Дата"), "title", ("n_files", "Квитанція витрати"), "manager_id", "project_id", ("student_id", "Клієнт"), "payer", "invoice_id", "reg_number", "method_id", ("source_id", "Джерело"), ("campaign", "Кампанія"), "romi", "roi", ("company_id", "Мультикомпанія")],
        prices=["title", "descr", "price", "discount", "net", "cur", ("unit_id", "Одиниці виміру"), ("cat_id", "Назва категорії")],
        calls=["direction", ("manager_id", "Співробітник"), "contact", "rel", "ckind", ("phone", "Номер контакту"), ("minutes", "Тривал., хв"), "at", ("result_id", "Результат"), ("note", "Коментар")],
        goals=["title", "manager_id", ("target", "Досягнення"), ("done", "Виконано"), ("percent", "Прогрес"), ("start", "Дата початку"), ("end", "Дата закінчення"), ("kind", "Тип мети")],
        announcements=[("title", "Ім'я"), "cover_id", ("who", "Видимість оголошення"), "date"], surveys=["title", "n_q", "n_u", "created_at", "on"], articles=["title", "cat_id", "created_by", ("changed", "Дата оновлення"), "views", "likes", "on"],
        outgoing=["number", "title", "date", ("student_id", "Учень"), ("manager_id", "Відповідальний менеджер")], shipments=["ttn", "title", "date", "status_id", "recipient", ("student_id", "Учень"), ("manager_id", "Відповідальний менеджер")], orders=["number", "title", "date", "start", "end", ("signed", "Підпис"), "employee_id"],
        departments=["title", "head_id", "parent_id", "members"]).items():
    VIEW.setdefault(_n, {})["cols"] = _k
VIEW.update(reminders=dict(new="Нове нагадування", cols=["about", "title", "at", ("before", "Нагадати"), "user_id", "done", "priority_id"]), events=dict(new="Нова подія"), plans=dict(new="Новий запис"), blocks=dict(new="Новий блок"), companies=dict(new="Додати юрособу", cols=[("full_name", "Назва"), "company_id", "created_at", "off", "edrpou", "iban", "signer"]),
            templates=dict(new="Новий шаблон", cols=["kind", "title", "created_at", "changed"]), task_templates=dict(new="Новий шаблон", cols=["type_id", "title", "created_by", "created_at", "days"]),
            currencies=dict(new="Додати валюту", cols=[("title", "ISO код"), "name", "symbol", ("rate", "Курс до гривні"), "buy", "sell", "date", "off"]), taxes=dict(new="Додати податкову ставку"), tunnels=dict(new="Новий тунель"), forms=dict(new="Нова форма"), processes=dict(new="Нове правило"),
            groups=dict(new="Додати групу"), replies=dict(new="Нова відповідь"), msg_templates=dict(new="Новий шаблон"), sms=dict(new="Нова розсилка"), outgoing=dict(new="Нова вихідна кореспонденція"), shipments=dict(new="Нова відправка"), applications=dict(new="Нова заява"), type_statuses=dict(new="Додати інтерес"))
# ===== поля, стовпці й назви кнопок =====
LISTS["reminder_kind"] = ("Типи нагадувань", ["Дзвінок", "Зустріч", "Лист", "Оплата", "Інше"])
_cur = lambda: F("currency_id", "Валюта", "ref", ref="currencies")
_g = lambda g, *fs: [dict(f, g=g) for f in fs]
_add("leads", *_g("Додаткова інформація", F("company_name", "Назва"), F("position", "Посада"), F("region", "Область"), F("country", "Країна"), F("zip", "Поштовий індекс"), _cur()),
     F("contacted", "Зв'язалися сьогодні", "bool"), F("form_id", "Форма на сайті", "ref", ref="forms", readonly=True, filter=True))
_add("students", F("email", "Ел. пошта", "email"), F("phone", "Телефон", "phone"), F("city", "Місто"), F("country", "Країна"), F("website", "Веб-сайт"), _cur())
_add("tasks", F("public", "Для всіх", "bool"), F("billable", "Оплачуване", "bool"), F("client_see", "Видимий клієнту", "bool"), F("template_id", "Шаблон задачі", "ref", ref="task_templates", filter=True))
_add("contracts", F("hide_items", "Приховати цінову пропозицію", "bool"), _cur(), F("template_id", "Шаблон договору", "ref", ref="templates"))
_add("invoices", F("proposal_id", "Комерційна пропозиція", "ref", ref="proposals"), F("project_id", "Проект", "ref", ref="projects"), F("methods", "Дозволені способи оплати", "multi", list="pay_method"),
     F("admin_note", "Примітка адміністратора", "textarea"), F("client_note", "Примітка клієнта", "textarea"), F("terms", "Умови", "textarea"))
_add("proposals", F("contact", "Контакт"), F("company_id", "Мультикомпанія", "list", list="company", filter=True), F("address", "Адреса"), F("city", "Місто"), F("region", "Область / Район"), F("country", "Країна"), F("zip", "Індекс"),
     F("email", "Ел. пошта", "email"), F("phone", "Телефон", "phone"), F("template_id", "Шаблон пропозиції", "ref", ref="templates"))
_add("projects", F("by_hand", "Прогрес вручну, % (порожньо: рахувати через завдання)", "number", min=0, max=100), F("client_see", "Видимий клієнту", "bool"), F("client_tasks", "Клієнт бачить завдання проекту", "bool"),
     F("client_time", "Клієнт бачить витрачений час", "bool"), F("hide_tasks", "Приховати завдання з головної таблиці", "bool"), F("no_stats", "Без статистики", "bool"))
_add("expenses", F("billable", "Оплачуваний", "bool"), F("in_roi", "Враховувати в ROI", "bool"), F("auto_inv", "Автостворення рахунку", "bool"))
_add("goals", F("tags", "Теги", "multi", list="tag", filter=True), F("tell_start", "Повідомити працівника про початок", "bool"), F("tell_done", "Повідомити, коли мету досягнуто", "bool"), F("tell_fail", "Повідомити, якщо мету не досягнуто", "bool"),
     F("cycles", "Всього циклів (порожньо: без обмеження)", "number", min=1, max=120), F("told", "Повідомлено", readonly=True))
_add("announcements", F("client_groups", "Групи клієнтів (порожньо: усі)", "multi", list="client_status"))
_add("articles", F("no_comments", "Вимкнути коментарі", "bool"))
_add("reminders", F("kind_id", "Тип нагадування", "list", list="reminder_kind", filter=True))
_add("todo", F("priority_id", "Пріоритет", "list", list="priority", filter=True), F("user_id", "Виконавець", "user", filter=True), F("watchers", "Спостерігачі", "users", filter=True))
ENTITIES["todo"]["own"] = ["created_by", "user_id", "watchers"]
_add("notes", F("project_id", "Проект", "ref", ref="projects"))
_add("calls", F("title", "Назва"), F("ext_number", "Зовнішній номер"), F("wait", "Очікування, с", "number", min=0, max=3600))
_add("outgoing", F("company_id", "Мультикомпанія", "list", list="company", filter=True))
_add("orders", F("company_id", "Мультикомпанія", "list", list="company", filter=True))
_FL = dict(leads=("substatus_id", "period_ids", "extra_id", "utm_source", "utm_medium", "utm_campaign", "utm_content"), students=("status_id",), tasks=("type_id", "project_id", "status_id"), projects=("members",), reminders=("user_id",), outgoing=("manager_id",),
           shipments=("manager_id",), payments=("method_id",), goals=("manager_id",), sms=("template_id",))
for _n, _k in _FL.items():
    for _f in ENTITIES[_n]["fields"]:
        if _f["key"] in _k:
            _f["filter"] = True
for _n, _c in dict(sms=[_py("state", "Статус SMS"), F("created_by", "Ким надіслано", "user"), _py("whom", "Тип одержувача")], outgoing=[_py("vchasno", "Статус Вчасно")], shipments=[_py("payer", "Реквізити")]).items():
    ENTITIES[_n].setdefault("computed", []).extend(_c)
for _n, _k in dict(
        reminders=["about", ("title", "Опис"), ("at", "Дата"), ("user_id", "Нагадати"), ("done", "Статус"), "kind_id", "before", "priority_id"],
        calls=["title", ("direction", "Стан"), "ext_number", ("manager_id", "Співробітник"), "contact", ("rel", "Звʼязок із клієнтом"), "ckind", ("phone", "Номер контакту"), ("wait", "Очікув., с"), ("minutes", "Тривал. розмов., хв"), "at", ("result_id", "Результат дзвінка"), ("note", "Коментар")],
        sms=["title", "state", "created_by", ("template_id", "Імʼя шаблону"), ("text", "SMS шаблон"), ("audience", "Одержувач"), "whom", ("date", "Дата надсилання")],
        outgoing=[("number", "Номер"), "title", ("date", "Дата створення"), ("student_id", "Учень"), ("manager_id", "Відповідальний менеджер"), "vchasno"], shipments=["title", ("date", "Дата створення"), "status_id", ("student_id", "Учень"), "payer", ("manager_id", "Відповідальний менеджер"), "ttn"],
        orders=[("number", "Номер"), ("start", "Дата початку"), ("end", "Дата закінчення"), ("signed", "Підпис"), "employee_id", "title"], surveys=[("title", "Назва"), "n_q", "n_u", "created_at", "on"],
        articles=[("title", "Назва статті"), "cat_id", "created_by", ("changed", "Дата оновлення"), "views", "likes", "on"]).items():
    VIEW.setdefault(_n, {})["cols"] = _k
_NEW = dict(companies="Новий реквізит компанії", taxes="Новий податок", processes="Додати Правило", replies="Нова заготовлена відповідь", msg_templates="Додати новий шаблон", templates="Додати новий шаблон", task_templates="Додати новий шаблон задач",
            groups="Створити", tunnels="Створити тунель", outgoing="Додати вихідну кореспонденцію", shipments="Додати документ Укрпошти", sms="Відправити SMS")
for _n, _t in _NEW.items():
    if _n in ENTITIES:
        VIEW.setdefault(_n, {})["new"] = _t
VIEW["invoices"]["form"] = [["student_id", "contract_id", ["proposal_id", "project_id"], ["date", "due"], "company_id", "amount", "tax_id", "methods"], ["manager_id", ["repeat", "repeat_left"], "tags", "purpose", "admin_note"]]
VIEW["proposals"]["form"] = [["title", "lead_id", "student_id", ["date", "open_till"], "company_id", "template_id"], ["status_id", "manager_id", "contact", "address", ["city", "region"], ["country", "zip"], ["email", "phone"], "tax_id", "tags"]]
VIEW["projects"]["form"] = [["title", "student_id", ["pay_kind", "status_id"], "budget", ["hour_price", "hours_plan"], "members", ["start", "due"], "by_hand"], ["manager_id", "stage_id", "tags", ["hot", "important"], ["hide_tasks", "no_stats"], "client_see", ["client_tasks", "client_time"]]]
# фільтри, яких немає серед стовпців: значення дає довідник (list) або інший розділ (ref), умову core.FILTERS
VIEW["leads"]["filters"] = [F("in_tunnel", "Тунелі продаж", "ref", ref="tunnels")]
VIEW["invoices"]["filters"] = [F("pay", "Способи оплати", "list", list="pay_method")]
VIEW["payments"]["filters"] = [F("company", "Мультикомпанія", "list", list="company")]
for _n, _t in dict(goals="Цілі", calls="Бінотел", sms="SMS").items():
    ENTITIES[_n]["title"] = VIEW.setdefault(_n, {})["title"] = _t
for _n, _v in VIEW.items():
    ENTITIES[_n]["view"] = _v
if not any(f["key"] == "student_id" for f in ENTITIES["payments"]["computed"]):
    ENTITIES["payments"]["computed"].append(F("student_id", "Учень", "ref", ref="students"))
for _k, _v in values.V.items():
    LISTS[_k] = (LISTS[_k][0], _v)
for _f in ENTITIES["projects"]["fields"]:
    if _f["key"] == "pay_kind":
        _f["choices"] = dict(fixed="Фіксована ставка", bill="По рахунку", hours="Погодинна за проект", task="Погодинна за завдання", none="Без оплати")
for _n, _k in dict(contracts=("year_id", "company_id", "location_id"), leads=("class_id", "year_id"), payments=("method_id",), waybills=("method_id",), projects=("pay_kind",)).items():
    for _f in ENTITIES[_n]["fields"]:
        if _f["key"] in _k:
            _f["filter"] = True
LISTS["time_tag"] = ("Теги робочого часу", ["Зустріч", "Дзвінки", "Документи", "Навчання"])
CUSTOM_OK += ("events",)
# за якою датою працюють фільтри «Від» і «До»; типово: поле date, а якщо його немає, дата створення
DATE_KEY = dict(reminders="at", calls="at", tasks="due", projects="start", goals="start", milestones="due", surveys="start", events="start", moves="date", leads="created_at", students="created_at")
JOURNAL = ("leads", "students", "contracts", "invoices", "proposals", "tasks", "projects", "waybills")  # розділи з журналом змін у картці

for _n, _e in ENTITIES.items():  # назва поля, яким інші записи посилаються на цей
    _e["one_key"] = {"leads": "lead_id", "students": "student_id", "projects": "project_id", "contracts": "contract_id", "invoices": "invoice_id", "tasks": "parent_id", "products": "product_id", "proposals": "proposal_id", "expenses": "expense_id", "blocks": "block_id"}.get(_n)
