
# ELT Pipeline & Analytics Dashboard (Bigquery + dbt) #

## Data Architecture

This project follows a two-layer dbt transformation workflow:

1. **Staging Layer (`models/staging/`):** Uses `raw_instacart` datasets.

2. **Marts Layer (`models/marts/`):** Denormalizes lookup tables and pre-aggregates metrics into a Kimball **Star Schema** optimized for fast analytical queries:
   * **`dim_products`:** Master product catalog enriched with cleaned aisle and department names (~50k rows).
   * **`fct_orders`:** Order-level fact table with day/hour timing attributes and pre-aggregated basket sizes (~3.4M rows).
   * **`fct_order_products`:** Line-item fact table capturing every product added to an order (~32.4M rows).

## Note: raw_instacart

# 1. Compress all your Instacart CSV files locally (keeps original .csv files)
```
gzip -k *.csv
```
# 2. Load the 32M-row file into BigQuery (BigQuery auto-unzips .gz files)
```
bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  raw_instacart.order_products_prior ./order_products__prior.csv.gz
```
# 3. Load the remaining smaller Instacart CSVs
```
bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  raw_instacart.orders ./orders.csv.gz

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  raw_instacart.products ./products.csv.gz

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  raw_instacart.aisles ./aisles.csv.gz

bq load --source_format=CSV --autodetect --skip_leading_rows=1 \
  raw_instacart.departments ./departments.csv.gz
```

---

## 📂 Repository Structure

```text
environment.yml         # Conda environment specification
elt-pipeline/
  └── instacart_bq/
      ├── models/
      │   ├── staging/            # 1:1 raw-to-staged models & schema tests
      │   ├── marts/              # Star schema dimensions, facts & schema tests
      │   └── sources.yml         # raw_instacart dataset
      ├── app.py                  # Interactive Streamlit + Plotly dashboard
      ├── dbt_project.yml         # dbt project configuration
      ├── profiles.yml            # dbt profiles configuration
      ├── packages.yml            # dbt packages configuration
      └── README.md
```

---

## 🚀 Quickstart Guide

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/dsai7module2prj
cd elt-pipeline/instacart_bq
```

### 2. Configure `profiles.yml`
Add the following profile to `profiles.yml` (project root):

```yaml
instacart_bq: # This must match the 'profile:' key in your dbt_project.yml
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

### 3. Configure `packages.yml`
Add the following profile to `packages.yml` (project root):

```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.1.0", "<2.0.0"]
  - package: metaplane/dbt_expectations
    version: [">=0.10.0", "<0.11.0"]
```

### 4. Build the Warehouse & Run Tests
Create instacart_analytics datasets in Bigquery.

### 5. Build the Warehouse & Run Tests
Execute `dbt deps` to install dbt_utils and dbt_expecations packages.
Execute `dbt build`, build all staging and marts tables, and run primary/foreign key tests across all 32+ million rows.

```bash
dbt deps
```

```bash
dbt build
```

### 5. Launch the Analytics Dashboard
Once `instacart_analytics` is being populated with tables, start the Streamlit web app:

```bash
streamlit run app.py
```

![dashboard](./assets/dashboard.jpg)
