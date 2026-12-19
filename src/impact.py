"""Upstream / downstream impact analysis with recursive CTEs in DuckDB."""

UPSTREAM_SQL = """
WITH RECURSIVE walk(model, column_name, depth) AS (
    SELECT $m, $c, 0
    UNION ALL
    SELECT e.up_model, e.up_column, w.depth + 1
    FROM walk w
    JOIN lineage_edges e ON e.model = w.model AND e.column_name = w.column_name
    WHERE w.depth < 25
)
SELECT model, column_name, MIN(depth) AS depth
FROM walk WHERE depth > 0
GROUP BY model, column_name
ORDER BY depth, model, column_name
"""

DOWNSTREAM_SQL = """
WITH RECURSIVE walk(model, column_name, depth) AS (
    SELECT $m, $c, 0
    UNION ALL
    SELECT e.model, e.column_name, w.depth + 1
    FROM walk w
    JOIN lineage_edges e ON e.up_model = w.model AND e.up_column = w.column_name
    WHERE w.depth < 25
)
SELECT model, column_name, MIN(depth) AS depth
FROM walk WHERE depth > 0
GROUP BY model, column_name
ORDER BY depth, model, column_name
"""


def _run(con, sql, model, column):
    return con.execute(sql, {"m": model, "c": column}).fetchall()


def upstream(con, model, column):
    """Everything this column is (transitively) built from: [(model, column, depth)]."""
    return _run(con, UPSTREAM_SQL, model, column)


def downstream(con, model, column):
    """Everything that (transitively) depends on this column: [(model, column, depth)]."""
    return _run(con, DOWNSTREAM_SQL, model, column)


def direct_upstream(con, model, column):
    return con.execute(
        "SELECT up_model, up_column FROM lineage_edges WHERE model=? AND column_name=? ORDER BY 1,2",
        [model, column]).fetchall()


def history(con, model, column):
    return con.execute(
        """SELECT committed_at, commit_hash, author, change_type, message, old_expression, new_expression
           FROM column_history WHERE model=? AND column_name=? ORDER BY committed_at""",
        [model, column]).fetchall()
