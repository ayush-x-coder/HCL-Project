-- =============================================================================
-- 01_ddl_star_schema.sql
-- Oracle Database DDL for IPL Player Performance Star Schema (2008 - 2026)
-- Compatible with Oracle 19c / 21c / 23ai
-- =============================================================================

-- Clean re-run drop block (ignore ORA-00942 if tables do not exist yet)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_DELIVERY', 'FACT_PLAYER_MATCH',
            'DIM_MATCH', 'DIM_PLAYER', 'DIM_VENUE', 'DIM_TEAM', 'DIM_SEASON'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- -----------------------------------------------------------------------------
-- 1. DIM_SEASON
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_SEASON (
    season_id     NUMBER(4)     NOT NULL,
    season_label  VARCHAR2(20)  NOT NULL,
    season_year   NUMBER(4)     NOT NULL,
    era_label     VARCHAR2(60)  NOT NULL,
    CONSTRAINT pk_dim_season PRIMARY KEY (season_id)
);

-- -----------------------------------------------------------------------------
-- 2. DIM_TEAM
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_TEAM (
    team_id              NUMBER(6)     NOT NULL,
    canonical_team_name  VARCHAR2(80)  NOT NULL,
    team_short_code      VARCHAR2(10)  NOT NULL,
    primary_color        VARCHAR2(10)  NOT NULL,
    is_active            NUMBER(1)     DEFAULT 1 NOT NULL,
    CONSTRAINT pk_dim_team PRIMARY KEY (team_id),
    CONSTRAINT uq_dim_team_name UNIQUE (canonical_team_name),
    CONSTRAINT chk_dim_team_active CHECK (is_active IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 3. DIM_VENUE
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_VENUE (
    venue_id              NUMBER(6)      NOT NULL,
    canonical_venue_name  VARCHAR2(150)  NOT NULL,
    city                  VARCHAR2(80)   NOT NULL,
    country               VARCHAR2(50)   NOT NULL,
    CONSTRAINT pk_dim_venue PRIMARY KEY (venue_id)
);

-- -----------------------------------------------------------------------------
-- 4. DIM_PLAYER
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_PLAYER (
    player_id      NUMBER(8)      NOT NULL,
    player_name    VARCHAR2(100)  NOT NULL,
    primary_role   VARCHAR2(40)   NOT NULL,
    first_season   NUMBER(4)      NOT NULL,
    last_season    NUMBER(4)      NOT NULL,
    total_matches  NUMBER(5)      DEFAULT 0 NOT NULL,
    CONSTRAINT pk_dim_player PRIMARY KEY (player_id),
    CONSTRAINT uq_dim_player_name UNIQUE (player_name)
);

-- -----------------------------------------------------------------------------
-- 5. DIM_MATCH
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_MATCH (
    match_id            NUMBER(10)    NOT NULL,
    season_id           NUMBER(4)     NOT NULL,
    venue_id            NUMBER(6)     NOT NULL,
    match_date          DATE          NOT NULL,
    match_number        VARCHAR2(30),
    team1_id            NUMBER(6)     NOT NULL,
    team2_id            NUMBER(6)     NOT NULL,
    toss_winner_id      NUMBER(6),
    toss_decision       VARCHAR2(20),
    winner_id           NUMBER(6),
    outcome_type        VARCHAR2(30)  NOT NULL,
    win_by_runs         NUMBER(4)     DEFAULT 0 NOT NULL,
    win_by_wickets      NUMBER(2)     DEFAULT 0 NOT NULL,
    player_of_match_id  NUMBER(8),
    CONSTRAINT pk_dim_match PRIMARY KEY (match_id),
    CONSTRAINT fk_match_season FOREIGN KEY (season_id) REFERENCES DIM_SEASON (season_id),
    CONSTRAINT fk_match_venue FOREIGN KEY (venue_id) REFERENCES DIM_VENUE (venue_id),
    CONSTRAINT fk_match_team1 FOREIGN KEY (team1_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_match_team2 FOREIGN KEY (team2_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_match_toss FOREIGN KEY (toss_winner_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_match_winner FOREIGN KEY (winner_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_match_potm FOREIGN KEY (player_of_match_id) REFERENCES DIM_PLAYER (player_id)
);

-- -----------------------------------------------------------------------------
-- 6. FACT_DELIVERY (Ball-by-Ball Atomic Grain)
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_DELIVERY (
    delivery_id           NUMBER(12)    NOT NULL,
    match_id              NUMBER(10)    NOT NULL,
    season_id             NUMBER(4)     NOT NULL,
    innings               NUMBER(2)     NOT NULL,
    is_super_over         NUMBER(1)     DEFAULT 0 NOT NULL,
    over_number           NUMBER(2)     NOT NULL,
    ball_number           NUMBER(2)     NOT NULL,
    match_phase           VARCHAR2(20)  NOT NULL,
    batting_team_id       NUMBER(6)     NOT NULL,
    bowling_team_id       NUMBER(6)     NOT NULL,
    striker_id            NUMBER(8)     NOT NULL,
    non_striker_id        NUMBER(8)     NOT NULL,
    bowler_id             NUMBER(8)     NOT NULL,
    runs_off_bat          NUMBER(2)     DEFAULT 0 NOT NULL,
    extras                NUMBER(2)     DEFAULT 0 NOT NULL,
    wides                 NUMBER(2)     DEFAULT 0 NOT NULL,
    noballs               NUMBER(2)     DEFAULT 0 NOT NULL,
    byes                  NUMBER(2)     DEFAULT 0 NOT NULL,
    legbyes               NUMBER(2)     DEFAULT 0 NOT NULL,
    penalty               NUMBER(2)     DEFAULT 0 NOT NULL,
    is_legal_ball         NUMBER(1)     NOT NULL,
    is_batter_ball        NUMBER(1)     NOT NULL,
    is_dot_ball           NUMBER(1)     NOT NULL,
    is_four               NUMBER(1)     NOT NULL,
    is_six                NUMBER(1)     NOT NULL,
    wicket_type           VARCHAR2(40),
    player_dismissed_id   NUMBER(8),
    is_dismissal          NUMBER(1)     DEFAULT 0 NOT NULL,
    is_bowler_wicket      NUMBER(1)     DEFAULT 0 NOT NULL,
    bowler_runs_conceded  NUMBER(2)     DEFAULT 0 NOT NULL,
    CONSTRAINT pk_fact_delivery PRIMARY KEY (delivery_id),
    CONSTRAINT fk_fd_match FOREIGN KEY (match_id) REFERENCES DIM_MATCH (match_id),
    CONSTRAINT fk_fd_season FOREIGN KEY (season_id) REFERENCES DIM_SEASON (season_id),
    CONSTRAINT fk_fd_bat_team FOREIGN KEY (batting_team_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_fd_bowl_team FOREIGN KEY (bowling_team_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_fd_striker FOREIGN KEY (striker_id) REFERENCES DIM_PLAYER (player_id),
    CONSTRAINT fk_fd_non_striker FOREIGN KEY (non_striker_id) REFERENCES DIM_PLAYER (player_id),
    CONSTRAINT fk_fd_bowler FOREIGN KEY (bowler_id) REFERENCES DIM_PLAYER (player_id),
    CONSTRAINT fk_fd_dismissed FOREIGN KEY (player_dismissed_id) REFERENCES DIM_PLAYER (player_id),
    CONSTRAINT chk_fd_super_over CHECK (is_super_over IN (0, 1)),
    CONSTRAINT chk_fd_phase CHECK (match_phase IN ('Powerplay', 'Middle', 'Death'))
);

-- -----------------------------------------------------------------------------
-- 7. FACT_PLAYER_MATCH (Player-Match Summary Grain for Player Cards)
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_PLAYER_MATCH (
    match_id            NUMBER(10)  NOT NULL,
    player_id           NUMBER(8)   NOT NULL,
    season_id           NUMBER(4)   NOT NULL,
    team_id             NUMBER(6)   NOT NULL,
    opposition_team_id  NUMBER(6)   NOT NULL,
    venue_id            NUMBER(6)   NOT NULL,
    is_player_of_match  NUMBER(1)   DEFAULT 0 NOT NULL,
    batted_flag         NUMBER(1)   DEFAULT 0 NOT NULL,
    runs_scored         NUMBER(4)   DEFAULT 0 NOT NULL,
    balls_faced         NUMBER(4)   DEFAULT 0 NOT NULL,
    fours               NUMBER(3)   DEFAULT 0 NOT NULL,
    sixes               NUMBER(3)   DEFAULT 0 NOT NULL,
    dot_balls_faced     NUMBER(3)   DEFAULT 0 NOT NULL,
    was_dismissed       NUMBER(1)   DEFAULT 0 NOT NULL,
    bowled_flag         NUMBER(1)   DEFAULT 0 NOT NULL,
    legal_balls_bowled  NUMBER(3)   DEFAULT 0 NOT NULL,
    runs_conceded       NUMBER(4)   DEFAULT 0 NOT NULL,
    wickets_taken       NUMBER(2)   DEFAULT 0 NOT NULL,
    dot_balls_bowled    NUMBER(3)   DEFAULT 0 NOT NULL,
    wides_conceded      NUMBER(3)   DEFAULT 0 NOT NULL,
    noballs_conceded    NUMBER(3)   DEFAULT 0 NOT NULL,
    catches_taken       NUMBER(2)   DEFAULT 0 NOT NULL,
    stumpings_made      NUMBER(2)   DEFAULT 0 NOT NULL,
    run_outs_assisted   NUMBER(2)   DEFAULT 0 NOT NULL,
    not_out_flag        NUMBER(1)   DEFAULT 0 NOT NULL,
    is_fifty            NUMBER(1)   DEFAULT 0 NOT NULL,
    is_hundred          NUMBER(1)   DEFAULT 0 NOT NULL,
    is_four_wickets     NUMBER(1)   DEFAULT 0 NOT NULL,
    is_five_wickets     NUMBER(1)   DEFAULT 0 NOT NULL,
    CONSTRAINT pk_fact_player_match PRIMARY KEY (match_id, player_id),
    CONSTRAINT fk_fpm_match FOREIGN KEY (match_id) REFERENCES DIM_MATCH (match_id),
    CONSTRAINT fk_fpm_player FOREIGN KEY (player_id) REFERENCES DIM_PLAYER (player_id),
    CONSTRAINT fk_fpm_season FOREIGN KEY (season_id) REFERENCES DIM_SEASON (season_id),
    CONSTRAINT fk_fpm_team FOREIGN KEY (team_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_fpm_opp FOREIGN KEY (opposition_team_id) REFERENCES DIM_TEAM (team_id),
    CONSTRAINT fk_fpm_venue FOREIGN KEY (venue_id) REFERENCES DIM_VENUE (venue_id)
);

-- -----------------------------------------------------------------------------
-- Analytical Indexes
-- -----------------------------------------------------------------------------
CREATE INDEX idx_dm_season ON DIM_MATCH (season_id);
CREATE INDEX idx_fd_match ON FACT_DELIVERY (match_id, innings);
CREATE INDEX idx_fd_striker ON FACT_DELIVERY (striker_id, is_super_over);
CREATE INDEX idx_fd_bowler ON FACT_DELIVERY (bowler_id, is_super_over);
CREATE INDEX idx_fd_season_phase ON FACT_DELIVERY (season_id, match_phase, is_super_over);
CREATE INDEX idx_fpm_player_season ON FACT_PLAYER_MATCH (player_id, season_id);
CREATE INDEX idx_fpm_team_season ON FACT_PLAYER_MATCH (team_id, season_id);
CREATE INDEX idx_fpm_venue ON FACT_PLAYER_MATCH (venue_id);
