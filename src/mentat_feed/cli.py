"""Command line for Mentat. Every command prints JSON."""

from __future__ import annotations

import argparse
import sys
import traceback
from datetime import datetime, timezone
from typing import Any

from mentat_feed import __version__
from mentat_feed.adapters import get_source
from mentat_feed.brief import build_brief
from mentat_feed.classify import classify_items
from mentat_feed.jsonio import dumps, envelope, error_envelope, load_json, unwrap
from mentat_feed.mcp_server import serve
from mentat_feed.plan import build_plan
from mentat_feed.platforms import capability_matrix
from mentat_feed.prompts import brief_prompt
from mentat_feed.report import build_report
from mentat_feed.safety import (
    HARD_CAPS,
    PACING_DEFAULTS,
    MentatError,
    ValidationError,
    decide_stop,
    safety_block,
)
from mentat_feed.schema import SCHEMAS, schema_document
from mentat_feed.verify import verify_candidates

_EXACT_FLAGS = {
    "like": "--max-like",
    "save": "--max-save",
    "follow": "--max-follow",
    "subscribe": "--max-subscribe",
    "watch_later": "--max-watch-later",
    "not_interested": "--max-not-interested",
    "unfollow": "--max-unfollow",
    "search": "--max-search",
    "watch": "--max-watch",
}


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    command = args.command
    try:
        if command == "serve":
            serve()
            return 0
        data = _run(args)
    except MentatError as exc:
        sys.stdout.write(dumps(error_envelope(command, exc.code, str(exc))))
        return 2
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc(file=sys.stderr)
        sys.stdout.write(dumps(error_envelope(command, "internal_error", str(exc))))
        return 1
    sys.stdout.write(dumps(envelope(command, data)))
    return 0


def _run(args: argparse.Namespace) -> Any:
    command = args.command
    if command == "brief":
        seeds = _optional_json(args.seeds)
        draft = _optional_json(args.draft)
        return build_brief(args.goal or "", seeds=seeds, draft=draft)
    if command == "verify":
        source = get_source(args.source)
        metadata = source.load(args.candidates or "")
        if not isinstance(metadata, dict):
            raise ValidationError("candidate metadata must be a JSON object")
        return verify_candidates(_object(_optional_json(args.brief), "brief"), metadata)
    if command == "plan":
        return build_plan(
            _object(_optional_json(args.brief), "brief"),
            verified=_optional_json(args.verified),
            classified=_optional_json(args.classified),
            date=args.date,
            seed=args.seed,
            day_index=args.day_index,
            exact=_exact(args),
        )
    if command == "classify":
        payload = unwrap(_optional_json(args.items))
        items = _as_items(payload)
        labels = _optional_json(args.llm_labels)
        return classify_items(_object(_optional_json(args.brief), "brief"), items, llm_labels=labels)
    if command == "report":
        return build_report(_object(_optional_json(args.log), "log"), history=_optional_json(args.history))
    if command == "gate":
        return decide_stop(_gate_event(args))
    if command == "prompt":
        if args.name != "brief":
            raise ValidationError("known prompts: brief")
        goal = args.goal or ""
        if not goal.strip():
            raise ValidationError("prompt brief needs --goal")
        return {"name": "focus-brief", "goal": goal, "prompt": brief_prompt(goal)}
    if command == "capabilities":
        return {
            "product": "Mentat",
            "command": "mentat",
            "package": "mentat_feed",
            "distribution": "mentat-feed",
            "tagline": "Train your mind through your feed.",
            "platforms": capability_matrix(),
            "safety": safety_block(),
            "hard_caps": dict(HARD_CAPS),
            "pacing": {
                "jitter": PACING_DEFAULTS["jitter"],
                "session_minutes_max": PACING_DEFAULTS["session_minutes_max"],
                "watch_before_like_seconds": PACING_DEFAULTS["watch_before_like_seconds"],
                "by_platform": PACING_DEFAULTS["by_platform"],
                "stop_on": list(PACING_DEFAULTS["stop_on"]),
                "on_stop": PACING_DEFAULTS["on_stop"],
            },
        }
    if command == "schema":
        if args.name:
            return schema_document(args.name)
        return {"schemas": sorted(SCHEMAS)}
    raise ValidationError(f"unknown command {command}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mentat",
        description=(
            "Mentat: train your mind through your feed. "
            "A feed focus trainer. Never posts, comments, sends DMs, or changes "
            "settings or passwords."
        ),
    )
    parser.add_argument("--version", action="version", version=f"mentat {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    brief = sub.add_parser("brief", help="build a Focus Brief from a goal")
    brief.add_argument("--goal", default="")
    brief.add_argument("--seeds", help="JSON file of public resources")
    brief.add_argument("--draft", help="JSON draft to validate and dedupe")

    verify = sub.add_parser("verify", help="score candidate accounts against a brief")
    verify.add_argument("--brief", required=True)
    verify.add_argument("--candidates", help="JSON metadata file")
    verify.add_argument("--source", default="json-file", choices=["json-file", "live"])

    plan = sub.add_parser("plan", help="build a daily training plan")
    plan.add_argument("--brief", required=True)
    plan.add_argument("--verified")
    plan.add_argument("--classified")
    plan.add_argument("--date", default=_today())
    plan.add_argument("--seed", type=int, default=0)
    plan.add_argument("--day-index", type=int, default=0)
    for action, flag in _EXACT_FLAGS.items():
        plan.add_argument(flag, dest=f"max_{action}", type=int)

    classify = sub.add_parser("classify", help="label feed items")
    classify.add_argument("--brief", required=True)
    classify.add_argument("--items", required=True)
    classify.add_argument("--llm-labels")

    report = sub.add_parser("report", help="summarize an action log")
    report.add_argument("--log", required=True)
    report.add_argument("--history")

    gate = sub.add_parser("gate", help="decide whether a session must stop")
    gate.add_argument("--event", help="JSON object with structured stop fields")
    gate.add_argument("--http-status", type=int)
    gate.add_argument("--blocker")

    prompt = sub.add_parser("prompt", help="print an enrichment prompt")
    prompt.add_argument("name")
    prompt.add_argument("--goal", default="")

    sub.add_parser("capabilities", help="show the platform matrix and safety rules")

    schema = sub.add_parser("schema", help="print a JSON schema")
    schema.add_argument("name", nargs="?")

    sub.add_parser("serve", help="run the MCP server on stdio")
    return parser


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _optional_json(path: str | None) -> Any:
    if not path:
        return None
    return unwrap(load_json(path))


def _object(data: Any, label: str) -> dict:
    if not isinstance(data, dict):
        raise ValidationError(f"{label} must be a JSON object")
    return data


def _as_items(data: Any) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    if isinstance(data, dict) and (data.get("title") or data.get("caption")):
        return [data]
    raise ValidationError("items must be a list or an object with an items list")


def _exact(args: argparse.Namespace) -> dict | None:
    exact = {}
    for action in _EXACT_FLAGS:
        value = getattr(args, f"max_{action}")
        if value is not None:
            exact[action] = value
    return exact or None


def _gate_event(args: argparse.Namespace) -> dict:
    event: dict = {}
    if args.event:
        loaded = _optional_json(args.event)
        if not isinstance(loaded, dict):
            raise ValidationError("gate --event must be a JSON object")
        event.update(loaded)
    if args.http_status is not None:
        event["http_status"] = args.http_status
    if args.blocker:
        event["blocker"] = args.blocker
    if not event:
        raise ValidationError("gate needs --http-status, --blocker, or --event")
    return event
