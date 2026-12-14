-- Bilan par équipe : victoires, effet du toss, victoires en battant en premier ou en second.
with participations as (
    select match_id, equipe_1 as equipe from {{ ref('stg_matchs') }}
    union all
    select match_id, equipe_2 from {{ ref('stg_matchs') }}
),

premiere_manche as (
    select match_id, equipe as equipe_premiere_manche
    from {{ ref('int_manches_equipes') }}
    where manche = 1
),

detail as (
    select
        p.equipe,
        m.match_id,
        m.vainqueur = p.equipe                              as victoire,
        m.a_un_vainqueur and m.vainqueur <> p.equipe        as defaite,
        not m.a_un_vainqueur                                as sans_vainqueur,
        m.toss_vainqueur = p.equipe                         as toss_gagne,
        pm.equipe_premiere_manche = p.equipe                as batte_en_premier
    from participations p
    join {{ ref('stg_matchs') }} m on m.match_id = p.match_id
    left join premiere_manche pm on pm.match_id = p.match_id
)

select
    equipe,
    count(*)                                                                as matchs,
    sum(case when victoire then 1 else 0 end)                               as victoires,
    sum(case when defaite then 1 else 0 end)                                as defaites,
    sum(case when sans_vainqueur then 1 else 0 end)                         as sans_vainqueur,
    {{ ratio('sum(case when victoire then 1 else 0 end)', 'sum(case when not sans_vainqueur then 1 else 0 end)', 3) }}
                                                                            as taux_victoire,
    sum(case when toss_gagne then 1 else 0 end)                             as toss_gagnes,
    {{ ratio('sum(case when toss_gagne and victoire then 1 else 0 end)', 'sum(case when toss_gagne and not sans_vainqueur then 1 else 0 end)', 3) }}
                                                                            as taux_victoire_toss_gagne,
    {{ ratio('sum(case when batte_en_premier and victoire then 1 else 0 end)', 'sum(case when batte_en_premier and not sans_vainqueur then 1 else 0 end)', 3) }}
                                                                            as taux_victoire_batte_en_premier,
    {{ ratio('sum(case when not batte_en_premier and victoire then 1 else 0 end)', 'sum(case when not batte_en_premier and not sans_vainqueur then 1 else 0 end)', 3) }}
                                                                            as taux_victoire_batte_en_second
from detail
group by equipe
