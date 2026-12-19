from datetime import datetime, timezone
import json

import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from .server import Bridge, FROZEN_NATIVE, MODEL, PortfolioStore


ACCOUNT = "1234"
KEY = f"F3M:{ACCOUNT}:PORTFOLIO"
LEASE = "a" * 32
TOKEN = "test-only-demo-token-never-deployed"


def checkpoint(revision=1):
    return {
        "Schema": 1, "AccountNumber": int(ACCOUNT), "Revision": revision,
        "ContractHash": FROZEN_NATIVE, "ExecutionModel": MODEL,
    }


def intent(now, **updates):
    return {
        "id": "F3M-SAMPLE-1", "symbol": "XAUUSD", "side": "BUY", "units": 1,
        "stop_pips": 100, "target_pips": 200, "equity": 100, "used_margin": 40,
        "required_margin": 10, "free_margin": 60, "checkpoint_revision": 1,
        "observed_utc": datetime.fromtimestamp(now, timezone.utc).isoformat().replace("+00:00", "Z"),
    } | updates


def test_order_claim_recovers_across_vps_restart(tmp_path):
    now = [1_785_000_000.0]
    path = tmp_path / "portfolio.sqlite"
    store = PortfolioStore(path, clock=lambda: now[0])
    store.acquire(KEY, LEASE)
    assert store.save(KEY, LEASE, 0, 1, checkpoint()) == 1
    first = intent(now[0])
    assert store.reserve(KEY, LEASE, first) == "RESERVED"
    store.db.close()

    store = PortfolioStore(path, clock=lambda: now[0])
    other = "b" * 32
    with pytest.raises(ValueError, match="LEASE_BUSY"):
        store.acquire(KEY, other)
    now[0] += 46
    assert store.acquire(KEY, other) == (1, checkpoint())
    assert store.pending(KEY) == first
    assert store.reserve(KEY, other, first) == "RECONCILE"
    with pytest.raises(ValueError, match="PENDING_BROKER_RECONCILIATION"):
        store.reserve(KEY, other, intent(now[0], id="F3M-SAMPLE-2"))
    with pytest.raises(ValueError, match="LEASE_EXPIRED"):
        store.resolve(KEY, LEASE, first["id"], "POSITION_CONFIRMED", 1001)

    assert [item["kind"] for item in store.events(KEY, other, 0, 10)] == ["RESERVED"]
    store.resolve(KEY, other, first["id"], "POSITION_CONFIRMED", 1001)
    store.resolve(KEY, other, first["id"], "POSITION_CONFIRMED", 1001)
    closed = intent(now[0])["observed_utc"]
    with pytest.raises(ValueError, match="BROKER_CLOSE_UNMATCHED"):
        store.record_close(KEY, other, first["id"], 2001, closed)
    store.record_close(KEY, other, first["id"], 1001, closed)
    store.record_close(KEY, other, first["id"], 1001, closed)
    with pytest.raises(ValueError, match="BROKER_CLOSE_CONFLICT"):
        store.record_close(KEY, other, first["id"], 1001, first["observed_utc"])
    assert [item["kind"] for item in store.events(KEY, other, 1, 10)] == ["POSITION_CONFIRMED", "POSITION_CLOSED"]
    secondary = "F3M:1235:PORTFOLIO"
    store.acquire(secondary, other)
    assert store.events(secondary, other, 0, 10) == []
    with pytest.raises(ValueError, match="BROKER_RESULT_CONFLICT"):
        store.resolve(KEY, other, first["id"], "REJECTED_CONFIRMED", None)
    assert store.pending(KEY) is None
    assert store.reserve(KEY, other, first) == "RECONCILE"
    assert store.reserve(KEY, other, intent(now[0], id="F3M-SAMPLE-2")) == "RESERVED"
    store.db.close()


def test_order_margin_freshness_and_id_binding(tmp_path):
    now = 1_785_000_000.0
    store = PortfolioStore(tmp_path / "p.sqlite", clock=lambda: now)
    store.acquire(KEY, LEASE)
    with pytest.raises(ValueError, match="INTENT_CHECKPOINT_MISMATCH"):
        store.reserve(KEY, LEASE, intent(now))
    assert store.save(KEY, LEASE, 0, 1, checkpoint()) == 1
    with pytest.raises(ValueError, match="INTENT_CHECKPOINT_MISMATCH"):
        store.reserve(KEY, LEASE, intent(now, checkpoint_revision=2))
    with pytest.raises(ValueError, match="MARGIN_LIMIT"):
        store.reserve(KEY, LEASE, intent(now, required_margin=10.01))
    with pytest.raises(ValueError, match="INTENT_TIMESTAMP_STALE"):
        store.reserve(KEY, LEASE, intent(now - 11))
    with pytest.raises(ValueError, match="INTENT_TIMESTAMP_STALE"):
        store.reserve(KEY, LEASE, intent(now + 1))
    with pytest.raises(ValueError, match="INTENT_IDENTITY_INVALID"):
        store.reserve(KEY, LEASE, intent(now, symbol="GBPUSD"))
    assert store.reserve(KEY, LEASE, intent(now)) == "RESERVED"
    with pytest.raises(ValueError, match="INTENT_ID_CONFLICT"):
        store.reserve(KEY, LEASE, intent(now, units=2))
    store.db.close()


def test_websocket_portfolio_auth_cas_and_ack_loss(tmp_path):
    import asyncio

    async def scenario():
        now = 1_785_000_000.0
        store = PortfolioStore(tmp_path / "portfolios.sqlite", clock=lambda: now)
        bridge = Bridge(store, TOKEN, [ACCOUNT])
        async with serve(bridge.handle, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            url = f"ws://127.0.0.1:{port}/f3m/portfolio"
            hello = {"type": "hello", "token": TOKEN, "account": ACCOUNT, "lease": LEASE, "contract": FROZEN_NATIVE}
            async with connect(url) as ws:
                await ws.send(json.dumps(hello | {"account": "999"}))
                assert json.loads(await ws.recv()) == {"type": "error", "code": "F3M_ACCOUNT_OR_LEASE_INVALID"}
                await ws.wait_closed()
            async with connect(url) as ws:
                await ws.send(json.dumps(hello | {"contract": "legacy"}))
                assert json.loads(await ws.recv()) == {"type": "error", "code": "F3M_CONTRACT_OR_PATH_INVALID"}
                await ws.wait_closed()
            async with connect(url) as ws:
                await ws.send(json.dumps(hello))
                assert json.loads(await ws.recv()) == {"type": "ready", "state": None, "revision": 0, "pending": None}
                save = {"type": "save", "base_revision": 0, "client_revision": 1, "state": checkpoint()}
                for _ in range(2):
                    await ws.send(json.dumps(save))
                    assert json.loads(await ws.recv()) == {"type": "ack", "revision": 1, "client_revision": 1}
                wire = {"type": "reserve", "intent": intent(now)}
                await ws.send(json.dumps(wire))
                assert json.loads(await ws.recv())["status"] == "RESERVED"
                async with connect(url) as duplicate:
                    await duplicate.send(json.dumps(hello))
                    assert json.loads(await duplicate.recv()) == {"type": "error", "code": "LEASE_BUSY"}
                    await duplicate.wait_closed()
            async with connect(url) as ws:
                await ws.send(json.dumps(hello))
                assert json.loads(await ws.recv())["pending"] == intent(now)
                await ws.send(json.dumps(wire))
                assert json.loads(await ws.recv())["status"] == "RECONCILE"
        store.db.close()

    asyncio.run(scenario())
