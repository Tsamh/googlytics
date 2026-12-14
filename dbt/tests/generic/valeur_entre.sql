{# Échoue pour chaque ligne dont la valeur (non nulle) sort de l'intervalle [min, max]. #}
{% test valeur_entre(model, column_name, min=none, max=none) %}
select *
from {{ model }}
where {{ column_name }} is not null
  and (
    false
    {% if min is not none %} or {{ column_name }} < {{ min }} {% endif %}
    {% if max is not none %} or {{ column_name }} > {{ max }} {% endif %}
  )
{% endtest %}
