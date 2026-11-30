"""Article definitions (Spanish). Each builder fetches public data, renders a chart and writes data-driven copy."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import es
from . import sources as src
from . import style as st
from .countries import LATAM_CODES, PEERS, WB_LAC, name
from .es import fecha, num, ordinal, pct

WB = ("Banco Mundial, Indicadores del Desarrollo Mundial", "https://datos.bancomundial.org")
IMF = ("FMI, Perspectivas de la Economía Mundial (DataMapper)", "https://www.imf.org/external/datamapper")
SFC = ("Superintendencia Financiera de Colombia, vía datos.gov.co", "https://www.datos.gov.co/d/32sa-8pi3")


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
    updated: str = field(default_factory=lambda: fecha(dt.date.today()))


def _colors(codes):
    return [st.HIGHLIGHT if c == "COL" else st.REGION if c == WB_LAC else st.NEUTRAL for c in codes]


def _rank(df: pd.DataFrame, code="COL", ascending=False) -> int:
    d = df[df.iso3.isin(LATAM_CODES)].sort_values("value", ascending=ascending).reset_index(drop=True)
    return int(d.index[d.iso3 == code][0]) + 1


def _years_note(df: pd.DataFrame) -> str | None:
    ys = sorted(df.year.unique())
    return None if len(ys) == 1 else f"Último año disponible por país, {ys[0]}–{ys[-1]}"


def _with_names(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(pais=df.iso3.map(name))


# ---------------------------------------------------------------- 0. Crédito para pymes
SIZES = {"Gran empresa": "GRA", "Mediana empresa": "MED", "Pequeña empresa": "PEQ", "Microempresa": "MIC"}
SIZE_NAMES = {"GRA": "Grande", "MED": "Mediana", "PEQ": "Pequeña", "MIC": "Micro"}


def sme_credit(out: Path) -> Article:
    df = src.colombia_credit_rates("2024-01-01")
    df = df[df["size"].isin(SIZES)].assign(code=lambda x: x["size"].map(SIZES))
    df["rx"] = df.rate * df.amount

    def rolling(code: str) -> pd.Series:  # 3-month rate weighted by amount lent, smooths the small segments
        d = df[df.code == code].set_index("month")
        return (d.rx.rolling(3).sum() / d.amount.rolling(3).sum()).dropna()

    series = {c: rolling(c) for c in ("GRA", "MIC", "MED", "PEQ")}
    last = df.month.max()
    win = df[df.month > last - pd.DateOffset(months=3)]
    pyme = win[win.code.isin(["PEQ", "MED"])]
    big = win[win.code == "GRA"]
    pyme_rate = pyme.rx.sum() / pyme.amount.sum()
    big_rate = big.rx.sum() / big.amount.sum()
    gap = pyme_rate - big_rate
    low_month = series["PEQ"].idxmin()
    mes = f"{es.MESES[last.month - 1]} de {last.year}"
    title = (f"Las pymes pagan {num(gap, 1)} puntos más que las grandes empresas por un crédito" if gap > 0.05
             else "Las pymes y las grandes empresas pagan tasas similares por un crédito")
    st.lines(title, "Tasa efectiva anual del crédito comercial ordinario, según el tamaño de la empresa "
             "(promedio de 3 meses ponderado por monto)", series, out / "chart.png",
             "Superfinanciera (datos.gov.co)", lambda v: pct(v), label_names=SIZE_NAMES, highlight="PEQ",
             tick_fmt=lambda v: pct(v, 0))
    return Article(
        "costo-credito-pymes", title,
        "Cuánto cuesta un crédito para una empresa según su tamaño, con los datos de todos los desembolsos "
        "reportados a la Superintendencia Financiera.",
        ["Colombia", "Pymes", "Financiación"],
        [f"En los tres meses hasta {mes}, las pequeñas y medianas empresas pagaron en promedio "
         f"<strong>{pct(pyme_rate)}</strong> efectivo anual por sus créditos comerciales ordinarios, frente a "
         f"{pct(big_rate)} de las grandes empresas.",
         (f"En términos prácticos: en un crédito de 100 millones de pesos a un año, esa diferencia equivale a "
          f"cerca de <strong>{num(gap, 1)} millones de pesos</strong> más en intereses para una pyme. "
          if gap > 0.05 else "")
         + f"La tasa para las pequeñas empresas tocó su punto más bajo en {es.MESES[low_month.month - 1]} de "
         f"{low_month.year} y desde entonces ha vuelto a subir.",
         "Los datos vienen del reporte de tasas y desembolsos de los bancos a la Superintendencia Financiera, "
         "publicado en datos.gov.co. Las tasas son promedios ponderados por el monto desembolsado; las de las "
         "microempresas son más volátiles porque reciben pocos créditos de este tipo."],
        [("Superintendencia Financiera de Colombia, vía datos.gov.co", "https://www.datos.gov.co/d/w9zh-vetq")],
        df[["month", "size", "rate", "amount"]].rename(
            columns={"month": "mes", "size": "tamano_empresa", "rate": "tasa_efectiva_anual",
                     "amount": "monto_desembolsado_pesos"}))


# ---------------------------------------------------------------- 1. Dólar / TRM
def peso(out: Path) -> Article:
    d = src.colombia_trm()
    d = d[d.date >= "2010-01-01"].set_index("date").value
    last_date, last = d.index[-1], d.iloc[-1]
    weekly = d.resample("W").mean().dropna()
    weekly = pd.concat([weekly[weekly.index < last_date], pd.Series([last], index=[last_date])])  # end on latest TRM
    yr_ago = d[: last_date - pd.DateOffset(years=1)].iloc[-1]
    peak_date, peak = d.idxmax(), d.max()
    v2014 = d[:"2014-06-30"].iloc[-1]
    st.lines(f"Un dólar cuesta {num(last)} pesos",
             f"Tasa Representativa del Mercado (TRM), promedio semanal; último dato: {fecha(last_date)}",
             {"COL": weekly}, out / "chart.png", "Superfinanciera (datos.gov.co)", lambda v: num(v),
             label_names={"COL": "TRM"})
    chg = last / yr_ago - 1
    return Article(
        "dolar-trm-peso-colombiano", f"El dólar, a {num(last)} pesos",
        f"El peso colombiano está {'más débil' if chg > 0 else 'más fuerte'} que hace un año. Esta es la "
        "perspectiva de largo plazo.",
        ["Colombia", "Dólar", "Mercados"],
        [f"La TRM se ubicó en <strong>{num(last, 2)} pesos por dólar</strong> el {fecha(last_date)}, "
         f"{pct(abs(chg) * 100)} {'por encima' if chg > 0 else 'por debajo'} de su nivel de hace un año "
         f"({num(yr_ago)}). Un número más alto significa un peso más débil.",
         f"El nivel más alto desde 2010 fue de <strong>{num(peak)} pesos</strong>, el {fecha(peak_date)}. A mediados "
         f"de 2014, antes del desplome del precio del petróleo, un dólar costaba cerca de {num(v2014)} pesos.",
         "Como el petróleo y el carbón son los principales productos de exportación de Colombia, el peso tiende a "
         "moverse con los precios de las materias primas, con las tasas de interés de Estados Unidos y con el riesgo "
         "político local."],
        [SFC], d.rename("cop_por_usd").reset_index().rename(columns={"date": "fecha"}))


# ---------------------------------------------------------------- 2. Inflación
def inflation(out: Path) -> Article:
    codes = [c for c in PEERS if c != "ARG"]
    df = src.worldbank("FP.CPI.TOTL.ZG", codes, start=2010)
    series = {c: df[df.iso3 == c].set_index("year").value for c in codes}
    col = series["COL"]
    peak_y, peak = int(col.idxmax()), col.max()
    last_y, last = int(col.index[-1]), col.iloc[-1]
    st.lines(f"Inflación en Colombia: {pct(peak, 0)} en el pico, {pct(last)} en {last_y}",
             "Inflación al consumidor, variación anual (%)", series, out / "chart.png", "Banco Mundial (WDI)",
             lambda v: pct(v), label_names={c: name(c) for c in codes},
             note="Se excluye a Argentina (fuera de escala)", tick_fmt=lambda v: pct(v, 0))
    others = {c: s.iloc[-1] for c, s in series.items() if c != "COL" and not s.empty}
    hi_c = max(others, key=others.get)
    return Article(
        "inflacion-colombia-vs-region", f"La inflación en Colombia pasó de {pct(peak, 0)} a {pct(last)}",
        "El choque de precios pospandemia golpeó a todas las grandes economías de la región. Así se compara "
        "Colombia.",
        ["Colombia", "Inflación", "Política monetaria"],
        [f"Los precios al consumidor en Colombia subieron <strong>{pct(peak)}</strong> en {peak_y}, la tasa anual más "
         f"alta desde al menos 2010. Para {last_y}, la inflación había bajado a <strong>{pct(last)}</strong>.",
         f"Entre las grandes economías de la región (sin contar a Argentina, cuyas tasas de tres dígitos aplanarían el "
         f"gráfico), {name(hi_c)} registró la lectura más reciente más alta, con {pct(others[hi_c])}.",
         "El Banco de la República tiene una meta de inflación de 3%. La distancia entre el último dato y esa meta es "
         "la que guía sus decisiones sobre las tasas de interés."],
        [WB], _with_names(df))


# ---------------------------------------------------------------- 3. Proyección del FMI
def growth_outlook(out: Path) -> Article:
    year = dt.date.today().year
    df = src.imf("NGDP_RPCH", LATAM_CODES)
    d = df[df.year == year].sort_values("value", ascending=False)
    col = d[d.iso3 == "COL"].iloc[0]
    med = d.value.median()
    nxt = df[(df.iso3 == "COL") & (df.year == year + 1)].value
    rank = _rank(d)
    title = f"El FMI prevé que Colombia crezca {pct(col.value)} en {year}"
    st.hbar(title, f"Crecimiento del PIB real, % ({year}, estimación del FMI)", [name(c) for c in d.iso3],
            d.value.tolist(), _colors(d.iso3), out / "chart.png", "FMI, Perspectivas de la Economía Mundial",
            lambda v: pct(v), ref_value=med, ref_label=f"Mediana {pct(med)}", note="Estimaciones y proyecciones",
            tick_fmt=lambda v: pct(v, 0))
    return Article(
        "fmi-crecimiento-america-latina", title,
        f"Colombia ocupa el puesto {rank} entre {len(d)} economías latinoamericanas en las proyecciones de "
        "crecimiento del FMI.",
        ["Colombia", "América Latina", "Crecimiento", "FMI"],
        [f"Las Perspectivas de la Economía Mundial del FMI sitúan el crecimiento del PIB real de Colombia en "
         f"<strong>{pct(col.value)}</strong> en {year}, frente a una mediana regional de {pct(med)}."
         + (f" Para {year + 1} proyecta {pct(nxt.iloc[0])}." if len(nxt) else ""),
         f"{name(d.iso3.iloc[0])} encabeza la tabla con {pct(d.value.iloc[0])}; {name(d.iso3.iloc[-1])} la cierra con "
         f"{pct(d.value.iloc[-1])}.",
         "Son estimaciones y proyecciones que el FMI publica en abril y octubre, y que revisa a medida que llegan "
         "nuevos datos."],
        [IMF], _with_names(d))


# ---------------------------------------------------------------- 4. PIB per cápita
def gdp_per_capita(out: Path) -> Article:
    df = src.worldbank_latest("NY.GDP.PCAP.PP.CD", LATAM_CODES + [WB_LAC])
    lac = df[df.iso3 == WB_LAC].iloc[0]
    d = df[df.iso3 != WB_LAC].sort_values("value", ascending=False)
    col = d[d.iso3 == "COL"].iloc[0]
    rank, n = _rank(d), len(d)
    top = d.iloc[0]
    k = lambda v: f"${num(v / 1000)} mil"
    st.hbar(f"Colombia ocupa el puesto {rank} de {n} en ingreso por persona",
            f"PIB per cápita, PPA (dólares internacionales corrientes), {int(col.year)}",
            [name(c) for c in d.iso3], d.value.tolist(), _colors(d.iso3), out / "chart.png",
            "Banco Mundial (WDI)", k, note=_years_note(d), ref_value=lac.value,
            ref_label=f"América Latina {k(lac.value)}")
    gap = col.value / lac.value - 1
    return Article(
        "colombia-ingreso-por-persona", f"Colombia, en el puesto {rank} de América Latina en ingreso por persona",
        f"Ajustado por precios locales, el colombiano promedio produce {'más' if gap > 0 else 'menos'} que el "
        "promedio regional, y mucho menos que los líderes de la región.",
        ["Colombia", "América Latina", "Crecimiento"],
        [f"Medido en paridad de poder adquisitivo (PPA), el PIB per cápita de Colombia fue de "
         f"<strong>${num(col.value)}</strong> en {int(col.year)}, {pct(abs(gap) * 100, 0)} "
         f"{'por encima' if gap > 0 else 'por debajo'} del promedio de América Latina y el Caribe "
         f"(${num(lac.value)}).",
         f"{name(top.iso3)} lidera la región con ${num(top.value)}, cerca de "
         f"<strong>{num(top.value / col.value, 1)} veces</strong> el nivel de Colombia. Las cifras en PPA corrigen "
         "el hecho de que un dólar alcanza para más cortes de pelo, arriendo y comida en Bogotá que en Ciudad de "
         "Panamá o Santiago, por lo que sirven mejor para comparar niveles de vida.",
         "Es una medida de producción, no del ingreso que llega al bolsillo de un trabajador: no dice nada sobre cómo "
         "se distribuye esa producción (vea nuestro gráfico sobre desigualdad)."],
        [WB], _with_names(d)[["iso3", "pais", "year", "value"]])


# ---------------------------------------------------------------- 5. Desempleo
def unemployment(out: Path) -> Article:
    df = src.worldbank("SL.UEM.TOTL.ZS", LATAM_CODES, start=2019)
    base = df[df.year == 2019].set_index("iso3").value
    latest = df.sort_values("year").groupby("iso3").tail(1).set_index("iso3")
    d = latest.join(base.rename("v2019")).dropna().sort_values("value", ascending=False)
    ly = int(d.year.max())
    rank = list(d.index).index("COL") + 1
    chart_title = ("Colombia tiene el desempleo más alto de América Latina" if rank == 1 else
                   f"Colombia tiene el {ordinal(rank)} desempleo más alto de la región")
    st.dumbbell(chart_title, "Desempleo, % de la fuerza laboral (estimación modelada de la OIT)",
                [name(c) for c in d.index], d.v2019.tolist(), d.value.tolist(), _colors(d.index), out / "chart.png",
                "Banco Mundial (WDI) / OIT", lambda v: pct(v), "2019", str(ly), tick_fmt=lambda v: pct(v, 0))
    col = d.loc["COL"]
    return Article(
        "desempleo-america-latina",
        ("Colombia tiene la tasa de desempleo más alta de América Latina" if rank == 1 else
         f"Colombia tiene la {ordinal(rank, fem=True)} tasa de desempleo más alta de América Latina"),
        "Los mercados laborales se recuperaron de la pandemia, pero no por igual.",
        ["Colombia", "América Latina", "Empleo"],
        [f"Se estima que <strong>{pct(col.value)}</strong> de la fuerza laboral de Colombia estaba desempleada en "
         f"{ly}, frente a {pct(col.v2019)} en 2019, el año previo a la pandemia.",
         f"{name(d.index[0])} tiene la tasa más alta del gráfico ({pct(d.value.iloc[0])}); {name(d.index[-1])}, la "
         f"más baja ({pct(d.value.iloc[-1])}). Las tasas bajas suelen reflejar grandes sectores informales más que "
         "mercados laborales sólidos: quien no puede darse el lujo de estar desempleado acepta el trabajo que "
         "encuentre.",
         "Son estimaciones modeladas de la OIT, que hacen comparables a los países. Las cifras mensuales del DANE "
         "para Colombia pueden diferir."],
        [WB], d.reset_index().pipe(_with_names))


# ---------------------------------------------------------------- 6. Remesas
def remittances(out: Path) -> Article:
    df = src.worldbank_latest("BX.TRF.PWKR.DT.GD.ZS", LATAM_CODES).sort_values("value", ascending=False)
    usd = src.worldbank("BX.TRF.PWKR.CD.DT", ["COL"], start=2010).set_index("year").value
    col = df[df.iso3 == "COL"].iloc[0]
    st.hbar("Remesas: un salvavidas para Centroamérica", "Remesas personales recibidas, % del PIB",
            [name(c) for c in df.iso3], df.value.tolist(), _colors(df.iso3), out / "chart.png",
            "Banco Mundial (WDI)", lambda v: pct(v), note=_years_note(df), tick_fmt=lambda v: pct(v, 0))
    y1, y0 = int(usd.index[-1]), max(int(usd.index[-1]) - 5, int(usd.index[0]))
    return Article(
        "remesas-america-latina", "Remesas: cuánto depende América Latina del dinero que envían sus migrantes",
        "En algunas economías centroamericanas, el dinero de los trabajadores en el exterior supera la cuarta parte "
        "del PIB. En Colombia la proporción es menor, pero el monto en dólares crece rápido.",
        ["Colombia", "América Latina", "Migración"],
        [f"{name(df.iso3.iloc[0])} recibió remesas equivalentes al <strong>{pct(df.value.iloc[0])} del PIB</strong>, la "
         f"cifra más alta de la región. En Colombia la proporción fue de {pct(col.value)} ({int(col.year)}).",
         f"En dólares, Colombia recibió <strong>US${num(usd.iloc[-1] / 1e6)} millones</strong> en {y1}, frente a "
         f"US${num(usd[y0] / 1e6)} millones en {y0}. El dinero proviene principalmente de colombianos en Estados "
         "Unidos y España."],
        [WB], _with_names(df))


# ---------------------------------------------------------------- 7. Desigualdad
def inequality(out: Path) -> Article:
    df = src.worldbank_latest("SI.POV.GINI", LATAM_CODES, min_year=2014).sort_values("value", ascending=False)
    rank, n = _rank(df), len(df)
    col = df[df.iso3 == "COL"].iloc[0]
    title = ("Colombia es el país más desigual de América Latina" if rank == 1 else
             f"Colombia es el {ordinal(rank)} país más desigual de América Latina")
    st.hbar(title, "Índice de Gini (0 = igualdad perfecta; 100 = una persona lo tiene todo)",
            [name(c) for c in df.iso3], df.value.tolist(), _colors(df.iso3), out / "chart.png",
            "Banco Mundial (PIP)", lambda v: num(v, 1), tick_fmt=lambda v: num(v), note=_years_note(df),
            xlim=(0, 70))
    return Article(
        "desigualdad-gini-colombia", title,
        "América Latina es la región más desigual del mundo después del sur de África, y Colombia está en la parte "
        "alta de la tabla.",
        ["Colombia", "América Latina", "Desigualdad"],
        [f"El índice de Gini de Colombia fue de <strong>{num(col.value, 1)}</strong> en {int(col.year)}, el puesto "
         f"{rank} entre {n} países latinoamericanos con datos recientes. {name(df.iso3.iloc[-1])} es el más "
         f"igualitario, con {num(df.value.iloc[-1], 1)}.",
         "Como referencia, la mayoría de los países de Europa occidental marcan entre 25 y 35. Los índices de Gini se "
         "calculan con encuestas de hogares, por lo que los años varían entre países y las cifras no son "
         "perfectamente comparables."],
        [("Banco Mundial, Plataforma de Pobreza y Desigualdad", "https://pip.worldbank.org")], _with_names(df))


# ---------------------------------------------------------------- 8. Dependencia de los combustibles
def fuel_exports(out: Path) -> Article:
    df = src.worldbank_latest("TX.VAL.FUEL.ZS.UN", LATAM_CODES).sort_values("value", ascending=False)
    col = df[df.iso3 == "COL"].iloc[0]
    hist = src.worldbank("TX.VAL.FUEL.ZS.UN", ["COL"], start=2000).set_index("year").value
    pk_y, pk = int(hist.idxmax()), hist.max()
    st.hbar(f"Los combustibles son el {pct(col.value, 0)} de las exportaciones de bienes de Colombia",
            "Exportaciones de combustibles (petróleo, gas, carbón), % de las exportaciones de mercancías",
            [name(c) for c in df.iso3], df.value.tolist(), _colors(df.iso3), out / "chart.png",
            "Banco Mundial (WDI) / UN Comtrade", lambda v: pct(v, 0), note=_years_note(df))
    first = df.iso3.iloc[0] == "COL"
    ahead = [name(c) for c in df.iso3[: list(df.iso3).index("COL")]]
    return Article(
        "colombia-dependencia-combustibles",
        f"Petróleo y carbón: {pct(col.value, 0)} de las exportaciones de bienes de Colombia",
        "Colombia es uno de los exportadores latinoamericanos más dependientes de los combustibles fósiles.",
        ["Colombia", "Energía", "Comercio"],
        [f"Los combustibles representaron el <strong>{pct(col.value, 0)}</strong> de las exportaciones de mercancías "
         f"de Colombia en {int(col.year)}. La participación llegó a su máximo, {pct(pk, 0)}, en {pk_y}.",
         (f"Es la proporción más alta entre los países latinoamericanos con datos recientes, por encima de "
          f"{name(df.iso3.iloc[1])} ({pct(df.value.iloc[1], 0)}). " if first else
          f"Solo {', '.join(ahead)} {'supera' if len(ahead) == 1 else 'superan'} esa proporción en la región. ")
         + ("Venezuela, exportador petrolero sin cifras recientes, no aparece en el gráfico. "
            if "VEN" not in set(df.iso3) else "")
         + "Esa dependencia ata las finanzas públicas (a través de los dividendos de Ecopetrol y las regalías) y al "
         "peso a los precios internacionales de la energía, y está en el centro del debate sobre la transición "
         "energética del país."],
        [WB], _with_names(df))


# ---------------------------------------------------------------- 9. Homicidios
def homicides(out: Path) -> Article:
    codes = ["COL", "MEX", "BRA", WB_LAC]
    df = src.worldbank("VC.IHR.PSRC.P5", codes, start=2000)
    series = {c: df[df.iso3 == c].set_index("year").value for c in codes}
    col = series["COL"]
    y0, v0, y1, v1 = int(col.index[0]), col.iloc[0], int(col.index[-1]), col.iloc[-1]
    drop = pct((1 - v1 / v0) * 100, 0)
    st.lines(f"La tasa de homicidios de Colombia ha caído {drop} desde {y0}",
             "Homicidios intencionales por cada 100.000 habitantes", series, out / "chart.png",
             "Banco Mundial (WDI) / UNODC", lambda v: num(v), label_names={c: name(c) for c in codes})
    return Article(
        "tasa-homicidios-colombia",
        f"Homicidios en Colombia: de {num(v0)} por cada 100.000 habitantes en {y0} a {num(v1)} en {y1}",
        "Una de las mayores caídas de la violencia en el mundo, aunque las tasas siguen siendo altas para los "
        "estándares internacionales.",
        ["Colombia", "Seguridad"],
        [f"Colombia registró <strong>{num(v0)} homicidios por cada 100.000 habitantes</strong> en {y0}. Para {y1}, la "
         f"tasa era de <strong>{num(v1)}</strong>, una caída de {drop}.",
         "La reducción se dio durante los años de la Seguridad Democrática y continuó con el acuerdo de paz de 2016 "
         "con las FARC. Más recientemente se ha estancado, mientras grupos armados se disputan territorios y "
         "economías ilícitas.",
         "El promedio mundial ronda los 6 homicidios por cada 100.000 habitantes, de modo que las cifras regionales "
         "siguen siendo muy altas."],
        [("UNODC, vía Banco Mundial (WDI)", "https://datos.bancomundial.org/indicator/VC.IHR.PSRC.P5")],
        _with_names(df))


BUILDERS = [sme_credit, peso, inflation, growth_outlook, gdp_per_capita, unemployment, inequality, remittances,
            fuel_exports, homicides]
