-- Chaque match avec vainqueur donne exactement une victoire et une défaite.
select
    sum(victoires) as victoires,
    sum(defaites) as defaites,
    (select count(*) from {{ ref('stg_matchs') }} where a_un_vainqueur) as matchs_decides
from {{ ref('stats_equipes') }}
having sum(victoires) <> (select count(*) from {{ ref('stg_matchs') }} where a_un_vainqueur)
    or sum(defaites) <> sum(victoires)
