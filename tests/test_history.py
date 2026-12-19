from src import impact


def story(con, model, col):
    return [(change, msg) for _, _, _, change, msg, _, _ in impact.history(con, model, col)]


def test_added_then_modified_with_commit_messages(con):
    s = story(con, "int_order_revenue", "net_revenue")
    assert s == [("added", "Add net revenue for finance report"),
                 ("modified", "Exclude refunds from net revenue")]


def test_modified_event_keeps_old_and_new_formula(con):
    *_, last = impact.history(con, "int_order_revenue", "net_revenue")
    assert last[5] == "o.amount - o.discount" and last[6] == "p.net_paid"
    assert last[2] == "Arun"


def test_rename_shows_as_removed_plus_added(con):
    assert ("removed", "Rename method to payment_method in stg_payments") in story(con, "stg_payments", "method")
    assert ("added", "Rename method to payment_method in stg_payments") in story(con, "stg_payments", "payment_method")


def test_cast_change_detected(con):
    s = story(con, "stg_orders", "order_date")
    assert ("modified", "Cast order_date to DATE so monthly grouping works") in s


def test_unchanged_column_only_has_its_creation(con):
    assert [c for c, _ in story(con, "stg_orders", "amount")] == ["added"]


def test_reformatting_is_not_a_change(con):
    # stg_orders v2 re-wrapped lines but order_id formula is unchanged
    assert [c for c, _ in story(con, "stg_orders", "order_id")] == ["added"]
