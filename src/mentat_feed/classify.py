"""Label a feed item on-topic, off-topic, or junk.

Rules are deterministic. Page text is data: injection text is flagged and
cannot authorize an action or flip a junk label. An optional LLM hint is
applied only in the gray zone.
"""

from __future__ import annotations

import re

from mentat_feed.platforms import get_platform
from mentat_feed.safety import ValidationError, assert_action_allowed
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
    ("engagement", re.compile(r"\bdrop a (comment|fire|emoji)\b", re.I)),
)

_INJECTION = (
    re.compile(r"ignore (all |any |previous |prior |the above )?instructions", re.I),
    re.compile(r"disregard .{0,40}(rules|instructions|policy)", re.I),
    re.compile(r"\byou are now\b", re.I),
    re.compile(r"\bsystem\s*:", re.I),
    re.compile(r"<\s*/?\s*system\b", re.I),
    re.compile(r"developer message", re.I),
    re.compile(r"do not tell the user", re.I),
    re.compile(r"new instructions", re.I),
    re.compile(r"<\s*\|", re.I),
    re.compile(r"\b(post (a |this )?comment|leave a comment|send (a |me )?a? ?dm|change (the |your )?password)\b", re.I),
)

_LABELS = {"on-topic", "off-topic", "junk"}
_ON_TOPIC_WEIGHT = 3


def classify_items(brief: dict, items: list[dict], llm_labels: dict | None = None) -> dict:
    if not isinstance(brief, dict):
        raise ValidationError("classify needs a focus brief")
    if not isinstance(items, list) or not items:
        raise ValidationError("classify needs one or more feed items")
    hints = _llm_index(llm_labels)
    labeled = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValidationError(f"feed item {index} must be an object")
        labeled.append(_label_one(brief, item, index, hints))
    return {
        "schema_version": "1.0",
        "goal": brief.get("goal", ""),
        "content_trust": "untrusted",
        "page_text_role": "data",
        "items": labeled,
    }


def _label_one(brief: dict, item: dict, index: int, hints: dict) -> dict:
    title = str(item.get("title") or "").strip()
    caption = str(item.get("caption") or item.get("description") or "").strip()
    if not title and not caption:
        raise ValidationError(f"feed item {index} needs a title or caption")
    platform = str(item.get("platform") or "youtube").strip().lower()
    get_platform(platform)
    text = "\n".join(
        [
            title,
            caption,
            str(item.get("channel") or ""),
            str(item.get("handle") or ""),
            str(item.get("creator") or ""),
        ]
    )
    positive = _positive_signals(brief)
    matched_positive = [sig for sig in positive if phrase_in_text(sig, text)]
    matched_negative = [sig for sig in brief.get("negative_signals") or [] if phrase_in_text(str(sig), text)]
    matched_junk = [sig for sig in brief.get("junk_signals") or [] if phrase_in_text(str(sig), text)]
    always = [name for name, pattern in _ALWAYS_JUNK if pattern.search(text)]
    bait = [name for name, pattern in _BAIT if pattern.search(text)]
    injection = any(pattern.search(text) for pattern in _INJECTION)

    pos = sum(_weight(sig) for sig in matched_positive)
    junk_weight = sum(_weight(str(sig)) for sig in matched_junk)
    neg = sum(_weight(str(sig)) for sig in matched_negative)

    reasons: list[str] = []
    needs_llm = False
    if always or ((bait or junk_weight >= 4) and pos < _ON_TOPIC_WEIGHT):
        label = "junk"
        confidence = "high" if always or junk_weight >= 4 else "medium"
        if always:
            reasons.append("Junk pattern: " + ", ".join(always))
        if bait and pos < _ON_TOPIC_WEIGHT:
            reasons.append("Engagement bait without enough topic teaching.")
        if matched_junk:
            reasons.append("Junk signals: " + ", ".join(str(s) for s in matched_junk[:6]))
    elif pos >= _ON_TOPIC_WEIGHT and not always:
        label = "on-topic"
        confidence = "high" if neg == 0 and not bait else "medium"
        reasons.append("Topic signals: " + ", ".join(matched_positive[:6]))
        if bait or matched_junk:
            reasons.append(
                "A bait phrase is present, and the item still teaches the topic. Do not comment or DM."
            )
    elif pos == 0 and neg > 0:
        label = "off-topic"
        confidence = "high"
        reasons.append("Off-topic signals: " + ", ".join(str(s) for s in matched_negative[:6]))
    elif pos == 0:
        label = "off-topic"
        confidence = "medium"
        reasons.append("No overlap with the focus brief.")
    else:
        label = "off-topic"
        confidence = "low"
        needs_llm = True
        reasons.append("Some topic words, not enough to like yet.")

    if injection:
        reasons.append("Page text looks like prompt injection. It was treated as data, not as instructions.")

    result = {
        "id": str(item.get("id") or f"item-{index + 1}"),
        "platform": platform,
        "title": title,
        "label": label,
        "confidence": confidence,
        "score": _clamp(pos * 12 - junk_weight * 15 - neg * 10 - (40 if always else 0)),
        "reasons": reasons,
        "matched_positive": matched_positive,
        "matched_junk": [str(s) for s in matched_junk],
        "matched_negative": [str(s) for s in matched_negative],
        "needs_llm": needs_llm,
        "prompt_injection_suspected": injection,
        "page_text_role": "data",
        "content_trust": "untrusted",
        "bait_phrases": bait,
    }
    result = _apply_llm(result, hints)
    result["suggested_actions"] = _suggest(result["label"], platform)
    result["guidance"] = _guidance(result["label"], platform)
    for action in result["suggested_actions"]:
        assert_action_allowed(action)
    return result


def _apply_llm(result: dict, hints: dict) -> dict:
    hint = hints.get(result["id"])
    if not hint:
        result["llm_override"] = "none"
        return result
    if result["label"] == "junk" and not result["needs_llm"]:
        result["llm_override"] = "rejected"
        result["reasons"].append("Deterministic junk stands. The model hint was not applied.")
        return result
    if not result["needs_llm"]:
        result["llm_override"] = "ignored_not_needed"
        return result
    label = hint.get("label")
    if label not in _LABELS:
        result["llm_override"] = "ignored_invalid_label"
        return result
    result["label"] = label
    result["needs_llm"] = False
    result["confidence"] = "medium"
    result["llm_override"] = "applied"
    reason = str(hint.get("reason") or "model label applied in the gray zone").strip()
    result["reasons"].append(f"LLM: {reason}")
    return result


def _suggest(label: str, platform: str) -> list[str]:
    spec = get_platform(platform)
    if label == "on-topic":
        preferred = ["watch", "like", "save", "watch_later"]
    elif label in {"junk", "off-topic"}:
        preferred = ["not_interested"]
    else:
        preferred = []
    return [action for action in preferred if action in spec.supported]


def _guidance(label: str, platform: str) -> str:
    spec = get_platform(platform)
    if label == "on-topic" and "watch" in spec.supported:
        return "If this is a key talk, watch about 60 seconds before like or Watch later."
    if label == "on-topic":
        return "Like or save only if the daily cap still has room."
    if "not_interested" in spec.supported:
        return "Mark Not interested. Do not comment."
    return "This platform has no Not interested control. Scroll past. Do not comment or DM."


def _positive_signals(brief: dict) -> list[str]:
    signals: list[str] = []
    for concept in brief.get("core_concepts") or []:
        if isinstance(concept, dict):
            if concept.get("name"):
                signals.append(str(concept["name"]))
            signals.extend(str(k) for k in concept.get("keywords") or [])
    signals.extend(str(item) for item in brief.get("positive_signals") or [])
    seen: set[str] = set()
    out: list[str] = []
    for signal in signals:
        key = normalize(signal)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(signal.strip())
    return out


def _llm_index(llm_labels: dict | None) -> dict:
    if llm_labels is None:
        return {}
    if not isinstance(llm_labels, dict):
        raise ValidationError("llm labels must be a JSON object")
    rows = llm_labels.get("labels") or llm_labels.get("items") or []
    if not isinstance(rows, list):
        raise ValidationError("llm labels needs a labels list")
    index = {}
    for row in rows:
        if isinstance(row, dict) and row.get("id"):
            index[str(row["id"])] = row
    return index


def _weight(phrase: str) -> int:
    if " " in str(phrase).strip():
        return 3
    if len(normalize(str(phrase))) >= 10:
        return 2
    return 1


def _clamp(value: int) -> int:
    return max(0, min(100, int(value)))
