-- Les points des batteurs plus les extras doivent égaler le score de l'équipe dans chaque manche.
with batteurs as (
    select match_id, manche, sum(points) as points_batteurs
    from {{ ref('int_manches_batteurs') }}
    group by 1, 2
)
select e.match_id, e.manche, e.score, b.points_batteurs, e.extras
from {{ ref('int_manches_equipes') }} e
join batteurs b on b.match_id = e.match_id and b.manche = e.manche
where b.points_batteurs + e.extras <> e.score
