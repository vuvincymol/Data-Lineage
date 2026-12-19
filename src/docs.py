"""Generate a self-contained static HTML catalog: model DAG + searchable column docs."""
import html
import os

from . import impact

CSS = """
:root{--bg:#fff;--fg:#1f2328;--mut:#656d76;--card:#f6f8fa;--bd:#d0d7de;--acc:#0969da;--src:#8c959f;--add:#1a7f37;--mod:#9a6700;--rem:#cf222e}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--mut:#8b949e;--card:#161b22;--bd:#30363d;--acc:#58a6ff;--src:#6e7681;--add:#3fb950;--mod:#d29922;--rem:#f85149}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:1000px;margin:0 auto;padding:24px 16px 80px}h1{margin:0 0 4px}h2{margin-top:36px;border-bottom:1px solid var(--bd);padding-bottom:6px}
.mut{color:var(--mut)}code{font:13px ui-monospace,Menlo,monospace;background:var(--card);padding:1px 5px;border-radius:4px}
input{width:100%;padding:10px 12px;font-size:15px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg)}
.dag{overflow-x:auto;border:1px solid var(--bd);border-radius:8px;background:var(--card);padding:8px}
details{border:1px solid var(--bd);border-radius:8px;margin:8px 0;background:var(--card)}summary{cursor:pointer;padding:8px 12px;font-weight:600}
.body{padding:4px 14px 12px}.body h4{margin:12px 0 4px;font-size:13px;text-transform:uppercase;color:var(--mut)}
ul{margin:4px 0;padding-left:20px}.added{color:var(--add)}.modified{color:var(--mod)}.removed{color:var(--rem)}
.stats span{display:inline-block;margin-right:18px}
"""


def _layers(models, edges):
    """Longest-path layer index per model (sources are layer 0)."""
    ups = {}
    for m, _, u, _ in edges:
        if m != u:
            ups.setdefault(m, set()).add(u)
    layer = {}

    def depth(m):
        if m not in layer:
            layer[m] = 0 if m not in ups else 1 + max(depth(u) for u in ups[m])
        return layer[m]

    for m, _ in models:
        depth(m)
    return layer


def _dag_svg(models, edges):
    layer = _layers(models, edges)
    kinds = dict(models)
    by_layer = {}
    for m, _ in models:
        by_layer.setdefault(layer[m], []).append(m)
    W, H, GX, GY = 170, 32, 70, 22
    pos = {}
    for l, names in by_layer.items():
        for i, n in enumerate(sorted(names)):
            pos[n] = (20 + l * (W + GX), 20 + i * (H + GY))
    width = 40 + (max(by_layer) + 1) * (W + GX)
    height = 40 + max(len(v) for v in by_layer.values()) * (H + GY)
    parts = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
             '<defs><marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
             '<path d="M0,0 L8,4 L0,8 z" fill="var(--mut)"/></marker></defs>']
    for up, m in sorted({(u, m) for m, _, u, _ in edges if m != u}):
        x1, y1 = pos[up][0] + W, pos[up][1] + H / 2
        x2, y2 = pos[m][0], pos[m][1] + H / 2
        mid = (x1 + x2) / 2
        parts.append(f'<path d="M{x1},{y1} C{mid},{y1} {mid},{y2} {x2 - 2},{y2}" fill="none" '
                     f'stroke="var(--mut)" stroke-width="1.2" marker-end="url(#ar)"/>')
    for n, (x, y) in pos.items():
        fill = "var(--src)" if kinds[n] == "source" else "var(--acc)"
        parts.append(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" rx="6" fill="{fill}"/>'
                     f'<text x="{x + W / 2}" y="{y + H / 2 + 5}" text-anchor="middle" fill="#fff" '
                     f'font-size="13" font-family="system-ui,sans-serif">{html.escape(n)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _col_block(con, model, col, expr):
    e = html.escape
    direct = impact.direct_upstream(con, model, col)
    down = impact.downstream(con, model, col)
    hist = impact.history(con, model, col)
    out = [f'<details class="col" data-q="{e((model + "." + col).lower())}"><summary>{e(col)}</summary><div class="body">']
    if expr:
        out.append(f'<h4>Formula</h4><code>{e(expr)}</code>')
    if direct:
        out.append("<h4>Built from</h4><ul>" + "".join(f"<li><code>{e(m)}.{e(c)}</code></li>" for m, c in direct) + "</ul>")
    if down:
        models_hit = len({m for m, _, _ in down})
        out.append(f"<h4>Impact: {len(down)} downstream column(s) in {models_hit} model(s)</h4><ul>"
                   + "".join(f"<li><code>{e(m)}.{e(c)}</code> <span class='mut'>(hop {d})</span></li>" for m, c, d in down)
                   + "</ul>")
    if hist:
        out.append("<h4>Change story</h4><ul>")
        for when, sha, author, change, msg, old, new in hist:
            line = f"<b class='{change}'>{change}</b> {when:%d %b %Y} by {e(author)}: &ldquo;{e(msg)}&rdquo; <span class='mut'>({sha})</span>"
            if change == "modified":
                line += f"<br><code>{e(old)}</code> &rarr; <code>{e(new)}</code>"
            out.append(f"<li>{line}</li>")
        out.append("</ul>")
    out.append("</div></details>")
    return "".join(out)


def generate(con, out_dir):
    e = html.escape
    models = con.execute("SELECT model, kind FROM models ORDER BY kind DESC, model").fetchall()
    edges = con.execute("SELECT model, column_name, up_model, up_column FROM lineage_edges").fetchall()
    n_cols = con.execute("SELECT COUNT(*) FROM columns").fetchone()[0]
    n_edges = len(edges)
    body = [f"<h1>Column Lineage Catalog</h1><p class='mut'>Auto-generated from SQL models and Git history.</p>",
            f"<p class='stats'><span><b>{len(models)}</b> tables/models</span><span><b>{n_cols}</b> columns</span>"
            f"<span><b>{n_edges}</b> lineage edges</span></p>",
            "<input id='q' placeholder='Search columns, e.g. net_revenue' autofocus>",
            "<h2>Model lineage</h2><div class='dag'>" + _dag_svg(models, edges) + "</div>"]
    for model, kind in models:
        cols = con.execute("SELECT column_name, expression FROM columns WHERE model=? ORDER BY rowid", [model]).fetchall()
        path = con.execute("SELECT path FROM models WHERE model=?", [model]).fetchone()[0]
        body.append(f"<h2 class='m'>{e(model)} <span class='mut' style='font-size:13px'>"
                    f"{'source table' if kind == 'source' else e(path or '')}</span></h2>")
        body += [_col_block(con, model, c, x) for c, x in cols]
        removed = con.execute("""SELECT DISTINCT column_name FROM column_history h WHERE model=? AND change_type='removed'
                                 AND column_name NOT IN (SELECT column_name FROM columns WHERE model=?)""",
                              [model, model]).fetchall()
        if removed:
            body.append("<p class='mut'>Removed columns: " + ", ".join(f"<code>{e(r[0])}</code>" for r in removed) + "</p>")
    script = ("<script>const q=document.getElementById('q');q.addEventListener('input',()=>{const v=q.value.trim().toLowerCase();"
              "document.querySelectorAll('details.col').forEach(d=>{d.style.display=(!v||d.dataset.q.includes(v))?'':'none';"
              "if(v&&d.dataset.q.includes(v))d.open=true;else d.open=false;});});</script>")
    page = (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Column Lineage Catalog</title><style>{CSS}</style></head><body><main>{''.join(body)}</main>{script}</body></html>")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path
