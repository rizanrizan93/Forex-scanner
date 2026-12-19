import asyncio
import json

import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from .server import Bridge, PortfolioStore, FROZEN_NATIVE
from .test_server import ACCOUNT, KEY, LEASE, TOKEN


def record(kind="Event", **data):
    return {"Kind": kind, "Data": data}


def test_journal_survives_process_restart_and_lost_ack(tmp_path):
    path = tmp_path / "p.sqlite"
    store = PortfolioStore(path)
    store.acquire(KEY, LEASE)
    batch = [record("Header", Build="same-build", Order="No"), record(Minute="2026-12-19T00:00:00Z")]
    assert store.append_journal(KEY, LEASE, "F3M_No_build", 0, batch) == {"committed_through": 2, "head": 2}
    store.db.close()
    store = PortfolioStore(path)
    store.acquire(KEY, LEASE)
    # Server committed but the client did not observe its ACK before restart.
    assert store.append_journal(KEY, LEASE, "F3M_No_build", 0, batch)["head"] == 2
    store.append_journal(KEY, LEASE, "F3M_No_build", 2, [record("Ready")])
    assert store.append_journal(KEY, LEASE, "F3M_No_build", 0, batch) == {"committed_through": 2, "head": 3}
    page = store.read_journal(KEY, LEASE, "F3M_No_build", 0, 1)
    assert page == {"head": 3, "records": [{"sequence": 1, "record": batch[0]}]}
    assert [row["sequence"] for row in store.read_journal(KEY, LEASE, "F3M_No_build", 1, 128)["records"]] == [2, 3]
    assert store.read_journal(KEY, LEASE, "F3M_Yes_build", 0, 128)["head"] == 0
    other = "F3M:1235:PORTFOLIO"
    store.acquire(other, LEASE)
    assert store.read_journal(other, LEASE, "F3M_No_build", 0, 128)["head"] == 0
    store.db.close()


def test_journal_rejects_conflicts_gaps_bad_lease_and_bad_payload(tmp_path):
    store = PortfolioStore(tmp_path / "p.sqlite")
    store.acquire(KEY, LEASE)
    store.append_journal(KEY, LEASE, "s", 0, [record("Header")])
    cases = [
        (0, [record("Ready")], "JOURNAL_RETRY_CONFLICT"),
        (0, [record("Header"), record("Ready")], "JOURNAL_RETRY_CONFLICT"),
        (2, [record()], "JOURNAL_CURSOR_GAP"),
        (True, [record()], "JOURNAL_CURSOR_INVALID"),
        (1, [], "JOURNAL_BATCH_INVALID"),
        (1, [{"Kind": "ExecuteOrder", "Data": {}}], "JOURNAL_RECORD_INVALID"),
        (1, [{"Kind": "Event", "Data": None}], "JOURNAL_RECORD_INVALID"),
        (1, [record(Big="x" * (512 * 1024))], "JOURNAL_BATCH_TOO_LARGE"),
    ]
    for after, records, error in cases:
        with pytest.raises(ValueError, match=error):
            store.append_journal(KEY, LEASE, "s", after, records)
    with pytest.raises(ValueError, match="LEASE_EXPIRED"):
        store.append_journal(KEY, "b" * 32, "s", 1, [record()])
    assert store.read_journal(KEY, LEASE, "s", 0, 128)["head"] == 1
    store.db.close()


def test_journal_protocol_roundtrip(tmp_path):
    async def run():
        store = PortfolioStore(tmp_path / "p.sqlite")
        try:
            bridge = Bridge(store, TOKEN, [ACCOUNT])
            async with serve(bridge.handle, "127.0.0.1", 0) as server:
                port = server.sockets[0].getsockname()[1]
                async with connect(f"ws://127.0.0.1:{port}/f3m/portfolio") as ws:
                    await ws.send(json.dumps({"type": "hello", "account": ACCOUNT, "token": TOKEN,
                                             "lease": LEASE, "contract": FROZEN_NATIVE}))
                    assert json.loads(await ws.recv())["type"] == "ready"
                    for _ in range(2):
                        await ws.send(json.dumps({"type": "journal_append", "stream": "s", "after": 0,
                                                 "records": [record("Header")]}))
                        assert json.loads(await ws.recv()) == {"type": "journal_ack", "stream": "s",
                                                              "after": 0, "committed_through": 1, "head": 1}
                    await ws.send(json.dumps({"type": "journal_read", "stream": "s", "after": 0, "limit": 128}))
                    assert json.loads(await ws.recv())["records"] == [{"sequence": 1, "record": record("Header")}]
        finally:
            store.db.close()
    asyncio.run(run())


def test_hashed_token_account_binding_and_snapshot(tmp_path):
    import hashlib
    import hmac
    async def run():
        store=PortfolioStore(tmp_path / "binding.sqlite")
        snapshot={"ProducedUtc":"2026-12-19T09:00:00Z", "ForexFactoryOk":False}
        bridge=Bridge(store,"",[],token_digest=hashlib.sha256(TOKEN.encode()).hexdigest(),
                      account_binding=hmac.new(TOKEN.encode(),ACCOUNT.encode(),hashlib.sha256).hexdigest(),
                      snapshot_provider=lambda:snapshot)
        try:
            async with serve(bridge.handle,"127.0.0.1",0) as server:
                url=f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}/f3m/portfolio"
                hello={"type":"hello","account":ACCOUNT,"token":TOKEN,"lease":LEASE,"contract":FROZEN_NATIVE}
                for changes,code in [({"token":"x"*40},"AUTH_FAILED"),({"account":"5678"},"F3M_ACCOUNT_OR_LEASE_INVALID")]:
                    async with connect(url) as ws:
                        await ws.send(json.dumps(hello|changes))
                        assert json.loads(await ws.recv())["code"]==code
                        await ws.wait_closed()
                async with connect(url) as ws:
                    await ws.send(json.dumps(hello))
                    assert json.loads(await ws.recv())["type"]=="ready"
                    await ws.send('{"type":"snapshot_get"}')
                    assert json.loads(await ws.recv())=={"type":"snapshot","data":snapshot}
        finally:store.db.close()
    asyncio.run(run())
