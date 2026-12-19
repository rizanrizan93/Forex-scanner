"""Run the native .NET client against a fresh local bridge with synthetic inputs."""
import argparse
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosedError

from .check_wss import check_route
from .server import Bridge, PortfolioStore, health_only


async def main(dotnet, fixture):
    async with serve(health_only, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        endpoint = f"ws://127.0.0.1:{port}/f3m/portfolio"
        await check_route(endpoint, test_loopback=True)
        async with connect(endpoint) as ws:
            await ws.send('{"type":"hello"}')
            try:
                await ws.recv()
            except ConnectionClosedError as exc:
                if exc.rcvd is None or exc.rcvd.code != 1008 or exc.rcvd.reason != "F3M_PORTFOLIO_DISABLED":
                    raise
            else:
                raise RuntimeError("Health-only service accepted a portfolio hello")
        print("PASS isolated health-only service refuses portfolio authorization", flush=True)
    with TemporaryDirectory() as folder:
        store = PortfolioStore(Path(folder) / "f3m-portfolios.sqlite3")
        token = "synthetic-local-integration-token"
        bridge = Bridge(store, token, ["1234", "1235", "1236"])
        try:
            async with serve(bridge.handle, "127.0.0.1", 0) as server:
                port = server.sockets[0].getsockname()[1]
                endpoint = f"ws://127.0.0.1:{port}/f3m/portfolio"
                await check_route(endpoint, test_loopback=True)
                print("PASS credential-free F3M health probe", flush=True)
                child = await asyncio.create_subprocess_exec(dotnet, fixture, endpoint, token)
                try:
                    outcome = await asyncio.wait_for(child.wait(), 35)
                except TimeoutError:
                    child.kill()
                    await child.wait()
                    raise
                if outcome:
                    raise RuntimeError(f".NET loopback fixture exited with {outcome}")
        finally:
            store.db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dotnet")
    parser.add_argument("fixture")
    args = parser.parse_args()
    asyncio.run(main(args.dotnet, args.fixture))
