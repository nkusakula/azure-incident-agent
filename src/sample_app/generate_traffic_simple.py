"""
Simple traffic generator using requests (no aiohttp dependency).
Generates traffic against the Break Me sample app to build telemetry.

Usage:
    python generate_traffic_simple.py --url http://localhost:8000 --duration 300
"""

import argparse
import random
import time
import threading
import requests

ENDPOINTS = [
    ("/healthy", 40),
    ("/error", 20),
    ("/slow", 15),
    ("/dependency", 15),
    ("/intermittent", 10),
]


def pick_endpoint():
    total = sum(w for _, w in ENDPOINTS)
    r = random.randint(1, total)
    cumulative = 0
    for endpoint, weight in ENDPOINTS:
        cumulative += weight
        if r <= cumulative:
            return endpoint
    return "/healthy"


def make_request(base_url, endpoint):
    url = f"{base_url.rstrip('/')}{endpoint}"
    try:
        start = time.monotonic()
        resp = requests.get(url, timeout=15)
        elapsed = time.monotonic() - start
        print(f"  {endpoint:20s} -> {resp.status_code} ({elapsed:.1f}s)")
    except requests.Timeout:
        print(f"  {endpoint:20s} -> TIMEOUT")
    except Exception as e:
        print(f"  {endpoint:20s} -> ERROR: {e}")


def run_traffic(base_url, duration, rps):
    print(f"\nGenerating traffic to {base_url}")
    print(f"Duration: {duration}s | Target RPS: {rps}")
    print(f"Endpoint weights: {dict(ENDPOINTS)}\n")

    interval = 1.0 / rps
    end_time = time.monotonic() + duration
    request_count = 0

    while time.monotonic() < end_time:
        endpoint = pick_endpoint()
        t = threading.Thread(target=make_request, args=(base_url, endpoint))
        t.daemon = True
        t.start()
        request_count += 1
        time.sleep(interval + random.uniform(-0.05, 0.05))

    time.sleep(5)  # Wait for stragglers
    print(f"\nDone! Sent {request_count} requests over {duration}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--duration", type=int, default=300)
    parser.add_argument("--rps", type=float, default=2.0)
    args = parser.parse_args()
    run_traffic(args.url, args.duration, args.rps)
