# Grupo P (prototype)

Site prototype for **Grupo P**, a subscription club for small and medium-sized businesses in Colombia:
data-driven infographics, a quarterly members' survey (Barómetro), benchmarking, sector forums, events,
member stories, a member directory, expert office hours and membership plans.

The site is in Spanish (Colombian number format: `3.498,46`, `5,1%`; helpers in `econpo/es.py`), with a look
modelled on portafolio.co: teal/navy palette, Noto Serif headlines, Open Sans text.

The site follows the three pillars from the 30 Nov 2026 definitions workshop, with a phased rollout:
**Tendencias** (phase 1 pilot: automated infographics, Barómetro, benchmarking), **Eventos y networking**
(member benefits on existing events first, then forums and experts) and **Empresas P** (semi-automated member
stories, the Sello Grupo P and the directory). Pillars, roadmap, eligibility and seal criteria live in
`content/club.yaml`.

**What is real and what is not:** the infographics use real public data (World Bank, IMF, datos.gov.co) and
refresh weekly. Everything else (companies, people, events, forum threads, Barómetro and benchmark figures)
is fictitious sample content, and every page says so.

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python build.py              # build ./site (API responses cached for 7 days)
.\.venv\Scripts\python -m http.server 8765 --directory site
```

Then open http://localhost:8765. Useful flags: `--refresh` re-downloads all data, `--only peso inflation`
re-renders just those infographic charts.

## Site map

| URL | Page | Source |
|---|---|---|
| `/` | Landing page | `templates/home.html` |
| `/infografias/`, `/a/<slug>/` | Infographics (real data) | `econpo/articles.py` |
| `/radar/` | Business radar hub (real data) | `econpo/radar.py` |
| `/radar/<sector>/` | Sector pages: open tenders, SME credit cost, key prices | `content/radar.yaml` (sector ↔ UNSPSC/CIIU mapping) |
| `/radar/oportunidades/` | Every open competitive SECOP II tender, filterable (`data.json`) | `econpo/radar.py` |
| `/radar/brief/` | Weekly brief, written automatically from the data | `econpo/radar.py` |
| `/radar/guias/<slug>/` | Practical guides (drafts for expert review) | `content/guias.yaml` |
| `/barometro/` | Members' survey results (sample) | `content/club.yaml` → `barometro` |
| `/benchmarking/` | "Your company vs. your sector" (sample) | `content/club.yaml` → `benchmark` |
| `/foros/`, `/foros/<slug>/` | Forums and threads | `content/foros.yaml` |
| `/eventos/`, `/eventos/<slug>/` | Events (past dates are hidden automatically) | `content/eventos.yaml` |
| `/socios/`, `/socios/<slug>/` | Member stories (labelled as member content) and directory | `content/socios.yaml` |
| `/expertos/` | Expert office hours | `content/club.yaml` → `expertos` |
| `/planes/` | Plans and membership request form (sends nothing) | `content/club.yaml` → `planes` |

To change sample content, edit the YAML files in `content/` and rebuild; no code changes are needed.

## Code

| Path | Role |
|---|---|
| `econpo/sources.py` | Fetchers with on-disk cache: World Bank WDI, IMF WEO (DataMapper), datos.gov.co (exchange rate; Superfinanciera lending rates by company size, aggregated server-side, ~3 min) |
| `econpo/style.py` | House chart style: 1600×1600 PNGs. Chart types: `hbar`, `lines`, `dumbbell` |
| `econpo/articles.py` | One function per infographic: fetch, chart, and write copy from the numbers |
| `econpo/club.py` | Loads the YAML content and draws the Barómetro charts |
| `econpo/radar.py` | Radar: SECOP II tenders, credit by CIIU activity, XM electricity price, FRED commodity prices, weekly brief. If a source fails, the rest of the site still builds and Radar shows a notice |
| `build.py` | Builds everything into `site/` |
| `templates/`, `static/` | Jinja templates (`_cards.html` holds shared cards) and CSS |

Deployment: `.github/workflows/pages.yml` rebuilds and publishes to GitHub Pages on every push to `main` and
every Monday.

## What a production version needs

Sign-in and member accounts, a real forum engine (e.g. Discourse with single sign-on), event registration,
payments in pesos (PSE, cards), the Barómetro survey and benchmarking pipeline, and a content workflow for
member stories with clear labelling and editorial review.
