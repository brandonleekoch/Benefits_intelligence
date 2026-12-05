-- Calendar and lookup dimensions use the same key encoding as the facts.
-- depends_on: {{ ref('dim_benefit_category') }}
-- depends_on: {{ ref('dim_coverage_tier') }}
select {{ key(['c.coverage_id',date_key('m.service_month')]) }} as coverage_month_key,
       c.coverage_id,c.election_id,c.employee_id,c.employer_id,c.plan_id,c.tier,m.service_month,
       {{ date_key('m.service_month') }} as date_key,
       h.employee_key,e.employer_key,p.plan_key,o.organization_key,
       {{ key(['p.category']) }} as benefit_category_key,
       {{ key(["coalesce(c.tier,'unknown')"]) }} as coverage_tier_key,p.category,p.funding,p.carrier_id,
       c.effective_on,c.expires_on,c.coverage_version,c.election_version,
       c._received_at,c.election_received_at,c._record_id,c._checkpoint,c._file_id,
       {{ knowledge_at() }} as knowledge_at
from {{ ref('int_coverage_intervals') }} c
join {{ ref('int_months') }} m
  on c.effective_on<=m.service_month and (c.expires_on is null or m.service_month<c.expires_on)
left join {{ ref('dim_employee') }} h
  on c.employee_id=h.employee_id and c.employer_id=h.employer_id
 and h.effective_on<=m.service_month and (h.expires_on is null or m.service_month<h.expires_on)
left join {{ ref('dim_employer') }} e
  on c.employer_id=e.employer_id and e.effective_on<=m.service_month
 and (e.expires_on is null or m.service_month<e.expires_on)
left join {{ ref('dim_organization') }} o on h.organization_id=o.organization_id
join {{ ref('dim_plan') }} p on c.plan_id=p.plan_id and c.employer_id=p.employer_id
 and p.effective_on<=m.service_month and (p.expires_on is null or m.service_month<p.expires_on)
where h.employment_status is null or h.employment_status='active'
