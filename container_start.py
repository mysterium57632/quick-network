#!/usr/bin/env python3
"""Run the collector and dashboard together, stopping both if either exits."""

import os
import signal
import subprocess
import sys
import time


def main():
    csv_path = os.environ.get("PING_CSV", "/data/ping_results.csv")
    refresh = os.environ.get("DASHBOARD_REFRESH", "60")
    processes = []
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        processes.append(subprocess.Popen([sys.executable, "-u", "ping_dns.py", "--output", csv_path]))
        processes.append(subprocess.Popen([sys.executable, "-u", "dashboard_server.py", csv_path,
                                           "--host", "0.0.0.0", "--port", "8000", "--refresh", refresh]))
        while not stopping:
            for process in processes:
                code = process.poll()
                if code is not None:
                    print(f"Process {process.args[2]} exited with status {code}.", file=sys.stderr, flush=True)
                    return code if code else 1
            time.sleep(0.5)
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    sys.exit(main())
