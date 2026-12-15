"""IPL Player Performance Dashboard (Streamlit + Plotly).

Run from project root:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cleaned" / "ipl_cleaned.db"
VERIFY_PATH = ROOT_DIR / "reports" / "official_stats_verification.json"
DQ_PATH = ROOT_DIR / "reports" / "data_quality_metrics.json"

st.set_page_config(
    page_title="IPL Player Performance Dashboard (2008–2026)",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #0B1220; color: #F8FAFC; }
    .player-card {
        background: linear-gradient(135deg, #131E36 0%, #1B2B4B 100%);
        border: 1px solid #2A3F66;
        border-radius: 14px;
        padding: 18px 22px;
        margin-bottom: 14px;
    }
    .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 12px; margin-top: 12px; }
    .kpi-box {
        background: rgba(11, 18, 32, 0.72);
        border: 1px solid #243454;
        border-radius: 10px;
        padding: 10px 12px;
        text-align: center;
    }
    .kpi-label { font-size: 11px; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.6px; }
    .kpi-value { font-size: 22px; font-weight: 700; color: #F59E0B; margin-top: 2px; }
    .kpi-sub { font-size: 11px; color: #CBD5E1; }
    .badge {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 12px; font-weight: 600; background: #1E3A8A; color: #93C5FD; margin-right: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_connection() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, check_same_thread=False)


@st.cache_data
def load_dimensions() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    conn = get_connection()
    players = pd.read_sql("SELECT * FROM DIM_PLAYER ORDER BY total_matches DESC, player_name", conn)
    seasons = pd.read_sql("SELECT * FROM DIM_SEASON ORDER BY season_year", conn)
    teams = pd.read_sql("SELECT * FROM DIM_TEAM ORDER BY canonical_team_name", conn)
    venues = pd.read_sql("SELECT * FROM DIM_VENUE ORDER BY canonical_venue_name", conn)
    return players, seasons, teams, venues


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def compute_player_kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    matches = int(df["match_id"].nunique())
    inns_bat = int(df["batted_flag"].sum())
    not_outs = int(df["not_out_flag"].sum())
    dismissals = int(df["was_dismissed"].sum())
    runs = int(df["runs_scored"].sum())
    bf = int(df["balls_faced"].sum())
    fours = int(df["fours"].sum())
    sixes = int(df["sixes"].sum())
    fifties = int(df["is_fifty"].sum())
    hundreds = int(df["is_hundred"].sum())
    potm = int(df["is_player_of_match"].sum())

    batted_rows = df[df["batted_flag"] == 1]
    if not batted_rows.empty:
        hs_val = int(batted_rows["runs_scored"].max())
        hs_no = int(batted_rows.loc[batted_rows["runs_scored"] == hs_val, "not_out_flag"].max())
        hs_str = f"{hs_val}{'*' if hs_no == 1 else ''}"
    else:
        hs_str = "—"

    bat_avg = round(runs / dismissals, 2) if dismissals > 0 else None
    bat_sr = round(runs * 100.0 / bf, 2) if bf > 0 else None
    boundary_pct = round(((fours * 4 + sixes * 6) * 100.0) / runs, 1) if runs > 0 else 0.0

    inns_bowl = int(df["bowled_flag"].sum())
    legal_balls = int(df["legal_balls_bowled"].sum())
    runs_conc = int(df["runs_conceded"].sum())
    wkts = int(df["wickets_taken"].sum())
    dots_bowled = int(df["dot_balls_bowled"].sum())
    four_w = int(df["is_four_wickets"].sum())
    five_w = int(df["is_five_wickets"].sum())

    econ = round(runs_conc * 6.0 / legal_balls, 2) if legal_balls > 0 else None
    bowl_avg = round(runs_conc / wkts, 2) if wkts > 0 else None
    bowl_sr = round(legal_balls / wkts, 2) if wkts > 0 else None
    dot_pct = round(dots_bowled * 100.0 / legal_balls, 1) if legal_balls > 0 else None

    return {
        "matches": matches,
        "potm": potm,
        "inns_bat": inns_bat,
        "not_outs": not_outs,
        "dismissals": dismissals,
        "runs": runs,
        "bf": bf,
        "bat_avg": f"{bat_avg:.2f}" if bat_avg is not None else ("Unbeaten" if inns_bat > 0 else "—"),
        "bat_avg_num": bat_avg or 0.0,
        "bat_sr": f"{bat_sr:.2f}" if bat_sr is not None else "—",
        "bat_sr_num": bat_sr or 0.0,
        "hs": hs_str,
        "fifties": fifties,
        "hundreds": hundreds,
        "fours": fours,
        "sixes": sixes,
        "boundary_pct": boundary_pct,
        "inns_bowl": inns_bowl,
        "overs": format_overs(legal_balls),
        "runs_conc": runs_conc,
        "wkts": wkts,
        "econ": f"{econ:.2f}" if econ is not None else "—",
        "econ_num": econ or 0.0,
        "bowl_avg": f"{bowl_avg:.2f}" if bowl_avg is not None else "—",
        "bowl_sr": f"{bowl_sr:.2f}" if bowl_sr is not None else "—",
        "dot_pct": f"{dot_pct:.1f}%" if dot_pct is not None else "—",
        "four_w": four_w,
        "five_w": five_w,
        "catches": int(df["catches_taken"].sum()),
        "stumpings": int(df["stumpings_made"].sum()),
        "run_outs": int(df["run_outs_assisted"].sum()),
    }


def render_player_card_html(name: str, role: str, span: str, kpis: dict) -> str:
    return f"""
    <div class="player-card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
        <div>
          <h2 style="margin:0; color:#F8FAFC;">{name}</h2>
          <span class="badge">{role}</span>
          <span class="badge" style="background:#312E81; color:#C4B5FD;">Seasons: {span}</span>
          <span class="badge" style="background:#78350F; color:#FDE68A;">POTM: {kpis['potm']}</span>
        </div>
        <div style="text-align:right; color:#94A3B8; font-size:13px;">
          Matches: <strong style="color:#F8FAFC; font-size:16px;">{kpis['matches']}</strong> &nbsp;|&nbsp;
          Catches: <strong style="color:#F8FAFC;">{kpis['catches']}</strong>
        </div>
      </div>
      <div style="margin-top:12px; font-size:12px; color:#38BDF8; font-weight:600; letter-spacing:0.8px;">BATTING CARD</div>
      <div class="kpi-grid">
        <div class="kpi-box"><div class="kpi-label">Innings / NO</div><div class="kpi-value">{kpis['inns_bat']} / {kpis['not_outs']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Runs</div><div class="kpi-value">{kpis['runs']:,}</div></div>
        <div class="kpi-box"><div class="kpi-label">Average</div><div class="kpi-value">{kpis['bat_avg']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Strike Rate</div><div class="kpi-value">{kpis['bat_sr']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Highest</div><div class="kpi-value">{kpis['hs']}</div></div>
        <div class="kpi-box"><div class="kpi-label">50s / 100s</div><div class="kpi-value">{kpis['fifties']} / {kpis['hundreds']}</div></div>
        <div class="kpi-box"><div class="kpi-label">4s / 6s</div><div class="kpi-value">{kpis['fours']} / {kpis['sixes']}</div></div>
      </div>
      <div style="margin-top:14px; font-size:12px; color:#10B981; font-weight:600; letter-spacing:0.8px;">BOWLING CARD</div>
      <div class="kpi-grid">
        <div class="kpi-box"><div class="kpi-label">Innings</div><div class="kpi-value" style="color:#38BDF8;">{kpis['inns_bowl']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Overs</div><div class="kpi-value" style="color:#38BDF8;">{kpis['overs']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Wickets</div><div class="kpi-value" style="color:#38BDF8;">{kpis['wkts']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Economy</div><div class="kpi-value" style="color:#38BDF8;">{kpis['econ']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Bowl Avg</div><div class="kpi-value" style="color:#38BDF8;">{kpis['bowl_avg']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Bowl SR</div><div class="kpi-value" style="color:#38BDF8;">{kpis['bowl_sr']}</div></div>
        <div class="kpi-box"><div class="kpi-label">Dot %</div><div class="kpi-value" style="color:#38BDF8;">{kpis['dot_pct']}</div></div>
      </div>
    </div>
    """


def main() -> None:
    conn = get_connection()
    players_df, seasons_df, teams_df, venues_df = load_dimensions()

    st.title("🏏 IPL Player Performance Dashboard (2008–2026)")
    st.caption(
        "Star-Schema Analytics Warehouse | 1,243 Matches · 295,732 Deliveries · "
        "Verified against Official IPL Career Stats"
    )

    # Sidebar global slicers
    with st.sidebar:
        st.header("Global Slicers")
        min_yr, max_yr = int(seasons_df["season_year"].min()), int(seasons_df["season_year"].max())
        year_range = st.slider("Season Range", min_yr, max_yr, (min_yr, max_yr))
        selected_teams = st.multiselect(
            "Filter Player Team(s)",
            options=teams_df["canonical_team_name"].tolist(),
            default=[],
        )
        selected_cities = st.multiselect(
            "Filter Venue City",
            options=sorted(venues_df["city"].unique().tolist()),
            default=[],
        )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "🃏 Player Card",
            "🏆 Top Performers & Drill-Down",
            "⚔️ Player Comparison",
            "✅ Data Quality & Official Stats",
        ]
    )

    # -------------------------------------------------------------------------
    # TAB 1: PLAYER CARD
    # -------------------------------------------------------------------------
    with tab1:
        default_idx = int(players_df[players_df["player_name"] == "V Kohli"].index[0])
        selected_player = st.selectbox(
            "Select Player for Performance Card",
            options=players_df["player_name"].tolist(),
            index=default_idx,
        )
        p_meta = players_df[players_df["player_name"] == selected_player].iloc[0]

        query = """
            SELECT f.*, s.season_year, t.canonical_team_name, t.team_short_code,
                   opp.team_short_code AS opp_short_code, v.canonical_venue_name, v.city, m.match_date
            FROM FACT_PLAYER_MATCH f
            JOIN DIM_SEASON s ON f.season_id = s.season_id
            JOIN DIM_TEAM t   ON f.team_id = t.team_id
            JOIN DIM_TEAM opp ON f.opposition_team_id = opp.team_id
            JOIN DIM_VENUE v  ON f.venue_id = v.venue_id
            JOIN DIM_MATCH m  ON f.match_id = m.match_id
            WHERE f.player_id = ?
              AND s.season_year BETWEEN ? AND ?
        """
        params: list = [int(p_meta["player_id"]), year_range[0], year_range[1]]
        if selected_teams:
            placeholders = ",".join(["?"] * len(selected_teams))
            query += f" AND t.canonical_team_name IN ({placeholders})"
            params.extend(selected_teams)
        if selected_cities:
            placeholders = ",".join(["?"] * len(selected_cities))
            query += f" AND v.city IN ({placeholders})"
            params.extend(selected_cities)

        pf_df = pd.read_sql(query, conn, params=params)
        if pf_df.empty:
            st.warning("No matches found for this player under the current sidebar slicers.")
        else:
            kpis = compute_player_kpis(pf_df)
            span = f"{int(pf_df['season_year'].min())}–{int(pf_df['season_year'].max())}"
            st.markdown(
                render_player_card_html(selected_player, p_meta["primary_role"], span, kpis),
                unsafe_allow_html=True,
            )

            col_a, col_b = st.columns(2)
            with col_a:
                season_agg = pf_df.groupby("season_year", as_index=False).agg(
                    runs=("runs_scored", "sum"),
                    balls=("balls_faced", "sum"),
                    wickets=("wickets_taken", "sum"),
                )
                season_agg["sr"] = (season_agg["runs"] * 100.0 / season_agg["balls"].replace(0, pd.NA)).round(2)
                fig = go.Figure()
                fig.add_bar(x=season_agg["season_year"], y=season_agg["runs"], name="Runs", marker_color="#F59E0B")
                fig.add_scatter(
                    x=season_agg["season_year"], y=season_agg["sr"], name="Strike Rate",
                    yaxis="y2", mode="lines+markers", line=dict(color="#38BDF8", width=2.5)
                )
                fig.update_layout(
                    title=f"{selected_player} — Season Runs & Strike Rate",
                    template="plotly_dark",
                    paper_bgcolor="#131E36",
                    plot_bgcolor="#0B1220",
                    yaxis=dict(title="Runs"),
                    yaxis2=dict(title="Strike Rate", overlaying="y", side="right"),
                    legend=dict(orientation="h", y=1.12),
                    height=370,
                )
                st.plotly_chart(fig, use_container_width=True)

            with col_b:
                phase_df = pd.read_sql(
                    """
                    SELECT d.match_phase,
                           SUM(d.runs_off_bat) AS runs,
                           SUM(d.is_batter_ball) AS balls,
                           ROUND(SUM(d.runs_off_bat) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS strike_rate,
                           SUM(d.is_four) AS fours,
                           SUM(d.is_six) AS sixes
                    FROM FACT_DELIVERY d
                    JOIN DIM_SEASON s ON d.season_id = s.season_id
                    WHERE d.striker_id = ? AND d.is_super_over = 0
                      AND s.season_year BETWEEN ? AND ?
                    GROUP BY d.match_phase
                    ORDER BY CASE d.match_phase WHEN 'Powerplay' THEN 1 WHEN 'Middle' THEN 2 ELSE 3 END
                    """,
                    conn,
                    params=[int(p_meta["player_id"]), year_range[0], year_range[1]],
                )
                if not phase_df.empty and phase_df["balls"].sum() > 0:
                    fig_phase = px.bar(
                        phase_df,
                        x="match_phase",
                        y="runs",
                        text="strike_rate",
                        color="match_phase",
                        color_discrete_map={"Powerplay": "#38BDF8", "Middle": "#F59E0B", "Death": "#F43F5E"},
                        title=f"{selected_player} — Phase Batting Runs & Strike Rate",
                    )
                    fig_phase.update_traces(texttemplate="SR %{text}", textposition="outside")
                    fig_phase.update_layout(
                        template="plotly_dark", paper_bgcolor="#131E36", plot_bgcolor="#0B1220",
                        showlegend=False, height=370
                    )
                    st.plotly_chart(fig_phase, use_container_width=True)
                else:
                    bowl_season = pf_df.groupby("season_year", as_index=False).agg(
                        wickets=("wickets_taken", "sum"),
                        runs_conc=("runs_conceded", "sum"),
                        balls=("legal_balls_bowled", "sum"),
                    )
                    bowl_season["econ"] = (bowl_season["runs_conc"] * 6.0 / bowl_season["balls"].replace(0, pd.NA)).round(2)
                    fig_b = px.bar(
                        bowl_season, x="season_year", y="wickets", text="econ",
                        title=f"{selected_player} — Season Wickets", color_discrete_sequence=["#38BDF8"]
                    )
                    fig_b.update_layout(template="plotly_dark", paper_bgcolor="#131E36", plot_bgcolor="#0B1220", height=370)
                    st.plotly_chart(fig_b, use_container_width=True)

            with st.expander("📋 Drill-Down: Match-by-Match Log & Opposition Breakdown"):
                opp_agg = (
                    pf_df.groupby("opp_short_code", as_index=False)
                    .agg(
                        matches=("match_id", "count"),
                        runs=("runs_scored", "sum"),
                        balls=("balls_faced", "sum"),
                        dismissals=("was_dismissed", "sum"),
                        wickets=("wickets_taken", "sum"),
                        runs_conceded=("runs_conceded", "sum"),
                    )
                    .sort_values("runs", ascending=False)
                )
                opp_agg["bat_avg"] = (opp_agg["runs"] / opp_agg["dismissals"].replace(0, pd.NA)).round(2)
                opp_agg["bat_sr"] = (opp_agg["runs"] * 100.0 / opp_agg["balls"].replace(0, pd.NA)).round(2)
                st.dataframe(opp_agg, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 2: TOP PERFORMERS BY SEASON & DRILL-DOWN
    # -------------------------------------------------------------------------
    with tab2:
        st.subheader("Season Top Performers (Orange Cap & Purple Cap) with Drill-Down")
        season_pick = st.selectbox(
            "Drill Level 1 — Select Season",
            options=sorted(seasons_df["season_year"].tolist(), reverse=True),
            index=0,
        )
        col_bat, col_bowl = st.columns(2)
        with col_bat:
            top_bat = pd.read_sql(
                """
                WITH sb AS (
                    SELECT p.player_id, p.player_name, MAX(t.team_short_code) AS team,
                           SUM(f.batted_flag) AS inns, SUM(f.not_out_flag) AS no,
                           SUM(f.runs_scored) AS runs,
                           ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS avg,
                           ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS sr,
                           SUM(f.fours) AS fours, SUM(f.sixes) AS sixes
                    FROM FACT_PLAYER_MATCH f
                    JOIN DIM_PLAYER p ON f.player_id = p.player_id
                    JOIN DIM_TEAM t   ON f.team_id = t.team_id
                    WHERE f.season_id = ?
                    GROUP BY p.player_id, p.player_name
                    HAVING SUM(f.batted_flag) > 0
                )
                SELECT DENSE_RANK() OVER (ORDER BY runs DESC) AS rank,
                       player_name, team, inns, no, runs, avg, sr, fours, sixes
                FROM sb
                ORDER BY rank, sr DESC
                LIMIT 15
                """,
                conn,
                params=[int(season_pick)],
            )
            st.markdown(f"**🧢 Orange Cap Leaderboard — {season_pick}**")
            st.dataframe(top_bat, use_container_width=True, hide_index=True)

        with col_bowl:
            top_bowl = pd.read_sql(
                """
                WITH sb AS (
                    SELECT p.player_id, p.player_name, MAX(t.team_short_code) AS team,
                           SUM(f.bowled_flag) AS inns,
                           SUM(f.legal_balls_bowled) AS legal_balls,
                           SUM(f.wickets_taken) AS wickets,
                           ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS economy,
                           ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS avg,
                           ROUND(SUM(f.legal_balls_bowled) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS sr
                    FROM FACT_PLAYER_MATCH f
                    JOIN DIM_PLAYER p ON f.player_id = p.player_id
                    JOIN DIM_TEAM t   ON f.team_id = t.team_id
                    WHERE f.season_id = ?
                    GROUP BY p.player_id, p.player_name
                    HAVING SUM(f.bowled_flag) > 0
                )
                SELECT DENSE_RANK() OVER (ORDER BY wickets DESC) AS rank,
                       player_name, team, inns, wickets, economy, avg, sr
                FROM sb
                ORDER BY rank, economy ASC
                LIMIT 15
                """,
                conn,
                params=[int(season_pick)],
            )
            st.markdown(f"**🟣 Purple Cap Leaderboard — {season_pick}**")
            st.dataframe(top_bowl, use_container_width=True, hide_index=True)

        # Drill Level 2: Pick a top performer from that season -> Match-by-match innings
        drill_players = sorted(set(top_bat["player_name"]).union(set(top_bowl["player_name"])))
        drill_player = st.selectbox(
            f"Drill Level 2 — Inspect Match-by-Match Log in {season_pick}",
            options=drill_players,
        )
        drill_df = pd.read_sql(
            """
            SELECT m.match_date, opp.team_short_code AS vs, v.city,
                   f.runs_scored, f.balls_faced, f.not_out_flag, f.fours, f.sixes,
                   f.legal_balls_bowled, f.runs_conceded, f.wickets_taken, f.is_player_of_match
            FROM FACT_PLAYER_MATCH f
            JOIN DIM_PLAYER p ON f.player_id = p.player_id
            JOIN DIM_MATCH m  ON f.match_id = m.match_id
            JOIN DIM_TEAM opp ON f.opposition_team_id = opp.team_id
            JOIN DIM_VENUE v  ON f.venue_id = v.venue_id
            WHERE f.season_id = ? AND p.player_name = ?
            ORDER BY m.match_date
            """,
            conn,
            params=[int(season_pick), drill_player],
        )
        st.dataframe(drill_df, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 3: PLAYER COMPARISON PAGE
    # -------------------------------------------------------------------------
    with tab3:
        st.subheader("Head-to-Head Player Comparison")
        c1, c2 = st.columns(2)
        idx_a = int(players_df[players_df["player_name"] == "V Kohli"].index[0])
        idx_b = int(players_df[players_df["player_name"] == "RG Sharma"].index[0])
        with c1:
            player_a = st.selectbox("Player A", options=players_df["player_name"].tolist(), index=idx_a)
        with c2:
            player_b = st.selectbox("Player B", options=players_df["player_name"].tolist(), index=idx_b)

        df_a = pd.read_sql(
            """
            SELECT f.*, s.season_year FROM FACT_PLAYER_MATCH f
            JOIN DIM_PLAYER p ON f.player_id = p.player_id
            JOIN DIM_SEASON s ON f.season_id = s.season_id
            WHERE p.player_name = ? AND s.season_year BETWEEN ? AND ?
            """,
            conn, params=[player_a, year_range[0], year_range[1]],
        )
        df_b = pd.read_sql(
            """
            SELECT f.*, s.season_year FROM FACT_PLAYER_MATCH f
            JOIN DIM_PLAYER p ON f.player_id = p.player_id
            JOIN DIM_SEASON s ON f.season_id = s.season_id
            WHERE p.player_name = ? AND s.season_year BETWEEN ? AND ?
            """,
            conn, params=[player_b, year_range[0], year_range[1]],
        )
        ka = compute_player_kpis(df_a)
        kb = compute_player_kpis(df_b)

        if ka and kb:
            comp_rows = [
                ("Matches", ka["matches"], kb["matches"]),
                ("Innings Batted", ka["inns_bat"], kb["inns_bat"]),
                ("Not Outs", ka["not_outs"], kb["not_outs"]),
                ("Runs Scored", f"{ka['runs']:,}", f"{kb['runs']:,}"),
                ("Batting Average", ka["bat_avg"], kb["bat_avg"]),
                ("Batting Strike Rate", ka["bat_sr"], kb["bat_sr"]),
                ("Highest Score", ka["hs"], kb["hs"]),
                ("50s / 100s", f"{ka['fifties']} / {ka['hundreds']}", f"{kb['fifties']} / {kb['hundreds']}"),
                ("Fours / Sixes", f"{ka['fours']} / {ka['sixes']}", f"{kb['fours']} / {kb['sixes']}"),
                ("Wickets Taken", ka["wkts"], kb["wkts"]),
                ("Bowling Economy", ka["econ"], kb["econ"]),
                ("POTM Awards", ka["potm"], kb["potm"]),
            ]
            st.dataframe(
                pd.DataFrame(comp_rows, columns=["Metric", player_a, player_b]),
                use_container_width=True,
                hide_index=True,
            )

            sa = df_a.groupby("season_year", as_index=False)["runs_scored"].sum().assign(player=player_a)
            sb_df = df_b.groupby("season_year", as_index=False)["runs_scored"].sum().assign(player=player_b)
            traj = pd.concat([sa, sb_df], ignore_index=True)
            fig_comp = px.line(
                traj, x="season_year", y="runs_scored", color="player", markers=True,
                title=f"Season Runs Trajectory: {player_a} vs {player_b}",
                color_discrete_map={player_a: "#F59E0B", player_b: "#38BDF8"},
            )
            fig_comp.update_layout(template="plotly_dark", paper_bgcolor="#131E36", plot_bgcolor="#0B1220")
            st.plotly_chart(fig_comp, use_container_width=True)

            # Direct Batter vs Bowler Matchup
            h2h = pd.read_sql(
                """
                SELECT bat.player_name AS batter, bowl.player_name AS bowler,
                       SUM(d.is_batter_ball) AS balls,
                       SUM(d.runs_off_bat) AS runs,
                       SUM(d.is_bowler_wicket) AS dismissals,
                       SUM(d.is_four) AS fours, SUM(d.is_six) AS sixes,
                       ROUND(SUM(d.runs_off_bat) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS strike_rate
                FROM FACT_DELIVERY d
                JOIN DIM_PLAYER bat ON d.striker_id = bat.player_id
                JOIN DIM_PLAYER bowl ON d.bowler_id = bowl.player_id
                WHERE d.is_super_over = 0
                  AND ((bat.player_name = ? AND bowl.player_name = ?)
                    OR (bat.player_name = ? AND bowl.player_name = ?))
                GROUP BY bat.player_name, bowl.player_name
                """,
                conn, params=[player_a, player_b, player_b, player_a],
            )
            if not h2h.empty:
                st.markdown("**Direct Batter-vs-Bowler Head-to-Head Matchup**")
                st.dataframe(h2h, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 4: DATA QUALITY & OFFICIAL VERIFICATION
    # -------------------------------------------------------------------------
    with tab4:
        st.subheader("Official IPL Stats Verification & Data-Quality Audit")
        if VERIFY_PATH.exists():
            ver = json.loads(VERIFY_PATH.read_text(encoding="utf-8"))
            st.markdown("**Batting Benchmark Verification (0-Diff against Official IPL Records)**")
            st.dataframe(pd.DataFrame(ver["batting_verification"]), use_container_width=True, hide_index=True)
            st.markdown("**Bowling Benchmark Verification**")
            st.dataframe(pd.DataFrame(ver["bowling_verification"]), use_container_width=True, hide_index=True)
        if DQ_PATH.exists():
            dq = json.loads(DQ_PATH.read_text(encoding="utf-8"))
            st.markdown("**Pipeline Data-Quality Audit Metrics**")
            st.json(dq)


if __name__ == "__main__":
    main()
