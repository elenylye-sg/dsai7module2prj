{{ config(materialized='table') }}

with products as (
    select 
        product_id,
        product_name,
        aisle_id,
        department_id
    from {{ ref('stg_products') }}
),

aisles as (
    select 
        cast(aisle_id as int64) as aisle_id,
        cast(aisle as string) as aisle_name
    from {{ source('instacart', 'aisles') }}
),

departments as (
    select 
        cast(department_id as int64) as department_id,
        cast(department as string) as department_name
    from {{ source('instacart', 'departments') }}
)

select
    p.product_id,
    p.product_name,
    p.aisle_id,
    a.aisle_name,
    p.department_id,
    d.department_name
from products p
left join aisles a 
    on p.aisle_id = a.aisle_id
left join departments d 
    on p.department_id = d.department_id
