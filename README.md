# 🛒 Instacart ELT Pipeline & Analytics Dashboard (dbt + DuckDB + Streamlit)

An end-to-end local data engineering and analytics project that ingests **32.4+ million rows** of Instacart grocery order data into **DuckDB** using **dbt**, transforms raw normalized CSVs into a dimensional **Star Schema**, validates data quality with automated tests, and serves an interactive **Streamlit** dashboard.

---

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
instacart_duckdb/
├── data/                   # Raw CSV files (ignored by Git)
├── models/
│   ├── staging/            # 1:1 raw-to-staged models & schema tests
│   ├── marts/              # Star schema dimensions, facts & schema tests
│   └── sources.yml         # DuckDB read_csv external source definitions
├── app.py                  # Interactive Streamlit + Plotly dashboard
├── dbt_project.yml         # dbt project configuration
├── environment.yml         # Conda environment specification
├── requirements.txt        # Python pip dependencies
└── README.md
```

---

## 🚀 Quickstart Guide

### 1. Clone the Repository
```bash
git clone https://github.com<your-username>/instacart_duckdb.git
cd instacart_duckdb
```

### 2. Set Up the Python Environment
Choose either **Conda** or **pip** to install `dbt-core`, `dbt-duckdb`, `duckdb`, `streamlit`, and `plotly`:

* **Using Conda:**
  ```bash
  conda env create -f environment.yml
  conda activate instacart-dbt
  ```

* **Using `pip`:**
  ```bash
  python -m venv .venv
  source .venv/bin/activate        # On Windows: .venv\Scripts\activate
  pip install -r requirements.txt
  ```

### 3. Download the Raw Data
Download the public [Instacart Market Basket Analysis dataset](https://kaggle.com) and place the five CSV files inside a `data/` folder in the project root:
* `data/aisles.csv`
* `data/departments.csv`
* `data/order_products.csv` *(combine `prior` and `train` or rename `order_products__prior.csv`)*
* `data/orders.csv`
* `data/products.csv`

### 4. Configure `profiles.yml`
Add the following profile to `~/.dbt/profiles.yml` (or your project root):

```yaml
instacart_duckdb:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: 'instacart.duckdb'
      threads: 4
      settings:
        memory_limit: '8GB'
        preserve_insertion_order: false
```

### 5. Build the Warehouse & Run Tests
Execute `dbt build` to ingest the CSVs, build all staging and marts tables, and run primary/foreign key tests across all 32+ million rows:

```bash
dbt build
```

*(Optional)* Generate and view dbt's interactive data lineage documentation:
```bash
dbt docs generate && dbt docs serve
```

### 6. Launch the Analytics Dashboard
Once `instacart.duckdb` is built, start the Streamlit web app:

```bash
streamlit run app.py
```

---

## 📊 Dashboard Highlights
* **Customer Segmentation:** Dynamically filter all KPIs and charts by `Power Shopper` (20+ orders), `Regular` (5–19 orders), and `Casual` (<5 orders).
* **Operations Capacity:** Analyze order volume by day of the week to optimize shopper and delivery staffing.
* **Churn Prevention:** Track reorder window distributions (`days_since_prior_order`) to identify optimal push-notification triggers.
* **Checkout Upsell Opportunities:** Compare average add-to-cart sequence against reorder rates across aisles to separate early-cart staples from late-cart impulse buys.

