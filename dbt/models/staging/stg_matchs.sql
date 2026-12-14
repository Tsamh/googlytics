-- Matchs nettoyés : noms explicites et indicateurs de résultat.
select
    match_id,
    {{ adapter.quote('date') }}                       as date_match,
    saison,
    type_match,
    competition,
    ville,
    stade,
    equipe_1,
    equipe_2,
    toss_vainqueur,
    case toss_decision when 'bat' then 'batte' when 'field' then 'lance' end as toss_decision,
    vainqueur,
    marge_points,
    marge_wickets,
    resultat,
    methode,
    joueur_du_match,
    overs_par_manche,
    vainqueur is not null                              as a_un_vainqueur
from {{ source('brut', 'matchs') }}
