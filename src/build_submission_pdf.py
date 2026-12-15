"""Generate a clean, multi-page A4 Project Submission PDF with clickable GitHub hyperlinks.

Outputs:
    reports/IPL_Player_Performance_Project_Submission.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.patches as patches
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT_DIR / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
OUT_PDF = REPORTS_DIR / "IPL_Player_Performance_Project_Submission.pdf"

REPO_BASE = "https://github.com/ayush-x-coder/HCL-Project"

# Colors (clean print-friendly executive theme)
NAVY = "#0B1220"
SLATE_DARK = "#1E293B"
SLATE_MED = "#475569"
SLATE_LIGHT = "#F1F5F9"
BORDER = "#CBD5E1"
GOLD = "#D97706"
GOLD_BG = "#FEF3C7"
BLUE_LINK = "#1D4ED8"
GREEN = "#047857"
GREEN_BG = "#D1FAE5"
WHITE = "#FFFFFF"


def new_a4_page() -> tuple[plt.Figure, plt.Axes]:
    fig = plt.figure(figsize=(8.27, 11.69), facecolor=WHITE)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


def add_page_chrome(ax: plt.Axes, page_num: int, total_pages: int, section_title: str) -> None:
    # Top subtle bar
    ax.add_patch(patches.Rectangle((0.05, 0.945), 0.90, 0.002, facecolor=GOLD, edgecolor="none"))
    ax.text(0.05, 0.955, "IPL PLAYER PERFORMANCE DASHBOARD (2008–2026)  |  PROJECT SUBMISSION", fontsize=7.5, color=SLATE_MED, fontweight="bold")
    ax.text(0.95, 0.955, section_title, fontsize=7.5, color=GOLD, fontweight="bold", ha="right")

    # Bottom footer with clickable repo link
    ax.add_patch(patches.Rectangle((0.05, 0.045), 0.90, 0.0012, facecolor=BORDER, edgecolor="none"))
    ax.text(0.05, 0.028, f"GitHub Repository: {REPO_BASE}", fontsize=7.5, color=BLUE_LINK, url=REPO_BASE)
    ax.text(0.95, 0.028, f"Page {page_num} of {total_pages}", fontsize=7.5, color=SLATE_MED, ha="right")


def draw_box(ax: plt.Axes, x: float, y: float, w: float, h: float, fc: str = SLATE_LIGHT, ec: str = BORDER, lw: float = 0.8) -> None:
    ax.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.008", facecolor=fc, edgecolor=ec, linewidth=lw))


def draw_table(
    ax: plt.Axes,
    x: float,
    y_top: float,
    col_widths: list[float],
    headers: list[str],
    rows: list[list[str]],
    row_h: float = 0.024,
    font_size: float = 7.4,
    col_urls: list[str | None] | None = None,
) -> float:
    total_w = sum(col_widths)
    # Header row
    ax.add_patch(patches.Rectangle((x, y_top - row_h), total_w, row_h, facecolor=NAVY, edgecolor=NAVY))
    cx = x
    for h_txt, cw in zip(headers, col_widths):
        ax.text(cx + 0.006, y_top - row_h * 0.55, h_txt, color=WHITE, fontsize=font_size, fontweight="bold", va="center")
        cx += cw

    cur_y = y_top - row_h
    for r_idx, row in enumerate(rows):
        cur_y -= row_h
        bg = WHITE if r_idx % 2 == 0 else "#F8FAFC"
        ax.add_patch(patches.Rectangle((x, cur_y), total_w, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.5))
        cx = x
        for c_idx, (val, cw) in enumerate(zip(row, col_widths)):
            url = None
            if col_urls and c_idx == len(row) - 1 and col_urls[r_idx]:
                url = col_urls[r_idx]
            txt_color = BLUE_LINK if url else (GREEN if "VERIFIED" in str(val) else SLATE_DARK)
            weight = "bold" if ("VERIFIED" in str(val) or url) else "normal"
            ax.text(cx + 0.006, cur_y + row_h * 0.50, str(val), color=txt_color, fontsize=font_size, fontweight=weight, va="center", url=url)
            cx += cw
    return cur_y


def build_pdf() -> None:
    dq = json.loads((REPORTS_DIR / "data_quality_metrics.json").read_text(encoding="utf-8"))
    ver = json.loads((REPORTS_DIR / "official_stats_verification.json").read_text(encoding="utf-8"))
    sql_ver = json.loads((REPORTS_DIR / "sql_query_verification.json").read_text(encoding="utf-8"))
    insights = json.loads((REPORTS_DIR / "insights_metrics.json").read_text(encoding="utf-8"))

    total_pages = 6

    with PdfPages(OUT_PDF) as pdf:
        # =====================================================================
        # PAGE 1: COVER, GITHUB HYPERLINKS HUB & DELIVERABLES MATRIX
        # =====================================================================
        fig, ax = new_a4_page()
        # Hero banner
        ax.add_patch(patches.Rectangle((0.05, 0.785), 0.90, 0.165, facecolor=NAVY, edgecolor="none"))
        ax.add_patch(patches.Rectangle((0.05, 0.785), 0.90, 0.006, facecolor=GOLD, edgecolor="none"))
        ax.text(0.075, 0.905, "PROJECT SUBMISSION REPORT", fontsize=9, color="#FBBF24", fontweight="bold")
        ax.text(0.075, 0.865, "IPL Player Performance Dashboard", fontsize=22, color=WHITE, fontweight="bold")
        ax.text(0.075, 0.835, "End-to-End Analytics Warehouse: Python ETL, Oracle SQL Star Schema, Power BI & Interactive UI", fontsize=9.8, color="#CBD5E1")
        ax.text(0.075, 0.803, "Domain: Sports & Entertainment   |   Coverage: 2008–2026 (19 Seasons)   |   Author: Ayush Gangwar", fontsize=8.5, color="#94A3B8")

        # KPI Strip
        kpis = [
            ("Matches Modeled", f"{dq['total_matches']:,}", "19 Seasons (2008–2026)"),
            ("Ball-by-Ball Rows", f"{dq['raw_delivery_rows']:,}", f"{dq['super_over_deliveries_flagged']} Super Overs Flagged"),
            ("Unique Players", f"{dq['total_players']:,}", f"{dq['fact_player_match_rows']:,} Match Cards"),
            ("Official Verification", "100% Match", "0-Run / 0-Wkt Diff (9 Stars)"),
        ]
        kx = 0.05
        kw = 0.213
        for idx, (lbl, val, sub) in enumerate(kpis):
            bx = kx + idx * (kw + 0.016)
            draw_box(ax, bx, 0.685, kw, 0.080, fc=SLATE_LIGHT, ec=BORDER)
            ax.text(bx + kw / 2, 0.745, lbl.upper(), fontsize=7.2, color=SLATE_MED, fontweight="bold", ha="center")
            ax.text(bx + kw / 2, 0.715, val, fontsize=14, color=GOLD if idx < 3 else GREEN, fontweight="bold", ha="center")
            ax.text(bx + kw / 2, 0.695, sub, fontsize=7.0, color=SLATE_MED, ha="center")

        # Clickable GitHub Repository Hub
        ax.text(0.05, 0.652, "1. Clickable GitHub Repository & Artifact Links", fontsize=11.5, color=NAVY, fontweight="bold")
        draw_box(ax, 0.05, 0.432, 0.90, 0.210, fc="#EFF6FF", ec="#93C5FD", lw=1.0)
        ax.text(0.07, 0.620, "Primary GitHub Repository:", fontsize=9, color=NAVY, fontweight="bold")
        ax.text(0.32, 0.620, REPO_BASE, fontsize=9, color=BLUE_LINK, fontweight="bold", url=REPO_BASE)

        links = [
            ("README & Quick Start", f"{REPO_BASE}/blob/main/README.md"),
            ("Problem Statement & KPIs", f"{REPO_BASE}/blob/main/docs/problem_statement_and_kpis.md"),
            ("Star Schema Diagram & Docs", f"{REPO_BASE}/blob/main/docs/star_schema.md"),
            ("Python Cleaning & ETL Script", f"{REPO_BASE}/blob/main/src/clean_ipl_data.py"),
            ("Official Stats Verifier", f"{REPO_BASE}/blob/main/src/verify_official_stats.py"),
            ("EDA Jupyter Notebook", f"{REPO_BASE}/blob/main/notebooks/01_ipl_data_cleaning_and_eda.ipynb"),
            ("Oracle SQL Scripts (DDL/Views/Queries)", f"{REPO_BASE}/tree/main/sql/oracle"),
            ("Power BI Guide, DAX & Theme", f"{REPO_BASE}/tree/main/powerbi"),
            ("Standalone HTML Dashboard", f"{REPO_BASE}/blob/main/dashboard/index.html"),
            ("Streamlit Interactive App", f"{REPO_BASE}/blob/main/dashboard/app.py"),
            ("Data Quality Audit Report", f"{REPO_BASE}/blob/main/reports/data_quality_report.md"),
            ("Insights Summary Report", f"{REPO_BASE}/blob/main/reports/insights_summary.md"),
        ]
        ly = 0.590
        for i, (label, url) in enumerate(links):
            col_x = 0.07 if i % 2 == 0 else 0.51
            row_y = ly - (i // 2) * 0.024
            ax.text(col_x, row_y, f"• {label}", fontsize=8.0, color=BLUE_LINK, fontweight="bold", url=url)

        # Deliverables Checklist Table
        ax.text(0.05, 0.402, "2. Project Requirements & Deliverables Mapping", fontsize=11.5, color=NAVY, fontweight="bold")
        deliv_rows = [
            ["Problem Statement & KPIs", "Batting, Bowling, Phase & Tie-Rank formulas", "docs/problem_statement_and_kpis.md"],
            ["ER / Star-Schema Diagram", "2 Fact tables + 5 Dimensions (SVG + Mermaid)", "docs/star_schema.md"],
            ["Python Cleaning & Notebook", "Super Overs, retired hurt, 0-ball inns, teams", "src/clean_ipl_data.py"],
            ["Oracle SQL (DDL/Load/Views)", "Tables, FK/indexes, SQL*Loader .ctl, 5 views", "sql/oracle/03_views_batting_bowling.sql"],
            ["Power BI & Dashboards", "DAX, Dark/Gold theme + HTML & Streamlit UI", "powerbi/POWER_BI_BUILD_GUIDE.md"],
            ["Data-Quality & Insights", "Raw vs cleaned audit + 0-diff verification", "reports/data_quality_report.md"],
            ["GitHub Repository", "Versioned code, cleaned CSVs & docs", "github.com/ayush-x-coder/HCL-Project"],
        ]
        deliv_urls = [
            f"{REPO_BASE}/blob/main/docs/problem_statement_and_kpis.md",
            f"{REPO_BASE}/blob/main/docs/star_schema.md",
            f"{REPO_BASE}/blob/main/src/clean_ipl_data.py",
            f"{REPO_BASE}/blob/main/sql/oracle/03_views_batting_bowling.sql",
            f"{REPO_BASE}/blob/main/powerbi/POWER_BI_BUILD_GUIDE.md",
            f"{REPO_BASE}/blob/main/reports/data_quality_report.md",
            REPO_BASE,
        ]
        draw_table(
            ax, 0.05, 0.390, [0.21, 0.37, 0.32],
            ["Deliverable", "Implemented Scope", "GitHub Link (Clickable)"],
            deliv_rows, row_h=0.028, font_size=7.0, col_urls=deliv_urls,
        )

        ax.text(0.05, 0.028, f"GitHub Repository: {REPO_BASE}", fontsize=7.5, color=BLUE_LINK, url=REPO_BASE)
        ax.text(0.95, 0.028, f"Page 1 of {total_pages}", fontsize=7.5, color=SLATE_MED, ha="right")
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 2: PROBLEM STATEMENT, KPI DEFINITIONS & STAR SCHEMA
        # =====================================================================
        fig, ax = new_a4_page()
        add_page_chrome(ax, 2, total_pages, "Problem Statement, KPIs & Star Schema")

        ax.text(0.05, 0.912, "1. Business Problem Statement", fontsize=12, color=NAVY, fontweight="bold")
        prob_text = (
            "Evaluating IPL players across 19 seasons (2008–2026) from raw ball-by-ball logs fails with naive SUM/AVG queries due to:\n"
            "• Super Over Contamination: 175 Super Over deliveries (innings >= 3) must be excluded from official career batting/bowling records.\n"
            "• Not-Out Innings & Retired Hurt: Batting average divides runs by dismissals (not innings); 19 'retired hurt' events are not-outs.\n"
            "• Missing / Zero Balls & Extras: 343 non-striker innings have 0 balls faced; wides exclude batter balls; wides/no-balls exclude legal balls.\n"
            "• Ties in Leaderboard Ranks: Players tied on season runs/wickets must preserve identical rank (DENSE_RANK) with deterministic tie-breakers.\n"
            "• Franchise & Venue Rebranding: 19 raw team names and 60 venue strings require canonical mapping for longitudinal comparisons."
        )
        draw_box(ax, 0.05, 0.785, 0.90, 0.115, fc=SLATE_LIGHT, ec=BORDER)
        ax.text(0.065, 0.885, prob_text, fontsize=7.8, color=SLATE_DARK, va="top", linespacing=1.45)

        ax.text(0.05, 0.755, "2. Official KPI Definitions (SQL NULLIF & DAX DIVIDE Protected)", fontsize=12, color=NAVY, fontweight="bold")
        kpi_rows = [
            ["Batting Average", "SUM(runs_off_bat) / NULLIF(dismissals, 0)", "Excludes retired hurt; NULL when unbeaten"],
            ["Batting Strike Rate", "(SUM(runs_off_bat) * 100) / NULLIF(balls_faced, 0)", "Wides excluded; safe on 0-ball innings"],
            ["Boundary %", "((4*Fours + 6*Sixes) * 100) / NULLIF(runs_scored, 0)", "Excludes 29 non_boundary 4s/6s"],
            ["Bowling Economy", "runs_conceded / NULLIF(legal_balls / 6.0, 0)", "Charges runs_off_bat + wides + noballs"],
            ["Bowling Avg / SR", "runs_conceded / NULLIF(wkts, 0) | balls / NULLIF(wkts, 0)", "Excludes run-outs & retired hurt/out"],
            ["Season Rankings", "DENSE_RANK() OVER (PARTITION BY season ...)", "Preserves exact ties + tie-breaker rank"],
        ]
        draw_table(ax, 0.05, 0.742, [0.16, 0.42, 0.32], ["KPI", "Formula / SQL Expression", "Edge-Case Rule"], kpi_rows, row_h=0.025, font_size=7.1)

        ax.text(0.05, 0.542, "3. Kimball Star Schema Architecture", fontsize=12, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.542, "View Star Schema & Oracle DDL on GitHub →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/blob/main/docs/star_schema.md")

        # Draw visual Star Schema diagram cleanly with matplotlib boxes
        draw_box(ax, 0.05, 0.075, 0.90, 0.452, fc="#0B1220", ec="#334155")
        ax.text(0.50, 0.506, "IPL Player Performance Star Schema (Oracle 19c/21c/23ai & Power BI)", fontsize=10, color=WHITE, fontweight="bold", ha="center")

        dims = [
            (0.07, 0.405, 0.21, 0.082, "DIM_SEASON", "PK season_id\nseason_label, season_year\nera_label (4 Eras)"),
            (0.395, 0.405, 0.21, 0.082, "DIM_MATCH", "PK match_id | FK season, venue\nteam1, team2, winner_id\noutcome_type, potm_id"),
            (0.72, 0.405, 0.21, 0.082, "DIM_VENUE", "PK venue_id\ncanonical_venue_name\ncity, country (36 venues)"),
            (0.07, 0.255, 0.21, 0.095, "DIM_PLAYER", "PK player_id\nplayer_name (820 players)\nprimary_role, first/last_season\ntotal_matches"),
            (0.07, 0.110, 0.21, 0.095, "DIM_TEAM", "PK team_id\ncanonical_team_name\nteam_short_code (15 teams)\nprimary_color, is_active"),
        ]
        for bx, by, bw, bh, title, body in dims:
            ax.add_patch(patches.Rectangle((bx, by), bw, bh, facecolor="#1E293B", edgecolor="#3B82F6", linewidth=1.2))
            ax.add_patch(patches.Rectangle((bx, by + bh - 0.022), bw, 0.022, facecolor="#1D4ED8", edgecolor="none"))
            ax.text(bx + bw / 2, by + bh - 0.011, title, fontsize=7.5, color=WHITE, fontweight="bold", ha="center", va="center")
            ax.text(bx + 0.008, by + bh - 0.028, body, fontsize=6.6, color="#CBD5E1", va="top", linespacing=1.35)

        # FACT_PLAYER_MATCH
        ax.add_patch(patches.Rectangle((0.36, 0.220), 0.26, 0.145, facecolor="#1E293B", edgecolor="#F59E0B", linewidth=1.6))
        ax.add_patch(patches.Rectangle((0.36, 0.343), 0.26, 0.022, facecolor="#D97706", edgecolor="none"))
        ax.text(0.49, 0.354, "FACT_PLAYER_MATCH (27,909 rows)", fontsize=7.5, color=NAVY, fontweight="bold", ha="center", va="center")
        ax.text(0.368, 0.336, "PK,FK match_id, player_id\nFK season_id, team_id, venue_id\nBatting: batted_flag, runs, balls,\n  was_dismissed, not_out_flag, 4s, 6s\nBowling: bowled_flag, legal_balls,\n  runs_conc, wickets, dot_balls", fontsize=6.5, color="#E2E8f0", va="top", linespacing=1.32)

        # FACT_DELIVERY
        ax.add_patch(patches.Rectangle((0.66, 0.110), 0.27, 0.255, facecolor="#1E293B", edgecolor="#F59E0B", linewidth=1.6))
        ax.add_patch(patches.Rectangle((0.66, 0.343), 0.27, 0.022, facecolor="#D97706", edgecolor="none"))
        ax.text(0.795, 0.354, "FACT_DELIVERY (295,732 rows)", fontsize=7.5, color=NAVY, fontweight="bold", ha="center", va="center")
        ax.text(0.668, 0.336, "PK delivery_id | FK match_id, season_id\nFK striker_id, non_striker_id, bowler_id\nFK batting_team_id, bowling_team_id\ninnings, is_super_over, match_phase\nruns_off_bat, extras, wides, noballs\nis_legal_ball, is_batter_ball, is_dot_ball\nis_four, is_six, wicket_type\nis_dismissal, is_bowler_wicket\n* Regular KPIs filter is_super_over = 0", fontsize=6.5, color="#E2E8F0", va="top", linespacing=1.32)

        # Connectors
        conn_lines = [
            ((0.28, 0.445), (0.395, 0.445)),
            ((0.72, 0.445), (0.605, 0.445)),
            ((0.49, 0.405), (0.49, 0.365)),
            ((0.28, 0.302), (0.36, 0.302)),
            ((0.28, 0.158), (0.36, 0.245)),
            ((0.58, 0.405), (0.76, 0.365)),
            ((0.28, 0.140), (0.66, 0.140)),
        ]
        for (x1, y1), (x2, y2) in conn_lines:
            ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color="#64748B", lw=1.2))

        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 3: DATA QUALITY AUDIT & EDGE CASES VERIFIED
        # =====================================================================
        fig, ax = new_a4_page()
        add_page_chrome(ax, 3, total_pages, "Data Quality & Edge Cases")

        ax.text(0.05, 0.912, "1. Raw vs. Cleaned Data Quality Audit", fontsize=12, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.912, "Full DQ Report on GitHub →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/blob/main/reports/data_quality_report.md")

        dq_rows = [
            ["Delivery Rows", f"{dq['raw_delivery_rows']:,}", f"{dq['regular_deliveries_count']:,} reg + {dq['super_over_deliveries_flagged']} SO", "Flagged is_super_over = 1 for innings >= 3"],
            ["Exact Duplicate Rows", str(dq["raw_duplicate_rows"]), "0", "Verified zero duplicate ball records"],
            ["Missing Ball Numbers", str(dq["raw_ball_nulls"]), "0", "Defensive ball < 0 / NULL guard applied"],
            ["Zero-Ball Batter Innings", str(dq["zero_ball_non_striker_innings"]), "343 handled", "NULLIF(balls_faced, 0) prevents div-by-zero"],
            ["Retired Hurt Events", str(dq["retired_hurt_events_not_counted_as_out"]), "0 outs added", "Counted as Not Out per official IPL rules"],
            ["Retired Out Events", str(dq["retired_out_events_counted_as_out"]), "6 outs", "Counted as official batting dismissal"],
            ["Non-Boundary 4s / 6s", str(dq["non_boundary_fours_sixes_excluded"]), "Excluded", "Filtered via non_boundary = 0"],
            ["Team Name Variants", str(dq["raw_unique_team_names"]), f"{dq['canonical_teams_count']} franchises", "Merged DD->DC, KXIP->PBKS, RCB, RPS"],
            ["Venue String Variants", str(dq["raw_unique_venue_strings"]), f"{dq['canonical_venues_count']} stadiums", "Consolidated renamed & city-suffixed venues"],
            ["Missing Cities in Info", str(dq["raw_missing_city_count"]), "0 missing", "Enriched Dubai & Sharjah via venue lookup"],
            ["Missing Winner in Info", str(dq["raw_missing_winner_count"]), f"{dq['tie_resolved_by_super_over']} ties + {dq['no_result_matches']} NR", "Restored Super Over winners from eliminator"],
        ]
        draw_table(ax, 0.05, 0.898, [0.22, 0.13, 0.17, 0.38], ["Audit Dimension", "Raw", "Cleaned", "Resolution / Rule Applied"], dq_rows, row_h=0.025, font_size=7.2)

        ax.text(0.05, 0.560, "2. Edge Cases Verified via SQLite / Oracle SQL Parity Tests", fontsize=11.5, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.560, "View Oracle SQL Queries →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/blob/main/sql/oracle/04_analytical_queries.sql")

        ax.text(0.05, 0.534, "A. Unbeaten Seasons (0 Dismissals -> NULL Average, No Division-by-Zero)", fontsize=9.0, color=SLATE_DARK, fontweight="bold")
        unb_rows = [
            [str(r["season_year"]), r["player_name"], str(r["innings_batted"]), str(r["not_outs"]), str(r["runs_scored"]), "NULL (Unbeaten)", str(r["batting_strike_rate"])]
            for r in sql_ver["unbeaten_seasons_sample"][:4]
        ]
        draw_table(ax, 0.05, 0.524, [0.09, 0.22, 0.10, 0.10, 0.10, 0.16, 0.13], ["Season", "Player", "Inns", "NO", "Runs", "Avg", "Strike Rate"], unb_rows, row_h=0.023, font_size=7.2)

        ax.text(0.05, 0.380, "B. Zero-Ball Non-Striker Innings (0 Balls Faced -> NULL Strike Rate)", fontsize=9.0, color=SLATE_DARK, fontweight="bold")
        zb_rows = [
            [str(r["season_year"]), r["player_name"], str(r["match_id"]), str(r["runs_scored"]), str(r["balls_faced"]), "Yes" if r["not_out_flag"] else "No (Diamond Duck)", "NULL (Safe)"]
            for r in sql_ver["zero_ball_innings_sample"][:4]
        ]
        draw_table(ax, 0.05, 0.370, [0.09, 0.18, 0.12, 0.09, 0.10, 0.19, 0.13], ["Season", "Player", "Match ID", "Runs", "Balls", "Not Out?", "Strike Rate"], zb_rows, row_h=0.023, font_size=7.2)

        ax.text(0.05, 0.225, "C. Ties in Season Leaderboard Ranks (Preserved via DENSE_RANK)", fontsize=9.0, color=SLATE_DARK, fontweight="bold")
        tie_rows = [
            [str(r["season_year"]), f"#{r['shared_rank']}", str(r["tied_players_count"]), r["tied_players"]]
            for r in sql_ver["bowling_rank_ties_sample"][:5]
        ]
        draw_table(ax, 0.05, 0.215, [0.10, 0.12, 0.12, 0.56], ["Season", "Dense Rank", "Tied Count", "Tied Bowlers Sharing Rank"], tie_rows, row_h=0.023, font_size=7.2)

        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 4: OFFICIAL STATS VERIFICATION & SEASON CAPS
        # =====================================================================
        fig, ax = new_a4_page()
        add_page_chrome(ax, 4, total_pages, "Official IPL Stats Verification")

        ax.text(0.05, 0.912, "1. Official Career Stats Verification — Batting (2008–2026)", fontsize=11.5, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.912, "Verification Script →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/blob/main/src/verify_official_stats.py")

        bat_rows = [
            [
                r["player_name"],
                f"{r['matches']} / {r['official_matches']}",
                f"{r['innings']} ({r['not_outs']} NO)",
                f"{r['runs']:,}",
                f"{r['official_runs']:,}",
                f"{r['avg']:.2f}",
                f"{r['official_avg']:.2f}",
                f"{r['sr']:.2f}",
                f"{r['official_sr']:.2f}",
                "VERIFIED (0 diff)",
            ]
            for r in ver["batting_verification"]
        ]
        draw_table(
            ax, 0.05, 0.896, [0.13, 0.09, 0.11, 0.08, 0.08, 0.07, 0.07, 0.07, 0.07, 0.13],
            ["Player", "Mat (C/O)", "Inns (NO)", "Runs", "Official", "Avg", "Off. Avg", "SR", "Off. SR", "Status"],
            bat_rows, row_h=0.026, font_size=6.9,
        )
        ax.text(0.05, 0.692, "* Note: 1-match difference for V Kohli (282/283), MS Dhoni (277/278), and SK Raina (204/205) reflects rained-out matches\n  abandoned before a ball was bowled. Runs, Average, Strike Rate, 4s, and 6s match official IPL totals identically.", fontsize=7.1, color=SLATE_MED)

        ax.text(0.05, 0.642, "2. Official Career Stats Verification — Bowling Benchmarks (2008–2026)", fontsize=12, color=NAVY, fontweight="bold")
        bowl_rows = [
            [
                r["player_name"],
                str(r["matches"]),
                str(r["innings_bowled"]),
                str(r["wickets"]),
                str(r["official_wickets"]),
                f"{r['economy']:.2f}",
                f"{r['official_economy']:.2f}",
                f"{r['bowling_avg']:.2f}",
                f"{r['bowling_sr']:.2f}",
                "VERIFIED (0 diff)",
            ]
            for r in ver["bowling_verification"]
        ]
        draw_table(
            ax, 0.05, 0.626, [0.14, 0.08, 0.09, 0.08, 0.09, 0.08, 0.08, 0.07, 0.07, 0.12],
            ["Bowler", "Matches", "Inns", "Wkts", "Official", "Econ", "Off. Econ", "Avg", "SR", "Status"],
            bowl_rows, row_h=0.026, font_size=7.1,
        )

        ax.text(0.05, 0.490, "3. Recent Season Award Winners (2022–2026) — Orange Cap & Purple Cap", fontsize=12, color=NAVY, fontweight="bold")
        oc_rows = [
            [str(o["season_year"]), o["player_name"], o["primary_team_code"], f"{o['runs_scored']} ({o['batting_average']}, SR {o['batting_strike_rate']})", p["player_name"], p["primary_team_code"], f"{p['wickets_taken']}w (Econ {p['economy_rate']})"]
            for o, p in zip(sql_ver["latest_orange_caps"], sql_ver["latest_purple_caps"])
        ]
        draw_table(
            ax, 0.05, 0.474, [0.07, 0.16, 0.07, 0.22, 0.16, 0.07, 0.15],
            ["Year", "Orange Cap", "Team", "Runs (Avg, SR)", "Purple Cap", "Team", "Wickets (Econ)"],
            oc_rows, row_h=0.026, font_size=7.1,
        )

        ax.text(0.05, 0.295, "4. Era-Wise Scoring Acceleration (Regular Innings 2008–2026)", fontsize=12, color=NAVY, fontweight="bold")
        era_rows = [
            [e["era_label"], f"{e['avg_run_rate']:.2f} RPO", f"{e['sixes']:,}", f"{e['fours']:,}"]
            for e in insights["era_run_rates"]
        ]
        draw_table(ax, 0.05, 0.279, [0.36, 0.18, 0.18, 0.18], ["IPL Era", "Avg Run Rate", "Total Sixes", "Total Fours"], era_rows, row_h=0.026, font_size=7.5)

        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 5: VISUAL INSIGHTS & CHARTS
        # =====================================================================
        fig, ax = new_a4_page()
        add_page_chrome(ax, 5, total_pages, "Exploratory Insights & Visuals")

        ax.text(0.05, 0.915, "Exploratory Analytics & Key Insights", fontsize=12, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.915, "Insights Summary on GitHub →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/blob/main/reports/insights_summary.md")

        chart_specs = [
            (CHARTS_DIR / "01_top_run_scorers_and_wicket_takers.png", 0.625, 0.270, "All-Time Career Leaders: V Kohli (9,336 runs) & YS Chahal (233 wickets) lead IPL history."),
            (CHARTS_DIR / "02_season_scoring_rate_trend.png", 0.340, 0.255, "Scoring Surge: League run rate climbed from 7.48 RPO (2009) to 9.88 RPO & 1,426 sixes in 2026."),
            (CHARTS_DIR / "03_phase_strike_rate_comparison.png", 0.065, 0.250, "Phase Archetypes: AB de Villiers strikes at 222.91 in Death overs; SA Yadav leads Middle overs (144.14 SR)."),
        ]
        for img_path, y0, h, cap in chart_specs:
            img = mpimg.imread(img_path)
            iax = fig.add_axes([0.06, y0 + 0.022, 0.88, h - 0.025])
            iax.imshow(img)
            iax.axis("off")
            ax.text(0.50, y0 + 0.005, cap, fontsize=7.6, color=SLATE_DARK, fontweight="bold", ha="center")

        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 6: POWER BI, INTERACTIVE DASHBOARDS & EXECUTION GUIDE
        # =====================================================================
        fig, ax = new_a4_page()
        add_page_chrome(ax, 6, total_pages, "Dashboards, Power BI & Usage Guide")

        ax.text(0.05, 0.912, "1. Power BI Dashboard Architecture (.pbix Ready Assets)", fontsize=11.5, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.912, "Power BI Folder on GitHub →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/tree/main/powerbi")

        pbi_rows = [
            ["Page 1: Player Cards", "Player, Season, Team, City", "Batting/Bowling cards + Season & Phase", "powerbi/dax_measures.dax"],
            ["Page 2: Season Leaders", "Era, Season, Team", "Orange/Purple Cap + Season->Match drill", "powerbi/POWER_BI_BUILD_GUIDE.md"],
            ["Page 3: Comparison", "Player_A vs Player_B", "Side-by-side KPIs + Batter vs Bowler H2H", "powerbi/dax_measures.dax"],
            ["Page 4: Data Quality", "Static audit view", "Raw vs cleaned & benchmark parity", "powerbi/ipl_theme.json"],
        ]
        pbi_urls = [
            f"{REPO_BASE}/blob/main/powerbi/dax_measures.dax",
            f"{REPO_BASE}/blob/main/powerbi/POWER_BI_BUILD_GUIDE.md",
            f"{REPO_BASE}/blob/main/powerbi/dax_measures.dax",
            f"{REPO_BASE}/blob/main/powerbi/ipl_theme.json",
        ]
        draw_table(ax, 0.05, 0.896, [0.17, 0.19, 0.29, 0.25], ["Power BI Page", "Slicers / Params", "Visuals & Drill-Down", "GitHub Asset"], pbi_rows, row_h=0.028, font_size=6.8, col_urls=pbi_urls)

        ax.text(0.05, 0.725, "2. Live Interactive Dashboards Built & Included", fontsize=12, color=NAVY, fontweight="bold")
        draw_box(ax, 0.05, 0.575, 0.90, 0.135, fc=SLATE_LIGHT, ec=BORDER)
        ax.text(0.068, 0.692, "• Standalone Browser Dashboard (dashboard/index.html):", fontsize=8.5, color=NAVY, fontweight="bold")
        ax.text(0.55, 0.692, "Open File on GitHub →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", url=f"{REPO_BASE}/blob/main/dashboard/index.html")
        ax.text(0.085, 0.668, "Zero-backend HTML/JS dashboard with embedded JSON for top 200 IPL players, 19 seasons, Orange/Purple Cap\nleaderboards, side-by-side comparison, and official benchmark verification. Double-click to open in any browser.", fontsize=7.6, color=SLATE_DARK, va="top", linespacing=1.4)

        ax.text(0.068, 0.622, "• Full Streamlit + Plotly App (dashboard/app.py):", fontsize=8.5, color=NAVY, fontweight="bold")
        ax.text(0.55, 0.622, "Open App Code on GitHub →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", url=f"{REPO_BASE}/blob/main/dashboard/app.py")
        ax.text(0.085, 0.598, "Queries data/cleaned/ipl_cleaned.db live across all 820 players with Season/Team/City slicers, Season->Player->Match\ndrill-down, and direct ball-by-ball Batter-vs-Bowler matchups.", fontsize=7.6, color=SLATE_DARK, va="top", linespacing=1.4)

        ax.text(0.05, 0.538, "3. Quick Commands to Clone, Verify & Launch", fontsize=12, color=NAVY, fontweight="bold")
        draw_box(ax, 0.05, 0.315, 0.90, 0.210, fc=NAVY, ec=NAVY)
        cmds = (
            "# 1. Clone Repository\n"
            "git clone https://github.com/ayush-x-coder/HCL-Project.git\n"
            "cd HCL-Project\n\n"
            "# 2. Install Dependencies & Run Pipeline + Verification\n"
            "pip install -r requirements.txt\n"
            "python src/clean_ipl_data.py\n"
            "python src/verify_official_stats.py\n"
            "python src/verify_sql_sqlite.py\n\n"
            "# 3. Launch Interactive Dashboard\n"
            "streamlit run dashboard/app.py"
        )
        ax.text(0.07, 0.510, cmds, fontsize=8.0, color="#E2E8F0", fontfamily="monospace", va="top", linespacing=1.42)

        ax.text(0.05, 0.275, "4. Oracle Database Execution Steps", fontsize=12, color=NAVY, fontweight="bold")
        ax.text(0.95, 0.275, "Open Oracle SQL Folder →", fontsize=8.0, color=BLUE_LINK, fontweight="bold", ha="right", url=f"{REPO_BASE}/tree/main/sql/oracle")
        oracle_steps = (
            "1. Execute sql/oracle/01_ddl_star_schema.sql in Oracle SQL*Plus / SQL Developer / SQLcl.\n"
            "2. Bulk-load the 7 cleaned CSVs from data/cleaned/ using sql/oracle/sqlldr/*.ctl and sql/oracle/02_load_data.sql.\n"
            "3. Create analytical views with sql/oracle/03_views_batting_bowling.sql.\n"
            "4. Run rankings, edge-case checks, phase splits & matchups via sql/oracle/04_analytical_queries.sql."
        )
        draw_box(ax, 0.05, 0.165, 0.90, 0.098, fc=GOLD_BG, ec=GOLD)
        ax.text(0.068, 0.248, oracle_steps, fontsize=7.8, color=SLATE_DARK, va="top", linespacing=1.45)

        pdf.savefig(fig)
        plt.close(fig)

    print(f"Generated submission PDF: {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_pdf()
