from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import date
from typing import Any, ClassVar

from bs4 import BeautifulSoup

from whatson.http import Fetcher
from whatson.models import Event, Venue


class BaseAggregator(ABC):
    """Collects the events of one venue.

    Subclasses set ``venue_id`` (matching an entry in venues.yaml), are registered with
    ``@register``, and implement ``fetch_events``. All network access goes through
    ``self.http`` so tests can replay saved pages.
    """

    venue_id: ClassVar[str]
    min_interval: ClassVar[float | None] = None
    """Seconds between requests to this venue's site, for sites that rate-limit."""

    def __init__(self, venue: Venue, http: Fetcher, today: date | None = None) -> None:
        self.venue = venue
        self.http = http
        self.today = today or date.today()
        throttle = getattr(http, "throttle", None)
        if self.min_interval and throttle:
            throttle(venue.url, self.min_interval)

    @abstractmethod
    def fetch_events(self) -> Iterable[Event]: ...

    # Helpers shared by aggregators -------------------------------------------------

    def event(self, **fields: Any) -> Event:
        """Build an Event for this venue."""
        return Event(venue_id=self.venue.id, **fields)

    def get_html(self, url: str, params: dict[str, Any] | None = None) -> BeautifulSoup:
        return BeautifulSoup(self.http.get_text(url, params), "lxml")

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        return self.http.get_json(url, params)

    @staticmethod
    def json_ld(soup: BeautifulSoup, type_: str | None = "Event") -> list[dict[str, Any]]:
        """schema.org objects of ``type_`` embedded as JSON-LD, if the page has any.
        With ``type_=None``, every object whose type ends in "Event" (MusicEvent, ...)."""
        found: list[dict[str, Any]] = []

        def walk(node: Any) -> None:
            if isinstance(node, list):
                for n in node:
                    walk(n)
            elif isinstance(node, dict):
                t = node.get("@type")
                types = t if isinstance(t, list) else [t]
                if any(
                    isinstance(x, str) and (x == type_ if type_ else x.endswith("Event"))
                    for x in types
                ):
                    found.append(node)
                walk(node.get("@graph"))

        for tag in soup.find_all("script", type="application/ld+json"):
            try:
                walk(json.loads(tag.string or ""))
            except json.JSONDecodeError:
                continue
        return found


def text_of(node: Any) -> str:
    """Whitespace-normalised text of a BeautifulSoup node (empty string for None)."""
    return " ".join(node.get_text(" ").split()) if node is not None else ""


def image_src(img: Any) -> str | None:
    """The real URL of an <img>, looking past lazy-loading placeholders
    (data-lazy-src, data-src) and data: URIs."""
    if img is None:
        return None
    for attr in ("data-lazy-src", "data-src", "src"):
        value = img.get(attr)
        if value and not value.startswith("data:"):
            return value
    return None


def largest(srcset: str) -> str | None:
    """The widest candidate in an ``srcset`` ("url 480w, url 960w")."""
    candidates = []
    for part in srcset.split(","):
        url, _, width = part.strip().rpartition(" ")
        if url and width.endswith("w") and width[:-1].isdigit():
            candidates.append((int(width[:-1]), url))
    return max(candidates)[1] if candidates else None


_NEXT_FLIGHT = re.compile(r"self\.__next_f\.push\(\[1,(\".*?\")\]\)</script>", re.S)


def next_data(html: str, key: str) -> Any:
    """The first object in a Next.js app-router page's streamed data that starts with
    ``key`` (e.g. '{"events":['), or None. The page streams its data as string chunks
    in ``self.__next_f.push([1, "..."])`` scripts."""
    flight = "".join(json.loads(chunk) for chunk in _NEXT_FLIGHT.findall(html))
    at = flight.find(key)
    if at < 0:
        return None
    return json.JSONDecoder().raw_decode(flight, at)[0]


_NUXT_DATA = re.compile(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', re.S)
# Wrappers Nuxt puts around reactive values: ["Reactive", index].
_NUXT_WRAPPERS = {"Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef"}


def nuxt_data(html: str) -> Any:
    """The data a Nuxt 3 page embeds in its __NUXT_DATA__ script, decoded, or None.
    Nuxt stores it as one flat list in which values point at other entries by index."""
    m = _NUXT_DATA.search(html)
    if not m:
        return None
    flat = json.loads(m.group(1))
    memo: dict[int, Any] = {}

    def get(i: int) -> Any:
        if i in memo:
            return memo[i]
        v = flat[i]
        if isinstance(v, dict):
            out: dict[str, Any] = {}
            memo[i] = out  # before recursing: entries can refer back
            out.update({k: get(x) if isinstance(x, int) else x for k, x in v.items()})
            return out
        if isinstance(v, list) and v and isinstance(v[0], str) and v[0] in _NUXT_WRAPPERS:
            result = get(v[1]) if len(v) > 1 else None
        elif isinstance(v, list) and v and v[0] in ("Set", "Date"):
            result = v[1] if v[0] == "Date" else [get(x) for x in v[1:]]
        elif isinstance(v, list):
            result = [get(x) if isinstance(x, int) else x for x in v]
        else:
            result = v
        memo[i] = result
        return result

    return get(0)


def find_dicts(data: Any, *keys: str) -> list[dict[str, Any]]:
    """Every dict in ``data`` (however nested) that has all ``keys``."""
    found: list[dict[str, Any]] = []
    seen: set[int] = set()

    def walk(node: Any) -> None:
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, dict):
            if all(k in node for k in keys):
                found.append(node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    return found
