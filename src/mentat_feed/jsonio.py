"""JSON envelopes shared by the CLI and the MCP server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from mentat_feed.safety import ValidationError


def envelope(command: str, data: Any) -> dict:
    return {"ok": True, "command": command, "data": data}


def error_envelope(command: str | None, code: str, message: str) -> dict:
    return {
        "ok": False,
        "command": command,
        "error": {"code": code, "message": message},
    }


def dumps(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def load_json(path: str) -> Any:
    if path == "-":
        raw = sys.stdin.read()
        label = "stdin"
    else:
        file = Path(path)
        if not file.is_file():
            raise ValidationError(f"file not found: {path}")
        raw = file.read_text(encoding="utf-8")
        label = path
    if not raw.strip():
        raise ValidationError(f"empty JSON input: {label}")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"invalid JSON in {label}: {exc}") from exc


def unwrap(data: Any) -> Any:
    """Accept either a raw document or a mentat_feed success envelope."""
    if isinstance(data, dict) and data.get("ok") is True and "data" in data:
        return data["data"]
    return data
