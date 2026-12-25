import json
import time
import urllib.request

from . import config


def chat_completion(messages, tools=None, max_tokens=None):
    """Один вызов модели.

    Параметры:
        messages - список сообщений (роли system/user/assistant/tool).
        tools - описание доступных инструментов или None.
        max_tokens

    Возвращает (message, usage):
        message - словарь с ключами "role", "content" и (не обязательно) "tool_calls"
        usage - словарь со счётчиками токенов.
    """
    body = {
        "model": config.MODEL,
        "stream": False,
        "messages": messages,
        "max_tokens": max_tokens or config.MAX_COMPLETION_TOKENS,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"

    data = json.dumps(body).encode()
    headers = {
        "Authorization": f"Bearer {config.API_TOKEN}",
        "Content-Type": "application/json",
    }

    # Несколько попыток, redundancy для проблем с сетью
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(config.API_URL, data, headers)
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = json.loads(response.read().decode())
            message = payload["choices"][0]["message"]
            usage = payload.get("usage") or {}
            return message, usage
        except Exception as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))

    raise RuntimeError(f"Не удалось вызвать LLM: {last_error!r}")
