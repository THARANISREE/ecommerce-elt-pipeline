with orders as (
    select
        customer_id,
        min(order_date) as first_order_date,
        max(order_date) as last_order_date,
        count(*)        as lifetime_orders
    from {{ ref('stg_orders') }}
    group by 1
)

select
    c.customer_id,
    c.full_name,
    c.email,
    c.city,
    c.state,
    c.signup_date,
    o.first_order_date,
    o.last_order_date,
    coalesce(o.lifetime_orders, 0)                       as lifetime_orders,
    case when o.lifetime_orders > 1 then true else false end as is_repeat_customer
from {{ ref('stg_customers') }} c
left join orders o using (customer_id)
