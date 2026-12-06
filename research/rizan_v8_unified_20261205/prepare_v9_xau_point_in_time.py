"""Prepare point-in-time XAU direction evidence from complete ALFRED vintages."""
from bisect import bisect_left, insort
from collections import defaultdict
import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from audit_v9_growth import FROZEN_XAU_TAPE
from run_replay import digest


NEW_YORK = ZoneInfo("America/New_York")
SERIES = {"buy":"DFII10","sell":"DGS10"}
SEVEN_DAYS = timedelta(days=7)
LOOK_BACK = timedelta(minutes=30)
LOOK_AHEAD = timedelta(minutes=495)


def utc(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None or t.utcoffset() != timedelta(0):
        raise ValueError("Timestamp needs an explicit UTC offset")
    return t


@dataclass(frozen=True)
class Vintage:
    available: datetime
    observation: date
    value_bp: int | None


def vintage_available(day):
    # The report's local date alone supplies no trustworthy time of day.
    return datetime.combine(day+timedelta(days=1), time(), tzinfo=NEW_YORK).astimezone(timezone.utc)


def load_vintages(document):
    from decimal import Decimal

    rows = document["observations"]
    if (int(document["offset"]) != 0 or int(document["count"]) != len(rows)
            or int(document["output_type"]) != 1 or not rows
            or date.fromisoformat(document["realtime_start"]) >= date.fromisoformat(document["realtime_end"])):
        raise ValueError("Expected a complete ALFRED observations-by-real-time-period response")
    periods = defaultdict(dict)
    for row in rows:
        observation = date.fromisoformat(row["date"])
        vintage = date.fromisoformat(row["realtime_start"])
        end = date.fromisoformat(row["realtime_end"])
        if not observation <= vintage <= end:
            raise ValueError("Invalid observation or vintage chronology")
        decimal = Decimal(row["value"])*100 if row["value"] != "." else None
        if decimal is not None and (not decimal.is_finite() or decimal != decimal.to_integral_value()):
            raise ValueError("Treasury observations must be finite whole basis-point values")
        value = int(decimal) if decimal is not None else None
        if vintage in periods[observation] and periods[observation][vintage] != (end,value):
            raise ValueError("Conflicting values have the same vintage")
        periods[observation][vintage] = (end,value)
    events = []
    for observation, versions in periods.items():
        ordered = sorted(versions)
        for i,start in enumerate(ordered):
            end,value = versions[start]
            next_start = ordered[i+1] if i+1<len(ordered) else None
            if next_start is not None and next_start<=end:
                raise ValueError("Overlapping real-time periods")
            events.append(Vintage(vintage_available(start),observation,value))
            if end!=date.max and (next_start is None or end+timedelta(days=1)<next_start):
                events.append(Vintage(vintage_available(end+timedelta(days=1)),observation,None))
    return sorted(events,key=lambda r:(r.available,r.observation))


def apply_legacy_observation_floor(events):
    """Preserve the donor's two federal business days, subject to real release time."""
    from pandas import Timestamp
    from pandas.tseries.holiday import USFederalHolidayCalendar
    from pandas.tseries.offsets import CustomBusinessDay

    lag = CustomBusinessDay(n=2, calendar=USFederalHolidayCalendar())
    dates = {event.observation for event in events}
    floors = {day:datetime.combine((Timestamp(day)+lag).date(),time(),tzinfo=NEW_YORK).astimezone(timezone.utc)
              for day in dates}
    delayed = [Vintage(max(event.available,floors[event.observation]),event.observation,event.value_bp)
               for event in events]
    return sorted(delayed,key=lambda event:(event.available,event.observation))


@dataclass(frozen=True)
class NewsRevision:
    event_id: str
    available: datetime
    scheduled: datetime
    status: str


def load_news(path):
    with path.open(newline="") as f:
        items = [NewsRevision(r["event_id"],utc(r["publication_utc"]),utc(r["event_utc"]),r["status"])
                 for r in csv.DictReader(f)]
    keys = {(r.event_id,r.available) for r in items}
    if not items or len(keys)!=len(items) or any(not r.event_id or r.status not in ("scheduled","cancelled") for r in items):
        raise ValueError("Invalid or ambiguous calendar revisions")
    return sorted(items,key=lambda r:(r.available,r.event_id))


class YieldState:
    def __init__(self, rows):
        self.rows = iter(rows)
        self.next = next(self.rows,None)
        self.known = {}
        self.days = []

    def direction(self, decision):
        while self.next and self.next.available < decision:
            event = self.next
            if event.value_bp is None:
                if self.known.pop(event.observation,None) is not None:
                    del self.days[bisect_left(self.days,event.observation)]
            else:
                if event.observation not in self.known:
                    insort(self.days,event.observation)
                self.known[event.observation] = event
            self.next = next(self.rows,None)
        if len(self.days)<2:
            return None
        previous,current = (self.known[day] for day in self.days[-2:])
        if decision-current.available > SEVEN_DAYS:
            return None
        return current.value_bp-previous.value_bp,max(current.available,previous.available)


def contexts(yields, news, times, coverage=None):
    states = {side:YieldState(yields[series]) for side,series in SERIES.items()}
    calendar = iter(news or [])
    next_event = next(calendar,None)
    known = {}
    for moment in times:
        while next_event and next_event.available < moment:
            event = next_event
            if event.status=="cancelled":
                known.pop(event.event_id,None)
            else:
                known[event.event_id] = event.scheduled
            next_event = next(calendar,None)
        buy,buy_at = states["buy"].direction(moment) or (None,None)
        sell,sell_at = states["sell"].direction(moment) or (None,None)
        covered = (coverage is not None and coverage[0]<=moment-LOOK_BACK
                   and moment+LOOK_AHEAD<=coverage[1])
        blocked = (any(moment-LOOK_BACK <= t <= moment+LOOK_AHEAD for t in known.values())
                   if covered else None)
        yield {"decision_utc":moment.isoformat(),"dfii10_delta_bp":buy,"dgs10_delta_bp":sell,
               "dfii10_available_utc":buy_at.isoformat() if buy_at else "",
               "dgs10_available_utc":sell_at.isoformat() if sell_at else "",
               "yield_buy_allowed":buy is not None and buy<=0,
               "yield_sell_allowed":sell is not None and sell>=0,"known_news_window":blocked}


def checks():
    t = lambda x: utc(f"2024-01-{x}:00+00:00")
    rows = [
        Vintage(t("02T05:00"),date(2024,1,1),400),
        Vintage(t("03T05:00"),date(2024,1,2),410),
        Vintage(t("05T05:00"),date(2024,1,1),420),
    ]
    moments = [t("03T05:00"),t("03T05:01"),t("05T05:00"),t("05T05:01")]
    actual = list(contexts({s:rows for s in SERIES.values()},None,moments))
    assert [x["dgs10_delta_bp"] for x in actual] == [None,10,10,-10]
    yielded = list(contexts({s:rows[:2] for s in SERIES.values()},None,moments[:3]))
    assert actual[:3] == yielded
    news = [NewsRevision("CPI",t("02T00:00"),t("03T06:00"),"scheduled"),
            NewsRevision("CPI",t("03T05:00"),t("03T06:00"),"cancelled")]
    result = list(contexts({s:rows for s in SERIES.values()},news,moments,
                           (t("02T00:00"),t("06T00:00"))))
    assert [x["known_news_window"] for x in result] == [True,False,False,False]
    assert vintage_available(date(2024,3,10)).hour==4
    assert vintage_available(date(2024,11,3)).hour==5
    document = {
        "offset":0,"count":2,"output_type":1,"realtime_start":"2024-01-01","realtime_end":"2024-12-31",
        "observations":[
            {"date":"2024-01-01","realtime_start":"2024-01-01","realtime_end":"2024-01-03","value":"4.00"},
            {"date":"2024-01-01","realtime_start":"2024-01-07","realtime_end":"9999-12-31","value":"4.20"},
        ],
    }
    parsed = load_vintages(document)
    assert [(x.available,x.value_bp) for x in parsed]==[
        (t("02T05:00"),400),(t("05T05:00"),None),(t("08T05:00"),420)]
    print("PASS: ALFRED timestamp/DST, strict prefix, effective period gaps, and news revisions")


def main(args):
    sources = {"DFII10":args.real,"DGS10":args.nominal}
    yields = {key:load_vintages(json.loads(p.read_text())) for key,p in sources.items()}
    if args.legacy_observation_floor:
        yields = {key:apply_legacy_observation_floor(events) for key,events in yields.items()}
    news = load_news(args.news) if args.news else None
    if args.tape:
        if digest(args.tape)!=FROZEN_XAU_TAPE:
            raise ValueError("Source tape hash does not match the verified raw incumbent file")
        times = sorted(utc(row["At"]) for row in json.loads(args.tape.read_text())["Signals"])
    else:
        with args.decisions.open(newline="") as stream:
            times = [utc(row["decision_utc"]) for row in csv.DictReader(stream)]
    if not times or times!=sorted(set(times)):
        raise ValueError("Decision timestamps must be unique and increasing")
    coverage = (utc(args.news_coverage_from),utc(args.news_coverage_to)) if news is not None else None
    if coverage is not None and coverage[0]>=coverage[1]:
        raise ValueError("Verified calendar coverage must have increasing bounds")
    allowed = list(contexts(yields,news,times,coverage))
    with args.output.open("x",newline="") as stream:
        out = csv.DictWriter(stream,fieldnames=list(allowed[0]))
        out.writeheader()
        out.writerows(allowed)
    manifest = {"kind":"POINT_IN_TIME_INPUT_TRANSFORMATION_NOT_NATIVE",
                "release_time":"UTC instant of New York midnight after ALFRED vintage date",
                "readiness":"Calendar coverage and endpoint metadata must be independently verified before a financial replay",
                "inputs_sha256":{k:digest(v) for k,v in sources.items()},
                "news_sha256":digest(args.news) if args.news else None,
                "calendar_coverage_utc":[t.isoformat() for t in coverage] if coverage else None,
                "decision_sha256":digest(args.tape or args.decisions),"output_sha256":digest(args.output),"rows":len(allowed)}
    if args.legacy_observation_floor:
        manifest["additional_observation_floor"] = "New York midnight two US federal business days after observation"
    args.output.with_suffix(".manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for option in ("real","nominal","news","output"):
        parser.add_argument(f"--{option}",type=Path)
    decision = parser.add_mutually_exclusive_group()
    decision.add_argument("--decisions",type=Path)
    decision.add_argument("--tape",type=Path)
    parser.add_argument("--news-coverage-from")
    parser.add_argument("--news-coverage-to")
    parser.add_argument("--legacy-observation-floor",action="store_true")
    parser.add_argument("--selftest",action="store_true")
    opts=parser.parse_args()
    if opts.selftest:
        checks()
    else:
        if any(getattr(opts,k) is None for k in ("real","nominal","output")) or not (opts.decisions or opts.tape):
            parser.error("Expected both complete ALFRED exports, decisions and a new output")
        if opts.news and not (opts.news_coverage_from and opts.news_coverage_to):
            parser.error("Calendar inputs need verified explicit UTC coverage bounds")
        main(opts)
