from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from datetime import date, datetime

from bs4 import BeautifulSoup

from whatson.aggregators.base import BaseAggregator, image_src, text_of
from whatson.http import FetchError
from whatson.models import Event
from whatson.parsing import at, parse_time
from whatson.registry import register

log = logging.getLogger(__name__)

# Genres (from the event page's "event-genre-…" classes) that aren't plain music.
NOT_MUSIC = {"educational": "Talks", "standup": "Comedy", "comedy": "Comedy", "musical": "Theatre"}
CLUB = {
    "house",
    "techno",
    "tech-house",
    "melodictechno",
    "drumnbass",
    "jungle",
    "garage",
    "bass",
    "edm",
}
SPACES = {
    "earth-theatre": "EartH Theatre",
    "earth-hall": "EartH Hall",
    "earth-kitchen": "EartH Kitchen",
}
_FESTIVAL = re.compile(r"\bfestival\b", re.I)


@register
class EartH(BaseAggregator):
    """EartH (Evolutionary Arts Hackney). One listing page of every event: date, door
    and curfew times ("19:30 - 23:00"), title, blurb and image. Each event's page adds
    its genres and space (as classes) and the DICE ticket link."""

    venue_id = "earthackney"

    def fetch_events(self) -> Iterator[Event]:
        for item in self.get_html(self.venue.url).select(".list--events__item"):
            link = item.select_one(".list--events__item__image a[href], a[href*='/events/']")
            stamp = item.select_one("time[datetime]")
            title = text_of(item.select_one(".list--events__item__title"))
            if not link or not stamp or not title:
                continue
            try:
                day = date.fromisoformat(stamp["datetime"][:10])
            except ValueError:
                continue
            start = at(day, parse_time(text_of(item.select_one("time.time"))))
            genres, space, booking = self._details(link["href"])
            tags: list[str] = []
            for g in genres:
                tag = NOT_MUSIC.get(g)
                if tag and tag not in tags:
                    tags.append(tag)
            if genres and set(genres) - set(NOT_MUSIC):
                tags.append("Music")
                if "jazz" in genres:
                    tags.append("Jazz")
                if {"classical", "neoclassical"} & set(genres):
                    tags.append("Classical")
                hour = start.hour if isinstance(start, datetime) else None
                late = hour is not None and (hour >= 22 or hour < 5)
                if CLUB & set(genres) or late:
                    tags.append("Nightlife")
            if _FESTIVAL.search(title):
                tags.append("Festival")
            yield self.event(
                title=title,
                url=link["href"],
                booking_url=booking,
                category=tags[0] if tags else None,
                tags=tags,
                start=start,
                space=space,
                image_url=image_src(item.select_one("img")),
                summary=text_of(item.select_one(".list--events__item__description")) or None,
            )

    def _details(self, url: str) -> tuple[list[str], str | None, str | None]:
        """(genres, space, ticket link) from the event's page; empty if it can't be read."""
        try:
            page: BeautifulSoup = self.get_html(url)
        except FetchError as e:
            log.warning("earthackney: no details for %s: %s", url, e)
            return [], None, None
        classes = {c for el in page.find_all(class_=True) for c in el.get("class", [])}
        genres = sorted(
            c.removeprefix("event-genre-") for c in classes if c.startswith("event-genre-")
        )
        space = next(
            (
                SPACES.get(slug, slug.replace("-", " ").title())
                for c in sorted(classes)
                if c.startswith("event-venue-") and (slug := c.removeprefix("event-venue-"))
            ),
            None,
        )
        tickets = page.select_one(".event__tickets a[href^=http]")
        return genres, space, tickets["href"] if tickets else None
