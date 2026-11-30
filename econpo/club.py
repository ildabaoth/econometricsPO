"""Grupo P club content: loads the prototype YAML files and renders the Barómetro charts."""
from __future__ import annotations

from pathlib import Path

import yaml

from . import style as st
from .es import num

CONTENT = Path(__file__).resolve().parent.parent / "content"
NEG = "#DB2023"
ILLUSTRATIVE = "Datos ilustrativos (prototipo)"


def load(name: str) -> dict:
    return yaml.safe_load((CONTENT / f"{name}.yaml").read_text(encoding="utf-8"))


def _signed(v: float) -> str:
    return f"+{num(v)}" if v > 0 else num(v)


def barometro_charts(data: dict, out: Path) -> dict[str, str]:
    """Render the Barómetro charts into `out`; returns {key: filename}."""
    exp = sorted(data["expectativas"].items(), key=lambda kv: kv[1], reverse=True)
    st.hbar("¿Cómo ven los próximos seis meses?",
            f"Balance de expectativas de ventas por sector: % que espera mejorar menos % que espera empeorar. "
            f"{data['trimestre']}, {data['empresas']} empresas socias",
            [k for k, _ in exp], [v for _, v in exp], [st.REGION if v >= 0 else NEG for _, v in exp],
            out / "expectativas.png", "Barómetro Grupo P", _signed, note=ILLUSTRATIVE)
    wor = sorted(data["preocupaciones"].items(), key=lambda kv: kv[1], reverse=True)
    st.hbar("Lo que más preocupa a las empresas",
            "% de empresas que la incluye entre sus tres principales preocupaciones",
            [k for k, _ in wor], [v for _, v in wor], [st.REGION] * len(wor),
            out / "preocupaciones.png", "Barómetro Grupo P", lambda v: f"{num(v)}%", note=ILLUSTRATIVE)
    return {"expectativas": "expectativas.png", "preocupaciones": "preocupaciones.png"}


def benchmark_rows(data: dict) -> list[dict]:
    """Add plotting positions (0-100 scale per indicator) for the HTML benchmark bars."""
    rows = []
    for ind in data["indicadores"]:
        lo = min(ind["p25"], ind["valor"]) - abs(ind["p75"] - ind["p25"]) * 0.4
        hi = max(ind["p75"], ind["valor"]) + abs(ind["p75"] - ind["p25"]) * 0.4
        pos = lambda v: round((v - lo) / (hi - lo) * 100, 1)
        good = (ind["valor"] >= ind["mediana"]) == (ind["mejor"] == "alto")
        rows.append({**ind, "x_val": pos(ind["valor"]), "x_med": pos(ind["mediana"]), "x_p25": pos(ind["p25"]),
                     "x_p75": pos(ind["p75"]), "bueno": good,
                     "fmt_val": f"{num(ind['valor'], 1 if ind['valor'] % 1 else 0)}{ind['unidad']}",
                     "fmt_med": f"{num(ind['mediana'], 1 if ind['mediana'] % 1 else 0)}{ind['unidad']}"})
    return rows
