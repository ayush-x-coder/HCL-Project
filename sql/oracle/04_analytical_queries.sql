-- =============================================================================
-- 04_analytical_queries.sql
-- Production Oracle SQL Analytical Queries for IPL Player Performance Dashboard
-- Covers:
--   Q1: Benchmark Verification for 5 Sample Batters & 3 Bowlers
--   Q2: Orange Cap & Purple Cap Top Performers by Season (with Tie Handling)
--   Q3: Edge-Case Audit — Not-Out Innings (Zero Dismissals), Ties in Rank, Zero/Missing Balls
--   Q4: Phase-Wise Performance Breakdown (Powerplay / Middle / Death)
--   Q5: Side-by-Side Player Comparison & Head-to-Head Batter vs Bowler Matchup
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q1: Verification Query for Benchmark Players
-- -----------------------------------------------------------------------------
SELECT
    player_name,
    matches_played,
    innings_batted,
    not_outs,
    runs_scored,
    balls_faced,
    batting_average,
    batting_strike_rate,
    fours,
    sixes,
    fifties,
    hundreds,
    career_runs_dense_rank
FROM VW_PLAYER_BATTING_CAREER
WHERE player_name IN ('V Kohli', 'RG Sharma', 'S Dhawan', 'DA Warner', 'MS Dhoni', 'SK Raina')
ORDER BY runs_scored DESC;

SELECT
    player_name,
    matches_played,
    innings_bowled,
    overs_bowled,
    runs_conceded,
    wickets_taken,
    economy_rate,
    bowling_average,
    bowling_strike_rate,
    dot_ball_pct,
    career_wickets_dense_rank
FROM VW_PLAYER_BOWLING_CAREER
WHERE player_name IN ('YS Chahal', 'B Kumar', 'JJ Bumrah')
ORDER BY wickets_taken DESC;

-- -----------------------------------------------------------------------------
-- Q2: Top Performers by Season — Orange Cap (Runs) & Purple Cap (Wickets)
-- Preserves ties via DENSE_RANK() = 1 while showing tie-breaker order
-- -----------------------------------------------------------------------------
SELECT
    season_year,
    player_name,
    primary_team_code,
    innings_batted,
    not_outs,
    runs_scored,
    batting_average,
    batting_strike_rate,
    season_runs_dense_rank,
    season_runs_tiebreak_rank
FROM VW_PLAYER_BATTING_SEASON
WHERE season_runs_dense_rank <= 3
ORDER BY season_year DESC, season_runs_dense_rank ASC, season_runs_tiebreak_rank ASC;

SELECT
    season_year,
    player_name,
    primary_team_code,
    innings_bowled,
    overs_bowled,
    wickets_taken,
    economy_rate,
    bowling_strike_rate,
    season_wickets_dense_rank,
    season_wickets_tiebreak_rank
FROM VW_PLAYER_BOWLING_SEASON
WHERE season_wickets_dense_rank <= 3
ORDER BY season_year DESC, season_wickets_dense_rank ASC, season_wickets_tiebreak_rank ASC;

-- -----------------------------------------------------------------------------
-- Q3: Explicit Edge-Case Queries
--   (a) Unbeaten seasons (0 dismissals -> batting_average IS NULL, not div-by-zero)
--   (b) Zero-ball non-striker innings (balls_faced = 0 -> strike_rate IS NULL)
--   (c) Season rank ties (multiple players sharing identical wickets or runs rank)
-- -----------------------------------------------------------------------------
-- 3a. Players unbeaten in a season with >= 30 runs
SELECT
    season_year,
    player_name,
    innings_batted,
    not_outs,
    dismissals,
    runs_scored,
    batting_average,
    batting_strike_rate
FROM VW_PLAYER_BATTING_SEASON
WHERE dismissals = 0
  AND runs_scored >= 30
ORDER BY runs_scored DESC;

-- 3b. Zero-ball batting appearances (non-striker only / missing balls faced)
SELECT
    s.season_year,
    p.player_name,
    f.match_id,
    f.runs_scored,
    f.balls_faced,
    f.not_out_flag,
    ROUND(f.runs_scored * 100.0 / NULLIF(f.balls_faced, 0), 2) AS safe_strike_rate
FROM FACT_PLAYER_MATCH f
JOIN DIM_PLAYER p ON f.player_id = p.player_id
JOIN DIM_SEASON s ON f.season_id = s.season_id
WHERE f.batted_flag = 1
  AND f.balls_faced = 0
FETCH FIRST 20 ROWS ONLY;

-- 3c. Seasons where top wicket-takers or top scorers tied on rank
SELECT
    season_year,
    season_wickets_dense_rank AS shared_rank,
    COUNT(*) AS tied_players_count,
    LISTAGG(player_name || ' (' || wickets_taken || 'w)', ', ')
        WITHIN GROUP (ORDER BY economy_rate ASC) AS tied_players
FROM VW_PLAYER_BOWLING_SEASON
WHERE season_wickets_dense_rank <= 3
GROUP BY season_year, season_wickets_dense_rank
HAVING COUNT(*) > 1
ORDER BY season_year DESC, shared_rank ASC;

-- -----------------------------------------------------------------------------
-- Q4: Phase-Wise Batting & Bowling Breakdown from FACT_DELIVERY
-- -----------------------------------------------------------------------------
SELECT
    p.player_name,
    d.match_phase,
    SUM(d.runs_off_bat) AS phase_runs,
    SUM(d.is_batter_ball) AS phase_balls,
    SUM(d.is_four) AS fours,
    SUM(d.is_six) AS sixes,
    ROUND(SUM(d.runs_off_bat) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS phase_sr,
    ROUND(SUM(d.is_dot_ball) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS dot_pct
FROM FACT_DELIVERY d
JOIN DIM_PLAYER p ON d.striker_id = p.player_id
WHERE d.is_super_over = 0
  AND p.player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'DA Warner', 'AB de Villiers')
GROUP BY p.player_name, d.match_phase
ORDER BY p.player_name,
         CASE d.match_phase WHEN 'Powerplay' THEN 1 WHEN 'Middle' THEN 2 ELSE 3 END;

-- -----------------------------------------------------------------------------
-- Q5: Player Comparison & Direct Batter vs Bowler Matchup
-- -----------------------------------------------------------------------------
SELECT
    bat.player_name AS batter,
    bowl.player_name AS bowler,
    COUNT(DISTINCT d.match_id) AS matches_faced,
    SUM(d.is_batter_ball) AS balls_faced,
    SUM(d.runs_off_bat) AS runs_scored,
    SUM(CASE WHEN d.is_bowler_wicket = 1 THEN 1 ELSE 0 END) AS dismissals,
    SUM(d.is_four) AS fours,
    SUM(d.is_six) AS sixes,
    ROUND(SUM(d.runs_off_bat) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS matchup_sr,
    ROUND(SUM(d.runs_off_bat) * 1.0 / NULLIF(SUM(CASE WHEN d.is_bowler_wicket = 1 THEN 1 ELSE 0 END), 0), 2) AS matchup_avg
FROM FACT_DELIVERY d
JOIN DIM_PLAYER bat  ON d.striker_id = bat.player_id
JOIN DIM_PLAYER bowl ON d.bowler_id = bowl.player_id
WHERE d.is_super_over = 0
  AND bat.player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni')
  AND bowl.player_name IN ('JJ Bumrah', 'YS Chahal', 'SP Narine', 'R Ashwin')
GROUP BY bat.player_name, bowl.player_name
HAVING SUM(d.is_batter_ball) >= 12
ORDER BY bat.player_name, runs_scored DESC;
