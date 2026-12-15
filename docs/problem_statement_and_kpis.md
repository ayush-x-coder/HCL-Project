# Problem Statement & KPI Definitions

## 1. Business Problem Statement
Franchise analysts, scouts, broadcasters, and cricket enthusiasts evaluate Indian Premier League (IPL) players across **19 seasons (2008–2026)** spanning **1,243 matches** and **295,732 ball-by-ball deliveries**. Raw ball-by-ball cricket logs cannot be aggregated directly with naive `SUM`/`AVG` formulas because of critical domain and data-quality nuances:

1. **Super Over contamination**: Tied matches include Super Over innings (`innings >= 3`), which are excluded from official IPL career batting and bowling records.
2. **Not-out innings & `retired hurt`**: Batting average divides total runs by **dismissals**, not innings batted; `retired hurt` is not an official dismissal, whereas `retired out` is. Players with zero dismissals in a slice must safely yield `NULL` rather than division-by-zero errors or inflated averages.
3. **Missing / zero balls faced & extras rules**:
   - Wides do **not** count toward a batter's balls faced, while no-balls **do**.
   - Neither wides nor no-balls count as legal deliveries bowled by a bowler.
   - Non-striker-only appearances (343 innings in IPL history where a batter faced 0 balls) and missing ball records must be handled safely using `NULLIF` guards.
4. **Ties in leaderboard rankings**: Multiple players frequently finish a season or era tied on runs or wickets; ranking queries must preserve ties cleanly (`DENSE_RANK` / `RANK`) alongside deterministic cricket tie-breakers.
5. **Franchise & venue rebranding**: Teams (e.g., *Delhi Daredevils* -> *Delhi Capitals*, *Kings XI Punjab* -> *Punjab Kings*, *Royal Challengers Bangalore* -> *Royal Challengers Bengaluru*) and stadiums (e.g., *Feroz Shah Kotla* -> *Arun Jaitley Stadium*) changed names across seasons and require canonical mapping for longitudinal player comparisons.

**Objective**: Build an end-to-end **IPL Player Performance Analytics Pipeline & Dashboard** that ingests raw ball-by-ball IPL data, cleans and models it into a **Star Schema** in Python and **Oracle SQL**, verifies career aggregates against official IPL records for benchmark players, and delivers interactive **Player Cards**, **Season Top Performers with Drill-down**, and a **Head-to-Head Player Comparison** experience.

---

## 2. Official KPI Definitions

> **Scope Rule**: Unless explicitly stated as *All Innings (incl. Super Overs)*, all official batting and bowling KPIs filter to regular match innings (`innings IN (1, 2)` and `is_super_over = 0`).

### 2.1 Batting KPIs

| KPI | Formula / Rule | Edge-Case Handling |
| :--- | :--- | :--- |
| **Matches (`matches`)** | Distinct `match_id` where player is in the playing XI / impact roster (`FACT_PLAYER_MATCH`) | Includes matches where player did not bat or bowl |
| **Innings Batted (`innings_batted`)** | Distinct `(match_id, innings)` where player appeared as `striker`, `non_striker`, or `player_dismissed` | Includes 0-ball non-striker innings |
| **Not Outs (`not_outs`)** | `innings_batted - dismissals` | `retired hurt` counts as not out; `retired out` counts as out |
| **Dismissals (`dismissals`)** | Count of deliveries where `player_dismissed = player` and `wicket_type <> 'retired hurt'` | Prevents division by zero via `NULLIF(dismissals, 0)` |
| **Runs Scored (`runs_scored`)** | `SUM(runs_off_bat)` | Excludes `extras` (wides, no-balls, byes, leg-byes, penalty) |
| **Balls Faced (`balls_faced`)** | Count of deliveries as `striker` where `wides = 0` | No-balls count as balls faced; wides do not |
| **Batting Average (`batting_average`)** | `runs_scored / NULLIF(dismissals, 0)` | Returns `NULL` (displayed as `—` / unbeaten) when `dismissals = 0` |
| **Batting Strike Rate (`batting_strike_rate`)** | `(runs_scored * 100.0) / NULLIF(balls_faced, 0)` | Safe when `balls_faced = 0` or missing |
| **Fours (`fours`) & Sixes (`sixes`)** | `runs_off_bat IN (4, 6)` AND `non_boundary = 0` | Excludes all-run 4s and overthrow 4s/6s flagged `non_boundary = 1` |
| **Boundary % (`boundary_pct`)** | `((4 * fours + 6 * sixes) * 100.0) / NULLIF(runs_scored, 0)` | Measures boundary reliance |
| **Highest Score (`highest_score`)** | `MAX(innings_runs)` with `*` marker if `was_dismissed = 0` | Evaluated at `(match_id, innings, player)` grain |
| **50s / 100s** | Count of innings with `50 <= runs <= 99` (`fifties`) and `runs >= 100` (`hundreds`) | Matches official IPL milestone conventions |

### 2.2 Bowling KPIs

| KPI | Formula / Rule | Edge-Case Handling |
| :--- | :--- | :--- |
| **Innings Bowled (`innings_bowled`)** | Distinct `(match_id, innings)` where player bowled `>= 1` delivery | Excludes Super Overs |
| **Legal Balls (`legal_balls`)** | Count of deliveries where `wides = 0 AND noballs = 0` | Excludes illegal deliveries |
| **Overs Bowled (`overs_display`)** | `FLOOR(legal_balls / 6) + (MOD(legal_balls, 6) / 10.0)` | Uses `legal_balls / 6.0` (decimal overs) in Economy Rate |
| **Runs Conceded (`runs_conceded`)** | `SUM(runs_off_bat + wides + noballs)` | Excludes `byes`, `legbyes`, and `penalty` |
| **Wickets (`wickets`)** | Deliveries where `wicket_type IN ('caught', 'bowled', 'lbw', 'caught and bowled', 'stumped', 'hit wicket')` | Excludes `run out`, `retired hurt`, `retired out`, `obstructing the field` |
| **Economy Rate (`economy_rate`)** | `runs_conceded / NULLIF(legal_balls / 6.0, 0)` | Safe if `legal_balls = 0` (e.g., wide-only over before injury) |
| **Bowling Average (`bowling_average`)** | `runs_conceded / NULLIF(wickets, 0)` | `NULL` when `wickets = 0` |
| **Bowling Strike Rate (`bowling_strike_rate`)** | `legal_balls / NULLIF(wickets, 0)` | Legal balls per wicket |
| **Dot Ball % (`dot_ball_pct`)** | `(dot_balls * 100.0) / NULLIF(legal_balls, 0)` | Legal delivery with `runs_off_bat = 0 AND extras = 0` |
| **4W / 5W Hauls** | Innings with `wickets = 4` (`four_wickets`) and `wickets >= 5` (`five_wickets`) | Standard IPL bowling card milestones |

### 2.3 Phase Splits & Ranking Rules
- **Match Phases**:
  - **Powerplay**: Overs 1–6 (`over_number BETWEEN 0 AND 5`)
  - **Middle Overs**: Overs 7–15 (`over_number BETWEEN 6 AND 14`)
  - **Death Overs**: Overs 16–20 (`over_number >= 15`)
- **Leaderboard Ranking**:
  - Primary rank uses `DENSE_RANK()` (ties share identical rank, next rank increments by 1 without gaps).
  - Competition rank (`RANK()`) is also exposed where gap-preserving ranks are required.
  - Tie-breakers for deterministic ordering:
    - Batting: `runs_scored DESC, batting_strike_rate DESC, batting_average DESC`
    - Bowling: `wickets DESC, economy_rate ASC, bowling_strike_rate ASC`
