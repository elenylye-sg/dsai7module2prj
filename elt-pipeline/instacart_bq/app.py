import os
import streamlit as st
import pandas as pd
import plotly.express as px
from google.cloud import bigquery
from dotenv import load_dotenv

# -----------------------------------------------------------------------------
# 1. ENVIRONMENT & OAUTH SETUP (NO CREDENTIALS FILE PATH)
# -----------------------------------------------------------------------------
load_dotenv()  # Automatically loads GCP_PROJECT_ID from a local .env file
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")  # Returns None if not set, falling back to gcloud default
BQ_DATASET = "instacart_analytics"  # Your target BigQuery dataset

# -----------------------------------------------------------------------------
# 2. PAGE CONFIGURATION & EXECUTIVE STYLING
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Instacart Executive Intelligence Suite",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .exec-card {
        background-color: #f8fafc;
        border-left: 5px solid #0AAD0A;
        padding: 16px 20px;
        border-radius: 8px;
        margin-bottom: 16px;
    }
    .exec-title {
        font-weight: 700;
        color: #0f172a;
        font-size: 1.05rem;
        margin-bottom: 4px;
    }
    .exec-body {
        color: #334155;
        font-size: 0.95rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# 3. NON-HANGING DATA ENGINE (REST MODE + TIMEOUT + CACHING)
# -----------------------------------------------------------------------------
@st.cache_resource
def get_data_client() -> bigquery.Client:
    """Initialize client using ambient OAuth / gcloud application-default login."""
    return bigquery.Client(project=GCP_PROJECT_ID)


@st.cache_data(ttl=1800, show_spinner="Fetching executive intelligence...")
def load_data(sql: str) -> pd.DataFrame:
    """
    Run query with explicit timeout and create_bqstorage_client=False
    to prevent gRPC / multiprocessing deadlocks inside Streamlit.
    """
    client = get_data_client()
    query_job = client.query(sql, timeout=60)
    result = query_job.result(timeout=60)
    return result.to_dataframe(create_bqstorage_client=False)


try:
    client = get_data_client()
    TABLE_PREFIX = f"`{client.project}.{BQ_DATASET}" if client.project else f"`{BQ_DATASET}"
except Exception:
    st.error(
        "🔒 **Authentication Required:** Please authenticate your local session "
        "(`gcloud auth application-default login`) and refresh this page."
    )
    st.stop()

# -----------------------------------------------------------------------------
# 4. SIDEBAR EXECUTIVE CONTROLS
# -----------------------------------------------------------------------------
st.sidebar.markdown("## 🛒 Instacart Intelligence")
st.sidebar.markdown("### 🎯 Executive View Controls")

# Using radio instead of st.tabs prevents Streamlit from running Tab 1 & Tab 2 queries simultaneously
active_briefing = st.sidebar.radio(
    "Select Executive Briefing:",
    [
        "🚀 Briefing 1: Core Volume & Peak Windows",
        "🧩 Briefing 2: Low-Volume & Basket Bundling",
    ],
)

top_n = st.sidebar.slider(
    "Ranking Depth (Top / Bottom N)",
    min_value=5,
    max_value=25,
    value=10,
    step=5,
)

min_tail_volume = st.sidebar.slider(
    "Low-Volume Noise Filter (Min Units)",
    min_value=1,
    max_value=50,
    value=5,
)

if st.sidebar.button("🔄 Refresh Cache"):
    st.cache_data.clear()
    st.rerun()

# -----------------------------------------------------------------------------
# 5. EXECUTIVE HEADER & FAST NORTH-STAR KPI SCORECARD
# -----------------------------------------------------------------------------
st.title("🛒 Instacart Executive Intelligence Suite")
st.caption("Strategic Merchandising, Peak Fulfillment Capacity & Market Basket Affinity Briefing")

# Optimized KPI query: Derives all metrics in a single pass over fct_orders (3.4M rows instead of 33M rows!)
kpi_query = f"""
SELECT
    COUNT(order_id) AS total_orders,
    COUNT(DISTINCT user_id) AS unique_customers,
    SUM(basket_size) AS total_units_sold,
    ROUND(AVG(basket_size), 2) AS avg_basket_size,
    ROUND(AVG(reorder_ratio_pct), 2) AS avg_reorder_pct
FROM {TABLE_PREFIX}.fct_orders`
"""

try:
    df_kpi = load_data(kpi_query)
    if not df_kpi.empty:
        row = df_kpi.iloc[0]
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Total Orders Fulfilled", f"{int(row['total_orders']):,}")
        k2.metric("Total Units Sold", f"{int(row['total_units_sold']):,}")
        k3.metric("Active Customer Base", f"{int(row['unique_customers']):,}")
        k4.metric("Avg Basket Size", f"{row['avg_basket_size']:.1f} items")
        k5.metric("Habitual Reorder Rate", f"{row['avg_reorder_pct']:.1f}%")
except Exception as e:
    st.warning(f"Unable to load scorecard metrics: {e}")

st.divider()

# =============================================================================
# BRIEFING 1: BUSINESS REQUIREMENT 1
# Most ordered products, aisles, departments + peak ordering day & hour
# =============================================================================
if active_briefing.startswith("🚀"):
    # FAST PATTERN: Aggregate by integer IDs first (leveraging cluster_by), LIMIT, then join dim_products
    sql_top_products = f"""
    WITH agg AS (
        SELECT
            product_id,
            SUM(order_item_count) AS order_volume,
            ROUND(SAFE_DIVIDE(COUNTIF(is_reordered), COUNT(*)) * 100, 1) AS reorder_rate_pct
        FROM {TABLE_PREFIX}.fct_order_products`
        GROUP BY product_id
        ORDER BY order_volume DESC
        LIMIT {top_n}
    )
    SELECT
        p.product_name,
        p.aisle_name,
        p.department_name,
        a.order_volume,
        a.reorder_rate_pct
    FROM agg a
    INNER JOIN {TABLE_PREFIX}.dim_products` p
        ON a.product_id = p.product_id
    ORDER BY a.order_volume DESC
    """

    sql_top_aisles = f"""
    WITH agg AS (
        SELECT
            aisle_id,
            SUM(order_item_count) AS order_volume,
            ROUND(SAFE_DIVIDE(COUNTIF(is_reordered), COUNT(*)) * 100, 1) AS reorder_rate_pct
        FROM {TABLE_PREFIX}.fct_order_products`
        GROUP BY aisle_id
        ORDER BY order_volume DESC
        LIMIT {top_n}
    ),
    dim_aisle AS (
        SELECT DISTINCT aisle_id, aisle_name, department_name
        FROM {TABLE_PREFIX}.dim_products`
    )
    SELECT
        d.aisle_name,
        d.department_name,
        a.order_volume,
        a.reorder_rate_pct
    FROM agg a
    INNER JOIN dim_aisle d
        ON a.aisle_id = d.aisle_id
    ORDER BY a.order_volume DESC
    """

    sql_top_depts = f"""
    WITH agg AS (
        SELECT
            department_id,
            SUM(order_item_count) AS order_volume,
            ROUND(SAFE_DIVIDE(COUNTIF(is_reordered), COUNT(*)) * 100, 1) AS reorder_rate_pct
        FROM {TABLE_PREFIX}.fct_order_products`
        GROUP BY department_id
        ORDER BY order_volume DESC
        LIMIT {top_n}
    ),
    dim_dept AS (
        SELECT DISTINCT department_id, department_name
        FROM {TABLE_PREFIX}.dim_products`
    )
    SELECT
        d.department_name,
        a.order_volume,
        a.reorder_rate_pct
    FROM agg a
    INNER JOIN dim_dept d
        ON a.department_id = d.department_id
    ORDER BY a.order_volume DESC
    """

    df_top_prod = load_data(sql_top_products)
    df_top_aisle = load_data(sql_top_aisles)
    df_top_dept = load_data(sql_top_depts)

    if not df_top_prod.empty and not df_top_dept.empty and not df_top_aisle.empty:
        lead_prod = df_top_prod.iloc[0]
        lead_aisle = df_top_aisle.iloc[0]
        lead_dept = df_top_dept.iloc[0]
        st.markdown(
            f"""
            <div class="exec-card">
                <div class="exec-title">📌 Executive Takeaway — Core Demand Concentration</div>
                <div class="exec-body">
                    • <b>Top Revenue/Volume Anchor:</b> <b>{lead_prod['product_name']}</b> leads individual SKU volume with <b>{int(lead_prod['order_volume']):,}</b> units ordered and a <b>{lead_prod['reorder_rate_pct']}%</b> repeat purchase rate.<br>
                    • <b>Category Dominance:</b> <b>{lead_dept['department_name']}</b> is our #1 department (<b>{int(lead_dept['order_volume']):,}</b> units), anchored by the <b>{lead_aisle['aisle_name']}</b> aisle (<b>{int(lead_aisle['order_volume']):,}</b> units).
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.subheader(f"🏆 Top {top_n} Order Volume Leaders Across Merchandising Hierarchy")
    c_prod, c_aisle, c_dept = st.columns(3)

    with c_prod:
        fig_tp = px.bar(
            df_top_prod.sort_values("order_volume", ascending=True),
            x="order_volume",
            y="product_name",
            color="reorder_rate_pct",
            orientation="h",
            title=f"Top {top_n} Products (Colored by Reorder %)",
            labels={"order_volume": "Units Ordered", "product_name": "Product", "reorder_rate_pct": "Reorder %"},
            color_continuous_scale="Emrld",
            text_auto=".2s",
        )
        fig_tp.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_tp, width='stretch')

    with c_aisle:
        fig_ta = px.bar(
            df_top_aisle.sort_values("order_volume", ascending=True),
            x="order_volume",
            y="aisle_name",
            color="department_name",
            orientation="h",
            title=f"Top {top_n} Aisles (Colored by Department)",
            labels={"order_volume": "Units Ordered", "aisle_name": "Aisle", "department_name": "Department"},
            text_auto=".2s",
        )
        fig_ta.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10), showlegend=False)
        st.plotly_chart(fig_ta, width='stretch')

    with c_dept:
        fig_td = px.bar(
            df_top_dept.sort_values("order_volume", ascending=True),
            x="order_volume",
            y="department_name",
            color="reorder_rate_pct",
            orientation="h",
            title=f"Top {top_n} Departments (Colored by Reorder %)",
            labels={"order_volume": "Units Ordered", "department_name": "Department", "reorder_rate_pct": "Reorder %"},
            color_continuous_scale="Blues",
            text_auto=".2s",
        )
        fig_td.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_td, width='stretch')

    st.divider()

    # --- Peak Ordering Day (order_dow) & Hour Analysis (No Heatmap) ---
    st.subheader("⏰ Peak Ordering Days (`order_day_of_week`) & Hours (`order_hour_of_day`)")
    st.caption(
        "CTO & Operations Lens: Align system autoscaling, picker staffing, and inventory restocking to peak customer checkout windows."
    )

    f_col1, f_col2 = st.columns([1, 2])
    with f_col1:
        drill_level = st.selectbox(
            "Filter Demand Cadence By:",
            ["All Platform Volume", "Top Department", "Top Aisle", "Top Product"],
        )

    # FAST PATTERN: When viewing "All Platform Volume", query fct_orders (3.4M rows) instead of joining 33M rows!
    if drill_level == "All Platform Volume":
        selected_label = "Entire Platform"
        with f_col2:
            st.info("Displaying platform-wide ordering cadence across all categories.")
        sql_peak_timing = f"""
        SELECT
            order_day_of_week,
            order_day_name,
            order_hour_of_day,
            SUM(basket_size) AS item_volume
        FROM {TABLE_PREFIX}.fct_orders`
        GROUP BY 1, 2, 3
        ORDER BY order_day_of_week, order_hour_of_day
        """
    else:
        with f_col2:
            if drill_level == "Top Department":
                selected_label = st.selectbox("Choose Department:", df_top_dept["department_name"].tolist())
                safe_val = selected_label.replace("'", "\\'")
                sub_filter = f"department_id IN (SELECT DISTINCT department_id FROM {TABLE_PREFIX}.dim_products` WHERE department_name = '{safe_val}')"
            elif drill_level == "Top Aisle":
                selected_label = st.selectbox("Choose Aisle:", df_top_aisle["aisle_name"].tolist())
                safe_val = selected_label.replace("'", "\\'")
                sub_filter = f"aisle_id IN (SELECT DISTINCT aisle_id FROM {TABLE_PREFIX}.dim_products` WHERE aisle_name = '{safe_val}')"
            else:
                selected_label = st.selectbox("Choose Product:", df_top_prod["product_name"].tolist())
                safe_val = selected_label.replace("'", "\\'")
                sub_filter = f"product_id IN (SELECT product_id FROM {TABLE_PREFIX}.dim_products` WHERE product_name = '{safe_val}')"

        sql_peak_timing = f"""
        SELECT
            order_day_of_week,
            order_day_name,
            order_hour_of_day,
            SUM(order_item_count) AS item_volume
        FROM {TABLE_PREFIX}.fct_order_products`
        WHERE {sub_filter}
        GROUP BY 1, 2, 3
        ORDER BY order_day_of_week, order_hour_of_day
        """

    df_peak = load_data(sql_peak_timing)

    if not df_peak.empty:
        peak_cell = df_peak.loc[df_peak["item_volume"].idxmax()]
        df_by_day = (
            df_peak.groupby(["order_day_of_week", "order_day_name"], as_index=False)["item_volume"]
            .sum()
            .sort_values("order_day_of_week")
        )
        peak_day_row = df_by_day.loc[df_by_day["item_volume"].idxmax()]

        df_by_hour = (
            df_peak.groupby("order_hour_of_day", as_index=False)["item_volume"]
            .sum()
            .sort_values("order_hour_of_day")
        )
        peak_hour_row = df_by_hour.loc[df_by_hour["item_volume"].idxmax()]

        m1, m2, m3 = st.columns(3)
        m1.metric(
            "Peak Day of Week (order_dow)",
            f"{peak_day_row['order_day_name']} (DOW {int(peak_day_row['order_day_of_week'])})",
            f"{int(peak_day_row['item_volume']):,} units",
        )
        m2.metric(
            "Peak Hour of Day",
            f"{int(peak_hour_row['order_hour_of_day']):02d}:00",
            f"{int(peak_hour_row['item_volume']):,} units",
        )
        m3.metric(
            "Single Highest-Traffic Window",
            f"{peak_cell['order_day_name']} @ {int(peak_cell['order_hour_of_day']):02d}:00",
            f"{int(peak_cell['item_volume']):,} units",
        )

        d_col, h_col = st.columns(2)
        with d_col:
            fig_dow = px.bar(
                df_by_day,
                x="order_day_name",
                y="item_volume",
                title=f"Order Volume by Day of Week — {selected_label}",
                labels={"order_day_name": "Day of Week", "item_volume": "Units Ordered"},
                color="item_volume",
                color_continuous_scale="Greens",
                text_auto=".2s",
            )
            fig_dow.update_layout(showlegend=False)
            st.plotly_chart(fig_dow, width='stretch')

        with h_col:
            fig_hr = px.area(
                df_by_hour,
                x="order_hour_of_day",
                y="item_volume",
                title=f"Hourly Demand Curve (24-Hour Cycle) — {selected_label}",
                labels={"order_hour_of_day": "Hour of Day", "item_volume": "Units Ordered"},
                markers=True,
            )
            fig_hr.update_traces(line_color="#0AAD0A")
            st.plotly_chart(fig_hr, width='stretch')


# =============================================================================
# BRIEFING 2: BUSINESS REQUIREMENT 2
# Lowest sales volume products, aisles, departments + market basket companions
# =============================================================================
else:
    sql_low_products = f"""
    WITH agg AS (
        SELECT
            product_id,
            SUM(order_item_count) AS order_volume,
            ROUND(SAFE_DIVIDE(COUNTIF(is_reordered), COUNT(*)) * 100, 1) AS reorder_rate_pct
        FROM {TABLE_PREFIX}.fct_order_products`
        GROUP BY product_id
        HAVING order_volume >= {min_tail_volume}
        ORDER BY order_volume ASC, product_id ASC
        LIMIT {top_n}
    )
    SELECT
        p.product_id,
        p.product_name,
        p.aisle_name,
        p.department_name,
        a.order_volume,
        a.reorder_rate_pct
    FROM agg a
    INNER JOIN {TABLE_PREFIX}.dim_products` p
        ON a.product_id = p.product_id
    ORDER BY a.order_volume ASC, p.product_id ASC
    """

    sql_low_aisles = f"""
    WITH agg AS (
        SELECT
            aisle_id,
            SUM(order_item_count) AS order_volume,
            ROUND(SAFE_DIVIDE(COUNTIF(is_reordered), COUNT(*)) * 100, 1) AS reorder_rate_pct
        FROM {TABLE_PREFIX}.fct_order_products`
        GROUP BY aisle_id
        ORDER BY order_volume ASC
        LIMIT {top_n}
    ),
    dim_aisle AS (
        SELECT DISTINCT aisle_id, aisle_name, department_name
        FROM {TABLE_PREFIX}.dim_products`
    )
    SELECT
        a.aisle_id,
        d.aisle_name,
        d.department_name,
        a.order_volume,
        a.reorder_rate_pct
    FROM agg a
    INNER JOIN dim_aisle d
        ON a.aisle_id = d.aisle_id
    ORDER BY a.order_volume ASC
    """

    sql_low_depts = f"""
    WITH agg AS (
        SELECT
            department_id,
            SUM(order_item_count) AS order_volume,
            ROUND(SAFE_DIVIDE(COUNTIF(is_reordered), COUNT(*)) * 100, 1) AS reorder_rate_pct
        FROM {TABLE_PREFIX}.fct_order_products`
        GROUP BY department_id
        ORDER BY order_volume ASC
        LIMIT {top_n}
    ),
    dim_dept AS (
        SELECT DISTINCT department_id, department_name
        FROM {TABLE_PREFIX}.dim_products`
    )
    SELECT
        a.department_id,
        d.department_name,
        a.order_volume,
        a.reorder_rate_pct
    FROM agg a
    INNER JOIN dim_dept d
        ON a.department_id = d.department_id
    ORDER BY a.order_volume ASC
    """

    df_low_prod = load_data(sql_low_products)
    df_low_aisle = load_data(sql_low_aisles)
    df_low_dept = load_data(sql_low_depts)

    if not df_low_prod.empty and not df_low_aisle.empty and not df_low_dept.empty:
        low_a = df_low_aisle.iloc[0]
        low_d = df_low_dept.iloc[0]
        st.markdown(
            f"""
            <div class="exec-card" style="border-left-color: #f59e0b;">
                <div class="exec-title">📌 Executive Takeaway — Long-Tail SKU Rationalization & Bundling</div>
                <div class="exec-body">
                    • <b>Lowest Volume Department & Aisle:</b> <b>{low_d['department_name']}</b> ({int(low_d['order_volume']):,} units) and <b>{low_a['aisle_name']}</b> ({int(low_a['order_volume']):,} units) represent our smallest volume footprint.<br>
                    • <b>Strategic Action:</b> Pair slow-moving items in <b>"Frequently Bought With"</b> digital endcaps alongside the high-velocity anchor products identified below.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.subheader(f"📉 Bottom {top_n} Lowest-Volume Products, Aisles & Departments")
    lc_prod, lc_aisle, lc_dept = st.columns(3)

    with lc_prod:
        fig_lp = px.bar(
            df_low_prod.sort_values("order_volume", ascending=False),
            x="order_volume",
            y="product_name",
            color="reorder_rate_pct",
            orientation="h",
            title=f"Bottom {top_n} Products (Min {min_tail_volume} Units)",
            labels={"order_volume": "Units Ordered", "product_name": "Product", "reorder_rate_pct": "Reorder %"},
            color_continuous_scale="OrRd",
            text_auto=True,
        )
        fig_lp.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_lp, width='stretch')

    with lc_aisle:
        fig_la = px.bar(
            df_low_aisle.sort_values("order_volume", ascending=False),
            x="order_volume",
            y="aisle_name",
            color="department_name",
            orientation="h",
            title=f"Bottom {top_n} Aisles by Order Volume",
            labels={"order_volume": "Units Ordered", "aisle_name": "Aisle", "department_name": "Department"},
            text_auto=".2s",
        )
        fig_la.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10), showlegend=False)
        st.plotly_chart(fig_la, width='stretch')

    with lc_dept:
        fig_ld = px.bar(
            df_low_dept.sort_values("order_volume", ascending=False),
            x="order_volume",
            y="department_name",
            color="reorder_rate_pct",
            orientation="h",
            title=f"Bottom {top_n} Departments by Order Volume",
            labels={"order_volume": "Units Ordered", "department_name": "Department", "reorder_rate_pct": "Reorder %"},
            color_continuous_scale="YlOrBr",
            text_auto=".2s",
        )
        fig_ld.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_ld, width='stretch')

    st.divider()

    # --- Market Basket Co-Purchase Engine for Low-Volume Items ---
    st.subheader("🧺 Market Basket Affinity: What Are Low-Volume Items Purchased With?")
    st.caption(
        "CEO Growth Lens: Discover the exact high-velocity 'Anchor Products' that appear in the same checkout basket as underperforming items to power cross-sell promotions."
    )

    b_col1, b_col2 = st.columns([1, 2])
    with b_col1:
        affinity_mode = st.radio(
            "Inspect Basket Co-Purchases By:",
            [
                "Specific Low-Volume Product",
                "Specific Low-Volume Aisle",
                "Specific Low-Volume Department",
                "All Bottom N Products Combined",
            ],
        )

    target_where = "1=0"
    exclude_where = ""
    target_title = ""

    with b_col2:
        if affinity_mode == "Specific Low-Volume Product" and not df_low_prod.empty:
            options = {
                f"{r['product_name']} ({int(r['order_volume'])} units | {r['department_name']})": int(r["product_id"])
                for _, r in df_low_prod.iterrows()
            }
            target_title = st.selectbox("Select Low-Volume Product:", list(options.keys()))
            tid = options[target_title]
            target_where = f"op1.product_id = {tid}"
            exclude_where = f"AND op2.product_id != {tid}"

        elif affinity_mode == "Specific Low-Volume Aisle" and not df_low_aisle.empty:
            options = {
                f"{r['aisle_name']} ({int(r['order_volume']):,} units | {r['department_name']})": int(r["aisle_id"])
                for _, r in df_low_aisle.iterrows()
            }
            target_title = st.selectbox("Select Low-Volume Aisle:", list(options.keys()))
            tid = options[target_title]
            target_where = f"op1.aisle_id = {tid}"
            exclude_where = f"AND op2.aisle_id != {tid}"

        elif affinity_mode == "Specific Low-Volume Department" and not df_low_dept.empty:
            options = {
                f"{r['department_name']} ({int(r['order_volume']):,} units)": int(r["department_id"])
                for _, r in df_low_dept.iterrows()
            }
            target_title = st.selectbox("Select Low-Volume Department:", list(options.keys()))
            tid = options[target_title]
            target_where = f"op1.department_id = {tid}"
            exclude_where = f"AND op2.department_id != {tid}"

        elif not df_low_prod.empty:
            id_list = ", ".join(str(int(pid)) for pid in df_low_prod["product_id"].tolist())
            target_title = f"All Bottom {top_n} Low-Volume Products"
            target_where = f"op1.product_id IN ({id_list})"
            exclude_where = f"AND op2.product_id NOT IN ({id_list})"
            st.info(f"Aggregating companion baskets across all {top_n} lowest-volume products.")

    # FAST CO-PURCHASE QUERY: Aggregates integer product_ids first, then joins dim_products on only Top N rows
    sql_copurchase = f"""
    WITH target_baskets AS (
        SELECT DISTINCT order_id
        FROM {TABLE_PREFIX}.fct_order_products` op1
        WHERE {target_where}
    ),
    companion_counts AS (
        SELECT
            op2.product_id,
            COUNT(DISTINCT op2.order_id) AS shared_baskets,
            ROUND(
                SAFE_DIVIDE(
                    COUNT(DISTINCT op2.order_id),
                    (SELECT COUNT(*) FROM target_baskets)
                ) * 100,
                1
            ) AS basket_attach_rate_pct
        FROM target_baskets tb
        INNER JOIN {TABLE_PREFIX}.fct_order_products` op2
            ON tb.order_id = op2.order_id
        WHERE 1=1
            {exclude_where}
        GROUP BY op2.product_id
        ORDER BY shared_baskets DESC
        LIMIT {top_n}
    )
    SELECT
        p2.product_name AS companion_product,
        p2.aisle_name AS companion_aisle,
        p2.department_name AS companion_department,
        cc.shared_baskets,
        cc.basket_attach_rate_pct
    FROM companion_counts cc
    INNER JOIN {TABLE_PREFIX}.dim_products` p2
        ON cc.product_id = p2.product_id
    ORDER BY cc.shared_baskets DESC
    """

    df_co = load_data(sql_copurchase)

    if not df_co.empty:
        top_anchor = df_co.iloc[0]
        st.success(
            f"💡 **Recommended Cross-Sell Bundle:** Customers buying **{target_title}** most frequently pair it with "
            f"**{top_anchor['companion_product']}** ({top_anchor['companion_department']}), appearing in "
            f"**{top_anchor['basket_attach_rate_pct']}%** of those baskets (**{int(top_anchor['shared_baskets']):,}** shared orders)."
        )

        co_left, co_right = st.columns([3, 2])
        with co_left:
            fig_co = px.bar(
                df_co.sort_values("shared_baskets", ascending=True),
                x="shared_baskets",
                y="companion_product",
                color="basket_attach_rate_pct",
                orientation="h",
                title=f"Top Companion Anchor Products Bought With: {target_title}",
                labels={
                    "shared_baskets": "Shared Checkout Baskets",
                    "companion_product": "Companion Anchor Product",
                    "basket_attach_rate_pct": "Attach Rate %",
                },
                color_continuous_scale="Purples",
                text_auto=True,
            )
            fig_co.update_layout(yaxis_title=None, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig_co, width='stretch')

        with co_right:
            st.markdown("##### 📋 Bundle Affinity Scorecard")
            st.dataframe(
                df_co.rename(
                    columns={
                        "companion_product": "Companion Product",
                        "companion_aisle": "Aisle",
                        "companion_department": "Department",
                        "shared_baskets": "Shared Orders",
                        "basket_attach_rate_pct": "Basket Attach %",
                    }
                ),
                width='stretch',
                hide_index=True,
            )
    else:
        st.info("No multi-item companion baskets found for this selection (orders were single-item purchases).")
