{{ config(materialized='table', post_hook=local_table_statistics()) }}

select calendar_date as service_month, {{ month_after('calendar_date') }} as next_month
from {{ ref('dim_date') }}
where calendar_date = service_month
