
# ELT Pipeline & Analytics Dashboard (DuckDB + dbt) #

## 🏗️ Data Architecture

This project follows a two-layer dbt transformation workflow:

1. **Staging Layer (`models/staging/`):** Uses `dbt-duckdb` external sources (`read_csv`) to ingest raw CSV files into DuckDB's columnar storage with strict schema casting (`INTEGER`, `TEXT`, `FLOAT`) and column standardization.
2. **Marts Layer (`models/marts/`):** Denormalizes lookup tables and pre-aggregates metrics into a Kimball **Star Schema** optimized for fast analytical queries:
   * **`dim_products`:** Master product catalog enriched with cleaned aisle and department names (~50k rows).
   * **`dim_users`:** Customer behavioral dimension with lifetime orders, reorder rates, and loyalty tiers (`Power Shopper`, `Regular`, `Casual`) (~206k rows).
   * **`fct_orders`:** Order-level fact table with day/hour timing attributes and pre-aggregated basket sizes (~3.4M rows).
   * **`fct_order_items`:** Line-item fact table capturing every product added to an order (~32.4M rows).

---

## 📂 Repository Structure

```text
environment.yml         # Conda environment specification
requirements.txt        # Python pip dependencies
instacart-elt-pipeline/
  └── instacart_duckdb/
      ├── data/                   # Raw CSV files (ignored by Git)
      ├── models/
      │   ├── staging/            # 1:1 raw-to-staged models & schema tests
      │   ├── marts/              # Star schema dimensions, facts & schema tests
      │   └── sources.yml         # DuckDB read_csv external source definitions
      ├── app_dubkdb.py                  # Interactive Streamlit + Plotly dashboard
      ├── dbt_project.yml         # dbt project configuration
      ├── profiles.yml            # dbt profiles configuration
      └── README.md
```

---

## 🚀 Quickstart Guide

### 1. Clone the Repository
```bash
git clone https://github.com<your-username>/instacart_duckdb.git
cd instacart_duckdb
```

### 2. Configure `profiles.yml`
Add the following profile to `~/.dbt/profiles.yml` (or your project root):

```yaml
instacart_duckdb:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: 'instacart.duckdb'
      threads: 4
```

### 3. Build the Warehouse & Run Tests
Execute `dbt build` to ingest the CSVs, build all staging and marts tables, and run primary/foreign key tests across all 32+ million rows:

```bash
dbt build
```

*(Optional)* Generate and view dbt's interactive data lineage documentation:
```bash
dbt docs generate && dbt docs serve
```

### 4. Launch the Analytics Dashboard
Once `instacart.duckdb` is built, start the Streamlit web app:

```bash
streamlit run app_duckdb.py
```
