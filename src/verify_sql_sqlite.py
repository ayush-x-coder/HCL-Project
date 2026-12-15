"""Execute and verify Star Schema SQL views & analytical queries against SQLite.

Translates Oracle NVL/LISTAGG/MOD functions to SQLite equivalents so every
view in sql/oracle/03_views_batting_bowling.sql and every analytical query in
sql/oracle/04_analytical_queries.sql is tested locally against real data.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cleaned" / "ipl_cleaned.db"
REPORTS_DIR = ROOT_DIR / "reports"

SQLITE_VIEWS_SQL = """
DROP VIEW IF EXISTS VW_PLAYER_BATTING_SEASON;
CREATE VIEW VW_PLAYER_BATTING_SEASON AS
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
    DENSE_RANK() OVER (PARTITION BY sb.season_year ORDER BY sb.runs_scored DESC) AS season_runs_dense_rank,
    RANK() OVER (PARTITION BY sb.season_year ORDER BY sb.runs_scored DESC) AS season_runs_comp_rank,
    ROW_NUMBER() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.runs_scored DESC, COALESCE(sb.batting_strike_rate, 0) DESC, COALESCE(sb.batting_average, 0) DESC
    ) AS season_runs_tiebreak_rank
FROM season_bat sb;

DROP VIEW IF EXISTS VW_PLAYER_BATTING_CAREER;
CREATE VIEW VW_PLAYER_BATTING_CAREER AS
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

DROP VIEW IF EXISTS VW_PLAYER_BOWLING_SEASON;
CREATE VIEW VW_PLAYER_BOWLING_SEASON AS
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
        (SUM(f.legal_balls_bowled) / 6) + ((SUM(f.legal_balls_bowled) % 6) / 10.0) AS overs_bowled,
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
    DENSE_RANK() OVER (PARTITION BY sb.season_year ORDER BY sb.wickets_taken DESC) AS season_wickets_dense_rank,
    RANK() OVER (PARTITION BY sb.season_year ORDER BY sb.wickets_taken DESC) AS season_wickets_comp_rank,
    ROW_NUMBER() OVER (
        PARTITION BY sb.season_year
        ORDER BY sb.wickets_taken DESC, COALESCE(sb.economy_rate, 999) ASC, COALESCE(sb.bowling_strike_rate, 999) ASC
    ) AS season_wickets_tiebreak_rank
FROM season_bowl sb;

DROP VIEW IF EXISTS VW_PLAYER_BOWLING_CAREER;
CREATE VIEW VW_PLAYER_BOWLING_CAREER AS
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
        (SUM(f.legal_balls_bowled) / 6) + ((SUM(f.legal_balls_bowled) % 6) / 10.0) AS overs_bowled,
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
"""


def run_verification() -> dict:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(SQLITE_VIEWS_SQL)

        orange_caps = [
            dict(r)
            for r in conn.execute(
                """
                SELECT season_year, player_name, primary_team_code, innings_batted, not_outs,
                       runs_scored, batting_average, batting_strike_rate, season_runs_dense_rank
                FROM VW_PLAYER_BATTING_SEASON
                WHERE season_runs_dense_rank = 1
                ORDER BY season_year DESC
                """
            ).fetchall()
        ]

        purple_caps = [
            dict(r)
            for r in conn.execute(
                """
                SELECT season_year, player_name, primary_team_code, innings_bowled, overs_bowled,
                       wickets_taken, economy_rate, season_wickets_dense_rank
                FROM VW_PLAYER_BOWLING_SEASON
                WHERE season_wickets_dense_rank = 1
                ORDER BY season_year DESC
                """
            ).fetchall()
        ]

        unbeaten_seasons = [
            dict(r)
            for r in conn.execute(
                """
                SELECT season_year, player_name, innings_batted, not_outs, dismissals,
                       runs_scored, batting_average, batting_strike_rate
                FROM VW_PLAYER_BATTING_SEASON
                WHERE dismissals = 0 AND runs_scored >= 30
                ORDER BY runs_scored DESC
                LIMIT 10
                """
            ).fetchall()
        ]

        zero_ball_innings = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.season_year, p.player_name, f.match_id, f.runs_scored, f.balls_faced,
                       f.not_out_flag, ROUND(f.runs_scored * 100.0 / NULLIF(f.balls_faced, 0), 2) AS safe_strike_rate
                FROM FACT_PLAYER_MATCH f
                JOIN DIM_PLAYER p ON f.player_id = p.player_id
                JOIN DIM_SEASON s ON f.season_id = s.season_id
                WHERE f.batted_flag = 1 AND f.balls_faced = 0
                LIMIT 10
                """
            ).fetchall()
        ]

        bowling_ties = [
            dict(r)
            for r in conn.execute(
                """
                SELECT season_year, season_wickets_dense_rank AS shared_rank, COUNT(*) AS tied_players_count,
                       GROUP_CONCAT(player_name || ' (' || wickets_taken || 'w)', ', ') AS tied_players
                FROM VW_PLAYER_BOWLING_SEASON
                WHERE season_wickets_dense_rank <= 3
                GROUP BY season_year, season_wickets_dense_rank
                HAVING COUNT(*) > 1
                ORDER BY season_year DESC, shared_rank ASC
                LIMIT 15
                """
            ).fetchall()
        ]

        phase_splits = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.player_name, d.match_phase, SUM(d.runs_off_bat) AS phase_runs,
                       SUM(d.is_batter_ball) AS phase_balls,
                       ROUND(SUM(d.runs_off_bat) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS phase_sr
                FROM FACT_DELIVERY d
                JOIN DIM_PLAYER p ON d.striker_id = p.player_id
                WHERE d.is_super_over = 0
                  AND p.player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'DA Warner', 'AB de Villiers')
                GROUP BY p.player_name, d.match_phase
                ORDER BY p.player_name, CASE d.match_phase WHEN 'Powerplay' THEN 1 WHEN 'Middle' THEN 2 ELSE 3 END
                """
            ).fetchall()
        ]

    # Assertions on edge-case handling
    assert len(orange_caps) >= 19, "Expected Orange Cap winners for all 19 seasons"
    assert len(purple_caps) >= 19, "Expected Purple Cap winners for all 19 seasons"
    assert all(r["batting_average"] is None for r in unbeaten_seasons), "Zero-dismissal seasons must yield NULL average"
    assert all(r["safe_strike_rate"] is None for r in zero_ball_innings), "Zero-ball innings must yield NULL strike rate"
    assert len(bowling_ties) > 0, "Expected tied ranks in bowling leaderboards"

    summary = {
        "orange_cap_winners_count": len(orange_caps),
        "purple_cap_winners_count": len(purple_caps),
        "latest_orange_caps": orange_caps[:5],
        "latest_purple_caps": purple_caps[:5],
        "unbeaten_seasons_sample": unbeaten_seasons[:5],
        "zero_ball_innings_sample": zero_ball_innings[:5],
        "bowling_rank_ties_sample": bowling_ties[:8],
        "phase_splits_sample": phase_splits[:9],
        "all_assertions_passed": True,
    }
    with open(REPORTS_DIR / "sql_query_verification.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


if __name__ == "__main__":
    out = run_verification()
    print(json.dumps(out, indent=2))
