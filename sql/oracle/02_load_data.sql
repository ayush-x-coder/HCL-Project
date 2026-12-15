-- =============================================================================
-- 02_load_data.sql
-- Oracle Data Loading & Post-Load Validation Script
-- =============================================================================
-- Load Order (respecting Parent -> Child Foreign Keys):
--   1. DIM_SEASON
--   2. DIM_TEAM
--   3. DIM_VENUE
--   4. DIM_PLAYER
--   5. DIM_MATCH
--   6. FACT_PLAYER_MATCH
--   7. FACT_DELIVERY
--
-- Option A: Run SQL*Loader from project root (recommended for 295k+ rows):
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/dim_season.ctl direct=true
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/dim_team.ctl direct=true
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/dim_venue.ctl direct=true
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/dim_player.ctl direct=true
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/dim_match.ctl direct=true
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/fact_player_match.ctl direct=true
--   sqlldr userid=ipl_user/ipl_pass@//localhost:1521/XEPDB1 control=sql/oracle/sqlldr/fact_delivery.ctl direct=true
--
-- Option B: SQLcl (Oracle SQL Developer CLI) quick CSV import:
--   LOAD DIM_SEASON data/cleaned/dim_season.csv
--   LOAD DIM_TEAM data/cleaned/dim_team.csv
--   LOAD DIM_VENUE data/cleaned/dim_venue.csv
--   LOAD DIM_PLAYER data/cleaned/dim_player.csv
--   LOAD DIM_MATCH data/cleaned/dim_match.csv
--   LOAD FACT_PLAYER_MATCH data/cleaned/fact_player_match.csv
--   LOAD FACT_DELIVERY data/cleaned/fact_delivery.csv
-- =============================================================================

-- Gather optimizer statistics after bulk load
BEGIN
    DBMS_STATS.GATHER_SCHEMA_STATS(
        ownname          => USER,
        estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
        cascade          => TRUE
    );
END;
/

-- Post-load row-count audit
SELECT 'DIM_SEASON'        AS table_name, COUNT(*) AS row_count FROM DIM_SEASON
UNION ALL
SELECT 'DIM_TEAM'          AS table_name, COUNT(*) AS row_count FROM DIM_TEAM
UNION ALL
SELECT 'DIM_VENUE'         AS table_name, COUNT(*) AS row_count FROM DIM_VENUE
UNION ALL
SELECT 'DIM_PLAYER'        AS table_name, COUNT(*) AS row_count FROM DIM_PLAYER
UNION ALL
SELECT 'DIM_MATCH'         AS table_name, COUNT(*) AS row_count FROM DIM_MATCH
UNION ALL
SELECT 'FACT_PLAYER_MATCH' AS table_name, COUNT(*) AS row_count FROM FACT_PLAYER_MATCH
UNION ALL
SELECT 'FACT_DELIVERY'     AS table_name, COUNT(*) AS row_count FROM FACT_DELIVERY;
