-- Une ligne par batteur et par manche : points, balles affrontées, limites, élimination.
-- Un batteur peut être éliminé sans avoir affronté de balle (run out côté non-attaquant) :
-- les participants sont donc pris parmi les attaquants, les non-attaquants et les éliminés.
with balles as (
    select * from {{ ref('stg_balles') }}
),

participants as (
    select match_id, manche, equipe_batte, batteur as joueur from balles
    union distinct
    select match_id, manche, equipe_batte, non_attaquant from balles where non_attaquant is not null
),

au_baton as (
    select
        match_id,
        manche,
        batteur                                                 as joueur,
        sum(points_batteur)                                     as points,
        sum(case when balle_affrontee then 1 else 0 end)        as balles_affrontees,
        sum(case when est_quatre then 1 else 0 end)             as quatres,
        sum(case when est_six then 1 else 0 end)                as six
    from balles
    group by 1, 2, 3
),

eliminations as (
    select match_id, manche, joueur_elimine as joueur, max(type_elimination) as type_elimination
    from balles
    where wicket and joueur_elimine is not null
    group by 1, 2, 3
)

select
    p.match_id,
    p.manche,
    p.equipe_batte                                  as equipe,
    p.joueur,
    coalesce(b.points, 0)                           as points,
    coalesce(b.balles_affrontees, 0)                as balles_affrontees,
    coalesce(b.quatres, 0)                          as quatres,
    coalesce(b.six, 0)                              as six,
    e.joueur is not null
        and coalesce(e.type_elimination, '') not in ('retired hurt', 'retired not out')
                                                    as elimine,
    e.type_elimination
from participants p
left join au_baton b
    on b.match_id = p.match_id and b.manche = p.manche and b.joueur = p.joueur
left join eliminations e
    on e.match_id = p.match_id and e.manche = p.manche and e.joueur = p.joueur
