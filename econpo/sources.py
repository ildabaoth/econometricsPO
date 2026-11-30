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
