select employer_id,service_month
from {{ ref('mart_billing_intelligence') }}
where (premium_comparison_status<>'complete_available_evidence' and supported_premium_residual_cents is not null)
   or (premium_comparison_status='complete_available_evidence' and (
        supported_premium_residual_cents is null or unpriced_obligations<>0
   ))
   or (premium_comparison_status='unavailable' and preliminary_premium_residual_cents is not null)
