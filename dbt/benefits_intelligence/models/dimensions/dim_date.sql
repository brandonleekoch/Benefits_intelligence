select
    {{ date_key('calendar_date') }} as date_key,
    calendar_date,
    {{ month_floor('calendar_date') }} as service_month,
    cast(extract(year from calendar_date) as integer) as calendar_year,
    cast(extract(month from calendar_date) as integer) as calendar_month
from ({{ calendar_days() }}) as dates
