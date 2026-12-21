"""Calendar bounds from traveller text. Never use assistant prose or example dates.

These helpers check quoted numbers and calendar ranges. The planner
does not infer opening hours or appointment availability from dates.
"""

import re
import unicodedata
from datetime import date, timedelta

_SMALL = [
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_COUNT_WORDS = {word: n for n, word in enumerate(_SMALL, 1)}
for _n, _ten in enumerate(_TENS, 2):
    _COUNT_WORDS[_ten] = _n * 10
    for _m, _word in enumerate(_SMALL[:9], 1):
        _COUNT_WORDS[_ten + " " + _word] = _n * 10 + _m
_DIGITS = "一二三四五六七八九"
_CN_WORDS = {char: n for n, char in enumerate(_DIGITS, 1)}
_CN_WORDS["两"] = _CN_WORDS["兩"] = 2
for _n, _ten in enumerate(" " + _DIGITS[1:], 1):
    for _m, _word in enumerate(" " + _DIGITS):
        _CN_WORDS[_ten.strip() + "十" + _word.strip()] = _n * 10 + _m


def day_index(text):
    """Parse the ordinal printed in a validated day heading, including partial trips."""
    if text.isdecimal() and len(text) <= 3:
        return int(text) or None
    return _CN_WORDS.get(text)


MAX_DAYS = 40
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
_MONTH = r"(?:" + "|".join(m[:3] + "(?:" + m[3:] + ")?" for m in MONTHS) + r"|sept)\.?"
_D = r"(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?"
_DATE = (
    r"(?:\d{4}[-./]\d{1,2}[-./]\d{1,2}|(?:\d{4}年)?\d{1,2}月\s*\d{1,2}[号日]?|(?:"
    + _MONTH
    + r"\s*"
    + _D
    + r"|"
    + _D
    + r"\s*"
    + _MONTH
    + r")(?:,?\s+\d{4})?)"
)
_DATE_RE = re.compile(r"(?<![a-z0-9])" + _DATE + r"(?![a-z0-9])", re.IGNORECASE)
_LINK = r"(?:[-~–—～]|to|through|until|till|至|到)"
_SHORT = re.compile(
    r"(?<![a-z0-9])(?:(?P<m>"
    + _MONTH
    + r"|\d{1,2}月)\s*(?P<d>"
    + _D
    + r")[号日]?\s*"
    + _LINK
    + r"\s*(?P<f>"
    + _D
    + r")[号日]?|(?P<b>"
    + _D
    + r")\s*"
    + _LINK
    + r"\s*(?P<e>"
    + _D
    + r")\s*(?P<n>"
    + _MONTH
    + r"))(?![a-z0-9])",
    re.IGNORECASE,
)
_CARDINAL = (
    r"(?:\d{1,3}|[一二两兩三四五六七八九十]{1,3}|"
    + "|".join(sorted(_COUNT_WORDS, key=len, reverse=True))
    + r")"
)
_COUNT = re.compile(
    r"(?<![a-z0-9.第])("
    + _CARDINAL
    + r")(?:\s*(?:days?|天)?\s*"
    + _LINK
    + r"\s*("
    + _CARDINAL
    + r"))?[\s-]*(days?\b|nights?\b|weeks?\b|天|晚|日游|星期|周)",
    re.IGNORECASE,
)


def without_dates_or_duration(text):
    """Dates and trip lengths aren't search terms for a named attraction."""
    return _COUNT.sub(" ", _SHORT.sub(" ", _DATE_RE.sub(" ", text)))


def _md(raw):
    month = re.search(_MONTH, raw, re.IGNORECASE)
    if month:
        digits = list(map(int, re.findall(r"\d+", raw)))
        m = next(i for i, v in enumerate(MONTHS, 1) if v.startswith(month[0][:3].lower()))
        return (digits[1] if len(digits) > 1 else 0, m, digits[0])
    numbers = list(map(int, re.findall(r"\d+", raw)))
    return tuple(numbers if len(numbers) == 3 else [0, *numbers])


def _span(a, b):
    y, m, d = a
    z, n, e = b
    # A yearless leap day or a Feb/Mar boundary isn't a fixed duration.
    if not y and not z and (m <= 2 < n or (m, d) == (2, 29) or (n, e) == (2, 29)):
        return None
    rollover = int(n < m)
    if not y:
        y = z - rollover if z else 2000
    if not z:
        z = y + rollover
    try:
        start, end = date(y, m, d), date(z, n, e)
    except ValueError:
        return None
    delta = (end - start).days + 1
    if not 1 <= delta <= 366:
        return None
    return delta, start if a[0] or b[0] else None


def specific_day(raw):
    """A single, explicitly dated visit. Do not invent a year or choose between options."""
    found = list(_DATE_RE.finditer(raw))
    if len(found) != 1 or _SHORT.search(raw):
        return None
    year, month, day = _md(found[0][0])
    if not year:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _range_parts(raw):
    found = list(_DATE_RE.finditer(raw))
    if len(found) == 2:
        left, right = found
        middle = raw[left.end() : right.start()]
        if not (
            re.search(
                r"\b(?:to|through|until|till|leav\w*|depart\w*|out|return\w*|and)\b|[-~–—～]|至|到|离开|回程|出发|返程",
                middle,
                re.IGNORECASE,
            )
            and not re.search(r"\bor\b|或者|或是|还是", middle, re.IGNORECASE)
        ):
            return None
        return _md(left[0]), _md(right[0])
    if len(found) <= 1:
        match = _SHORT.search(raw)
        if match and not _SHORT.search(raw, match.end()):
            m = match["m"] or match["n"]
            suffix = re.match(r",?\s+(\d{4})(?!\d)", raw[match.end() :])
            prefix = re.search(r"(\d{4})年$", raw[: match.start()])
            year = int((suffix or prefix)[1]) if suffix or prefix else 0
            left = _md(m + (match["d"] or match["b"]))
            right = _md(m + (match["f"] or match["e"]))
            return (year, *left[1:]), (year, *right[1:])
    return None


def calendar(raw, previous=None):
    """Resolve an abbreviated edit only inside the same traveller-confirmed window."""
    if not raw or not (parts := _range_parts(raw)):
        return None
    a, b = parts
    if not previous or a[0] or b[0]:
        return _span(a, b)
    old = calendar(previous)
    if old and old[1] and old[0] <= MAX_DAYS:
        points = [old[1] + timedelta(days=i) for i in range(old[0])]
        matches = {(d.month, d.day): d for d in points}
        start, end = matches.get(a[1:]), matches.get(b[1:])
        if start and end and start <= end:
            return (end - start).days + 1, start
    return _span(a, b)


def number(raw):
    return _COUNT_WORDS.get(raw.casefold()) or day_index(raw)


def bounds(raw, previous=None):
    """Inclusive (minimum, maximum) for a single unambiguous traveller quote."""
    if not isinstance(raw, str) or not raw or len(raw) > 1300:
        return None
    raw = unicodedata.normalize("NFKC", raw).strip()
    span = calendar(raw, previous)
    if span:
        return (span[0],) * 2
    raw = re.sub(r"\b(?:timed|untimed|detailed|full)\s+(?=days?\b)", "", raw, flags=re.IGNORECASE)
    found = []
    for m in _COUNT.finditer(raw):
        tail = raw[m.end() :].lstrip()
        if re.match(
            r"(?:trips\b|tours?\b|passes?\b|tickets?\b|per\b|ago\b|以前|以后|之后|通票)",
            tail,
            re.IGNORECASE,
        ):
            continue
        if found and (re.match(r"(?:trip|tour)\b", tail, re.IGNORECASE) or m[3] == "日游"):
            continue
        if re.search(
            r"(?:\bday|第|每|过去|last|per|every|after|in)\s*$", raw[: m.start()], re.IGNORECASE
        ):
            continue
        a, b = number(m[1]), number(m[2] or m[1])
        if not (a and b and 0 < a <= b):
            continue
        unit = m[3].lower()
        if unit.startswith("night") or unit == "晚":
            a += 1
            b += 1
        elif unit.startswith("week") or unit in ("星期", "周"):
            a *= 7
            b *= 7
        found.append((a, b))
    return found[0] if found and len(set(found)) == 1 else None


def dates(raw, n, previous=None):
    info = calendar(raw, previous)
    if not info or info[0] != n or not info[1]:
        return []
    return [(info[1] + timedelta(days=i)).isoformat() for i in range(n)]
