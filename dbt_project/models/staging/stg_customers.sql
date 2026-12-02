-- Latest snapshot row per customer; cast and standardise types.
select
    customer_id,
    initcap(trim(first_name))                    as first_name,
    initcap(trim(last_name))                     as last_name,
    initcap(trim(first_name)) || ' ' || initcap(trim(last_name)) as full_name,
    lower(trim(email))                           as email,
    city,
    state,
    try_to_date(signup_date)                     as signup_date,
    _loaded_at
from {{ source('raw', 'raw_customers') }}
qualify row_number() over (partition by customer_id order by _loaded_at desc, _source_file desc) = 1
