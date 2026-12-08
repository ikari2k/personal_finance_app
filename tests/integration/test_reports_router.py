"""Integration tests for the reports router."""

from datetime import date, timedelta


def _svg(html, label):
    """Return the markup of the <svg> whose aria-label is ``label``."""
    return html.split(f'aria-label="{label}"')[1].split("</svg>")[0]


def _create_account(client, account_id="chk", starting_balance="1000.00"):
    client.post(
        "/accounts",
        data={
            "account_id": account_id,
            "name": account_id.title(),
            "number": "1",
            "description": "",
            "starting_balance": starting_balance,
        },
    )


def _create_transaction(
    client, *, account_id="chk", date, type, category, subcategory="", amount
):
    client.post(
        "/transactions",
        data={
            "account_id": account_id,
            "date": date,
            "type": type,
            "category": category,
            "subcategory": subcategory,
            "description": "",
            "amount": amount,
            "notes": "",
        },
    )


def test_reports_overview_with_no_transactions(client):
    response = client.get("/reports")

    assert response.status_code == 200
    assert "No transactions yet" in response.text


def test_reports_overview_lists_years_and_links_to_detail(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-03-01", type="income", category="Salary", amount="1000"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "2026" in response.text
    assert 'href="/reports/2026"' in response.text


def test_reports_overview_renders_net_worth_chart(client):
    _create_account(client, starting_balance="500.00")
    _create_transaction(
        client, date="2026-03-01", type="income", category="Salary", amount="200"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "net-worth-chart" in response.text
    assert "700.00" in response.text


def test_reports_overview_bars_y_axis_starts_at_zero_and_adapts_step(client):
    _create_account(client, starting_balance="500.00")
    _create_transaction(
        client, date="2026-01-01", type="income", category="Salary", amount="700"
    )
    _create_transaction(
        client, date="2026-02-01", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    bars_svg = _svg(response.text, "Monthly income and expense")
    # Bars reach 700, so _nice_step picks 200: 0/200/400/600/800.
    assert bars_svg.count("chart-gridline") == 5
    assert bars_svg.count("chart-axis-label") == 5
    assert ">0<" in bars_svg
    assert ">200<" in bars_svg
    assert ">800<" in bars_svg


def test_reports_overview_chart_y_axis_stays_uncrowded_for_large_values(client):
    _create_account(client, starting_balance="0.00")
    _create_transaction(
        client, date="2026-01-01", type="income", category="Salary", amount="130000"
    )
    _create_transaction(
        client, date="2026-01-05", type="expense", category="Rent", amount="128000"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    net_worth_svg = response.text.split('aria-label="Monthly income and expense"')[
        1
    ].split("</svg>")[0]
    # A flat every-5,000 step would crowd this axis with ~27 gridlines;
    # the adaptive step keeps it to a small, readable handful instead.
    assert net_worth_svg.count("chart-gridline") <= 6
    assert ">50,000<" in net_worth_svg


def test_reports_overview_chart_includes_monthly_income_expense_bars(client):
    _create_account(client, starting_balance="0.00")
    _create_transaction(
        client, date="2026-01-05", type="income", category="Salary", amount="1000"
    )
    _create_transaction(
        client,
        date="2026-01-20",
        type="expense",
        category="Groceries",
        amount="200",
    )
    _create_transaction(
        client, date="2026-02-05", type="income", category="Salary", amount="1200"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    net_worth_svg = response.text.split('aria-label="Monthly income and expense"')[
        1
    ].split("</svg>")[0]
    # One income + one expense rect per month (a month with no expense
    # still gets a zero-height rect, not an omitted one).
    assert net_worth_svg.count("bar-income") == 2
    assert net_worth_svg.count("bar-expense") == 2
    assert "January 2026 income: 1,000.00" in net_worth_svg
    assert "January 2026 expense: 200.00" in net_worth_svg
    assert "chart-legend" in response.text


def test_reports_overview_chart_shows_month_and_year_x_axis_labels(client):
    _create_account(client, starting_balance="0.00")
    _create_transaction(
        client, date="2025-12-05", type="income", category="Salary", amount="100"
    )
    _create_transaction(
        client, date="2026-01-05", type="income", category="Salary", amount="100"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    net_worth_svg = response.text.split('aria-label="Monthly income and expense"')[
        1
    ].split("</svg>")[0]
    assert ">Dec<" in net_worth_svg
    assert ">Jan<" in net_worth_svg
    # The year label only appears once per year change, not on every
    # month column.
    assert net_worth_svg.count("chart-x-label-year") == 2
    assert ">2025<" in net_worth_svg
    assert ">2026<" in net_worth_svg


def test_reports_overview_chart_scroll_wrapper_caps_at_visible_months(client):
    _create_account(client, starting_balance="0.00")
    # 18 months, spanning a year boundary (Jan 2025 - Jun 2026) so every
    # month/date is genuinely valid.
    for i in range(18):
        year, month = divmod(i, 12)
        _create_transaction(
            client,
            date=f"{2025 + year}-{month + 1:02d}-05",
            type="income",
            category="Salary",
            amount="100",
        )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "net-worth-chart-scroll" in response.text
    # 18 months of data, but the wrapper's max-width should only ever
    # show VISIBLE_MONTHS (15) of them at once (84 + 84*15 = 1344px).
    assert "max-width: 1344px" in response.text


def test_year_detail_with_no_transactions(client):
    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "No transactions in 2026" in response.text
    assert "No data" in response.text


def test_year_detail_shows_net_worth_line_for_just_that_year(client):
    _create_account(client, starting_balance="1000.00")
    _create_transaction(
        client, date="2025-06-01", type="income", category="Salary", amount="500"
    )
    _create_transaction(
        client, date="2026-01-15", type="income", category="Salary", amount="200"
    )
    _create_transaction(
        client, date="2026-02-15", type="income", category="Salary", amount="300"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    line_svg = _svg(response.text, "Net worth over time")
    # The line covers 2026 only (starts from 2025's closing balance of
    # 1,500, ends at 2,000); no range tabs on a year page.
    assert "nw-line" in line_svg
    assert "nw-tab" not in response.text
    assert "1,500.00" in response.text  # first point's value in data-points
    assert "2025" not in line_svg
    bars_svg = _svg(response.text, "Monthly income and expense")
    assert bars_svg.count("bar-income") == 2
    assert "January 2026 income: 200.00" in bars_svg


def test_overview_net_worth_line_has_range_tabs_and_headline(client):
    _create_account(client, starting_balance="500.00")
    _create_transaction(
        client, date="2026-03-01", type="income", category="Salary", amount="200"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "nw-tab" in response.text
    for key in ("1M", "3M", "6M", "YTD", "1Y", "5Y", "Max"):
        assert f">{key}</button>" in response.text
    assert 'class="nw-value">700.00' in response.text


def test_net_worth_fragment_respects_range(client):
    _create_account(client, starting_balance="0.00")
    _create_transaction(
        client, date="2024-01-01", type="income", category="Salary", amount="100"
    )
    _create_transaction(
        client, date="2026-11-01", type="income", category="Salary", amount="50"
    )

    maximum = client.get("/reports/net-worth?range=MAX&account_id=")
    one_month = client.get("/reports/net-worth?range=1M&account_id=")

    assert maximum.status_code == one_month.status_code == 200
    assert 'aria-selected="true"' in maximum.text
    # Max includes the 2024 starting point; 1M starts at 100 (no change before Nov).
    assert maximum.text.count('"100.00"') > 1
    assert "▲" in maximum.text
    assert "2024" not in one_month.text.split("data-points")[1].split("'>")[0]


def test_net_worth_fragment_unknown_range_falls_back(client):
    response = client.get("/reports/net-worth?range=bogus&account_id=")

    assert response.status_code == 200


def test_year_detail_chart_stretches_to_fill_since_a_year_never_needs_scroll(client):
    _create_account(client, starting_balance="0.00")
    _create_transaction(
        client, date="2026-01-15", type="income", category="Salary", amount="100"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "net-worth-chart-fill" in response.text
    assert "max-width:" not in response.text


def test_reports_overview_chart_scrolls_once_past_visible_months(client):
    _create_account(client, starting_balance="0.00")
    for i in range(18):
        year, month = divmod(i, 12)
        _create_transaction(
            client,
            date=f"{2025 + year}-{month + 1:02d}-05",
            type="income",
            category="Salary",
            amount="100",
        )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "net-worth-chart-fill" not in response.text
    assert "max-width: 1344px" in response.text


def test_year_detail_shows_monthly_breakdown_and_category_totals(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-15", type="income", category="Salary", amount="1000"
    )
    _create_transaction(
        client,
        date="2026-01-20",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "January 2026" in response.text
    assert "Salary" in response.text
    assert "Groceries" in response.text
    assert "Supermarket" in response.text


def test_year_detail_shows_transaction_count_per_category(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-05", type="expense", category="Groceries", amount="40"
    )
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Groceries", amount="20"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "# Txns" in response.text
    assert ">2<" in response.text


def test_year_detail_breakdown_links_category_to_filtered_transactions(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-20",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert (
        "/transactions?txn_type=expense&category=Groceries&subcategory=&"
        "date_from=2026-01-01&date_to=2026-12-31" in response.text
    )
    assert (
        "/transactions?txn_type=expense&category=Groceries&"
        "subcategory=Supermarket&date_from=2026-01-01&date_to=2026-12-31"
        in response.text
    )


def test_year_detail_month_matrix_links_to_that_specific_month(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-02-20", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert (
        "/transactions?txn_type=expense&category=Groceries&subcategory=&"
        "date_from=2026-02-01&date_to=2026-02-28" in response.text
    )


def test_year_detail_breakdown_links_preserve_account_filter(client):
    _create_account(client, "chk")
    _create_transaction(
        client, date="2026-01-20", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026?account_id=chk")

    assert response.status_code == 200
    assert "account_id=chk" in response.text


def test_month_detail_breakdown_links_to_that_month_only(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-09-20", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026/9")

    assert response.status_code == 200
    assert (
        "/transactions?txn_type=expense&category=Groceries&subcategory=&"
        "date_from=2026-09-01&date_to=2026-09-30" in response.text
    )


def test_year_detail_shows_category_icon_when_one_is_set(client):
    client.post("/categories/expense", data={"name": "Groceries", "icon": "cart"})
    _create_account(client)
    _create_transaction(
        client, date="2026-01-20", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "cat-cell-icon-expense" in response.text


def test_year_detail_omits_icon_span_for_a_category_with_no_icon(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-20", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "cat-cell-icon" not in response.text


def test_year_detail_shows_month_to_month_category_matrix(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Groceries", amount="50"
    )
    _create_transaction(
        client, date="2026-02-15", type="expense", category="Groceries", amount="80"
    )
    _create_transaction(
        client, date="2026-01-15", type="income", category="Salary", amount="1000"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "Month by month, by category" in response.text
    assert "<h3>Expense</h3>" in response.text
    assert "<h3>Income</h3>" in response.text
    # Jan/Feb column headers (abbreviated) plus each month's own amount,
    # including the zero-filled month with no Groceries activity.
    assert ">Jan<" in response.text
    assert ">Feb<" in response.text
    assert ">50.00<" in response.text
    assert ">80.00<" in response.text


def test_year_detail_shows_utilization_ring_for_a_budgeted_category(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": "100.00"})
    _create_account(client)
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "utilization-ring" in response.text
    assert "utilization-under" in response.text
    assert "50% of budget" in response.text


def test_year_detail_utilization_warning_tier_between_75_and_99_pct(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": "100.00"})
    _create_account(client)
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Groceries", amount="80"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "utilization-warning" in response.text
    assert "80% of budget" in response.text


def test_year_detail_over_budget_month_flags_utilization_over(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": "50.00"})
    _create_account(client)
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Groceries", amount="150"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "utilization-over" in response.text
    assert "300% of budget" in response.text


def test_year_detail_omits_ring_for_an_unbudgeted_category(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "utilization-ring" not in response.text


def test_year_detail_shows_subcategory_row_and_its_own_utilization_ring(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": "500.00"})
    client.post(
        "/categories/expense/Groceries/subcategories",
        data={"name": "Supermarket", "budget": "80.00"},
    )
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-15",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="40",
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "Supermarket" in response.text
    assert "subcategory-row" in response.text
    assert "50% of budget" in response.text


def test_year_detail_only_includes_that_years_months(client):
    _create_account(client)
    _create_transaction(
        client, date="2025-06-01", type="income", category="Salary", amount="1000"
    )
    _create_transaction(
        client, date="2026-01-01", type="income", category="Salary", amount="1000"
    )

    response = client.get("/reports/2026")

    assert "January 2026" in response.text
    assert "June 2025" not in response.text


def test_month_detail_shows_prev_and_next_month_links(client):
    response = client.get("/reports/2026/6")

    assert response.status_code == 200
    assert 'href="/reports/2026/5"' in response.text
    assert "May 2026" in response.text
    assert 'href="/reports/2026/7"' in response.text
    assert "July 2026" in response.text


def test_month_detail_nav_wraps_to_prior_year_in_january(client):
    response = client.get("/reports/2026/1")

    assert 'href="/reports/2025/12"' in response.text
    assert "December 2025" in response.text


def test_month_detail_nav_wraps_to_next_year_in_december(client):
    response = client.get("/reports/2026/12")

    assert 'href="/reports/2027/1"' in response.text
    assert "January 2027" in response.text


def test_month_detail_nav_preserves_account_filter(client):
    _create_account(client, "chk")

    response = client.get("/reports/2026/6?account_id=chk")

    assert 'href="/reports/2026/5?account_id=chk"' in response.text
    assert 'href="/reports/2026/7?account_id=chk"' in response.text


def test_month_detail_rejects_invalid_month(client):
    response = client.get("/reports/2026/13")

    assert response.status_code == 404


def test_category_detail_rejects_transfer_type(client):
    response = client.get(
        "/reports/category", params={"txn_type": "transfer", "category": "Transfer"}
    )

    assert response.status_code == 404


def test_category_detail_shows_no_data_message_for_unused_category(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": ""})

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "No transactions in this category yet" in response.text


def test_category_detail_shows_total_and_trend_chart(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="expense", category="Groceries", amount="50"
    )
    _create_transaction(
        client, date="2026-02-10", type="expense", category="Groceries", amount="30"
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "Groceries" in response.text
    assert "80.00" in response.text  # all-time total
    assert "cat-chart-svg" in response.text
    assert "Jan 2026" in response.text


def test_category_detail_shows_budget_ring_for_current_month(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": "100.00"})
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Groceries", amount="50"
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "utilization-under" in response.text
    assert "50% of budget" in response.text


def test_category_detail_omits_ring_when_no_budget_set(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Groceries", amount="50"
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "No budget set for this category" in response.text


def test_category_detail_shows_subcategory_breakdown(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client,
        date=today,
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="80",
    )
    _create_transaction(
        client,
        date=today,
        type="expense",
        category="Groceries",
        subcategory="Farmers Market",
        amount="20",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "Supermarket" in response.text
    assert "Farmers Market" in response.text
    assert "80.0%" in response.text
    assert "20.0%" in response.text


def test_category_detail_by_year_table_marks_current_year_in_progress(client):
    _create_account(client)
    _create_transaction(
        client,
        date=date(date.today().year, 1, 15).isoformat(),
        type="expense",
        category="Groceries",
        amount="50",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "(in progress)" in response.text


def test_category_detail_account_filter_round_trips(client):
    _create_account(client, "chk")
    _create_account(client, "sav")
    _create_transaction(
        client,
        account_id="chk",
        date="2026-01-10",
        type="expense",
        category="Groceries",
        amount="50",
    )
    _create_transaction(
        client,
        account_id="sav",
        date="2026-01-10",
        type="expense",
        category="Groceries",
        amount="999",
    )

    response = client.get(
        "/reports/category",
        params={"txn_type": "expense", "category": "Groceries", "account_id": "chk"},
    )

    assert response.status_code == 200
    assert "50.00" in response.text
    assert "999.00" not in response.text
    assert "account_id=chk" in response.text


def test_year_detail_breakdown_table_links_to_category_detail(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": ""})
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="expense", category="Groceries", amount="50"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "cat-trend-link" in response.text
    assert "/reports/category/2026?txn_type=expense&category=Groceries" in response.text


def test_category_detail_shows_subcategory_stack_chart_when_any_exist(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "by subcategory</h2>" in response.text
    assert "cat-subcat-chart-scroll" in response.text
    assert "pie-slice-0" in response.text
    assert "Supermarket" in response.text.split("by subcategory</h2>")[1][:500]


def test_category_detail_omits_subcategory_stack_chart_when_none_exist(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="expense", category="Groceries", amount="50"
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "by subcategory</h2>" not in response.text
    assert "cat-subcat-chart-scroll" not in response.text


def test_category_detail_subcategory_stack_chart_collapses_overflow_into_other(client):
    _create_account(client)
    for i in range(11):
        _create_transaction(
            client,
            date="2026-01-10",
            type="expense",
            category="Groceries",
            subcategory=f"Sub{i}",
            amount=str(100 - i),
        )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    legend = response.text.split("by subcategory</h2>")[1].split("</ul>")[0]
    assert legend.count("pie-legend-item") == 10  # 9 named + "Other"
    assert "pie-slice-other" in legend


def test_category_detail_subcategory_filter_defaults_to_all_checked(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )
    _create_transaction(
        client,
        date="2026-01-11",
        type="expense",
        category="Groceries",
        subcategory="Farmers Market",
        amount="10",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    legend = response.text.split("pie-legend-filter")[1].split("</form>")[0]
    # "checked onchange" (the boolean attribute immediately followed by
    # the checkbox's own onchange handler) is specific to a checked box —
    # a bare "checked" substring also appears inside the "only" link's
    # own onclick JS (`c.checked = ...`), which isn't what this asserts.
    assert legend.count("checked onchange") == 2
    assert "Show all" not in response.text


def test_category_detail_subcategory_filter_narrows_the_chart(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )
    _create_transaction(
        client,
        date="2026-01-11",
        type="expense",
        category="Groceries",
        subcategory="Farmers Market",
        amount="10",
    )

    response = client.get(
        "/reports/category",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategories": "Farmers Market",
        },
    )

    assert response.status_code == 200
    assert "Show all" in response.text
    chart_svg = response.text.split("cat-subcat-chart-scroll")[1].split("</svg>")[0]
    assert "Supermarket" not in chart_svg
    assert "Farmers Market" in chart_svg
    # Farmers Market is the smaller (2nd-ranked) subcategory, so its color
    # class must stay pie-slice-1 even filtered down to just itself —
    # never recolored to pie-slice-0 just because it's now the only one.
    assert "pie-slice-1" in chart_svg
    assert "pie-slice-0" not in chart_svg


def test_category_detail_subcategory_filter_ignores_unknown_names(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )

    response = client.get(
        "/reports/category",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategories": "NotARealSubcategory",
        },
    )

    assert response.status_code == 200
    # An entirely-invalid selection falls back to showing everything
    # rather than a confusingly empty chart.
    assert "Show all" not in response.text
    chart_svg = response.text.split("cat-subcat-chart-scroll")[1].split("</svg>")[0]
    assert "Supermarket" in chart_svg


def test_category_detail_subcategory_filter_round_trips_account_and_type(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )
    _create_transaction(
        client,
        date="2026-01-11",
        type="expense",
        category="Groceries",
        subcategory="Farmers Market",
        amount="10",
    )

    response = client.get(
        "/reports/category",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "account_id": "chk",
            "subcategories": "Supermarket",
        },
    )

    assert response.status_code == 200
    legend = response.text.split("pie-legend-filter")[1].split("</form>")[0]
    assert 'name="txn_type" value="expense"' in legend
    assert 'name="category" value="Groceries"' in legend
    assert 'name="account_id" value="chk"' in legend


def test_category_detail_subcategory_only_link_targets_single_subcategory(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )
    _create_transaction(
        client,
        date="2026-01-11",
        type="expense",
        category="Groceries",
        subcategory="Farmers Market",
        amount="10",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    # A progressive-enhancement fallback: clicking "only" without JS still
    # navigates straight to that single subcategory via its href.
    assert (
        "&subcategories=Supermarket" in response.text
        or "&subcategories=Farmers+Market" in response.text
    )
    assert response.text.count("pie-legend-only") == 2


def test_subcategory_detail_rejects_transfer_type(client):
    response = client.get(
        "/reports/subcategory",
        params={
            "txn_type": "transfer",
            "category": "Transfer",
            "subcategory": "Transfer",
        },
    )

    assert response.status_code == 404


def test_subcategory_detail_shows_no_data_message_for_unused_subcategory(client):
    response = client.get(
        "/reports/subcategory",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategory": "Supermarket",
        },
    )

    assert response.status_code == 200
    assert "No transactions in this subcategory yet" in response.text


def test_subcategory_detail_shows_total_scoped_to_just_that_subcategory(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )
    _create_transaction(
        client,
        date="2026-01-11",
        type="expense",
        category="Groceries",
        subcategory="Farmers Market",
        amount="999",
    )

    response = client.get(
        "/reports/subcategory",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategory": "Supermarket",
        },
    )

    assert response.status_code == 200
    assert "Supermarket" in response.text
    assert "50.00" in response.text
    assert "999.00" not in response.text


def test_subcategory_detail_year_and_month_scoping(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )
    _create_transaction(
        client,
        date="2025-06-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="30",
    )

    year_response = client.get(
        "/reports/subcategory/2026",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategory": "Supermarket",
        },
    )
    assert year_response.status_code == 200
    assert "2026 total" in year_response.text
    assert "50.00" in year_response.text

    month_response = client.get(
        "/reports/subcategory/2026/1",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategory": "Supermarket",
        },
    )
    assert month_response.status_code == 200
    assert "Jan 2026 total" in month_response.text
    assert "Top 1 transaction" in month_response.text

    invalid_month_response = client.get(
        "/reports/subcategory/2026/13",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategory": "Supermarket",
        },
    )
    assert invalid_month_response.status_code == 404


def test_subcategory_detail_uses_its_own_budget_not_the_categorys(client):
    client.post("/categories/expense", data={"name": "Groceries", "budget": "500.00"})
    client.post(
        "/categories/expense/Groceries/subcategories",
        data={"name": "Supermarket", "budget": "40.00"},
    )
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client,
        date=today,
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="20",
    )

    response = client.get(
        "/reports/subcategory",
        params={
            "txn_type": "expense",
            "category": "Groceries",
            "subcategory": "Supermarket",
        },
    )

    assert response.status_code == 200
    assert "50% of budget" in response.text


def test_category_detail_subcategory_links_point_to_subcategory_report(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client,
        date=today,
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="80",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert (
        "/reports/subcategory?txn_type=expense&category=Groceries"
        "&subcategory=Supermarket" in response.text
    )


def test_category_detail_hides_by_subcategory_section_when_none_exist(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="expense", category="Groceries", amount="50"
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "By subcategory" not in response.text
    assert "report-columns" not in response.text


def test_category_detail_shows_by_subcategory_section_when_any_exist(client):
    _create_account(client)
    _create_transaction(
        client,
        date="2026-01-10",
        type="expense",
        category="Groceries",
        subcategory="Supermarket",
        amount="50",
    )

    response = client.get(
        "/reports/category", params={"txn_type": "expense", "category": "Groceries"}
    )

    assert response.status_code == 200
    assert "By subcategory" in response.text
    assert "report-columns" in response.text


def test_reports_overview_omits_treemap_when_no_expenses(client):
    response = client.get("/reports")

    assert response.status_code == 200
    assert "Spending breakdown" not in response.text


def test_reports_overview_shows_treemap_for_every_expense_category(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Groceries", amount="80"
    )
    _create_transaction(
        client, date=today, type="expense", category="Rent", amount="1500"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "Spending breakdown" in response.text
    assert "expense-treemap-svg" in response.text
    assert "Groceries" in response.text
    assert "Rent" in response.text
    assert "treemap-box" in response.text
    assert 'style="fill: #' in response.text


def test_reports_overview_treemap_box_links_to_that_category(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Groceries", amount="80"
    )

    response = client.get("/reports")

    assert response.status_code == 200
    assert (
        'href="/transactions?date_from=&amp;date_to=&amp;category=Groceries'
        "&amp;subcategory=&amp;txn_type=expense" in response.text
    )


def test_reports_overview_treemap_round_trips_account_filter(client):
    _create_account(client, "chk")
    _create_transaction(
        client,
        account_id="chk",
        date=date.today().isoformat(),
        type="expense",
        category="Groceries",
        amount="80",
    )

    response = client.get("/reports", params={"account_id": "chk"})

    assert response.status_code == 200
    assert "account_id=chk" in response.text


def test_reports_overview_treemap_color_reflects_share_of_total_expense(client):
    _create_account(client)
    today = date.today().isoformat()
    # Rent dominates the dollar total (90% of all expense) despite being
    # a single transaction, while Groceries is many small transactions
    # (a bigger box) but a small dollar share (a much greener fill) —
    # size and color should read independently.
    _create_transaction(
        client, date=today, type="expense", category="Rent", amount="900"
    )
    for _ in range(5):
        _create_transaction(
            client, date=today, type="expense", category="Groceries", amount="20"
        )

    response = client.get("/reports")

    assert response.status_code == 200

    from app.routers.reports import _TREEMAP_COLOR_CAP_PCT, _treemap_color

    # Rent's 90% share is past the cap, so it reads as fully red.
    rent_color, _ = _treemap_color(_TREEMAP_COLOR_CAP_PCT)
    # Groceries' 10% share sits early in the green-to-amber segment.
    groceries_color, _ = _treemap_color(10.0)
    assert rent_color != groceries_color

    rent_start = response.text.index('data-tooltip-title="Rent"')
    rent_block = response.text[rent_start : rent_start + 400]
    assert f"fill: {rent_color};" in rent_block

    groceries_start = response.text.index('data-tooltip-title="Groceries"')
    groceries_block = response.text[groceries_start : groceries_start + 400]
    assert f"fill: {groceries_color};" in groceries_block


def test_reports_overview_treemap_box_size_reflects_transaction_count(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Rent", amount="900"
    )
    for _ in range(9):
        _create_transaction(
            client, date=today, type="expense", category="Groceries", amount="20"
        )

    from app.routers.reports import (
        _category_treemap,
        _normalize_treemap_sizes,
        _squarify,
    )
    from app.services.aggregation import CategoryTotal

    categories = [
        CategoryTotal(
            name="Groceries", total=180, count=9, yoy_delta=None, subcategories=[]
        ),
        CategoryTotal(
            name="Rent", total=900, count=1, yoy_delta=None, subcategories=[]
        ),
    ]
    treemap = _category_treemap(categories, {}, "", 1080)
    boxes = {b["name"]: b for b in treemap["boxes"]}
    groceries_area = boxes["Groceries"]["w"] * boxes["Groceries"]["h"]
    rent_area = boxes["Rent"]["w"] * boxes["Rent"]["h"]
    assert groceries_area > rent_area  # 9 transactions vs. 1
    assert boxes["Rent"]["color"] != boxes["Groceries"]["color"]  # 83% vs. 17% share

    # Sanity check the layout primitives directly too.
    sizes = _normalize_treemap_sizes([9.0, 1.0], 100, 50)
    rects = _squarify(sizes, 0, 0, 100, 50)
    assert len(rects) == 2
    assert sum(w * h for _, _, w, h in rects) == 100 * 50


def test_reports_overview_treemap_shows_icon_when_full_name_does_not_fit():
    from app.routers.reports import _category_treemap
    from app.services.aggregation import CategoryTotal

    # "Big" leaves both "Medium" and "Entertainment" too narrow for
    # their own full names — "Entertainment" has an icon and should
    # fall back to showing just that; "Medium" has none and should show
    # nothing but the bare colored box.
    categories = [
        CategoryTotal(
            name="Big", total=900, count=940, yoy_delta=None, subcategories=[]
        ),
        CategoryTotal(
            name="Medium", total=50, count=40, yoy_delta=None, subcategories=[]
        ),
        CategoryTotal(
            name="Entertainment", total=50, count=20, yoy_delta=None, subcategories=[]
        ),
    ]
    expense_config = {"Entertainment": {"icon": "popcorn"}}

    treemap = _category_treemap(categories, expense_config, "", 1000)
    boxes = {b["name"]: b for b in treemap["boxes"]}

    assert boxes["Big"]["show_name"] is True

    assert boxes["Medium"]["show_name"] is False
    assert boxes["Medium"]["show_icon_only"] is False

    assert boxes["Entertainment"]["show_name"] is False
    assert boxes["Entertainment"]["show_icon_only"] is True
    # The icon must actually be centered inside the box, not clipped
    # past an edge.
    box = boxes["Entertainment"]
    assert box["x"] <= box["icon_only_x"] <= box["x"] + box["w"]
    assert box["y"] <= box["icon_only_y"] <= box["y"] + box["h"]


def test_reports_overview_treemap_hint_shows_pct_of_all_transactions(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Rent", amount="900"
    )
    for _ in range(5):
        _create_transaction(
            client, date=today, type="expense", category="Groceries", amount="20"
        )

    response = client.get("/reports")

    assert response.status_code == 200
    # Rent: 1 of 6 transactions (16.7%); Groceries: 5 of 6 (83.3%).
    assert "16.7% of all transactions" in response.text
    assert "83.3% of all transactions" in response.text


def test_reports_overview_spending_categories_table_shows_every_category(client):
    _create_account(client)
    today = date.today().isoformat()
    for i in range(15):
        _create_transaction(
            client,
            date=today,
            type="expense",
            category=f"Cat{i:02d}",
            amount="10",
        )

    response = client.get("/reports")

    assert response.status_code == 200
    for i in range(15):
        assert f"Cat{i:02d}" in response.text


def test_reports_overview_spending_categories_table_shows_txn_count_column(client):
    _create_account(client)
    today = date.today().isoformat()
    for _ in range(4):
        _create_transaction(
            client, date=today, type="expense", category="Groceries", amount="10"
        )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "# Txns" in response.text
    table_start = response.text.index("Top spending categories")
    table_end = response.text.index("Spending breakdown")
    table = response.text[table_start:table_end]
    assert ">4<" in table


def test_reports_overview_spending_categories_table_sorts_by_column(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Rent", amount="900"
    )
    for _ in range(5):
        _create_transaction(
            client, date=today, type="expense", category="Groceries", amount="20"
        )

    # Default: total descending -> Rent (900) before Groceries (100).
    response = client.get("/reports")
    assert response.text.index("Rent") < response.text.index("Groceries")

    # Sort by count ascending -> Rent (1 txn) before Groceries (5 txns).
    response = client.get("/reports", params={"cat_sort": "count", "cat_dir": "asc"})
    assert response.text.index("Rent") < response.text.index("Groceries")

    # Sort by count descending -> Groceries (5 txns) before Rent (1 txn).
    response = client.get("/reports", params={"cat_sort": "count", "cat_dir": "desc"})
    assert response.text.index("Groceries") < response.text.index("Rent")

    # Sort by name ascending -> Groceries before Rent alphabetically.
    response = client.get("/reports", params={"cat_sort": "name", "cat_dir": "asc"})
    assert response.text.index("Groceries") < response.text.index("Rent")


def test_reports_overview_spending_categories_headers_link_to_sort_and_toggle(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Groceries", amount="20"
    )

    # Not yet sorted by count -> clicking it goes to its own default
    # direction (desc).
    response = client.get("/reports")
    assert "cat_sort=count&amp;cat_dir=desc" in response.text

    # Already sorted by total desc (the page's own default) -> clicking
    # Total again should flip to ascending.
    assert "cat_sort=total&amp;cat_dir=asc" in response.text


def test_reports_overview_spending_categories_invalid_sort_falls_back_to_default(
    client,
):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Groceries", amount="20"
    )

    response = client.get(
        "/reports", params={"cat_sort": "bogus", "cat_dir": "sideways"}
    )

    assert response.status_code == 200
    assert "Groceries" in response.text


def test_year_detail_shows_spending_treemap_scoped_to_that_year(client):
    _create_account(client)
    _create_transaction(
        client, date="2025-06-01", type="expense", category="Groceries", amount="50"
    )
    _create_transaction(
        client, date="2026-01-10", type="expense", category="Groceries", amount="80"
    )
    _create_transaction(
        client, date="2026-02-10", type="expense", category="Rent", amount="900"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "Spending breakdown" in response.text
    assert "Every expense category in 2026." in response.text
    treemap_start = response.text.index("expense-treemap-svg")
    treemap_end = response.text.index("</svg>", treemap_start)
    treemap = response.text[treemap_start:treemap_end]
    # Only 2026's totals count -- Groceries here is 80, not 130 (which
    # would include the 2025 transaction).
    assert 'data-tooltip-amount="80.00' in treemap
    assert 'data-tooltip-amount="900.00' in treemap
    # Box links must stay scoped to 2026, not the whole ledger history.
    assert "date_from=2026-01-01&amp;date_to=2026-12-31" in treemap


def test_year_detail_omits_treemap_when_year_has_no_expenses(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="income", category="Salary", amount="1000"
    )

    response = client.get("/reports/2026")

    assert response.status_code == 200
    assert "Spending breakdown" not in response.text


def test_month_detail_shows_spending_treemap_scoped_to_that_month(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="expense", category="Groceries", amount="80"
    )
    _create_transaction(
        client, date="2026-02-10", type="expense", category="Groceries", amount="999"
    )
    _create_transaction(
        client, date="2026-01-15", type="expense", category="Rent", amount="900"
    )

    response = client.get("/reports/2026/1")

    assert response.status_code == 200
    assert "Spending breakdown" in response.text
    assert "Every expense category in January 2026." in response.text
    # The pie chart is gone.
    assert "pie-chart-wrap" not in response.text

    treemap_start = response.text.index("expense-treemap-svg")
    treemap_end = response.text.index("</svg>", treemap_start)
    treemap = response.text[treemap_start:treemap_end]
    # Only January's totals count -- Groceries here is 80, not 999
    # (February) or 1079 (both).
    assert 'data-tooltip-amount="80.00' in treemap
    assert 'data-tooltip-amount="999.00' not in treemap
    assert "date_from=2026-01-01&amp;date_to=2026-01-31" in treemap


def test_month_detail_omits_treemap_when_month_has_no_expenses(client):
    _create_account(client)
    _create_transaction(
        client, date="2026-01-10", type="income", category="Salary", amount="1000"
    )

    response = client.get("/reports/2026/1")

    assert response.status_code == 200
    assert "Spending breakdown" not in response.text


def test_treemap_pair_swaps_size_and_color_metrics_between_variants():
    from app.routers.reports import _treemap_pair
    from app.services.aggregation import CategoryTotal

    # Rent: 1 transaction, huge dollar share. Groceries: many
    # transactions, small dollar share.
    categories = [
        CategoryTotal(
            name="Rent", total=900, count=1, yoy_delta=None, subcategories=[]
        ),
        CategoryTotal(
            name="Groceries", total=100, count=9, yoy_delta=None, subcategories=[]
        ),
    ]
    pair = _treemap_pair(categories, {}, "", 1000)
    by_count = {b["name"]: b for b in pair["by_count"]["boxes"]}
    by_total = {b["name"]: b for b in pair["by_total"]["boxes"]}

    # by_count: area = transaction share -> Groceries (9 txns) is bigger
    # than Rent (1 txn); color = spend share -> Rent's color reflects
    # its 90% dollar share, distinct from Groceries' 10%.
    groceries_area_by_count = by_count["Groceries"]["w"] * by_count["Groceries"]["h"]
    rent_area_by_count = by_count["Rent"]["w"] * by_count["Rent"]["h"]
    assert groceries_area_by_count > rent_area_by_count
    assert by_count["Rent"]["color"] != by_count["Groceries"]["color"]

    # by_total: area = dollar share -> Rent (90%) is now bigger than
    # Groceries (10%); color instead reflects transaction-count share,
    # so Rent's and Groceries' colors are still distinct but for a
    # different reason (1/10 vs 9/10 of all transactions).
    rent_area_by_total = by_total["Rent"]["w"] * by_total["Rent"]["h"]
    groceries_area_by_total = by_total["Groceries"]["w"] * by_total["Groceries"]["h"]
    assert rent_area_by_total > groceries_area_by_total
    assert by_total["Rent"]["color"] != by_total["Groceries"]["color"]

    # The two variants must disagree about which category is bigger.
    assert (groceries_area_by_count > rent_area_by_count) != (
        groceries_area_by_total > rent_area_by_total
    )

    assert pair["by_count"]["color_label"] == "% of total expense"
    assert pair["by_total"]["color_label"] == "% of all transactions"


def test_reports_overview_treemap_has_toggle_for_both_metrics(client):
    _create_account(client)
    today = date.today().isoformat()
    _create_transaction(
        client, date=today, type="expense", category="Rent", amount="900"
    )
    for _ in range(5):
        _create_transaction(
            client, date=today, type="expense", category="Groceries", amount="20"
        )

    response = client.get("/reports")

    assert response.status_code == 200
    assert "treemapMetricToggle" in response.text
    assert "Size: transactions" in response.text
    assert "Size: % of spend" in response.text
    assert 'id="expense-treemap-by-count"' in response.text
    assert 'id="expense-treemap-by-total" hidden' in response.text
    assert "Color = % of total expense" in response.text
    assert "Color = % of all transactions" in response.text


def _seed_forecastable_history(client):
    """Four prior months of a 200 expense plus one today, so a forecast exists."""
    from datetime import date as _date

    _create_account(client)
    today = _date.today()
    index = today.year * 12 + today.month - 1
    for back in (1, 2, 3, 4):
        year, month0 = divmod(index - back, 12)
        _create_transaction(
            client,
            date=_date(year, month0 + 1, 28).isoformat(),
            type="expense",
            category="Groceries",
            amount="200",
        )
    _create_transaction(
        client,
        date=today.isoformat(),
        type="expense",
        category="Groceries",
        amount="50",
    )


def test_current_month_drilldown_shows_projection(client):
    from datetime import date as _date

    _seed_forecastable_history(client)
    today = _date.today()

    response = client.get(f"/reports/{today.year}/{today.month}")

    assert "On pace for ~" in response.text
    assert ">Projected</th>" in response.text


def test_past_month_drilldown_has_no_projection(client):
    _seed_forecastable_history(client)

    response = client.get("/reports/2020/1")

    assert "On pace for" not in response.text
    assert ">Projected<" not in response.text


def test_reports_overview_shows_rolling_budget_rule(client):
    response = client.get("/reports")

    assert response.status_code == 200
    assert "Last 3 months" in response.text and "Last 12 months" in response.text
    assert 'href="/reports/budget-rule"' in response.text


def test_month_report_shows_budget_rule_breakdown(client):
    response = client.get("/reports/2026/3")

    assert response.status_code == 200
    assert "50/30/20 rule" in response.text
    assert "/reports/budget-rule?month=2026-03" in response.text


def test_month_report_shows_previous_month_too(client):
    text = client.get("/reports/2026/3").text

    assert "February 2026" in text and "March 2026" in text
    assert "/reports/budget-rule?month=2026-02" in text


def test_year_report_has_section_index_with_folded_matrix(client):
    text = client.get("/reports/2026").text

    assert 'class="section-index"' in text
    assert 'href="#month-by-month"' in text
    # The big month-by-month matrices start folded (no `open` attribute).
    assert (
        '<details class="report-fold report-card" id="month-by-month" data-section>'
        in text
    )


def test_month_report_has_section_index_matching_its_sections(client):
    text = client.get("/reports/2026/3").text

    nav = text.split('class="section-index"')[1].split("</nav>")[0]
    assert 'href="#overview"' in nav and 'href="#budget-rule"' in nav
    assert 'href="#categories"' in nav
    for anchor in ("overview", "budget-rule", "categories"):
        assert f'id="{anchor}"' in text
    # No expenses in this (empty) month: no dead links to missing sections.
    assert 'href="#spending"' not in nav and 'href="#movers"' not in nav


def test_net_worth_fragment_shows_start_high_low_and_change(client):
    _create_account(client, starting_balance="1000.00")
    # Relative to today: the 1M range opens 30 days back, on the income's day.
    today = date.today()
    _create_transaction(
        client,
        date=(today - timedelta(days=30)).isoformat(),
        type="income",
        category="Salary",
        amount="500",
    )
    _create_transaction(
        client,
        date=(today - timedelta(days=26)).isoformat(),
        type="expense",
        category="Rent",
        amount="800",
    )

    html = client.get("/reports/net-worth?range=1M&account_id=").text

    stats = html.split('class="nw-stats"')[1]
    assert "1,500.00" in stats  # high
    assert "700.00" in stats  # low and current
    # The range opens on the start day's closing balance (1,500), so it fell by 800.
    assert "−800.00" in stats
    assert "−53.33%" in stats


def _two_expense_eras(client):
    """Rent two years ago, Groceries today."""
    _create_account(client)
    today = date.today()
    _create_transaction(
        client,
        date=date(today.year - 2, 1, 15).isoformat(),
        type="expense",
        category="Rent",
        amount="900",
    )
    _create_transaction(
        client,
        date=today.isoformat(),
        type="expense",
        category="Groceries",
        amount="20",
    )


def _table_and_treemap(html):
    """The overview's category table and treemap sections' text, apart."""
    table, treemap = html.split('aria-label="Spending breakdown period"')
    return table.split('aria-label="Top spending categories period"')[1], treemap


def test_spending_categories_period_tabs_filter_the_table(client):
    _two_expense_eras(client)

    table, _ = _table_and_treemap(client.get("/reports").text)
    assert "Rent" in table and "Groceries" in table  # all time by default

    table, _ = _table_and_treemap(
        client.get("/reports", params={"cat_period": "1y"}).text
    )
    assert "Groceries" in table and "Rent" not in table


def test_treemap_has_its_own_period_independent_of_the_table(client):
    _two_expense_eras(client)

    table, treemap = _table_and_treemap(
        client.get("/reports", params={"tm_period": "1m"}).text
    )

    assert "Rent" in table  # table still all time
    assert "Rent" not in treemap and "Groceries" in treemap


def test_period_tabs_keep_the_other_cards_choice_and_sort(client):
    _two_expense_eras(client)

    text = client.get(
        "/reports", params={"cat_period": "3m", "tm_period": "6m", "cat_sort": "count"}
    ).text

    assert "cat_sort=count&amp;cat_dir=desc&amp;cat_period=1y&amp;tm_period=6m" in text
    assert "cat_period=3m&amp;tm_period=1m" in text


def test_spending_categories_unknown_period_falls_back_to_all_time(client):
    _two_expense_eras(client)

    table, _ = _table_and_treemap(
        client.get("/reports", params={"cat_period": "bogus"}).text
    )

    assert "Rent" in table


def test_empty_period_keeps_the_tabs_so_the_filter_can_be_changed_back(client):
    _create_account(client)
    _create_transaction(
        client,
        date=date(date.today().year - 2, 1, 15).isoformat(),
        type="expense",
        category="Rent",
        amount="900",
    )

    text = client.get("/reports", params={"cat_period": "1m"}).text

    assert "No expenses in this period." in text
    assert 'aria-label="Top spending categories period"' in text


def test_category_links_carry_the_period_as_a_date_range(client):
    _two_expense_eras(client)

    text = client.get("/reports", params={"cat_period": "1m"}).text

    assert f"date_to={date.today().isoformat()}" in text


def test_period_tabs_and_sort_headers_swap_in_place_instead_of_reloading(client):
    _two_expense_eras(client)

    text = client.get("/reports").text

    assert 'id="overview-categories"' in text
    assert text.count('hx-select="#overview-categories"') >= 10  # 2x5 tabs + headers
    assert 'hx-push-url="true"' in text


def test_net_worth_three_month_range_sits_between_one_and_six_and_trims_older_days(
    client,
):
    from datetime import timedelta

    _create_account(client, starting_balance="0.00")
    today = date.today()
    _create_transaction(
        client,
        date=(today - timedelta(days=150)).isoformat(),
        type="income",
        category="Salary",
        amount="100",
    )
    _create_transaction(
        client,
        date=(today - timedelta(days=10)).isoformat(),
        type="income",
        category="Salary",
        amount="50",
    )

    three = client.get("/reports/net-worth?range=3M&account_id=").text
    six = client.get("/reports/net-worth?range=6M&account_id=").text

    tabs = [k for k in ("1M", "3M", "6M") if f">{k}</button>" in three]
    assert tabs == ["1M", "3M", "6M"]
    assert three.index(">3M<") < three.index(">6M<")
    points = lambda html: html.split("data-points")[1].split("'>")[0]  # noqa: E731
    # The 150-day-old step is outside 3M's window but inside 6M's.
    old = today - timedelta(days=150)
    label = f"{old.day} {old:%b} {old.year}"
    assert label not in points(three)
    assert label in points(six)
