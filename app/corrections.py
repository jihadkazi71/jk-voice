"""Context corrections: fix likely mis-hearings using sentence context.

Example from the user: he said "দাঁড়ি use করা হয় নাই" and the model
wrote "দাঁড়াইয়া". In punctuation context that must become দাঁড়ি,
but "দাঁড়াইয়া আছি" (standing) must stay untouched. Pure logic, tested
against the example corpus in app/examples.py.
"""
from __future__ import annotations

import re

# Domain terms passed to TinyASR as recognition context on every pass,
# so his everyday work vocabulary is biased before decoding, not only
# fixed after. User dictionary words are added on top in main.py.
DOMAIN_CONTEXT_TERMS = [
    "JK Voice", "Wispr Flow", "TinyASR", "FxSound", "indicator",
    "capture", "punctuation", "instruction", "training", "example",
    "spike", "waveform", "hotkey", "settings", "download", "install",
    "setup", "version", "update", "exe", "app", "software",
    "Rainfall Media", "Scalventure", "EmiPulse", "CapVenture",
    "Zam Zam", "Islamic Life Bangla", "Facebook", "YouTube",
    "campaign", "client", "meeting", "project", "report", "budget",
    "thumbnail", "upload", "website", "marketing", "monetization",
]

_PUNCT_CONTEXT = ("use", "ব্যবহার", "চিহ্ন", "বিরাম", "কমা", "প্রশ্নবোধক",
                  "বিস্ময়বোধক", "punctuation", "দাঁড়ি", "দাড়ি", "যতি")
_STANDING_CONTEXT = ("থাকা", "থাকো", "আছি", "আছে", "আছেন", "থাকবে",
                     "থাকল", "রইল", "দাঁড়িয়ে")

# Dialect / spoken forms -> standard written Bangla. Whole-word only,
# never inside quotes (quoted speech keeps the speaker's words).
_STANDARDISE = {
    "যাবো": "যাব", "করবো": "করব", "বলবো": "বলব", "দিবো": "দেব",
    "নিবো": "নেব", "খাবো": "খাব", "আসবো": "আসব", "থাকবো": "থাকব",
    "বলতেছি": "বলছি", "করতেছি": "করছি", "যাইতেছি": "যাচ্ছি",
    "আসতেছি": "আসছি", "দিতেছি": "দিচ্ছি", "নিতেছি": "নিচ্ছি",
    "হইতেছে": "হচ্ছে", "যাইতেছে": "যাচ্ছে", "আসতেছে": "আসছে",
    "করতেছে": "করছে", "বলতেছে": "বলছে", "হইছে": "হয়েছে",
    "দিতেছে": "দিচ্ছে", "করতেছিলাম": "করছিলাম",
    "বলতেছিলাম": "বলছিলাম", "হইতে": "হতে", "দিছে": "দিয়েছে",
    "অনেকগুলা": "অনেকগুলো", "এইগুলা": "এইগুলো", "ওইগুলা": "ওইগুলো",
    "পাবো": "পাব", "শুনতেছো": "শুনছো", "চাইতেছে": "চাচ্ছে",
    "চাইতেছি": "চাচ্ছি", "বুঝতেছি": "বুঝছি", "বুঝতেছো": "বুঝছো",
    "গেছে গা": "গেছে", "কইরা": "করে", "ধইরা": "ধরে",
    "বইলা": "বলে", "দেইখা": "দেখে", "শুইনা": "শুনে",
}


def _word_re(word: str) -> re.Pattern:
    return re.compile(r"(?<![\w\u0980-\u09FF])" + re.escape(word) +
                      r"(?![\w\u0980-\u09FF])")


def _has_context(text: str, markers) -> bool:
    return any(m in text for m in markers)


def _fix_punctuation_words(text: str) -> str:
    """দাঁড়াইয়া/দাড়ি -> দাঁড়ি only in punctuation context."""
    punct_ctx = _has_context(text, _PUNCT_CONTEXT)
    standing_ctx = bool(re.search(
        r"দাঁড়া\S*\s+(?:আছে|আছি|আছেন|থাকা|থাকো|থাকবে)", text))
    if punct_ctx and not standing_ctx:
        # দাঁড়াইয়া লিখে দিয়েছে = wrote it as দাঁড়াইয়া, keep as is.
        text = re.sub(r"দাঁড়াইয়া(?=\s+(?:লিখে|লেখা))", "\x00KEEP\x00", text)
        for wrong in ("দাঁড়াইয়া", "দারাইয়া", "দাঁড়াইয়া", "দাড়ি",
                      "দারি", "দাঁড়ী"):
            text = _word_re(wrong).sub("দাঁড়ি", text)
        text = text.replace("\x00KEEP\x00", "দাঁড়াইয়া")
        for wrong in ("কম্বা", "কম্মা", "কমাা"):
            text = _word_re(wrong).sub("কমা", text)
    # Unambiguous punctuation terms, always safe to normalise.
    text = text.replace("প্রশ্ন বোধক", "প্রশ্নবোধক")
    text = _word_re("প্রশ্নবোদক").sub("প্রশ্নবোধক", text)
    text = text.replace("বিস্ময় বোধক", "বিস্ময়বোধক")
    text = _word_re("বিস্ময়বোদক").sub("বিস্ময়বোধক", text)
    text = text.replace("বিরাম চিহ্ন", "বিরামচিহ্ন")
    text = text.replace("যতি চিহ্ন", "যতিচিহ্ন")
    return text


def _fix_ki(text: str) -> str:
    """কি (question particle) vs কী (what).

    কী হয়েছে / কী বললা / কী করবা -> কী. তুমি কি যাবা stays কি.
    """
    # Sentence-initial or after a subject, কী before a verb of
    # happening/saying/doing means "what".
    text = re.sub(r"(?<![\w\u0980-\u09FF])কি(?=\s+(?:হয়েছে|হলো|হবে|বললা|"
                  r"বললে|করবা|করবে|করছো|চাও|খাবা|নিবা|দিবা|হইছে))",
                  "কী", text)
    text = re.sub(r"^কি(?=\s)", "কী", text) if re.match(
        r"^কি\s+(?:হয়েছে|হলো|বললা|করবা|চাও)", text) else text
    return text


def _standardise(text: str) -> str:
    # Protect quoted spans: speaker's exact words stay.
    parts = re.split(r'("[^"]*")', text)
    for i, part in enumerate(parts):
        if part.startswith('"'):
            continue
        for wrong, right in sorted(_STANDARDISE.items(),
                                   key=lambda kv: len(kv[0]), reverse=True):
            part = _word_re(wrong).sub(right, part)
        parts[i] = part
    return "".join(parts)


def _fix_transcript_errors(text: str) -> str:
    """Error classes from the user's own JK Voice dictations (1 Jan 2027)."""
    # বোঝার কোনো বয়স ছিল না -> কোনো উপায় ছিল না (age context stays).
    if "বয়স কত" not in text and "বয়স কত" not in text:
        text = re.sub(r"কোনো বয়স (ছিল|নাই|নেই)", r"কোনো উপায় \1", text)
        text = re.sub(r"বোঝার কোনো বয়স", "বোঝার কোনো উপায়", text)
    # Sentence-start ব্যবহার হলো is almost always ব্যাপার হলো.
    text = re.sub(r"^ব্যবহার হলো(?=[\s।.!?]|$)", "ব্যাপার হলো", text)
    # এক্সট্রাকশন -> instruction when adding examples/instructions.
    if re.search(r"\b(ad|add)\b|করে দি|যোগ", text):
        text = text.replace("এক্সট্রাকশনে", "instruction-এ")
        text = _word_re("এক্সট্রাকশন").sub("instruction", text)
    # ad -> add near instruction / করে দিবি,দে (ad as noun stays).
    text = re.sub(r"(instruction-এ|instruction এ)\s+ad\b", r"\1 add", text)
    text = re.sub(r"\bad(?=\s+করে\s+(?:দিবি|দে|দাও))", "add", text)
    # centre/center -> sentence in punctuation / যাই বলি context.
    if _has_context(text, ("যাই বলি", "বিরাম", "punctuation", "দাঁড়ি")):
        text = re.sub(r"\b(?:centre|center)(?:\s+(?:centre|center))?\b",
                      "sentence", text, flags=re.IGNORECASE)
    # দাঁড়িয়ে দিতেছে -> দাঁড়ি দিয়ে দিচ্ছে (punctuation context).
    text = text.replace("দাঁড়িয়ে দিতেছে", "দাঁড়ি দিয়ে দিচ্ছে")
    text = text.replace("দাঁড়িয়ে দিচ্ছে", "দাঁড়ি দিয়ে দিচ্ছে")
    if _has_context(text, _PUNCT_CONTEXT + ("question",)):
        text = text.replace("দাঁড়িয়ে দিয়ে", "দাঁড়ি দিয়ে")
    # Spurious repeated verb before capture: download capture -> capture.
    text = re.sub(r"\bdownload\s+(?=capture\b)", "", text)
    # voice গুলো -> voice-টা (singular capture subject in his speech).
    text = re.sub(r"\bvoice\s+গুলো(?![\w\u0980-\u09FF])", "voice-টা", text)
    # English word + Bangla suffix as separate token: voice টা -> voice-টা.
    text = re.sub(r"\b([A-Za-z][A-Za-z0-9]*)\s+(টা|টি|গুলো|গুলা|এর|এ|তে)(?![\w\u0980-\u09FF])",
                  r"\1-\2", text)
    # দাঁড়াইয়া ই করে দিছে -> দাঁড়াইয়া লিখে দিয়েছে.
    text = text.replace("দাঁড়াইয়া ই করে", "দাঁড়াইয়া লিখে")
    # add করে দেয় -> add করে দে (imperative addressed to Muse).
    text = re.sub(r"\badd করে দেয়(?=[\s।.!?]|$)", "add করে দে", text)
    # Dedupe immediately repeated English word: sentence sentence.
    text = re.sub(r"\b([A-Za-z]{3,})\s+\1\b", r"\1", text,
                  flags=re.IGNORECASE)
    # Discourse filler ঠিক আছে inside long dictation (keep short answer).
    if len(text.split()) > 12:
        text = re.sub(r"\s*ঠিক আছে(?=[\s।.!?]|$)", "", text)
        text = re.sub(r"\s+", " ", text).strip()
    return text


def apply_corrections(text: str, language: str = "bn") -> str:
    """Context correction pass. Runs before punctuation, after
    code-switching, so English words are already in English script."""
    if not text:
        return text
    if language == "bn" or re.search(r"[\u0980-\u09FF]", text):
        text = _fix_transcript_errors(text)
        text = text.replace("-গুলা", "-গুলো")
        text = _fix_punctuation_words(text)
        text = _fix_ki(text)
        text = _standardise(text)
    return text
