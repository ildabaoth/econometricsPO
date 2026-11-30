# EconometricsPO

Data-driven charts and short articles on Colombia and Latin America, built only from public data.
The site and charts are in Spanish (Colombian number format: `3.498,46`, `5,1%`; helpers in `econpo/es.py`),
with a look modelled on portafolio.co: teal/navy palette, Noto Serif headlines, Open Sans text.

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python build.py              # build ./site (API responses cached for 7 days)
.\.venv\Scripts\python -m http.server 8765 --directory site
```

Then open http://localhost:8765. Useful flags: `--refresh` re-downloads all data, `--only peso inflation`
re-renders just those charts.

## How it works

| Path | Role |
|---|---|
| `econpo/sources.py` | Fetchers with on-disk cache: World Bank WDI, IMF WEO (DataMapper), datos.gov.co |
| `econpo/style.py` | House chart style: 1600×1600 PNGs with title, subtitle, source footer, brand. Chart types: `hbar`, `lines`, `dumbbell` |
| `econpo/articles.py` | One function per article: fetch, chart, and write copy from the numbers |
| `build.py` | Runs every builder and writes `site/` (index, article pages, `chart.png` and `data.csv` per article) |
| `templates/`, `static/` | Jinja templates and CSS for the site |

Headlines and body numbers are computed from the data, so a rebuild with `--refresh` keeps the copy accurate.

## Adding an article

Write a function in `econpo/articles.py` that takes the output folder, renders `chart.png` with one of the
`style` helpers, and returns an `Article`. Then add it to `BUILDERS`.

## More public sources to add

- **Banco de la República** (rates, TRM, BOP): suameca / series API
- **DANE** (GEIH labour, IPC, GDP by department): datos.gov.co and DANE downloads
- **datos.gov.co**: thousands of Socrata datasets (SECOP contracts, security, education)
- **CEPALSTAT** (ECLAC) API: regional social and economic indicators
- **OECD SDMX API**: Colombia, Mexico, Chile and Costa Rica vs OECD
- **UN Comtrade / Observatory of Economic Complexity**: export composition
- **FRED**: commodity prices (Brent, coffee) for context charts
