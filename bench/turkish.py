"""Turkish text helpers: case folding, dates, times, amounts and city suffixes."""

from __future__ import annotations

from datetime import date

MONTHS = (
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
)
WEEKDAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")

_BACK_VOWELS = set("aıou")
_FRONT_VOWELS = set("eiöü")
_VOICELESS = set("çfhkpsşt")


def tr_lower(s: str) -> str:
    """Turkish-aware lowercase: İ -> i, I -> ı. Never use plain str.lower() on Turkish."""
    return s.replace("İ", "i").replace("I", "ı").lower()


# --- dates -----------------------------------------------------------------

def date_long(d: date, weekday: bool = True) -> str:
    """15 Ocak 2027 Cuma"""
    s = f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    return f"{s} {WEEKDAYS[d.weekday()]}" if weekday else s


def date_dotted(d: date) -> str:
    """15.01.2027"""
    return f"{d.day:02d}.{d.month:02d}.{d.year}"


def date_slash(d: date) -> str:
    """15/1/27"""
    return f"{d.day}/{d.month}/{d.year % 100:02d}"


def date_day_month(d: date) -> str:
    """15 Ocak"""
    return f"{d.day} {MONTHS[d.month - 1]}"


# --- numbers ---------------------------------------------------------------

_ONES = ("", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz")
_TENS = ("", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan")


def _below_thousand(n: int) -> list[str]:
    hundreds, rest = divmod(n, 100)
    tens, ones = divmod(rest, 10)
    words = []
    if hundreds:
        words += (["yüz"] if hundreds == 1 else [_ONES[hundreds], "yüz"])
    if tens:
        words.append(_TENS[tens])
    if ones:
        words.append(_ONES[ones])
    return words


def number_words(n: int) -> str:
    """2500 -> 'iki bin beş yüz'. Supports 0 <= n < 1_000_000."""
    if not 0 <= n < 1_000_000:
        raise ValueError(n)
    if n == 0:
        return "sıfır"
    thousands, rest = divmod(n, 1000)
    words: list[str] = []
    if thousands:
        words += (["bin"] if thousands == 1 else _below_thousand(thousands) + ["bin"])
    words += _below_thousand(rest)
    return " ".join(words)


def tl_number(x: float, decimals: bool) -> str:
    """1250.5 -> '1.250,50' (decimals=True) or 3400 -> '3.400'."""
    whole = int(round(x * 100)) // 100
    kurus = int(round(x * 100)) % 100
    s = f"{whole:,}".replace(",", ".")
    return f"{s},{kurus:02d}" if decimals else s


# --- suffixes --------------------------------------------------------------

def _last_vowel(word: str) -> str:
    for ch in reversed(tr_lower(word)):
        if ch in _BACK_VOWELS or ch in _FRONT_VOWELS:
            return ch
    raise ValueError(word)


def city_suffix(city: str, case: str) -> str:
    """İzmir + 'loc' -> "İzmir'de"; 'abl' -> "İzmir'den"; 'loc_ki' -> "İzmir'deki"."""
    vowel = "a" if _last_vowel(city) in _BACK_VOWELS else "e"
    cons = "t" if tr_lower(city)[-1] in _VOICELESS else "d"
    base = {"loc": f"{cons}{vowel}", "abl": f"{cons}{vowel}n", "loc_ki": f"{cons}{vowel}ki"}[case]
    return f"{city}'{base}"


# Locative-possessive ending after a day number, read aloud: "ayın 3'ünde".
_DAY_ENDING = {
    0: "unda", 1: "inde", 2: "sinde", 3: "ünde", 4: "ünde", 5: "inde",
    6: "sında", 7: "sinde", 8: "inde", 9: "unda",
}
_TENS_ENDING = {10: "unda", 20: "sinde", 30: "unda"}


def day_of_month_phrase(day: int) -> str:
    """3 -> "ayın 3'ünde", 20 -> "ayın 20'sinde"."""
    ending = _DAY_ENDING[day % 10] if day % 10 else _TENS_ENDING[day]
    return f"ayın {day}'{ending}"


# --- times -----------------------------------------------------------------

_HOUR_LOC = {
    1: "birde", 2: "ikide", 3: "üçte", 4: "dörtte", 5: "beşte", 6: "altıda",
    7: "yedide", 8: "sekizde", 9: "dokuzda", 10: "onda", 11: "on birde", 12: "on ikide",
}
_MINUTE_LOC = {15: "te", 30: "da", 45: "te"}


def spoken_time(hour: int, minute: int) -> str:
    """15:00 -> 'öğleden sonra üçte', 09:30 -> 'sabah dokuz buçukta'. minute in {0, 30}."""
    if minute not in (0, 30):
        raise ValueError(minute)
    if 7 <= hour <= 11:
        part = "sabah"
    elif hour == 12:
        part = "öğlen"
    elif 13 <= hour <= 17:
        part = "öğleden sonra"
    elif 18 <= hour <= 21:
        part = "akşam"
    else:
        raise ValueError(hour)
    h12 = hour if hour <= 12 else hour - 12
    if minute == 0:
        return f"{part} {_HOUR_LOC[h12]}"
    word = _HOUR_LOC[h12]
    stem = {"birde": "bir", "ikide": "iki", "üçte": "üç", "dörtte": "dört", "beşte": "beş",
            "altıda": "altı", "yedide": "yedi", "sekizde": "sekiz", "dokuzda": "dokuz",
            "onda": "on", "on birde": "on bir", "on ikide": "on iki"}[word]
    return f"{part} {stem} buçukta"


def dotted_time(hour: int, minute: int) -> str:
    """14:30 -> "saat 14.30'da". minute in {15, 30, 45}."""
    return f"saat {hour:02d}.{minute:02d}'{_MINUTE_LOC[minute]}"
