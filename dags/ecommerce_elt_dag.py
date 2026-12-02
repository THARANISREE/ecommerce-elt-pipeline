"""Daily E-Commerce ELT pipeline.

generate_data -> upload_to_s3 -> load_raw -> validate_load
   -> dbt run (staging+intermediate) -> dbt test (staging)
   -> dbt run (marts) -> dbt test (marts) -> dbt source freshness

Reliability features:
  * retries with exponential back-off, email + log alert on failure
  * catchup=True + max_active_runs=1  -> safe, ordered backfills
  * every step is idempotent (S3 overwrite, COPY load-metadata, dbt MERGE)
  * quality gates: dbt tests run between layers, bad data never reaches marts
"""
import logging
import os
import sys
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, PROJECT_ROOT)

DBT_DIR = os.path.join(PROJECT_ROOT, "dbt_project")
DBT_TARGET = os.environ.get("DBT_TARGET", "dev")
LOCAL_DATA_DIR = os.environ.get("LOCAL_DATA_DIR", os.path.join(PROJECT_ROOT, "data"))
log = logging.getLogger(__name__)


def notify_failure(context):
    ti = context["task_instance"]
    log.error("ALERT: task %s failed for logical date %s (try %s). Logs: %s",
              ti.task_id, context["ds"], ti.try_number, ti.log_url)


def _generate(ds, **_):
    from elt.generate_data import generate
    generate(ds, LOCAL_DATA_DIR)


def _upload(ds, **_):
    from elt.upload_to_s3 import upload_partition
    upload_partition(ds, LOCAL_DATA_DIR, os.environ["S3_BUCKET"], os.environ.get("S3_PREFIX", "ecommerce"))


def _load(ds, **_):
    from elt.load_raw import load_partition
    load_partition(ds)


def _validate(ds, **_):
    from elt.load_raw import validate_load
    validate_load(ds)


def dbt(cmd: str) -> str:
    return f"cd {DBT_DIR} && dbt {cmd} --profiles-dir . --target {DBT_TARGET}"


default_args = {
    "owner": "data-engineering",
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
    "email": [os.environ.get("ALERT_EMAIL", "alerts@example.com")],
    "email_on_failure": True,
    "on_failure_callback": notify_failure,
    "execution_timeout": timedelta(minutes=30),
}

with DAG(
    dag_id="ecommerce_elt",
    description="S3 -> Snowflake RAW -> dbt (staging, marts) with quality gates",
    default_args=default_args,
    start_date=datetime(2026, 11, 1),
    schedule="@daily",
    catchup=True,          # enables backfills: airflow dags backfill -s ... -e ... ecommerce_elt
    max_active_runs=1,     # process days in order
    tags=["ecommerce", "elt", "dbt", "snowflake"],
) as dag:

    generate_data = PythonOperator(task_id="generate_data", python_callable=_generate)
    upload_to_s3 = PythonOperator(task_id="upload_to_s3", python_callable=_upload)
    load_raw = PythonOperator(task_id="load_raw", python_callable=_load)
    validate_load = PythonOperator(task_id="validate_load", python_callable=_validate)

    dbt_run_staging = BashOperator(task_id="dbt_run_staging", bash_command=dbt("run --select staging intermediate"))
    dbt_test_staging = BashOperator(task_id="dbt_test_staging", bash_command=dbt("test --select staging intermediate"))
    dbt_run_marts = BashOperator(task_id="dbt_run_marts", bash_command=dbt("run --select marts"))
    dbt_test_marts = BashOperator(task_id="dbt_test_marts", bash_command=dbt("test --select marts"))
    dbt_freshness = BashOperator(task_id="dbt_source_freshness", bash_command=dbt("source freshness"))

    (generate_data >> upload_to_s3 >> load_raw >> validate_load
     >> dbt_run_staging >> dbt_test_staging >> dbt_run_marts >> dbt_test_marts >> dbt_freshness)
