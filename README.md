# IPL Player Performance Dashboard (2008–2026)

An end-to-end Sports & Entertainment Analytics project featuring **Python data cleaning**, a **Kimball Star Schema** in **Oracle SQL** (DDL, SQL*Loader, views, ranking & matchup queries), **official IPL stats verification**, **Power BI Player Card & Drill-Down assets**, and **interactive dashboards** (standalone HTML + Streamlit/Plotly).

---

## Key Capabilities & Highlights
- **Full IPL History (2008–2026)**: **19 seasons**, **1,243 matches**, **820 players**, **295,732 ball-by-ball deliveries**, and **27,909 player-match summaries**.
- **Domain Edge-Case Rigor**:
  - **Not-out innings & `retired hurt`**: Excludes 19 `retired hurt` events from dismissals (counting `6` `retired out` events) and guards zero-dismissal seasons with `NULLIF(..., 0)`.
  - **Super Over separation**: Flags `175` Super Over deliveries (`innings >= 3`) so official batting/bowling career records stay exact, while restoring all `16` Super Over `eliminator` winners in `DIM_MATCH`.
  - **Missing / zero balls data**: Handles `343` zero-ball non-striker innings without division-by-zero errors via `NULLIF` in SQL and `DIVIDE(..., BLANK())` in Power BI DAX.
  - **Ties in leaderboard rankings**: Uses `DENSE_RANK()` alongside deterministic tie-breakers (`ROW_NUMBER()`) in season Orange Cap & Purple Cap queries.
  - **Canonical Teams & Venues**: Maps `19` raw team names -> `15` canonical franchises and `60` raw venue strings -> `36` canonical stadiums.
- **Official Stats Verification**: **0-run / 0-wicket difference** verified against official IPL career statistics for **V Kohli (9,336)**, **RG Sharma (7,329)**, **S Dhawan (6,769)**, **DA Warner (6,565)**, **MS Dhoni (5,439)**, **SK Raina (5,528)**, **YS Chahal (233w)**, **B Kumar (226w)**, and **JJ Bumrah (187w)**.

---

## Star Schema Architecture

![IPL Star Schema](docs/star_schema.svg)

Full schema documentation & Mermaid diagram: [docs/star_schema.md](docs/star_schema.md) · KPI definitions: [docs/problem_statement_and_kpis.md](docs/problem_statement_and_kpis.md)

---

## Repository Structure

```text
ipl_playercard/
├── data/
│   ├── raw/ipl_csv2.zip                  # Cricsheet IPL ball-by-ball archive
│   └── cleaned/                          # Star Schema CSVs, SQLite mirror & Kaggle-compat CSVs
├── docs/
│   ├── problem_statement_and_kpis.md     # Business problem & official KPI formulas
│   ├── star_schema.md                    # Kimball Star Schema + Mermaid ER diagram
│   └── star_schema.svg                   # Visual Star Schema architecture diagram
├── src/
│   ├── clean_ipl_data.py                 # End-to-end Python cleaning & Star Schema ETL
│   ├── verify_official_stats.py          # Official IPL stats verification (batters + bowlers)
│   ├── verify_sql_sqlite.py              # Local SQL view & analytical query verification
│   ├── build_static_dashboard.py         # Generates standalone dashboard/index.html
│   └── generate_charts_and_insights.py   # Generates EDA charts & Jupyter notebook
├── sql/oracle/
│   ├── 01_ddl_star_schema.sql            # Oracle 19c/21c/23ai DDL (tables, PK/FK, indexes)
│   ├── 02_load_data.sql                  # Oracle load guide, DBMS_STATS & row audit
│   ├── sqlldr/*.ctl                      # SQL*Loader control files for all 7 tables
│   ├── 03_views_batting_bowling.sql      # Season/Career batting, bowling & player-card views
│   └── 04_analytical_queries.sql         # Rankings, tie handling, edge cases, phase & H2H queries
├── powerbi/
│   ├── POWER_BI_BUILD_GUIDE.md           # 4-page Power BI setup (Player Cards, Drill-down, Comparison)
│   ├── dax_measures.dax                  # Complete DAX measure library
│   └── ipl_theme.json                    # Broadcast dark/gold Power BI theme
├── dashboard/
│   ├── index.html                        # Zero-backend interactive browser dashboard
│   └── app.py                            # Full Streamlit + Plotly dashboard (all 820 players)
├── notebooks/
│   └── 01_ipl_data_cleaning_and_eda.ipynb
└── reports/
    ├── data_quality_report.md            # Data-quality audit & official benchmark table
    ├── insights_summary.md               # Key findings & charts across 2008–2026
    └── charts/                           # Generated PNG visualizations
```

---

## Quick Start

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Cleaning Pipeline & Verification
```bash
python src/clean_ipl_data.py
python src/verify_official_stats.py
python src/verify_sql_sqlite.py
```

### 3. Launch the Interactive Dashboard
- **Option A — Instant Browser Dashboard (No server required)**: Open `dashboard/index.html` directly in Chrome or Edge.
- **Option B — Full Streamlit + Plotly App (All 820 players & match-level drill-down)**:
  ```bash
  streamlit run dashboard/app.py
  ```
- **Option C — Power BI Desktop (`.pbix`)**: Follow [powerbi/POWER_BI_BUILD_GUIDE.md](powerbi/POWER_BI_BUILD_GUIDE.md) to import `data/cleaned/*.csv`, apply `powerbi/ipl_theme.json`, paste `powerbi/dax_measures.dax`, and save your `.pbix`.

### 4. Load into Oracle Database
1. Run `sql/oracle/01_ddl_star_schema.sql` in SQL*Plus / SQLcl / SQL Developer.
2. Bulk-load `data/cleaned/*.csv` using the `.ctl` files in `sql/oracle/sqlldr/` (instructions in `sql/oracle/02_load_data.sql`).
3. Create views with `sql/oracle/03_views_batting_bowling.sql` and execute `sql/oracle/04_analytical_queries.sql`.

---

## Official Stats Verification Snapshot

| Player | Runs | Batting Avg | Strike Rate | Official Match |
| :--- | :---: | :---: | :---: | :---: |
| **V Kohli** | 9,336 | 40.42 | 134.80 | Exact (0 diff) |
| **RG Sharma** | 7,329 | 29.91 | 132.92 | Exact (0 diff) |
| **S Dhawan** | 6,769 | 35.26 | 127.14 | Exact (0 diff) |
| **DA Warner** | 6,565 | 40.52 | 139.77 | Exact (0 diff) |
| **MS Dhoni** | 5,439 | 38.30 | 137.45 | Exact (0 diff) |
| **SK Raina** | 5,528 | 32.52 | 136.73 | Exact (0 diff) |

| Bowler | Wickets | Economy Rate | Official Match |
| :--- | :---: | :---: | :---: |
| **YS Chahal** | 233 | 8.05 | Exact (0 diff) |
| **B Kumar** | 226 | 7.71 | Exact (0 diff) |
| **JJ Bumrah** | 187 | 7.34 | Exact (0 diff) |

---

## Reports & Insights
- [Data Quality Report](reports/data_quality_report.md)
- [Insights Summary](reports/insights_summary.md)
