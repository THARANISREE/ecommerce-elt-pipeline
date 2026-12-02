-- Singular test: header totals must equal the sum of their line items (reconciliation check).
select
    o.order_id,
    o.net_amount                as order_net,
    sum(i.net_amount)           as items_net
from {{ ref('fct_orders') }} o
join {{ ref('fct_order_items') }} i using (order_id)
group by 1, 2
having abs(o.net_amount - sum(i.net_amount)) > 0.01
