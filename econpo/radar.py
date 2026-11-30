"""Radar: business intelligence for small and medium companies, built only from automated public data.

- Sector pages: open public tenders (SECOP II), SME credit cost by activity (Superfinanciera), key prices
- Opportunities: every open competitive public tender, filterable (JSON consumed by the page)
- Weekly brief: an automatic draft written from the latest data
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from . import sources as src
from . import style as st
from .club import load
from .es import fecha, num, pct

SECTORS = load("radar")["sectores"]
OTHER = {"slug": "otros", "nombre": "Otros"}

# Key price series. Each: title, subtitle, unit formatter, source label, loader.
PRICES = {
    "energia": dict(nombre="Precio de la energía en bolsa", unidad="pesos por kWh",
                    fuente="XM", fmt=lambda v: num(v)),
    "brent": dict(nombre="Petróleo Brent", unidad="por barril", fuente="FMI vía FRED",
                  fmt=lambda v: f"US${num(v)}"),
    "carbon": dict(nombre="Carbón (referencia Australia)", unidad="por tonelada", fuente="FMI vía FRED",
                   fmt=lambda v: f"US${num(v)}"),
    "cafe": dict(nombre="Café arábica suave", unidad="centavos de dólar por libra", fuente="FMI vía FRED",
                 fmt=lambda v: num(v)),
    "trm": dict(nombre="Dólar (TRM)", unidad="pesos por dólar", fuente="Superfinanciera (datos.gov.co)",
                fmt=lambda v: num(v)),
}


def _load_price(key: str, today: dt.date) -> pd.Series:
    if key == "energia":  # daily, smoothed with a 7-day average
        s = src.xm_daily("PPPrecBolsNaci", "2024-01-01", today.isoformat())
        return s.rolling(7).mean().dropna()
    if key == "trm":  # daily official rate, so the latest value matches the TRM infographic
        d = src.colombia_trm()
        return d[d.date >= "2022-01-01"].set_index("date").value
    series_id = {"brent": "POILBREUSDM", "carbon": "PCOALAUUSDM", "cafe": "PCOFFOTMUSDM"}[key]
    return src.fred_monthly(series_id).loc["2019-01-01":]


def _price_summary(key: str, s: pd.Series) -> dict:
    """Latest value and change vs. one year earlier."""
    last_date, last = s.index[-1], s.iloc[-1]
    year_ago = s[: last_date - pd.DateOffset(years=1)]
    chg = (last / year_ago.iloc[-1] - 1) * 100 if len(year_ago) else None
    return {"key": key, **{k: v for k, v in PRICES[key].items() if k != "fmt"},
            "valor": PRICES[key]["fmt"](last), "fecha": fecha(last_date),
            "cambio": None if chg is None else (("+" if chg > 0 else "") + pct(chg, 0))}


def _sector_of_segment() -> dict[str, dict]:
    return {seg: s for s in SECTORS for seg in s["unspsc"]}


def _sector_of_ciiu() -> dict[str, dict]:
    return {div: s for s in SECTORS for div in s["ciiu"]}


def _tender_dict(r) -> dict:
    desc = str(r.descripci_n_del_procedimiento or "").strip()
    if not desc or desc.lower() in ("no definido", "nan"):
        desc = "Sin descripción en SECOP: consulte el proceso."
    return {"id": r.id_del_proceso, "entidad": str(r.entidad).title(), "depto": r.departamento_entidad,
            "ciudad": r.ciudad_entidad, "desc": desc[:260],
            "valor": float(r.valor), "valor_txt": f"${num(r.valor)}", "cierre": r.cierre.strftime("%Y-%m-%d"),
            "cierre_txt": fecha(r.cierre), "modalidad": r.modalidad_de_contratacion, "url": r.url,
            "sector": r.sector}


def build(out: Path, today: dt.date | None = None) -> dict:
    """Fetch data, render price charts into `out`, write opportunities JSON. Returns template context."""
    today = today or dt.date.today()
    out.mkdir(parents=True, exist_ok=True)

    # --- public tenders
    t = src.secop_open_tenders(today.isoformat())
    # Drop processes whose deadline already passed. SECOP times are Bogotá local; the build server may run on UTC.
    now_bogota = pd.Timestamp.now(tz="America/Bogota").tz_localize(None)
    t = t[t.cierre >= now_bogota]
    seg_map = _sector_of_segment()
    t["sector"] = t.segmento.map(lambda s: seg_map.get(s, OTHER)["slug"])
    t = t.sort_values("cierre")
    week_end = pd.Timestamp(today) + pd.Timedelta(days=7)
    week_ago = pd.Timestamp(today) - pd.Timedelta(days=7)

    # --- SME credit cost by activity (last 3 complete months of data available)
    credit = src.credit_rates_by_activity((pd.Timestamp(today) - pd.DateOffset(months=6)).strftime("%Y-%m-01"))
    credit["div"] = credit.ciiu.astype(str).str.zfill(4).str.slice(0, 2)
    ciiu_map = _sector_of_ciiu()
    credit["sector"] = credit["div"].map(lambda d: ciiu_map.get(d, OTHER)["slug"])
    all_rate = credit.rate_x_amount.sum() / credit.amount.sum()

    # --- prices (rendered once each, shared by sector pages)
    prices = {}
    for key in sorted({k for s in SECTORS for k in s["precios"]}):
        try:
            s = _load_price(key, today)
        except Exception as e:  # a price source being down must not break the whole site
            print(f"  !! price {key} failed: {e!r}")
            continue
        p = PRICES[key]
        unit = p["unidad"] if not p["unidad"].startswith("por ") else "Dólares " + p["unidad"]
        st.lines(f"{p['nombre']}: {p['fmt'](s.iloc[-1])}", unit[0].upper() + unit[1:], {"COL": s},
                 out / f"precio-{key}.png", p["fuente"], p["fmt"], label_names={"COL": "Último"})
        prices[key] = {**_price_summary(key, s), "chart": f"precio-{key}.png"}

    # --- sector pages
    sectors = []
    for sec in SECTORS:
        ts = t[t.sector == sec["slug"]]
        cr = credit[credit.sector == sec["slug"]]
        rate = cr.rate_x_amount.sum() / cr.amount.sum() if cr.amount.sum() > 0 else None
        deptos = ts.departamento_entidad.value_counts().head(3)
        sectors.append({
            **sec,
            "n_abiertas": len(ts),
            "n_semana": int((ts.cierre <= week_end).sum()),
            "valor_total": f"${num(ts.valor.sum() / 1e6)} millones",
            "valor_mediano": f"${num(ts.valor.median() / 1e6, 1)} millones" if len(ts) else "—",
            "deptos": [f"{d} ({n})" for d, n in deptos.items()],
            "tasa": pct(rate) if rate else None,
            "tasa_dif": None if rate is None else rate - all_rate,
            "tasa_dif_txt": None if rate is None else (("+" if rate > all_rate else "") + num(rate - all_rate, 1)),
            "proximas": [_tender_dict(r) for r in ts.head(10).itertuples()],
            "precios": [prices[k] for k in sec["precios"] if k in prices],
        })

    # --- opportunities JSON for the filterable page
    opp_dir = out / "oportunidades"
    opp_dir.mkdir(parents=True, exist_ok=True)
    names = {s["slug"]: s["nombre"] for s in SECTORS} | {"otros": "Otros"}
    (opp_dir / "data.json").write_text(json.dumps(
        {"actualizado": today.isoformat(), "sectores": names,
         "procesos": [{k: v for k, v in _tender_dict(r).items() if k != "valor_txt"} for r in t.itertuples()]},
        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # --- weekly brief (automatic draft)
    brief = _brief(today, t, week_ago, week_end, prices, all_rate, sectors)
    return {"sectores": sectors, "total_abiertas": len(t), "total_semana": int((t.cierre <= week_end).sum()),
            "tasa_pyme": pct(all_rate), "precios": prices, "brief": brief, "deptos": sorted(t.departamento_entidad.dropna().unique()),
            "actualizado": fecha(today)}


def _brief(today, t, week_ago, week_end, prices, all_rate, sectors) -> dict:
    items = []
    new = t[t.publicado >= week_ago]
    if len(new):
        top = new.sector.value_counts().head(3)
        names = {s["slug"]: s["nombre"] for s in SECTORS} | {"otros": "otros sectores"}
        biggest = new.sort_values("valor").iloc[-1]
        items.append({
            "tema": "Oportunidades",
            "titulo": f"{num(len(new))} licitaciones públicas abiertas se publicaron en los últimos siete días",
            "texto": "Los sectores con más procesos nuevos: " + ", ".join(
                f"{names[s].lower()} ({n})" for s, n in top.items()) + f". El más grande: {str(biggest.entidad).title()}, "
                f"por ${num(biggest.valor / 1e6)} millones.",
            "link": "radar/oportunidades/index.html"})
    closing = t[t.cierre <= week_end]
    items.append({"tema": "Plazos", "titulo": f"{num(len(closing))} procesos cierran su recepción de ofertas esta semana",
                  "texto": "Revise los que corresponden a su sector antes de que venza el plazo.",
                  "link": "radar/oportunidades/index.html"})
    for key, tema in (("trm", "Dólar"), ("energia", "Energía"), ("brent", "Petróleo"), ("cafe", "Café")):
        if key in prices:
            p = prices[key]
            items.append({"tema": tema, "titulo": f"{p['nombre']}: {p['valor']} {p['unidad']}",
                          "texto": f"Dato al {p['fecha']}"
                                   + (f"; {p['cambio']} frente a hace un año." if p["cambio"] else "."),
                          "link": None})
    items.append({"tema": "Crédito",
                  "titulo": f"Las pymes pagan en promedio {pct(all_rate)} efectivo anual por el crédito comercial",
                  "texto": "Promedio de los últimos meses disponibles, ponderado por monto. Vea cómo cambia según su "
                           "sector en cada página sectorial.", "link": None})
    return {"semana": f"Semana del {fecha(today - dt.timedelta(days=today.weekday()))}", "items": items}
