with spine as (
    select dateadd(day, row_number() over (order by seq4()) - 1, to_date('2023-01-01')) as date_day
    from table(generator(rowcount => 2922))   -- 2023-01-01 .. 2030-12-31
)

select
    date_day,
    year(date_day)                          as year,
    quarter(date_day)                       as quarter,
    month(date_day)                         as month,
    monthname(date_day)                     as month_name,
    dayofweekiso(date_day)                  as day_of_week,
    dayname(date_day)                       as day_name,
    weekofyear(date_day)                    as week_of_year,
    dayofweekiso(date_day) in (6, 7)        as is_weekend
from spine
