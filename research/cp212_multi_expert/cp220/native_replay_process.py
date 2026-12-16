"""Optional shared host slots for independent native replay processes."""
import contextlib
import os
from pathlib import Path
import subprocess
import time


@contextlib.contextmanager
def replay_slot():
    directory = os.environ.get("RIZAN_REPLAY_SLOTS_DIR")
    if not directory:
        yield
        return

    import fcntl

    count = int(os.environ.get("RIZAN_REPLAY_CONCURRENCY", "3"))
    if count < 1:
        raise ValueError("RIZAN_REPLAY_CONCURRENCY must be positive")
    slots = Path(directory)
    slots.mkdir(parents=True, exist_ok=True)
    while True:
        for index in range(count):
            with (slots / f"slot-{index}.lock").open("a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                yield
                return
        time.sleep(1)


def run_native(command, **kwargs):
    with replay_slot():
        return subprocess.run(command, check=True, **kwargs)
