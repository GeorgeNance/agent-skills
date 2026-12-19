#!/usr/bin/env python3
"""Event-driven Colab run watcher with stall detection and hard credit killswitch.

Polls a remote status JSON file (and fallback log file) via `google-colab-cli`
and exits immediately with structured JSON when any state transition occurs:
  - DONE       (exit 0): remote run completed cleanly
  - FAILED     (exit 2): remote process reported failure
  - STALLED    (exit 3): no status/log progress for --stall-minutes
  - BUDGET_CAP (exit 4): elapsed wall-clock reached --max-minutes
  - LOST       (exit 5): session disappeared or could not be reached
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path


def colab_download(session: str, remote_path: str, local_path: Path) -> bool:
    try:
        r = subprocess.run(
            ["colab", "download", "-s", session, remote_path, str(local_path)],
            capture_output=True,
            text=True,
            timeout=45,
        )
        return r.returncode == 0 and local_path.exists()
    except Exception:
        return False


def colab_stop(session: str) -> None:
    try:
        subprocess.run(["colab", "stop", "-s", session], capture_output=True, text=True, timeout=45)
    except Exception:
        pass


def emit(event: str, payload: dict, code: int) -> int:
    out = {"event": event, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **payload}
    print(json.dumps(out, indent=2), flush=True)
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description="Event-driven Colab watcher with stall & credit killswitch")
    parser.add_argument("-s", "--session", required=True, help="Colab session name")
    parser.add_argument("--status-path", default="/content/work/status.json", help="Remote JSON status beacon path")
    parser.add_argument("--log-path", default="/content/work/run.log", help="Remote log file to track for growth")
    parser.add_argument("--done-marker", default="", help="Optional substring in log tail indicating completion")
    parser.add_argument("--poll-seconds", type=int, default=90, help="Seconds between polls")
    parser.add_argument("--stall-minutes", type=int, default=10, help="Minutes without progress before STALLED")
    parser.add_argument("--max-minutes", type=int, default=120, help="Hard wall-clock budget cap in minutes")
    parser.add_argument("--auto-stop-on-done", action="store_true", help="Stop Colab VM automatically on DONE")
    parser.add_argument(
        "--auto-stop-on-cap",
        action="store_true",
        default=True,
        help="Stop Colab VM automatically on STALLED or BUDGET_CAP (default: enabled)",
    )
    parser.add_argument("--no-auto-stop-on-cap", action="store_false", dest="auto_stop_on_cap")
    args = parser.parse_args()

    tmp_dir = Path(tempfile.mkdtemp(prefix="watch_colab_"))
    status_local = tmp_dir / "status.json"
    log_local = tmp_dir / "run.log"

    t0 = time.monotonic()
    last_progress_ts = t0
    last_signature = ""
    consecutive_miss = 0

    print(
        f"[watch_colab] session={args.session} poll={args.poll_seconds}s "
        f"stall={args.stall_minutes}m cap={args.max_minutes}m",
        flush=True,
    )

    while True:
        elapsed_min = (time.monotonic() - t0) / 60.0
        if elapsed_min >= args.max_minutes:
            if args.auto_stop_on_cap:
                colab_stop(args.session)
            return emit(
                "BUDGET_CAP",
                {"session": args.session, "elapsed_min": round(elapsed_min, 1), "vm_stopped": args.auto_stop_on_cap},
                4,
            )

        status_data = None
        if colab_download(args.session, args.status_path, status_local):
            try:
                status_data = json.loads(status_local.read_text())
            except Exception:
                status_data = None

        log_tail = ""
        log_size = 0
        if colab_download(args.session, args.log_path, log_local):
            txt = log_local.read_text(errors="replace")
            log_size = len(txt)
            log_tail = "\n".join(txt.splitlines()[-30:])

        if status_data is None and log_size == 0:
            consecutive_miss += 1
            if consecutive_miss >= 3:
                return emit("LOST", {"session": args.session, "elapsed_min": round(elapsed_min, 1)}, 5)
        else:
            consecutive_miss = 0

        if status_data:
            state = str(status_data.get("state") or "").upper()
            if state == "DONE":
                if args.auto_stop_on_done:
                    colab_stop(args.session)
                return emit(
                    "DONE",
                    {"session": args.session, "status": status_data, "vm_stopped": args.auto_stop_on_done},
                    0,
                )
            if state == "FAILED":
                return emit(
                    "FAILED",
                    {"session": args.session, "status": status_data, "log_tail": log_tail},
                    2,
                )

        if args.done_marker and args.done_marker in log_tail:
            if args.auto_stop_on_done:
                colab_stop(args.session)
            return emit(
                "DONE",
                {"session": args.session, "log_tail": log_tail, "vm_stopped": args.auto_stop_on_done},
                0,
            )

        sig = json.dumps({"status": status_data, "log_size": log_size}, sort_keys=True)
        if sig != last_signature:
            last_signature = sig
            last_progress_ts = time.monotonic()
            phase = (status_data or {}).get("phase", "running")
            print(f"[watch_colab] {elapsed_min:.1f}m | phase={phase} | log_bytes={log_size}", flush=True)
        else:
            stalled_min = (time.monotonic() - last_progress_ts) / 60.0
            if stalled_min >= args.stall_minutes:
                if args.auto_stop_on_cap:
                    colab_stop(args.session)
                return emit(
                    "STALLED",
                    {
                        "session": args.session,
                        "stalled_min": round(stalled_min, 1),
                        "status": status_data,
                        "log_tail": log_tail,
                        "vm_stopped": args.auto_stop_on_cap,
                    },
                    3,
                )

        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
