select distinct {{ key(['category']) }} as benefit_category_key, category as benefit_category
from {{ ref('dim_plan') }}
