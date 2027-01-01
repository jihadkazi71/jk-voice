"""Smart punctuation skill for JK Voice (Bangla + English + mixed).

Rules are documented in docs/punctuation-skill.md. Pure logic, no Qt,
no network: question / statement / exclamation detection, clause commas,
sentence segmentation from word timestamp gaps, quotes for reported
speech. The old behaviour forced a danda on every Bangla sentence,
including questions; this engine picks the proper mark per sentence.
"""
from __future__ import annotations

import re

# --------------------------------------------------------------------------
# Word lists
# --------------------------------------------------------------------------

# Bangla interrogatives (exact tokens; কোনো/কেননা/কখনো are NOT questions).
BN_QUESTION_WORDS = {
    "কি", "কী", "কেন", "কখন", "কোথায়", "কোথায়", "কে", "কারা", "কাকে",
    "কার", "কোন", "কোনটা", "কোনটি", "কত", "কতটা", "কতজন", "কেমন",
    "কীভাবে", "কিভাবে", "কীসের", "কিসের", "কীসে", "নাকি", "কয়টা", "কয়জন", "কয়টি", "কবে",
}
BN_QUESTION_ENDINGS = (
    "নাকি", "তাই না", "ঠিক না", "কি না", "কী না", "হ্যাঁ কি না",
    "হ্যা কি না", "না কি", "তো?",
)
# Embedded-question guards: "আমি জানি না কি হবে" is a statement.
BN_EMBEDDED_GUARDS = ("জানি না", "জানা নাই", "জানা নেই", "বুঝি না", "বুঝছি না",
                      "বুঝতে পারছি না", "ঠিক জানি না", "জানি কেন",
                      "কেমন করে যেন", "কেমন যেন", "কেন যেন",
                      "কীভাবে যেন", "কিভাবে যেন")
BN_EXCLAIM_START = {"বাহ", "ওয়াও", "ওয়াও", "অসাধারণ", "সাবধান",
                    "খবরদার", "ইশ", "আহা", "দারুণ", "চমৎকার"}
BN_COMMA_BEFORE = {"কিন্তু", "তবে", "অথবা", "কারণ", "যাতে", "নাহলে",
                   "নইলে", "অথচ"}
EN_WH = {"what", "why", "when", "where", "who", "whom", "whose",
         "which", "how"}
EN_AUX = {"is", "are", "was", "were", "do", "does", "did", "can",
          "could", "will", "would", "should", "have", "has", "had",
          "am", "shall", "may", "might", "can't", "couldn't",
          "won't", "wouldn't", "shouldn't", "don't", "doesn't",
          "didn't", "isn't", "aren't", "wasn't", "weren't",
          "haven't", "hasn't", "hadn't"}
EN_PRONOUNS = {"i", "you", "he", "she", "it", "we", "they", "there",
               "this", "that"}
# stop/watch/hurry are plain imperatives, not exclamations.
EN_EXCLAIM_START = {"wow", "amazing", "incredible", "careful"}
BN_EXCLAIM_ADJECTIVE = {"অসাধারণ", "দারুণ", "চমৎকার"}
EN_EXCLAIM_ADJECTIVE = {"amazing", "incredible"}
EN_COMMA_BEFORE = {"but", "because", "although", "though", "whereas"}
# "send the file okay" is an instruction, not a tag question.
EN_TAG_ENDINGS = ("right", "isn't it", "isnt it", "don't you",
                  "dont you", "aren't you", "won't you")
EN_IMPERATIVE_START = {"send", "do", "check", "make", "take", "go",
                       "come", "call", "tell", "give", "put", "set",
                       "update", "upload", "download", "please",
                       "stop", "watch", "open", "close", "start",
                       "finish", "write", "read", "fix", "add"}

_TERMINALS = "।.!?…"
_STRIP = "।.!?…,:;"


def _clean_token(token: str) -> str:
    return token.strip(_STRIP + "\"'“”‘’()").lower()


def _tokens(text: str) -> list:
    return [t for t in text.split() if t]


def _has_bangla(text: str) -> bool:
    return bool(re.search(r"[\u0980-\u09FF]", text))


# --------------------------------------------------------------------------
# Sentence type detection
# --------------------------------------------------------------------------

def _is_bn_question(text: str, toks: list) -> bool:
    lowered = text.lower()
    clean = [_clean_token(t) for t in toks]
    # Embedded clauses stay statements even when they end in কিনা:
    # "জানি না সে আসবে কিনা", "আমি জানি কেন সে আসে নাই",
    # "কেমন করে যেন সব ঠিক হয়ে গেল", "কে জানে কী হবে".
    if any(guard in lowered for guard in BN_EMBEDDED_GUARDS):
        return False
    if clean[:2] == ["কে", "জানে"] and len(clean) > 2:
        return False
    if "কে জানে" in lowered and not lowered.rstrip(_STRIP).endswith("জানে"):
        return False
    if any(lowered.rstrip(_STRIP).endswith(end) for end in BN_QUESTION_ENDINGS):
        return True
    clean_end = clean
    if clean_end and clean_end[-1] in ("কিনা", "তো"):
        return True  # "upload হয়েছে কিনা?" / "মনে আছে তো?"
    if "কিনা" in clean_end and clean_end[-1] in ("জানো", "জানতে"):
        return True
    # "কি সুন্দর ..." is an exclamation, not a question.
    if clean[:1] == ["কি"] and len(clean) > 1 and clean[1] in (
            "সুন্দর", "ভালো", "চমৎকার", "মজা", "দারুণ"):
        return False
    # "কেমন যেন ..." is a statement.
    if clean[:2] == ["কেমন", "যেন"]:
        return False
    has_q = any(t in BN_QUESTION_WORDS for t in clean)
    if not has_q:
        return False
    # Embedded question stays a statement: "কেন হচ্ছে বুঝছি না",
    # "কবে হবে জানতে চাই", "জানি না কি হবে".
    if lowered.rstrip(_STRIP).endswith(("জানতে চাই", "জানতে চাচ্ছি")):
        return False
    return True


def _is_en_question(toks: list) -> bool:
    clean = [_clean_token(t) for t in toks]
    if not clean:
        return False
    joined = " ".join(clean)
    if any(joined.endswith(tag) for tag in EN_TAG_ENDINGS) \
            and len(clean) >= 3 \
            and clean[0] not in EN_IMPERATIVE_START:
        return True
    if clean[0] in ("what's", "how's", "where's", "who's", "when's",
                    "why's", "whats", "hows"):
        return True
    first = clean[0]
    second = clean[1] if len(clean) > 1 else ""
    if first in EN_WH:
        if second in EN_AUX or second in ("many", "much", "long",
                                           "far", "often", "old"):
            return True
        # "what time is it", "which campaign performed best" style:
        # an auxiliary shortly after the wh-word signals a question,
        # but "what I said was true" (pronoun + verb) is a statement.
        if second in EN_PRONOUNS:
            return False
        past = ("told", "came", "went", "said", "happened", "did",
                "made", "took", "gave", "saw", "got", "performed")
        if second in past or (second.endswith("ed") and len(second) > 3):
            # "what happened" question; "what happened was bad"
            # embedded statement.
            return not any(t in EN_AUX for t in clean[2:])
        if any(t in EN_AUX for t in clean[1:5]):
            return True
        # "who told you that", "what happened", "which campaign
        # performed best": wh + past-tense verb is a question,
        # unless an auxiliary later makes it embedded
        # ("what happened was bad").
        verb_at = [i for i, t in enumerate(clean[1:5], 1)
                   if t in past or (t.endswith("ed") and len(t) > 3)]
        if verb_at and not any(t in EN_AUX
                               for t in clean[verb_at[0] + 1:]):
            return True
        # Bare wh start with a verb later, e.g. "why meeting cancel holo"
        # is handled by Bangla rules; English wh + noun phrase alone
        # ("what a day") is an exclamation, not a question.
        return first in ("why", "when", "where", "how") and len(clean) >= 3 \
            and second not in ("a", "an", "the")
    if first in EN_AUX:
        if first in ("do", "does", "did"):
            # "do you know" question vs "do the work" / "do it
            # right" imperative.
            if second in ("it", "this", "that"):
                return False
            return second in EN_PRONOUNS
        return len(clean) >= 3  # "is the website live now"
    return False


def _is_exclamation(text: str, toks: list) -> bool:
    clean = [_clean_token(t) for t in toks]
    if not clean:
        return False
    if clean[0] in BN_EXCLAIM_ADJECTIVE or \
            clean[0] in EN_EXCLAIM_ADJECTIVE:
        # Adjective-initial long sentence is a statement:
        # "amazing results came from the campaign this month".
        return len(clean) <= 5
    if clean[0] in BN_EXCLAIM_START or clean[0] in EN_EXCLAIM_START:
        return True
    if clean[:1] == ["কি"] and len(clean) > 1 and clean[1] in (
            "সুন্দর", "ভালো", "চমৎকার", "মজা", "দারুণ"):
        return True
    if clean[:2] == ["what", "a"] or clean[:2] == ["what", "an"]:
        return True
    if any(t in ("সাবধান", "খবরদার") for t in clean):
        return True
    return False


def sentence_type(text: str, language: str = "bn") -> str:
    """Return 'question', 'exclamation' or 'statement' for one sentence."""
    toks = _tokens(text)
    if _is_exclamation(text, toks):
        return "exclamation"
    if _is_bn_question(text, toks) or _is_en_question(toks):
        return "question"
    return "statement"


# --------------------------------------------------------------------------
# Commas and small fixes
# --------------------------------------------------------------------------

def _add_commas(text: str) -> str:
    toks = _tokens(text)
    if len(toks) < 4:
        return text
    clean = [_clean_token(t) for t in toks]
    out = []
    and_seen = 0
    for i, tok in enumerate(toks):
        word = clean[i]
        prev = out[-1] if out else ""
        comma_before = False
        if i >= 2 and len(toks) - i >= 2:
            if word in BN_COMMA_BEFORE or word in EN_COMMA_BEFORE:
                comma_before = True
            if word == "যাতে" and not (
                    clean[i - 1] in ("দে", "দাও", "করো", "বলো", "হয়",
                                     "আসে", "যায়", "দিবি", "হবে")
                    or clean[i - 1].endswith(("বে", "বা", "ছি", "ছে"))):
                comma_before = False  # "proper যাতে ..." no comma
            # যখন ... তখন / যদি ... তাহলে pairs.
            if word == "তখন" and "যখন" in clean[:i]:
                comma_before = True
            if word == "তাহলে" and "যদি" in clean[:i]:
                comma_before = True
            # English "so" as a result conjunction mid-sentence.
            if word == "so" and i >= 3:
                comma_before = True
        # Lists: repeated এবং/and, comma replaces all but the last joiner.
        if word in ("এবং", "and"):
            and_seen += 1
            total = clean.count(word)
            if total >= 2 and and_seen < total and out:
                out[-1] = prev.rstrip(",") + ","
                continue
        if comma_before and out and not prev.endswith(","):
            out[-1] = prev + ","
        # "capture হচ্ছে কিনা, বোঝার কোনো উপায় ছিল না"
        if word == "কিনা" and len(toks) - i >= 4:
            tok = tok.rstrip(",") + ","
        out.append(tok)
    text = " ".join(out)
    # Introductory clause: "if it rains, we will stay" / "when X, Y".
    text = _intro_clause_comma(text)
    return text


def _intro_clause_comma(text: str) -> str:
    toks = _tokens(text)
    clean = [_clean_token(t) for t in toks]
    if len(toks) < 6 or clean[0] not in ("if", "when", "because",
                                         "যদি", "যখন"):
        return text
    if "," in text:
        return text
    # Main clause starts at a subject pronoun after at least 3 tokens.
    for i in range(3, len(toks) - 1):
        if clean[i] in EN_PRONOUNS or clean[i] in (
                "আমি", "তুমি", "সে", "আমরা", "তারা", "তাহলে", "তখন"):
            toks[i - 1] = toks[i - 1].rstrip(",") + ","
            return " ".join(toks)
    return text


def _fix_numbers(text: str) -> str:
    text = re.sub(r"(\d)\s+%", r"\1%", text)
    text = re.sub(r"(\d)\s+percent\b", r"\1%", text, flags=re.IGNORECASE)
    text = re.sub(r"(\d)\s+(টাকা|ডলার|জন|টা|টি)\b", r"\1 \2", text)
    return text


def _reported_speech(text: str, language: str) -> str | None:
    """সে বলল আমি কাল আসব -> সে বলল, "আমি কাল আসব।" (clear pattern only)."""
    m = re.match(r"^((?:সে|তিনি|ও|তারা|আপু|ভাইয়া)\s+"
                 r"(?:বলল|বললেন|বলেছে|বললো))\s+"
                 r"(?:যে\s+)?(.{3,})$", text.strip())
    if not m:
        return None
    head, speech = m.group(1).strip(), m.group(2).strip().rstrip(_STRIP)
    if speech.startswith('"'):
        return None
    if len(_tokens(speech)) < 2:
        return None
    inner_type = sentence_type(speech, language)
    mark = "?" if inner_type == "question" else \
        "!" if inner_type == "exclamation" else \
        "।" if _has_bangla(speech) else "."
    return f'{head}, "{speech}{mark}"'


def _capitalise_start(text: str) -> str:
    return re.sub(r"^([a-z])", lambda m: m.group(1).upper(), text)


def _greeting_split(text: str, language: str) -> str | None:
    """hello how are you -> Hello, how are you?"""
    m = re.match(r"^(hello|hi|hey|হ্যালো)\s+"
                 r"(how are you|how is it going|how do you do|"
                 r"কেমন আছো|কেমন আছেন|কেমন আছিস)\s*$",
                 text.strip(), flags=re.IGNORECASE)
    if not m:
        return None
    greet, rest = m.group(1), m.group(2)
    if greet.isascii():
        greet = greet.capitalize()
        rest = rest.lower()
    return f"{greet}, {rest}?"


# --------------------------------------------------------------------------
# One sentence
# --------------------------------------------------------------------------

def punctuate_sentence(text: str, language: str = "bn") -> str:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return ""
    existing = ""
    if text.endswith("...") or text.endswith("…"):
        existing = "…"
        text = text.rstrip(".…").strip()
    elif text[-1] in _TERMINALS:
        existing = text[-1]
        text = text.rstrip(_TERMINALS).strip()
    text = text.rstrip(",;:").strip()
    if not text:
        return ""
    quoted = _reported_speech(text, language)
    if quoted:
        return quoted
    greeting = _greeting_split(text, language)
    if greeting:
        return greeting
    text = _fix_numbers(_add_commas(text))
    kind = sentence_type(text, language)
    if existing == "?" and kind == "statement":
        kind = "question"  # ASR heard a question; keep its mark.
    if existing == "!" and kind == "statement":
        kind = "exclamation"
    if kind == "question":
        mark = "?"
    elif kind == "exclamation":
        mark = "!"
    elif existing == "…":
        mark = "…"
    else:
        mark = "।" if (language == "bn" or _has_bangla(text)) else "."
    if not _has_bangla(text):
        text = _capitalise_start(text)
    return text + mark


# --------------------------------------------------------------------------
# Segmentation + entry point
# --------------------------------------------------------------------------

def _segments_from_gaps(text: str, words: list) -> list | None:
    """Split by word timestamp gaps. Returns [(segment, comma_after)].

    words: list of (word, start, end) or objects with .text/.start/.end.
    Only used when token count matches the final text exactly, so
    code-switch replacements never misalign the timings.
    """
    toks = _tokens(text)
    norm = []
    for w in words or []:
        if isinstance(w, (tuple, list)) and len(w) >= 3:
            norm.append((str(w[0]), float(w[1]), float(w[2])))
        else:
            norm.append((str(getattr(w, "text", "")),
                         float(getattr(w, "start", 0.0)),
                         float(getattr(w, "end", 0.0))))
    if not norm or len(norm) != len(toks):
        return None
    segments = []
    current = [toks[0]]
    for i in range(1, len(toks)):
        gap = norm[i][1] - norm[i - 1][2]
        if gap >= 0.8 and len(current) >= 2:
            segments.append((" ".join(current), False))
            current = [toks[i]]
        elif 0.35 <= gap < 0.8 and len(current) >= 3:
            current[-1] = current[-1].rstrip(",") + ","
            current.append(toks[i])
        else:
            current.append(toks[i])
    segments.append((" ".join(current), False))
    return segments


def _split_existing(text: str) -> list:
    # Protect e.g. / i.e. / Mr. / Dr. from sentence splitting.
    protected = re.sub(r"\b(e\.g|i\.e|mr|mrs|ms|dr|vs)\.",
                       lambda m: m.group(1) + "\x01", text.strip(),
                       flags=re.IGNORECASE)
    parts = re.split(r"(?<=[।.!?])\s+", protected)
    return [p.replace("\x01", ".") for p in parts if p.strip()]


_SPLIT_MARKERS = {"তারপর", "এরপর", "এরপরে", "শেষে", "আরেকটা",
                  "কিন্তু", "এখন", "যেমন"}


def _split_long(text: str) -> list:
    """Split a long run-on dictation at sequence/topic markers.

    Only fires on long segments (16+ tokens) with at least 6 tokens on
    each side, so normal sentences are never chopped. Recursive, so a
    60-word dictation becomes several proper sentences.
    """
    toks = _tokens(text)
    if len(toks) < 16:
        return [text]
    clean = [_clean_token(t) for t in toks]
    for i in range(6, len(toks) - 5):
        marker = clean[i] in _SPLIT_MARKERS or \
            clean[i:i + 2] == ["and", "then"]
        # কিন্তু usually joins clauses with a comma; split only when
        # the segment is very long.
        if clean[i] == "কিন্তু" and len(toks) < 26:
            marker = False
        if clean[i] == "যেমন" and (i < 10 or clean[i - 1] not in (
                "হয়", "হলো", "বললাম", "দেখো", "হচ্ছে")):
            marker = False
        if marker:
            left = " ".join(toks[:i])
            right = " ".join(toks[i:])
            return _split_long(left) + _split_long(right)
    return [text]


def smart_punctuate(text: str, language: str = "bn",
                    words: list | None = None) -> str:
    """Full punctuation pass. words optionally carry ASR timestamps."""
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return ""
    gap_segments = _segments_from_gaps(text, words) if words else None
    if gap_segments:
        parts = [punctuate_sentence(seg, language)
                 for seg, _ in gap_segments]
        return " ".join(p for p in parts if p)
    parts = []
    for chunk in _split_existing(text):
        for seg in _split_long(chunk):
            parts.append(punctuate_sentence(seg, language))
    return " ".join(p for p in parts if p)
