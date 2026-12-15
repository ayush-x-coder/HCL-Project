# Power BI Dashboard Build Guide (`.pbix` with Slicers, Player Cards & Drill-Down)

> **Why a build guide + DAX + Theme alongside the live interactive dashboard?**  
> `.pbix` is a proprietary Microsoft binary container created by Power BI Desktop. To ensure zero file corruption, load the pre-cleaned Star Schema CSVs in `data/cleaned/` directly into Power BI Desktop using the exact model, theme, and DAX measures provided below—or run the live interactive dashboard (`dashboard/app.py` or `dashboard/index.html`) immediately without Power BI Desktop.

---

## 1. Load the Star Schema Data
1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV** (or **Folder** / **Oracle Database** if loaded into Oracle via `sql/oracle/`).
2. Load these 7 tables from `data/cleaned/`:
   - `dim_season.csv` -> rename `DIM_SEASON`
   - `dim_team.csv` -> rename `DIM_TEAM`
   - `dim_venue.csv` -> rename `DIM_VENUE`
   - `dim_player.csv` -> rename `DIM_PLAYER`
   - `dim_match.csv` -> rename `DIM_MATCH`
   - `fact_player_match.csv` -> rename `FACT_PLAYER_MATCH`
   - `fact_delivery.csv` -> rename `FACT_DELIVERY` (optional for phase & matchup drill-through)
3. Verify **Model View** relationships (All `Single` cross-filter direction, `Many-to-One`):
   - `FACT_PLAYER_MATCH[player_id]` -> `DIM_PLAYER[player_id]` (Active)
   - `FACT_PLAYER_MATCH[season_id]` -> `DIM_SEASON[season_id]` (Active)
   - `FACT_PLAYER_MATCH[team_id]` -> `DIM_TEAM[team_id]` (Active)
   - `FACT_PLAYER_MATCH[venue_id]` -> `DIM_VENUE[venue_id]` (Active)
   - `FACT_PLAYER_MATCH[match_id]` -> `DIM_MATCH[match_id]` (Active)
   - `FACT_DELIVERY[match_id]` -> `DIM_MATCH[match_id]` (Active)
   - `FACT_DELIVERY[striker_id]` -> `DIM_PLAYER[player_id]` (Inactive; activate via `USERELATIONSHIP` when needed)

---

## 2. Apply Theme & Create DAX Measures
1. Go to **View** -> **Themes** -> **Browse for themes** -> select `powerbi/ipl_theme.json`.
2. Create a dedicated Measures table (**Home** -> **Enter Data** -> name `_Measures`) and paste all measures from `powerbi/dax_measures.dax`.
3. Create two disconnected slicer tables for Page 3 (Player Comparison) via **Modeling** -> **New Table**:
   ```dax
   Player_A = DISTINCT(DIM_PLAYER[player_name])
   Player_B = DISTINCT(DIM_PLAYER[player_name])
   ```

---

## 3. Recommended 4-Page Report Layout

### Page 1: IPL Player Card
- **Top Slicers**: `DIM_PLAYER[player_name]` (Searchable dropdown), `DIM_SEASON[season_year]` (Between/Tile), `DIM_TEAM[canonical_team_name]`, `DIM_VENUE[city]`.
- **Player Header Card**: Player Name, `primary_role`, Active Span (`first_season`–`last_season`), `POTM Awards`.
- **Batting Card KPIs (Multi-Row / New Card Visual)**: `Matches Played`, `Innings Batted`, `Not Outs`, `Runs Scored`, `Batting Average Display`, `Batting Strike Rate`, `Highest Score Display`, `50s / 100s`, `Fours / Sixes`, `Boundary %`.
- **Bowling Card KPIs**: `Innings Bowled`, `Overs Bowled Display`, `Wickets Taken`, `Economy Rate`, `Bowling Average`, `Bowling Strike Rate`, `Dot Ball %`, `4W / 5W Hauls`.
- **Visuals**:
  - Combo Column + Line Chart: **Runs & Strike Rate by Season** (`DIM_SEASON[season_year]`)
  - Clustered Bar Chart: **Phase-Wise Runs & Strike Rate** (`Powerplay`, `Middle`, `Death`)
  - Matrix: **Performance vs Opposition Teams** (with Drill-down to Venue & Match Date)

### Page 2: Top Performers by Season (with Drill-Down)
- **Top Slicers**: `DIM_SEASON[era_label]`, `DIM_SEASON[season_year]`, `DIM_TEAM[team_short_code]`.
- **KPI Cards**: Season Orange Cap Winner (`Season Batting Rank (Dense) = 1`), Season Purple Cap Winner (`Season Bowling Rank (Dense) = 1`).
- **Drill-Down Hierarchy Visuals**:
  - Create Hierarchy: `DIM_SEASON[season_year]` -> `DIM_PLAYER[player_name]` -> `DIM_MATCH[match_date]`.
  - Enable **Drill Down** on the Orange Cap & Purple Cap bar/table visuals so clicking a season drills into top players, and clicking a player drills into match-by-match innings!
  - Include both `Season Batting Rank (Dense)` and `Season Bowling Rank (Dense)` to showcase tie preservation.

### Page 3: Player Comparison Page
- **Slicers**: `Player_A[player_name]` (left) vs `Player_B[player_name]` (right) + shared `DIM_SEASON[season_year]` filter.
- **Side-by-Side Comparison Cards**: Use `Player A Runs` vs `Player B Runs`, `Player A Batting Avg` vs `Player B Batting Avg`, `Player A Strike Rate` vs `Player B Strike Rate`, `Player A Wickets` vs `Player B Wickets`, `Player A Economy` vs `Player B Economy`.
- **Visuals**:
  - Season-by-Season Trajectory Line Chart comparing `Player A` vs `Player B`.
  - Direct Head-to-Head Matchup Table (Batter vs Bowler from `FACT_DELIVERY`).

### Page 4: Data Quality & Official Stats Verification
- Display summary KPI cards from `reports/data_quality_metrics.json` (295,732 deliveries, 175 super overs excluded, 19 retired hurt handled, 343 zero-ball innings safeguarded, 100% match on benchmark players).

---

## 4. Save `.pbix`
Once built, choose **File** -> **Save As** -> `powerbi/IPL_Player_Performance.pbix`.
