#!/usr/bin/env python3
"""
Post-processor for the S&P 500 Pricing Power Monitor (boquin.xyz).

Takes raw weekly Gemma 4 Pricing Power HTML from DataVizHonduran/earnings-recaps,
computes transparent quantitative sector pricing-power scores, fetches weekly
historical snapshots for trend/diffusion tracking, normalizes & links S&P 500
entities directly to local earnings tearsheets, tags cost drivers, and renders
an upgraded Beige-Book-styled interactive monitor.

Zero external Python dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


# Canonical S&P 500 company names & common variants -> Ticker
COMPANY_TO_TICKER: dict[str, str] = {
    "Starbucks": "SBUX",
    "Ralph Lauren": "RL",
    "Airbnb": "ABNB",
    "Norwegian Cruise Line": "NCLH",
    "Norwegian": "NCLH",
    "Williams-Sonoma": "WSM",
    "Chipotle Mexican Grill": "CMG",
    "Chipotle": "CMG",
    "Royal Caribbean": "RCL",
    "Nike": "NKE",
    "Lululemon Athletica": "LULU",
    "Lululemon": "LULU",
    "AutoZone": "AZO",
    "TJX Companies": "TJX",
    "TJX": "TJX",
    "The Hershey Company": "HSY",
    "Hershey": "HSY",
    "Campbell Soup Company": "CPB",
    "Campbell Soup": "CPB",
    "Campbell's": "CPB",
    "Kroger": "KR",
    "Walmart": "WMT",
    "Kenvue": "KVUE",
    "Hormel Foods": "HRL",
    "Hormel": "HRL",
    "Dollar General": "DG",
    "PepsiCo": "PEP",
    "Archer-Daniels-Midland": "ADM",
    "Cboe Global Markets": "CBOE",
    "Cboe": "CBOE",
    "Visa": "V",
    "Mastercard": "MA",
    "CME Group": "CME",
    "American Express": "AXP",
    "Morgan Stanley": "MS",
    "Goldman Sachs": "GS",
    "JPMorgan Chase": "JPM",
    "JPMorgan": "JPM",
    "Bank of America": "BAC",
    "Wells Fargo": "WFC",
    "Citigroup": "C",
    "BlackRock": "BLK",
    "Charles Schwab": "SCHW",
    "Progressive": "PGR",
    "Allstate": "ALL",
    "Travelers": "TRV",
    "Chubb": "CB",
    "Ameriprise Financial": "AMP",
    "Ameriprise": "AMP",
    "Willis Towers Watson": "WTW",
    "Meta Platforms": "META",
    "Meta": "META",
    "Alphabet": "GOOGL",
    "Google": "GOOGL",
    "Netflix": "NFLX",
    "Walt Disney": "DIS",
    "Disney": "DIS",
    "Comcast": "CMCSA",
    "Charter Communications": "CHTR",
    "T-Mobile US": "TMUS",
    "T-Mobile": "TMUS",
    "Live Nation Entertainment": "LYV",
    "Live Nation": "LYV",
    "Verizon Communications": "VZ",
    "Verizon": "VZ",
    "AT&T": "T",
    "VeriSign": "VRSN",
    "Verisign": "VRSN",
    "Zebra Technologies": "ZBRA",
    "Applied Materials": "AMAT",
    "Super Micro Computer": "SMCI",
    "Accenture": "ACN",
    "NXP Semiconductors": "NXPI",
    "Microchip Technology": "MCHP",
    "Microchip": "MCHP",
    "Microsoft": "MSFT",
    "Apple": "AAPL",
    "NVIDIA": "NVDA",
    "Nvidia": "NVDA",
    "Broadcom": "AVGO",
    "Oracle": "ORCL",
    "Salesforce": "CRM",
    "Adobe": "ADBE",
    "Intel": "INTC",
    "Cisco Systems": "CSCO",
    "Cisco": "CSCO",
    "Qualcomm": "QCOM",
    "Texas Instruments": "TXN",
    "Analog Devices": "ADI",
    "Lam Research": "LRCX",
    "KLA": "KLAC",
    "ServiceNow": "NOW",
    "Intuit": "INTU",
    "Motorola Solutions": "MSI",
    "IBM": "IBM",
    "Amazon": "AMZN",
    "Tesla": "TSLA",
    "Home Depot": "HD",
    "Lowe's": "LOW",
    "McDonald's": "MCD",
    "Booking Holdings": "BKNG",
    "Marriott": "MAR",
    "Hilton": "HLT",
    "Costco": "COST",
    "Procter & Gamble": "PG",
    "Coca-Cola": "KO",
    "Mondelez": "MDLZ",
    "Philip Morris": "PM",
    "Colgate-Palmolive": "CL",
    "Kimberly-Clark": "KMB",
    "General Mills": "GIS",
    "Sysco": "SYY",
    "Target": "TGT",
    "ExxonMobil": "XOM",
    "Exxon Mobil": "XOM",
    "Chevron": "CVX",
    "ConocoPhillips": "COP",
    "Kinder Morgan": "KMI",
    "ONEOK": "OKE",
    "Schlumberger": "SLB",
    "Halliburton": "HAL",
    "Valero": "VLO",
    "Marathon Petroleum": "MPC",
    "Phillips 66": "PSX",
    "UnitedHealth": "UNH",
    "Eli Lilly": "LLY",
    "Johnson & Johnson": "JNJ",
    "AbbVie": "ABBV",
    "Merck": "MRK",
    "Pfizer": "PFE",
    "Amgen": "AMGN",
    "Intuitive Surgical": "ISRG",
    "Vertex Pharmaceuticals": "VRTX",
    "Align Technology": "ALGN",
    "GE HealthCare": "GEHC",
    "Cigna": "CI",
    "Baxter": "BAX",
    "Solventum": "SOLV",
    "Labcorp": "LH",
    "IDEXX Laboratories": "IDXX",
    "STERIS": "STE",
    "Thermo Fisher": "TMO",
    "Danaher": "DHR",
    "Abbott": "ABT",
    "Medtronic": "MDT",
    "Stryker": "SYK",
    "Boston Scientific": "BSX",
    "HCA Healthcare": "HCA",
    "Caterpillar": "CAT",
    "Deere": "DE",
    "Honeywell": "HON",
    "Boeing": "BA",
    "Lockheed Martin": "LMT",
    "Northrop Grumman": "NOC",
    "General Dynamics": "GD",
    "GE Aerospace": "GE",
    "GE Vernova": "GEV",
    "Union Pacific": "UNP",
    "FedEx": "FDX",
    "Delta Air Lines": "DAL",
    "United Airlines": "UAL",
    "Southwest Airlines": "LUV",
    "American Airlines": "AAL",
    "Otis": "OTIS",
    "Carrier": "CARR",
    "Trane Technologies": "TT",
    "Johnson Controls": "JCI",
    "Eaton": "ETN",
    "Illinois Tool Works": "ITW",
    "AMETEK": "AME",
    "Xylem": "XYL",
    "Allegion": "ALLE",
    "Broadridge": "BR",
    "Textron": "TXT",
    "J.B. Hunt": "JBHT",
    "Linde": "LIN",
    "Air Products": "APD",
    "Sherwin-Williams": "SHW",
    "Ecolab": "ECL",
    "Freeport-McMoRan": "FCX",
    "Newmont": "NEM",
    "Nucor": "NUE",
    "Steel Dynamics": "STLD",
    "Ball Corporation": "BALL",
    "LyondellBasell": "LYB",
    "PPG Industries": "PPG",
    "Crown Castle": "CCI",
    "Host Hotels": "HST",
    "Weyerhaeuser": "WY",
    "Prologis": "PLD",
    "American Tower": "AMT",
    "Equinix": "EQIX",
    "Public Storage": "PSA",
    "Realty Income": "O",
    "NextEra Energy": "NEE",
    "Southern Company": "SO",
    "Duke Energy": "DUK",
    "American Water Works": "AWK",
    "American Electric Power": "AEP",
    "Pinnacle West": "PNW",
    "CenterPoint Energy": "CNP",
    "PG&E": "PCG",
    "Sempra": "SRE",
    "Dominion Energy": "D",
    "Exelon": "EXC",
}

# Non-S&P 500 firms occasionally surfaced by LLM earnings transcripts
NON_SP500_ENTITIES: dict[str, str] = {
    "Tokyo Electron": "Nikkei 225 · 8035.T (Non-S&P 500)",
    "TSMC": "TWSE · 2330.TW (Non-S&P 500)",
    "ASML": "Euronext · ASML (Non-S&P 500)",
    "Novo Nordisk": "OMX · NOVO-B (Non-S&P 500)",
    "SAP": "XETRA · SAP (Non-S&P 500)",
    "LVMH": "Euronext · MC.PA (Non-S&P 500)",
}

# Valid uppercase tickers that might not have a local tearsheet yet
KNOWN_EXTRA_TICKERS: set[str] = {
    "IDXX", "STE", "PFE", "SOLV", "JCI", "MSI", "SMCI", "MCHP", "ZBRA",
    "RL", "ABNB", "NCLH", "WSM", "LULU", "TJX", "CPB", "WMT", "KVUE",
    "HRL", "ADM", "LYV", "BALL", "PPL", "PNW", "NRG", "NVDA", "AVGO",
    "COST", "HD", "TGT", "DUK", "EXC", "MDT", "ETN", "DE", "GD", "GIS",
    "O", "T",
}

# Uppercase acronyms that must NEVER be mistaken for stock tickers
TICKER_STOPLIST: set[str] = {
    "AI", "ASP", "ASPS", "ARPU", "AUR", "B2B", "B2C", "BPS", "CAPEX", "CEO",
    "CFO", "COGS", "CPI", "DM", "EBITDA", "EDGAR", "EM", "EPS", "ESG", "ETF",
    "EU", "FED", "FOMC", "FX", "GAAP", "GDP", "GICS", "GM", "GMS", "IRA",
    "ISM", "IT", "LNG", "M&A", "MOM", "NGL", "NGLS", "O&M", "OECD", "OPEC",
    "PCE", "PE", "PMI", "PPI", "Q1", "Q2", "Q3", "Q4", "QOQ", "R&D", "REIT",
    "REITS", "ROI", "ROIC", "S&P", "SEC", "SG&A", "SP500", "UK", "US", "USA",
    "USD", "UTC", "VIP", "WTI", "YOY", "YTD", "TTM", "NTM", "FX", "EV", "HY",
    "IG", "ISM", "NBER", "BLS", "BEA", "EIA", "DOJ", "FTC", "FDA", "CMS",
    "THE", "AND", "FOR", "NOT", "ARE", "BUT", "ALL", "NEW", "ONE", "TWO",
}

# Macro CPI/PPI basket mapping per GICS sector
SECTOR_MACRO_MAP: dict[str, dict[str, str]] = {
    "industrials": {
        "etf": "XLI",
        "cpi_bucket": "Core Goods & Transport Services (Airfares, Freight)",
        "weight_note": "Leading signal for PPI Final Demand & airline/parcel CPI",
    },
    "materials": {
        "etf": "XLB",
        "cpi_bucket": "PPI Processed Goods & Intermediate Materials",
        "weight_note": "Upstream pipeline pressure into Core Goods CPI (3–6m lead)",
    },
    "communication-services": {
        "etf": "XLC",
        "cpi_bucket": "Wireless Services, Recreation & Live Events",
        "weight_note": "Tracks Services ex-Shelter pricing stickiness",
    },
    "financials": {
        "etf": "XLF",
        "cpi_bucket": "Motor Vehicle & Homeowners Insurance, Financial Fees",
        "weight_note": "Key driver of Supercore CPI (Insurance & Financial Services)",
    },
    "utilities": {
        "etf": "XLU",
        "cpi_bucket": "Electricity, Piped Gas & Water/Sewer CPI",
        "weight_note": "Regulated rate-case floor + AI data-center power tariff pass-through",
    },
    "information-technology": {
        "etf": "XLK",
        "cpi_bucket": "IT Hardware, Software & Enterprise Services",
        "weight_note": "AI memory/component bottleneck vs structural tech deflation",
    },
    "energy": {
        "etf": "XLE",
        "cpi_bucket": "Headline Energy CPI (Gasoline, Nat Gas, Fuel Oil)",
        "weight_note": "Immediate headline CPI impulse & indirect transport surcharge",
    },
    "real-estate": {
        "etf": "XLRE",
        "cpi_bucket": "Shelter (OER, Rent) & Lodging Away From Home",
        "weight_note": "Largest CPI weight (~36%); watches contractual escalators & hotel ADRs",
    },
    "consumer-discretionary": {
        "etf": "XLY",
        "cpi_bucket": "Core Goods (Apparel, Furnishings) & Food Away / Travel",
        "weight_note": "Barometer of tariff pass-through vs consumer pushback",
    },
    "consumer-staples": {
        "etf": "XLP",
        "cpi_bucket": "Food at Home & Household Nondurables CPI",
        "weight_note": "Brand-vs-retailer tug-of-war on grocery shelf inflation",
    },
    "health-care": {
        "etf": "XLV",
        "cpi_bucket": "Medical Care Services & Prescription Drugs CPI/PCE",
        "weight_note": "Heavy PCE weight (~17%); IRA drug pricing vs hospital/payer inflation",
    },
}

COST_DRIVER_RULES: list[tuple[str, str, list[str]]] = [
    ("tariffs", "Tariffs & Trade", [
        r"\btariff(?:s)?\b", r"\btrade policy\b", r"\btrade costs?\b", r"\bimport dut",
    ]),
    ("ai-memory", "AI & Memory Costs", [
        r"\bmemory (?:chip|component|market)", r"\bai[- ]driven\b", r"\bai demand\b",
        r"\bdata centers?\b", r"\bcloud transition\b", r"\bhardware components?\b",
    ]),
    ("energy-fuel", "Energy & Fuel", [
        r"\bfuel\b", r"\boil prices?\b", r"\bnatural gas\b", r"\bngl\b",
        r"\benergy (?:volatility|pass-through|and chemicals)\b", r"\bpower supply\b",
        r"\bcommodity pric",
    ]),
    ("freight", "Freight & Logistics", [
        r"\bfreight\b", r"\blogistics\b", r"\bpostage\b", r"\bintermodal\b",
        r"\bsupply chain\b",
    ]),
    ("regulatory", "Regulatory / Rates", [
        r"\bregulatory\b", r"\brate cases?\b", r"\binflation reduction act\b",
        r"\bira\b", r"\bcourt decisions?\b", r"\bmethane fees?\b",
        r"\bauthorized (?:rate|annualized)\b",
    ]),
    ("contractual", "Contractual Escalators", [
        r"\bcontractual\b", r"\bescalators?\b", r"\btake-or-pay\b",
        r"\bsole-source\b", r"\bscheduled (?:fee|moderate|increase)", r"\bpassthrough mechanisms?\b",
    ]),
    ("commodities", "Raw Materials & COGS", [
        r"\braw material", r"\bcogs\b", r"\bcost of goods sold\b",
        r"\baluminum\b", r"\bferrous scrap\b", r"\bsteel\b", r"\bbeef\b",
        r"\bpetrochemicals?\b", r"\bchemicals?\b",
    ]),
    ("promo", "Promo & Competition", [
        r"\bdiscounting\b", r"\bprice investments?\b", r"\bprice reductions?\b",
        r"\bpromotional\b", r"\bconceding\b", r"\bmarket share\b",
        r"\bcustomer affordability\b", r"\bsubsidies\b",
    ]),
]


def parse_report_date_from_filename(name: str) -> tuple[int, int, int] | None:
    """Parse pricing_power_MM-DD-YY.html -> (YYYY, MM, DD) for true chronological sorting."""
    m = re.search(r"pricing_power_(\d{2})-(\d{2})-(\d{2})\.html$", name)
    if not m:
        return None
    mm, dd, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return (2000 + yy, mm, dd)


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def load_tearsheet_map(tearsheets_dir: Path) -> dict[str, str]:
    """Map TICKER -> latest filename (e.g. 'UPS': 'UPS_2026-04-28.html')."""
    mapping: dict[str, tuple[str, str]] = {}
    if not tearsheets_dir.is_dir():
        return {}
    for entry in tearsheets_dir.iterdir():
        if not entry.is_file() or not entry.name.endswith(".html"):
            continue
        m = re.match(r"^([A-Z0-9.\-]+)_(\d{4}-\d{2}-\d{2})\.html$", entry.name)
        if not m:
            continue
        ticker, date_str = m.group(1), m.group(2)
        prev = mapping.get(ticker)
        if prev is None or date_str > prev[0]:
            mapping[ticker] = (date_str, entry.name)
    return {k: v[1] for k, v in mapping.items()}


def parse_raw_report(raw_html: str) -> dict[str, Any]:
    """Parse raw Gemma 4 Pricing Power HTML (or previously embedded JSON snapshot)."""
    # Idempotency check: if input is already enhanced, recover exact raw parsed data
    snap_match = re.search(
        r'<script[^>]+id="pp-source-snapshot"[^>]*>(.*?)</script>',
        raw_html,
        re.DOTALL,
    )
    if snap_match:
        try:
            return json.loads(snap_match.group(1))
        except json.JSONDecodeError:
            pass

    title_m = re.search(r"<title>(.*?)</title>", raw_html, re.DOTALL | re.IGNORECASE)
    title = strip_tags(title_m.group(1)) if title_m else "Pricing Power Monitor"
    quarter_m = re.search(r"(Q[1-4]\s+20\d{2})", title)
    quarter = quarter_m.group(1) if quarter_m else ""

    sub_m = re.search(r'<div class="sub">(.*?)</div>', raw_html, re.DOTALL)
    sub_text = strip_tags(sub_m.group(1)) if sub_m else ""

    ts_m = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+UTC)", sub_text)
    if not ts_m:
        ts_m = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+UTC)", raw_html)
    generated_utc = ts_m.group(1) if ts_m else ""

    model_m = re.search(r"Model:\s*([^\s·<]+)", sub_text)
    if not model_m:
        model_m = re.search(r"Generated by\s+([^\s·<]+)", raw_html)
    model_name = model_m.group(1).strip() if model_m else "google/gemma-4-31B-it"

    # Executive Summary
    exec_m = re.search(
        r'<section[^>]+class="exec-panel"[^>]*>(.*?)</section>',
        raw_html,
        re.DOTALL,
    )
    exec_html = exec_m.group(1) if exec_m else ""
    exec_sections = _parse_exec_summary(exec_html)

    # 11 GICS Sectors
    sectors: list[dict[str, Any]] = []
    sec_pattern = re.compile(
        r'<section\s+class="sector"\s+id="([^"]+)">\s*'
        r'<div\s+class="sector-header">\s*<h2>(.*?)</h2>\s*</div>\s*'
        r'<div\s+class="sector-body">(.*?)</div>\s*</section>',
        re.DOTALL,
    )
    for m in sec_pattern.finditer(raw_html):
        sec_id = m.group(1).strip()
        sec_name = strip_tags(m.group(2))
        body_html = m.group(3).strip()
        subsections = _parse_sector_subsections(body_html)
        sectors.append({
            "id": sec_id,
            "name": sec_name,
            "subsections": subsections,
        })

    return {
        "title": title,
        "quarter": quarter,
        "generated_utc": generated_utc,
        "model": model_name,
        "exec": exec_sections,
        "sectors": sectors,
    }


def _parse_exec_summary(exec_html: str) -> dict[str, str]:
    """Extract the 4 labeled paragraphs of the Executive Summary."""
    result = {
        "aggregate_trend": "",
        "strongest_sectors": "",
        "weakest_sectors": "",
        "inflation_signal": "",
        "raw_paragraphs": [],
    }
    paras = [strip_tags(p) for p in re.findall(r"<p>(.*?)</p>", exec_html, re.DOTALL)]
    paras = [p for p in paras if p]

    key_map = {
        "aggregate pricing trend": "aggregate_trend",
        "strongest sectors": "strongest_sectors",
        "weakest sectors": "weakest_sectors",
        "inflation signal": "inflation_signal",
    }

    current_key: str | None = None
    for p in paras:
        p_low = p.lower().rstrip(":").strip()
        if p_low.startswith("pricing power executive summary"):
            continue
        matched_inline = False
        for label, key in key_map.items():
            if p_low == label:
                current_key = key
                matched_inline = True
                break
            if p_low.startswith(label + ":"):
                val = p.split(":", 1)[1].strip()
                result[key] = (result[key] + " " + val).strip()
                current_key = key
                matched_inline = True
                break
        if not matched_inline and current_key:
            result[current_key] = (result[current_key] + " " + p).strip()
        elif not matched_inline:
            result["raw_paragraphs"].append(p)
    return result


def _parse_sector_subsections(body_html: str) -> dict[str, str]:
    """Split sector body HTML into the 4 standard subsections."""
    chunks = re.split(r"<h2>(.*?)</h2>", body_html, flags=re.DOTALL | re.IGNORECASE)
    out = {
        "pricing_environment": "",
        "cost_pass_through": "",
        "leaders_laggards": "",
        "margin_outlook": "",
    }
    heading_map = {
        "pricing environment": "pricing_environment",
        "cost pass-through": "cost_pass_through",
        "cost pass through": "cost_pass_through",
        "leaders & laggards": "leaders_laggards",
        "leaders and laggards": "leaders_laggards",
        "margin outlook": "margin_outlook",
    }
    for i in range(1, len(chunks), 2):
        h = strip_tags(chunks[i]).lower().strip()
        content_html = chunks[i + 1] if i + 1 < len(chunks) else ""
        # Convert paragraphs/lists to clean text (preserving basic sentences)
        paras = [strip_tags(p) for p in re.findall(r"<p>(.*?)</p>", content_html, re.DOTALL)]
        lis = [strip_tags(li) for li in re.findall(r"<li>(.*?)</li>", content_html, re.DOTALL)]
        text = " ".join(p for p in paras + lis if p).strip()
        if not text:
            text = strip_tags(content_html)
        for k, target in heading_map.items():
            if k in h:
                out[target] = text
                break
    return out


def _score_text_dimension(
    text: str,
    lead_rules: list[tuple[str, int]],
    pos_terms: list[tuple[str, float]],
    neg_terms: list[tuple[str, float]],
    base: float = 52.0,
) -> int:
    """Deterministic lexical scorer anchored on the lead sentence + full paragraph."""
    if not text:
        return 50
    t_low = text.lower()
    # First sentence carries high structural weight in Gemma 4 reports
    first_sent = re.split(r"(?<=[.!?])\s+", t_low, maxsplit=1)[0]

    score = base
    lead_hit = False
    for pattern, delta in lead_rules:
        if re.search(pattern, first_sent):
            score += delta
            lead_hit = True
            break
    if not lead_hit:
        for pattern, delta in lead_rules:
            if re.search(pattern, t_low):
                score += delta * 0.55
                break

    pos_sum = 0.0
    for pattern, weight in pos_terms:
        hits = len(re.findall(pattern, t_low))
        if hits:
            pos_sum += weight * min(hits, 2)

    neg_sum = 0.0
    for pattern, weight in neg_terms:
        hits = len(re.findall(pattern, t_low))
        if hits:
            neg_sum += weight * min(hits, 2)

    score += min(pos_sum, 24.0) - min(neg_sum, 26.0)
    return int(max(12, min(95, round(score))))


def score_sector(sec: dict[str, Any], exec_summary: dict[str, str], leaders_n: int, laggards_n: int) -> dict[str, Any]:
    """Compute transparent sub-scores (0-100) and composite score for one sector."""
    subs = sec["subsections"]

    # 1. Price Realization
    price_score = _score_text_dimension(
        subs.get("pricing_environment", ""),
        lead_rules=[
            (r"generally robust|broadly robust|strongly rising|robust pricing", +24),
            (r"generally firm|remains firm|firm pricing|moderate to robust", +18),
            (r"moderate upward|steady,? incremental|generally raising|regulatory-driven increases", +10),
            (r"generally stable|remains stable", +4),
            (r"divergent|mixed.*moderate|mixed.*strategic", -2),
            (r"mixed", -5),
            (r"softening|constrained|compressing|weakening|declining", -18),
        ],
        pos_terms=[
            (r"\brobust\b", 4.5),
            (r"\bproactively announcing\b|\baggressive pricing\b", 5.0),
            (r"\bdouble-digit\b|\brecord\b|\bmid-teens\b|\b1[2-9]%\b|\b2\d%\b", 4.5),
            (r"\bprice realization\b|\braising prices\b|\bprice increases?\b|\bhigher net prices\b", 3.0),
            (r"\bauthorized (?:rate|annualized)\b|\bcontractual escalators?\b|\bscheduled\b", 3.5),
            (r"\bsteady\b|\bfirm\b|\bstrong\b", 2.5),
        ],
        neg_terms=[
            (r"\bsoftening\b|\bsoften\b", 5.5),
            (r"\bprice reductions?\b|\bprice investments?\b|\bdiscounting\b", 6.5),
            (r"\bprice erosion\b|\bdecline\b|\bdownward pressure\b|\bunfavorable price\b", 6.0),
            (r"\bregulatory price-setting\b|\binflation reduction act\b", 6.5),
            (r"\blower average fee\b|\bnarrower product price\b|\blower merchandise margins\b", 5.5),
            (r"\baccommodative\b|\bmore affordable pricing\b|\bcautious pricing\b", 4.5),
        ],
        base=53.0,
    )

    # 2. Cost Pass-Through
    passthrough_score = _score_text_dimension(
        subs.get("cost_pass_through", ""),
        lead_rules=[
            (r"largely passing through|successfully passing|broadly passing|strong pass-through", +22),
            (r"combination of (?:regulatory recoveries|strategic pass-through)|performing as intended", +10),
            (r"varying degrees|varying strategies|varies|mixed|uneven", -2),
            (r"struggling to pass|unable to pass|largely absorbing|limited pass-through", -20),
        ],
        pos_terms=[
            (r"\bmore than offset\b|\bperforming as intended\b|\bimproved ability to offset\b", 6.5),
            (r"\bsuccessfully passing\b|\bsuccessfully passed\b|\btake-or-pay\b|\bfee-based\b", 5.5),
            (r"\bpassing through\b|\brecovering previously imposed\b|\bstrong card fee growth\b", 4.0),
            (r"\bpass costs to customers\b|\bgrowth pays for growth\b|\brate recovery\b", 4.5),
            (r"\bmenu price increases\b|\bfuel surcharges?\b|\bpremium rate increases\b", 3.0),
            (r"\bmodest relief\b|\beasing\b", 2.0),
        ],
        neg_terms=[
            (r"\bnot been fully passed through\b|\bwithout explicit price offsets\b", 7.5),
            (r"\bmore than offset by the negative\b|\beroded\b", 7.5),
            (r"\babsorbing (?:costs|higher)\b|\bonly partially successful\b", 6.0),
            (r"\bpartially offset by persistent\b|\bpartially offset\b", 4.0),
            (r"\bone-time tariff refunds? rather than organic\b|\bexternal relief\b", 6.5),
            (r"\bheadwind\b|\bnegative impacts? from tariffs?\b", 5.0),
            (r"\bmargin compression\b", 5.5),
        ],
        base=52.0,
    )

    # 3. Margin Outlook
    margin_score = _score_text_dimension(
        subs.get("margin_outlook", ""),
        lead_rules=[
            (r"generally expanding|robust margin expansion|broadly expanding", +24),
            (r"expanding to stable|generally stable to expanding|stable to expanding", +16),
            (r"stable to modestly expanding|stable to slightly expanding", +11),
            (r"generally stable|remains stable", +4),
            (r"\bmixed\b", -2),
            (r"stable to slightly compressing", -14),
            (r"stable to compressing|fragile|compressing|under pressure", -22),
        ],
        pos_terms=[
            (r"\brobust margin expansion\b|\bexpanding margins?\b|\bfurther gross margin expansion\b", 5.0),
            (r"\bspread expansion\b|\bexceeds the impact of inflation\b|\bmargin support\b", 4.5),
            (r"\bimproving margins?\b|\bexpansion driven by\b|\boperating leverage\b", 3.5),
            (r"\bstable to positive\b|\bstable path\b", 2.5),
        ],
        neg_terms=[
            (r"\bmargin compression\b|\bcompressing\b|\bfragile\b", 6.5),
            (r"\bunder pressure\b|\bpressured\b|\bconstrained\b|\bsoftening profitability\b", 5.5),
            (r"\bheadwinds?\b|\bmargin risks?\b|\bdiminish\b", 4.0),
            (r"\b55% year-over-year increase in total costs\b|\bpersistent fixed-cost inflation\b", 5.0),
            (r"\bpartially offset\b|\btempered\b|\buneven\b", 2.5),
        ],
        base=52.0,
    )

    # 4. Executive Summary anchor + Leaders/Laggards balance
    sec_name_low = sec["name"].lower()
    strongest_low = exec_summary.get("strongest_sectors", "").lower()
    weakest_low = exec_summary.get("weakest_sectors", "").lower()
    exec_adj = 0
    exec_flag = "neutral"
    if sec_name_low in strongest_low:
        exec_adj = +8
        exec_flag = "strongest"
    elif sec_name_low in weakest_low:
        exec_adj = -9
        exec_flag = "weakest"

    ll_total = leaders_n + laggards_n
    ll_adj = 0.0
    if ll_total > 0:
        ll_ratio = (leaders_n - laggards_n) / ll_total  # [-1, +1]
        ll_adj = ll_ratio * 4.5

    composite = int(
        max(
            12,
            min(
                95,
                round(
                    0.38 * price_score
                    + 0.30 * passthrough_score
                    + 0.32 * margin_score
                    + exec_adj
                    + ll_adj
                ),
            ),
        )
    )

    def tier_label(v: int) -> tuple[str, str]:
        if v >= 68:
            return ("STRONG", "strong")
        if v >= 56:
            return ("FIRM", "firm")
        if v >= 45:
            return ("MIXED", "mixed")
        return ("CONSTRAINED", "weak")

    def dim_badge(v: int, labels: tuple[str, str, str]) -> tuple[str, str]:
        if v >= 62:
            return (labels[0], "green")
        if v >= 46:
            return (labels[1], "gold")
        return (labels[2], "red")

    tier, tier_cls = tier_label(composite)
    p_lbl, p_cls = dim_badge(price_score, ("Firm / Rising", "Mixed / Stable", "Softening"))
    c_lbl, c_cls = dim_badge(passthrough_score, ("High", "Partial / Mixed", "Absorbing"))
    m_lbl, m_cls = dim_badge(margin_score, ("Expanding", "Stable / Mixed", "Compressing"))

    return {
        "composite": composite,
        "tier": tier,
        "tier_cls": tier_cls,
        "exec_flag": exec_flag,
        "price_score": price_score,
        "price_label": p_lbl,
        "price_cls": p_cls,
        "passthrough_score": passthrough_score,
        "passthrough_label": c_lbl,
        "passthrough_cls": c_cls,
        "margin_score": margin_score,
        "margin_label": m_lbl,
        "margin_cls": m_cls,
    }


def detect_cost_drivers(text: str) -> list[dict[str, str]]:
    """Identify macro cost/pricing drivers referenced in a sector's text."""
    t_low = text.lower()
    found: list[dict[str, str]] = []
    for slug, label, patterns in COST_DRIVER_RULES:
        if any(re.search(p, t_low) for p in patterns):
            found.append({"slug": slug, "label": label})
    return found


def build_entity_regex(tearsheet_map: dict[str, str]) -> tuple[re.Pattern[str], set[str]]:
    """Build single-pass regex matching company names, non-S&P 500 names, and valid tickers."""
    valid_tickers = set(tearsheet_map.keys()) | KNOWN_EXTRA_TICKERS | set(COMPANY_TO_TICKER.values())
    valid_tickers = {t for t in valid_tickers if len(t) >= 2 and t not in TICKER_STOPLIST}

    # Special fix: 'Amp' in Financials (should be AMP)
    names = sorted(
        list(COMPANY_TO_TICKER.keys()) + list(NON_SP500_ENTITIES.keys()) + ["Amp"],
        key=len,
        reverse=True,
    )
    name_alts = [re.escape(n) for n in names]
    ticker_alts = sorted(valid_tickers, key=len, reverse=True)

    # Match full company names OR exact uppercase tickers (word-bounded)
    pattern = r"(?<![A-Za-z0-9&])(?:" + "|".join(name_alts + [re.escape(t) for t in ticker_alts]) + r")(?![A-Za-z0-9])"
    return re.compile(pattern), valid_tickers


def extract_entities_from_text(
    text: str,
    entity_re: re.Pattern[str],
    valid_tickers: set[str],
) -> list[dict[str, Any]]:
    """Extract unique cited companies/tickers from plain text."""
    seen: dict[str, dict[str, Any]] = {}
    for m in entity_re.finditer(text):
        token = m.group(0)
        if token in NON_SP500_ENTITIES:
            key = f"NONSP500:{token}"
            if key not in seen:
                seen[key] = {
                    "display": token,
                    "ticker": None,
                    "non_sp500": True,
                    "note": NON_SP500_ENTITIES[token],
                }
            continue
        if token == "Amp":
            ticker = "AMP"
            display = "AMP"
        elif token in COMPANY_TO_TICKER:
            ticker = COMPANY_TO_TICKER[token]
            display = token
        elif token in valid_tickers:
            ticker = token
            display = token
        else:
            continue

        if ticker not in seen:
            seen[ticker] = {
                "display": display,
                "ticker": ticker,
                "non_sp500": False,
                "note": "",
            }
        else:
            # Prefer full readable name over bare ticker when both appear (e.g. Live Nation (LYV))
            if len(display) > len(seen[ticker]["display"]) and display != ticker:
                seen[ticker]["display"] = display
    return list(seen.values())


def extract_leaders_and_laggards(
    ll_text: str,
    entity_re: re.Pattern[str],
    valid_tickers: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Split 'Leaders & Laggards' text into Leaders, Laggards, and Shifting/Bifurcated."""
    if not ll_text:
        return [], [], []

    # Split into sentences and track whether we're in the leader or laggard half
    sentences = re.split(r"(?<=[.!?])\s+", ll_text.strip())
    leaders: dict[str, dict[str, Any]] = {}
    laggards: dict[str, dict[str, Any]] = {}
    bifurcated: dict[str, dict[str, Any]] = {}

    laggard_mode = False
    laggard_cues = re.compile(
        r"\b(?:laggards?|conversely|in contrast|on the other hand|vulnerable|conceding|"
        r"relative laggard|softening outlook|more modest pricing power|acting as a laggard|"
        r"acting as laggards)\b",
        re.IGNORECASE,
    )
    bifurcated_cues = re.compile(r"\bbifurcated\b|\bsimultaneous\b|\bmixed\b", re.IGNORECASE)

    for sent in sentences:
        # Handle single sentence containing both leader and laggard clauses (e.g. ", while ...")
        if not laggard_mode and laggard_cues.search(sent):
            # Only split mid-sentence on true contrasting clause conjunctions where BOTH sides name entities
            m_cue = re.search(
                r"(?:;\s*(?:however|conversely|while|whereas)\b|,\s*(?:while|whereas|conversely|in contrast)\b|\bversus\b)",
                sent,
                re.IGNORECASE,
            )
            if m_cue and m_cue.start() > 15:
                left_part = sent[:m_cue.start()]
                right_part = sent[m_cue.start():]
                left_ents = extract_entities_from_text(left_part, entity_re, valid_tickers)
                right_ents = extract_entities_from_text(right_part, entity_re, valid_tickers)
                if left_ents and right_ents and not laggard_cues.search(left_part):
                    for ent in left_ents:
                        k = ent["ticker"] or ent["display"]
                        leaders.setdefault(k, ent)
                    for ent in right_ents:
                        k = ent["ticker"] or ent["display"]
                        laggards.setdefault(k, ent)
                    laggard_mode = True
                    continue
            laggard_mode = True

        ents = extract_entities_from_text(sent, entity_re, valid_tickers)
        if not ents:
            continue
        if bifurcated_cues.search(sent) and re.search(r"\bshows? a bifurcated\b", sent, re.IGNORECASE):
            for ent in ents:
                k = ent["ticker"] or ent["display"]
                bifurcated[k] = ent
        elif laggard_mode:
            for ent in ents:
                k = ent["ticker"] or ent["display"]
                laggards.setdefault(k, ent)
        else:
            for ent in ents:
                k = ent["ticker"] or ent["display"]
                leaders.setdefault(k, ent)

    # Resolve firms appearing in BOTH Leaders and Laggards (e.g. HST in Real Estate)
    overlap = set(leaders.keys()) & set(laggards.keys())
    for k in overlap:
        ent = leaders.pop(k)
        laggards.pop(k, None)
        ent = dict(ent)
        ent["note"] = "Cited as both near-term leader and prospective laggard"
        bifurcated[k] = ent

    # Ensure bifurcated entries aren't duplicated in leaders/laggards
    for k in list(bifurcated.keys()):
        leaders.pop(k, None)
        laggards.pop(k, None)

    return list(leaders.values()), list(laggards.values()), list(bifurcated.values())


def linkify_entities_html(
    text: str,
    entity_re: re.Pattern[str],
    valid_tickers: set[str],
    tearsheet_map: dict[str, str],
) -> str:
    """Escape text and convert S&P 500 companies/tickers into uniform styled chips/links."""
    parts: list[str] = []
    last_idx = 0
    for m in entity_re.finditer(text):
        start, end = m.span()
        if start < last_idx:
            continue
        parts.append(html.escape(text[last_idx:start]))
        token = m.group(0)

        if token in NON_SP500_ENTITIES:
            note = html.escape(NON_SP500_ENTITIES[token])
            parts.append(
                f'<span class="entity-nonsp" title="{note}">'
                f'{html.escape(token)}<sup class="nonsp-tag">non-S&amp;P</sup></span>'
            )
            last_idx = end
            continue

        if token == "Amp":
            ticker = "AMP"
            label = "AMP"
        elif token in COMPANY_TO_TICKER:
            ticker = COMPANY_TO_TICKER[token]
            label = token
        elif token in valid_tickers:
            ticker = token
            label = token
        else:
            parts.append(html.escape(token))
            last_idx = end
            continue

        # Absorb redundant immediately-following " (TICKER)" e.g. "Live Nation (LYV)"
        trailing_pat = f" ({ticker})"
        if text[end:end + len(trailing_pat)] == trailing_pat:
            end += len(trailing_pat)

        ts_file = tearsheet_map.get(ticker)
        if ts_file:
            href = f"../earnings-tearsheets/reports/{ts_file}"
            show_sub = f' <span class="tk-sub">{ticker}</span>' if label.upper() != ticker else ""
            parts.append(
                f'<a class="entity-link" href="{href}" target="_blank" rel="noopener" '
                f'title="Open {ticker} S&amp;P 500 Earnings Tearsheet">'
                f'{html.escape(label)}{show_sub}<span class="ext-arrow" aria-hidden="true">↗</span></a>'
            )
        else:
            show_sub = f' <span class="tk-sub">{ticker}</span>' if label.upper() != ticker else ""
            parts.append(
                f'<span class="entity-pill" title="{ticker} (S&amp;P 500 constituent)">'
                f'{html.escape(label)}{show_sub}</span>'
            )
        last_idx = end

    parts.append(html.escape(text[last_idx:]))
    return "".join(parts)


def fetch_github_json(url: str, timeout: int = 10) -> Any:
    headers = {
        "User-Agent": "boquin-pricing-power-enhancer/1.0",
        "Accept": "application/vnd.github.v3+json",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_text(url: str, timeout: int = 10) -> str:
    headers = {"User-Agent": "boquin-pricing-power-enhancer/1.0"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_weekly_history(
    max_weeks: int,
    entity_re: re.Pattern[str],
    valid_tickers: set[str],
) -> list[dict[str, Any]]:
    """Fetch last N weekly pricing_power_*.html reports from earnings-recaps and score them."""
    api_url = "https://api.github.com/repos/DataVizHonduran/earnings-recaps/contents/industry_reports"
    try:
        items = fetch_github_json(api_url, timeout=12)
    except Exception as exc:
        print(f"[warn] Could not fetch historical list from GitHub ({exc}); continuing without history.", file=sys.stderr)
        return []

    dated_files: list[tuple[tuple[int, int, int], str, str]] = []
    for item in items:
        name = item.get("name", "")
        parsed_dt = parse_report_date_from_filename(name)
        if parsed_dt and item.get("download_url"):
            dated_files.append((parsed_dt, name, item["download_url"]))

    dated_files.sort(key=lambda x: x[0])
    recent = dated_files[-max_weeks:]

    history: list[dict[str, Any]] = []
    for (yyyy, mm, dd), name, dl_url in recent:
        iso_date = f"{yyyy:04d}-{mm:02d}-{dd:02d}"
        short_date = dt.date(yyyy, mm, dd).strftime("%b %d")
        try:
            raw_html = fetch_text(dl_url, timeout=12)
            parsed = parse_raw_report(raw_html)
            sec_scores: dict[str, int] = {}
            for sec in parsed["sectors"]:
                ll_txt = sec["subsections"].get("leaders_laggards", "")
                ldrs, lags, _ = extract_leaders_and_laggards(ll_txt, entity_re, valid_tickers)
                sc = score_sector(sec, parsed["exec"], len(ldrs), len(lags))
                sec_scores[sec["id"]] = sc["composite"]
            if not sec_scores:
                continue
            vals = list(sec_scores.values())
            avg_score = round(sum(vals) / len(vals), 1)
            firm_cnt = sum(1 for v in vals if v >= 56)
            weak_cnt = sum(1 for v in vals if v < 45)
            breadth_pct = round(100 * firm_cnt / len(vals))
            top_id = max(sec_scores, key=lambda k: sec_scores[k])
            bot_id = min(sec_scores, key=lambda k: sec_scores[k])
            name_lookup = {s["id"]: s["name"] for s in parsed["sectors"]}
            history.append({
                "date": iso_date,
                "label": short_date,
                "filename": name,
                "avg": avg_score,
                "breadth": breadth_pct,
                "firm_cnt": firm_cnt,
                "weak_cnt": weak_cnt,
                "top_sector": name_lookup.get(top_id, top_id),
                "top_score": sec_scores[top_id],
                "bottom_sector": name_lookup.get(bot_id, bot_id),
                "bottom_score": sec_scores[bot_id],
                "sectors": sec_scores,
            })
        except Exception as exc:
            print(f"[warn] Skipping historical snapshot {name}: {exc}", file=sys.stderr)
            continue

    return history


def build_sparkline_svg(values: list[int], color: str) -> str:
    """Tiny 68x20 SVG sparkline for per-sector weekly trajectory."""
    if len(values) < 2:
        return '<span class="spark-na">—</span>'
    w, h = 68, 20
    pad_x, pad_y = 3, 3
    v_min, v_max = 25, 85
    pts: list[str] = []
    step = (w - 2 * pad_x) / max(len(values) - 1, 1)
    for idx, v in enumerate(values):
        x = pad_x + idx * step
        clamped = max(v_min, min(v_max, v))
        y = h - pad_y - ((clamped - v_min) / (v_max - v_min)) * (h - 2 * pad_y)
        pts.append(f"{x:.1f},{y:.1f}")
    last_x, last_y = pts[-1].split(",")
    mid_y = h - pad_y - ((50 - v_min) / (v_max - v_min)) * (h - 2 * pad_y)
    return (
        f'<svg class="sparkline" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'aria-label="Weekly pricing power trend">'
        f'<line x1="0" y1="{mid_y:.1f}" x2="{w}" y2="{mid_y:.1f}" '
        f'stroke="#d9d2c5" stroke-width="1" stroke-dasharray="2,2"/>'
        f'<polyline fill="none" stroke="{color}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round" points="{" ".join(pts)}"/>'
        f'<circle cx="{last_x}" cy="{last_y}" r="2.5" fill="{color}"/>'
        f"</svg>"
    )


def score_bar_color(score: int) -> str:
    if score >= 68:
        return "#1b6e3a"
    if score >= 56:
        return "#2e7d52"
    if score >= 45:
        return "#b07d18"
    return "#b42318"


def render_chip(ent: dict[str, Any], role_cls: str, tearsheet_map: dict[str, str], sector_name: str = "") -> str:
    """Render a Leader/Laggard/Shifting entity chip with direct tearsheet link if available."""
    ticker = ent.get("ticker")
    display = ent.get("display", "")
    is_nonsp = ent.get("non_sp500", False)
    note = ent.get("note", "")

    if is_nonsp:
        title_attr = html.escape(note or "Non-S&P 500 reference")
        return (
            f'<span class="ll-chip ll-{role_cls} ll-nonsp" title="{title_attr}" '
            f'data-role="{role_cls}" data-sector="{html.escape(sector_name)}">'
            f'<span class="ll-dot"></span>{html.escape(display)}'
            f'<span class="ll-meta">Non-S&amp;P</span></span>'
        )

    ts_file = tearsheet_map.get(ticker) if ticker else None
    tk_badge = f' <span class="ll-tk">{ticker}</span>' if (ticker and display.upper() != ticker) else ""
    sec_tag = f' <span class="ll-sec">{html.escape(sector_name)}</span>' if sector_name else ""
    title_text = f"{display} ({ticker})" if (ticker and display.upper() != ticker) else display
    if note:
        title_text += f" — {note}"
    if ts_file:
        title_text += " · Click to open SEC Earnings Tearsheet"
        href = f"../earnings-tearsheets/reports/{ts_file}"
        return (
            f'<a class="ll-chip ll-{role_cls} ll-linked" href="{href}" target="_blank" rel="noopener" '
            f'title="{html.escape(title_text)}" data-role="{role_cls}" data-sector="{html.escape(sector_name)}">'
            f'<span class="ll-dot"></span>{html.escape(display)}{tk_badge}{sec_tag}'
            f'<span class="ext-arrow" aria-hidden="true">↗</span></a>'
        )
    return (
        f'<span class="ll-chip ll-{role_cls}" title="{html.escape(title_text)}" '
        f'data-role="{role_cls}" data-sector="{html.escape(sector_name)}">'
        f'<span class="ll-dot"></span>{html.escape(display)}{tk_badge}{sec_tag}</span>'
    )


def render_html(
    parsed: dict[str, Any],
    tearsheet_map: dict[str, str],
    history: list[dict[str, Any]],
) -> str:
    entity_re, valid_tickers = build_entity_regex(tearsheet_map)

    # Enrich all 11 sectors
    enriched_sectors: list[dict[str, Any]] = []
    all_drivers: dict[str, str] = {}
    all_leaders_dir: list[dict[str, Any]] = []
    all_laggards_dir: list[dict[str, Any]] = []
    all_shifting_dir: list[dict[str, Any]] = []
    total_unique_tickers: set[str] = set()
    total_linked_tickers: set[str] = set()

    # Determine latest date string for history deduplication
    latest_date = parsed["generated_utc"][:10] if parsed["generated_utc"] else ""

    for sec in parsed["sectors"]:
        subs = sec["subsections"]
        full_text = " ".join(subs.values())
        cited = extract_entities_from_text(full_text, entity_re, valid_tickers)
        sp500_cited = [e for e in cited if not e.get("non_sp500")]
        nonsp_cited = [e for e in cited if e.get("non_sp500")]
        for e in sp500_cited:
            if e["ticker"]:
                total_unique_tickers.add(e["ticker"])
                if e["ticker"] in tearsheet_map:
                    total_linked_tickers.add(e["ticker"])

        leaders, laggards, shifting = extract_leaders_and_laggards(
            subs.get("leaders_laggards", ""), entity_re, valid_tickers
        )
        scores = score_sector(sec, parsed["exec"], len(leaders), len(laggards))
        drivers = detect_cost_drivers(full_text)
        for d in drivers:
            all_drivers[d["slug"]] = d["label"]

        # Historical series & 4-week delta for this sector
        hist_vals = [h["sectors"][sec["id"]] for h in history if sec["id"] in h["sectors"]]
        # If current report isn't already the final historical point, append it
        if not history or history[-1]["date"] != latest_date:
            hist_vals.append(scores["composite"])
        else:
            # Keep exact consistency with freshly computed latest score
            hist_vals[-1] = scores["composite"]

        delta_4w: int | None = None
        if len(hist_vals) >= 5:
            delta_4w = hist_vals[-1] - hist_vals[-5]
        elif len(hist_vals) >= 2:
            delta_4w = hist_vals[-1] - hist_vals[0]

        macro_info = SECTOR_MACRO_MAP.get(sec["id"], {
            "etf": "",
            "cpi_bucket": "Core CPI / PPI",
            "weight_note": "",
        })

        for ent in leaders:
            all_leaders_dir.append({"ent": ent, "sector": sec["name"], "sector_id": sec["id"]})
        for ent in laggards:
            all_laggards_dir.append({"ent": ent, "sector": sec["name"], "sector_id": sec["id"]})
        for ent in shifting:
            all_shifting_dir.append({"ent": ent, "sector": sec["name"], "sector_id": sec["id"]})

        enriched_sectors.append({
            "id": sec["id"],
            "name": sec["name"],
            "subsections": subs,
            "scores": scores,
            "cited": sp500_cited,
            "nonsp_cited": nonsp_cited,
            "cite_count": len(sp500_cited),
            "leaders": leaders,
            "laggards": laggards,
            "shifting": shifting,
            "drivers": drivers,
            "hist_vals": hist_vals,
            "delta_4w": delta_4w,
            "macro": macro_info,
        })

    # Rank sectors descending by composite score (tie-break: price_score, margin_score, name)
    ranked_sectors = sorted(
        enriched_sectors,
        key=lambda s: (-s["scores"]["composite"], -s["scores"]["price_score"], -s["scores"]["margin_score"], s["name"]),
    )
    for idx, sec in enumerate(ranked_sectors, start=1):
        sec["rank"] = idx

    # Aggregate KPIs
    n_sectors = max(len(ranked_sectors), 1)
    agg_index = round(sum(s["scores"]["composite"] for s in ranked_sectors) / n_sectors, 1)
    strong_firm_cnt = sum(1 for s in ranked_sectors if s["scores"]["composite"] >= 56)
    mixed_cnt = sum(1 for s in ranked_sectors if 45 <= s["scores"]["composite"] < 56)
    weak_cnt = sum(1 for s in ranked_sectors if s["scores"]["composite"] < 45)
    breadth_pct = round(100 * strong_firm_cnt / n_sectors)

    # Ensure history list reflects exact latest point
    chart_history = list(history)
    latest_entry = {
        "date": latest_date or "Latest",
        "label": (
            dt.date.fromisoformat(latest_date).strftime("%b %d")
            if re.match(r"^\d{4}-\d{2}-\d{2}$", latest_date)
            else "Latest"
        ),
        "avg": agg_index,
        "breadth": breadth_pct,
        "firm_cnt": strong_firm_cnt,
        "weak_cnt": weak_cnt,
        "top_sector": ranked_sectors[0]["name"] if ranked_sectors else "",
        "top_score": ranked_sectors[0]["scores"]["composite"] if ranked_sectors else 0,
        "bottom_sector": ranked_sectors[-1]["name"] if ranked_sectors else "",
        "bottom_score": ranked_sectors[-1]["scores"]["composite"] if ranked_sectors else 0,
    }
    if chart_history and chart_history[-1]["date"] == latest_date:
        chart_history[-1].update(latest_entry)
    elif latest_date:
        chart_history.append(latest_entry)

    agg_delta_4w: float | None = None
    if len(chart_history) >= 5:
        agg_delta_4w = round(chart_history[-1]["avg"] - chart_history[-5]["avg"], 1)
    elif len(chart_history) >= 2:
        agg_delta_4w = round(chart_history[-1]["avg"] - chart_history[0]["avg"], 1)

    agg_color = score_bar_color(int(round(agg_index)))
    if agg_delta_4w is None:
        agg_delta_html = '<span class="delta-flat">—</span>'
    elif agg_delta_4w > 0:
        agg_delta_html = f'<span class="delta-up">+{agg_delta_4w:.1f} ▲ 4W</span>'
    elif agg_delta_4w < 0:
        agg_delta_html = f'<span class="delta-down">{agg_delta_4w:.1f} ▼ 4W</span>'
    else:
        agg_delta_html = '<span class="delta-flat">0.0 — 4W</span>'

    # Build Sidebar & Mobile Nav links (ordered by Rank)
    sidebar_items: list[str] = [
        '<li><a href="#executive-summary" class="nav-special">Executive Summary</a></li>',
        '<li><a href="#sector-scoreboard" class="nav-special">11-Sector Scoreboard</a></li>',
        '<li><a href="#leaders-laggards-dir" class="nav-special">Leaders &amp; Laggards</a></li>',
        '<li class="sidebar-divider"></li>',
    ]
    mobile_pills: list[str] = [
        '<a href="#executive-summary" class="mob-pill mob-pill-accent">Summary</a>',
        '<a href="#sector-scoreboard" class="mob-pill mob-pill-accent">Scoreboard</a>',
    ]
    for sec in ranked_sectors:
        sc = sec["scores"]
        sidebar_items.append(
            f'<li><a href="#{sec["id"]}" class="sidebar-sec-link" data-sector-id="{sec["id"]}">'
            f'<span class="sb-rank">#{sec["rank"]}</span>'
            f'<span class="sb-name">{html.escape(sec["name"])}</span>'
            f'<span class="sb-score tier-dot-{sc["tier_cls"]}">{sc["composite"]}</span>'
            f"</a></li>"
        )
        short_name = (
            sec["name"]
            .replace("Consumer Discretionary", "Cons. Disc.")
            .replace("Consumer Staples", "Cons. Staples")
            .replace("Information Technology", "Info Tech")
            .replace("Communication Services", "Comm. Svcs")
        )
        mobile_pills.append(
            f'<a href="#{sec["id"]}" class="mob-pill">'
            f'<span class="mob-dot tier-bg-{sc["tier_cls"]}"></span>'
            f'{html.escape(short_name)} <strong>{sc["composite"]}</strong></a>'
        )

    # Scoreboard Rows
    scoreboard_rows: list[str] = []
    for sec in ranked_sectors:
        sc = sec["scores"]
        bar_c = score_bar_color(sc["composite"])
        d4 = sec["delta_4w"]
        if d4 is None:
            d4_html = '<span class="delta-flat">—</span>'
        elif d4 > 0:
            d4_html = f'<span class="delta-up">+{d4} ▲</span>'
        elif d4 < 0:
            d4_html = f'<span class="delta-down">{d4} ▼</span>'
        else:
            d4_html = '<span class="delta-flat">0</span>'

        spark_svg = build_sparkline_svg(sec["hist_vals"], bar_c)
        driver_slugs = " ".join(d["slug"] for d in sec["drivers"])
        low_n_flag = ' <span class="low-n" title="Small transcript sample (≤4 firms cited)">!</span>' if sec["cite_count"] <= 4 else ""

        scoreboard_rows.append(
            f'<tr class="sb-row" data-sector-id="{sec["id"]}" data-rank="{sec["rank"]}" '
            f'data-name="{html.escape(sec["name"].lower())}" data-drivers="{driver_slugs}" '
            f'onclick="location.hash=\'#{sec["id"]}\'">'
            f'<td class="col-rank"><span class="rank-badge tier-bg-{sc["tier_cls"]}">#{sec["rank"]}</span></td>'
            f'<td class="col-sector">'
            f'<a href="#{sec["id"]}" class="sb-sec-title">{html.escape(sec["name"])}</a>'
            f'<span class="sb-etf">{html.escape(sec["macro"]["etf"])}</span>'
            f'</td>'
            f'<td class="col-score">'
            f'<div class="score-bar-wrap">'
            f'<span class="score-num" style="color:{bar_c}">{sc["composite"]}</span>'
            f'<div class="score-track"><div class="score-fill" style="width:{sc["composite"]}%;background:{bar_c}"></div></div>'
            f'<span class="tier-pill tier-{sc["tier_cls"]}">{sc["tier"]}</span>'
            f"</div></td>"
            f'<td class="col-dim"><span class="dim-pill dim-{sc["price_cls"]}">{sc["price_label"]}</span></td>'
            f'<td class="col-dim"><span class="dim-pill dim-{sc["passthrough_cls"]}">{sc["passthrough_label"]}</span></td>'
            f'<td class="col-dim"><span class="dim-pill dim-{sc["margin_cls"]}">{sc["margin_label"]}</span></td>'
            f'<td class="col-n">{sec["cite_count"]}{low_n_flag}</td>'
            f'<td class="col-delta">{d4_html}</td>'
            f'<td class="col-spark">{spark_svg}</td>'
            f"</tr>"
        )

    # Filter Pills for Cost Drivers
    ordered_drivers = [
        (slug, label)
        for slug, label, _ in COST_DRIVER_RULES
        if slug in all_drivers
    ]
    driver_pills_html = ['<button class="filter-pill active" data-driver="all">All Drivers</button>']
    for slug, label in ordered_drivers:
        cnt = sum(1 for s in ranked_sectors if any(d["slug"] == slug for d in s["drivers"]))
        driver_pills_html.append(
            f'<button class="filter-pill" data-driver="{slug}">'
            f'{html.escape(label)} <span class="pill-cnt">{cnt}</span></button>'
        )

    # Leaders & Laggards Directory Chips
    dir_chips_html: list[str] = []
    for item in all_leaders_dir:
        dir_chips_html.append(render_chip(item["ent"], "leader", tearsheet_map, item["sector"]))
    for item in all_shifting_dir:
        dir_chips_html.append(render_chip(item["ent"], "shifting", tearsheet_map, item["sector"]))
    for item in all_laggards_dir:
        dir_chips_html.append(render_chip(item["ent"], "laggard", tearsheet_map, item["sector"]))

    # Sector Cards (2x2 Editorial Grid)
    sector_cards_html: list[str] = []
    for sec in ranked_sectors:
        sc = sec["scores"]
        subs = sec["subsections"]
        bar_c = score_bar_color(sc["composite"])
        driver_slugs = " ".join(d["slug"] for d in sec["drivers"])
        search_blob = (
            sec["name"]
            + " "
            + sec["macro"]["etf"]
            + " "
            + " ".join(subs.values())
            + " "
            + " ".join((e["ticker"] or "") + " " + e["display"] for e in sec["cited"])
        ).lower()

        driver_tags = "".join(
            f'<button class="sec-driver-tag" data-driver="{d["slug"]}" '
            f'title="Filter all sectors by {html.escape(d["label"])}">{html.escape(d["label"])}</button>'
            for d in sec["drivers"]
        )

        # Sector-level Leaders / Laggards chip ribbon
        ll_ribbon_parts: list[str] = []
        for ent in sec["leaders"]:
            ll_ribbon_parts.append(render_chip(ent, "leader", tearsheet_map))
        for ent in sec["shifting"]:
            ll_ribbon_parts.append(render_chip(ent, "shifting", tearsheet_map))
        for ent in sec["laggards"]:
            ll_ribbon_parts.append(render_chip(ent, "laggard", tearsheet_map))
        ll_ribbon = "".join(ll_ribbon_parts)

        sample_badge = (
            f'<span class="meta-badge meta-warn" title="Only {sec["cite_count"]} S&amp;P 500 firms cited in this week\'s transcript sample — interpret sector breadth cautiously">'
            f'⚠ Small sample (N={sec["cite_count"]})</span>'
            if sec["cite_count"] <= 4
            else f'<span class="meta-badge">{sec["cite_count"]} S&amp;P 500 firms cited</span>'
        )
        nonsp_badge = (
            f'<span class="meta-badge meta-info" title="Includes non-S&amp;P 500 peer context: '
            f'{html.escape(", ".join(e["display"] for e in sec["nonsp_cited"]))}">'
            f'+{len(sec["nonsp_cited"])} global peer</span>'
            if sec["nonsp_cited"]
            else ""
        )

        d4 = sec["delta_4w"]
        if d4 is None:
            d4_pill = ""
        elif d4 > 0:
            d4_pill = f'<span class="meta-badge delta-pill-up">+{d4} ▲ 4W</span>'
        elif d4 < 0:
            d4_pill = f'<span class="meta-badge delta-pill-down">{d4} ▼ 4W</span>'
        else:
            d4_pill = '<span class="meta-badge">0 — 4W</span>'

        # Linkify each of the 4 subsections
        pe_html = linkify_entities_html(subs.get("pricing_environment", ""), entity_re, valid_tickers, tearsheet_map)
        cp_html = linkify_entities_html(subs.get("cost_pass_through", ""), entity_re, valid_tickers, tearsheet_map)
        ll_html = linkify_entities_html(subs.get("leaders_laggards", ""), entity_re, valid_tickers, tearsheet_map)
        mo_html = linkify_entities_html(subs.get("margin_outlook", ""), entity_re, valid_tickers, tearsheet_map)

        sector_cards_html.append(f"""
      <section class="sector-card tier-border-{sc["tier_cls"]}" id="{sec["id"]}"
               data-rank="{sec["rank"]}"
               data-name="{html.escape(sec["name"].lower())}"
               data-drivers="{driver_slugs}"
               data-search="{html.escape(search_blob)}">
        <div class="sector-top">
          <div class="sector-title-group">
            <span class="rank-badge-lg tier-bg-{sc["tier_cls"]}">#{sec["rank"]}</span>
            <div>
              <div class="sector-name-row">
                <h2>{html.escape(sec["name"])}</h2>
                <span class="etf-tag">{html.escape(sec["macro"]["etf"])}</span>
                <span class="tier-pill tier-{sc["tier_cls"]}">{sc["tier"]}</span>
              </div>
              <div class="sector-meta-row">
                {sample_badge}
                {nonsp_badge}
                {d4_pill}
                <span class="macro-cue">CPI/PPI Link: {html.escape(sec["macro"]["cpi_bucket"])}</span>
              </div>
            </div>
          </div>
          <div class="sector-score-box">
            <div class="score-big" style="color:{bar_c}">{sc["composite"]}<span class="score-denom">/100</span></div>
            <div class="mini-dims">
              <span class="dim-pill dim-{sc["price_cls"]}" title="Price Realization: {sc["price_score"]}/100">Price: {sc["price_label"]}</span>
              <span class="dim-pill dim-{sc["passthrough_cls"]}" title="Cost Pass-Through: {sc["passthrough_score"]}/100">Pass-Thru: {sc["passthrough_label"]}</span>
              <span class="dim-pill dim-{sc["margin_cls"]}" title="Margin Outlook: {sc["margin_score"]}/100">Margins: {sc["margin_label"]}</span>
            </div>
          </div>
        </div>

        <div class="sector-ribbons">
          {f'<div class="ll-ribbon"><span class="ribbon-lbl">Named Movers:</span>{ll_ribbon}</div>' if ll_ribbon else ''}
          {f'<div class="driver-ribbon"><span class="ribbon-lbl">Cost Drivers:</span>{driver_tags}</div>' if driver_tags else ''}
        </div>

        <div class="sector-grid">
          <div class="sub-box">
            <h3>Pricing Environment <span class="sub-score dim-{sc["price_cls"]}">{sc["price_score"]}</span></h3>
            <p>{pe_html}</p>
          </div>
          <div class="sub-box">
            <h3>Cost Pass-Through <span class="sub-score dim-{sc["passthrough_cls"]}">{sc["passthrough_score"]}</span></h3>
            <p>{cp_html}</p>
          </div>
          <div class="sub-box">
            <h3>Leaders &amp; Laggards</h3>
            <p>{ll_html}</p>
          </div>
          <div class="sub-box">
            <h3>Margin Outlook <span class="sub-score dim-{sc["margin_cls"]}">{sc["margin_score"]}</span></h3>
            <p>{mo_html}</p>
          </div>
        </div>
      </section>""")

    # Executive Summary fields
    exec_data = parsed["exec"]
    quarter_display = parsed["quarter"] or "Quarterly Edition"
    gen_utc = parsed["generated_utc"] or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    model_display = parsed["model"] or "google/gemma-4-31B-it"

    # Embed raw parsed snapshot for idempotent re-runs and weekly chart JSON
    snapshot_json = json.dumps(parsed, ensure_ascii=False).replace("</", "<\\/")
    history_json = json.dumps(chart_history, ensure_ascii=False).replace("</", "<\\/")

    top3_names = ", ".join(s["name"] for s in ranked_sectors[:3])
    bot3_names = ", ".join(s["name"] for s in ranked_sectors[-3:])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>S&amp;P 500 Pricing Power Monitor — {html.escape(quarter_display)} | boquin.xyz</title>
<style>
  :root {{
    --bg: #f4f1eb;
    --paper: #fffdf8;
    --card: #ffffff;
    --navy: #1a1a2e;
    --navy-soft: #262642;
    --gold: #c9a24b;
    --gold-light: #e8c87a;
    --gold-bg: #fdf6e3;
    --ink: #262523;
    --muted: #66615a;
    --border: #e5dfd3;
    --green: #1b6e3a;
    --green-bg: #e7f5ec;
    --green-border: #b7dfc5;
    --firm: #2e7d52;
    --firm-bg: #edf7f1;
    --amber: #9a6700;
    --amber-bg: #fdf4dc;
    --amber-border: #ead39c;
    --red: #b42318;
    --red-bg: #fdecec;
    --red-border: #f3c2bf;
    --sans: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    --serif: Georgia, 'Times New Roman', serif;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    font-family: var(--serif);
    background: var(--bg);
    color: var(--ink);
    line-height: 1.65;
    -webkit-font-smoothing: antialiased;
  }}

  /* Top Global Site Bar */
  .topbar {{
    background: #121222;
    border-bottom: 1px solid rgba(232, 200, 122, 0.22);
    font-family: var(--sans);
    font-size: 0.8rem;
  }}
  .topbar-inner {{
    max-width: 1260px;
    margin: 0 auto;
    padding: 9px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
  }}
  .topbar-home {{
    color: #f0e6d3;
    text-decoration: none;
    font-weight: 600;
    letter-spacing: 0.02em;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }}
  .topbar-home:hover {{ color: var(--gold-light); }}
  .topbar-links {{
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }}
  .topbar-links a {{
    color: #b7afa1;
    text-decoration: none;
    padding: 4px 10px;
    border-radius: 999px;
    transition: background 0.15s, color 0.15s;
    white-space: nowrap;
  }}
  .topbar-links a:hover {{
    background: rgba(255,255,255,0.08);
    color: #fff;
  }}
  .topbar-links a.active {{
    background: rgba(232, 200, 122, 0.18);
    color: var(--gold-light);
    font-weight: 600;
    border: 1px solid rgba(232, 200, 122, 0.35);
  }}

  /* Masthead */
  .masthead {{
    background: linear-gradient(135deg, #1a1a2e 0%, #22233d 100%);
    color: #f0e6d3;
    border-bottom: 3px solid var(--gold);
  }}
  .masthead-inner {{
    max-width: 1260px;
    margin: 0 auto;
    padding: 30px 24px 26px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 24px;
    flex-wrap: wrap;
  }}
  .masthead-kicker {{
    font-family: var(--sans);
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--gold-light);
    margin-bottom: 6px;
    font-weight: 600;
  }}
  .masthead h1 {{
    font-size: clamp(1.65rem, 3vw, 2.25rem);
    letter-spacing: 0.01em;
    font-weight: 700;
    line-height: 1.18;
    margin-bottom: 8px;
  }}
  .masthead .sub {{
    font-family: var(--sans);
    color: #b5a996;
    font-size: 0.84rem;
  }}
  .kpi-strip {{
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    font-family: var(--sans);
  }}
  .kpi-box {{
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(232, 200, 122, 0.25);
    border-radius: 8px;
    padding: 10px 14px;
    min-width: 132px;
  }}
  .kpi-label {{
    font-size: 0.68rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #b5a996;
    margin-bottom: 3px;
  }}
  .kpi-val {{
    font-size: 1.3rem;
    font-weight: 700;
    color: #fffdf7;
    font-variant-numeric: tabular-nums;
    display: flex;
    align-items: baseline;
    gap: 6px;
  }}
  .kpi-sub {{
    font-size: 0.72rem;
    color: #c5baa8;
    margin-top: 2px;
  }}

  /* Sticky Mobile Sector Pill Bar */
  .mobile-nav {{
    display: none;
    position: sticky;
    top: 0;
    z-index: 40;
    background: rgba(244, 241, 235, 0.96);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--border);
    padding: 8px 14px;
    overflow-x: auto;
    white-space: nowrap;
    gap: 7px;
    font-family: var(--sans);
    -webkit-overflow-scrolling: touch;
  }}
  .mob-pill {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 10px;
    border-radius: 999px;
    background: #fff;
    border: 1px solid var(--border);
    color: var(--ink);
    text-decoration: none;
    font-size: 0.76rem;
    margin-right: 6px;
  }}
  .mob-pill-accent {{
    background: var(--navy);
    color: #f0e6d3;
    border-color: var(--navy);
    font-weight: 600;
  }}
  .mob-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
  }}

  /* Main Layout */
  .wrapper {{
    max-width: 1260px;
    margin: 0 auto;
    padding: 28px 24px 72px;
    display: grid;
    grid-template-columns: 235px minmax(0, 1fr);
    gap: 30px;
    align-items: start;
  }}

  /* Sidebar */
  .sidebar {{
    position: sticky;
    top: 18px;
    background: var(--paper);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 14px;
    font-family: var(--sans);
    box-shadow: 0 1px 4px rgba(0,0,0,0.04);
  }}
  .sidebar h3 {{
    font-size: 0.69rem;
    text-transform: uppercase;
    letter-spacing: 0.11em;
    color: var(--muted);
    margin-bottom: 10px;
    padding-left: 6px;
  }}
  .sidebar ul {{ list-style: none; }}
  .sidebar li {{ margin: 2px 0; }}
  .sidebar-divider {{
    height: 1px;
    background: var(--border);
    margin: 9px 4px !important;
  }}
  .sidebar a {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 7px;
    border-radius: 5px;
    color: #3b3936;
    text-decoration: none;
    font-size: 0.8rem;
    transition: background 0.12s;
  }}
  .sidebar a:hover {{
    background: #f0ebe0;
    color: var(--navy);
  }}
  .sidebar a.nav-special {{
    font-weight: 600;
    color: var(--navy);
  }}
  .sb-rank {{
    font-size: 0.7rem;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    width: 22px;
    flex-shrink: 0;
  }}
  .sb-name {{
    flex: 1;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .sb-score {{
    font-size: 0.72rem;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    font-variant-numeric: tabular-nums;
  }}

  /* Semantic Tiers (Green -> Gold -> Red) */
  .tier-strong, .tier-dot-strong {{ background: var(--green-bg); color: var(--green); border: 1px solid var(--green-border); }}
  .tier-firm, .tier-dot-firm {{ background: var(--firm-bg); color: var(--firm); border: 1px solid #c3e4d1; }}
  .tier-mixed, .tier-dot-mixed {{ background: var(--amber-bg); color: var(--amber); border: 1px solid var(--amber-border); }}
  .tier-weak, .tier-dot-weak {{ background: var(--red-bg); color: var(--red); border: 1px solid var(--red-border); }}

  .tier-bg-strong {{ background: var(--green); color: #fff; }}
  .tier-bg-firm {{ background: var(--firm); color: #fff; }}
  .tier-bg-mixed {{ background: #b07d18; color: #fff; }}
  .tier-bg-weak {{ background: var(--red); color: #fff; }}

  .tier-border-strong {{ border-left-color: var(--green) !important; }}
  .tier-border-firm {{ border-left-color: var(--firm) !important; }}
  .tier-border-mixed {{ border-left-color: #c9972c !important; }}
  .tier-border-weak {{ border-left-color: var(--red) !important; }}

  .dim-green {{ background: var(--green-bg); color: var(--green); }}
  .dim-gold {{ background: var(--amber-bg); color: var(--amber); }}
  .dim-red {{ background: var(--red-bg); color: var(--red); }}

  .delta-up {{ color: #22c55e; font-weight: 700; font-variant-numeric: tabular-nums; font-size: 0.78rem; }}
  .delta-down {{ color: #f87171; font-weight: 700; font-variant-numeric: tabular-nums; font-size: 0.78rem; }}
  .scoreboard .delta-up {{ color: var(--green); }}
  .scoreboard .delta-down {{ color: var(--red); }}
  .delta-flat {{ color: #8c857b; font-size: 0.78rem; }}
  .delta-pill-up {{ background: var(--green-bg) !important; color: var(--green) !important; border-color: var(--green-border) !important; }}
  .delta-pill-down {{ background: var(--red-bg) !important; color: var(--red) !important; border-color: var(--red-border) !important; }}

  /* Panels */
  .panel {{
    background: var(--paper);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 24px 28px;
    margin-bottom: 24px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
  }}
  .exec-panel {{
    border-color: var(--gold-light);
    background: #fffdf7;
  }}
  .panel-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
    border-bottom: 2px solid var(--gold-light);
    padding-bottom: 10px;
    margin-bottom: 18px;
  }}
  .panel-header h2 {{
    font-size: 1.24rem;
    color: var(--navy);
  }}
  .panel-sub {{
    font-family: var(--sans);
    font-size: 0.78rem;
    color: var(--muted);
  }}

  /* Executive Summary 2x2 Grid */
  .exec-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
    margin-bottom: 18px;
  }}
  .exec-card {{
    background: #fff;
    border: 1px solid #ece5d5;
    border-radius: 6px;
    padding: 15px 17px;
  }}
  .exec-card-strong {{ border-top: 3px solid var(--green); }}
  .exec-card-weak {{ border-top: 3px solid var(--red); }}
  .exec-card-trend {{ border-top: 3px solid var(--navy); }}
  .exec-card-infl {{ border-top: 3px solid var(--gold); }}
  .exec-card h3 {{
    font-family: var(--sans);
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    margin-bottom: 7px;
  }}
  .exec-card p {{
    font-size: 0.92rem;
    line-height: 1.6;
  }}

  /* Macro CPI/PPI Bridge Strip */
  .macro-bridge {{
    background: #f7f3ea;
    border: 1px solid #e4dbc8;
    border-radius: 6px;
    padding: 13px 16px;
    font-family: var(--sans);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
  }}
  .macro-bridge-text {{
    font-size: 0.81rem;
    color: #3d3a35;
    max-width: 650px;
  }}
  .macro-bridge-text strong {{ color: var(--navy); }}
  .macro-bridge-links {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .bridge-btn {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 6px 11px;
    border-radius: 6px;
    background: #fff;
    border: 1px solid #d9cfbc;
    color: var(--navy);
    text-decoration: none;
    font-size: 0.76rem;
    font-weight: 600;
    transition: border-color 0.15s, background 0.15s;
  }}
  .bridge-btn:hover {{
    border-color: var(--navy);
    background: #fdfbf6;
  }}

  /* Weekly History Chart */
  .history-box {{
    background: #fff;
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 14px 16px;
    margin-bottom: 18px;
    font-family: var(--sans);
  }}
  .history-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 8px;
  }}
  .history-title {{
    font-size: 0.82rem;
    font-weight: 700;
    color: var(--navy);
  }}
  .history-readout {{
    font-size: 0.76rem;
    color: var(--muted);
    background: #f7f4ec;
    padding: 4px 10px;
    border-radius: 5px;
    border: 1px solid var(--border);
  }}
  .history-svg-wrap {{
    width: 100%;
    overflow-x: auto;
  }}

  /* Scoreboard Table */
  main {{ min-width: 0; }}
  .table-wrap {{
    overflow-x: auto;
    max-width: 100%;
    -webkit-overflow-scrolling: touch;
    font-family: var(--sans);
  }}
  table.scoreboard {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.79rem;
  }}
  table.scoreboard th {{
    text-align: left;
    font-size: 0.66rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    padding: 7px 6px;
    border-bottom: 2px solid var(--border);
    white-space: nowrap;
  }}
  table.scoreboard td {{
    padding: 8px 6px;
    border-bottom: 1px solid #eee9df;
    vertical-align: middle;
  }}
  table.scoreboard td.col-delta {{
    white-space: nowrap;
  }}
  table.scoreboard tr.sb-row {{
    cursor: pointer;
    transition: background 0.12s;
  }}
  table.scoreboard tr.sb-row:hover {{
    background: #faf6ed;
  }}
  table.scoreboard tr.is-hidden {{ display: none; }}
  .rank-badge {{
    display: inline-block;
    font-size: 0.71rem;
    font-weight: 700;
    padding: 2px 6px;
    border-radius: 999px;
    font-variant-numeric: tabular-nums;
  }}
  .sb-sec-title {{
    font-weight: 600;
    color: var(--navy);
    text-decoration: none;
  }}
  .sb-sec-title:hover {{ text-decoration: underline; }}
  .sb-etf {{
    font-family: var(--mono);
    font-size: 0.67rem;
    color: var(--muted);
    background: #f2ede3;
    padding: 1px 4px;
    border-radius: 4px;
    margin-left: 5px;
  }}
  .score-bar-wrap {{
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 155px;
  }}
  .score-num {{
    font-weight: 800;
    font-size: 0.85rem;
    width: 22px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  .score-track {{
    flex: 1;
    height: 7px;
    background: #ece7dc;
    border-radius: 999px;
    overflow: hidden;
    min-width: 44px;
  }}
  .score-fill {{
    height: 100%;
    border-radius: 999px;
  }}
  .tier-pill {{
    font-family: var(--sans);
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    padding: 2px 7px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .dim-pill {{
    font-family: var(--sans);
    font-size: 0.71rem;
    font-weight: 600;
    padding: 2px 7px;
    border-radius: 5px;
    white-space: nowrap;
    display: inline-block;
  }}
  .col-n {{
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    color: #444;
    white-space: nowrap;
  }}
  .low-n {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: var(--amber-bg);
    color: var(--amber);
    border: 1px solid var(--amber-border);
    font-size: 0.66rem;
    font-weight: 800;
    margin-left: 3px;
    cursor: help;
  }}
  .sparkline {{ display: block; }}
  .spark-na {{ color: #aaa; }}

  /* Methodology Disclosure */
  details.methodology {{
    margin-top: 14px;
    font-family: var(--sans);
    font-size: 0.78rem;
    color: var(--muted);
    background: #f9f6ee;
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 9px 13px;
  }}
  details.methodology summary {{
    cursor: pointer;
    font-weight: 600;
    color: var(--navy);
  }}
  details.methodology p {{
    margin-top: 8px;
    line-height: 1.55;
  }}

  /* Leaders & Laggards Directory */
  .dir-controls {{
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
    font-family: var(--sans);
  }}
  .dir-tab {{
    border: 1px solid var(--border);
    background: #fff;
    color: var(--ink);
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    cursor: pointer;
  }}
  .dir-tab.active {{
    background: var(--navy);
    color: #fff;
    border-color: var(--navy);
  }}
  .dir-cloud {{
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    font-family: var(--sans);
  }}
  .ll-chip {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    text-decoration: none;
    border: 1px solid transparent;
    transition: transform 0.1s, box-shadow 0.12s;
  }}
  .ll-chip.ll-linked:hover {{
    transform: translateY(-1px);
    box-shadow: 0 2px 6px rgba(0,0,0,0.09);
  }}
  .ll-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    flex-shrink: 0;
  }}
  .ll-leader {{ background: var(--green-bg); color: var(--green); border-color: var(--green-border); }}
  .ll-leader .ll-dot {{ background: var(--green); }}
  .ll-laggard {{ background: var(--red-bg); color: var(--red); border-color: var(--red-border); }}
  .ll-laggard .ll-dot {{ background: var(--red); }}
  .ll-shifting {{ background: var(--amber-bg); color: var(--amber); border-color: var(--amber-border); }}
  .ll-shifting .ll-dot {{ background: #c9972c; }}
  .ll-nonsp {{ border-style: dashed; opacity: 0.86; }}
  .ll-tk {{
    font-family: var(--mono);
    font-size: 0.68rem;
    opacity: 0.78;
  }}
  .ll-sec {{
    font-size: 0.66rem;
    font-weight: 500;
    opacity: 0.72;
    padding-left: 4px;
    border-left: 1px solid currentColor;
  }}
  .ll-meta {{
    font-size: 0.64rem;
    text-transform: uppercase;
    opacity: 0.75;
  }}
  .ll-chip.is-hidden {{ display: none; }}

  /* Filter & Search Control Bar */
  .controls-bar {{
    background: var(--paper);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px 16px;
    margin-bottom: 22px;
    font-family: var(--sans);
    display: flex;
    flex-direction: column;
    gap: 11px;
  }}
  .controls-top {{
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    justify-content: space-between;
  }}
  .search-wrap {{
    flex: 1;
    min-width: 230px;
    position: relative;
  }}
  .search-input {{
    width: 100%;
    padding: 8px 34px 8px 12px;
    border: 1px solid #d5ccb9;
    border-radius: 6px;
    font-size: 0.84rem;
    background: #fff;
    color: var(--ink);
    font-family: var(--sans);
  }}
  .search-input:focus {{
    outline: none;
    border-color: var(--navy);
    box-shadow: 0 0 0 2px rgba(26,26,46,0.1);
  }}
  .search-clear {{
    position: absolute;
    right: 8px;
    top: 50%;
    transform: translateY(-50%);
    border: none;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    font-size: 1rem;
    display: none;
  }}
  .sort-group {{
    display: flex;
    align-items: center;
    gap: 6px;
  }}
  .sort-btn {{
    padding: 7px 11px;
    border-radius: 6px;
    border: 1px solid #d5ccb9;
    background: #fff;
    color: var(--ink);
    font-size: 0.78rem;
    font-weight: 600;
    cursor: pointer;
  }}
  .sort-btn.active {{
    background: var(--navy);
    color: #f0e6d3;
    border-color: var(--navy);
  }}
  .driver-pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .filter-pill {{
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid #dcd3c2;
    background: #fff;
    color: #46423d;
    font-size: 0.75rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.12s;
  }}
  .filter-pill:hover {{ border-color: var(--navy); }}
  .filter-pill.active {{
    background: var(--navy);
    color: var(--gold-light);
    border-color: var(--navy);
  }}
  .pill-cnt {{
    opacity: 0.72;
    font-size: 0.69rem;
    margin-left: 2px;
  }}
  .filter-status {{
    font-size: 0.76rem;
    color: var(--muted);
  }}

  /* Upgraded 2x2 Sector Cards */
  .sector-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-left: 5px solid var(--gold-light);
    border-radius: 8px;
    padding: 22px 24px;
    margin-bottom: 22px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    scroll-margin-top: 56px;
  }}
  .sector-card.is-hidden {{ display: none; }}
  .sector-top {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    flex-wrap: wrap;
    padding-bottom: 14px;
    border-bottom: 1px solid #eee8dc;
    margin-bottom: 14px;
  }}
  .sector-title-group {{
    display: flex;
    align-items: flex-start;
    gap: 12px;
  }}
  .rank-badge-lg {{
    font-family: var(--sans);
    font-size: 0.88rem;
    font-weight: 800;
    padding: 5px 10px;
    border-radius: 7px;
    font-variant-numeric: tabular-nums;
    margin-top: 2px;
  }}
  .sector-name-row {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .sector-name-row h2 {{
    font-size: 1.28rem;
    color: var(--navy);
    line-height: 1.2;
  }}
  .etf-tag {{
    font-family: var(--mono);
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--navy);
    background: #f0ebe0;
    padding: 2px 6px;
    border-radius: 4px;
  }}
  .sector-meta-row {{
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
    margin-top: 6px;
    font-family: var(--sans);
  }}
  .meta-badge {{
    font-size: 0.71rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    background: #f5f1e8;
    color: #524d46;
    border: 1px solid #e4dccd;
  }}
  .meta-warn {{
    background: var(--amber-bg);
    color: var(--amber);
    border-color: var(--amber-border);
  }}
  .meta-info {{
    background: #eef3f9;
    color: #2b547e;
    border-color: #c9d9ec;
  }}
  .macro-cue {{
    font-size: 0.72rem;
    color: var(--muted);
  }}
  .sector-score-box {{
    text-align: right;
    font-family: var(--sans);
  }}
  .score-big {{
    font-size: 1.55rem;
    font-weight: 800;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    margin-bottom: 6px;
  }}
  .score-denom {{
    font-size: 0.75rem;
    color: var(--muted);
    font-weight: 600;
    margin-left: 2px;
  }}
  .mini-dims {{
    display: flex;
    gap: 5px;
    flex-wrap: wrap;
    justify-content: flex-end;
  }}

  .sector-ribbons {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 16px;
    font-family: var(--sans);
  }}
  .ll-ribbon, .driver-ribbon {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .ribbon-lbl {{
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--muted);
    font-weight: 700;
    margin-right: 2px;
  }}
  .sec-driver-tag {{
    font-family: var(--sans);
    font-size: 0.71rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 4px;
    border: 1px solid #dfd7c7;
    background: #faf7f0;
    color: #4f4a42;
    cursor: pointer;
  }}
  .sec-driver-tag:hover {{
    background: var(--navy);
    color: var(--gold-light);
    border-color: var(--navy);
  }}

  .sector-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
  }}
  .sub-box {{
    background: #fcfaf5;
    border: 1px solid #eee7d9;
    border-radius: 6px;
    padding: 14px 16px;
  }}
  .sub-box h3 {{
    font-family: var(--sans);
    font-size: 0.76rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--navy);
    margin-bottom: 8px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid #ebe3d3;
    padding-bottom: 5px;
  }}
  .sub-score {{
    font-size: 0.7rem;
    padding: 1px 6px;
    border-radius: 4px;
    font-variant-numeric: tabular-nums;
  }}
  .sub-box p {{
    font-size: 0.91rem;
    line-height: 1.62;
    color: #2f2e2b;
  }}

  /* Inline Linked S&P 500 Entities */
  a.entity-link {{
    font-family: var(--sans);
    font-size: 0.85em;
    font-weight: 600;
    color: var(--navy);
    background: #f0ebe0;
    border-bottom: 1.5px solid var(--gold);
    padding: 0 5px;
    border-radius: 4px;
    text-decoration: none;
    white-space: nowrap;
    transition: background 0.12s, color 0.12s;
  }}
  a.entity-link:hover {{
    background: var(--navy);
    color: #fffdf7;
  }}
  a.entity-link:hover .tk-sub {{ color: var(--gold-light); }}
  span.entity-pill {{
    font-family: var(--sans);
    font-size: 0.85em;
    font-weight: 600;
    color: #363430;
    background: #f3efe6;
    padding: 0 5px;
    border-radius: 4px;
    white-space: nowrap;
  }}
  span.entity-nonsp {{
    font-family: var(--sans);
    font-size: 0.85em;
    font-weight: 600;
    color: #5c5346;
    background: #f1ede5;
    border: 1px dashed #bfb6a6;
    padding: 0 5px;
    border-radius: 4px;
    white-space: nowrap;
  }}
  .nonsp-tag {{
    font-size: 0.65em;
    color: #7c6f5e;
    margin-left: 2px;
    font-weight: 700;
  }}
  .tk-sub {{
    font-family: var(--mono);
    font-size: 0.78em;
    color: #6b655c;
    font-weight: 600;
  }}
  .ext-arrow {{
    font-size: 0.75em;
    margin-left: 2px;
    opacity: 0.72;
  }}

  .empty-state {{
    display: none;
    text-align: center;
    padding: 36px 20px;
    background: var(--paper);
    border: 1px dashed var(--border);
    border-radius: 8px;
    font-family: var(--sans);
    color: var(--muted);
  }}
  .footer {{
    text-align: center;
    color: #8b847a;
    font-family: var(--sans);
    font-size: 0.78rem;
    padding: 24px 12px 6px;
    border-top: 1px solid var(--border);
    margin-top: 28px;
  }}
  .footer a {{ color: var(--navy); text-decoration: none; font-weight: 600; }}
  .footer a:hover {{ text-decoration: underline; }}

  @media (max-width: 960px) {{
    .wrapper {{
      grid-template-columns: minmax(0, 1fr);
      padding: 20px 14px 60px;
    }}
    .sidebar {{ display: none; }}
    .mobile-nav {{ display: flex; max-width: 100%; }}
    .exec-grid, .sector-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .sector-score-box {{ text-align: left; }}
    .mini-dims {{ justify-content: flex-start; }}
  }}
  @media (max-width: 600px) {{
    .panel {{ padding: 18px 14px; }}
    .sector-card {{ padding: 16px 14px; }}
    .kpi-box {{ flex: 1 1 45%; min-width: 0; }}
  }}
</style>
</head>
<body>

<nav class="topbar" aria-label="Site navigation">
  <div class="topbar-inner">
    <a class="topbar-home" href="../../index.html">← boquin.xyz</a>
    <div class="topbar-links">
      <a href="../beige-book/index.html">📋 S&amp;P 500 Beige Book</a>
      <a href="./index.html" class="active">💰 Pricing Power</a>
      <a href="../macro-equity-themes/index.html">🗺️ Macro Themes Atlas</a>
      <a href="../../cpi_diffusion.html">📊 CPI Diffusion</a>
      <a href="../inflation-pressures/index.html">🌡️ Inflation Heat Map</a>
      <a href="../earnings-tearsheets/index.html">📑 Tearsheets</a>
    </div>
  </div>
</nav>

<header class="masthead">
  <div class="masthead-inner">
    <div>
      <div class="masthead-kicker">S&amp;P 500 Earnings Intelligence · Weekly Macro Pricing Monitor</div>
      <h1>💰 S&amp;P 500 Pricing Power Monitor — {html.escape(quarter_display)}</h1>
      <div class="sub">11 GICS Sectors · {len(total_unique_tickers)} Named Firms ({len(total_linked_tickers)} Linked to SEC Tearsheets) · Updated {html.escape(gen_utc)} · {html.escape(model_display)}</div>
    </div>
    <div class="kpi-strip">
      <div class="kpi-box">
        <div class="kpi-label">Pricing Power Index</div>
        <div class="kpi-val"><span style="color:{'#4ade80' if agg_index >= 56 else ('#facc15' if agg_index >= 45 else '#f87171')}">{agg_index:.1f}</span> <span style="font-size:0.74rem;color:#9e9688">/100</span></div>
        <div class="kpi-sub">{agg_delta_html}</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-label">Sector Breadth</div>
        <div class="kpi-val">{breadth_pct}% <span style="font-size:0.74rem;color:#9e9688">Firm/Strong</span></div>
        <div class="kpi-sub">{strong_firm_cnt} Firm+ · {mixed_cnt} Mixed · {weak_cnt} Weak</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-label">Strongest / Weakest</div>
        <div class="kpi-val" style="font-size:0.95rem;">{html.escape(ranked_sectors[0]['macro']['etf'] if ranked_sectors else '')} {ranked_sectors[0]['scores']['composite'] if ranked_sectors else ''} / {html.escape(ranked_sectors[-1]['macro']['etf'] if ranked_sectors else '')} {ranked_sectors[-1]['scores']['composite'] if ranked_sectors else ''}</div>
        <div class="kpi-sub">Spread: {(ranked_sectors[0]['scores']['composite'] - ranked_sectors[-1]['scores']['composite']) if ranked_sectors else 0} pts</div>
      </div>
    </div>
  </div>
</header>

<div class="mobile-nav" aria-label="Quick sector jump">
  {"".join(mobile_pills)}
</div>

<div class="wrapper">

  <aside class="sidebar" aria-label="Ranked sectors">
    <h3>Ranked Sectors</h3>
    <ul>
      {"".join(sidebar_items)}
    </ul>
  </aside>

  <main>

    <!-- Executive Summary -->
    <section class="panel exec-panel" id="executive-summary">
      <div class="panel-header">
        <h2>Executive Summary — Aggregate Pricing Environment</h2>
        <span class="panel-sub">{html.escape(quarter_display)} · {html.escape(gen_utc)}</span>
      </div>

      <div class="exec-grid">
        <div class="exec-card exec-card-trend">
          <h3>Aggregate Pricing Trend</h3>
          <p>{html.escape(exec_data.get("aggregate_trend", ""))}</p>
        </div>
        <div class="exec-card exec-card-infl">
          <h3>Inflation Signal (CPI / PPI Read-Through)</h3>
          <p>{html.escape(exec_data.get("inflation_signal", ""))}</p>
        </div>
        <div class="exec-card exec-card-strong">
          <h3>Strongest Pricing Power · Top 3: {html.escape(top3_names)}</h3>
          <p>{html.escape(exec_data.get("strongest_sectors", ""))}</p>
        </div>
        <div class="exec-card exec-card-weak">
          <h3>Most Constrained · Bottom 3: {html.escape(bot3_names)}</h3>
          <p>{html.escape(exec_data.get("weakest_sectors", ""))}</p>
        </div>
      </div>

      <div class="macro-bridge">
        <div class="macro-bridge-text">
          <strong>Macro Inflation Bridge:</strong> Cross-check corporate earnings pass-through against live BLS CPI/PPI breadth, underlying inflation pressure maps, and the qualitative S&amp;P 500 Beige Book.
        </div>
        <div class="macro-bridge-links">
          <a class="bridge-btn" href="../../cpi_diffusion.html">📊 CPI Diffusion ↗</a>
          <a class="bridge-btn" href="../inflation-pressures/index.html">🌡️ Inflation Heat Map ↗</a>
          <a class="bridge-btn" href="../us-inflation-monitor/index.html">📈 US Inflation Monitor ↗</a>
          <a class="bridge-btn" href="../beige-book/index.html">📋 S&amp;P 500 Beige Book ↗</a>
        </div>
      </div>
    </section>

    <!-- 11-Sector Ranked Scoreboard + Weekly History Chart -->
    <section class="panel" id="sector-scoreboard">
      <div class="panel-header">
        <h2>11-Sector Pricing Power Scoreboard</h2>
        <span class="panel-sub">Green (Strong/Firm) → Gold (Mixed) → Red (Constrained) · Click any row to jump</span>
      </div>

      <div class="history-box" id="historyBox" style="display:none;">
        <div class="history-head">
          <span class="history-title">Weekly S&amp;P 500 Pricing Power Trajectory &amp; Breadth</span>
          <span class="history-readout" id="historyReadout">Hover a weekly point to inspect</span>
        </div>
        <div class="history-svg-wrap" id="historyChartMount"></div>
      </div>

      <div class="table-wrap">
        <table class="scoreboard" id="scoreboardTable">
          <thead>
            <tr>
              <th>Rank</th>
              <th>GICS Sector</th>
              <th>Composite Score (0–100)</th>
              <th>Price Realization</th>
              <th>Cost Pass-Thru</th>
              <th>Margin Outlook</th>
              <th title="Unique S&amp;P 500 firms cited in this sector">N</th>
              <th title="4-week score change">4W Δ</th>
              <th>Trend</th>
            </tr>
          </thead>
          <tbody id="scoreboardBody">
            {"".join(scoreboard_rows)}
          </tbody>
        </table>
      </div>

      <details class="methodology">
        <summary>How the Pricing Power Score (0–100) is calculated</summary>
        <p>
          Each sector is scored deterministically from the weekly Gemma 4 transcript synthesis across three weighted dimensions:
          <strong>Price Realization (38%)</strong>, <strong>Cost Pass-Through (30%)</strong>, and <strong>Margin Outlook (32%)</strong>,
          calibrated by whether the Executive Summary flags the sector among the strongest (+8) or weakest (−9) pricing cohorts and by
          its Leader-vs-Laggard ratio (±4.5). Scores ≥68 are classified <strong>STRONG</strong>, 56–67 <strong>FIRM</strong>,
          45–55 <strong>MIXED</strong>, and &lt;45 <strong>CONSTRAINED</strong>. Identical scoring rules are applied to historical
          weekly snapshots from <code>earnings-recaps</code> to produce the 4-week delta and trajectory sparklines.
        </p>
      </details>
    </section>

    <!-- Leaders & Laggards Directory -->
    <section class="panel" id="leaders-laggards-dir">
      <div class="panel-header">
        <h2>Named Pricing Power Leaders &amp; Laggards</h2>
        <div class="dir-controls" id="dirControls">
          <button class="dir-tab active" data-role="all">All ({len(all_leaders_dir) + len(all_laggards_dir) + len(all_shifting_dir)})</button>
          <button class="dir-tab" data-role="leader">Leaders ({len(all_leaders_dir)})</button>
          <button class="dir-tab" data-role="laggard">Laggards ({len(all_laggards_dir)})</button>
          {f'<button class="dir-tab" data-role="shifting">Shifting / Mixed ({len(all_shifting_dir)})</button>' if all_shifting_dir else ''}
        </div>
      </div>
      <div class="dir-cloud" id="dirCloud">
        {"".join(dir_chips_html)}
      </div>
    </section>

    <!-- Search, Sort & Cost-Driver Filter Bar -->
    <div class="controls-bar" id="controlsBar">
      <div class="controls-top">
        <div class="search-wrap">
          <input type="search" id="searchInput" class="search-input"
                 placeholder="Search company, ticker, or theme (e.g. tariff, memory, UPS, Hershey, IRA)..."
                 aria-label="Search pricing power report">
          <button class="search-clear" id="searchClear" aria-label="Clear search">×</button>
        </div>
        <div class="sort-group" role="group" aria-label="Sort sectors">
          <button class="sort-btn active" id="sortRankBtn" data-sort="rank">Sort: Ranked</button>
          <button class="sort-btn" id="sortAlphaBtn" data-sort="alpha">Sort: A–Z</button>
        </div>
      </div>
      <div class="driver-pills" id="driverPills">
        {"".join(driver_pills_html)}
      </div>
      <div class="filter-status" id="filterStatus">Showing all {len(ranked_sectors)} GICS sectors · Ranked strongest to weakest</div>
    </div>

    <!-- 11 Sector Editorial Cards -->
    <div id="sectorsContainer">
      {"".join(sector_cards_html)}
    </div>

    <div class="empty-state" id="emptyState">
      No sectors match the current search and cost-driver filters.
      <button class="sort-btn" id="resetFiltersBtn" style="margin-left:10px;">Reset filters</button>
    </div>

    <footer class="footer">
      S&amp;P 500 Pricing Power Monitor · {html.escape(quarter_display)} · Extracted from S&amp;P 500 earnings transcripts via SEC EDGAR ·
      AI synthesis by {html.escape(model_display)} · {html.escape(gen_utc)} ·
      <a href="../../index.html">boquin.xyz</a> · <a href="../beige-book/index.html">S&amp;P 500 Beige Book</a>
    </footer>

  </main>
</div>

<script id="pp-source-snapshot" type="application/json">{snapshot_json}</script>
<script id="pp-history-data" type="application/json">{history_json}</script>
<script>
(function() {{
  const searchInput = document.getElementById('searchInput');
  const searchClear = document.getElementById('searchClear');
  const driverPills = document.getElementById('driverPills');
  const sortRankBtn = document.getElementById('sortRankBtn');
  const sortAlphaBtn = document.getElementById('sortAlphaBtn');
  const filterStatus = document.getElementById('filterStatus');
  const sectorsContainer = document.getElementById('sectorsContainer');
  const scoreboardBody = document.getElementById('scoreboardBody');
  const emptyState = document.getElementById('emptyState');
  const resetFiltersBtn = document.getElementById('resetFiltersBtn');

  let activeDriver = 'all';
  let activeSort = 'rank';
  let query = '';

  function applyFiltersAndSort() {{
    const cards = Array.from(sectorsContainer.querySelectorAll('.sector-card'));
    const rows = Array.from(scoreboardBody.querySelectorAll('.sb-row'));
    const q = query.trim().toLowerCase();

    const cmp = (a, b) => {{
      if (activeSort === 'alpha') {{
        return a.dataset.name.localeCompare(b.dataset.name);
      }}
      return Number(a.dataset.rank) - Number(b.dataset.rank);
    }};

    cards.sort(cmp).forEach(el => sectorsContainer.appendChild(el));
    rows.sort(cmp).forEach(el => scoreboardBody.appendChild(el));

    let visibleCount = 0;
    const visibleIds = new Set();

    cards.forEach(card => {{
      const drivers = (card.dataset.drivers || '').split(' ').filter(Boolean);
      const driverOk = activeDriver === 'all' || drivers.includes(activeDriver);
      const searchOk = !q || (card.dataset.search || '').includes(q);
      const show = driverOk && searchOk;
      card.classList.toggle('is-hidden', !show);
      if (show) {{
        visibleCount++;
        visibleIds.add(card.id);
      }}
    }});

    rows.forEach(row => {{
      row.classList.toggle('is-hidden', !visibleIds.has(row.dataset.sectorId));
    }});

    emptyState.style.display = visibleCount === 0 ? 'block' : 'none';
    searchClear.style.display = q ? 'block' : 'none';

    const sortText = activeSort === 'rank' ? 'Ranked strongest to weakest' : 'Alphabetical A–Z';
    const driverBtn = driverPills.querySelector('.filter-pill.active');
    const driverText = activeDriver === 'all' ? '' : ' · Driver: ' + driverBtn.textContent.replace(/\\d+$/, '').trim();
    const qText = q ? ' · Search: "' + query.trim() + '"' : '';
    filterStatus.textContent = 'Showing ' + visibleCount + ' of ' + cards.length + ' GICS sectors · ' + sortText + driverText + qText;
  }}

  searchInput.addEventListener('input', e => {{
    query = e.target.value;
    applyFiltersAndSort();
  }});

  searchClear.addEventListener('click', () => {{
    query = '';
    searchInput.value = '';
    applyFiltersAndSort();
    searchInput.focus();
  }});

  function setDriver(slug) {{
    activeDriver = slug;
    driverPills.querySelectorAll('.filter-pill').forEach(btn => {{
      btn.classList.toggle('active', btn.dataset.driver === slug);
    }});
    applyFiltersAndSort();
  }}

  driverPills.addEventListener('click', e => {{
    const btn = e.target.closest('.filter-pill');
    if (!btn) return;
    setDriver(btn.dataset.driver);
  }});

  sectorsContainer.addEventListener('click', e => {{
    const tag = e.target.closest('.sec-driver-tag');
    if (!tag) return;
    const slug = tag.dataset.driver;
    setDriver(activeDriver === slug ? 'all' : slug);
    document.getElementById('controlsBar').scrollIntoView({{ behavior: 'smooth', block: 'nearest' }});
  }});

  [sortRankBtn, sortAlphaBtn].forEach(btn => {{
    btn.addEventListener('click', () => {{
      activeSort = btn.dataset.sort;
      sortRankBtn.classList.toggle('active', activeSort === 'rank');
      sortAlphaBtn.classList.toggle('active', activeSort === 'alpha');
      applyFiltersAndSort();
    }});
  }});

  if (resetFiltersBtn) {{
    resetFiltersBtn.addEventListener('click', () => {{
      query = '';
      searchInput.value = '';
      setDriver('all');
    }});
  }}

  // Leaders & Laggards Directory Tabs
  const dirControls = document.getElementById('dirControls');
  const dirCloud = document.getElementById('dirCloud');
  if (dirControls && dirCloud) {{
    dirControls.addEventListener('click', e => {{
      const tab = e.target.closest('.dir-tab');
      if (!tab) return;
      const role = tab.dataset.role;
      dirControls.querySelectorAll('.dir-tab').forEach(t => t.classList.toggle('active', t === tab));
      dirCloud.querySelectorAll('.ll-chip').forEach(chip => {{
        chip.classList.toggle('is-hidden', role !== 'all' && chip.dataset.role !== role);
      }});
    }});
  }}

  // Weekly History Interactive SVG Chart
  try {{
    const hist = JSON.parse(document.getElementById('pp-history-data').textContent || '[]');
    if (hist.length >= 2) {{
      const box = document.getElementById('historyBox');
      const mount = document.getElementById('historyChartMount');
      const readout = document.getElementById('historyReadout');
      box.style.display = 'block';

      const W = 760, H = 132;
      const padL = 36, padR = 24, padT = 18, padB = 28;
      const vals = hist.map(d => d.avg);
      const yMin = Math.max(20, Math.floor((Math.min(...vals) - 6) / 5) * 5);
      const yMax = Math.min(90, Math.ceil((Math.max(...vals) + 6) / 5) * 5);
      const spanY = Math.max(yMax - yMin, 10);

      const xPos = i => padL + (i / Math.max(hist.length - 1, 1)) * (W - padL - padR);
      const yPos = v => H - padB - ((v - yMin) / spanY) * (H - padT - padB);

      const pts = hist.map((d, i) => xPos(i).toFixed(1) + ',' + yPos(d.avg).toFixed(1)).join(' ');
      const areaPts = xPos(0).toFixed(1) + ',' + (H - padB) + ' ' + pts + ' ' + xPos(hist.length - 1).toFixed(1) + ',' + (H - padB);

      let gridLines = '';
      for (let g = yMin; g <= yMax; g += Math.max(5, Math.round(spanY / 3 / 5) * 5)) {{
        const gy = yPos(g).toFixed(1);
        gridLines += `<line x1="${{padL}}" y1="${{gy}}" x2="${{W - padR}}" y2="${{gy}}" stroke="#ece6da" stroke-width="1"/>`
          + `<text x="${{padL - 6}}" y="${{Number(gy) + 3}}" text-anchor="end" font-size="10" fill="#888">${{g}}</text>`;
      }}

      const fiftyY = (50 >= yMin && 50 <= yMax)
        ? `<line x1="${{padL}}" y1="${{yPos(50).toFixed(1)}}" x2="${{W - padR}}" y2="${{yPos(50).toFixed(1)}}" stroke="#c9a24b" stroke-width="1" stroke-dasharray="4,3"/>`
        : '';

      let dots = '';
      hist.forEach((d, i) => {{
        const cx = xPos(i).toFixed(1);
        const cy = yPos(d.avg).toFixed(1);
        const dotColor = d.avg >= 56 ? '#1b6e3a' : (d.avg >= 45 ? '#b07d18' : '#b42318');
        dots += `<g class="hist-pt" data-idx="${{i}}" style="cursor:pointer">`
          + `<circle cx="${{cx}}" cy="${{cy}}" r="11" fill="transparent"/>`
          + `<circle class="hist-dot" cx="${{cx}}" cy="${{cy}}" r="${{i === hist.length - 1 ? 4.8 : 3.6}}" fill="${{dotColor}}" stroke="#fff" stroke-width="1.5"/>`
          + `<text x="${{cx}}" y="${{H - 8}}" text-anchor="middle" font-size="10" fill="#6b655c">${{d.label}}</text>`
          + `</g>`;
      }});

      mount.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}" style="width:100%;max-width:860px;height:auto;display:block;">`
        + `<defs><linearGradient id="ppGrad" x1="0" y1="0" x2="0" y2="1">`
        + `<stop offset="0%" stop-color="#1b6e3a" stop-opacity="0.18"/>`
        + `<stop offset="100%" stop-color="#1b6e3a" stop-opacity="0.01"/>`
        + `</linearGradient></defs>`
        + gridLines + fiftyY
        + `<polygon points="${{areaPts}}" fill="url(#ppGrad)"/>`
        + `<polyline points="${{pts}}" fill="none" stroke="#1a1a2e" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>`
        + dots
        + `</svg>`;

      function showIdx(idx) {{
        const d = hist[idx];
        if (!d) return;
        readout.innerHTML = '<strong>' + d.date + '</strong>: Index <strong>' + d.avg.toFixed(1)
          + '</strong> · Breadth <strong>' + d.breadth + '%</strong> Firm+ (' + d.firm_cnt + '/11)'
          + (d.top_sector ? ' · Top: ' + d.top_sector + ' (' + d.top_score + ')' : '')
          + (d.bottom_sector ? ' · Weakest: ' + d.bottom_sector + ' (' + d.bottom_score + ')' : '');
      }}
      showIdx(hist.length - 1);

      mount.querySelectorAll('.hist-pt').forEach(g => {{
        g.addEventListener('mouseenter', () => showIdx(Number(g.dataset.idx)));
        g.addEventListener('click', () => showIdx(Number(g.dataset.idx)));
      }});
    }}
  }} catch (err) {{
    console.warn('History chart skipped:', err);
  }}
}})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Enhance raw S&P 500 Pricing Power Monitor HTML.")
    parser.add_argument("--input", required=True, help="Path to raw (or previously enhanced) Pricing Power HTML")
    parser.add_argument("--output", required=True, help="Path to write upgraded HTML")
    parser.add_argument(
        "--tearsheets-dir",
        default="reports/earnings-tearsheets/reports",
        help="Directory containing <TICKER>_<YYYY-MM-DD>.html tearsheets",
    )
    parser.add_argument(
        "--history-weeks",
        type=int,
        default=10,
        help="Number of historical weekly snapshots to fetch from earnings-recaps (0 to disable)",
    )
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)
    raw_html = in_path.read_text(encoding="utf-8")

    parsed = parse_raw_report(raw_html)
    if not parsed["sectors"]:
        print("ERROR: Failed to parse any <section class='sector'> blocks from input HTML.", file=sys.stderr)
        return 1

    tearsheet_map = load_tearsheet_map(Path(args.tearsheets_dir))
    entity_re, valid_tickers = build_entity_regex(tearsheet_map)

    history: list[dict[str, Any]] = []
    if args.history_weeks > 0:
        history = fetch_weekly_history(args.history_weeks, entity_re, valid_tickers)

    enhanced_html = render_html(parsed, tearsheet_map, history)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(enhanced_html, encoding="utf-8")

    # Summary stdout for workflow logs
    print(f"Enhanced Pricing Power Monitor written to {out_path} ({len(enhanced_html):,} bytes)")
    print(f"Parsed {len(parsed['sectors'])} sectors | {len(tearsheet_map)} tearsheets indexed | {len(history)} historical weeks fetched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
