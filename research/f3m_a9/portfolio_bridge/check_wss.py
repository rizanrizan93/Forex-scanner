"""Check the F3 Medium bridge route without credentials, checkpoints or orders."""
import argparse
import asyncio
from urllib.parse import urlsplit

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from cbot_bridge.server import strict_load
from .server import HEALTH, PATH


async def check_route(endpoint):
    async with connect(endpoint, open_timeout=8, close_timeout=2, max_size=4096) as ws:
        await ws.send('{"type":"health"}')
        response = strict_load(await asyncio.wait_for(ws.recv(), 6))
        if response != HEALTH:
            raise ValueError("Endpoint did not identify as the F3 Medium portfolio bridge")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint")
    args = parser.parse_args()
    url = urlsplit(args.endpoint)
    if (url.scheme != "wss" or not url.hostname or url.path != PATH
        or url.username is not None or url.password is not None or url.query or url.fragment):
        parser.error("Use the WSS portfolio endpoint without credentials or extra parameters.")
    try:
        asyncio.run(check_route(args.endpoint))
    except (OSError, TimeoutError, ValueError, WebSocketException) as exc:
        parser.exit(1, f"F3M WSS verification failed: {exc}\n")
    print("PASS TLS WebSocket and F3M portfolio protocol")
