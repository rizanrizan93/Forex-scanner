#!/usr/bin/env python3
"""Measure FP Markets DEMO market data via cTrader Open API, without orders."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from threading import Lock
from time import sleep

from fx_scanner.execution.ctrader_session import CTraderOpenApiSession, normalize_symbol_name
from fx_scanner.execution.ctrader_tokens import CTraderTokenStateStore


UTC = timezone.utc
SYMBOLS = ("XAUUSD", "EURUSD", "BTCUSD")
SAMPLE_SECONDS = 30
FRESHNESS = timedelta(seconds=10)
READ_REQUESTS = frozenset({
    "ProtoOAApplicationAuthReq", "ProtoOAAccountAuthReq",
    "ProtoOAGetAccountListByAccessTokenReq", "ProtoOASymbolsListReq",
    "ProtoOASymbolByIdReq", "ProtoOASubscribeSpotsReq", "ProtoOAGetTrendbarsReq",
})


@dataclass
class SpotAudit:
    ticks: int = 0
    missing_timestamp: int = 0
    reordered: int = 0
    crossed: int = 0
    latest: datetime | None = None
    bid: tuple[datetime, int] | None = None
    ask: tuple[datetime, int] | None = None

    def update(self, at, bid, ask):
        if at is None:
            self.missing_timestamp += 1
            return
        if self.latest is not None and at < self.latest:
            self.reordered += 1
            return
        if bid is None and ask is None:
            return
        self.latest = at
        self.ticks += 1
        if bid is not None:
            self.bid = (at, bid)
        if ask is not None:
            self.ask = (at, ask)
        if self.bid and self.ask and self.bid[1] > self.ask[1]:
            self.crossed += 1

    def snapshot(self, now):
        complete = self.bid is not None and self.ask is not None
        fresh = complete and all(
            timedelta(0) <= now - at <= FRESHNESS for at, _ in (self.bid, self.ask)
        )
        return {
            "spot_events_with_price": self.ticks,
            "missing_timestamps": self.missing_timestamp,
            "timestamp_regressions": self.reordered,
            "crossed_snapshots": self.crossed,
            "both_sides_fresh": bool(fresh and 0 < self.bid[1] <= self.ask[1]),
        }


class MarketProbe(CTraderOpenApiSession):
    def __init__(self, **credentials):
        self.audit_lock = Lock()
        self.audit = {symbol: SpotAudit() for symbol in SYMBOLS}
        super().__init__(environment="demo", allow_token_refresh=False, **credentials)

    def _send_sync(self, message, **kwargs):
        if message.DESCRIPTOR.name not in READ_REQUESTS:
            raise RuntimeError("F3M_MARKET_PROBE_READ_ONLY")
        return super()._send_sync(message, **kwargs)

    def _on_message(self, client, container):
        if container.payloadType != self.msg["SpotEvent"]().payloadType:
            return
        event = self.Protobuf.extract(container)
        symbol = self.symbol_name_by_id.get(event.symbolId)
        if event.ctidTraderAccountId != self.account_id or symbol not in self.audit:
            return
        at = self._event_ts(event.timestamp) if event.HasField("timestamp") and event.timestamp else None
        bid = event.bid if event.HasField("bid") else None
        ask = event.ask if event.HasField("ask") else None
        with self.audit_lock:
            self.audit[symbol].update(at, bid, ask)

    def snapshot(self, now):
        with self.audit_lock:
            return {symbol: result.snapshot(now) for symbol, result in self.audit.items()}


def closed_minutes(session, symbol, now):
    left = now - timedelta(minutes=30)
    received = session.historical_bars(symbol, "M1", from_time=left, to_time=now, count=30)
    closed = [bar.timestamp for bar in received if bar.timestamp + timedelta(minutes=1) <= now]
    aligned = all(not at.second and not at.microsecond and left <= at for at in closed)
    return {
        "closed": len(closed),
        "open_excluded": len(received) - len(closed),
        "aligned": aligned,
        "unique": len(closed) == len(set(closed)),
        "latest_closed_age_seconds": (now - max(closed)).total_seconds() if closed else None,
    }


def failure_reason(error):
    message = str(error)
    for phrase, reason in (
        ("demo-only guard rejected a live account", "LIVE_GRANT_REJECTED"),
        ("DEMO host cannot bind a live account", "LIVE_GRANT_REJECTED"),
        ("granted-account match must be unique", "DEMO_LOGIN_NOT_UNIQUELY_GRANTED"),
        ("pinned account id does not match", "DEMO_PIN_MISMATCH"),
        ("CH_ACCESS_TOKEN_INVALID", "OAUTH_ACCESS_REJECTED"),
        ("OA_AUTH_TOKEN_EXPIRED", "OAUTH_ACCESS_REJECTED"),
        ("OA_AUTH_TOKEN_INVALID", "OAUTH_ACCESS_REJECTED"),
        ("connection timeout", "DEMO_TRANSPORT_TIMEOUT"),
    ):
        if phrase in message:
            return reason
    return "UNCLASSIFIED"


def run(output):
    report = {
        "classification": "FP_MARKETS_DEMO_OPEN_API_READ_ONLY",
        "utc_started": datetime.now(UTC).isoformat(),
        "stage": "token_state",
        "passed": False,
    }
    session = None
    try:
        token_store = CTraderTokenStateStore(os.environ["CTRADER_TOKEN_STATE_PATH"])
        tokens = token_store.load(
            fallback_access=os.environ["CTRADER_ACCESS_TOKEN"],
            fallback_refresh=os.environ["CTRADER_REFRESH_TOKEN"],
        )
        pinned = os.getenv("CTRADER_ACCOUNT_ID", "").strip()
        report["stage"] = "demo_grant"
        session = MarketProbe(
            client_id=os.environ["CTRADER_CLIENT_ID"],
            client_secret=os.environ["CTRADER_CLIENT_SECRET"],
            access_token=tokens.access_token,
            account_id=None,
        )
        account = session.resolve_granted_account(
            trader_login=int(os.environ["CTRADER_TRADER_LOGIN"]), require_demo=True,
            pinned_account_id=int(pinned) if pinned else None,
        )
        if "FPMARKETS" not in normalize_symbol_name(account.broker_title_short):
            report["stage"] = "fp_markets_identity_unconfirmed"
            return 2
        report["stage"] = "symbol_subscription"
        session.connect()
        session.load_symbols(list(SYMBOLS))
        session.subscribe_spots(list(SYMBOLS))
        sleep(SAMPLE_SECONDS)
        now = datetime.now(UTC)
        report["sample_seconds"] = SAMPLE_SECONDS
        report["connection_held"] = session.health()
        report["symbols"] = session.snapshot(now)
        report["stage"] = "closed_m1"
        for symbol in SYMBOLS:
            report["symbols"][symbol]["m1"] = closed_minutes(session, symbol, now)
            sleep(0.25)
        report["stage"] = "assessed"
        report["passed"] = report["connection_held"] and all(
            data["spot_events_with_price"] > 1 and data["both_sides_fresh"]
            and not (data["missing_timestamps"] or data["timestamp_regressions"] or data["crossed_snapshots"])
            and data["m1"]["closed"] and data["m1"]["aligned"] and data["m1"]["unique"]
            and data["m1"]["latest_closed_age_seconds"] < 180
            for data in report["symbols"].values()
        )
        return 0 if report["passed"] else 2
    except Exception as exc:
        report["error_class"] = type(exc).__name__
        report["failure_reason"] = failure_reason(exc)
        return 2
    finally:
        if session is not None:
            session.close()
        report["utc_finished"] = datetime.now(UTC).isoformat()
        payload = json.dumps(report, indent=2, allow_nan=False) + "\n"
        output.write_text(payload)
        print(payload)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    raise SystemExit(run(parser.parse_args().report))
