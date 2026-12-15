OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/dim_season.csv'
BADFILE 'dim_season.bad'
DISCARDFILE 'dim_season.dsc'
TRUNCATE INTO TABLE DIM_SEASON
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    season_id,
    season_label,
    season_year,
    era_label
)
