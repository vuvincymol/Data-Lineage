from src import docs


def test_catalog_contains_models_columns_and_story(con, tmp_path):
    path = docs.generate(con, str(tmp_path))
    page = open(path, encoding="utf-8").read()
    assert "Column Lineage Catalog" in page
    assert "net_revenue" in page and "Exclude refunds from net revenue" in page
    assert "<svg" in page and "fct_orders" in page
    assert "http://" not in page.replace("http://www.w3.org/2000/svg", "")   # self-contained, no external assets
