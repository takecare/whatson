from datetime import date, datetime
from pathlib import Path

import pytest
from conftest import FakeFetcher

from whatson import LONDON
from whatson.aggregators.almeida import Almeida
from whatson.aggregators.arcola import ArcolaTheatre
from whatson.aggregators.barbican import Barbican
from whatson.aggregators.cafeoto import CafeOto
from whatson.aggregators.courtyard import CourtyardTheatre
from whatson.aggregators.dice import BlondiesBrewery, OldBlueLast
from whatson.aggregators.earth import EartH
from whatson.aggregators.enb import EnglishNationalBallet
from whatson.aggregators.excel import ExcelLondon, is_trade
from whatson.aggregators.genesis import GenesisCinema
from whatson.aggregators.hackneyempire import HackneyEmpire
from whatson.aggregators.kingshead import KingsHeadTheatre
from whatson.aggregators.lexington import Lexington
from whatson.aggregators.oldvic import OldVic
from whatson.aggregators.princecharles import PrinceCharlesCinema
from whatson.aggregators.rbo import RoyalOperaHouse
from whatson.aggregators.rio import RioCinema
from whatson.aggregators.saatchi import API as SAATCHI_API
from whatson.aggregators.saatchi import SaatchiGallery
from whatson.aggregators.sadlerswells import (
    PeacockTheatre,
    SadlersWellsClerkenwell,
    SadlersWellsEast,
)
from whatson.aggregators.signaturebrew import (
    SignatureBrewBlackhorseRoad,
    SignatureBrewHaggerston,
)
from whatson.aggregators.sjq import BOOT as SJQ_BOOT
from whatson.aggregators.sjq import SJQ
from whatson.aggregators.southbank import SouthbankCentre
from whatson.aggregators.southwarkparkgalleries import API as SPG_API
from whatson.aggregators.southwarkparkgalleries import SouthwarkParkGalleries
from whatson.aggregators.space import TheSpace
from whatson.aggregators.stratfordeast import StratfordEast
from whatson.aggregators.theatreship import DOC as THEATRESHIP_DOC
from whatson.aggregators.theatreship import Theatreship
from whatson.aggregators.theo2 import AJAX, RSS, Indigo, O2Arena
from whatson.aggregators.tobaccodock import TobaccoDock
from whatson.aggregators.topsecret import AJAX as TOPSECRET_AJAX
from whatson.aggregators.topsecret import TopSecretComedyClub
from whatson.aggregators.trinitybuoywharf import TrinityBuoyWharf
from whatson.aggregators.unionchapel import UnionChapel
from whatson.aggregators.uniontheatre import UnionTheatre
from whatson.aggregators.wiltons import WiltonsMusicHall
from whatson.aggregators.yard import YardTheatre
from whatson.aggregators.youngvic import YoungVic
from whatson.registry import load_aggregators


def test_every_enabled_venue_has_an_aggregator(venues):
    aggregators = load_aggregators()
    missing = [v.id for v in venues.values() if v.enabled and v.id not in aggregators]
    assert not missing


def test_topsecret(venues):
    http = FakeFetcher(
        {
            f"{TOPSECRET_AJAX}|2026-09-29": "topsecret/2026-09-29.html",
            f"{TOPSECRET_AJAX}|2026-10-31": "topsecret/2026-10-31.html",
        }
    )
    agg = TopSecretComedyClub(venues["topsecret"], http, today=date(2026, 9, 29))
    agg.days_ahead = 1
    events = list(agg.fetch_events())

    assert len(events) == 4
    first = events[0]
    assert first.title == "Tim Renkow: Work In Progress"
    assert first.start == datetime(2026, 9, 29, 18, 0, tzinfo=LONDON)
    assert first.space == "170 Drury Lane (ground floor)"
    assert (first.price_min, first.price_max) == (1.0, 1.0)
    assert first.category == "Comedy"
    assert first.url.startswith("https://thetopsecretcomedyclub.co.uk/events-listings/")
    assert first.booking_url and first.booking_url.startswith("https://fixr.co/")

    agg.today = date(2026, 10, 31)
    halloween = list(agg.fetch_events())
    assert sum(e.sold_out for e in halloween) == 1
    assert all(e.start.date() == date(2026, 10, 31) for e in halloween)


def test_unionchapel(venues):
    base = "https://unionchapel.org.uk/venue/whats-on"
    routes = {venues["unionchapel"].url: "unionchapel/whats-on.html"}
    for slug in ("gong-bath-meditation-with-cathy-eastburn", "fin-taylor-friends-stand-up-for-rts"):
        routes[f"{base}/{slug}"] = f"unionchapel/{slug}.html"
    agg = UnionChapel(venues["unionchapel"], FakeFetcher(routes), today=date(2026, 12, 28))
    listed = list(agg.fetch_events())
    events = {e.title: e for e in listed}

    # Every event is in the page's Nuxt data, not just the cards it first draws.
    assert len(listed) == 107
    gong = events["Gong Bath Meditation with Cathy Eastburn"]
    assert gong.start == datetime(2027, 1, 6, 19, 0, tzinfo=LONDON)  # "Start 7pm" beats "Doors"
    assert gong.space == "Union Chapel bar" and gong.tags == ["Workshop"]
    assert gong.summary and gong.summary.startswith("Come join us")  # booking lines skipped
    assert gong.booking_url and "eventbrite" in gong.booking_url
    assert gong.image_url and gong.image_url.startswith("https://unionchapel.pazaz.studio/assets/")
    fin = events["Fin Taylor & Friends: Stand up for RTS"]
    assert fin.sold_out and fin.tags == ["Comedy"]  # its strapline is "SOLD-OUT"
    assert isinstance(fin.start, datetime)
    # Without a saved event page, an event keeps its date only.
    lynch = events["Stephen Lynch: The Me Tour"]
    assert lynch.start == date(2027, 1, 8) and lynch.summary is None
    assert sum(e.sold_out for e in listed) == 2


def test_saatchi(venues):
    http = FakeFetcher({f"{SAATCHI_API}|page=1": "saatchi/exhibitions-page1.json"})
    agg = SaatchiGallery(venues["saatchi"], http, today=date(2026, 9, 29))
    events = list(agg.fetch_events())

    by_title = {}
    for e in events:
        by_title.setdefault(e.title, []).append(e)
    streets = by_title["BEYOND THE STREETS"][0]
    assert (streets.start, streets.end) == (date(2026, 11, 11), date(2027, 5, 5))
    assert streets.category == "Exhibition"
    assert streets.image_url

    lates = by_title["LATES: BEYOND THE STREETS"]
    assert [e.start for e in lates] == [date(2026, 11, 27), date(2026, 12, 4), date(2026, 12, 11)]
    assert all(e.category == "Nightlife" and e.end is None for e in lates)

    # Exhibitions that ended before today are dropped.
    assert all(e.last_day() >= date(2026, 9, 29) for e in events)


def test_barbican(venues):
    base = "https://www.barbican.org.uk/whats-on/2026/event/"
    http = FakeFetcher(
        {
            venues["barbican"].url: "barbican/whats-on.html",
            f"{venues['barbican'].url}?page=1": "barbican/whats-on-page1.html",
            **{
                base + slug: f"barbican/{slug}.html"
                for slug in (
                    "1765-times-of-transition",
                    "sense-and-sensibility",
                    "pam-tanowitz-dance-pastoral",
                )
            },
        }
    )
    agg = Barbican(venues["barbican"], http, today=date(2026, 9, 29))
    agg.max_pages = 2
    events = {e.url.rsplit("/", 1)[1]: e for e in agg.fetch_events()}

    # Only events whose page is in the fixtures come out; the rest are skipped.
    assert set(events) == {
        "1765-times-of-transition",
        "sense-and-sensibility",
        "pam-tanowitz-dance-pastoral",
    }

    concert = events["1765-times-of-transition"]
    assert concert.start == datetime(2026, 10, 1, 19, 30, tzinfo=LONDON)
    assert concert.end is None
    assert concert.space == "Milton Court Concert Hall"
    assert (concert.price_min, concert.price_max) == (19.0, 19.0)  # "From £19 (£15 + £4 fee)"
    assert concert.category == "Classical" and "Music" in concert.tags
    assert concert.image_url and concert.image_url.startswith("https://www.barbican.org.uk/")
    assert concert.summary

    film = events["sense-and-sensibility"]  # shown daily: a run, dates only
    assert (film.start, film.end) == (date(2026, 9, 25), date(2026, 10, 1))
    assert film.category == "Film" and film.space == "Barbican Cinemas"
    assert film.price_min == 15.5

    dance = events["pam-tanowitz-dance-pastoral"]
    assert (dance.start, dance.end) == (date(2026, 10, 1), date(2026, 10, 3))
    assert set(dance.tags) == {"Theatre", "Dance"}
    assert dance.space == "Barbican Theatre"


def test_barbican_prices():
    from bs4 import BeautifulSoup
    from conftest import FIXTURES

    from whatson.aggregators.barbican import _price

    page = BeautifulSoup(
        (FIXTURES / "barbican/bsl-architectural-tour-with-martin-glover.html").read_text(), "lxml"
    )
    assert _price(page) == (0.0, 12.0)  # "Pay What You Can £0 | £3 | … | £12"
    assert _price(BeautifulSoup("<p>No prices here</p>", "lxml")) == (None, None)


def test_princecharles(venues):
    http = FakeFetcher({venues["princecharles"].url: "princecharles/whats-on.html"})
    agg = PrinceCharlesCinema(venues["princecharles"], http, today=date(2026, 9, 29))
    events = {e.title: e for e in agg.fetch_events()}

    assert len(events) == 9
    fallen = events["Fallen Angels"]
    assert fallen.category == "Film"
    assert fallen.performances == [
        datetime(2026, 9, 29, 15, 15, tzinfo=LONDON),
        datetime(2026, 11, 8, 17, 30, tzinfo=LONDON),
        datetime(2026, 11, 23, 12, 30, tzinfo=LONDON),
    ]
    assert fallen.start == fallen.performances[0]
    assert fallen.summary and fallen.summary.startswith("4K. ")
    assert fallen.image_url and fallen.url.startswith("https://princecharlescinema.com/film/")
    assert fallen.price_min is None  # not on the listing

    # Sold out only when every showing is.
    assert events["Silence"].sold_out and events["Teen Wolf"].sold_out
    assert not events["Barry Lyndon"].sold_out
    assert len(events["In The Mood For Love"].performances) == 14


def test_theo2(venues):
    arena = venues["o2arena"]
    http = FakeFetcher(
        {
            RSS: "theo2/rss.xml",
            arena.url: "theo2/the-o2-arena.html",
            f"{AJAX.format(offset=24)}?category=0&venue=1&team=0&exclude=&per_page=24"
            "&came_from_page=event-list-page": "theo2/events_ajax-24.json",
        }
    )
    agg = O2Arena(arena, http, today=date(2026, 9, 29))
    agg.max_pages = 2
    listed = list(agg.fetch_events())
    events = {e.title: e for e in listed}

    assert len(listed) == 100  # the arena's 102 feed items, minus 2 cancelled
    assert "Brandi Carlile" not in events and "Brandi Carlile | Cancelled" not in events
    niall = events["Niall Horan"]  # two nights: a run
    assert (niall.start, niall.end) == (date(2026, 10, 2), date(2026, 10, 3))
    assert niall.tags == ["Music"]
    assert niall.summary == "Plus special guest Flowerovlove"  # the card's tagline
    assert niall.image_url and niall.booking_url and "axs.com" in niall.booking_url
    bailey = events["Bill Bailey : Vaudevillean"]
    assert bailey.start == datetime(2026, 11, 22, 18, 0, tzinfo=LONDON)
    assert bailey.category == "Comedy"
    assert events["Dubois vs Wardley 2"].category == "Sport"
    # The two listing pages hold 48 cards, one of them for a cancelled event.
    assert sum(1 for e in listed if e.image_url) == 47


def test_o2_venues_share_one_feed_request(venues):
    http = FakeFetcher({RSS: "theo2/rss.xml"})
    today = date(2026, 9, 29)
    list(O2Arena(venues["o2arena"], http, today).fetch_events())
    list(Indigo(venues["indigo"], http, today).fetch_events())
    assert http.requested.count(RSS) == 1


def test_indigo_without_listing(venues):
    # If the listing pages fail, events still come from the feed, just without images.
    http = FakeFetcher({RSS: "theo2/rss.xml"})
    agg = Indigo(venues["indigo"], http, today=date(2026, 9, 29))
    listed = list(agg.fetch_events())
    events = {e.title: e for e in listed}
    assert len(listed) == 52  # 57 feed items, 5 cancelled
    assert not any(t.endswith("Cancelled") for t in events)
    assert events["Wahala Comedy Clash"].category == "Comedy"
    assert events["Wahala Comedy Clash"].summary  # from the feed's description
    assert not any(e.image_url for e in listed)


def test_wiltons(venues):
    url = venues["wiltons"].url
    http = FakeFetcher(
        {
            url: "wiltons/whats-on.html",
            f"{url}?event-page=2": "wiltons/whats-on-page2.html",
            f"{url}?event-page=3": "wiltons/whats-on-page3.html",
        }
    )
    listed = list(WiltonsMusicHall(venues["wiltons"], http, today=date(2026, 9, 29)).fetch_events())
    events = {e.title: e for e in listed}

    assert len(listed) == 30  # 28 cards; two "History Tours" cards list two dates each
    tim = events["Tim Key: Loganberry"]  # "Mon 28 Sep - Sat 3 Oct, 7:45pm"
    assert (tim.start, tim.end) == (date(2026, 9, 28), date(2026, 10, 3))
    assert (tim.price_min, tim.price_max) == (12.0, 26.0)  # full price, not concessions
    assert tim.category == "Comedy" and tim.image_url
    film = events["The Cabinet of Dr Caligari (1920) with live score"]
    assert film.start == datetime(2026, 10, 6, 19, 0, tzinfo=LONDON)
    assert film.category == "Film"
    incendiary = events["INCENDIARY – Samuel Pepys in Words and Music"]  # "Wed 7 - Thu 8 Oct"
    assert (incendiary.start, incendiary.end) == (date(2026, 10, 7), date(2026, 10, 8))
    assert events["Stewart Lee’s Pea Green Boat"].sold_out
    tours = sorted(e.start for e in listed if e.title == "History Tours")
    assert tours[:2] == [
        datetime(2026, 10, 24, 17, 0, tzinfo=LONDON),
        datetime(2026, 10, 31, 17, 0, tzinfo=LONDON),
    ]
    assert http.requested[-1] == f"{url}?event-page=3"  # stops at the first short page


def test_southbank(venues):
    url = venues["southbankcentre"].url
    http = FakeFetcher(
        {
            f"{url}?artform-filter=gigs": "southbank/gigs.html",
            f"{url}?start-date=2026-10-02&end-date=2026-10-02": "southbank/day-2026-10-02.html",
        }
    )
    agg = SouthbankCentre(venues["southbankcentre"], http, today=date(2026, 10, 2))
    agg.days_ahead = 1
    listed = list(agg.fetch_events())
    events = {e.title: e for e in listed}

    # 12 gig cards + 11 day cards, 3 of them on both pages; other art forms are skipped.
    assert len(listed) == 20
    orii = events["ORII Presents feat. BXKS"]
    assert orii.start == datetime(2026, 10, 2, 19, 30, tzinfo=LONDON)  # "7.30pm"
    assert orii.space == "Purcell Room" and orii.category == "Music"
    assert orii.price_min is None and orii.image_url
    assert events["futuretense x DOTWAVNOTWAVE"].price_min == 0.0  # "Tickets Free"
    kapoor = events["Anish Kapoor"]
    assert (kapoor.start, kapoor.end) == (date(2026, 6, 16), date(2026, 10, 18))
    assert kapoor.category == "Exhibition" and "Art" in kapoor.tags
    # The literature event on the gigs page keeps its own category but gains Music.
    tice = events["Tice Cin: Safe Spaces"]
    assert tice.category == "Talks" and "Music" in tice.tags
    assert events["Playing with Fire"].end == date(2027, 1, 3)


def test_sadlerswells_stages(venues):
    base = "https://www.sadlerswells.com/whats-on/"
    routes = {base: "sadlerswells/page1.html"}
    routes |= {f"{base}page/{n}/": f"sadlerswells/page{n}.html" for n in range(2, 6)}
    today = date(2026, 9, 29)

    def run(cls, venue_id):
        return list(cls(venues[venue_id], FakeFetcher(routes), today).fetch_events())

    clerkenwell = run(SadlersWellsClerkenwell, "sadlerswells")
    peacock = run(PeacockTheatre, "peacock")
    east = run(SadlersWellsEast, "sadlerswellseast")

    assert (len(clerkenwell), len(peacock), len(east)) == (28, 3, 15)
    # Page one repeats highlights; each event appears once.
    assert len({e.url for e in clerkenwell}) == len(clerkenwell)
    assert {e.space for e in clerkenwell} == {"Sadler's Wells Theatre", "Lilian Baylis Studio"}
    snowman = next(e for e in peacock if e.title == "The Snowman")
    assert (snowman.start, snowman.end) == (date(2026, 11, 21), date(2027, 1, 3))
    assert snowman.space is None and snowman.image_url and "640" in snowman.image_url
    rhythm = next(e for e in clerkenwell if e.title == "English National Ballet - Rhythm Riot")
    assert (rhythm.start, rhythm.end) == (date(2026, 9, 30), date(2026, 10, 3))


def test_southwarkparkgalleries(venues):
    fixtures = "southwarkparkgalleries"
    base = "https://southwarkparkgalleries.org/"
    routes = {f"{SPG_API}|page=1": f"{fixtures}/posts.json"}
    for slug in (
        "danfong-wang-the-sparkle-the-blossom-and-the-milky-land",
        "green-shoots-free-creative-family-workshops-2026",
        "in-conversation-isabel-nolan-with-judith-carlton",
    ):
        routes[f"{base}{slug}/"] = f"{fixtures}/{slug}.html"
    venue = venues["southwarkparkgalleries"]
    agg = SouthwarkParkGalleries(venue, FakeFetcher(routes), date(2026, 9, 29))
    events = {e.title: e for e in agg.fetch_events()}

    # Posts whose page isn't in the fixtures are skipped.
    assert set(events) == {
        "The Sparkle, The Blossom and The Milky Land",
        "Green Shoots! Family Workshops",
        "In Conversation with Isabel Nolan",
    }
    sparkle = events["The Sparkle, The Blossom and The Milky Land"]
    assert (sparkle.start, sparkle.end) == (date(2026, 8, 15), date(2026, 11, 1))
    assert sparkle.category == "Exhibition" and sparkle.space == "Lake Gallery"
    assert sparkle.image_url and sparkle.summary
    shoots = events["Green Shoots! Family Workshops"]  # dates from the title line
    assert (shoots.start, shoots.end) == (date(2026, 5, 17), date(2026, 10, 25))
    assert set(shoots.tags) == {"Workshop", "Family"}
    talk = events["In Conversation with Isabel Nolan"]  # "Time: Friday 16 October, 4-5pm"
    assert talk.start == datetime(2026, 10, 16, 16, 0, tzinfo=LONDON)
    assert talk.category == "Talks"


def test_enb_keeps_london_only(venues):
    http = FakeFetcher({venues["enb"].url: "enb/whats-on.html"})
    agg = EnglishNationalBallet(venues["enb"], http, date(2026, 9, 29))
    events = {e.title: e for e in agg.fetch_events()}

    # Touring and overseas dates are dropped, and so is Rhythm Riot: it's at Sadler's
    # Wells, which we already collect.
    assert set(events) == {"Nutcracker", "Swan Lake in-the-round"}
    nutcracker = events["Nutcracker"]
    assert (nutcracker.start, nutcracker.end) == (date(2026, 12, 17), date(2027, 1, 10))
    assert nutcracker.space == "London Coliseum" and nutcracker.category == "Dance"
    assert nutcracker.image_url and nutcracker.image_url.startswith("https://www.ballet.org.uk/")
    assert events["Swan Lake in-the-round"].space == "Royal Albert Hall"


def test_trinitybuoywharf(venues):
    url = venues["trinitybuoywharf"].url
    http = FakeFetcher(
        {
            url: "trinitybuoywharf/whats-on.html",
            f"{url}/art-design": "trinitybuoywharf/whats-on-art-design.html",
            f"{url}/events": "trinitybuoywharf/whats-on-events.html",
        }
    )
    agg = TrinityBuoyWharf(venues["trinitybuoywharf"], http, date(2026, 9, 29))
    events = list(agg.fetch_events())

    # Only dated items: the "Open year round" permanent works are skipped.
    assert [e.title for e in events] == [
        "Trinity Buoy Wharf Drawing Prize 2026: exhibition",
        "Director's Walkthrough. Anita Taylor: Trinity Buoy Wharf Drawing Prize 2026",
    ]
    prize, walk = events
    assert (prize.start, prize.end) == (date(2026, 9, 17), date(2026, 10, 4))
    assert (walk.start, walk.end) == (date(2026, 10, 3), None)  # "3 October - 3 October"
    assert "Art" in walk.tags and prize.image_url


def test_cafeoto(venues):
    url = venues["cafeoto"].url
    routes = {url: "cafeoto/events.html"}
    routes |= {f"{url}?page={n}": f"cafeoto/events-page{n}.html" for n in (2, 3, 4, 5)}
    http = FakeFetcher(routes)
    events = list(CafeOto(venues["cafeoto"], http, date(2026, 9, 29)).fetch_events())
    by_title = {e.title: e for e in events}

    assert len(events) == 60
    assert http.requested[-1] == f"{url}?page=5"  # page 5 has no next link
    residency = by_title["Elliott Sharp two-day residency"]  # "28–29 September 2026"
    assert (residency.start, residency.end) == (date(2026, 9, 28), date(2026, 9, 29))
    assert residency.summary == "w/ The Clinamen + Dubmorphology + Poulomi Desai"
    byh = by_title[
        "Baba Yaga's Hut: Autoreverse (Nina Garcia & Arnaud Rivière) + Deep Triskell + Evitceles"
    ]
    assert byh.start == datetime(2026, 9, 30, 19, 30, tzinfo=LONDON)
    assert (byh.price_min, byh.price_max) == (17.0, 18.0)  # members' £14 is ignored
    assert byh.category == "Music" and byh.image_url
    assert by_title["Bitchin Bajas + Ryley Walker"].sold_out


def test_arcola(venues):
    http = FakeFetcher({venues["arcola"].url: "arcola/whats-on.html"})
    agg = ArcolaTheatre(venues["arcola"], http, date(2026, 9, 29))
    events = {e.title: e for e in agg.fetch_events()}

    assert len(events) == 8
    screw = events["The Turn of the Screw"]
    assert (screw.start, screw.end) == (date(2026, 9, 11), date(2026, 10, 10))
    assert screw.space == "Studio 1" and screw.category == "Theatre"
    assert screw.summary == "Based on the seminal ghost story by Henry James"
    assert screw.image_url and screw.image_url.endswith(".jpg")
    assert screw.booking_url and screw.booking_url.endswith("#event-booking")
    squid = events["SQUID: A Victim Impact Statement"]
    assert (squid.start, squid.end) == (date(2026, 11, 11), date(2026, 11, 14))  # "11 - 14 Nov"


def test_rio(venues):
    http = FakeFetcher({venues["rio"].url: "rio/whats-on.html"})
    events = {e.title: e for e in RioCinema(venues["rio"], http, date(2026, 9, 29)).fetch_events()}

    assert len(events) == 6
    hell = events["HER PRIVATE HELL"]
    assert hell.performances == [
        datetime(2026, 9, 29, 18, 20, tzinfo=LONDON),
        datetime(2026, 9, 29, 20, 45, tzinfo=LONDON),
        datetime(2026, 9, 30, 20, 45, tzinfo=LONDON),
    ]
    assert hell.category == "Film" and hell.image_url and hell.summary
    assert hell.url.endswith("WhatsOn?f=2902916")
    shorts = events["Hackney Children's Film Fest: Young Neurospicy: Family Shorts"]
    assert "Relaxed" in shorts.tags  # from the performance's RS flag
    assert events["Pink Palace: DESERT HEARTS"].sold_out  # its only showing is sold out


def test_signaturebrew_taprooms(venues):
    routes = {"https://events.signaturebrew.co.uk/": "signaturebrew/events.html"}
    today = date(2026, 9, 29)
    haggerston = list(
        SignatureBrewHaggerston(
            venues["signaturebrew-haggerston"], FakeFetcher(routes), today
        ).fetch_events()
    )
    blackhorse = list(
        SignatureBrewBlackhorseRoad(
            venues["signaturebrew-blackhorse"], FakeFetcher(routes), today
        ).fetch_events()
    )

    assert (len(haggerston), len(blackhorse)) == (42, 43)
    comedy = haggerston[0]  # "Tuesday, September 29, 2026" / "6:00 pm"
    assert comedy.title == "Comedy Incorporated"
    assert comedy.start == datetime(2026, 9, 29, 18, 0, tzinfo=LONDON)
    assert comedy.category == "Comedy" and comedy.url == "https://tixr.com/e/201579"
    uefa = blackhorse[0]
    assert uefa.title == "UEFA Nations League - Czech Republic v England"  # "| London" dropped
    assert uefa.category == "Sport"
    assert any(e.category == "Music" for e in haggerston)  # the default


def test_sjq(venues):
    # The widget request's "page" parameter is the programme page's URL.
    http = FakeFetcher({f"{SJQ_BOOT}|page={venues['sjq'].url}": "sjq/boot.json"})
    events = {e.title: e for e in SJQ(venues["sjq"], http, date(2026, 9, 29)).fetch_events()}

    rothko = events["Rothko+ Minus Pilots & special guest"]
    assert rothko.start == datetime(2026, 9, 29, 19, 30, tzinfo=LONDON)
    assert rothko.end is None and rothko.category == "Music"
    assert rothko.booking_url and "ticketsource" in rothko.booking_url
    assert rothko.image_url and rothko.summary
    # 22:00 to 02:00 is a late night, not a two-day event.
    afrique = events["Afrique Express"]
    assert afrique.start == datetime(2026, 10, 2, 22, 0, tzinfo=LONDON)
    assert afrique.end is None and "Nightlife" in afrique.tags


def test_courtyard(venues):
    url = venues["courtyard"].url
    routes = {url: "courtyard/whats-on-1.html"}
    routes |= {f"{url}?event_page={n}": f"courtyard/whats-on-{n}.html" for n in range(2, 6)}
    http = FakeFetcher(routes)
    events = list(CourtyardTheatre(venues["courtyard"], http, date(2026, 9, 29)).fetch_events())

    assert len(events) == 62
    assert http.requested[-1] == f"{url}?event_page=5"  # the last page links no further
    first = events[0]  # "October 1, 2026, 7:00 PM"
    assert first.title == "favourite daughter"
    assert first.start == datetime(2026, 10, 1, 19, 0, tzinfo=LONDON)
    assert first.url.startswith("https://thecourtyardtheatre.seetickets.com/")
    assert first.image_url


def test_excel_leaves_out_trade_shows(venues):
    base = "https://www.excel.london/visitor/whats-on"
    routes = {venues["excel"].url: "excel/whats-on.html"}
    for slug in ("house-of-dreamers-london", "hett-show", "megacon-live", "london-vet-show-2026"):
        routes[f"{base}/{slug}"] = f"excel/{slug}.html"
    agg = ExcelLondon(venues["excel"], FakeFetcher(routes), date(2026, 9, 29))
    events = {e.title: e for e in agg.fetch_events()}

    # Of the four events with a saved page, the two trade shows are left out.
    assert set(events) == {"House of Dreamers London", "MegaCon Live"}
    dreamers = events["House of Dreamers London"]
    assert (dreamers.start, dreamers.end) == (date(2026, 7, 1), date(2026, 11, 30))
    assert dreamers.category == "Exhibition" and dreamers.image_url and dreamers.summary
    assert "Family" in events["MegaCon Live"].tags


@pytest.mark.parametrize(
    ("title", "intro", "trade"),
    [
        ("Food Service Industry Expo", "the perfect environment for professionals", True),
        ("London Vet Show 2026", "Europe's largest veterinary conference and exhibition", True),
        ("Dentistry Show London", "the UK's leading dental event", True),
        ("MCM Comic Con", "cosplay, comics, gaming and anime fans", False),
        ("Wundrful World Of Christmas", "a festive day out", False),
    ],
)
def test_excel_is_trade(title, intro, trade):
    assert is_trade(title, intro) is trade


def test_oldvic(venues):
    base = "https://www.oldvictheatre.com/stage"
    routes = {venues["oldvic"].url: "oldvic/stage.html"}
    for slug in ("martin-guerre", "a-christmas-carol-2026", "christmas-storytelling-2026"):
        routes[f"{base}/{slug}/"] = f"oldvic/{slug}.html"
    events = {
        e.title: e
        for e in OldVic(venues["oldvic"], FakeFetcher(routes), date(2026, 9, 29)).fetch_events()
    }

    assert set(events) == {"Martin Guerre", "A Christmas Carol", "Christmas Storytelling"}
    carol = events["A Christmas Carol"]  # "10 Nov 2026–09 Jan 2027"
    assert (carol.start, carol.end) == (date(2026, 11, 10), date(2027, 1, 9))
    assert (carol.price_min, carol.price_max) == (19.5, 91.5)
    assert {"Theatre", "Audio Described", "Signed", "Captioned", "Relaxed"} <= set(carol.tags)
    assert carol.booking_url and carol.booking_url.startswith("https://my.oldvictheatre.com/")
    assert carol.image_url and carol.summary
    story = events["Christmas Storytelling"]
    assert (story.start, story.end) == (date(2026, 12, 19), None)
    assert (story.price_min, story.price_max) == (9.5, 17.5)
    assert story.tags == ["Theatre"]


def test_lexington(venues):
    base = "https://www.thelexington.co.uk"
    routes = {venues["lexington"].url: "lexington/events.html"}
    for n in (4039, 3982):
        routes[f"{base}/event.php?id={n}"] = f"lexington/event-{n}.html"
    agg = Lexington(venues["lexington"], FakeFetcher(routes), date(2026, 12, 17))
    listed = list(agg.fetch_events())
    events = {e.url.rsplit("=", 1)[1]: e for e in listed}

    # 101 cards, six of which only say the venue is shut for the holidays.
    assert len(listed) == 94
    assert not any("shut" in e.title.lower() for e in listed)
    gig = events["4039"]  # "Thu 17th December · 7:30pm"
    assert gig.title == "The Wave Pictures, Jessica's Brother (Thursday show)"
    assert gig.start == datetime(2026, 12, 17, 19, 30, tzinfo=LONDON)
    assert (gig.price_min, gig.price_max) == (24.75, 24.75)  # "adv £24.75"
    assert gig.summary and "Xmas Extravaganza" in gig.summary
    assert gig.booking_url and "gigantic.com" in gig.booking_url
    assert gig.image_url == f"{base}/uploads/4039.jpg"
    assert gig.tags == ["Music"]
    club = events["3982"]  # labelled Club
    assert club.start == datetime(2026, 12, 17, 23, 0, tzinfo=LONDON)
    assert set(club.tags) == {"Nightlife", "Music"} and club.category == "Nightlife"
    last = events["4042"]  # "Sat 3rd July · 8pm": next year; no saved page, so no details
    assert last.start == datetime(2027, 7, 3, 20, 0, tzinfo=LONDON)
    assert last.price_min is None and last.summary is None


def test_genesis(venues):
    http = FakeFetcher({venues["genesis"].url: "genesis/events.html"})
    agg = GenesisCinema(venues["genesis"], http, date(2026, 9, 30))
    events = {e.title: e for e in agg.fetch_events()}

    assert len(events) == 6
    slam = events["Poetry Slam"]  # two dates: "Thu 08 Oct 19:30", "Thu 12 Nov 19:30"
    assert slam.performances == [
        datetime(2026, 10, 8, 19, 30, tzinfo=LONDON),
        datetime(2026, 11, 12, 19, 30, tzinfo=LONDON),
    ]
    assert slam.start == slam.performances[0]
    assert slam.tags == ["Talks"]  # not a film
    assert slam.booking_url and "admit-one" in slam.booking_url
    assert slam.image_url == "https://www.genesiscinema.co.uk/customFilmImages/92613_3.jpg"
    intro = events["American History X + Intro By Tony Kaye"]
    assert set(intro.tags) == {"Film", "Talks"} and intro.category == "Film"
    assert intro.start == datetime(2026, 10, 13, 18, 20, tzinfo=LONDON)


def test_yard(venues):
    http = FakeFetcher({venues["yard"].url: "yard/whats-on.html"})
    events = {
        e.title: e for e in YardTheatre(venues["yard"], http, date(2026, 9, 30)).fetch_events()
    }

    assert len(events) == 9
    lear = events["Lear"]  # a run: shown by its dates
    assert (lear.start, lear.end) == (date(2026, 11, 17), date(2027, 1, 2))
    assert lear.url == "https://www.theyardtheatre.co.uk/events/lear"
    assert lear.image_url and lear.image_url.startswith("https://cdn.sanity.io/images/vs3yf10f/")
    draft = events["Live Drafts: Coming Home"]  # one performance, 17:00 UTC in December
    assert draft.start == datetime(2026, 12, 4, 17, 0, tzinfo=LONDON) and draft.end is None
    assert events["Mrs Dalloway"].summary == "Times: 2:30pm & 7:00pm"
    assert events["Mrs Dalloway"].tags == ["Theatre"]


def test_space(venues):
    http = FakeFetcher({venues["space"].url: "space/whats-on.html"})
    events = {e.title: e for e in TheSpace(venues["space"], http, date(2026, 9, 30)).fetch_events()}

    assert len(events) == 31
    kate = events["Kate Kelly"]  # "1 Oct - 4 Oct"
    assert (kate.start, kate.end) == (date(2026, 10, 1), date(2026, 10, 4))
    assert kate.tags == ["Theatre"] and kate.summary
    assert kate.url == "https://space.org.uk/event/kate-kelly/"
    assert kate.image_url and kate.image_url.startswith("https://space.org.uk/wp-content/uploads/")
    assert events["Hauntings"].end == date(2026, 10, 9)
    assert events["Space For Laughs - Open Mic Night"].tags == ["Comedy"]
    assert events["Space For Laughs - Open Mic Night"].end is None  # "18 Oct - 18 Oct"
    assert set(events["Enter The Shadows: All Hallows Eve Night"].tags) == {"Music", "Nightlife"}
    assert events["The Battle of Stockton"].tags == ["Film"]


def test_stratfordeast(venues):
    url = venues["stratfordeast"].url
    shows = f"{url}all-shows"
    routes = {url: "stratfordeast/whats-on.html"}
    for slug in (
        "bloodsport-after-helen-of-troy",
        "vittorio-angelone-you-cant-say-nothing-any-more",
        "surinderella",
        "robin-hood-and-the-merry-mandem",
        "bar-events",
    ):
        routes[f"{shows}/{slug}"] = f"stratfordeast/{slug}.html"
    agg = StratfordEast(venues["stratfordeast"], FakeFetcher(routes), date(2026, 9, 30))
    events = list(agg.fetch_events())
    by_title = {e.title: e for e in events}

    # Shows without a saved page are skipped, like a failed request.
    robin = by_title["Robin Hood and the Merry Mandem"]
    assert len(robin.performances) == 53
    assert robin.start == datetime(2026, 11, 21, 19, 0, tzinfo=LONDON)
    assert (robin.price_min, robin.price_max) == (6.0, 41.5)
    assert {"Theatre", "Family", "Signed", "Captioned", "Relaxed"} <= set(robin.tags)
    assert robin.category == "Theatre" and robin.summary and robin.image_url
    blood = by_title["BLOODSPORT: After Helen of Troy"]  # genre "Drama", from another page
    assert blood.performances[0] == datetime(2026, 9, 30, 19, 30, tzinfo=LONDON)
    assert blood.category == "Theatre"
    comedy = by_title["Vittorio Angelone: you can’t Say Nothing any more"]
    assert comedy.tags == ["Comedy"]  # the site says only "On Stage"
    bar = [e for e in events if e.url.endswith("/bar-events")]
    assert len(bar) == 10
    assert bar[0].title == "Reggae Revival" and bar[0].price_min == 0
    assert bar[0].start == datetime(2026, 10, 2, 21, 0, tzinfo=LONDON)
    assert bar[-1].title == "Salsa with DJ Hughie"  # "Salsa with DJ Hughie -9pm-12am"


def test_theatreship(venues):
    http = FakeFetcher({f"{THEATRESHIP_DOC}|page=1": "theatreship/events.json"})
    events = list(Theatreship(venues["theatreship"], http, date(2026, 9, 30)).fetch_events())
    by_title = {e.title: e for e in events}

    assert len(events) == 30
    mystery = events[0]  # an Eventbrite date, local time without an offset
    assert mystery.title == "FREE MYSTERY CINEMA SCREENING"
    assert mystery.start == datetime(2026, 9, 30, 19, 0, tzinfo=LONDON)
    assert mystery.tags == ["Film"] and mystery.price_min == 0
    assert mystery.url.startswith("https://www.eventbrite.co.uk/") and mystery.image_url
    gig = by_title["Monde UFO + Ignatz"]  # a DICE date, with an offset
    assert gig.start == datetime(2026, 10, 22, 19, 30, tzinfo=LONDON)
    assert gig.tags == ["Music"] and gig.price_min is None
    assert gig.summary and "*" not in gig.summary
    madness = next(e for e in events if e.title.startswith("Madness: Take It Or Leave It"))
    assert set(madness.tags) == {"Film", "Talks"}


def test_hackneyempire(venues):
    base = "https://www.hackneyempire.co.uk/whats-on"
    http = FakeFetcher(
        {
            base: "hackneyempire/whats-on.html",
            f"{base}/page-2": "hackneyempire/whats-on-page-2.html",
            f"{base}/category/comedy": "hackneyempire/category-comedy.html",
        }
    )
    agg = HackneyEmpire(venues["hackneyempire"], http, date(2026, 9, 30))
    listed = list(agg.fetch_events())
    events = {e.title: e for e in listed}

    assert len(listed) == 45  # Gluck's Orpheus and Eurydice is on twice, months apart
    assert http.requested[-1] == f"{base}/page-2"  # page 2's "next" wraps to page 1
    amstell = events["Simon Amstell: I Love It Here"]
    assert amstell.start == datetime(2026, 10, 9, 19, 30, tzinfo=LONDON)
    assert amstell.tags == ["Comedy"]  # from the comedy category page
    assert amstell.url == "https://www.hackneyempire.co.uk/events/simon-amstell-i-love-it-here"
    assert amstell.image_url
    dexys = events["Dexys Midnight Runners"]  # two nights: shown by dates
    assert (dexys.start, dexys.end) == (date(2026, 10, 27), date(2026, 10, 28))
    assert dexys.tags == ["Theatre"]  # its category page wasn't saved


def test_kingshead(venues):
    url = venues["kingshead"].url
    routes = {url: "kingshead/whats-on.html"}
    for slug in ("dick-whittington-and-his-cat-x9y6", "dick-whittington-adults-only-5tkn"):
        routes[f"{url}/{slug}"] = f"kingshead/{slug}.html"
    agg = KingsHeadTheatre(venues["kingshead"], FakeFetcher(routes), date(2026, 9, 30))
    events = {e.title: e for e in agg.fetch_events()}

    assert len(events) == 6
    panto = events["Dick Whittington and His Cat"]  # one JSON-LD Event per performance
    assert len(panto.performances) == 35
    assert panto.start == datetime(2026, 11, 22, 13, 0, tzinfo=LONDON)
    assert set(panto.tags) == {"Theatre", "Family"} and panto.space == "Main House"
    assert panto.image_url and panto.summary == "Our annual King's Head pantomime returns!"
    assert "Family" not in events["Dick Whittington: Adults Only"].tags
    # Without its page (not saved), a show falls back to the listing's run.
    gang = events["The Gang Of Three"]
    assert (gang.start, gang.end) == (date(2026, 10, 1), date(2026, 10, 10))
    assert gang.performances == []
    assert events["The Hound of the Baskervilles"].tags == ["Comedy"]


def test_almeida(venues):
    http = FakeFetcher({venues["almeida"].url: "almeida/whats-on.html"})
    events = {
        e.title: e for e in Almeida(venues["almeida"], http, date(2026, 9, 30)).fetch_events()
    }

    assert set(events) == {"Triumph", "Golden Boy", "Desire Under the Elms", "Theatre Tour"}
    triumph = events["Triumph"]  # "Fri 16 - Fri 23 Oct 2026"
    assert (triumph.start, triumph.end) == (date(2026, 10, 16), date(2026, 10, 23))
    assert triumph.sold_out and triumph.tags == ["Theatre"]
    assert triumph.image_url and "resize=960" in triumph.image_url  # the widest in srcset
    desire = events["Desire Under the Elms"]  # "Tue 10 Nov – Wed 23 Dec 2026"
    assert (desire.start, desire.end) == (date(2026, 11, 10), date(2026, 12, 23))
    assert not desire.sold_out
    assert events["Theatre Tour"].tags == ["Tours"]


def test_youngvic(venues):
    http = FakeFetcher({venues["youngvic"].url: "youngvic/whats-on.html"})
    listed = list(YoungVic(venues["youngvic"], http, date(2026, 9, 30)).fetch_events())
    events = {e.title: e for e in listed}

    # 15 cards: the banner repeats Thelma & Louise, three are NT at Home streams and
    # The Pelicot Trial is at County Hall.
    assert len(listed) == 10
    assert "Yerma" not in events and "The Pelicot Trial" not in events
    thelma = events["Thelma & Louise"]  # "3 SEP - 24 OCT"
    assert (thelma.start, thelma.end) == (date(2026, 9, 3), date(2026, 10, 24))
    assert thelma.space == "Main House"
    assert thelma.image_url and "fill-1560x1200" in thelma.image_url
    assert thelma.url == "https://www.youngvic.org/whats-on/thelma-louise/"
    eulogy = events["Eulogy"]  # "Wed 24 Mar – Sat 17 Apr 2027", venue "Young Vic"
    assert (eulogy.start, eulogy.end) == (date(2027, 3, 24), date(2027, 4, 17))
    assert eulogy.space is None
    assert events["Girls"].space == "The Maria"


def test_uniontheatre(venues):
    http = FakeFetcher({venues["uniontheatre"].url: "uniontheatre/whats-on.html"})
    agg = UnionTheatre(venues["uniontheatre"], http, date(2026, 9, 30))
    events = {e.title: e for e in agg.fetch_events()}

    assert len(events) == 19
    soldier = events["TOY SOLDIER"]  # "3 October 2026 - 18 October 2026"
    assert (soldier.start, soldier.end) == (date(2026, 10, 3), date(2026, 10, 18))
    assert soldier.url == "https://uniontheatre.biz/show/toy-soldier/"
    assert soldier.booking_url and "savoysystems" in soldier.booking_url
    assert soldier.image_url and soldier.tags == ["Theatre"]
    hood = events["THROBBIN’ HOOD & HIS MESSY MEN"]
    assert (hood.start, hood.end) == (date(2026, 12, 3), date(2027, 1, 9))


def test_rbo(venues):
    # A trimmed copy of the page: its programme JSON with a dozen of the events.
    http = FakeFetcher({venues["rbo"].url: "rbo/tickets-and-events.html"})
    listed = list(RoyalOperaHouse(venues["rbo"], http, date(2026, 10, 10)).fetch_events())
    events = {e.title: e for e in listed}

    # Left out: the cinema relay of Alice, the Met's cinema broadcast, the Thurrock
    # workshop tour, and Chroma (part of a mixed bill, listed without dates).
    assert set(events) == {
        "Behind the Scenes Tour",
        "Carmen",
        "Swan Lake",
        "Recitals at Lunch",
        "Opera on the Terrace",
        "Next Generation Festival 2027",
    }
    carmen = events["Carmen"]
    assert carmen.space == "Main Stage" and carmen.category == "Opera"
    assert {"Opera", "Audio Described", "Signed", "Captioned", "Relaxed"} <= set(carmen.tags)
    assert len(carmen.performances) == 9  # the schools matinee is left out
    assert carmen.start == datetime(2026, 10, 29, 19, 0, tzinfo=LONDON)
    assert carmen.url == "https://www.rbo.org.uk/production/carmen-damiano-michieletto"
    assert carmen.image_url and carmen.summary
    tour = events["Behind the Scenes Tour"]
    assert tour.tags == ["Tours"]
    assert tour.url == "https://www.rbo.org.uk/tickets-and-events/roh-behind-the-scene-tour-details"
    assert events["Recitals at Lunch"].tags == ["Music"]  # untagged; from the title
    # A series listed whole and per date: only the dated cards, which have no page.
    terrace = [e for e in listed if e.title == "Opera on the Terrace"]
    assert len(terrace) == 2 and all(e.url == venues["rbo"].url for e in terrace)
    festival = events["Next Generation Festival 2027"]  # midnight to midnight
    assert (festival.start, festival.end) == (date(2027, 6, 11), date(2027, 6, 24))


def test_tobaccodock_leaves_out_conferences(venues):
    url = venues["tobaccodock"].url
    routes = {url: "tobaccodock/events.html"}
    for page in Path(__file__).parent.glob("fixtures/tobaccodock/*.html"):
        if page.stem != "events":
            routes[f"{url}{page.stem}/"] = f"tobaccodock/{page.name}"
    listed = list(
        TobaccoDock(venues["tobaccodock"], FakeFetcher(routes), date(2026, 10, 10)).fetch_events()
    )
    events = {e.title: e for e in listed}

    # Tricentis Transform, Black Tech Fest and Ubiq X LIVE are business conferences.
    assert len(listed) == 6
    assert not {"Tricentis Transform 2026", "Black Tech Fest", "Ubiq X LIVE"} & set(events)
    waitrose = events["Waitrose Food & Drink Festival"]  # "20 November - 22 November 2026"
    assert (waitrose.start, waitrose.end) == (date(2026, 11, 20), date(2026, 11, 22))
    assert waitrose.price_min == 75 and waitrose.tags == ["Festival"]
    assert waitrose.booking_url and waitrose.image_url and waitrose.summary
    workout = events["Battle Cancer Hybrid Workout"]
    assert workout.space == "Dock Gallery" and workout.price_min == 0 and workout.tags == ["Sport"]
    party = [e for e in listed if e.title.startswith("Cirque De Noël")]
    assert len(party) == 3 and party[0].space is None  # "Wapping Lane Entrance" isn't a space
    assert party[0].tags == ["Nightlife"]


def test_earth(venues):
    url = venues["earthackney"].url
    routes = {url: "earth/events.html"}
    for page in Path(__file__).parent.glob("fixtures/earth/*.html"):
        if page.stem != "events":
            routes[f"{url}{page.stem}/"] = f"earth/{page.name}"
    listed = list(
        EartH(venues["earthackney"], FakeFetcher(routes), date(2026, 12, 27)).fetch_events()
    )
    events = {e.title: e for e in listed}

    assert len(listed) == 57
    nye = events["Rhythm Section does NYE: 2026"]  # "Thu 31 Dec", "22:00 - 05:00"
    assert nye.start == datetime(2026, 12, 31, 22, 0, tzinfo=LONDON) and nye.end is None
    assert nye.space == "EartH Hall"
    assert set(nye.tags) == {"Music", "Nightlife"}  # house and techno
    assert nye.booking_url and "dice.fm" in nye.booking_url
    assert nye.image_url and nye.summary
    assert events["Novara Media’s Downstream IRL – What Next for Palestine?"].tags == ["Talks"]
    assert events["Micky: Don’t Threaten Me With A Good Time"].tags == ["Comedy"]
    musical = events["WILD WILD – UK – EUROPE TOUR 2027"]
    assert musical.tags == ["Theatre"] and musical.space is None  # no space given
    # Without its saved page, an event is still listed, just without genres or space.
    natalia = events["Natalia Lacunza"]
    assert natalia.start == datetime(2027, 1, 23, 19, 30, tzinfo=LONDON)
    assert natalia.tags == [] and natalia.space is None


def test_dice_venue_page(venues):
    # A trimmed copy of the venue's DICE page: just its embedded event data.
    http = FakeFetcher({OldBlueLast.dice_url: "dice/the-old-blue-last.html"})
    listed = list(OldBlueLast(venues["oldbluelast"], http, date(2026, 12, 27)).fetch_events())
    events = {e.title: e for e in listed}

    assert len(listed) == 30  # the page holds the next 30 events
    nye = events["OLD BLUE LAST NYE HOUSE PARTY"]
    assert nye.start == datetime(2026, 12, 31, 20, 0, tzinfo=LONDON)
    assert nye.price_min == 23.0  # 2300 pence
    assert set(nye.tags) == {"Music", "Nightlife"}
    assert nye.url.startswith("https://dice.fm/event/") and nye.booking_url == nye.url
    assert nye.image_url
    assert events["Hello 2027: Croíthe"].price_min == 0


def test_dice_venue_page_tags_and_late_end_times(venues):
    http = FakeFetcher({BlondiesBrewery.dice_url: "dice/blondies-brewery.html"})
    listed = list(BlondiesBrewery(venues["blondies"], http, date(2026, 12, 27)).fetch_events())

    assert len(listed) == 19
    kids = next(e for e in listed if e.title == "KIDS NYE COUNTDOWN")
    assert set(kids.tags) == {"Music", "Family"}  # not Nightlife, NYE or not
    karaoke = [e for e in listed if e.title.startswith("Karaoke Thursdays")]
    # Some end a day late on DICE (20:00 to 23:00 the next day): still one evening.
    assert karaoke and all(e.end is None and isinstance(e.start, datetime) for e in karaoke)
    assert all(e.tags == ["Nightlife"] for e in karaoke)
