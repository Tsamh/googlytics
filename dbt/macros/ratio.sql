{# Division sûre et arrondie, identique sous DuckDB et BigQuery (null si le dénominateur vaut 0). #}
{% macro ratio(numerateur, denominateur, decimales=2, facteur=1) -%}
    round(({{ numerateur }}) * {{ facteur }} * 1.0 / nullif({{ denominateur }}, 0), {{ decimales }})
{%- endmacro %}
