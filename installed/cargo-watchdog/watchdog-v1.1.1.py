#!/opt/homebrew/bin/python3

"""Boot-aware, observation-only Cargo watchdog."""

import os
import sys
import stat
import json
import time
import math
import re
import fcntl
import hashlib
import plistlib
import tempfile
import argparse
import subprocess
import importlib.util
import importlib.machinery

from pathlib import Path

VERSION = "1.1.1-observation-candidate"

HOME = Path.home()

BASE = HOME / ".local/state/cargo-watchdog/v1.1.1"
SOURCE = BASE.parent / "watchdog-v1.py"

SOURCE_SHA = (
    "444acc41df5c25dffd98876bb0a573fd"
    "3f30d35b939920a8533f6fe322e49c64"
)

GROWTH_HISTORY_LIMIT = 32
ALERT_REPEAT_SECONDS = 900
MAX_STATE_BYTES = 65536


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def load_legacy():

    raw = SOURCE.read_bytes()

    require(
        hashlib.sha256(raw).hexdigest()
        == SOURCE_SHA,
        "Legacy watchdog fingerprint mismatch"
    )

    sys.dont_write_bytecode = True

    loader = importlib.machinery.SourceFileLoader(
        "watchdog_v1_pinned",
        str(SOURCE),
    )

    spec = importlib.util.spec_from_loader(
        loader.name, loader
    )

    module = importlib.util.module_from_spec(spec)

    exec(
        compile(raw, str(SOURCE), "exec"),
        module.__dict__
    )

    module.BASE = BASE
    module.VERSION = VERSION

    return module


w = load_legacy()


def boot_identity():

    value = subprocess.check_output(
        [
            "/usr/sbin/sysctl",
            "-n", "kern.boottime",
        ],
        text=True,
        timeout=10,
    ).strip()

    match = re.search(
        r"sec\s*=\s*(\d+),\s*usec\s*=\s*(\d+)",
        value,
    )
    require(match is not None, "Boot identity unavailable")
    return match.group(1) + ":" + match.group(2)


def sync_directory(path):

    fd = os.open(
        path,
        os.O_RDONLY | os.O_DIRECTORY
        | os.O_NOFOLLOW,
    )

    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_json(path, record):

    w.validate_base()
    w.validate_log(path)

    payload = (
        json.dumps(record, sort_keys=True)
        .encode("utf-8")
        + bytes([10])
    )

    require(
        len(payload) <= MAX_STATE_BYTES,
        "Persistent state budget exceeded"
    )

    fd, name = tempfile.mkstemp(
        prefix=".pending-",
        dir=BASE,
    )

    temporary = Path(name)

    try:

        with os.fdopen(fd, "wb") as f:

            f.write(payload)
            f.flush()
            os.fsync(f.fileno())

        w.validate_log(path)

        os.replace(temporary, path)
        sync_directory(BASE)

    finally:

        # Only remove a temporary file created
        # by this invocation in its own directory.

        if temporary.exists():
            temporary.unlink()


def read_optional(path):

    if not os.path.lexists(path):
        return None

    return w.read_safe_json(
        path, MAX_STATE_BYTES
    )


def data_volume_info():

    return plistlib.loads(
        subprocess.check_output(
            [
                "/usr/sbin/diskutil",
                "info", "-plist",
                str(w.DATA),
            ],
            timeout=10,
        )
    )


def configure_identity(events):

    baseline = w.read_safe_json(
        BASE / "filesystem-baseline.json"
    )

    try:

        data = data_volume_info()

        require(
            data.get("VolumeUUID", "").upper()
            == baseline["data_uuid"],
            "Data volume UUID changed"
        )

        require(
            data.get("MountPoint") == str(w.DATA),
            "Data mountpoint changed"
        )

        device = w.DATA.stat().st_dev

        require(
            BASE.stat().st_dev == device,
            "Watchdog no longer resides on Data"
        )

        # Device numbers may change after reboot.
        # The volume UUID and expected inodes remain
        # the identity anchors.

        w.EXPECTED_STATE = (
            device, baseline["state_inode"]
        )

        w.EXPECTED_LOCK = (
            device, baseline["lock_inode"]
        )

        return baseline

    except Exception as exc:

        w.alert(
            events,
            "CRITICAL",
            "DATA_IDENTITY_FAILURE",
            reason=str(exc),
        )

        return None


def valid_number(value):

    return (
        type(value) in (int, float)
        and math.isfinite(value)
    )


def load_history(boot, now, events):

    try:

        saved = read_optional(
            BASE / "history.json"
        )

        if saved is None:
            return []

        require(
            saved["schema_version"] == 1,
            "Unknown history schema"
        )

        if saved["boot"] != boot:
            return []

        items = saved["samples"]

        require(
            isinstance(items, list)
            and len(items) <= GROWTH_HISTORY_LIMIT,
            "Invalid history sample count"
        )

        result = []
        previous = -1

        for item in items:

            stamp = item["monotonic"]
            free = item["free"]

            require(
                valid_number(stamp)
                and previous < stamp <= now,
                "Invalid history timestamp"
            )

            previous = stamp

            require(
                set(free) == {"data", "build"},
                "Invalid history volume inventory"
            )

            for value in free.values():

                require(
                    value is None
                    or (
                        valid_number(value)
                        and value >= 0
                    ),
                    "Invalid history capacity"
                )

            if now - stamp <= w.WINDOW + 60:
                result.append(item)

        return result

    except Exception as exc:

        w.alert(
            events,
            "WARNING",
            "HISTORY_INVALID",
            reason=str(exc),
        )

        return []


def observe_recovery(processes, available, events):

    # Recovery observation is independent of ps.

    active = w.STATE / "active-execution.json"
    hold = w.STATE / "lifecycle-hold.json"

    if available:

        return w.inspect_recovery(
            processes, events
        )

    result = {
        "active_intent":
            os.path.lexists(active),
        "lifecycle_hold":
            os.path.lexists(hold),
        "supervisor_pid": None,
        "correlation": "PROCESS_INVENTORY_UNAVAILABLE",
    }

    if result["lifecycle_hold"]:

        w.alert(
            events,
            "CRITICAL",
            "LIFECYCLE_HOLD_PRESENT",
        )

    if result["active_intent"]:

        w.alert(
            events,
            "ELEVATED",
            "ACTIVE_INTENT_UNVERIFIED",
        )

        try:

            record = w.read_safe_json(active)

            result["recorded_supervisor_pid"] = (
                record.get("supervisor_pid")
            )

        except Exception as exc:

            w.alert(
                events,
                "WARNING",
                "ACTIVE_INTENT_UNREADABLE",
                reason=str(exc),
            )

    return result


def alert_key(event):

    fields = {
        key: event.get(key)
        for key in (
            "severity",
            "code",
            "volume",
            "path",
            "pid",
            "supervisor_pid",
        )
    }

    return hashlib.sha256(
        json.dumps(
            fields, sort_keys=True
        ).encode()
    ).hexdigest()[:24]


def notify(events, boot, now):

    # System logging only: no shell commands,
    # process termination or GUI automation.

    try:

        saved = read_optional(
            BASE / "alert-state.json"
        )

        if (
            saved is not None
            and saved.get("boot") == boot
        ):

            previous = saved.get("sent", {})

            require(
                isinstance(previous, dict)
                and len(previous) <= 256,
                "Invalid alert state"
            )

            require(
                all(
                    valid_number(value)
                    and 0 <= value <= now
                    for value in previous.values()
                ),
                "Invalid alert timestamp"
            )

        else:

            previous = {}

    except Exception:

        previous = {}

    current = {}
    delivered = 0
    suppressed = 0
    errors = []

    critical = [
        event for event in events
        if event["severity"] == "CRITICAL"
    ]

    for event in critical[:128]:

        key = alert_key(event)
        last = previous.get(key)

        if (
            last is not None
            and now - last < ALERT_REPEAT_SECONDS
        ):

            current[key] = last
            suppressed += 1
            continue

        message = (
            "CARGO_WATCHDOG "
            + json.dumps(event, sort_keys=True)
        )

        try:

            subprocess.run(
                [
                    "/usr/bin/logger",
                    "-p", "user.err",
                    "-t", "cargo-watchdog",
                    message[:2048],
                ],
                check=True,
                timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )

            current[key] = now
            delivered += 1

        except Exception as exc:

            errors.append(str(exc))

    atomic_json(
        BASE / "alert-state.json",
        {
            "schema_version": 1,
            "boot": boot,
            "sent": current,
        }
    )

    return {
        "channel": "macOS system logger",
        "submitted": delivered,
        "suppressed": suppressed,
        "errors": errors,
        "omitted_due_to_budget":
            max(0, len(critical) - 128),
    }


def collect(boot):

    events = []
    now = time.monotonic()

    baseline = configure_identity(events)

    history = load_history(
        boot, now, events
    )

    mount = w.inspect_mount(events)

    w.inspect_integrity(mount, events)

    free = {
        "data": None,
        "build": None,
    }

    for name, path, enabled in (
        (
            "data", w.DATA,
            baseline is not None
        ),
        (
            "build", w.BUILD,
            mount["valid"]
        ),
    ):

        if not enabled:
            continue

        try:

            free[name] = (
                w.shutil.disk_usage(path).free
                / w.GIB
            )

        except Exception as exc:

            w.alert(
                events,
                "CRITICAL",
                "CAPACITY_OBSERVATION_FAILED",
                volume=name,
                reason=str(exc),
            )

    levels = {
        name: w.capacity_status(
            name, value, events
        )
        for name, value in free.items()
        if value is not None
    }

    # Avoid comparing Build capacity across a
    # sampled mount-unavailability interval.

    unavailable = {
        name for name, available in free.items()
        if available is None
    }

    if unavailable:

        history = [
            {
                "monotonic": item["monotonic"],
                "free": {
                    name: (
                        None if name in unavailable
                        else available
                    )
                    for name, available
                    in item["free"].items()
                },
            }
            for item in history
        ]

    history, rates = w.evaluate_growth(
        history, now, free, events
    )

    history = history[-GROWTH_HISTORY_LIMIT:]

    try:

        processes = w.process_inventory()
        inventory_available = True

    except Exception as exc:

        processes = {}
        inventory_available = False

        w.alert(
            events,
            "WARNING",
            "PROCESS_OBSERVATION_FAILED",
            reason=str(exc),
        )

    recovery = observe_recovery(
        processes,
        inventory_available,
        events,
    )

    observed = w.classify_processes(
        processes, recovery, events
    )

    memory = w.inspect_memory()

    if (
        "error" in memory
        or memory.get(
            "memory_pressure_free_percent"
        ) is None
    ):

        w.alert(
            events,
            "WARNING",
            "MEMORY_OBSERVATION_FAILED",
        )

    pending_count = sum(
        1 for path in BASE.glob(".pending-*")
    )

    if pending_count:
        w.alert(
            events,
            "WARNING",
            "ORPHANED_STATE_WRITES",
            count=pending_count,
        )

    severity_order = {
        "NORMAL": 0,
        "WARNING": 1,
        "ELEVATED": 2,
        "CRITICAL": 3,
    }

    status = max(
        ["NORMAL"]
        + [event["severity"] for event in events],
        key=severity_order.get,
    )

    record = {
        "schema_version": 2,
        "watchdog_version": VERSION,
        "timestamp_utc": w.utc_now(),
        "boot": boot,
        "watchdog_pid": os.getpid(),
        "monotonic": now,
        "status": status,
        "observation_only": True,
        "free_gib": free,
        "capacity_status": levels,
        "growth_gib_per_hour": rates,
        "history_sample_count": len(history),
        "mount": mount,
        "recovery": recovery,
        "process_inventory_available":
            inventory_available,
        "processes": observed,
        "memory": memory,
        "alerts": events,
    }

    return record, history


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--version",
        action="version",
        version=VERSION,
    )

    parser.add_argument(
        "--quiet",
        action="store_true",
    )

    args = parser.parse_args()

    require(
        os.geteuid() != 0,
        "Do not run as root"
    )

    w.validate_base()

    lock = BASE / "watchdog.lock"

    fd = os.open(
        lock,
        os.O_RDWR | os.O_CREAT
        | os.O_NOFOLLOW | os.O_NONBLOCK,
        0o600,
    )

    try:

        opened = os.fstat(fd)

        require(
            stat.S_ISREG(opened.st_mode)
            and opened.st_uid == os.getuid()
            and opened.st_nlink == 1
            and not opened.st_mode & 0o077,
            "Unsafe singleton lock"
        )

        try:

            fcntl.flock(
                fd,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )

        except BlockingIOError:

            raise RuntimeError(
                "Another watchdog instance is active"
            )

        def check_lock():

            require(
                w.identity(lock)
                == (opened.st_dev, opened.st_ino),
                "Singleton lock identity changed"
            )

        check_lock()

        boot = boot_identity()

        record, history = collect(boot)

        check_lock()

        atomic_json(
            BASE / "history.json",
            {
                "schema_version": 1,
                "boot": boot,
                "samples": history,
            }
        )

        record["alert_delivery"] = notify(
            record["alerts"],
            boot,
            record["monotonic"],
        )

        delivery = record["alert_delivery"]

        if delivery["errors"] or delivery["omitted_due_to_budget"]:

            w.alert(
                record["alerts"],
                "CRITICAL",
                "ALERT_DELIVERY_DEGRADED",
                error_count=len(delivery["errors"]),
                omitted=delivery["omitted_due_to_budget"],
            )

            record["status"] = "CRITICAL"

        w.append_record(record)

        sync_directory(BASE)

        check_lock()

        atomic_json(
            BASE / "heartbeat.json",
            {
                "schema_version": 2,
                "version": VERSION,
                "timestamp_utc":
                    record["timestamp_utc"],
                "boot": boot,
                "pid": os.getpid(),
                "status": record["status"],
                "history_sample_count":
                    len(history),
                "observation_only": True,
                "alert_delivery":
                    record["alert_delivery"],
            }
        )

        if not args.quiet:

            print(
                json.dumps(record, indent=2),
                flush=True
            )

    finally:

        os.close(fd)


if __name__ == "__main__":

    try:

        main()

    except Exception as exc:

        print(
            "WATCHDOG ERROR:",
            exc,
            file=sys.stderr
        )

        sys.exit(1)

