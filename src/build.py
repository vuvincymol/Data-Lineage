"""Glue: parse models + read Git history -> fill the DuckDB tables."""
import json
import os

from .db import reset
from .history import column_history
from .parser import build_lineage, load_models


def build(con, repo_path, models_dir, sources_file):
    with open(sources_file, encoding="utf-8") as f:
        sources = json.load(f)

    found = load_models(models_dir)                       # {name: (path, sql)}
    columns, edges, order = build_lineage({n: s for n, (_, s) in found.items()}, sources)

    reset(con)
    for t, cols in sources.items():
        con.execute("INSERT INTO models VALUES (?,?,?)", [t, "source", None])
        for c in cols:
            con.execute("INSERT INTO columns VALUES (?,?,?)", [t, c, None])

    rel = {n: os.path.relpath(p, repo_path).replace(os.sep, "/") for n, (p, _) in found.items()}
    for n in order:
        con.execute("INSERT INTO models VALUES (?,?,?)", [n, "model", rel[n]])
    con.executemany("INSERT INTO columns VALUES (?,?,?)", columns)
    con.executemany("INSERT INTO lineage_edges VALUES (?,?,?,?)", edges)

    hist = column_history(repo_path, rel)
    con.executemany("INSERT INTO column_history VALUES (?,?,?,?,?,?,?,?,?)", hist)
    return {"models": len(order), "columns": len(columns), "edges": len(edges), "history_events": len(hist)}
