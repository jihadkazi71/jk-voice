"""Local text cleanup after transcription. No cloud, no AI calls."""
from __future__ import annotations

import re

# Pure hesitation sounds: never content, removed anywhere (but a lone
# "হুম" / "um" as the whole answer is kept).
HESITATIONS_EN = ["um", "uh", "uhm", "erm", "hmm"]
HESITATIONS_BN = ["ইয়ে", "উম", "হুম"]
# Content words that are only fillers when comma-bounded or trailing
# after a comma: "well, you know, it works". Never deleted as content:
# "i like this", "do you know", "i mean what i say",
# "শব্দের মানে কী", "আসলে আমি যাব না" all keep their words.
COMMA_FILLERS_EN = ["you know", "i mean", "like"]
COMMA_FILLERS_BN = ["মানে", "আসলে"]

# Common mis-hearings of the user's brand names, fixed after transcription.
BUILTIN_CORRECTIONS = {
    "rain fall media": "Rainfall Media",
    "rainfall media": "Rainfall Media",
    "scale venture": "Scalventure",
    "scal venture": "Scalventure",
    "emi pulse": "EmiPulse",
    "emipulse": "EmiPulse",
    "zamzam": "Zam Zam",
    "zam zam": "Zam Zam",
    "cap venture": "CapVenture",
    "capventure": "CapVenture",
    "islamic life bangla": "Islamic Life Bangla",
    "jk voice": "JK Voice",
    "tinyasr": "TinyASR",
    "wispr flow": "Wispr Flow",
    "google ads": "Google Ads",
    "meta ads": "Meta Ads",
}

# Proper nouns capitalised mid-sentence in both modes. Bangla-script
# place names (ঢাকা, বাংলাদেশ, দুবাই) stay Bangla in Bangla sentences;
# their English-script forms are capitalised here.
PROPER_NOUNS = {
    "facebook": "Facebook", "youtube": "YouTube",
    "whatsapp": "WhatsApp", "instagram": "Instagram",
    "tiktok": "TikTok", "google": "Google", "meta": "Meta",
    "microsoft": "Microsoft",
    "pinterest": "Pinterest", "adsense": "AdSense",
    "dhaka": "Dhaka", "bangladesh": "Bangladesh", "dubai": "Dubai",
    "rajshahi": "Rajshahi", "chattogram": "Chattogram",
    "monday": "Monday", "tuesday": "Tuesday", "wednesday": "Wednesday",
    "thursday": "Thursday", "friday": "Friday", "saturday": "Saturday",
    "sunday": "Sunday",
    "january": "January", "february": "February",
    "april": "April", "june": "June", "july": "July",
    "august": "August", "september": "September", "october": "October",
    "november": "November", "december": "December",
    "scalventure": "Scalventure", "capventure": "CapVenture",
    "emipulse": "EmiPulse", "tinyasr": "TinyASR",
}

# Missing-apostrophe contractions. "its" only before words that make
# it "it is" (its name / its price stay possessive). "lets" only
# before an action verb (he lets me go stays).
_CONTRACTIONS = {
    "cant": "can't", "thats": "that's", "dont": "don't",
    "doesnt": "doesn't", "didnt": "didn't", "isnt": "isn't",
    "arent": "aren't", "wasnt": "wasn't", "werent": "weren't",
    "couldnt": "couldn't", "shouldnt": "shouldn't",
    "wouldnt": "wouldn't", "havent": "haven't", "hasnt": "hasn't",
    "wont": "won't", "whats": "what's", "hows": "how's",
    "heres": "here's", "theres": "there's",
}
_LETS_VERBS = ("go", "do", "see", "start", "check", "try", "make",
               "take", "talk", "meet", "begin", "finish", "send",
               "look", "think", "build", "fix", "open", "close",
               "call", "write", "read", "plan", "decide", "move")
_ITS_IS_NEXT = ("a", "an", "the", "okay", "ok", "fine", "good", "bad",
                "not", "really", "very", "so", "too", "now", "time",
                "ready", "done", "true", "clear", "important")

_BN_END = ("।", "?", "!", "…")
_EN_END = (".", "?", "!", "…")
_WORD = r"[\w\u0980-\u09FF]"


def _outside_quotes(text: str, fn) -> str:
    """Apply fn only outside double-quoted spans (speaker's words)."""
    parts = re.split(r'("[^"]*")', text)
    return "".join(part if part.startswith('"') else fn(part)
                   for part in parts)


def _remove_fillers(text: str, language: str) -> str:
    def clean(part: str) -> str:
        if not part.strip():
            return part
        words = part.split()
        # A lone filler is the whole answer: keep it.
        if len(words) <= 1:
            return part
        hesitations = HESITATIONS_BN if language == "bn" \
            else HESITATIONS_EN
        # Bangla hesitations can appear in English mode and vice versa.
        for filler in sorted(hesitations + HESITATIONS_EN
                             + HESITATIONS_BN, key=len, reverse=True):
            pattern = (r"(?<!" + _WORD + r")" + re.escape(filler)
                       + r"(?!" + _WORD + r")[,،]?\s*")
            part = re.sub(pattern, "", part, flags=re.IGNORECASE)
        comma_fillers = COMMA_FILLERS_BN + COMMA_FILLERS_EN
        for filler in sorted(comma_fillers, key=len, reverse=True):
            esc = re.escape(filler)
            # ", you know, " / ", মানে, " between commas.
            part = re.sub(r",\s*" + esc + r"\s*,\s*", ", ", part,
                          flags=re.IGNORECASE)
            # Sentence-initial with comma: "you know, it works".
            part = re.sub(r"(^|[।.!?]\s+)" + esc + r"\s*,\s*",
                          r"\1", part, flags=re.IGNORECASE)
            # Trailing after a comma: "it works, you know".
            part = re.sub(r",\s*" + esc + r"(?=[।.!?…]?\s*$)", "",
                          part, flags=re.IGNORECASE)
        if language == "bn":
            # Sentence-initial আচ্ছা / মানে in a real sentence is a
            # discourse opener; short answers keep them.
            if len(part.split()) >= 4:
                part = re.sub(r"^(?:আচ্ছা\s+মানে|আচ্ছা|মানে(?!\s+(?:কী|কি)(?![\w\u0980-\u09FF])))\s+", "",
                              part)
                part = re.sub(r"([।.!?]\s+)(?:আচ্ছা|মানে)\s+",
                              r"\1", part)
            elif len(part.split()) >= 3:
                part = re.sub(r"^মানে(?!\s+(?:কী|কি)(?![\w\u0980-\u09FF]))\s+", "", part)
        return part

    return _outside_quotes(text, clean)


def _apply_dictionary(text: str, dictionary: list) -> str:
    corrections = dict(BUILTIN_CORRECTIONS)
    corrections.update(PROPER_NOUNS)
    for word in dictionary or []:
        if "=" not in str(word):
            corrections[str(word).lower()] = str(word)
    for wrong, right in sorted(corrections.items(),
                               key=lambda kv: len(kv[0]), reverse=True):
        pattern = (r"(?<!" + _WORD + r")" + re.escape(wrong)
                   + r"(?!" + _WORD + r")")
        text = re.sub(pattern, right, text, flags=re.IGNORECASE)
    return text


def _fix_contractions(text: str) -> str:
    for wrong, right in _CONTRACTIONS.items():
        text = re.sub(r"\b" + wrong + r"\b", right, text,
                      flags=re.IGNORECASE)
    text = re.sub(r"\blets(?=\s+(?:" + "|".join(_LETS_VERBS) + r")\b)",
                  "let's", text, flags=re.IGNORECASE)
    text = re.sub(r"\bits(?=\s+(?:" + "|".join(_ITS_IS_NEXT) + r")\b)",
                  "it's", text, flags=re.IGNORECASE)
    return text


def _fix_spacing(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.;:!?।%])", r"\1", text)
    text = re.sub(r"([,;:।])(?=[^\s\d])", r"\1 ", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    return text.strip()


def _capitalise_english(text: str) -> str:
    text = re.sub(r"(?<![\w'.])i(?![\w'.])", "I", text)
    text = re.sub(r"\bi'm\b", "I'm", text, flags=re.IGNORECASE)
    text = re.sub(r"\bi've\b", "I've", text, flags=re.IGNORECASE)
    text = re.sub(r"\bi'll\b", "I'll", text, flags=re.IGNORECASE)
    # Protect e.g. / i.e. / Mr. so the next word is not capitalised.
    protected = re.sub(r"\b(e\.g|i\.e|mr|mrs|ms|dr|vs)\.",
                       lambda m: m.group(1) + "\x01", text,
                       flags=re.IGNORECASE)
    protected = re.sub(
        r"(^|[.!?]\s+)([a-z])",
        lambda m: m.group(1) + m.group(2).upper(),
        protected,
    )
    return protected.replace("\x01", ".")


def clean_text(
    text: str,
    language: str = "bn",
    punctuation: bool = True,
    remove_fillers: bool = True,
    dictionary: list | None = None,
    words: list | None = None,
) -> str:
    """Clean one transcription. Returns '' for empty input.

    Order: guarded fillers (remove_fillers toggle, default on),
    brand/proper-noun dictionary, contractions, spoken numbers,
    context corrections (দাঁড়াইয়া -> দাঁড়ি in punctuation context),
    then the smart punctuation skill (question gets ?, statement
    gets ।/.). words optionally carries ASR word timestamps for
    sentence segmentation by pause gaps.
    """
    if not text:
        return ""
    text = text.strip()
    if remove_fillers:
        text = _remove_fillers(text, language)
    text = _apply_dictionary(text, dictionary or [])
    text = _fix_contractions(text)
    from .numbers import convert_numbers

    text = convert_numbers(text, language)
    text = _fix_spacing(text)
    if not text:
        return ""
    from .corrections import apply_corrections

    text = apply_corrections(text, language)
    if language == "en":
        text = _capitalise_english(text)
    if punctuation:
        from .punctuation import smart_punctuate

        text = smart_punctuate(text, language, words=words)
        if language == "en":
            text = _capitalise_english(text)
    return text.strip()
