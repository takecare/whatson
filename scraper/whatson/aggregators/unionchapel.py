from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from datetime import date, datetime, time
from typing import Any

from bs4 import BeautifulSoup

from whatson.aggregators.base import BaseAggregator, find_dicts, nuxt_data, text_of
from whatson.http import FetchError
from whatson.models import Event
from whatson.parsing import at, parse_time
from whatson.registry import register

log = logging.getLogger(__name__)

BASE = "https://unionchapel.org.uk/venue/whats-on"
ASSETS = "https://unionchapel.pazaz.studio/assets"
# No categories in the data, so tag from the title. Music unless it says otherwise.
KEYWORDS = [
    (re.compile(r"\b(comedy|comedian|stand[- ]?up)\b", re.I), ["Comedy"]),
    (re.compile(r"\bguided tour\b", re.I), ["Tours"]),
    (re.compile(r"\b(gong bath|meditation|yoga|workshop|class)\b", re.I), ["Workshop"]),
    (
        re.compile(r"\b(organ|choir|carols?|requiem|orchestra|quartet)\b", re.I),
        ["Classical", "Music"],
    ),
]
# "Start 7pm" if given, else "Doors 7pm".
_START = re.compile(r"\bstart[s]?\s+([0-9][0-9.:]*\s*(?:am|pm)?)", re.I)
_DOORS = re.compile(r"\bdoors\s+([0-9][0-9.:]*\s*(?:am|pm)?)", re.I)
_SOLD_OUT = re.compile(r"sold[ -]?out", re.I)
# The description opens with how to book ("click BOOK NOW button above").
_BOILERPLATE = re.compile(
    r"book now|button above|tickets to this event|presents:?$|scroll down|pre-show meal", re.I
)


@register
class UnionChapel(BaseAggregator):
    """A Nuxt site: the What's On page embeds every upcoming event as data (name, dates,
    strapline such as "AEG Presents" or "SOLD-OUT", image and booking link). Each
    event's page adds the times ("Doors 7pm") and room, and a description."""

    venue_id = "unionchapel"

    def fetch_events(self) -> Iterator[Event]:
        data = nuxt_data(self.http.get_text(self.venue.url))
        if data is None:
            raise ValueError("no event data in the page")
        seen: set[str] = set()
        for item in find_dicts(data, "slug", "name", "start_date"):
            if item["slug"] in seen or not item.get("start_date"):
                continue
            seen.add(item["slug"])
            event = self._event(item)
            if event:
                yield event

    def _event(self, item: dict[str, Any]) -> Event | None:
        title = (item.get("name") or "").strip()
        try:
            first = date.fromisoformat(item["start_date"][:10])
            last = date.fromisoformat((item.get("end_date") or item["start_date"])[:10])
        except ValueError:
            return None
        if not title:
            return None
        url = f"{BASE}/{item['slug']}"
        start_time, space, summary = self._details(url)
        tags: list[str] = []
        for pattern, keyword_tags in KEYWORDS:
            if pattern.search(title):
                tags += [t for t in keyword_tags if t not in tags]
        tags = tags or ["Music"]
        strapline = item.get("strapline") or ""
        image = item.get("image_thumbnail")
        if isinstance(image, dict):
            image = image.get("id")
        start: date | datetime = at(first, start_time) if last == first else first
        return self.event(
            title=title,
            url=url,
            booking_url=item.get("booking_url") or None,
            category=tags[0],
            tags=tags,
            start=start,
            end=last if last > first else None,
            space=space,
            sold_out=bool(_SOLD_OUT.search(strapline)),
            image_url=f"{ASSETS}/{image}?width=800&format=webp" if image else None,
            summary=summary,
        )

    def _details(self, url: str) -> tuple[time | None, str | None, str | None]:
        """(start time, room, summary) from the event's page, as far as it gives them."""
        try:
            data = nuxt_data(self.http.get_text(url))
        except FetchError as e:
            log.warning("unionchapel: no details for %s: %s", url, e)
            return None, None, None
        found = find_dicts(data, "when", "content")
        if not found:
            return None, None, None
        event = found[0]
        when = text_of(BeautifulSoup(event.get("when") or "", "lxml"))
        m = _START.search(when) or _DOORS.search(when)
        where = text_of(BeautifulSoup(event.get("where") or "", "lxml")) or None
        paragraphs = [
            text_of(p) for p in BeautifulSoup(event.get("content") or "", "lxml").select("p, h4")
        ]
        body = [p for p in paragraphs if p and not _BOILERPLATE.search(p)]
        return (parse_time(m.group(1)) if m else None), where, (body[0] if body else None)
