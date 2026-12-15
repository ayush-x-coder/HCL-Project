OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/dim_player.csv'
BADFILE 'dim_player.bad'
DISCARDFILE 'dim_player.dsc'
TRUNCATE INTO TABLE DIM_PLAYER
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    player_id,
    player_name,
    primary_role,
    first_season,
    last_season,
    total_matches
)
