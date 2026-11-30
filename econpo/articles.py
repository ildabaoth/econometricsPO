"""Article definitions. Each builder fetches public data, renders a chart and writes data-driven copy."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import sources as src
from . import style as st
from .countries import LATAM, LATAM_CODES, PEERS, WB_LAC, name

WB = ("World Bank, World Development Indicators", "https://data.worldbank.org")
IMF = ("IMF, World Economic Outlook (DataMapper)", "https://www.imf.org/external/datamapper")
SFC = ("Superintendencia Financiera de Colombia via datos.gov.co", "https://www.datos.gov.co/d/32sa-8pi3")


@dataclass
class Article:
    slug: str
    title: str
    deck: str
    tags: list[str]
    body: list[str]
    sources: list[tuple[str, str]]
    data: pd.DataFrame
    chart: str = "chart.png"
    updated: str = field(default_factory=lambda: dt.date.today().isoformat())


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _colors(codes):
    return [st.HIGHLIGHT if c == "COL" else st.REGION if c == WB_LAC else st.NEUTRAL for c in codes]


def _rank(df: pd.DataFrame, code="COL", ascending=False) -> int:
    d = df[df.iso3.isin(LATAM_CODES)].sort_values("value", ascending=ascending).reset_index(drop=True)
    return int(d.index[d.iso3 == code][0]) + 1


def _years_note(df: pd.DataFrame) -> str | None:
    ys = sorted(df.year.unique())
    return None if len(ys) == 1 else f"Latest year per country, {ys[0]}–{ys[-1]}"


# ---------------------------------------------------------------- 1. GDP per capita
def gdp_per_capita(out: Path) -> Article:
    df = src.worldbank_latest("NY.GDP.PCAP.PP.CD", LATAM_CODES + [WB_LAC])
    lac = df[df.iso3 == WB_LAC].iloc[0]
    d = df[df.iso3 != WB_LAC].sort_values("value", ascending=False)
    col = d[d.iso3 == "COL"].iloc[0]
    rank, n = _rank(d), len(d)
    top = d.iloc[0]
    k = lambda v: f"${v / 1000:,.0f}k"
    st.hbar(f"Colombia ranks {ordinal(rank)} of {n} on income per person",
            f"GDP per capita, PPP (current international $), {int(col.year)}",
            [name(c) for c in d.iso3], d.value.tolist(), _colors(d.iso3), out / "chart.png",
            "World Bank WDI", k, note=_years_note(d), ref_value=lac.value, ref_label=f"LatAm {k(lac.value)}")
    gap = col.value / lac.value - 1
    return Article(
        "colombia-income-per-person", f"Colombia ranks {ordinal(rank)} in Latin America on income per person",
        "Adjusted for local prices, the average Colombian produces "
        f"{'more' if gap > 0 else 'less'} than the regional average — but far less than the region's leaders.",
        ["Colombia", "Latin America", "Growth"],
        [f"Measured at purchasing power parity, Colombia's GDP per capita was <strong>${col.value:,.0f}</strong> in "
         f"{int(col.year)}, {abs(gap):.0%} {'above' if gap > 0 else 'below'} the Latin America & Caribbean average "
         f"of ${lac.value:,.0f}.",
         f"{name(top.iso3)} leads the region at ${top.value:,.0f} — about <strong>{top.value / col.value:.1f}x</strong> "
         "Colombia's level. PPP figures adjust for the fact that a dollar buys more haircuts, rent and food in "
         "Bogotá than in Panama City or Santiago, which makes them better for comparing living standards.",
         "This is an output measure, not income in a worker's pocket: it says nothing about how that output is "
         "distributed (see our inequality chart)."],
        [WB], d.assign(country=d.iso3.map(name))[["iso3", "country", "year", "value"]])


# ---------------------------------------------------------------- 2. Inflation
def inflation(out: Path) -> Article:
    codes = [c for c in PEERS if c != "ARG"]
    df = src.worldbank("FP.CPI.TOTL.ZG", codes, start=2010)
    series = {c: df[df.iso3 == c].set_index("year").value for c in codes}
    col = series["COL"]
    peak_y, peak = int(col.idxmax()), col.max()
    last_y, last = int(col.index[-1]), col.iloc[-1]
    st.lines(f"Colombia's inflation: {peak:.0f}% at the peak, {last:.1f}% in {last_y}",
             "Consumer price inflation, annual %", series, out / "chart.png", "World Bank WDI",
             lambda v: f"{v:.1f}%", label_names={c: name(c) for c in codes},
             note="Argentina excluded (off the scale)", tick_fmt=lambda v: f"{v:.0f}%")
    others = {c: s.iloc[-1] for c, s in series.items() if c != "COL" and not s.empty}
    hi_c = max(others, key=others.get)
    return Article(
        "colombia-inflation-vs-peers", f"Colombia's inflation went from {peak:.0f}% to {last:.1f}%",
        "The post-pandemic price shock hit every big Latin American economy. Here is how Colombia's compares.",
        ["Colombia", "Inflation", "Monetary policy"],
        [f"Consumer prices in Colombia rose <strong>{peak:.1f}%</strong> in {peak_y}, the highest annual rate since at "
         f"least 2010. By {last_y} inflation had eased to <strong>{last:.1f}%</strong>.",
         f"Among the region's large economies (excluding Argentina, whose triple-digit rates would flatten this "
         f"chart), {name(hi_c)} had the highest latest reading at {others[hi_c]:.1f}%.",
         "Colombia's central bank (Banco de la República) targets 3% inflation. The distance between the latest "
         "figure and that target is what drives its interest-rate decisions."],
        [WB], df.assign(country=df.iso3.map(name)))


# ---------------------------------------------------------------- 3. Peso exchange rate
def peso(out: Path) -> Article:
    d = src.colombia_trm()
    d = d[d.date >= "2010-01-01"].set_index("date").value
    last_date, last = d.index[-1], d.iloc[-1]
    weekly = d.resample("W").mean().dropna()
    weekly = pd.concat([weekly[weekly.index < last_date], pd.Series([last], index=[last_date])])  # end on latest TRM
    yr_ago = d[: last_date - pd.DateOffset(years=1)].iloc[-1]
    peak_date, peak = d.idxmax(), d.max()
    v2014 = d[:"2014-06-30"].iloc[-1]
    fmt = lambda v: f"{v:,.0f}"
    st.lines(f"One dollar buys {last:,.0f} pesos", f"Official COP/USD exchange rate (TRM), weekly average; latest daily value {last_date:%d %b %Y}",
             {"COL": weekly}, out / "chart.png", "Superfinanciera (datos.gov.co)", fmt, label_names={"COL": "TRM"})
    chg = last / yr_ago - 1
    return Article(
        "colombian-peso-exchange-rate", f"The peso at {last:,.0f} per dollar",
        f"The Colombian peso is {'weaker' if chg > 0 else 'stronger'} than a year ago — here is the long view.",
        ["Colombia", "Currency", "Markets"],
        [f"The official representative market rate (TRM) stood at <strong>{last:,.2f} pesos per dollar</strong> on "
         f"{last_date:%d %b %Y}, {abs(chg):.1%} {'higher' if chg > 0 else 'lower'} than a year earlier "
         f"({yr_ago:,.0f}). A higher number means a weaker peso.",
         f"The record was <strong>{peak:,.0f}</strong> on {peak_date:%d %b %Y}. In mid-2014, before the oil price "
         f"collapse, a dollar cost about {v2014:,.0f} pesos.",
         "Because oil and coal are Colombia's main exports, the peso tends to move with commodity prices, as well as "
         "with US interest rates and local political risk."],
        [SFC], d.rename("cop_per_usd").reset_index())


# ---------------------------------------------------------------- 4. Unemployment
def unemployment(out: Path) -> Article:
    df = src.worldbank("SL.UEM.TOTL.ZS", LATAM_CODES, start=2019)
    base = df[df.year == 2019].set_index("iso3").value
    latest = df.sort_values("year").groupby("iso3").tail(1).set_index("iso3")
    d = latest.join(base.rename("v2019")).dropna().sort_values("value", ascending=False)
    ly = int(d.year.max())
    rank = list(d.index).index("COL") + 1
    st.dumbbell(f"Colombia has the {ordinal(rank)} highest unemployment in the region" if rank > 1
                else "Colombia has Latin America's highest unemployment",
                f"Unemployment, % of labour force (ILO modelled estimate)", [name(c) for c in d.index],
                d.v2019.tolist(), d.value.tolist(), _colors(d.index), out / "chart.png", "World Bank WDI / ILO",
                lambda v: f"{v:.1f}%", "2019", str(ly))
    col = d.loc["COL"]
    return Article(
        "latam-unemployment", f"Colombia has Latin America's {ordinal(rank)} highest unemployment rate",
        "Labour markets have recovered from the pandemic, but not equally.",
        ["Colombia", "Latin America", "Jobs"],
        [f"An estimated <strong>{col.value:.1f}%</strong> of Colombia's labour force was unemployed in {ly}, versus "
         f"{col.v2019:.1f}% in 2019, the year before the pandemic.",
         f"{name(d.index[0])} has the highest rate on the chart ({d.value.iloc[0]:.1f}%); {name(d.index[-1])} the "
         f"lowest ({d.value.iloc[-1]:.1f}%). Low rates often reflect large informal sectors rather than strong "
         "labour markets: people who cannot afford to be unemployed take any work they can find.",
         "These are ILO modelled estimates, which make countries comparable. DANE's monthly national figures for "
         "Colombia can differ."],
        [WB], d.reset_index().assign(country=lambda x: x.iso3.map(name)))


# ---------------------------------------------------------------- 5. Remittances
def remittances(out: Path) -> Article:
    df = src.worldbank_latest("BX.TRF.PWKR.DT.GD.ZS", LATAM_CODES).sort_values("value", ascending=False)
    usd = src.worldbank("BX.TRF.PWKR.CD.DT", ["COL"], start=2010).set_index("year").value
    col = df[df.iso3 == "COL"].iloc[0]
    st.hbar("Remittances: a lifeline for Central America", f"Personal remittances received, % of GDP",
            [name(c) for c in df.iso3], df.value.tolist(), _colors(df.iso3), out / "chart.png", "World Bank WDI",
            lambda v: f"{v:.1f}%", note=_years_note(df))
    y1, y0 = int(usd.index[-1]), max(int(usd.index[-1]) - 5, int(usd.index[0]))
    return Article(
        "latam-remittances", "Remittances: how much Latin America relies on money sent home",
        "For some Central American economies, money from workers abroad is worth more than a quarter of GDP. For "
        "Colombia the share is smaller but the dollar amount is growing fast.",
        ["Colombia", "Latin America", "Migration"],
        [f"{name(df.iso3.iloc[0])} received remittances worth <strong>{df.value.iloc[0]:.1f}% of GDP</strong>, the most "
         f"in the region. In Colombia the figure was {col.value:.1f}% ({int(col.year)}).",
         f"In dollar terms, Colombia received <strong>${usd.iloc[-1] / 1e9:,.1f} billion</strong> in {y1}, up from "
         f"${usd[y0] / 1e9:,.1f} billion in {y0}. The money comes mainly from Colombians in the US and Spain, and "
         "at times has rivalled coffee exports as a source of foreign currency."],
        [WB], df.assign(country=df.iso3.map(name)))


# ---------------------------------------------------------------- 6. Inequality
def inequality(out: Path) -> Article:
    df = src.worldbank_latest("SI.POV.GINI", LATAM_CODES, min_year=2014).sort_values("value", ascending=False)
    rank, n = _rank(df), len(df)
    col = df[df.iso3 == "COL"].iloc[0]
    most = "most" if rank == 1 else f"{ordinal(rank)} most"
    st.hbar(f"Colombia is Latin America's {most} unequal country", "Gini index (0 = perfect equality, "
            "100 = one person has everything)", [name(c) for c in df.iso3], df.value.tolist(), _colors(df.iso3),
            out / "chart.png", "World Bank PIP", lambda v: f"{v:.1f}", tick_fmt=lambda v: f"{v:.0f}",
            note=_years_note(df), xlim=(0, 70))
    return Article(
        "colombia-inequality-gini", f"Colombia is the {most} unequal country in Latin America",
        "Latin America is the world's most unequal region outside southern Africa, and Colombia sits near the top.",
        ["Colombia", "Latin America", "Inequality"],
        [f"Colombia's Gini index was <strong>{col.value:.1f}</strong> in {int(col.year)}, ranking it "
         f"{ordinal(rank)} of {n} Latin American countries with recent data. {name(df.iso3.iloc[-1])} is the most "
         f"equal at {df.value.iloc[-1]:.1f}.",
         "For reference, most Western European countries score between 25 and 35. Gini indices are calculated from "
         "household surveys, so years differ by country and the figures are not perfectly comparable."],
        [("World Bank, Poverty & Inequality Platform", "https://pip.worldbank.org")],
        df.assign(country=df.iso3.map(name)))


# ---------------------------------------------------------------- 7. IMF growth outlook
def growth_outlook(out: Path) -> Article:
    year = dt.date.today().year
    df = src.imf("NGDP_RPCH", LATAM_CODES)
    d = df[df.year == year].sort_values("value", ascending=False)
    col = d[d.iso3 == "COL"].iloc[0]
    med = d.value.median()
    nxt = df[(df.iso3 == "COL") & (df.year == year + 1)].value
    st.hbar(f"The IMF sees Colombia growing {col.value:.1f}% in {year}", f"Real GDP growth, % ({year}, IMF "
            "estimate)", [name(c) for c in d.iso3], d.value.tolist(), _colors(d.iso3), out / "chart.png",
            "IMF World Economic Outlook", lambda v: f"{v:.1f}%", ref_value=med, ref_label=f"Median {med:.1f}%",
            note="Estimates & projections")
    rank = _rank(d)
    return Article(
        "imf-growth-outlook-latam", f"The IMF expects Colombia to grow {col.value:.1f}% in {year}",
        f"Colombia ranks {ordinal(rank)} of {len(d)} Latin American economies in the IMF's growth projections.",
        ["Colombia", "Latin America", "Growth", "IMF"],
        [f"The IMF's World Economic Outlook puts Colombia's real GDP growth at <strong>{col.value:.1f}%</strong> in "
         f"{year}, against a regional median of {med:.1f}%."
         + (f" For {year + 1} it projects {nxt.iloc[0]:.1f}%." if len(nxt) else ""),
         f"{name(d.iso3.iloc[0])} tops the table at {d.value.iloc[0]:.1f}%; {name(d.iso3.iloc[-1])} sits at the "
         f"bottom with {d.value.iloc[-1]:.1f}%.",
         "These are projections and estimates, published in April and October and revised as data comes in."],
        [IMF], d.assign(country=d.iso3.map(name)))


# ---------------------------------------------------------------- 8. Fuel dependence
def fuel_exports(out: Path) -> Article:
    df = src.worldbank_latest("TX.VAL.FUEL.ZS.UN", LATAM_CODES).sort_values("value", ascending=False)
    col = df[df.iso3 == "COL"].iloc[0]
    hist = src.worldbank("TX.VAL.FUEL.ZS.UN", ["COL"], start=2000).set_index("year").value
    pk_y, pk = int(hist.idxmax()), hist.max()
    st.hbar(f"Fuels are {col.value:.0f}% of Colombia's goods exports", "Fuel exports (oil, gas, coal), % of "
            "merchandise exports", [name(c) for c in df.iso3], df.value.tolist(), _colors(df.iso3), out / "chart.png",
            "World Bank WDI / UN Comtrade", lambda v: f"{v:.0f}%", note=_years_note(df))
    return Article(
        "colombia-fuel-export-dependence", f"Oil and coal make up {col.value:.0f}% of Colombia's goods exports",
        "Colombia is one of Latin America's most fossil-fuel-dependent exporters.",
        ["Colombia", "Energy", "Trade"],
        [f"Fuels accounted for <strong>{col.value:.0f}%</strong> of Colombia's merchandise exports in {int(col.year)}. "
         f"The share peaked at {pk:.0f}% in {pk_y}, during the commodity boom.",
         (f"Only {', '.join(name(c) for c in df.iso3[: list(df.iso3).index('COL')])} rank higher in the region. "
          if df.iso3.iloc[0] != "COL" else
          f"That is the highest share of any Latin American country with recent data, well ahead of "
          f"{name(df.iso3.iloc[1])} ({df.value.iloc[1]:.0f}%). ")
         + ("Venezuela, an oil exporter with no recent figures, is not on the chart. "
            if "VEN" not in set(df.iso3) else "")
         + "That dependence ties public finances, through Ecopetrol dividends and royalties, and the peso to global "
         "energy prices. It is at the centre of the debate over the country's energy transition."],
        [WB], df.assign(country=df.iso3.map(name)))


# ---------------------------------------------------------------- 9. Homicides
def homicides(out: Path) -> Article:
    codes = ["COL", "MEX", "BRA", WB_LAC]
    df = src.worldbank("VC.IHR.PSRC.P5", codes, start=2000)
    series = {c: df[df.iso3 == c].set_index("year").value for c in codes}
    col = series["COL"]
    y0, v0, y1, v1 = int(col.index[0]), col.iloc[0], int(col.index[-1]), col.iloc[-1]
    st.lines(f"Colombia's homicide rate has fallen by {1 - v1 / v0:.0%} since {y0}",
             "Intentional homicides per 100,000 people", series, out / "chart.png", "World Bank WDI / UNODC",
             lambda v: f"{v:.0f}", label_names={c: name(c) for c in codes})
    return Article(
        "colombia-homicide-rate", f"Colombia's homicide rate: {v0:.0f} per 100k in {y0}, {v1:.0f} in {y1}",
        "One of the largest declines in violence anywhere, although rates remain high by world standards.",
        ["Colombia", "Security"],
        [f"Colombia recorded <strong>{v0:.0f} homicides per 100,000 people</strong> in {y0}. By {y1} the rate was "
         f"<strong>{v1:.0f}</strong>, a {1 - v1 / v0:.0%} decline.",
         "The fall came during the Democratic Security years and continued through the 2016 peace deal with the "
         "FARC. More recently it has stalled as armed groups compete for territory and illicit economies.",
         "The global average is around 6 per 100,000, so the regional figures remain very high."],
        [("UNODC via World Bank WDI", "https://data.worldbank.org/indicator/VC.IHR.PSRC.P5")],
        df.assign(country=df.iso3.map(name)))


BUILDERS = [peso, inflation, growth_outlook, gdp_per_capita, unemployment, inequality, remittances,
            fuel_exports, homicides]
