# Агент поддержки магазина онлайн-курсов

Агент отвечает покупателям магазина онлайн-курсов и выполняет действия: находит заказы по email, показывает статус,
оформляет возврат и выдаёт сертификат.

Видео защиты: https://disk.360.yandex.ru/i/IpLJ6Ub_qBbBuQ

---

## Структура проекта

```
agent/          # код агента
	config.py   # настройки
	llm.py      # клиент к локальной LLM
	db.py       # работа с SQLite-базой магазина
	tools.py    # инструменты агента
	loop.py     # агентский цикл
	chat.py     # чат
eval/
	cases.py    # 28 eval-кейсов с проверками
	run_eval.py # запуск eval, метрики, трейсы
data/
	shop.sql
	rules.md 
	courses.md
docs/model.md
traces/         # сюда пишутся трейсы (eval и чата)
README.md
REPORT.md
```

---

## Запуск

Зависимостей нет - только стандартная библиотека Python, поэтому venv не нужен.

### 1. Режим чата

```bash
python3 -m agent.chat
```

Программа спросит email покупателя (можно пропустить) и дальше принимает вопросы. Для чата база хранится в файле `data/shop.db` (создаётся при первом запуске), чтобы возвраты и сертификаты сохранялись между сообщениями.

### 2. Полный Eval

```bash
python3 -m eval.run_eval
python3 -m eval.run_eval refund_ok_recent # если хотим конкретный кейс
```

Eval прогоняет каждый кейс трижды на свежей базе в памяти, проверяет результат кодом, считает долю успешных прогонов, токены и время, и пишет трейсы в `traces/`.

### 3. Проверить один запрос вручную

```bash
python3 -c "
from agent import db, loop
conn = db.connect()
r = loop.run_agent('Верните деньги по заказу A-102', 'boris.kovalev@example.com', conn)
print(r.final_answer)
print('инструменты:', r.tool_calls, '| токенов:', r.total_tokens)
"
```

