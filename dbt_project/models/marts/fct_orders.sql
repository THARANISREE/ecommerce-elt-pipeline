{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='merge'
) }}

with totals as (
    select
        order_id,
        count(*)               as item_count,
        sum(quantity)          as units,
        sum(gross_amount)      as gross_amount,
        sum(discount_amount)   as discount_amount,
        sum(net_amount)        as net_amount,
        max(_loaded_at)        as items_loaded_at
    from {{ ref('int_order_items_priced') }}
    group by 1
)

select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.order_ts,
    o.status,
    o.payment_method,
    t.item_count,
    t.units,
    t.gross_amount,
    t.discount_amount,
    t.net_amount,
    greatest(o._loaded_at, t.items_loaded_at) as _loaded_at
from {{ ref('stg_orders') }} o
join totals t using (order_id)

{% if is_incremental() %}
where greatest(o._loaded_at, t.items_loaded_at)
      >= (select coalesce(max(_loaded_at), '1900-01-01'::timestamp_ltz) from {{ this }})
{% endif %}
