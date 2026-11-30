LANGUAGE_CHOICES = {
    "🇹🇷 Türkçe": "tr",
    "🇬🇧 English": "en",
    "🇫🇮 Suomi": "fi",
    "🇷🇺 Русский": "ru",
}

_EN = list("abcdefghijklmnopqrstuvwxyz")
_FI = _EN + ["å", "ä", "ö"]
_RU = list("абвгдежзийклмнопрстуфхцчшщъыьэюя")
_TR = list("abcçdefgğhıijklmnoöprsştuüvyz")

LANGUAGE_LETTERS: dict[str, list[str]] = {
    "en": _EN,
    "fi": _FI,
    "ru": _RU,
    "tr": _TR,
}
