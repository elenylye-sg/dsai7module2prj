with source as (
    select * from {{ source('instacart', 'products') }}
)

select
    cast(product_id as integer) as product_id,
    cast(product_name as string) as product_name,
    cast(aisle_id as integer) as aisle_id,
    cast(department_id as integer) as department_id
from source
