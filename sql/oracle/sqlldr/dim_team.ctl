OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/dim_team.csv'
BADFILE 'dim_team.bad'
DISCARDFILE 'dim_team.dsc'
TRUNCATE INTO TABLE DIM_TEAM
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    team_id,
    canonical_team_name,
    team_short_code,
    primary_color,
    is_active
)
