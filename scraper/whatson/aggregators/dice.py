from __future__ import annotations

import json
import re
from collections.abc import Iterator
from datetime import datetime
from typing import Any, ClassVar

from whatson import LONDON
from whatson.aggregators.base import BaseAggregator
from whatson.models import Event
from whatson.registry import register

# DICE gives no categories, so tag from the title. Music unless it says otherwise.
_COMEDY = re.compile(r"\b(comedy|stand-?up)\b", re.I)
_PUB = re.compile(r"\b(karaoke|quiz|bingo)\b", re.I)
_CLUB = re.compile(r"\b(club|clubnight|dj|djs|disco|house|techno|nye|party|rave)\b", re.I)
_FAMILY = re.compile(r"\b(kids|children|family)\b", re.I)


def _london(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(LONDON)


class DiceVenuePage(BaseAggregator):
    """A venue's public page on DICE (dice.fm/venue/…), for venues that sell through
    DICE and show it on their own site with DICE's widget. The page embeds its upcoming
    events as Next.js data: name, start and end, price, image, sold-out state. It holds
    the next 30 events; DICE loads the rest with its own script, so events further
    ahead appear as they come within range."""

    dice_url: ClassVar[str]

    def fetch_events(self) -> Iterator[Event]:
        html = self.http.get_text(self.dice_url)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            raise ValueError("no event data in the DICE page")
        profile = json.loads(m.group(1))["props"]["pageProps"]["profile"]
        for section in profile.get("sections", []):
            if section.get("key") != "upcoming":
                continue
            for item in section.get("events") or []:
                event = self._event(item)
                if event:
                    yield event

    def _event(self, item: dict[str, Any]) -> Event | None:
        dates = item.get("dates") or {}
        title = (item.get("name") or "").strip()
        if not title or not dates.get("event_start_date") or not item.get("id"):
            return None
        start = _london(dates["event_start_date"])
        end_at = _london(dates["event_end_date"]) if dates.get("event_end_date") else None
        # DICE's multi-day flag also covers evenings that finish after midnight, and
        # some end times are a day late (a 20:00 karaoke night "ending" 23:00 the next
        # day). Only events of 30 hours or more count as running over several days.
        multi_day = end_at is not None and (end_at - start).total_seconds() >= 30 * 3600
        price = item.get("price") or {}
        pence = price.get("amount") if price.get("amount") is not None else price.get("amount_from")
        tags = self._tags(title, start)
        venue = (item.get("venues") or [{}])[0]
        url = f"https://dice.fm/event/{item['id']}"
        return self.event(
            title=title,
            url=url,
            booking_url=url,
            category=tags[0],
            tags=tags,
            start=start.date() if multi_day else start,
            end=end_at.date() if multi_day else None,
            space=venue.get("space_name") or None,
            price_min=pence / 100 if pence is not None else None,
            sold_out=item.get("status") == "sold-out",
            image_url=(item.get("images") or {}).get("square"),
        )

    @staticmethod
    def _tags(title: str, start: datetime) -> list[str]:
        if _COMEDY.search(title):
            return ["Comedy"]
        if _PUB.search(title):
            return ["Nightlife"]
        if _FAMILY.search(title):
            return ["Music", "Family"]
        tags = ["Music"]
        if _CLUB.search(title) or start.hour >= 22 or start.hour < 5:
            tags.append("Nightlife")
        return tags


@register
class OldBlueLast(DiceVenuePage):
    venue_id = "oldbluelast"
    dice_url = "https://dice.fm/venue/the-old-blue-last-4ryw"


@register
class SebrightArms(DiceVenuePage):
    venue_id = "sebright"
    dice_url = "https://dice.fm/venue/sebright-arms-4mm9"


@register
class MothClub(DiceVenuePage):
    venue_id = "mothclub"
    dice_url = "https://dice.fm/venue/moth-club-43ox"


@register
class BlondiesBrewery(DiceVenuePage):
    venue_id = "blondies"
    dice_url = "https://dice.fm/venue/blondies-brewery-m9nl"
