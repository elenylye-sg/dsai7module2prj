import os
import duckdb
import streamlit as st
import pandas as pd
import plotly.express as px

# -----------------------------------------------------------------------------
# 1. PAGE CONFIGURATION & EXECUTIVE STYLING
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Instacart Executive Strategy Dashboard",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; max-width: 96%; }
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 14px 18px;
        border-radius: 10px;
    }
    .exec-card {
        background-color: #f1f5f9;
        border-left: 4px solid #0f766e;
        padding: 14px 18px;
        border-radius: 6px;
        margin-top: 10px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 2. SILENT BACKGROUND DATABASE CONFIGURATIONS
# -----------------------------------------------------------------------------
# Standardized paths for production deployment
DEFAULT_DB_PATH = "instacart.duckdb"
DEFAULT_SCHEMA_NAME = "main"

# Central silent SQL filter excluding non-core / catch-all catalog categories
VALID_CATALOG_FILTER = """
    LOWER(TRIM(p.aisle_name)) NOT IN ('missing', 'other')
    AND LOWER(TRIM(p.department_name)) NOT IN ('missing', 'bulk', 'other')
"""

@st.cache_resource
def get_duckdb_connection(db_path: str):
    """Creates a thread-safe, read-only DuckDB connection silently."""
    if not os.path.exists(db_path):
        return None
    return duckdb.connect(database=db_path, read_only=True)


@st.cache_data
def detect_mart_schema(db_path: str) -> str:
    """Finds the schema containing fct_order_products, fct_orders, and dim_products."""
    con = get_duckdb_connection(db_path)
    if con is None:
        return DEFAULT_SCHEMA_NAME
    query = """
        SELECT table_schema
        FROM information_schema.tables
        WHERE table_name IN ('fct_orders', 'fct_order_products', 'dim_products')
        GROUP BY table_schema
        HAVING COUNT(DISTINCT table_name) = 3
        ORDER BY CASE WHEN table_schema = 'main' THEN 0 ELSE 1 END
        LIMIT 1
    """
    try:
        res = con.execute(query).fetchone()
        return res[0] if res else DEFAULT_SCHEMA_NAME
    except Exception:
        return DEFAULT_SCHEMA_NAME


# -----------------------------------------------------------------------------
# 3. DUCKDB SQL QUERIES (SILENT CORE-CATALOG FILTERING)
# -----------------------------------------------------------------------------
@st.cache_data
def get_executive_kpis(db_path: str, schema: str) -> dict:
    con = get_duckdb_connection(db_path)
    sql = f"""
        WITH valid_products AS (
            SELECT product_id
            FROM {schema}.dim_products p
            WHERE {VALID_CATALOG_FILTER}
        )
        SELECT
            COUNT(DISTINCT op.order_id) AS total_orders,
            COUNT(*) AS total_units_sold,
            COUNT(DISTINCT op.product_id) AS active_skus,
            (SELECT ROUND(AVG(basket_size), 2) FROM {schema}.fct_orders) AS avg_basket_size,
            (SELECT ROUND(AVG(reorder_ratio_pct), 1) FROM {schema}.fct_orders) AS avg_reorder_pct
        FROM {schema}.fct_order_products op
        JOIN valid_products vp ON op.product_id = vp.product_id
    """
    row = con.execute(sql).fetchone()
    return {
        "total_orders": row[0] or 0,
        "total_units_sold": row[1] or 0,
        "active_skus": row[2] or 0,
        "avg_basket_size": row[3] or 0.0,
        "avg_reorder_pct": row[4] or 0.0,
    }


@st.cache_data
def get_volume_and_peaks(
    db_path: str,
    schema: str,
    entity_col: str,
    sort_dir: str = "DESC",
    limit_n: int = 10,
    min_orders: int = 1
) -> pd.DataFrame:
    """
    Requirement (1) & (2):
    Calculates order volume, unit volume, reorder %, peak ordering day,
    and peak ordering hour for Product, Aisle, or Department.
    """
    con = get_duckdb_connection(db_path)
    sql = f"""
        WITH base AS (
            SELECT
                p.{entity_col} AS entity_name,
                op.order_id,
                op.order_day_name,
                op.order_hour_of_day,
                op.is_reordered
            FROM {schema}.fct_order_products op
            JOIN {schema}.dim_products p ON op.product_id = p.product_id
            WHERE {VALID_CATALOG_FILTER}
        ),
        entity_totals AS (
            SELECT
                entity_name,
                COUNT(DISTINCT order_id) AS total_orders,
                COUNT(*) AS total_units,
                ROUND(AVG(CASE WHEN is_reordered THEN 1.0 ELSE 0.0 END) * 100, 1) AS reorder_rate_pct
            FROM base
            GROUP BY 1
            HAVING COUNT(DISTINCT order_id) >= {int(min_orders)}
            ORDER BY total_orders {sort_dir}, total_units {sort_dir}
            LIMIT {int(limit_n)}
        ),
        peak_dow AS (
            SELECT
                b.entity_name,
                b.order_day_name AS peak_day,
                COUNT(DISTINCT b.order_id) AS dow_orders
            FROM base b
            JOIN entity_totals et ON b.entity_name = et.entity_name
            GROUP BY 1, 2
            QUALIFY ROW_NUMBER() OVER (PARTITION BY b.entity_name ORDER BY dow_orders DESC) = 1
        ),
        peak_hr AS (
            SELECT
                b.entity_name,
                b.order_hour_of_day AS peak_hour,
                COUNT(DISTINCT b.order_id) AS hr_orders
            FROM base b
            JOIN entity_totals et ON b.entity_name = et.entity_name
            GROUP BY 1, 2
            QUALIFY ROW_NUMBER() OVER (PARTITION BY b.entity_name ORDER BY hr_orders DESC) = 1
        )
        SELECT
            et.entity_name,
            et.total_orders,
            et.total_units,
            et.reorder_rate_pct,
            pd.peak_day,
            PRINTF('%02d:00', ph.peak_hour) AS peak_hour_formatted
        FROM entity_totals et
        LEFT JOIN peak_dow pd ON et.entity_name = pd.entity_name
        LEFT JOIN peak_hr ph ON et.entity_name = ph.entity_name
        ORDER BY et.total_orders {sort_dir}, et.total_units {sort_dir}
    """
    return con.execute(sql).df()


@st.cache_data
def get_dow_hour_intensity(
    db_path: str,
    schema: str,
    entity_col: str,
    entity_value: str
) -> pd.DataFrame:
    """Returns Day of Week x Hour of Day order metrics sorted chronologically for line charts."""
    con = get_duckdb_connection(db_path)
    filter_clause = ""
    params = []
    if entity_value != "All Core Catalog":
        filter_clause = f"AND p.{entity_col} = ?"
        params.append(entity_value)

    sql = f"""
        SELECT
            op.order_day_name,
            op.order_hour_of_day,
            COUNT(DISTINCT op.order_id) AS total_orders
        FROM {schema}.fct_order_products op
        JOIN {schema}.dim_products p ON op.product_id = p.product_id
        WHERE {VALID_CATALOG_FILTER}
          {filter_clause}
        GROUP BY 1, 2
        ORDER BY op.order_hour_of_day ASC
    """
    return con.execute(sql, params).df()


@st.cache_data
def get_low_volume_co_purchases(
    db_path: str,
    schema: str,
    entity_col: str,
    limit_n: int = 10,
    min_orders: int = 1,
    top_k_companions: int = 3
) -> pd.DataFrame:
    """
    Requirement (2):
    Finds the lowest-volume core Products, Aisles, or Departments and identifies
    the top K companion products most frequently purchased in the same order.
    """
    con = get_duckdb_connection(db_path)
    sql = f"""
        WITH valid_products AS (
            SELECT product_id, product_name, aisle_name, department_name
            FROM {schema}.dim_products p
            WHERE {VALID_CATALOG_FILTER}
        ),
        lowest_entities AS (
            SELECT
                vp.{entity_col} AS target_entity,
                COUNT(DISTINCT op.order_id) AS entity_orders
            FROM {schema}.fct_order_products op
            JOIN valid_products vp ON op.product_id = vp.product_id
            GROUP BY 1
            HAVING COUNT(DISTINCT op.order_id) >= {int(min_orders)}
            ORDER BY entity_orders ASC
            LIMIT {int(limit_n)}
        ),
        target_orders AS (
            SELECT DISTINCT
                le.target_entity,
                le.entity_orders,
                op.order_id,
                op.product_id AS target_product_id
            FROM lowest_entities le
            JOIN valid_products vp ON vp.{entity_col} = le.target_entity
            JOIN {schema}.fct_order_products op ON op.product_id = vp.product_id
        ),
        co_occurrences AS (
            SELECT
                to_ord.target_entity,
                to_ord.entity_orders,
                vp2.product_name AS companion_product,
                vp2.aisle_name AS companion_aisle,
                vp2.department_name AS companion_department,
                COUNT(DISTINCT to_ord.order_id) AS shared_orders
            FROM target_orders to_ord
            JOIN {schema}.fct_order_products op2
              ON to_ord.order_id = op2.order_id
             AND to_ord.target_product_id != op2.product_id
            JOIN valid_products vp2
              ON op2.product_id = vp2.product_id
            GROUP BY 1, 2, 3, 4, 5
        )
        SELECT
            target_entity,
            entity_orders,
            ROW_NUMBER() OVER (PARTITION BY target_entity ORDER BY shared_orders DESC) AS affinity_rank,
            companion_product,
            companion_aisle,
            companion_department,
            shared_orders
        FROM co_occurrences
        QUALIFY affinity_rank <= {int(top_k_companions)}
        ORDER BY entity_orders ASC, target_entity, affinity_rank ASC
    """
    return con.execute(sql).df()


@st.cache_data
def get_cart_addition_sequence(
    db_path: str,
    schema: str,
    limit_n: int = 15,
    min_orders: int = 20
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Requirement (3):
    Returns first-to-cart top lists and average cart addition sequence metrics.
    """
    con = get_duckdb_connection(db_path)

    base_cte = f"""
        WITH product_seq AS (
            SELECT
                p.product_id,
                p.product_name,
                p.aisle_name,
                p.department_name,
                COUNT(DISTINCT op.order_id) AS total_orders,
                COUNT(*) FILTER (WHERE op.add_to_cart_order = 1) AS first_in_cart_count,
                ROUND(
                    COUNT(*) FILTER (WHERE op.add_to_cart_order = 1) * 100.0 / NULLIF(COUNT(*), 0),
                    2
                ) AS first_in_cart_pct,
                ROUND(AVG(op.add_to_cart_order), 2) AS avg_add_to_cart_order,
                ROUND(MEDIAN(op.add_to_cart_order), 1) AS median_add_to_cart_order,
                ROUND(AVG(CASE WHEN op.is_reordered THEN 1.0 ELSE 0.0 END) * 100, 1) AS reorder_rate_pct
            FROM {schema}.fct_order_products op
            JOIN {schema}.dim_products p ON op.product_id = p.product_id
            WHERE {VALID_CATALOG_FILTER}
            GROUP BY 1, 2, 3, 4
            HAVING COUNT(DISTINCT op.order_id) >= {int(min_orders)}
        )
    """

    sql_first = base_cte + f"""
        SELECT * FROM product_seq
        ORDER BY first_in_cart_count DESC, total_orders DESC
        LIMIT {int(limit_n)}
    """

    sql_earliest_avg = base_cte + f"""
        SELECT * FROM product_seq
        ORDER BY avg_add_to_cart_order ASC, total_orders DESC
        LIMIT {int(limit_n)}
    """

    sql_dept_seq = f"""
        SELECT
            p.department_name,
            COUNT(DISTINCT op.order_id) AS total_orders,
            COUNT(*) FILTER (WHERE op.add_to_cart_order = 1) AS first_in_cart_count,
            ROUND(AVG(op.add_to_cart_order), 2) AS avg_add_to_cart_order
        FROM {schema}.fct_order_products op
        JOIN {schema}.dim_products p ON op.product_id = p.product_id
        WHERE {VALID_CATALOG_FILTER}
        GROUP BY 1
        ORDER BY avg_add_to_cart_order ASC
    """

    return (
        con.execute(sql_first).df(),
        con.execute(sql_earliest_avg).df(),
        con.execute(sql_dept_seq).df()
    )


# -----------------------------------------------------------------------------
# 4. INITIALIZE CONNECTION SILENTLY
# -----------------------------------------------------------------------------
con = get_duckdb_connection(DEFAULT_DB_PATH)
if con is None:
    st.error(
        f"⚠️ Database connection failure. File **`{DEFAULT_DB_PATH}`** was not found in "
        f"`{os.getcwd()}`. Please verify your file structure."
    )
    st.stop()

schema_name = detect_mart_schema(DEFAULT_DB_PATH)

# -----------------------------------------------------------------------------
# 5. SIDEBAR CONFIGURATION (EXECUTIVE POLISH: NO DATABASE INFRASTRUCTURE)
# -----------------------------------------------------------------------------
st.sidebar.title("🛒 Dashboard Parameters")
st.sidebar.caption("Fine-tune your analytics parameters for the presentation below:")

top_n = st.sidebar.slider(
    "Ranking Depth (Top / Bottom N)",
    min_value=5, max_value=25, value=10
)
min_orders_laggards = st.sidebar.number_input(
    "Min Orders for Low-Volume Products",
    min_value=1, max_value=500, value=10,
    help="Ensures low-volume analysis focuses on active SKUs with actionable co-purchase patterns."
)
min_orders_seq = st.sidebar.number_input(
    "Min Orders for Cart Sequence Analysis",
    min_value=5, max_value=5000, value=50,
)

# -----------------------------------------------------------------------------
# 6. EXECUTIVE HEADER & TOP-LINE KPIS
# -----------------------------------------------------------------------------
st.title("🛒 Instacart Executive Growth & Platform Strategy")
st.caption("CEO & CTO Decision Suite • Demand Velocity, Cross-Merchandising Opportunities, and Cart Funnel Optimization")

try:
    kpis = get_executive_kpis(DEFAULT_DB_PATH, schema_name)
except Exception as e:
    st.error(f"Error querying `{schema_name}` tables: {e}")
    st.stop()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Orders", f"{kpis['total_orders']:,}")
k2.metric("Total Units Sold", f"{kpis['total_units_sold']:,}")
k3.metric("Core Catalog SKUs", f"{kpis['active_skus']:,}")
k4.metric("Average Basket Size", f"{kpis['avg_basket_size']:.1f} items")
k5.metric("Customer Reorder Rate", f"{kpis['avg_reorder_pct']:.1f}%")

st.markdown("---")

# -----------------------------------------------------------------------------
# 7. BUSINESS REQUIREMENTS & STRATEGIC TABS
# -----------------------------------------------------------------------------
entity_map = {
    "Product": ("product_name", "Product"),
    "Aisle": ("aisle_name", "Aisle"),
    "Department": ("department_name", "Department")
}

tab1, tab2, tab3 = st.tabs([
    "📈 (1) Demand Leaders & Peak Load Windows",
    "🎯 (2) Underperforming Categories & Bundling",
    "🛒 (3) Cart Funnel & Search Ranking Strategy"
])

# =============================================================================
# TAB 1: MOST ORDERED PRODUCTS, AISLES, DEPARTMENTS & PEAK DAY/HOUR
# =============================================================================
with tab1:
    st.subheader("1. Core Demand Leaders & Peak Ordering Windows")

    t1_choice = st.radio(
        "Analyze Demand By:",
        list(entity_map.keys()),
        horizontal=True,
        key="t1_entity"
    )
    t1_col, t1_label = entity_map[t1_choice]

    top_df = get_volume_and_peaks(
        DEFAULT_DB_PATH, schema_name,
        entity_col=t1_col,
        sort_dir="DESC",
        limit_n=top_n,
        min_orders=1
    )

    if not top_df.empty:
        leader_name = top_df.iloc[0]["entity_name"]
        leader_orders = top_df.iloc[0]["total_orders"]
        leader_day = top_df.iloc[0]["peak_day"]
        leader_hr = top_df.iloc[0]["peak_hour_formatted"]

        st.markdown(f"""
        <div class="exec-card">
            <b>💡 Executive Takeaway ({t1_label} Level):</b> <b>{leader_name}</b> leads platform volume with <b>{leader_orders:,} orders</b>, peaking on <b>{leader_day} at {leader_hr}</b>.<br>
            • <b>CEO (Commercial & Supply Chain):</b> Align shopper fleet incentives, warehouse replenishment, and time-sensitive promotional push notifications 1–2 hours prior to the <b>{leader_day} {leader_hr}</b> surge.<br>
            • <b>CTO (Infrastructure & SRE):</b> Pre-scale checkout microservices, inventory caching, and search index replicas ahead of the late-morning weekend surge (10:00–15:00).
        </div>
        """, unsafe_allow_html=True)

    col_left, col_right = st.columns([1.25, 1])

    with col_left:
        fig_top = px.bar(
            top_df.sort_values("total_orders", ascending=True),
            x="total_orders",
            y="entity_name",
            orientation="h",
            color="reorder_rate_pct",
            color_continuous_scale="Tealgrn",
            text="total_orders",
            title=f"Top {len(top_df)} {t1_label}s by Order Volume",
            labels={
                "total_orders": "Distinct Orders",
                "entity_name": t1_label,
                "reorder_rate_pct": "Reorder %"
            }
        )
        fig_top.update_traces(texttemplate="%{text:,}", textposition="outside")
        fig_top.update_layout(height=440, margin=dict(l=10, r=40, t=50, b=20))
        st.plotly_chart(fig_top, use_container_width=True)

    with col_right:
        st.markdown(f"##### Peak Ordering Day & Hour ({t1_label})")
        st.dataframe(
            top_df.rename(columns={
                "entity_name": t1_label,
                "total_orders": "Orders",
                "total_units": "Units",
                "peak_day": "Peak Day",
                "peak_hour_formatted": "Peak Hour",
                "reorder_rate_pct": "Reorder %"
            })[[t1_label, "Orders", "Peak Day", "Peak Hour", "Reorder %"]],
            use_container_width=True,
            hide_index=True,
            height=400
        )

    st.markdown("---")
    st.markdown("#### 🕒 24-Hour Ordering Intensity by Day of Week")
    selected_trend_entity = st.selectbox(
        f"Filter Hourly Trajectory by {t1_label}:",
        ["All Core Catalog"] + top_df["entity_name"].tolist()
    )

    trend_raw = get_dow_hour_intensity(DEFAULT_DB_PATH, schema_name, t1_col, selected_trend_entity)
    day_order = ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    trend_raw["order_day_name"] = pd.Categorical(trend_raw["order_day_name"], categories=day_order, ordered=True)
    trend_raw = trend_raw.sort_values(["order_day_name", "order_hour_of_day"])

    fig_line = px.line(
        trend_raw,
        x="order_hour_of_day",
        y="total_orders",
        color="order_day_name",
        category_orders={"order_day_name": day_order},
        color_discrete_sequence=px.colors.qualitative.Safe,
        markers=True,
        title=f"24-Hour Order Trajectory Across Days of Week — {selected_trend_entity}",
        labels={
            "order_hour_of_day": "Hour of Day",
            "total_orders": "Distinct Orders",
            "order_day_name": "Day of Week"
        }
    )
    fig_line.update_layout(
        height=380,
        xaxis=dict(
            tickmode="linear",
            tick0=0,
            dtick=2,
            tickformat="%02d:00",
            title_text="Hour of Day (00:00 - 23:00)"
        ),
        yaxis=dict(title_text="Distinct Order Volume"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig_line, use_container_width=True)


# =============================================================================
# TAB 2: LOWEST SALES VOLUME & MARKET BASKET CO-PURCHASE AFFINITY
# =============================================================================
with tab2:
    st.subheader("2. Underperforming Core Categories & Co-Purchase Growth Levers")

    t2_choice = st.radio(
        "Identify Growth Opportunities By:",
        list(entity_map.keys()),
        horizontal=True,
        key="t2_entity",
        index=2  # Default directly to Department level for strategic overview
    )
    t2_col, t2_label = entity_map[t2_choice]

    effective_min_orders = min_orders_laggards if t2_col == "product_name" else 1

    low_df = get_volume_and_peaks(
        DEFAULT_DB_PATH, schema_name,
        entity_col=t2_col,
        sort_dir="ASC",
        limit_n=top_n,
        min_orders=effective_min_orders
    )

    companion_df = get_low_volume_co_purchases(
        DEFAULT_DB_PATH, schema_name,
        entity_col=t2_col,
        limit_n=top_n,
        min_orders=effective_min_orders,
        top_k_companions=3
    )

    if not low_df.empty and not companion_df.empty:
        lowest_entity = low_df.iloc[0]["entity_name"]
        top_companion = companion_df.iloc[0]["companion_product"]
        st.markdown(f"""
        <div class="exec-card">
            <b>💡 Executive Growth Playbook ({t2_label} Level):</b> Core {t2_label.lower()}s like <b>{lowest_entity}</b> suffer from low standalone discovery, but frequently ride along in baskets anchored by <b>{top_companion}</b>.<br>
            • <b>CEO (Merchandising & Margin Expansion):</b> Launch targeted multi-buy bundle promotions ("Buy {top_companion}, get 15% off {lowest_entity}") to lift category penetration without standalone ad spend.<br>
            • <b>CTO (Recommendation Engine):</b> Inject collaborative-filtering "Frequently Bought Together" carousels on high-traffic anchor product pages when cart embeddings match niche category buyers.
        </div>
        """, unsafe_allow_html=True)

    c_low1, c_low2 = st.columns([1, 1.35])

    with c_low1:
        fig_low = px.bar(
            low_df.sort_values("total_orders", ascending=False),
            x="total_orders",
            y="entity_name",
            orientation="h",
            color="total_orders",
            color_continuous_scale="Reds",
            text="total_orders",
            title=f"Lowest-Volume Core {t2_label}s (Expansion Candidates)",
            labels={"total_orders": "Distinct Orders", "entity_name": t2_label}
        )
        fig_low.update_traces(texttemplate="%{text:,}", textposition="outside")
        fig_low.update_layout(height=440, showlegend=False, coloraxis_showscale=False)
        st.plotly_chart(fig_low, use_container_width=True)

    with c_low2:
        st.markdown(f"##### 🤝 Top Anchor Products Purchased Alongside Low-Volume {t2_label}s")
        st.dataframe(
            companion_df.rename(columns={
                "target_entity": f"Low-Volume {t2_label}",
                "entity_orders": f"{t2_label} Orders",
                "affinity_rank": "Rank",
                "companion_product": "Purchased With (Anchor Product)",
                "companion_department": "Anchor Dept",
                "shared_orders": "Shared Orders"
            })[[
                f"Low-Volume {t2_label}", f"{t2_label} Orders", "Rank",
                "Purchased With (Anchor Product)", "Anchor Dept", "Shared Orders"
            ]],
            use_container_width=True,
            hide_index=True,
            height=400
        )


# =============================================================================
# TAB 3: CART ADDITION SEQUENCE (ADD_TO_CART_ORDER)
# =============================================================================
with tab3:
    st.subheader("3. Cart Addition Funnel & Search Personalization Strategy")

    first_df, earliest_avg_df, dept_seq_df = get_cart_addition_sequence(
        DEFAULT_DB_PATH, schema_name,
        limit_n=top_n,
        min_orders=min_orders_seq
    )

    if not first_df.empty and not dept_seq_df.empty:
        top_anchor_prod = first_df.iloc[0]["product_name"]
        top_anchor_cnt = first_df.iloc[0]["first_in_cart_count"]
        earliest_dept = dept_seq_df.iloc[0]["department_name"]
        latest_dept = dept_seq_df.iloc[-1]["department_name"]

        st.markdown(f"""
        <div class="exec-card">
            <b>💡 Executive Funnel Playbook:</b> <b>{top_anchor_prod}</b> is the #1 basket opener (added first in <b>{top_anchor_cnt:,} orders</b>). Across departments, <b>{earliest_dept}</b> initiates the shopping session while <b>{latest_dept}</b> is added near checkout.<br>
            • <b>CEO (Basket Building & AOV):</b> Protect pricing perception on #1 first-to-cart staples (Produce & Dairy) to win the initial session, then monetize late-sequence categories (<b>{latest_dept}</b>) via high-margin impulse placements.<br>
            • <b>CTO (UX & Search Ranking):</b> Surface high <code>first_in_cart_pct</code> staples in a 1-tap <b>"Quick Reorder"</b> landing module on app open, and dynamically shift recommendation weights toward late-sequence departments once cart size exceeds 5 items.
        </div>
        """, unsafe_allow_html=True)

    col_s1, col_s2 = st.columns(2)

    with col_s1:
        fig_first = px.bar(
            first_df.sort_values("first_in_cart_count", ascending=True),
            x="first_in_cart_count",
            y="product_name",
            orientation="h",
            color="first_in_cart_pct",
            color_continuous_scale="Blues",
            text="first_in_cart_count",
            title=f"Top {len(first_df)} Basket-Opening Products (Added #1 to Cart)",
            labels={
                "first_in_cart_count": "Orders Added First (#1 in Cart)",
                "product_name": "Product",
                "first_in_cart_pct": "% Added #1"
            }
        )
        fig_first.update_traces(texttemplate="%{text:,}", textposition="outside")
        fig_first.update_layout(height=440, margin=dict(l=10, r=40, t=50, b=20))
        st.plotly_chart(fig_first, use_container_width=True)

    with col_s2:
        fig_avg = px.bar(
            earliest_avg_df.sort_values("avg_add_to_cart_order", ascending=False),
            x="avg_add_to_cart_order",
            y="product_name",
            orientation="h",
            color="department_name",
            text="avg_add_to_cart_order",
            title=f"Earliest Average Cart Position (Min {min_orders_seq:,} Orders)",
            labels={
                "avg_add_to_cart_order": "Avg Cart Position (Lower = Added Earlier)",
                "product_name": "Product",
                "department_name": "Department"
            }
        )
        fig_avg.update_traces(textposition="outside")
        fig_avg.update_layout(height=440, margin=dict(l=10, r=40, t=50, b=20))
        st.plotly_chart(fig_avg, use_container_width=True)

    st.markdown("---")
    col_dept_seq, col_seq_table = st.columns([1.1, 1.2])

    with col_dept_seq:
        fig_dept_seq = px.bar(
            dept_seq_df.sort_values("avg_add_to_cart_order", ascending=False),
            x="avg_add_to_cart_order",
            y="department_name",
            orientation="h",
            color="avg_add_to_cart_order",
            color_continuous_scale="Teal_r",
            text="avg_add_to_cart_order",
            title="Average Cart Addition Position Across Core Departments",
            labels={
                "avg_add_to_cart_order": "Avg Cart Position (Early -> Late)",
                "department_name": "Department"
            }
        )
        fig_dept_seq.update_traces(textposition="outside")
        fig_dept_seq.update_layout(height=420, coloraxis_showscale=False)
        st.plotly_chart(fig_dept_seq, use_container_width=True)

    with col_seq_table:
        st.markdown("##### Product Cart Sequence Leaderboard")
        st.dataframe(
            first_df.rename(columns={
                "product_name": "Product",
                "department_name": "Department",
                "total_orders": "Total Orders",
                "first_in_cart_count": "Added #1 Count",
                "first_in_cart_pct": "Added #1 (%)",
                "avg_add_to_cart_order": "Avg Cart Order",
                "median_add_to_cart_order": "Median Cart Order"
            })[[
                "Product", "Department", "Total Orders",
                "Added #1 Count", "Added #1 (%)", "Avg Cart Order", "Median Cart Order"
            ]],
            use_container_width=True,
            hide_index=True,
            height=390
        )
