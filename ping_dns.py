#!/usr/bin/env python3
"""Continuously record simultaneous DNS ping summaries in a CSV file."""

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
import sys

TARGETS = (("Cloudflare", "1.1.1.1"), ("Google", "8.8.8.8"))
FIELDS = ("timestamp_utc", "provider", "address", "packets_transmitted",
          "packets_received", "packet_loss_percent", "min_ms", "avg_ms",
          "max_ms", "mdev_ms", "exit_code", "output")
PACKETS = re.compile(r"(\d+) packets transmitted,\s*(\d+)(?: packets)? received,\s*([\d.]+)% packet loss")
RTT = re.compile(r"(?:rtt|round-trip) min/avg/max/(?:mdev|stddev) = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms")


def run_round():
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    processes = []
    try:
        for provider, address in TARGETS:
            process = subprocess.Popen(
                ["ping", "-n", "-q", "-c", "60", "-i", "1", "-W", "1", "-w", "60", address],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            processes.append((provider, address, process))
        rows = []
        for provider, address, process in processes:
            output, _ = process.communicate()
            packets = PACKETS.search(output)
            rtt = RTT.search(output)
            rows.append(dict(zip(FIELDS, (
                timestamp, provider, address,
                *(packets.groups() if packets else ("", "", "")),
                *(rtt.groups() if rtt else ("", "", "", "")),
                process.returncode, output.strip(),
            ))))
        return rows
    finally:
        for _, _, process in processes:
            if process.poll() is None:
                process.terminate()
                process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("ping_results.csv"),
                        help="CSV file to append to (default: ping_results.csv)")
    args = parser.parse_args()
    try:
        with args.output.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            if file.tell() == 0:
                writer.writeheader()
                file.flush()
            while True:
                rows = run_round()
                writer.writerows(rows)
                file.flush()
                print(f"Saved ping results for {rows[0]['timestamp_utc']}", flush=True)
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
