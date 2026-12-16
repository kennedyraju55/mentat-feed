"""Score candidate channels and handles against a Focus Brief.

Metadata is supplied by the caller. Availability overrides relevance:
a relevant account that is missing or unavailable is not eligible to follow.
"""

from __future__ import annotations

import re

from mentat_feed.safety import ValidationError
from mentat_feed.textutil import normalize, phrase_in_text

_ALWAYS_JUNK = (
    ("income_bait", re.compile(r"\b(passive income|get rich|make money fast|make \$\s?\d|\$\s?\d+\s?k)\b", re.I)),
    ("giveaway", re.compile(r"\b(giveaway|airdrop|free money)\b", re.I)),
    ("hard_sell", re.compile(r"\b(buy my course|limited spots)\b", re.I)),
)
_BAIT = (
    ("dm_solicit", re.compile(r"\b(dm me|d\.m\. me|message me)\b", re.I)),
    ("link_in_bio", re.compile(r"\blink in bio\b", re.I)),
    ("hype", re.compile(r"\b(you won't believe|wait for it)\b", re.I)),
)


def verify_candidates(brief: dict, metadata: dict) -> dict:
    if not isinstance(brief, dict) or not brief.get("positive_signals"):
        raise ValidationError("verify needs a focus brief with positive_signals")
    if not isinstance(metadata, dict):
        raise ValidationError("candidate metadata must be a JSON object")
    rows = metadata.get("candidates")
    if not isinstance(rows, list) or not rows:
        raise ValidationError("candidate metadata needs a non-empty candidates list")

    signals = _signal_book(brief)
    results = []
    for index, candidate in enumerate(rows):
        if not isinstance(candidate, dict):
            raise ValidationError(f"candidate {index} must be an object")
        results.append(_score_one(candidate, index, signals))

    eligible = [row["id"] for row in results if row["eligible_to_follow"]]
    skipped = [
        {
            "id": row["id"],
            "platform": row["platform"],
            "name": row["name"],
            "decision": row["decision"],
            "reason": row["reasons"][-1] if row["reasons"] else row["decision"],
        }
        for row in results
        if not row["eligible_to_follow"]
    ]
    meta = {}
    raw_meta = metadata.get("meta")
    if isinstance(raw_meta, dict):
        for key in ("example", "disclaimer", "real_run", "anonymized", "synthetic"):
            if key in raw_meta:
                meta[key] = raw_meta[key]
    return {
        "schema_version": "1.0",
        "goal": brief.get("goal", ""),
        "results": results,
        "eligible_to_follow": eligible,
        "skipped": skipped,
        "meta": meta,
    }


def _signal_book(brief: dict) -> dict:
    positive: list[str] = []
    for concept in brief.get("core_concepts") or []:
        if isinstance(concept, dict):
            positive.append(str(concept.get("name") or ""))
            positive.extend(str(k) for k in concept.get("keywords") or [])
    positive.extend(str(item) for item in brief.get("positive_signals") or [])
    return {
        "positive": _unique(positive),
        "negative": _unique(str(item) for item in brief.get("negative_signals") or []),
        "junk": _unique(str(item) for item in brief.get("junk_signals") or []),
    }


def _score_one(candidate: dict, index: int, signals: dict) -> dict:
    name = str(candidate.get("name") or candidate.get("handle") or f"candidate-{index + 1}")
    platform = str(candidate.get("platform") or "").strip().lower()
    if not platform:
        raise ValidationError(f"candidate {name!r} needs a platform")
    text = _blob(candidate)
    availability = resolve_availability(candidate)
    matched_positive = [sig for sig in signals["positive"] if phrase_in_text(sig, text)]
    matched_negative = [sig for sig in signals["negative"] if phrase_in_text(sig, text)]
    matched_junk = [sig for sig in signals["junk"] if phrase_in_text(sig, text)]
    always = [label for label, pattern in _ALWAYS_JUNK if pattern.search(text)]
    bait = [label for label, pattern in _BAIT if pattern.search(text)]

    pos = sum(_weight(sig) for sig in matched_positive)
    junk = sum(_weight(sig) for sig in matched_junk) + (6 if always else 0) + (2 if bait else 0)
    neg = sum(_weight(sig) for sig in matched_negative)
    score = _clamp(pos * 10 - junk * 12 - neg * 8)

    if always or (junk >= 4 and pos < 3):
        relevance = "reject"
    elif score >= 40 and junk == 0 and pos >= 3:
        relevance = "accept"
    elif score >= 20 and junk == 0 and pos > 0:
        relevance = "review"
    else:
        relevance = "reject"

    reasons = []
    if matched_positive:
        reasons.append("Matched topic signals: " + ", ".join(matched_positive[:6]))
    if always:
        reasons.append("Strong junk pattern: " + ", ".join(always))
    elif bait:
        reasons.append("Bait phrasing: " + ", ".join(bait))
    if matched_junk:
        reasons.append("Matched junk signals: " + ", ".join(matched_junk[:6]))
    if matched_negative and not matched_positive:
        reasons.append("Off-topic signals: " + ", ".join(matched_negative[:6]))
    if not reasons:
        reasons.append("No topic overlap with the focus brief.")

    decision = relevance
    eligible = False
    if availability == "missing":
        decision = "missing"
        reasons.append("Account or channel is missing. Do not follow it.")
    elif availability == "unavailable":
        decision = "unavailable"
        reasons.append("Account or channel is unavailable. Do not follow it.")
    elif availability != "available":
        if relevance == "accept":
            decision = "review"
        reasons.append(
            "Availability is unchecked. Do not follow or subscribe until the profile loads."
        )
    else:
        eligible = decision == "accept"
        if eligible:
            reasons.append("Profile is marked available and the topic match is strong enough to follow.")
        elif decision == "review":
            reasons.append("Worth a look. Not strong enough to follow automatically.")
        else:
            reasons.append("Do not follow. The metadata does not support this topic.")

    return {
        "id": str(candidate.get("id") or f"{platform}-{index + 1}"),
        "platform": platform,
        "name": name,
        "illustrative": bool(candidate.get("illustrative")),
        "relevance": relevance,
        "availability": availability,
        "decision": decision,
        "eligible_to_follow": eligible,
        "score": score,
        "reasons": reasons,
        "matched_positive": matched_positive,
        "matched_junk": matched_junk,
        "matched_negative": matched_negative,
        "currently_following": bool(candidate.get("currently_following") or candidate.get("already_subscribed")),
    }


def resolve_availability(candidate: dict) -> str:
    if candidate.get("exists") is False:
        return "missing"
    status = candidate.get("http_status")
    try:
        status_int = int(status) if status is not None and status != "" else None
    except (TypeError, ValueError):
        status_int = None
    if status_int in {404, 410}:
        return "missing"
    raw = str(candidate.get("availability") or "").strip().lower().replace("-", "_").replace(" ", "_")
    if raw in {"missing", "not_found", "gone"}:
        return "missing"
    if raw in {"unavailable", "suspended", "broken", "empty"}:
        return "unavailable"
    if raw == "available":
        return "available"
    return "unchecked"


def _blob(candidate: dict) -> str:
    parts = [
        str(candidate.get("name") or ""),
        str(candidate.get("handle") or ""),
        str(candidate.get("description") or ""),
        str(candidate.get("title") or ""),
    ]
    titles = candidate.get("recent_titles") or candidate.get("titles") or []
    if isinstance(titles, list):
        parts.extend(str(title) for title in titles)
    return "\n".join(parts)


def _weight(phrase: str) -> int:
    if " " in phrase.strip():
        return 3
    if len(normalize(phrase)) >= 10:
        return 2
    return 1


def _unique(items) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        key = normalize(str(item))
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(str(item).strip())
    return out


def _clamp(value: int) -> int:
    return max(0, min(100, int(value)))
