
# ELT Pipeline & Analytics Dashboard (Bigquery + dbt) #

## 🏗️ Data Architecture

This project follows a two-layer dbt transformation workflow:

1. **Staging Layer (`models/staging/`):** Uses `dbt-bigquey` console to ingest raw CSV files into Bigquery's storage with strict schema casting (`INT64`, `STRING`, `FLOAT64`) and column standardization.
2. **Marts Layer (`models/marts/`):** Denormalizes lookup tables and pre-aggregates metrics into a Kimball **Star Schema** optimized for fast analytical queries:
   * **`dim_products`:** Master product catalog enriched with cleaned aisle and department names (~50k rows).
   * **`dim_users`:** Customer behavioral dimension with lifetime orders, reorder rates, and loyalty tiers (`Power Shopper`, `Regular`, `Casual`) (~206k rows).
   * **`fct_orders`:** Order-level fact table with day/hour timing attributes and pre-aggregated basket sizes (~3.4M rows).
   * **`fct_order_items`:** Line-item fact table capturing every product added to an order (~32.4M rows).

```
bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  instacart_raw.order_products_prior ./order_products__prior.csv

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  instacart_raw.order_products_train ./order_products__train.csv

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  instacart_raw.orders ./orders.csv

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  instacart_raw.products ./products.csv

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  instacart_raw.aisles ./aisles.csv

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  instacart_raw.departments ./departments.csv
```

---

## 📂 Repository Structure

```text
environment.yml         # Conda environment specification
requirements.txt        # Python pip dependencies
├── instacart-elt-pipeline
    └── instacart_bq/
        ├── data/                   # Raw CSV files (ignored by Git)
        ├── models/
        │   ├── staging/            # 1:1 raw-to-staged models & schema tests
        │   ├── marts/              # Star schema dimensions, facts & schema tests
        |   └── sources.yml         # BigQuery raw dataset source definitions
        ├── app.py                  # Interactive Streamlit + Plotly dashboard
        ├── dbt_project.yml         # dbt project configuration
        ├── profiles.yml            # dbt profiles configuration
        └── README.md
```

---

## 🚀 Quickstart Guide

### 1. Clone the Repository
```bash
git clone https://github.com<your-username>/instacart_duckdb.git
cd instacart_bq
```

### 2. Configure `profiles.yml`
Add the following profile to `~/.dbt/profiles.yml` (or your project root):

```yaml
instacart_bq:
  target: dev
  outputs:
    dev:
      type: bigquery
      method: oauth
      project: "{{ env_var('GCP_PROJECT_ID') }}"
      dataset: instacart_analytics
      location: US # Match the location of raw_instacart
      priority: interactive
      threads: 4
      timeout_seconds: 300
```

### 3. Build the Warehouse & Run Tests
Execute `dbt build` to build all staging and marts tables, and run primary/foreign key tests across all 32+ million rows:

```bash
dbt build
```

*(Optional)* Generate and view dbt's interactive data lineage documentation:
```bash
dbt docs generate && dbt docs serve
```

### 4. Launch the Analytics Dashboard
Once `instacart_analytics` is built, start the Streamlit web app:

```bash
streamlit run app.py
```
