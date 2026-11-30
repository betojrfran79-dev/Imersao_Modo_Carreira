# -*- coding: utf-8 -*-
"""
Gerador de Dashboard Interativo Público da Carreira (HTML Único para Enviar a Amigos)
Compila dados reais do SQLite (troféus, momento da temporada, elenco, retrospecto, mídias e estatísticas).
"""
import os
import json
import sqlite3
import datetime
import database

def generate_public_career_html(save_id="carreira_ativa", output_path=None):
    conn = database.get_db()
    cur = conn.cursor()

    # 1. Informações do Save / Técnico / Clube
    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    if not s_row:
        cur.execute("SELECT * FROM saves LIMIT 1")
        s_row = cur.fetchone()
    
    save_info = dict(s_row) if s_row else {
        "current_team_name": "Madureira",
        "manager_name": "Beto Junior",
        "current_team_id": 112810,
        "weekly_wage": 17000.0,
        "total_salary_earned": 4233000.0
    }

    user_team_id = save_info.get("current_team_id", 112810)
    club_name = save_info.get("current_team_name", "Madureira")
    manager_name = save_info.get("manager_name", "Beto Junior")

    # 2. Retrospecto Geral de Partidas
    cur.execute("SELECT count(*) FROM matches WHERE save_id = ? AND is_user_match = 1", (save_id,))
    total_matches = cur.fetchone()[0] or 0

    cur.execute("""
        SELECT count(*) FROM matches 
        WHERE save_id = ? AND is_user_match = 1 
          AND ((home_team_id = ? AND home_score > away_score) OR (away_team_id = ? AND away_score > home_score))
    """, (save_id, user_team_id, user_team_id))
    wins = cur.fetchone()[0] or 0

    cur.execute("""
        SELECT count(*) FROM matches 
        WHERE save_id = ? AND is_user_match = 1 AND home_score = away_score
    """, (save_id,))
    draws = cur.fetchone()[0] or 0
    losses = max(0, total_matches - wins - draws)
    win_rate = round((wins / total_matches * 100), 1) if total_matches > 0 else 0.0

    # 3. Sala de Troféus / Títulos
    cur.execute("SELECT season_year, award_type, title, team_name, date_earned FROM manager_awards WHERE save_id = ? ORDER BY id ASC", (save_id,))
    trophies_raw = [dict(r) for r in cur.fetchall()]
    
    # 4. Temporada Ativa
    cur.execute("SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1", (save_id,))
    s_act = cur.fetchone()
    active_season = s_act[0] if s_act else "2030"

    # 5. Tabela do Brasileirão (Top 10 ou Completa)
    cur.execute("""
        SELECT position, team_name, points, played, wins, draws, losses, goals_for, goals_against, goal_diff AS goal_difference
        FROM standings 
        WHERE save_id = ? AND (competition_name LIKE '%Brasileir%' OR competition_name LIKE '%Série A%')
        ORDER BY position ASC
    """, (save_id,))
    standings = [dict(r) for r in cur.fetchall()]

    # 6. Confrontos de Mata-Mata Ativos (Libertadores / Copa do Brasil)
    cur.execute("""
        SELECT competition_name, stage_name, home_team_name, away_team_name, home_score, away_score, 
               is_user_match, aggregate_info
        FROM knockout_stages 
        WHERE save_id = ?
        ORDER BY id DESC LIMIT 12
    """, (save_id,))
    knockouts = [dict(r) for r in cur.fetchall()]

    # 7. Elenco e Estatísticas dos Jogadores (Destaques)
    cur.execute("""
        SELECT player_id, player_name, position, overall_rating, potential, market_value,
               appearances, goals, assists, avg_rating, motms
        FROM player_season_stats 
        WHERE save_id = ? AND (season_year = ? OR season_year = '2030' OR season_year = '2029')
        GROUP BY player_id
        ORDER BY overall_rating DESC
    """, (save_id, active_season))
    squad = [dict(r) for r in cur.fetchall()]

    # Top Artilheiros e Assistências
    top_scorers = sorted([p for p in squad if p.get("goals", 0) > 0], key=lambda x: x.get("goals", 0), reverse=True)[:5]
    top_assisters = sorted([p for p in squad if p.get("assists", 0) > 0], key=lambda x: x.get("assists", 0), reverse=True)[:5]

    # 8. Mídias Sociais / Matérias Salvas (Siga La Pelota / IA)
    cur.execute("""
        SELECT author_name, author_handle, author_avatar, post_type, headline, content, media_url, media_type, created_at, newspaper_data
        FROM social_posts 
        WHERE save_id = ?
        ORDER BY id DESC LIMIT 8
    """, (save_id,))
    social_posts = [dict(r) for r in cur.fetchall()]

    # Trata newspaper_data se for string json
    for p in social_posts:
        if p.get("newspaper_data") and isinstance(p["newspaper_data"], str):
            try:
                p["newspaper_data"] = json.loads(p["newspaper_data"])
            except Exception:
                pass

    conn.close()

    # Monta Payload Completo embutido no HTML
    payload = {
        "generated_at": datetime.datetime.now().strftime("%d/%m/%Y às %H:%M"),
        "club_name": club_name,
        "manager_name": manager_name,
        "active_season": active_season,
        "retrospect": {
            "total_matches": total_matches,
            "wins": wins,
            "draws": draws,
            "losses": losses,
            "win_rate": win_rate
        },
        "trophies": trophies_raw,
        "standings": standings,
        "knockouts": knockouts,
        "squad": squad[:18], # Principais 18 do elenco
        "top_scorers": top_scorers,
        "top_assisters": top_assisters,
        "social_posts": social_posts
    }

    payload_json = json.dumps(payload, ensure_ascii=False)

    html_template = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Modo Carreira | {club_name} - {manager_name} ({active_season})</title>
  
  <!-- Fontes Esportivas & Ícones Lucide -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@500;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Unbounded:wght@700;800;900&display=swap" rel="stylesheet">
  <script src="https://unpkg.com/lucide@latest"></script>

  <style>
    :root {{
      --bg-dark: #07090e;
      --card-bg: rgba(18, 24, 38, 0.75);
      --card-border: rgba(255, 255, 255, 0.08);
      --neon-cyan: #00f2fe;
      --neon-green: #10b981;
      --neon-amber: #f59e0b;
      --neon-red: #ef4444;
      --neon-purple: #8b5cf6;
      --text-main: #f8fafc;
      --text-muted: #94a3b8;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    
    body {{
      background: var(--bg-dark);
      background-image: 
        radial-gradient(circle at 15% 15%, rgba(0, 242, 254, 0.08) 0%, transparent 40%),
        radial-gradient(circle at 85% 85%, rgba(139, 92, 246, 0.08) 0%, transparent 40%),
        radial-gradient(circle at 50% 50%, rgba(16, 185, 129, 0.04) 0%, transparent 60%);
      color: var(--text-main);
      font-family: 'Plus Jakarta Sans', sans-serif;
      min-height: 100vh;
      line-height: 1.5;
      padding-bottom: 5rem;
    }}

    .container {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 1.5rem 1rem;
    }}

    /* HEADER BANNER */
    .hero-banner {{
      background: linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.95) 100%);
      border: 1px solid var(--card-border);
      border-radius: 20px;
      padding: 2rem;
      backdrop-filter: blur(16px);
      box-shadow: 0 20px 40px rgba(0, 0, 0, 0.5), inset 0 1px 1px rgba(255, 255, 255, 0.1);
      margin-bottom: 2rem;
      position: relative;
      overflow: hidden;
    }}

    .hero-banner::after {{
      content: "";
      position: absolute;
      top: -50px; right: -50px;
      width: 250px; height: 250px;
      background: radial-gradient(circle, rgba(0, 242, 254, 0.15) 0%, transparent 70%);
      pointer-events: none;
    }}

    .hero-content {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 1.5rem;
    }}

    .hero-club-info {{
      display: flex;
      align-items: center;
      gap: 1.5rem;
    }}

    .club-crest-box {{
      width: 90px;
      height: 90px;
      background: rgba(255, 255, 255, 0.05);
      border: 2px solid rgba(0, 242, 254, 0.3);
      border-radius: 18px;
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 0 25px rgba(0, 242, 254, 0.2);
    }}

    .club-crest-box img {{
      max-width: 75%;
      max-height: 75%;
      object-fit: contain;
    }}

    .hero-titles h1 {{
      font-family: 'Unbounded', sans-serif;
      font-size: 2.1rem;
      font-weight: 900;
      letter-spacing: -0.5px;
      background: linear-gradient(to right, #ffffff, #cbd5e1);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }}

    .hero-titles p {{
      color: var(--neon-cyan);
      font-weight: 700;
      font-size: 1rem;
      display: flex;
      align-items: center;
      gap: 0.5rem;
    }}

    .hero-stats-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 1rem;
      background: rgba(0, 0, 0, 0.3);
      padding: 1rem 1.5rem;
      border-radius: 14px;
      border: 1px solid rgba(255, 255, 255, 0.05);
    }}

    .stat-mini {{
      text-align: center;
    }}

    .stat-mini .stat-val {{
      font-family: 'Chakra Petch', sans-serif;
      font-size: 1.6rem;
      font-weight: 800;
      color: #fff;
      display: block;
    }}

    .stat-mini .stat-lbl {{
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--text-muted);
      font-weight: 700;
    }}

    /* NAV TABS */
    .tabs-nav {{
      display: flex;
      gap: 0.75rem;
      margin-bottom: 1.75rem;
      overflow-x: auto;
      padding-bottom: 0.5rem;
    }}

    .tab-btn {{
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--card-border);
      color: var(--text-muted);
      padding: 0.65rem 1.25rem;
      border-radius: 10px;
      font-weight: 700;
      font-size: 0.88rem;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 0.5rem;
      transition: all 0.2s ease;
      white-space: nowrap;
    }}

    .tab-btn:hover, .tab-btn.active {{
      background: rgba(0, 242, 254, 0.15);
      color: var(--neon-cyan);
      border-color: rgba(0, 242, 254, 0.4);
      box-shadow: 0 4px 15px rgba(0, 242, 254, 0.15);
    }}

    /* SECTIONS */
    .tab-content {{ display: none; }}
    .tab-content.active {{ display: block; }}

    .grid-2col {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1.5rem;
    }}

    .glass-card {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 16px;
      padding: 1.5rem;
      backdrop-filter: blur(12px);
    }}

    .glass-card h3 {{
      font-family: 'Unbounded', sans-serif;
      font-size: 1.05rem;
      font-weight: 800;
      margin-bottom: 1.25rem;
      display: flex;
      align-items: center;
      gap: 0.6rem;
      color: #fff;
    }}

    /* TROPHY SHELF */
    .trophy-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: 1rem;
    }}

    .trophy-badge {{
      background: linear-gradient(145deg, rgba(245, 158, 11, 0.1) 0%, rgba(0, 0, 0, 0.3) 100%);
      border: 1px solid rgba(245, 158, 11, 0.25);
      border-radius: 12px;
      padding: 1rem;
      display: flex;
      align-items: center;
      gap: 0.85rem;
    }}

    .trophy-icon-box {{
      width: 44px;
      height: 44px;
      background: rgba(245, 158, 11, 0.2);
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--neon-amber);
      font-size: 1.3rem;
      flex-shrink: 0;
    }}

    .trophy-info h4 {{
      font-size: 0.9rem;
      font-weight: 800;
      color: #fef08a;
      line-height: 1.2;
    }}

    .trophy-info span {{
      font-size: 0.75rem;
      color: var(--text-muted);
      font-weight: 600;
    }}

    /* STANDINGS TABLE */
    .standings-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.82rem;
    }}

    .standings-table th {{
      text-align: left;
      padding: 0.6rem 0.5rem;
      color: var(--text-muted);
      font-size: 0.72rem;
      text-transform: uppercase;
      font-weight: 700;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }}

    .standings-table td {{
      padding: 0.65rem 0.5rem;
      border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    }}

    .standings-table tr.user-row {{
      background: rgba(0, 242, 254, 0.12);
      font-weight: 800;
      color: var(--neon-cyan);
    }}

    .standings-table tr.user-row td {{
      border-color: rgba(0, 242, 254, 0.3);
    }}

    /* SQUAD CARDS */
    .squad-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: 1rem;
    }}

    .player-card {{
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 1rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .player-left {{
      display: flex;
      align-items: center;
      gap: 0.75rem;
    }}

    .pos-pill {{
      padding: 0.2rem 0.5rem;
      border-radius: 6px;
      font-weight: 800;
      font-size: 0.72rem;
      background: rgba(0, 242, 254, 0.15);
      color: var(--neon-cyan);
    }}

    .player-name {{
      font-weight: 700;
      font-size: 0.9rem;
      color: #fff;
    }}

    .player-stats-mini {{
      font-size: 0.74rem;
      color: var(--text-muted);
    }}

    .player-ovr {{
      font-family: 'Chakra Petch', sans-serif;
      font-size: 1.35rem;
      font-weight: 800;
      color: #38bdf8;
      background: rgba(56, 189, 248, 0.1);
      padding: 0.2rem 0.6rem;
      border-radius: 8px;
      border: 1px solid rgba(56, 189, 248, 0.25);
    }}

    /* SOCIAL POSTS CARDS */
    .social-feed-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
      gap: 1.25rem;
    }}

    .social-card {{
      background: rgba(15, 23, 42, 0.6);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      padding: 1.25rem;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}

    .social-author {{
      display: flex;
      align-items: center;
      gap: 0.75rem;
      margin-bottom: 0.75rem;
    }}

    .social-avatar {{
      width: 40px;
      height: 40px;
      border-radius: 50%;
      border: 1px solid rgba(255, 255, 255, 0.1);
      object-fit: cover;
    }}

    .social-headline {{
      font-weight: 800;
      font-size: 0.95rem;
      color: #fff;
      margin-bottom: 0.5rem;
    }}

    .social-body {{
      font-size: 0.82rem;
      color: #cbd5e1;
      line-height: 1.45;
      margin-bottom: 0.75rem;
    }}

    .share-badge {{
      background: rgba(16, 185, 129, 0.15);
      border: 1px solid rgba(16, 185, 129, 0.3);
      color: #34d399;
      font-size: 0.7rem;
      padding: 0.2rem 0.5rem;
      border-radius: 4px;
      font-weight: 700;
      align-self: flex-start;
    }}

    @media (max-width: 768px) {{
      .grid-2col {{ grid-template-columns: 1fr; }}
      .hero-stats-grid {{ grid-template-columns: repeat(2, 1fr); }}
      .hero-titles h1 {{ font-size: 1.6rem; }}
      .hero-content {{ flex-direction: column; align-items: flex-start; }}
    }}
  </style>
</head>
<body>

  <div class="container">
    
    <!-- BANNER PRINCIPAL DO CLUBE E TREINADOR -->
    <header class="hero-banner">
      <div class="hero-content">
        <div class="hero-club-info">
          <div class="club-crest-box">
            <i data-lucide="shield" style="width: 46px; height: 46px; color: var(--neon-cyan);"></i>
          </div>
          <div class="hero-titles">
            <h1 id="uiClubName">{club_name}</h1>
            <p><i data-lucide="user-check" style="width: 18px; height: 18px;"></i> Treinador: <span style="color: #fff;">{manager_name}</span> &bull; Temp. {active_season}</p>
          </div>
        </div>

        <div class="hero-stats-grid">
          <div class="stat-mini">
            <span class="stat-val">{total_matches}</span>
            <span class="stat-lbl">Jogos Oficiais</span>
          </div>
          <div class="stat-mini">
            <span class="stat-val" style="color: var(--neon-green);">{wins}</span>
            <span class="stat-lbl">Vitórias</span>
          </div>
          <div class="stat-mini">
            <span class="stat-val" style="color: var(--neon-amber);">{draws}</span>
            <span class="stat-lbl">Empates</span>
          </div>
          <div class="stat-mini">
            <span class="stat-val" style="color: var(--neon-cyan);">{win_rate}%</span>
            <span class="stat-lbl">Aproveitamento</span>
          </div>
        </div>
      </div>
    </header>

    <!-- ABAS INTERATIVAS -->
    <nav class="tabs-nav">
      <button class="tab-btn active" onclick="switchTab('resumo')"><i data-lucide="layout-dashboard"></i> Visão Geral</button>
      <button class="tab-btn" onclick="switchTab('tabela')"><i data-lucide="trophy"></i> Tabela & Classificação</button>
      <button class="tab-btn" onclick="switchTab('elenco')"><i data-lucide="users"></i> Elenco & Destaques</button>
      <button class="tab-btn" onclick="switchTab('trofeus')"><i data-lucide="award"></i> Sala de Troféus ({len(trophies_raw)})</button>
      <button class="tab-btn" onclick="switchTab('imprensa')"><i data-lucide="newspaper"></i> Notícias & Mídia</button>
    </nav>

    <!-- ABA 1: VISÃO GERAL -->
    <section id="tab-resumo" class="tab-content active">
      <div class="grid-2col">
        
        <!-- Momento no Brasileirão -->
        <div class="glass-card">
          <h3><i data-lucide="trending-up" style="color: var(--neon-cyan);"></i> Campanha na Liga</h3>
          <table class="standings-table">
            <thead>
              <tr>
                <th>Pos</th>
                <th>Clube</th>
                <th style="text-align: right;">Pts</th>
                <th style="text-align: right;">J</th>
                <th style="text-align: right;">V</th>
                <th style="text-align: right;">SG</th>
              </tr>
            </thead>
            <tbody id="resumoStandingsBody">
              <!-- Renderizado via JS -->
            </tbody>
          </table>
        </div>

        <!-- Sala de Troféus Rápida -->
        <div class="glass-card">
          <h3><i data-lucide="award" style="color: var(--neon-amber);"></i> Principais Conquistas</h3>
          <div class="trophy-grid" id="resumoTrophiesGrid">
            <!-- Renderizado via JS -->
          </div>
        </div>

      </div>
    </section>

    <!-- ABA 2: TABELAS & MATA-MATA -->
    <section id="tab-tabela" class="tab-content">
      <div class="grid-2col">
        <div class="glass-card">
          <h3><i data-lucide="list-ordered" style="color: var(--neon-cyan);"></i> Classificação Completa</h3>
          <table class="standings-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Equipe</th>
                <th style="text-align: right;">P</th>
                <th style="text-align: right;">J</th>
                <th style="text-align: right;">V</th>
                <th style="text-align: right;">E</th>
                <th style="text-align: right;">D</th>
                <th style="text-align: right;">SG</th>
              </tr>
            </thead>
            <tbody id="fullStandingsBody"></tbody>
          </table>
        </div>

        <div class="glass-card">
          <h3><i data-lucide="swords" style="color: var(--neon-red);"></i> Mata-Mata Ativo (Copas)</h3>
          <div id="knockoutsList" style="display: flex; flex-direction: column; gap: 0.75rem;"></div>
        </div>
      </div>
    </section>

    <!-- ABA 3: ELENCO & CRAQUES -->
    <section id="tab-elenco" class="tab-content">
      <div class="glass-card" style="margin-bottom: 1.5rem;">
        <h3><i data-lucide="flame" style="color: var(--neon-amber);"></i> Artilheiros da Equipe</h3>
        <div class="grid-2col" id="topScorersArea"></div>
      </div>

      <div class="glass-card">
        <h3><i data-lucide="shield-check" style="color: var(--neon-green);"></i> Elenco Principal</h3>
        <div class="squad-grid" id="fullSquadGrid"></div>
      </div>
    </section>

    <!-- ABA 4: SALA DE TROFÉUS COMPLETA -->
    <section id="tab-trofeus" class="tab-content">
      <div class="glass-card">
        <h3><i data-lucide="award" style="color: var(--neon-amber);"></i> Galeria de Glórias da Carreira</h3>
        <div class="trophy-grid" id="fullTrophyGrid"></div>
      </div>
    </section>

    <!-- ABA 5: IMPRENSA & MÍDIAS -->
    <section id="tab-imprensa" class="tab-content">
      <div class="glass-card">
        <h3><i data-lucide="newspaper" style="color: var(--neon-cyan);"></i> Matérias Esportivas & Capas</h3>
        <div class="social-feed-grid" id="socialFeedGrid"></div>
      </div>
    </section>

    <footer style="text-align: center; margin-top: 3rem; color: var(--text-muted); font-size: 0.78rem;">
      Gerado automaticamente pelo <strong>Imersão Modo Carreira (EA FC)</strong> em {datetime.datetime.now().strftime("%d/%m/%Y às %H:%M")}.<br>
      Compartilhado por <strong>{manager_name}</strong> com seus amigos.
    </footer>

  </div>

  <!-- DADOS EMBUTIDOS NA PÁGINA (SEM DEPENDÊNCIA DE SERVIDOR EXTERNO) -->
  <script>
    const CAREER_DATA = {payload_json};

    function switchTab(tabId) {{
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
      
      const targetBtn = Array.from(document.querySelectorAll('.tab-btn')).find(b => b.getAttribute('onclick').includes(tabId));
      if (targetBtn) targetBtn.classList.add('active');

      const targetContent = document.getElementById('tab-' + tabId);
      if (targetContent) targetContent.classList.add('active');
      if (window.lucide) lucide.createIcons();
    }}

    document.addEventListener("DOMContentLoaded", () => {{
      renderStandings();
      renderTrophies();
      renderSquad();
      renderSocial();
      renderKnockouts();
      if (window.lucide) lucide.createIcons();
    }});

    function renderStandings() {{
      const rBody = document.getElementById("resumoStandingsBody");
      const fBody = document.getElementById("fullStandingsBody");
      if (!rBody || !fBody) return;

      const userClub = (CAREER_DATA.club_name || "").toLowerCase();
      
      const rows = CAREER_DATA.standings || [];
      rBody.innerHTML = rows.slice(0, 6).map(r => {{
        const isMe = (r.team_name || "").toLowerCase().includes(userClub);
        return `
          <tr class="${{isMe ? 'user-row' : ''}}">
            <td><strong>${{r.position}}º</strong></td>
            <td>${{r.team_name}}</td>
            <td style="text-align: right;"><strong>${{r.points}}</strong></td>
            <td style="text-align: right;">${{r.played}}</td>
            <td style="text-align: right; color: var(--neon-green);">${{r.wins}}</td>
            <td style="text-align: right;">${{r.goal_difference > 0 ? '+' : ''}}${{r.goal_difference}}</td>
          </tr>
        `;
      }}).join('');

      fBody.innerHTML = rows.map(r => {{
        const isMe = (r.team_name || "").toLowerCase().includes(userClub);
        return `
          <tr class="${{isMe ? 'user-row' : ''}}">
            <td><strong>${{r.position}}º</strong></td>
            <td>${{r.team_name}}</td>
            <td style="text-align: right;"><strong>${{r.points}}</strong></td>
            <td style="text-align: right;">${{r.played}}</td>
            <td style="text-align: right; color: var(--neon-green);">${{r.wins}}</td>
            <td style="text-align: right; color: var(--neon-amber);">${{r.draws}}</td>
            <td style="text-align: right; color: var(--neon-red);">${{r.losses}}</td>
            <td style="text-align: right;">${{r.goal_difference > 0 ? '+' : ''}}${{r.goal_difference}}</td>
          </tr>
        `;
      }}).join('');
    }}

    function renderTrophies() {{
      const rGrid = document.getElementById("resumoTrophiesGrid");
      const fGrid = document.getElementById("fullTrophyGrid");
      const trophies = CAREER_DATA.trophies || [];

      const buildHtml = (list) => list.map(t => `
        <div class="trophy-badge">
          <div class="trophy-icon-box"><i data-lucide="trophy"></i></div>
          <div class="trophy-info">
            <h4>${{t.title || 'Campeão'}}</h4>
            <span>${{t.competition_name || 'Competição Oficial'}} &bull; ${{t.season_year || ''}}</span>
          </div>
        </div>
      `).join('');

      if (rGrid) rGrid.innerHTML = buildHtml(trophies.slice(0, 4));
      if (fGrid) fGrid.innerHTML = buildHtml(trophies);
    }}

    function renderSquad() {{
      const sGrid = document.getElementById("fullSquadGrid");
      const scArea = document.getElementById("topScorersArea");
      const squad = CAREER_DATA.squad || [];

      if (sGrid) {{
        sGrid.innerHTML = squad.map(p => `
          <div class="player-card">
            <div class="player-left">
              <span class="pos-pill">${{p.position || 'MC'}}</span>
              <div>
                <div class="player-name">${{p.player_name}}</div>
                <div class="player-stats-mini">${{p.appearances || 0}}J &bull; ${{p.goals || 0}} Gols &bull; ${{p.assists || 0}} Ast</div>
              </div>
            </div>
            <div class="player-ovr">${{p.overall_rating || 75}}</div>
          </div>
        `).join('');
      }}

      if (scArea) {{
        const topSc = (CAREER_DATA.top_scorers || []).slice(0, 4);
        scArea.innerHTML = topSc.map(p => `
          <div style="background: rgba(0,0,0,0.25); padding: 0.75rem 1rem; border-radius: 10px; display: flex; justify-content: space-between; align-items: center; border: 1px solid rgba(255,255,255,0.05);">
            <div>
              <strong style="color: #fff; font-size: 0.95rem;">${{p.player_name}}</strong>
              <div style="font-size: 0.75rem; color: var(--text-muted);">${{p.position}} &bull; ${{p.appearances}} partidas disputadas</div>
            </div>
            <div style="text-align: right;">
              <span style="font-family: 'Chakra Petch', sans-serif; font-size: 1.4rem; font-weight: 800; color: var(--neon-amber);">${{p.goals}}</span>
              <span style="font-size: 0.72rem; display: block; color: var(--text-muted); text-transform: uppercase;">Gols</span>
            </div>
          </div>
        `).join('');
      }}
    }}

    function renderKnockouts() {{
      const koList = document.getElementById("knockoutsList");
      if (!koList) return;
      const kos = CAREER_DATA.knockouts || [];
      if (kos.length === 0) {{
        koList.innerHTML = `<p style="color: var(--text-muted); font-size: 0.85rem;">Nenhum mata-mata ativo no momento.</p>`;
        return;
      }}
      koList.innerHTML = kos.map(k => `
        <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.06); border-radius: 10px; padding: 0.75rem 1rem;">
          <div style="font-size: 0.72rem; color: var(--neon-cyan); font-weight: 800; text-transform: uppercase; margin-bottom: 0.35rem;">
            ${{k.competition_name}} &bull; ${{k.stage_name}}
          </div>
          <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.88rem; font-weight: 700;">
            <span>${{k.home_team_name}}</span>
            <span style="color: var(--neon-amber);">${{k.home_score}} x ${{k.away_score}}</span>
            <span>${{k.away_team_name}}</span>
          </div>
          ${{k.aggregate_info ? `<div style="text-align: center; font-size: 0.72rem; color: var(--text-muted); margin-top: 0.25rem;">${{k.aggregate_info}}</div>` : ''}}
        </div>
      `).join('');
    }}

    function renderSocial() {{
      const sGrid = document.getElementById("socialFeedGrid");
      if (!sGrid) return;
      const posts = CAREER_DATA.social_posts || [];
      sGrid.innerHTML = posts.map(p => `
        <div class="social-card">
          <div>
            <div class="social-author">
              <div style="width: 36px; height: 36px; border-radius: 50%; background: #1e293b; display: flex; align-items: center; justify-content: center; font-weight: 800; color: var(--neon-cyan); border: 1px solid rgba(0,242,254,0.3);">
                ${{(p.author_name || 'IA')[0]}}
              </div>
              <div>
                <strong style="color: #fff; font-size: 0.85rem; display: block;">${{p.author_name || 'Imprensa Esportiva'}}</strong>
                <span style="color: var(--text-muted); font-size: 0.72rem;">${{p.author_handle || '@futebol'}}</span>
              </div>
            </div>
            ${{p.headline ? `<div class="social-headline">${{p.headline}}</div>` : ''}}
            <div class="social-body">${{p.content || ''}}</div>
          </div>
          <div class="share-badge"><i data-lucide="check" style="width: 11px; height: 11px; vertical-align: middle;"></i> Siga La Pelota</div>
        </div>
      `).join('');
    }}
  </script>
</body>
</html>
"""

    if not output_path:
        output_path = os.path.join(os.path.dirname(__file__), "carreira_publica_teste.html")
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_template)
    
    return output_path

if __name__ == "__main__":
    out = generate_public_career_html()
    print(f"Página gerada com sucesso em: {out}")
