OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/dim_match.csv'
BADFILE 'dim_match.bad'
DISCARDFILE 'dim_match.dsc'
TRUNCATE INTO TABLE DIM_MATCH
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    match_id,
    season_id,
    venue_id,
    match_date DATE "YYYY-MM-DD",
    match_number,
    team1_id,
    team2_id,
    toss_winner_id,
    toss_decision,
    winner_id,
    outcome_type,
    win_by_runs,
    win_by_wickets,
    player_of_match_id
)
