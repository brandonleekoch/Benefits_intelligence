select {{ key(['tier']) }} as coverage_tier_key,tier
from (
    select 'employee' as tier union all select 'family' union all select 'unknown'
) as tiers
