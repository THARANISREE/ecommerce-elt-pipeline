-- Removes duplicate deliveries: keeps the latest-loaded row per order_id.
select
    order_id,
    customer_id,
    try_to_timestamp(order_ts)          as order_ts,
    try_to_timestamp(order_ts)::date    as order_date,
    lower(trim(status))                 as status,
    lower(trim(payment_method))         as payment_method,
    _loaded_at
from {{ source('raw', 'raw_orders') }}
qualify row_number() over (partition by order_id order by _loaded_at desc, _source_file desc) = 1
