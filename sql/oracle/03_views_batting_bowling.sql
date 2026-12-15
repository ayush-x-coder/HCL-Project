-- =============================================================================
-- 03_views_batting_bowling.sql
-- Oracle Views for IPL Batting, Bowling, Rankings & Power BI Player Cards
-- Handles:
--   - Not-out innings (average uses NULLIF(dismissals, 0))
--   - Missing/zero balls data (strike rate & economy use NULLIF(..., 0))
--   - Ties in rank (DENSE_RANK() & RANK())
--   - Super Overs excluded from official career/season metrics
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Season-Level Batting Aggregates & Rankings
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PLAYER_BATTING_SEASON AS
WITH season_bat AS (
    SELECT
        f.season_id,
        s.season_year,
        s.era_label,
        f.player_id,
        p.player_name,
        p.primary_role,
        MAX(t.team_short_code) AS primary_team_code,
        COUNT(*) AS matches_played,
        SUM(f.batted_flag) AS innings_batted,
        SUM(f.not_out_flag) AS not_outs,
        SUM(f.was_dismissed) AS dismissals,
        SUM(f.runs_scored) AS runs_scored,
        SUM(f.balls_faced) AS balls_faced,
        SUM(f.fours) AS fours,
        SUM(f.sixes) AS sixes,
        SUM(f.is_fifty) AS fifties,
        SUM(f.is_hundred) AS hundreds,
        MAX(CASE WHEN f.batted_flag = 1 THEN f.runs_scored END) AS highest_score,
        ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS batting_average,
        ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS batting_strike_rate,
        ROUND((SUM(f.fours) * 4 + SUM(f.sixes) * 6) * 100.0 / NULLIF(SUM(f.runs_scored), 0), 2) AS boundary_pct
    FROM FACT_PLAYER_MATCH f
    JOIN DIM_PLAYER p ON f.player_id = p.player_id
    JOIN DIM_SEASON s ON f.season_id = s.season_id
    JOIN DIM_TEAM t   ON f.team_id = t.team_id
    GROUP BY f.season_id, s.season_year, s.era_label, f.player_id, p.player_name, p.primary_role
    HAVING SUM(f.batted_flag) > 0
)
SELECT
    sb.*,
    DENSE_RANK() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.runs_scored DESC
    ) AS season_runs_dense_rank,
    RANK() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.runs_scored DESC
    ) AS season_runs_comp_rank,
    ROW_NUMBER() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.runs_scored DESC, NVL(sb.batting_strike_rate, 0) DESC, NVL(sb.batting_average, 0) DESC
    ) AS season_runs_tiebreak_rank
FROM season_bat sb;

-- -----------------------------------------------------------------------------
-- 2. Career Batting Summary & Rankings
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PLAYER_BATTING_CAREER AS
WITH career_bat AS (
    SELECT
        f.player_id,
        p.player_name,
        p.primary_role,
        p.first_season,
        p.last_season,
        COUNT(*) AS matches_played,
        SUM(f.batted_flag) AS innings_batted,
        SUM(f.not_out_flag) AS not_outs,
        SUM(f.was_dismissed) AS dismissals,
        SUM(f.runs_scored) AS runs_scored,
        SUM(f.balls_faced) AS balls_faced,
        SUM(f.fours) AS fours,
        SUM(f.sixes) AS sixes,
        SUM(f.is_fifty) AS fifties,
        SUM(f.is_hundred) AS hundreds,
        MAX(CASE WHEN f.batted_flag = 1 THEN f.runs_scored END) AS highest_score,
        SUM(f.is_player_of_match) AS potm_awards,
        ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS batting_average,
        ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS batting_strike_rate,
        ROUND((SUM(f.fours) * 4 + SUM(f.sixes) * 6) * 100.0 / NULLIF(SUM(f.runs_scored), 0), 2) AS boundary_pct
    FROM FACT_PLAYER_MATCH f
    JOIN DIM_PLAYER p ON f.player_id = p.player_id
    GROUP BY f.player_id, p.player_name, p.primary_role, p.first_season, p.last_season
    HAVING SUM(f.batted_flag) > 0
)
SELECT
    cb.*,
    DENSE_RANK() OVER (ORDER BY cb.runs_scored DESC) AS career_runs_dense_rank,
    RANK() OVER (ORDER BY cb.runs_scored DESC) AS career_runs_comp_rank
FROM career_bat cb;

-- -----------------------------------------------------------------------------
-- 3. Season-Level Bowling Aggregates & Rankings
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PLAYER_BOWLING_SEASON AS
WITH season_bowl AS (
    SELECT
        f.season_id,
        s.season_year,
        s.era_label,
        f.player_id,
        p.player_name,
        p.primary_role,
        MAX(t.team_short_code) AS primary_team_code,
        COUNT(*) AS matches_played,
        SUM(f.bowled_flag) AS innings_bowled,
        SUM(f.legal_balls_bowled) AS legal_balls,
        FLOOR(SUM(f.legal_balls_bowled) / 6) + (MOD(SUM(f.legal_balls_bowled), 6) / 10.0) AS overs_bowled,
        SUM(f.runs_conceded) AS runs_conceded,
        SUM(f.wickets_taken) AS wickets_taken,
        SUM(f.dot_balls_bowled) AS dot_balls,
        SUM(f.is_four_wickets) AS four_wickets,
        SUM(f.is_five_wickets) AS five_wickets,
        MAX(f.wickets_taken) AS best_innings_wickets,
        ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS economy_rate,
        ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_average,
        ROUND(SUM(f.legal_balls_bowled) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_strike_rate,
        ROUND(SUM(f.dot_balls_bowled) * 100.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS dot_ball_pct
    FROM FACT_PLAYER_MATCH f
    JOIN DIM_PLAYER p ON f.player_id = p.player_id
    JOIN DIM_SEASON s ON f.season_id = s.season_id
    JOIN DIM_TEAM t   ON f.team_id = t.team_id
    GROUP BY f.season_id, s.season_year, s.era_label, f.player_id, p.player_name, p.primary_role
    HAVING SUM(f.bowled_flag) > 0
)
SELECT
    sb.*,
    DENSE_RANK() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.wickets_taken DESC
    ) AS season_wickets_dense_rank,
    RANK() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.wickets_taken DESC
    ) AS season_wickets_comp_rank,
    ROW_NUMBER() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.wickets_taken DESC, NVL(sb.economy_rate, 999) ASC, NVL(sb.bowling_strike_rate, 999) ASC
    ) AS season_wickets_tiebreak_rank
FROM season_bowl sb;

-- -----------------------------------------------------------------------------
-- 4. Career Bowling Summary & Rankings
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PLAYER_BOWLING_CAREER AS
WITH career_bowl AS (
    SELECT
        f.player_id,
        p.player_name,
        p.primary_role,
        p.first_season,
        p.last_season,
        COUNT(*) AS matches_played,
        SUM(f.bowled_flag) AS innings_bowled,
        SUM(f.legal_balls_bowled) AS legal_balls,
        FLOOR(SUM(f.legal_balls_bowled) / 6) + (MOD(SUM(f.legal_balls_bowled), 6) / 10.0) AS overs_bowled,
        SUM(f.runs_conceded) AS runs_conceded,
        SUM(f.wickets_taken) AS wickets_taken,
        SUM(f.dot_balls_bowled) AS dot_balls,
        SUM(f.is_four_wickets) AS four_wickets,
        SUM(f.is_five_wickets) AS five_wickets,
        ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS economy_rate,
        ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_average,
        ROUND(SUM(f.legal_balls_bowled) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_strike_rate,
        ROUND(SUM(f.dot_balls_bowled) * 100.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS dot_ball_pct
    FROM FACT_PLAYER_MATCH f
    JOIN DIM_PLAYER p ON f.player_id = p.player_id
    GROUP BY f.player_id, p.player_name, p.primary_role, p.first_season, p.last_season
    HAVING SUM(f.bowled_flag) > 0
)
SELECT
    cb.*,
    DENSE_RANK() OVER (ORDER BY cb.wickets_taken DESC) AS career_wickets_dense_rank,
    RANK() OVER (ORDER BY cb.wickets_taken DESC) AS career_wickets_comp_rank
FROM career_bowl cb;

-- -----------------------------------------------------------------------------
-- 5. Unified Player Card View (Batting + Bowling + Fielding + Awards)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PLAYER_CARD_SUMMARY AS
SELECT
    p.player_id,
    p.player_name,
    p.primary_role,
    p.first_season,
    p.last_season,
    COUNT(*) AS matches_played,
    SUM(f.is_player_of_match) AS potm_awards,
    -- Batting
    SUM(f.batted_flag) AS innings_batted,
    SUM(f.not_out_flag) AS not_outs,
    SUM(f.runs_scored) AS runs_scored,
    SUM(f.balls_faced) AS balls_faced,
    ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS batting_average,
    ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS batting_strike_rate,
    MAX(CASE WHEN f.batted_flag = 1 THEN f.runs_scored END) AS highest_score,
    SUM(f.fifties_plus) AS fifties_plus,
    SUM(f.fours) AS fours,
    SUM(f.sixes) AS sixes,
    -- Bowling
    SUM(f.bowled_flag) AS innings_bowled,
    SUM(f.legal_balls_bowled) AS legal_balls_bowled,
    SUM(f.runs_conceded) AS runs_conceded,
    SUM(f.wickets_taken) AS wickets_taken,
    ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS economy_rate,
    ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_average,
    ROUND(SUM(f.legal_balls_bowled) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_strike_rate,
    -- Fielding
    SUM(f.catches_taken) AS catches_taken,
    SUM(f.stumpings_made) AS stumpings_made,
    SUM(f.run_outs_assisted) AS run_outs_assisted
FROM (
    SELECT
        fpm.*,
        (fpm.is_fifty + fpm.is_hundred) AS fifties_plus
    FROM FACT_PLAYER_MATCH fpm
) f
JOIN DIM_PLAYER p ON f.player_id = p.player_id
GROUP BY p.player_id, p.player_name, p.primary_role, p.first_season, p.last_season;
