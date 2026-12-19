"""Read-only, standalone F3M Cloud bridge probe; never authenticates an account."""
import argparse
import asyncio
import json
from urllib.parse import urlsplit

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

HEALTH = {"type": "health", "service": "f3m-portfolio", "protocol": 1}
PATH = "/f3m/portfolio"


def endpoint(value):
    url = urlsplit(value)
    if (url.scheme != "wss" or not url.hostname or url.port != 25345 or url.path != PATH
        or url.username is not None or url.password is not None or url.query or url.fragment):
        raise ValueError("Use the credential-free F3M WSS endpoint on Cloud port 25345")
    return value


def strict_load(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate health response key")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("Non-finite health response")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


async def check_route(value, *, test_loopback=False):
    url = urlsplit(value)
    if test_loopback:
        if (url.scheme != "ws" or url.hostname not in {"127.0.0.1", "::1", "localhost"}
            or not url.port or url.path != PATH or url.username is not None
            or url.password is not None or url.query or url.fragment):
            raise ValueError("Test transport must be a credential-free loopback URL")
    else:
        endpoint(value)
    async with connect(value, open_timeout=8, close_timeout=2, max_size=4096) as ws:
        await ws.send('{"type":"health"}')
        response = strict_load(await asyncio.wait_for(ws.recv(), 6))
        if response != HEALTH:
            raise ValueError("Endpoint did not identify as the F3 Medium portfolio bridge")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint", type=endpoint)
    args = parser.parse_args()
    try:
        asyncio.run(check_route(args.endpoint))
    except (OSError, TimeoutError, ValueError, WebSocketException) as exc:
        parser.exit(1, f"F3M WSS verification failed: {exc}\n")
    print("PASS TLS WebSocket, Cloud port 25345, and F3M portfolio health protocol; account execution not tested")
