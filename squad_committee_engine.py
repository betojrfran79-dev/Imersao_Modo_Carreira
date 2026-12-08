import sqlite3
import os
import json
import csv
import datetime
import math
import database

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "career_vault.db")

def get_db():
    return database.get_db()

def get_squad_audit_report(save_id="carreira_ativa", season_year=None):
    """
    Gera o relatório completo do Comitê de Gestão de Elenco & Conselho Diretor.
    Avalia o próprio Manager (desempenho vs expectativas) e classifica todos os atletas
    na Squad Matrix (4 quadrantes) com critérios calibrados de notas, minutagem e salários relativos.
    """
    conn = get_db()
    cur = conn.cursor()

    # 1. Obter informações do save e clube atual
    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    save_info = dict(s_row) if s_row else {
        "id": save_id, "name": "Minha Carreira", "manager_name": "Técnico",
        "current_team_id": 0, "current_team_name": "Seu Clube"
    }

    user_team_id = save_info.get("current_team_id") or 0
    user_team_name = save_info.get("current_team_name") or "Seu Clube"
    manager_name = save_info.get("manager_name") or "Treinador"

    # Descobrir todas as temporadas da carreira para saber se estamos na 1ª temporada
    cur.execute("""
        SELECT DISTINCT season_year FROM (
            SELECT season_year FROM season_competitions WHERE save_id = ?
            UNION
            SELECT season_year FROM finances WHERE save_id = ?
            UNION
            SELECT season_year FROM matches WHERE save_id = ?
        ) WHERE season_year IS NOT NULL AND season_year != '' AND season_year != '57053'
        ORDER BY CAST(season_year AS INTEGER) ASC
    """, (save_id, save_id, save_id))
    career_seasons_list = [str(r[0]) for r in cur.fetchall() if str(r[0]).isdigit()]
    is_first_season = (len(career_seasons_list) <= 1)

    if not season_year:
        try:
            c_yr_init, c_dt_init = database.get_active_career_context(save_id)
            if c_dt_init and c_dt_init.year >= 2025:
                season_year = str(c_dt_init.year)
        except Exception:
            pass
    if not season_year:
        if career_seasons_list:
            season_year = career_seasons_list[-1]
        else:
            cur.execute("""
            SELECT MAX(season_year) FROM matches 
            WHERE save_id = ? AND season_year NOT IN ('57053')
            """, (save_id,))
            m_row = cur.fetchone()
            season_year = m_row[0] if m_row and m_row[0] else "2030"

    # 2. Carregar estatísticas do elenco na temporada (Geral)
    cur.execute("""
    SELECT * FROM player_season_stats
    WHERE save_id = ? AND season_year = ? AND competition_name = 'Geral'
    ORDER BY appearances DESC, avg_rating DESC
    """, (save_id, season_year))
    players_stats = [dict(r) for r in cur.fetchall()]

    # Se não houver estatísticas com filtro 'Geral', buscar agregando
    if not players_stats:
        cur.execute("""
        SELECT 
            player_id, player_name, position, overall_rating, potential, 
            MAX(market_value) as market_value, MAX(weekly_wage) as weekly_wage,
            SUM(appearances) as appearances, SUM(goals) as goals, SUM(assists) as assists,
            AVG(avg_rating) as avg_rating, SUM(motms) as motms,
            SUM(yellow_cards) as yellow_cards, SUM(red_cards) as red_cards,
            SUM(clean_sheets) as clean_sheets, SUM(goals_conceded) as goals_conceded, SUM(saves) as saves
        FROM player_season_stats
        WHERE save_id = ? AND season_year = ?
        GROUP BY player_id
        ORDER BY appearances DESC, avg_rating DESC
        """, (save_id, season_year))
        players_stats = [dict(r) for r in cur.fetchall()]

    # Remover atletas já vendidos ou emprestados para fora do clube (última movimentação = saída)
    try:
        cur.execute("""
            SELECT player_id, from_team_id, to_team_id, transfer_type
            FROM transfers
            WHERE save_id = ? AND (from_team_id = ? OR to_team_id = ?)
            ORDER BY id ASC
        """, (save_id, user_team_id, user_team_id))
        last_moves = {}
        for tr in cur.fetchall():
            if tr["player_id"]:
                last_moves[int(tr["player_id"])] = dict(tr)
        departed_ids = {
            pid for pid, mv in last_moves.items()
            if mv.get("from_team_id") == user_team_id
            and mv.get("to_team_id") != user_team_id
            and str(mv.get("transfer_type") or "").upper() in ("SALE", "LOAN_OUT")
        }
        if departed_ids:
            players_stats = [p for p in players_stats if int(p.get("player_id") or 0) not in departed_ids]
    except Exception:
        pass

    # 3. Cruzar com idades e contratos reais de jogadores_contratos.csv ou DADOS_CARREIRA.json
    player_extra = {}
    csv_path = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Desktop", "Imersao_Modo_Carreira", "jogadores_contratos.csv")
    if not os.path.exists(csv_path):
        csv_path = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Desktop", "jogadores_contratos.csv")
    if not os.path.exists(csv_path):
        csv_path = os.path.join(BASE_DIR, "jogadores_contratos.csv")

    if os.path.exists(csv_path):
        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f, delimiter=";")
                for row in reader:
                    pid = int(row.get("PlayerID") or 0)
                    if pid:
                        player_extra[pid] = {
                            "age": int(row.get("Age") or 25),
                            "contract_until": row.get("ContractValidUntil") or "2031",
                            "market_value": float(row.get("MarketValue") or 0),
                            "wage": float(row.get("WeeklyWage") or 0),
                            "club_id": int(row.get("ClubID") or 0)
                        }
        except Exception:
            pass

    # Fallback para DADOS_CARREIRA.json se necessário
    if not player_extra:
        json_path = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Desktop", "Imersao_Modo_Carreira", "DADOS_CARREIRA.json")
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    dj = json.load(f)
                    p_contracts = dj.get("player_contracts", {})
                    for p_str, c_data in p_contracts.items():
                        try:
                            pid = int(p_str)
                            player_extra[pid] = {
                                "age": 25,
                                "contract_until": str(c_data.get("contract_date", "2031"))[:4],
                                "market_value": 0,
                                "wage": float(c_data.get("wage") or 0)
                            }
                        except Exception:
                            pass
            except Exception:
                pass

    import fcm_resolver

    # 4. Análise Salarial Relativa EXCLUSIVA do Elenco do Clube
    club_wages = []
    top_wage_player = ""
    max_wage = 0.0
    for p in players_stats:
        pid = int(p.get("player_id") or 0)
        ex = player_extra.get(pid, {})
        # Só usa o salário do CSV se for o mesmo clube (ou se o CSV não informar ClubID)
        ex_club = ex.get("club_id", 0)
        ex_wage = float(ex.get("wage") or 0) if (not ex_club or ex_club == user_team_id) else 0.0
        w = max(float(p.get("weekly_wage") or 0), ex_wage)
        if w > 0:
            club_wages.append(w)
            if w > max_wage:
                max_wage = w
                top_wage_player = p.get("player_name") or ""

    if not club_wages:
        max_wage = 15000.0
        avg_wage = 7000.0
        total_weekly_wage = 0.0
    else:
        avg_wage = sum(club_wages) / len(club_wages)
        total_weekly_wage = sum(club_wages)

    top_wage_threshold = avg_wage * 1.3  # Top folha (acima de ~30% da média)
    low_wage_threshold = avg_wage * 0.5  # Salário inicial / baixo

    # Buscar orçamento real em finances (se existir)
    cur.execute("""
    SELECT transfer_budget, wage_budget, club_valuation
    FROM finances
    WHERE save_id = ? AND season_year = ? AND (team_id = ? OR team_id > 0)
    ORDER BY (team_id = ?) DESC, id DESC LIMIT 1
    """, (save_id, season_year, user_team_id, user_team_id))
    fin_row = cur.fetchone()
    transfer_budget = float(fin_row["transfer_budget"] or 0) if fin_row else 0.0
    wage_budget = float(fin_row["wage_budget"] or 0) if fin_row else 0.0

    # 5. Avaliação de Desempenho do Próprio Manager
    # Usar classificação reconciliada da Liga Nacional ativa (Série A / B / C / D ou Liga Principal)
    user_standings = None
    active_league_name = ""
    try:
        st_data = database.get_current_standings(save_id, season_year)
        comps = st_data.get("competitions", {}) if isinstance(st_data, dict) else {}
        # Prioridade 1: Brasileirão (Série A / B / C / D)
        for cname, rows in comps.items():
            if "brasileir" in cname.lower() or "série " in cname.lower() or "serie " in cname.lower():
                for r in rows:
                    if r.get("is_user_team") or r.get("team_id") == user_team_id:
                        user_standings = r
                        active_league_name = cname
                        break
                if user_standings:
                    break
        # Prioridade 2: qualquer liga com mais de 8 clubes onde o usuário está (ex.: ligas europeias)
        if not user_standings:
            for cname, rows in comps.items():
                if len(rows) >= 8 and not any(k in cname.lower() for k in ["copa", "libertadores", "sul-americana", "campeonato "]):
                    for r in rows:
                        if r.get("is_user_team") or r.get("team_id") == user_team_id:
                            user_standings = r
                            active_league_name = cname
                            break
                    if user_standings:
                        break
    except Exception:
        user_standings = None

    if not user_standings:
        cur.execute("""
        SELECT competition_name, position, played, wins, draws, losses, points, goal_diff 
        FROM standings
        WHERE save_id = ? AND season_year = ? AND (competition_name LIKE '%Brasileir%' OR competition_name LIKE '%Série%' OR competition_name LIKE '%Serie%')
          AND (is_user_team = 1 OR team_id = ?)
        LIMIT 1
        """, (save_id, season_year, user_team_id))
        st_row = cur.fetchone()
        if st_row:
            user_standings = dict(st_row)
            active_league_name = str(user_standings.get("competition_name") or "")
        else:
            user_standings = {
                "position": 0, "played": 0, "wins": 0, "draws": 0, "losses": 0, "points": 0, "goal_diff": 0
            }

    if not active_league_name:
        active_league_name = str(save_info.get("league_name") or "Liga Nacional")

    cur_pos = int(user_standings.get("position") or 0)
    cur_played = int(user_standings.get("played") or 0)
    cur_pts = int(user_standings.get("points") or 0)
    cur_wins = int(user_standings.get("wins") or 0)
    cur_draws = int(user_standings.get("draws") or 0)
    cur_losses = int(user_standings.get("losses") or 0)

    current_date_str = str(save_info.get("current_date") or "")
    cur_month = 0
    try:
        # Prioridade máxima para a data extraída do calendário do jogo (DADOS_CARREIRA.json)
        c_yr, c_dt = database.get_active_career_context(save_id)
        if c_dt:
            cur_month = c_dt.month
            current_date_str = f"{c_dt.day:02d}/{c_dt.month:02d}/{c_dt.year}"
    except Exception:
        pass

    if not cur_month and current_date_str:
        try:
            if "/" in current_date_str:
                parts = current_date_str.split("/")
                cur_month = int(parts[1])
            elif "-" in current_date_str:
                parts = current_date_str.split("-")
                cur_month = int(parts[1]) if len(parts[0]) == 4 else int(parts[1])
        except Exception:
            cur_month = 0

    # Janelas Oficiais de Reunião de Planejamento & Avaliação da Diretoria (seguindo o calendário real do app):
    # - 1ª Temporada: Janeiro (mês 1) — Planejamento Inicial
    # - Anos seguintes: Dezembro (mês 12) — Fim de Temporada / Planejamento do Próximo Ano
    #   (e Janeiro na virada de ano enquanto o Brasileirão do novo ano ainda está em pré-temporada / 0 jogos)
    # - Meio de Temporada (todos os anos): Julho e Agosto (meses 7 e 8) — Avaliação de Desempenho & 2ª Parcela do Patrocínio
    if is_first_season and cur_month == 1:
        meeting_period = f"Reunião de Planejamento — Início da Carreira (Janeiro/{season_year})"
        meeting_trigger_active = True
    elif cur_month == 12:
        meeting_period = f"Reunião de Planejamento & Fim de Temporada (Dezembro/{season_year})"
        meeting_trigger_active = True
    elif cur_month == 1 and cur_played == 0:
        meeting_period = f"Reunião de Planejamento & Pré-Temporada (Janeiro/{season_year})"
        meeting_trigger_active = True
    elif cur_month in (7, 8):
        mes_txt = "Agosto" if cur_month == 8 else "Julho"
        meeting_period = f"Reunião de Meio de Temporada ({mes_txt}/{season_year} • Avaliação & 2ª Parcela)"
        meeting_trigger_active = True
    else:
        prox_janela = "Julho/Agosto (Meio de Temporada)" if cur_month < 7 else "Dezembro (Fim de Temporada)"
        meeting_period = f"Acompanhamento Contínuo ({current_date_str or season_year} • Próxima: {prox_janela})"
        meeting_trigger_active = False

    # 1.1 Consultar histórico CUMULATIVO completo de glórias e títulos (Memória Contínua — NUNCA zera a cada ano)
    prev_year = str(int(season_year) - 1) if season_year and str(season_year).isdigit() else "2029"
    next_year = str(int(season_year) + 1) if season_year and str(season_year).isdigit() else "2031"
    cur.execute("""
    SELECT season_year, award_type, title, team_name FROM manager_awards 
    WHERE save_id = ? AND (team_name LIKE ? OR ? LIKE '%' || team_name || '%')
    ORDER BY CAST(season_year AS INTEGER) ASC, id ASC
    """, (save_id, f"%{user_team_name[:6]}%", user_team_name))
    awards_rows = [dict(r) for r in cur.fetchall()]

    # Complementar com season_competitions do ano vigente caso algum título ainda não tenha sido duplicado em manager_awards
    cur.execute("""
    SELECT season_year, competition_name, final_position, games_played, wins, draws, losses
    FROM season_competitions
    WHERE save_id = ?
    ORDER BY CAST(season_year AS INTEGER) ASC, id ASC
    """, (save_id,))
    all_season_comps = [dict(r) for r in cur.fetchall()]

    def _clean_trophy_name(raw_t):
        t = str(raw_t or "").strip()
        for pref in ("Campeão da ", "Campeão do ", "Campeão de ", "Campeão "):
            if t.lower().startswith(pref.lower()):
                return t[len(pref):].strip()
        return t

    curr_year_titles = []
    seen_curr = set()
    for r in awards_rows:
        if str(r["season_year"]) == str(season_year):
            cn = _clean_trophy_name(r["title"])
            if cn.lower() not in seen_curr:
                seen_curr.add(cn.lower())
                curr_year_titles.append(cn)
    for sc in all_season_comps:
        if str(sc["season_year"]) == str(season_year) and "campe" in str(sc.get("final_position") or "").lower():
            cn = _clean_trophy_name(sc["competition_name"])
            if cn.lower() not in seen_curr:
                seen_curr.add(cn.lower())
                curr_year_titles.append(cn)

    prev_year_titles = [_clean_trophy_name(r["title"]) for r in awards_rows if str(r["season_year"]) == prev_year]
    all_titles_records = [
        {"year": str(r["season_year"]), "name": _clean_trophy_name(r["title"])}
        for r in awards_rows
    ]
    total_career_trophies = len(all_titles_records)
    first_career_year = career_seasons_list[0] if career_seasons_list else str(season_year)

    won_libertadores_curr = any("libertadores" in t.lower() for t in curr_year_titles)
    won_intercontinental_curr = any("intercontinental" in t.lower() or "mundial" in t.lower() for t in curr_year_titles)
    won_copa_br_curr = any("copa do brasil" in t.lower() for t in curr_year_titles)
    won_serie_a_curr = any("série a" in t.lower() or "serie a" in t.lower() for t in curr_year_titles)
    won_national_league_curr = any(
        any(k in t.lower() for k in ["brasileir", "série a", "série b", "série c", "série d", "serie a", "serie b", "serie c", "serie d", "premier league", "la liga", "bundesliga", "ligue 1"])
        for t in curr_year_titles
    )
    won_continental_curr = any(
        any(k in t.lower() for k in ["libertadores", "sul-americana", "intercontinental", "mundial", "champions", "europa league"])
        for t in curr_year_titles
    )
    won_continental_ever = any(
        any(k in r["name"].lower() for k in ["libertadores", "sul-americana", "intercontinental", "mundial", "champions", "europa league"])
        for r in all_titles_records
    )

    def _classify_trophy_weight(tname):
        tl = str(tname or "").lower()
        if any(k in tl for k in ["libertadores", "intercontinental", "mundial", "champions"]):
            return 0.90, "continental"
        if any(k in tl for k in ["sul-americana", "europa league"]):
            return 0.75, "continental"
        if any(k in tl for k in ["copa do brasil", "brasileir", "série a", "série b", "série c", "série d", "serie a", "serie b", "serie c", "serie d", "premier league", "la liga"]):
            return 0.70, "national"
        return 0.35, "state"

    major_career_trophies = sum(1 for r in all_titles_records if _classify_trophy_weight(r["name"])[1] in ("continental", "national"))

    league_low = active_league_name.lower()
    is_serie_c_or_d = ("série c" in league_low or "serie c" in league_low or "série d" in league_low or "serie d" in league_low)
    is_serie_b = ("série b" in league_low or "serie b" in league_low)
    is_lower_division = (is_serie_c_or_d or is_serie_b)
    expected_league_games = 19 if is_serie_c_or_d else 38

    was_champion_league_prev = any(
        any(k in t.lower() for k in ["brasileir", "série a", "série b", "série c", "série d", "serie a", "serie b", "serie c", "serie d"])
        for t in prev_year_titles
    )
    is_defending_champion = was_champion_league_prev or won_national_league_curr
    is_end_of_season = (
        cur_month == 12
        or (cur_played >= expected_league_games and (cur_month >= 10 or expected_league_games >= 38))
        or won_national_league_curr
    )
    is_preseason_new_year = (not is_first_season and cur_month == 1 and cur_played == 0)
    is_mid_season = (cur_month in (7, 8))
    is_career_start = (is_first_season and cur_month == 1)

    # 5.1 Memória Persistente da Nota da Diretoria entre Temporadas (NUNCA zera na virada do ano!)
    prev_closing_score = None
    try:
        cur.execute("""
        CREATE TABLE IF NOT EXISTS manager_board_history (
            save_id TEXT NOT NULL,
            season_year TEXT NOT NULL,
            closing_score REAL NOT NULL,
            objectives_met INTEGER DEFAULT 0,
            league_name TEXT DEFAULT '',
            final_position INTEGER DEFAULT 0,
            titles_count INTEGER DEFAULT 0,
            updated_at TEXT DEFAULT '',
            PRIMARY KEY (save_id, season_year)
        )
        """)
        if str(season_year).isdigit():
            cur.execute("""
            SELECT season_year, closing_score, objectives_met
            FROM manager_board_history
            WHERE save_id = ? AND CAST(season_year AS INTEGER) < CAST(? AS INTEGER)
            ORDER BY CAST(season_year AS INTEGER) DESC
            LIMIT 1
            """, (save_id, str(season_year)))
            prev_hist = cur.fetchone()
            if prev_hist and prev_hist["closing_score"] is not None:
                prev_closing_score = float(prev_hist["closing_score"])
    except Exception:
        prev_closing_score = None

    # Fallback para saves multi-temporada que ainda não tinham registro na tabela manager_board_history
    if prev_closing_score is None and not is_first_season:
        prev_major = sum(1 for t in prev_year_titles if _classify_trophy_weight(t)[1] in ("continental", "national"))
        if prev_major >= 2:
            prev_closing_score = 9.8
        elif prev_major >= 1:
            prev_closing_score = 9.4
        elif len(prev_year_titles) >= 1:
            prev_closing_score = 8.4
        elif total_career_trophies >= 2:
            prev_closing_score = 8.2
        else:
            prev_closing_score = 7.4

    # Verificar eliminação precoce em Copa Nacional na temporada atual
    early_cup_exit = False
    for sc in all_season_comps:
        if str(sc.get("season_year")) == str(season_year):
            cn_low = str(sc.get("competition_name") or "").lower()
            fp_low = str(sc.get("final_position") or "").lower()
            if "copa do brasil" in cn_low and "eliminad" in fp_low and int(sc.get("games_played") or 0) <= 4:
                early_cup_exit = True

    # 5.2 Cálculo Rígido e Realista da Nota do Treinador (0.0 a 10.0)
    # REGRA OFICIAL:
    # - Durante a temporada em andamento, a diretoria mantém rigor: teto máximo de 9.0
    #   (mesmo liderando a liga e com título estadual), reservando a nota 10.0 EXCLUSIVAMENTE
    #   para o fechamento da temporada com objetivos atingidos!
    # - A nota final conquistada ao fim de uma temporada é carregada para a temporada seguinte
    #   sem zerar, mesclando-se gradualmente ao desempenho da nova temporada.
    curr_trophy_bonus = 0.0
    for t_title in curr_year_titles:
        w_val, _ = _classify_trophy_weight(t_title)
        curr_trophy_bonus += w_val
    curr_trophy_bonus = min(1.25, curr_trophy_bonus)

    objectives_met = False
    exceeded_objectives = False
    if is_end_of_season:
        if is_lower_division:
            # Série B / C / D: meta = acesso (G-4) ou título da divisão
            objectives_met = (1 <= cur_pos <= 4) or won_national_league_curr
            exceeded_objectives = (cur_pos == 1) or won_national_league_curr or won_copa_br_curr
        else:
            # Série A / Elite: meta = G-4 / Libertadores ou título grande
            objectives_met = (1 <= cur_pos <= 4) or won_national_league_curr or won_copa_br_curr or won_continental_curr
            exceeded_objectives = (cur_pos == 1) or won_national_league_curr or won_continental_curr or won_copa_br_curr

    if cur_played == 0:
        if prev_closing_score is not None:
            # Virada de ano: carrega a nota conquistada na temporada anterior (NUNCA zera!)
            manager_score = round(min(10.0, max(5.0, prev_closing_score)), 1)
        else:
            # Início absoluto de carreira (0 jogos na liga): base cautelosa 6.5 (+ eventual estadual)
            manager_score = round(min(7.8, 6.5 + min(0.8, curr_trophy_bonus)), 1)
    else:
        ppg = cur_pts / max(1.0, float(cur_played))
        if cur_pos == 1:
            pos_base = 8.2
        elif cur_pos <= 4:
            pos_base = 7.7
        elif cur_pos <= 8:
            pos_base = 7.0
        elif cur_pos <= 12:
            pos_base = 6.4
        elif cur_pos <= 16:
            pos_base = 5.6
        else:
            pos_base = 4.3

        # Ajuste por aproveitamento real (PPG)
        if ppg >= 2.35:
            ppg_adj = 0.45
        elif ppg >= 2.00:
            ppg_adj = 0.25
        elif ppg >= 1.65:
            ppg_adj = 0.08
        elif ppg >= 1.25:
            ppg_adj = -0.10
        elif ppg >= 0.90:
            ppg_adj = -0.35
        else:
            ppg_adj = -0.60

        # Bônus de invencibilidade (mínimo 5 jogos)
        unbeaten_bonus = 0.15 if (cur_played >= 5 and cur_losses == 0 and cur_pos <= 4) else 0.0

        # Maturidade de amostragem no começo do campeonato (evita nota inflada com 2 ou 3 rodadas)
        maturity = min(1.0, float(cur_played) / max(8.0, expected_league_games * 0.35))
        if pos_base > 7.4:
            damped_base = 7.4 + (pos_base - 7.4) * (0.55 + 0.45 * maturity)
        else:
            damped_base = pos_base

        cup_penalty = -0.15 if (early_cup_exit and not won_copa_br_curr and not won_continental_curr) else 0.0

        raw_season_score = damped_base + ppg_adj + unbeaten_bonus + curr_trophy_bonus + cup_penalty

        if is_end_of_season:
            # Fechamento da temporada: libera 9.5–10.0 SOMENTE se objetivos cumpridos!
            if objectives_met:
                end_bonus = 0.9 if exceeded_objectives else 0.45
                if len(curr_year_titles) >= 2:
                    end_bonus += 0.35
                season_score = min(10.0, max(9.1, raw_season_score + end_bonus))
                if exceeded_objectives and (ppg >= 1.95 or len(curr_year_titles) >= 2):
                    season_score = 10.0
            else:
                # Objetivos NÃO atingidos no fim do ano: diretoria cobra duro (teto 7.8)
                season_score = min(7.8, max(3.5, raw_season_score - 0.5))
        else:
            # Temporada em andamento: rigor absoluto da diretoria — teto 9.0!
            season_score = min(9.0, max(3.5, raw_season_score))

        # Carregamento contínuo da temporada anterior (NUNCA zera!)
        if prev_closing_score is not None:
            if is_end_of_season:
                # No fechamento do ano, o peso principal é o cumprimento das metas do ano atual (85%),
                # mantendo 15% do lastro histórico acumulado (sem nunca impedir o 10.0 se bateu tudo)
                blended = (season_score * 0.85) + (prev_closing_score * 0.15)
                if objectives_met and exceeded_objectives and season_score >= 9.9:
                    blended = 10.0
            else:
                # Durante a temporada: peso do lastro anterior reduz gradualmente conforme os jogos avançam
                carry_weight = max(0.15, 0.80 * (1.0 - min(1.0, float(cur_played) / max(10.0, expected_league_games * 0.45))))
                blended = (prev_closing_score * carry_weight) + (season_score * (1.0 - carry_weight))
                # Se trouxe 10.0 da temporada anterior e continua indo bem (G-4), segura prestígio alto
                # mas se cair de rendimento, a nota cai de verdade; se ainda não trouxe >9.0, respeita teto 9.0
                mid_cap = max(9.0, prev_closing_score) if cur_pos <= 4 else 8.8
                blended = min(mid_cap, blended)
            manager_score = round(min(10.0, max(3.0, blended)), 1)
        else:
            manager_score = round(min(10.0, max(3.0, season_score)), 1)

    # Persistir nota da temporada atual na memória contínua (em fim de temporada ou quando há progresso real)
    try:
        if cur_played > 0 or is_end_of_season:
            cur.execute("""
            INSERT INTO manager_board_history
                (save_id, season_year, closing_score, objectives_met, league_name, final_position, titles_count, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(save_id, season_year) DO UPDATE SET
                closing_score = excluded.closing_score,
                objectives_met = excluded.objectives_met,
                league_name = excluded.league_name,
                final_position = excluded.final_position,
                titles_count = excluded.titles_count,
                updated_at = excluded.updated_at
            """, (
                save_id, str(season_year), float(manager_score),
                1 if objectives_met else 0, active_league_name, cur_pos,
                len(curr_year_titles), datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            conn.commit()
    except Exception:
        pass

    def _join_pt_list(items):
        if not items:
            return ""
        if len(items) == 1:
            return items[0]
        return ", ".join(items[:-1]) + " e " + items[-1]

    def _prep_liga(lname, cap=False):
        ll = str(lname or "").strip().lower()
        is_masc = ll.startswith(("brasileir", "campeonato", "torneio", "paulist", "carioc", "gauch", "mineir", "pernambucan", "baian", "cearense", "paranaense", "catarinense"))
        p = "no" if is_masc else "na"
        return p.upper() if cap else p

    def _art_liga(lname):
        ll = str(lname or "").strip().lower()
        is_masc = ll.startswith(("brasileir", "campeonato", "torneio", "paulist", "carioc", "gauch", "mineir", "pernambucan", "baian", "cearense", "paranaense", "catarinense"))
        return "do" if is_masc else "da"

    em_liga = f"{_prep_liga(active_league_name)} {active_league_name}"
    em_liga_up = f"{_prep_liga(active_league_name, True)} {active_league_name.upper()}"
    de_liga = f"{_art_liga(active_league_name)} {active_league_name}"

    curr_titles_str = _join_pt_list(curr_year_titles)
    prev_titles_str = _join_pt_list(prev_year_titles)
    is_real_dynasty = (total_career_trophies >= 4 and (won_continental_ever or major_career_trophies >= 2 or len(career_seasons_list) >= 3))
    target_zone_label = "ZONA DE ACESSO" if is_lower_division else "ZONA LIBERTADORES"
    carry_note = f" (lastro da temporada anterior: {prev_closing_score:.1f})" if prev_closing_score is not None else ""

    if is_end_of_season and objectives_met:
        approved_cap = round(max_wage * 1.25 / 100.0) * 100.0
        board_badge = "badge-elite"
        t_count = len(curr_year_titles)
        board_status = (
            f"TEMPORADA PERFEITA — OBJETIVOS CUMPRIDOS ({season_year})"
            if manager_score >= 9.8
            else f"OBJETIVOS ATINGIDOS EM {season_year}"
        )
        board_verdict = (
            f"Fechamento consagrador em {season_year}: metas esportivas alcançadas {em_liga} "
            f"({cur_pos}º lugar, {cur_pts} pts em {cur_played} jogos)"
            + (f" com {t_count} título(s) ({curr_titles_str})" if curr_year_titles else "")
            + f". A nota {manager_score:.1f} será carregada como prestígio inicial para {next_year}."
        )
        budget_adjustment = (
            f"Diretriz Orçamentária {next_year}: por mérito esportivo e objetivos cumpridos, "
            f"o Conselho aprova teto salarial individual de até ${approved_cap:,.0f}/sem (+25% sobre ${max_wage:,.0f}/sem) "
            f"para blindar pilares e reforçar o elenco."
        )
    elif cur_pos == 1 or (cur_played == 0 and prev_closing_score is not None and prev_closing_score >= 9.0):
        approved_cap = round(max_wage * 1.20 / 100.0) * 100.0
        board_badge = "badge-elite" if is_real_dynasty else "badge-success"
        if is_real_dynasty:
            board_status = "CONSAGRAÇÃO HISTÓRICA (DINASTIA DE ELITE)"
        elif cur_played == 0 and prev_closing_score is not None:
            board_status = f"PRESTÍGIO MANTIDO — PRÉ-TEMPORADA {season_year}"
        else:
            board_status = f"APROVAÇÃO ALTA — LIDERANÇA {em_liga_up}"
        board_verdict = (
            f"Campanha muito forte sob o comando de {manager_name}: {cur_pos}º lugar {em_liga} "
            f"({cur_pts} pts em {cur_played} jogos){carry_note}."
            + (f" Já conquistou em {season_year}: {curr_titles_str}." if curr_year_titles else "")
            + " O Conselho mantém rigor: a nota máxima (10,0) só será selada no encerramento da temporada com os objetivos do ano cumpridos."
        )
        budget_adjustment = (
            f"Diretriz Orçamentária {season_year}: liderança reconhecida pelo Conselho, "
            f"com teto salarial aprovado de até ${approved_cap:,.0f}/sem (+20% sobre ${max_wage:,.0f}/sem) "
            f"condicionado à manutenção da campanha até o fechamento da temporada."
        )
    elif cur_played == 0:
        approved_cap = round(max_wage * 1.05 / 100.0) * 100.0
        board_badge = "badge-good"
        board_status = f"EM AVALIAÇÃO INICIAL — {active_league_name.upper()}"
        board_verdict = (
            f"Início de trabalho no {user_team_name} na temporada {season_year}{carry_note}. "
            + (f"Título(s) até agora: {curr_titles_str}. " if curr_year_titles else "")
            + f"A diretoria aguarda a sequência de jogos {em_liga} para elevar a avaliação."
        )
        budget_adjustment = (
            f"Diretriz Orçamentária {season_year}: gestão prudente com teto inicial de até ${approved_cap:,.0f}/sem "
            f"até a consolidação dos resultados em campo."
        )
    elif cur_pos <= 4:
        approved_cap = round(max_wage * 1.15 / 100.0) * 100.0
        board_status = f"DENTRO DA META ({target_zone_label})"
        board_badge = "badge-success"
        board_verdict = (
            f"Campanha sólida no G-4 {de_liga} ({cur_pos}º lugar, {cur_pts} pts em {cur_played} jogos){carry_note}. "
            + (f"Títulos em {season_year}: {curr_titles_str}. " if curr_year_titles else "")
            + "O Conselho aprova o trabalho, mas exige constância até o fim do campeonato para atingir a nota máxima."
        )
        budget_adjustment = (
            f"Diretriz Orçamentária: flexibilização de até +15% sobre o maior salário atual "
            f"(de ${max_wage:,.0f} para até ${approved_cap:,.0f}/sem) visando sustentar a briga pelo topo."
        )
    elif cur_pos <= 10:
        approved_cap = max_wage
        board_status = "CAMPANHA REGULAR — COBRANÇA POR EVOLUÇÃO"
        board_badge = "badge-good"
        board_verdict = (
            f"{'Temporada encerrada' if is_end_of_season else 'Campanha em andamento'} {em_liga} em {cur_pos}º lugar "
            f"({cur_pts} pts em {cur_played} jogos){carry_note}. A diretoria cobra reação para encostar no bloco principal."
        )
        budget_adjustment = (
            f"Diretriz Orçamentária: manutenção do teto salarial atual (${max_wage:,.0f}/sem). "
            f"Novas contratações devem ser financiadas por vendas ou trocas na janela."
        )
    else:
        approved_cap = round(avg_wage * 1.1 / 100.0) * 100.0
        board_status = "PRESSÃO DA DIRETORIA — SOB OBSERVAÇÃO"
        board_badge = "badge-warning"
        board_verdict = (
            f"O {user_team_name} está em {cur_pos}º lugar {em_liga} ({cur_pts} pts em {cur_played} jogos){carry_note}. "
            f"O Conselho exige recuperação imediata e austeridade na folha."
        )
        budget_adjustment = (
            f"Diretriz de Austeridade: congelamento de salários acima de ${approved_cap:,.0f}/sem "
            f"e prioridade na venda de atletas com alto custo e baixo rendimento."
        )

    # Discursos 100% dinâmicos do Presidente (respeitando divisão real, fim/meio de ano e memória contínua!)
    if is_end_of_season:
        goals_next_parts = []
        if won_libertadores_curr or won_intercontinental_curr:
            goals_next_parts.append(f"lutar pela Recopa Sul-Americana e pelo bicampeonato da Libertadores em {next_year}")
        elif not is_lower_division and cur_pos <= 4:
            goals_next_parts.append(f"buscar protagonismo continental na Libertadores de {next_year}")
        if is_lower_division and objectives_met:
            goals_next_parts.append(f"fazer uma campanha competitiva na nova divisão em {next_year} após o acesso")
        elif cur_pos == 1 or won_national_league_curr:
            goals_next_parts.append(f"defender o título {de_liga}")
        else:
            goals_next_parts.append(f"brigar diretamente pelo topo {de_liga}")
        if won_copa_br_curr:
            goals_next_parts.append("chegar novamente à decisão da Copa do Brasil")
        goals_next_str = _join_pt_list(goals_next_parts) or f"elevar ainda mais o patamar esportivo do {user_team_name} em {next_year}"

        if curr_year_titles and objectives_met:
            president_speech = (
                f"\"Professor {manager_name}, encerramos oficialmente a temporada {season_year} ({current_date_str}) com os objetivos cumpridos: "
                f"conquistamos {len(curr_year_titles)} título(s) no ano — {curr_titles_str} — fechando {em_liga} em {cur_pos}º lugar com {cur_pts} pontos em {cur_played} rodadas! "
                f"Você leva essa avaliação de {manager_score:.1f}/10 para {next_year}. "
                f"Nossos próximos objetivos são {goals_next_str}, mantendo o caixa superavitário.\""
            )
        else:
            president_speech = (
                f"\"Professor {manager_name}, chegamos à Reunião de Fim de Temporada ({current_date_str}). "
                f"Fechamos {em_liga} ({season_year}) em {cur_pos}º lugar com {cur_pts} pontos em {cur_played} jogos "
                f"(nota final {manager_score:.1f}/10, carregada para o próximo ciclo). "
                f"Para {next_year}, nossos objetivos definidos pelo Conselho são {goals_next_str}, mantendo rigoroso equilíbrio financeiro.\""
            )
    elif is_career_start:
        president_speech = (
            f"\"Bem-vindo ao {user_team_name}, Professor {manager_name}! Nesta Reunião de Planejamento Inicial (Janeiro/{season_year}), "
            f"estabelecemos a base do nosso projeto esportivo {em_liga} e financeiro. A diretoria começa com avaliação criteriosa ({manager_score:.1f}/10) e acompanhará cada passo da temporada.\""
        )
    elif is_preseason_new_year:
        won_prev_lib = any("libertadores" in t.lower() for t in prev_year_titles)
        won_prev_ic = any("intercontinental" in t.lower() or "mundial" in t.lower() for t in prev_year_titles)
        prev_recap = (
            f"Após fechar {prev_year} com {len(prev_year_titles)} título(s) ({prev_titles_str}), "
            if prev_year_titles else ""
        )
        goals_curr = []
        if won_prev_lib or won_prev_ic:
            goals_curr.append(f"conquistar a Recopa Sul-Americana e defender a Libertadores em {season_year}")
        if is_lower_division:
            goals_curr.append(f"lutar pelo acesso e título {em_liga}")
        elif was_champion_league_prev:
            goals_curr.append(f"defender o título {de_liga}")
        else:
            goals_curr.append(f"brigar no topo {de_liga}")
        goals_curr.append("fazer uma campanha forte na Copa do Brasil")
        president_speech = (
            f"\"Professor {manager_name}, bem-vindo à Pré-Temporada de {season_year} ({current_date_str})! "
            f"{prev_recap}você inicia o novo ano carregando sua nota de prestígio ({manager_score:.1f}/10) e {total_career_trophies} título(s) acumulado(s) desde {first_career_year}. "
            f"Nossos objetivos esportivos para {season_year} são {_join_pt_list(goals_curr)}, mantendo responsabilidade financeira.\""
        )
    elif is_mid_season:
        curr_note = f" Já levantamos em {season_year}: {curr_titles_str}." if curr_year_titles else ""
        president_speech = (
            f"\"Professor {manager_name}, nesta Reunião de Meio de Temporada ({current_date_str}), avaliamos com rigor a caminhada em {season_year} (nota atual: {manager_score:.1f}/10). "
            f"Ocupamos o {cur_pos}º lugar {em_liga} com {cur_pts} pontos em {cur_played} jogos.{curr_note} "
            f"A nota máxima só virá no fechamento do ano com as metas cumpridas.\""
        )
    else:
        curr_note = f" Em {season_year}, já garantimos {curr_titles_str}." if curr_year_titles else ""
        president_speech = (
            f"\"Professor {manager_name}, acompanhamos o trabalho no {user_team_name} de perto (nota atual: {manager_score:.1f}/10).{curr_note} "
            f"Na data atual ({current_date_str}), ocupamos o {cur_pos}º lugar com {cur_pts} pontos em {cur_played} jogos {em_liga}. "
            f"Seguimos cobrando foco total até o fechamento da temporada para selar nossos objetivos!\""
        )

    top_player_note = f" ({top_wage_player})" if top_wage_player else ""
    fin_goal_note = (
        f" Para {next_year}, a meta financeira é ampliar receitas comerciais/premiações e manter o caixa de transferências (atual: ${transfer_budget:,.0f}) saudável sem comprometer a folha."
        if is_end_of_season
        else f" Caixa atual para transferências: ${transfer_budget:,.0f}."
    )
    cfo_speech = (
        f"\"Do ponto de vista financeiro, nossa folha salarial está plenamente controlada: a folha semanal do elenco "
        f"soma ${total_weekly_wage:,.0f}/semana, com média de ${avg_wage:,.0f}/semana e maior salário individual de "
        f"${max_wage:,.0f}/semana{top_player_note}.{fin_goal_note} "
        f"Para a janela, o teto interno sugerido para novos acordos fica em até ${approved_cap:,.0f}/semana.\""
    )

    director_speech = (
        f"\"Na avaliação técnica, nosso grupo respondeu com disciplina tática exemplar. "
        f"O comitê identificou os atletas que atingiram o pico de rendimento e devem ser preservados, "
        f"bem como aqueles que precisam de rodagem ou cuja contribuição em campo não justifica o espaço no elenco. "
        f"Abaixo apresentamos a matriz completa de ativos para as suas decisões de mercado.\""
    )

    # 6. Distribuição dos Jogadores na Squad Matrix (4 Quadrantes)
    # Calibração tática avançada: Mapeamento de profundidade por posição (Titular vs Reserva Imediato)
    # e proteção contra venda prematura no início da temporada.
    max_apps_in_squad = max([int(p.get("appearances") or 0) for p in players_stats] or [0])
    is_second_half = (max_apps_in_squad >= 15)

    def get_pos_group(pos_raw):
        p_clean = database.translate_position(pos_raw).upper()
        if p_clean in ["GOL", "GL", "GK"]: return "GOL"
        if p_clean in ["ZAG", "CB"]: return "ZAG"
        if p_clean in ["LE", "LB", "LWB", "ADE"]: return "LE"
        if p_clean in ["LD", "RB", "RWB", "ADD"]: return "LD"
        if p_clean in ["VOL", "CDM"]: return "VOL"
        if p_clean in ["MC", "CM"]: return "MC"
        if p_clean in ["MEI", "CAM"]: return "MEI"
        if p_clean in ["ME", "LM"]: return "ME"
        if p_clean in ["MD", "RM"]: return "MD"
        if p_clean in ["PE", "LW", "LF"]: return "PE"
        if p_clean in ["PD", "RW", "RF"]: return "PD"
        return "ATA"

    # Mapear hierarquia por posição no elenco
    pos_roster = {}
    for p in players_stats:
        pg = get_pos_group(p.get("position") or "ATA")
        pos_roster.setdefault(pg, []).append(p)

    # Ordenar por minutagem (appearances) e OVR
    pos_ranking = {}
    for pg, plist in pos_roster.items():
        sorted_plist = sorted(plist, key=lambda x: (int(x.get("appearances") or 0), int(x.get("overall_rating") or 0)), reverse=True)
        for rank, pl in enumerate(sorted_plist, start=1):
            pos_ranking[int(pl.get("player_id") or 0)] = {
                "rank": rank,
                "total_in_pos": len(sorted_plist),
                "is_starter": (rank == 1),
                "is_immediate_backup": (rank == 2 or len(sorted_plist) <= 2)
            }

    quadrant_pillars = []      # Q1: Pilares & Intocáveis / Reservas Imediatos Estratégicos
    quadrant_peak_value = []    # Q2: Ativos de Pico de Mercado (Idade 26-31 + Alta Valorização)
    quadrant_young_gems = []    # Q3: Jóias & Lapidação (Idade <= 23 + Alto Potencial)
    quadrant_deadwood = []      # Q4: Fim de Ciclo & Excedentes Reais (3ª/4ª opção sem espaço e baixo rendimento)

    actions_renew = []
    actions_loan = []
    actions_sell_high = []
    actions_transfer_list = []

    for p in players_stats:
        pid = int(p.get("player_id") or 0)
        pname = p.get("player_name") or "Atleta"
        pos = database.translate_position(p.get("position") or "ATA")
        ovr = int(p.get("overall_rating") or 70)
        pot = int(p.get("potential") or ovr)
        apps = int(p.get("appearances") or 0)
        goals = int(p.get("goals") or 0)
        assists = int(p.get("assists") or 0)
        raw_rating = float(p.get("avg_rating") or 6.5)
        wage = float(p.get("weekly_wage") or 0)

        ex = player_extra.get(pid, {})
        age = ex.get("age", 25)
        contract = ex.get("contract_until", "2031")
        if ex.get("wage") and ex["wage"] > wage:
            wage = ex["wage"]

        # Profundidade posicional
        pos_meta = pos_ranking.get(pid, {"rank": 1, "total_in_pos": 1, "is_starter": True, "is_immediate_backup": False})
        is_essential_backup = pos_meta["is_immediate_backup"] and not pos_meta["is_starter"]

        # Formatação do selo de nota conforme critérios calibrados pelo usuário:
        # >= 6.8 (Bom/Destaque), 6.5-6.8 (Regular), 6.1-6.4 (Alerta), < 6.1 (Crítico)
        if raw_rating >= 6.8:
            rating_status = "DESTAQUE"
            rating_class = "rating-elite"
        elif raw_rating >= 6.5:
            rating_status = "REGULAR"
            rating_class = "rating-good"
        elif raw_rating >= 6.1:
            rating_status = "ALERTA"
            rating_class = "rating-warning"
        else:
            rating_status = "CRÍTICO"
            rating_class = "rating-danger"

        # Custo-benefício relativo
        is_top_wage = (wage >= top_wage_threshold)
        is_low_wage = (wage <= low_wage_threshold)

        card_data = {
            "player_id": pid,
            "player_name": pname,
            "position": pos,
            "overall_rating": ovr,
            "potential": pot,
            "age": age,
            "contract_until": contract,
            "weekly_wage": wage,
            "appearances": apps,
            "goals": goals,
            "assists": assists,
            "avg_rating": round(raw_rating, 2),
            "rating_status": rating_status,
            "rating_class": rating_class,
            "face_url": fcm_resolver.get_head_image_path_or_url(pid),
            "is_top_wage": is_top_wage,
            "is_low_wage": is_low_wage,
            "is_essential_backup": is_essential_backup,
            "role_tag": "TITULAR" if pos_meta["is_starter"] else ("RESERVA IMEDIATO" if is_essential_backup else f"{pos_meta['rank']}ª OPÇÃO")
        }

        # Classificação nos Quadrantes com Proteção de Elenco:
        # Regra 1: Jóia da base / Jovem Promissor (Idade <= 23 e Potencial alto)
        if age <= 23 and pot >= 72 and apps <= 12:
            card_data["quadrant"] = "young_gems"
            if is_essential_backup:
                card_data["staff_advice"] = f"Jóia de alto potencial ({pot}) atuando como reserva imediato da posição {pos}. Manter para compor banco e ganhar minutos."
            else:
                card_data["staff_advice"] = f"Grande margem de evolução (Potencial {pot}), mas precisa de minutos competitivos. Recomendação: Empréstimo de 1 temporada."
                actions_loan.append(card_data)
            quadrant_young_gems.append(card_data)

        # Regra 2: Pilares & Intocáveis (Titulares ou atletas de alta minutagem/nota)
        elif (raw_rating >= 6.8 and apps >= 10) or (pos_meta["is_starter"] and apps >= 8):
            card_data["quadrant"] = "pillars"
            card_data["staff_advice"] = f"Nota média {raw_rating:.2f} com papel tático decisivo. Titular inegociável da comissão técnica de {manager_name}."
            quadrant_pillars.append(card_data)
            try:
                c_year = int(str(contract)[:4])
                if c_year <= int(season_year) + 1:
                    actions_renew.append(card_data)
            except Exception:
                pass

        # Regra 3: Reserva Imediato Estratégico ou Titular (PROTEGIDO CONTRA VENDA)
        elif is_essential_backup or pos_meta["is_starter"]:
            card_data["quadrant"] = "pillars"
            if pos_meta["is_starter"]:
                card_data["staff_advice"] = (
                    f"Titular absoluto da posição {pos} ({apps} jogos). Pilar tático do time comandado por {manager_name}. Manter intocável."
                )
            else:
                card_data["staff_advice"] = (
                    f"Reserva imediato da posição {pos}. Peça crucial de composição de elenco para cobrir lesões e suspensões. "
                    f"Mesmo com menor minutagem ({apps} jogos), a comissão técnica recomenda terminantemente a MANUTENÇÃO no clube."
                )
            quadrant_pillars.append(card_data)

        # Regra 4: Pico de Mercado / Venda Estratégica (Ápice de valorização, mas não único reserva)
        elif raw_rating >= 6.5 and 26 <= age <= 31 and apps >= 12 and not pos_meta["is_starter"]:
            card_data["quadrant"] = "peak_value"
            card_data["staff_advice"] = f"Atleta no ápice de maturidade ({age} anos) e valorização. Momento favorável para realizar venda milionária e reinvestir."
            quadrant_peak_value.append(card_data)
            actions_sell_high.append(card_data)

        # Regra 5: Fim de Ciclo / Excedentes Reais (Apenas 3ª/4ª opção da posição OU rendimento crítico na reta final)
        elif is_second_half and (not pos_meta["is_starter"]) and (not is_essential_backup) and (
            raw_rating < 6.1 or (apps < 5 and age >= 24 and pot < 73) or (raw_rating < 6.4 and is_top_wage and apps >= 6)
        ):
            card_data["quadrant"] = "deadwood"
            if raw_rating < 6.1:
                card_data["staff_advice"] = f"{pos_meta['rank']}ª opção na posição com rendimento crítico (Nota {raw_rating:.2f}). Erros frequentes. Sugestão: Lista de transferências."
            else:
                card_data["staff_advice"] = f"Excedente na folha ({pos_meta['rank']}ª opção na posição {pos}) com pouca rodagem ({apps} jogos, ${wage:,.0f}/sem). Negociação recomendada para abrir espaço salarial."
            quadrant_deadwood.append(card_data)
            actions_transfer_list.append(card_data)

        # Fallback Equilibrado (Sem penalizações injustas no início/meio de temporada)
        else:
            if raw_rating >= 6.4 or not is_second_half or pos_meta["is_starter"] or is_essential_backup:
                card_data["quadrant"] = "pillars"
                card_data["staff_advice"] = "Atleta de rotação com papel tático no elenco. Manter no radar da comissão técnica."
                quadrant_pillars.append(card_data)
            else:
                card_data["quadrant"] = "deadwood"
                card_data["staff_advice"] = "3ª/4ª opção com rendimento oscilante. Avaliar propostas antes da abertura da janela."
                quadrant_deadwood.append(card_data)
                actions_transfer_list.append(card_data)

    conn.close()

    # 7. Relatório Consolidado Final
    report = {
        "save_id": save_id,
        "season_year": season_year,
        "team_id": user_team_id,
        "team_name": user_team_name,
        "team_crest": fcm_resolver.get_crest_image_path_or_url(user_team_id),
        "manager_name": manager_name,
        "current_date": current_date_str,
        "current_month": cur_month,
        "is_first_season": is_first_season,
        "meeting_period": meeting_period,
        "meeting_trigger_active": meeting_trigger_active,
        "generated_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        
        # Avaliação do Treinador pela Diretoria
        "board_review": {
            "manager_score": manager_score,
            "status": board_status,
            "status_badge": board_badge,
            "league_position": cur_pos,
            "league_points": cur_pts,
            "league_played": cur_played,
            "president_speech": president_speech,
            "cfo_speech": cfo_speech,
            "director_speech": director_speech,
            "verdict": board_verdict,
            "budget_adjustment": budget_adjustment,
            "max_club_wage": max_wage,
            "avg_club_wage": avg_wage,
            "total_weekly_wage": total_weekly_wage,
            "approved_wage_cap": approved_cap,
            "top_wage_player": top_wage_player,
            "transfer_budget": transfer_budget
        },

        # Squad Matrix (4 Quadrantes)
        "matrix": {
            "pillars": quadrant_pillars,           # Q1: Pilares & Intocáveis
            "peak_value": quadrant_peak_value,     # Q2: Pico de Mercado
            "young_gems": quadrant_young_gems,     # Q3: Jóias & Lapidação
            "deadwood": quadrant_deadwood          # Q4: Fim de Ciclo & Carga Folha
        },

        # Listas Rápidas de Ação
        "actions": {
            "renew": actions_renew[:5],
            "loan": actions_loan[:6],
            "sell_high": actions_sell_high[:5],
            "transfer_list": actions_transfer_list[:5]
        },

        "total_players_analyzed": len(players_stats)
    }

    return report

if __name__ == "__main__":
    rep = get_squad_audit_report("carreira_ativa")
    print(f"Relatório gerado para {rep['team_name']} ({rep['season_year']})")
    print(f"Nota do Treinador: {rep['board_review']['manager_score']} - {rep['board_review']['status']}")
    print(f"Pilares: {len(rep['matrix']['pillars'])} | Pico de Venda: {len(rep['matrix']['peak_value'])} | Jóias: {len(rep['matrix']['young_gems'])} | Fim de Ciclo: {len(rep['matrix']['deadwood'])}")
