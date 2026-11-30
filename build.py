"""Build the static site: fetch data, render charts, write HTML into ./site.

Usage:
    python build.py            # use cached API responses up to 7 days old
    python build.py --refresh  # force re-download of all data
    python build.py --only peso inflation
"""
from __future__ import annotations

import argparse
import shutil
import sys
import traceback
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from econpo import articles, sources

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--only", nargs="*", help="builder function names to run")
    ap.add_argument("--allow-failures", action="store_true",
                    help="exit 0 if some (not all) articles fail, so the rest still deploy")
    args = ap.parse_args()
    sources.REFRESH = args.refresh

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape())
    tmp = SITE / "_tmp"
    built, failed = [], []
    for fn in articles.BUILDERS:
        if args.only and fn.__name__ not in args.only:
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

    if not args.only:  # pages need the full article list
        shutil.copytree(ROOT / "static", SITE / "static", dirs_exist_ok=True)
        for art in built:
            more = [a for a in built if a is not art and set(a.tags) & set(art.tags) - {"Colombia"}][:3]
            more += [a for a in built if a is not art and a not in more][: 3 - len(more)]
            html = env.get_template("article.html").render(a=art, more=more, root="../../")
            (SITE / "a" / art.slug / "index.html").write_text(html, encoding="utf-8")
        tags = sorted({t for a in built for t in a.tags})
        (SITE / "index.html").write_text(env.get_template("index.html").render(articles=built, tags=tags, root=""),
                                         encoding="utf-8")
    print(f"\nBuilt {len(built)} article(s)" + (f", FAILED: {', '.join(failed)}" if failed else ""))
    if failed and args.allow_failures and built:
        print(f"::warning::Articles failed to build: {', '.join(failed)}")
        return 0
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
