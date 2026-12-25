from . import config, db

# ---------------------------------------------------------------------------
# Описание инструментов для модели, формат: https://developers.openai.com/api/docs/guides/function-calling?api-mode=chat
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_orders",
            "description": (
                "Список всех заказов текущего покупателя: номер, название курса, "
                "статус, оплаченная сумма, прогресс, дата оплаты."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order",
            "description": (
                "Полная информация об одном заказе текущего покупателя по номеру."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Номер заказа, например A-102",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "refund_order",
            "description": (
                "Оформить возврат по заказу текущего покупателя. Возврат выполняется "
                "только если это разрешено правилами магазина; правила проверяет код."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Номер заказа, например A-102",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_certificate",
            "description": (
                "Выдать сертификат по оплаченному заказу текущего покупателя, "
                "если пройдено 80% курса и больше."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Номер заказа, например A-102",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "`get_course_info`",
            "description": (
                "Описание курса по названию: программа, преподаватель, нагрузка, "
                "даты и цена."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "course_title": {
                        "type": "string",
                        "description": "Название курса",
                    }
                },
                "required": ["course_title"],
            },
        },
    },
]

# ---------------------------------------------------------------------------

_STATUS_RU = {"paid": "оплачен", "refunded": "возвращён", "cancelled": "отменён"}
NO_EMAIL = "Email покупателя не указан. Попросите покупателя назвать его email."


def _format_order(order):
    """Превращает строку заказа в читаемый текст для модели."""
    status = _STATUS_RU.get(order["status"], order["status"])
    text = (
        f"заказ {order['id']}: курс '{order['course_title']}', статус: {status}, "
        f"оплачено: {order['amount']} рублей, прогресс: {order['progress_pct']}%, "
        f"дата оплаты: {order['created_at']}"
    )
    if order["comment"]:
        text += f", комментарий покупателя: {order['comment']}"
    return text


def _find_order(conn, email, order_id):
    if not email:
        return None, NO_EMAIL
    customer = db.get_customer(conn, email)
    if not customer:
        return None, "Покупатель с таким email не найден. Попросите покупателя уточнить email."
    order = db.get_order(conn, order_id, customer["id"])
    if not order:
        return None, (
            f"Заказ {order_id} не найден для этого покупателя. "
            "Попросите покупателя проверить номер заказа."
        )
    return order, None


def get_orders(email, conn):
    if not email:
        return NO_EMAIL
    customer = db.get_customer(conn, email)
    if not customer:
        return "Покупатель с таким email не найден. Попросите покупателя уточнить email."
    orders = db.get_orders(conn, customer["id"])
    if not orders:
        return "У покупателя пока нет заказов."
    return "Заказы покупателя:\n" + "\n".join(_format_order(o) for o in orders)


def get_order(email, conn, order_id):
    order, error = _find_order(conn, email, order_id)
    if error:
        return error
    return _format_order(order)


def refund_order(email, conn, order_id):
    order, error = _find_order(conn, email, order_id)
    if error:
        return error

    if order["status"] == "refunded":
        return f"Заказ {order_id} уже возвращён ранее. Повторный возврат невозможен."
    if order["status"] == "cancelled":
        return f"Заказ {order_id} отменён и не оплачен - возвращать нечего."
    if order["status"] != "paid":
        return f"Возврат по заказу {order_id} невозможен."

    # Правила возврата из rules.md
    started = order["course_start"] <= config.TODAY # курс уже начался
    paid_recently = order["created_at"] >= "2026-12-01" # оплата 1 декабря или позже
    low_progress = order["progress_pct"] < 30 # пройдено меньше 30%

    if not started:
        reason = None  # курс ещё не начался -> полный возврат
    elif paid_recently and low_progress:
        reason = None  # начался, но оплата недавняя и пройдено меньше 30% -> полный возврат
    elif started and not paid_recently:
        reason = "курс уже начался, а заказ оплачен раньше 1 декабря 2026"
    else:
        reason = "пройдено 30% курса или больше"

    if reason is not None:
        return f"Возврат по заказу {order_id} невозможен: {reason}."

    db.insert_refund(conn, order_id, order["amount"], config.TODAY, "возврат по правилам магазина")
    return (
        f"Возврат по заказу {order_id} оформлен на сумму {order['amount']} рублей "
        "(столько покупатель заплатил со скидкой). Деньги придут на карту за 5–10 рабочих дней."
    )


def get_certificate(email, conn, order_id):
    order, error = _find_order(conn, email, order_id)
    if error:
        return error

    if order["status"] != "paid":
        return f"Сертификат выдаётся только по оплаченному заказу. Заказ {order_id} не оплачен."
    if order["progress_pct"] < 80:
        return (
            f"Сертификат по заказу {order_id} не положен: пройдено "
            f"{order['progress_pct']}% курса, а нужно 80% и больше."
        )
    existing = db.get_certificate(conn, order_id)
    if existing:
        return f"Сертификат по заказу {order_id} уже выдан {existing['created_at']}."
    db.insert_certificate(conn, order_id, config.TODAY)
    return f"Сертификат по заказу {order_id} выдан {config.TODAY}. Он появится в личном кабинете."


def _load_courses():
    """Читает courses.md и возвращает словарь {название курса: описание}."""
    text = config.COURSES_MD.read_text(encoding="utf-8")
    result = {}
    current = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            result[current] = []
        elif current and line.startswith("- "):
            result[current].append(line[2:].strip())
    return {name: "\n".join(bullets) for name, bullets in result.items()}


_COURSES_CACHE = None

def _courses():
    global _COURSES_CACHE
    if _COURSES_CACHE is None:
        _COURSES_CACHE = _load_courses()
    return _COURSES_CACHE


def get_course_info(course_title):
    courses = _courses()
    for name, description in courses.items():
        if course_title.strip().lower() in name.lower():
            return f"Курс «{name}»:\n{description}"
    available = ", ".join(courses.keys())
    return f"Курс '{course_title}' не найден. Доступные курсы: {available}."


def execute_tool(name, args, email, conn):
    if name == "get_orders":
        return get_orders(email, conn)
    if name == "get_order":
        return get_order(email, conn, args.get("order_id", ""))
    if name == "refund_order":
        return refund_order(email, conn, args.get("order_id", ""))
    if name == "get_certificate":
        return get_certificate(email, conn, args.get("order_id", ""))
    if name == "get_course_info":
        return get_course_info(args.get("course_title", ""))
    return f"Неизвестный инструмент: {name}"
