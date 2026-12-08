#!/usr/bin/env python3
"""Generate a self-contained, interactive dashboard from ping_dns.py's CSV."""

import argparse
import json
from pathlib import Path
import sys

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

NUMERIC = ["packets_transmitted", "packets_received", "packet_loss_percent",
           "min_ms", "avg_ms", "max_ms", "mdev_ms", "exit_code"]
CHARTS = [
    ("Average latency", "avg_ms", "ms"),
    ("Minimum latency", "min_ms", "ms"),
    ("Maximum latency", "max_ms", "ms"),
    ("Jitter (ping mdev)", "mdev_ms", "ms"),
    ("Packet loss", "packet_loss_percent", "%"),
    ("Packets lost", "packets_lost", "packets"),
    ("Packets transmitted", "packets_transmitted", "packets"),
    ("Packets received", "packets_received", "packets"),
    ("Ping exit code", "exit_code", "code"),
]
COLORS = {"Cloudflare": "#ffab5c", "Google": "#62b0ff"}


def build(input_path, output_path):
    data = pd.read_csv(input_path)
    required = {"timestamp_utc", "provider", *NUMERIC}
    missing = required - set(data.columns)
    if missing:
        raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing)))
    data["timestamp_utc"] = pd.to_datetime(data["timestamp_utc"], utc=True, errors="coerce")
    data = data.dropna(subset=["timestamp_utc", "provider"]).sort_values("timestamp_utc")
    if data.empty:
        raise ValueError("The CSV contains no rows with a valid timestamp and provider.")
    for col in NUMERIC:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data["packets_lost"] = data["packets_transmitted"] - data["packets_received"]
    # A simultaneous complete failure is suggestive, but cannot prove an internet outage.
    grouped = data.groupby("timestamp_utc")
    outages = [t for t, group in grouped if {"Google", "Cloudflare"}.issubset(
        set(group.loc[group["packet_loss_percent"] == 100, "provider"]))]
    tabs = {
        "Latency": CHARTS[:4],
        "Packets": CHARTS[4:8],
        "Status": CHARTS[8:],
    }
    figures = {}
    for tab, charts in tabs.items():
        count = len(charts)
        fig = make_subplots(rows=2 if count > 2 else 1, cols=2 if count > 1 else 1,
                            vertical_spacing=0.25, horizontal_spacing=0.12,
                            subplot_titles=[c[0] for c in charts])
        for index, (_, column, unit) in enumerate(charts):
            row, col = (index // 2 + 1, index % 2 + 1) if count > 1 else (1, 1)
            for provider, group in data.groupby("provider", sort=True):
                fig.add_trace(go.Scatter(
                    x=group["timestamp_utc"], y=group[column], mode="lines+markers",
                    name=provider, legendgroup=provider, showlegend=index == 0,
                    line=dict(color=COLORS.get(provider), width=2), marker=dict(size=4),
                    connectgaps=False,
                    hovertemplate="%{x}<br>%{y} " + unit + "<extra>" + str(provider) + "</extra>"
                ), row=row, col=col)
            fig.update_yaxes(title_text=unit, row=row, col=col)
            for t in outages:
                fig.add_vline(x=t.timestamp() * 1000, line_width=1, line_dash="dot",
                              line_color="#ff667a", opacity=0.65, row=row, col=col)
        fig.update_xaxes(matches="x", showticklabels=True)
        fig.update_layout(template="plotly_dark", height=520 if count > 2 else 320,
                          margin=dict(l=65, r=35, t=75, b=55),
                          paper_bgcolor="#111827", plot_bgcolor="#111827",
                          hovermode="x unified", dragmode="zoom",
                          legend=dict(orientation="h", y=1.16, x=0))
        figures[tab] = fig
    plot = figures["Latency"].to_html(full_html=False, include_plotlyjs=True,
                                       config={"scrollZoom": True, "responsive": True})
    figure_json = "{" + ",".join(json.dumps(tab) + ":" + fig.to_json() for tab, fig in figures.items()) + "}"
    # Convert through JSON to preserve nulls and avoid embedding raw CSV output in HTML.
    payload = data[["timestamp_utc", "provider", "packets_transmitted", "packets_received",
                    "packets_lost", "avg_ms", "mdev_ms", "packet_loss_percent"]].copy()
    payload["timestamp_utc"] = payload["timestamp_utc"].dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    records = payload.to_json(orient="records", date_format="iso").replace("<", "\\u003c")
    outage_json = json.dumps([t.isoformat() for t in outages])
    html = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DNS ping dashboard</title>
<style>body{background:#0b1120;color:#e5e7eb;font:14px system-ui,sans-serif;margin:0}main{max-width:1450px;margin:auto;padding:16px 24px}h1{font-size:1.55rem;margin:0 0 4px}p{color:#aab8cf;line-height:1.4;margin:8px 0}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin:12px 0}.card{background:#1b263a;border:1px solid #334155;border-radius:8px;padding:10px 12px}.card strong{display:block;color:#e5e7eb;font-size:1rem;margin-top:5px}.card .provider{display:flex;justify-content:space-between;gap:12px;margin-top:4px}.cloudflare{color:#ffab5c}.google{color:#62b0ff}.note{border-left:3px solid #ff667a;padding-left:10px;font-size:.85rem}.tabs{display:flex;gap:6px;margin-top:10px}.tabs button{background:#1b263a;color:#cbd5e1;border:1px solid #334155;border-radius:6px;padding:8px 18px;cursor:pointer}.tabs button[aria-selected="true"]{background:#315c91;color:white;border-color:#62b0ff}.chart-wrap{background:#111827;border-radius:8px}.details{font-size:.8rem}</style></head><body><main>
<h1>DNS ping dashboard</h1><p>Drag to zoom; hold Shift and drag to pan, or use the chart toolbar. Scroll to zoom. Double-click to reset. All times are UTC; all charts share the same time range.</p>
<div class="cards" id="cards"></div><p class="note" id="outages"></p>
<div class="tabs" role="tablist" aria-label="Chart category"><button type="button" role="tab" aria-selected="true" data-tab="Latency">Latency</button><button type="button" role="tab" aria-selected="false" data-tab="Packets">Packets</button><button type="button" role="tab" aria-selected="false" data-tab="Status">Status</button></div>
<div class="chart-wrap">__PLOT__</div>
<p class="details">Each point represents one ping round at its start time. Latency and jitter are summaries of successful replies; jitter is ping's mdev, not packet-to-packet jitter. Missing measurements are excluded. Values and outage markers describe whole rounds whose start timestamps fall within the selected range.</p>
<script>
const rows=__RECORDS__, outages=__OUTAGES__.map(Date.parse), figures=__FIGURES__, chart=document.querySelector('.plotly-graph-div');
function fmt(n,d=1){return n == null || !Number.isFinite(n) ? '—' : n.toLocaleString(undefined,{maximumFractionDigits:d});}
function duration(ms){let s=Math.max(0,Math.round(ms/1000)),d=Math.floor(s/86400);s%=86400;let h=Math.floor(s/3600);s%=3600;let m=Math.floor(s/60);s%=60;return (d?d+'d ':'')+(h?h+'h ':'')+(m?m+'m ':'')+s+'s';}
function update(start,end){
 const visible=rows.filter(r=>{let t=Date.parse(r.timestamp_utc);return t>=start&&t<=end});
 const cards=[['Visible duration',duration(end-start)],['Visible range (UTC)',new Date(start).toISOString().replace('T',' ').replace('.000Z','')+' → '+new Date(end).toISOString().replace('T',' ').replace('.000Z','')]];
 const providers=[...new Set(rows.map(r=>r.provider))].sort(), stats={};
 for(const provider of providers){
  const p=visible.filter(r=>r.provider===provider), valid=p.filter(r=>r.packets_lost!=null && r.packets_transmitted!=null && r.packets_transmitted>0), sent=valid.reduce((a,r)=>a+r.packets_transmitted,0), lost=valid.reduce((a,r)=>a+r.packets_lost,0);
  const lat=p.filter(r=>r.avg_ms!=null && r.packets_received>0), replies=lat.reduce((a,r)=>a+r.packets_received,0), avg=replies?lat.reduce((a,r)=>a+r.avg_ms*r.packets_received,0)/replies:null;
  const jitter=p.filter(r=>r.mdev_ms!=null), j=jitter.length?jitter.reduce((a,r)=>a+r.mdev_ms,0)/jitter.length:null;
  stats[provider]=[valid.length?fmt(lost,0)+' / '+fmt(sent,0)+' ('+fmt(100*lost/sent,2)+'%)':'—',avg==null?'—':fmt(avg,2)+' ms',j==null?'—':fmt(j,2)+' ms'];
 }
 const container=document.getElementById('cards'); container.replaceChildren();
 for(const [label,value] of cards){const el=document.createElement('div'), title=document.createElement('span'), v=document.createElement('strong');el.className='card';title.textContent=label;v.textContent=value;el.append(title,v);container.append(el);}
 ['Packets lost','Average latency','Average jitter'].forEach((label,index)=>{const el=document.createElement('div'), title=document.createElement('span');el.className='card';title.textContent=label;el.append(title);for(const provider of providers){const line=document.createElement('div'), name=document.createElement('span'), value=document.createElement('b');line.className='provider';name.textContent=provider;name.className=provider.toLowerCase();value.textContent=stats[provider][index];line.append(name,value);el.append(line);}container.append(el);});
 let count=outages.filter(t=>t>=start&&t<=end).length;
 document.getElementById('outages').textContent=count+' possible simultaneous outage round(s) in this range. Red dotted lines mark rounds where both DNS targets had 100% packet loss; this may also reflect blocked ICMP or target/network problems and does not prove an internet outage.';
}
function refresh(){let r=chart._fullLayout.xaxis.range;update(Date.parse(r[0].includes('T')?r[0]:r[0].replace(' ','T')+'Z'),Date.parse(r[1].includes('T')?r[1]:r[1].replace(' ','T')+'Z'));}
chart.on('plotly_relayout',()=>setTimeout(refresh,0));refresh();
document.querySelectorAll('[data-tab]').forEach(button=>button.addEventListener('click',()=>{
 const range=chart._fullLayout.xaxis.range.slice(), fig=figures[button.dataset.tab];
 document.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-selected',String(b===button)));
 fig.layout.xaxis.range=range; fig.layout.xaxis.autorange=false;
 Plotly.react(chart,fig.data,fig.layout,{scrollZoom:true,responsive:true}).then(refresh);
}));
</script></main></body></html>'''
    output_path.write_text(html.replace("__PLOT__", plot).replace("__RECORDS__", records).replace("__OUTAGES__", outage_json).replace("__FIGURES__", figure_json), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=Path("ping_results.csv"))
    parser.add_argument("-o", "--output", type=Path, default=Path("ping_dashboard.html"))
    args = parser.parse_args()
    try:
        build(args.csv, args.output)
    except (OSError, ValueError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"Dashboard written to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
