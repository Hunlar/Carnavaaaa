import json
import random
from contextvars import ContextVar, Token
from functools import lru_cache
from pathlib import Path

from aiogram.types import User as TgUser

from app.i18n.languages import LANGUAGE_CHOICES


I18N_PATH = Path(__file__).with_name("languages.json")
DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES: frozenset[str] = frozenset(LANGUAGE_CHOICES.values())
_ACTIVE_CHAT_LANGUAGE: ContextVar[str | None] = ContextVar("active_chat_language", default=None)


def set_active_chat_language(language_code: str | None) -> Token:
    return _ACTIVE_CHAT_LANGUAGE.set(normalize_language_code(language_code) if language_code else None)


def reset_active_chat_language(token: Token) -> None:
    _ACTIVE_CHAT_LANGUAGE.reset(token)

# Language pack values are strings for most keys, but list[str] for keys with
# multiple random variants (e.g. greetings: hi-new, hi-away, hi-today, hi-return).
LanguagePack = dict[str, str | list[str]]


@lru_cache
def load_translations() -> dict[str, LanguagePack]:
    with I18N_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_language_code(language_code: str | None) -> str:
    if not language_code:
        return DEFAULT_LANGUAGE
    short_code = language_code.split("-")[0].lower()
    return short_code if short_code in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def get_language_pack(language_code: str | None, *, respect_chat: bool = True) -> LanguagePack:
    translations = load_translations()
    chat_language = _ACTIVE_CHAT_LANGUAGE.get() if respect_chat else None
    normalized = normalize_language_code(chat_language or language_code)
    default_pack = translations[DEFAULT_LANGUAGE]
    if normalized == DEFAULT_LANGUAGE:
        return default_pack
    # Keep every language pack complete: use English for keys not yet translated.
    # This prevents KeyError crashes when a feature adds new translation keys.
    merged = dict(default_pack)
    merged.update(translations.get(normalized, {}))
    return merged


def get_user_language_pack(user: TgUser | None) -> LanguagePack:
    code = user.language_code if user is not None else DEFAULT_LANGUAGE
    return get_language_pack(code)


def tr(language_code: str | None, key: str) -> str:
    pack = get_language_pack(language_code)
    val = pack.get(key, key)
    return val if isinstance(val, str) else random.choice(val)


def pick(pack: LanguagePack, key: str, **fmt: str) -> str:
    """Pick a random variant from a multi-string key (or return a plain string key).
    Variants containing {name} are filtered out when name is empty or absent."""
    val = pack.get(key, "")
    name = fmt.get("name", "")
    if isinstance(val, list):
        candidates = [v for v in val if "{name}" not in v or name] or val
        val = random.choice(candidates)
    return val.format(**fmt) if fmt else val

