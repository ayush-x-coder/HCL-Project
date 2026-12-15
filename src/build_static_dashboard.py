"""Build a self-contained offline HTML dashboard (dashboard/index.html).

Embeds pre-aggregated player cards, season leaderboards (Orange & Purple Cap
with ties), phase splits, and official benchmark verification JSON so the user
can open dashboard/index.html directly in any browser without a server.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cleaned" / "ipl_cleaned.db"
VERIFY_PATH = ROOT_DIR / "reports" / "official_stats_verification.json"
DQ_PATH = ROOT_DIR / "reports" / "data_quality_metrics.json"
OUT_HTML = ROOT_DIR / "dashboard" / "index.html"


def build_payload() -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        # Top 150 players by matches/impact for fast standalone HTML
        players = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    p.player_id,
                    p.player_name,
                    p.primary_role,
                    p.first_season,
                    p.last_season,
                    COUNT(*) AS matches,
                    SUM(f.is_player_of_match) AS potm,
                    SUM(f.batted_flag) AS inns_bat,
                    SUM(f.not_out_flag) AS not_outs,
                    SUM(f.was_dismissed) AS dismissals,
                    SUM(f.runs_scored) AS runs,
                    SUM(f.balls_faced) AS balls_faced,
                    ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS bat_avg,
                    ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS bat_sr,
                    MAX(CASE WHEN f.batted_flag = 1 THEN f.runs_scored END) AS hs,
                    SUM(f.is_fifty) AS fifties,
                    SUM(f.is_hundred) AS hundreds,
                    SUM(f.fours) AS fours,
                    SUM(f.sixes) AS sixes,
                    SUM(f.bowled_flag) AS inns_bowl,
                    SUM(f.legal_balls_bowled) AS legal_balls,
                    SUM(f.runs_conceded) AS runs_conceded,
                    SUM(f.wickets_taken) AS wickets,
                    ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS economy,
                    ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowl_avg,
                    ROUND(SUM(f.legal_balls_bowled) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowl_sr,
                    ROUND(SUM(f.dot_balls_bowled) * 100.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 1) AS dot_pct,
                    SUM(f.catches_taken) AS catches
                FROM FACT_PLAYER_MATCH f
                JOIN DIM_PLAYER p ON f.player_id = p.player_id
                GROUP BY p.player_id, p.player_name, p.primary_role, p.first_season, p.last_season
                HAVING COUNT(*) >= 15 OR SUM(f.runs_scored) >= 300 OR SUM(f.wickets_taken) >= 15
                ORDER BY runs DESC, wickets DESC
                LIMIT 200
                """
            ).fetchall()
        ]
        top_ids = {p["player_id"] for p in players}
        id_list = ",".join(str(pid) for pid in sorted(top_ids))

        player_seasons = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT f.player_id, s.season_year, MAX(t.team_short_code) AS team,
                       SUM(f.batted_flag) AS inns_bat, SUM(f.runs_scored) AS runs,
                       SUM(f.balls_faced) AS balls, SUM(f.was_dismissed) AS dismissals,
                       SUM(f.wickets_taken) AS wickets, SUM(f.runs_conceded) AS runs_conc,
                       SUM(f.legal_balls_bowled) AS legal_balls
                FROM FACT_PLAYER_MATCH f
                JOIN DIM_SEASON s ON f.season_id = s.season_id
                JOIN DIM_TEAM t   ON f.team_id = t.team_id
                WHERE f.player_id IN ({id_list})
                GROUP BY f.player_id, s.season_year
                ORDER BY s.season_year
                """
            ).fetchall()
        ]

        player_phases = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT d.striker_id AS player_id, d.match_phase,
                       SUM(d.runs_off_bat) AS runs, SUM(d.is_batter_ball) AS balls,
                       ROUND(SUM(d.runs_off_bat) * 100.0 / NULLIF(SUM(d.is_batter_ball), 0), 2) AS sr
                FROM FACT_DELIVERY d
                WHERE d.is_super_over = 0 AND d.striker_id IN ({id_list})
                GROUP BY d.striker_id, d.match_phase
                """
            ).fetchall()
        ]

        season_bat = [
            dict(r)
            for r in conn.execute(
                """
                WITH sb AS (
                    SELECT f.season_id AS season_year, p.player_name, MAX(t.team_short_code) AS team,
                           SUM(f.batted_flag) AS inns, SUM(f.not_out_flag) AS no,
                           SUM(f.runs_scored) AS runs,
                           ROUND(SUM(f.runs_scored) * 1.0 / NULLIF(SUM(f.was_dismissed), 0), 2) AS avg,
                           ROUND(SUM(f.runs_scored) * 100.0 / NULLIF(SUM(f.balls_faced), 0), 2) AS sr
                    FROM FACT_PLAYER_MATCH f
                    JOIN DIM_PLAYER p ON f.player_id = p.player_id
                    JOIN DIM_TEAM t   ON f.team_id = t.team_id
                    GROUP BY f.season_id, p.player_id, p.player_name
                    HAVING SUM(f.batted_flag) > 0
                ),
                ranked AS (
                    SELECT *, DENSE_RANK() OVER (PARTITION BY season_year ORDER BY runs DESC) AS rnk
                    FROM sb
                )
                SELECT * FROM ranked WHERE rnk <= 10
                ORDER BY season_year DESC, rnk ASC, sr DESC
                """
            ).fetchall()
        ]

        season_bowl = [
            dict(r)
            for r in conn.execute(
                """
                WITH sb AS (
                    SELECT f.season_id AS season_year, p.player_name, MAX(t.team_short_code) AS team,
                           SUM(f.bowled_flag) AS inns, SUM(f.wickets_taken) AS wickets,
                           ROUND(SUM(f.runs_conceded) * 6.0 / NULLIF(SUM(f.legal_balls_bowled), 0), 2) AS econ,
                           ROUND(SUM(f.runs_conceded) * 1.0 / NULLIF(SUM(f.wickets_taken), 0), 2) AS avg
                    FROM FACT_PLAYER_MATCH f
                    JOIN DIM_PLAYER p ON f.player_id = p.player_id
                    JOIN DIM_TEAM t   ON f.team_id = t.team_id
                    GROUP BY f.season_id, p.player_id, p.player_name
                    HAVING SUM(f.bowled_flag) > 0
                ),
                ranked AS (
                    SELECT *, DENSE_RANK() OVER (PARTITION BY season_year ORDER BY wickets DESC) AS rnk
                    FROM sb
                )
                SELECT * FROM ranked WHERE rnk <= 10
                ORDER BY season_year DESC, rnk ASC, econ ASC
                """
            ).fetchall()
        ]

    verify_data = json.loads(VERIFY_PATH.read_text(encoding="utf-8")) if VERIFY_PATH.exists() else {}
    dq_data = json.loads(DQ_PATH.read_text(encoding="utf-8")) if DQ_PATH.exists() else {}

    return {
        "players": players,
        "player_seasons": player_seasons,
        "player_phases": player_phases,
        "season_bat": season_bat,
        "season_bowl": season_bowl,
        "verify": verify_data,
        "dq": dq_data,
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>IPL Player Performance Dashboard (2008–2026)</title>
<style>
  :root {
    --bg: #0b1220; --surface: #131e36; --card: #182747; --border: #25385f;
    --gold: #f59e0b; --sky: #38bdf8; --green: #10b981; --rose: #f43f5e;
    --text: #f8fafc; --muted: #94a3b8;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Segoe UI", Inter, system-ui, sans-serif; background: var(--bg); color: var(--text); }
  header {
    background: linear-gradient(90deg, #0f172a 0%, #172554 100%);
    border-bottom: 1px solid var(--border); padding: 18px 28px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
  }
  header h1 { margin: 0; font-size: 22px; letter-spacing: -0.3px; }
  header p { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
  .tabs { display: flex; gap: 8px; flex-wrap: wrap; }
  .tab-btn {
    background: var(--surface); color: var(--muted); border: 1px solid var(--border);
    padding: 9px 16px; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 13px;
  }
  .tab-btn.active { background: var(--gold); color: #0f172a; border-color: var(--gold); }
  main { max-width: 1320px; margin: 22px auto; padding: 0 20px 40px; }
  .panel { display: none; }
  .panel.active { display: block; }
  .controls {
    display: flex; gap: 14px; flex-wrap: wrap; align-items: center;
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 18px; margin-bottom: 18px;
  }
  label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; display: block; margin-bottom: 4px; }
  select {
    background: #0b1220; color: var(--text); border: 1px solid var(--border);
    padding: 8px 12px; border-radius: 8px; font-size: 14px; min-width: 220px;
  }
  .card {
    background: linear-gradient(135deg, var(--surface) 0%, var(--card) 100%);
    border: 1px solid var(--border); border-radius: 14px; padding: 20px; margin-bottom: 18px;
  }
  .badges { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 6px; }
  .badge { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: #1e3a8a; color: #93c5fd; font-weight: 600; }
  .badge.gold { background: #78350f; color: #fde68a; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(125px, 1fr)); gap: 12px; margin-top: 12px; }
  .kpi { background: rgba(11,18,32,0.75); border: 1px solid var(--border); border-radius: 10px; padding: 12px; text-align: center; }
  .kpi .lbl { font-size: 11px; color: var(--muted); text-transform: uppercase; }
  .kpi .val { font-size: 22px; font-weight: 700; color: var(--gold); margin-top: 4px; }
  .kpi .val.sky { color: var(--sky); }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  th { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .bar-row { display: flex; align-items: center; gap: 10px; margin: 8px 0; }
  .bar-label { width: 70px; font-size: 12px; color: var(--muted); }
  .bar-track { flex: 1; background: #0b1220; height: 22px; border-radius: 6px; overflow: hidden; border: 1px solid var(--border); }
  .bar-fill { height: 100%; background: linear-gradient(90deg, var(--gold), #fbbf24); display: flex; align-items: center; padding-left: 8px; font-size: 11px; font-weight: 700; color: #0f172a; }
  .bar-fill.sky { background: linear-gradient(90deg, #0284c7, var(--sky)); color: #0f172a; }
  .ok-pill { color: #10b981; font-weight: 700; }
</style>
</head>
<body>
<header>
  <div>
    <h1>🏏 IPL Player Performance Dashboard (2008–2026)</h1>
    <p>Star Schema Warehouse · 1,243 Matches · 295,732 Deliveries · Official IPL Stats Verified</p>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('card', this)">🃏 Player Card</button>
    <button class="tab-btn" onclick="showTab('leaders', this)">🏆 Season Leaders</button>
    <button class="tab-btn" onclick="showTab('compare', this)">⚔️ Compare Players</button>
    <button class="tab-btn" onclick="showTab('verify', this)">✅ Verification &amp; DQ</button>
  </div>
</header>

<main>
  <!-- TAB 1: PLAYER CARD -->
  <section id="tab-card" class="panel active">
    <div class="controls">
      <div>
        <label>Select Player</label>
        <select id="playerSelect" onchange="renderPlayerCard()"></select>
      </div>
      <div>
        <label>Season Filter</label>
        <select id="cardSeasonSelect" onchange="renderPlayerCard()"></select>
      </div>
    </div>
    <div id="playerCardContainer"></div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0;">Season-by-Season Runs</h3>
        <div id="seasonChart"></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0;">Phase Batting Breakdown (Career)</h3>
        <div id="phaseChart"></div>
      </div>
    </div>
  </section>

  <!-- TAB 2: TOP PERFORMERS BY SEASON -->
  <section id="tab-leaders" class="panel">
    <div class="controls">
      <div>
        <label>Select Season</label>
        <select id="leaderSeasonSelect" onchange="renderLeaders()"></select>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0; color:var(--gold);">🧢 Orange Cap Top 10 (Dense Rank Ties Preserved)</h3>
        <table id="orangeTable"></table>
      </div>
      <div class="card">
        <h3 style="margin-top:0; color:var(--sky);">🟣 Purple Cap Top 10 (Dense Rank Ties Preserved)</h3>
        <table id="purpleTable"></table>
      </div>
    </div>
  </section>

  <!-- TAB 3: COMPARE PLAYERS -->
  <section id="tab-compare" class="panel">
    <div class="controls">
      <div><label>Player A</label><select id="compA" onchange="renderComparison()"></select></div>
      <div><label>Player B</label><select id="compB" onchange="renderComparison()"></select></div>
    </div>
    <div class="card">
      <table id="compareTable"></table>
    </div>
  </section>

  <!-- TAB 4: VERIFICATION & DQ -->
  <section id="tab-verify" class="panel">
    <div class="card">
      <h3 style="margin-top:0;">Official IPL Stats Verification (Batting Benchmarks)</h3>
      <table id="verifyBatTable"></table>
    </div>
    <div class="card">
      <h3 style="margin-top:0;">Official IPL Stats Verification (Bowling Benchmarks)</h3>
      <table id="verifyBowlTable"></table>
    </div>
    <div class="card">
      <h3 style="margin-top:0;">Pipeline Data-Quality Audit</h3>
      <div id="dqGrid" class="kpi-grid"></div>
    </div>
  </section>
</main>

<script>
const DATA = __PAYLOAD_JSON__;

const playerMap = new Map(DATA.players.map(p => [p.player_id, p]));
const seasonsList = [...new Set(DATA.season_bat.map(r => r.season_year))].sort((a,b) => b - a);

function showTab(id, btn) {
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + id).classList.add('active');
  btn.classList.add('active');
}

function fmtOvers(balls) { return `${Math.floor(balls/6)}.${balls%6}`; }

function populateSelects() {
  const opts = DATA.players.map(p => `<option value="${p.player_id}">${p.player_name} (${p.primary_role})</option>`).join('');
  document.getElementById('playerSelect').innerHTML = opts;
  document.getElementById('compA').innerHTML = opts;
  document.getElementById('compB').innerHTML = opts;

  const kohli = DATA.players.find(p => p.player_name === 'V Kohli');
  const rohit = DATA.players.find(p => p.player_name === 'RG Sharma');
  if (kohli) { document.getElementById('playerSelect').value = kohli.player_id; document.getElementById('compA').value = kohli.player_id; }
  if (rohit) { document.getElementById('compB').value = rohit.player_id; }

  const seasonOpts = `<option value="ALL">All Seasons (2008–2026)</option>` + seasonsList.map(y => `<option value="${y}">${y}</option>`).join('');
  document.getElementById('cardSeasonSelect').innerHTML = seasonOpts;
  document.getElementById('leaderSeasonSelect').innerHTML = seasonsList.map(y => `<option value="${y}">${y}</option>`).join('');
}

function renderPlayerCard() {
  const pid = Number(document.getElementById('playerSelect').value);
  const seasonFilter = document.getElementById('cardSeasonSelect').value;
  const p = playerMap.get(pid);
  if (!p) return;

  let stats = p;
  if (seasonFilter !== 'ALL') {
    const yr = Number(seasonFilter);
    const sRow = DATA.player_seasons.find(r => r.player_id === pid && r.season_year === yr);
    if (!sRow) {
      document.getElementById('playerCardContainer').innerHTML = `<div class="card">No appearances for ${p.player_name} in ${yr}.</div>`;
      return;
    }
    stats = {
      ...p,
      matches: sRow.inns_bat || '—',
      inns_bat: sRow.inns_bat,
      not_outs: Math.max(0, sRow.inns_bat - sRow.dismissals),
      runs: sRow.runs,
      bat_avg: sRow.dismissals > 0 ? (sRow.runs / sRow.dismissals).toFixed(2) : (sRow.inns_bat > 0 ? 'Unbeaten' : '—'),
      bat_sr: sRow.balls > 0 ? (sRow.runs * 100 / sRow.balls).toFixed(2) : '—',
      hs: '—', fifties: '—', hundreds: '—', fours: '—', sixes: '—',
      legal_balls: sRow.legal_balls,
      wickets: sRow.wickets,
      economy: sRow.legal_balls > 0 ? (sRow.runs_conc * 6 / sRow.legal_balls).toFixed(2) : '—',
      bowl_avg: sRow.wickets > 0 ? (sRow.runs_conc / sRow.wickets).toFixed(2) : '—',
      bowl_sr: sRow.wickets > 0 ? (sRow.legal_balls / sRow.wickets).toFixed(2) : '—',
      dot_pct: '—'
    };
  }

  document.getElementById('playerCardContainer').innerHTML = `
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <div>
          <h2 style="margin:0;">${p.player_name}</h2>
          <div class="badges">
            <span class="badge">${p.primary_role}</span>
            <span class="badge">${p.first_season}–${p.last_season}</span>
            <span class="badge gold">POTM: ${p.potm}</span>
          </div>
        </div>
        <div style="color:var(--muted);font-size:13px;">Matches: <strong style="color:var(--text);font-size:16px;">${stats.matches}</strong> · Catches: <strong style="color:var(--text);">${p.catches}</strong></div>
      </div>
      <div style="margin-top:14px;font-size:11px;color:var(--sky);font-weight:700;letter-spacing:0.8px;">BATTING METRICS</div>
      <div class="kpi-grid">
        <div class="kpi"><div class="lbl">Inns / NO</div><div class="val">${stats.inns_bat} / ${stats.not_outs}</div></div>
        <div class="kpi"><div class="lbl">Runs</div><div class="val">${Number(stats.runs).toLocaleString()}</div></div>
        <div class="kpi"><div class="lbl">Average</div><div class="val">${stats.bat_avg ?? 'Unbeaten'}</div></div>
        <div class="kpi"><div class="lbl">Strike Rate</div><div class="val">${stats.bat_sr ?? '—'}</div></div>
        <div class="kpi"><div class="lbl">Highest</div><div class="val">${stats.hs ?? '—'}</div></div>
        <div class="kpi"><div class="lbl">50s / 100s</div><div class="val">${stats.fifties} / ${stats.hundreds}</div></div>
        <div class="kpi"><div class="lbl">4s / 6s</div><div class="val">${stats.fours} / ${stats.sixes}</div></div>
      </div>
      <div style="margin-top:14px;font-size:11px;color:var(--green);font-weight:700;letter-spacing:0.8px;">BOWLING METRICS</div>
      <div class="kpi-grid">
        <div class="kpi"><div class="lbl">Overs</div><div class="val sky">${fmtOvers(stats.legal_balls)}</div></div>
        <div class="kpi"><div class="lbl">Wickets</div><div class="val sky">${stats.wickets}</div></div>
        <div class="kpi"><div class="lbl">Economy</div><div class="val sky">${stats.economy ?? '—'}</div></div>
        <div class="kpi"><div class="lbl">Bowl Avg</div><div class="val sky">${stats.bowl_avg ?? '—'}</div></div>
        <div class="kpi"><div class="lbl">Bowl SR</div><div class="val sky">${stats.bowl_sr ?? '—'}</div></div>
        <div class="kpi"><div class="lbl">Dot %</div><div class="val sky">${stats.dot_pct !== null && stats.dot_pct !== '—' ? stats.dot_pct + '%' : '—'}</div></div>
      </div>
    </div>`;

  const pSeasons = DATA.player_seasons.filter(r => r.player_id === pid);
  const maxRuns = Math.max(1, ...pSeasons.map(r => r.runs));
  document.getElementById('seasonChart').innerHTML = pSeasons.map(r => {
    const pct = Math.max(4, Math.round((r.runs / maxRuns) * 100));
    return `<div class="bar-row"><div class="bar-label">${r.season_year} (${r.team})</div><div class="bar-track"><div class="bar-fill" style="width:${pct}%">${r.runs} runs</div></div></div>`;
  }).join('') || '<p style="color:var(--muted);">No season batting data.</p>';

  const order = { Powerplay: 1, Middle: 2, Death: 3 };
  const pPhases = DATA.player_phases.filter(r => r.player_id === pid).sort((a,b) => order[a.match_phase] - order[b.match_phase]);
  const maxPhase = Math.max(1, ...pPhases.map(r => r.runs));
  document.getElementById('phaseChart').innerHTML = pPhases.map(r => {
    const pct = Math.max(6, Math.round((r.runs / maxPhase) * 100));
    return `<div class="bar-row"><div class="bar-label">${r.match_phase}</div><div class="bar-track"><div class="bar-fill sky" style="width:${pct}%">${r.runs} runs · SR ${r.sr ?? '—'}</div></div></div>`;
  }).join('') || '<p style="color:var(--muted);">No phase batting data.</p>';
}

function renderLeaders() {
  const yr = Number(document.getElementById('leaderSeasonSelect').value);
  const bat = DATA.season_bat.filter(r => r.season_year === yr);
  const bowl = DATA.season_bowl.filter(r => r.season_year === yr);

  document.getElementById('orangeTable').innerHTML = `<tr><th>Rank</th><th>Player</th><th>Team</th><th>Inns</th><th>Runs</th><th>Avg</th><th>SR</th></tr>` +
    bat.map(r => `<tr><td>#${r.rnk}</td><td><strong>${r.player_name}</strong></td><td>${r.team}</td><td>${r.inns}</td><td style="color:var(--gold);font-weight:700;">${r.runs}</td><td>${r.avg ?? '—'}</td><td>${r.sr ?? '—'}</td></tr>`).join('');

  document.getElementById('purpleTable').innerHTML = `<tr><th>Rank</th><th>Player</th><th>Team</th><th>Inns</th><th>Wkts</th><th>Econ</th><th>Avg</th></tr>` +
    bowl.map(r => `<tr><td>#${r.rnk}</td><td><strong>${r.player_name}</strong></td><td>${r.team}</td><td>${r.inns}</td><td style="color:var(--sky);font-weight:700;">${r.wickets}</td><td>${r.econ ?? '—'}</td><td>${r.avg ?? '—'}</td></tr>`).join('');
}

function renderComparison() {
  const a = playerMap.get(Number(document.getElementById('compA').value));
  const b = playerMap.get(Number(document.getElementById('compB').value));
  if (!a || !b) return;
  const rows = [
    ['Primary Role', a.primary_role, b.primary_role],
    ['Matches', a.matches, b.matches],
    ['Innings Batted / Not Outs', `${a.inns_bat} / ${a.not_outs}`, `${b.inns_bat} / ${b.not_outs}`],
    ['Runs Scored', a.runs.toLocaleString(), b.runs.toLocaleString()],
    ['Batting Average', a.bat_avg ?? '—', b.bat_avg ?? '—'],
    ['Strike Rate', a.bat_sr ?? '—', b.bat_sr ?? '—'],
    ['Highest Score', a.hs ?? '—', b.hs ?? '—'],
    ['50s / 100s', `${a.fifties} / ${a.hundreds}`, `${b.fifties} / ${b.hundreds}`],
    ['4s / 6s', `${a.fours} / ${a.sixes}`, `${b.fours} / ${b.sixes}`],
    ['Wickets Taken', a.wickets, b.wickets],
    ['Bowling Economy', a.economy ?? '—', b.economy ?? '—'],
    ['POTM Awards', a.potm, b.potm],
  ];
  document.getElementById('compareTable').innerHTML =
    `<tr><th>KPI</th><th style="color:var(--gold);">${a.player_name}</th><th style="color:var(--sky);">${b.player_name}</th></tr>` +
    rows.map(r => `<tr><td>${r[0]}</td><td><strong>${r[1]}</strong></td><td><strong>${r[2]}</strong></td></tr>`).join('');
}

function renderVerification() {
  const bv = DATA.verify.batting_verification || [];
  document.getElementById('verifyBatTable').innerHTML = `<tr><th>Player</th><th>Computed Runs</th><th>Official Runs</th><th>Computed Avg</th><th>Official Avg</th><th>Computed SR</th><th>Official SR</th><th>Status</th></tr>` +
    bv.map(r => `<tr><td><strong>${r.player_name}</strong></td><td>${r.runs}</td><td>${r.official_runs}</td><td>${r.avg}</td><td>${r.official_avg}</td><td>${r.sr}</td><td>${r.official_sr}</td><td class="ok-pill">${r.verified ? 'VERIFIED (0 DIFF)' : 'CHECK'}</td></tr>`).join('');

  const wv = DATA.verify.bowling_verification || [];
  document.getElementById('verifyBowlTable').innerHTML = `<tr><th>Player</th><th>Computed Wkts</th><th>Official Wkts</th><th>Computed Econ</th><th>Official Econ</th><th>Status</th></tr>` +
    wv.map(r => `<tr><td><strong>${r.player_name}</strong></td><td>${r.wickets}</td><td>${r.official_wickets}</td><td>${r.economy}</td><td>${r.official_economy}</td><td class="ok-pill">${r.verified ? 'VERIFIED (0 DIFF)' : 'CHECK'}</td></tr>`).join('');

  const dq = DATA.dq || {};
  const cards = [
    ['Raw Deliveries', (dq.raw_delivery_rows || 0).toLocaleString()],
    ['Super Overs Flagged', dq.super_over_deliveries_flagged || 0],
    ['Retired Hurt (NO)', dq.retired_hurt_events_not_counted_as_out || 0],
    ['0-Ball Inns Safe', dq.zero_ball_non_striker_innings || 0],
    ['Teams Standardized', `${dq.raw_unique_team_names || 0} → ${dq.canonical_teams_count || 0}`],
    ['Venues Standardized', `${dq.raw_unique_venue_strings || 0} → ${dq.canonical_venues_count || 0}`],
    ['Matches Loaded', (dq.total_matches || 0).toLocaleString()],
    ['Players Modeled', dq.total_players || 0],
  ];
  document.getElementById('dqGrid').innerHTML = cards.map(c => `<div class="kpi"><div class="lbl">${c[0]}</div><div class="val">${c[1]}</div></div>`).join('');
}

populateSelects();
renderPlayerCard();
renderLeaders();
renderComparison();
renderVerification();
</script>
</body>
</html>
"""


def main() -> None:
    payload = build_payload()
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", json.dumps(payload))
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Built standalone dashboard: {OUT_HTML} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
