with employees as (
    select employee_key,effective_on,expires_on,
           lead(effective_on) over (partition by employee_id order by effective_on) as next_start
    from {{ ref('dim_employee') }}
), employers as (
    select employer_key,effective_on,expires_on,
           lead(effective_on) over (partition by employer_id order by effective_on) as next_start
    from {{ ref('dim_employer') }}
), rates as (
    select plan_rate_key,effective_on,expires_on,
           lead(effective_on) over (partition by plan_id,tier order by effective_on) as next_start
    from {{ ref('dim_plan_rate') }}
)
select employee_key as offending_key from employees
where expires_on<=effective_on or (next_start is not null and (expires_on is null or expires_on>next_start))
union all
select employer_key from employers
where expires_on<=effective_on or (next_start is not null and (expires_on is null or expires_on>next_start))
union all
select plan_rate_key from rates
where expires_on<=effective_on or (next_start is not null and (expires_on is null or expires_on>next_start))
