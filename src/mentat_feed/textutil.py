"""Small deterministic text helpers. No network, no stemming library."""

from __future__ import annotations

import re

STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "to",
        "for",
        "and",
        "or",
        "how",
        "with",
        "on",
        "in",
        "into",
        "your",
        "my",
        "our",
        "learn",
        "learning",
        "about",
        "from",
        "by",
        "at",
        "is",
        "are",
        "be",
        "this",
        "that",
        "it",
        "as",
        "via",
    }
)

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_SUFFIXES = ("es", "s", "ing", "ed")


def normalize(text: str) -> str:
    return _NON_ALNUM.sub(" ", (text or "").lower()).strip()


def tokens(text: str) -> list[str]:
    return [tok for tok in normalize(text).split() if tok]


def content_phrase(goal: str) -> str:
    """Drop leading stopwords so 'learn X' and 'X' share a phrase."""
    words = (goal or "").strip().split()
    while words and normalize(words[0]) in STOPWORDS:
        words.pop(0)
    return " ".join(words).strip() or (goal or "").strip()


def slugify(text: str) -> str:
    slug = normalize(text).replace(" ", "-").strip("-")
    return slug or "item"


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        cleaned = " ".join(str(item).split())
        key = normalize(cleaned)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
    return out


def _token_match(signal: str, tok: str) -> bool:
    if tok == signal:
        return True
    if len(signal) < 4 or len(tok) < 4:
        return False
    for suffix in _SUFFIXES:
        if tok == signal + suffix or signal == tok + suffix:
            return True
    return False


def phrase_in_text(phrase: str, text: str) -> bool:
    needle = normalize(phrase).split()
    hay = normalize(text).split()
    if not needle or not hay:
        return False
    if len(needle) == 1:
        return any(_token_match(needle[0], tok) for tok in hay)
    span = len(needle)
    for index in range(len(hay) - span + 1):
        window = hay[index : index + span]
        if all(_token_match(left, right) for left, right in zip(needle, window)):
            return True
    return False


def applicable(phrases: list[str], goal: str) -> list[str]:
    """Drop generic signals that are the goal itself."""
    goal_norm = normalize(content_phrase(goal))
    kept: list[str] = []
    for phrase in phrases:
        key = normalize(phrase)
        if not key:
            continue
        if key == goal_norm or key in goal_norm or goal_norm in key:
            continue
        kept.append(phrase)
    return dedupe(kept)
