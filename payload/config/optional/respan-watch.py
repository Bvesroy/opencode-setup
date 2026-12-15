#!/usr/bin/env python3
"""Watch the Respan catalog and re-enable models as soon as the key can run them.

    python3 ~/.config/opencode/respan-watch.py --once     # sweep now, re-enable, exit
    python3 ~/.config/opencode/respan-watch.py --daemon   # loop forever (default)

Why: Respan refuses paid routes with `activation_required` while the account has
no balance, and its free promotions (the `:free` ids) pause under load. Both
states clear on their own -- the first when credits land, the second when
capacity frees up. This probes and flips `disabled` back to false the moment a
model answers, so the model picker heals itself.

Schedule:
  every WATCH_INTERVAL seconds  -> probe the cheap watch set (promo_paused +
                                   not_available routes) and re-enable anything alive
  every SWEEP_INTERVAL seconds  -> full sweep of every disabled model
"""

import importlib.util
import json
import sys
import time
from collections import Counter
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "respan_sync", Path(__file__).resolve().parent / "respan-sync.py"
)
respan_sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(respan_sync)

WATCH_INTERVAL = 600  # 10 min
SWEEP_INTERVAL = 3600  # 1 hour
LOG = Path.home() / ".local/state/opencode/respan-watch.log"


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def current_models():
    config = json.loads(respan_sync.CONFIG.read_text())
    return config["provider"]["respan"]["models"]


def disabled_ids():
    return [k for k, v in current_models().items() if v.get("disabled")]


def reenable(ids):
    """Flip disabled=False for the given ids; returns how many changed."""
    if not ids:
        return 0
    models = current_models()
    changed = 0
    for mid in ids:
        entry = models.get(mid)
        if entry and entry.get("disabled"):
            entry.pop("disabled", None)
            changed += 1
    if not changed:
        return 0
    backup = respan_sync.CONFIG.with_suffix(
        ".jsonc.bak-before-respan-" + time.strftime("%Y%m%d-%H%M%S")
    )
    import shutil

    shutil.copy2(respan_sync.CONFIG, backup)
    respan_sync.CONFIG.write_text(
        respan_sync.splice(respan_sync.CONFIG.read_text(), respan_sync.provider_block(models))
    )
    log(f"re-enabled {changed} model(s): {', '.join(ids[:6])}{' ...' if changed > 6 else ''}")
    return changed


def run_sweep():
    ids = disabled_ids()
    if not ids:
        log("nothing disabled")
        return
    log(f"sweeping {len(ids)} disabled models")
    results = respan_sync.probe(ids)
    tally = Counter(results.values())
    log("  " + ", ".join(f"{k}={v}" for k, v in tally.most_common()))
    alive = [mid for mid, status in results.items() if status == "ok"]
    if alive:
        reenable(alive)


def run_watch_set():
    """Cheap set: routes most likely to come back on their own."""
    report = Path.home() / ".config/opencode/respan-probe.json"
    if not report.exists():
        return
    previous = json.loads(report.read_text())
    watch = [mid for mid, status in previous.items() if status in ("promo_paused", "not_available")]
    if not watch:
        return
    results = respan_sync.probe(watch)
    alive = [mid for mid, status in results.items() if status == "ok"]
    log(f"watch set: {len(watch)} probed, {len(alive)} alive")
    if alive:
        reenable(alive)


STATE = Path.home() / ".local/state/opencode/respan-watch-state.json"
LOCK = Path.home() / ".local/state/opencode/respan-watch.lock"


def acquire_lock():
    """Single-writer guard: launchd RunAtLoad + StartInterval can overlap."""
    import os

    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        # stale lock from a killed run?
        try:
            pid = int(LOCK.read_text().strip())
            os.kill(pid, 0)
            return False  # holder alive
        except (ValueError, ProcessLookupError, PermissionError, OSError):
            LOCK.unlink(missing_ok=True)
            return acquire_lock()


def read_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"last_sweep": 0}


def write_state(state):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state))
    except OSError:
        pass


def cycle():
    """One pass: cheap watch set always, full sweep once per SWEEP_INTERVAL."""
    if not acquire_lock():
        log("another run holds the lock; skipping")
        return
    try:
        state = read_state()
        now = time.time()
        if now - state.get("last_sweep", 0) >= SWEEP_INTERVAL:
            run_sweep()
            state["last_sweep"] = now
            write_state(state)
        else:
            run_watch_set()
    finally:
        LOCK.unlink(missing_ok=True)


def main():
    args = sys.argv[1:]
    if "--once" in args:
        cycle()
        return
    log("watcher started")
    while True:
        try:
            cycle()
        except Exception as e:  # never let a transient failure kill the watcher
            log(f"cycle error: {type(e).__name__}: {e}")
        time.sleep(WATCH_INTERVAL)


if __name__ == "__main__":
    main()
