#!/usr/bin/env python3
"""Synchronize hosted direct-UDP probes through test-only lobby entries."""
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))
import internet_direct_probe as probe
from stun_mapping_diagnostics import stun


def wait_for_host(test_id, timeout=1200):
    host = 'AIRtest-' + test_id + '-H'
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if probe.lookup(host):
            return
        time.sleep(min(10, max(0, deadline - time.monotonic())))
    raise TimeoutError('Hosted test room did not appear before the queue deadline')


def run(role, test_id):
    if role not in ('host', 'guest') or not re.fullmatch(r'[0-9]{1,16}', test_id):
        raise ValueError('Invalid probe role or numeric run ID')
    if role == 'guest':
        print('Waiting for the host test room', flush=True)
        wait_for_host(test_id)
        print('Host test room found; starting UDP probe', flush=True)
    original_discover = probe.discover
    def sample_mapping(sock):
        endpoint = original_discover(sock)
        for name, port in (('stun.l.google.com', 19302), ('stun.cloudflare.com', 3478)):
            try:
                matched = stun(sock, name, port) == endpoint
            except (OSError, ValueError) as error:
                print(f'{name}: STUN sample unavailable ({type(error).__name__})', flush=True)
            else:
                print(f'{name}: STUN sample matched original UDP mapping: {matched}', flush=True)
        return endpoint
    probe.discover = sample_mapping
    try:
        probe.run(role, test_id)
    finally:
        probe.discover = original_discover


if __name__ == '__main__':
    run(os.environ['PROBE_ROLE'], os.environ['PROBE_RUN_ID'])
