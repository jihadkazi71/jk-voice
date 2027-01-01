"""Bangla + English code-switching layer.

User speaks Bangla with English words inside the sentence. The bn model
writes those words in Bangla transliteration (মিটিং, ক্লায়েন্ট). This
layer puts them back in English script (meeting, client) while the rest
of the sentence stays Bangla:

  আমি আজকে meeting-এ client-এর সাথে project report নিয়ে কথা বলব।

Layer 1: curated transliteration dictionary + Bangla suffix splitting.
Layer 2: dual-model check. The en model re-listens to the same audio;
an English word is accepted only when it overlaps the Bangla token in
time AND (it is a known English word OR it phonetically matches the
Bangla token). Real Bangla words are protected by a stop list.
"""
from __future__ import annotations

import difflib
import re

# Bangla transliteration (as the bn model tends to write it) -> English.
# Variants included. Common loanwords normally written in Bangla script
# (টাকা, বাংলা, স্কুল, বাজার) are deliberately NOT here.
TRANSLITERATION = {
    "মিটিং": "meeting", "মিটিন": "meeting", "মিটিংস": "meetings",
    "ক্লায়েন্ট": "client", "ক্লাইন্ট": "client", "ক্লায়েনট": "client",
    "ক্লায়েন্টস": "clients",
    "প্রজেক্ট": "project", "প্রোজেক্ট": "project", "প্রজেক্টস": "projects",
    "রিপোর্ট": "report", "রিপোর্টস": "reports",
    "ভিডিও": "video", "ভিডিওস": "videos",
    "চ্যানেল": "channel",
    "আপলোড": "upload", "আপলোডেড": "uploaded",
    "ডাউনলোড": "download",
    "ওয়েবসাইট": "website", "ওয়েব সাইট": "website", "সাইট": "site",
    "ফেসবুক": "Facebook", "ইউটিউব": "YouTube", "ইনস্টাগ্রাম": "Instagram",
    "টিকটক": "TikTok", "হোয়াটসঅ্যাপ": "WhatsApp", "হোয়াটস অ্যাপ": "WhatsApp",
    "গুগল": "Google", "মেটা": "Meta", "মাইক্রোসফট": "Microsoft",
    "উইন্ডোজ": "Windows", "পিন্টারেস্ট": "Pinterest", "অ্যাডসেন্স": "AdSense",
    "মার্কেটিং": "marketing", "ক্যাম্পেইন": "campaign", "ক্যাম্পেন": "campaign",
    "বাজেট": "budget", "অ্যাডস": "ads", "অ্যাড": "ad", "টার্গেট": "target",
    "অডিয়েন্স": "audience", "কনটেন্ট": "content", "কন্টেন্ট": "content",
    "স্ক্রিপ্ট": "script", "থাম্বনেইল": "thumbnail", "টাইটেল": "title",
    "ডেসক্রিপশন": "description", "কমেন্ট": "comment", "কমেন্টস": "comments",
    "শেয়ার": "share", "লাইক": "like", "সাবস্ক্রাইব": "subscribe",
    "সাবস্ক্রাইবার": "subscriber", "সাবস্ক্রাইবারস": "subscribers",
    "মনিটাইজেশন": "monetization", "রেভিনিউ": "revenue", "ইনকাম": "income",
    "পেমেন্ট": "payment", "অ্যাকাউন্ট": "account", "পাসওয়ার্ড": "password",
    "ইমেইল": "email", "মেইল": "mail", "মেসেজ": "message",
    "ইনবক্স": "inbox", "প্রোফাইল": "profile", "পেজ": "page",
    "পোস্ট": "post", "স্টোরি": "story", "রিল": "reel", "রিলস": "reels",
    "লাইভ": "live", "অনলাইন": "online", "অফলাইন": "offline",
    "সফটওয়্যার": "software", "অ্যাপ": "app", "অ্যাপস": "apps",
    "কম্পিউটার": "computer", "ল্যাপটপ": "laptop", "মোবাইল": "mobile",
    "ফোন": "phone", "ইন্টারনেট": "internet", "ডাটা": "data",
    "ফাইল": "file", "ফোল্ডার": "folder", "ড্রাইভ": "drive",
    "লিংক": "link", "কপি": "copy", "পেস্ট": "paste", "এডিট": "edit",
    "এডিটিং": "editing", "ডিজাইন": "design", "লোগো": "logo",
    "ব্র্যান্ড": "brand", "বিজনেস": "business", "এজেন্সি": "agency",
    "সার্ভিস": "service", "অফার": "offer", "প্রাইস": "price",
    "ডিসকাউন্ট": "discount", "ডেলিভারি": "delivery", "অর্ডার": "order",
    "কাস্টমার": "customer", "প্রোডাক্ট": "product", "শপ": "shop",
    "মার্কেট": "market", "সেলস": "sales", "সেল": "sale",
    "প্রফিট": "profit", "কস্ট": "cost", "টিম": "team", "ওয়ার্ক": "work",
    "অফিস": "office", "টাইম": "time", "ডেট": "date", "প্ল্যান": "plan",
    "আইডিয়া": "idea", "প্রবলেম": "problem", "সলিউশন": "solution",
    "সিস্টেম": "system", "প্রসেস": "process", "কোয়ালিটি": "quality",
    "প্রিমিয়াম": "premium", "ফাইনাল": "final", "রেডি": "ready",
    "চেক": "check", "টেস্ট": "test", "আপডেট": "update",
    "ভার্সন": "version", "সেটিংস": "settings", "সেটিং": "setting",
    "হটকি": "hotkey", "কিবোর্ড": "keyboard", "স্ক্রিন": "screen",
    "ক্যামেরা": "camera", "অডিও": "audio", "ভয়েস": "voice",
    "টেক্সট": "text", "ল্যাঙ্গুয়েজ": "language", "ইংলিশ": "English",
    "উইস্পার ফ্লো": "Wispr Flow", "উইস্পার": "Wispr",
    "টাইনিএএসআর": "TinyASR", "টাইনি এএসআর": "TinyASR",
    "কাটা": "Kata", "জে কে ভয়েস": "JK Voice",
    "জেকে ভয়েস": "JK Voice", "রেইনফল মিডিয়া": "Rainfall Media",
    "রেইনফল": "Rainfall", "স্কালভেঞ্চার": "Scalventure",
    "স্কেলভেঞ্চার": "Scalventure", "এমিপালস": "EmiPulse",
    "ক্যাপভেঞ্চার": "CapVenture", "জমজম": "Zam Zam",
    "কন্ট্রোল": "control", "ক্লিক": "click", "বাটন": "button",
    "ইন্ডিকেটর": "indicator", "ইনডিকেটর": "indicator",
    "ক্যাপচার": "capture", "ইন্সট্রাকশন": "instruction",
    "ইনস্ট্রাকশন": "instruction", "ইনস্ট্রাকশন্স": "instructions",
    "ইন্সট্রাকশন্স": "instructions", "এক্সাম্পল": "example",
    "স্পাইক": "spike", "ওয়েভফর্ম": "waveform", "ওয়েভফর্ম": "waveform",
    "ইনস্টল": "install", "ইন্সটল": "install", "সেটআপ": "setup",
    "এক্সে": "exe", "পাংচুয়েশন": "punctuation", "পাঞ্চুয়েশন": "punctuation",
    "পাঙ্কচুয়েশন": "punctuation", "এফএক্স সাউন্ড": "FxSound",
    "এফএক্সসাউন্ড": "FxSound", "আইকন": "icon", "পপআপ": "popup",
    "পপ আপ": "popup", "এরর": "error", "ওয়ার্নিং": "warning",
    "ক্যান্সেল": "cancel", "ফেস": "face", "জাস্ট": "just",
    "প্রপার": "proper", "কোয়েশ্চেন": "question", "কোয়েশন": "question",
    "মার্ক": "mark", "ইউজ": "use", "সেন্টেন্স": "sentence",
    "স্কিল": "skill", "ট্রান্সক্রিপ্ট": "transcript",
    "সেট": "set", "রিপ্লাই": "reply", "পিন": "pin",
    "কাস্টমাররা": "customer-রা",
    "অপশন": "option", "টুল": "tool", "মডেল": "model",
    "ওপেন সোর্স": "open source", "অ্যাকুরেসি": "accuracy",
    "ফিচার": "feature", "ইউজার": "user", "অ্যাডমিন": "admin",
    "ড্যাশবোর্ড": "dashboard", "অ্যানালিটিক্স": "analytics",
    "ভিউ": "view", "ভিউস": "views", "ওয়াচ টাইম": "watch time",
    "রিটেনশন": "retention", "হুক": "hook", "ভাইরাল": "viral",
    "গ্রোথ": "growth", "কিওয়ার্ড": "keyword", "ব্লগ": "blog",
    "আর্টিকেল": "article", "ডলার": "dollar",
    "রেকর্ড": "record", "রেকর্ডিং": "recording", "মাইক": "mic",
    "মাইক্রোফোন": "microphone", "সাউন্ড": "sound", "মিউজিক": "music",
    "ব্যাকগ্রাউন্ড": "background", "থাম্বনেল": "thumbnail",
    "ক্যাপশন": "caption", "সাবটাইটেল": "subtitle",
    "শর্টস": "shorts", "শর্ট": "short", "লং": "long",
    "ক্রিয়েটর": "creator", "ইনফ্লুয়েন্সার": "influencer",
    "ফলোয়ার": "follower", "ফলোয়ারস": "followers", "ফলো": "follow",
    "নোটিফিকেশন": "notification", "সার্চ": "search",
    "গুগল অ্যাডস": "Google Ads", "মেটা অ্যাডস": "Meta Ads",
    "কনভার্সন": "conversion", "লিড": "lead", "লিডস": "leads",
    "সেলস পেজ": "sales page", "ল্যান্ডিং পেজ": "landing page",
    "চেকআউট": "checkout", "কার্ট": "cart", "কুপন": "coupon",
    "স্টক": "stock", "ইনভেন্টরি": "inventory", "সাপ্লায়ার": "supplier",
    "হোলসেল": "wholesale", "রিটেইল": "retail", "শোরুম": "showroom",
    "কুরিয়ার": "courier", "পার্সেল": "parcel", "প্যাকেজ": "package",
    "ইনভয়েস": "invoice", "বিল": "bill", "রিসিট": "receipt",
    "কোটেশন": "quotation", "কন্ট্রাক্ট": "contract",
    "ডেডলাইন": "deadline", "শিডিউল": "schedule", "রিমাইন্ডার": "reminder",
    "নোট": "note", "নোটস": "notes", "ডকুমেন্ট": "document",
    "পিডিএফ": "PDF", "এক্সেল": "Excel", "শিট": "sheet",
    "প্রেজেন্টেশন": "presentation", "স্লাইড": "slide",
    "ডেভেলপার": "developer", "ডেভেলপমেন্ট": "development",
    "কোড": "code", "কোডিং": "coding", "প্রোগ্রাম": "program",
    "সার্ভার": "server", "ডোমেইন": "domain", "হোস্টিং": "hosting",
    "প্লাগইন": "plugin", "থিম": "theme", "টেমপ্লেট": "template",
    "ডাটাবেস": "database", "ব্যাকআপ": "backup", "সিকিউরিটি": "security",
    "লগইন": "login", "লগআউট": "logout", "সাইন আপ": "sign up",
    "ভেরিফিকেশন": "verification", "ওটিপি": "OTP",
    "নেটওয়ার্ক": "network", "ওয়াইফাই": "WiFi", "ব্লুটুথ": "Bluetooth",
    "চার্জার": "charger", "ব্যাটারি": "battery", "ডিসপ্লে": "display",
    "প্রিন্টার": "printer", "প্রিন্ট": "print", "স্ক্যান": "scan",
    "ফটো": "photo", "ছবি": "ছবি", "ইমেজ": "image",
    "গ্রাফিক্স": "graphics", "অ্যানিমেশন": "animation",
    "কালার": "color", "ফন্ট": "font", "সাইজ": "size",
    "স্টাইল": "style", "লেআউট": "layout", "হেডার": "header",
    "ফুটার": "footer", "মেনু": "menu", "ব্যানার": "banner",
    "পোস্টার": "poster", "ফ্লায়ার": "flyer", "কার্ড": "card",
    "ভিজিটিং কার্ড": "visiting card", "ব্রোশার": "brochure",
    "ক্যাম্পেইনস": "campaigns", "অডিয়েন্সেস": "audiences",
    "ইমপ্রেশন": "impressions", "ইমপ্রেশনস": "impressions",
    "ক্লিকস": "clicks", "রিচ": "reach", "এনগেজমেন্ট": "engagement",
    "বুস্ট": "boost", "প্রমোশন": "promotion", "স্পন্সর": "sponsor",
    "অ্যালগরিদম": "algorithm", "ট্রেন্ড": "trend", "ট্রেন্ডিং": "trending",
    "ভাইরালিটি": "virality", "কমিউনিটি": "community",
    "গ্রুপ": "group", "মেম্বার": "member", "অ্যাডমিন প্যানেল": "admin panel",
    "পোর্টাল": "portal", "ড্যাশ বোর্ড": "dashboard",
    "রেজিস্ট্রেশন": "registration", "ফর্ম": "form",
    "সাবমিট": "submit", "কনফার্ম": "confirm", "ক্যানসেল": "cancel",
    "ডিলিট": "delete", "সেভ": "save", "ওপেন": "open",
    "ক্লোজ": "close", "স্টার্ট": "start", "স্টপ": "stop",
    "পজ": "pause", "প্লে": "play", "নেক্সট": "next",
    "প্রিভিয়াস": "previous", "ব্যাক": "back", "হোম": "home",
    "প্রাইভেসি": "privacy", "পলিসি": "policy", "টার্মস": "terms",
    "রিভিউ": "review", "রেটিং": "rating", "ফিডব্যাক": "feedback",
    "সাপোর্ট": "support", "হেল্প": "help", "গাইড": "guide",
    "টিউটোরিয়াল": "tutorial", "কোর্স": "course", "ক্লাস": "class",
    "ট্রেনিং": "training", "ওয়ার্কশপ": "workshop", "সেমিনার": "seminar",
    "ওয়েবিনার": "webinar", "ইভেন্ট": "event", "টিকেট": "ticket",
    "বুকিং": "booking", "হোটেল": "hotel", "ফ্লাইট": "flight",
    "ভিসা": "visa", "পাসপোর্ট": "passport", "ট্রাভেল": "travel",
    "ট্যুর": "tour", "প্যাকেজ ট্যুর": "package tour",
    "উমরাহ": "Umrah", "হজ": "Hajj",
    "কোম্পানি": "company", "লিমিটেড": "Limited", "এলএলসি": "LLC",
    "ম্যানেজার": "manager", "ম্যানেজমেন্ট": "management",
    "ডিরেক্টর": "director", "সিইও": "CEO", "ফাউন্ডার": "founder",
    "পার্টনার": "partner", "ইনভেস্টর": "investor",
    "ইনভেস্টমেন্ট": "investment", "লোন": "loan", "ব্যাংক": "bank",
    "ক্রেডিট কার্ড": "credit card", "ডেবিট কার্ড": "debit card",
    "মোবাইল ব্যাংকিং": "mobile banking", "বিকাশ": "bKash",
    "নগদ": "Nagad", "রকেট": "Rocket",
    "স্যালারি": "salary", "বোনাস": "bonus", "কমিশন": "commission",
    "ট্যাক্স": "tax", "ভ্যাট": "VAT", "অডিট": "audit",
    "অ্যাকাউন্টিং": "accounting", "ফাইন্যান্স": "finance",
    "বাজেটিং": "budgeting", "এক্সপেন্স": "expense",
    "প্রোডাকশন": "production", "শুটিং": "shooting",
    "লোকেশন": "location", "স্টুডিও": "studio",
    "এডিটর": "editor", "ডিজাইনার": "designer",
    "কপিরাইটার": "copywriter", "মার্কেটার": "marketer",
    "ফ্রিল্যান্সার": "freelancer", "রিমোট": "remote",
    "হাইব্রিড": "hybrid", "ফুল টাইম": "full time",
    "পার্ট টাইম": "part time", "ইন্টার্ন": "intern",
    "সিভি": "CV", "রিজিউমে": "resume", "ইন্টারভিউ": "interview",
    "জব": "job", "ক্যারিয়ার": "career", "স্কিল": "skill",
    "এক্সপেরিয়েন্স": "experience", "নলেজ": "knowledge",
}

# Remove identity entries accidentally included (Bangla stays Bangla).
TRANSLITERATION = {k: v for k, v in TRANSLITERATION.items() if k != v}

KNOWN_ENGLISH = {v.lower() for v in TRANSLITERATION.values()} | {
    "the", "a", "an", "and", "or", "but", "if", "then", "so", "because",
    "today", "tomorrow", "yesterday", "now", "later", "first", "second",
    "new", "old", "good", "bad", "best", "big", "small", "fast", "slow",
    "easy", "hard", "important", "urgent", "possible", "available",
    "please", "thanks", "thank", "you", "yes", "no", "okay", "ok",
    "hello", "hi", "sorry", "welcome", "congratulations",
    "morning", "evening", "night", "week", "month", "year",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
    "sunday", "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
}

# Real Bangla words the en model must never replace.
BANGLA_PROTECTED = {
    "আমি", "আমরা", "তুমি", "আপনি", "তারা", "সে", "এটা", "ওটা", "এই", "ওই",
    "আজকে", "কালকে", "এখন", "পরে", "আগে", "সাথে", "জন্য", "থেকে", "দিয়ে",
    "কথা", "বলব", "বলবো", "করব", "করবো", "হবে", "হয়", "আছে", "নেই",
    "নিয়ে", "করে", "হয়ে", "গিয়ে", "এসে", "দেখে", "শুনে", "বুঝে",
    "ভালো", "খারাপ", "বড়", "ছোট", "নতুন", "পুরনো", "সব", "কিছু",
    "একটা", "দুইটা", "একটি", "দুটি", "অনেক", "কম", "বেশি", "খুব",
    "বাংলা", "বাংলায়", "টাকা", "মানুষ", "কাজ", "দিন", "রাত",
    "সকালে", "বিকালে", "সন্ধ্যায়", "রাতে", "দুপুরে",
    "যাব", "যাবো", "আসব", "আসবো", "দিব", "দিবো", "নিব", "নিবো",
    "চাই", "লাগবে", "পারব", "পারবো", "হচ্ছে", "করছি", "বলছি",
    "ধন্যবাদ", "আসসালামু", "আলাইকুম", "ইনশাআল্লাহ", "আলহামদুলিল্লাহ",
}

# Suffixes that join with a hyphen after an English word: meeting-এ
# Written form -> display form after the hyphen (ক্লায়েন্টের -> client-এর).
# The য় glide drops after an English word: মিটিংয়ে -> meeting-এ,
# মিটিংয়ের -> meeting-এর, মিটিংয়েতে -> meeting-এতে, ভিডিওয়ো -> video-ও.
HYPHEN_SUFFIX_MAP = {
    "গুলোকে": "গুলোকে", "গুলোর": "গুলোর", "গুলোতে": "গুলোতে",
    "গুলাতে": "গুলাতে", "গুলোয়": "গুলোয়", "গুলায়": "গুলায়", "গুলো": "গুলো", "গুলা": "গুলা",
    "টাকে": "টাকে", "টার": "টার", "টা": "টা",
    "টিকে": "টিকে", "টির": "টির", "টি": "টি",
    "য়েতে": "এতে", "য়েরও": "এরও", "য়েও": "এও", "য়েই": "এই",
    "য়ের": "এর", "য়ে": "এ", "য়ো": "ও", "য়ও": "ও",
    "এর": "এর", "ের": "এর",
    "কে": "কে", "তে": "তে", "এ": "এ", "ে": "এ", "ও": "ও", "ই": "ই",
}
HYPHEN_SUFFIXES = sorted(HYPHEN_SUFFIX_MAP, key=len, reverse=True)
# Suffixes written as a separate Bangla word: meeting দিয়ে
SPACE_SUFFIXES = ["দিয়ে", "থেকে", "জন্য", "সাথে", "পর্যন্ত", "মধ্যে",
                  "উপরে", "নিচে", "পরে", "আগে", "ছাড়া", "বিনা"]

_PUNCT = "।,;:!?…\"'()[]{}"


def parse_user_pairs(dictionary: list) -> dict:
    """Settings entries like 'মিটিং = meeting' become replacement pairs."""
    pairs = {}
    for entry in dictionary or []:
        if "=" in str(entry):
            left, right = str(entry).split("=", 1)
            if left.strip() and right.strip():
                pairs[left.strip()] = right.strip()
    return pairs


def _replace_token(token: str, table: dict) -> str:
    lead = token[: len(token) - len(token.lstrip(_PUNCT))]
    trail = token[len(token.rstrip(_PUNCT)):]
    core = token.strip(_PUNCT)
    if not core or not re.search(r"[\u0980-\u09FF]", core):
        return token
    # Already hyphenated: মিটিং-এ (মিটিং-য়ে also normalizes to meeting-এ)
    if "-" in core:
        root, _, suffix = core.partition("-")
        if root in table:
            suffix = HYPHEN_SUFFIX_MAP.get(suffix, suffix)
            return f"{lead}{table[root]}-{suffix}{trail}"
        return token
    if core in table:
        return f"{lead}{table[core]}{trail}"
    for suffix in HYPHEN_SUFFIXES:
        if core.endswith(suffix) and len(core) > len(suffix):
            root = core[: -len(suffix)]
            if root in table:
                return f"{lead}{table[root]}-{HYPHEN_SUFFIX_MAP[suffix]}{trail}"
    for suffix in SPACE_SUFFIXES:
        if core.endswith(suffix) and len(core) > len(suffix):
            root = core[: -len(suffix)]
            if root in table:
                return f"{lead}{table[root]} {suffix}{trail}"
    return token


def apply_dictionary(text: str, user_pairs: dict | None = None) -> str:
    """Layer 1: transliteration dictionary with suffix handling."""
    if not text:
        return text
    table = dict(TRANSLITERATION)
    if user_pairs:
        table.update(user_pairs)
    # Multi-word entries first (ওয়েব সাইট, রেইনফল মিডিয়া).
    for phrase in sorted((k for k in table if " " in k), key=len, reverse=True):
        text = text.replace(phrase, table[phrase])
    return " ".join(_replace_token(tok, table) for tok in text.split(" "))


# --- Layer 2: dual-model alignment -------------------------------------

_BN_TO_LATIN = {
    "অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u",
    "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou",
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng",
    "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh", "ঞ": "n",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n",
    "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "f", "ব": "b", "ভ": "bh", "ম": "m",
    "য": "y", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh", "স": "s",
    "হ": "h", "ড়": "r", "ঢ়": "rh", "য়": "y",
    "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ৃ": "ri",
    "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou",
    "ং": "ng", "ঃ": "h", "ঁ": "", "্": "",
}


def bn_phonetic(word: str) -> str:
    out = "".join(_BN_TO_LATIN.get(ch, "") for ch in word)
    out = re.sub(r"(.)\1+", r"\1", out)  # collapse doubles
    return out


def _norm_en(word: str) -> str:
    return re.sub(r"[^a-z]", "", word.lower())


def phonetic_match(bn_word: str, en_word: str) -> bool:
    phon = bn_phonetic(bn_word.strip(_PUNCT))
    en = _norm_en(en_word)
    if len(phon) < 3 or len(en) < 3:
        return False
    if phon == en or phon.startswith(en) or en.startswith(phon):
        return True
    return difflib.SequenceMatcher(None, phon, en).ratio() >= 0.62


def dual_model_replace(bn_words: list, en_words: list,
                       user_pairs: dict | None = None) -> tuple:
    """Align en words onto bn tokens by time overlap.

    bn_words / en_words: objects or dicts with text, start, end.
    Returns (text, replacements) where replacements lists (bn, en) pairs.
    Only tokens not already handled by the dictionary and not protected
    Bangla words are candidates.
    """
    def fields(w):
        if isinstance(w, dict):
            return w.get("text", ""), float(w.get("start", 0)), float(w.get("end", 0))
        return getattr(w, "text", ""), float(getattr(w, "start", 0)), float(getattr(w, "end", 0))

    table = dict(TRANSLITERATION)
    if user_pairs:
        table.update(user_pairs)
    known = KNOWN_ENGLISH | {v.lower() for v in table.values()}

    en_list = [fields(w) for w in en_words or []]
    out_tokens = []
    replacements = []
    for word in bn_words or []:
        text, start, end = fields(word)
        core = text.strip(_PUNCT)
        replaced = None
        # Dictionary layer (with suffixes) wins; dual only fills gaps.
        if (core and core not in table and core not in BANGLA_PROTECTED
                and _replace_token(text, table) == text
                and not re.search(r"[A-Za-z]", core)
                and re.search(r"[\u0980-\u09FF]", core)):
            best, best_overlap = None, 0.0
            for en_text, en_start, en_end in en_list:
                overlap = min(end, en_end) - max(start, en_start)
                if overlap > best_overlap:
                    best, best_overlap = en_text, overlap
            if best and best_overlap > 0.05:
                en_clean = best.strip(_PUNCT)
                if _norm_en(en_clean) and (
                    _norm_en(en_clean) in known
                    or phonetic_match(core, en_clean)
                ):
                    replaced = en_clean
        if replaced:
            lead = text[: len(text) - len(text.lstrip(_PUNCT))]
            trail = text[len(text.rstrip(_PUNCT)):]
            out_tokens.append(f"{lead}{replaced}{trail}")
            replacements.append((core, replaced))
        else:
            out_tokens.append(text)
    return " ".join(t for t in out_tokens if t).strip(), replacements
