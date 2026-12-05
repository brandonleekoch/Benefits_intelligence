select source_system,dataset,reporting_period,employer_id,missing_relationship,
       count(distinct dependency_id) as unresolved_records
from {{ ref('int_unresolved_dependencies') }}
group by source_system,dataset,reporting_period,employer_id,missing_relationship
