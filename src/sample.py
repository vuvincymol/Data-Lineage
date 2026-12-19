"""Creates a small e-commerce SQL project with a realistic Git history, so the tool
can be demoed and tested without any real company repo.

9 models in 4 layers:  raw_* (sources) -> stg_* -> int_/dim_/fct_ -> reports
"""
import json
import os
import shutil

from git import Actor, Repo

SOURCES = {
    "raw_orders": {"order_id": "int", "customer_id": "int", "order_date": "text",
                   "amount": "double", "discount": "double", "status": "text"},
    "raw_customers": {"customer_id": "int", "first_name": "text", "last_name": "text",
                      "email": "text", "city": "text"},
    "raw_payments": {"payment_id": "int", "order_id": "int", "method": "text",
                     "amount_paid": "double", "refunded_amount": "double"},
}

STG_ORDERS_V1 = "select order_id, customer_id, order_date, amount, status\nfrom raw_orders\n"
STG_ORDERS_V2 = ("select order_id, customer_id, order_date, amount,\n"
                 "       coalesce(discount, 0) as discount, status\nfrom raw_orders\n")
STG_ORDERS_V3 = ("select order_id, customer_id, cast(order_date as date) as order_date, amount,\n"
                 "       coalesce(discount, 0) as discount, status\nfrom raw_orders\n")

STG_CUSTOMERS = ("select customer_id, first_name || ' ' || last_name as full_name,\n"
                 "       lower(email) as email, city\nfrom raw_customers\n")

STG_PAYMENTS_V1 = "select payment_id, order_id, method, amount_paid, refunded_amount\nfrom raw_payments\n"
STG_PAYMENTS_V2 = ("select payment_id, order_id, method as payment_method, amount_paid, refunded_amount\n"
                   "from raw_payments\n")

INT_REV_V1 = ("select o.order_id, o.customer_id, o.order_date,\n"
              "       o.amount - o.discount as net_revenue\n"
              "from stg_orders o\nwhere o.status <> 'cancelled'\n")
INT_REV_V2 = ("with paid as (\n"
              "    select order_id, sum(amount_paid - refunded_amount) as net_paid\n"
              "    from stg_payments group by order_id\n)\n"
              "select o.order_id, o.customer_id, o.order_date,\n"
              "       o.amount - o.discount as gross_revenue,\n"
              "       p.net_paid as net_revenue\n"
              "from stg_orders o\nleft join paid p on o.order_id = p.order_id\n"
              "where o.status <> 'cancelled'\n")

DIM_CUSTOMERS = ("select c.customer_id, c.full_name, c.email, c.city,\n"
                 "       count(r.order_id) as total_orders,\n"
                 "       sum(r.net_revenue) as lifetime_value\n"
                 "from stg_customers c\nleft join int_order_revenue r on c.customer_id = r.customer_id\n"
                 "group by c.customer_id, c.full_name, c.email, c.city\n")

FCT_V1 = ("select r.order_id, r.customer_id, r.order_date, r.net_revenue, c.city\n"
          "from int_order_revenue r\njoin stg_customers c on r.customer_id = c.customer_id\n")
FCT_V2 = ("select r.order_id, r.customer_id, r.order_date, r.gross_revenue, r.net_revenue, c.city\n"
          "from int_order_revenue r\njoin stg_customers c on r.customer_id = c.customer_id\n")

MONTHLY = ("select date_trunc('month', order_date) as month,\n"
           "       sum(net_revenue) as total_net_revenue,\n"
           "       count(order_id) as order_count\n"
           "from fct_orders\ngroup by 1\n")
CITY = "select city, sum(net_revenue) as city_revenue\nfrom fct_orders\ngroup by city\n"
SEGMENTS = ("select customer_id, full_name, lifetime_value,\n"
            "       case when lifetime_value >= 10000 then 'gold'\n"
            "            when lifetime_value >= 5000 then 'silver'\n"
            "            else 'bronze' end as segment\n"
            "from dim_customers\n")

M = "models/"
COMMITS = [
    ("Priya", "2026-01-12T10:00:00", "Add staging models for orders, customers, payments",
     {M + "staging/stg_orders.sql": STG_ORDERS_V1, M + "staging/stg_customers.sql": STG_CUSTOMERS,
      M + "staging/stg_payments.sql": STG_PAYMENTS_V1}),
    ("Priya", "2026-02-03T11:00:00", "Add discount to stg_orders",
     {M + "staging/stg_orders.sql": STG_ORDERS_V2}),
    ("Arun", "2026-02-20T15:30:00", "Cast order_date to DATE so monthly grouping works",
     {M + "staging/stg_orders.sql": STG_ORDERS_V3}),
    ("Arun", "2026-03-05T09:45:00", "Add net revenue for finance report",
     {M + "intermediate/int_order_revenue.sql": INT_REV_V1}),
    ("Priya", "2026-03-18T14:00:00", "Add customer dimension and orders fact",
     {M + "marts/dim_customers.sql": DIM_CUSTOMERS, M + "marts/fct_orders.sql": FCT_V1}),
    ("Meena", "2026-04-02T16:20:00", "Add monthly and city revenue reports",
     {M + "reports/monthly_revenue.sql": MONTHLY, M + "reports/city_revenue.sql": CITY}),
    ("Arun", "2026-05-14T10:10:00", "Exclude refunds from net revenue",
     {M + "intermediate/int_order_revenue.sql": INT_REV_V2, M + "marts/fct_orders.sql": FCT_V2}),
    ("Meena", "2026-06-09T12:00:00", "Add customer segments report",
     {M + "reports/customer_segments.sql": SEGMENTS}),
    ("Priya", "2026-06-30T17:15:00", "Rename method to payment_method in stg_payments",
     {M + "staging/stg_payments.sql": STG_PAYMENTS_V2}),
]


def create_sample_repo(path):
    """(Re)create the sample project + Git history at `path`. Returns path."""
    if os.path.exists(path):
        shutil.rmtree(path)
    os.makedirs(path)
    repo = Repo.init(path)
    with open(os.path.join(path, "sources.json"), "w") as f:
        json.dump(SOURCES, f, indent=2)
    repo.index.add(["sources.json"])
    first = True
    for author, when, message, files in COMMITS:
        for rel, content in files.items():
            full = os.path.join(path, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w") as f:
                f.write(content)
            repo.index.add([rel])
        actor = Actor(author, f"{author.lower()}@example.com")
        repo.index.commit(message, author=actor, committer=actor, author_date=when, commit_date=when)
    return path
