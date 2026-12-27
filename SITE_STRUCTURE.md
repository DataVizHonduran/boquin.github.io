# boquin.xyz Site Structure Reference

**Repo:** `DataVizHonduran/boquin.github.io` (`git@github.com:DataVizHonduran/boquin.github.io.git`)  
**Live:** `https://boquin.xyz` (GitHub Pages + Cloudflare CDN, `CNAME` set)  
**Local Mac path:** `/Users/macproajb/claude_projects/boquin.github.io/`  
**Agent playbook:** See [`AGENTS.md`](AGENTS.md) for git/PR workflow, Cloudflare cache-busting, and automated workflow guardrails.

---

## Root Files

| File | Purpose |
|------|---------|
| `index.html` | Main dashboard homepage — Clean Swiss Light layout with Dark Mode toggle, Flagship Desk bento strip, instant `/` search, Macro (83) / Lab & Fun (16) workspaces, and Grid/List views |
| `styles.css` | Site-wide stylesheet (loaded in `index.html` with `?v=...` cache-buster for Cloudflare's 4-hour CSS edge cache) |
| `about.html` | About page |
| `AGENTS.md` | Git/PR, caching, and publishing guide for AI coding agents & contributors |
| `CNAME` | `boquin.xyz` |
| `requirements.txt` | Python deps for generator scripts |

---

## Directory Layout

```
boquin.github.io/
├── index.html
├── styles.css
├── about.html
├── AGENTS.md
├── SITE_STRUCTURE.md
├── .github/workflows/          # Scheduled daily/weekly updaters + pages-deploy.yml
├── scripts/                    # Python generators & post-processors
│   ├── enhance_pricing_power.py  # Post-processor for reports/pricing-power/index.html
│   ├── generate_earnings_index.py
│   └── generate_<slug>.py
├── reports/                    # All published dashboards & reports
│   ├── earnings/               # Earnings tearsheets (.md files + auto-generated index)
│   ├── earnings-tearsheets/    # 350+ S&P 500 HTML tearsheets (<TICKER>_<YYYY-MM-DD>.html)
│   ├── pricing-power/          # Weekly S&P 500 Pricing Power Monitor
│   ├── beige-book/             # Weekly S&P 500 Beige Book
│   ├── macro-equity-themes/    # US Macro Equity Themes Atlas
│   ├── global-country-equities/# Global Country Equities Atlas
│   ├── sovereign/              # EM sovereign credit notes (.md files)
│   ├── markets-update/
│   ├── newsletters/
│   └── <slug>/                 # One directory per dashboard (index.html inside)
└── data/
```

---

## `index.html` Workspaces & Pillars

Each section is `<section class="pillar-section" id="pillar-<id>" data-workspace="<ws>" data-pillar="<id>">`:

### Global Macro (`data-workspace="macro"`)
| Section ID | Number & Label | Subcategories Included |
|---|---|---|
| `pillar-fx-risk` | `01` · FX & Risk Regimes | Risk Regimes, Currencies |
| `pillar-rates-credit` | `02` · Rates & Credit | US Treasuries, Fixed Income |
| `pillar-macro-cb` | `03` · Macro & Central Banks | Macro Indicators, Central Banks |
| `pillar-equities` | `04` · Equities & Earnings | Equities, Earnings, Beige Book, Pricing Power |
| `pillar-commodities-em` | `05` · Commodities & EM | Country Research, Commodities & Geopolitics |
| `pillar-news` | `06` · News & Risk Feeds | News Feed, Systemic Risk |

### Lab & Side Projects (`data-workspace="lab"`)
| Section ID | Number & Label |
|---|---|
| `pillar-rafa` | `01` · Rafa & Sports |
| `pillar-weather` | `02` · Weather & Climate |
| `pillar-data-stories` | `03` · Data Stories |

---

## Dashboard Card Template (`index.html`)

```html
<article class="dash-card" data-workspace="macro" data-pillar="equities" data-search="lowercase title description equities reports/slug/index.html">
    <div class="dash-card-top">
        <h3><a class="dash-card-link" href="reports/<slug>/index.html">EMOJI Dashboard Title</a></h3>
        <span class="card-arrow" aria-hidden="true">↗</span>
    </div>
    <p>Concise one- to two-line description.</p>
    <div class="dash-card-foot">
        <span class="subcat-tag">Equities</span>
    </div>
</article>
```

---

## Adding a New Report — Checklist

1. Branch off latest `main`: `git fetch origin && git checkout -b <branch> origin/main`
2. Create `reports/<slug>/index.html`
3. Add `<article class="dash-card">` to the right pillar in `index.html` and increment the static counts (workspace badge, masthead eyebrow, search placeholder/banner, pillar pill, `#resultCount`, rail count, `.pillar-meta`)
4. If you edited `styles.css`, bump `?v=...` on `<link rel="stylesheet" href="styles.css?v=...">` in `index.html`
5. If it's an **earnings tearsheet**: run `python3 scripts/generate_earnings_index.py` after copying the `.md` file to `reports/earnings/`
6. Commit, push branch, and open a PR with `gh pr create`

---

## Key Scripts

| Script | Output |
|---|---|
| `scripts/enhance_pricing_power.py` | Post-processes raw Gemma 4 HTML into upgraded `reports/pricing-power/index.html` (called weekly by `update-pricing-power.yml`) |
| `scripts/generate_earnings_index.py` | Rebuilds `reports/earnings/index.html` from all `.md` files |
| `scripts/generate_index.py` | Rebuilds `reports/cta-signals/index.html` (CTA positioning dashboard — **not** root `index.html`) |
| `scripts/generate_<slug>.py` | Individual dashboard generators |

---

## Git Remotes & Workflow

- **PR-first workflow (recommended):** branch off `origin/main` → commit → push → `gh pr create`
- **Local SSH remote:** `git@github.com:DataVizHonduran/boquin.github.io.git`
