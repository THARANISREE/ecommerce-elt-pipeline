-- =====================================================================
-- One-time Snowflake setup for the E-Commerce ELT pipeline
-- Run as ACCOUNTADMIN (or a role with the needed grants).
-- Replace <bucket>, <aws_account_id>, <password> before running.
-- =====================================================================

-- 1. Compute, database, schemas -----------------------------------------
CREATE WAREHOUSE IF NOT EXISTS ELT_WH
  WAREHOUSE_SIZE = 'XSMALL' AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE;

CREATE DATABASE IF NOT EXISTS ECOMMERCE;
CREATE SCHEMA IF NOT EXISTS ECOMMERCE.RAW;        -- landed data, as-is (VARCHAR)
CREATE SCHEMA IF NOT EXISTS ECOMMERCE.STAGING;    -- dbt: cleaned, typed, deduped
CREATE SCHEMA IF NOT EXISTS ECOMMERCE.INTERMEDIATE;
CREATE SCHEMA IF NOT EXISTS ECOMMERCE.MARTS;      -- dbt: star schema + reporting

-- 2. Role & user ---------------------------------------------------------
CREATE ROLE IF NOT EXISTS ELT_ROLE;
GRANT USAGE, OPERATE ON WAREHOUSE ELT_WH TO ROLE ELT_ROLE;
GRANT ALL ON DATABASE ECOMMERCE TO ROLE ELT_ROLE;
GRANT ALL ON ALL SCHEMAS IN DATABASE ECOMMERCE TO ROLE ELT_ROLE;
GRANT ALL ON FUTURE SCHEMAS IN DATABASE ECOMMERCE TO ROLE ELT_ROLE;

CREATE USER IF NOT EXISTS ELT_USER PASSWORD = '<password>'
  DEFAULT_ROLE = ELT_ROLE DEFAULT_WAREHOUSE = ELT_WH MUST_CHANGE_PASSWORD = FALSE;
GRANT ROLE ELT_ROLE TO USER ELT_USER;

-- 3. S3 access via storage integration (no keys stored in Snowflake) ------
CREATE STORAGE INTEGRATION IF NOT EXISTS S3_INT
  TYPE = EXTERNAL_STAGE
  STORAGE_PROVIDER = 'S3'
  ENABLED = TRUE
  STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::<aws_account_id>:role/snowflake-s3-role'
  STORAGE_ALLOWED_LOCATIONS = ('s3://<bucket>/ecommerce/');

-- Run this, then copy STORAGE_AWS_IAM_USER_ARN and STORAGE_AWS_EXTERNAL_ID into
-- the trust policy of the IAM role above.
DESC INTEGRATION S3_INT;
GRANT USAGE ON INTEGRATION S3_INT TO ROLE ELT_ROLE;

USE ROLE ELT_ROLE;
USE DATABASE ECOMMERCE;
USE WAREHOUSE ELT_WH;

-- 4. File format & external stage ----------------------------------------
CREATE FILE FORMAT IF NOT EXISTS RAW.CSV_FORMAT
  TYPE = CSV
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"'
  NULL_IF = ('', 'NULL')
  EMPTY_FIELD_AS_NULL = TRUE;

CREATE STAGE IF NOT EXISTS RAW.S3_STAGE
  URL = 's3://<bucket>/ecommerce/'
  STORAGE_INTEGRATION = S3_INT;

-- 5. RAW tables (everything VARCHAR: land first, type later in dbt) --------
CREATE TABLE IF NOT EXISTS RAW.RAW_CUSTOMERS (
  customer_id VARCHAR, first_name VARCHAR, last_name VARCHAR, email VARCHAR,
  city VARCHAR, state VARCHAR, signup_date VARCHAR,
  _source_file VARCHAR, _loaded_at TIMESTAMP_LTZ
);
CREATE TABLE IF NOT EXISTS RAW.RAW_PRODUCTS (
  product_id VARCHAR, product_name VARCHAR, category VARCHAR, unit_price VARCHAR,
  _source_file VARCHAR, _loaded_at TIMESTAMP_LTZ
);
CREATE TABLE IF NOT EXISTS RAW.RAW_ORDERS (
  order_id VARCHAR, customer_id VARCHAR, order_ts VARCHAR, status VARCHAR, payment_method VARCHAR,
  _source_file VARCHAR, _loaded_at TIMESTAMP_LTZ
);
CREATE TABLE IF NOT EXISTS RAW.RAW_ORDER_ITEMS (
  order_item_id VARCHAR, order_id VARCHAR, product_id VARCHAR,
  quantity VARCHAR, unit_price VARCHAR, discount_pct VARCHAR,
  _source_file VARCHAR, _loaded_at TIMESTAMP_LTZ
);

-- 6. Smoke test -----------------------------------------------------------
-- LIST @RAW.S3_STAGE;
