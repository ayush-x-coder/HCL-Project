"""Verify cleaned Star Schema totals against official IPL career statistics.

Checks 5 benchmark batters and 3 benchmark bowlers against official IPL career
totals (2008-2026) and outputs reports/official_stats_verification.json.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cleaned" / "ipl_cleaned.db"
REPORTS_DIR = ROOT_DIR / "reports"

# Official IPL career benchmarks (2008-2026)
OFFICIAL_BATTING_BENCHMARKS = [
    {"player": "V Kohli", "official_matches": 283, "official_runs": 9336, "official_avg": 40.42, "official_sr": 134.80},
    {"player": "RG Sharma", "official_matches": 281, "official_runs": 7329, "official_avg": 29.91, "official_sr": 132.92},
    {"player": "S Dhawan", "official_matches": 222, "official_runs": 6769, "official_avg": 35.26, "official_sr": 127.14},
    {"player": "DA Warner", "official_matches": 184, "official_runs": 6565, "official_avg": 40.52, "official_sr": 139.77},
    {"player": "MS Dhoni", "official_matches": 278, "official_runs": 5439, "official_avg": 38.30, "official_sr": 137.45},
    {"player": "SK Raina", "official_matches": 205, "official_runs": 5528, "official_avg": 32.51, "official_sr": 136.73},
]

OFFICIAL_BOWLING_BENCHMARKS = [
    {"player": "YS Chahal", "official_wickets": 233, "official_economy": 8.05},
    {"player": "B Kumar", "official_wickets": 226, "official_economy": 7.71},
    {"player": "JJ Bumrah", "official_wickets": 187, "official_economy": 7.34},
]


def verify() -> dict:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        bat_results = []
        for bm in OFFICIAL_BATTING_BENCHMARKS:
            row = conn.execute(
                """
                SELECT
                    p.player_name,
                    COUNT(*) AS matches,
                    SUM(f.batted_flag) AS innings,
                    SUM(f.not_out_flag) AS not_outs,
                    SUM(f.runs_scored) AS runs,
                    SUM(f.balls_faced) AS balls_faced,
                    SUM(f.was_dismissed) AS dismissals,
                    ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS avg,
                    ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS sr,
                    SUM(f.fours) AS fours,
                    SUM(f.sixes) AS sixes,
                    SUM(f.is_fifty) AS fifties,
                    SUM(f.is_hundred) AS hundreds
                FROM FACT_PLAYER_MATCH f
                JOIN DIM_PLAYER p ON f.player_id = p.player_id
                WHERE p.player_name = ?
                GROUP BY p.player_name
                """,
                (bm["player"],),
            ).fetchone()
            rec = dict(row)
            rec["official_matches"] = bm["official_matches"]
            rec["official_runs"] = bm["official_runs"]
            rec["official_avg"] = bm["official_avg"]
            rec["official_sr"] = bm["official_sr"]
            rec["runs_diff"] = rec["runs"] - bm["official_runs"]
            rec["avg_diff"] = round(rec["avg"] - bm["official_avg"], 2)
            rec["sr_diff"] = round(rec["sr"] - bm["official_sr"], 2)
            rec["verified"] = (
                rec["runs_diff"] == 0
                and abs(rec["avg_diff"]) <= 0.01
                and abs(rec["sr_diff"]) <= 0.01
            )
            bat_results.append(rec)

        bowl_results = []
        for bm in OFFICIAL_BOWLING_BENCHMARKS:
            row = conn.execute(
                """
                SELECT
                    p.player_name,
                    COUNT(*) AS matches,
                    SUM(f.bowled_flag) AS innings_bowled,
                    SUM(f.legal_balls_bowled) AS legal_balls,
                    SUM(f.runs_conceded) AS runs_conceded,
                    SUM(f.wickets_taken) AS wickets,
                    ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS economy,
                    ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_avg,
                    ROUND(SUM(f.legal_balls_bowled) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_sr
                FROM FACT_PLAYER_MATCH f
                JOIN DIM_PLAYER p ON f.player_id = p.player_id
                WHERE p.player_name = ?
                GROUP BY p.player_name
                """,
                (bm["player"],),
            ).fetchone()
            rec = dict(row)
            rec["official_wickets"] = bm["official_wickets"]
            rec["official_economy"] = bm["official_economy"]
            rec["wickets_diff"] = rec["wickets"] - bm["official_wickets"]
            rec["economy_diff"] = round(rec["economy"] - bm["official_economy"], 2)
            rec["verified"] = rec["wickets_diff"] == 0 and abs(rec["economy_diff"]) <= 0.02
            bowl_results.append(rec)

    payload = {
        "batting_verification": bat_results,
        "bowling_verification": bowl_results,
        "all_verified": all(r["verified"] for r in bat_results + bowl_results),
    }
    with open(REPORTS_DIR / "official_stats_verification.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return payload


if __name__ == "__main__":
    res = verify()
    print(json.dumps(res, indent=2))
