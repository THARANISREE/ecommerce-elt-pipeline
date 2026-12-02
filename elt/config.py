"""Shared configuration: entity schemas, S3 layout and Snowflake connection."""
import os

# Column order here == column order in the CSV files == order of $1..$n in COPY INTO.
ENTITIES = {
    "customers": ["customer_id", "first_name", "last_name", "email", "city", "state", "signup_date"],
    "products": ["product_id", "product_name", "category", "unit_price"],
    "orders": ["order_id", "customer_id", "order_ts", "status", "payment_method"],
    "order_items": ["order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_pct"],
}

STAGE = "RAW.S3_STAGE"
FILE_FORMAT = "RAW.CSV_FORMAT"


def raw_table(entity: str) -> str:
    return f"RAW.RAW_{entity.upper()}"


def s3_key(prefix: str, entity: str, ds: str) -> str:
    """Hive-style partitioned key: <prefix>/<entity>/dt=<ds>/<entity>.csv"""
    return f"{prefix}/{entity}/dt={ds}/{entity}.csv"


def snowflake_connection():
    import snowflake.connector

    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_ROLE", "ELT_ROLE"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "ELT_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "ECOMMERCE"),
    )
