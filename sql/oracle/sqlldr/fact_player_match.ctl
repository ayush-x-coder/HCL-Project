OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/fact_player_match.csv'
BADFILE 'fact_player_match.bad'
DISCARDFILE 'fact_player_match.dsc'
TRUNCATE INTO TABLE FACT_PLAYER_MATCH
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    match_id,
    player_id,
    season_id,
    team_id,
    opposition_team_id,
    venue_id,
    is_player_of_match,
    batted_flag,
    runs_scored,
    balls_faced,
    fours,
    sixes,
    dot_balls_faced,
    was_dismissed,
    bowled_flag,
    legal_balls_bowled,
    runs_conceded,
    wickets_taken,
    dot_balls_bowled,
    wides_conceded,
    noballs_conceded,
    catches_taken,
    stumpings_made,
    run_outs_assisted,
    not_out_flag,
    is_fifty,
    is_hundred,
    is_four_wickets,
    is_five_wickets
)
