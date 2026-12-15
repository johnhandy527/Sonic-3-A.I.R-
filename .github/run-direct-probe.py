#!/usr/bin/env python3
"""Start the local half of a Direct internet probe when its hosted peer is ready."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time


def wait_for_peer(run_id, role, wait_seconds):
    expected_step = f"Connect {'guest' if role == 'host' else 'host'} peer"
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        result = subprocess.check_output(
            ["gh", "run", "view", run_id, "--json", "workflowName,status,jobs"],
            text=True,
            timeout=15,
        )
        run = json.loads(result)
        if run["workflowName"] != "Direct internet probe":
            raise RuntimeError("Run ID does not belong to Direct internet probe")
        if run["status"] == "completed":
            raise RuntimeError("Hosted run finished before the local probe started")
        for job in run["jobs"]:
            for step in job["steps"]:
                if step["name"] == expected_step and step["status"] == "in_progress":
                    return
                if (step["name"] in ("Connect host peer", "Connect guest peer")
                        and step["name"] != expected_step):
                    raise RuntimeError("Local and hosted probes must use opposite roles")
        time.sleep(min(5, max(0, deadline - time.monotonic())))
    raise TimeoutError("Hosted peer did not start before the queue deadline")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["host", "guest"], help="Local peer's role")
    parser.add_argument("run_id", help="Numeric GitHub Actions run ID")
    parser.add_argument("--wait-seconds", type=int, default=1200, help="Queue deadline (default: 20 minutes)")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{1,16}", args.run_id) or args.wait_seconds < 1:
        parser.error("Expected a numeric run ID and a positive queue deadline")
    print(f"Waiting for hosted peer in run {args.run_id}...", flush=True)
    wait_for_peer(args.run_id, args.role, args.wait_seconds)
    print("Hosted probe started; starting local UDP probe.", flush=True)
    probe = Path(__file__).resolve().parents[1] / "tests" / "internet_direct_probe.py"
    return subprocess.call([sys.executable, "-B", "-u", str(probe), args.role, args.run_id])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
