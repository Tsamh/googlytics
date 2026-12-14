-- Statistiques de carrière au lancer.
--  économie = points concédés par over (6 balles valides) ; moyenne = points concédés / wicket ;
--  strike rate = balles valides / wicket.
with manches as (
    select l.*, mt.date_match
    from {{ ref('int_manches_lanceurs') }} l
    join {{ ref('stg_matchs') }} mt on mt.match_id = l.match_id
),

meilleure as (
    select joueur, wickets, points_concedes
    from (
        select joueur, wickets, points_concedes,
               row_number() over (
                   partition by joueur order by wickets desc, points_concedes asc, date_match asc
               ) as rang
        from manches
    ) t
    where rang = 1
)

select
    m.joueur,
    count(distinct m.match_id)                                      as matchs,
    sum(m.balles_valides)                                           as balles_valides,
    -- overs au format cricket : 3.4 = 3 overs et 4 balles
    cast(floor(sum(m.balles_valides) / 6) as {{ dbt.type_int() }})
        + mod(sum(m.balles_valides), 6) / 10.0                      as overs,
    sum(m.points_concedes)                                          as points_concedes,
    sum(m.wickets)                                                  as wickets,
    {{ ratio('sum(m.points_concedes)', 'sum(m.balles_valides)', facteur=6) }} as economie,
    {{ ratio('sum(m.points_concedes)', 'sum(m.wickets)') }}         as moyenne,
    {{ ratio('sum(m.balles_valides)', 'sum(m.wickets)') }}          as strike_rate,
    {{ ratio('sum(m.balles_nulles)', 'sum(m.balles_valides)', facteur=100) }} as pct_balles_nulles,
    sum(case when m.wickets >= 3 then 1 else 0 end)                 as matchs_3_wickets_ou_plus,
    concat(cast(b.wickets as {{ dbt.type_string() }}), '/', cast(b.points_concedes as {{ dbt.type_string() }}))
                                                                    as meilleure_performance
from manches m
join meilleure b on b.joueur = m.joueur
group by m.joueur, b.wickets, b.points_concedes
