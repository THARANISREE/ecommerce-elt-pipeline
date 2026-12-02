{{ config(
    materialized='incremental',
    unique_key='order_item_id',
    incremental_strategy='merge'
) }}

select
    i.order_item_id,
    i.order_id,
    o.customer_id,
    i.product_id,
    o.order_date,
    o.status,
    i.quantity,
    i.unit_price,
    i.discount_pct,
    i.gross_amount,
    i.discount_amount,
    i.net_amount,
    greatest(i._loaded_at, o._loaded_at) as _loaded_at
from {{ ref('int_order_items_priced') }} i
join {{ ref('stg_orders') }} o using (order_id)

{% if is_incremental() %}
-- >= (not >) so a retry of the last batch is safe; MERGE makes it idempotent.
where greatest(i._loaded_at, o._loaded_at)
      >= (select coalesce(max(_loaded_at), '1900-01-01'::timestamp_ltz) from {{ this }})
{% endif %}
