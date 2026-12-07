{{ config(
    materialized='table',
    cluster_by=['product_id', 'order_id']
) }}

with order_products as (
    select
        order_id,
        product_id,
        add_to_cart_order,
        is_reordered,
        source_set
    from {{ ref('stg_order_products') }}
),

orders as (
    select
        order_id,
        user_id,
        order_number,
        order_day_of_week,
        order_day_name,
        order_hour_of_day,
        days_since_prior_order
    from {{ ref('stg_orders') }}
),

products as (
    select
        product_id,
        aisle_id,
        department_id
    from {{ ref('stg_products') }}
)

select
    -- Foreign Keys
    op.order_id,
    op.product_id,
    o.user_id,
    p.aisle_id,
    p.department_id,

    -- Order Timing Attributes (Synced with your staging model)
    o.order_number,
    o.order_day_of_week,
    o.order_day_name,
    o.order_hour_of_day,
    o.days_since_prior_order,

    -- Item-Level Facts & Flags
    op.add_to_cart_order,
    op.is_reordered,
    op.source_set,
    1 as order_item_count
from order_products op
inner join orders o
    on op.order_id = o.order_id
left join products p
    on op.product_id = p.product_id
