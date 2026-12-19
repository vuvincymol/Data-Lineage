import pytest

from src.parser import build_lineage, select_expressions

SOURCES = {"raw_a": {"id": "int", "x": "double", "y": "double"}}


def edges_of(models, model, col):
    _, edges, _ = build_lineage(models, SOURCES)
    return {(u, c) for m, mc, u, c in edges if m == model and mc == col}


def test_simple_expression_has_two_parents():
    e = edges_of({"m": "select id, x - y as diff from raw_a"}, "m", "diff")
    assert e == {("raw_a", "x"), ("raw_a", "y")}


def test_lineage_goes_through_a_cte_and_alias():
    sql = "with t as (select id, sum(x) as total from raw_a group by id) select t.total as grand from t"
    assert edges_of({"m": sql}, "m", "grand") == {("raw_a", "x")}


def test_select_star_is_expanded():
    cols, edges, _ = build_lineage({"m": "select * from raw_a"}, SOURCES)
    assert [c for m, c, _ in cols] == ["id", "x", "y"]
    assert ("m", "x", "raw_a", "x") in edges


def test_models_resolved_in_dependency_order_regardless_of_input_order():
    models = {"child": "select x2 from parent", "parent": "select x as x2 from raw_a"}
    _, _, order = build_lineage(models, SOURCES)
    assert order == ["parent", "child"]


def test_unknown_table_raises_clear_error():
    with pytest.raises(ValueError, match="nope"):
        build_lineage({"m": "select a from nope"}, SOURCES)


def test_formula_text_ignores_formatting():
    a = select_expressions("select x-y as d from raw_a")
    b = select_expressions("select\n   x   -   y\n  as d\nfrom raw_a")
    assert a == b
