select employer_id,adjustment_source,service_month,posting_month,sum(amount_cents) as adjustment_cents
from {{ ref('fact_financial_adjustment') }}
group by employer_id,adjustment_source,service_month,posting_month
