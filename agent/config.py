import subprocess
from pathlib import Path

API_URL = "http://77.50.203.6/v1/chat/completions"
API_TOKEN = "b9aab3d7a1246818e3e1cd4260b5c531898e292bf949c11a"
MODEL = "qwen3.6-27b"

TODAY = "2026-12-15"

MAX_STEPS = 8
MAX_TOTAL_TOKENS = 20_000
MAX_COMPLETION_TOKENS = 1024 # максимум токенов на один ответ модели

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SHOP_SQL = DATA_DIR / "shop.sql"
RULES_MD = DATA_DIR / "rules.md"
COURSES_MD = DATA_DIR / "courses.md"


def _git_rev() -> str:
    """Короткий хэш git-коммита для трейсов"""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True,
        ).stdout.strip()
        return out or "unknown"
    except Exception:
        return "unknown"


GIT_REV = _git_rev()
