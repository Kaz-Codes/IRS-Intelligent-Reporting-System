from app.dashboard.purchases.calculations import (
    group_orders, purchase_population, purchase_totals, value_by_branch,
    value_by_branch_month,
    top_item, top_item_by_month, value_by_category_month,
)


def serialize_purchases_dashboard(rows, period_from, period_to, date_field=None,
                                  branch_filtered=False):


    orders = group_orders(rows)
    branches = value_by_branch(rows, orders)

    return {
        "totals": purchase_totals(rows, orders, branch_filtered),


        "population": purchase_population(branch_filtered),
        "by_branch": branches,


        "branch_order": [r["branch"] for r in branches["rows"] if r["branch"]],


        "by_branch_month": value_by_branch_month(rows, orders, date_field),


        "top_item": top_item(rows),
        "top_item_by_month": top_item_by_month(rows, date_field),


        "by_category_month": value_by_category_month(rows, orders, date_field),
    }
