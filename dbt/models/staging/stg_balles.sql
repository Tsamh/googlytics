-- Balles enrichies des règles de comptage du cricket :
--  - une balle "affrontée" par le batteur exclut les wides ;
--  - une balle "valide" pour le lanceur exclut wides et no balls ;
--  - le lanceur est crédité des points du batteur, des wides et des no balls (pas des byes ni leg byes) ;
--  - un run out (ou un abandon) n'est pas un wicket du lanceur.
select
    match_id,
    manche,
    equipe_batte,
    {{ adapter.quote('over') }}                         as numero_over,
    balle                                               as numero_balle,
    batteur,
    non_attaquant,
    lanceur,
    points_batteur,
    points_extras,
    points_total,
    wides,
    no_balls,
    byes,
    leg_byes,
    penalites,
    wicket,
    joueur_elimine,
    type_elimination,
    receveur,
    wides = 0                                           as balle_affrontee,
    wides = 0 and no_balls = 0                          as balle_valide,
    points_batteur + wides + no_balls                   as points_concedes_lanceur,
    points_batteur = 4                                  as est_quatre,
    points_batteur = 6                                  as est_six,
    points_total = 0                                    as est_balle_nulle,
    coalesce(
        wicket and type_elimination not in (
            'run out', 'retired hurt', 'retired out', 'retired not out', 'obstructing the field'
        ),
        false
    )                                                   as wicket_lanceur
from {{ source('brut', 'balles') }}
