OPTIONS (SKIP=1)
LOAD DATA
INFILE '../../data/cleaned/dim_venue.csv'
BADFILE 'dim_venue.bad'
DISCARDFILE 'dim_venue.dsc'
TRUNCATE INTO TABLE DIM_VENUE
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    venue_id,
    canonical_venue_name,
    city,
    country
)
