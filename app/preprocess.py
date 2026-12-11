"""Text preparation shared by training and by the exported model.

Two jobs live here:

1. `basic_clean` reproduces the notebook's preprocessing (lowercase, drop digits,
   drop punctuation, drop scikit-learn's English stop words).
2. `strip_publisher_cues` removes the things that tell you *who published* a text
   rather than *how it is written*: wire-service datelines, "(Reuters)", bylines,
   trailing credit lines, photo credits, links, and the names of people,
   organisations and places.

The second one exists because of a known problem with the ISOT dataset: every
"real" article in it comes from Reuters, so a classifier trained on the raw text
can score in the high nineties by learning "does this read like a Reuters wire
story". Stripping the cues is an attempt to make the model judge style instead of
publisher. It does not fully succeed, which is why the app never claims a verdict.
"""

from __future__ import annotations

import re
import string
import unicodedata

# ---------------------------------------------------------------------------
# 1. Notebook preprocessing
# ---------------------------------------------------------------------------

# Filled in by train_models.py from sklearn so the exported model carries the
# exact same list; a small built-in copy keeps this module importable on its own.
_FALLBACK_STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "did", "do", "does", "doing", "down",
    "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "herself", "him", "himself", "his",
    "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me",
    "more", "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on",
    "once", "only", "or", "other", "our", "ours", "ourselves", "out", "over",
    "own", "s", "same", "she", "should", "so", "some", "such", "t", "than",
    "that", "the", "their", "theirs", "them", "themselves", "then", "there",
    "these", "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "very", "was", "we", "were", "what", "when", "where", "which", "while",
    "who", "whom", "why", "will", "with", "you", "your", "yours", "yourself",
    "yourselves",
}

STOPWORDS = set(_FALLBACK_STOPWORDS)
_PUNCT_TABLE = str.maketrans("", "", string.punctuation)


def basic_clean(text: str) -> str:
    """The notebook's preprocessing, unchanged in behaviour."""
    text = str(text).lower()
    text = re.sub(r"\d+", " ", text)
    text = text.translate(_PUNCT_TABLE)
    tokens = [t for t in text.split() if t not in STOPWORDS]
    return " ".join(tokens)


# ---------------------------------------------------------------------------
# 2. Publisher-cue stripping
# ---------------------------------------------------------------------------

# Outlets and agencies named in the corpus. Removing them is the point: the
# baseline model's strongest features are these words.
_ORGANISATIONS = [
    "reuters", "associated press", "ap photo", "afp", "getty images", "getty",
    "shutterstock", "bloomberg", "cnn", "fox news", "nbc news", "cbs news",
    "abc news", "the new york times", "new york times", "washington post",
    "the guardian", "guardian", "bbc", "npr", "politico", "breitbart",
    "huffington post", "huffpost", "buzzfeed", "the daily caller", "daily caller",
    "the blaze", "infowars", "before its news", "beforeitsnews", "21st century wire",
    "21stcenturywire", "the right stuff", "therightstuff", "activist post",
    "natural news", "naturalnews", "zero hedge", "zerohedge", "the federalist",
    "the hill", "axios", "vice", "vox", "slate", "salon", "mother jones",
    "the atlantic", "time magazine", "newsweek", "usa today", "wall street journal",
    "los angeles times", "chicago tribune", "the telegraph", "the times",
    "al jazeera", "russia today", "rt", "sputnik", "tass", "xinhua",
]

# Boilerplate that is pure publisher fingerprint: photo credits, social-share
# furniture, "appeared first on" footers, related-link lines.
_BOILERPLATE_PATTERNS = [
    r"https?://\S+",
    r"www\.\S+",
    r"\S+@\S+\.[a-z]{2,}",
    r"pic\.twitter\.com/\S+",
    r"the post .{0,120}? appeared first on .{0,80}?\.",
    r"featured image (?:via|by|courtesy of) [^.\n]{0,80}\.?",
    r"(?:image|photo|video|screengrab|screenshot)s? (?:via|by|courtesy of|credit:?) [^.\n]{0,80}\.?",
    r"\(source:? [^)]{0,60}\)",
    r"read more:?[^\n]{0,120}",
    r"watch:?[^\n]{0,120}",
    r"related:?[^\n]{0,120}",
    r"advertisement",
    r"scroll down for (?:the )?video",
    r"\[(?:caption|photo|image)[^\]]{0,120}\]",
    r"share (?:this|on) [^\n.]{0,60}\.?",
    r"follow (?:us|him|her|them) on (?:twitter|facebook|instagram)[^\n.]{0,60}\.?",
]

_BOILERPLATE = re.compile(
    "|".join(f"(?:{p})" for p in _BOILERPLATE_PATTERNS), re.IGNORECASE
)

# Datelines: "WASHINGTON (Reuters) - ", "BEIRUT (Reuters) -", "PARIS (AP) —".
_DATELINE = re.compile(
    r"^\s*(?:[A-Z][A-Za-z .,'\-]{1,40}\s*)?\((?:reuters|ap|afp|bloomberg)\)\s*[-–—:]?\s*",
    re.IGNORECASE,
)
# A leading all-caps city followed by a dash, with or without the agency.
_CAPS_DATELINE = re.compile(r"^\s*[A-Z][A-Z ,\.]{2,28}\s*[-–—]\s*")

# "By John Smith", "By JOHN SMITH AND JANE DOE".
_BYLINE = re.compile(
    r"^\s*by\s+[A-Z][A-Za-z'\-\.]+(?:\s+(?:and\s+)?[A-Z][A-Za-z'\-\.]+){0,4}\s*",
)

# Trailing credit sentences: "Reporting by X; Editing by Y", "Writing by ...".
_CREDITS = re.compile(
    r"(?:additional\s+)?(?:reporting|writing|editing|research|compiled|produced)\s+(?:by|from)[^.]{0,300}\.",
    re.IGNORECASE,
)

# Proper-noun runs: one or more capitalised words. Replacing them with a single
# placeholder leaves sentence shape and function words behind, which is what a
# style model is allowed to use.
# A run of capitalised words (a name, a place, an organisation), or a single
# capitalised word in the middle of a sentence. Sentence-initial single words are
# left alone: those are usually ordinary words that happen to start a sentence.
_PROPER_NOUNS = re.compile(
    r"(?<=[a-z,;:\"']\s)\b[A-Z][A-Za-z'\-]+\b"          # mid-sentence single name
    r"|\b[A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+)+\b"   # two or more capitalised words
)

_ORG_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(o) for o in sorted(_ORGANISATIONS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def strip_publisher_cues(text: str) -> str:
    """Remove who wrote/published a text, keep how it is written."""
    text = unicodedata.normalize("NFKC", str(text))
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\xa0", " ")

    text = _BOILERPLATE.sub(" ", text)

    text = _ORG_PATTERN.sub(" ENT ", text)
    text = re.sub(r"\((?:reuters|ap|afp|bloomberg)\)", " ", text, flags=re.IGNORECASE)
    text = _DATELINE.sub(" ", text)
    text = _CAPS_DATELINE.sub(" ", text)
    text = _BYLINE.sub(" ", text)
    text = _CREDITS.sub(" ", text)
    text = _PROPER_NOUNS.sub(" ENT ", text)

    text = re.sub(r"\bENT(?:\s+ENT)+\b", " ENT ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def prepare(text: str, strip_cues: bool) -> str:
    """Full pipeline used identically at training time and in the app."""
    if strip_cues:
        text = strip_publisher_cues(text)
    return basic_clean(text)


# ---------------------------------------------------------------------------
# 3. Arabic
# ---------------------------------------------------------------------------

_AR_DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_AR_ALEF = re.compile(r"[أإآٱ]")
_AR_YAA = re.compile(r"[ىئ]")
_AR_TAA = re.compile(r"ة")

# Arabic stop words, kept short and functional: the classifier should be looking
# at how the sentence is built, not at the glue.
_AR_STOPWORDS = {
    "في", "من", "على", "الى", "إلى", "عن", "ان", "أن", "إن", "التي", "الذي", "الذى",
    "هذا", "هذه", "ذلك", "كان", "كانت", "ما", "لا", "لم", "لن", "هو", "هي", "هم",
    "مع", "بعد", "قبل", "قد", "كل", "بعض", "او", "أو", "ثم", "حتى", "بين", "عند",
    "كما", "ولا", "وهو", "وقد", "تم", "يتم", "اذا", "إذا", "لكن", "غير", "اي", "أي",
    "به", "بها", "له", "لها", "فيه", "فيها", "منه", "منها", "عليه", "عليها", "انا",
    "أنا", "انت", "أنت", "نحن", "انه", "أنه", "انها", "أنها", "و", "او", "إذ",
}

# Outlets that appear by name inside Arabic articles. Same idea as the English
# organisation list: remove who published it, keep how it is written.
_AR_OUTLETS = [
    "مصراوي", "اليوم السابع", "الشروق", "الأهرام", "الاهرام", "الوطن", "المصري اليوم",
    "العربية", "الجزيرة", "سكاي نيوز", "روسيا اليوم", "سبوتنيك", "الحدث", "العين",
    "بوابة الأهرام", "صدى البلد", "التحرير", "نصار", "دوت مصر", "مبتدا", "الوفد",
    "عربي21", "القدس العربي", "هافينغتون", "بي بي سي", "سي ان ان", "رويترز",
    "الأناضول", "الاناضول", "مسبار", "فتبينوا", "متصدقش", "تأكد", "الخبر",
]
_AR_OUTLET_RE = re.compile("|".join(re.escape(o) for o in sorted(_AR_OUTLETS, key=len, reverse=True)))
_AR_PUNCT = re.compile(r"[^\w\s]|[\u200b-\u200f\u202a-\u202e]")


def strip_arabic_cues(text: str) -> str:
    """Remove links, outlet names and formatting noise from Arabic text."""
    text = unicodedata.normalize("NFKC", str(text))
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = _AR_OUTLET_RE.sub(" ", text)
    text = re.sub(r"#\S+", " ", text)
    return text


def prepare_arabic(text: str) -> str:
    """Normalise Arabic: drop diacritics, unify letter shapes, drop glue words."""
    text = strip_arabic_cues(text)
    text = _AR_DIACRITICS.sub("", text)
    text = text.translate(_AR_DIGITS)
    text = _AR_ALEF.sub("ا", text)
    text = _AR_YAA.sub("ي", text)
    text = _AR_TAA.sub("ه", text)
    text = _AR_PUNCT.sub(" ", text)
    text = re.sub(r"\d+", " ", text)
    tokens = [t for t in text.split() if t not in _AR_STOPWORDS and len(t) > 1]
    return " ".join(tokens)
