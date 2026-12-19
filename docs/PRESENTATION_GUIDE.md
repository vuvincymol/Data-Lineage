# Presentation Guide: Column Lineage + Change Story Tool

## 1. 30-second pitch
"In most teams nobody knows where a column comes from or what breaks if it changes. I built a CLI
that parses SQL models with sqlglot into column-level lineage, joins that with Git history to tell
each column's change story, answers upstream and downstream impact questions using recursive SQL in
DuckDB, and generates a searchable HTML catalog. It is tested with 19 pytest tests on a sample
project with a real Git history."

## 2. The problem
Someone asks: "Where does `customer_segments.segment` come from?" or "If I change `raw_payments.refunded_amount`,
what breaks?" Today the answer is hours of reading SQL files and old commits. Docs go stale because
nobody maintains them. This tool builds the docs from the code itself, so they cannot go stale.

## 3. The four questions it answers
1. Formula: how is this column computed?
2. Upstream: which raw columns does it depend on?
3. Downstream (impact): which columns and models break if it changes?
4. History: who added or changed it, when, and why (commit message)?

## 4. Data flow
```
SQL model files ---> parser.py (sqlglot AST) ---> columns + lineage_edges
Git history     ---> history.py (GitPython)  ---> column_history
                                   |
                              DuckDB (4 tables)
                                   |
        impact.py (recursive CTEs)   docs.py (HTML catalog)   run.py (CLI)
```

## 5. The four tables
- models: every table/model, kind = source or model, file path
- columns: every column with its formula (the SELECT expression)
- lineage_edges: "model.column is built from up_model.up_column" (one hop only)
- column_history: one row per added / modified / removed event with author, date, message,
  old and new formula

Key idea: store only ONE-HOP edges. Multi-hop lineage is computed on demand with recursion.

## 6. Modules: what to say

**parser.py**
- Uses sqlglot to build an AST. No regex on SQL.
- `qualify()` expands `SELECT *` and resolves which table each column belongs to.
- `lineage()` traces an output column back through CTEs, subqueries, aliases and joins to the
  tables it directly reads (the leaves of the lineage tree).
- Models are processed in dependency order: a model is parsed once every table it reads is known
  (raw sources or earlier models). If something is missing or circular, it raises a clear error.

**history.py**
- For each model file, walks the commits that touched it, oldest first.
- Parses the file as it was in each commit and compares the SELECT lists of consecutive versions:
  new column = added, gone = removed, same column with a different parsed formula = modified.
- Compares parsed formulas, not text diffs, so reformatting is not counted as a change.
- A rename shows as removed + added (Git does not know about column renames).

**impact.py: the recursive CTE (your best interview topic)**
```sql
WITH RECURSIVE walk(model, column_name, depth) AS (
    SELECT $m, $c, 0                              -- anchor: the starting column
    UNION ALL
    SELECT e.model, e.column_name, w.depth + 1    -- recursive step: who depends on the previous row
    FROM walk w JOIN lineage_edges e
      ON e.up_model = w.model AND e.up_column = w.column_name
    WHERE w.depth < 25                            -- safety limit against cycles
)
SELECT model, column_name, MIN(depth) FROM walk WHERE depth > 0 GROUP BY 1, 2
```
Anchor row starts at the column; each recursion adds the next hop; MIN(depth) gives the shortest
distance when several paths reach the same column. Upstream is the same query with the join
reversed.

**docs.py:** one self-contained HTML file (no external assets): SVG model graph, live search box,
and per column: formula, built-from, impact list, change story.

**sample.py:** builds a 9-model e-commerce project with 9 commits by 3 authors, including a
formula change ("Exclude refunds from net revenue"), a type cast and a column rename.

## 7. Live demo script (3 minutes)
```bash
python run.py demo
python run.py trace raw_payments.refunded_amount --down
python run.py story int_order_revenue.net_revenue
open site/index.html          # search "net_revenue", expand it
```
Story to tell: "If finance changes how refunds are stored, this shows 8 columns in 7 models are
affected, ending at the monthly revenue report and customer segments." Then the history: net_revenue
started as `amount - discount` and was changed on 14 May by Arun to `net_paid`, with the reason.

## 8. Likely questions and answers
**Why recursive CTEs?** Lineage is a graph and depth is unknown; recursion walks it in pure SQL.
**Why store one-hop edges?** Small, always correct, and any depth is derived at query time.
**Why sqlglot, not regex?** SQL has CTEs, aliases, joins and `*`; only an AST handles them reliably.
**How do you handle SELECT *?** qualify() expands it using the known schemas of upstream tables.
**Isn't this dbt docs?** dbt docs, SQLMesh and OpenLineage already give lineage. My addition is
joining column lineage with Git history into a per-column change story. I did not claim nothing
similar exists.
**Limitations?** One final SELECT per file, no dbt `ref()`/Jinja, file renames not followed,
changes hidden inside a CTE that keep the output formula identical are not reported.
**How would it scale?** Run in CI on each PR to show impact in the review, store results in a
warehouse, support dbt manifest, parse PR descriptions via the Git host API.
**How did you test it?** 19 tests: lineage through CTEs/aliases/stars, dependency ordering, error
on unknown tables, recursive impact and hop distance, Git events including renames, and the HTML.

## 9. Glossary
- Lineage: how data flows from sources to outputs
- Column-level lineage: lineage tracked per column, not per table
- AST: abstract syntax tree, the parsed structure of SQL
- CTE: `WITH x AS (...)` block; recursive CTE: one that refers to itself
- Impact analysis: finding everything affected by a change
- Upstream / downstream: toward the sources / toward the reports

## 10. Before you present
1. `pip install -r requirements.txt`; `python -m pytest -q` shows 19 passed
2. `python run.py demo` works and `site/index.html` opens
3. Practice the three demo commands and the recursive CTE explanation out loud
4. I could not open the HTML in a browser from my sandbox, so look at it once yourself
