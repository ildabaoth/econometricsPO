"""Build the Grupo P static site into ./site.

Real-data infographics come from econpo/articles.py; club sections (events, forums, members, plans,
Barómetro, benchmarking) come from the prototype YAML files in ./content.

Usage:
    python build.py            # use cached API responses up to 7 days old
    python build.py --refresh  # force re-download of all data
    python build.py --only peso inflation   # re-render just those infographic charts
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import shutil
import sys
import traceback
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from econpo import articles, club, es, radar, sources

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
MESES_CORTOS = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]


def build_infographics(only: list[str] | None) -> tuple[list[articles.Article], list[str]]:
    tmp = SITE / "_tmp"
    built, failed = [], []
    for fn in articles.BUILDERS:
        if only and fn.__name__ not in only:
            continue
        out = tmp / fn.__name__
        out.mkdir(parents=True, exist_ok=True)
        try:
            art = fn(out)
        except Exception:
            failed.append(fn.__name__)
            traceback.print_exc()
            continue
        dest = SITE / "a" / art.slug
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(out), dest)
        art.data.to_csv(dest / "data.csv", index=False)
        built.append(art)
        print(f"  ok  {fn.__name__:18s} -> a/{art.slug}/")
    shutil.rmtree(tmp, ignore_errors=True)
    return built, failed


def make_env() -> Environment:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape())
    env.filters["fecha"] = es.fecha
    env.filters["num"] = es.num
    env.filters["dia"] = lambda d: f"{d.day:02d}"
    env.filters["mes"] = lambda d: MESES_CORTOS[d.month - 1]
    return env


def build_pages(env: Environment, infos: list[articles.Article]) -> tuple[int, list[str]]:
    today = dt.date.today()
    common = {
        "today": es.fecha(today).capitalize(),
        "css_ver": hashlib.sha1((ROOT / "static" / "style.css").read_bytes()).hexdigest()[:8],
    }

    def page(template: str, rel: str, **ctx) -> None:
        path = SITE / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(template).render(root="../" * rel.count("/"), **common, **ctx)
        path.write_text(html, encoding="utf-8")

    socios, eventos, foros, cfg = club.load("socios"), club.load("eventos"), club.load("foros"), club.load("club")
    empresas = {e["slug"]: e for e in socios["empresas"]}
    for h in socios["historias"]:
        h["emp"] = empresas[h["empresa"]]
    cats = {c["slug"]: c for c in foros["categorias"]}
    for t in foros["hilos"]:
        t["cat"] = cats[t["categoria"]]
    eventos_prox = sorted((e for e in eventos["eventos"] if e["fecha"] >= today), key=lambda e: e["fecha"])
    charts = club.barometro_charts(cfg["barometro"], SITE / "barometro")
    bench = club.benchmark_rows(cfg["benchmark"])
    n = 0

    # infographics: listing + one page per article
    tags = sorted({t for a in infos for t in a.tags})
    page("infografias.html", "infografias/index.html", articles=infos, tags=tags, section="infografias")
    for art in infos:
        more = [a for a in infos if a is not art and set(a.tags) & set(art.tags) - {"Colombia"}][:3]
        more += [a for a in infos if a is not art and a not in more][: 3 - len(more)]
        page("article.html", f"a/{art.slug}/index.html", a=art, more=more, section="infografias")
    n += 1 + len(infos)

    page("home.html", "index.html", section="inicio", infos=infos[:3], eventos=eventos_prox[:3],
         hilos=foros["hilos"][:4], historias=socios["historias"][:3], planes=cfg["planes"],
         barometro=cfg["barometro"], charts=charts, pilares=cfg["pilares"], ruta=cfg["ruta"])
    page("barometro.html", "barometro/index.html", section="barometro", b=cfg["barometro"], charts=charts)
    page("benchmarking.html", "benchmarking/index.html", section="benchmarking", bm=cfg["benchmark"], rows=bench)
    page("eventos.html", "eventos/index.html", section="eventos", eventos=eventos_prox,
         tipos=sorted({e["tipo"] for e in eventos_prox}))
    for e in eventos_prox:
        page("evento.html", f"eventos/{e['slug']}/index.html", section="eventos", e=e,
             otros=[x for x in eventos_prox if x is not e][:3])
    page("foros.html", "foros/index.html", section="foros", categorias=foros["categorias"], hilos=foros["hilos"],
         total_hilos=sum(c["hilos"] for c in foros["categorias"]),
         total_mensajes=sum(c["mensajes"] for c in foros["categorias"]))
    for t in foros["hilos"]:
        page("hilo.html", f"foros/{t['slug']}/index.html", section="foros", t=t)
    page("socios.html", "socios/index.html", section="socios", historias=socios["historias"],
         empresas=socios["empresas"], sectores=sorted({e["sector"] for e in socios["empresas"]}),
         sello=cfg["sello"])
    for h in socios["historias"]:
        page("historia.html", f"socios/{h['slug']}/index.html", section="socios", h=h,
             otras=[x for x in socios["historias"] if x is not h])
    page("expertos.html", "expertos/index.html", section="expertos", expertos=cfg["expertos"])
    page("planes.html", "planes/index.html", section="planes", planes=cfg["planes"],
         elegibilidad=cfg["elegibilidad"])
    n += 7 + len(eventos_prox) + len(foros["hilos"]) + len(socios["historias"])

    # Radar: real public data (tenders, credit, prices) + guides
    guias = club.load("guias")["guias"]
    for g in guias:
        page("guia.html", f"radar/guias/{g['slug']}/index.html", section="radar", g=g,
             otras=[o for o in guias if o is not g])
    try:
        r = radar.build(SITE / "radar")
    except Exception:
        traceback.print_exc()
        page("radar_error.html", "radar/index.html", section="radar", guias=guias)
        return n + 1 + len(guias), ["radar"]
    page("radar.html", "radar/index.html", section="radar", r=r, guias=guias)
    for s in r["sectores"]:
        page("radar_sector.html", f"radar/{s['slug']}/index.html", section="radar", s=s,
             actualizado=r["actualizado"], tasa_pyme=r["tasa_pyme"])
    page("oportunidades.html", "radar/oportunidades/index.html", section="radar", sectores=radar.SECTORS,
         deptos=r["deptos"], actualizado=r["actualizado"])
    page("brief.html", "radar/brief/index.html", section="radar", b=r["brief"])
    return n + 3 + len(r["sectores"]) + len(guias), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--only", nargs="*", help="infographic builder function names to run")
    ap.add_argument("--allow-failures", action="store_true",
                    help="exit 0 if some (not all) infographics fail, so the rest still deploy")
    args = ap.parse_args()
    sources.REFRESH = args.refresh

    if not args.only:  # full build starts from a clean folder
        shutil.rmtree(SITE, ignore_errors=True)
    infos, failed = build_infographics(args.only)
    if not args.only:
        shutil.copytree(ROOT / "static", SITE / "static", dirs_exist_ok=True)
        pages, failed_pages = build_pages(make_env(), infos)
        failed += failed_pages
        print(f"\nBuilt {len(infos)} infographic(s) and {pages} page(s)"
              + (f", FAILED: {', '.join(failed)}" if failed else ""))
    if failed and args.allow_failures and infos:
        print(f"::warning::Infographics failed to build: {', '.join(failed)}")
        return 0
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
