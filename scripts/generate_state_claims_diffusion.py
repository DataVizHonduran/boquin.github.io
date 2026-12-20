"""
State Initial Jobless Claims — Diffusion Index
==============================================
% of states (50 + DC) whose 4-week avg initial claims (NSA) are above
the same week a year earlier. Full history from 1987.

Data:   FRED {ST}ICLAIMS (weekly, NSA) + USREC for recession shading
Cache:  data/state_iclaims.csv (incremental: refetches only the last 13 weeks)
Output: reports/state-claims-diffusion/index.html
Requires: FRED_API_KEY environment variable
"""

import os
import time
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import requests

FRED_API_KEY = os.environ.get("FRED_API_KEY")
if not FRED_API_KEY:
    raise EnvironmentError("FRED_API_KEY environment variable is not set.")

CSV_PATH = "data/state_iclaims.csv"
OUTPUT_PATH = "reports/state-claims-diffusion/index.html"
MIN_STATES = 45  # weeks with fewer reporting states are dropped
STATES = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI "
          "MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT "
          "VA WA WV WI WY").split()

session = requests.Session()


def fred(series_id, start):
    """Fetch one FRED series as a float Series; retries on 429/5xx."""
    params = dict(series_id=series_id, observation_start=start,
                  api_key=FRED_API_KEY, file_type="json")
    for attempt in range(8):
        r = session.get("https://api.stlouisfed.org/fred/series/observations",
                        params=params, timeout=30)
        if r.status_code == 200:
            obs = pd.DataFrame(r.json()["observations"])
            s = pd.to_numeric(obs["value"], errors="coerce")
            s.index = pd.to_datetime(obs["date"])
            return s.dropna().rename(series_id)
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()


# ── Load cache + incremental fetch ───────────────────────────────────────────
if os.path.exists(CSV_PATH):
    cache = pd.read_csv(CSV_PATH, index_col=0, parse_dates=True)
    start = (cache.index.max() - pd.Timedelta(weeks=13)).strftime("%Y-%m-%d")
else:
    cache = pd.DataFrame()
    start = "1960-01-01"

fresh = []
for st in STATES:
    sid = f"{st}ICLAIMS"
    s_start = start if sid in cache.columns else "1960-01-01"
    fresh.append(fred(sid, s_start))
    time.sleep(0.6)
fresh = pd.concat(fresh, axis=1).resample("W-SAT").last()
df = fresh.combine_first(cache) if not cache.empty else fresh
df = df[[f"{s}ICLAIMS" for s in STATES]].sort_index()
os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
df.to_csv(CSV_PATH)

# ── Diffusion index ──────────────────────────────────────────────────────────
yoy = df.rolling(4).mean().pct_change(52, fill_method=None)
valid = yoy.notna().sum(axis=1)
rising = (yoy > 0).sum(axis=1)
diff = (100 * rising / valid)[valid >= MIN_STATES].dropna()
avg13 = diff.rolling(13).mean()

last_date = diff.index[-1]
last_yoy = yoy.loc[last_date]
rising_states = sorted(c[:2] for c in last_yoy[last_yoy > 0].index)
n_valid = int(valid.loc[last_date])
pctile = (avg13.dropna() < avg13.iloc[-1]).mean() * 100

# ── Chart ────────────────────────────────────────────────────────────────────
usrec = fred("USREC", "1987-01-01")
fig = go.Figure()
in_rec, rec_start = False, None
for d, v in usrec.items():
    if v == 1 and not in_rec:
        in_rec, rec_start = True, d
    elif v == 0 and in_rec:
        in_rec = False
        if d >= diff.index[0]:
            fig.add_vrect(x0=rec_start, x1=d, fillcolor="gray", opacity=0.18,
                          line_width=0, layer="below")
if in_rec:
    fig.add_vrect(x0=rec_start, x1=diff.index[-1], fillcolor="gray",
                  opacity=0.18, line_width=0, layer="below")

fig.add_trace(go.Scatter(
    x=diff.index, y=diff, name="% states rising (weekly)",
    line=dict(color="#9db9d8", width=1),
    hovertemplate="%{x|%Y-%m-%d}: %{y:.1f}%<extra>Weekly</extra>"))
fig.add_trace(go.Scatter(
    x=avg13.index, y=avg13, name="13-week average",
    line=dict(color="#0057A8", width=2.2),
    hovertemplate="%{x|%Y-%m-%d}: %{y:.1f}%<extra>13-wk avg</extra>"))
fig.add_hline(y=50, line_dash="dash", line_color="#888", line_width=1)
fig.update_layout(
    template="plotly_white", height=560, hovermode="x unified",
    margin=dict(l=60, r=30, t=40, b=40),
    legend=dict(orientation="h", y=1.06, x=0),
    yaxis=dict(title="% of states (50 + DC)", range=[0, 100], ticksuffix="%"),
    xaxis=dict(rangeselector=dict(buttons=[
        dict(count=5, label="5Y", step="year", stepmode="backward"),
        dict(count=10, label="10Y", step="year", stepmode="backward"),
        dict(step="all", label="All")])),
    font=dict(family="Arial, sans-serif", size=12),
)
chart_html = fig.to_html(full_html=False, include_plotlyjs="cdn", div_id="claims-chart")

# ── Chart 2: diffusion (advanced) vs 12m change in unemployment ──────────────
from plotly.subplots import make_subplots

unrate = fred("UNRATE", "1985-01-01").resample("MS").mean()
du12 = (unrate - unrate.shift(12)).dropna()
diff_m = diff.resample("MS").mean().dropna()
ex_covid = (diff_m.index < "2020-01-01") | (diff_m.index > "2021-12-01")
X_END = "2027-12-31"

fig2 = make_subplots(specs=[[{"secondary_y": True}]])
for v in fig.layout.shapes:  # reuse recession shading
    if v.type == "rect":
        fig2.add_vrect(x0=v.x0, x1=v.x1, fillcolor="gray", opacity=0.18,
                       line_width=0, layer="below")
SHIFTS = [0, 3, 6, 12]
corrs = {}
for s in SHIFTS:
    fwd = (unrate.shift(-s) - unrate.shift(-s + 12)).reindex(diff_m.index)
    corrs[s] = diff_m[ex_covid].corr(fwd[ex_covid])
    x = diff_m.copy()
    x.index = x.index + pd.DateOffset(months=s)
    fig2.add_trace(go.Scatter(
        x=x.index, y=x, visible=(s == 3),
        name=f"Claims diffusion (advanced {s}m)" if s else "Claims diffusion",
        line=dict(color="#0057A8", width=1.8),
        hovertemplate="%{y:.1f}%<extra>Diffusion</extra>"), secondary_y=False)
fig2.add_trace(go.Scatter(
    x=du12.index, y=du12, name="Unemployment rate, 12m change",
    line=dict(color="#C8102E", width=1.8),
    hovertemplate="%{y:+.1f} pp<extra>ΔUNRATE 12m</extra>"), secondary_y=True)
fig2.add_hline(y=50, line_dash="dash", line_color="#888", line_width=1)


def t2(s):
    return (f"Claims Diffusion (advanced {s}m) vs 12m Change in Unemployment"
            f" — corr {corrs[s]:.2f} (ex-2020/21)")


buttons = [dict(label=f"Lead {s}m" if s else "No lead", method="update",
                args=[{"visible": [j == i for j in range(len(SHIFTS))] + [True]},
                      {"title.text": t2(s)}]) for i, s in enumerate(SHIFTS)]
fig2.update_layout(
    template="plotly_white", height=580, hovermode="x unified", title=t2(3),
    updatemenus=[dict(buttons=buttons, active=1, x=0, y=1.13, xanchor="left",
                      direction="right", type="buttons")],
    legend=dict(orientation="h", y=-0.12), margin=dict(l=60, r=60, t=110, b=40),
    xaxis=dict(range=[diff_m.index[0], X_END]),
    font=dict(family="Arial, sans-serif", size=12),
)
fig2.update_yaxes(title_text="% of states with rising claims", range=[0, 100],
                  ticksuffix="%", secondary_y=False)
fig2.update_yaxes(title_text="Δ unemployment rate, 12m (pp) — 2020 spike clipped",
                  range=[-3, 5], zeroline=True, zerolinecolor="#C8102E",
                  secondary_y=True)
chart2_html = fig2.to_html(full_html=False, include_plotlyjs=False, div_id="unrate-chart")

# ── HTML wrapper ─────────────────────────────────────────────────────────────
html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>State Jobless Claims Diffusion Index — boquin.xyz</title>
  <style>
    body  {{ margin:0; background:#f9f9f9; font-family:Arial,sans-serif; }}
    .header {{
      background:#1a1a2e; color:#fff; padding:18px 28px 14px;
      display:flex; align-items:center; justify-content:space-between;
    }}
    .header h1 {{ margin:0; font-size:1.15rem; font-weight:600; }}
    .header a  {{ color:#7eb8f7; font-size:0.85rem; text-decoration:none; }}
    .header a:hover {{ text-decoration:underline; }}
    .stats {{
      display:flex; gap:28px; flex-wrap:wrap;
      background:#fff; border-bottom:1px solid #e0e0e0;
      padding:12px 28px; font-size:0.88rem; color:#444; align-items:flex-end;
    }}
    .stat {{ display:flex; flex-direction:column; }}
    .stat-label {{ font-size:0.72rem; color:#888; text-transform:uppercase;
                   letter-spacing:.05em; margin-bottom:2px; }}
    .stat-value {{ font-size:1.05rem; font-weight:600; color:#1a1a2e; }}
    .chart-wrap {{ padding:12px 16px 4px; }}
    .note {{ padding:0 28px 8px; font-size:0.82rem; color:#555; line-height:1.5; }}
    .footer {{ text-align:center; padding:12px; font-size:0.78rem; color:#aaa; }}
  </style>
</head>
<body>
  <div class="header">
    <h1>📉 State Initial Jobless Claims — Diffusion Index</h1>
    <a href="/">← boquin.xyz</a>
  </div>
  <div class="stats">
    <div class="stat"><span class="stat-label">Week ending</span>
      <span class="stat-value">{last_date:%Y-%m-%d}</span></div>
    <div class="stat"><span class="stat-label">% states rising</span>
      <span class="stat-value">{diff.iloc[-1]:.1f}% ({len(rising_states)}/{n_valid})</span></div>
    <div class="stat"><span class="stat-label">13-wk avg</span>
      <span class="stat-value">{avg13.iloc[-1]:.1f}%</span></div>
    <div class="stat"><span class="stat-label">13-wk avg percentile (since 1987)</span>
      <span class="stat-value">{pctile:.0f}th</span></div>
    <div class="stat"><span class="stat-label">Rising states</span>
      <span class="stat-value">{", ".join(rising_states) or "none"}</span></div>
  </div>
  <div class="chart-wrap">{chart_html}</div>
  <div class="note">
    A state counts as <b>rising</b> when its 4-week average of initial claims
    (not seasonally adjusted) is above the same week one year earlier. The index
    is the share of reporting states that are rising; weeks with fewer than
    {MIN_STATES} reporting states are excluded. Shaded areas are NBER recessions.
    Source: U.S. Employment and Training Administration via FRED ({{ST}}ICLAIMS).
  </div>
  <div class="chart-wrap">{chart2_html}</div>
  <div class="note">
    Breadth leads unemployment: the index correlates best with the 12-month change
    in the unemployment rate about 3 months later, and still meaningfully 12 months
    later. Use the buttons to shift the index forward. Correlations exclude
    2020–21. The right axis is capped at +5pp, which clips the 2020 spike.
    Source: BLS UNRATE via FRED.
  </div>
  <div class="footer">Updated {date.today():%Y-%m-%d} · boquin.xyz</div>
</body>
</html>
"""
os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
with open(OUTPUT_PATH, "w") as f:
    f.write(html)
print(f"Wrote {OUTPUT_PATH} — latest {last_date:%Y-%m-%d}: {diff.iloc[-1]:.1f}% "
      f"({len(rising_states)}/{n_valid}), 13wk {avg13.iloc[-1]:.1f}%")
