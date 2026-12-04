# 🛒 Instacart ELT Pipeline & Analytics Dashboard

An end-to-end data engineering and analytics project that ingests **32.4+ million rows** of Instacart grocery order data.  There are two sets of ELT pipeline being explored.

First ELT Pipeline (DuckDB + dbt):

The **DuckDB** using **dbt**, transforms raw normalized CSVs into a dimensional **Star Schema**, validates data quality with automated tests, and serves an interactive **Streamlit** dashboard.

Second ELT Pipeline (Bigquery + dbt):

The **Bigquery** using **dbt**, transforms raw normalized CSVs into a dimensional **Star Schema**, validates data quality with automated tests, and serves an interactive **Streamlit** dashboard.

---

Challenges & Limitations:
During the implementation phase, we evaluated Meltano for orchestrating our ELT pipeline. However, we encountered pipeline failures caused by network instability and connection timeouts during long-running data extraction tasks. This highlighted the importance of fault tolerance and state management in data engineering workflows.

```
meltano init meltano_bq
cd meltano_bq
meltano add tap-csv
meltano add target-bigquery

# Test configurations
meltano config test tap-csv
meltano config test target-bigquery

# Run the EL pipeline
meltano run tap-csv target-bigquery
```

---

### 1. Set Up the Python Environment
Choose either **Conda** or **pip** to

(1) install `dbt-core`, `dbt-duckdb` and `duckdb` 

(2) install `dbt-bigquery`, `google-cloud-bigquery-storage`, `google-cloud-bigquery`, `db-dtypes`, and `pandas-gbq`

(3) install `streamlit`, and `plotly`

[environment](./environment.yml)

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

### 2. Download the Raw Data
Download the public [Instacart Market Basket Analysis dataset](https://kaggle.com) and place the five CSV files inside a `data/` folder in the project root:
* `data/aisles.csv`
* `data/departments.csv`
* `data/order_products.csv` *(combine `prior` and `train` or rename `order_products__prior.csv`)*
* `data/orders.csv`
* `data/products.csv`


---

[DuckDB_dbt](./duckdb_dbt.md)

---

[Bigquery_dbt](./bigquery_dbt.md)

---

## 📊 Dashboard Highlights
* **Customer Segmentation:** Dynamically filter all KPIs and charts by `Power Shopper` (20+ orders), `Regular` (5–19 orders), and `Casual` (<5 orders).
* **Operations Capacity:** Analyze order volume by day of the week to optimize shopper and delivery staffing.
* **Churn Prevention:** Track reorder window distributions (`days_since_prior_order`) to identify optimal push-notification triggers.
* **Checkout Upsell Opportunities:** Compare average add-to-cart sequence against reorder rates across aisles to separate early-cart staples from late-cart impulse buys.



---

Reflection / Evaluation:
Testing Meltano revealed practical challenges with real-world data pipelines, specifically how transient network interruptions and API timeouts can break data ingestion. Troubleshooting these failures deepened my understanding of incremental state bookmarks and retry mechanisms in modern ELT tools.
