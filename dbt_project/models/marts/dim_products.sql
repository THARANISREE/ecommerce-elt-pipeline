select
    product_id,
    product_name,
    category,
    list_price,
    case
        when list_price < 1000  then 'budget'
        when list_price < 5000  then 'mid'
        else 'premium'
    end as price_tier
from {{ ref('stg_products') }}
