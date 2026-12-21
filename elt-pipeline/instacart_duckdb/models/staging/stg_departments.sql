with source as (
    select * from {{ source('instacart', 'departments') }}
)

select
    cast(department_id as integer) as department_id,
    cast(department as string) as department_name
from source
