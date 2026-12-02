-- Revenue counts only orders that were not cancelled or returned.
select
    d.date_day                                                         as order_date,
    d.day_name,
    d.is_weekend,
    count(f.order_id)                                                  as total_orders,
    count_if(f.status in ('cancelled', 'returned'))                    as cancelled_or_returned_orders,
    sum(iff(f.status not in ('cancelled', 'returned'), f.units, 0))    as units_sold,
    sum(iff(f.status not in ('cancelled', 'returned'), f.gross_amount, 0))    as gross_revenue,
    sum(iff(f.status not in ('cancelled', 'returned'), f.discount_amount, 0)) as discounts,
    sum(iff(f.status not in ('cancelled', 'returned'), f.net_amount, 0))      as net_revenue,
    round(div0(
        sum(iff(f.status not in ('cancelled', 'returned'), f.net_amount, 0)),
        nullif(count_if(f.status not in ('cancelled', 'returned')), 0)
    ), 2)                                                              as avg_order_value
from {{ ref('dim_date') }} d
join {{ ref('fct_orders') }} f on f.order_date = d.date_day
group by 1, 2, 3
