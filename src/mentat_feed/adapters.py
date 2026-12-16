"""Metadata sources for ``verify``.

The bundled adapter reads a JSON file the agent already has. Live network
adapters are a plug-in point, not a scraper. Nothing in this package logs
in, stores cookies, or fetches a logged-in feed.
"""

from __future__ import annotations

from typing import Protocol

from mentat_feed.jsonio import load_json
from mentat_feed.safety import AdapterNotConfigured


class MetadataSource(Protocol):
    name: str

    def load(self, location: str) -> dict:
        """Return candidate metadata. ``location`` is a path or an adapter key."""


class JsonFileSource:
    name = "json-file"

    def load(self, location: str) -> dict:
        data = load_json(location)
        if not isinstance(data, dict):
            raise AdapterNotConfigured("candidate metadata JSON must be an object")
        return data


class LiveSource:
    """Placeholder for an API the user is allowed to call.

    Implement ``MetadataSource`` in your own module and pass metadata in.
    Do not scrape a logged-in browser from this library.
    """

    name = "live"

    def load(self, location: str) -> dict:
        raise AdapterNotConfigured(
            "No live adapter is bundled. Pass candidate metadata as JSON "
            f"(source json-file). Location {location!r} was not fetched. "
            "A future adapter must be something the account owner authorized. "
            "This package does not scrape feeds or reuse session cookies."
        )


SOURCES: dict[str, MetadataSource] = {
    "json-file": JsonFileSource(),
    "live": LiveSource(),
}


def get_source(name: str) -> MetadataSource:
    try:
        return SOURCES[name]
    except KeyError as exc:
        known = ", ".join(sorted(SOURCES))
        raise AdapterNotConfigured(
            f"unknown metadata source {name!r}. Known sources: {known}."
        ) from exc
