from src import impact


def names(rows):
    return {(m, c) for m, c, _ in rows}


def test_upstream_reaches_raw_sources(con):
    up = names(impact.upstream(con, "customer_segments", "segment"))
    assert ("raw_payments", "amount_paid") in up
    assert ("raw_payments", "refunded_amount") in up
    assert ("dim_customers", "lifetime_value") in up


def test_downstream_impact_of_a_raw_column(con):
    down = names(impact.downstream(con, "raw_payments", "refunded_amount"))
    assert ("monthly_revenue", "total_net_revenue") in down
    assert ("customer_segments", "segment") in down


def test_hop_distance_is_shortest_path(con):
    depth = {(m, c): d for m, c, d in impact.downstream(con, "raw_payments", "refunded_amount")}
    assert depth[("stg_payments", "refunded_amount")] == 1
    assert depth[("int_order_revenue", "net_revenue")] == 2


def test_column_with_no_dependents_has_empty_downstream(con):
    assert impact.downstream(con, "customer_segments", "segment") == []


def test_source_column_has_empty_upstream(con):
    assert impact.upstream(con, "raw_orders", "amount") == []


def test_unused_source_column_does_not_pollute_results(con):
    # raw_customers.email only feeds email columns, never revenue
    down = names(impact.downstream(con, "raw_customers", "email"))
    assert ("monthly_revenue", "total_net_revenue") not in down
