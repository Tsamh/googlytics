-- Statistiques de carrière au bâton (sur les matchs chargés).
--  moyenne = points / nombre d'éliminations ; strike rate = 100 * points / balles affrontées.
with manches as (
    select m.*, mt.date_match, mt.type_match
    from {{ ref('int_manches_batteurs') }} m
    join {{ ref('stg_matchs') }} mt on mt.match_id = m.match_id
),

derniere_equipe as (
    select joueur, equipe
    from (
        select joueur, equipe,
               row_number() over (partition by joueur order by date_match desc, match_id desc) as rang
        from manches
    ) t
    where rang = 1
)

select
    m.joueur,
    d.equipe                                                    as equipe_recente,
    count(distinct m.match_id)                                  as matchs,
    count(*)                                                    as manches,
    sum(case when m.elimine then 0 else 1 end)                  as non_elimine,
    sum(m.points)                                               as points,
    sum(m.balles_affrontees)                                    as balles_affrontees,
    max(m.points)                                               as meilleur_score,
    {{ ratio('sum(m.points)', 'sum(case when m.elimine then 1 else 0 end)') }} as moyenne,
    {{ ratio('sum(m.points)', 'sum(m.balles_affrontees)', facteur=100) }}       as strike_rate,
    sum(m.quatres)                                              as quatres,
    sum(m.six)                                                  as six,
    sum(case when m.points >= 50 and m.points < 100 then 1 else 0 end) as cinquantaines,
    sum(case when m.points >= 100 then 1 else 0 end)            as centaines,
    sum(case when m.points = 0 and m.elimine then 1 else 0 end) as canards,
    min(m.date_match)                                           as premier_match,
    max(m.date_match)                                           as dernier_match
from manches m
join derniere_equipe d on d.joueur = m.joueur
group by m.joueur, d.equipe
