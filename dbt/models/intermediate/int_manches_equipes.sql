-- Une ligne par équipe et par manche : score total, wickets perdus, overs joués.
select
    match_id,
    manche,
    equipe_batte                                                    as equipe,
    sum(points_total)                                               as score,
    sum(case when wicket then 1 else 0 end)                         as wickets_perdus,
    sum(case when balle_valide then 1 else 0 end)                   as balles_valides,
    sum(points_extras)                                              as extras
from {{ ref('stg_balles') }}
group by 1, 2, 3
