"""Spoken number conversion for JK Voice (Bangla + English, local only).

Converts only where digits are clearly wanted: amounts, percents,
scales (হাজার/লাখ/কোটি, hundred/thousand/million), dates, clock times
with সাড়ে/আড়াই/দেড়, and long digit-word sequences (phone numbers).
Counters stay spoken: একটা, দুইটা, পাঁচটা, তিন দিন, পাঁচ বছর.

Amounts use Western digits with commas (5,000 টাকা, 20%). Bangla
dates keep Bangla digits (৫ জানুয়ারি).
"""
from __future__ import annotations

import re

BN_UNITS = {
    "শূন্য": 0, "এক": 1, "দুই": 2, "তিন": 3, "চার": 4, "পাঁচ": 5,
    "ছয়": 6, "সাত": 7, "আট": 8, "নয়": 9, "দশ": 10, "এগারো": 11,
    "বারো": 12, "তেরো": 13, "চৌদ্দ": 14, "পনেরো": 15, "ষোলো": 16,
    "সতেরো": 17, "আঠারো": 18, "উনিশ": 19, "বিশ": 20, "একুশ": 21,
    "বাইশ": 22, "তেইশ": 23, "চব্বিশ": 24, "পঁচিশ": 25, "ছাব্বিশ": 26,
    "সাতাশ": 27, "আটাশ": 28, "ঊনত্রিশ": 29, "ত্রিশ": 30, "একত্রিশ": 31,
    "বত্রিশ": 32, "তেত্রিশ": 33, "চৌত্রিশ": 34, "পঁয়ত্রিশ": 35,
    "ছত্রিশ": 36, "সাঁইত্রিশ": 37, "আটত্রিশ": 38, "ঊনচল্লিশ": 39,
    "চল্লিশ": 40, "একচল্লিশ": 41, "বিয়াল্লিশ": 42, "তেতাল্লিশ": 43,
    "চুয়াল্লিশ": 44, "পঁয়তাল্লিশ": 45, "ছেচল্লিশ": 46, "সাতচল্লিশ": 47,
    "আটচল্লিশ": 48, "ঊনপঞ্চাশ": 49, "পঞ্চাশ": 50, "একান্ন": 51,
    "বাহান্ন": 52, "তিপ্পান্ন": 53, "চুয়ান্ন": 54, "পঞ্চান্ন": 55,
    "ছাপ্পান্ন": 56, "সাতান্ন": 57, "আটান্ন": 58, "ঊনষাট": 59,
    "ষাট": 60, "একষট্টি": 61, "বাষট্টি": 62, "তেষট্টি": 63,
    "চৌষট্টি": 64, "পঁয়ষট্টি": 65, "ছেষট্টি": 66, "সাতষট্টি": 67,
    "আটষট্টি": 68, "ঊনসত্তর": 69, "সত্তর": 70, "একাত্তর": 71,
    "বাহাত্তর": 72, "তিয়াত্তর": 73, "চুয়াত্তর": 74, "পঁচাত্তর": 75,
    "ছিয়াত্তর": 76, "সাতাত্তর": 77, "আটাত্তর": 78, "ঊনআশি": 79,
    "আশি": 80, "একাশি": 81, "বিরাশি": 82, "তিরাশি": 83, "চুরাশি": 84,
    "পঁচাশি": 85, "ছিয়াশি": 86, "সাতাশি": 87, "আটাশি": 88,
    "ঊননব্বই": 89, "নব্বই": 90, "একানব্বই": 91, "বিরানব্বই": 92,
    "তিরানব্বই": 93, "চুরানব্বই": 94, "পঁচানব্বই": 95, "ছিয়ানব্বই": 96,
    "সাতানব্বই": 97, "আটানব্বই": 98, "নিরানব্বই": 99,
    # Fused hundreds: পাঁচশো টাকা = 500 টাকা.
    "একশো": 100, "দুইশো": 200, "তিনশো": 300, "চারশো": 400,
    "পাঁচশো": 500, "ছয়শো": 600, "সাতশো": 700, "আটশো": 800,
    "নয়শো": 900, "একশত": 100, "পাঁচশত": 500,
}
BN_SCALES = {"শত": 100, "শো": 100, "হাজার": 1000, "লাখ": 100000,
             "লক্ষ": 100000, "কোটি": 10000000}
BN_FRACTION_PREFIX = {"সাড়ে": 0.5, "আড়াই": 2.5, "দেড়": 1.5}
BN_MONTHS = {"জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
             "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর",
             "ডিসেম্বর"}
# Units that make a bare number an amount worth digitising.
BN_AMOUNT_UNITS = {"টাকা", "টাকার", "ডলার", "ডলারের", "রুপি", "ইউরো",
                   "পাউন্ড"}
BN_PERCENT_UNITS = {"পারসেন্ট", "পার্সেন্ট", "percent", "%"}
# Counters / durations that stay spoken without a scale.
BN_KEEP_NEXT = ("টা", "টি", "জন", "বার", "বছর", "দিন", "মাস", "সপ্তাহ",
                "ঘণ্টা", "মিনিট", "খানা", "কেজি", "লিটার")

EN_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90,
}
EN_SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000,
             "billion": 1000000000}
EN_AMOUNT_UNITS = {"taka", "dollar", "dollars", "euro", "euros",
                   "pound", "pounds", "rupee", "rupees"}
EN_MONTHS = {"january", "february", "march", "april", "may", "june",
             "july", "august", "september", "october", "november",
             "december"}

_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_TO_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_PUNCT = "।,;:!?…\"'()[]{}"


def _fmt(value) -> str:
    if float(value) == int(value):
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _core(token: str) -> str:
    return token.strip(_PUNCT)


def _phone_sequences(text: str) -> str:
    """7+ single digit words in a row are a phone number."""
    bn_digit = {w: v for w, v in BN_UNITS.items() if v <= 9}
    en_digit = {w: v for w, v in EN_UNITS.items() if v <= 9}
    for table in (bn_digit, en_digit):
        words = "|".join(sorted(table, key=len, reverse=True))
        pattern = re.compile(
            r"(?<![\w\u0980-\u09FF])(?:(?:" + words + r")\s+){6,}(?:"
            + words + r")(?![\w\u0980-\u09FF])", re.IGNORECASE)
        text = pattern.sub(
            lambda m: "".join(str(table[w.lower()])
                              for w in m.group(0).split()), text)
    return text


def _clock_times(text: str) -> str:
    """সাড়ে তিনটায় -> 3:30টায়, আড়াইটা বাজে -> 2:30 বাজে."""
    hour = {w: v for w, v in BN_UNITS.items() if 1 <= v <= 12}
    words = "|".join(sorted(hour, key=len, reverse=True))
    # সাড়ে তিনটা / সাড়ে তিনটায় / সাড়ে তিনটার
    text = re.sub(r"সাড়ে\s+(" + words + r")(টায়|টার|টা)(?![\w\u0980-\u09FF])",
                  lambda m: f"{hour[m.group(1)]}:30{m.group(2)}", text)
    # আড়াইটা / দেড়টায় (no separate hour word)
    text = re.sub(r"(আড়াই|দেড়)(টায়|টার|টা)(?![\w\u0980-\u09FF])",
                  lambda m: f"{int(BN_FRACTION_PREFIX[m.group(1)])}:30"
                            f"{m.group(2)}", text)
    # 3:30টা বাজে reads better as 3:30 বাজে.
    text = re.sub(r"(\d{1,2}:30)টা(?=\s+বাজে)", r"\1", text)
    return text


def _bn_digit_amounts(text: str) -> str:
    """২০ পারসেন্ট -> 20%, ৫০০০ টাকা -> 5,000 টাকা."""
    def pct(m):
        return f"{_fmt(int(m.group(1).translate(_BN_DIGITS)))}%"

    text = re.sub(r"([০-৯]+)\s*(?:পারসেন্ট|পার্সেন্ট|percent|%)", pct,
                  text, flags=re.IGNORECASE)

    def amount(m):
        return f"{_fmt(int(m.group(1).translate(_BN_DIGITS)))} {m.group(2)}"

    text = re.sub(r"([০-৯]+)\s+(টাকা|টাকার|ডলার|ডলারের)", amount, text)
    return text


def _parse_bn_at(tokens: list, i: int):
    """Parse a Bangla number phrase at i. Returns (value, end, scaled)."""
    value = 0.0
    current = None
    scaled = False
    j = i
    prefix = None
    if _core(tokens[j]) in BN_FRACTION_PREFIX and j + 1 < len(tokens):
        prefix = _core(tokens[j])
        j += 1
    while j < len(tokens):
        word = _core(tokens[j])
        if word in BN_UNITS:
            if current is not None:
                break
            current = BN_UNITS[word]
            if current >= 100:
                scaled = True
            j += 1
        elif word in BN_SCALES:
            scale = BN_SCALES[word]
            if prefix is not None and current is None and value == 0:
                # সাড়ে তিন হাজার handled below via current; আড়াই হাজার
                # has no unit word: prefix alone is the multiplier.
                value += BN_FRACTION_PREFIX[prefix] * scale
                prefix = None
            elif prefix == "সাড়ে" and current is not None and value == 0:
                value += (current + 0.5) * scale
                prefix = None
            else:
                value += (current if current is not None else 1) * scale
            current = None
            scaled = True
            j += 1
        else:
            break
    if current is not None:
        value += current
    if j == i or (prefix is not None and not scaled):
        return None
    return value, j, scaled


def _convert_bn(text: str) -> str:
    tokens = text.split(" ")
    out = []
    i = 0
    while i < len(tokens):
        word = _core(tokens[i])
        parsed = None
        if word in BN_UNITS or word in BN_FRACTION_PREFIX:
            parsed = _parse_bn_at(tokens, i)
        if not parsed:
            out.append(tokens[i])
            i += 1
            continue
        value, end, scaled = parsed
        nxt = _core(tokens[end]) if end < len(tokens) else ""
        prev = _core(out[-1]) if out else ""
        lead = tokens[i][: len(tokens[i]) - len(tokens[i].lstrip(_PUNCT))]
        trail = tokens[end - 1][len(tokens[end - 1].rstrip(_PUNCT)):]
        if nxt in BN_PERCENT_UNITS:
            out.append(f"{lead}{_fmt(value)}%{trail}")
            i = end + 1
        elif nxt in BN_MONTHS or nxt == "তারিখ":
            # Bangla date: ৫ জানুয়ারি keeps Bangla digits.
            if value == int(value) and 1 <= value <= 31:
                out.append(f"{lead}{str(int(value)).translate(_TO_BN_DIGITS)}{trail}")
                i = end
            else:
                out.extend(tokens[i:end])
                i = end
        elif scaled or nxt in BN_AMOUNT_UNITS or prev in ("৳", "$"):
            out.append(f"{lead}{_fmt(value)}{trail}")
            i = end
        elif nxt.startswith(BN_KEEP_NEXT) or not nxt:
            out.extend(tokens[i:end])
            i = end
        else:
            # Bare number before an ordinary noun stays spoken
            # (পাঁচ বন্ধু, তিন বই); amounts/scales handled above.
            out.extend(tokens[i:end])
            i = end
    return " ".join(out)


def _parse_en_at(tokens: list, i: int):
    value = 0.0
    current = None
    scaled = False
    j = i
    if _core(tokens[j]).lower() in ("a", "an") and j + 1 < len(tokens) \
            and _core(tokens[j + 1]).lower() in EN_SCALES:
        current = 1
        j += 1
    while j < len(tokens):
        word = _core(tokens[j]).lower()
        if word in EN_UNITS:
            if current is not None and current < 100 \
                    and EN_UNITS[word] >= 20:
                break
            current = (current or 0) + EN_UNITS[word]
            j += 1
        elif word == "and" and current is not None and j + 1 < len(tokens) \
                and _core(tokens[j + 1]).lower() in EN_UNITS:
            j += 1
        elif word in EN_SCALES:
            scale = EN_SCALES[word]
            if scale == 100:
                current = (current if current is not None else 1) * 100
            else:
                value += (current if current is not None else 1) * scale
                current = None
            scaled = True
            j += 1
        else:
            break
    if current is not None:
        value += current
    if j == i or value == 0 and _core(tokens[i]).lower() != "zero":
        return None
    return value, j, scaled


def _convert_en(text: str) -> str:
    tokens = text.split(" ")
    out = []
    i = 0
    while i < len(tokens):
        word = _core(tokens[i]).lower()
        parsed = None
        if word in EN_UNITS or word in ("a", "an"):
            parsed = _parse_en_at(tokens, i)
        if not parsed:
            out.append(tokens[i])
            i += 1
            continue
        value, end, scaled = parsed
        nxt = _core(tokens[end]).lower() if end < len(tokens) else ""
        prev = _core(out[-1]) if out else ""
        lead = tokens[i][: len(tokens[i]) - len(tokens[i].lstrip(_PUNCT))]
        trail = tokens[end - 1][len(tokens[end - 1].rstrip(_PUNCT)):]
        if nxt in ("percent", "%"):
            out.append(f"{lead}{_fmt(value)}%{trail}")
            i = end + 1
        elif nxt in EN_MONTHS and 1 <= value <= 31:
            out.append(f"{lead}{int(value)}{trail}")
            i = end
        elif scaled or nxt in EN_AMOUNT_UNITS or prev in ("$", "৳"):
            # "a hundred" without amount context stays spoken.
            if word in ("a", "an") and nxt not in EN_AMOUNT_UNITS \
                    and prev not in ("$", "৳"):
                out.extend(tokens[i:end])
            else:
                out.append(f"{lead}{_fmt(value)}{trail}")
            i = end
        else:
            out.extend(tokens[i:end])
            i = end
    return " ".join(out)


def convert_numbers(text: str, language: str = "bn") -> str:
    """Digitise spoken amounts/percents/dates/times; keep counters."""
    if not text:
        return text
    text = _phone_sequences(text)
    text = _clock_times(text)
    text = _bn_digit_amounts(text)
    text = _convert_bn(text)
    text = _convert_en(text)
    # Digit percent spacing: 20 % -> 20%
    text = re.sub(r"(\d)\s+%", r"\1%", text)
    return text
