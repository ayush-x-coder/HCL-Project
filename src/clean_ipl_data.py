"""IPL Ball-by-Ball & Match Metadata Cleaning and Star-Schema ETL Pipeline.

Reads the Cricsheet IPL archive (data/raw/ipl_csv2.zip), standardizes seasons,
teams, venues, and cities, handles domain edge cases (super overs, retired hurt,
non-boundary fours/sixes, wides/no-balls, zero-ball non-striker innings, and
missing/zero balls data), builds a conformed Star Schema, exports CSVs for
Oracle SQL*Loader & Power BI, writes Kaggle-compatible cleaned CSVs, builds a
local SQLite warehouse for SQL parity verification, and records data-quality
metrics in reports/data_quality_metrics.json.
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_ZIP_PATH = ROOT_DIR / "data" / "raw" / "ipl_csv2.zip"
CLEANED_DIR = ROOT_DIR / "data" / "cleaned"
KAGGLE_DIR = CLEANED_DIR / "kaggle_compat"
REPORTS_DIR = ROOT_DIR / "reports"

SEASON_YEAR_MAP: dict[str, int] = {
    "2007/08": 2008,
    "2009": 2009,
    "2009/10": 2010,
    "2011": 2011,
    "2012": 2012,
    "2013": 2013,
    "2014": 2014,
    "2015": 2015,
    "2016": 2016,
    "2017": 2017,
    "2018": 2018,
    "2019": 2019,
    "2020/21": 2020,
    "2021": 2021,
    "2022": 2022,
    "2023": 2023,
    "2024": 2024,
    "2025": 2025,
    "2026": 2026,
}

# Canonical team mapping: raw_name -> (canonical_name, short_code, primary_color, is_active)
TEAM_CANONICAL_MAP: dict[str, tuple[str, str, str, int]] = {
    "Chennai Super Kings": ("Chennai Super Kings", "CSK", "#F9CD05", 1),
    "Mumbai Indians": ("Mumbai Indians", "MI", "#004BA0", 1),
    "Royal Challengers Bangalore": ("Royal Challengers Bengaluru", "RCB", "#EC1C24", 1),
    "Royal Challengers Bengaluru": ("Royal Challengers Bengaluru", "RCB", "#EC1C24", 1),
    "Kolkata Knight Riders": ("Kolkata Knight Riders", "KKR", "#3A225D", 1),
    "Sunrisers Hyderabad": ("Sunrisers Hyderabad", "SRH", "#FF822A", 1),
    "Delhi Daredevils": ("Delhi Capitals", "DC", "#0078BC", 1),
    "Delhi Capitals": ("Delhi Capitals", "DC", "#0078BC", 1),
    "Rajasthan Royals": ("Rajasthan Royals", "RR", "#EA1A85", 1),
    "Kings XI Punjab": ("Punjab Kings", "PBKS", "#DD1F2D", 1),
    "Punjab Kings": ("Punjab Kings", "PBKS", "#DD1F2D", 1),
    "Gujarat Titans": ("Gujarat Titans", "GT", "#1B2133", 1),
    "Lucknow Super Giants": ("Lucknow Super Giants", "LSG", "#00AEEF", 1),
    "Deccan Chargers": ("Deccan Chargers", "DEC", "#366293", 0),
    "Pune Warriors": ("Pune Warriors India", "PWI", "#2F9BE3", 0),
    "Gujarat Lions": ("Gujarat Lions", "GL", "#E04F16", 0),
    "Rising Pune Supergiant": ("Rising Pune Supergiant", "RPS", "#D11D9B", 0),
    "Rising Pune Supergiants": ("Rising Pune Supergiant", "RPS", "#D11D9B", 0),
    "Kochi Tuskers Kerala": ("Kochi Tuskers Kerala", "KTK", "#F15A24", 0),
}

# Canonical venue mapping: raw_venue -> (canonical_venue, canonical_city, country)
VENUE_CANONICAL_MAP: dict[str, tuple[str, str, str]] = {
    "Arun Jaitley Stadium": ("Arun Jaitley Stadium", "Delhi", "India"),
    "Arun Jaitley Stadium, Delhi": ("Arun Jaitley Stadium", "Delhi", "India"),
    "Feroz Shah Kotla": ("Arun Jaitley Stadium", "Delhi", "India"),
    "Feroz Shah Kotla, Delhi": ("Arun Jaitley Stadium", "Delhi", "India"),
    "M Chinnaswamy Stadium": ("M. Chinnaswamy Stadium", "Bengaluru", "India"),
    "M.Chinnaswamy Stadium": ("M. Chinnaswamy Stadium", "Bengaluru", "India"),
    "M Chinnaswamy Stadium, Bangalore": ("M. Chinnaswamy Stadium", "Bengaluru", "India"),
    "M Chinnaswamy Stadium, Bengaluru": ("M. Chinnaswamy Stadium", "Bengaluru", "India"),
    "MA Chidambaram Stadium": ("M. A. Chidambaram Stadium", "Chennai", "India"),
    "MA Chidambaram Stadium, Chepauk": ("M. A. Chidambaram Stadium", "Chennai", "India"),
    "MA Chidambaram Stadium, Chepauk, Chennai": ("M. A. Chidambaram Stadium", "Chennai", "India"),
    "Eden Gardens": ("Eden Gardens", "Kolkata", "India"),
    "Eden Gardens, Kolkata": ("Eden Gardens", "Kolkata", "India"),
    "Wankhede Stadium": ("Wankhede Stadium", "Mumbai", "India"),
    "Wankhede Stadium, Mumbai": ("Wankhede Stadium", "Mumbai", "India"),
    "Brabourne Stadium": ("Brabourne Stadium", "Mumbai", "India"),
    "Brabourne Stadium, Mumbai": ("Brabourne Stadium", "Mumbai", "India"),
    "Dr DY Patil Sports Academy": ("Dr. DY Patil Sports Academy", "Navi Mumbai", "India"),
    "Dr DY Patil Sports Academy, Mumbai": ("Dr. DY Patil Sports Academy", "Navi Mumbai", "India"),
    "Dr DY Patil Sports Academy, Navi Mumbai": ("Dr. DY Patil Sports Academy", "Navi Mumbai", "India"),
    "Rajiv Gandhi International Stadium": ("Rajiv Gandhi International Stadium", "Hyderabad", "India"),
    "Rajiv Gandhi International Stadium, Uppal": ("Rajiv Gandhi International Stadium", "Hyderabad", "India"),
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": ("Rajiv Gandhi International Stadium", "Hyderabad", "India"),
    "Sawai Mansingh Stadium": ("Sawai Mansingh Stadium", "Jaipur", "India"),
    "Sawai Mansingh Stadium, Jaipur": ("Sawai Mansingh Stadium", "Jaipur", "India"),
    "Narendra Modi Stadium, Ahmedabad": ("Narendra Modi Stadium", "Ahmedabad", "India"),
    "Sardar Patel Stadium, Motera": ("Narendra Modi Stadium", "Ahmedabad", "India"),
    "Sardar Patel Stadium, Motera, Ahmedabad": ("Narendra Modi Stadium", "Ahmedabad", "India"),
    "Punjab Cricket Association IS Bindra Stadium": ("PCA IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association IS Bindra Stadium, Mohali": ("PCA IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": ("PCA IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association Stadium, Mohali": ("PCA IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association Stadium, Mohali, Chandigarh": ("PCA IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Maharaja Yadavindra Singh International Cricket Stadium, Mullanpur": ("Maharaja Yadavindra Singh Stadium, Mullanpur", "New Chandigarh", "India"),
    "Maharaja Yadavindra Singh International Cricket Stadium, New Chandigarh": ("Maharaja Yadavindra Singh Stadium, Mullanpur", "New Chandigarh", "India"),
    "Maharashtra Cricket Association Stadium": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Maharashtra Cricket Association Stadium, Pune": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Subrata Roy Sahara Stadium": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Subrata Roy Sahara Stadium, Pune": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow": ("Ekana Cricket Stadium", "Lucknow", "India"),
    "Barsapara Cricket Stadium, Guwahati": ("Barsapara Cricket Stadium", "Guwahati", "India"),
    "Himachal Pradesh Cricket Association Stadium": ("HPCA Stadium, Dharamsala", "Dharamsala", "India"),
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": ("HPCA Stadium, Dharamsala", "Dharamsala", "India"),
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium": ("ACA-VDCA Cricket Stadium", "Visakhapatnam", "India"),
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam": ("ACA-VDCA Cricket Stadium", "Visakhapatnam", "India"),
    "Andhra Cricket Association-Visakhapatnam District Cricket Association Stadium, Visakhapatnam": ("ACA-VDCA Cricket Stadium", "Visakhapatnam", "India"),
    "Holkar Cricket Stadium": ("Holkar Cricket Stadium", "Indore", "India"),
    "Holkar Cricket Stadium, Indore": ("Holkar Cricket Stadium", "Indore", "India"),
    "Barabati Stadium": ("Barabati Stadium", "Cuttack", "India"),
    "Barabati Stadium, Cuttack": ("Barabati Stadium", "Cuttack", "India"),
    "JSCA International Stadium Complex": ("JSCA International Stadium Complex", "Ranchi", "India"),
    "JSCA International Stadium Complex, Ranchi": ("JSCA International Stadium Complex", "Ranchi", "India"),
    "Saurashtra Cricket Association Stadium": ("Saurashtra Cricket Association Stadium", "Rajkot", "India"),
    "Saurashtra Cricket Association Stadium, Rajkot": ("Saurashtra Cricket Association Stadium", "Rajkot", "India"),
    "Shaheed Veer Narayan Singh International Stadium": ("Shaheed Veer Narayan Singh Stadium", "Raipur", "India"),
    "Shaheed Veer Narayan Singh International Stadium, Raipur": ("Shaheed Veer Narayan Singh Stadium", "Raipur", "India"),
    "Green Park": ("Green Park", "Kanpur", "India"),
    "Green Park, Kanpur": ("Green Park", "Kanpur", "India"),
    "Nehru Stadium": ("Nehru Stadium", "Kochi", "India"),
    "Nehru Stadium, Kochi": ("Nehru Stadium", "Kochi", "India"),
    "Vidarbha Cricket Association Stadium, Jamtha": ("VCA Stadium, Jamtha", "Nagpur", "India"),
    "Vidarbha Cricket Association Stadium, Jamtha, Nagpur": ("VCA Stadium, Jamtha", "Nagpur", "India"),
    "Dubai International Cricket Stadium": ("Dubai International Cricket Stadium", "Dubai", "UAE"),
    "Sharjah Cricket Stadium": ("Sharjah Cricket Stadium", "Sharjah", "UAE"),
    "Sheikh Zayed Stadium": ("Sheikh Zayed Stadium", "Abu Dhabi", "UAE"),
    "Sheikh Zayed Stadium, Abu Dhabi": ("Sheikh Zayed Stadium", "Abu Dhabi", "UAE"),
    "Zayed Cricket Stadium, Abu Dhabi": ("Sheikh Zayed Stadium", "Abu Dhabi", "UAE"),
    "Newlands": ("Newlands", "Cape Town", "South Africa"),
    "Newlands, Cape Town": ("Newlands", "Cape Town", "South Africa"),
    "Kingsmead": ("Kingsmead", "Durban", "South Africa"),
    "Kingsmead, Durban": ("Kingsmead", "Durban", "South Africa"),
    "SuperSport Park": ("SuperSport Park", "Centurion", "South Africa"),
    "SuperSport Park, Centurion": ("SuperSport Park", "Centurion", "South Africa"),
    "St George's Park": ("St George's Park", "Port Elizabeth", "South Africa"),
    "St George's Park, Port Elizabeth": ("St George's Park", "Port Elizabeth", "South Africa"),
    "New Wanderers Stadium": ("Wanderers Stadium", "Johannesburg", "South Africa"),
    "Wanderers Stadium, Johannesburg": ("Wanderers Stadium", "Johannesburg", "South Africa"),
    "OUTsurance Oval": ("Mangaung Oval", "Bloemfontein", "South Africa"),
    "Mangaung Oval, Bloemfontein": ("Mangaung Oval", "Bloemfontein", "South Africa"),
    "De Beers Diamond Oval": ("Diamond Oval", "Kimberley", "South Africa"),
    "Diamond Oval, Kimberley": ("Diamond Oval", "Kimberley", "South Africa"),
    "Buffalo Park": ("Buffalo Park", "East London", "South Africa"),
    "Buffalo Park, East London": ("Buffalo Park", "East London", "South Africa"),
}

BOWLER_WICKET_TYPES = {
    "caught",
    "bowled",
    "lbw",
    "caught and bowled",
    "stumped",
    "hit wicket",
}


def era_for_year(year: int) -> str:
    if year <= 2012:
        return "2008-2012 (Founding Era)"
    if year <= 2017:
        return "2013-2017 (Expansion Era)"
    if year <= 2021:
        return "2018-2021 (Modern Era)"
    return "2022-2026 (10-Team / Impact Sub Era)"


def canonical_team(raw: str | None) -> tuple[str, str, str, int]:
    if not raw or pd.isna(raw):
        return ("Unknown", "UNK", "#64748B", 0)
    raw_s = str(raw).strip()
    return TEAM_CANONICAL_MAP.get(raw_s, (raw_s, raw_s[:4].upper(), "#64748B", 1))


def canonical_venue(raw_venue: str | None, raw_city: str | None) -> tuple[str, str, str]:
    v = str(raw_venue).strip() if raw_venue and not pd.isna(raw_venue) else "Unknown Venue"
    c = str(raw_city).strip() if raw_city and not pd.isna(raw_city) else ""
    if v in VENUE_CANONICAL_MAP:
        return VENUE_CANONICAL_MAP[v]
    return (v, c if c else "Unknown", "India")


def parse_match_info_files(z: zipfile.ZipFile) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Parse all <match_id>_info.csv files into match metadata and roster tables."""
    info_files = sorted(n for n in z.namelist() if n.endswith("_info.csv"))
    match_records: list[dict[str, Any]] = []
    roster_records: list[dict[str, Any]] = []
    missing_city_raw = 0
    missing_winner_raw = 0
    tie_super_over_matches = 0
    no_result_matches = 0

    for fn in info_files:
        match_id = int(fn.replace("_info.csv", ""))
        text = z.read(fn).decode("utf-8")
        rows = list(csv.reader(io.StringIO(text)))

        teams: list[str] = []
        players: list[tuple[str, str]] = []
        scalar: dict[str, str] = {}

        for row in rows:
            if len(row) < 3 or row[0] != "info":
                continue
            key = row[1].strip()
            if key == "team":
                teams.append(row[2].strip())
            elif key == "player" and len(row) >= 4:
                players.append((row[2].strip(), row[3].strip()))
            elif key not in scalar:
                scalar[key] = row[2].strip()

        raw_city = scalar.get("city", "")
        if not raw_city:
            missing_city_raw += 1

        raw_winner = scalar.get("winner", "")
        outcome = scalar.get("outcome", "")
        eliminator = scalar.get("eliminator", "")
        if not raw_winner:
            missing_winner_raw += 1
            if outcome == "tie":
                tie_super_over_matches += 1
            elif outcome == "no result":
                no_result_matches += 1

        effective_winner = raw_winner if raw_winner else eliminator
        outcome_type = outcome if outcome else ("normal" if raw_winner else "unknown")

        raw_season = scalar.get("season", "")
        season_year = SEASON_YEAR_MAP[raw_season]
        v_name, v_city, v_country = canonical_venue(scalar.get("venue", ""), raw_city)

        t1_raw = teams[0] if len(teams) > 0 else ""
        t2_raw = teams[1] if len(teams) > 1 else ""

        match_records.append(
            {
                "match_id": match_id,
                "season_raw": raw_season,
                "season_year": season_year,
                "match_date": scalar.get("date", "").replace("/", "-"),
                "match_number": scalar.get("match_number", ""),
                "raw_venue": scalar.get("venue", ""),
                "canonical_venue_name": v_name,
                "city": v_city,
                "country": v_country,
                "team1_name": canonical_team(t1_raw)[0],
                "team2_name": canonical_team(t2_raw)[0],
                "toss_winner_name": canonical_team(scalar.get("toss_winner", ""))[0]
                if scalar.get("toss_winner")
                else "",
                "toss_decision": scalar.get("toss_decision", ""),
                "winner_name": canonical_team(effective_winner)[0] if effective_winner else "",
                "outcome_type": outcome_type,
                "win_by_runs": int(scalar["winner_runs"]) if scalar.get("winner_runs") else 0,
                "win_by_wickets": int(scalar["winner_wickets"]) if scalar.get("winner_wickets") else 0,
                "player_of_match": scalar.get("player_of_match", ""),
            }
        )

        for raw_t, p_name in players:
            roster_records.append(
                {
                    "match_id": match_id,
                    "season_year": season_year,
                    "team_name": canonical_team(raw_t)[0],
                    "player_name": p_name,
                }
            )

    dq_info = {
        "total_info_files": len(info_files),
        "raw_missing_city_count": missing_city_raw,
        "raw_missing_winner_count": missing_winner_raw,
        "tie_resolved_by_super_over": tie_super_over_matches,
        "no_result_matches": no_result_matches,
    }
    return pd.DataFrame(match_records), pd.DataFrame(roster_records), dq_info


def build_star_schema() -> dict[str, Any]:
    CLEANED_DIR.mkdir(parents=True, exist_ok=True)
    KAGGLE_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(RAW_ZIP_PATH) as z:
        raw_df = pd.read_csv(z.open("all_matches.csv"), low_memory=False)
        matches_df, roster_df, dq_info = parse_match_info_files(z)

    # ---- Raw data quality snapshot ----
    raw_rows = len(raw_df)
    raw_duplicates = int(raw_df.duplicated().sum())
    raw_ball_nulls = int(raw_df["ball"].isna().sum())
    raw_actual_delivery_nulls = int(raw_df["actual_delivery"].isna().sum())
    raw_super_over_rows = int((~raw_df["innings"].isin([1, 2])).sum())
    raw_retired_hurt = int((raw_df["wicket_type"] == "retired hurt").sum())
    raw_retired_out = int((raw_df["wicket_type"] == "retired out").sum())
    raw_non_boundary = int((raw_df["non_boundary"].fillna(0) == 1).sum())
    raw_unique_venues = int(raw_df["venue"].nunique())
    raw_unique_teams = int(raw_df["batting_team"].nunique())

    # ---- Clean delivery table ----
    df = raw_df.copy()
    if raw_duplicates > 0:
        df = df.drop_duplicates().reset_index(drop=True)

    df["season_raw"] = df["season"].astype(str)
    df["season_year"] = df["season_raw"].map(SEASON_YEAR_MAP).astype(int)
    df["batting_team_clean"] = df["batting_team"].map(lambda x: canonical_team(x)[0])
    df["bowling_team_clean"] = df["bowling_team"].map(lambda x: canonical_team(x)[0])

    for col in ["wides", "noballs", "byes", "legbyes", "penalty", "non_boundary"]:
        df[col] = df[col].fillna(0).astype(int)

    for col in ["wicket_type", "player_dismissed", "fielder_1", "fielder_2", "fielder_3"]:
        df[col] = df[col].fillna("").astype(str).str.strip()

    # Handle missing balls data defensively (if any future row lacked ball)
    invalid_ball_mask = df["ball"].isna() | (df["ball"] < 0)
    if invalid_ball_mask.any():
        df.loc[invalid_ball_mask, "ball"] = 0.0

    df["is_super_over"] = (~df["innings"].isin([1, 2])).astype(int)
    df["over_number"] = np.floor(df["ball"]).astype(int)
    df["ball_number"] = np.round((df["ball"] - df["over_number"]) * 10).astype(int)
    df["match_phase"] = np.select(
        [df["over_number"] < 6, df["over_number"] < 15],
        ["Powerplay", "Middle"],
        default="Death",
    )

    df["is_legal_ball"] = ((df["wides"] == 0) & (df["noballs"] == 0)).astype(int)
    df["is_batter_ball"] = (df["wides"] == 0).astype(int)
    df["is_dot_ball"] = (
        (df["is_legal_ball"] == 1) & (df["runs_off_bat"] == 0) & (df["extras"] == 0)
    ).astype(int)
    df["is_four"] = ((df["runs_off_bat"] == 4) & (df["non_boundary"] == 0)).astype(int)
    df["is_six"] = ((df["runs_off_bat"] == 6) & (df["non_boundary"] == 0)).astype(int)
    df["is_dismissal"] = (
        (df["player_dismissed"] != "") & (df["wicket_type"] != "retired hurt")
    ).astype(int)
    df["is_bowler_wicket"] = df["wicket_type"].isin(BOWLER_WICKET_TYPES).astype(int)
    df["bowler_runs_conceded"] = df["runs_off_bat"] + df["wides"] + df["noballs"]

    # Non-striker zero-ball innings count (regular innings)
    reg_df = df[df["is_super_over"] == 0]
    strikers_set = set(zip(reg_df["match_id"], reg_df["innings"], reg_df["striker"]))
    non_strikers_set = set(zip(reg_df["match_id"], reg_df["innings"], reg_df["non_striker"]))
    zero_ball_non_striker_innings = len(non_strikers_set - strikers_set)

    # ---- Dimension 1: DIM_SEASON ----
    season_years = sorted(matches_df["season_year"].unique())
    dim_season = pd.DataFrame(
        [
            {
                "season_id": int(y),
                "season_label": str(y),
                "season_year": int(y),
                "era_label": era_for_year(int(y)),
            }
            for y in season_years
        ]
    )

    # ---- Dimension 2: DIM_TEAM ----
    unique_canonical_teams: dict[str, tuple[str, str, int]] = {}
    for _, (cname, code, color, active) in TEAM_CANONICAL_MAP.items():
        unique_canonical_teams[cname] = (code, color, active)
    team_rows = []
    team_id_map: dict[str, int] = {}
    for idx, cname in enumerate(sorted(unique_canonical_teams.keys()), start=1):
        code, color, active = unique_canonical_teams[cname]
        team_id_map[cname] = idx
        team_rows.append(
            {
                "team_id": idx,
                "canonical_team_name": cname,
                "team_short_code": code,
                "primary_color": color,
                "is_active": active,
            }
        )
    dim_team = pd.DataFrame(team_rows)

    # ---- Dimension 3: DIM_VENUE ----
    venue_pairs = (
        matches_df[["canonical_venue_name", "city", "country"]]
        .drop_duplicates()
        .sort_values(["canonical_venue_name", "city"])
        .reset_index(drop=True)
    )
    venue_pairs["venue_id"] = np.arange(1, len(venue_pairs) + 1)
    dim_venue = venue_pairs[["venue_id", "canonical_venue_name", "city", "country"]]
    venue_id_map = {
        (r.canonical_venue_name, r.city): int(r.venue_id) for r in dim_venue.itertuples()
    }

    # ---- Dimension 4: DIM_PLAYER ----
    all_player_names = sorted(
        set(roster_df["player_name"].dropna().unique())
        | set(df["striker"].dropna().unique())
        | set(df["non_striker"].dropna().unique())
        | set(df["bowler"].dropna().unique())
        | set(p for p in df["player_dismissed"].unique() if p)
        | set(p for p in df["fielder_1"].unique() if p)
        | set(p for p in matches_df["player_of_match"].unique() if p)
    )
    player_id_map = {name: idx for idx, name in enumerate(all_player_names, start=1)}

    # ---- Dimension 5: DIM_MATCH ----
    dim_match = pd.DataFrame(
        {
            "match_id": matches_df["match_id"].astype(int),
            "season_id": matches_df["season_year"].astype(int),
            "venue_id": [
                venue_id_map[(r.canonical_venue_name, r.city)]
                for r in matches_df.itertuples()
            ],
            "match_date": matches_df["match_date"],
            "match_number": matches_df["match_number"].astype(str),
            "team1_id": matches_df["team1_name"].map(team_id_map).astype(int),
            "team2_id": matches_df["team2_name"].map(team_id_map).astype(int),
            "toss_winner_id": matches_df["toss_winner_name"].map(team_id_map).astype("Int64"),
            "toss_decision": matches_df["toss_decision"],
            "winner_id": matches_df["winner_name"].map(team_id_map).astype("Int64"),
            "outcome_type": matches_df["outcome_type"],
            "win_by_runs": matches_df["win_by_runs"].astype(int),
            "win_by_wickets": matches_df["win_by_wickets"].astype(int),
            "player_of_match_id": matches_df["player_of_match"].map(player_id_map).astype("Int64"),
        }
    ).sort_values(["match_date", "match_id"]).reset_index(drop=True)

    # ---- Fact 1: FACT_DELIVERY ----
    df["delivery_id"] = np.arange(1, len(df) + 1)
    fact_delivery = pd.DataFrame(
        {
            "delivery_id": df["delivery_id"],
            "match_id": df["match_id"].astype(int),
            "season_id": df["season_year"].astype(int),
            "innings": df["innings"].astype(int),
            "is_super_over": df["is_super_over"].astype(int),
            "over_number": df["over_number"].astype(int),
            "ball_number": df["ball_number"].astype(int),
            "match_phase": df["match_phase"],
            "batting_team_id": df["batting_team_clean"].map(team_id_map).astype(int),
            "bowling_team_id": df["bowling_team_clean"].map(team_id_map).astype(int),
            "striker_id": df["striker"].map(player_id_map).astype(int),
            "non_striker_id": df["non_striker"].map(player_id_map).astype(int),
            "bowler_id": df["bowler"].map(player_id_map).astype(int),
            "runs_off_bat": df["runs_off_bat"].astype(int),
            "extras": df["extras"].astype(int),
            "wides": df["wides"].astype(int),
            "noballs": df["noballs"].astype(int),
            "byes": df["byes"].astype(int),
            "legbyes": df["legbyes"].astype(int),
            "penalty": df["penalty"].astype(int),
            "is_legal_ball": df["is_legal_ball"].astype(int),
            "is_batter_ball": df["is_batter_ball"].astype(int),
            "is_dot_ball": df["is_dot_ball"].astype(int),
            "is_four": df["is_four"].astype(int),
            "is_six": df["is_six"].astype(int),
            "wicket_type": df["wicket_type"],
            "player_dismissed_id": df["player_dismissed"].map(player_id_map).astype("Int64"),
            "is_dismissal": df["is_dismissal"].astype(int),
            "is_bowler_wicket": df["is_bowler_wicket"].astype(int),
            "bowler_runs_conceded": df["bowler_runs_conceded"].astype(int),
        }
    )

    # ---- Fact 2: FACT_PLAYER_MATCH (regular innings 1 & 2 official stats) ----
    reg = df[df["is_super_over"] == 0].copy()

    # Build base roster from info files + any delivery participants missing from info roster
    match_teams_lookup = dim_match.set_index("match_id")[["season_id", "venue_id", "team1_id", "team2_id", "player_of_match_id"]]

    roster_base = roster_df.copy()
    roster_base["player_id"] = roster_base["player_name"].map(player_id_map).astype(int)
    roster_base["team_id"] = roster_base["team_name"].map(team_id_map).astype(int)
    roster_base = roster_base[["match_id", "player_id", "team_id"]].drop_duplicates(
        subset=["match_id", "player_id"]
    )

    # Supplement with any participant appearing in regular deliveries (e.g. Impact Sub)
    bat_part = pd.concat(
        [
            reg[["match_id", "striker", "batting_team_clean"]].rename(columns={"striker": "player_name", "batting_team_clean": "team_name"}),
            reg[["match_id", "non_striker", "batting_team_clean"]].rename(columns={"non_striker": "player_name", "batting_team_clean": "team_name"}),
        ],
        ignore_index=True,
    )
    bowl_part = reg[["match_id", "bowler", "bowling_team_clean"]].rename(columns={"bowler": "player_name", "bowling_team_clean": "team_name"})
    deliv_part = pd.concat([bat_part, bowl_part], ignore_index=True).drop_duplicates(subset=["match_id", "player_name"])
    deliv_part["player_id"] = deliv_part["player_name"].map(player_id_map).astype(int)
    deliv_part["team_id"] = deliv_part["team_name"].map(team_id_map).astype(int)

    pm_base = (
        pd.concat([roster_base, deliv_part[["match_id", "player_id", "team_id"]]], ignore_index=True)
        .drop_duplicates(subset=["match_id", "player_id"], keep="first")
        .reset_index(drop=True)
    )

    pm_base = pm_base.merge(match_teams_lookup, on="match_id", how="left")
    pm_base["opposition_team_id"] = np.where(
        pm_base["team_id"] == pm_base["team1_id"], pm_base["team2_id"], pm_base["team1_id"]
    )
    pm_base["is_player_of_match"] = (
        pm_base["player_id"] == pm_base["player_of_match_id"].fillna(-1)
    ).astype(int)

    # Batting per (match_id, player_id)
    bat_appear_striker = reg[["match_id", "striker"]].rename(columns={"striker": "player_name"})
    bat_appear_ns = reg[["match_id", "non_striker"]].rename(columns={"non_striker": "player_name"})
    bat_appear_out = reg[reg["player_dismissed"] != ""][["match_id", "player_dismissed"]].rename(columns={"player_dismissed": "player_name"})
    bat_appeared = pd.concat([bat_appear_striker, bat_appear_ns, bat_appear_out], ignore_index=True).drop_duplicates()
    bat_appeared["player_id"] = bat_appeared["player_name"].map(player_id_map).astype(int)
    bat_appeared["batted_flag"] = 1

    bat_agg = (
        reg.groupby(["match_id", "striker"], as_index=False)
        .agg(
            runs_scored=("runs_off_bat", "sum"),
            balls_faced=("is_batter_ball", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls_faced=("is_dot_ball", "sum"),
        )
        .rename(columns={"striker": "player_name"})
    )
    bat_agg["player_id"] = bat_agg["player_name"].map(player_id_map).astype(int)

    dismissals_agg = (
        reg[reg["is_dismissal"] == 1]
        .groupby(["match_id", "player_dismissed"], as_index=False)
        .size()
        .rename(columns={"player_dismissed": "player_name", "size": "was_dismissed"})
    )
    dismissals_agg["player_id"] = dismissals_agg["player_name"].map(player_id_map).astype(int)
    dismissals_agg["was_dismissed"] = dismissals_agg["was_dismissed"].clip(upper=1)

    # Bowling per (match_id, player_id)
    bowl_agg = (
        reg.groupby(["match_id", "bowler"], as_index=False)
        .agg(
            legal_balls_bowled=("is_legal_ball", "sum"),
            runs_conceded=("bowler_runs_conceded", "sum"),
            wickets_taken=("is_bowler_wicket", "sum"),
            dot_balls_bowled=("is_dot_ball", "sum"),
            wides_conceded=("wides", "sum"),
            noballs_conceded=("noballs", "sum"),
        )
        .rename(columns={"bowler": "player_name"})
    )
    bowl_agg["player_id"] = bowl_agg["player_name"].map(player_id_map).astype(int)
    bowl_agg["bowled_flag"] = 1

    # Fielding per (match_id, player_id)
    catches_df = (
        reg[reg["wicket_type"].isin(["caught", "caught and bowled"])]
        .assign(
            catcher=lambda x: np.where(
                x["wicket_type"] == "caught and bowled", x["bowler"], x["fielder_1"]
            )
        )
        .query("catcher != ''")
        .groupby(["match_id", "catcher"], as_index=False)
        .size()
        .rename(columns={"catcher": "player_name", "size": "catches_taken"})
    )
    catches_df["player_id"] = catches_df["player_name"].map(player_id_map).astype(int)

    stumpings_df = (
        reg[(reg["wicket_type"] == "stumped") & (reg["fielder_1"] != "")]
        .groupby(["match_id", "fielder_1"], as_index=False)
        .size()
        .rename(columns={"fielder_1": "player_name", "size": "stumpings_made"})
    )
    stumpings_df["player_id"] = stumpings_df["player_name"].map(player_id_map).astype(int)

    runouts_df = (
        reg[(reg["wicket_type"] == "run out") & (reg["fielder_1"] != "")]
        .groupby(["match_id", "fielder_1"], as_index=False)
        .size()
        .rename(columns={"fielder_1": "player_name", "size": "run_outs_assisted"})
    )
    runouts_df["player_id"] = runouts_df["player_name"].map(player_id_map).astype(int)

    # Assemble FACT_PLAYER_MATCH
    fpm = pm_base[
        ["match_id", "player_id", "season_id", "team_id", "opposition_team_id", "venue_id", "is_player_of_match"]
    ].copy()
    fpm = fpm.merge(bat_appeared[["match_id", "player_id", "batted_flag"]], on=["match_id", "player_id"], how="left")
    fpm = fpm.merge(
        bat_agg[["match_id", "player_id", "runs_scored", "balls_faced", "fours", "sixes", "dot_balls_faced"]],
        on=["match_id", "player_id"],
        how="left",
    )
    fpm = fpm.merge(dismissals_agg[["match_id", "player_id", "was_dismissed"]], on=["match_id", "player_id"], how="left")
    fpm = fpm.merge(
        bowl_agg[
            ["match_id", "player_id", "bowled_flag", "legal_balls_bowled", "runs_conceded", "wickets_taken", "dot_balls_bowled", "wides_conceded", "noballs_conceded"]
        ],
        on=["match_id", "player_id"],
        how="left",
    )
    fpm = fpm.merge(catches_df[["match_id", "player_id", "catches_taken"]], on=["match_id", "player_id"], how="left")
    fpm = fpm.merge(stumpings_df[["match_id", "player_id", "stumpings_made"]], on=["match_id", "player_id"], how="left")
    fpm = fpm.merge(runouts_df[["match_id", "player_id", "run_outs_assisted"]], on=["match_id", "player_id"], how="left")

    int_cols = [
        "batted_flag", "runs_scored", "balls_faced", "fours", "sixes", "dot_balls_faced",
        "was_dismissed", "bowled_flag", "legal_balls_bowled", "runs_conceded",
        "wickets_taken", "dot_balls_bowled", "wides_conceded", "noballs_conceded",
        "catches_taken", "stumpings_made", "run_outs_assisted",
    ]
    for col in int_cols:
        fpm[col] = fpm[col].fillna(0).astype(int)

    fpm["not_out_flag"] = ((fpm["batted_flag"] == 1) & (fpm["was_dismissed"] == 0)).astype(int)
    fpm["is_fifty"] = ((fpm["runs_scored"] >= 50) & (fpm["runs_scored"] < 100)).astype(int)
    fpm["is_hundred"] = (fpm["runs_scored"] >= 100).astype(int)
    fpm["is_four_wickets"] = (fpm["wickets_taken"] == 4).astype(int)
    fpm["is_five_wickets"] = (fpm["wickets_taken"] >= 5).astype(int)

    # Finalize DIM_PLAYER with career span & inferred primary role
    p_stats = fpm.groupby("player_id", as_index=False).agg(
        total_matches=("match_id", "count"),
        first_season=("season_id", "min"),
        last_season=("season_id", "max"),
        total_runs=("runs_scored", "sum"),
        total_balls_bowled=("legal_balls_bowled", "sum"),
        total_stumpings=("stumpings_made", "sum"),
    )
    dim_player = pd.DataFrame(
        [{"player_id": pid, "player_name": pname} for pname, pid in player_id_map.items()]
    ).merge(p_stats, on="player_id", how="left")
    dim_player["total_matches"] = dim_player["total_matches"].fillna(0).astype(int)
    dim_player["first_season"] = dim_player["first_season"].fillna(0).astype(int)
    dim_player["last_season"] = dim_player["last_season"].fillna(0).astype(int)
    dim_player["total_runs"] = dim_player["total_runs"].fillna(0).astype(int)
    dim_player["total_balls_bowled"] = dim_player["total_balls_bowled"].fillna(0).astype(int)
    dim_player["total_stumpings"] = dim_player["total_stumpings"].fillna(0).astype(int)

    def classify_role(r: pd.Series) -> str:
        if r["total_stumpings"] >= 5 and r["total_runs"] >= 300:
            return "Wicketkeeper Batter"
        if r["total_runs"] >= 400 and r["total_balls_bowled"] >= 300:
            return "All-Rounder"
        if r["total_balls_bowled"] > r["total_runs"] * 0.6 and r["total_balls_bowled"] >= 120:
            return "Bowler"
        if r["total_runs"] >= 100:
            return "Batter"
        if r["total_balls_bowled"] >= 24:
            return "Bowler"
        return "Batter / Squad"

    dim_player["primary_role"] = dim_player.apply(classify_role, axis=1)
    dim_player = dim_player[
        ["player_id", "player_name", "primary_role", "first_season", "last_season", "total_matches"]
    ].sort_values("player_id").reset_index(drop=True)

    # ---- Export Star Schema CSVs ----
    dim_season.to_csv(CLEANED_DIR / "dim_season.csv", index=False)
    dim_team.to_csv(CLEANED_DIR / "dim_team.csv", index=False)
    dim_venue.to_csv(CLEANED_DIR / "dim_venue.csv", index=False)
    dim_player.to_csv(CLEANED_DIR / "dim_player.csv", index=False)
    dim_match.to_csv(CLEANED_DIR / "dim_match.csv", index=False)
    fact_delivery.to_csv(CLEANED_DIR / "fact_delivery.csv", index=False)
    fpm.to_csv(CLEANED_DIR / "fact_player_match.csv", index=False)

    # ---- Export Kaggle-Compatible Cleaned CSVs ----
    matches_kaggle = matches_df.copy()
    matches_kaggle.to_csv(KAGGLE_DIR / "matches_cleaned.csv", index=False)
    deliveries_kaggle = df[
        [
            "match_id", "season_year", "innings", "is_super_over", "over_number", "ball_number",
            "match_phase", "batting_team_clean", "bowling_team_clean", "striker", "non_striker",
            "bowler", "runs_off_bat", "extras", "wides", "noballs", "byes", "legbyes", "penalty",
            "is_legal_ball", "is_batter_ball", "is_dot_ball", "is_four", "is_six",
            "wicket_type", "player_dismissed", "is_dismissal", "is_bowler_wicket",
        ]
    ].rename(columns={"season_year": "season", "batting_team_clean": "batting_team", "bowling_team_clean": "bowling_team"})
    deliveries_kaggle.to_csv(KAGGLE_DIR / "deliveries_cleaned.csv", index=False)

    # ---- Build SQLite Mirror of Oracle Star Schema ----
    db_path = CLEANED_DIR / "ipl_cleaned.db"
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as conn:
        dim_season.to_sql("DIM_SEASON", conn, index=False)
        dim_team.to_sql("DIM_TEAM", conn, index=False)
        dim_venue.to_sql("DIM_VENUE", conn, index=False)
        dim_player.to_sql("DIM_PLAYER", conn, index=False)
        dim_match.to_sql("DIM_MATCH", conn, index=False)
        fact_delivery.to_sql("FACT_DELIVERY", conn, index=False)
        fpm.to_sql("FACT_PLAYER_MATCH", conn, index=False)
        conn.execute("CREATE INDEX idx_fpm_player ON FACT_PLAYER_MATCH(player_id)")
        conn.execute("CREATE INDEX idx_fpm_season ON FACT_PLAYER_MATCH(season_id)")
        conn.execute("CREATE INDEX idx_fpm_team ON FACT_PLAYER_MATCH(team_id)")
        conn.execute("CREATE INDEX idx_fd_match ON FACT_DELIVERY(match_id)")
        conn.execute("CREATE INDEX idx_fd_striker ON FACT_DELIVERY(striker_id)")
        conn.execute("CREATE INDEX idx_fd_bowler ON FACT_DELIVERY(bowler_id)")

    # ---- Data Quality Metrics ----
    dq_metrics = {
        "raw_delivery_rows": raw_rows,
        "cleaned_delivery_rows": len(fact_delivery),
        "raw_duplicate_rows": raw_duplicates,
        "raw_ball_nulls": raw_ball_nulls,
        "raw_actual_delivery_nulls": raw_actual_delivery_nulls,
        "super_over_deliveries_flagged": raw_super_over_rows,
        "regular_deliveries_count": int((fact_delivery["is_super_over"] == 0).sum()),
        "retired_hurt_events_not_counted_as_out": raw_retired_hurt,
        "retired_out_events_counted_as_out": raw_retired_out,
        "non_boundary_fours_sixes_excluded": raw_non_boundary,
        "zero_ball_non_striker_innings": zero_ball_non_striker_innings,
        "raw_unique_team_names": raw_unique_teams,
        "canonical_teams_count": len(dim_team),
        "raw_unique_venue_strings": raw_unique_venues,
        "canonical_venues_count": len(dim_venue),
        "seasons_count": len(dim_season),
        "season_range": f"{int(dim_season['season_year'].min())}-{int(dim_season['season_year'].max())}",
        "total_matches": len(dim_match),
        "total_players": len(dim_player),
        "fact_player_match_rows": len(fpm),
        **dq_info,
    }
    with open(REPORTS_DIR / "data_quality_metrics.json", "w", encoding="utf-8") as f:
        json.dump(dq_metrics, f, indent=2)

    return dq_metrics


if __name__ == "__main__":
    metrics = build_star_schema()
    print("ETL completed successfully:")
    print(json.dumps(metrics, indent=2))
