# Column Lineage + "Why Does This Column Exist" Tool

Parses SQL models into column-level lineage (sqlglot), joins it with Git history into a per-column
change story, answers upstream/downstream impact questions with recursive SQL (DuckDB), and
generates a searchable static HTML catalog.

## Quick start
```bash
pip install -r requirements.txt
python -m pytest -q                                  # 19 tests
python run.py demo                                   # builds a sample project, prints examples, writes site/index.html
python run.py trace raw_orders.amount --down         # what breaks if this column changes?
python run.py trace customer_segments.segment --up   # where does it come from?
python run.py story int_order_revenue.net_revenue    # why does it exist / how did it change?
python run.py docs                                   # regenerate site/index.html
```

## Use on your own project
```bash
python run.py build --repo path/to/repo --models-dir path/to/repo/models --sources path/to/repo/sources.json
```
`sources.json` lists raw tables: `{"raw_orders": {"order_id": "int", "amount": "double"}}`.
Models are `.sql` files (one SELECT each, file name = table name), DuckDB SQL dialect.

## Layout
```
run.py            CLI: demo | build | trace | story | docs
src/parser.py     sqlglot lineage, CTE/alias/SELECT * handling, dependency ordering
src/history.py    GitPython: per-column added/modified/removed events from parsed formulas
src/impact.py     recursive CTEs: upstream and downstream
src/build.py      fills the DuckDB tables
src/docs.py       static HTML catalog + SVG model graph
src/sample.py     sample e-commerce project with 9 commits of history
src/db.py         tables: models, columns, lineage_edges, column_history
tests/            19 pytest tests
```
Full explanation: `docs/PRESENTATION_GUIDE.md`

## Limitations
- One final SELECT per model file; no Jinja/dbt `ref()` macros (plain table names only).
- File renames are not followed in Git history.
- History compares formulas of the final SELECT list, so changes inside a CTE that keep the
  output formula identical are not reported.
- Related tools exist (dbt docs, SQLMesh, OpenLineage); the angle here is lineage + Git story per column.
