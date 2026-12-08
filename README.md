# DNS ping dashboard

The container continuously pings Cloudflare (1.1.1.1) and Google (8.8.8.8) at the same time and serves an interactive dashboard. Docker and the Docker Compose plugin are required.

## 1. Build the container

From this directory, run:

```sh
docker compose build
```

Rebuild after changing the Python code or dependencies.

## 2. Launch it

```sh
docker compose up -d
```

To view logs, run `docker compose logs -f`. Stop the container with `docker compose down`. The named Docker volume `ping-data` keeps the CSV across stops, restarts, and rebuilds. Do not use `docker compose down -v` if you want to keep those measurements.

## 3. Use the dashboard

Open <http://localhost:8000/>. The first ping round takes about a minute; until it completes, the dashboard cannot show data and the server may return an error. The dashboard reloads automatically every 60 seconds. Drag to zoom, hold Shift and drag to pan, and double-click to reset the range. Use the Latency, Packets, and Status tabs to switch chart groups. All charts share the selected time range across tabs; cards compare statistics for the rounds in that range. Red lines mark possible outages when both targets had 100% packet loss; they do not prove an internet outage.

To change the browser refresh interval, edit `DASHBOARD_REFRESH` in `compose.yaml` (seconds) and run `docker compose up -d` again. The dashboard is published only on the host's localhost interface by default.

The CSV is stored inside the named volume at `/data/ping_results.csv`. To copy it to the current directory while the container is running:

```sh
docker compose cp quick-network:/data/ping_results.csv ./ping_results.csv
```

To create a standalone HTML dashboard from a CSV on your computer, install `requirements.txt` in a Python environment and run `python3 dashboard.py ping_results.csv -o ping_dashboard.html`.
