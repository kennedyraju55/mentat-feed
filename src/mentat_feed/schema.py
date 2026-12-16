"""Document shapes and the checks the commands run before they return JSON."""

from __future__ import annotations

from typing import Any

from mentat_feed.safety import assert_safety_block
from mentat_feed.safety import ValidationError


def _type(value: object) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, str):
        return "string"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return type(value).__name__


def _need(data: dict, key: str, kind: str, problems: list[str]) -> None:
    if key not in data:
        problems.append(f"missing {key}")
        return
    got = _type(data[key])
    if got != kind:
        problems.append(f"{key} must be {kind}, got {got}")


def _raise(problems: list[str], what: str) -> None:
    if problems:
        raise ValidationError(f"invalid {what}: " + "; ".join(problems))


def validate_brief(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValidationError("brief must be a JSON object")
    problems: list[str] = []
    for key in ("schema_version", "goal", "goal_slug", "summary"):
        _need(data, key, "string", problems)
    for key in ("core_concepts", "learn_first", "positive_signals", "negative_signals", "junk_signals"):
        _need(data, key, "array", problems)
    _need(data, "platforms", "object", problems)
    _need(data, "safety", "object", problems)
    _need(data, "quality", "object", problems)
    if problems:
        _raise(problems, "brief")
    if data["schema_version"] != "1.0":
        raise ValidationError("brief schema_version must be 1.0")
    if not str(data["goal"]).strip():
        raise ValidationError("brief goal is empty")
    platforms = data["platforms"]
    for name in ("instagram", "youtube"):
        block = platforms.get(name)
        if not isinstance(block, dict):
            raise ValidationError(f"brief.platforms.{name} is missing")
        if not isinstance(block.get("search_queries"), list):
            raise ValidationError(f"brief.platforms.{name}.search_queries must be a list")
        if not isinstance(block.get("candidates"), list):
            raise ValidationError(f"brief.platforms.{name}.candidates must be a list")
    for concept in data["core_concepts"]:
        if not isinstance(concept, dict) or not concept.get("id") or not concept.get("name"):
            raise ValidationError("each core concept needs id and name")
    for step in data["learn_first"]:
        if not isinstance(step, dict) or not isinstance(step.get("order"), int) or not step.get("title"):
            raise ValidationError("each learn_first step needs order and title")
    assert_safety_block(data["safety"])
    quality = data["quality"]
    if quality.get("mode") not in {"heuristic", "seeded", "normalized_draft"}:
        raise ValidationError("quality.mode is not recognized")
    if not isinstance(quality.get("completeness"), int):
        raise ValidationError("quality.completeness must be an integer")


def validate_plan(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValidationError("plan must be a JSON object")
    for key in ("schema_version", "date", "goal", "actions", "pacing", "caps", "safety"):
        if key not in data:
            raise ValidationError(f"plan is missing {key}")
    if not isinstance(data["actions"], list):
        raise ValidationError("plan.actions must be a list")
    assert_safety_block(data["safety"])
    from mentat_feed.platforms import is_supported
    from mentat_feed.safety import assert_action_allowed

    for action in data["actions"]:
        if not isinstance(action, dict):
            raise ValidationError("plan action must be an object")
        name = action.get("action")
        platform = action.get("platform")
        if not isinstance(name, str) or not isinstance(platform, str):
            raise ValidationError("plan action needs action and platform")
        assert_action_allowed(name)
        if not is_supported(platform, name):
            raise ValidationError(
                f"plan scheduled unsupported action {name!r} on {platform!r}"
            )


def validate_log(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValidationError("action log must be a JSON object")
    if not isinstance(data.get("entries"), list):
        raise ValidationError("action log entries must be a list")
    if not isinstance(data.get("goal"), str) or not data["goal"].strip():
        raise ValidationError("action log goal is missing")


def schema_document(name: str) -> dict:
    try:
        return SCHEMAS[name]
    except KeyError as exc:
        known = ", ".join(sorted(SCHEMAS))
        raise ValidationError(f"unknown schema {name!r}. Known: {known}.") from exc


_CONCEPT = {
    "type": "object",
    "required": ["id", "name", "summary", "keywords"],
    "properties": {
        "id": {"type": "string"},
        "name": {"type": "string"},
        "summary": {"type": "string"},
        "keywords": {"type": "array", "items": {"type": "string"}},
    },
}

_LEARN = {
    "type": "object",
    "required": ["order", "title", "why"],
    "properties": {
        "order": {"type": "integer"},
        "title": {"type": "string"},
        "concept_id": {"type": "string"},
        "why": {"type": "string"},
        "platform": {"type": "string"},
        "creator": {"type": "string"},
        "urls": {"type": "array", "items": {"type": "string"}},
        "watch_url": {"type": ["string", "null"]},
    },
}

BRIEF_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://example.com/mentat_feed/focus-brief.schema.json",
    "title": "Focus Brief",
    "type": "object",
    "required": [
        "schema_version",
        "goal",
        "goal_slug",
        "summary",
        "core_concepts",
        "learn_first",
        "platforms",
        "positive_signals",
        "negative_signals",
        "junk_signals",
        "safety",
        "quality",
    ],
    "properties": {
        "schema_version": {"const": "1.0"},
        "goal": {"type": "string", "minLength": 1},
        "goal_slug": {"type": "string"},
        "summary": {"type": "string"},
        "core_concepts": {"type": "array", "items": _CONCEPT},
        "learn_first": {"type": "array", "items": _LEARN},
        "platforms": {
            "type": "object",
            "required": ["instagram", "youtube"],
            "additionalProperties": {
                "type": "object",
                "required": ["search_queries", "candidates"],
            },
        },
        "positive_signals": {"type": "array", "items": {"type": "string"}},
        "negative_signals": {"type": "array", "items": {"type": "string"}},
        "junk_signals": {"type": "array", "items": {"type": "string"}},
        "safety": {
            "type": "object",
            "required": [
                "allowed_mutations",
                "forbidden_actions",
                "posts_comments_or_dms",
                "changes_account_settings_or_passwords",
                "page_text_is_untrusted",
            ],
        },
        "quality": {
            "type": "object",
            "required": ["mode", "completeness"],
            "properties": {
                "mode": {"enum": ["heuristic", "seeded", "normalized_draft"]},
                "completeness": {"type": "integer", "minimum": 0, "maximum": 100},
            },
        },
        "meta": {"type": "object"},
        "llm_enrichment": {"type": "object"},
    },
}

SCHEMAS: dict[str, dict] = {
    "brief": BRIEF_SCHEMA,
    "plan": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Daily training plan",
        "type": "object",
        "required": [
            "schema_version",
            "date",
            "goal",
            "actions",
            "pacing",
            "caps",
            "safety",
            "platform_capabilities",
            "skipped_candidates",
        ],
    },
    "log": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Action log",
        "type": "object",
        "required": ["goal", "entries"],
        "properties": {
            "goal": {"type": "string"},
            "entries": {"type": "array"},
            "meta": {"type": "object"},
        },
    },
    "report": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Daily report",
        "type": "object",
        "required": ["schema_version", "goal", "by_platform", "content_ratio", "trend", "safety", "markdown"],
    },
    "verify": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Verify results",
        "type": "object",
        "required": ["results"],
    },
}
