"""Command line interface.

  python run.py demo                                   create sample repo, build, show examples, write docs
  python run.py build --repo R --models-dir D --sources S.json
  python run.py trace fct_orders.net_revenue           upstream + downstream
  python run.py trace raw_orders.amount --down         only downstream (impact analysis)
  python run.py story int_order_revenue.net_revenue    Git change story of a column
  python run.py docs                                   regenerate the HTML catalog
"""
import argparse
import os

from src import docs, impact
from src.build import build
from src.db import connect
from src.sample import create_sample_repo

DB = "data/lineage.duckdb"
SAMPLE = "sample_project"


def split(target):
    if "." not in target:
        raise SystemExit("use model.column, e.g. fct_orders.net_revenue")
    return target.split(".", 1)


def print_trace(con, model, col, up=True, down=True):
    if up:
        rows = impact.upstream(con, model, col)
        print(f"\nUPSTREAM of {model}.{col}  (where does it come from?)")
        for m, c, d in rows or []:
            print(f"  hop {d}  {m}.{c}")
        if not rows:
            print("  (nothing: this is a source column)")
    if down:
        rows = impact.downstream(con, model, col)
        print(f"\nDOWNSTREAM of {model}.{col}  (what breaks if it changes?)")
        for m, c, d in rows:
            print(f"  hop {d}  {m}.{c}")
        if rows:
            print(f"  -> {len(rows)} column(s) in {len({m for m, _, _ in rows})} model(s) affected")
        else:
            print("  (nothing depends on it)")


def print_story(con, model, col):
    print(f"\nCHANGE STORY of {model}.{col}")
    rows = impact.history(con, model, col)
    if not rows:
        print("  (no Git history found)")
    for when, sha, author, change, msg, old, new in rows:
        print(f"  {when:%d %b %Y}  {change:<9} {author:<6} \"{msg}\" ({sha})")
        if change == "modified":
            print(f"      {old}\n      -> {new}")


def cmd_build(a):
    con = connect(a.db)
    stats = build(con, a.repo, a.models_dir, a.sources)
    print("built:", stats)


def cmd_demo(a):
    for f in (a.db, a.db + ".wal"):
        if os.path.exists(f):
            os.remove(f)
    create_sample_repo(SAMPLE)
    con = connect(a.db)
    print("built:", build(con, SAMPLE, os.path.join(SAMPLE, "models"), os.path.join(SAMPLE, "sources.json")))
    print_trace(con, "customer_segments", "segment", down=False)
    print_trace(con, "raw_payments", "refunded_amount", up=False)
    print_story(con, "int_order_revenue", "net_revenue")
    print_story(con, "stg_payments", "payment_method")
    print("\nHTML catalog:", docs.generate(con, a.out))


def cmd_trace(a):
    con = connect(a.db, read_only=True)
    m, c = split(a.target)
    print_trace(con, m, c, up=not a.down, down=not a.up)


def cmd_story(a):
    m, c = split(a.target)
    print_story(connect(a.db, read_only=True), m, c)


def cmd_docs(a):
    print("HTML catalog:", docs.generate(connect(a.db, read_only=True), a.out))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, **kw):
        s = sub.add_parser(name)
        s.add_argument("--db", default=DB)
        s.set_defaults(fn=fn)
        return s

    s = add("demo", cmd_demo); s.add_argument("--out", default="site")
    s = add("build", cmd_build)
    s.add_argument("--repo", required=True); s.add_argument("--models-dir", required=True)
    s.add_argument("--sources", required=True)
    s = add("trace", cmd_trace); s.add_argument("target")
    g = s.add_mutually_exclusive_group(); g.add_argument("--up", action="store_true"); g.add_argument("--down", action="store_true")
    s = add("story", cmd_story); s.add_argument("target")
    s = add("docs", cmd_docs); s.add_argument("--out", default="site")
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
