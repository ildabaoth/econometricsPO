"""Spanish (Colombia) formatting helpers: 3.498,46 · 5,1% · 28 de noviembre de 2026."""
from __future__ import annotations

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
_ORD_M = ["primer", "segundo", "tercer", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno", "décimo"]
_ORD_F = ["primera", "segunda", "tercera", "cuarta", "quinta", "sexta", "séptima", "octava", "novena", "décima"]


def num(v: float, d: int = 0) -> str:
    """1234567.891 -> '1.234.567,9' (d=1)."""
    s = f"{v:,.{d}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def pct(v: float, d: int = 1) -> str:
    return f"{num(v, d)}%"


def fecha(d) -> str:
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def ordinal(n: int, fem: bool = False) -> str:
    """Ordinal word for 1-10 ('tercer', 'tercera'); '11.º' beyond."""
    words = _ORD_F if fem else _ORD_M
    return words[n - 1] if 1 <= n <= 10 else f"{n}.{'ª' if fem else 'º'}"
