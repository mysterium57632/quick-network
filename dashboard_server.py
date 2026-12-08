#!/usr/bin/env python3
"""Serve a periodically refreshed dashboard generated from the ping CSV."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading

from dashboard import build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=Path("ping_results.csv"))
    parser.add_argument("--host", default="127.0.0.1", help="Listen address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--refresh", type=int, default=60, help="Refresh interval in seconds (default: 60)")
    args = parser.parse_args()
    if args.refresh < 1:
        parser.error("--refresh must be at least 1 second")
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?", 1)[0] != "/":
                self.send_error(404)
                return
            try:
                with lock, tempfile.TemporaryDirectory(prefix="dns-dashboard-") as temp_dir:
                    output = Path(temp_dir) / "dashboard.html"
                    build(args.csv, output)
                    page = output.read_text(encoding="utf-8")
                # Preserve the selected Plotly time range across automatic reloads.
                refresh = """<script>
const refreshChart = document.querySelector('.plotly-graph-div');
const savedRange = sessionStorage.getItem('dns-dashboard-range');
if (savedRange) { try { const range = JSON.parse(savedRange); Plotly.relayout(refreshChart, {'xaxis.range': range}); } catch (_) {} }
refreshChart.on('plotly_relayout', function(event) {
  if (event['xaxis.autorange']) sessionStorage.removeItem('dns-dashboard-range');
  else if (event['xaxis.range[0]'] && event['xaxis.range[1]']) sessionStorage.setItem('dns-dashboard-range', JSON.stringify([event['xaxis.range[0]'], event['xaxis.range[1]']]));
  else if (event['xaxis.range']) sessionStorage.setItem('dns-dashboard-range', JSON.stringify(event['xaxis.range']));
});
setTimeout(() => location.reload(), INTERVAL);
</script>""".replace("INTERVAL", str(args.refresh * 1000))
                body = page.replace("</body>", refresh + "</body>").encode("utf-8")
            except Exception as error:
                self.send_error(500, explain=str(error))
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Dashboard: http://{args.host}:{args.port}/ (refreshes every {args.refresh}s)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
