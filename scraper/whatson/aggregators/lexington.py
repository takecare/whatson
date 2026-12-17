from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from urllib.parse import urljoin

from whatson.aggregators.base import BaseAggregator, image_src, text_of
from whatson.http import FetchError
from whatson.models import Event
from whatson.parsing import at, parse_dates, parse_price, parse_time
from whatson.registry import register

log = logging.getLogger(__name__)

_QUIZ = re.compile(r"\bquiz\b", re.IGNORECASE)
# Unlabelled listings that are DJ nights rather than gigs.
_DJS = re.compile(r"\b(djs?|club)\b", re.IGNORECASE)
# The listing also announces the days it's closed ("The Lexington is SHUT for holidays!").
_CLOSED = re.compile(r"\b(shut|closed)\b", re.IGNORECASE)


@register
class Lexington(BaseAggregator):
    """One page lists every gig and club night as a card: label (Gig or Club), date and
    time ("Thu 17th December · 7:30pm", no year), image and ticket link. Each event's
    page adds the price and a description."""

    venue_id = "lexington"

    def fetch_events(self) -> Iterator[Event]:
        listing = self.get_html(self.venue.url)
        for card in listing.select(".event-card"):
            when = text_of(card.select_one(".event-date"))
            days = parse_dates(when, self.today)
            title = text_of(card.select_one(".event-title"))
            link = card.select_one(".event-title a[href]")
            if not days or not title or not link or _CLOSED.search(title):
                continue
            url = urljoin(self.venue.url, link["href"])
            label = card.select_one(".event-label")
            if _QUIZ.search(title):
                tags = ["Nightlife"]
            elif (label and "club" in label.get("class", [])) or (not label and _DJS.search(title)):
                tags = ["Nightlife", "Music"]
            else:
                tags = ["Music"]
            tickets = card.select_one("a.pill-filled[href]")
            booking = tickets["href"] if tickets and tickets["href"].startswith("http") else None
            src = image_src(card.select_one(".event-img img"))
            price_min = price_max = summary = None
            try:
                page = self.get_html(url)
            except FetchError as e:
                log.warning("lexington: no details for %s: %s", url, e)
            else:
                for row in page.select(".info-row"):
                    if text_of(row.select_one(".k")).lower() == "price":
                        price_min, price_max = parse_price(text_of(row.select_one(".v")))
                summary = text_of(page.select_one(".event-desc")) or None
            yield self.event(
                title=title,
                url=url,
                booking_url=booking,
                category=tags[0],
                tags=tags,
                start=at(days[0], parse_time(when)),
                price_min=price_min,
                price_max=price_max,
                image_url=urljoin(self.venue.url, src) if src else None,
                summary=summary,
            )
