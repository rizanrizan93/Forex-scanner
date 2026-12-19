"""Isolated loopback transport for a frozen F3 Medium portfolio."""
import asyncio
from contextlib import suppress
from datetime import datetime, timezone
from hashlib import sha256
from hmac import compare_digest
import json
import math
import os
from pathlib import Path
import re
import time

from websockets.asyncio.server import serve

from cbot_bridge.server import Store, strict_load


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


class PortfolioStore(Store):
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
        self.db.commit()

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
        return "RESERVED"

    def resolve(self, key, lease, order_id, status, position_id):
        if status not in ("POSITION_CONFIRMED", "REJECTED_CONFIRMED") or not isinstance(order_id, str):
            raise ValueError("BROKER_RESULT_INVALID")
        if status == "POSITION_CONFIRMED":
            if type(position_id) is not int or position_id <= 0:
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


class Bridge:
    def __init__(self, store, token, accounts):
        self.accounts = {account_number(account) for account in accounts}
        if not self.accounts or len(token) < 32 or not token.isascii():
            raise ValueError("F3M_AUTH_CONFIGURATION_INVALID")
        self.store, self.token = store, token.encode("ascii")
        self.active = set()

    async def handle(self, ws):
        claimed = None
        try:
            hello = strict_load(await asyncio.wait_for(ws.recv(), 10))
            if ws.request.path == PATH and hello == {"type": "health"}:
                await ws.send(json.dumps(HEALTH))
                return
            token = hello.get("token") if isinstance(hello, dict) else None
            if not isinstance(token, str) or not compare_digest(token.encode(), self.token):
                raise ValueError("AUTH_FAILED")
            if hello.get("type") != "hello" or ws.request.path != PATH or hello.get("contract") != FROZEN_NATIVE:
                raise ValueError("F3M_CONTRACT_OR_PATH_INVALID")
            account = account_number(hello.get("account"))
            lease = hello.get("lease")
            if account not in self.accounts or not isinstance(lease, str) or not re.fullmatch("[a-f0-9]{32}", lease):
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
                elif kind == "save":
                    version = self.store.save(key, lease, req.get("base_revision"), req.get("client_revision"), req.get("state"))
                    reply = {"type": "ack", "revision": version, "client_revision": req["client_revision"]}
                elif kind == "reserve":
                    outcome = self.store.reserve(key, lease, req.get("intent"))
                    reply = {"type": "reservation", "status": outcome, "id": req["intent"]["id"]}
                elif kind == "resolve":
                    self.store.resolve(key, lease, req.get("id"), req.get("status"), req.get("position_id"))
                    reply = {"type": "resolved", "id": req["id"]}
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
    accounts = os.environ.get("F3M_BRIDGE_ACCOUNTS", "").split(",")
    path = Path(os.environ["F3M_BRIDGE_STATE_DIR"])
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    bridge = Bridge(PortfolioStore(path / "f3m-portfolios.sqlite3"), token, accounts)
    async with serve(bridge.handle, "127.0.0.1", port):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
