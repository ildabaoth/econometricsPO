"""Public data fetchers with a simple on-disk cache.

Sources:
  - World Bank Indicators API (no key)     https://api.worldbank.org/v2
  - IMF DataMapper API / WEO (no key)       https://www.imf.org/external/datamapper/api/v1
  - Colombia open data (Socrata, no key)    https://www.datos.gov.co
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pandas as pd
import requests

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
CACHE_TTL_SECONDS = 7 * 24 * 3600
REFRESH = False  # set by build.py --refresh

_session = requests.Session()  # keep default UA: imf.org rejects unknown custom agents


def _get_json(url: str, params: dict | None = None, timeout: int = 60):
    key = hashlib.sha1((url + json.dumps(params or {}, sort_keys=True)).encode()).hexdigest()
    path = CACHE_DIR / f"{key}.json"
    if path.exists() and not REFRESH and time.time() - path.stat().st_mtime < CACHE_TTL_SECONDS:
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(3):
        try:
            r = _session.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            data = r.json()
            break
        except (requests.RequestException, ValueError):
            if attempt == 2:
                if path.exists():  # fall back to stale cache
                    return json.loads(path.read_text(encoding="utf-8"))
                raise
            time.sleep(2 * (attempt + 1))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


# ---------------------------------------------------------------- World Bank
def worldbank(indicator: str, countries: list[str], start: int = 1990, end: int | None = None) -> pd.DataFrame:
    """Long dataframe: iso3, year, value (NaNs dropped)."""
    end = end or time.localtime().tm_year
    url = f"https://api.worldbank.org/v2/country/{';'.join(countries)}/indicator/{indicator}"
    rows, page = [], 1
    while True:
        payload = _get_json(url, {"format": "json", "per_page": 20000, "date": f"{start}:{end}", "page": page})
        if len(payload) < 2 or payload[1] is None:
            break
        for d in payload[1]:
            if d["value"] is not None:
                rows.append((d["countryiso3code"], int(d["date"]), float(d["value"])))
        if page >= payload[0]["pages"]:
            break
        page += 1
    return pd.DataFrame(rows, columns=["iso3", "year", "value"]).sort_values(["iso3", "year"])


def worldbank_latest(indicator: str, countries: list[str], min_year: int = 2015) -> pd.DataFrame:
    """Most recent non-null observation per country (iso3, year, value)."""
    df = worldbank(indicator, countries, start=min_year)
    return df.sort_values("year").groupby("iso3").tail(1).reset_index(drop=True)


# ---------------------------------------------------------------- IMF WEO
def imf(indicator: str, countries: list[str]) -> pd.DataFrame:
    """IMF DataMapper series (includes WEO projections). Long: iso3, year, value."""
    payload = _get_json(f"https://www.imf.org/external/datamapper/api/v1/{indicator}")  # returns all countries
    series = payload.get("values", {}).get(indicator, {})
    rows = [(c, int(y), float(v)) for c, ys in series.items() if c in countries for y, v in ys.items() if v is not None]
    return pd.DataFrame(rows, columns=["iso3", "year", "value"]).sort_values(["iso3", "year"])


# ---------------------------------------------------------------- datos.gov.co
def colombia_trm() -> pd.DataFrame:
    """Official COP/USD representative market rate (TRM), Superfinanciera via datos.gov.co."""
    rows = _get_json(
        "https://www.datos.gov.co/resource/32sa-8pi3.json",
        {"$select": "vigenciadesde,valor", "$order": "vigenciadesde ASC", "$limit": 50000},
    )
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["vigenciadesde"]).dt.tz_localize(None)
    df["value"] = df["valor"].astype(float)
    return df[["date", "value"]]


CREDIT_URL = "https://www.datos.gov.co/resource/w9zh-vetq.json"
SECOP_URL = "https://www.datos.gov.co/resource/p6dx-8zbt.json"

# Competitive procurement types: open to any qualified supplier (excludes direct awards to individuals).
SECOP_COMPETITIVE = [
    "Mínima cuantía", "Selección Abreviada de Menor Cuantía", "Selección abreviada subasta inversa",
    "Licitación pública", "Licitación pública Obra Publica", "Concurso de méritos abierto",
    "Contratación régimen especial (con ofertas)", "Contratación Directa (con ofertas)",
    "Seleccion Abreviada Menor Cuantia Sin Manifestacion Interes",
]


def secop_open_tenders(today: str, limit: int = 5000) -> pd.DataFrame:
    """Open competitive public tenders (SECOP II) whose bid deadline is today or later."""
    mods = ", ".join(f"'{m}'" for m in SECOP_COMPETITIVE)
    rows = _get_json(SECOP_URL, {
        "$select": "id_del_proceso, entidad, departamento_entidad, ciudad_entidad, descripci_n_del_procedimiento, "
                   "precio_base, modalidad_de_contratacion, codigo_principal_de_categoria, urlproceso, "
                   "fecha_de_publicacion_del, fecha_de_recepcion_de",
        "$where": f"estado_del_procedimiento = 'Publicado' AND modalidad_de_contratacion in ({mods}) "
                  f"AND fecha_de_recepcion_de >= '{today}T00:00:00'",
        "$order": "fecha_de_recepcion_de",
        "$limit": limit,
    }, timeout=180)
    df = pd.DataFrame(rows)
    df["url"] = df["urlproceso"].map(lambda u: u.get("url") if isinstance(u, dict) else None)
    df["valor"] = pd.to_numeric(df["precio_base"], errors="coerce").fillna(0)
    df["publicado"] = pd.to_datetime(df["fecha_de_publicacion_del"])
    df["cierre"] = pd.to_datetime(df["fecha_de_recepcion_de"])
    df["segmento"] = df["codigo_principal_de_categoria"].str.slice(3, 5)  # 'V1.72141107' -> '72' (UNSPSC)
    return df.drop(columns=["urlproceso", "precio_base", "fecha_de_publicacion_del", "fecha_de_recepcion_de"])


def credit_rates_by_activity(start: str, sizes: tuple[str, ...] = ("Microempresa", "Pequeña empresa",
                                                                   "Mediana empresa")) -> pd.DataFrame:
    """Ordinary commercial credit to companies of the given sizes since `start`, by CIIU activity code.
    Returns: ciiu (4 digits), amount, rate_x_amount (sum of rate*amount, to weight averages)."""
    size_list = ", ".join(f"'{s}'" for s in sizes)
    rows = _get_json(CREDIT_URL, {
        "$select": "codigo_ciiu as ciiu, sum(montos_desembolsados) as amount, "
                   "sum(tasa_efectiva_promedio * montos_desembolsados) as rate_x_amount",
        "$where": f"fecha_corte >= '{start}' AND tipo_de_persona = 'Jurídica' "
                  f"AND tipo_de_cr_dito = 'Comercial ordinario' AND tama_o_de_empresa in ({size_list})",
        "$group": "ciiu",
        "$limit": 5000,
    }, timeout=300)
    df = pd.DataFrame(rows)
    df["amount"] = df["amount"].astype(float)
    df["rate_x_amount"] = df["rate_x_amount"].astype(float)
    return df


def xm_daily(metric: str, start: str, end: str, entity: str = "Sistema") -> pd.Series:
    """Daily metric from XM, the Colombian power market operator (API limited to 31 days per request)."""
    out = {}
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    while s <= e:
        chunk_end = min(s + pd.Timedelta(days=30), e)
        payload = _post_json("https://servapibi.xm.com.co/daily", {
            "MetricId": metric, "StartDate": s.strftime("%Y-%m-%d"), "EndDate": chunk_end.strftime("%Y-%m-%d"),
            "Entity": entity})
        for item in payload.get("Items", []):
            vals = [float(x["Value"]) for x in item["DailyEntities"] if x.get("Value") not in (None, "")]
            if vals:
                out[pd.Timestamp(item["Date"])] = vals[0]
        s = chunk_end + pd.Timedelta(days=1)
    return pd.Series(out).sort_index()


def fred_monthly(series_id: str) -> pd.Series:
    """Monthly series from FRED (St. Louis Fed) via the public CSV download; e.g. IMF commodity prices."""
    key = hashlib.sha1(f"fred:{series_id}".encode()).hexdigest()
    path = CACHE_DIR / f"{key}.csv"
    if not (path.exists() and not REFRESH and time.time() - path.stat().st_mtime < CACHE_TTL_SECONDS):
        r = _session.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series_id}, timeout=60)
        r.raise_for_status()
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(r.text, encoding="utf-8")
    df = pd.read_csv(path)
    s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    s.index = pd.to_datetime(df.iloc[:, 0])
    return s.dropna()


def _post_json(url: str, body: dict, timeout: int = 60):
    key = hashlib.sha1((url + json.dumps(body, sort_keys=True)).encode()).hexdigest()
    path = CACHE_DIR / f"{key}.json"
    if path.exists() and not REFRESH and time.time() - path.stat().st_mtime < CACHE_TTL_SECONDS:
        return json.loads(path.read_text(encoding="utf-8"))
    r = _session.post(url, json=body, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def colombia_credit_rates(start: str, credit_type: str = "Comercial ordinario") -> pd.DataFrame:
    """Monthly lending rate by borrower size: Superfinanciera loan-level data (datos.gov.co w9zh-vetq).

    Rate = average effective annual rate weighted by amount disbursed, companies only (personas jurídicas).
    Returns: month, size, rate, amount (pesos).
    """
    rows = _get_json(
        "https://www.datos.gov.co/resource/w9zh-vetq.json",
        {
            "$select": "date_trunc_ym(fecha_corte) as mes, tama_o_de_empresa as size, "
                       "sum(montos_desembolsados) as amount, "
                       "sum(tasa_efectiva_promedio * montos_desembolsados) as rate_x_amount",
            "$where": f"fecha_corte >= '{start}' AND tipo_de_persona = 'Jurídica' "
                      f"AND tipo_de_cr_dito = '{credit_type}'",
            "$group": "mes, size",
            "$order": "mes",
            "$limit": 5000,
        },
        timeout=300,  # server-side aggregation over millions of rows
    )
    df = pd.DataFrame(rows)
    df["month"] = pd.to_datetime(df["mes"]).dt.tz_localize(None)
    df["amount"] = df["amount"].astype(float)
    df["rate"] = df["rate_x_amount"].astype(float) / df["amount"]
    return df[["month", "size", "rate", "amount"]].sort_values(["size", "month"])
