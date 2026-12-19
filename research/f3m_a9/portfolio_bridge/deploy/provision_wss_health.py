"""Provision the dedicated F3M WSS health route; portfolio sessions remain disabled."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time

from nginx_layout import tls_server_close


HOST = "rizan-bridge.duckdns.org"
UNIT = "rizan-f3m-bridge.service"
ROOT = Path("/opt/rizan-f3m")
UNIT_PATH = Path("/etc/systemd/system") / UNIT
SNIPPET = Path("/etc/nginx/snippets/rizan-f3m-portfolio.conf")
BACKUPS = Path("/var/backups/rizan-f3m")
EXISTING = ("rizan-cbot-bridge.service", "rizan-btc10-bridge.service",
            "rizan-buy050-bridge.service", "rizan-bootstrap125-bridge.service")


def run(*args):
    result = subprocess.run(args, check=False, text=True, capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError(f"COMMAND_FAILED:{Path(args[0]).name}:{args[1]}")
    return result.stdout


def existing_services():
    return [run("systemctl", "show", "--property=ExecMainStartTimestampMonotonic",
                "--property=ActiveState", service) for service in EXISTING]


def available_site():
    config = run("nginx", "-T")
    if re.search(r"location\s+=\s+/f3m/portfolio\s*\{", config):
        raise RuntimeError("F3M_ROUTE_ALREADY_PRESENT")
    candidates = []
    for path in {Path(name).resolve() for name in re.findall(r"^# configuration file (.+):$", config, re.M)}:
        content = path.read_text()
        end = tls_server_close(content)
        if end is not None and re.search(rf"server_name\s+{re.escape(HOST)}\s*;", content):
            candidates.append((path, content, end))
    if len(candidates) != 1:
        raise RuntimeError("TLS_SITE_NOT_UNIQUE")
    return candidates[0]


def atomic_site(path, text):
    metadata = path.stat()
    with NamedTemporaryFile(mode="w", dir=path.parent, prefix=".f3m-", delete=False) as tmp:
        staged = Path(tmp.name)
        tmp.write(text)
    try:
        os.chmod(staged, metadata.st_mode & 0o777)
        os.chown(staged, metadata.st_uid, metadata.st_gid)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def main(source):
    if os.geteuid() != 0:
        raise RuntimeError("ROOT_REQUIRED")
    os.umask(0o022)
    if any(path.exists() or path.is_symlink() for path in
           (ROOT, UNIT_PATH, SNIPPET, Path("/etc/rizan/f3m-bridge.env"))):
        raise RuntimeError("INSTALL_ALREADY_PRESENT")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 25353))

    site, original, end = available_site()
    before = existing_services()
    deploy = Path(__file__).resolve().parent
    BACKUPS.mkdir(mode=0o700, exist_ok=True)
    with open(BACKUPS / f"nginx-before-{time.time_ns()}.conf", "x", opener=private_file) as backup:
        backup.write(original)

    site_changed = False
    try:
        ROOT.mkdir()
        for relative in ("cbot_bridge", "research"):
            source_dir, target_dir = source / relative, ROOT / relative
            for item in source_dir.rglob("*.py"):
                if item.name == "nginx_layout.py" or item.parent.name == "deploy":
                    continue
                if item.is_symlink():
                    raise RuntimeError("SOURCE_SYMLINK_REFUSED")
                destination = target_dir / item.relative_to(source_dir)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(item, destination)
        run("python3", "-m", "venv", str(ROOT / ".venv"))
        python = str(ROOT / ".venv/bin/python")
        run(python, "-m", "pip", "install", "--disable-pip-version-check", "websockets==15.0.1")
        shutil.copyfile(deploy / UNIT, UNIT_PATH)
        UNIT_PATH.chmod(0o644)
        run("systemctl", "daemon-reload")
        run("systemctl", "start", UNIT)
        probe = "import asyncio; from research.f3m_a9.portfolio_bridge.check_wss import check_route; asyncio.run(check_route('ws://127.0.0.1:25353/f3m/portfolio'))"
        for attempt in range(8):
            try:
                run(python, "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r}); {probe}")
                break
            except RuntimeError:
                if attempt == 7:
                    raise RuntimeError("F3M_LOOPBACK_UNAVAILABLE") from None
                time.sleep(0.5)

        if site.read_text() != original:
            raise RuntimeError("TLS_SITE_CHANGED")
        shutil.copyfile(deploy / "nginx-f3m-location.conf", SNIPPET)
        atomic_site(site, original[:end] + f"\n    include {SNIPPET};\n" + original[end:])
        site_changed = True
        run("nginx", "-t")
        run("systemctl", "reload", "nginx")
        public_probe = probe.replace("ws://127.0.0.1:25353", f"wss://{HOST}:25345")
        run(python, "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r}); {public_probe}")
        if existing_services() != before:
            raise RuntimeError("EXISTING_BRIDGE_STATE_CHANGED")
        run("systemctl", "enable", UNIT)
    except Exception:
        if site_changed:
            atomic_site(site, original)
        SNIPPET.unlink(missing_ok=True)
        if site_changed:
            run("nginx", "-t")
            run("systemctl", "reload", "nginx")
        if UNIT_PATH.exists():
            run("systemctl", "disable", "--now", UNIT)
            UNIT_PATH.unlink()
            run("systemctl", "daemon-reload")
        if ROOT.exists():
            shutil.rmtree(ROOT)
        raise
    print(f"F3M_VPS_WSS_HEALTH_PASS wss://{HOST}:25345/f3m/portfolio")


def private_file(path, flags):
    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
