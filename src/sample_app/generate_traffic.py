"""
Script to generate traffic against the sample "Break Me" app.
Run this to build up telemetry data in Application Insights.

Usage:
    python generate_traffic.py --url https://app-breakme-xxx.azurewebsites.net --duration 300
"""

import argparse
import asyncio
import random
import time
import aiohttp


ENDPOINTS = [
    ("/healthy", 40),       # 40% healthy requests (baseline)
    ("/error", 20),         # 20% errors
    ("/slow", 15),          # 15% slow requests
    ("/dependency", 15),    # 15% dependency failures
    ("/intermittent", 10),  # 10% intermittent
]


def pick_endpoint():
    """Weighted random endpoint selection."""
    total = sum(w for _, w in ENDPOINTS)
    r = random.randint(1, total)
    cumulative = 0
    for endpoint, weight in ENDPOINTS:
        cumulative += weight
        if r <= cumulative:
            return endpoint
    return "/healthy"


async def make_request(session: aiohttp.ClientSession, base_url: str, endpoint: str):
    """Make a single request and log the result."""
    url = f"{base_url.rstrip('/')}{endpoint}"
    try:
        start = time.monotonic()
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            elapsed = time.monotonic() - start
            status = resp.status
            print(f"  {endpoint:20s} -> {status} ({elapsed:.1f}s)")
    except asyncio.TimeoutError:
        print(f"  {endpoint:20s} -> TIMEOUT")
    except Exception as e:
        print(f"  {endpoint:20s} -> ERROR: {e}")


async def run_traffic(base_url: str, duration: int, rps: float):
    """Generate traffic at ~rps requests per second for duration seconds."""
    print(f"\n🚦 Generating traffic to {base_url}")
    print(f"   Duration: {duration}s | Target RPS: {rps}")
    print(f"   Endpoint weights: {dict(ENDPOINTS)}\n")

    interval = 1.0 / rps
    end_time = time.monotonic() + duration
    request_count = 0

    async with aiohttp.ClientSession() as session:
        while time.monotonic() < end_time:
            endpoint = pick_endpoint()
            asyncio.create_task(make_request(session, base_url, endpoint))
            request_count += 1
            await asyncio.sleep(interval + random.uniform(-0.1, 0.1))

        # Wait for outstanding requests
        await asyncio.sleep(5)

    print(f"\n✅ Done! Sent {request_count} requests over {duration}s")


def main():
    parser = argparse.ArgumentParser(description="Generate traffic for the Break Me sample app")
    parser.add_argument("--url", required=True, help="Base URL of the sample app")
    parser.add_argument("--duration", type=int, default=300, help="Duration in seconds (default: 300)")
    parser.add_argument("--rps", type=float, default=2.0, help="Requests per second (default: 2.0)")
    args = parser.parse_args()

    asyncio.run(run_traffic(args.url, args.duration, args.rps))


if __name__ == "__main__":
    main()
