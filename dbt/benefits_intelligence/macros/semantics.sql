{% macro utc_timestamp(expression) -%}
    {{ return(adapter.dispatch('utc_timestamp', 'benefits_intelligence')(expression)) }}
{%- endmacro %}

{% macro postgres__utc_timestamp(expression) -%}
    ({{ expression }} at time zone 'UTC')
{%- endmacro %}

{% macro snowflake__utc_timestamp(expression) -%}
    cast({{ expression }} as timestamp_ntz)
{%- endmacro %}

{% macro utc_literal(value) -%}
    cast('{{ value | replace("'", "''") }}' as {{ 'timestamp_ntz' if target.type == 'snowflake' else 'timestamp' }})
{%- endmacro %}

{% macro knowledge_at() -%}
    {{ utc_literal(var('knowledge_at')) }}
{%- endmacro %}

{% macro date_literal(value) -%}
    cast('{{ value | replace("'", "''") }}' as date)
{%- endmacro %}

{% macro key(columns) -%}
    {# Length-prefixed strings distinguish null, empty values and separators. #}
    md5(
    {%- for expression in columns -%}
        case when {{ expression }} is null then '-1:'
             else cast(length(cast({{ expression }} as {{ dbt.type_string() }})) as {{ dbt.type_string() }})
                  || ':' || cast({{ expression }} as {{ dbt.type_string() }}) end
        {{- ' || ' if not loop.last }}
    {%- endfor -%}
    )
{%- endmacro %}

{% macro date_key(expression) -%}
    cast(extract(year from {{ expression }}) * 10000
       + extract(month from {{ expression }}) * 100
       + extract(day from {{ expression }}) as integer)
{%- endmacro %}

{% macro month_floor(expression) -%}
    cast(date_trunc('month', {{ expression }}) as date)
{%- endmacro %}

{% macro month_after(expression) -%}
    cast({{ dbt.dateadd('month', 1, expression) }} as date)
{%- endmacro %}

{% macro calendar_days() -%}
    {{ return(adapter.dispatch('calendar_days', 'benefits_intelligence')()) }}
{%- endmacro %}

{% macro postgres__calendar_days() -%}
select cast(d as date) as calendar_date
from generate_series({{ date_literal(var('start_month')) }}, {{ date_literal(var('end_month')) }} - 1, interval '1 day') as days(d)
{%- endmacro %}

{% macro snowflake__calendar_days() -%}
select calendar_date
from (
    select cast(dateadd(day, row_number() over(order by seq4()) - 1, {{ date_literal(var('start_month')) }}) as date) as calendar_date
    from table(generator(rowcount => 36600))
) as days
where calendar_date < {{ date_literal(var('end_month')) }}
{%- endmacro %}

{% macro audit_employer(payload) -%}
    {{ return(adapter.dispatch('audit_employer', 'benefits_intelligence')(payload)) }}
{%- endmacro %}

{% macro postgres__audit_employer(payload) -%}
    cast({{ payload }} ->> 'employer_id' as bigint)
{%- endmacro %}

{% macro snowflake__audit_employer(payload) -%}
    try_to_number({{ payload }}:"employer_id"::varchar)
{%- endmacro %}

{% macro audit_rules(relation) -%}
    {{ return(adapter.dispatch('audit_rules', 'benefits_intelligence')(relation)) }}
{%- endmacro %}

{% macro postgres__audit_rules(relation) -%}
    cross join lateral jsonb_array_elements_text({{ relation }}.current_rules) as reasons(rule)
{%- endmacro %}

{% macro snowflake__audit_rules(relation) -%}
    , lateral flatten(input => {{ relation }}.current_rules) as reasons
{%- endmacro %}

{% macro audit_rule_value() -%}
    {{ 'cast(reasons.value as varchar)' if target.type == 'snowflake' else 'reasons.rule' }}
{%- endmacro %}

{% macro local_table_statistics() -%}
    {% if target.type == 'postgres' %}analyze {{ this }}{% endif %}
{%- endmacro %}
