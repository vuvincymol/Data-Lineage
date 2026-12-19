"""Column-level lineage from SQL, using sqlglot's AST (no regex on SQL).

For every model we:
  1. work out its output columns (expanding SELECT * using known schemas),
  2. trace each output column back through CTEs / subqueries / joins to the
     tables it directly reads (sqlglot.lineage),
  3. record one edge per (output column -> upstream table.column).

Models are processed in dependency order so a model can read other models.
"""
import os

import sqlglot
from sqlglot import exp
from sqlglot.lineage import lineage
from sqlglot.optimizer.qualify import qualify

DIALECT = "duckdb"


def load_models(models_dir):
    """Return {model_name: (relative_path, sql)} for every .sql file under models_dir."""
    models = {}
    for root, _, files in os.walk(models_dir):
        for f in sorted(files):
            if f.endswith(".sql"):
                full = os.path.join(root, f)
                with open(full, encoding="utf-8") as fh:
                    models[os.path.splitext(f)[0]] = (full, fh.read())
    return models


def _needed_tables(tree):
    ctes = {c.alias for c in tree.find_all(exp.CTE)}
    return {t.name for t in tree.find_all(exp.Table)} - ctes


def _is_star(sel):
    return isinstance(sel, exp.Star) or (isinstance(sel, exp.Column) and isinstance(sel.this, exp.Star))


def select_expressions(sql):
    """{output_column: formula_text} for the final SELECT of a SQL string (no schema needed)."""
    tree = sqlglot.parse_one(sql, dialect=DIALECT)
    out = {}
    for s in tree.selects:
        if _is_star(s):
            continue
        body = s.this if isinstance(s, exp.Alias) else s
        out[s.alias_or_name] = body.sql(dialect=DIALECT)
    return out


def build_lineage(models, sources):
    """models: {name: sql}. sources: {table: {column: type}}.

    Returns (columns, edges, order):
      columns = [(model, column, expression)]
      edges   = [(model, column, up_model, up_column)]
      order   = model names in dependency order
    """
    schema = {t: dict(cols) for t, cols in sources.items()}
    pending = dict(models)
    columns, edges, order = [], set(), []

    while pending:
        progressed = False
        for name, sql in list(pending.items()):
            tree = sqlglot.parse_one(sql, dialect=DIALECT)
            if not _needed_tables(tree) <= set(schema):
                continue
            qualified = qualify(tree.copy(), schema=schema, dialect=DIALECT)
            out_cols = [s.alias_or_name for s in qualified.selects]
            formulas = select_expressions(sql)

            for col in out_cols:
                columns.append((name, col, formulas.get(col, "SELECT * passthrough")))
                node = lineage(col, sql, schema=schema, dialect=DIALECT)
                for leaf in node.walk():
                    if not leaf.downstream and isinstance(leaf.source, exp.Table):
                        edges.add((name, col, leaf.source.name, leaf.name.split(".")[-1]))

            schema[name] = {c: "unknown" for c in out_cols}
            order.append(name)
            del pending[name]
            progressed = True

        if not progressed:
            problems = {n: sorted(_needed_tables(sqlglot.parse_one(s, dialect=DIALECT)) - set(schema))
                        for n, s in pending.items()}
            raise ValueError(f"Unknown tables or circular dependency: {problems}")

    return columns, sorted(edges), order
