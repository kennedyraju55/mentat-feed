"""Turn a learning goal into a Focus Brief.

Deterministic pieces live here: schema, dedupe, safety, and the ordered path.
An optional draft from an LLM is normalized. It cannot widen the safety rules.
"""

from __future__ import annotations

from typing import Any

from mentat_feed.platforms import NON_FEED_PLATFORMS, PLATFORMS, PlatformSpec
from mentat_feed.safety import (
    ValidationError,
    reject_forbidden_tree,
    safety_block,
)
from mentat_feed.schema import validate_brief
from mentat_feed.textutil import STOPWORDS, applicable, content_phrase, dedupe, normalize, slugify, tokens

DEFAULT_JUNK = [
    "passive income",
    "get rich",
    "make money fast",
    "dm me",
    "link in bio",
    "buy my course",
    "limited spots",
    "you won't believe",
    "crypto airdrop",
    "giveaway",
    "drop a comment",
]

DEFAULT_NEGATIVE = [
    "recipe",
    "celebrity gossip",
    "sports highlights",
    "makeup tutorial",
    "travel vlog",
    "gaming highlights",
]

_QUERY_SUFFIX = {
    "youtube": ("explained", "talk", "lecture"),
    "instagram": ("explained", "carousel", "how it works"),
}

_MAX_GOAL = 500


def build_brief(
    goal: str,
    seeds: dict | None = None,
    draft: dict | None = None,
    platforms: dict[str, PlatformSpec] | None = None,
) -> dict:
    registry = platforms if platforms is not None else PLATFORMS
    if draft is not None:
        if not isinstance(draft, dict):
            raise ValidationError("draft must be a JSON object")
        reject_forbidden_tree(draft)
        if not goal and isinstance(draft.get("goal"), str):
            goal = draft["goal"]

    if (
        draft
        and goal
        and isinstance(draft.get("goal"), str)
        and content_phrase(draft["goal"]) != content_phrase(goal)
        and normalize(draft["goal"]) != normalize(goal)
    ):
        raise ValidationError("draft goal does not match --goal")

    phrase = _require_goal(goal)
    resources = _resources(seeds, registry)
    concepts = _concepts(phrase, resources)
    learn_first = _learn_first(phrase, concepts, resources)
    mode = _mode(resources, draft)

    if draft:
        concepts = _merge_concepts(concepts, draft.get("core_concepts") or [])
        learn_first = _merge_learn_first(learn_first, draft.get("learn_first") or [])

    positive = _positive(phrase, concepts, resources)
    negative = applicable(DEFAULT_NEGATIVE, phrase)
    junk = applicable(DEFAULT_JUNK, phrase)
    if draft:
        positive = dedupe(positive + _str_list(draft.get("positive_signals")))
        negative = dedupe(negative + _str_list(draft.get("negative_signals")))
        junk = dedupe(junk + _str_list(draft.get("junk_signals")))

    platform_block = _platforms(phrase, learn_first, resources, registry)
    if draft:
        _merge_platform_draft(platform_block, draft.get("platforms") or {}, registry)

    summary = _summary(phrase)
    draft_summary = draft.get("summary") if isinstance(draft, dict) else None
    if isinstance(draft_summary, str) and draft_summary.strip():
        summary = " ".join(draft_summary.split())

    meta = _meta(seeds)
    if draft and isinstance(draft.get("meta"), dict) and not meta:
        meta = {
            key: draft["meta"][key]
            for key in ("example", "disclaimer", "real_run", "anonymized")
            if key in draft["meta"]
        }

    brief = {
        "schema_version": "1.0",
        "goal": " ".join(goal.split()),
        "goal_slug": slugify(phrase),
        "summary": summary,
        "core_concepts": concepts,
        "learn_first": learn_first,
        "platforms": platform_block,
        "positive_signals": positive,
        "negative_signals": negative,
        "junk_signals": junk,
        "safety": safety_block(),
        "quality": {
            "mode": mode,
            "completeness": 0,
            "notes": _quality_notes(mode, resources),
        },
        "meta": meta,
    }
    brief["quality"]["completeness"] = _completeness(brief, mode)
    validate_brief(brief)
    return brief


def _require_goal(goal: str) -> str:
    if not isinstance(goal, str):
        raise ValidationError("goal must be a string")
    compact = " ".join(goal.split())
    if not compact:
        raise ValidationError("goal is empty")
    if len(compact) > _MAX_GOAL:
        raise ValidationError(f"goal is longer than {_MAX_GOAL} characters")
    content = [tok for tok in tokens(compact) if tok not in STOPWORDS]
    if not content:
        raise ValidationError("goal needs a topic beyond words like 'learn' or 'the'")
    return content_phrase(compact)


def _resources(seeds: dict | None, registry: dict[str, PlatformSpec]) -> list[dict]:
    if seeds is None:
        return []
    if not isinstance(seeds, dict):
        raise ValidationError("seeds must be a JSON object")
    rows = seeds.get("resources") or []
    if not isinstance(rows, list):
        raise ValidationError("seeds.resources must be a list")
    cleaned: list[dict] = []
    for row in rows:
        if not isinstance(row, dict) or not str(row.get("title") or "").strip():
            raise ValidationError("each seed resource needs a title")
        platform = str(row.get("platform") or "web").strip().lower()
        known = set(registry) | set(NON_FEED_PLATFORMS)
        if platform not in known:
            raise ValidationError(
                f"seed platform {platform!r} is not registered and is not a study link. "
                "Use youtube, instagram, web, or article, or register the platform."
            )
        urls = row.get("urls") or row.get("url") or []
        if isinstance(urls, str):
            urls = [urls]
        if not isinstance(urls, list) or not all(isinstance(url, str) for url in urls):
            raise ValidationError(f"resource {row.get('title')!r} has invalid urls")
        concepts = []
        for concept in row.get("concepts") or []:
            if isinstance(concept, str):
                concepts.append({"name": concept, "keywords": [concept], "summary": ""})
            elif isinstance(concept, dict) and concept.get("name"):
                keywords = concept.get("keywords") or [concept["name"]]
                concepts.append(
                    {
                        "name": str(concept["name"]),
                        "keywords": [str(k) for k in keywords if str(k).strip()],
                        "summary": str(concept.get("summary") or ""),
                    }
                )
        cleaned.append(
            {
                "id": slugify(str(row.get("id") or row["title"])),
                "title": " ".join(str(row["title"]).split()),
                "creator": str(row.get("creator") or "").strip(),
                "platform": platform,
                "urls": urls,
                "why": str(row.get("why") or "").strip(),
                "learn_order": int(row.get("learn_order") or len(cleaned) + 1),
                "concepts": concepts,
            }
        )
    cleaned.sort(key=lambda row: (row["learn_order"], row["id"]))
    return cleaned


def _concepts(phrase: str, resources: list[dict]) -> list[dict]:
    rows: list[dict] = [
        {
            "id": slugify(phrase),
            "name": phrase,
            "summary": f"The topic to train the feed toward: {phrase}.",
            "keywords": dedupe([phrase, *tokens(phrase)]),
        }
    ]
    seen = {rows[0]["id"]}
    for resource in resources:
        for concept in resource["concepts"]:
            cid = slugify(concept["name"])
            if cid in seen:
                existing = next(row for row in rows if row["id"] == cid)
                existing["keywords"] = dedupe(existing["keywords"] + concept["keywords"])
                continue
            seen.add(cid)
            rows.append(
                {
                    "id": cid,
                    "name": concept["name"],
                    "summary": concept["summary"] or f"A concept inside {phrase}, from {resource['title']}.",
                    "keywords": dedupe([concept["name"], *concept["keywords"]]),
                }
            )
    phrase_tokens = [tok for tok in tokens(phrase) if tok not in {"learn"} and len(tok) > 2]
    if len(phrase_tokens) >= 2:
        for left, right in zip(phrase_tokens, phrase_tokens[1:]):
            name = f"{left} {right}"
            cid = slugify(name)
            if cid in seen or cid == rows[0]["id"]:
                continue
            seen.add(cid)
            rows.append(
                {
                    "id": cid,
                    "name": name,
                    "summary": f"Part of the goal phrase '{phrase}'.",
                    "keywords": [name, left, right],
                }
            )
    return rows


def _learn_first(phrase: str, concepts: list[dict], resources: list[dict]) -> list[dict]:
    if not resources:
        root = concepts[0]["id"]
        return [
            {
                "order": 1,
                "title": f"Vocabulary of {phrase}",
                "concept_id": root,
                "why": "Name the core terms before liking posts that only sound related.",
                "platform": "web",
                "creator": "",
                "urls": [],
                "watch_url": None,
            },
            {
                "order": 2,
                "title": f"One canonical explanation of {phrase}",
                "concept_id": root,
                "why": "Save a single substantial explanation and use its language as the positive signal.",
                "platform": "web",
                "creator": "",
                "urls": [],
                "watch_url": None,
            },
            {
                "order": 3,
                "title": f"Practice on posts that teach {phrase}",
                "concept_id": root,
                "why": "Like and save only items that use the vocabulary. Leave the rest alone.",
                "platform": "web",
                "creator": "",
                "urls": [],
                "watch_url": None,
            },
        ]
    steps = []
    for index, resource in enumerate(resources, start=1):
        concept_id = slugify(resource["concepts"][0]["name"]) if resource["concepts"] else slugify(phrase)
        steps.append(
            {
                "order": index,
                "title": resource["title"],
                "concept_id": concept_id,
                "why": resource["why"] or f"A public resource on {phrase}.",
                "platform": resource["platform"],
                "creator": resource["creator"],
                "urls": list(resource["urls"]),
                "watch_url": _youtube_url(resource["urls"]),
            }
        )
    return steps


def _platforms(
    phrase: str,
    learn_first: list[dict],
    resources: list[dict],
    registry: dict[str, PlatformSpec],
) -> dict:
    block: dict[str, dict] = {}
    for platform_id in sorted(registry):
        queries = [phrase, f"{phrase} explained"]
        for suffix in _QUERY_SUFFIX.get(platform_id, ("explained",)):
            queries.append(f"{phrase} {suffix}")
        for step in learn_first:
            if step["title"] and step["platform"] in {platform_id, "web", "article"}:
                queries.append(step["title"])
        candidates = []
        for resource in resources:
            if resource["platform"] != platform_id:
                continue
            candidates.append(
                {
                    "name": resource["creator"] or resource["title"],
                    "platform": platform_id,
                    "creator": resource["creator"],
                    "title": resource["title"],
                    "url": resource["urls"][0] if resource["urls"] else "",
                    "why": resource["why"],
                    "status": "unverified",
                }
            )
        block[platform_id] = {
            "search_queries": dedupe(queries)[:12],
            "candidates": _dedupe_candidates(candidates),
        }
    return block


def _merge_platform_draft(block: dict, draft_platforms: object, registry: dict[str, PlatformSpec]) -> None:
    if not isinstance(draft_platforms, dict):
        raise ValidationError("draft.platforms must be an object")
    for platform_id, payload in draft_platforms.items():
        if platform_id not in registry:
            raise ValidationError(
                f"draft platform {platform_id!r} is not registered. "
                "Add it to the capability matrix before putting it in a brief."
            )
        if not isinstance(payload, dict):
            raise ValidationError(f"draft.platforms.{platform_id} must be an object")
        current = block.setdefault(platform_id, {"search_queries": [], "candidates": []})
        current["search_queries"] = dedupe(
            current["search_queries"] + _str_list(payload.get("search_queries"))
        )[:12]
        extra = []
        for candidate in payload.get("candidates") or []:
            if not isinstance(candidate, dict) or not candidate.get("name"):
                continue
            extra.append(
                {
                    "name": str(candidate.get("name")),
                    "platform": platform_id,
                    "creator": str(candidate.get("creator") or candidate.get("name")),
                    "title": str(candidate.get("title") or ""),
                    "url": str(candidate.get("url") or ""),
                    "why": str(candidate.get("why") or ""),
                    "status": "unverified",
                }
            )
        current["candidates"] = _dedupe_candidates(current["candidates"] + extra)


def _dedupe_candidates(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for row in rows:
        key = normalize(row.get("url") or "") or normalize(f"{row.get('platform')} {row.get('name')}")
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def _positive(phrase: str, concepts: list[dict], resources: list[dict]) -> list[str]:
    signals = [phrase]
    for concept in concepts:
        signals.append(concept["name"])
        signals.extend(concept["keywords"])
    kept = []
    for signal in dedupe(signals):
        parts = tokens(signal)
        if not parts:
            continue
        if len(parts) == 1 and (parts[0] in {"learn"} or len(parts[0]) < 3):
            continue
        kept.append(signal)
    return kept


def _summary(phrase: str) -> str:
    return (
        f"Train the feed to teach {phrase}. "
        "Start with the learn-first path, reinforce posts that use that vocabulary, "
        "and skip scams and unrelated entertainment."
    )


def _mode(resources: list[dict], draft: dict | None) -> str:
    if draft and resources:
        return "seeded"
    if draft:
        return "normalized_draft"
    if resources:
        return "seeded"
    return "heuristic"


def _quality_notes(mode: str, resources: list[dict]) -> str:
    if mode == "heuristic":
        return (
            "Built from the goal text only. Search, then verify real accounts before any follow. "
            "An LLM draft can be merged with `mentat_feed brief --draft`."
        )
    if resources and mode == "seeded":
        return (
            f"Seeded with {len(resources)} public resources. "
            "Candidates are unverified. Confirm each profile loads before follow or subscribe."
        )
    return "Normalized from a draft. Safety fields were replaced with the canonical block. Queries and concepts were deduped."


def _completeness(brief: dict, mode: str) -> int:
    score = 20
    concepts = brief["core_concepts"]
    score += 20 if len(concepts) >= 4 else 10 if concepts else 0
    platforms = brief["platforms"]
    if all(len(platforms[name]["search_queries"]) >= 3 for name in ("youtube", "instagram") if name in platforms):
        score += 15
    if len(brief["learn_first"]) >= 3:
        score += 15
    if brief["positive_signals"] and brief["negative_signals"] and brief["junk_signals"]:
        score += 15
    if any(block["candidates"] for block in platforms.values()):
        score += 15
    if mode == "seeded":
        score += 10
    return min(100, score)


def _meta(seeds: dict | None) -> dict:
    if not isinstance(seeds, dict):
        return {}
    raw = seeds.get("meta")
    if not isinstance(raw, dict):
        return {}
    kept = {}
    for key in ("example", "disclaimer", "real_run", "anonymized", "synthetic"):
        if key in raw:
            kept[key] = raw[key]
    return kept


def _merge_concepts(base: list[dict], extra: list) -> list[dict]:
    rows = list(base)
    seen = {row["id"] for row in rows}
    for concept in extra:
        if isinstance(concept, str):
            concept = {"name": concept, "keywords": [concept], "summary": ""}
        if not isinstance(concept, dict) or not concept.get("name"):
            continue
        cid = slugify(str(concept["name"]))
        keywords = [str(k) for k in (concept.get("keywords") or [concept["name"]])]
        if cid in seen:
            current = next(row for row in rows if row["id"] == cid)
            current["keywords"] = dedupe(current["keywords"] + keywords)
            continue
        seen.add(cid)
        rows.append(
            {
                "id": cid,
                "name": str(concept["name"]),
                "summary": str(concept.get("summary") or ""),
                "keywords": dedupe(keywords),
            }
        )
    return rows


def _merge_learn_first(base: list[dict], extra: list) -> list[dict]:
    if not extra:
        return base
    rows = list(base)
    seen = {normalize(row["title"]) for row in rows}
    for step in extra:
        if not isinstance(step, dict) or not step.get("title"):
            continue
        title = " ".join(str(step["title"]).split())
        if normalize(title) in seen:
            continue
        seen.add(normalize(title))
        urls = step.get("urls") or []
        if isinstance(urls, str):
            urls = [urls]
        rows.append(
            {
                "order": len(rows) + 1,
                "title": title,
                "concept_id": slugify(str(step.get("concept_id") or title)),
                "why": str(step.get("why") or ""),
                "platform": str(step.get("platform") or "web"),
                "creator": str(step.get("creator") or ""),
                "urls": [str(url) for url in urls],
                "watch_url": _youtube_url([str(url) for url in urls]),
            }
        )
    for index, row in enumerate(rows, start=1):
        row["order"] = index
    return rows


def _str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError("expected a list of strings")
    return [str(item) for item in value if str(item).strip()]


def _youtube_url(urls: list[str]) -> str | None:
    for url in urls:
        if "youtube.com/watch" in url or "youtu.be/" in url:
            return url
    return None
