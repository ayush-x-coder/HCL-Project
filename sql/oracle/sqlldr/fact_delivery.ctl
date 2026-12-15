OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/fact_delivery.csv'
BADFILE 'fact_delivery.bad'
DISCARDFILE 'fact_delivery.dsc'
TRUNCATE INTO TABLE FACT_DELIVERY
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    delivery_id,
    match_id,
    season_id,
    innings,
    is_super_over,
    over_number,
    ball_number,
    match_phase,
    batting_team_id,
    bowling_team_id,
    striker_id,
    non_striker_id,
    bowler_id,
    runs_off_bat,
    extras,
    wides,
    noballs,
    byes,
    legbyes,
    penalty,
    is_legal_ball,
    is_batter_ball,
    is_dot_ball,
    is_four,
    is_six,
    wicket_type,
    player_dismissed_id,
    is_dismissal,
    is_bowler_wicket,
    bowler_runs_conceded
)
