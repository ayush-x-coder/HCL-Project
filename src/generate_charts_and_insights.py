"""Generate analytical charts, insight metrics, and execute the EDA Jupyter notebook."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import nbformat as nbf
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cleaned" / "ipl_cleaned.db"
CHARTS_DIR = ROOT_DIR / "reports" / "charts"
REPORTS_DIR = ROOT_DIR / "reports"
NB_PATH = ROOT_DIR / "notebooks" / "01_ipl_data_cleaning_and_eda.ipynb"


def generate_charts() -> dict:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "#0B1220",
            "axes.facecolor": "#131E36",
            "axes.edgecolor": "#243454",
            "axes.labelcolor": "#E2E8F0",
            "text.color": "#F8FAFC",
            "xtick.color": "#94A3B8",
            "ytick.color": "#94A3B8",
            "grid.color": "#1E293B",
            "font.size": 10,
        }
    )

    with sqlite3.connect(DB_PATH) as conn:
        top_bat = pd.read_sql(
            """
            SELECT p.player_name, SUM(f.runs_scored) AS runs,
                   ROUND(SUM(f.runs_scored)*100.0/NULLIF(SUM(f.balls_faced),0), 2) AS sr
            FROM FACT_PLAYER_MATCH f
            JOIN DIM_PLAYER p ON f.player_id = p.player_id
            GROUP BY p.player_id, p.player_name
            ORDER BY runs DESC
            LIMIT 10
            """,
            conn,
        )
        top_bowl = pd.read_sql(
            """
            SELECT p.player_name, SUM(f.wickets_taken) AS wickets,
                   ROUND(SUM(f.runs_conceded)*6.0/NULLIF(SUM(f.legal_balls_bowled),0), 2) AS econ
            FROM FACT_PLAYER_MATCH f
            JOIN DIM_PLAYER p ON f.player_id = p.player_id
            GROUP BY p.player_id, p.player_name
            ORDER BY wickets DESC
            LIMIT 10
            """,
            conn,
        )
        season_trend = pd.read_sql(
            """
            SELECT s.season_year,
                   COUNT(DISTINCT d.match_id) AS matches,
                   ROUND(SUM(d.runs_off_bat + d.extras) * 6.0 / NULLIF(SUM(d.is_legal_ball), 0), 2) AS run_rate,
                   ROUND(SUM(d.is_six) * 100.0 / NULLIF(SUM(d.is_legal_ball), 0), 2) AS six_pct_per_ball,
                   SUM(d.is_six) AS total_sixes
            FROM FACT_DELIVERY d
            JOIN DIM_SEASON s ON d.season_id = s.season_id
            WHERE d.is_super_over = 0
            GROUP BY s.season_year
            ORDER BY s.season_year
            """,
            conn,
        )
        phase_comp = pd.read_sql(
            """
            SELECT p.player_name, d.match_phase,
                   SUM(d.runs_off_bat) AS runs,
                   ROUND(SUM(d.runs_off_bat)*100.0/NULLIF(SUM(d.is_batter_ball),0), 2) AS sr
            FROM FACT_DELIVERY d
            JOIN DIM_PLAYER p ON d.striker_id = p.player_id
            WHERE d.is_super_over = 0
              AND p.player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'AB de Villiers', 'SA Yadav')
            GROUP BY p.player_name, d.match_phase
            """,
            conn,
        )
        era_rr = pd.read_sql(
            """
            SELECT s.era_label,
                   ROUND(SUM(d.runs_off_bat + d.extras) * 6.0 / NULLIF(SUM(d.is_legal_ball), 0), 2) AS avg_run_rate,
                   SUM(d.is_six) AS sixes,
                   SUM(d.is_four) AS fours
            FROM FACT_DELIVERY d
            JOIN DIM_SEASON s ON d.season_id = s.season_id
            WHERE d.is_super_over = 0
            GROUP BY s.era_label
            ORDER BY MIN(s.season_year)
            """,
            conn,
        )

    # Chart 1: All-Time Top 10 Run Scorers & Wicket Takers
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))
    tb = top_bat.iloc[::-1]
    ax1.barh(tb["player_name"], tb["runs"], color="#F59E0B")
    ax1.set_title("All-Time Top 10 IPL Run Scorers (2008–2026)", fontweight="bold")
    ax1.set_xlabel("Career Runs")
    for idx, r in enumerate(tb.itertuples()):
        ax1.text(r.runs + 120, idx, f"{r.runs:,} (SR {r.sr})", va="center", fontsize=8.5, color="#FDE68A")
    ax1.set_xlim(0, tb["runs"].max() * 1.28)
    ax1.grid(axis="x", alpha=0.4)

    tw = top_bowl.iloc[::-1]
    ax2.barh(tw["player_name"], tw["wickets"], color="#38BDF8")
    ax2.set_title("All-Time Top 10 IPL Wicket Takers (2008–2026)", fontweight="bold")
    ax2.set_xlabel("Career Wickets")
    for idx, r in enumerate(tw.itertuples()):
        ax2.text(r.wickets + 3, idx, f"{r.wickets} (Econ {r.econ})", va="center", fontsize=8.5, color="#BAE6FD")
    ax2.set_xlim(0, tw["wickets"].max() * 1.28)
    ax2.grid(axis="x", alpha=0.4)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "01_top_run_scorers_and_wicket_takers.png", dpi=160)
    plt.close(fig)

    # Chart 2: Season Scoring Run Rate & Sixes Trend
    fig, ax1 = plt.subplots(figsize=(11.5, 4.8))
    ax1.plot(season_trend["season_year"], season_trend["run_rate"], marker="o", color="#F59E0B", linewidth=2.5, label="Run Rate (RPO)")
    ax1.set_ylabel("Runs Per Over", color="#F59E0B")
    ax1.set_xlabel("IPL Season")
    ax1.set_xticks(season_trend["season_year"])
    ax1.tick_params(axis="x", rotation=45)
    ax1.grid(alpha=0.35)

    ax2 = ax1.twinx()
    ax2.bar(season_trend["season_year"], season_trend["total_sixes"], alpha=0.32, color="#38BDF8", label="Total Sixes")
    ax2.set_ylabel("Total Sixes Hit", color="#38BDF8")
    ax1.set_title("IPL Scoring Acceleration Across 19 Seasons (2008–2026)", fontweight="bold")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "02_season_scoring_rate_trend.png", dpi=160)
    plt.close(fig)

    # Chart 3: Phase-Wise Strike Rate Comparison
    piv = phase_comp.pivot(index="player_name", columns="match_phase", values="sr")[["Powerplay", "Middle", "Death"]]
    ax = piv.plot(kind="bar", figsize=(11, 5), color=["#38BDF8", "#F59E0B", "#F43F5E"])
    ax.set_title("Phase-Wise Strike Rate Comparison (Powerplay vs Middle vs Death)", fontweight="bold")
    ax.set_ylabel("Strike Rate")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=20)
    ax.grid(axis="y", alpha=0.35)
    plt.legend(title="Match Phase")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "03_phase_strike_rate_comparison.png", dpi=160)
    plt.close()

    insights_payload = {
        "top_bat": top_bat.to_dict(orient="records"),
        "top_bowl": top_bowl.to_dict(orient="records"),
        "season_trend": season_trend.to_dict(orient="records"),
        "era_run_rates": era_rr.to_dict(orient="records"),
        "phase_comparison": phase_comp.to_dict(orient="records"),
    }
    with open(REPORTS_DIR / "insights_metrics.json", "w", encoding="utf-8") as f:
        json.dump(insights_payload, f, indent=2)
    return insights_payload


def build_notebook() -> None:
    NB_PATH.parent.mkdir(parents=True, exist_ok=True)
    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(
            "# IPL Player Performance Analytics — Data Cleaning, Star Schema & EDA\n\n"
            "This notebook executes the end-to-end data cleaning, domain edge-case handling "
            "(not-out innings, `retired hurt`, Super Overs, missing/zero balls faced, rank ties), "
            "official stats verification for benchmark players, and exploratory insights across **2008–2026**."
        ),
        nbf.v4.new_code_cell(
            "import json\n"
            "import sqlite3\n"
            "from pathlib import Path\n"
            "import pandas as pd\n"
            "from IPython.display import Image, display\n\n"
            "ROOT = Path('..').resolve()\n"
            "DB_PATH = ROOT / 'data' / 'cleaned' / 'ipl_cleaned.db'\n"
            "conn = sqlite3.connect(DB_PATH)\n\n"
            "dq = json.loads((ROOT / 'reports' / 'data_quality_metrics.json').read_text())\n"
            "pd.DataFrame([dq]).T.rename(columns={0: 'Metric Value'})"
        ),
        nbf.v4.new_markdown_cell("## 1. Official Career Stats Verification (Benchmark Players)"),
        nbf.v4.new_code_cell(
            "ver = json.loads((ROOT / 'reports' / 'official_stats_verification.json').read_text())\n"
            "display(pd.DataFrame(ver['batting_verification'])[['player_name','matches','innings','not_outs','runs','official_runs','avg','official_avg','sr','official_sr','verified']])\n"
            "display(pd.DataFrame(ver['bowling_verification'])[['player_name','matches','innings_bowled','wickets','official_wickets','economy','official_economy','verified']])"
        ),
        nbf.v4.new_markdown_cell("## 2. Edge Cases Verified (Unbeaten Seasons, Zero-Ball Innings & Ties in Rank)"),
        nbf.v4.new_code_cell(
            "sql_ver = json.loads((ROOT / 'reports' / 'sql_query_verification.json').read_text())\n"
            "print('Unbeaten seasons (0 dismissals -> NULL avg):')\n"
            "display(pd.DataFrame(sql_ver['unbeaten_seasons_sample']))\n"
            "print('Zero-ball non-striker innings (0 balls -> NULL SR):')\n"
            "display(pd.DataFrame(sql_ver['zero_ball_innings_sample']))\n"
            "print('Season bowling rank ties preserved with DENSE_RANK():')\n"
            "display(pd.DataFrame(sql_ver['bowling_rank_ties_sample']))"
        ),
        nbf.v4.new_markdown_cell("## 3. Exploratory Data Analysis & Visual Insights"),
        nbf.v4.new_code_cell(
            "for img in sorted((ROOT / 'reports' / 'charts').glob('*.png')):\n"
            "    display(Image(filename=str(img)))"
        ),
    ]
    nb["cells"] = cells

    # Execute notebook via jupyter nbconvert / ExecutePreprocessor
    from nbclient import NotebookClient
    client = NotebookClient(nb, timeout=120, kernel_name="python3", resources={"metadata": {"path": str(NB_PATH.parent)}})
    client.execute()
    with open(NB_PATH, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    print(f"Executed and saved notebook: {NB_PATH}")


if __name__ == "__main__":
    generate_charts()
    try:
        build_notebook()
    except Exception as exc:
        print("Notebook execution fallback without nbclient:", exc)
        # Save notebook with nbformat directly if nbclient isn't installed
        nb = nbf.v4.new_notebook()
        nb["cells"] = [
            nbf.v4.new_markdown_cell(
                "# IPL Player Performance Analytics — Data Cleaning, Star Schema & EDA"
            ),
            nbf.v4.new_code_cell(
                "import json, sqlite3\nfrom pathlib import Path\nimport pandas as pd\n"
                "ROOT = Path('..').resolve()\n"
                "conn = sqlite3.connect(ROOT / 'data' / 'cleaned' / 'ipl_cleaned.db')\n"
                "dq = json.loads((ROOT / 'reports' / 'data_quality_metrics.json').read_text())\n"
                "pd.DataFrame([dq]).T.rename(columns={0: 'Value'})"
            ),
            nbf.v4.new_code_cell(
                "ver = json.loads((ROOT / 'reports' / 'official_stats_verification.json').read_text())\n"
                "pd.DataFrame(ver['batting_verification'])"
            ),
        ]
        NB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(NB_PATH, "w", encoding="utf-8") as f:
            nbf.write(nb, f)
