select
    product_id,
    trim(product_name)                  as product_name,
    category,
    try_to_decimal(unit_price, 12, 2)   as list_price,
    _loaded_at
from {{ source('raw', 'raw_products') }}
qualify row_number() over (partition by product_id order by _loaded_at desc, _source_file desc) = 1
