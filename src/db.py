"""DuckDB tables. Everything the tool knows lives in these four tables.

  models          one row per table/model (kind = 'source' or 'model')
  columns         one row per column, with its formula (the SELECT expression)
  lineage_edges   "model.column  is built from  up_model.up_column"  (direct, one hop)
  column_history  one row per column change found in Git (added / modified / removed)
"""
import os
import duckdb

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS models (
        model VARCHAR PRIMARY KEY,
        kind  VARCHAR,
        path  VARCHAR
    )""",
    """CREATE TABLE IF NOT EXISTS columns (
        model       VARCHAR,
        column_name VARCHAR,
        expression  VARCHAR,
        PRIMARY KEY (model, column_name)
    )""",
    """CREATE TABLE IF NOT EXISTS lineage_edges (
        model       VARCHAR,
        column_name VARCHAR,
        up_model    VARCHAR,
        up_column   VARCHAR
    )""",
    """CREATE TABLE IF NOT EXISTS column_history (
        model          VARCHAR,
        column_name    VARCHAR,
        commit_hash    VARCHAR,
        author         VARCHAR,
        committed_at   TIMESTAMP,
        message        VARCHAR,
        change_type    VARCHAR,
        old_expression VARCHAR,
        new_expression VARCHAR
    )""",
]


def connect(path=":memory:", read_only=False):
    if path != ":memory:" and not read_only:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    con = duckdb.connect(path, read_only=read_only)
    if not read_only:
        for stmt in SCHEMA:
            con.execute(stmt)
    return con


def reset(con):
    for t in ("column_history", "lineage_edges", "columns", "models"):
        con.execute(f"DELETE FROM {t}")
