select
    order_item_id,
    order_id,
    product_id,
    try_to_number(quantity)             as quantity,
    try_to_decimal(unit_price, 12, 2)   as unit_price,
    coalesce(try_to_number(discount_pct), 0) as discount_pct,
    _loaded_at
from {{ source('raw', 'raw_order_items') }}
qualify row_number() over (partition by order_item_id order by _loaded_at desc, _source_file desc) = 1
