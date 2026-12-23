with source as (
    select * from {{ source('instacart', 'aisles') }}
)

select
    cast(aisle_id as integer) as aisle_id,
    cast(aisle as string) as aisle_name
from source
