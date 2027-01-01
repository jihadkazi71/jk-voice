"""Local text cleanup after transcription. No cloud, no AI calls."""
from __future__ import annotations

import re

# Spoken fillers that rarely belong in written text.
FILLERS_EN = ["um", "uh", "uhm", "erm", "hmm", "like", "you know", "i mean"]
FILLERS_BN = ["মানে", "আসলে", "ইয়ে", "উম", "হুম", "আচ্ছা মানে"]

# Common mis-hearings of the user's brand names, fixed after transcription.
BUILTIN_CORRECTIONS = {
    "rain fall media": "Rainfall Media",
    "rainfall media": "Rainfall Media",
    "scale venture": "Scalventure",
    "scal venture": "Scalventure",
    "emi pulse": "EmiPulse",
    "emipulse": "EmiPulse",
    "zamzam": "Zam Zam",
    "cap venture": "CapVenture",
    "capventure": "CapVenture",
}

_BN_END = ("।", "?", "!", "…")
_EN_END = (".", "?", "!", "…")


def _remove_fillers(text: str, language: str) -> str:
    fillers = FILLERS_BN if language == "bn" else FILLERS_EN
    for filler in sorted(fillers, key=len, reverse=True):
        pattern = r"(?<![\w\u0980-\u09FF])" + re.escape(filler) + r"(?![\w\u0980-\u09FF])[,،]?\s*"
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    return text


def _apply_dictionary(text: str, dictionary: list) -> str:
    corrections = dict(BUILTIN_CORRECTIONS)
    for word in dictionary or []:
        corrections[word.lower()] = word
    for wrong, right in sorted(corrections.items(), key=lambda kv: len(kv[0]), reverse=True):
        pattern = r"(?<![\w\u0980-\u09FF])" + re.escape(wrong) + r"(?![\w\u0980-\u09FF])"
        text = re.sub(pattern, right, text, flags=re.IGNORECASE)
    return text


def _fix_spacing(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.;:!?।%])", r"\1", text)
    text = re.sub(r"([,;:।])(?=[^\s\d])", r"\1 ", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    return text.strip()


def _capitalise_english(text: str) -> str:
    text = re.sub(r"(?<![\w'])i(?![\w'])", "I", text)
    text = re.sub(r"\bi'm\b", "I'm", text, flags=re.IGNORECASE)
    text = re.sub(r"\bi've\b", "I've", text, flags=re.IGNORECASE)
    text = re.sub(r"\bi'll\b", "I'll", text, flags=re.IGNORECASE)
    # First letter of the text and after sentence enders.
    text = re.sub(
        r"(^|[.!?]\s+)([a-z])",
        lambda m: m.group(1) + m.group(2).upper(),
        text,
    )
    return text


def clean_text(
    text: str,
    language: str = "bn",
    punctuation: bool = True,
    remove_fillers: bool = True,
    dictionary: list | None = None,
    words: list | None = None,
) -> str:
    """Clean one transcription. Returns '' for empty input.

    Order: fillers, dictionary, context corrections (দাঁড়াইয়া ->
    দাঁড়ি in punctuation context), then the smart punctuation skill
    (question gets ?, statement gets ।/.). words optionally carries
    ASR word timestamps for sentence segmentation by pause gaps.
    """
    if not text:
        return ""
    text = text.strip()
    if remove_fillers:
        text = _remove_fillers(text, language)
    text = _apply_dictionary(text, dictionary or [])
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
