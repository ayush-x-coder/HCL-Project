# Star Schema Design — IPL Player Performance Warehouse

## 1. Architecture & Grain
The data model follows a **Kimball Star Schema** designed for Oracle SQL analytical queries and Power BI relationships:

- **Fact Table 1 — `FACT_DELIVERY` (Atomic Ball-by-Ball Grain)**: One row per legal or extra delivery (`match_id`, `innings`, `delivery_seq`). Supports phase splits (Powerplay / Middle / Death), boundary analysis, dot-ball %, and head-to-head batter-vs-bowler matchups.
- **Fact Table 2 — `FACT_PLAYER_MATCH` (Player-Match Summary Grain)**: One row per `(match_id, player_id)` for all participating XI/impact players. Pre-aggregates batting, bowling, and fielding contributions per match so Power BI Player Cards, not-out calculations, `50s/100s`, `4W/5W` hauls, and cross-filtering run instantaneously without many-to-many role ambiguity.
- **Conformed Dimensions**:
  - `DIM_SEASON` (`season_id`, `season_label`, `season_year`, `era_label`)
  - `DIM_TEAM` (`team_id`, `raw_team_name`, `canonical_team_name`, `team_short_code`, `primary_color`, `is_active`)
  - `DIM_VENUE` (`venue_id`, `raw_venue_name`, `canonical_venue_name`, `city`, `country`)
  - `DIM_PLAYER` (`player_id`, `player_name`, `primary_role`, `first_season`, `last_season`, `total_matches`)
  - `DIM_MATCH` (`match_id`, `season_id`, `venue_id`, `match_date`, `match_number`, `team1_id`, `team2_id`, `toss_winner_id`, `toss_decision`, `winner_id`, `outcome_type`, `win_by_runs`, `win_by_wickets`, `player_of_match_id`)

![IPL Star Schema Diagram](star_schema.svg)

---

## 2. Star Schema Diagram (Mermaid)

```mermaid
erDiagram
    DIM_SEASON ||--o{ DIM_MATCH : "hosts"
    DIM_VENUE ||--o{ DIM_MATCH : "stages"
    DIM_TEAM ||--o{ DIM_MATCH : "team1 / team2 / winner"
    DIM_MATCH ||--o{ FACT_DELIVERY : "contains"
    DIM_MATCH ||--o{ FACT_PLAYER_MATCH : "summarizes"
    DIM_SEASON ||--o{ FACT_PLAYER_MATCH : "filters"
    DIM_VENUE ||--o{ FACT_PLAYER_MATCH : "filters"
    DIM_TEAM ||--o{ FACT_PLAYER_MATCH : "represents"
    DIM_PLAYER ||--o{ FACT_PLAYER_MATCH : "performs"
    DIM_PLAYER ||--o{ FACT_DELIVERY : "striker / bowler / dismissed"
    DIM_TEAM ||--o{ FACT_DELIVERY : "batting / bowling team"

    DIM_SEASON {
        NUMBER season_id PK
        VARCHAR2 season_label
        NUMBER season_year
        VARCHAR2 era_label
    }
    DIM_TEAM {
        NUMBER team_id PK
        VARCHAR2 canonical_team_name
        VARCHAR2 team_short_code
        VARCHAR2 primary_color
        NUMBER is_active
    }
    DIM_VENUE {
        NUMBER venue_id PK
        VARCHAR2 canonical_venue_name
        VARCHAR2 city
        VARCHAR2 country
    }
    DIM_PLAYER {
        NUMBER player_id PK
        VARCHAR2 player_name
        VARCHAR2 primary_role
        NUMBER first_season
        NUMBER last_season
    }
    DIM_MATCH {
        NUMBER match_id PK
        NUMBER season_id FK
        NUMBER venue_id FK
        DATE match_date
        NUMBER team1_id FK
        NUMBER team2_id FK
        NUMBER winner_id FK
        VARCHAR2 outcome_type
        NUMBER player_of_match_id FK
    }
    FACT_DELIVERY {
        NUMBER delivery_id PK
        NUMBER match_id FK
        NUMBER season_id FK
        NUMBER innings
        NUMBER is_super_over
        NUMBER over_number
        NUMBER ball_number
        VARCHAR2 match_phase
        NUMBER batting_team_id FK
        NUMBER bowling_team_id FK
        NUMBER striker_id FK
        NUMBER non_striker_id FK
        NUMBER bowler_id FK
        NUMBER runs_off_bat
        NUMBER extras
        NUMBER wides
        NUMBER noballs
        NUMBER is_legal_ball
        NUMBER is_batter_ball
        NUMBER is_dot_ball
        NUMBER is_four
        NUMBER is_six
        VARCHAR2 wicket_type
        NUMBER player_dismissed_id FK
        NUMBER is_bowler_wicket
    }
    FACT_PLAYER_MATCH {
        NUMBER match_id PK,FK
        NUMBER player_id PK,FK
        NUMBER season_id FK
        NUMBER team_id FK
        NUMBER opposition_team_id FK
        NUMBER venue_id FK
        NUMBER batted_flag
        NUMBER runs_scored
        NUMBER balls_faced
        NUMBER was_dismissed
        NUMBER not_out_flag
        NUMBER fours
        NUMBER sixes
        NUMBER bowled_flag
        NUMBER legal_balls_bowled
        NUMBER runs_conceded
        NUMBER wickets_taken
        NUMBER dot_balls_bowled
        NUMBER catches_taken
        NUMBER run_outs_assisted
        NUMBER stumpings_made
        NUMBER is_player_of_match
    }
```

---

## 3. Role-Playing Dimension Handling
In `FACT_DELIVERY`, `DIM_PLAYER` plays four roles (`striker_id`, `non_striker_id`, `bowler_id`, `player_dismissed_id`) and `DIM_TEAM` plays two roles (`batting_team_id`, `bowling_team_id`).
- In **Oracle SQL**, explicit `JOIN DIM_PLAYER p ON ...` aliases separate batting, bowling, and dismissal queries cleanly without ambiguity.
- In **Power BI**, `FACT_PLAYER_MATCH` has a single active `MANY:1` relationship to `DIM_PLAYER (player_id)`, `DIM_TEAM (team_id)`, `DIM_SEASON (season_id)`, `DIM_VENUE (venue_id)`, and `DIM_MATCH (match_id)`, eliminating inactive-relationship `USERELATIONSHIP` complexity on Player Cards while keeping `FACT_DELIVERY` linked for phase and matchup drill-through.
