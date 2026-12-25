"""Интерактивный чат с агентом.

Запуск из корня проекта:
    python -m agent.chat
"""
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from . import config, db, loop

# Regex шаблон email
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")


def prompt_email(conn, prompt):
    """Спрашивает email у пользователя и проверяет его по базе.

    Возвращает валидный email существующего покупателя или None, если пользователь
    нажал Enter.
    """
    while True:
        value = input(prompt).strip()
        if not value:
            return None
        if db.get_customer(conn, value):
            return value
        print("Покупатель с таким email не найден. Проверьте адрес (или Enter, чтобы пропустить).")


def extract_email(message):
    match = _EMAIL_RE.search(message)
    return match.group(0) if match else None


def write_chat_trace(path, email, message, result):
    """Дописывает один обмен (сообщение + ответ агента) в JSONL-файл."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "ts": datetime.now().isoformat(timespec="seconds"),
            "email": email,
            "message": message,
            "final_answer": result.final_answer,
            "tool_calls": result.tool_calls,
            "trace": result.trace,
            "steps": result.steps,
            "total_tokens": result.total_tokens,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "duration": round(result.duration, 2),
            "stop_reason": result.stop_reason,
            "model": config.MODEL,
            "git_rev": config.GIT_REV,
        }, ensure_ascii=False) + "\n")


def main():
    print("=== Агент поддержки магазина онлайн-курсов ===\n")

    db_path = db.config.DATA_DIR / "shop.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    db.load_schema(conn)

    traces_dir = Path(__file__).resolve().parent.parent / "traces"
    traces_dir.mkdir(exist_ok=True)
    chat_log = traces_dir / f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
    print(f"Трейс сессии: {chat_log}\n")

    email = prompt_email(conn, "Email покупателя (Enter - пропустить): ")
    if email:
        print(f"Покупатель: {email}\n")
    print("Пишите вопросы. Для выхода введите 'выход' или Ctrl+C.\n")

    while True:
        try:
            message = input("Вы: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nДо свидания!")
            break
        if not message:
            continue
        if message.lower() in ("выход", "exit", "quit"):
            print("До свидания!")
            break

        if email is None:
            candidate = extract_email(message)
            if candidate:
                if db.get_customer(conn, candidate):
                    email = candidate
                    print(f"Покупатель: {email}\n")
                else:
                    print("Покупатель с таким email не найден. Проверьте адрес.\n")


        while True:
            result = loop.run_agent(message, email, conn)
            if not result.needs_email:
                print(f"\nАгент: {result.final_answer}\n")
                if result.tool_calls:
                    print(f"  (инструменты: {', '.join(result.tool_calls)}, "
                          f"токенов: {result.total_tokens})\n")
                write_chat_trace(chat_log, email, message, result)
                break
            # если email понадобилась во время диалога
            email = prompt_email(conn, "Email покупателя: ")
            if email:
                print(f"Покупатель: {email}\n")
                continue  # перезапускаем тот же message уже с email
            print(f"\nАгент: {result.final_answer}\n")
            write_chat_trace(chat_log, email, message, result)
            break


if __name__ == "__main__":
    main()
