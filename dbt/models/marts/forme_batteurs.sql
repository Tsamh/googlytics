-- Forme récente : les 5 dernières manches de chaque batteur, comparées à sa moyenne de carrière.
with manches as (
    select
        m.joueur,
        m.points,
        m.balles_affrontees,
        m.elimine,
        row_number() over (partition by m.joueur order by mt.date_match desc, m.match_id desc, m.manche desc) as rang
    from {{ ref('int_manches_batteurs') }} m
    join {{ ref('stg_matchs') }} mt on mt.match_id = m.match_id
),

recentes as (
    select
        joueur,
        count(*)                                                    as manches_recentes,
        sum(points)                                                 as points_recents,
        {{ ratio('sum(points)', 'count(*)') }}                      as points_par_manche_recents,
        {{ ratio('sum(points)', 'sum(balles_affrontees)', facteur=100) }} as strike_rate_recent
    from manches
    where rang <= 5
    group by joueur
)

select
    r.*,
    s.strike_rate                                                   as strike_rate_carriere,
    {{ ratio('s.points', 's.manches') }}                            as points_par_manche_carriere,
    case
        when r.points_par_manche_recents >= 1.2 * {{ ratio('s.points', 's.manches') }} then 'en forme'
        when r.points_par_manche_recents <= 0.8 * {{ ratio('s.points', 's.manches') }} then 'en difficulté'
        else 'stable'
    end                                                             as tendance
from recentes r
join {{ ref('stats_batteurs') }} s on s.joueur = r.joueur
