-- Une ligne par lanceur et par manche : balles valides, points concédés, wickets.
select
    match_id,
    manche,
    lanceur                                                         as joueur,
    sum(case when balle_valide then 1 else 0 end)                   as balles_valides,
    sum(points_concedes_lanceur)                                    as points_concedes,
    sum(case when wicket_lanceur then 1 else 0 end)                 as wickets,
    sum(case when est_balle_nulle and balle_valide then 1 else 0 end) as balles_nulles,
    sum(wides)                                                      as wides,
    sum(no_balls)                                                   as no_balls
from {{ ref('stg_balles') }}
group by 1, 2, 3
