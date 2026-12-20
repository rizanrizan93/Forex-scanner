"""Isolated loopback transport for a frozen F3 Medium portfolio."""
import asyncio
from contextlib import suppress
from datetime import datetime, timezone
from hashlib import sha256
from hmac import compare_digest
import hmac
import json
import math
import os
from pathlib import Path
import re
import time

from websockets.asyncio.server import serve

from cbot_bridge.server import Store, strict_load
from .journal import ReplayJournal


FROZEN_NATIVE = "f2878471425b6371b384c1f88ba43677a5a83a83"
SYMBOLS = frozenset({"XAUUSD", "EURUSD", "BTCUSD"})
PATH = "/f3m/portfolio"
MODEL = "F3M_NATIVE_WARM_RECOVERY_V1"
HEALTH = {"type": "health", "service": "f3m-portfolio", "protocol": 1}


def account_number(value):
    if not isinstance(value, str) or not re.fullmatch("[1-9][0-9]{0,18}", value) or int(value) >= 2**63:
        raise ValueError("ACCOUNT_INVALID")
    return value


def numeric(value, *, zero=False):
    return type(value) in (int, float) and math.isfinite(value) and (value >= 0 if zero else value > 0)


class PortfolioStore(ReplayJournal, Store):
    def __init__(self, path, *, clock=time.time):
        super().__init__(path, clock=clock)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS f3m_order_claims("
            "key TEXT NOT NULL, id TEXT NOT NULL, digest TEXT NOT NULL, "
            "payload TEXT NOT NULL, result TEXT, PRIMARY KEY(key,id))"
        )
        self.db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS f3m_single_inflight "
            "ON f3m_order_claims(key) WHERE result IS NULL"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS f3m_order_events("
            "key TEXT NOT NULL, sequence INTEGER NOT NULL, id TEXT NOT NULL, kind TEXT NOT NULL, "
            "payload TEXT NOT NULL, PRIMARY KEY(key, sequence), UNIQUE(key, id, kind))"
        )
        self.db.commit()
        self.initialize_journal()

    @staticmethod
    def _validate_state_identity(key, revision, state):
        prefix, account, portfolio = key.split(":")
        account_number(account)
        if (prefix, portfolio) != ("F3M", "PORTFOLIO") or not isinstance(state, dict):
            raise ValueError("STATE_IDENTITY_INVALID")
        if type(state.get("AccountNumber")) is not int or str(state["AccountNumber"]) != account:
            raise ValueError("STATE_ACCOUNT_INVALID")
        if (type(state.get("Schema")) is not int or state["Schema"] != 1
            or state.get("ContractHash") != FROZEN_NATIVE or state.get("ExecutionModel") != MODEL):
            raise ValueError("STATE_CONTRACT_INVALID")
        if type(revision) is not int or revision < 0 or type(state.get("Revision")) is not int or state["Revision"] != revision:
            raise ValueError("STATE_REVISION_INVALID")

    def pending(self, key):
        row = self.db.execute("SELECT payload FROM f3m_order_claims WHERE key=? AND result IS NULL", (key,)).fetchone()
        return strict_load(row[0]) if row else None

    def _append_event(self, key, order_id, kind, payload):
        sequence = self.db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM f3m_order_events WHERE key=?", (key,)
        ).fetchone()[0]
        self.db.execute("INSERT INTO f3m_order_events VALUES (?,?,?,?,?)",
                        (key, sequence, order_id, kind, json.dumps(payload, allow_nan=False)))

    def events(self, key, lease, after, limit):
        if type(after) is not int or not 0 <= after < 2**63 or type(limit) is not int or not 1 <= limit <= 256:
            raise ValueError("EVENT_CURSOR_INVALID")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key, lease)
            rows = self.db.execute(
                "SELECT sequence,id,kind,payload FROM f3m_order_events "
                "WHERE key=? AND sequence>? ORDER BY sequence LIMIT ?", (key, after, limit)
            ).fetchall()
        return [{"sequence": seq, "id": order_id, "kind": kind, "payload": strict_load(payload)}
                for seq, order_id, kind, payload in rows]

    def reserve(self, key, lease, intent):
        fields = {"id", "symbol", "side", "units", "stop_pips", "target_pips", "equity",
                  "used_margin", "required_margin", "free_margin", "observed_utc", "checkpoint_revision"}
        if not isinstance(intent, dict) or set(intent) != fields:
            raise ValueError("INTENT_FIELDS_INVALID")
        order_id = intent["id"]
        if (not isinstance(order_id, str) or not re.fullmatch("[A-Za-z0-9_|-]{1,80}", order_id)
            or not isinstance(intent["symbol"], str) or intent["symbol"] not in SYMBOLS
            or intent["side"] not in ("BUY", "SELL")):
            raise ValueError("INTENT_IDENTITY_INVALID")
        if type(intent["checkpoint_revision"]) is not int or intent["checkpoint_revision"] <= 0:
            raise ValueError("INTENT_CHECKPOINT_INVALID")
        if not all(numeric(intent[name]) for name in ("units", "stop_pips", "target_pips", "equity", "required_margin")):
            raise ValueError("INTENT_AMOUNT_INVALID")
        if not all(numeric(intent[name], zero=True) for name in ("used_margin", "free_margin")):
            raise ValueError("INTENT_AMOUNT_INVALID")
        observed = intent["observed_utc"]
        if not isinstance(observed, str) or not observed.endswith("Z"):
            raise ValueError("INTENT_TIMESTAMP_INVALID")
        at = datetime.fromisoformat(observed.replace("Z", "+00:00")).timestamp()
        payload = json.dumps(intent, sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = sha256(payload.encode()).hexdigest()

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key, lease)
            old = self.db.execute("SELECT digest FROM f3m_order_claims WHERE key=? AND id=?", (key, order_id)).fetchone()
            if old:
                if old[0] != digest:
                    raise ValueError("INTENT_ID_CONFLICT")
                return "RECONCILE"
            if self.pending(key) is not None:
                raise ValueError("PENDING_BROKER_RECONCILIATION")
            checkpoint = self.db.execute("SELECT version FROM checkpoints WHERE key=?", (key,)).fetchone()
            if checkpoint is None or checkpoint[0] != intent["checkpoint_revision"]:
                raise ValueError("INTENT_CHECKPOINT_MISMATCH")
            if not 0 <= self.clock() - at <= 10:
                raise ValueError("INTENT_TIMESTAMP_STALE")
            if (intent["required_margin"] > intent["free_margin"]
                or intent["used_margin"] + intent["required_margin"] > 0.5 * intent["equity"]):
                raise ValueError("MARGIN_LIMIT")
            self.db.execute("INSERT INTO f3m_order_claims VALUES (?,?,?,?,NULL)", (key, order_id, digest, payload))
            self._append_event(key, order_id, "RESERVED", {
                "symbol": intent["symbol"], "side": intent["side"],
                "checkpoint_revision": intent["checkpoint_revision"], "observed_utc": observed,
            })
        return "RESERVED"

    def resolve(self, key, lease, order_id, status, position_id):
        if status not in ("POSITION_CONFIRMED", "REJECTED_CONFIRMED") or not isinstance(order_id, str):
            raise ValueError("BROKER_RESULT_INVALID")
        if status == "POSITION_CONFIRMED":
            if type(position_id) is not int or not 0 < position_id < 2**63:
                raise ValueError("BROKER_POSITION_INVALID")
        elif position_id is not None:
            raise ValueError("BROKER_POSITION_INVALID")
        completion = json.dumps({"status": status, "position_id": position_id}, separators=(",", ":"))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key, lease)
            row = self.db.execute("SELECT result FROM f3m_order_claims WHERE key=? AND id=?", (key, order_id)).fetchone()
            if row is None or row[0] not in (None, completion):
                raise ValueError("BROKER_RESULT_CONFLICT")
            if row[0] is None:
                self.db.execute("UPDATE f3m_order_claims SET result=? WHERE key=? AND id=?", (completion, key, order_id))
                self._append_event(key, order_id, status, {"position_id": position_id})

    def record_close(self, key, lease, order_id, position_id, observed_utc):
        if (not isinstance(order_id, str) or type(position_id) is not int or not 0 < position_id < 2**63
            or not isinstance(observed_utc, str) or not observed_utc.endswith("Z")):
            raise ValueError("BROKER_CLOSE_INVALID")
        observed = datetime.fromisoformat(observed_utc.replace("Z", "+00:00")).timestamp()
        if not math.isfinite(observed) or observed > self.clock() + 5:
            raise ValueError("BROKER_CLOSE_INVALID")
        payload = {"position_id": position_id, "observed_utc": observed_utc}
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key, lease)
            row = self.db.execute("SELECT result,payload FROM f3m_order_claims WHERE key=? AND id=?",
                                  (key, order_id)).fetchone()
            if row is None or row[0] is None or strict_load(row[0]) != {
                "status": "POSITION_CONFIRMED", "position_id": position_id
            }:
                raise ValueError("BROKER_CLOSE_UNMATCHED")
            order_observation = strict_load(row[1])["observed_utc"]
            if observed < datetime.fromisoformat(order_observation.replace("Z", "+00:00")).timestamp():
                raise ValueError("BROKER_CLOSE_INVALID")
            earlier = self.db.execute(
                "SELECT payload FROM f3m_order_events WHERE key=? AND id=? AND kind='POSITION_CLOSED'",
                (key, order_id)).fetchone()
            if earlier is None:
                self._append_event(key, order_id, "POSITION_CLOSED", payload)
            elif strict_load(earlier[0]) != payload:
                raise ValueError("BROKER_CLOSE_CONFLICT")


class Bridge:
    def __init__(self, store, token, accounts, *, snapshot_provider=lambda: None,
                 token_digest=None, account_binding=None,history_provider=None,price_provider=None):
        self.accounts = {account_number(account) for account in accounts}
        if token_digest is None:
            if not self.accounts or len(token) < 32 or not token.isascii():
                raise ValueError("F3M_AUTH_CONFIGURATION_INVALID")
            token_digest = sha256(token.encode('ascii')).hexdigest()
        elif (self.accounts or token or not isinstance(token_digest, str) or not re.fullmatch('[a-f0-9]{64}', token_digest)
              or not isinstance(account_binding, str) or not re.fullmatch('[a-f0-9]{64}', account_binding)):
            raise ValueError("F3M_AUTH_CONFIGURATION_INVALID")
        self.store, self.token_digest, self.account_binding = store, token_digest, account_binding
        self.snapshot_provider = snapshot_provider
        self.history_provider=history_provider
        self.price_provider=price_provider
        self.active = set()

    async def handle(self, ws):
        claimed = None
        try:
            hello = strict_load(await asyncio.wait_for(ws.recv(), 10))
            if ws.request.path == PATH and hello == {"type": "health"}:
                await ws.send(json.dumps(HEALTH))
                return
            token = hello.get("token") if isinstance(hello, dict) else None
            if (not isinstance(token, str) or not token.isascii() or not 32 <= len(token) <= 256
                or not compare_digest(sha256(token.encode('ascii')).hexdigest(), self.token_digest)):
                raise ValueError("AUTH_FAILED")
            if hello.get("type") != "hello" or ws.request.path != PATH or hello.get("contract") != FROZEN_NATIVE:
                raise ValueError("F3M_CONTRACT_OR_PATH_INVALID")
            account = account_number(hello.get("account"))
            lease = hello.get("lease")
            allowed = account in self.accounts if self.account_binding is None else compare_digest(
                hmac.new(token.encode('ascii'), account.encode('ascii'), sha256).hexdigest(), self.account_binding)
            if not allowed or not isinstance(lease, str) or not re.fullmatch("[a-f0-9]{32}", lease):
                raise ValueError("F3M_ACCOUNT_OR_LEASE_INVALID")
            key = f"F3M:{account}:PORTFOLIO"
            if key in self.active:
                raise ValueError("LEASE_BUSY")
            version, state = self.store.acquire(key, lease)
            self.active.add(key)
            claimed = key
            await ws.send(json.dumps({"type": "ready", "revision": version, "state": state,
                                      "pending": self.store.pending(key)}, allow_nan=False))
            async for raw in ws:
                req = strict_load(raw)
                kind = req.get("type") if isinstance(req, dict) else None
                if kind == "ping":
                    self.store.touch(key, lease)
                    reply = {"type": "pong"}
                elif kind == "snapshot_get":
                    self.store.touch(key, lease)
                    reply = {"type": "snapshot", "data": self.snapshot_provider()}
                elif kind == "history_admission":
                    self.store.touch(key,lease)
                    if self.history_provider is None:raise ValueError("ADMISSION_HISTORY_UNAVAILABLE")
                    reply={"type":"history_admission",**self.history_provider(req.get("start"),req.get("end"))}
                elif kind == "price_manifest":
                    self.store.touch(key,lease)
                    reply={"type":"price_manifest",**(self.price_provider.manifest() if self.price_provider else {'ready':False,'reason':'PRICE_CACHE_NOT_INSTALLED'})}
                elif kind == "price_page":
                    self.store.touch(key,lease)
                    if self.price_provider is None:raise ValueError('PRICE_CACHE_NOT_INSTALLED')
                    reply={"type":"price_page",**self.price_provider.query(req.get('symbol'),req.get('start'),req.get('end'),req.get('dataset'))}
                elif kind == "save":
                    version = self.store.save(key, lease, req.get("base_revision"), req.get("client_revision"), req.get("state"))
                    reply = {"type": "ack", "revision": version, "client_revision": req["client_revision"]}
                elif kind == "reserve":
                    outcome = self.store.reserve(key, lease, req.get("intent"))
                    reply = {"type": "reservation", "status": outcome, "id": req["intent"]["id"]}
                elif kind == "resolve":
                    self.store.resolve(key, lease, req.get("id"), req.get("status"), req.get("position_id"))
                    reply = {"type": "resolved", "id": req["id"]}
                elif kind == "events":
                    events = self.store.events(key, lease, req.get("after"), req.get("limit"))
                    reply = {"type": "events", "after": req["after"], "events": events}
                elif kind == "record_close":
                    self.store.record_close(key, lease, req.get("id"), req.get("position_id"), req.get("observed_utc"))
                    reply = {"type": "close_recorded", "id": req["id"], "position_id": req["position_id"]}
                elif kind == "journal_append":
                    result = self.store.append_journal(key, lease, req.get("stream"), req.get("after"), req.get("records"))
                    reply = {"type": "journal_ack", "stream": req["stream"], "after": req["after"], **result}
                elif kind == "journal_read":
                    result = self.store.read_journal(key, lease, req.get("stream"), req.get("after"), req.get("limit"))
                    reply = {"type": "journal_page", "stream": req["stream"], "after": req["after"], **result}
                else:
                    raise ValueError("MESSAGE_INVALID")
                await ws.send(json.dumps(reply, allow_nan=False))
        except (ValueError, TypeError, OverflowError) as error:
            code = str(error)
            with suppress(Exception):
                await ws.send(json.dumps({"type": "error", "code": code if re.fullmatch("[A-Z0-9_]+", code) else "MESSAGE_INVALID"}))
            with suppress(Exception):
                await ws.close(code=1008)
        except Exception:
            with suppress(Exception):
                await ws.close(code=1011)
        finally:
            if claimed is not None:
                self.active.remove(claimed)


async def health_only(ws):
    try:
        request = strict_load(await asyncio.wait_for(ws.recv(), 5))
        if ws.request.path == PATH and request == {"type": "health"}:
            await ws.send(json.dumps(HEALTH))
        else:
            await ws.close(code=1008, reason="F3M_PORTFOLIO_DISABLED")
    except Exception:
        with suppress(Exception):
            await ws.close(code=1008, reason="F3M_PORTFOLIO_DISABLED")


async def main():
    port = int(os.environ["F3M_BRIDGE_PORT"])
    if os.environ.get("F3M_BRIDGE_HEALTH_ONLY") == "1":
        async with serve(health_only, "127.0.0.1", port, max_size=4096):
            await asyncio.Future()
        return
    token = os.environ.get("F3M_BRIDGE_TOKEN", "")
    accounts = [a for a in os.environ.get("F3M_BRIDGE_ACCOUNTS", "").split(",") if a]
    path = Path(os.environ["F3M_BRIDGE_STATE_DIR"])
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    from .history_admission import HistoricalAdmission
    from research.f3m_cloud_port_20261219.price_cache import PriceCache
    prices=PriceCache(path/'frozen-price-cache.sqlite3')
    history=HistoricalAdmission(Path(__file__).resolve().parents[2]/"f3m_cloud_port_20261219/archived_admission_mask.json.gz",path/"f3m-admission-tail.json.gz")
    latest = None
    async def publish_history():
        while True:
            try:await asyncio.to_thread(history.refresh)
            except Exception as e:print("F3M_HISTORY_NOT_READY",type(e).__name__,str(e),flush=True)
            await asyncio.sleep(60)
    async def publish():
        nonlocal latest
        from cbot_bridge import feeds
        while True:
            try:
                latest = await asyncio.to_thread(feeds.snapshot)
            except Exception:
                latest = None
            await asyncio.sleep(60)
    bridge = Bridge(PortfolioStore(path / "f3m-portfolios.sqlite3"), token, accounts,
                    token_digest=os.environ.get("F3M_BRIDGE_TOKEN_SHA256"),
                    account_binding=os.environ.get("F3M_BRIDGE_ACCOUNT_BINDING"), snapshot_provider=lambda: latest,history_provider=history.query,price_provider=prices)
    async with serve(bridge.handle, "127.0.0.1", port):
        await asyncio.gather(publish(),publish_history())


if __name__ == "__main__":
    asyncio.run(main())
