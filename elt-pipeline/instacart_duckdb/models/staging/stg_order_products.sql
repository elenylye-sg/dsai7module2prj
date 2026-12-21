with prior_orders as (
    select
        *,
        'prior' as source_set
    from {{ source('instacart', 'order_products__prior') }}
),

train_orders as (
    select
        *,
        'train' as source_set
    from {{ source('instacart', 'order_products__train') }}
),

unioned as (
    select * from prior_orders
    union all
    select * from train_orders
)

select
    cast(order_id as integer) as order_id,
    cast(product_id as integer) as product_id,
    cast(add_to_cart_order as integer) as add_to_cart_order,
    case when cast(reordered as integer) = 1 then true else false end as is_reordered,
    source_set
from unioned
