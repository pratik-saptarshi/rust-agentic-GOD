
import os
import re
import sys
import json
import stat
import time
import math
import hashlib
import tempfile
import datetime
import subprocess
from pathlib import Path

HOME = Path.home()
BASE = HOME / ".local/state/cargo-watchdog"
DEPLOY = BASE / "deployment-v1"
WD = BASE / "v1.1.1/watchdog-v1.1.1.py"
HEARTBEAT = WD.parent / "heartbeat.json"

EXPECTED = (
    "db620ed87f9f3b56ad65a4adfc37c467"
    "89cb3232f661831c4b4f52dca9286dcb"
)

def now():
    return datetime.datetime.now(
        datetime.timezone.utc
    )

def logger(message):
    subprocess.run(
        [
            "/usr/bin/logger",
            "-p", "user.err",
            "-t", "cargo-watchdog-service",
            str(message)[:1800],
        ],
        timeout=5,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def boot_identity():
    raw = subprocess.check_output(
        ["/usr/sbin/sysctl", "-n", "kern.boottime"],
        text=True,
        timeout=10
    )
    m = re.search(
        r"sec\s*=\s*(\d+),\s*usec\s*=\s*(\d+)",
        raw
    )
    if not m:
        raise RuntimeError("Boot identity unavailable")
    return m.group(1) + ":" + m.group(2)

def safe_json(path):
    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    )
    with os.fdopen(fd, "rb") as f:
        s = os.fstat(f.fileno())
        if (
            not stat.S_ISREG(s.st_mode)
            or s.st_uid != os.getuid()
            or s.st_nlink != 1
            or s.st_mode & 0o077
            or s.st_size > 65536
        ):
            raise RuntimeError("Unsafe record: " + str(path))
        return json.loads(f.read(65537))

def atomic_json(path, record):
    fd, name = tempfile.mkstemp(
        prefix=".observer-",
        dir=DEPLOY
    )
    p = Path(name)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(record, f)
            f.write(chr(10))
            f.flush()
            os.fsync(f.fileno())
        os.replace(p, path)
        fd = os.open(
            DEPLOY,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if p.exists():
            p.unlink()

def watchdog():
    if hashlib.sha256(
        WD.read_bytes()
    ).hexdigest() != EXPECTED:
        raise RuntimeError("Watchdog fingerprint mismatch")

    p = subprocess.run(
        [
            "/opt/homebrew/bin/python3",
            str(WD), "--quiet"
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=90
    )

    if p.returncode:
        raise RuntimeError(
            "Watchdog exit "
            + str(p.returncode)
            + ": " + p.stderr[-1000:]
        )

def observer():
    boot = boot_identity()
    timestamp = now()
    level = "NORMAL"
    age = None
    reason = "Heartbeat current"

    previous_path = DEPLOY / "observer.json"

    try:
        previous = safe_json(previous_path)
    except Exception:
        previous = {}

    try:
        hb = safe_json(HEARTBEAT)

        if (
            hb["version"] != "1.1.1-observation-candidate"
            or hb["observation_only"] is not True
        ):
            raise RuntimeError("Unexpected heartbeat schema")

        if hb["boot"] != boot:
            raise RuntimeError("Heartbeat from previous boot")

        observed = datetime.datetime.fromisoformat(
            hb["timestamp_utc"]
        )

        age = (
            timestamp - observed
        ).total_seconds()

        if not math.isfinite(age) or age < -5:
            raise RuntimeError("Invalid heartbeat timestamp")

        if age > 120:
            level = "CRITICAL"
            reason = "Heartbeat stale"

        elif age > 60:
            level = "WARNING"
            reason = "Heartbeat overdue"

        elif hb["status"] == "CRITICAL":
            level = "CRITICAL"
            reason = "Watchdog reports critical condition"

        elif hb["status"] in ("WARNING", "ELEVATED"):
            level = "WARNING"
            reason = "Watchdog reports degraded condition"

        elif hb["status"] != "NORMAL":
            raise RuntimeError("Unknown heartbeat status")

    except Exception as exc:
        level = "CRITICAL"
        reason = str(exc)

    # Startup grace for a newly started observer.
    # A wake or scheduling gap may still produce a
    # legitimate freshness warning.
    stamp = time.monotonic()

    if previous.get("boot") != boot:
        first_seen = stamp
    else:
        first_seen = previous.get(
            "first_seen", stamp
        )

    if (
        level == "CRITICAL"
        and age is None
        and stamp - first_seen < 120
    ):
        level = "WARNING"
        reason = "Startup grace: " + reason

    key = level + ":" + reason

    last_key = previous.get("last_alert_key")
    last_sent = previous.get("last_alert_monotonic")
    delivery_error = None

    if previous.get("boot") != boot:
        last_key = None
        last_sent = None

    if level == "CRITICAL":
        if (
            last_key != key
            or last_sent is None
            or stamp - last_sent >= 900
        ):
            try:
                logger("HEARTBEAT " + reason)
                last_key = key
                last_sent = stamp
            except Exception as exc:
                delivery_error = str(exc)
    else:
        last_key = None
        last_sent = None

    atomic_json(previous_path, {
        "schema_version": 1,
        "timestamp_utc": timestamp.isoformat(),
        "boot": boot,
        "pid": os.getpid(),
        "status": level,
        "reason": reason,
        "heartbeat_age_seconds": age,
        "first_seen": first_seen,
        "last_alert_key": last_key,
        "last_alert_monotonic": last_sent,
        "delivery_error": delivery_error,
        "observation_only": True,
    })

try:
    if os.geteuid() == 0:
        raise RuntimeError("Refusing root execution")

    if sys.argv[1:] == ["watchdog"]:
        watchdog()
    elif sys.argv[1:] == ["observer"]:
        observer()
    else:
        raise RuntimeError("Unknown service mode")

except Exception as exc:
    try:
        logger("SERVICE FAILURE: " + str(exc))
    except Exception:
        pass
    sys.exit(1)
