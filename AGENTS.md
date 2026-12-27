# AGENTS.md — Contributor & AI Agent Guide for `boquin.xyz`

**Repository:** `DataVizHonduran/boquin.github.io`  
**Live site:** `https://boquin.xyz` (GitHub Pages + Cloudflare CDN)

This file documents the git workflow, homepage structure, caching rules, and automated pipeline guardrails for any AI coding agent or contributor working on this repository.

---

## 1. Git & Pull Request Workflow

Automated GitHub Actions commit daily and hourly updates directly to `main`. **Never push directly to `main`** unless explicitly asked—always branch off up-to-date `origin/main` and open a Pull Request:

```bash
git fetch origin
git checkout -b <short-feature-branch> origin/main
# ... edit and verify ...
git add <files>
git commit -m "<clear summary>"
git push -u origin <short-feature-branch>
gh pr create -R DataVizHonduran/boquin.github.io --base main --head <short-feature-branch> --title "<title>" --body "<summary>"
```

- **Deployment:** Merging a PR into `main` automatically runs `.github/workflows/pages-deploy.yml` (`Deploy to GitHub Pages`, ~60–90 seconds).
- **Remote / Auth:**
  - In cloud/VM environments, use HTTPS with the configured `gh` credential helper (`gh auth status`).
  - Locally on macOS (`/Users/macproajb/claude_projects/boquin.github.io/`), SSH (`git@github.com:DataVizHonduran/boquin.github.io.git`) is standard.

---

## 2. Cloudflare Cache-Busting (Required on CSS Edits)

`boquin.xyz` sits behind **Cloudflare**, which caches `.css` files at the edge for **4 hours (`Cache-Control: max-age=14400`)**, whereas HTML refreshes quickly (`max-age=600`).

- **Whenever `styles.css` changes**, bump the cache-busting query string in `index.html`:
  ```html
  <link rel="stylesheet" href="styles.css?v=YYYYMMDDx">
  ```
- Without bumping `?v=...`, returning visitors will receive the new `index.html` paired with stale cached CSS.

---

## 3. Homepage Architecture (`index.html` & `styles.css`)

The homepage uses a **Clean Swiss Light** design with a built-in Light/Dark theme toggle (`localStorage` key `boquin-theme`), a 6-card **Flagship Desk** bento strip, instant `/` / `⌘K` search across all dashboards, **Grid / List** view switching (`localStorage` key `boquin-view`), and two top-level workspaces:

| Workspace (`data-workspace`) | Pillar ID (`data-pillar`) | Section Label |
|---|---|---|
| `macro` | `fx-risk` | `01` · FX & Risk Regimes |
| `macro` | `rates-credit` | `02` · Rates & Credit |
| `macro` | `macro-cb` | `03` · Macro & Central Banks |
| `macro` | `equities` | `04` · Equities & Earnings |
| `macro` | `commodities-em` | `05` · Commodities & EM |
| `macro` | `news` | `06` · News & Risk Feeds |
| `lab` | `rafa` | `01` · Rafa & Sports |
| `lab` | `weather` | `02` · Weather & Climate |
| `lab` | `data-stories` | `03` · Data Stories |

### Adding a New Dashboard Card
1. Place the published report at `reports/<slug>/index.html`.
   - Keep pages self-contained or use standard public CDNs (`cdn.plot.ly`, `cdn.tailwindcss.com`, `cdn.jsdelivr.net`). Never reference private/dev-only CDNs.
   - Follow the site's semantic color convention for valuation & pricing scales: **green (cheap / strong) → gold (mixed) → red (expensive / weak)**.
2. Insert an `<article class="dash-card">` into the corresponding `<section class="pillar-section" id="pillar-<pillar>">` in `index.html`:
   ```html
   <article class="dash-card" data-workspace="macro" data-pillar="equities" data-search="<lowercase title description subcat pillar url>">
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
3. Update the static count indicators in `index.html` to keep counts accurate:
   - Header workspace switcher (`#wsMacroBtn` or `#wsLabBtn` `.ws-cnt`)
   - Masthead eyebrow (`N Live Dashboards`), search input placeholder (`Search all N dashboards...`), and search banner JS string (`across all N dashboards`)
   - Toolbar pillar pills (`All Macro` / `All Lab` + specific pillar), `#resultCount`, left rail `.rail-cnt`, and section `.pillar-meta`.
4. **Preserve workflow & analytics markers in `index.html`:**
   - Keep `"reports/gvip"` and `"unlimited-etfs"` links in `index.html` (`scripts/generate_gvip.py` and `scripts/generate_unlimited_etfs.py` check for these strings).
   - Keep the GoatCounter analytics snippet (`boquin.goatcounter.com/count`) and obfuscated `Contact` email tooltip intact.

---

## 4. Automated Workflows & Guardrails

Check `.github/workflows/` before editing generated reports directly—many reports are overwritten on a schedule:

| Path | Managed By | Rule |
|---|---|---|
| `reports/pricing-power/index.html` | `.github/workflows/update-pricing-power.yml` (Saturdays 09:00 UTC) + `scripts/enhance_pricing_power.py` | **Do not make one-off HTML edits**—update `scripts/enhance_pricing_power.py` and run `python3 scripts/enhance_pricing_power.py --input reports/pricing-power/index.html --output reports/pricing-power/index.html` (idempotent). |
| `reports/earnings/index.html` | `scripts/generate_earnings_index.py` | Auto-generated from `reports/earnings/*.md`; never hand-edit. |
| `reports/earnings-tearsheets/reports/` | Automated EDGAR tearsheet pipeline | Holds 350+ `<TICKER>_<YYYY-MM-DD>.html` files (auto-linked by `enhance_pricing_power.py`). |
| `reports/cta-signals/index.html` | `scripts/generate_index.py` | Note: `scripts/generate_index.py` generates the CTA Signals page, **not** the root `index.html`. |

---

## 5. Pre-Push Verification Checklist

Before pushing any PR:
1. **Links:** Verify every relative `href` in edited HTML files resolves on disk (0 broken links).
2. **JavaScript:** Validate inline `<script>` syntax (`node -e 'new Function(require("fs").readFileSync(0,"utf8"))'`).
3. **Responsive CSS:** On layout changes, check both desktop (`1440×900`) and mobile (`390×844`) for zero horizontal overflow (use `minmax(0, 1fr)` on CSS Grid tracks that contain wide tables).
4. **Workflow YAML:** If editing `.github/workflows/*.yml`, verify chronological date parsing (never sort `MM-DD-YY` filenames lexicographically across year boundaries!).
