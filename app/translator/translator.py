"""Переводчик названий запчастей EN → RU.

Статический словарь + Google Translate (fallback) + кеш в памяти.
"""

from deep_translator import GoogleTranslator

from .static_dict import DICT

# Кеш переводов (заполняется при runtime)
_cache: dict[str, str] = {}

# Lazy-инициализация переводчика
_translator: GoogleTranslator | None = None


def _get_translator() -> GoogleTranslator:
    global _translator
    if _translator is None:
        _translator = GoogleTranslator(source="en", target="ru")
    return _translator


def translate(text: str) -> str:
    """Перевести текст EN → RU.

    Порядок: пустая строка → словарь → кеш → Google Translate → оригинал.
    """
    if not text or not text.strip():
        return text

    key = text.strip().lower()

    # Статический словарь
    if key in DICT:
        return DICT[key]

    # Кеш
    if key in _cache:
        return _cache[key]

    # Google Translate (fallback)
    try:
        result = _get_translator().translate(text.strip())
        if result:
            _cache[key] = result
            return result
    except Exception:
        pass

    return text


def get_cache() -> dict[str, str]:
    """Текущий кеш переводов (для отладки)."""
    return dict(_cache)
