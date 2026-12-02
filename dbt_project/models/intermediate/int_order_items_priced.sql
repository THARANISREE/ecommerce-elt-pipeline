-- Single place where line-item money is calculated (reused by both facts).
select
    order_item_id,
    order_id,
    product_id,
    quantity,
    unit_price,
    discount_pct,
    round(quantity * unit_price, 2)                                  as gross_amount,
    round(quantity * unit_price * discount_pct / 100, 2)             as discount_amount,
    round(quantity * unit_price, 2)
      - round(quantity * unit_price * discount_pct / 100, 2)         as net_amount,
    _loaded_at
from {{ ref('stg_order_items') }}
