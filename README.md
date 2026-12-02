# E-Commerce Sales Analytics ELT Pipeline

End-to-end ELT pipeline: **AWS S3 → Snowflake (RAW) → dbt (staging → star schema) → reporting**, orchestrated daily by with an Apache Airflow DAG (included) for scheduling, retries, backfills and automated data-quality gates.

```
 ┌────────────┐   ┌──────────┐   ┌───────────────┐   ┌────────────────────────────────┐
 │ Extract    │──▶│ AWS S3   │──▶│ Snowflake RAW │──▶│ dbt                            │
 │ (Python)   │   │ dt=YYYY- │   │ COPY INTO     │   │ staging → intermediate → marts │
 │ CSV/day    │   │ MM-DD/   │   │ (VARCHAR)     │   │ dims + facts + rpt_daily_sales │
 └────────────┘   └──────────┘   └───────────────┘   └────────────────────────────────┘
        ▲                  Airflow DAG: ecommerce_elt (@daily, retries, backfill)
        └──────── quality gates: validate_load → dbt test (staging) → dbt test (marts) → freshness
```

## Screenshots

### Pipeline lineage (dbt)
![dbt lineage](docs/images/Dbt_lineage.png)

### 44 data quality tests passing
![dbt test results](docs/images/Dbt_test_results.png)

### Daily pipeline run (extract, upload, load)
![pipeline run output](docs/images/Pipeline_run_output.png)

### Partitioned data in S3
![S3 bucket structure](docs/images/S3_bucket_structure.png)

### Duplicates removed in staging
![duplicates removed](docs/images/Duplicates_removed_in_SF.png)

### Daily sales report
![daily sales result](docs/images/DAILY_SALES_result_table.png)

### Revenue by category
![revenue by category](docs/images/Revenue_by_category_chart.png)

### Project structure
![project structure](docs/images/Structure_in_VSCode.png)

## Data model (star schema)

| Layer | Models | Purpose |
|---|---|---|
| RAW | `raw_customers`, `raw_products`, `raw_orders`, `raw_order_items` | Landed as-is, all VARCHAR, plus `_source_file`, `_loaded_at` |
| STAGING | `stg_*` (views) | Cast types, standardise text, **dedupe** with `QUALIFY ROW_NUMBER()` |
| INTERMEDIATE | `int_order_items_priced` | Single place for gross / discount / net maths |
| MARTS | `dim_customers`, `dim_products`, `dim_date` | Dimensions |
| | `fct_orders` (order grain), `fct_order_items` (line grain) | **Incremental MERGE** facts |
| | `rpt_daily_sales` | Daily orders, units, revenue, AOV for BI |

## Reliability & data quality

- **Idempotent everywhere**: S3 overwrite, Snowflake `COPY` load-metadata (no double loads on retry), dbt `MERGE` on unique keys.
- **Airflow**: 3 retries with exponential back-off, email + log alert on failure, `catchup=True` and `max_active_runs=1` for ordered backfills, execution timeouts.
- **Dedup**: the generator deliberately injects ~2% duplicate order rows; `stg_orders` removes them and the `unique` test proves it.
- **dbt tests**: `unique`, `not_null`, `relationships` (referential integrity), `accepted_values` (order status), custom generic test `non_negative`, and a singular reconciliation test (`assert_order_totals_match_line_items`).
- **Source freshness** on RAW tables (warn 36h / error 72h).
- **Load validation** task fails the DAG early if a day's orders never reached RAW.

## Project layout

```
elt/                 Python: generate_data.py, upload_to_s3.py, load_raw.py, config.py
dags/                ecommerce_elt_dag.py
snowflake/setup.sql  warehouse, schemas, role, storage integration, stage, RAW tables
dbt_project/         models/, tests/, macros/, profiles.yml (env-var based)
tests/               pytest unit tests for the Python layer
```

## Quick start

### 0. Try the extract step locally (no cloud needed)
```bash
python -m elt.generate_data --ds 2026-11-30 --out data
LOCAL_DATA_DIR=data python -m elt.upload_to_s3 --ds 2026-11-30 --dry-run
python -m elt.load_raw --ds 2026-11-30 --dry-run      # prints the COPY INTO SQL
pytest -q
```

### 1. Install
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # fill in AWS + Snowflake values, then: set -a; source .env; set +a
```

### 2. One-time cloud setup
1. Create an S3 bucket; edit `<bucket>` / `<aws_account_id>` in `snowflake/setup.sql`.
2. Run `snowflake/setup.sql` in a Snowflake worksheet (free trial works). After `DESC INTEGRATION S3_INT`, add the returned IAM user ARN + external ID to your AWS role's trust policy.

### 3. Run one day manually
```bash
python -m elt.generate_data --ds 2026-11-30 --out data
python -m elt.upload_to_s3  --ds 2026-11-30
python -m elt.load_raw      --ds 2026-11-30
cd dbt_project && dbt run --profiles-dir . && dbt test --profiles-dir .
```

### 4. Run with Airflow
```bash
export AIRFLOW_HOME=$PWD/airflow_home PROJECT_ROOT=$PWD
export AIRFLOW__CORE__DAGS_FOLDER=$PWD/dags AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone
# backfill a week:
airflow dags backfill -s 2026-11-01 -e 2026-11-07 ecommerce_elt
```

## Sample analytics queries
```sql
-- Revenue trend
select order_date, net_revenue, avg_order_value from MARTS.RPT_DAILY_SALES order by 1 desc;

-- Top categories
select p.category, sum(i.net_amount) as revenue
from MARTS.FCT_ORDER_ITEMS i join MARTS.DIM_PRODUCTS p using (product_id)
where i.status not in ('cancelled','returned') group by 1 order by 2 desc;

-- Repeat-customer share by city
select city, avg(is_repeat_customer::int) as repeat_rate from MARTS.DIM_CUSTOMERS group by 1;
```

## Possible extensions
Snowflake Streams/Tasks for CDC, dbt snapshots (SCD2) for customers, Great Expectations, Docker Compose for Airflow, GitHub Actions running `dbt build` on PRs, Power BI dashboard on `rpt_daily_sales`.
