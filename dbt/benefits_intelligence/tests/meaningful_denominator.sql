select employer_id,service_month
from {{ ref('mart_enrollment_intelligence') }}
where covered_eligible_employees>eligible_employees
   or covered_eligible_employees>covered_employees
   or observed_enrollment_rate<0 or observed_enrollment_rate>1
   or ((eligible_employees is null or eligible_employees=0) and observed_enrollment_rate is not null)
