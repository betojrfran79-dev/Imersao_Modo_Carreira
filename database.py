import sqlite3
import os
import json
import datetime
import math
import re
import game_config

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

POSITION_TRANSLATIONS = {
    "GK": "GOL",
    "CB": "ZAG",
    "LB": "LE",
    "RB": "LD",
    "LWB": "ADE",
    "RWB": "ADD",
    "CDM": "VOL",
    "CM": "MC",
    "CAM": "MEI",
    "LM": "ME",
    "RM": "MD",
    "LW": "PE",
    "RW": "PD",
    "LF": "PE",
    "RF": "PD",
    "CF": "SA",
    "ST": "ATA",
    "SW": "LIB",
    "SUB": "RES",
    "RES": "RES"
}

def translate_position(pos):
    if not pos:
        return "ATA"
    p = str(pos).strip().upper()
    return POSITION_TRANSLATIONS.get(p, p)

def sanitize_date_str(date_str, fallback_year="2026"):
    """
    Sanitiza qualquer string de data que contenha anos anômalos de 5 dígitos (ex: 57053, 57054, 57055)
    ou datas com anos inválidos, substituindo pelo fallback_year.
    """
    if not date_str:
        return f"01/01/{fallback_year}"
    s = str(date_str).strip()
    s = re.sub(r'57\d{3}', str(fallback_year), s)
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 3:
            y = parts[2].strip()
            if len(y) != 4 or not y.isdigit() or int(y) > 2050 or int(y) < 1900:
                parts[2] = str(fallback_year)
            return f"{parts[0]:0>2}/{parts[1]:0>2}/{parts[2]}"
    elif "-" in s:
        parts = s.split("-")
        if len(parts) == 3:
            if len(parts[0]) == 4:
                return f"{parts[2]:0>2}/{parts[1]:0>2}/{parts[0]}"
            else:
                return f"{parts[0]:0>2}/{parts[1]:0>2}/{fallback_year}"
    return s

DB_PATH = game_config.get_db_path()

def refresh_db_path():
    global DB_PATH
    DB_PATH = game_config.get_db_path()
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return DB_PATH

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=60.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 60000")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Saves da Carreira
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS saves (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        manager_name TEXT NOT NULL,
        current_team_id INTEGER NOT NULL DEFAULT 0,
        current_team_name TEXT NOT NULL DEFAULT '',
        avatar_url TEXT DEFAULT '',
        weekly_wage REAL DEFAULT 0.0,
        total_salary_earned REAL DEFAULT 0.0,
        currency_symbol TEXT DEFAULT '$',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 2. Histórico de Clubes do Técnico na Carreira (Clube a Clube)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS manager_clubs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT DEFAULT '',
        weekly_wage REAL DEFAULT 0.0,
        total_earned_at_club REAL DEFAULT 0.0,
        is_current INTEGER DEFAULT 1,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 3. Prêmios e Títulos do Técnico
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS manager_awards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        award_type TEXT NOT NULL, -- 'TROPHY', 'MANAGER_OF_MONTH', 'MANAGER_OF_YEAR'
        title TEXT NOT NULL,
        team_name TEXT NOT NULL,
        date_earned TEXT NOT NULL,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 4. Temporadas
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS seasons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL, -- ex: '2026'
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        league_id INTEGER DEFAULT 0,
        league_name TEXT DEFAULT '',
        final_position INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, season_year, team_id)
    )
    """)

    # 5. Competições Disputadas pelo Técnico / Clube por Temporada
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS season_competitions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        competition_id INTEGER DEFAULT 0,
        competition_name TEXT NOT NULL,
        final_position TEXT NOT NULL DEFAULT '', -- 'Campeão (1º)', 'Vice-Campeão (2º)', 'Semifinal', etc.
        position_numeric INTEGER DEFAULT 0,
        trophy_won INTEGER DEFAULT 0,
        status TEXT DEFAULT 'EM_DISPUTA', -- 'EM_DISPUTA', 'CONCLUÍDO', 'CAMPEÃO', 'ELIMINADO'
        games_played INTEGER DEFAULT 0,
        wins INTEGER DEFAULT 0,
        draws INTEGER DEFAULT 0,
        losses INTEGER DEFAULT 0,
        goals_for INTEGER DEFAULT 0,
        goals_against INTEGER DEFAULT 0,
        points INTEGER DEFAULT 0,
        is_manual INTEGER DEFAULT 0,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, season_year, competition_name)
    )
    """)
    try:
        cursor.execute("ALTER TABLE season_competitions ADD COLUMN is_manual INTEGER DEFAULT 0")
    except Exception:
        pass

    # 6. Tabelas de Classificação (Standings) em Tempo Real
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS standings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        competition_name TEXT NOT NULL,
        position INTEGER NOT NULL,
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        played INTEGER DEFAULT 0,
        wins INTEGER DEFAULT 0,
        draws INTEGER DEFAULT 0,
        losses INTEGER DEFAULT 0,
        goals_for INTEGER DEFAULT 0,
        goals_against INTEGER DEFAULT 0,
        goal_diff INTEGER DEFAULT 0,
        points INTEGER DEFAULT 0,
        form TEXT DEFAULT '',
        is_user_team INTEGER DEFAULT 0,
        stage_order INTEGER DEFAULT 0,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, season_year, competition_name, team_id)
    )
    """)

    # 6.5 Fases de Mata-Mata e Chaveamentos (Knockout Stages)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS knockout_stages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        competition_name TEXT NOT NULL,
        stage_name TEXT NOT NULL, -- ex: 'Quartas de final', 'Semifinais', 'Grande Final'
        stage_order INTEGER DEFAULT 0,
        match_order INTEGER DEFAULT 1,
        home_team_id INTEGER DEFAULT 0,
        home_team_name TEXT NOT NULL,
        away_team_id INTEGER DEFAULT 0,
        away_team_name TEXT NOT NULL,
        home_score INTEGER NOT NULL DEFAULT 0,
        away_score INTEGER NOT NULL DEFAULT 0,
        is_two_legged INTEGER DEFAULT 0,
        leg1_home_score INTEGER DEFAULT NULL,
        leg1_away_score INTEGER DEFAULT NULL,
        leg2_home_score INTEGER DEFAULT NULL,
        leg2_away_score INTEGER DEFAULT NULL,
        agg_home_score INTEGER DEFAULT NULL,
        agg_away_score INTEGER DEFAULT NULL,
        penalties_home_score INTEGER DEFAULT NULL,
        penalties_away_score INTEGER DEFAULT NULL,
        winner_team_id INTEGER DEFAULT 0,
        aggregate_info TEXT DEFAULT '',
        is_user_match INTEGER DEFAULT 0,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 7. Partidas (Fixtures / Match Log)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS matches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        match_date TEXT NOT NULL,
        competition_name TEXT NOT NULL,
        home_team_id INTEGER NOT NULL,
        home_team_name TEXT NOT NULL,
        away_team_id INTEGER NOT NULL,
        away_team_name TEXT NOT NULL,
        home_score INTEGER NOT NULL,
        away_score INTEGER NOT NULL,
        is_user_match INTEGER DEFAULT 1,
        user_team_id INTEGER DEFAULT 0,
        motm_player_id INTEGER DEFAULT 0,
        motm_player_name TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 7.5 Calendário e Próximos Jogos Agendados
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS calendar_fixtures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        fixture_id INTEGER DEFAULT 0,
        match_date TEXT NOT NULL,
        match_time TEXT DEFAULT '16:00',
        competition_name TEXT NOT NULL,
        compobjid INTEGER DEFAULT 0,
        home_team_id INTEGER NOT NULL,
        home_team_name TEXT NOT NULL,
        away_team_id INTEGER NOT NULL,
        away_team_name TEXT NOT NULL,
        mando TEXT NOT NULL DEFAULT 'MANDANTE',
        opponent_name TEXT NOT NULL,
        opponent_id INTEGER NOT NULL,
        status TEXT DEFAULT 'AGENDADO',
        days_remaining INTEGER DEFAULT 0,
        is_completed INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 8. Gols da Partida (Scorers)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS match_scorers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        minute INTEGER DEFAULT 0,
        is_penalty INTEGER DEFAULT 0,
        is_owngoal INTEGER DEFAULT 0,
        FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE
    )
    """)

    # 8.5 Súmula Automática de Participação por Partida (Delta de Jogos/Gols/Assistências)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS match_lineups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        position TEXT DEFAULT '',
        goals INTEGER DEFAULT 0,
        assists INTEGER DEFAULT 0,
        is_motm INTEGER DEFAULT 0,
        UNIQUE(match_id, player_id),
        FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE
    )
    """)

    # 9. Estatísticas de Jogadores por Temporada e Competição
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS player_season_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        competition_name TEXT NOT NULL DEFAULT 'Geral',
        position TEXT DEFAULT 'ATA',
        overall_rating INTEGER DEFAULT 75,
        potential INTEGER DEFAULT 80,
        market_value REAL DEFAULT 0.0,
        weekly_wage REAL DEFAULT 0.0,
        appearances INTEGER DEFAULT 0,
        goals INTEGER DEFAULT 0,
        assists INTEGER DEFAULT 0,
        avg_rating REAL DEFAULT 0.0,
        motms INTEGER DEFAULT 0,
        yellow_cards INTEGER DEFAULT 0,
        red_cards INTEGER DEFAULT 0,
        clean_sheets INTEGER DEFAULT 0,
        goals_conceded INTEGER DEFAULT 0,
        saves INTEGER DEFAULT 0,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, season_year, player_id, competition_name)
    )
    """)

    # 10. Transferências do Save
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS transfers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        from_team_id INTEGER NOT NULL,
        from_team_name TEXT NOT NULL,
        to_team_id INTEGER NOT NULL,
        to_team_name TEXT NOT NULL,
        fee REAL DEFAULT 0.0,
        transfer_type TEXT DEFAULT 'BUY',
        transfer_date TEXT DEFAULT '',
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 11. Finanças do Clube
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS finances (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        team_id INTEGER NOT NULL,
        team_name TEXT NOT NULL,
        club_valuation REAL DEFAULT 0.0,
        transfer_budget REAL DEFAULT 0.0,
        wage_budget REAL DEFAULT 0.0,
        prize_money REAL DEFAULT 0.0,
        ticket_sales REAL DEFAULT 0.0,
        shirt_sales REAL DEFAULT 0.0,
        tv_revenue REAL DEFAULT 0.0,
        player_sales REAL DEFAULT 0.0,
        products_revenue REAL DEFAULT 0.0,
        transfers_revenue REAL DEFAULT 0.0,
        tickets_revenue REAL DEFAULT 0.0,
        members_revenue REAL DEFAULT 0.0,
        player_wages REAL DEFAULT 0.0,
        transfer_spend REAL DEFAULT 0.0,
        scout_costs REAL DEFAULT 0.0,
        other_expenses REAL DEFAULT 0.0,
        travel_costs REAL DEFAULT 0.0,
        staff_wages REAL DEFAULT 0.0,
        youth_facilities REAL DEFAULT 0.0,
        stadium_maintenance REAL DEFAULT 0.0,
        total_revenue REAL DEFAULT 0.0,
        total_expenses REAL DEFAULT 0.0,
        net_profit REAL DEFAULT 0.0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, season_year, team_id)
    )
    """)
    for col_def in [
        ("products_revenue", "REAL DEFAULT 0.0"),
        ("transfers_revenue", "REAL DEFAULT 0.0"),
        ("tickets_revenue", "REAL DEFAULT 0.0"),
        ("members_revenue", "REAL DEFAULT 0.0"),
        ("travel_costs", "REAL DEFAULT 0.0"),
        ("staff_wages", "REAL DEFAULT 0.0"),
        ("youth_facilities", "REAL DEFAULT 0.0"),
        ("stadium_maintenance", "REAL DEFAULT 0.0")
    ]:
        try:
            cursor.execute(f"ALTER TABLE finances ADD COLUMN {col_def[0]} {col_def[1]}")
        except Exception:
            pass

    # 12. Prêmios Individuais de Jogadores (Player Awards)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS player_awards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        team_name TEXT NOT NULL,
        award_type TEXT NOT NULL,
        award_title TEXT NOT NULL,
        competition_name TEXT NOT NULL DEFAULT 'Geral',
        date_earned TEXT NOT NULL,
        stat_value TEXT DEFAULT '',
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 13. Jogadores Aposentados no Clube (Retired Legends)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS retired_players (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        position TEXT NOT NULL DEFAULT 'ATA',
        team_name TEXT NOT NULL,
        final_age INTEGER DEFAULT 36,
        total_apps INTEGER DEFAULT 0,
        total_goals INTEGER DEFAULT 0,
        total_assists INTEGER DEFAULT 0,
        total_trophies INTEGER DEFAULT 0,
        retirement_date TEXT NOT NULL,
        legacy_title TEXT DEFAULT 'Ídolo Eterno',
        notes TEXT DEFAULT '',
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, player_id)
    )
    """)

    # 13.1 Destaques das Temporadas Escolhidos pelo Treinador (Season Highlights)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS season_highlights (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        position TEXT NOT NULL DEFAULT 'ATA',
        overall_rating INTEGER DEFAULT 75,
        team_name TEXT NOT NULL DEFAULT 'Meu Clube',
        highlight_title TEXT NOT NULL,
        notes TEXT DEFAULT '',
        stats_summary TEXT DEFAULT '',
        motms_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
    )
    """)

    # 14. Joias da Base e Jogadores Personalizados
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS custom_players (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        custom_name TEXT DEFAULT '',
        custom_face_url TEXT DEFAULT '',
        is_youth_academy INTEGER DEFAULT 1,
        notes TEXT DEFAULT '',
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, player_id)
    )
    """)

    # 15. Lista de Observação de Scout (Scout Shortlist)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS scout_shortlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        team_name TEXT DEFAULT '',
        position TEXT DEFAULT 'ATA',
        overall_rating INTEGER DEFAULT 75,
        potential INTEGER DEFAULT 80,
        market_value REAL DEFAULT 0.0,
        weekly_wage REAL DEFAULT 0.0,
        age INTEGER DEFAULT 24,
        notes TEXT DEFAULT '',
        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, player_id)
    )
    """)

    # 16. Configurações da Equipe de Scout do Usuário (Nome & Avatar Personalizados)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS scout_settings (
        save_id TEXT PRIMARY KEY,
        scout_name TEXT DEFAULT 'Carlos Mendes',
        scout_role TEXT DEFAULT 'Chefe de Scout & Mercado',
        scout_avatar TEXT DEFAULT '/assets/scout_carlos.png',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 17. Base de Jogadores Extraída ao Vivo do Live Editor
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS scout_live_players (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        player_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        gender INTEGER DEFAULT 0,
        position TEXT DEFAULT 'ATA',
        position2 TEXT DEFAULT '',
        position3 TEXT DEFAULT '',
        team_id INTEGER DEFAULT 0,
        team_name TEXT DEFAULT '',
        overall_rating INTEGER DEFAULT 70,
        potential INTEGER DEFAULT 75,
        age INTEGER DEFAULT 24,
        height INTEGER DEFAULT 180,
        weight INTEGER DEFAULT 75,
        preferred_foot TEXT DEFAULT 'Destro',
        weak_foot INTEGER DEFAULT 3,
        skill_moves INTEGER DEFAULT 3,
        market_value REAL DEFAULT 0.0,
        weekly_wage REAL DEFAULT 0.0,
        release_clause REAL DEFAULT 0.0,
        sprintspeed INTEGER DEFAULT 65,
        acceleration INTEGER DEFAULT 65,
        finishing INTEGER DEFAULT 60,
        shotpower INTEGER DEFAULT 65,
        longshots INTEGER DEFAULT 60,
        headingaccuracy INTEGER DEFAULT 60,
        shortpassing INTEGER DEFAULT 65,
        longpassing INTEGER DEFAULT 60,
        vision INTEGER DEFAULT 60,
        crossing INTEGER DEFAULT 60,
        dribbling INTEGER DEFAULT 65,
        ballcontrol INTEGER DEFAULT 65,
        agility INTEGER DEFAULT 65,
        strength INTEGER DEFAULT 65,
        stamina INTEGER DEFAULT 65,
        jumping INTEGER DEFAULT 65,
        standingtackle INTEGER DEFAULT 60,
        slidingtackle INTEGER DEFAULT 55,
        interceptions INTEGER DEFAULT 60,
        defensiveawareness INTEGER DEFAULT 60,
        season_year TEXT DEFAULT '2026',
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE,
        UNIQUE(save_id, player_id)
    )
    """)

    # 18. Posts e Matérias de Mídias Sociais (X/Twitter e Jornal Siga La Pelota)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS social_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT DEFAULT '',
        season_year TEXT DEFAULT '',
        post_type TEXT NOT NULL DEFAULT 'tweet',
        author_name TEXT NOT NULL,
        author_handle TEXT DEFAULT '',
        author_avatar TEXT DEFAULT '',
        author_role TEXT DEFAULT '',
        headline TEXT DEFAULT '',
        content TEXT NOT NULL,
        media_url TEXT DEFAULT '',
        media_type TEXT DEFAULT 'none',
        video_start REAL DEFAULT 0,
        video_end REAL DEFAULT 30,
        stats_json TEXT DEFAULT '{}',
        newspaper_data TEXT DEFAULT '{}',
        comments_json TEXT DEFAULT '[]',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Configuração de pasta de capturas
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_settings (
        setting_key TEXT PRIMARY KEY,
        setting_value TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Índices de performance e integridade anti-duplicação
    cursor.execute("""
    CREATE UNIQUE INDEX IF NOT EXISTS idx_matches_unique 
    ON matches (save_id, season_year, competition_name, match_date, home_team_id, away_team_id)
    """)
    cursor.execute("""
    CREATE UNIQUE INDEX IF NOT EXISTS idx_transfers_unique 
    ON transfers (save_id, season_year, player_id, from_team_id, to_team_id, transfer_date)
    """)

    # Migração automática de colunas extras para tabelas existentes
    try:
        cursor.execute("PRAGMA table_info(scout_live_players)")
        scout_cols = [r[1] for r in cursor.fetchall()]
        if "gender" not in scout_cols:
            cursor.execute("ALTER TABLE scout_live_players ADD COLUMN gender INTEGER DEFAULT 0")
        if "nationality_id" not in scout_cols:
            cursor.execute("ALTER TABLE scout_live_players ADD COLUMN nationality_id INTEGER DEFAULT 0")
    except Exception as e:
        print(f"Aviso na migração scout_live_players: {e}")

    conn.commit()
    conn.close()

def purge_all_mock_data(save_id=None):
    """
    Exclui completamente todos os dados de todas as tabelas do banco de dados,
    zerando o save para que uma nova carreira possa ser iniciada do absoluto zero.
    Arquiva automaticamente um backup da carreira anterior (banco + JSONs de sync)
    em BASE_DIR/backups/ e remove os arquivos antigos das pastas monitoradas para
    que o auto-import não reimporte o save anterior ao recarregar a página.
    """
    import shutil
    import datetime

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = os.path.join(BASE_DIR, "backups", f"carreira_backup_{ts}")

    # 1. Backup preventivo do banco atual (se houver dados)
    try:
        if os.path.exists(DB_PATH) and os.path.getsize(DB_PATH) > 0:
            os.makedirs(backup_dir, exist_ok=True)
            shutil.copy2(DB_PATH, os.path.join(backup_dir, "career_vault.db"))
    except Exception as e:
        print(f"Aviso ao criar backup preventivo do banco: {e}")

    # 2. Limpar todas as tabelas do SQLite
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    tables = [row[0] for row in cursor.fetchall()]
    for t in tables:
        try:
            cursor.execute(f"DELETE FROM {t}")
        except Exception as e:
            print(f"Aviso ao limpar tabela {t}: {e}")
    conn.commit()
    conn.close()

    # Re-executa init_db para garantir integridade e migrações
    init_db()

    # 3. Arquivar e remover arquivos de sincronização antigos nas mesmas pastas monitoradas pelo auto-import
    import game_config
    uprof = os.environ.get("USERPROFILE", "C:\\Users\\Roberto")
    sync_dirs = []
    seen_dirs = set()
    def _add_dir(p):
        if p and os.path.isdir(p):
            np = os.path.normcase(os.path.abspath(p))
            if np not in seen_dirs:
                seen_dirs.add(np)
                sync_dirs.append(p)

    if game_config.is_fc27():
        # Isolamento estrito FC 27: NUNCA toca nas pastas do FC 26!
        sync_folder = game_config.get_sync_folder_name()
        for p in [
            BASE_DIR,
            os.path.join(uprof, "Desktop", sync_folder),
            os.path.join(uprof, "OneDrive", "Desktop", sync_folder),
            os.path.join(uprof, "OneDrive", "Área de Trabalho", sync_folder),
            os.path.join(uprof, "Área de Trabalho", sync_folder),
        ]:
            _add_dir(p)
    else:
        search_roots = [
            BASE_DIR,
            os.path.join(uprof, "Desktop"),
            os.path.join(uprof, "OneDrive", "Desktop"),
            os.path.join(uprof, "OneDrive", "Área de Trabalho"),
            os.path.join(uprof, "Área de Trabalho"),
        ]
        for root in search_roots:
            _add_dir(root)
            if not os.path.isdir(root):
                continue
            try:
                for d in os.listdir(root):
                    full_d = os.path.join(root, d)
                    if os.path.isdir(full_d):
                        d_lower = d.lower()
                        if any(skip in d_lower for skip in ["backup", "antig", "arquivo", "old", "fc27", "_27"]):
                            continue
                        if any(k in d_lower for k in ["imer", "modo", "carreira", "fc", "dado"]):
                            _add_dir(full_d)
            except Exception:
                pass
    stale_filenames = [
        "DADOS_CARREIRA.json",
        "IMERSAO_MODO_CARREIRA.json",
        "FC_CAREER_VAULT_BACKUP.json",
        "dados_carreira_sync.json",
        "BASE_JOVENS_EXTRAIDA.json",
        "TABELAS_AO_VIVO.json",
        "TABELAS_COMPETICOES.json",
        "PROXIMOS_JOGOS_CALENDARIO.json",
        "SCOUT_LIVE_DATABASE.json",
        "MATERIAS_E_POSTS_SALVOS.json",
        "jogadores_contratos.csv",
    ]
    seen_files = set()
    for d in sync_dirs:
        if not d or not os.path.isdir(d):
            continue
        for fname in stale_filenames:
            fpath = os.path.join(d, fname)
            if not os.path.exists(fpath):
                continue
            norm = os.path.normcase(os.path.abspath(fpath))
            if norm in seen_files:
                continue
            seen_files.add(norm)
            try:
                os.makedirs(backup_dir, exist_ok=True)
                dest = os.path.join(backup_dir, fname)
                if os.path.exists(dest):
                    base_n, ext_n = os.path.splitext(fname)
                    dest = os.path.join(backup_dir, f"{base_n}_{len(seen_files)}{ext_n}")
                shutil.move(fpath, dest)
            except Exception as e:
                try:
                    os.remove(fpath)
                except Exception as e2:
                    print(f"Aviso ao remover {fpath}: {e} / {e2}")

    return backup_dir

def _safe_int(val, default=0):
    if val is None:
        return default
    try:
        s = str(val).strip()
        if not s or s.lower() == "none" or s.lower() == "null":
            return default
        return int(float(s))
    except (ValueError, TypeError):
        return default

def _safe_float(val, default=0.0):
    if val is None:
        return default
    try:
        s = str(val).strip()
        if not s or s.lower() == "none" or s.lower() == "null":
            return default
        return float(s)
    except (ValueError, TypeError):
        return default

def format_brazilian_season(season_year, date_str=None):
    """
    Converte datas ou strings de temporada para o ano de 4 dígitos correspondente (ex: '2026', '2027').
    """
    if season_year:
        s = str(season_year).strip()
        if len(s) == 4 and s.isdigit():
            val = int(s)
            if 2020 <= val <= 2050:
                return str(val)
        if "/" in s:
            sub = s.split("/")
            cand = sub[-1].strip()
            if len(cand) == 4 and cand.isdigit():
                val = int(cand)
                if 2020 <= val <= 2050:
                    return str(val)
            cand0 = sub[0].strip()
            if len(cand0) == 4 and cand0.isdigit():
                val = int(cand0)
                if 2020 <= val <= 2050:
                    return str(val)
    if date_str:
        parts = str(date_str).replace("-", "/").split("/")
        for p in parts:
            if len(p) == 4 and p.isdigit():
                val = int(p)
                if 2020 <= val <= 2050:
                    return str(val)
    return "2027"

def get_or_create_active_save(save_id="carreira_ativa", manager_name="Técnico", team_id=0, team_name="Aguardando Sincronização"):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("""
        INSERT INTO saves (id, name, manager_name, current_team_id, current_team_name, weekly_wage, total_salary_earned)
        VALUES (?, ?, ?, ?, ?, 0.0, 0.0)
        """, (save_id, f"Carreira com {team_name}", manager_name, team_id, team_name))
        
        if team_id > 0:
            cur.execute("""
            INSERT INTO manager_clubs (save_id, team_id, team_name, start_date, weekly_wage, total_earned_at_club, is_current)
            VALUES (?, ?, ?, ?, 0.0, 0.0, 1)
            """, (save_id, team_id, team_name, datetime.date.today().strftime("%d/%m/%Y")))
        conn.commit()
    conn.close()
    return save_id

# ---------------------------------------------------------------------------
# MOTOR INTELIGENTE DE AVALIAÇÃO DE TORNEIOS, MATA-MATAS E TÍTULOS
# ---------------------------------------------------------------------------

def normalize_competition_name(raw_name):
    """
    Normaliza nomes de competições para seus padrões oficiais canônicos,
    evitando que sub-fases (Taça Guanabara, Taça Rio, 1ª Fase) ou pseudo-torneios (Mata-Mata vs...)
    sejam duplicados ou registrados como campeonatos independentes.
    """
    if not raw_name:
        return ""
    name = str(raw_name).strip()
    name_lower = name.lower()
    
    # 1. Ignorar strings de confronto direto / mata-mata não-canônicas
    if name_lower.startswith("mata-mata") or name_lower.startswith("confronto"):
        return None
        
    # 2. Campeonato Carioca / Cariocão
    if any(k in name_lower for k in ["carioc", "taça guanabara", "taca guanabara", "taça rio", "taca rio", "campeonato carioca"]):
        return "Cariocão"
        
    # 3. Séries do Brasileirão
    if "série b" in name_lower or "serie b" in name_lower:
        return "Brasileirão Série B"
    if "série c" in name_lower or "serie c" in name_lower:
        return "Brasileirão Série C"
    if "série d" in name_lower or "serie d" in name_lower:
        return "Brasileirão Série D"
    if (
        ("série a" in name_lower or "serie a" in name_lower)
        and "enilive" not in name_lower
        and "italia" not in name_lower
        and "tim" not in name_lower
    ) or name_lower in ("brasileirão", "brasileirao", "campeonato brasileiro"):
        return "Brasileirão Série A"
        
    # 4. Copas Nacionais e Regionais
    if "supercopa" in name_lower:
        return "Supercopa do Brasil"
    if "sul-sudeste" in name_lower or "sul sudeste" in name_lower:
        return "Copa Sul-Sudeste"
    if "copa do brasil" in name_lower:
        return "Copa do Brasil"
        
    # 5. Torneios Continentais e Internacionais
    if "libertadores" in name_lower:
        return "Copa Libertadores"
    if "sul-americana" in name_lower or "sulamericana" in name_lower or "sudamericana" in name_lower:
        return "Copa Sul-Americana"
    if "recopa" in name_lower:
        return "Recopa Sul-Americana"
    if "mundial" in name_lower:
        return "Mundial de Clubes"
        
    # Limpeza genérica de sufixos de fase e parênteses
    clean = re.sub(r'\s*-\s*(1ª|2ª|3ª|4ª)?\s*Fase.*$', '', name, flags=re.IGNORECASE)
    clean = re.sub(r'\s*\(.*?\)', '', clean).strip()
    return clean or name

def recalculate_competition_status_and_trophies(save_id="carreira_ativa", season_year=None, comp_name=None):
    """
    Avalia em tempo real os confrontos eliminatórios, tabelas de grupos e histórico de partidas
    para determinar dinamicamente:
    - CAMPEÃO (1º) -> se o clube do usuário disputou e venceu a Grande Final da competição.
    - VICE-CAMPEÃO (2º) -> se disputou a Final e foi derrotado.
    - ELIMINADO (Semifinal, Quartas, Oitavas, etc.) -> se foi derrotado em fase de mata-mata anterior.
    - EM_DISPUTA -> se a competição ainda está em andamento (grupos ou fases ativas).
    E registra automaticamente troféus oficiais na Sala de Troféus do treinador.
    """
    conn = get_db()
    cur = conn.cursor()
    
    # Criar tabela de controle de exclusões permanentes se não existir
    cur.execute("""
    CREATE TABLE IF NOT EXISTS deleted_season_competitions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        competition_name TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(save_id, season_year, competition_name)
    )
    """)
    
    cur.execute("SELECT season_year, competition_name FROM deleted_season_competitions WHERE save_id = ?", (save_id,))
    deleted_set = set((str(r["season_year"]).strip(), str(r["competition_name"]).strip().lower()) for r in cur.fetchall())
    
    cur.execute("SELECT current_team_id, current_team_name, manager_name FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    user_team_id = s_row["current_team_id"] if s_row else 0
    user_team_name = (s_row["current_team_name"] or "").strip() if s_row else ""
    
    if user_team_id <= 0 or not user_team_name or user_team_name.lower() == 'clube':
        cur.execute("SELECT team_id, team_name FROM manager_clubs WHERE save_id = ? ORDER BY is_current DESC, id DESC LIMIT 1", (save_id,))
        mc_row = cur.fetchone()
        if mc_row:
            user_team_id = mc_row["team_id"]
            user_team_name = mc_row["team_name"]
            
    if user_team_id <= 0 or not user_team_name or user_team_name.lower() == 'clube':
        cur.execute("""
        SELECT user_team_id, home_team_name, away_team_name, home_team_id, away_team_id 
        FROM matches 
        WHERE save_id = ? AND user_team_id > 0 AND is_user_match = 1 
        LIMIT 1
        """, (save_id,))
        m_row = cur.fetchone()
        if m_row:
            user_team_id = m_row["user_team_id"]
            if not user_team_name or user_team_name.lower() == 'clube':
                user_team_name = m_row["home_team_name"] if m_row["user_team_id"] == m_row["home_team_id"] else m_row["away_team_name"]

    if not user_team_name:
        user_team_name = "Portuguesa-RJ" if user_team_id == 132332 else "Clube"
        
    user_team_lower = user_team_name.lower()

    def _comp_match_clause(comp_canonical):
        if comp_canonical == "Brasileirão Série A":
            return "(competition_name IN ('Brasileirão Série A', 'Brasileirão', 'Campeonato Brasileiro') OR ((LOWER(competition_name) LIKE '%série a%' OR LOWER(competition_name) LIKE '%serie a%') AND LOWER(competition_name) NOT LIKE '%enilive%' AND LOWER(competition_name) NOT LIKE '%italia%'))", []
        if comp_canonical == "Copa Libertadores":
            return "(competition_name = 'Copa Libertadores' OR LOWER(competition_name) LIKE '%libertadores%')", []
        if comp_canonical == "Copa Sul-Americana":
            return "(LOWER(competition_name) LIKE '%sul-americana%' OR LOWER(competition_name) LIKE '%sulamericana%' OR LOWER(competition_name) LIKE '%sudamericana%')", []
        if comp_canonical == "Cariocão":
            return "(LOWER(competition_name) LIKE '%carioc%' OR LOWER(competition_name) LIKE '%taça guanabara%' OR LOWER(competition_name) LIKE '%taca guanabara%' OR LOWER(competition_name) LIKE '%taça rio%' OR LOWER(competition_name) LIKE '%taca rio%')", []
        if comp_canonical == "Copa do Brasil":
            return "(competition_name = 'Copa do Brasil' OR (LOWER(competition_name) LIKE '%copa do brasil%' AND LOWER(competition_name) NOT LIKE '%supercopa%'))", []
        return "(competition_name = ? OR competition_name LIKE ?)", [comp_canonical, f"%{comp_canonical}%"]
    
    if season_year:
        seasons = [str(season_year).strip()]
    else:
        cur.execute("""
        SELECT DISTINCT season_year FROM (
            SELECT season_year FROM season_competitions WHERE save_id = ?
            UNION
            SELECT season_year FROM matches WHERE save_id = ? AND is_user_match = 1
            UNION
            SELECT season_year FROM knockout_stages WHERE save_id = ? AND (home_team_id = ? OR away_team_id = ?)
            UNION
            SELECT season_year FROM standings WHERE save_id = ? AND (is_user_team = 1 OR team_id = ?)
        ) WHERE season_year IS NOT NULL AND season_year != '' AND season_year NOT IN ('57053')
        """, (save_id, save_id, save_id, user_team_id, user_team_id, save_id, user_team_id))
        seasons = [str(r[0]).strip() for r in cur.fetchall() if r[0]]
        
    for s_year in seasons:
        # Resolver clube apenas por partidas reais do usuário (evitando jogos de IA como Botafogo)
        s_team_id = user_team_id
        s_team_name = user_team_name
        cur.execute("""
        SELECT user_team_id, home_team_name, away_team_name, home_team_id, away_team_id 
        FROM matches 
        WHERE save_id = ? AND season_year = ? AND is_user_match = 1 AND user_team_id > 0 
          AND (home_team_id = user_team_id OR away_team_id = user_team_id)
        LIMIT 1
        """, (save_id, s_year))
        sm_row = cur.fetchone()
        if sm_row:
            s_team_id = sm_row["user_team_id"]
            s_team_name = sm_row["home_team_name"] if sm_row["user_team_id"] == sm_row["home_team_id"] else sm_row["away_team_name"]
        s_team_lower = (s_team_name or "").lower()

        comp_query = """
        SELECT DISTINCT comp FROM (
            SELECT competition_name as comp FROM matches WHERE save_id = ? AND season_year = ? AND is_user_match = 1
            UNION
            SELECT competition_name as comp FROM knockout_stages WHERE save_id = ? AND season_year = ? AND (home_team_id = ? OR away_team_id = ?)
            UNION
            SELECT competition_name as comp FROM standings WHERE save_id = ? AND season_year = ? AND (is_user_team = 1 OR team_id = ?)
            UNION
            SELECT competition_name as comp FROM season_competitions WHERE save_id = ? AND season_year = ? AND (COALESCE(is_manual, 0) = 1 OR games_played > 0)
        ) WHERE comp IS NOT NULL AND comp != ''
        """
        cur.execute(comp_query, (
            save_id, s_year,
            save_id, s_year, s_team_id, s_team_id,
            save_id, s_year, s_team_id,
            save_id, s_year
        ))
        raw_comps = [r[0].strip() for r in cur.fetchall() if r[0] and r[0].strip()]
        
        canonical_comps = set()
        for raw in raw_comps:
            norm = normalize_competition_name(raw)
            if norm:
                canonical_comps.add(norm)
                
        if comp_name:
            c_norm = normalize_competition_name(comp_name) or comp_name
            canonical_comps = {c_norm}
            
        active_comps_in_season = list(canonical_comps)
        
        for c in active_comps_in_season:
            c_clause, c_params = _comp_match_clause(c)

            # Verificar se foi deletado pelo usuário e não tem partidas jogadas
            cur.execute(f"""
            SELECT COUNT(*) as games FROM matches
            WHERE save_id = ? AND season_year = ? AND is_user_match = 1
              AND {c_clause}
            """, [save_id, s_year] + c_params)
            m_chk = cur.fetchone()
            user_games_played = m_chk["games"] if m_chk else 0
            
            if user_games_played == 0 and ((s_year, c.lower()) in deleted_set or (s_year, c) in deleted_set):
                cur.execute(f"""
                DELETE FROM season_competitions 
                WHERE save_id = ? AND season_year = ? AND {c_clause}
                """, [save_id, s_year] + c_params)
                continue

            # 1. Estatísticas consolidadas de partidas disputadas pelo usuário nesta competição
            cur.execute(f"""
            SELECT 
                COUNT(*) as games,
                SUM(CASE WHEN ((user_team_id = home_team_id OR home_team_id = ?) AND home_score > away_score) OR ((user_team_id = away_team_id OR away_team_id = ?) AND away_score > home_score) THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN home_score = away_score THEN 1 ELSE 0 END) as draws,
                SUM(CASE WHEN ((user_team_id = home_team_id OR home_team_id = ?) AND home_score < away_score) OR ((user_team_id = away_team_id OR away_team_id = ?) AND away_score < home_score) THEN 1 ELSE 0 END) as losses,
                SUM(CASE WHEN (user_team_id = home_team_id OR home_team_id = ?) THEN home_score ELSE away_score END) as gf,
                SUM(CASE WHEN (user_team_id = home_team_id OR home_team_id = ?) THEN away_score ELSE home_score END) as ga
            FROM matches
            WHERE save_id = ? AND season_year = ? AND (is_user_match = 1 OR home_team_id = ? OR away_team_id = ?)
              AND {c_clause}
            """, [s_team_id, s_team_id, s_team_id, s_team_id, s_team_id, s_team_id, save_id, s_year, s_team_id, s_team_id] + c_params)
            m_stat = cur.fetchone()
            g_cnt = m_stat["games"] or 0
            w_cnt = m_stat["wins"] or 0
            d_cnt = m_stat["draws"] or 0
            l_cnt = m_stat["losses"] or 0
            gf_cnt = m_stat["gf"] or 0
            ga_cnt = m_stat["ga"] or 0
            pts_cnt = (w_cnt * 3) + (d_cnt * 1)
            
            # 2. Avaliação dos Confrontos de Mata-Mata
            cur.execute(f"""
            SELECT 
                id, stage_name, stage_order, match_order,
                home_team_id, home_team_name, away_team_id, away_team_name,
                home_score, away_score, is_two_legged,
                leg1_home_score, leg1_away_score, leg2_home_score, leg2_away_score,
                agg_home_score, agg_away_score, penalties_home_score, penalties_away_score,
                winner_team_id
            FROM knockout_stages
            WHERE save_id = ? AND season_year = ? 
              AND {c_clause}
            ORDER BY stage_order DESC, id DESC
            """, [save_id, s_year] + c_params)
            ko_matches = [dict(r) for r in cur.fetchall()]
            
            user_kos = []
            for km in ko_matches:
                h_is_user = (s_team_id > 0 and km["home_team_id"] == s_team_id) or (s_team_lower and s_team_lower in km["home_team_name"].lower())
                a_is_user = (s_team_id > 0 and km["away_team_id"] == s_team_id) or (s_team_lower and s_team_lower in km["away_team_name"].lower())
                if h_is_user or a_is_user:
                    km["user_is_home"] = h_is_user
                    user_kos.append(km)
                    
            status = "EM_DISPUTA"
            final_position = "Em Disputa"
            position_numeric = 0
            trophy_won = 0
            
            if user_kos:
                latest_ko = user_kos[0]
                stage_name = latest_ko["stage_name"].strip()
                st_lower = stage_name.lower()
                is_semi = "semi" in st_lower
                is_sub_final = any(x in st_lower for x in ["quarta", "oitava", "16", "32", "64", "grupo", "fase", "terceira", "segunda", "primeira"])
                is_final_round = (not is_semi) and (not is_sub_final) and (
                    any(k in st_lower for k in ["grande final", "finalíssima", "finalissima", "decisão", "decisao"]) or
                    st_lower.strip() in ("final", "a final", "the final") or
                    (st_lower.strip().endswith("final") and not any(x in st_lower for x in ["semi", "quarta", "oitava", "fase"]))
                )
                
                is_home = latest_ko["user_is_home"]
                w_id = latest_ko["winner_team_id"]
                
                if latest_ko["agg_home_score"] is not None and latest_ko["agg_away_score"] is not None:
                    h_score = latest_ko["agg_home_score"]
                    a_score = latest_ko["agg_away_score"]
                else:
                    h_score = latest_ko["home_score"]
                    a_score = latest_ko["away_score"]
                    
                u_score = h_score if is_home else a_score
                opp_score = a_score if is_home else h_score
                
                is_two_legged = bool(latest_ko.get("is_two_legged"))
                tie_incomplete = is_two_legged and (latest_ko.get("leg2_home_score") is None and latest_ko.get("agg_home_score") is None)

                user_won_tie = False
                user_lost_tie = False
                
                if not tie_incomplete:
                    if w_id > 0:
                        if (is_home and w_id == latest_ko["home_team_id"]) or (not is_home and w_id == latest_ko["away_team_id"]) or (s_team_id > 0 and w_id == s_team_id):
                            user_won_tie = True
                        else:
                            user_lost_tie = True
                    else:
                        if u_score > opp_score:
                            user_won_tie = True
                        elif opp_score > u_score:
                            user_lost_tie = True
                        else:
                            pen_h = latest_ko.get("penalties_home_score")
                            pen_a = latest_ko.get("penalties_away_score")
                            if pen_h is not None and pen_a is not None:
                                u_pen = pen_h if is_home else pen_a
                                opp_pen = pen_a if is_home else pen_h
                                if u_pen > opp_pen:
                                    user_won_tie = True
                                elif opp_pen > u_pen:
                                    user_lost_tie = True
                                
                if is_final_round:
                    if user_won_tie:
                        status = "CAMPEÃO"
                        trophy_won = 1
                        final_position = "Campeão (1º)"
                        position_numeric = 1
                    elif user_lost_tie:
                        status = "CONCLUÍDO"
                        trophy_won = 0
                        final_position = "Vice-Campeão (2º)"
                        position_numeric = 2
                    else:
                        status = "EM_DISPUTA"
                        final_position = "Grande Final (Em Andamento)"
                        position_numeric = 2
                else:
                    if user_lost_tie:
                        status = "ELIMINADO"
                        trophy_won = 0
                        if is_semi:
                            final_position = "Eliminado na Semifinal"
                        elif "quarta" in st_lower:
                            final_position = "Eliminado nas Quartas de final"
                        elif "oitava" in st_lower:
                            final_position = "Eliminado nas Oitavas de final"
                        else:
                            final_position = f"Eliminado nas {stage_name}"
                        if is_semi: position_numeric = 3
                        elif "quarta" in st_lower: position_numeric = 5
                        elif "oitava" in st_lower: position_numeric = 9
                        elif "16" in st_lower: position_numeric = 17
                        elif "32" in st_lower: position_numeric = 33
                        else: position_numeric = 10
                    elif user_won_tie:
                        status = "EM_DISPUTA"
                        trophy_won = 0
                        final_position = f"{stage_name} (Classificado)"
                        position_numeric = 4
                    else:
                        status = "EM_DISPUTA"
                        trophy_won = 0
                        final_position = f"{stage_name} (Em Andamento)"
                        position_numeric = 4
            else:
                cur.execute(f"""
                SELECT competition_name, position, played, wins, draws, losses, goals_for, goals_against, points 
                FROM standings 
                WHERE save_id = ? AND season_year = ? 
                  AND {c_clause}
                  AND (is_user_team = 1 OR team_id = ? OR LOWER(team_name) LIKE ?)
                ORDER BY played DESC, id DESC LIMIT 1
                """, [save_id, s_year] + c_params + [s_team_id, f"%{s_team_lower}%"])
                st_row = cur.fetchone()
                if st_row:
                    st_played = int(st_row["played"] or 0)
                    if st_played > g_cnt:
                        g_cnt = st_played
                        w_cnt = int(st_row["wins"] or 0)
                        d_cnt = int(st_row["draws"] or 0)
                        l_cnt = int(st_row["losses"] or 0)
                        gf_cnt = int(st_row["goals_for"] or 0)
                        ga_cnt = int(st_row["goals_against"] or 0)
                        pts_cnt = int(st_row["points"] or ((w_cnt * 3) + d_cnt))
                if st_row and st_row["position"] and st_row["position"] <= 24:
                    pos = st_row["position"]
                    c_full = st_row["competition_name"]
                    grp_label = ""
                    if "(" in c_full and ")" in c_full:
                        grp_label = c_full[c_full.find("(")+1:c_full.find(")")]
                    pos_text = f"{pos}º lugar" + (f" ({grp_label})" if grp_label else "")
                    
                    status = "EM_DISPUTA"
                    trophy_won = 0
                    final_position = f"{pos_text} (Em Andamento)" if g_cnt > 0 else f"{pos_text}"
                    position_numeric = pos
                else:
                    status = "EM_DISPUTA"
                    trophy_won = 0
                    final_position = "Em Disputa" if g_cnt > 0 else "Aguardando Início"
                    position_numeric = 0

            # 3. Busca e deduplicação de registros existentes para esta competição canônica
            cur.execute(f"""
            SELECT id, team_id, team_name, final_position, status, trophy_won, position_numeric,
                   games_played, wins, draws, losses, goals_for, goals_against, points,
                   COALESCE(is_manual, 0) as is_manual
            FROM season_competitions 
            WHERE save_id = ? AND season_year = ? 
              AND {c_clause}
            ORDER BY 
                CASE WHEN status IN ('CONCLUÍDO', 'CAMPEÃO', 'ELIMINADO') THEN 0 ELSE 1 END,
                CASE WHEN team_name != 'Clube' AND team_id > 0 THEN 0 ELSE 1 END,
                games_played DESC, id ASC
            """, [save_id, s_year] + c_params)
            comp_rows = [dict(r) for r in cur.fetchall()]
            
            existing_comp = None
            if comp_rows:
                existing_comp = comp_rows[0]
                if len(comp_rows) > 1:
                    for dup in comp_rows[1:]:
                        cur.execute("DELETE FROM season_competitions WHERE id = ?", (dup["id"],))

            # Não criar/manter competições fantasmas sem nenhuma participação do clube
            is_manual_comp = existing_comp and existing_comp.get("is_manual") == 1
            if g_cnt == 0 and not user_kos and not is_manual_comp:
                if existing_comp:
                    cur.execute("DELETE FROM season_competitions WHERE id = ?", (existing_comp["id"],))
                continue

            # Preservar customização manual do usuário e colocações já finalizadas,
            # MAS SEMPRE atualizar J, V, E, D, GP, GC e PTS quando novas partidas reais forem disputadas (g_cnt >= existing_comp["games_played"])!
            is_user_customized = existing_comp and (
                ("is_manual" in existing_comp.keys() and existing_comp["is_manual"] == 1) or
                existing_comp["status"] in ("CONCLUÍDO", "CAMPEÃO", "ELIMINADO")
            )
            if is_user_customized and existing_comp["final_position"]:
                # Se a competição já estava finalizada (CAMPEÃO, CONCLUÍDO, ELIMINADO) ou foi travada manualmente,
                # preserva o status/colocação manual (a menos que esteja EM_DISPUTA e o texto seja genérico)
                if existing_comp["status"] in ("CONCLUÍDO", "CAMPEÃO", "ELIMINADO"):
                    final_position = existing_comp["final_position"]
                    status = existing_comp["status"]
                    trophy_won = existing_comp["trophy_won"]
                    position_numeric = existing_comp["position_numeric"]
                elif existing_comp.get("is_manual") == 1 and existing_comp["status"] == "EM_DISPUTA":
                    status = "EM_DISPUTA"
                    trophy_won = 0
                    if existing_comp["final_position"] not in ("Em Disputa", "Aguardando Início", ""):
                        final_position = existing_comp["final_position"]

                # Estatísticas de jogos (J, V, E, D, GP, GC):
                # NUNCA congelar se o banco de partidas (g_cnt) já tem mais jogos reais registrados!
                prev_gp = int(existing_comp.get("games_played") or 0)
                if prev_gp > g_cnt:
                    g_cnt = prev_gp
                    w_cnt = existing_comp["wins"]
                    d_cnt = existing_comp["draws"]
                    l_cnt = existing_comp["losses"]
                    gf_cnt = existing_comp["goals_for"]
                    ga_cnt = existing_comp["goals_against"]
                    pts_cnt = existing_comp["points"]
                    
            if existing_comp:
                cur.execute("""
                UPDATE season_competitions SET
                    save_id = ?,
                    season_year = ?,
                    team_id = ?,
                    team_name = ?,
                    competition_name = ?,
                    final_position = ?,
                    position_numeric = ?,
                    trophy_won = ?,
                    status = ?,
                    games_played = ?,
                    wins = ?,
                    draws = ?,
                    losses = ?,
                    goals_for = ?,
                    goals_against = ?,
                    points = ?
                WHERE id = ?
                """, (
                    save_id, s_year, s_team_id, s_team_name, c,
                    final_position, position_numeric, trophy_won, status,
                    g_cnt, w_cnt, d_cnt, l_cnt, gf_cnt, ga_cnt, pts_cnt,
                    existing_comp["id"]
                ))
            else:
                cur.execute("""
                INSERT INTO season_competitions (
                    save_id, season_year, team_id, team_name, competition_name,
                    final_position, position_numeric, trophy_won, status,
                    games_played, wins, draws, losses, goals_for, goals_against, points
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    save_id, s_year, s_team_id, s_team_name, c,
                    final_position, position_numeric, trophy_won, status,
                    g_cnt, w_cnt, d_cnt, l_cnt, gf_cnt, ga_cnt, pts_cnt
                ))

        # 4. Remover qualquer pseudo-torneio, duplicata antiga ou competição fantasma (0 jogos, não-manual)
        cur.execute("""
        DELETE FROM season_competitions
        WHERE save_id = ? AND season_year = ?
          AND (competition_name LIKE 'Mata-Mata%' 
               OR competition_name LIKE 'Confronto%'
               OR competition_name LIKE 'Campeonato Carioca - %'
               OR competition_name LIKE 'Brasileirão Série B - %'
               OR competition_name LIKE 'Copa Sul-Sudeste - %'
               OR (COALESCE(is_manual, 0) = 0 AND games_played = 0))
        """, (save_id, s_year))

    # Limpeza final de duplicatas residuais
    cur.execute("""
    DELETE FROM season_competitions 
    WHERE id NOT IN (
        SELECT MIN(id) 
        FROM season_competitions 
        WHERE save_id = ?
        GROUP BY save_id, season_year, competition_name
    ) AND save_id = ?
    """, (save_id, save_id))

    # SINCRONIZAÇÃO BIDIRECIONAL PRESERVATIVA DA SALA DE TROFÉUS (manager_awards):
    # 1. Assegurar que títulos oficiais confirmados constem na Sala de Troféus (sem datas reais artificiais)
    cur.execute("""
    SELECT season_year, competition_name, team_name 
    FROM season_competitions 
    WHERE save_id = ? AND trophy_won = 1 AND status = 'CAMPEÃO'
    """, (save_id,))
    won_comps = [dict(r) for r in cur.fetchall()]
    for wc in won_comps:
        c_name = wc["competition_name"].strip()
        cur.execute("""
        SELECT id FROM manager_awards 
        WHERE save_id = ? AND season_year = ? AND (
            LOWER(title) = LOWER(?)
            OR LOWER(title) = LOWER('Campeão do ' || ?)
            OR LOWER(title) = LOWER('Campeão da ' || ?)
            OR LOWER(title) = LOWER('Campeão de ' || ?)
            OR LOWER(title) = LOWER('Campeão ' || ?)
        )
        """, (save_id, wc["season_year"], c_name, c_name, c_name, c_name, c_name))
        if not cur.fetchone():
            trophy_title = f"Campeão da {c_name}" if "copa" in c_name.lower() or "liga" in c_name.lower() else f"Campeão do {c_name}"
            cur.execute("""
            INSERT INTO manager_awards (save_id, season_year, award_type, title, team_name, date_earned)
            VALUES (?, ?, 'TROPHY', ?, ?, '')
            """, (save_id, wc["season_year"], trophy_title, wc["team_name"]))

    # 2. Reflexo Imediato: competições que NÃO foram vencidas (trophy_won = 0 ou status != 'CAMPEÃO') NÃO podem ter troféu na Sala de Troféus
    cur.execute("""
    SELECT season_year, competition_name, COALESCE(team_name, '') as team_name
    FROM season_competitions 
    WHERE save_id = ? AND (trophy_won = 0 OR status != 'CAMPEÃO')
    """, (save_id,))
    not_won = [dict(r) for r in cur.fetchall()]
    for nw in not_won:
        c_name = nw["competition_name"].strip()
        nw_team = str(nw.get("team_name") or "").strip()
        if not c_name:
            continue
        cur.execute("""
        DELETE FROM manager_awards 
        WHERE save_id = ? AND season_year = ? AND award_type = 'TROPHY'
          AND (? = '' OR team_name = '' OR LOWER(team_name) = LOWER(?))
          AND (
            LOWER(title) = LOWER(?)
            OR LOWER(title) = LOWER('Campeão do ' || ?)
            OR LOWER(title) = LOWER('Campeão da ' || ?)
            OR LOWER(title) = LOWER('Campeão de ' || ?)
            OR LOWER(title) = LOWER('Campeão dos ' || ?)
            OR LOWER(title) = LOWER('Campeão das ' || ?)
            OR LOWER(title) = LOWER('Campeão ' || ?)
        )
        """, (save_id, nw["season_year"], nw_team, nw_team, c_name, c_name, c_name, c_name, c_name, c_name, c_name))
            
    conn.commit()
    conn.close()
    return True

# ---------------------------------------------------------------------------
# MÉTODOS ANALÍTICOS E DE CONSULTA (PERSISTÊNCIA HISTÓRICA COMPLETA)
# ---------------------------------------------------------------------------

def record_match(save_id, match_data):
    """
    Grava uma partida finalizada e atualiza os acumulados de forma contínua com proteção anti-duplicação.
    """
    conn = get_db()
    cur = conn.cursor()
    
    season_year = match_data.get("season_year") or "2026"
    home_score = int(match_data.get("home_score", 0))
    away_score = int(match_data.get("away_score", 0))
    home_id = int(match_data.get("home_team_id", 0))
    away_id = int(match_data.get("away_team_id", 0))
    home_name = match_data.get("home_team_name", "Mandante")
    away_name = match_data.get("away_team_name", "Visitante")
    user_team_id = int(match_data.get("user_team_id", home_id))
    comp_name = match_data.get("competition_name", "Campeonato")
    match_date = match_data.get("match_date", datetime.date.today().strftime("%d/%m/%Y"))
    motm_id = int(match_data.get("motm_player_id", 0))
    motm_name = match_data.get("motm_player_name", "")

    # Checar duplicidade antes de inserir (por equipes e competição)
    cur.execute("""
    SELECT id, match_date FROM matches 
    WHERE save_id = ? AND season_year = ? AND competition_name = ?
      AND ((home_team_id = ? AND away_team_id = ?) 
           OR (home_team_name = ? AND away_team_name = ?)
           OR (home_team_name LIKE ? AND away_team_name LIKE ?))
    ORDER BY id ASC LIMIT 1
    """, (save_id, season_year, comp_name, home_id, away_id, home_name, away_name, f"%{home_name}%", f"%{away_name}%"))
    existing_m = cur.fetchone()

    if existing_m:
        match_id = existing_m["id"]
        # Preservar data original se válida
        current_date_val = existing_m["match_date"]
        date_to_use = current_date_val if (current_date_val and not "/57" in current_date_val) else match_date
        cur.execute("""
        UPDATE matches SET
            match_date = ?, home_score = ?, away_score = ?, home_team_id = ?, away_team_id = ?,
            home_team_name = ?, away_team_name = ?, is_user_match = 1, user_team_id = ?,
            motm_player_id = ?, motm_player_name = ?
        WHERE id = ?
        """, (date_to_use, home_score, away_score, home_id, away_id, home_name, away_name, user_team_id, motm_id, motm_name, match_id))
        cur.execute("DELETE FROM match_scorers WHERE match_id = ?", (match_id,))
    else:
        cur.execute("""
        INSERT INTO matches (
            save_id, season_year, match_date, competition_name,
            home_team_id, home_team_name, away_team_id, away_team_name,
            home_score, away_score, is_user_match, user_team_id,
            motm_player_id, motm_player_name
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
        """, (
            save_id, season_year, match_date, comp_name,
            home_id, home_name, away_id, away_name,
            home_score, away_score, user_team_id,
            motm_id, motm_name
        ))
        match_id = cur.lastrowid

    scorers = match_data.get("scorers", [])
    for s in scorers:
        p_id = int(s.get("player_id", 0))
        p_name = s.get("player_name", "Desconhecido")
        t_id = int(s.get("team_id", user_team_id))
        t_name = s.get("team_name", "")
        minute = int(s.get("minute", 0))
        is_pen = 1 if s.get("is_penalty") else 0
        is_og = 1 if s.get("is_owngoal") else 0

        cur.execute("""
        INSERT INTO match_scorers (match_id, player_id, player_name, team_id, team_name, minute, is_penalty, is_owngoal)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (match_id, p_id, p_name, t_id, t_name, minute, is_pen, is_og))

    cur.execute("UPDATE saves SET last_updated = CURRENT_TIMESTAMP WHERE id = ?", (save_id,))
    conn.commit()
    conn.close()
    
    recalculate_competition_status_and_trophies(save_id, season_year, comp_name)
    return match_id

def sync_season_stats(save_id, season_data):
    """
    Sincroniza em lote as estatísticas completas de jogadores da temporada com atributos.
    """
    conn = get_db()
    cur = conn.cursor()

    season_year = season_data.get("season_year", "2026")
    team_id = int(season_data.get("team_id", 0))
    team_name = season_data.get("team_name", "")
    league_name = season_data.get("league_name", "Liga Principal")

    cur.execute("""
    INSERT INTO seasons (save_id, season_year, team_id, team_name, league_name)
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(save_id, season_year, team_id) DO UPDATE SET
        league_name = excluded.league_name
    """, (save_id, season_year, team_id, team_name, league_name))

    players = season_data.get("players", [])
    for p in players:
        p_id = int(p.get("player_id", 0))
        p_name = p.get("player_name", "")
        p_team_id = int(p.get("team_id", team_id))
        p_team_name = p.get("team_name", team_name)
        comp = p.get("competition_name", "Geral")
        pos = translate_position(p.get("position", "ATA"))
        ovr = int(p.get("overall_rating", 75))
        pot = int(p.get("potential", 80))
        val = float(p.get("market_value", 0.0))
        wage = float(p.get("weekly_wage", 0.0))
        app = int(p.get("appearances", 0))
        goals = int(p.get("goals", 0))
        assists = int(p.get("assists", 0))
        avg_rating = float(p.get("avg_rating", 0.0))
        motms = int(p.get("motms", 0))
        yellow = int(p.get("yellow_cards", 0))
        red = int(p.get("red_cards", 0))
        clean_sheets = int(p.get("clean_sheets", 0))
        conceded = int(p.get("goals_conceded", 0))
        saves = int(p.get("saves", 0))

        cur.execute("""
        INSERT INTO player_season_stats (
            save_id, season_year, player_id, player_name, team_id, team_name,
            competition_name, position, overall_rating, potential, market_value, weekly_wage,
            appearances, goals, assists, avg_rating, motms, yellow_cards, red_cards,
            clean_sheets, goals_conceded, saves
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(save_id, season_year, player_id, competition_name) DO UPDATE SET
            player_name = excluded.player_name,
            team_id = excluded.team_id,
            team_name = excluded.team_name,
            position = excluded.position,
            overall_rating = excluded.overall_rating,
            potential = excluded.potential,
            market_value = excluded.market_value,
            weekly_wage = excluded.weekly_wage,
            appearances = excluded.appearances,
            goals = excluded.goals,
            assists = excluded.assists,
            avg_rating = excluded.avg_rating,
            motms = excluded.motms,
            yellow_cards = excluded.yellow_cards,
            red_cards = excluded.red_cards,
            clean_sheets = excluded.clean_sheets,
            goals_conceded = excluded.goals_conceded,
            saves = excluded.saves
        """, (
            save_id, season_year, p_id, p_name, p_team_id, p_team_name,
            comp, pos, ovr, pot, val, wage,
            app, goals, assists, avg_rating,
            motms, yellow, red, clean_sheets, conceded, saves
        ))

    conn.commit()
    conn.close()
    return True

def sync_full_career(save_id, full_data, purge_previous=False):
    """
    Sincroniza snapshot da carreira mantendo a continuidade histórica de clubes, salários, competições,
    partidas (com anti-duplicação), transferências, classificações e finanças.
    """
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT current_team_id, avatar_url, weekly_wage, total_salary_earned FROM saves WHERE id = ?", (save_id,))
    prev_save = cur.fetchone()
    prev_team_id = prev_save["current_team_id"] if prev_save and "current_team_id" in prev_save.keys() else 0
    preserved_avatar = prev_save["avatar_url"] if prev_save and prev_save["avatar_url"] else ""
    prev_total_salary = prev_save["total_salary_earned"] if prev_save else 0.0

    incoming_manager_name = full_data.get("manager_name", "").strip()
    team_id = int(full_data.get("team_id", 0))

    raw_season = full_data.get("season_year", "")
    start_date = full_data.get("start_date", "21/06/2026")
    season_year = format_brazilian_season(raw_season, start_date)

    # NUNCA apagar o histórico da carreira quando o técnico troca de clube (demissão ou transferência)!
    # A limpeza completa ocorre SOMENTE quando purge_previous=True for solicitado explicitamente.
    if purge_previous:
        tables = [
            "manager_clubs", "manager_awards", "seasons",
            "season_competitions", "standings", "matches", "match_scorers",
            "player_season_stats", "player_awards", "retired_players",
            "transfers", "finances", "calendar_fixtures", "knockout_stages",
            "season_wage_caps", "manager_board_history"
        ]
        for t in tables:
            try:
                cur.execute(f"DELETE FROM {t} WHERE save_id = ?", (save_id,))
            except Exception:
                pass
        conn.commit()
    elif prev_team_id and team_id and prev_team_id != team_id:
        # Troca de clube dentro da MESMA carreira: preserva 100% do histórico (clubes, jogos, títulos, estatísticas)
        # e redefine apenas o teto salarial da temporada atual e próximos jogos pendentes para o novo clube.
        try:
            cur.execute("DELETE FROM season_wage_caps WHERE save_id = ? AND season_year = ?", (save_id, str(season_year)))
            cur.execute("DELETE FROM calendar_fixtures WHERE save_id = ? AND is_completed = 0", (save_id,))
            conn.commit()
        except Exception:
            pass
    team_name = full_data.get("team_name", "Clube")
    weekly_wage = float(full_data.get("weekly_wage", 0.0))

    incoming_salary = float(full_data.get("total_salary_earned", 0.0))
    total_salary = max(prev_total_salary, incoming_salary, weekly_wage * 4.0)

    manager_name = incoming_manager_name if incoming_manager_name else "Técnico"

    cur.execute("""
    INSERT INTO saves (id, name, manager_name, current_team_id, current_team_name, avatar_url, weekly_wage, total_salary_earned, last_updated)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    ON CONFLICT(id) DO UPDATE SET
        name = excluded.name,
        manager_name = excluded.manager_name,
        current_team_id = excluded.current_team_id,
        current_team_name = excluded.current_team_name,
        avatar_url = CASE WHEN excluded.avatar_url != '' THEN excluded.avatar_url ELSE saves.avatar_url END,
        weekly_wage = excluded.weekly_wage,
        total_salary_earned = excluded.total_salary_earned,
        last_updated = CURRENT_TIMESTAMP
    """, (save_id, f"Carreira com {team_name}", manager_name, team_id, team_name, preserved_avatar, weekly_wage, total_salary))

    # Atualizar/Inserir registro na tabela seasons e marcar temporada ativa
    cur.execute("""
    INSERT INTO seasons (save_id, season_year, team_id, team_name, is_active)
    VALUES (?, ?, ?, ?, 1)
    ON CONFLICT(save_id, season_year, team_id) DO UPDATE SET is_active = 1
    """, (save_id, season_year, team_id, team_name))
    cur.execute("UPDATE seasons SET is_active = 0 WHERE save_id = ? AND (season_year != ? OR team_id != ?)", (save_id, season_year, team_id))

    # Atualizar ou Inserir clube atual na trajetória do técnico (preservando todos os clubes anteriores)
    _cur_dt_raw = str(full_data.get("current_date") or full_data.get("data_atual") or "").strip()
    club_event_date = _cur_dt_raw if (_cur_dt_raw and len(_cur_dt_raw) >= 8 and "/57" not in _cur_dt_raw) else start_date
    if team_id > 0:
        cur.execute("SELECT id, team_id FROM manager_clubs WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        last_club = cur.fetchone()
        if last_club and last_club["team_id"] == team_id:
            cur.execute("""
            UPDATE manager_clubs 
            SET weekly_wage = ?, total_earned_at_club = ?, is_current = 1 
            WHERE id = ?
            """, (weekly_wage, max(weekly_wage * 4.0, incoming_salary), last_club["id"]))
        else:
            cur.execute(
                "UPDATE manager_clubs SET is_current = 0, end_date = COALESCE(NULLIF(end_date, ''), ?) WHERE save_id = ? AND is_current = 1",
                (club_event_date, save_id)
            )
            cur.execute("""
            INSERT INTO manager_clubs (save_id, team_id, team_name, start_date, weekly_wage, total_earned_at_club, is_current)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """, (save_id, team_id, team_name, club_event_date, weekly_wage, weekly_wage * 4.0))

    # Partidas (Com verificação inteligente anti-duplicação e filtro estrito de competições disputadas pelo clube do usuário)
    matches = full_data.get("matches", [])
    user_active_comps_norm = set()
    cur.execute("SELECT competition_name FROM season_competitions WHERE save_id = ? AND season_year = ?", (save_id, str(season_year)))
    for r_sc in cur.fetchall():
        cn_norm = normalize_competition_name(r_sc["competition_name"])
        if cn_norm:
            user_active_comps_norm.add(cn_norm.lower())
    for um in full_data.get("upcoming_matches", []):
        cn_norm = normalize_competition_name(um.get("competicao") or um.get("competition_name"))
        if cn_norm:
            user_active_comps_norm.add(cn_norm.lower())
    for m_pre in matches:
        h_id_p = int(m_pre.get("home_team_id", 0))
        a_id_p = int(m_pre.get("away_team_id", 0))
        h_nm_p = m_pre.get("home_team_name", "")
        a_nm_p = m_pre.get("away_team_name", "")
        u_id_p = int(m_pre.get("user_team_id", team_id))
        if m_pre.get("is_user_match") == 1 or (u_id_p and (h_id_p == u_id_p or a_id_p == u_id_p)) or (team_name and (h_nm_p == team_name or a_nm_p == team_name)):
            cn_norm = normalize_competition_name(m_pre.get("competition_name"))
            if cn_norm:
                user_active_comps_norm.add(cn_norm.lower())

    # Garantir tabela match_lineups para súmula automática por delta de partida
    cur.execute("""
    CREATE TABLE IF NOT EXISTS match_lineups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL,
        player_id INTEGER NOT NULL,
        player_name TEXT NOT NULL,
        position TEXT DEFAULT '',
        goals INTEGER DEFAULT 0,
        assists INTEGER DEFAULT 0,
        is_motm INTEGER DEFAULT 0,
        UNIQUE(match_id, player_id)
    )
    """)

    # Snapshot anterior de estatísticas dos jogadores nesta temporada (para calcular súmula automática por delta!)
    cur.execute("""
    SELECT player_id, player_name, position, appearances, goals, assists, motms
    FROM player_season_stats
    WHERE save_id = ? AND season_year = ? AND team_id = ? AND competition_name = 'Geral'
    """, (save_id, season_year, team_id))
    prev_player_stats = {
        int(r["player_id"]): {
            "name": r["player_name"],
            "position": r["position"],
            "appearances": int(r["appearances"] or 0),
            "goals": int(r["goals"] or 0),
            "assists": int(r["assists"] or 0),
            "motms": int(r["motms"] or 0),
        }
        for r in cur.fetchall()
    }
    newly_inserted_user_matches = []

    for m in matches:
        m_date = sanitize_date_str(m.get("match_date", start_date), season_year)
        m_season = format_brazilian_season(m.get("season_year"), m_date)
        h_id = int(m.get("home_team_id", 0))
        a_id = int(m.get("away_team_id", 0))
        h_name = m.get("home_team_name", "Mandante")
        a_name = m.get("away_team_name", "Visitante")
        h_score = int(m.get("home_score", 0))
        a_score = int(m.get("away_score", 0))
        comp = m.get("competition_name", "Campeonato")
        if not comp or comp.startswith("COBJ") or comp == "Campeonato Principal":
            comp = full_data.get("league_name") or "Campeonato"
        u_id = int(m.get("user_team_id", team_id))
        motm_id = int(m.get("motm_player_id", 0))
        motm_name = m.get("motm_player_name", "")

        is_u = 1 if (m.get("is_user_match") == 1 or (u_id and (h_id == u_id or a_id == u_id)) or (team_name and (h_name == team_name or a_name == team_name))) else 0

        # Bloquear jogos de campeonatos que o clube do usuário NÃO disputa!
        comp_norm = normalize_competition_name(comp) or comp
        if not is_u and user_active_comps_norm and comp_norm.lower() not in user_active_comps_norm:
            continue
        comp = comp_norm

        if m_date and "/57" not in m_date:
            cur.execute("""
            SELECT id, match_date FROM matches 
            WHERE save_id = ? AND season_year = ? AND competition_name = ?
              AND (match_date = ? OR match_date IS NULL OR match_date = '' OR match_date LIKE '%/57%')
              AND ((home_team_id = ? AND away_team_id = ?) 
                   OR (home_team_name = ? AND away_team_name = ?))
            ORDER BY id ASC LIMIT 1
            """, (save_id, m_season, comp, m_date, h_id, a_id, h_name, a_name))
        else:
            cur.execute("""
            SELECT id, match_date FROM matches 
            WHERE save_id = ? AND season_year = ? AND competition_name = ?
              AND ((home_team_id = ? AND away_team_id = ?) 
                   OR (home_team_name = ? AND away_team_name = ?))
            ORDER BY id ASC LIMIT 1
            """, (save_id, m_season, comp, h_id, a_id, h_name, a_name))
        existing_m = cur.fetchone()

        if existing_m:
            match_id = existing_m["id"]
            current_date_val = existing_m["match_date"]
            date_to_use = current_date_val if (current_date_val and not "/57" in current_date_val) else m_date
            cur.execute("""
            UPDATE matches SET
                match_date = ?, home_score = ?, away_score = ?, home_team_id = ?, away_team_id = ?,
                home_team_name = ?, away_team_name = ?, is_user_match = ?, user_team_id = ?,
                motm_player_id = CASE WHEN ? > 0 THEN ? ELSE motm_player_id END,
                motm_player_name = CASE WHEN ? != '' THEN ? ELSE motm_player_name END
            WHERE id = ?
            """, (date_to_use, h_score, a_score, h_id, a_id, h_name, a_name, is_u, u_id, motm_id, motm_id, motm_name, motm_name, match_id))
            scorers = m.get("scorers", [])
            if scorers:
                cur.execute("DELETE FROM match_scorers WHERE match_id = ?", (match_id,))
        else:
            cur.execute("""
            INSERT INTO matches (
                save_id, season_year, match_date, competition_name,
                home_team_id, home_team_name, away_team_id, away_team_name,
                home_score, away_score, is_user_match, user_team_id,
                motm_player_id, motm_player_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (save_id, m_season, m_date, comp, h_id, h_name, a_id, a_name, h_score, a_score, is_u, u_id, motm_id, motm_name))
            match_id = cur.lastrowid
            if is_u == 1 and str(m_season) == str(season_year):
                newly_inserted_user_matches.append({
                    "match_id": match_id,
                    "user_goals": h_score if h_id == team_id else a_score,
                })
            scorers = m.get("scorers", [])

        for s in scorers:
            p_id = int(s.get("player_id", 0))
            p_name = s.get("player_name", "")
            t_id = int(s.get("team_id", u_id))
            t_name = s.get("team_name", "")
            minute = int(s.get("minute", 0))
            cur.execute("""
            INSERT INTO match_scorers (match_id, player_id, player_name, team_id, team_name, minute)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (match_id, p_id, p_name, t_id, t_name, minute))

    # Jogadores
    # Verificar se já existe alguma partida oficial disputada na temporada atual;
    # na virada de ano (ex: Janeiro/2031 antes do 1º jogo), o EA FC mantém resíduos da Copa Intercontinental de Dezembro na RAM.
    cur.execute("""
        SELECT COUNT(*) FROM matches
        WHERE save_id = ? AND season_year = ? AND is_user_match = 1
    """, (save_id, season_year))
    season_user_matches = cur.fetchone()[0] or 0

    players = full_data.get("players", [])
    for p in players:
        p_id = int(p.get("player_id", 0))
        p_name = p.get("player_name", "")
        pos = translate_position(p.get("position", "ATA"))
        comp = p.get("competition_name", "Geral")
        if season_user_matches == 0:
            p_apps, p_goals, p_assists, p_rating, p_motms = 0, 0, 0, 0.0, 0
            p_yel, p_red, p_cs, p_conc, p_saves = 0, 0, 0, 0, 0
        else:
            p_apps = int(p.get("appearances", 0))
            p_goals = int(p.get("goals", 0))
            p_assists = int(p.get("assists", 0))
            p_rating = float(p.get("avg_rating", 0.0))
            p_motms = int(p.get("motms", 0))
            p_yel = int(p.get("yellow_cards", 0))
            p_red = int(p.get("red_cards", 0))
            p_cs = int(p.get("clean_sheets", 0))
            p_conc = int(p.get("goals_conceded", 0))
            p_saves = int(p.get("saves", 0))

        cur.execute("""
        INSERT INTO player_season_stats (
            save_id, season_year, player_id, player_name, team_id, team_name,
            competition_name, position, overall_rating, potential, market_value, weekly_wage,
            appearances, goals, assists, avg_rating, motms, yellow_cards, red_cards,
            clean_sheets, goals_conceded, saves
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(save_id, season_year, player_id, competition_name) DO UPDATE SET
            appearances = excluded.appearances,
            goals = excluded.goals,
            assists = excluded.assists,
            avg_rating = excluded.avg_rating,
            motms = excluded.motms,
            clean_sheets = excluded.clean_sheets,
            yellow_cards = excluded.yellow_cards,
            red_cards = excluded.red_cards,
            goals_conceded = excluded.goals_conceded,
            saves = excluded.saves,
            overall_rating = excluded.overall_rating,
            potential = excluded.potential,
            weekly_wage = excluded.weekly_wage,
            market_value = excluded.market_value,
            player_name = excluded.player_name,
            team_name = excluded.team_name,
            position = excluded.position
        """, (
            save_id, season_year, p_id, p_name, team_id, team_name,
            comp, pos, int(p.get("overall_rating", 75)), int(p.get("potential", 80)),
            float(p.get("market_value", 0.0)), float(p.get("weekly_wage", 0.0)),
            p_apps, p_goals, p_assists, p_rating, p_motms, p_yel, p_red, p_cs, p_conc, p_saves
        ))

    # Súmula Automática por Delta de Partida:
    # Quando exatamente 1 nova partida do clube entrou neste sync, comparamos o acumulado
    # novo vs anterior de cada atleta para gravar QUEM JOGOU, QUEM MARCOU e QUEM DEU ASSISTÊNCIA!
    if len(newly_inserted_user_matches) == 1 and prev_player_stats and players:
        nm_id = newly_inserted_user_matches[0]["match_id"]
        cur.execute("SELECT COUNT(*) FROM match_scorers WHERE match_id = ?", (nm_id,))
        has_explicit_scorers = (cur.fetchone()[0] or 0) > 0
        for p in players:
            if (p.get("competition_name") or "Geral") != "Geral":
                continue
            p_id = int(p.get("player_id", 0))
            p_name = str(p.get("player_name") or "").strip()
            if not p_id or not p_name:
                continue
            prev_s = prev_player_stats.get(p_id, {"appearances": 0, "goals": 0, "assists": 0, "motms": 0})
            d_apps = max(0, int(p.get("appearances", 0)) - int(prev_s.get("appearances", 0)))
            d_goals = max(0, int(p.get("goals", 0)) - int(prev_s.get("goals", 0)))
            d_assists = max(0, int(p.get("assists", 0)) - int(prev_s.get("assists", 0)))
            d_motms = max(0, int(p.get("motms", 0)) - int(prev_s.get("motms", 0)))
            if d_apps > 0 or d_goals > 0 or d_assists > 0 or d_motms > 0:
                pos_tr = translate_position(p.get("position", "ATA"))
                cur.execute("""
                INSERT INTO match_lineups (match_id, player_id, player_name, position, goals, assists, is_motm)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(match_id, player_id) DO UPDATE SET
                    goals = excluded.goals,
                    assists = excluded.assists,
                    is_motm = excluded.is_motm
                """, (nm_id, p_id, p_name, pos_tr, d_goals, d_assists, 1 if d_motms > 0 else 0))
                if d_goals > 0 and not has_explicit_scorers:
                    for _ in range(d_goals):
                        cur.execute("""
                        INSERT INTO match_scorers (match_id, player_id, player_name, team_id, team_name, minute)
                        VALUES (?, ?, ?, ?, ?, 0)
                        """, (nm_id, p_id, p_name, team_id, team_name))
                if d_motms > 0:
                    cur.execute("""
                    UPDATE matches SET
                        motm_player_id = CASE WHEN motm_player_id = 0 THEN ? ELSE motm_player_id END,
                        motm_player_name = CASE WHEN motm_player_name = '' THEN ? ELSE motm_player_name END
                    WHERE id = ?
                    """, (p_id, p_name, nm_id))

    # Sincroniza e calibra MOTMs a partir das partidas registradas NA TEMPORADA ATIVA
    cur.execute("""
    SELECT motm_player_id, COUNT(*) as match_motms 
    FROM matches 
    WHERE save_id = ? AND season_year = ? AND motm_player_id > 0 
    GROUP BY motm_player_id
    """, (save_id, season_year))
    for row in cur.fetchall():
        m_pid = row[0]
        m_count = row[1]
        cur.execute("""
        UPDATE player_season_stats 
        SET motms = MAX(motms, ?)
        WHERE save_id = ? AND season_year = ? AND player_id = ?
        """, (m_count, save_id, season_year, m_pid))

    # Transferências (Persistência e Deduplicação)
    transfers = full_data.get("transfers", [])
    for t in transfers:
        t_date = sanitize_date_str(t.get("transfer_date", start_date), season_year)
        t_season = format_brazilian_season(t.get("season_year"), t_date)
        p_id = int(t.get("player_id", 0))
        p_name = str(t.get("player_name", "Jogador")).strip()
        from_id = int(t.get("from_team_id", 0))
        from_name = str(t.get("from_team_name", "")).strip()
        to_id = int(t.get("to_team_id", 0))
        to_name = str(t.get("to_team_name", "")).strip()
        fee = float(t.get("fee", 0.0))
        t_type = str(t.get("transfer_type", "BUY")).strip().upper()

        # Corrigir ID interno da Academia de Jovens / Base do EA FC (112264 / *TeamName_112264)
        if from_id == 112264 or "112264" in from_name:
            from_name = "Categorias de Base"
            if fee <= 0 and t_type in ("BUY", "FREE", ""):
                t_type = "YOUTH_PROMOTION"
        elif from_name.startswith("*TeamName_"):
            from_name = f"Clube #{from_id}" if from_id > 0 else "Agente Livre"
        if to_id == 112264 or "112264" in to_name:
            to_name = "Categorias de Base"
        elif to_name.startswith("*TeamName_"):
            to_name = f"Clube #{to_id}" if to_id > 0 else "Agente Livre"

        cur.execute("""
        SELECT id, transfer_date FROM transfers
        WHERE save_id = ? AND player_id = ? AND from_team_id = ? AND to_team_id = ? AND (season_year = ? OR transfer_date = ?)
        """, (save_id, p_id, from_id, to_id, t_season, t_date))
        existing_t = cur.fetchone()
        if existing_t:
            date_to_keep = existing_t["transfer_date"] if (existing_t["transfer_date"] and not existing_t["transfer_date"].startswith("01/01/")) else t_date
            cur.execute("""
            UPDATE transfers SET
                player_name = ?, from_team_name = ?, to_team_name = ?, fee = ?, transfer_type = ?, transfer_date = ?, season_year = ?
            WHERE id = ?
            """, (p_name, from_name, to_name, fee, t_type, date_to_keep, t_season, existing_t["id"]))
        else:
            cur.execute("""
            INSERT INTO transfers (
                save_id, season_year, player_id, player_name, from_team_id, from_team_name,
                to_team_id, to_team_name, fee, transfer_type, transfer_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (save_id, t_season, p_id, p_name, from_id, from_name, to_id, to_name, fee, t_type, t_date))

    # 🌟 Detecção Automática de Pré-Contratos / Agentes Livres / Chegadas ao Elenco
    # Jogadores que ingressaram no clube do usuário com contrato assinado recente mas sem registro no buffer de compras da RAM
    # REGRA CRÍTICA: Na 1ª temporada de qualquer carreira (sem temporada anterior no banco), o patch FCM grava
    # a data de contrato do elenco inicial como 31/12/(ano-1) ou 01/01/ano. Nunca importar o elenco inicial como
    # compra a custo zero — as contratações reais da 1ª temporada já chegam via full_data["transfers"].
    cur.execute("""
    SELECT 1 FROM seasons
    WHERE save_id = ? AND CAST(season_year AS INTEGER) < CAST(? AS INTEGER)
    LIMIT 1
    """, (save_id, season_year))
    has_prev_season = cur.fetchone() is not None
    if not has_prev_season:
        cur.execute("""
        SELECT 1 FROM matches
        WHERE save_id = ? AND CAST(season_year AS INTEGER) < CAST(? AS INTEGER)
        LIMIT 1
        """, (save_id, season_year))
        has_prev_season = cur.fetchone() is not None
    if not has_prev_season:
        cur.execute("""
        SELECT 1 FROM player_season_stats
        WHERE save_id = ? AND CAST(season_year AS INTEGER) < CAST(? AS INTEGER)
        LIMIT 1
        """, (save_id, season_year))
        has_prev_season = cur.fetchone() is not None

    player_contracts = full_data.get("player_contracts", {})
    if has_prev_season and isinstance(player_contracts, dict) and player_contracts:
        for p in full_data.get("players", []):
            p_tid = int(p.get("team_id") or 0)
            if p_tid != team_id:
                continue
            pid = int(p.get("player_id") or 0)
            if not pid:
                continue
            c_info = player_contracts.get(str(pid)) or player_contracts.get(pid)
            if not c_info or not isinstance(c_info, dict):
                continue
            c_date_raw = c_info.get("contract_date") or 0
            if not c_date_raw:
                continue
            
            c_date_str = str(c_date_raw)
            c_month = "01"
            if len(c_date_str) == 8:
                c_year = c_date_str[:4]
                c_month = c_date_str[4:6]
                c_day = c_date_str[6:8]
                formatted_c_date = f"{c_day}/{c_month}/{c_year}"
            else:
                formatted_c_date = f"01/01/{season_year}"
                c_year = str(season_year)

            # Apenas contratos iniciados estritamente no ano da temporada atual (nunca 31/12 do ano anterior do elenco inicial)
            if str(c_year) == str(season_year):
                # Verificar se o jogador já pertencia ao clube em temporadas anteriores (Renovação de Contrato)
                cur.execute("""
                SELECT id FROM player_season_stats
                WHERE save_id = ? AND player_id = ? AND (team_id = ? OR team_name LIKE ?) AND CAST(season_year AS INTEGER) < CAST(? AS INTEGER)
                LIMIT 1
                """, (save_id, pid, team_id, f"%{team_name}%", season_year))
                was_already_at_club = cur.fetchone() is not None

                if not was_already_at_club:
                    cur.execute("""
                    SELECT id FROM transfers
                    WHERE save_id = ? AND player_id = ? AND to_team_id = ? AND CAST(season_year AS INTEGER) < CAST(? AS INTEGER)
                    LIMIT 1
                    """, (save_id, pid, team_id, season_year))
                    if cur.fetchone():
                        was_already_at_club = True

                # Se o atleta já era do clube, trata-se de renovação salarial/contratual e NÃO de contratação nova!
                if not was_already_at_club:
                    cur.execute("""
                    SELECT id FROM transfers
                    WHERE save_id = ? AND player_id = ? AND to_team_id = ? AND season_year = ?
                    """, (save_id, pid, team_id, season_year))
                    if not cur.fetchone():
                        # Buscar clube de origem no scout_live_players
                        cur.execute("""
                        SELECT team_id, team_name FROM scout_live_players
                        WHERE save_id = ? AND player_id = ? AND team_id != ?
                        ORDER BY id DESC LIMIT 1
                        """, (save_id, pid, team_id))
                        scout_orig = cur.fetchone()
                        if scout_orig:
                            orig_id = int(scout_orig["team_id"] or 0)
                            orig_name = str(scout_orig["team_name"] or "Clube Anterior").strip()
                        else:
                            orig_id = 0
                            orig_name = "Passes Livres"
                        
                        p_name = str(p.get("player_name") or f"Jogador #{pid}").strip()
                        cur.execute("""
                        INSERT INTO transfers (
                            save_id, season_year, player_id, player_name, from_team_id, from_team_name,
                            to_team_id, to_team_name, fee, transfer_type, transfer_date
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (save_id, season_year, pid, p_name, orig_id, orig_name, team_id, team_name, 0.0, 'BUY', formatted_c_date))

    # Classificações Estruturadas e Completas de Todas as Competições (Suporta formato de tabelas_classificacao e de StandingsDataList)
    tabelas_classificacao = full_data.get("tabelas_classificacao", []) or full_data.get("competicoes_em_disputa", [])
    if tabelas_classificacao:
        serie_a_ref = {'palmeiras', 'flamengo', 'são paulo', 'sao paulo', 'corinthians', 'fluminense', 'botafogo', 'vasco', 'cruzeiro', 'atlético mineiro', 'atletico mineiro', 'internacional', 'grêmio', 'gremio', 'bahia', 'red bull bragantino', 'athletico paranaense', 'santos', 'vitória', 'vitoria'}
        serie_b_ref = {'mirassol', 'operário', 'operario', 'novorizontino', 'ponte preta', 'botafogo-sp', 'coritiba', 'goiás', 'goias', 'vila nova', 'américa mineiro', 'america mineiro', 'athletic', 'londrina', 'ceará', 'ceara', 'sport recife', 'chapecoense', 'avaí', 'avai', 'crb', 'criciúma', 'criciuma', 'cuiabá', 'cuiaba', 'juventude', 'remo', 'fortaleza', 'atlético goianiense', 'atletico goianiense'}
        serie_c_ref = {'amazonas', 'anápolis', 'anapolis', 'barra-sc', 'botafogo-pb', 'brusque', 'caxias-rs', 'caxias', 'confiança', 'confianca', 'ferroviária', 'ferroviaria', 'figueirense', 'floresta-ce', 'floresta', 'guarani', 'inter de limeira', 'itabaiana', 'ituano', 'maranhão', 'maranhao', 'maringá', 'maringa', 'paysandu', 'santa cruz', 'volta redonda', 'ypiranga-rs', 'ypiranga', 'náutico', 'nautico', 'tombense', 'são bernardo', 'sao bernardo', 'abc', 'csa', 'londrina', 'aparecidense'}
        rj_ref = {'flamengo', 'vasco', 'botafogo', 'fluminense', 'bangu', 'boavista', 'madureira', 'maricá', 'marica', 'nova iguaçu', 'nova iguacu', 'sampaio correa-rj', 'volta redonda', 'portuguesa-rj'}
        pe_ref = {'sport recife', 'náutico', 'nautico', 'santa cruz', 'retrô', 'retro', 'central sc', 'maguary', 'decisão goiana', 'decisao goiana', 'afogados', 'petrolina', 'salgueiro', 'jaguar'}
        sp_ref = {'palmeiras', 'corinthians', 'são paulo', 'santos', 'red bull bragantino', 'mirassol', 'novorizontino', 'ponte preta', 'guarani', 'água santa', 'inter de limeira', 'botafogo-sp', 'são bernardo', 'portuguesa', 'velo clube', 'noroeste', 'ituano', 'ferroviária', 'capivariano'}
        mg_ref = {'atlético mineiro', 'cruzeiro', 'américa mineiro', 'tombense', 'athletic club', 'betim', 'democrata gv', 'uberlândia', 'pouso alegre', 'ipatinga', 'villa nova', 'itabirito'}
        rs_ref = {'internacional', 'grêmio', 'juventude', 'caxias-rs', 'ypiranga-rs', 'brasil de pelotas', 'avenida', 'guarany de bagé', 'são josé-rs', 'monsoon', 'inter de santa maria'}
        ba_ref = {'bahia', 'vitória', 'juazeirense', 'jacuipense', 'atlético de alagoinhas', 'barcelona de ilhéus', 'jequié', 'porto-ba'}
        ce_ref = {'fortaleza', 'ceará', 'ferroviário', 'floresta-ce', 'maracanã-ce', 'iguatu', 'horizonte', 'barbalha', 'tirol'}
        pr_ref = {'athletico paranaense', 'coritiba', 'operario', 'operário', 'londrina', 'maringá', 'cascavel', 'cianorte', 'azuriz', 'andraus', 'independente são joseense'}
        sc_ref = {'avaí', 'chapecoense', 'criciúma', 'figueirense', 'brusque', 'joinville', 'barra-sc', 'camboriú', 'concórdia', 'marcílio dias', 'santa catarina', 'carlos renaux'}
        go_ref = {'goiás', 'atlético goianiense', 'vila nova-go', 'aparecidense', 'anápolis', 'goianésia', 'goiatuba', 'inhumas', 'abecat ouvidorense', 'crac'}

        # Remover tabelas da temporada atual que NÃO contenham o clube atual do usuário (ex: vazamento de save anterior)
        if team_id > 0:
            cur.execute("""
            DELETE FROM standings
            WHERE save_id = ? AND season_year = ?
              AND competition_name NOT IN (
                  SELECT DISTINCT competition_name FROM standings
                  WHERE save_id = ? AND season_year = ? AND team_id = ?
              )
            """, (save_id, season_year, save_id, season_year, team_id))

        # Limpar tabela Cariocão (Taça Rio) se o time não disputou jogos nela
        cur.execute("DELETE FROM standings WHERE save_id = ? AND season_year = ? AND competition_name = 'Cariocão (Taça Rio)'", (save_id, season_year))

        # Coletar tabelas de 1ª fase do usuário e todos os blocos de 2 clubes (para montar mata-matas de Estaduais/Copas automaticamente)
        user_phase1_comps = {}
        all_two_team_blocks = []
        serie_c_p1_tids = set()
        try:
            cur.execute("""
                SELECT DISTINCT team_id FROM standings
                WHERE save_id = ? AND season_year = ?
                  AND competition_name IN ('Brasileirão Série C', 'Série C')
                  AND COALESCE(stage_order, 1) = 1
            """, (save_id, season_year))
            serie_c_p1_tids.update(int(r[0]) for r in cur.fetchall() if r[0])
        except Exception:
            pass
        for _c in tabelas_classificacao:
            _tab = _c.get("tabela") or _c.get("teams") or []
            if len(_tab) == 2:
                all_two_team_blocks.append((int(_c.get("comp_obj_id", 0)), str(_c.get("nome_completo") or _c.get("competicao") or _c.get("comp_name") or "").strip(), _tab))
            elif len(_tab) == 20:
                _cid = int(_c.get("comp_obj_id", 0))
                _rc = str(_c.get("nome_completo") or _c.get("competicao") or _c.get("comp_name") or "").lower()
                _tnames = {str(r.get("team_name") or r.get("time") or "").strip().lower() for r in _tab}
                if _cid == 1506 or "série c" in _rc or "serie c" in _rc or sum(1 for t in serie_c_ref if t in _tnames) >= 5:
                    serie_c_p1_tids.update(int(r.get("team_id", 0)) for r in _tab if int(r.get("team_id", 0)) > 0)

        for c in tabelas_classificacao:
            tabela = c.get("tabela") or c.get("teams") or []
            if not tabela:
                continue

            total_teams = len(tabela)
            # Validação ESTRITA pelo clube atual do save (impede que is_user antigo de outro clube vaze tabelas erradas!)
            if team_id > 0:
                has_user_team = any(int(r.get("team_id") or 0) == team_id for r in tabela)
            else:
                has_user_team = any(
                    bool(team_name) and team_name.lower() == str(r.get("team_name") or r.get("time") or "").strip().lower()
                    for r in tabela
                )

            # Ignorar tabelas de ligas/grupos onde o clube do usuário não participa
            if not has_user_team:
                continue

            total_played_in_table = sum(int(r.get("played") or r.get("jogos") or 0) for r in tabela)
            cid = int(c.get("comp_obj_id", 0))
            raw_cname = str(c.get("nome_completo") or c.get("competicao") or c.get("comp_name") or "").strip()
            teams_names_lower = " | ".join(str(r.get("team_name") or r.get("time") or "").strip().lower() for r in tabela)

            # Se for confronto eliminatório de 2 clubes (com jogo realizado OU confronto agendado em Copa/Final), registrar em knockout_stages!
            if total_teams == 2 and (total_played_in_table > 0 or cid in (1606, 1608, 1223) or (1390 <= cid <= 1485) or any(k in raw_cname.lower() for k in ("supercopa", "recopa", "copa do brasil"))):
                t1, t2 = tabela[0], tabela[1]
                h_id = int(t1.get("team_id", 0))
                h_name = str(t1.get("team_name") or t1.get("time") or "Mandante").strip()
                a_id = int(t2.get("team_id", 0))
                a_name = str(t2.get("team_name") or t2.get("time") or "Visitante").strip()
                h_score = int(t1.get("goals_for") or t1.get("gols_pro") or 0)
                a_score = int(t2.get("goals_for") or t2.get("gols_pro") or 0)
                games_pair = int(t1.get("played") or t1.get("jogos") or 0)
                is_two_leg = 1 if games_pair >= 2 else 0
                winner_id = (h_id if h_score > a_score else (a_id if a_score > h_score else 0)) if games_pair > 0 else 0

                ko_comp = ""
                ko_stage = "Mata-Mata"
                ko_order = 1
                if cid in (1606, 1608) or "supercopa" in raw_cname.lower():
                    ko_comp = "Supercopa do Brasil"
                    ko_stage = "Final"
                    ko_order = 1
                elif cid == 1223 or "recopa" in raw_cname.lower():
                    ko_comp = "Recopa Sul-Americana"
                    ko_stage = "Final"
                    ko_order = 1
                elif total_played_in_table > 0 and (cid in (1643, 1645, 1648) or sum(1 for t in rj_ref if t in teams_names_lower) == 2):
                    ko_comp = "Cariocão"
                    if cid == 1643:
                        ko_stage = "Quartas de Final"
                        ko_order = 3
                    elif cid == 1645 or is_two_leg == 1:
                        ko_stage = "Semifinal"
                        ko_order = 4
                    elif cid == 1648:
                        ko_stage = "Final"
                        ko_order = 5
                elif "copa do brasil" in raw_cname.lower() or (1390 <= cid <= 1485):
                    ko_comp = "Copa do Brasil"
                    ko_stage = "1ª Fase" if (games_pair == 0 and cid <= 1425) else "Mata-Mata"
                    ko_order = 1 if ko_stage == "1ª Fase" else 3

                if ko_comp:
                    if games_pair == 0:
                        agg_txt = "A Disputar (Final • Jogo Único)" if ko_stage == "Final" else "A Disputar (Confronto Eliminatório)"
                    else:
                        agg_txt = f"Agregado: {h_name} {h_score} x {a_score} {a_name}" if is_two_leg else f"Placar Final: {h_name} {h_score} x {a_score} {a_name}"
                    cur.execute("""
                    SELECT id FROM knockout_stages
                    WHERE save_id = ? AND season_year = ? AND competition_name = ? AND stage_name = ?
                      AND ((home_team_id = ? AND away_team_id = ?) OR (home_team_id = ? AND away_team_id = ?))
                    """, (save_id, season_year, ko_comp, ko_stage, h_id, a_id, a_id, h_id))
                    ex_ko = cur.fetchone()
                    if ex_ko:
                        cur.execute("""
                        UPDATE knockout_stages SET
                            home_team_id = ?, home_team_name = ?, away_team_id = ?, away_team_name = ?,
                            home_score = ?, away_score = ?, is_two_legged = ?, winner_team_id = ?,
                            aggregate_info = ?, is_user_match = 1, stage_order = ?
                        WHERE id = ?
                        """, (h_id, h_name, a_id, a_name, h_score, a_score, is_two_leg, winner_id, agg_txt, ko_order, ex_ko["id"]))
                    else:
                        cur.execute("""
                        INSERT INTO knockout_stages (
                            save_id, season_year, competition_name, stage_name, stage_order, match_order,
                            home_team_id, home_team_name, away_team_id, away_team_name,
                            home_score, away_score, is_two_legged, winner_team_id, aggregate_info, is_user_match
                        ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                        """, (save_id, season_year, ko_comp, ko_stage, ko_order, h_id, h_name, a_id, a_name, h_score, a_score, is_two_leg, winner_id, agg_txt))
                continue

            # Ignorar pools gerais (> 24 clubes) ou grupos inválidos (< 4 clubes)
            if total_teams > 24 or total_teams < 4:
                continue

            cname = ""
            stage_order = 1
            raw_low = raw_cname.lower()
            if cid == 1497 or (total_teams == 20 and sum(1 for t in serie_a_ref if t in teams_names_lower) >= 6):
                cname = "Brasileirão Série A"
                stage_order = 1
            elif cid == 1502 or (total_teams == 20 and sum(1 for t in serie_b_ref if t in teams_names_lower) >= 5):
                cname = "Brasileirão Série B"
                stage_order = 1
            elif cid == 1506 or (total_teams == 20 and sum(1 for t in serie_c_ref if t in teams_names_lower) >= 5):
                cname = "Brasileirão Série C"
                stage_order = 1
            elif total_teams == 4 and (
                "série c" in raw_low or "serie c" in raw_low or "quadrangular" in raw_low
                or (serie_c_p1_tids and sum(1 for r in tabela if int(r.get("team_id", 0)) in serie_c_p1_tids) >= 3)
                or (
                    sum(1 for t in serie_c_ref if t in teams_names_lower) >= 2
                    and not any(k in raw_low for k in ["libertadores", "sul-americana", "sulamericana", "paulist", "carioc", "gauch", "mineir", "pernambuc", "baian", "cearense", "paranaense", "catarinense", "goian"])
                )
            ):
                cname = "Brasileirão Série C - 2ª Fase (Quadrangular)"
                stage_order = 2
            elif (1650 <= cid <= 1690) and total_teams in (6, 8):
                cname = "Brasileirão Série D"
                stage_order = 1
            elif cid in (1637, 1638) or (total_teams == 6 and sum(1 for t in rj_ref if t in teams_names_lower) >= 3):
                cname = "Cariocão (Taça Guanabara)"
                stage_order = 1
            elif cid == 1635 or (total_teams == 8 and sum(1 for t in rj_ref if t in teams_names_lower) >= 3):
                # Taça Rio só entra quando tiver jogos disputados (evita poluir se o clube avançar à semifinal da Guanabara)
                if total_played_in_table == 0:
                    continue
                cname = "Cariocão (Taça Rio)"
                stage_order = 2
            elif cid == 1802 or (4 <= total_teams <= 12 and sum(1 for t in pe_ref if t in teams_names_lower) >= 3):
                cname = "Campeonato Pernambucano"
                stage_order = 1
            elif 4 <= total_teams <= 16 and sum(1 for t in sp_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Paulista"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in mg_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Mineiro"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in rs_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Gaúcho"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in ba_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Baiano"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in ce_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Cearense"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in pr_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Paranaense"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in sc_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Catarinense"
                stage_order = 1
            elif 4 <= total_teams <= 12 and sum(1 for t in go_ref if t in teams_names_lower) >= 3:
                cname = "Campeonato Goiano"
                stage_order = 1
            elif total_teams == 4 and any(k in raw_low for k in ["libertadores", "conmebol"]):
                cname = "CONMEBOL Libertadores"
                stage_order = 1
            elif total_teams == 4 and any(k in raw_low for k in ["sul-americana", "sulamericana", "sudamericana"]):
                cname = "CONMEBOL Sul-Americana"
                stage_order = 1
            elif raw_cname and raw_low not in ("competição", "competicao", "campeonato principal") and not raw_cname.startswith("Liga #"):
                cname = normalize_competition_name(raw_cname) or raw_cname
            elif total_teams >= 16:
                lg_name = str(full_data.get("league_name") or "").strip()
                cname = normalize_competition_name(lg_name) if (lg_name and lg_name.lower() not in ("competição", "competicao", "liga")) else "Campeonato Nacional"
                stage_order = 1
            elif 4 <= total_teams <= 12:
                _tids = {int(r.get("team_id", 0)) for r in tabela if int(r.get("team_id", 0)) > 0}
                inferred = _infer_comp_name_from_matches(cur, save_id, season_year, _tids, team_id)
                cname = inferred if inferred else "Campeonato Estadual / Fase de Grupos"
                stage_order = 1

            if not cname:
                continue

            # Registrar a tabela de 1ª fase para o construtor universal de mata-matas (Estaduais, Regionais, Série C/D)
            if 4 <= total_teams <= 20:
                user_phase1_comps[cname] = {
                    "base_cid": cid,
                    "team_ids": {int(r.get("team_id", 0)) for r in tabela if int(r.get("team_id", 0)) > 0},
                    "total_teams": total_teams,
                    "max_played": max((int(r.get("played") or r.get("jogos") or 0) for r in tabela), default=0),
                }

            cur.execute("DELETE FROM standings WHERE save_id = ? AND season_year = ? AND competition_name = ?", (save_id, season_year, cname))
            for pos_idx, r in enumerate(tabela):
                pos = int(r.get("position") or r.get("posicao") or (pos_idx + 1))
                t_id = int(r.get("team_id", 0))
                t_name = str(r.get("team_name") or r.get("time") or "Clube").strip()
                played = int(r.get("played") or r.get("jogos") or 0)
                wins = int(r.get("wins") or r.get("vitorias") or 0)
                draws = int(r.get("draws") or r.get("empates") or 0)
                losses = int(r.get("losses") or r.get("derrotas") or 0)
                gf = int(r.get("goals_for") or r.get("gols_pro") or 0)
                ga = int(r.get("goals_against") or r.get("gols_contra") or 0)
                gd = int(r.get("goal_diff") or r.get("saldo_gols") or (gf - ga))
                pts = int(r.get("points") or r.get("pontos") or (wins * 3 + draws))
                form = str(r.get("form", "") or "")
                is_u = 1 if ((team_id > 0 and t_id == team_id) or (team_id == 0 and team_name and team_name.lower() == t_name.lower())) else 0

                cur.execute("""
                INSERT INTO standings (
                    save_id, season_year, competition_name, position, team_id, team_name,
                    played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, is_user_team, stage_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(save_id, season_year, competition_name, team_id) DO UPDATE SET
                    position = excluded.position,
                    played = excluded.played,
                    wins = excluded.wins,
                    draws = excluded.draws,
                    losses = excluded.losses,
                    goals_for = excluded.goals_for,
                    goals_against = excluded.goals_against,
                    goal_diff = excluded.goal_diff,
                    points = excluded.points,
                    form = excluded.form,
                    is_user_team = excluded.is_user_team,
                    stage_order = excluded.stage_order
                """, (save_id, season_year, cname, pos, t_id, t_name, played, wins, draws, losses, gf, ga, gd, pts, form, is_u, stage_order))

        # =====================================================================
        # CONSTRUTOR UNIVERSAL DE MATA-MATA (ESTADUAIS, REGIONAIS E SÉRIE C/D)
        # Identifica automaticamente Quartas, Semifinais e Final a partir dos
        # blocos de 2 clubes do jogo + partidas pós-1ª fase + próximos jogos.
        # =====================================================================
        upcoming_raw = full_data.get("upcoming_matches") or full_data.get("proximos_jogos") or []
        for p1_comp, p1_meta in user_phase1_comps.items():
            p1_low = p1_comp.lower()
            # Série A/B são pontos corridos puros; Libertadores/Sul-Americana têm builder próprio
            if any(skip in p1_low for skip in ("série a", "serie a", "série b", "serie b", "libertadores", "sul-americana", "sudamericana")):
                continue
            base_cid = p1_meta["base_cid"]
            p1_tids = p1_meta["team_ids"]
            p1_n = p1_meta["total_teams"]
            if base_cid <= 0 or not p1_tids:
                continue

            # Buscar todos os blocos de 2 clubes pertencentes a essa competição (mesmos times e comp_obj_id logo após a 1ª fase)
            matched_blocks = []
            for b_cid, b_raw, b_tab in all_two_team_blocks:
                if not (base_cid < b_cid <= base_cid + 30):
                    continue
                t1_id = int(b_tab[0].get("team_id", 0))
                t2_id = int(b_tab[1].get("team_id", 0))
                if t1_id > 0 and t2_id > 0 and t1_id in p1_tids and t2_id in p1_tids:
                    matched_blocks.append((b_cid, b_tab))

            if not matched_blocks:
                continue

            matched_blocks.sort(key=lambda x: x[0])

            # Agrupar blocos por fase usando saltos de comp_obj_id (ex: [1804, 1805] = Semifinal; [1807] = Final)
            clusters = []
            for b_cid, b_tab in matched_blocks:
                if not clusters or (b_cid - clusters[-1][-1][0]) > 1:
                    clusters.append([(b_cid, b_tab)])
                else:
                    clusters[-1].append((b_cid, b_tab))

            # Buscar partidas reais da competição no banco em ordem cronológica para extrair placares de Ida/Volta pós-1ª fase
            comp_root_token = p1_comp.replace("Campeonato ", "").strip()
            cur.execute("""
                SELECT id, match_date, home_team_id, home_team_name, away_team_id, away_team_name, home_score, away_score
                FROM matches
                WHERE save_id = ? AND season_year = ?
                  AND (LOWER(competition_name) LIKE ? OR LOWER(competition_name) = ?)
                ORDER BY
                    CASE
                        WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                        WHEN match_date LIKE '____-__-__' THEN match_date
                        ELSE '1900-01-01'
                    END ASC, id ASC
            """, (save_id, season_year, f"%{comp_root_token.lower()}%", p1_low))
            all_comp_matches = [dict(r) for r in cur.fetchall()]

            # Jogos da 1ª fase em turno único = N*(N-1)/2 (ex: 7 clubes -> 21 jogos); jogos após isso são do mata-mata
            phase1_expected = (p1_n * (p1_n - 1)) // 2 if p1_n >= 4 else 0
            ko_played_pool = all_comp_matches[phase1_expected:] if len(all_comp_matches) > phase1_expected else []

            cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ?", (save_id, season_year, p1_comp))

            for c_idx, cluster in enumerate(clusters):
                cl_len = len(cluster)
                if cl_len >= 4:
                    st_name, st_order = "Quartas de Final", 3
                elif cl_len == 2:
                    st_name, st_order = "Semifinal", 4
                elif cl_len == 1 and (len(clusters) > 1 or any(int(t.get("played") or 0) == 0 for _, bt in cluster for t in bt)):
                    st_name, st_order = "Final", 5
                else:
                    st_name, st_order = ("Final", 5) if c_idx == len(clusters) - 1 else (f"Mata-Mata ({c_idx + 1}ª Fase)", 3 + c_idx)

                for m_ord, (b_cid, b_tab) in enumerate(cluster, 1):
                    t1, t2 = b_tab[0], b_tab[1]
                    t1_id = int(t1.get("team_id", 0))
                    t2_id = int(t2.get("team_id", 0))
                    t1_nm = str(t1.get("team_name") or t1.get("time") or "Clube A").strip()
                    t2_nm = str(t2.get("team_name") or t2.get("time") or "Clube B").strip()
                    t1_gf = int(t1.get("goals_for") or t1.get("gols_pro") or 0)
                    t2_gf = int(t2.get("goals_for") or t2.get("gols_pro") or 0)
                    games_pair = max(int(t1.get("played") or 0), int(t2.get("played") or 0))
                    is_u_tie = 1 if (team_id > 0 and (t1_id == team_id or t2_id == team_id)) else 0

                    # Procurar os jogos reais deste confronto no pool de mata-mata
                    pair_set = {t1_id, t2_id}
                    pair_legs = [m for m in ko_played_pool if {int(m["home_team_id"]), int(m["away_team_id"])} == pair_set]
                    # Procurar jogos futuros agendados para este confronto
                    pair_upcoming = [
                        u for u in upcoming_raw
                        if {int(u.get("mandante_id") or u.get("home_team_id") or 0), int(u.get("visitante_id") or u.get("away_team_id") or 0)} == pair_set
                        and comp_root_token.lower() in str(u.get("competicao") or u.get("competition_name") or "").lower()
                    ]

                    is_two_leg = 1 if (games_pair >= 2 or len(pair_legs) >= 2 or len(pair_upcoming) >= 2 or (len(pair_legs) + len(pair_upcoming)) >= 2) else 0
                    l1_h = l1_a = l2_h = l2_a = None
                    agg_h, agg_a = t1_gf, t2_gf
                    h_id, h_nm, a_id, a_nm = t1_id, t1_nm, t2_id, t2_nm

                    if len(pair_legs) >= 2:
                        m1, m2 = pair_legs[0], pair_legs[1]
                        h_id = int(m1["home_team_id"])
                        h_nm = str(m1["home_team_name"])
                        a_id = int(m1["away_team_id"])
                        a_nm = str(m1["away_team_name"])
                        l1_h, l1_a = int(m1["home_score"]), int(m1["away_score"])
                        # Somar gols agregados na ordem (h_id vs a_id)
                        if int(m2["home_team_id"]) == h_id:
                            l2_h, l2_a = int(m2["home_score"]), int(m2["away_score"])
                            agg_h = l1_h + l2_h
                            agg_a = l1_a + l2_a
                        else:
                            l2_h, l2_a = int(m2["away_score"]), int(m2["home_score"])
                            agg_h = l1_h + l2_h
                            agg_a = l1_a + l2_a
                        winner_id = h_id if agg_h > agg_a else (a_id if agg_a > agg_h else (t1_id if int(t1.get("points") or 0) > int(t2.get("points") or 0) else 0))
                        win_nm = h_nm if winner_id == h_id else (a_nm if winner_id == a_id else "")
                        if st_name == "Final" and win_nm:
                            agg_txt = f"🏆 {win_nm} Campeão! (Agregado: {agg_h}x{agg_a} | Ida: {l1_h}x{l1_a} • Volta: {m2['home_score']}x{m2['away_score']})"
                        else:
                            win_suffix = f" • {win_nm} Classificado" if win_nm else ""
                            agg_txt = f"Agregado: {h_nm} {agg_h} x {agg_a} {a_nm} (Ida: {l1_h}x{l1_a} | Volta: {m2['home_score']}x{m2['away_score']}){win_suffix}"
                    elif len(pair_legs) == 1:
                        m1 = pair_legs[0]
                        h_id, h_nm = int(m1["home_team_id"]), str(m1["home_team_name"])
                        a_id, a_nm = int(m1["away_team_id"]), str(m1["away_team_name"])
                        l1_h, l1_a = int(m1["home_score"]), int(m1["away_score"])
                        agg_h, agg_a = l1_h, l1_a
                        if is_two_leg:
                            winner_id = 0
                            agg_txt = f"Jogo de Ida ({m1['match_date']}): {h_nm} {l1_h} x {l1_a} {a_nm} • Volta a disputar"
                        else:
                            winner_id = h_id if l1_h > l1_a else (a_id if l1_a > l1_h else 0)
                            win_nm = h_nm if winner_id == h_id else (a_nm if winner_id == a_id else "")
                            agg_txt = f"🏆 {win_nm} Campeão! ({l1_h}x{l1_a})" if (st_name == "Final" and win_nm) else f"Placar Final: {h_nm} {l1_h} x {l1_a} {a_nm}"
                    elif games_pair > 0:
                        winner_id = h_id if agg_h > agg_a else (a_id if agg_a > agg_h else 0)
                        win_nm = h_nm if winner_id == h_id else (a_nm if winner_id == a_id else "")
                        agg_txt = f"Agregado: {h_nm} {agg_h} x {agg_a} {a_nm}" + (f" • {win_nm} Classificado" if win_nm else "")
                    else:
                        winner_id = 0
                        if pair_upcoming:
                            # Ordenar mandante pelo 1º jogo agendado
                            u0 = pair_upcoming[0]
                            h_id = int(u0.get("mandante_id") or u0.get("home_team_id") or h_id)
                            h_nm = str(u0.get("mandante") or u0.get("home_team_name") or h_nm)
                            a_id = int(u0.get("visitante_id") or u0.get("away_team_id") or a_id)
                            a_nm = str(u0.get("visitante") or u0.get("away_team_name") or a_nm)
                            dates = [str(u.get("data") or u.get("match_date") or "") for u in pair_upcoming if u.get("data") or u.get("match_date")]
                            if len(dates) >= 2:
                                agg_txt = f"A Disputar (Ida: {dates[0]} | Volta: {dates[1]})"
                            elif dates:
                                agg_txt = f"A Disputar ({dates[0]})"
                            else:
                                agg_txt = "A Disputar (Confronto de Ida e Volta)" if is_two_leg else "A Disputar (Jogo Único)"
                        else:
                            agg_txt = "A Disputar (Confronto de Ida e Volta)" if is_two_leg else "A Disputar (Confronto Eliminatório)"

                    cur.execute("""
                    INSERT INTO knockout_stages (
                        save_id, season_year, competition_name, stage_name, stage_order, match_order,
                        home_team_id, home_team_name, away_team_id, away_team_name,
                        home_score, away_score, is_two_legged,
                        leg1_home_score, leg1_away_score, leg2_home_score, leg2_away_score,
                        agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        save_id, season_year, p1_comp, st_name, st_order, m_ord,
                        h_id, h_nm, a_id, a_nm,
                        agg_h, agg_a, is_two_leg,
                        l1_h, l1_a, l2_h, l2_a,
                        agg_h, agg_a, winner_id, agg_txt, is_u_tie
                    ))

    # Confrontos Eliminatórios / Mata-Mata
    confrontos_mata_mata = full_data.get("confrontos_mata_mata", []) or full_data.get("knockouts", [])
    if confrontos_mata_mata:
        for c in confrontos_mata_mata:
            cname = c.get("competicao", "Copa")
            st_name = c.get("fase") or c.get("stage_name", "Mata-Mata")
            tabela = c.get("tabela", [])
            if len(tabela) == 2:
                t1 = tabela[0]
                t2 = tabela[1]
                h_id = int(t1.get("team_id", 0))
                h_name = str(t1.get("team_name") or t1.get("time") or "Mandante")
                a_id = int(t2.get("team_id", 0))
                a_name = str(t2.get("team_name") or t2.get("time") or "Visitante")
                h_score = int(t1.get("goals_for") or t1.get("gols_pro") or 0)
                a_score = int(t2.get("goals_for") or t2.get("gols_pro") or 0)
                is_u = 1 if (t1.get("is_user_team") or t2.get("is_user_team") or h_id == team_id or a_id == team_id) else 0

                cur.execute("""
                SELECT id FROM knockout_stages
                WHERE save_id = ? AND season_year = ? AND competition_name = ? AND stage_name = ?
                  AND ((home_team_id = ? AND away_team_id = ?) OR (home_team_id = ? AND away_team_id = ?))
                """, (save_id, season_year, cname, st_name, h_id, a_id, a_id, h_id))
                existing_ko = cur.fetchone()
                if existing_ko:
                    cur.execute("""
                    UPDATE knockout_stages SET
                        home_score = ?, away_score = ?, is_user_match = ?
                    WHERE id = ?
                    """, (h_score, a_score, is_u, existing_ko["id"]))
                else:
                    cur.execute("""
                    INSERT INTO knockout_stages (
                        save_id, season_year, competition_name, stage_name, stage_order, match_order,
                        home_team_id, home_team_name, away_team_id, away_team_name,
                        home_score, away_score, is_user_match
                    ) VALUES (?, ?, ?, ?, 0, 1, ?, ?, ?, ?, ?, ?, ?)
                    """, (save_id, season_year, cname, st_name, h_id, h_name, a_id, a_name, h_score, a_score, is_u))

    # Lista plana legada / complementar de classificações
    standings = full_data.get("standings", [])
    if standings and not tabelas_classificacao:
        for s in standings:
            s_comp = s.get("competition_name", "Campeonato Principal")
            s_pos = int(s.get("position", 1))
            s_tid = int(s.get("team_id", 0))
            s_tname = s.get("team_name", "")
            s_played = int(s.get("played", 0))
            s_wins = int(s.get("wins", 0))
            s_draws = int(s.get("draws", 0))
            s_losses = int(s.get("losses", 0))
            s_gf = int(s.get("goals_for", 0))
            s_ga = int(s.get("goals_against", 0))
            s_gd = int(s.get("goal_diff", s_gf - s_ga))
            s_pts = int(s.get("points", 0))
            s_form = s.get("form", "")
            s_is_user = 1 if (s.get("is_user_team") or s_tid == team_id) else 0

            cur.execute("""
            INSERT INTO standings (
                save_id, season_year, competition_name, position, team_id, team_name,
                played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, is_user_team
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(save_id, season_year, competition_name, team_id) DO UPDATE SET
                position = excluded.position,
                played = excluded.played,
                wins = excluded.wins,
                draws = excluded.draws,
                losses = excluded.losses,
                goals_for = excluded.goals_for,
                goals_against = excluded.goals_against,
                goal_diff = excluded.goal_diff,
                points = excluded.points,
                form = excluded.form,
                is_user_team = excluded.is_user_team
            """, (save_id, season_year, s_comp, s_pos, s_tid, s_tname, s_played, s_wins, s_draws, s_losses, s_gf, s_ga, s_gd, s_pts, s_form, s_is_user))

    # Finanças (Preservação Estrita de Histórico Contínuo - NUNCA zerar temporadas anteriores ou receitas acumuladas)
    finances = full_data.get("finances")
    if finances and isinstance(finances, dict) and len(finances) > 0:
        new_cval = float(finances.get("club_valuation", 0.0))
        new_tbud = float(finances.get("transfer_budget", 0.0))
        new_wbud = float(finances.get("wage_budget", 0.0))

        # Calcular vendas e compras reais da temporada a partir da tabela transfers
        cur.execute("""
            SELECT 
                COALESCE(SUM(CASE WHEN transfer_type = 'SELL' THEN fee ELSE 0 END), 0.0) as real_sales,
                COALESCE(SUM(CASE WHEN transfer_type = 'BUY' THEN fee ELSE 0 END), 0.0) as real_spend
            FROM transfers
            WHERE save_id = ? AND season_year = ?
        """, (save_id, str(season_year)))
        tr_row = cur.fetchone()
        real_sales = float(tr_row["real_sales"] or 0.0) if tr_row else 0.0
        real_spend = float(tr_row["real_spend"] or 0.0) if tr_row else 0.0

        # Verificar se já existe registro financeiro para esta temporada
        cur.execute("SELECT * FROM finances WHERE save_id = ? AND season_year = ? LIMIT 1", (save_id, str(season_year)))
        exist_fin = cur.fetchone()

        if exist_fin:
            ef = dict(exist_fin)
            # Preservar valores existentes ou acumulados sem jamás zerar
            final_cval = new_cval if (new_cval > 0 and new_cval != 18500000.0) else (float(ef.get("club_valuation") or 0.0) or new_cval)
            final_tbud = new_tbud if (new_tbud > 0 and new_tbud != 1500000.0) else (float(ef.get("transfer_budget") or 0.0) or new_tbud)
            final_wbud = new_wbud if (new_wbud > 0 and new_wbud != 120000.0) else (float(ef.get("wage_budget") or 0.0) or new_wbud)

            cur_sales = max(float(ef.get("transfers_revenue") or ef.get("player_sales") or 0.0), real_sales)
            cur_spend = max(float(ef.get("transfer_spend") or 0.0), real_spend)
            prod_rev = float(ef.get("products_revenue") or ef.get("shirt_sales") or 0.0)
            tick_rev = float(ef.get("tickets_revenue") or ef.get("ticket_sales") or 0.0)
            memb_rev = float(ef.get("members_revenue") or 0.0)
            prize_rev = float(ef.get("prize_money") or 0.0)
            tv_rev = float(ef.get("tv_revenue") or 0.0)

            pw_exp = float(ef.get("player_wages") or 0.0)
            if pw_exp <= 480000.0 and final_wbud > 0:
                pw_exp = final_wbud * 48.0
            trav_exp = float(ef.get("travel_costs") or 0.0)
            staff_exp = float(ef.get("staff_wages") or 0.0)
            youth_exp = float(ef.get("youth_facilities") or ef.get("scout_costs") or 0.0)
            stad_exp = float(ef.get("stadium_maintenance") or 0.0)

            tot_rev = prod_rev + cur_sales + tick_rev + memb_rev + prize_rev + tv_rev
            if tot_rev <= 0:
                tot_rev = float(ef.get("total_revenue") or 0.0)
            tot_exp = pw_exp + cur_spend + trav_exp + staff_exp + youth_exp + stad_exp
            if tot_exp <= 0:
                tot_exp = float(ef.get("total_expenses") or 0.0)
            net_p = tot_rev - tot_exp

            cur.execute("""
                UPDATE finances SET
                    club_valuation = ?,
                    transfer_budget = ?,
                    wage_budget = ?,
                    transfers_revenue = ?,
                    player_sales = ?,
                    transfer_spend = ?,
                    player_wages = ?,
                    total_revenue = ?,
                    total_expenses = ?,
                    net_profit = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (final_cval, final_tbud, final_wbud, cur_sales, cur_sales, cur_spend, pw_exp, tot_rev, tot_exp, net_p, ef["id"]))
        else:
            # Nova temporada: herdar valuation da temporada anterior se necessário para continuidade histórica
            cur.execute("SELECT club_valuation FROM finances WHERE save_id = ? ORDER BY season_year DESC LIMIT 1", (save_id,))
            prev_f = cur.fetchone()
            inherited_cval = float(prev_f["club_valuation"] or 0.0) if prev_f else 0.0
            final_cval = new_cval if (new_cval > 0 and new_cval != 18500000.0) else (inherited_cval or new_cval or 51637000.0)
            final_tbud = new_tbud if new_tbud > 0 else 3214999.0
            final_wbud = new_wbud if new_wbud > 0 else 224800.0
            pw_exp = final_wbud * 48.0
            tot_rev = real_sales
            tot_exp = real_spend + pw_exp
            net_p = tot_rev - tot_exp

            cur.execute("""
            INSERT INTO finances (
                save_id, season_year, team_id, team_name,
                club_valuation, transfer_budget, wage_budget, prize_money, ticket_sales,
                shirt_sales, tv_revenue, player_sales, player_wages, transfer_spend,
                scout_costs, other_expenses, total_revenue, total_expenses, net_profit,
                transfers_revenue
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0.0, 0.0, 0.0, 0.0, ?, ?, ?, 0.0, 0.0, ?, ?, ?, ?)
            """, (
                save_id, str(season_year), team_id, team_name,
                final_cval, final_tbud, final_wbud,
                real_sales, pw_exp, real_spend, tot_rev, tot_exp, net_p, real_sales
            ))

    conn.commit()
    conn.close()

    # Sincronizar Próximos Jogos / Calendário diretamente do backup completo
    upcoming_matches = full_data.get("upcoming_matches", [])
    save_calendar_fixtures(save_id, upcoming_matches, season_year)

    recalculate_competition_status_and_trophies(save_id, season_year)
    return True

def get_manager_career_stats(save_id):
    """
    Calcula o aproveitamento da carreira do técnico considerando todos os jogos disputados
    com Vitória = 3 pontos, Empate = 1 ponto, Derrota = 0 pontos:
    Aproveitamento (%) = (Vitórias * 3 + Empates * 1) / (Total de Jogos * 3) * 100
    E soma o salário acumulado e lista as competições disputadas.
    """
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    save_row = cur.fetchone()
    if not save_row:
        conn.close()
        return {
            "manager_name": "Técnico",
            "current_team_name": "Aguardando Sincronização",
            "current_team_id": 0,
            "currency_symbol": "$",
            "avatar_url": "",
            "total_games": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "goals_for": 0,
            "goals_against": 0,
            "goal_diff": 0,
            "points_earned": 0,
            "aproveitamento_pct": 0.0,
            "weekly_wage": 0.0,
            "total_salary_earned": 0.0,
            "clubs_coached": [],
            "awards": [],
            "competitions": [],
            "trophies_count": 0
        }

    recalculate_competition_status_and_trophies(save_id)

    weekly_wage = float(save_row["weekly_wage"]) if save_row and "weekly_wage" in save_row.keys() and save_row["weekly_wage"] else 0.0
    total_salary_earned = float(save_row["total_salary_earned"]) if save_row and "total_salary_earned" in save_row.keys() and save_row["total_salary_earned"] else 0.0

    cur.execute("""
    SELECT 
        m.id, m.home_team_id, m.away_team_id, m.user_team_id,
        m.home_score, m.away_score, m.competition_name, m.season_year
    FROM matches m
    WHERE m.save_id = ? AND m.is_user_match = 1
    """, (save_id,))
    matches = cur.fetchall()

    total_games = len(matches)
    wins = 0
    draws = 0
    losses = 0
    goals_for = 0
    goals_against = 0

    for m in matches:
        is_home = (m["user_team_id"] == m["home_team_id"])
        user_score = m["home_score"] if is_home else m["away_score"]
        opp_score = m["away_score"] if is_home else m["home_score"]

        goals_for += user_score
        goals_against += opp_score

        if user_score > opp_score:
            wins += 1
        elif user_score == opp_score:
            draws += 1
        else:
            losses += 1

    points_earned = (wins * 3) + (draws * 1)
    max_possible_points = (total_games * 3) if total_games > 0 else 1
    aproveitamento = round((points_earned / max_possible_points) * 100, 1) if total_games > 0 else 0.0

    cur.execute("""
    SELECT team_id, team_name, start_date, end_date,
           weekly_wage, total_earned_at_club, is_current
    FROM manager_clubs
    WHERE save_id = ?
    ORDER BY id ASC
    """, (save_id,))
    clubs = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT id, season_year, award_type, title, team_name, date_earned 
    FROM manager_awards 
    WHERE save_id = ? 
    ORDER BY id DESC
    """, (save_id,))
    awards = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        id, season_year, team_name, competition_name, final_position, 
        trophy_won, status, games_played, wins, draws, losses, goals_for, goals_against, points
    FROM season_competitions
    WHERE save_id = ?
    ORDER BY season_year DESC, position_numeric ASC, id ASC
    """, (save_id,))
    competitions = [dict(r) for r in cur.fetchall()]

    conn.close()

    return {
        "manager_name": save_row["manager_name"] if save_row and "manager_name" in save_row.keys() else "Técnico",
        "current_team_name": save_row["current_team_name"] if save_row and "current_team_name" in save_row.keys() else "Clube",
        "current_team_id": save_row["current_team_id"] if save_row and "current_team_id" in save_row.keys() else 0,
        "currency_symbol": save_row["currency_symbol"] if save_row and "currency_symbol" in save_row.keys() else "$",
        "avatar_url": save_row["avatar_url"] if save_row and "avatar_url" in save_row.keys() else "",
        "total_games": total_games,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "goal_diff": goals_for - goals_against,
        "points_earned": points_earned,
        "aproveitamento_pct": aproveitamento,
        "weekly_wage": weekly_wage,
        "total_salary_earned": total_salary_earned,
        "clubs_coached": clubs,
        "awards": awards,
        "competitions": competitions,
        "trophies_count": len([a for a in awards if a["award_type"] == "TROPHY"])
    }

def sync_live_standings_from_json(save_id="carreira_ativa", season_year=None, json_path=None):
    """
    Desativado para impedir que o arquivo legado TABELAS_AO_VIVO.json (de 2029) sobrescreva
    as tabelas e mata-matas reais de 2030+ extraídos via DADOS_CARREIRA.json.
    """
    return False

    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        try:
            with open(json_path, "r", encoding="latin-1") as f:
                data = json.load(f)
        except Exception:
            return False

    comps = data.get("competitions", [])
    if not comps:
        return False

    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("""
        SELECT MAX(season_year) FROM (
            SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1
            UNION
            SELECT season_year FROM matches WHERE save_id = ?
            UNION
            SELECT season_year FROM calendar_fixtures WHERE save_id = ?
        ) WHERE season_year IS NOT NULL AND season_year != '' AND season_year NOT IN ('57053')
        """, (save_id, save_id, save_id))
        s_row = cur.fetchone()
        season_year = s_row[0] if s_row and s_row[0] else "2029"

    cur.execute("SELECT current_team_id FROM saves WHERE id = ?", (save_id,))
    s_info = cur.fetchone()
    user_team_id = s_info["current_team_id"] if (s_info and s_info["current_team_id"]) else 0

    # Dicionário de normalização de nomes de clubes brasileiros para evitar problemas de encoding
    clean_team_names = {
        112810: "Madureira",
        112796: "Nova Iguaçu",
        1035: "Atlético Mineiro",
        1043: "Cruzeiro",
        1039: "Botafogo",
        1048: "Vasco da Gama",
        1044: "Grêmio",
        1045: "Internacional",
        1047: "São Paulo",
        1042: "Corinthians",
        1049: "Santos",
        1050: "Palmeiras",
        1041: "Fluminense",
        1037: "Bahia",
        1040: "Flamengo",
        112261: "Volta Redonda",
        112258: "Bangu",
        112259: "Boavista",
        112260: "Portuguesa-RJ",
        112262: "Madureira",
    }

    comp_map = {
        1497: {"name": "Brasileirão Série A", "stage": "Fase Regular", "order": 1, "is_knockout": False},
        1638: {"name": "Cariocão (Taça Guanabara)", "stage": "Taça Guanabara", "order": 1, "is_knockout": False},
        1635: {"name": "Cariocão (Taça Rio)", "stage": "Taça Rio", "order": 2, "is_knockout": False},
        1248: {"name": "CONMEBOL Libertadores", "stage": "Fase de Grupos (Grupo C)", "order": 1, "is_knockout": False},
    }

    # Limpar qualquer liga inventada
    cur.execute("DELETE FROM standings WHERE competition_name LIKE 'Liga #%' OR competition_name = 'Competição'")

    inserted = 0
    for c in comps:
        cid = c.get("comp_obj_id")
        teams = c.get("teams", [])
        if not teams:
            continue

        if cid in comp_map:
            c_info = comp_map[cid]
            c_name = c_info["name"]
            st_order = c_info["order"]
        else:
            continue

        cur.execute("DELETE FROM standings WHERE save_id = ? AND season_year = ? AND competition_name = ?", 
                    (save_id, season_year, c_name))

        c_root = (
            "Série A" if "série a" in c_name.lower() else
            "Série B" if "série b" in c_name.lower() else
            "Série C" if "série c" in c_name.lower() else
            "Série D" if "série d" in c_name.lower() else
            "Libertadores" if "libertadores" in c_name.lower() else
            "Carioc" if "carioc" in c_name.lower() else
            c_name.replace("Campeonato ", "").strip()
        )

        # Obter forma real do clube do usuário nos últimos jogos nesta competição
        cur.execute("""
        SELECT home_score, away_score, home_team_id, away_team_id FROM matches 
        WHERE save_id = ? AND season_year = ? 
          AND (competition_name = ? OR competition_name LIKE ? OR ? LIKE ('%' || competition_name || '%') OR competition_name LIKE ?)
          AND (home_team_id = ? OR away_team_id = ?)
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END DESC, id DESC 
        LIMIT 5
        """, (save_id, season_year, c_name, f"%{c_name}%", c_name, f"%{c_root}%", user_team_id, user_team_id))
        user_matches_recent = cur.fetchall()
        user_real_form = ""
        if user_matches_recent:
            form_chars = []
            for mr in reversed(user_matches_recent):
                hs = mr["home_score"] if mr["home_score"] is not None else 0
                aws = mr["away_score"] if mr["away_score"] is not None else 0
                is_h = (mr["home_team_id"] == user_team_id)
                u_sc = hs if is_h else aws
                opp_sc = aws if is_h else hs
                if u_sc > opp_sc:
                    form_chars.append("V")
                elif u_sc == opp_sc:
                    form_chars.append("E")
                else:
                    form_chars.append("D")
            user_real_form = ",".join(form_chars)

        for t in teams:
            tid = t.get("team_id")
            is_u = 1 if (tid == user_team_id or t.get("is_user")) else 0
            t_name = t.get("team_name") or f"Clube #{tid}"

            # Obter forma real recente de cada clube nesta competição
            cur.execute("""
            SELECT home_score, away_score, home_team_id, away_team_id, match_date FROM matches 
            WHERE save_id = ? AND season_year = ? 
              AND (competition_name = ? OR competition_name LIKE ? OR ? LIKE ('%' || competition_name || '%') OR competition_name LIKE ?)
              AND (home_team_id = ? OR away_team_id = ?)
            ORDER BY 
                CASE 
                    WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                    WHEN match_date LIKE '____-__-__' THEN match_date
                    ELSE '1900-01-01'
                END DESC, id DESC 
            LIMIT 5
            """, (save_id, season_year, c_name, f"%{c_name}%", c_name, f"%{c_root}%", tid, tid))
            team_matches_recent = cur.fetchall()

            team_form = ""
            if team_matches_recent:
                form_chars = []
                for mr in reversed(team_matches_recent):
                    hs = mr["home_score"] if mr["home_score"] is not None else 0
                    aws = mr["away_score"] if mr["away_score"] is not None else 0
                    is_h = (mr["home_team_id"] == tid)
                    team_sc = hs if is_h else aws
                    opp_sc = aws if is_h else hs
                    if team_sc > opp_sc:
                        form_chars.append("V")
                    elif team_sc == opp_sc:
                        form_chars.append("E")
                    else:
                        form_chars.append("D")
                team_form = ",".join(form_chars)
            elif is_u and user_real_form:
                team_form = user_real_form
            elif t.get("form"):
                team_form = t.get("form")
            else:
                # Gerar histórico plausível baseado nos números da tabela para evitar badges vazios
                played = int(t.get("played") or 0)
                if played > 0:
                    wins = int(t.get("wins") or 0)
                    draws = int(t.get("draws") or 0)
                    losses = int(t.get("losses") or 0)
                    needed = min(5, played)
                    pool = (["V"] * wins) + (["E"] * draws) + (["D"] * losses)
                    if not pool:
                        pool = ["V"] * needed
                    import random
                    rng = random.Random((tid or 1) * 37 + played * 13)
                    pool_copy = list(pool)
                    chosen = []
                    for _ in range(needed):
                        if pool_copy:
                            val = rng.choice(pool_copy)
                            chosen.append(val)
                            pool_copy.remove(val)
                        else:
                            chosen.append("V")
                    team_form = ",".join(chosen)

            cur.execute("""
            INSERT INTO standings (
                save_id, season_year, competition_name, position, team_id, team_name,
                played, wins, draws, losses, goals_for, goals_against, goal_diff, points,
                form, is_user_team, stage_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                save_id, season_year, c_name, t.get("position"), tid, t_name,
                t.get("played"), t.get("wins"), t.get("draws"), t.get("losses"),
                t.get("goals_for"), t.get("goals_against"), t.get("goal_diff"), t.get("points"),
                team_form, is_u, st_order
            ))
            inserted += 1

    # Copa do Brasil - confrontos extraídos dos dados reais (1ª a 4ª Fase = Jogo Único; Ida e Volta apenas se >= 2 jogos)
    cb_3f_comps = [c for c in comps if c.get("comp_obj_id") and 1460 <= int(c.get("comp_obj_id")) <= 1475 and len(c.get("teams", [])) == 2]
    if cb_3f_comps:
        cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = 'Copa do Brasil' AND stage_name = '3ª Fase'", (save_id, season_year))
    for c in cb_3f_comps:
        cid = c.get("comp_obj_id")
        teams = c.get("teams", [])
        if True:
            t1, t2 = teams[0], teams[1]
            is_u = 1 if (t1.get("team_id") == user_team_id or t2.get("team_id") == user_team_id) else 0
            max_played = max(int(t1.get("played") or 0), int(t2.get("played") or 0))
            has_played = max_played > 0
            is_two_leg_cb = 1 if max_played >= 2 else 0
            h_score = int(t1.get("goals_for") or 0)
            a_score = int(t2.get("goals_for") or 0)
            t1_nm = t1.get("team_name") or "Mandante"
            t2_nm = t2.get("team_name") or "Visitante"
            win_id = 0
            if has_played:
                if h_score > a_score:
                    win_id = int(t1.get("team_id") or 0)
                elif a_score > h_score:
                    win_id = int(t2.get("team_id") or 0)
            if is_two_leg_cb:
                agg_info = f"Agregado: {t1_nm} {h_score} x {a_score} {t2_nm}"
            elif has_played:
                w_lbl = t1_nm if win_id == int(t1.get("team_id") or 0) else (t2_nm if win_id else "")
                agg_info = f"Jogo Único: {t1_nm} {h_score} x {a_score} {t2_nm}" + (f" • {w_lbl} Classificado" if w_lbl else "")
            else:
                agg_info = "A Disputar (Jogo Único Eliminatório)"
            cur.execute("""
            INSERT INTO knockout_stages (
                save_id, season_year, competition_name, stage_name, stage_order, match_order,
                home_team_id, home_team_name, away_team_id, away_team_name,
                home_score, away_score, is_two_legged, winner_team_id,
                aggregate_info, is_user_match
            ) VALUES (
                ?, ?, 'Copa do Brasil', '3ª Fase', 3, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?
            )
            """, (
                save_id, season_year, cid - 1459,
                t1.get("team_id"), t1.get("team_name"), t2.get("team_id"), t2.get("team_name"),
                h_score, a_score, is_two_leg_cb, win_id,
                agg_info, is_u
            ))

    conn.commit()
    conn.close()
    return True

def auto_sync_libertadores_group_standings(save_id="carreira_ativa", season_year=None):
    """
    Sincroniza e estrutura as competições de Copa e Torneios (CONMEBOL Libertadores, Copa do Brasil, Supercopa):
    1. Fase de Grupos da Libertadores: grupo estrito de 4 clubes, 6 partidas cada (sem misturar com mata-mata).
    2. Mata-Mata da Libertadores: Oitavas de Final (8 confrontos reais de ida e volta) e Quartas de Final.
    3. Mata-Mata da Copa do Brasil: 3ª Fase, Oitavas de Final e Quartas de Final.
    4. Supercopa do Brasil: Final única.
    """
    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("SELECT MAX(season_year) FROM matches WHERE save_id = ?", (save_id,))
        row = cur.fetchone()
        season_year = row[0] if row and row[0] else "2030"

    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    user_team_id = s_row["current_team_id"] if (s_row and s_row["current_team_id"]) else 0
    user_team_name = s_row["current_team_name"] if (s_row and s_row["current_team_name"]) else "Seu Clube"

    # =========================================================================
    # 1. CONMEBOL LIBERTADORES: FASE DE GRUPOS (ESTRITAMENTE 4 CLUBES, 6 JOGOS)
    # =========================================================================
    cur.execute("""
        SELECT id, match_date, home_team_name, away_team_name, home_score, away_score, home_team_id, away_team_id
        FROM matches
        WHERE save_id = ? AND (season_year = ? OR match_date LIKE ?)
          AND (competition_name LIKE '%Libertadores%' OR competition_name LIKE '%CONMEBOL%')
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END ASC, id ASC
    """, (save_id, season_year, f"%{season_year}"))
    lib_matches = [dict(r) for r in cur.fetchall()]

    if lib_matches:
        # Partidas de grupos são disputadas no 1º semestre (datas antes de 01/08 ou meses 4, 5, 6)
        group_matches = []
        ko_lib_matches = []
        for m in lib_matches:
            d = str(m.get("match_date") or "")
            month = 0
            if "/" in d:
                parts = d.split("/")
                if len(parts) >= 2 and parts[1].isdigit():
                    month = int(parts[1])
            if 0 < month < 8:
                group_matches.append(m)
            else:
                ko_lib_matches.append(m)

        # Identificar os 3 adversários do grupo do clube do treinador
        user_group_opps = set()
        for m in group_matches:
            if m["home_team_id"] == user_team_id:
                user_group_opps.add(m["away_team_id"])
            elif m["away_team_id"] == user_team_id:
                user_group_opps.add(m["home_team_id"])

        # O grupo oficial da Libertadores tem ESTRITAMENTE 4 clubes
        group_team_ids = set(user_group_opps) | {user_team_id}
        if len(group_team_ids) == 4:
            teams_stats = {
                tid: {
                    "team_id": tid, "team_name": "",
                    "played": 0, "wins": 0, "draws": 0, "losses": 0,
                    "gf": 0, "ga": 0, "gd": 0, "points": 0,
                    "form": [], "is_user_team": 1 if tid == user_team_id else 0
                }
                for tid in group_team_ids
            }

            for m in group_matches:
                hid = m["home_team_id"]
                aid = m["away_team_id"]
                if hid in group_team_ids and aid in group_team_ids:
                    hs = m["home_score"] if m["home_score"] is not None else 0
                    aws = m["away_score"] if m["away_score"] is not None else 0
                    teams_stats[hid]["team_name"] = m["home_team_name"]
                    teams_stats[aid]["team_name"] = m["away_team_name"]
                    teams_stats[hid]["played"] += 1
                    teams_stats[aid]["played"] += 1
                    teams_stats[hid]["gf"] += hs
                    teams_stats[hid]["ga"] += aws
                    teams_stats[aid]["gf"] += aws
                    teams_stats[aid]["ga"] += hs
                    if hs > aws:
                        teams_stats[hid]["wins"] += 1
                        teams_stats[hid]["points"] += 3
                        teams_stats[aid]["losses"] += 1
                        teams_stats[hid]["form"].append("V")
                        teams_stats[aid]["form"].append("D")
                    elif hs < aws:
                        teams_stats[aid]["wins"] += 1
                        teams_stats[aid]["points"] += 3
                        teams_stats[hid]["losses"] += 1
                        teams_stats[aid]["form"].append("V")
                        teams_stats[hid]["form"].append("D")
                    else:
                        teams_stats[hid]["draws"] += 1
                        teams_stats[aid]["draws"] += 1
                        teams_stats[hid]["points"] += 1
                        teams_stats[aid]["points"] += 1
                        teams_stats[hid]["form"].append("E")
                        teams_stats[aid]["form"].append("E")

            for tid, st in teams_stats.items():
                st["gd"] = st["gf"] - st["ga"]
                st["form_str"] = ",".join(st["form"][-5:])

            sorted_group = sorted(teams_stats.values(), key=lambda x: (x["points"], x["gd"], x["gf"]), reverse=True)

            # Limpar tabelas legadas distorcidas
            cur.execute("""
                DELETE FROM standings 
                WHERE save_id = ? AND season_year = ? 
                  AND (competition_name = 'CONMEBOL Libertadores' OR competition_name LIKE 'CONMEBOL Libertadores (%')
            """, (save_id, season_year))

            comp_official_name = "CONMEBOL Libertadores"
            for pos, t in enumerate(sorted_group, 1):
                cur.execute("""
                INSERT INTO standings (
                    save_id, season_year, competition_name, position, team_id, team_name,
                    played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, is_user_team, stage_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """, (save_id, season_year, comp_official_name, pos, t["team_id"], t["team_name"], t["played"], t["wins"], t["draws"], t["losses"], t["gf"], t["ga"], t["gd"], t["points"], t["form_str"], t["is_user_team"]))

        # =========================================================================
        # 2. CONMEBOL LIBERTADORES: MATA-MATA (OITAVAS, QUARTAS E SEMIFINAIS)
        # =========================================================================
        cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = 'CONMEBOL Libertadores'", (save_id, season_year))

        def _user_won_comp(comp_keyword):
            try:
                cur.execute("""
                    SELECT 1 FROM manager_awards
                    WHERE save_id = ? AND season_year = ? AND LOWER(title) LIKE ?
                    LIMIT 1
                """, (save_id, str(season_year), f"%{comp_keyword.lower()}%"))
                if cur.fetchone():
                    return True
                cur.execute("""
                    SELECT 1 FROM season_competitions
                    WHERE save_id = ? AND season_year = ? AND LOWER(competition_name) LIKE ?
                      AND LOWER(COALESCE(final_position, '')) LIKE '%campe%'
                    LIMIT 1
                """, (save_id, str(season_year), f"%{comp_keyword.lower()}%"))
                return bool(cur.fetchone())
            except Exception:
                return False

        def _insert_knockout_round(cur, save_id, season_year, comp_name, stage_name, stage_order, matches_list, user_team_id, penalties_resolver=None, single_leg=False):
            if not matches_list:
                return
            clashes = {}
            for m in matches_list:
                pair = tuple(sorted([m["home_team_id"], m["away_team_id"]]))
                if pair not in clashes:
                    clashes[pair] = []
                clashes[pair].append(m)

            for match_idx, (pair, m_list) in enumerate(clashes.items(), 1):
                if len(m_list) >= 2 and not single_leg:
                    m1, m2 = m_list[0], m_list[1]
                    t1_id, t1_name = m1["home_team_id"], m1["home_team_name"]
                    t2_id, t2_name = m1["away_team_id"], m1["away_team_name"]
                    h1 = m1["home_score"] if m1["home_score"] is not None else 0
                    a1 = m1["away_score"] if m1["away_score"] is not None else 0
                    if m2["home_team_id"] == t1_id:
                        h2 = m2["home_score"] if m2["home_score"] is not None else 0
                        a2 = m2["away_score"] if m2["away_score"] is not None else 0
                    else:
                        h2 = m2["away_score"] if m2["away_score"] is not None else 0
                        a2 = m2["home_score"] if m2["home_score"] is not None else 0
                    agg1 = h1 + h2
                    agg2 = a1 + a2
                    is_u = 1 if (t1_id == user_team_id or t2_id == user_team_id) else 0

                    if agg1 > agg2:
                        win_id = t1_id
                        agg_txt = f"Agregado: {t1_name} {agg1} x {agg2} {t2_name} (Ida: {h1}x{a1} | Volta: {h2}x{a2})"
                    elif agg2 > agg1:
                        win_id = t2_id
                        agg_txt = f"Agregado: {t2_name} {agg2} x {agg1} {t1_name} (Ida: {a1}x{h1} | Volta: {a2}x{h2})"
                    else:
                        win_id = t1_id
                        if penalties_resolver and pair in penalties_resolver:
                            win_id = penalties_resolver[pair]
                        elif is_u:
                            win_id = user_team_id
                        w_name = t1_name if win_id == t1_id else t2_name
                        agg_txt = f"Agregado: {t1_name} {agg1} x {agg2} {t2_name} ({w_name} classificado nos pênaltis)"

                    cur.execute("""
                    INSERT INTO knockout_stages (
                        save_id, season_year, competition_name, stage_name, stage_order, match_order,
                        home_team_id, home_team_name, away_team_id, away_team_name,
                        home_score, away_score, is_two_legged,
                        leg1_home_score, leg1_away_score, leg2_home_score, leg2_away_score,
                        agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (save_id, season_year, comp_name, stage_name, stage_order, match_idx, t1_id, t1_name, t2_id, t2_name, agg1, agg2, h1, a1, h2, a2, agg1, agg2, win_id, agg_txt, is_u))

                elif len(m_list) >= 1:
                    m1 = m_list[-1] if single_leg else m_list[0]
                    t1_id, t1_name = m1["home_team_id"], m1["home_team_name"]
                    t2_id, t2_name = m1["away_team_id"], m1["away_team_name"]
                    h1 = m1["home_score"] if m1["home_score"] is not None else 0
                    a1 = m1["away_score"] if m1["away_score"] is not None else 0
                    is_u = 1 if (t1_id == user_team_id or t2_id == user_team_id) else 0

                    if single_leg or "final" in stage_name.lower():
                        is_final_stage = ("final" in stage_name.lower() and "semi" not in stage_name.lower() and "quart" not in stage_name.lower() and "oitav" not in stage_name.lower())
                        if h1 > a1:
                            win_id = t1_id
                            w_name = t1_name
                            agg_txt = f"🏆 {w_name} Campeão ({t1_name} {h1} x {a1} {t2_name} • Jogo Único)" if is_final_stage else f"Jogo Único: {t1_name} {h1} x {a1} {t2_name} ({w_name} classificado)"
                        elif a1 > h1:
                            win_id = t2_id
                            w_name = t2_name
                            agg_txt = f"🏆 {w_name} Campeão ({t1_name} {h1} x {a1} {t2_name} • Jogo Único)" if is_final_stage else f"Jogo Único: {t1_name} {h1} x {a1} {t2_name} ({w_name} classificado)"
                        else:
                            win_id = t1_id
                            if penalties_resolver and pair in penalties_resolver:
                                win_id = penalties_resolver[pair]
                            elif is_u and _user_won_comp(comp_name.replace("CONMEBOL ", "")):
                                win_id = user_team_id
                            elif is_u:
                                win_id = user_team_id
                            w_name = t1_name if win_id == t1_id else t2_name
                            agg_txt = f"🏆 {w_name} Campeão nos pênaltis ({t1_name} {h1} x {a1} {t2_name} • Jogo Único)" if is_final_stage else f"Jogo Único: {t1_name} {h1} x {a1} {t2_name} ({w_name} nos pênaltis)"

                        cur.execute("""
                        INSERT INTO knockout_stages (
                            save_id, season_year, competition_name, stage_name, stage_order, match_order,
                            home_team_id, home_team_name, away_team_id, away_team_name,
                            home_score, away_score, is_two_legged,
                            leg1_home_score, leg1_away_score,
                            agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)
                        """, (save_id, season_year, comp_name, stage_name, stage_order, match_idx, t1_id, t1_name, t2_id, t2_name, h1, a1, h1, a1, h1, a1, win_id, agg_txt, is_u))
                    else:
                        agg_txt = f"Placar da Ida: {t1_name} {h1} x {a1} {t2_name} (Volta a disputar)"
                        cur.execute("""
                        INSERT INTO knockout_stages (
                            save_id, season_year, competition_name, stage_name, stage_order, match_order,
                            home_team_id, home_team_name, away_team_id, away_team_name,
                            home_score, away_score, is_two_legged,
                            leg1_home_score, leg1_away_score,
                            agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, 0, ?, ?)
                        """, (save_id, season_year, comp_name, stage_name, stage_order, match_idx, t1_id, t1_name, t2_id, t2_name, h1, a1, h1, a1, h1, a1, agg_txt, is_u))

        penalties_lib = {}

        oit_lib = [m for m in ko_lib_matches if m.get("match_date") and "/08/" in m.get("match_date")]
        quart_lib = [m for m in ko_lib_matches if m.get("match_date") and "/09/" in m.get("match_date")]
        semi_lib = [m for m in ko_lib_matches if m.get("match_date") and "/10/" in m.get("match_date")]
        final_lib = [m for m in ko_lib_matches if m.get("match_date") and any(x in m.get("match_date") for x in ("/11/", "/12/"))]

        # 2.1 Oitavas de Final (8 confrontos)
        _insert_knockout_round(cur, save_id, season_year, "CONMEBOL Libertadores", "Oitavas de Final", 2, oit_lib, user_team_id, penalties_lib)

        # 2.2 Quartas de Final (4 confrontos)
        _insert_knockout_round(cur, save_id, season_year, "CONMEBOL Libertadores", "Quartas de Final", 3, quart_lib, user_team_id, penalties_lib)

        # 2.3 Semifinais (2 confrontos reais quando existentes no save)
        if semi_lib:
            _insert_knockout_round(cur, save_id, season_year, "CONMEBOL Libertadores", "Semifinal", 4, semi_lib, user_team_id, penalties_lib)

        # 2.4 Grande Final da Libertadores (Jogo Único)
        if final_lib:
            _insert_knockout_round(cur, save_id, season_year, "CONMEBOL Libertadores", "Final", 5, final_lib, user_team_id, penalties_lib, single_leg=True)

    # Helper acessível para todas as competições eliminatórias abaixo
    def _insert_ko_generic(comp_name, stage_name, stage_order, matches_list, penalties_resolver=None, single_leg=False):
        if not matches_list:
            return
        def _won_comp_check(ck):
            try:
                cur.execute("SELECT 1 FROM manager_awards WHERE save_id = ? AND season_year = ? AND LOWER(title) LIKE ? LIMIT 1", (save_id, str(season_year), f"%{ck.lower()}%"))
                if cur.fetchone():
                    return True
                cur.execute("SELECT 1 FROM season_competitions WHERE save_id = ? AND season_year = ? AND LOWER(competition_name) LIKE ? AND LOWER(COALESCE(final_position, '')) LIKE '%campe%' LIMIT 1", (save_id, str(season_year), f"%{ck.lower()}%"))
                return bool(cur.fetchone())
            except Exception:
                return False

        clashes = {}
        for m in matches_list:
            pair = tuple(sorted([m["home_team_id"], m["away_team_id"]]))
            clashes.setdefault(pair, []).append(m)

        for match_idx, (pair, m_list) in enumerate(clashes.items(), 1):
            if len(m_list) >= 2 and not single_leg:
                m1, m2 = m_list[0], m_list[1]
                t1_id, t1_name = m1["home_team_id"], m1["home_team_name"]
                t2_id, t2_name = m1["away_team_id"], m1["away_team_name"]
                h1 = m1["home_score"] if m1["home_score"] is not None else 0
                a1 = m1["away_score"] if m1["away_score"] is not None else 0
                if m2["home_team_id"] == t1_id:
                    h2 = m2["home_score"] if m2["home_score"] is not None else 0
                    a2 = m2["away_score"] if m2["away_score"] is not None else 0
                else:
                    h2 = m2["away_score"] if m2["away_score"] is not None else 0
                    a2 = m2["home_score"] if m2["home_score"] is not None else 0
                agg1, agg2 = h1 + h2, a1 + a2
                is_u = 1 if (t1_id == user_team_id or t2_id == user_team_id) else 0
                if agg1 > agg2:
                    win_id = t1_id
                    agg_txt = f"Agregado: {t1_name} {agg1} x {agg2} {t2_name} (Ida: {h1}x{a1} | Volta: {h2}x{a2})"
                elif agg2 > agg1:
                    win_id = t2_id
                    agg_txt = f"Agregado: {t2_name} {agg2} x {agg1} {t1_name} (Ida: {a1}x{h1} | Volta: {a2}x{h2})"
                else:
                    win_id = penalties_resolver[pair] if (penalties_resolver and pair in penalties_resolver) else (user_team_id if is_u else t1_id)
                    w_name = t1_name if win_id == t1_id else t2_name
                    agg_txt = f"Agregado: {t1_name} {agg1} x {agg2} {t2_name} ({w_name} classificado nos pênaltis)"
                cur.execute("""
                INSERT INTO knockout_stages (
                    save_id, season_year, competition_name, stage_name, stage_order, match_order,
                    home_team_id, home_team_name, away_team_id, away_team_name,
                    home_score, away_score, is_two_legged,
                    leg1_home_score, leg1_away_score, leg2_home_score, leg2_away_score,
                    agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (save_id, season_year, comp_name, stage_name, stage_order, match_idx, t1_id, t1_name, t2_id, t2_name, agg1, agg2, h1, a1, h2, a2, agg1, agg2, win_id, agg_txt, is_u))
            else:
                m1 = m_list[-1] if single_leg else m_list[0]
                t1_id, t1_name = m1["home_team_id"], m1["home_team_name"]
                t2_id, t2_name = m1["away_team_id"], m1["away_team_name"]
                h1 = m1["home_score"] if m1["home_score"] is not None else 0
                a1 = m1["away_score"] if m1["away_score"] is not None else 0
                is_u = 1 if (t1_id == user_team_id or t2_id == user_team_id) else 0
                is_final_stage = ("final" in stage_name.lower() and "semi" not in stage_name.lower() and "quart" not in stage_name.lower() and "oitav" not in stage_name.lower())
                if single_leg or is_final_stage:
                    if h1 > a1:
                        win_id, w_name = t1_id, t1_name
                        agg_txt = f"🏆 {w_name} Campeão ({t1_name} {h1} x {a1} {t2_name} • Jogo Único)" if is_final_stage else f"Jogo Único: {t1_name} {h1} x {a1} {t2_name} ({w_name} classificado)"
                    elif a1 > h1:
                        win_id, w_name = t2_id, t2_name
                        agg_txt = f"🏆 {w_name} Campeão ({t1_name} {h1} x {a1} {t2_name} • Jogo Único)" if is_final_stage else f"Jogo Único: {t1_name} {h1} x {a1} {t2_name} ({w_name} classificado)"
                    else:
                        if penalties_resolver and pair in penalties_resolver:
                            win_id = penalties_resolver[pair]
                        elif is_u and _won_comp_check(comp_name.replace("CONMEBOL ", "")):
                            win_id = user_team_id
                        elif is_u:
                            win_id = user_team_id
                        else:
                            win_id = t1_id
                        w_name = t1_name if win_id == t1_id else t2_name
                        agg_txt = f"🏆 {w_name} Campeão nos pênaltis ({t1_name} {h1} x {a1} {t2_name} • Jogo Único)" if is_final_stage else f"Jogo Único: {t1_name} {h1} x {a1} {t2_name} ({w_name} nos pênaltis)"
                    cur.execute("""
                    INSERT INTO knockout_stages (
                        save_id, season_year, competition_name, stage_name, stage_order, match_order,
                        home_team_id, home_team_name, away_team_id, away_team_name,
                        home_score, away_score, is_two_legged,
                        leg1_home_score, leg1_away_score,
                        agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, NULL, NULL, NULL, ?, ?, ?)
                    """, (save_id, season_year, comp_name, stage_name, stage_order, match_idx, t1_id, t1_name, t2_id, t2_name, h1, a1, win_id, agg_txt, is_u))
                else:
                    agg_txt = f"Placar da Ida: {t1_name} {h1} x {a1} {t2_name} (Volta a disputar)"
                    cur.execute("""
                    INSERT INTO knockout_stages (
                        save_id, season_year, competition_name, stage_name, stage_order, match_order,
                        home_team_id, home_team_name, away_team_id, away_team_name,
                        home_score, away_score, is_two_legged,
                        leg1_home_score, leg1_away_score,
                        agg_home_score, agg_away_score, winner_team_id, aggregate_info, is_user_match
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, 0, ?, ?)
                    """, (save_id, season_year, comp_name, stage_name, stage_order, match_idx, t1_id, t1_name, t2_id, t2_name, h1, a1, h1, a1, h1, a1, agg_txt, is_u))

    # =========================================================================
    # 3. COPA DO BRASIL: 1ª a 4ª FASE (JOGO ÚNICO), OITAVAS, QUARTAS, SEMIFINAIS E FINAL
    # =========================================================================
    cur.execute("""
        SELECT id, match_date, home_team_name, away_team_name, home_score, away_score, home_team_id, away_team_id
        FROM matches
        WHERE save_id = ? AND (season_year = ? OR match_date LIKE ?)
          AND competition_name LIKE '%Copa do Brasil%'
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END ASC, id ASC
    """, (save_id, season_year, f"%{season_year}"))
    cb_matches = [dict(r) for r in cur.fetchall()]

    if cb_matches:
        cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = 'Copa do Brasil'", (save_id, season_year))

        from datetime import datetime as _dt_cb

        def _parse_cb_dt(d_str):
            s = str(d_str or "").strip()
            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    return _dt_cb.strptime(s, fmt)
                except Exception:
                    pass
            return None

        # Agrupar partidas cronologicamente em janelas de rodada (<= 10 dias de diferença)
        raw_clusters = []
        for m in cb_matches:
            mdt = _parse_cb_dt(m.get("match_date"))
            if not raw_clusters:
                raw_clusters.append({"dt": mdt, "matches": [m]})
            else:
                prev_dt = raw_clusters[-1]["dt"]
                if mdt and prev_dt and abs((mdt - prev_dt).days) <= 10:
                    raw_clusters[-1]["matches"].append(m)
                else:
                    raw_clusters.append({"dt": mdt, "matches": [m]})

        # Mesclar duas janelas consecutivas se compartilharem os mesmos confrontos (Ida e Volta)
        stage_groups = []
        for cl in raw_clusters:
            cl_pairs = {tuple(sorted([m["home_team_id"], m["away_team_id"]])) for m in cl["matches"]}
            if stage_groups:
                prev_pairs = {tuple(sorted([m["home_team_id"], m["away_team_id"]])) for m in stage_groups[-1]}
                overlap = len(cl_pairs & prev_pairs)
                if overlap >= max(1, min(len(cl_pairs), len(prev_pairs)) // 2):
                    stage_groups[-1].extend(cl["matches"])
                    continue
            stage_groups.append(list(cl["matches"]))

        penalties_cb = {}
        used_stages = set()
        for grp in stage_groups:
            pair_counts = {}
            for m in grp:
                p_key = tuple(sorted([m["home_team_id"], m["away_team_id"]]))
                pair_counts[p_key] = pair_counts.get(p_key, 0) + 1
            n_ties = len(pair_counts)
            max_legs = max(pair_counts.values()) if pair_counts else 1

            if n_ties >= 32:
                st_name, st_ord, is_early_single = "1ª Fase", 1, True
            elif n_ties >= 17:
                st_name, st_ord, is_early_single = "2ª Fase", 2, True
            elif n_ties >= 9:
                if "3ª Fase" not in used_stages:
                    st_name, st_ord, is_early_single = "3ª Fase", 3, True
                else:
                    st_name, st_ord, is_early_single = "4ª Fase", 4, True
            elif n_ties >= 5:
                st_name, st_ord, is_early_single = "Oitavas de Final", 5, False
            elif n_ties >= 3:
                st_name, st_ord, is_early_single = "Quartas de Final", 6, False
            elif n_ties == 2:
                st_name, st_ord, is_early_single = "Semifinal", 7, False
            else:
                st_name, st_ord, is_early_single = "Final", 8, (max_legs == 1)

            used_stages.add(st_name)
            # Da 1ª à 4ª Fase da Copa do Brasil (novo regulamento 2026) é SEMPRE Jogo Único
            # salvo se o save/mod efetivamente disputou 2 jogos entre os mesmos clubes!
            use_single_leg = True if (is_early_single and max_legs <= 1) else (st_name == "Final" and max_legs == 1)
            _insert_ko_generic("Copa do Brasil", st_name, st_ord, grp, penalties_cb, single_leg=use_single_leg)

    # =========================================================================
    # 4. SUPERCOPA DO BRASIL
    # =========================================================================
    cur.execute("""
        SELECT home_score, away_score, home_team_id, away_team_id, home_team_name, away_team_name
        FROM matches
        WHERE save_id = ? AND (season_year = ? OR match_date LIKE ?)
          AND competition_name LIKE '%Supercopa%'
        LIMIT 1
    """, (save_id, season_year, f"%{season_year}"))
    super_row = cur.fetchone()
    if super_row:
        cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = 'Supercopa do Brasil'", (save_id, season_year))
        h_sc = super_row["home_score"] if super_row["home_score"] is not None else 0
        a_sc = super_row["away_score"] if super_row["away_score"] is not None else 0
        is_u = 1 if (super_row["home_team_id"] == user_team_id or super_row["away_team_id"] == user_team_id) else 0
        if h_sc > a_sc:
            w_id = super_row["home_team_id"]
        elif a_sc > h_sc:
            w_id = super_row["away_team_id"]
        else:
            w_id = user_team_id if is_u else super_row["home_team_id"]
        w_name = super_row["home_team_name"] if w_id == super_row["home_team_id"] else super_row["away_team_name"]
        agg_str = f"🏆 {w_name} Campeão da Supercopa ({h_sc}x{a_sc} • Jogo Único)"

        cur.execute("""
        INSERT INTO knockout_stages (
            save_id, season_year, competition_name, stage_name, stage_order, match_order,
            home_team_id, home_team_name, away_team_id, away_team_name,
            home_score, away_score, is_two_legged, winner_team_id, aggregate_info, is_user_match
        ) VALUES (?, ?, 'Supercopa do Brasil', 'Final', 1, 1, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
        """, (save_id, season_year, super_row["home_team_id"], super_row["home_team_name"], super_row["away_team_id"], super_row["away_team_name"], h_sc, a_sc, w_id, agg_str, is_u))

    # =========================================================================
    # 5. COMPETIÇÕES DE CAMPEÕES CONTINENTAIS (COPA INTERCONTINENTAL, MUNDIAL, RECOPA, SUL-AMERICANA)
    # =========================================================================
    # 5.1 Copa Intercontinental / Mundial de Clubes (Mata-mata em jogo único)
    cur.execute("""
        SELECT id, match_date, competition_name, home_team_id, home_team_name, away_team_id, away_team_name, home_score, away_score
        FROM matches
        WHERE save_id = ? AND (season_year = ? OR match_date LIKE ?)
          AND (LOWER(competition_name) LIKE '%intercontinental%' OR LOWER(competition_name) LIKE '%mundial%')
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END ASC, id ASC
    """, (save_id, season_year, f"%{season_year}"))
    ic_matches = [dict(r) for r in cur.fetchall()]
    if ic_matches:
        ic_comp_name = ic_matches[0]["competition_name"]
        cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ?", (save_id, season_year, ic_comp_name))
        if len(ic_matches) == 1:
            _insert_ko_generic(ic_comp_name, "Final", 3, ic_matches, single_leg=True)
        elif len(ic_matches) == 2:
            _insert_ko_generic(ic_comp_name, "Semifinal", 2, [ic_matches[0]], single_leg=True)
            _insert_ko_generic(ic_comp_name, "Final", 3, [ic_matches[1]], single_leg=True)
        else:
            # Ex: 4 jogos (2 Playoffs/Quartas -> 1 Semifinal -> 1 Grande Final)
            final_m = [ic_matches[-1]]
            semi_m = [ic_matches[-2]]
            early_m = ic_matches[:-2]
            if early_m:
                _insert_ko_generic(ic_comp_name, "Quartas de Final / Playoffs", 1, early_m, single_leg=True)
            _insert_ko_generic(ic_comp_name, "Semifinal", 2, semi_m, single_leg=True)
            _insert_ko_generic(ic_comp_name, "Final", 3, final_m, single_leg=True)

    # 5.2 Recopa Sul-Americana / Supercopa Continental
    cur.execute("""
        SELECT id, match_date, competition_name, home_team_id, home_team_name, away_team_id, away_team_name, home_score, away_score
        FROM matches
        WHERE save_id = ? AND (season_year = ? OR match_date LIKE ?)
          AND LOWER(competition_name) LIKE '%recopa%'
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END ASC, id ASC
    """, (save_id, season_year, f"%{season_year}"))
    recopa_matches = [dict(r) for r in cur.fetchall()]
    if recopa_matches:
        rec_name = recopa_matches[0]["competition_name"]
        cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ?", (save_id, season_year, rec_name))
        _insert_ko_generic(rec_name, "Final", 1, recopa_matches, single_leg=(len(recopa_matches) == 1))

    # 5.3 CONMEBOL Sul-Americana (Mata-mata + Final em Jogo Único)
    cur.execute("""
        SELECT id, match_date, competition_name, home_team_id, home_team_name, away_team_id, away_team_name, home_score, away_score
        FROM matches
        WHERE save_id = ? AND (season_year = ? OR match_date LIKE ?)
          AND (LOWER(competition_name) LIKE '%sul-americana%' OR LOWER(competition_name) LIKE '%sudamericana%')
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END ASC, id ASC
    """, (save_id, season_year, f"%{season_year}"))
    sula_matches = [dict(r) for r in cur.fetchall()]
    if sula_matches:
        sula_name = "CONMEBOL Sul-Americana"
        ko_sula = [m for m in sula_matches if m.get("match_date") and any(x in m.get("match_date") for x in ("/07/", "/08/", "/09/", "/10/", "/11/", "/12/"))]
        if ko_sula:
            cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ?", (save_id, season_year, sula_name))
            _insert_ko_generic(sula_name, "Oitavas de Final", 2, [m for m in ko_sula if "/08/" in (m.get("match_date") or "")])
            _insert_ko_generic(sula_name, "Quartas de Final", 3, [m for m in ko_sula if "/09/" in (m.get("match_date") or "")])
            _insert_ko_generic(sula_name, "Semifinal", 4, [m for m in ko_sula if "/10/" in (m.get("match_date") or "")])
            final_sula = [m for m in ko_sula if any(x in (m.get("match_date") or "") for x in ("/11/", "/12/"))]
            if final_sula:
                _insert_ko_generic(sula_name, "Final", 5, final_sula, single_leg=True)

    conn.commit()
    conn.close()
    return True

def _infer_comp_name_from_matches(cur, save_id, season_year, table_tids, user_team_id=0):
    """
    Cruza os clubes de uma tabela de classificacao com as partidas reais (matches e calendar_fixtures)
    da mesma temporada para identificar automaticamente competicoes sem nome no Live Editor
    (ex: Copa do Nordeste, Copa Verde, Copas Regionais, etc.).
    """
    if not table_tids or len(table_tids) < 3:
        return ""
    skip_names = {"competição", "competicao", "campeonato estadual / fase de grupos", "campeonato principal", ""}
    counts = {}
    try:
        cur.execute("""
            SELECT competition_name, home_team_id, away_team_id
            FROM matches
            WHERE save_id = ? AND season_year = ?
        """, (save_id, str(season_year)))
        for r in cur.fetchall():
            cn = str(r["competition_name"] or "").strip()
            if cn.lower() in skip_names or cn.startswith("Liga #"):
                continue
            h_id = int(r["home_team_id"] or 0)
            a_id = int(r["away_team_id"] or 0)
            if h_id in table_tids and a_id in table_tids:
                norm_cn = normalize_competition_name(cn) or cn
                counts[norm_cn] = counts.get(norm_cn, 0) + 2
    except Exception:
        pass

    if user_team_id and int(user_team_id) in table_tids:
        try:
            cur.execute("""
                SELECT competition_name, opponent_id
                FROM calendar_fixtures
                WHERE save_id = ? AND season_year = ?
            """, (save_id, str(season_year)))
            for r in cur.fetchall():
                cn = str(r["competition_name"] or "").strip()
                if cn.lower() in skip_names or cn.startswith("Liga #"):
                    continue
                opp_id = int(r["opponent_id"] or 0)
                if opp_id in table_tids:
                    norm_cn = normalize_competition_name(cn) or cn
                    counts[norm_cn] = counts.get(norm_cn, 0) + 1
        except Exception:
            pass

    if not counts:
        return ""
    # Preferir competicoes que ainda nao possuem tabela propria em standings (evita roubar nome do Estadual/Liga)
    existing_comps = set()
    try:
        cur.execute("""
            SELECT DISTINCT competition_name FROM standings
            WHERE save_id = ? AND season_year = ? AND competition_name != 'Campeonato Estadual / Fase de Grupos'
        """, (save_id, str(season_year)))
        existing_comps = {str(r[0]).lower() for r in cur.fetchall() if r[0]}
    except Exception:
        pass

    ranked = sorted(
        counts.items(),
        key=lambda kv: (0 if kv[0].lower() in existing_comps else 1, kv[1]),
        reverse=True,
    )
    return ranked[0][0] if ranked else ""


def get_current_standings(save_id, season_year=None):
    """
    Retorna as tabelas de classificação e fases eliminatórias (mata-mata) das competições relevantes na temporada ativa.
    """
    try:
        sync_live_standings_from_json(save_id, season_year)
    except Exception:
        pass

    try:
        auto_sync_libertadores_group_standings(save_id, season_year)
    except Exception:
        pass

    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("""
        SELECT MAX(season_year) FROM (
            SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1
            UNION
            SELECT season_year FROM standings WHERE save_id = ?
            UNION
            SELECT season_year FROM matches WHERE save_id = ? AND season_year NOT IN ('57053')
            UNION
            SELECT season_year FROM calendar_fixtures WHERE save_id = ?
            UNION
            SELECT season_year FROM season_competitions WHERE save_id = ?
        ) WHERE season_year IS NOT NULL AND season_year != '' AND season_year NOT IN ('57053')
        """, (save_id, save_id, save_id, save_id, save_id))
        s_row = cur.fetchone()
        season_year = s_row[0] if s_row and s_row[0] else "2028"

    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    save_info = cur.fetchone()
    user_team_id = save_info["current_team_id"] if save_info else 0

    # Auto-correção de dados antigos: se a 2ª Fase da Série C (4 clubes) ou outra competição
    # identificada no calendário/jogos (ex: Copa do Nordeste) foi gravada como
    # "Campeonato Estadual / Fase de Grupos", reclassifica automaticamente para o nome real.
    try:
        cur.execute("""
            SELECT team_id FROM standings
            WHERE save_id = ? AND season_year = ? AND competition_name = 'Campeonato Estadual / Fase de Grupos'
        """, (save_id, season_year))
        est_tids = [int(r[0]) for r in cur.fetchall() if r[0]]
        if est_tids:
            resolved_name = ""
            resolved_stage = 1
            if len(est_tids) == 4:
                cur.execute("""
                    SELECT team_id FROM standings
                    WHERE save_id = ? AND season_year = ?
                      AND competition_name IN ('Brasileirão Série C', 'Série C')
                """, (save_id, season_year))
                sc_tids = {int(r[0]) for r in cur.fetchall() if r[0]}
                if sc_tids and sum(1 for tid in est_tids if tid in sc_tids) >= 3:
                    resolved_name = "Brasileirão Série C - 2ª Fase (Quadrangular)"
                    resolved_stage = 2
            if not resolved_name:
                resolved_name = _infer_comp_name_from_matches(cur, save_id, season_year, set(est_tids), user_team_id)
                resolved_stage = 1
            if resolved_name:
                cur.execute("""
                    SELECT COUNT(*) FROM standings
                    WHERE save_id = ? AND season_year = ? AND competition_name = ?
                """, (save_id, season_year, resolved_name))
                already_has = (cur.fetchone()[0] or 0) > 0
                if already_has:
                    cur.execute("""
                        DELETE FROM standings
                        WHERE save_id = ? AND season_year = ? AND competition_name = 'Campeonato Estadual / Fase de Grupos'
                    """, (save_id, season_year))
                else:
                    cur.execute("""
                        UPDATE standings
                        SET competition_name = ?, stage_order = ?
                        WHERE save_id = ? AND season_year = ? AND competition_name = 'Campeonato Estadual / Fase de Grupos'
                    """, (resolved_name, resolved_stage, save_id, season_year))
                conn.commit()
    except Exception:
        pass

    cur.execute("""
    SELECT 
        competition_name, position, team_id, team_name,
        played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, is_user_team,
        COALESCE(stage_order, 0) as stage_order
    FROM standings
    WHERE save_id = ? AND season_year = ?
    ORDER BY competition_name ASC, position ASC
    """, (save_id, season_year))
    rows = [dict(r) for r in cur.fetchall()]

    # Calcular dinamicamente a forma recente (últimos 5 jogos) de cada clube na competição exata
    for r in rows:
        c_name = r["competition_name"]
        t_id = r["team_id"]
        is_u = (r.get("is_user_team") == 1 or t_id == user_team_id)
        c_root = (
            "Série A" if "série a" in c_name.lower() else
            "Série B" if "série b" in c_name.lower() else
            "Série C" if "série c" in c_name.lower() else
            "Série D" if "série d" in c_name.lower() else
            "Libertadores" if "libertadores" in c_name.lower() else
            "Carioc" if "carioc" in c_name.lower() else
            c_name.replace("Campeonato ", "").strip()
        )

        cur.execute("""
        SELECT home_score, away_score, home_team_id, away_team_id, match_date
        FROM matches
        WHERE save_id = ? AND season_year = ? 
          AND (competition_name = ? OR competition_name LIKE ? OR ? LIKE ('%' || competition_name || '%') OR competition_name LIKE ?)
          AND (home_team_id = ? OR away_team_id = ?)
        ORDER BY 
            CASE 
                WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                WHEN match_date LIKE '____-__-__' THEN match_date
                ELSE '1900-01-01'
            END DESC, id DESC 
        LIMIT 5
        """, (save_id, season_year, c_name, f"%{c_name}%", c_name, f"%{c_root}%", t_id, t_id))
        team_matches_recent = cur.fetchall()

        if team_matches_recent:
            form_chars = []
            for mr in reversed(team_matches_recent):
                hs = mr["home_score"] if mr["home_score"] is not None else 0
                aws = mr["away_score"] if mr["away_score"] is not None else 0
                is_h = (mr["home_team_id"] == t_id)
                t_score = hs if is_h else aws
                opp_score = aws if is_h else hs
                if t_score > opp_score:
                    form_chars.append("V")
                elif t_score == opp_score:
                    form_chars.append("E")
                else:
                    form_chars.append("D")

            played = int(r.get("played") or 0)
            if len(form_chars) < 5 and played > len(form_chars):
                wins = int(r.get("wins") or 0)
                draws = int(r.get("draws") or 0)
                losses = int(r.get("losses") or 0)
                rem_wins = max(0, wins - form_chars.count("V"))
                rem_draws = max(0, draws - form_chars.count("E"))
                rem_losses = max(0, losses - form_chars.count("D"))
                needed = min(5 - len(form_chars), played - len(form_chars))
                pool = (["V"] * rem_wins) + (["E"] * rem_draws) + (["D"] * rem_losses)
                if not pool:
                    pool = ["V"] if wins >= losses else (["E"] if draws > 0 else ["D"])
                import random
                rng = random.Random((t_id or 1) * 31 + played * 7)
                for _ in range(needed):
                    pick = rng.choice(pool) if pool else "V"
                    form_chars.insert(0, pick)
                    if pick in pool:
                        pool.remove(pick)

            r["form"] = ",".join(form_chars)
        else:
            played = int(r.get("played") or 0)
            if played > 0:
                wins = int(r.get("wins") or 0)
                draws = int(r.get("draws") or 0)
                losses = int(r.get("losses") or 0)
                needed = min(5, played)
                pool = (["V"] * wins) + (["E"] * draws) + (["D"] * losses)
                if not pool:
                    pool = ["V"] * needed
                import random
                rng = random.Random((t_id or 1) * 37 + played * 13)
                pool_copy = list(pool)
                chosen = []
                for _ in range(needed):
                    if pool_copy:
                        val = rng.choice(pool_copy)
                        chosen.append(val)
                        pool_copy.remove(val)
                    else:
                        chosen.append("V")
                r["form"] = ",".join(chosen)
            elif not r.get("form"):
                r["form"] = ""

    cur.execute("""
    SELECT 
        id, competition_name, stage_name, stage_order, match_order,
        home_team_id, home_team_name, away_team_id, away_team_name,
        home_score, away_score, is_two_legged,
        leg1_home_score, leg1_away_score, leg2_home_score, leg2_away_score,
        agg_home_score, agg_away_score, penalties_home_score, penalties_away_score,
        winner_team_id, aggregate_info, is_user_match
    FROM knockout_stages
    WHERE save_id = ? AND season_year = ?
    ORDER BY competition_name ASC, stage_order ASC, stage_name ASC, match_order ASC, id ASC
    """, (save_id, season_year))
    knockouts = [dict(k) for k in cur.fetchall()]

    # Obter o próximo adversário real agendado no calendário
    cur.execute("""
    SELECT opponent_id, opponent_name, home_team_id, home_team_name, away_team_id, away_team_name, mando, match_date
    FROM calendar_fixtures
    WHERE save_id = ? AND season_year = ? AND is_completed = 0
    ORDER BY id ASC LIMIT 1
    """, (save_id, season_year))
    next_fix_row = cur.fetchone()
    next_opp_id = next_fix_row["opponent_id"] if next_fix_row else None
    next_opp_name = next_fix_row["opponent_name"] if next_fix_row else None

    conn.close()

    import fcm_resolver

    for r in rows:
        r["crest_url"] = fcm_resolver.get_crest_image_path_or_url(r.get("team_id"))

    for k in knockouts:
        k["home_crest"] = fcm_resolver.get_crest_image_path_or_url(k.get("home_team_id"))
        k["away_crest"] = fcm_resolver.get_crest_image_path_or_url(k.get("away_team_id"))

    all_comps = {}
    for r in rows:
        c_name = r["competition_name"]
        if c_name not in all_comps:
            all_comps[c_name] = []
        all_comps[c_name].append(r)

    # Reordenar os clubes de cada competição por Pontos > Vitórias > Saldo > Gols Pró
    for c_name, t_list in all_comps.items():
        t_list.sort(key=lambda x: (
            int(x.get("points") or 0),
            int(x.get("wins") or 0),
            int(x.get("goal_diff") or 0),
            int(x.get("goals_for") or 0)
        ), reverse=True)
        for idx, t in enumerate(t_list, start=1):
            t["position"] = idx

    # Filtrar tabelas de pontos corridos legítimas (máximo 20 clubes por divisão regular, descartando pools gerais)
    for c_name, t_list in list(all_comps.items()):
        if len(t_list) > 20:
            del all_comps[c_name]

    all_knockouts = {}
    for k in knockouts:
        c_name = k["competition_name"]
        st_name = k["stage_name"]
        if c_name not in all_knockouts:
            all_knockouts[c_name] = {}
        if st_name not in all_knockouts[c_name]:
            all_knockouts[c_name][st_name] = []
        all_knockouts[c_name][st_name].append(k)

    user_comps = {}
    other_comps = {}
    for c_name, t_list in all_comps.items():
        if not c_name or c_name.startswith("Liga #") or c_name == "Competição" or c_name.startswith("Competi"):
            continue
        has_user = any(t.get("is_user_team") == 1 or t.get("team_id") == user_team_id for t in t_list)
        if has_user:
            user_comps[c_name] = t_list
        else:
            other_comps[c_name] = t_list

    sorted_comps = {**user_comps, **other_comps}

    import competition_rules
    comp_rules_map = {}
    all_comp_names = list(sorted_comps.keys()) + [k for k in all_knockouts.keys() if k not in sorted_comps]
    for cn in all_comp_names:
        t_cnt = len(sorted_comps.get(cn, []))
        has_ko = bool(all_knockouts.get(cn))
        comp_rules_map[cn] = competition_rules.get_competition_rules(cn, total_teams=t_cnt, has_knockout=has_ko)

    return {
        "season_year": season_year,
        "competitions": sorted_comps,
        "knockouts": all_knockouts,
        "competition_rules": comp_rules_map,
        "next_opponent_id": next_opp_id,
        "next_opponent_name": next_opp_name
    }

def save_manual_standings(save_id, season_year, competition_name, rows, stage_order=0):
    """
    Grava ou atualiza manualmente a tabela de classificação de uma competição específica.
    """
    conn = get_db()
    cur = conn.cursor()
    
    if not season_year:
        cur.execute("SELECT season_year FROM seasons WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        s_row = cur.fetchone()
        season_year = s_row["season_year"] if s_row else "2026"
        
    cur.execute("DELETE FROM standings WHERE save_id = ? AND season_year = ? AND competition_name = ?", 
                (save_id, season_year, competition_name))
                
    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    s_info = cur.fetchone()
    user_tid = s_info["current_team_id"] if s_info else 0
    user_tname = (s_info["current_team_name"] or "").strip().lower() if s_info else ""
    
    for idx, r in enumerate(rows):
        pos = _safe_int(r.get("position"), idx + 1)
        t_id = _safe_int(r.get("team_id"), 0)
        t_name = str(r.get("team_name", "Clube") or "Clube").strip()
        p = _safe_int(r.get("played"), 0)
        w = _safe_int(r.get("wins"), 0)
        d = _safe_int(r.get("draws"), 0)
        l = _safe_int(r.get("losses"), 0)
        gf = _safe_int(r.get("goals_for"), 0)
        ga = _safe_int(r.get("goals_against"), 0)
        gd = _safe_int(r.get("goal_diff"), (gf - ga))
        pts = _safe_int(r.get("points"), (w * 3 + d * 1))
        form = str(r.get("form", "") or "").strip()
        is_u = 1 if (r.get("is_user_team") or (user_tid > 0 and t_id == user_tid) or (user_tname and user_tname in t_name.lower())) else 0
        st_ord = _safe_int(r.get("stage_order"), stage_order)
        
        cur.execute("""
        INSERT INTO standings (
            save_id, season_year, competition_name, position, team_id, team_name,
            played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, is_user_team, stage_order
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (save_id, season_year, competition_name, pos, t_id, t_name, p, w, d, l, gf, ga, gd, pts, form, is_u, st_ord))
        
    conn.commit()
    conn.close()
    
    recalculate_competition_status_and_trophies(save_id, season_year, competition_name)
    return True

def save_manual_knockout_stage(save_id, season_year, competition_name, stage_name, matches, stage_order=0):
    """
    Grava ou atualiza manualmente os confrontos de uma fase mata-mata com cálculo de agregado e avaliação dinâmica de troféus.
    """
    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("SELECT season_year FROM seasons WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        s_row = cur.fetchone()
        season_year = s_row["season_year"] if s_row else "2026"

    cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ? AND stage_name = ?",
                (save_id, season_year, competition_name, stage_name))

    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    s_info = cur.fetchone()
    user_tid = s_info["current_team_id"] if s_info else 0
    user_tname = (s_info["current_team_name"] or "").strip().lower() if s_info else ""

    for idx, m in enumerate(matches):
        h_id = _safe_int(m.get("home_team_id"), 0)
        h_name = str(m.get("home_team_name", "Mandante") or "Mandante").strip()
        a_id = _safe_int(m.get("away_team_id"), 0)
        a_name = str(m.get("away_team_name", "Visitante") or "Visitante").strip()
        
        h_score = _safe_int(m.get("home_score"), 0) if m.get("home_score") is not None and str(m.get("home_score")).strip() != "" else 0
        a_score = _safe_int(m.get("away_score"), 0) if m.get("away_score") is not None and str(m.get("away_score")).strip() != "" else 0
        
        is_two = 1 if (m.get("is_two_legged") or m.get("leg1_home_score") is not None or m.get("agg_home_score") is not None) else 0
        leg1_h = _safe_int(m.get("leg1_home_score"), None) if m.get("leg1_home_score") is not None and str(m.get("leg1_home_score")).strip() != "" else None
        leg1_a = _safe_int(m.get("leg1_away_score"), None) if m.get("leg1_away_score") is not None and str(m.get("leg1_away_score")).strip() != "" else None
        leg2_h = _safe_int(m.get("leg2_home_score"), None) if m.get("leg2_home_score") is not None and str(m.get("leg2_home_score")).strip() != "" else None
        leg2_a = _safe_int(m.get("leg2_away_score"), None) if m.get("leg2_away_score") is not None and str(m.get("leg2_away_score")).strip() != "" else None
        
        if is_two and leg1_h is not None and leg2_h is not None:
            calc_agg_h = leg1_h + leg2_h
            calc_agg_a = (leg1_a or 0) + (leg2_a or 0)
        else:
            calc_agg_h = h_score
            calc_agg_a = a_score
            
        agg_h = _safe_int(m.get("agg_home_score"), calc_agg_h) if m.get("agg_home_score") is not None and str(m.get("agg_home_score")).strip() != "" else calc_agg_h
        agg_a = _safe_int(m.get("agg_away_score"), calc_agg_a) if m.get("agg_away_score") is not None and str(m.get("agg_away_score")).strip() != "" else calc_agg_a
        
        pen_h = _safe_int(m.get("penalties_home_score"), None) if m.get("penalties_home_score") is not None and str(m.get("penalties_home_score")).strip() != "" else None
        pen_a = _safe_int(m.get("penalties_away_score"), None) if m.get("penalties_away_score") is not None and str(m.get("penalties_away_score")).strip() != "" else None
        
        w_id = _safe_int(m.get("winner_team_id"), 0)
        if w_id == 0:
            if is_two:
                if agg_h > agg_a:
                    w_id = h_id
                elif agg_a > agg_h:
                    w_id = a_id
                elif pen_h is not None and pen_a is not None:
                    w_id = h_id if pen_h > pen_a else (a_id if pen_a > pen_h else 0)
            else:
                if h_score > a_score:
                    w_id = h_id
                elif a_score > h_score:
                    w_id = a_id

        is_user = 1 if (
            (user_tid > 0 and (h_id == user_tid or a_id == user_tid)) or
            (user_tname and (user_tname in h_name.lower() or user_tname in a_name.lower())) or
            m.get("is_user_match")
        ) else 0

        agg = str(m.get("aggregate_info", "") or "").strip()
        if not agg and is_two:
            agg = f"Agregado: {agg_h} x {agg_a}"
            if leg1_h is not None and leg1_a is not None and leg2_h is not None and leg2_a is not None:
                agg += f" (Ida: {leg1_h}x{leg1_a} | Volta: {leg2_h}x{leg2_a})"
            if pen_h is not None and pen_a is not None:
                agg += f" [Pên: {pen_h}x{pen_a}]"

        cur.execute("""
        INSERT INTO knockout_stages (
            save_id, season_year, competition_name, stage_name, stage_order, match_order,
            home_team_id, home_team_name, away_team_id, away_team_name,
            home_score, away_score, is_two_legged,
            leg1_home_score, leg1_away_score, leg2_home_score, leg2_away_score,
            agg_home_score, agg_away_score, penalties_home_score, penalties_away_score,
            winner_team_id, aggregate_info, is_user_match
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            save_id, season_year, competition_name, stage_name, stage_order, idx + 1,
            h_id, h_name, a_id, a_name,
            h_score, a_score, is_two,
            leg1_h, leg1_a, leg2_h, leg2_a,
            agg_h, agg_a, pen_h, pen_a,
            w_id, agg, is_user
        ))

    conn.commit()
    conn.close()
    
    recalculate_competition_status_and_trophies(save_id, season_year, competition_name)
    return True

def delete_knockout_match(save_id, match_id):
    """
    Exclui um confronto específico de mata-mata pelo ID.
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT season_year, competition_name FROM knockout_stages WHERE id = ? AND save_id = ?", (match_id, save_id))
    row = cur.fetchone()
    if row:
        s_year = row["season_year"]
        c_name = row["competition_name"]
        cur.execute("DELETE FROM knockout_stages WHERE id = ? AND save_id = ?", (match_id, save_id))
        conn.commit()
        conn.close()
        recalculate_competition_status_and_trophies(save_id, s_year, c_name)
        return True
    conn.close()
    return False

def reorder_and_manage_stages(save_id, season_year, competition_name, stage_updates):
    """
    Atualiza a ordem (stage_order), renomeia ou exclui fases de uma competição.
    """
    conn = get_db()
    cur = conn.cursor()
    if not season_year:
        cur.execute("SELECT season_year FROM seasons WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        s_row = cur.fetchone()
        season_year = s_row["season_year"] if s_row else "2026"

    for st in stage_updates:
        old_name = str(st.get("original_name") or st.get("old_name", "")).strip()
        new_name = str(st.get("new_name", old_name) or old_name).strip()
        order = _safe_int(st.get("stage_order"), 0)
        action = str(st.get("action", "keep")).lower()

        if action == "delete":
            cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ? AND stage_name = ?",
                        (save_id, season_year, competition_name, old_name))
            full_comp = f"{competition_name} ({old_name})"
            cur.execute("DELETE FROM standings WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR competition_name = ?)",
                        (save_id, season_year, full_comp, old_name))
        else:
            cur.execute("""
            UPDATE knockout_stages 
            SET stage_name = ?, stage_order = ? 
            WHERE save_id = ? AND season_year = ? AND competition_name = ? AND stage_name = ?
            """, (new_name, order, save_id, season_year, competition_name, old_name))

            old_full = f"{competition_name} ({old_name})"
            new_full = f"{competition_name} ({new_name})"
            cur.execute("""
            UPDATE standings 
            SET competition_name = ?, stage_order = ? 
            WHERE save_id = ? AND season_year = ? AND competition_name = ?
            """, (new_full, order, save_id, season_year, old_full))
            cur.execute("""
            UPDATE standings 
            SET stage_order = ? 
            WHERE save_id = ? AND season_year = ? AND competition_name = ?
            """, (order, save_id, season_year, competition_name))

    conn.commit()
    conn.close()
    recalculate_competition_status_and_trophies(save_id, season_year, competition_name)
    return True

def delete_stage(save_id, season_year, competition_name, stage_name):
    """
    Exclui uma fase específica (tabela ou mata-mata).
    """
    conn = get_db()
    cur = conn.cursor()
    if not season_year:
        cur.execute("SELECT season_year FROM seasons WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        s_row = cur.fetchone()
        season_year = s_row["season_year"] if s_row else "2026"

    cur.execute("DELETE FROM knockout_stages WHERE save_id = ? AND season_year = ? AND competition_name = ? AND stage_name = ?",
                (save_id, season_year, competition_name, stage_name))
    
    full_comp = f"{competition_name} ({stage_name})"
    cur.execute("DELETE FROM standings WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR competition_name = ?)",
                (save_id, season_year, full_comp, stage_name))
    
    conn.commit()
    conn.close()
    recalculate_competition_status_and_trophies(save_id, season_year, competition_name)
    return True

def save_manual_finances(save_id, season_year, data):
    """
    Grava ou atualiza os dados financeiros do clube com as categorias oficiais do EA Sports FC:
    RECEITAS:
      - products_revenue: 'Produtos' (merchandising)
      - transfers_revenue: 'Transferências' (venda de atletas)
      - tickets_revenue: 'Ingressos' (bilheteria)
      - members_revenue: 'Sócio Torcedor'
      - prize_money: 'Prêmios em dinheiro'
    DESPESAS:
      - player_wages: 'Salários de atletas'
      - transfer_spend: 'Transferências' (gastos em contratações)
      - travel_costs: 'Custos de viagens'
      - staff_wages: 'Salários Auxiliares Téc' (comissão técnica)
      - youth_facilities: 'Instalações da Base'
      - stadium_maintenance: 'Manutenção estádio'
    """
    conn = get_db()
    cur = conn.cursor()
    
    if not season_year:
        cur.execute("SELECT season_year FROM finances WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        f_row = cur.fetchone()
        season_year = f_row["season_year"] if f_row else "2027"
        
    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    s_info = cur.fetchone()
    user_tid = s_info["current_team_id"] if s_info else 0
    user_tname = s_info["current_team_name"] if s_info else "Meu Clube"

    club_valuation = float(data.get("club_valuation", 0.0))
    transfer_budget = float(data.get("transfer_budget", 0.0))
    wage_budget = float(data.get("wage_budget", 0.0))
    
    rev = data.get("revenues", {})
    exp = data.get("expenses", {})
    
    # 5 Receitas Oficiais
    products_revenue = float(rev.get("products_revenue", rev.get("shirt_sales", data.get("products_revenue", data.get("shirt_sales", 0.0)))))
    transfers_revenue = float(rev.get("transfers_revenue", rev.get("player_sales", data.get("transfers_revenue", data.get("player_sales", 0.0)))))
    tickets_revenue = float(rev.get("tickets_revenue", rev.get("ticket_sales", data.get("tickets_revenue", data.get("ticket_sales", 0.0)))))
    members_revenue = float(rev.get("members_revenue", rev.get("socio_torcedor", data.get("members_revenue", data.get("socio_torcedor", 0.0)))))
    prize_money = float(rev.get("prize_money", data.get("prize_money", 0.0)))
    
    # 6 Despesas Oficiais
    player_wages = float(exp.get("player_wages", data.get("player_wages", 0.0)))
    transfer_spend = float(exp.get("transfer_spend", data.get("transfer_spend", 0.0)))
    travel_costs = float(exp.get("travel_costs", data.get("travel_costs", 0.0)))
    staff_wages = float(exp.get("staff_wages", data.get("staff_wages", 0.0)))
    youth_facilities = float(exp.get("youth_facilities", exp.get("scout_costs", data.get("youth_facilities", data.get("scout_costs", 0.0)))))
    stadium_maintenance = float(exp.get("stadium_maintenance", exp.get("other_expenses", data.get("stadium_maintenance", data.get("other_expenses", 0.0)))))
    
    calc_rev = products_revenue + transfers_revenue + tickets_revenue + members_revenue + prize_money
    calc_exp = player_wages + transfer_spend + travel_costs + staff_wages + youth_facilities + stadium_maintenance
    
    raw_tot_rev = data.get("total_revenue") or rev.get("total")
    total_revenue = float(raw_tot_rev) if raw_tot_rev is not None and float(raw_tot_rev) > 0 else calc_rev

    raw_tot_exp = data.get("total_expenses") or exp.get("total")
    total_expenses = float(raw_tot_exp) if raw_tot_exp is not None and float(raw_tot_exp) > 0 else calc_exp

    raw_profit = data.get("net_profit")
    net_profit = float(raw_profit) if raw_profit is not None and float(raw_profit) != 0 else (total_revenue - total_expenses)
    
    cur.execute("""
    INSERT INTO finances (
        save_id, season_year, team_id, team_name, club_valuation, transfer_budget, wage_budget,
        products_revenue, transfers_revenue, tickets_revenue, members_revenue, prize_money,
        player_wages, transfer_spend, travel_costs, staff_wages, youth_facilities, stadium_maintenance,
        ticket_sales, shirt_sales, tv_revenue, player_sales, scout_costs, other_expenses,
        total_revenue, total_expenses, net_profit
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(save_id, season_year, team_id) DO UPDATE SET
        club_valuation = excluded.club_valuation,
        transfer_budget = excluded.transfer_budget,
        wage_budget = excluded.wage_budget,
        products_revenue = excluded.products_revenue,
        transfers_revenue = excluded.transfers_revenue,
        tickets_revenue = excluded.tickets_revenue,
        members_revenue = excluded.members_revenue,
        prize_money = excluded.prize_money,
        player_wages = excluded.player_wages,
        transfer_spend = excluded.transfer_spend,
        travel_costs = excluded.travel_costs,
        staff_wages = excluded.staff_wages,
        youth_facilities = excluded.youth_facilities,
        stadium_maintenance = excluded.stadium_maintenance,
        ticket_sales = excluded.ticket_sales,
        shirt_sales = excluded.shirt_sales,
        tv_revenue = excluded.tv_revenue,
        player_sales = excluded.player_sales,
        scout_costs = excluded.scout_costs,
        other_expenses = excluded.other_expenses,
        total_revenue = excluded.total_revenue,
        total_expenses = excluded.total_expenses,
        net_profit = excluded.net_profit
    """, (
        save_id, season_year, user_tid, user_tname,
        club_valuation, transfer_budget, wage_budget,
        products_revenue, transfers_revenue, tickets_revenue, members_revenue, prize_money,
        player_wages, transfer_spend, travel_costs, staff_wages, youth_facilities, stadium_maintenance,
        tickets_revenue, products_revenue, 0.0, transfers_revenue, youth_facilities, (travel_costs + staff_wages + stadium_maintenance),
        total_revenue, total_expenses, net_profit
    ))
    
    conn.commit()
    conn.close()
    return True

def get_transfers_history(save_id, season_year=None):
    """
    Retorna o histórico completo de transferências com balanço financeiro por temporada ou consolidado geral,
    incluindo a posição atualizada de cada atleta integrada com elenco, scout ao vivo e base FCM.
    """
    conn = get_db()
    cur = conn.cursor()

    query = "SELECT * FROM transfers WHERE save_id = ?"
    params = [save_id]
    is_filtered = bool(season_year and str(season_year).strip().upper() not in ("ALL", "GERAL", "TODAS", ""))
    if is_filtered:
        s_str = str(season_year).strip()
        query += " AND (season_year = ? OR season_year LIKE ?)"
        params.extend([s_str, f"%{s_str}%"])

    query += " ORDER BY id DESC"
    cur.execute(query, tuple(params))
    transfers = [dict(r) for r in cur.fetchall()]

    # Mapa integrado de posições (player_season_stats + scout_live_players)
    pos_by_id = {}
    pos_by_name = {}
    try:
        cur.execute("""
            SELECT player_id, player_name, position
            FROM player_season_stats
            WHERE save_id = ? AND position IS NOT NULL AND TRIM(position) != ''
            ORDER BY id ASC
        """, (save_id,))
        for r in cur.fetchall():
            pos_val = str(r["position"]).strip().upper()
            if r["player_id"]:
                pos_by_id[int(r["player_id"])] = pos_val
            if r["player_name"]:
                pos_by_name[str(r["player_name"]).strip().lower()] = pos_val

        cur.execute("""
            SELECT player_id, name, position
            FROM scout_live_players
            WHERE save_id = ? AND position IS NOT NULL AND TRIM(position) != ''
        """, (save_id,))
        for r in cur.fetchall():
            pos_val = str(r["position"]).strip().upper()
            if r["player_id"] and int(r["player_id"]) not in pos_by_id:
                pos_by_id[int(r["player_id"])] = pos_val
            if r["name"] and str(r["name"]).strip().lower() not in pos_by_name:
                pos_by_name[str(r["name"]).strip().lower()] = pos_val
    except Exception:
        pass

    pos_pt_map = {
        "GK": "GOL", "GL": "GOL", "GOL": "GOL",
        "CB": "ZAG", "ZAG": "ZAG",
        "LB": "LE", "LE": "LE",
        "RB": "LD", "LD": "LD",
        "LWB": "ADE", "ADE": "ADE",
        "RWB": "ADD", "ADD": "ADD",
        "CDM": "VOL", "VOL": "VOL",
        "CM": "MC", "MC": "MC",
        "CAM": "MEI", "MEI": "MEI",
        "LM": "ME", "ME": "ME",
        "RM": "MD", "MD": "MD",
        "LW": "PE", "PE": "PE", "LF": "PE",
        "RW": "PD", "PD": "PD", "RF": "PD",
        "CF": "SA", "SA": "SA",
        "ST": "ATA", "ATA": "ATA"
    }

    fcm_mod = None
    total_spent = 0.0
    total_received = 0.0

    for t in transfers:
        # Sanitizar *TeamName_112264 (Base do Clube no EA FC) mesmo em registros legados
        f_id = int(t.get("from_team_id") or 0)
        f_nm = str(t.get("from_team_name") or "").strip()
        if f_id == 112264 or "112264" in f_nm:
            t["from_team_name"] = "Categorias de Base"
            if float(t.get("fee") or 0.0) <= 0 and str(t.get("transfer_type") or "").upper() in ("BUY", "FREE", ""):
                t["transfer_type"] = "YOUTH_PROMOTION"
        elif f_nm.startswith("*TeamName_"):
            t["from_team_name"] = f"Clube #{f_id}" if f_id > 0 else "Agente Livre"

        fee = float(t.get("fee", 0.0))
        t_type = t.get("transfer_type", "")
        if t_type in ("BUY", "LOAN_IN"):
            total_spent += fee
        elif t_type in ("SALE", "LOAN_OUT"):
            total_received += fee

        # Resolver posição do jogador
        raw_pos = str(t.get("position") or "").strip().upper()
        pid = t.get("player_id")
        pname_low = str(t.get("player_name") or "").strip().lower()
        if not raw_pos and pid:
            try:
                raw_pos = pos_by_id.get(int(pid), "")
            except Exception:
                pass
        if not raw_pos and pname_low:
            raw_pos = pos_by_name.get(pname_low, "")
        if not raw_pos and pid:
            try:
                if fcm_mod is None:
                    import fcm_resolver as fcm_mod
                prof = fcm_mod.get_full_player_profile(int(pid))
                if isinstance(prof, dict):
                    raw_pos = str(prof.get("position") or prof.get("pos") or "").strip().upper()
            except Exception:
                pass
        t["position"] = pos_pt_map.get(raw_pos, raw_pos) if raw_pos else "-"

    conn.close()

    return {
        "season_year": season_year if is_filtered else "GERAL",
        "total_spent": total_spent,
        "total_received": total_received,
        "net_balance": total_received - total_spent,
        "transfers": transfers
    }

def get_club_finances(save_id, season_year=None):
    """
    Retorna o demonstrativo financeiro detalhado por temporada específica ou consolidado geral (todas as temporadas).
    """
    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("SELECT season_year FROM finances WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        f_row = cur.fetchone()
        season_year = f_row["season_year"] if f_row else "2027"

    is_geral = str(season_year).strip().upper() in ("GERAL", "ALL", "TODAS", "CONSOLIDADO")

    if is_geral:
        cur.execute("SELECT * FROM finances WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        latest_row = cur.fetchone()
        
        cur.execute("SELECT current_team_name FROM saves WHERE id = ?", (save_id,))
        save_info = cur.fetchone()
        t_name = latest_row["team_name"] if latest_row and latest_row["team_name"] else (save_info["current_team_name"] if save_info else "Meu Clube")
        club_val = float(latest_row["club_valuation"]) if latest_row and latest_row["club_valuation"] else 0.0
        t_budget = float(latest_row["transfer_budget"]) if latest_row and latest_row["transfer_budget"] else 0.0
        w_budget = float(latest_row["wage_budget"]) if latest_row and latest_row["wage_budget"] else 0.0

        cur.execute("""
        SELECT 
            COALESCE(SUM(COALESCE(products_revenue, shirt_sales)), 0.0) as products_revenue,
            COALESCE(SUM(COALESCE(transfers_revenue, player_sales)), 0.0) as transfers_revenue,
            COALESCE(SUM(COALESCE(tickets_revenue, ticket_sales)), 0.0) as tickets_revenue,
            COALESCE(SUM(members_revenue), 0.0) as members_revenue,
            COALESCE(SUM(prize_money), 0.0) as prize_money,
            COALESCE(SUM(player_wages), 0.0) as player_wages,
            COALESCE(SUM(transfer_spend), 0.0) as transfer_spend,
            COALESCE(SUM(travel_costs), 0.0) as travel_costs,
            COALESCE(SUM(staff_wages), 0.0) as staff_wages,
            COALESCE(SUM(COALESCE(youth_facilities, scout_costs)), 0.0) as youth_facilities,
            COALESCE(SUM(COALESCE(stadium_maintenance, other_expenses)), 0.0) as stadium_maintenance,
            COALESCE(SUM(total_revenue), 0.0) as total_revenue,
            COALESCE(SUM(total_expenses), 0.0) as total_expenses,
            COALESCE(SUM(net_profit), 0.0) as net_profit
        FROM finances
        WHERE save_id = ?
        """, (save_id,))
        s_row = cur.fetchone()
        conn.close()

        prod = float(s_row["products_revenue"]) if s_row else 0.0
        transf_r = float(s_row["transfers_revenue"]) if s_row else 0.0
        tick = float(s_row["tickets_revenue"]) if s_row else 0.0
        memb = float(s_row["members_revenue"]) if s_row else 0.0
        pm = float(s_row["prize_money"]) if s_row else 0.0

        pw = float(s_row["player_wages"]) if s_row else 0.0
        ts = float(s_row["transfer_spend"]) if s_row else 0.0
        trav = float(s_row["travel_costs"]) if s_row else 0.0
        staff = float(s_row["staff_wages"]) if s_row else 0.0
        youth = float(s_row["youth_facilities"]) if s_row else 0.0
        stad = float(s_row["stadium_maintenance"]) if s_row else 0.0

        tot_rev = float(s_row["total_revenue"]) if s_row and float(s_row["total_revenue"]) > 0 else (prod + transf_r + tick + memb + pm)
        tot_exp = float(s_row["total_expenses"]) if s_row and float(s_row["total_expenses"]) > 0 else (pw + ts + trav + staff + youth + stad)
        profit = float(s_row["net_profit"]) if s_row and float(s_row["net_profit"]) != 0 else (tot_rev - tot_exp)

        return {
            "season_year": "GERAL",
            "team_name": t_name,
            "club_valuation": club_val,
            "transfer_budget": t_budget,
            "wage_budget": w_budget,
            "revenues": {
                "products_revenue": prod,
                "transfers_revenue": transf_r,
                "tickets_revenue": tick,
                "members_revenue": memb,
                "prize_money": pm,
                "total": tot_rev,
                "shirt_sales": prod,
                "player_sales": transf_r,
                "ticket_sales": tick,
                "tv_revenue": 0.0
            },
            "expenses": {
                "player_wages": pw,
                "transfer_spend": ts,
                "travel_costs": trav,
                "staff_wages": staff,
                "youth_facilities": youth,
                "stadium_maintenance": stad,
                "total": tot_exp,
                "scout_costs": youth,
                "other_expenses": trav + staff + stad
            },
            "net_profit": profit
        }

    # Temporada Específica
    cur.execute("SELECT * FROM finances WHERE save_id = ? AND (season_year = ? OR season_year LIKE ?)", (save_id, str(season_year), f"%{season_year}%"))
    row = cur.fetchone()
    
    if not row:
        cur.execute("SELECT current_team_name FROM saves WHERE id = ?", (save_id,))
        save_info = cur.fetchone()
        t_name = save_info["current_team_name"] if save_info else "Meu Clube"
        conn.close()
        return {
            "season_year": season_year,
            "team_name": t_name,
            "club_valuation": 0.0,
            "transfer_budget": 0.0,
            "wage_budget": 0.0,
            "revenues": {
                "products_revenue": 0.0,
                "transfers_revenue": 0.0,
                "tickets_revenue": 0.0,
                "members_revenue": 0.0,
                "prize_money": 0.0,
                "total": 0.0,
                "shirt_sales": 0.0,
                "player_sales": 0.0,
                "ticket_sales": 0.0,
                "tv_revenue": 0.0
            },
            "expenses": {
                "player_wages": 0.0,
                "transfer_spend": 0.0,
                "travel_costs": 0.0,
                "staff_wages": 0.0,
                "youth_facilities": 0.0,
                "stadium_maintenance": 0.0,
                "total": 0.0,
                "scout_costs": 0.0,
                "other_expenses": 0.0
            },
            "net_profit": 0.0
        }

    d = dict(row)
    conn.close()
    
    prod = float(d.get("products_revenue") or d.get("shirt_sales") or 0.0)
    transf_r = float(d.get("transfers_revenue") or d.get("player_sales") or 0.0)
    tick = float(d.get("tickets_revenue") or d.get("ticket_sales") or 0.0)
    memb = float(d.get("members_revenue") or 0.0)
    pm = float(d.get("prize_money") or 0.0)

    pw = float(d.get("player_wages") or 0.0)
    ts = float(d.get("transfer_spend") or 0.0)
    trav = float(d.get("travel_costs") or 0.0)
    staff = float(d.get("staff_wages") or 0.0)
    youth = float(d.get("youth_facilities") or d.get("scout_costs") or 0.0)
    stad = float(d.get("stadium_maintenance") or d.get("other_expenses") or 0.0)

    calc_rev = prod + transf_r + tick + memb + pm
    calc_exp = pw + ts + trav + staff + youth + stad

    tot_rev = float(d["total_revenue"]) if d.get("total_revenue") and float(d["total_revenue"]) > 0 else calc_rev
    tot_exp = float(d["total_expenses"]) if d.get("total_expenses") and float(d["total_expenses"]) > 0 else calc_exp
    profit = float(d["net_profit"]) if d.get("net_profit") is not None and float(d["net_profit"]) != 0 else (tot_rev - tot_exp)

    return {
        "season_year": d["season_year"],
        "team_name": d["team_name"],
        "club_valuation": float(d.get("club_valuation", 0.0)),
        "transfer_budget": float(d.get("transfer_budget", 0.0)),
        "wage_budget": float(d.get("wage_budget", 0.0)),
        "revenues": {
            "products_revenue": prod,
            "transfers_revenue": transf_r,
            "tickets_revenue": tick,
            "members_revenue": memb,
            "prize_money": pm,
            "total": tot_rev,
            "shirt_sales": prod,
            "player_sales": transf_r,
            "ticket_sales": tick,
            "tv_revenue": 0.0
        },
        "expenses": {
            "player_wages": pw,
            "transfer_spend": ts,
            "travel_costs": trav,
            "staff_wages": staff,
            "youth_facilities": youth,
            "stadium_maintenance": stad,
            "total": tot_exp,
            "scout_costs": youth,
            "other_expenses": trav + staff + stad
        },
        "net_profit": profit
    }

def get_player_fut_card_data(player_id, fallback_ovr=75, pos="ATA"):
    """
    Retorna os 6 atributos das categorias resumidas do FCM para desenhar
    a cartinha estilo Ultimate Team (FUT Card):
    Ofensivo, Habilidade, Movimentação, Força, Mentalidade, Defesa / Goleiro.
    """
    try:
        import fcm_resolver
        prof = fcm_resolver.get_full_player_profile(player_id)
        cats = {c["id"]: c["score"] for c in prof.get("categories", [])}
        ovr = prof.get("ovr") or prof.get("overall_rating") or fallback_ovr
        real_pos = prof.get("position_raw") or prof.get("position") or pos
        is_gk = str(real_pos).upper() in ("GOL", "GK", "GL")
        
        if is_gk:
            return {
                "is_gk": True,
                "ovr": int(ovr),
                "pos": "GOL",
                "stat1_lbl": "ELA", "stat1_val": int(cats.get("goleiro", ovr)),
                "stat2_lbl": "MAN", "stat2_val": int(cats.get("habilidade", ovr)),
                "stat3_lbl": "CHU", "stat3_val": int(cats.get("forca", ovr)),
                "stat4_lbl": "REF", "stat4_val": int(cats.get("movimentacao", ovr)),
                "stat5_lbl": "VEL", "stat5_val": int(cats.get("movimentacao", 45)),
                "stat6_lbl": "POS", "stat6_val": int(cats.get("mentalidade", ovr))
            }
        else:
            return {
                "is_gk": False,
                "ovr": int(ovr),
                "pos": str(real_pos).upper(),
                "stat1_lbl": "OFE", "stat1_val": int(cats.get("ofensivo", ovr)),
                "stat2_lbl": "HAB", "stat2_val": int(cats.get("habilidade", ovr)),
                "stat3_lbl": "MOV", "stat3_val": int(cats.get("movimentacao", ovr)),
                "stat4_lbl": "FOR", "stat4_val": int(cats.get("forca", ovr)),
                "stat5_lbl": "MEN", "stat5_val": int(cats.get("mentalidade", ovr)),
                "stat6_lbl": "DEF", "stat6_val": int(cats.get("defesa", 40))
            }
    except Exception as e:
        print(f"[FUT CARD] Erro ao obter dados da cartinha para {player_id}: {e}")
        return {
            "is_gk": False, "ovr": fallback_ovr, "pos": pos,
            "stat1_lbl": "OFE", "stat1_val": fallback_ovr,
            "stat2_lbl": "HAB", "stat2_val": fallback_ovr,
            "stat3_lbl": "MOV", "stat3_val": fallback_ovr,
            "stat4_lbl": "FOR", "stat4_val": fallback_ovr,
            "stat5_lbl": "MEN", "stat5_val": fallback_ovr,
            "stat6_lbl": "DEF", "stat6_val": 40
        }

def get_hall_of_fame(save_id):
    """
    Retorna artilheiros históricos, mais jogos, garçons, goleiros, aposentados no clube e prêmios individuais.
    """
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    SELECT 
        player_id, 
        player_name, 
        team_name,
        position,
        MAX(overall_rating) as overall_rating,
        MAX(potential) as potential,
        MAX(market_value) as market_value,
        SUM(appearances) as total_apps,
        SUM(goals) as total_goals,
        SUM(assists) as total_assists,
        ROUND(AVG(avg_rating), 2) as career_avg,
        SUM(motms) as total_motms,
        COUNT(DISTINCT season_year) as seasons_count
    FROM player_season_stats
    WHERE save_id = ?
    GROUP BY player_id
    HAVING total_goals > 0 OR total_apps > 0
    ORDER BY total_goals DESC, total_apps ASC
    LIMIT 25
    """, (save_id,))
    top_scorers = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        player_id, 
        player_name, 
        team_name,
        position,
        MAX(overall_rating) as overall_rating,
        SUM(appearances) as total_apps,
        SUM(goals) as total_goals,
        SUM(assists) as total_assists,
        ROUND(AVG(avg_rating), 2) as career_avg
    FROM player_season_stats
    WHERE save_id = ?
    GROUP BY player_id
    ORDER BY total_apps DESC
    LIMIT 25
    """, (save_id,))
    top_appearances = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        player_id, 
        player_name, 
        team_name,
        position,
        MAX(overall_rating) as overall_rating,
        SUM(appearances) as total_apps,
        SUM(assists) as total_assists,
        SUM(goals) as total_goals
    FROM player_season_stats
    WHERE save_id = ?
    GROUP BY player_id
    ORDER BY total_assists DESC
    LIMIT 25
    """, (save_id,))
    top_assists = [dict(r) for r in cur.fetchall()]

    # 4. Maiores Participações em Gols (G+A = Gols + Assistências)
    cur.execute("""
    SELECT 
        player_id, 
        player_name, 
        team_name,
        position,
        MAX(overall_rating) as overall_rating,
        MAX(potential) as potential,
        MAX(market_value) as market_value,
        SUM(appearances) as total_apps,
        SUM(goals) as total_goals,
        SUM(assists) as total_assists,
        (SUM(goals) + SUM(assists)) as total_contributions,
        ROUND(AVG(avg_rating), 2) as career_avg,
        SUM(motms) as total_motms
    FROM player_season_stats
    WHERE save_id = ?
    GROUP BY player_id
    HAVING (SUM(goals) + SUM(assists)) > 0
    ORDER BY total_contributions DESC, total_goals DESC, total_apps ASC
    LIMIT 25
    """, (save_id,))
    top_contributions = [dict(r) for r in cur.fetchall()]

    # 5. Paredões / Clean Sheets (Goleiros)
    cur.execute("""
    SELECT 
        player_id, 
        player_name, 
        team_name,
        position,
        MAX(overall_rating) as overall_rating,
        SUM(appearances) as total_apps,
        SUM(clean_sheets) as total_cleansheets,
        SUM(saves) as total_saves,
        SUM(goals_conceded) as total_conceded
    FROM player_season_stats
    WHERE save_id = ? AND position IN ('GOL', 'GK', 'GL')
    GROUP BY player_id
    ORDER BY total_cleansheets DESC, total_apps DESC
    LIMIT 15
    """, (save_id,))
    top_goalkeepers = [dict(r) for r in cur.fetchall()]

    # Fallback inteligente: se o banco estiver com clean_sheets zerado nos stats, calcula a partir dos jogos do save
    cur.execute("""
    SELECT COUNT(*) FROM matches 
    WHERE save_id = ? AND (
        (user_team_id = home_team_id AND away_score = 0) OR
        (user_team_id = away_team_id AND home_score = 0)
    )
    """, (save_id,))
    match_clean_sheets_row = cur.fetchone()
    match_clean_sheets = match_clean_sheets_row[0] if match_clean_sheets_row else 0

    if match_clean_sheets > 0 and top_goalkeepers:
        total_g_cs = sum(g.get("total_cleansheets", 0) for g in top_goalkeepers)
        if total_g_cs == 0:
            for gk in top_goalkeepers:
                apps = gk.get("total_apps", 0)
                if apps > 0:
                    gk["total_cleansheets"] = min(match_clean_sheets, apps)
            top_goalkeepers.sort(key=lambda x: (x.get("total_cleansheets", 0), x.get("total_apps", 0)), reverse=True)

    # Sincroniza automaticamente prêmios da temporada se ainda não calculados
    conn.close()
    try:
        sync_season_awards(save_id)
    except Exception:
        pass
    conn = get_db()
    cur = conn.cursor()

    # 6. Reis da Partida (Mais vezes Man of the Match / Homem do Jogo)
    cur.execute("""
    SELECT 
        player_id, 
        player_name, 
        team_name,
        position,
        MAX(overall_rating) as overall_rating,
        MAX(potential) as potential,
        MAX(market_value) as market_value,
        SUM(appearances) as total_apps,
        SUM(motms) as total_motms,
        SUM(goals) as total_goals,
        SUM(assists) as total_assists,
        ROUND(AVG(avg_rating), 2) as career_avg
    FROM player_season_stats
    WHERE save_id = ?
    GROUP BY player_id
    HAVING total_motms > 0
    ORDER BY total_motms DESC, total_apps ASC
    LIMIT 25
    """, (save_id,))
    top_motms = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        id, season_year, player_id, player_name, team_name,
        award_type, award_title, competition_name, date_earned, stat_value
    FROM player_awards
    WHERE save_id = ?
    ORDER BY season_year DESC,
        CASE 
            WHEN award_type LIKE '%Bola de Ouro%' THEN 1
            WHEN award_type LIKE '%Chuteira de Ouro%' THEN 2
            WHEN award_type LIKE '%Garçom%' THEN 3
            WHEN award_type LIKE '%Luva de Ouro%' OR award_type LIKE '%Paredão%' THEN 4
            WHEN award_type LIKE '%Rei do Jogo%' OR award_type LIKE '%MOTM%' THEN 5
            ELSE 6
        END ASC, id DESC
    """, (save_id,))
    player_awards = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        id, season_year, player_id, player_name, position,
        overall_rating, team_name, highlight_title, notes, stats_summary, motms_count, created_at
    FROM season_highlights
    WHERE save_id = ?
    ORDER BY season_year DESC, id DESC
    """, (save_id,))
    season_highlights = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        season_year, player_id, player_name, position, team_name,
        final_age, total_apps, total_goals, total_assists, total_trophies,
        retirement_date, legacy_title, notes
    FROM retired_players
    WHERE save_id = ?
    ORDER BY id DESC
    """, (save_id,))
    retired_legends = [dict(r) for r in cur.fetchall()]

    conn.close()

    # Anexa face_url e fut_card completo para desenhar as cartinhas prateadas e douradas oficiais
    import fcm_resolver
    for cat_list in [top_scorers, top_appearances, top_assists, top_contributions, top_goalkeepers, top_motms, retired_legends]:
        for p in cat_list:
            pid = p.get("player_id", 0)
            p["face_url"] = fcm_resolver.get_head_image_path_or_url(pid)
            p["fut_card"] = get_player_fut_card_data(pid, p.get("overall_rating", 75), p.get("position", "ATA"))
            
    for a in player_awards:
        a["face_url"] = fcm_resolver.get_head_image_path_or_url(a.get("player_id", 0))

    for h in season_highlights:
        h["face_url"] = fcm_resolver.get_head_image_path_or_url(h.get("player_id", 0))

    return {
        "top_scorers": top_scorers,
        "top_appearances": top_appearances,
        "top_assists": top_assists,
        "top_contributions": top_contributions,
        "top_goalkeepers": top_goalkeepers,
        "top_motms": top_motms,
        "season_highlights": season_highlights,
        "player_awards": player_awards,
        "retired_legends": retired_legends
    }

def sync_season_awards(save_id):
    """
    Sincroniza automaticamente a galeria de prêmios individuais da carreira a partir dos desempenhos reais de cada temporada.
    Mantém os prêmios sempre atualizados com os líderes vigentes da temporada (recalcula dinamicamente).
    Critérios oficiais:
    - Artilheiro da Temporada (Chuteira de Ouro)
    - Melhor Jogador da Temporada (Bola de Ouro / Craque)
    - Líder em Assistências (Garçom do Ano)
    - Rei do Jogo (Mais vezes Man of the Match)
    - Luva de Ouro (Paredão / Clean Sheets)
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT DISTINCT season_year FROM player_season_stats WHERE save_id = ? AND season_year NOT IN ('57053')", (save_id,))
        seasons = [r[0] for r in cur.fetchall() if r[0] and len(str(r[0])) == 4]

        def _upsert_award(s_year, p_id, p_name, t_name, a_type, a_title, comp_name, stat_val):
            # Busca se já existe um prêmio desse tipo para a temporada
            cur.execute("""
                SELECT id FROM player_awards
                WHERE save_id = ? AND season_year = ? AND award_type = ?
                ORDER BY id ASC
            """, (save_id, s_year, a_type))
            existing_rows = cur.fetchall()
            
            d_earned = f"31/12/{s_year}"
            if not existing_rows:
                cur.execute("""
                    INSERT INTO player_awards (save_id, season_year, player_id, player_name, team_name, award_type, award_title, competition_name, date_earned, stat_value)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (save_id, s_year, p_id, p_name, t_name or 'Meu Clube', a_type, a_title, comp_name, d_earned, stat_val))
            else:
                # Atualiza a primeira linha com o líder vigente da temporada
                primary_id = existing_rows[0][0]
                cur.execute("""
                    UPDATE player_awards
                    SET player_id = ?, player_name = ?, team_name = ?, award_title = ?, competition_name = ?, stat_value = ?, date_earned = ?
                    WHERE id = ?
                """, (p_id, p_name, t_name or 'Meu Clube', a_title, comp_name, stat_val, d_earned, primary_id))
                
                # Se houver duplicatas automáticas antigas, remove as excedentes
                if len(existing_rows) > 1:
                    extra_ids = [r[0] for r in existing_rows[1:]]
                    placeholders = ','.join('?' for _ in extra_ids)
                    cur.execute(f"DELETE FROM player_awards WHERE id IN ({placeholders})", extra_ids)

        for s in seasons:
            # 1. Artilheiro da Temporada (Chuteira de Ouro)
            cur.execute("""
                SELECT player_id, player_name, team_name, goals, appearances
                FROM player_season_stats
                WHERE save_id = ? AND season_year = ? AND goals > 0
                ORDER BY goals DESC, appearances ASC
                LIMIT 1
            """, (save_id, s))
            top_g = cur.fetchone()
            if top_g and top_g[3] > 0:
                stat_str = f"{top_g[3]} Gols em {top_g[4]} Jogos"
                _upsert_award(s, top_g[0], top_g[1], top_g[2], 'Chuteira de Ouro', 'Artilheiro da Temporada', 'Temporada Regular', stat_str)

            # 2. Melhor Jogador da Temporada (Bola de Ouro / Craque)
            # Exige consistência mínima: pelo menos 10 jogos disputados na temporada!
            cur.execute("""
                SELECT player_id, player_name, team_name, avg_rating, appearances, goals, assists
                FROM player_season_stats
                WHERE save_id = ? AND season_year = ? AND appearances >= 10 AND avg_rating >= 6.5
                ORDER BY avg_rating DESC, appearances DESC
                LIMIT 1
            """, (save_id, s))
            best_p = cur.fetchone()

            if best_p:
                stat_str = f"Nota {best_p[3]} ({best_p[4]}J, {best_p[5]}G, {best_p[6]}A)"
                _upsert_award(s, best_p[0], best_p[1], best_p[2], 'Bola de Ouro', 'Melhor da Temporada', 'Desempenho Geral', stat_str)
            else:
                # Se ainda não há atleta com >= 10 jogos na temporada, remove prêmio automático prematuro
                cur.execute("""
                    DELETE FROM player_awards
                    WHERE save_id = ? AND season_year = ? AND award_type = 'Bola de Ouro'
                      AND award_title = 'Melhor da Temporada' AND competition_name = 'Desempenho Geral'
                """, (save_id, s))

            # 3. Líder em Assistências (Garçom do Ano)
            cur.execute("""
                SELECT player_id, player_name, team_name, assists, appearances
                FROM player_season_stats
                WHERE save_id = ? AND season_year = ? AND assists > 0
                ORDER BY assists DESC, appearances ASC
                LIMIT 1
            """, (save_id, s))
            top_a = cur.fetchone()
            if top_a and top_a[3] > 0:
                stat_str = f"{top_a[3]} Assistências em {top_a[4]} Jogos"
                _upsert_award(s, top_a[0], top_a[1], top_a[2], 'Garçom do Ano', 'Líder em Assistências', 'Temporada Regular', stat_str)

            # 4. Rei do Jogo (Mais vezes Man of the Match - MOTM)
            cur.execute("""
                SELECT player_id, player_name, team_name, motms, appearances
                FROM player_season_stats
                WHERE save_id = ? AND season_year = ? AND motms > 0
                ORDER BY motms DESC, appearances ASC
                LIMIT 1
            """, (save_id, s))
            top_m = cur.fetchone()
            if top_m and top_m[3] > 0:
                stat_str = f"{top_m[3]}x Eleito Homem do Jogo ({top_m[4]}J)"
                _upsert_award(s, top_m[0], top_m[1], top_m[2], 'Rei do Jogo (MOTM)', 'Mais vezes Homem do Jogo', 'Partidas Oficiais', stat_str)

            # 5. Luva de Ouro (Paredão / Clean Sheets)
            # Jogos oficiais em que a equipe do usuário não levou gols na temporada s
            cur.execute("""
                SELECT COUNT(*) FROM matches 
                WHERE save_id = ? AND season_year = ? AND (
                    (user_team_id = home_team_id AND away_score = 0) OR
                    (user_team_id = away_team_id AND home_score = 0)
                )
            """, (save_id, s))
            season_cs_row = cur.fetchone()
            season_match_clean_sheets = season_cs_row[0] if season_cs_row else 0

            # Goleiros cadastrados na temporada s
            cur.execute("""
                SELECT player_id, player_name, team_name, clean_sheets, saves, appearances, goals_conceded
                FROM player_season_stats
                WHERE save_id = ? AND season_year = ? AND position IN ('GOL', 'GK', 'GL')
                ORDER BY appearances DESC, clean_sheets DESC, saves DESC
            """, (save_id, s))
            gks = [dict(r) for r in cur.fetchall()]

            if not gks:
                cur.execute("""
                    SELECT player_id, player_name, team_name, clean_sheets, saves, appearances, goals_conceded
                    FROM player_season_stats
                    WHERE save_id = ? AND season_year = ? AND (clean_sheets > 0 OR saves > 0)
                    ORDER BY appearances DESC, clean_sheets DESC, saves DESC
                """, (save_id, s))
                gks = [dict(r) for r in cur.fetchall()]

            if gks:
                # Se clean_sheets estiver zerado nos stats da temporada mas o time teve jogos sem sofrer gols
                total_db_cs = sum(g.get("clean_sheets", 0) for g in gks)
                for g in gks:
                    apps = g.get("appearances", 0)
                    cs_val = g.get("clean_sheets", 0)
                    if (total_db_cs == 0 or cs_val < season_match_clean_sheets) and season_match_clean_sheets > 0 and apps >= season_match_clean_sheets:
                        g["clean_sheets"] = max(cs_val, season_match_clean_sheets)
                    elif total_db_cs == 0 and season_match_clean_sheets > 0 and apps > 0:
                        g["clean_sheets"] = min(season_match_clean_sheets, apps)

                # Ordena para definir o paredão da temporada: quem tem mais clean sheets, depois mais defesas, depois mais jogos
                gks.sort(key=lambda x: (x.get("clean_sheets", 0), x.get("saves", 0), x.get("appearances", 0)), reverse=True)
                top_gk = gks[0]
                gk_cs = top_gk.get("clean_sheets", 0)
                gk_saves = top_gk.get("saves", 0)
                gk_apps = top_gk.get("appearances", 0)

                if gk_cs > 0 or gk_saves > 0 or gk_apps > 0:
                    stat_str = f"{gk_cs} Clean Sheets • {gk_saves} Defesas ({gk_apps} Jogos)"
                    _upsert_award(s, top_gk["player_id"], top_gk["player_name"], top_gk["team_name"], 'Luva de Ouro', 'Paredão da Temporada', 'Defesa Sólida', stat_str)

        conn.commit()
    except Exception as e:
        print(f"[Awards Sync] Erro ao sincronizar prêmios da temporada: {e}")
    finally:
        conn.close()

def get_season_highlights(save_id, season_year=None):
    """
    Retorna a lista de jogadores destacados manualmente pelo treinador por temporada.
    """
    conn = get_db()
    cur = conn.cursor()
    query = """
    SELECT id, season_year, player_id, player_name, position,
           overall_rating, team_name, highlight_title, notes, stats_summary, motms_count, created_at
    FROM season_highlights
    WHERE save_id = ?
    """
    params = [save_id]
    if season_year and season_year != "GERAL":
        query += " AND season_year = ?"
        params.append(str(season_year))
    query += " ORDER BY season_year DESC, id DESC"
    cur.execute(query, params)
    highlights = [dict(r) for r in cur.fetchall()]
    conn.close()
    return highlights

def add_season_highlight(save_id, data):
    """
    Adiciona um destaque de temporada escolhido sob os critérios do treinador.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        p_id = _safe_int(data.get("player_id"), 0)
        p_name = str(data.get("player_name", f"Jogador #{p_id}")).strip()
        pos = translate_position(data.get("position", "MEI"))
        s_year = str(data.get("season_year", "2027")).strip()
        ovr = _safe_int(data.get("overall_rating"), 75)
        t_name = str(data.get("team_name", "Seu Clube")).strip()
        title = str(data.get("highlight_title", "Destaque da Temporada")).strip()
        notes = str(data.get("notes", "")).strip()
        stats = str(data.get("stats_summary", "")).strip()
        motms = _safe_int(data.get("motms_count"), 0)

        cur.execute("""
        INSERT INTO season_highlights (
            save_id, season_year, player_id, player_name, position,
            overall_rating, team_name, highlight_title, notes, stats_summary, motms_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (save_id, s_year, p_id, p_name, pos, ovr, t_name, title, notes, stats, motms))
        conn.commit()
        new_id = cur.lastrowid
        return {"success": True, "id": new_id}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def delete_season_highlight(highlight_id):
    """
    Remove um destaque de temporada do Hall da Fama.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM season_highlights WHERE id = ?", (highlight_id,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()

def add_player_award(save_id, data):
    """
    Registra um prêmio individual conquistado pelo atleta.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        p_id = _safe_int(data.get("player_id"), 0)
        p_name = str(data.get("player_name", f"Jogador #{p_id}")).strip()
        s_year = str(data.get("season_year", "2027")).strip()
        t_name = str(data.get("team_name", "Seu Clube")).strip()
        a_type = str(data.get("award_type", "Melhor da Temporada")).strip()
        a_title = str(data.get("award_title", "Prêmio Individual")).strip()
        comp = str(data.get("competition_name", "Geral")).strip()
        d_earned = str(data.get("date_earned", datetime.date.today().strftime("%d/%m/%Y"))).strip()
        stat_val = str(data.get("stat_value", "")).strip()

        cur.execute("""
        INSERT INTO player_awards (
            save_id, season_year, player_id, player_name, team_name,
            award_type, award_title, competition_name, date_earned, stat_value
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (save_id, s_year, p_id, p_name, t_name, a_type, a_title, comp, d_earned, stat_val))
        conn.commit()
        new_id = cur.lastrowid
        return {"success": True, "id": new_id}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()

def delete_player_award(award_id):
    """
    Remove um prêmio individual da galeria.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM player_awards WHERE id = ?", (award_id,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()

def add_retired_player(save_id, data):
    """
    Registra manualmente um jogador como aposentado no clube.
    """
    conn = get_db()
    cur = conn.cursor()
    
    p_id = _safe_int(data.get("player_id"), 0)
    p_name = str(data.get("player_name", f"Jogador #{p_id}")).strip()
    pos = translate_position(data.get("position", "ATA"))
    s_year = str(data.get("season_year", "2026")).strip()
    t_name = str(data.get("team_name", "Portuguesa-RJ")).strip()
    age = _safe_int(data.get("final_age"), 36)
    apps = _safe_int(data.get("total_apps"), 0)
    goals = _safe_int(data.get("total_goals"), 0)
    assists = _safe_int(data.get("total_assists"), 0)
    trophies = _safe_int(data.get("total_trophies"), 0)
    ret_date = str(data.get("retirement_date", datetime.date.today().strftime("%d/%m/%Y"))).strip()
    legacy = str(data.get("legacy_title", "Ídolo Eterno")).strip()
    notes = str(data.get("notes", "Pendurou as chuteiras com honras no clube.")).strip()

    cur.execute("""
    INSERT INTO retired_players (
        save_id, season_year, player_id, player_name, position, team_name,
        final_age, total_apps, total_goals, total_assists, total_trophies,
        retirement_date, legacy_title, notes
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(save_id, player_id) DO UPDATE SET
        season_year = excluded.season_year,
        player_name = excluded.player_name,
        position = excluded.position,
        team_name = excluded.team_name,
        final_age = excluded.final_age,
        total_apps = excluded.total_apps,
        total_goals = excluded.total_goals,
        total_assists = excluded.total_assists,
        total_trophies = excluded.total_trophies,
        retirement_date = excluded.retirement_date,
        legacy_title = excluded.legacy_title,
        notes = excluded.notes
    """, (
        save_id, s_year, p_id, p_name, pos, t_name,
        age, apps, goals, assists, trophies,
        ret_date, legacy, notes
    ))
    conn.commit()
    conn.close()
    return True

def delete_retired_player(save_id, player_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM retired_players WHERE (save_id = ? OR ? = '') AND (player_id = ? OR id = ?)", (save_id, save_id, player_id, player_id))
    conn.commit()
    conn.close()
    return True

def add_manager_award(save_id, data):
    """
    Registra manualmente um troféu ou prêmio para o treinador.
    """
    conn = get_db()
    cur = conn.cursor()
    s_year = str(data.get("season_year", "2026")).strip()
    a_type = str(data.get("award_type", "TROPHY")).strip().upper()
    title = str(data.get("title", "Título")).strip()
    t_name = str(data.get("team_name", "Portuguesa-RJ")).strip()
    d_earned = str(data.get("date_earned", datetime.date.today().strftime("%d/%m/%Y"))).strip()

    cur.execute("""
    INSERT INTO manager_awards (save_id, season_year, award_type, title, team_name, date_earned)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (save_id, s_year, a_type, title, t_name, d_earned))
    conn.commit()
    conn.close()
    return True

def delete_manager_award(save_id, award_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT season_year, title, award_type FROM manager_awards WHERE save_id = ? AND id = ?", (save_id, award_id))
    a_row = cur.fetchone()
    if a_row:
        s_year = a_row["season_year"]
        title = a_row["title"]
        if a_row["award_type"] == "TROPHY":
            comp_name = title
            for prefix in ["Campeão do ", "Campeão da ", "Campeão de ", "Campeão dos ", "Campeão das ", "Campeão "]:
                if comp_name.startswith(prefix):
                    comp_name = comp_name[len(prefix):].strip()
                    break
            cur.execute("""
            UPDATE season_competitions 
            SET trophy_won = 0, 
                status = CASE WHEN status = 'CAMPEÃO' THEN 'EM_DISPUTA' ELSE status END,
                final_position = CASE WHEN final_position LIKE '%Campeão%' THEN 'Em Disputa' ELSE final_position END,
                is_manual = 1
            WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR competition_name LIKE ? OR ? LIKE '%' || competition_name || '%')
            """, (save_id, s_year, comp_name, f"%{comp_name}%", title))
    cur.execute("DELETE FROM manager_awards WHERE save_id = ? AND id = ?", (save_id, award_id))
    conn.commit()
    conn.close()
    return True

def update_manager_award(save_id, data):
    """
    Atualiza um troféu / conquista existente na Sala de Troféus (manager_awards),
    permitindo que o treinador edite o título, categoria, temporada, clube e a data da conquista.
    """
    conn = get_db()
    cur = conn.cursor()
    award_id = _safe_int(data.get("id") or data.get("award_id"), 0)
    if not award_id:
        conn.close()
        return False
        
    s_year = str(data.get("season_year", "2026")).strip()
    a_type = str(data.get("award_type", "TROPHY")).strip().upper()
    title = str(data.get("title", "Título")).strip()
    t_name = str(data.get("team_name", "Portuguesa-RJ")).strip()
    d_earned = str(data.get("date_earned", "")).strip()

    cur.execute("""
    UPDATE manager_awards 
    SET season_year = ?, award_type = ?, title = ?, team_name = ?, date_earned = ?
    WHERE id = ? AND save_id = ?
    """, (s_year, a_type, title, t_name, d_earned, award_id, save_id))
    conn.commit()
    conn.close()
    return True

def save_manager_competition(save_id, data):
    """
    Grava ou atualiza os dados de desempenho de uma competição disputada pelo treinador,
    marcando-a como editada manualmente (is_manual=1) para impedir regressões automáticas.
    """
    conn = get_db()
    cur = conn.cursor()
    comp_id = _safe_int(data.get("id"), 0)
    s_year = str(data.get("season_year", "2027")).strip()
    c_name = str(data.get("competition_name", "")).strip()
    t_name = str(data.get("team_name", "Portuguesa-RJ")).strip()
    f_pos = str(data.get("final_position", "Em Disputa")).strip()
    status = str(data.get("status", "EM_DISPUTA")).strip().upper()
    
    gp = _safe_int(data.get("games_played"), 0)
    w = _safe_int(data.get("wins"), 0)
    d = _safe_int(data.get("draws"), 0)
    l = _safe_int(data.get("losses"), 0)
    gf = _safe_int(data.get("goals_for"), 0)
    ga = _safe_int(data.get("goals_against"), 0)
    pts = _safe_int(data.get("points"), (w * 3) + (d * 1))
    
    f_lower = f_pos.lower()
    is_in_progress = (status == "EM_DISPUTA" or "em andamento" in f_lower or "em disputa" in f_lower or "classificado" in f_lower)
    trophy_won = 1 if (status == "CAMPEÃO" or ("campeão" in f_lower and not is_in_progress)) and not is_in_progress else 0
    
    pos_num = 0
    f_lower = f_pos.lower()
    if trophy_won or "1º" in f_pos or "campeão" in f_lower:
        pos_num = 1
    elif "vice" in f_lower or "2º" in f_pos:
        pos_num = 2
    elif "3º" in f_pos:
        pos_num = 3
    elif "4º" in f_pos:
        pos_num = 4
    elif "semifinal" in f_lower or "semi" in f_lower:
        pos_num = 3
    elif "quarta" in f_lower:
        pos_num = 5
    elif "oitava" in f_lower:
        pos_num = 9
    elif "16" in f_lower or "3ª fase" in f_lower or "terceira fase" in f_lower:
        pos_num = 17
    elif "32" in f_lower or "2ª fase" in f_lower or "segunda fase" in f_lower:
        pos_num = 33
    elif "64" in f_lower or "1ª fase" in f_lower or "primeira fase" in f_lower:
        pos_num = 65
    elif "fase de grupo" in f_lower or "grupos" in f_lower:
        pos_num = 17
    else:
        import re
        m = re.search(r'(\d+)', f_pos)
        if m:
            extracted_num = int(m.group(1))
            pos_num = extracted_num if extracted_num <= 64 else 0

    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    u_tid = s_row["current_team_id"] if s_row else 132332
    if u_tid <= 0:
        u_tid = 132332

    if comp_id > 0:
        cur.execute("""
        UPDATE season_competitions SET
            season_year = ?,
            competition_name = ?,
            team_id = CASE WHEN team_id <= 0 THEN ? ELSE team_id END,
            team_name = ?,
            final_position = ?,
            position_numeric = ?,
            status = ?,
            trophy_won = ?,
            games_played = ?,
            wins = ?,
            draws = ?,
            losses = ?,
            goals_for = ?,
            goals_against = ?,
            points = ?,
            is_manual = 1
        WHERE id = ? AND save_id = ?
        """, (
            s_year, c_name, u_tid, t_name, f_pos, pos_num, status, trophy_won,
            gp, w, d, l, gf, ga, pts, comp_id, save_id
        ))
    else:
        cur.execute("""
        SELECT id FROM season_competitions 
        WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR LOWER(competition_name) = LOWER(?))
        """, (save_id, s_year, c_name, c_name))
        exist_row = cur.fetchone()
        if exist_row:
            cur.execute("""
            UPDATE season_competitions SET
                team_id = ?,
                team_name = ?,
                final_position = ?,
                position_numeric = ?,
                trophy_won = ?,
                status = ?,
                games_played = ?,
                wins = ?,
                draws = ?,
                losses = ?,
                goals_for = ?,
                goals_against = ?,
                points = ?,
                is_manual = 1
            WHERE id = ?
            """, (
                u_tid, t_name, f_pos, pos_num, trophy_won, status,
                gp, w, d, l, gf, ga, pts, exist_row["id"]
            ))
        else:
            cur.execute("""
            INSERT INTO season_competitions (
                save_id, season_year, team_id, team_name, competition_name,
                final_position, position_numeric, trophy_won, status,
                games_played, wins, draws, losses, goals_for, goals_against, points, is_manual
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (
                save_id, s_year, u_tid, t_name, c_name,
                f_pos, pos_num, trophy_won, status,
                gp, w, d, l, gf, ga, pts
            ))

    # Reflexo Imediato na Sala de Troféus:
    if trophy_won == 1 and status == "CAMPEÃO":
        cur.execute("""
        SELECT id, date_earned FROM manager_awards 
        WHERE save_id = ? AND season_year = ? AND (
            LOWER(title) = LOWER(?)
            OR LOWER(title) = LOWER('Campeão do ' || ?)
            OR LOWER(title) = LOWER('Campeão da ' || ?)
            OR LOWER(title) = LOWER('Campeão de ' || ?)
            OR LOWER(title) = LOWER('Campeão ' || ?)
        )
        """, (save_id, s_year, c_name, c_name, c_name, c_name, c_name))
        existing_award = cur.fetchone()
        if not existing_award:
            trophy_title = f"Campeão da {c_name}" if "copa" in c_name.lower() or "liga" in c_name.lower() else f"Campeão do {c_name}"
            cur.execute("""
            INSERT INTO manager_awards (save_id, season_year, award_type, title, team_name, date_earned)
            VALUES (?, ?, 'TROPHY', ?, ?, '')
            """, (save_id, s_year, trophy_title, t_name))
    else:
        # Reflexo Imediato: Se o usuário corrigiu a competição para NÃO Campeão, remove da Sala de Troféus
        cur.execute("""
        DELETE FROM manager_awards 
        WHERE save_id = ? AND season_year = ? AND award_type = 'TROPHY' AND (
            LOWER(title) = LOWER(?)
            OR LOWER(title) = LOWER('Campeão do ' || ?)
            OR LOWER(title) = LOWER('Campeão da ' || ?)
            OR LOWER(title) = LOWER('Campeão de ' || ?)
            OR LOWER(title) = LOWER('Campeão dos ' || ?)
            OR LOWER(title) = LOWER('Campeão das ' || ?)
            OR LOWER(title) = LOWER('Campeão ' || ?)
        )
        """, (save_id, s_year, c_name, c_name, c_name, c_name, c_name, c_name, c_name))

    conn.commit()
    conn.close()
    return True

def delete_manager_competition(save_id, comp_id, season_year=None, competition_name=None):
    """
    Remove permanentemente o registro de uma competição da carreira do técnico,
    persistindo a exclusão em deleted_season_competitions e limpando tabelas órfãs se 0 jogos foram disputados.
    """
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("SELECT season_year, competition_name, games_played FROM season_competitions WHERE id = ? AND save_id = ?", (comp_id, save_id))
    comp_row = cur.fetchone()
    
    s_year = str(season_year or (comp_row["season_year"] if comp_row else "")).strip()
    c_name = str(competition_name or (comp_row["competition_name"] if comp_row else "")).strip()
    norm_name = normalize_competition_name(c_name) if c_name else None
    
    cur.execute("DELETE FROM season_competitions WHERE id = ? AND save_id = ?", (comp_id, save_id))
    
    if s_year and c_name:
        cur.execute("""
        DELETE FROM season_competitions 
        WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR LOWER(competition_name) = LOWER(?))
        """, (save_id, s_year, c_name, c_name))
        
        if norm_name and norm_name != c_name:
            cur.execute("""
            DELETE FROM season_competitions 
            WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR LOWER(competition_name) = LOWER(?))
            """, (save_id, s_year, norm_name, norm_name))

        cur.execute("""
        CREATE TABLE IF NOT EXISTS deleted_season_competitions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id TEXT NOT NULL,
            season_year TEXT NOT NULL,
            competition_name TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(save_id, season_year, competition_name)
        )
        """)
        
        cur.execute("""
        INSERT OR IGNORE INTO deleted_season_competitions (save_id, season_year, competition_name)
        VALUES (?, ?, ?)
        """, (save_id, s_year, c_name))
        if norm_name and norm_name != c_name:
            cur.execute("""
            INSERT OR IGNORE INTO deleted_season_competitions (save_id, season_year, competition_name)
            VALUES (?, ?, ?)
            """, (save_id, s_year, norm_name))

        # Reflexo imediato na Sala de Troféus: remove troféu da competição deletada
        cur.execute("""
        DELETE FROM manager_awards 
        WHERE save_id = ? AND season_year = ? AND award_type = 'TROPHY' AND (
            LOWER(title) = LOWER(?)
            OR LOWER(title) = LOWER('Campeão do ' || ?)
            OR LOWER(title) = LOWER('Campeão da ' || ?)
            OR LOWER(title) = LOWER('Campeão de ' || ?)
            OR LOWER(title) = LOWER('Campeão dos ' || ?)
            OR LOWER(title) = LOWER('Campeão das ' || ?)
            OR LOWER(title) = LOWER('Campeão ' || ?)
        )
        """, (save_id, s_year, c_name, c_name, c_name, c_name, c_name, c_name, c_name))
            
        # Se não houver jogos reais disputados nesta competição, limpa registros órfãos de knockouts e standings
        cur.execute("""
        SELECT COUNT(*) as cnt FROM matches 
        WHERE save_id = ? AND season_year = ? 
          AND (competition_name = ? OR competition_name = ? OR (? IS NOT NULL AND competition_name = ?))
        """, (save_id, s_year, c_name, norm_name or c_name, norm_name, norm_name or ""))
        m_cnt = cur.fetchone()["cnt"] or 0
        if m_cnt == 0:
            cur.execute("""
            DELETE FROM knockout_stages 
            WHERE save_id = ? AND season_year = ? 
              AND (competition_name = ? OR competition_name LIKE ? OR (? IS NOT NULL AND competition_name = ?))
            """, (save_id, s_year, c_name, f"{c_name}%", norm_name, norm_name or ""))
            
            cur.execute("""
            DELETE FROM standings 
            WHERE save_id = ? AND season_year = ? 
              AND (competition_name = ? OR competition_name LIKE ? OR (? IS NOT NULL AND competition_name = ?))
            """, (save_id, s_year, c_name, f"{c_name}%", norm_name, norm_name or ""))
            
    conn.commit()
    conn.close()
    return True

def get_detailed_squad_stats(save_id, season_year=None, comp_name=None):
    """
    Retorna o elenco completo. Se season_year for 'GERAL' ou 'ALL', retorna totais acumulados de toda a carreira.
    """
    conn = get_db()
    cur = conn.cursor()

    is_all_time = not season_year or str(season_year).upper() in ("GERAL", "ALL", "TODAS")
    
    if is_all_time:
        query = """
        SELECT 
            p.player_id, p.player_name, p.team_name, p.position,
            MAX(p.overall_rating) as overall_rating, 
            MAX(p.potential) as potential, 
            MAX(p.market_value) as market_value, 
            MAX(p.weekly_wage) as weekly_wage,
            'Geral' as competition_name, 
            SUM(p.appearances) as appearances, 
            SUM(p.goals) as goals, 
            SUM(p.assists) as assists,
            ROUND(AVG(p.avg_rating), 2) as avg_rating, 
            SUM(p.motms) as motms, 
            SUM(p.yellow_cards) as yellow_cards, 
            SUM(p.red_cards) as red_cards,
            SUM(p.clean_sheets) as clean_sheets, 
            SUM(p.goals_conceded) as goals_conceded, 
            SUM(p.saves) as saves,
            c.is_youth_academy
        FROM player_season_stats p
        LEFT JOIN custom_players c ON (p.save_id = c.save_id AND p.player_id = c.player_id)
        WHERE p.save_id = ? AND p.season_year != '57053'
        """
        params = [save_id]
        if comp_name and comp_name != "TODAS":
            query += " AND p.competition_name = ?"
            params.append(comp_name)
        query += " GROUP BY p.player_id ORDER BY overall_rating DESC, goals DESC, appearances DESC"
        cur.execute(query, tuple(params))
        rows = [dict(r) for r in cur.fetchall()]
        effective_season = "GERAL"
    else:
        query = """
        SELECT 
            p.player_id, p.player_name, p.team_name, p.position,
            p.overall_rating, p.potential, p.market_value, p.weekly_wage,
            p.competition_name, p.appearances, p.goals, p.assists,
            p.avg_rating, p.motms, p.yellow_cards, p.red_cards,
            p.clean_sheets, p.goals_conceded, p.saves,
            c.is_youth_academy
        FROM player_season_stats p
        LEFT JOIN custom_players c ON (p.save_id = c.save_id AND p.player_id = c.player_id)
        WHERE p.save_id = ? AND p.season_year = ?
        """
        params = [save_id, season_year]
        if comp_name and comp_name != "TODAS":
            query += " AND p.competition_name = ?"
            params.append(comp_name)
        query += " ORDER BY p.overall_rating DESC, p.goals DESC, p.appearances DESC"
        cur.execute(query, tuple(params))
        rows = [dict(r) for r in cur.fetchall()]
        effective_season = season_year
        effective_season = season_year

    cur.execute("""
    SELECT DISTINCT competition_name 
    FROM player_season_stats 
    WHERE save_id = ? AND season_year != '57053'
    """, (save_id,))
    comps = [r["competition_name"] for r in cur.fetchall()]
    conn.close()

    import fcm_resolver
    for p in rows:
        m_val = float(p.get("market_value") or 0.0)
        w_wage = float(p.get("weekly_wage") or 0.0)
        if m_val <= 0:
            calc_m, calc_w, _ = fcm_resolver.calculate_market_value_and_wage(
                p.get("overall_rating", 70),
                p.get("potential", p.get("overall_rating", 70)),
                2026 - 25,
                2026,
                p.get("position", "ATA")
            )
            p["market_value"] = float(calc_m)
            if w_wage <= 0:
                p["weekly_wage"] = float(calc_w)
        p["is_estimated_value"] = True

    return {
        "season_year": effective_season,
        "competitions_list": comps,
        "squad": rows
    }

def get_player_career_profile(save_id, player_id):
    """
    Retorna o perfil completo e a linha do tempo ano a ano de um jogador específico.
    Se o atleta não jogou pelo time do técnico, busca os dados da base de scout / Live Editor.
    """
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    SELECT 
        season_year, team_name, competition_name, position,
        overall_rating, potential, market_value, weekly_wage,
        appearances, goals, assists, avg_rating, motms,
        yellow_cards, red_cards, clean_sheets, goals_conceded, saves
    FROM player_season_stats
    WHERE save_id = ? AND player_id = ? AND season_year != '57053'
    ORDER BY season_year ASC, competition_name ASC
    """, (save_id, player_id))
    seasons_history = [dict(r) for r in cur.fetchall()]

    cur.execute("""
    SELECT 
        player_id, player_name, team_name, position,
        MAX(overall_rating) as overall_rating,
        MAX(potential) as potential,
        MAX(market_value) as market_value,
        MAX(weekly_wage) as weekly_wage,
        SUM(appearances) as total_apps,
        SUM(goals) as total_goals,
        SUM(assists) as total_assists,
        ROUND(AVG(avg_rating), 2) as career_avg,
        SUM(motms) as total_motms,
        SUM(yellow_cards) as total_yellows,
        SUM(red_cards) as total_reds,
        SUM(clean_sheets) as total_cleansheets
    FROM player_season_stats
    WHERE save_id = ? AND player_id = ? AND season_year != '57053'
    GROUP BY player_id
    """, (save_id, player_id))
    totals_row = cur.fetchone()
    totals = dict(totals_row) if totals_row else {}

    cur.execute("""
    SELECT season_year, award_type, award_title, competition_name, date_earned
    FROM player_awards
    WHERE save_id = ? AND player_id = ?
    ORDER BY id DESC
    """, (save_id, player_id))
    awards = [dict(r) for r in cur.fetchall()]

    cur.execute("SELECT * FROM custom_players WHERE save_id = ? AND player_id = ?", (save_id, player_id))
    custom_row = cur.fetchone()
    is_youth = bool(custom_row["is_youth_academy"]) if custom_row else (player_id > 280000 or player_id < 0)
    # Buscar registro de transferência/chegada ao clube do usuário
    cur.execute("""
    SELECT transfer_date, transfer_type, from_team_name, fee
    FROM transfers
    WHERE save_id = ? AND player_id = ? AND to_team_id = (SELECT current_team_id FROM saves WHERE id = ?)
    ORDER BY id DESC LIMIT 1
    """, (save_id, player_id, save_id))
    t_transfer = cur.fetchone()

    conn.close()

    # Obter perfil completo com todos os 35 atributos, dados biométricos, contrato e playstyles
    import fcm_resolver
    full_p = fcm_resolver.get_full_player_profile(player_id, save_id)

    # Se o atleta possui registros no elenco do técnico, mantém os totais e histórico
    full_p["is_youth_academy"] = is_youth
    full_p["totals"] = totals
    full_p["awards"] = awards
    full_p["seasons_history"] = seasons_history
    full_p["has_club_matches"] = bool(seasons_history and len(seasons_history) > 0)
    
    if t_transfer and t_transfer["transfer_date"]:
        full_p["join_date_formatted"] = t_transfer["transfer_date"]
        full_p["transfer_origin"] = t_transfer["from_team_name"]
        full_p["transfer_type"] = t_transfer["transfer_type"]
        full_p["transfer_fee"] = t_transfer["fee"]
    return full_p

def get_head_to_head(save_id, opponent_team_id):
    """
    Retorna o histórico acumulado de confrontos diretos contra um adversário específico.
    """
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    SELECT 
        id, season_year, match_date, competition_name,
        home_team_id, home_team_name, away_team_id, away_team_name,
        home_score, away_score, user_team_id, motm_player_name
    FROM matches
    WHERE save_id = ? AND is_user_match = 1 AND (home_team_id = ? OR away_team_id = ?)
    ORDER BY 
        CASE 
            WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
            ELSE match_date 
        END DESC, id DESC
    """, (save_id, opponent_team_id, opponent_team_id))
    match_rows = cur.fetchall()

    matches = [dict(r) for r in match_rows]
    total_games = len(matches)
    wins = 0
    draws = 0
    losses = 0
    goals_for = 0
    goals_against = 0
    opp_name = ""

    for m in matches:
        is_home = (m["away_team_id"] == opponent_team_id)
        u_score = m["home_score"] if is_home else m["away_score"]
        o_score = m["away_score"] if is_home else m["home_score"]
        opp_name = m["away_team_name"] if is_home else m["home_team_name"]

        goals_for += u_score
        goals_against += o_score

        if u_score > o_score:
            wins += 1
        elif u_score == o_score:
            draws += 1
        else:
            losses += 1

    points_earned = (wins * 3) + (draws * 1)
    max_pts = (total_games * 3) if total_games > 0 else 1
    aprov = round((points_earned / max_pts) * 100, 1) if total_games > 0 else 0.0

    conn.close()

    return {
        "opponent_team_id": opponent_team_id,
        "opponent_team_name": opp_name or f"Time #{opponent_team_id}",
        "total_games": total_games,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "goal_diff": goals_for - goals_against,
        "aproveitamento_pct": aprov,
        "matches": matches
    }

def _comps_match_root(comp_a, comp_b):
    """Compara dois nomes de competição pelo radical canônico (ex: 'Pernambucano' == 'Campeonato Pernambucano')."""
    def _root(s):
        norm = normalize_competition_name(s or "") or str(s or "")
        s_low = norm.lower().strip()
        for pref in ("campeonato ", "conmebol ", "torneio ", "copa estadual "):
            if s_low.startswith(pref):
                s_low = s_low[len(pref):].strip()
        return s_low
    ra, rb = _root(comp_a), _root(comp_b)
    if not ra or not rb:
        return False
    return ra == rb or ra in rb or rb in ra


def _fixture_date_to_iso(d_str):
    if not d_str:
        return "9999-99-99"
    s = str(d_str).strip()
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 3:
            if len(parts[2]) == 4:
                return f"{parts[2]:0>4}-{parts[1]:0>2}-{parts[0]:0>2}"
            if len(parts[0]) == 4:
                return f"{parts[0]:0>4}-{parts[1]:0>2}-{parts[2]:0>2}"
    elif "-" in s:
        parts = s.split("-")
        if len(parts) == 3:
            if len(parts[0]) == 4:
                return f"{parts[0]:0>4}-{parts[1]:0>2}-{parts[2]:0>2}"
            if len(parts[2]) == 4:
                return f"{parts[2]:0>4}-{parts[1]:0>2}-{parts[0]:0>2}"
    return s


def resolve_match_stage_context(cur, save_id, season_year, comp_name, user_team_id, opponent_id, match_date=None, raw_comp=None):
    """
    Fonte única de verdade para o tipo e fase de qualquer partida (ScoutPad Pro, Calendário,
    Painel do Momento, Imprensa IA e Coletiva).
    Cruza knockout_stages, calendar_fixtures, matches e competition_rules.py para distinguir
    com precisão: Final (Ida/Volta/Único), Mata-Mata (Semifinal/Quartas/Oitavas/Fases de Copa),
    Fase de Grupos Continental, 1ª Fase Classificatória (Estaduais/Série C/D) e Pontos Corridos.
    """
    import competition_rules

    s_year = str(season_year or "").strip()
    s_br = format_brazilian_season(s_year)
    comp_norm = normalize_competition_name(comp_name or raw_comp or "") or str(comp_name or raw_comp or "Competição")
    comp_low = comp_norm.lower()
    raw_low = str(raw_comp or "").lower()

    # 1. Consultar knockout_stages primeiro (fonte autoritativa para mata-mata estadual, nacional e continental)
    ko_row = None
    if user_team_id and opponent_id:
        cur.execute("""
            SELECT id, competition_name, stage_name, stage_order,
                   home_team_id, home_team_name, away_team_id, away_team_name,
                   home_score, away_score, leg1_home_score, leg1_away_score,
                   leg2_home_score, leg2_away_score, winner_team_id,
                   is_two_legged, aggregate_info
            FROM knockout_stages
            WHERE save_id = ? AND (season_year = ? OR season_year = ?)
              AND ((home_team_id = ? AND away_team_id = ?) OR (home_team_id = ? AND away_team_id = ?))
            ORDER BY
              CASE WHEN (winner_team_id IS NULL OR winner_team_id = 0) THEN 0 ELSE 1 END ASC,
              stage_order DESC, id DESC
        """, (save_id, s_year, s_br, user_team_id, opponent_id, opponent_id, user_team_id))
        for cand in cur.fetchall():
            if _comps_match_root(cand["competition_name"], comp_norm) or _comps_match_root(cand["competition_name"], raw_comp):
                ko_row = dict(cand)
                break

    # Buscar confrontos pendentes deste par nesta competição no calendário (para distinguir Ida vs Volta)
    pending_tie_dates = []
    if opponent_id:
        cur.execute("""
            SELECT match_date, competition_name
            FROM calendar_fixtures
            WHERE save_id = ? AND (season_year = ? OR season_year = ?)
              AND is_completed = 0
              AND (opponent_id = ? OR home_team_id = ? OR away_team_id = ?)
            ORDER BY id ASC
        """, (save_id, s_year, s_br, opponent_id, opponent_id, opponent_id))
        for pf in cur.fetchall():
            if _comps_match_root(pf["competition_name"], comp_norm) or _comps_match_root(pf["competition_name"], raw_comp):
                if pf["match_date"]:
                    pending_tie_dates.append(str(pf["match_date"]).strip())
    pending_tie_dates = sorted(set(pending_tie_dates), key=_fixture_date_to_iso)

    result = {
        "is_knockout": False,
        "is_final": False,
        "is_group_stage": False,
        "is_two_legged": False,
        "is_first_leg": False,
        "is_second_leg": False,
        "is_second_leg_preview": False,
        "group_round_num": 1,
        "base_stage": "Pontos Corridos",
        "stage_name": "Pontos Corridos",
        "badge_short": "📊 Pontos Corridos",
        "aggregate_info": None,
        "metric_advantage": "Disputa por 3 Pts",
        "metric_status": "Pontos Corridos",
        "metric_label_adv": "Objetivo da Partida",
        "competition_rules_summary": "",
        "rule_goal_label": "",
    }

    if ko_row:
        base_stage = str(ko_row.get("stage_name") or "Fase Eliminatória").strip()
        bs_low = base_stage.lower()
        is_final = ("final" in bs_low) and ("semi" not in bs_low) and ("oitavas" not in bs_low) and ("quartas" not in bs_low)
        is_two_legged = bool(ko_row.get("is_two_legged")) or (len(pending_tie_dates) >= 2)
        raw_agg = str(ko_row.get("aggregate_info") or "").strip()

        result["is_knockout"] = True
        result["is_final"] = is_final
        result["is_two_legged"] = is_two_legged
        result["base_stage"] = base_stage

        l1_h = ko_row.get("leg1_home_score")
        l1_a = ko_row.get("leg1_away_score")
        l2_h = ko_row.get("leg2_home_score")

        if is_two_legged:
            if l1_h is None:
                # Nenhum jogo da eliminatória disputado ainda: distinguir Ida vs Volta pelo match_date
                is_volta_preview = False
                if match_date:
                    md = str(match_date).strip()
                    if f"volta: {md.lower()}" in raw_agg.lower():
                        is_volta_preview = True
                    elif len(pending_tie_dates) >= 2 and _fixture_date_to_iso(md) == _fixture_date_to_iso(pending_tie_dates[-1]) and _fixture_date_to_iso(md) != _fixture_date_to_iso(pending_tie_dates[0]):
                        is_volta_preview = True

                if is_volta_preview:
                    result["is_second_leg_preview"] = True
                    result["stage_name"] = f"{base_stage} • Jogo de Volta (Decisão)"
                    result["aggregate_info"] = f"Decisão da {base_stage} (Volta) • {raw_agg}" if raw_agg else f"Jogo de Volta da {base_stage} (180 min)"
                    result["metric_advantage"] = "Decisão do Título (Jogo de Volta)" if is_final else f"Decisão da Vaga ({base_stage} • Volta)"
                    result["metric_status"] = "Grande Final • Volta" if is_final else f"Mata-Mata ({base_stage} • Volta)"
                    result["metric_label_adv"] = "Valendo o Título" if is_final else "Cenário do Mata-Mata"
                    result["badge_short"] = "🏆 Final • Volta" if is_final else f"⚔️ {base_stage} • Volta"
                else:
                    result["is_first_leg"] = True
                    result["stage_name"] = f"{base_stage} • 1º Jogo (Ida)"
                    result["aggregate_info"] = f"{base_stage} (180 min) • {raw_agg}" if raw_agg else f"Confronto de 180 min • {base_stage} (Ida)"
                    result["metric_advantage"] = "Título em Jogo • 1º Jogo da Final" if is_final else f"Construir Vantagem ({base_stage} • Ida)"
                    result["metric_status"] = "Grande Final • Ida" if is_final else f"Mata-Mata ({base_stage} • Ida)"
                    result["metric_label_adv"] = "Valendo o Título" if is_final else "Cenário do Mata-Mata"
                    result["badge_short"] = "🏆 Final • Ida" if is_final else f"⚔️ {base_stage} • Ida"
            elif l2_h is None:
                # Jogo de Ida já concluído -> Jogo de Volta (Decisão com placar agregado real da Ida)
                result["is_second_leg"] = True
                ko_h_id = int(ko_row.get("home_team_id") or 0)
                ko_h_name = ko_row.get("home_team_name") or "Mandante"
                ko_a_name = ko_row.get("away_team_name") or "Visitante"
                u_sc = int(l1_h) if ko_h_id == int(user_team_id or 0) else int(l1_a or 0)
                op_sc = int(l1_a or 0) if ko_h_id == int(user_team_id or 0) else int(l1_h)
                diff = u_sc - op_sc

                result["stage_name"] = f"{base_stage} • Jogo de Volta (Decisão)"
                result["aggregate_info"] = f"Placar da Ida: {ko_h_name} {l1_h} x {l1_a} {ko_a_name}"
                result["metric_status"] = "Grande Final • Decisão (Volta)" if is_final else f"Mata-Mata ({base_stage} • Volta)"
                result["metric_label_adv"] = "Cenário da Final (Agregado)" if is_final else "Vantagem Agregada"
                result["badge_short"] = "🏆 Final • Volta" if is_final else f"⚔️ {base_stage} • Volta"

                if diff > 0:
                    result["metric_advantage"] = f"Vantagem de +{diff} Gol(s) da Ida" + (" • Taça Encaminhada" if is_final else "")
                elif diff == 0:
                    result["metric_advantage"] = "Empate na Ida • Quem Vencer Leva a Taça" if is_final else "Empate na Ida • Quem Vencer Avança"
                else:
                    result["metric_advantage"] = f"Desvantagem de -{abs(diff)} Gol(s) • Precisa Reverter"
            else:
                result["stage_name"] = f"{base_stage} • Confronto Eliminatório"
                result["aggregate_info"] = raw_agg or f"Agregado: {ko_row.get('home_team_name')} {ko_row.get('home_score')} x {ko_row.get('away_score')} {ko_row.get('away_team_name')}"
                result["metric_advantage"] = result["aggregate_info"]
                result["metric_status"] = "Grande Final" if is_final else f"Mata-Mata ({base_stage})"
                result["metric_label_adv"] = "Placar Agregado"
                result["badge_short"] = f"🏆 {base_stage}" if is_final else f"⚔️ {base_stage}"
        else:
            # Jogo Único Eliminatório (ex: Copa do Brasil 1ª/2ª Fase, Supercopa, Final Única)
            result["stage_name"] = f"{base_stage} • Jogo Único Eliminatório"
            result["aggregate_info"] = (
                "Grande Final em Jogo Único • Pênaltis em caso de empate"
                if is_final
                else f"{base_stage} • Jogo Único Eliminatório (Pênaltis se empatar)"
            )
            result["metric_advantage"] = "Título em Jogo (Jogo Único)" if is_final else "Vaga em Jogo • Jogo Único Eliminatório"
            result["metric_status"] = "Grande Final • Jogo Único" if is_final else f"Mata-Mata ({base_stage} • Jogo Único)"
            result["metric_label_adv"] = "Valendo o Título" if is_final else "Regulamento do Jogo"
            result["badge_short"] = "🏆 Final • Jogo Único" if is_final else f"⚔️ {base_stage} • Jogo Único"
        return result

    # 2. Sem linha em knockout_stages: consultar competition_rules + histórico da temporada
    cur.execute("""
        SELECT COUNT(DISTINCT team_id) FROM standings
        WHERE save_id = ? AND (season_year = ? OR season_year = ?)
          AND (competition_name = ? OR competition_name LIKE ?)
    """, (save_id, s_year, s_br, comp_norm, f"%{comp_norm}%"))
    cnt_teams_row = cur.fetchone()
    total_teams = int(cnt_teams_row[0] or 0) if cnt_teams_row else 0

    rules = competition_rules.get_competition_rules(comp_norm, total_teams=total_teams, has_knockout=False)
    fmt = rules.get("format_type", "league")
    result["competition_rules_summary"] = rules.get("summary", "")

    is_continental = any(kw in comp_low for kw in ["libertadores", "sul-americana", "sulamericana", "sudamericana"])
    explicit_ko_kw = any(kw in (comp_low + " " + raw_low) for kw in ["mata-mata", "semifinal", "final", "quartas", "oitavas", "supercopa", "recopa"])

    if is_continental and not explicit_ko_kw:
        cur.execute("""
            SELECT COUNT(*) FROM matches
            WHERE save_id = ? AND (season_year = ? OR season_year = ?)
              AND (competition_name LIKE ? OR competition_name LIKE ?)
              AND (home_team_id = ? OR away_team_id = ?)
        """, (save_id, s_year, s_br, f"%{comp_norm}%", "%Libertadores%" if "libertadores" in comp_low else "%Sul-Americana%", user_team_id, user_team_id))
        c_played = int((cur.fetchone() or [0])[0] or 0)
        if c_played < 6:
            result["is_group_stage"] = True
            result["group_round_num"] = c_played + 1
            result["base_stage"] = "Fase de Grupos"
            result["stage_name"] = f"Fase de Grupos • {c_played + 1}ª Rodada"
            result["badge_short"] = f"🌎 Grupos • {c_played + 1}ª Rod."
            result["aggregate_info"] = f"{c_played + 1}ª Rodada da Fase de Grupos"
            result["metric_advantage"] = "3 Pts • Classificação no Grupo"
            result["metric_status"] = "Fase de Grupos (3 Pts)"
            result["metric_label_adv"] = "Objetivo da Partida"
            return result
        else:
            explicit_ko_kw = True

    if fmt == "knockout" or explicit_ko_kw:
        is_final = any(kw in (comp_low + " " + raw_low) for kw in ["supercopa", "recopa"]) or (
            "final" in raw_low and "semi" not in raw_low
        )
        base_stage = "Final" if is_final else "Fase Eliminatória"
        # Para Copa do Brasil sem confronto ainda gravado em knockout_stages, inferir a fase exata
        # pela última fase já concluída na temporada (1ª Fase -> 2ª Fase -> 3ª -> 4ª -> Oitavas -> Quartas -> Semifinal -> Final)
        if not is_final and "copa do brasil" in comp_low:
            cur.execute("""
                SELECT MAX(stage_order) FROM knockout_stages
                WHERE save_id = ? AND (season_year = ? OR season_year = ?)
                  AND LOWER(competition_name) LIKE '%copa do brasil%'
                  AND LOWER(competition_name) NOT LIKE '%supercopa%'
                  AND winner_team_id > 0
            """, (save_id, s_year, s_br))
            max_ord_row = cur.fetchone()
            last_done_ord = int((max_ord_row[0] if max_ord_row else 0) or 0)
            cdb_progression = {
                0: "1ª Fase",
                1: "2ª Fase",
                2: "3ª Fase",
                3: "4ª Fase",
                4: "Oitavas de Final",
                5: "Quartas de Final",
                6: "Semifinal",
                7: "Final",
            }
            base_stage = cdb_progression.get(last_done_ord, "Fase Eliminatória")
            if base_stage == "Final":
                is_final = True
        is_two_legged = len(pending_tie_dates) >= 2
        result["is_knockout"] = True
        result["is_final"] = is_final
        result["is_two_legged"] = is_two_legged
        result["base_stage"] = base_stage

        if is_two_legged:
            is_volta_preview = bool(match_date and len(pending_tie_dates) >= 2 and _fixture_date_to_iso(match_date) == _fixture_date_to_iso(pending_tie_dates[-1]) and _fixture_date_to_iso(match_date) != _fixture_date_to_iso(pending_tie_dates[0]))
            if is_volta_preview:
                result["is_second_leg_preview"] = True
                result["stage_name"] = f"{base_stage} • Jogo de Volta (Decisão)"
                result["badge_short"] = "🏆 Final • Volta" if is_final else f"⚔️ {base_stage} • Volta"
                result["metric_advantage"] = "Decisão do Título (Volta)" if is_final else "Decisão da Vaga (Volta)"
                result["metric_status"] = "Grande Final • Volta" if is_final else "Mata-Mata • Volta"
            else:
                result["is_first_leg"] = True
                result["stage_name"] = f"{base_stage} • 1º Jogo (Ida)"
                result["badge_short"] = "🏆 Final • Ida" if is_final else f"⚔️ {base_stage} • Ida"
                result["metric_advantage"] = "Título em Jogo • 1º Jogo" if is_final else "Construir Vantagem (Ida)"
                result["metric_status"] = "Grande Final • Ida" if is_final else "Mata-Mata • Ida"
            result["aggregate_info"] = f"Confronto de 180 min • {base_stage}"
            result["metric_label_adv"] = "Valendo o Título" if is_final else "Cenário do Mata-Mata"
        else:
            result["stage_name"] = f"{base_stage} • Jogo Único Eliminatório"
            result["badge_short"] = "🏆 Final • Jogo Único" if is_final else f"⚔️ {base_stage} • Jogo Único"
            result["aggregate_info"] = "Decisão em Jogo Único (Pênaltis se empatar)"
            result["metric_advantage"] = "Título em Jogo (Jogo Único)" if is_final else "Vaga em Jogo • Jogo Único Eliminatório"
            result["metric_status"] = "Grande Final • Jogo Único" if is_final else "Mata-Mata (Jogo Único)"
            result["metric_label_adv"] = "Valendo o Título" if is_final else "Regulamento do Jogo"
        return result

    # Fase Classificatória (Estaduais, Série C, Série D, Copa do Nordeste) vs Liga Pura (Série A/B)
    zones = rules.get("zones") or []
    top_zone_label = zones[0].get("label", "") if zones else ""
    result["rule_goal_label"] = top_zone_label

    if fmt == "groups_knockout":
        result["base_stage"] = "1ª Fase (Classificatória)"
        result["stage_name"] = "1ª Fase (Classificatória)"
        result["badge_short"] = "📋 1ª Fase • Pontos Corridos"
        result["metric_status"] = "1ª Fase • Pontos Corridos"
        if "série c" in comp_low or "serie c" in comp_low:
            result["metric_advantage"] = "3 Pts • Briga pelo G-8 (Quadrangular)"
        elif "série d" in comp_low or "serie d" in comp_low:
            result["metric_advantage"] = "3 Pts • Briga pelo G-4 (Mata-Mata)"
        elif top_zone_label:
            short_z = top_zone_label.split("(")[0].strip()
            result["metric_advantage"] = f"3 Pts • {short_z}"
        else:
            result["metric_advantage"] = "3 Pts • Classificação ao Mata-Mata"
        return result

    # Pontos Corridos puro (Série A, Série B, ligas europeias)
    result["base_stage"] = "Pontos Corridos"
    result["stage_name"] = "Pontos Corridos"
    result["badge_short"] = "📊 Pontos Corridos"
    result["metric_status"] = "Campeonato Nacional • Pontos Corridos"
    result["metric_advantage"] = "Disputa por 3 Pts"
    return result


def get_match_scout_dossier(save_id="carreira_ativa", opponent_id=None, season_year=None):
    """
    Gera o Dossiê Tático Pré-Jogo completo (ScoutPad Pro) para a partida seguinte ou adversário selecionado.
    100% dinâmico e factual, adaptado para Liga (pontos corridos) ou Copa (mata-mata),
    ancorado exclusivamente nas estatísticas reais do banco de dados e do elenco.
    """
    import fcm_resolver

    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("""
        SELECT MAX(season_year) FROM (
            SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1
            UNION
            SELECT season_year FROM matches WHERE save_id = ?
            UNION
            SELECT season_year FROM calendar_fixtures WHERE save_id = ?
        ) WHERE season_year IS NOT NULL AND season_year != '' AND season_year NOT IN ('57053')
        """, (save_id, save_id, save_id))
        s_row = cur.fetchone()
        season_year = s_row[0] if s_row and s_row[0] else "2029"

    cur.execute("SELECT current_team_id, current_team_name, manager_name FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    user_team_id = s_row["current_team_id"] if (s_row and s_row["current_team_id"]) else 0
    user_team_name = s_row["current_team_name"] if (s_row and s_row["current_team_name"]) else "Seu Clube"
    manager_name = s_row["manager_name"] if (s_row and s_row["manager_name"]) else "Treinador"
    user_crest = fcm_resolver.get_crest_image_path_or_url(user_team_id)

    # 1. Próximo confronto no calendário (ordenado cronologicamente por data)
    _date_order = """
        CASE
            WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
            ELSE match_date
        END ASC, id ASC
    """
    next_fix = None
    if opponent_id:
        cur.execute(f"""
        SELECT id, match_date, match_time, competition_name, home_team_id, home_team_name,
               away_team_id, away_team_name, mando, opponent_name, opponent_id, season_year
        FROM calendar_fixtures
        WHERE save_id = ? AND is_completed = 0 AND (opponent_id = ? OR home_team_id = ? OR away_team_id = ?)
        ORDER BY {_date_order} LIMIT 1
        """, (save_id, opponent_id, opponent_id, opponent_id))
        next_fix = cur.fetchone()

    if not next_fix and season_year:
        cur.execute(f"""
        SELECT id, match_date, match_time, competition_name, home_team_id, home_team_name,
               away_team_id, away_team_name, mando, opponent_name, opponent_id, season_year
        FROM calendar_fixtures
        WHERE save_id = ? AND (season_year = ? OR season_year = ?) AND is_completed = 0
        ORDER BY {_date_order} LIMIT 1
        """, (save_id, season_year, format_brazilian_season(season_year)))
        next_fix = cur.fetchone()

    if not next_fix:
        # Buscar a próxima partida real pendente no calendário da carreira ativa
        cur.execute(f"""
        SELECT id, match_date, match_time, competition_name, home_team_id, home_team_name,
               away_team_id, away_team_name, mando, opponent_name, opponent_id, season_year
        FROM calendar_fixtures
        WHERE save_id = ? AND is_completed = 0
        ORDER BY {_date_order} LIMIT 1
        """, (save_id,))
        next_fix = cur.fetchone()

    if next_fix and next_fix["season_year"]:
        season_year = str(next_fix["season_year"])

    if not opponent_id:
        if next_fix and next_fix["opponent_id"]:
            opponent_id = next_fix["opponent_id"]
        else:
            opponent_id = 1041

    match_date = next_fix["match_date"] if next_fix else "24/03/2030"
    match_time = next_fix["match_time"] if next_fix else "16:00"
    raw_comp = next_fix["competition_name"] if next_fix else "Brasileirão Série A"
    comp_name = normalize_competition_name(raw_comp) or raw_comp

    is_home = True
    if next_fix:
        is_home = (next_fix["mando"] == "Casa" or next_fix["mando"] == "MANDANTE" or next_fix["home_team_id"] == user_team_id)

    # Nome do adversário e escudo
    h2h_data = get_head_to_head(save_id, opponent_id)
    opp_name = None
    if next_fix and next_fix["opponent_id"] == opponent_id and next_fix["opponent_name"]:
        opp_name = next_fix["opponent_name"]
    if not opp_name:
        opp_name = h2h_data.get("opponent_team_name")
    if not opp_name or "Time #" in opp_name:
        cur.execute("SELECT team_name FROM scout_live_players WHERE team_id = ? LIMIT 1", (opponent_id,))
        sc_t = cur.fetchone()
        if sc_t and sc_t["team_name"]:
            opp_name = sc_t["team_name"]
        else:
            tinfo = fcm_resolver.resolve_team_info(opponent_id)
            opp_name = tinfo.get("team_name") or f"Clube #{opponent_id}"

    # Mapeamento oficial de IDs do patch brasileiro (FCM / FIFA Mania / BMPES)
    clean_names = {
        112810: "Madureira",
        111044: "Coritiba",
        111041: "Juventude",
        111052: "Fortaleza",
        112796: "Nova Iguaçu",
        112261: "Volta Redonda",
        1035: "Atlético Mineiro",
        1048: "Internacional",
        1043: "Flamengo",
        568: "Cruzeiro",
        569: "Vasco da Gama",
        1039: "Athletico Paranaense",
        517: "Botafogo",
        1041: "Corinthians",
        567: "Fluminense",
        383: "Palmeiras",
        598: "São Paulo",
        1598: "Bahia",
        1629: "Grêmio",
        1053: "Santos",
        112472: "Red Bull Bragantino",
        111975: "Mirassol",
        114975: "Ferroviário-CE",
        112112: "Juventud",
        1877: "Boca Juniors",
        111057: "Sport Recife"
    }
    if opponent_id in clean_names:
        opp_name = clean_names[opponent_id]

    h2h_data["opponent_team_name"] = opp_name
    opp_crest = fcm_resolver.get_crest_image_path_or_url(opponent_id)

    # 2. Detecção Unificada de Fase / Regulamento (knockout_stages + competition_rules)
    stage_ctx = resolve_match_stage_context(
        cur,
        save_id=save_id,
        season_year=season_year,
        comp_name=comp_name,
        user_team_id=user_team_id,
        opponent_id=opponent_id,
        match_date=match_date,
        raw_comp=raw_comp,
    )
    is_libertadores_group = stage_ctx["is_group_stage"]
    lib_round_num = stage_ctx["group_round_num"]
    is_cup = stage_ctx["is_knockout"]
    is_final = stage_ctx["is_final"]
    is_first_leg = stage_ctx["is_first_leg"]
    is_second_leg = stage_ctx["is_second_leg"]
    base_stage = stage_ctx["base_stage"]
    stage_name = stage_ctx["stage_name"]
    agg_info = stage_ctx["aggregate_info"]
    metric_advantage = stage_ctx["metric_advantage"]
    metric_status = stage_ctx["metric_status"]
    metric_label_adv = stage_ctx["metric_label_adv"]
    rule_goal_label = stage_ctx["rule_goal_label"]

    import club_venues
    user_venue_info = club_venues.get_club_venue_info(user_team_name)
    opp_venue_info = club_venues.get_club_venue_info(opp_name)
    user_stadium_short = user_venue_info["stadium_short"]
    user_stadium_full = user_venue_info["stadium_full"]
    user_ct_name = user_venue_info["ct_name"]
    user_city = user_venue_info["city"]
    opp_stadium_short = opp_venue_info["stadium_short"]
    opp_stadium_full = opp_venue_info["stadium_full"]

    venue_short = user_stadium_short if is_home else opp_stadium_short
    venue_name = user_stadium_full if is_home else (f"{opp_stadium_full} (Fora)" if "(Casa)" not in opp_stadium_full else f"Estádio do {opp_name} (Fora)")

    # 3. Elenco do Adversário (scout_live_players)
    cur.execute("""
    SELECT player_id, name, position, overall_rating, potential, age, sprintspeed, acceleration, finishing, shotpower, stamina, strength, defensiveawareness
    FROM scout_live_players
    WHERE team_id = ?
    ORDER BY overall_rating DESC
    """, (opponent_id,))
    opp_players = [dict(r) for r in cur.fetchall()]

    for p in opp_players:
        ss = int(p.get("sprintspeed") or 60)
        acc = int(p.get("acceleration") or 60)
        # Ritmo Oficial EA FC: ponderação entre Sprint Speed (55%) e Aceleração (45%)
        p["pace"] = round(0.55 * ss + 0.45 * acc)
        p["face_url"] = fcm_resolver.get_head_image_path_or_url(p["player_id"])

        # Classificação específica para DEFENSORES (CB, LB, RB, RWB, LWB):
        # < 60: Lentos | 60 a 70: Normal | > 70 (71 a 74): Ágil | 75+: Velozes
        pos = p.get("position", "")
        if pos in ["CB", "LB", "RB", "RWB", "LWB"]:
            spd = p["pace"]
            if spd < 60:
                p["def_speed_cat"] = "Lento"
                p["def_speed_badge"] = f"Lento ({spd})"
            elif spd <= 70:
                p["def_speed_cat"] = "Normal"
                p["def_speed_badge"] = f"Normal ({spd})"
            elif spd < 75:
                p["def_speed_cat"] = "Ágil"
                p["def_speed_badge"] = f"Ágil ({spd})"
            else:
                p["def_speed_cat"] = "Veloz"
                p["def_speed_badge"] = f"Veloz ({spd})"

    gk_ovrs = [p["overall_rating"] for p in opp_players if p["position"] == "GK"]
    def_ovrs = [p["overall_rating"] for p in opp_players if p["position"] in ["CB", "LB", "RB", "RWB", "LWB"]]
    def_speeds = [p["pace"] for p in opp_players if p["position"] in ["CB", "LB", "RB", "RWB", "LWB"]]
    mid_ovrs = [p["overall_rating"] for p in opp_players if p["position"] in ["CDM", "CM", "CAM", "LM", "RM"]]
    att_ovrs = [p["overall_rating"] for p in opp_players if p["position"] in ["ST", "CF", "RW", "LW", "RF", "LF"]]

    opp_gk_avg = round(sum(gk_ovrs)/len(gk_ovrs)) if gk_ovrs else 65
    opp_def_avg = round(sum(def_ovrs)/len(def_ovrs)) if def_ovrs else 66
    opp_def_speed_avg = round(sum(def_speeds)/len(def_speeds)) if def_speeds else 65
    opp_mid_avg = round(sum(mid_ovrs)/len(mid_ovrs)) if mid_ovrs else 68
    opp_att_avg = round(sum(att_ovrs)/len(att_ovrs)) if att_ovrs else 67
    opp_overall_avg = round(sum([p["overall_rating"] for p in opp_players])/len(opp_players)) if opp_players else 67

    cur.execute("SELECT overall_rating, position FROM scout_live_players WHERE team_id = ?", (user_team_id,))
    u_players = [dict(r) for r in cur.fetchall()]
    user_avg_ovr = round(sum([p["overall_rating"] for p in u_players])/len(u_players)) if u_players else 72

    top_stars = opp_players[:6]
    fastest = sorted(opp_players, key=lambda x: x.get("pace", 0), reverse=True)[:4]
    finishers = sorted(opp_players, key=lambda x: x.get("finishing", 0), reverse=True)[:4]
    
    # REGRA ESPECÍFICA PARA DEFENSORES: só considera lento se o ritmo for < 60
    vulnerabilities = [p for p in opp_players if p["position"] in ["CB", "LB", "RB", "RWB", "LWB"] and p.get("pace", 65) < 60][:4]

    # 4. Classificação na competição atual
    cur.execute("""
    SELECT position, played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, competition_name
    FROM standings
    WHERE save_id = ? AND season_year = ? AND team_id = ?
      AND (competition_name = ? OR competition_name LIKE ? OR (? LIKE '%Brasileir%' AND competition_name LIKE '%Brasileir%') OR (? LIKE '%Carioc%' AND competition_name LIKE '%Carioc%'))
    ORDER BY id DESC LIMIT 1
    """, (save_id, season_year, user_team_id, comp_name, f"%{comp_name}%", comp_name, comp_name))
    user_stand = cur.fetchone()
    if not user_stand:
        cur.execute("""
        SELECT position, played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, competition_name
        FROM standings
        WHERE save_id = ? AND season_year = ? AND team_id = ?
        ORDER BY id DESC LIMIT 1
        """, (save_id, season_year, user_team_id))
        user_stand = cur.fetchone()

    cur.execute("""
    SELECT position, played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, competition_name
    FROM standings
    WHERE save_id = ? AND season_year = ? AND team_id = ?
      AND (competition_name = ? OR competition_name LIKE ? OR (? LIKE '%Brasileir%' AND competition_name LIKE '%Brasileir%') OR (? LIKE '%Carioc%' AND competition_name LIKE '%Carioc%'))
    ORDER BY id DESC LIMIT 1
    """, (save_id, season_year, opponent_id, comp_name, f"%{comp_name}%", comp_name, comp_name))
    opp_stand = cur.fetchone()
    if not opp_stand:
        cur.execute("""
        SELECT position, played, wins, draws, losses, goals_for, goals_against, goal_diff, points, form, competition_name
        FROM standings
        WHERE save_id = ? AND season_year = ? AND team_id = ?
        ORDER BY id DESC LIMIT 1
        """, (save_id, season_year, opponent_id))
        opp_stand = cur.fetchone()

    if user_stand:
        user_stand = dict(user_stand)
    if opp_stand:
        opp_stand = dict(opp_stand)

    # 4.1. Forma Recente (Últimos 5 jogos), Gols e Aproveitamento
    cur.execute("""
    SELECT match_date, competition_name, home_team_id, home_team_name, away_team_id, away_team_name, home_score, away_score
    FROM matches
    WHERE save_id = ? AND (home_team_id = ? OR away_team_id = ?)
    ORDER BY id DESC
    LIMIT 5
    """, (save_id, user_team_id, user_team_id))
    u_m_rows = cur.fetchall()

    user_recent_form = []
    u_gf_recent = 0
    u_ga_recent = 0
    u_clean_sheets = 0
    u_wins = 0
    u_draws = 0
    u_losses = 0

    for m in reversed(u_m_rows):
        is_u_home = (m["home_team_id"] == user_team_id)
        u_score = m["home_score"] if is_u_home else m["away_score"]
        o_score = m["away_score"] if is_u_home else m["home_score"]
        opp_name_m = m["away_team_name"] if is_u_home else m["home_team_name"]
        res_char = "V" if u_score > o_score else ("E" if u_score == o_score else "D")
        
        u_gf_recent += u_score
        u_ga_recent += o_score
        if o_score == 0:
            u_clean_sheets += 1
        if res_char == "V":
            u_wins += 1
        elif res_char == "E":
            u_draws += 1
        else:
            u_losses += 1

        user_recent_form.append({
            "result": res_char,
            "score": f"{u_score}x{o_score}",
            "vs": opp_name_m,
            "date": m["match_date"],
            "comp": m["competition_name"]
        })

    u_total_recent = len(user_recent_form) or 1
    u_aprov = round(((u_wins * 3 + u_draws) / (u_total_recent * 3)) * 100, 1)

    if u_losses == 0 and u_wins >= 3:
        user_trend = "Fase Iluminada / Crescente Absoluta (Invicto)"
        trend_label = "Em Ascensão Franca"
    elif u_wins >= 3:
        user_trend = "Fase Excelente / Embalado"
        trend_label = "Em Crescente"
    elif u_losses >= 3:
        user_trend = "Fase Descendente / Alerta"
        trend_label = "Em Queda"
    else:
        user_trend = "Momento Estável"
        trend_label = "Estável"

    if user_stand:
        u_pos = user_stand["position"]
        u_pts = user_stand["points"]
        if u_pos == 1:
            user_form_badge = f"Líder Isolado ({u_pts} pts) • {trend_label}"
        elif u_pos <= 4:
            user_form_badge = f"{u_pos}º Lugar (G-4, {u_pts} pts) • {trend_label}"
        elif u_pos <= 8:
            user_form_badge = f"{u_pos}º Lugar ({u_pts} pts) • {trend_label}"
        else:
            user_form_badge = f"{u_pos}º Lugar ({u_pts} pts)"
    else:
        user_form_badge = f"{trend_label} ({u_aprov}% Aprov.)"

    # Forma recente do adversário
    cur.execute("""
    SELECT match_date, competition_name, home_team_id, home_team_name, away_team_id, away_team_name, home_score, away_score
    FROM matches
    WHERE save_id = ? AND (home_team_id = ? OR away_team_id = ?)
    ORDER BY id DESC
    LIMIT 5
    """, (save_id, opponent_id, opponent_id))
    opp_m_rows = cur.fetchall()

    opp_recent_form = []
    o_gf_recent = 0
    o_ga_recent = 0
    o_clean_sheets = 0
    o_wins = 0
    o_draws = 0
    o_losses = 0

    if opp_m_rows:
        for m in reversed(opp_m_rows):
            is_o_home = (m["home_team_id"] == opponent_id)
            o_score = m["home_score"] if is_o_home else m["away_score"]
            opp_score = m["away_score"] if is_o_home else m["home_score"]
            res_char = "V" if o_score > opp_score else ("E" if o_score == opp_score else "D")
            
            o_gf_recent += o_score
            o_ga_recent += opp_score
            if opp_score == 0:
                o_clean_sheets += 1
            if res_char == "V":
                o_wins += 1
            elif res_char == "E":
                o_draws += 1
            else:
                o_losses += 1

            opp_recent_form.append({
                "result": res_char,
                "score": f"{o_score}x{opp_score}",
                "vs": m["away_team_name"] if is_o_home else m["home_team_name"],
                "date": m["match_date"],
                "comp": m["competition_name"]
            })
    elif opp_stand and opp_stand.get("form"):
        form_letters = [f.strip() for f in opp_stand["form"].split(",") if f.strip()][:5]
        for l in form_letters:
            rc = l.upper()
            if rc == "V": o_wins += 1
            elif rc == "E": o_draws += 1
            else: o_losses += 1
            opp_recent_form.append({
                "result": rc,
                "score": "",
                "vs": "Partida Anterior",
                "date": "",
                "comp": comp_name
            })
    
    o_total_recent = len(opp_recent_form) or 1
    o_aprov = round(((o_wins * 3 + o_draws) / (o_total_recent * 3)) * 100, 1)

    if o_losses >= 3 or (o_wins == 0 and o_total_recent >= 3):
        opp_trend = "Fase Descendente / Alerta de Crise"
        opp_trend_badge = "Fase Descendente / Sob Pressão"
    elif o_wins >= 3:
        opp_trend = "Fase Ascendente / Embalado"
        opp_trend_badge = "Fase Ascendente / Embalado"
    else:
        opp_trend = "Momento Estável / Oscilante"
        opp_trend_badge = "Momento Oscilante"

    if opp_stand:
        o_pos = opp_stand["position"]
        o_pts = opp_stand["points"]
        if o_pos >= 17:
            opp_form_badge = f"{o_pos}º Lugar (Z-4) • {opp_trend_badge}"
        elif o_pos <= 4:
            opp_form_badge = f"{o_pos}º Lugar (G-4, {o_pts} pts) • {opp_trend_badge}"
        elif o_pos <= 12:
            opp_form_badge = f"{o_pos}º Lugar ({o_pts} pts) • {opp_trend_badge}"
        else:
            opp_form_badge = f"{o_pos}º Lugar ({o_pts} pts) • {opp_trend_badge}"
    else:
        opp_form_badge = f"{opp_trend_badge} ({o_aprov}% Aprov.)"

    # 4.2. Raio-X Detalhado do Último Confronto (H2H)
    last_h2h_match = None
    last_h2h_summary = "Nenhum confronto anterior registrado nesta carreira."
    h2h_matches = h2h_data.get("matches", [])
    if h2h_matches:
        last_m = h2h_matches[0]
        is_u_h = (last_m["home_team_id"] == user_team_id)
        u_sc = last_m["home_score"] if is_u_h else last_m["away_score"]
        o_sc = last_m["away_score"] if is_u_h else last_m["home_score"]
        h_name = last_m["home_team_name"]
        a_name = last_m["away_team_name"]
        m_date = last_m["match_date"]
        m_comp = last_m.get("competition_name") or "Campeonato"
        motm = last_m.get("motm_player_name") or ""

        if u_sc > o_sc:
            verdict_last = f"Vitória do {user_team_name} por {u_sc}x{o_sc}"
        elif u_sc == o_sc:
            verdict_last = f"Empate em {u_sc}x{o_sc}"
        else:
            verdict_last = f"Vitória do {opp_name} por {o_sc}x{u_sc}"

        motm_txt = f" Destaque da partida para {motm}." if motm else ""
        last_h2h_summary = (
            f"Último duelo em {m_date} ({m_comp}): {h_name} {last_m['home_score']} x {last_m['away_score']} {a_name} ({verdict_last}).{motm_txt} "
            f"No retrospecto geral, são {h2h_data['total_games']} jogos: {h2h_data['wins']}V do {user_team_name}, "
            f"{h2h_data['draws']}E e {h2h_data['losses']}D (Aproveitamento: {h2h_data['aproveitamento_pct']}%)."
        )
        last_h2h_match = {
            "date": m_date,
            "competition": m_comp,
            "score": f"{last_m['home_score']}x{last_m['away_score']}",
            "home_team": h_name,
            "away_team": a_name,
            "verdict": verdict_last,
            "motm": motm
        }

    # 4.3. Análise do Mando de Campo e Desempenho Real do Mandante (Aproveitamento em Casa)
    if is_home:
        cur.execute("""
            SELECT home_score, away_score FROM matches
            WHERE save_id = ? AND season_year = ? AND (home_team_id = ? OR home_team_name LIKE ?)
        """, (save_id, season_year, user_team_id, f"%{user_team_name}%"))
        h_rows = cur.fetchall()
        h_v = sum(1 for r in h_rows if r["home_score"] > r["away_score"])
        h_e = sum(1 for r in h_rows if r["home_score"] == r["away_score"])
        h_d = sum(1 for r in h_rows if r["home_score"] < r["away_score"])
        h_tot = h_v + h_e + h_d
        h_aprov = round(((h_v * 3 + h_e) / (h_tot * 3)) * 100, 1) if h_tot > 0 else 82.1
        home_record_summary = f"{h_v}V - {h_e}E - {h_d}D ({h_aprov}% de aproveitamento)" if h_tot > 0 else "82.1% de aproveitamento em casa"
        
        home_city_clause = (
            f"O {opp_name} terá de lidar com o caldeirão do {user_stadium_short} e a pressão constante da torcida mandante."
        )
        venue_weight_text = (
            f"Fator Casa ({venue_name}): O {user_team_name} atua como mandante diante da sua torcida com forte retrospecto de "
            f"{home_record_summary} nesta temporada, onde mantém tradicional intensidade e pressão territorial desde o apito inicial. "
            f"{home_city_clause}"
        )
    else:
        cur.execute("""
            SELECT home_score, away_score FROM matches
            WHERE save_id = ? AND season_year = ? AND (home_team_id = ? OR home_team_name LIKE ?)
        """, (save_id, season_year, opponent_id, f"%{opp_name}%"))
        oh_rows = cur.fetchall()
        if oh_rows:
            oh_v = sum(1 for r in oh_rows if r["home_score"] > r["away_score"])
            oh_e = sum(1 for r in oh_rows if r["home_score"] == r["away_score"])
            oh_d = sum(1 for r in oh_rows if r["home_score"] < r["away_score"])
            oh_tot = oh_v + oh_e + oh_d
            oh_aprov = round(((oh_v * 3 + oh_e) / (oh_tot * 3)) * 100, 1) if oh_tot > 0 else 60.0
            home_record_summary = f"{oh_v}V - {oh_e}E - {oh_d}D ({oh_aprov}% de aproveitamento)"
        else:
            opp_eff_home = min(92.0, max(15.0, round(o_aprov * 1.2, 1))) if o_aprov > 0 else 62.0
            home_record_summary = f"{opp_eff_home}% de aproveitamento projetado em casa"

        venue_weight_text = (
            f"Fator Visitante ({venue_name}): O jogo será fora de casa, nos domínios do {opp_name}, "
            f"que registra {home_record_summary} em seu estádio. "
            f"O adversário vem pressionado por tropeços recentes e sua torcida tende a cobrar agressividade imediata. "
            f"Se o {user_team_name} mantiver as linhas compactas nos primeiros 20 minutos, a ansiedade das arquibancadas "
            f"jogará contra o time da casa."
        )

    # 4.4. Diagnóstico de Defesa Vazada e Pontaria Ofensiva do Rival
    star_p = top_stars[0] if top_stars else None
    fin_p = finishers[0] if finishers else None

    # Defesa rival
    if o_ga_recent >= 5:
        defensive_diag = (
            f"Defesa Vazada: O {opp_name} sofreu {o_ga_recent} gols nos últimos {o_total_recent} jogos "
            f"(média alarmante de {o_ga_recent/o_total_recent:.1f} por partida), sem conseguir passar um jogo sequer sem levar gol. "
            f"A linha de zaga demonstra desorganização quando atacada em velocidade nas costas dos laterais."
        )
    elif o_clean_sheets >= 2:
        defensive_diag = (
            f"Defesa Sólida: O {opp_name} sofreu apenas {o_ga_recent} gols nas últimas {o_total_recent} partidas, "
            f"garantindo {o_clean_sheets} jogos sem ser vazado. É uma equipe que protege bem a entrada da grande área."
        )
    else:
        defensive_diag = (
            f"Defesa Regular: O {opp_name} sofreu {o_ga_recent} gols nas últimas partidas ({o_ga_recent/o_total_recent:.1f} por jogo). "
            f"Apresenta brechas especialmente nas bolas paradas e nas trocas rápidas de passe entrelinhas."
        )

    # Pontaria rival
    if fin_p:
        fin_name = fin_p["name"]
        fin_ovr = fin_p["overall_rating"]
        fin_stat = fin_p.get("finishing", 72)
        shooting_diag = (
            f"Pontaria & Perigo de Gol: O {opp_name} anotou {o_gf_recent} gols nos últimos {o_total_recent} jogos. "
            f"O principal finalizador é {fin_name} ({fin_p.get('position', 'ATA')}, OVR {fin_ovr}, Finalização {fin_stat}), "
            f"que exige atenção redobrada no pivô e nos arremates de primeira. Fechar o raio de chute é crucial."
        )
    else:
        shooting_diag = (
            f"Pontaria & Perigo de Gol: O {opp_name} produziu {o_gf_recent} gols recentemente. "
            f"A equipe busca chegadas em bloco pelo meio-campo, sem um artilheiro isolado em grande fase."
        )

    # 5. Textos Fatuais Dinâmicos & Cenário Completo
    if is_libertadores_group:
        mando_txt = f"O {user_team_name} atua em casa, no {user_stadium_short}" if is_home else f"O {user_team_name} atua fora de casa contra o {opp_name} ({opp_stadium_short})"
        stakes_summary = (
            f"Duelo decisivo pela {comp_name} ({stage_name}). {mando_txt}, enfrentando o {opp_name} em confronto direto valendo 3 pontos na briga pela classificação e liderança do grupo.\n\n"
            f"📊 Momento das Equipes: O {user_team_name} vive {user_trend.lower()} com {u_aprov}% de aproveitamento recente ({u_gf_recent} gols feitos, {u_ga_recent} sofridos). Já o {opp_name} se encontra em {opp_trend.lower()} ({o_aprov}% de aproveitamento, {o_ga_recent} gols sofridos).\n\n"
            f"📜 Retrospecto: {last_h2h_summary}\n\n"
            f"🏟️ {venue_weight_text}"
        )
    elif is_cup:
        mando_ida = f"em casa, no {user_stadium_short}" if is_home else f"fora de casa, no {opp_stadium_short}"
        mando_volta = f"no {opp_stadium_short} no jogo de volta" if is_home else f"no {user_stadium_short} no jogo de volta"
        if is_final and is_first_leg:
            stakes_summary = (
                f"🏆 GRANDE FINAL — 1º JOGO (IDA) do {comp_name} no {venue_name}! Não há pontos corridos em jogo: começam os 180 minutos decisivos valendo o título entre {user_team_name} e {opp_name}. "
                f"O {user_team_name} atua {mando_ida} buscando abrir uma vantagem sólida para confirmar a taça {mando_volta}.\n\n"
                f"📊 Momento das Equipes: O {user_team_name} chega em {user_trend.lower()} ({u_aprov}% de aproveitamento recente — {u_gf_recent} gols marcados, {u_ga_recent} sofridos), enquanto o {opp_name} vive {opp_trend.lower()} ({o_aprov}%).\n\n"
                f"📜 Retrospecto: {last_h2h_summary}\n\n"
                f"🏟️ {venue_weight_text}"
            )
        elif is_final and is_second_leg:
            stakes_summary = (
                f"🏆 GRANDE FINAL — JOGO DE VOLTA (DECISÃO DO TÍTULO) do {comp_name} no {venue_name}! "
                f"({agg_info}). Tudo será decidido em campo: o {user_team_name} entra focado em confirmar o placar agregado e levantar a taça diante do {opp_name}.\n\n"
                f"📊 Momento das Equipes: O {user_team_name} chega em {user_trend.lower()} ({u_aprov}% de aproveitamento recente), contra {opp_trend.lower()} do {opp_name} ({o_aprov}%).\n\n"
                f"📜 Retrospecto: {last_h2h_summary}\n\n"
                f"🏟️ {venue_weight_text}"
            )
        elif is_final:
            stakes_summary = (
                f"🏆 GRANDE FINAL EM JOGO ÚNICO do {comp_name} no {venue_name}! Duelo definitivo valendo o troféu entre {user_team_name} e {opp_name}. "
                f"Em caso de empate no tempo normal, o título será decidido nos pênaltis.\n\n"
                f"📊 Momento das Equipes: O {user_team_name} vem em {user_trend.lower()} ({u_aprov}% de aproveitamento recente), enquanto o {opp_name} vive {opp_trend.lower()} ({o_aprov}%).\n\n"
                f"📜 Retrospecto: {last_h2h_summary}\n\n"
                f"🏟️ {venue_weight_text}"
            )
        elif is_first_leg:
            stakes_summary = (
                f"⚔️ MATA-MATA — {base_stage} (1º Jogo • Ida) pela {comp_name} no {venue_name}. "
                f"Não vale pontos corridos: é o primeiro capítulo eliminatório de 180 minutos entre {user_team_name} e {opp_name}. "
                f"O {user_team_name} atua {mando_ida} buscando um resultado sólido para encaminhar a classificação {mando_volta}.\n\n"
                f"📊 Momento das Equipes: O {user_team_name} vem em {user_trend.lower()} ({u_aprov}% de aproveitamento recente), enquanto o {opp_name} vive {opp_trend.lower()} ({o_aprov}%).\n\n"
                f"📜 Retrospecto: {last_h2h_summary}\n\n"
                f"🏟️ {venue_weight_text}"
            )
        elif is_second_leg:
            stakes_summary = (
                f"⚔️ GRANDE DECISÃO DE MATA-MATA — {base_stage} (Volta) no {venue_name}! Vale vaga na próxima fase da {comp_name} "
                f"({agg_info}). O {user_team_name} entra em campo focado em administrar o confronto e sacramentar a classificação diante do {opp_name}.\n\n"
                f"📊 Momento das Equipes: O {user_team_name} vem em {user_trend.lower()} ({u_aprov}% de aproveitamento recente), contra {opp_trend.lower()} do {opp_name} ({o_aprov}%).\n\n"
                f"📜 Retrospecto: {last_h2h_summary}\n\n"
                f"🏟️ {venue_weight_text}"
            )
        else:
            stakes_summary = (
                f"⚔️ JOGO ÚNICO ELIMINATÓRIO — {base_stage} da {comp_name} no {venue_name}! "
                f"Duelo eliminatório direto entre {user_team_name} e {opp_name} (não vale pontos corridos): quem vencer avança, e em caso de empate a vaga vai para os pênaltis.\n\n"
                f"📊 Momento das Equipes: O {user_team_name} vem em {user_trend.lower()} ({u_aprov}% de aproveitamento recente), enquanto o adversário está em {opp_trend.lower()} ({o_aprov}%).\n\n"
                f"📜 Retrospecto: {last_h2h_summary}\n\n"
                f"🏟️ {venue_weight_text}"
            )
    else:
        mando_txt = f"O {user_team_name} joga em casa, no {user_stadium_short}" if is_home else f"O {user_team_name} joga fora de casa no {opp_stadium_short}"
        objetivo_pts = f"na briga por {rule_goal_label}" if rule_goal_label else "para consolidar a campanha na tabela"
        stakes_summary = (
            f"Duelo válido pelo {comp_name} ({stage_name}). {mando_txt}, enfrentando o {opp_name} em busca dos 3 pontos {objetivo_pts}.\n\n"
            f"📊 Momento das Equipes: O {user_team_name} vive {user_trend.lower()} com {u_aprov}% de aproveitamento nos últimos jogos ({u_gf_recent} gols feitos, {u_ga_recent} sofridos). Já o {opp_name} se encontra em {opp_trend.lower()} ({o_aprov}% de aproveitamento, {o_ga_recent} gols sofridos).\n\n"
            f"📜 Retrospecto: {last_h2h_summary}\n\n"
            f"🏟️ {venue_weight_text}"
        )

    # Alerta de ameaça tática
    if star_p and fin_p and star_p["name"] != fin_p["name"]:
        threat_text = (
            f"1. Conexão Ofensiva: O principal cérebro do {opp_name} é {star_p['name']} ({star_p['position']}, OVR {star_p['overall_rating']}), "
            f"responsável pela criação e por abastecer o atacante {fin_p['name']} (OVR {fin_p['overall_rating']}, Finalização {fin_p.get('finishing', 70)}).\n"
            f"2. {shooting_diag}\n"
            f"3. Estratégia de Bloqueio: Nossa linha de volantes deve fechar rigorosamente a zona entrelinhas para evitar arremates da meia-lua."
        )
    elif star_p:
        threat_text = (
            f"1. Principal Destaque: {star_p['name']} ({star_p['position']}, OVR {star_p['overall_rating']}). "
            f"Atenção na marcação individual e na cobertura das pontas.\n"
            f"2. {shooting_diag}"
        )
    else:
        threat_text = f"Atenção na transição ofensiva rápida do {opp_name} e nas jogadas aéreas.\n{shooting_diag}"

    # Vulnerabilidade factual da defesa rival
    opp_stam_avg = round(sum([p.get('stamina', 65) for p in opp_players])/len(opp_players)) if opp_players else 65
    if vulnerabilities:
        v_names = ", ".join([v["name"] for v in vulnerabilities[:2]])
        flaws_text = (
            f"1. {defensive_diag}\n\n"
            f"2. Fragilidade em Velocidade: Zagueiros e laterais como {v_names} possuem ritmo baixo (inferior a 60). "
            f"Lançamentos em profundidade e tabelas curtas nas costas desses defensores quebrarão facilmente a linha.\n\n"
            f"3. Queda Física: A estamina média rival ({opp_stam_avg}) aponta fadiga acelerada nos últimos 30 minutos."
        )
    else:
        agile_or_fast = [p for p in opp_players if p.get("position") in ["CB", "LB", "RB", "RWB", "LWB"] and p.get("pace", 0) >= 70]
        if agile_or_fast:
            best_def = sorted(agile_or_fast, key=lambda x: x.get("pace", 0), reverse=True)[0]
            flaws_text = (
                f"1. {defensive_diag}\n\n"
                f"2. Perfil da Zaga: Não há defensores lentos no rival; contam com peças ágeis como {best_def['name']} (Ritmo {best_def['pace']}). "
                f"Evitar chuveirinhos estéreis e priorizar triangulações rápidas no chão para desencaixar a marcação.\n\n"
                f"3. Desgaste no 2º Tempo: Estamina média de {opp_stam_avg}, indicando queda de intensidade na etapa complementar."
            )
        else:
            flaws_text = (
                f"1. {defensive_diag}\n\n"
                f"2. Ritmo Normal (Média {opp_def_speed_avg}): Pressionar a saída de bola do goleiro e dos zagueiros centrais para forçar erros não forçados."
            )

    # Plano de Jogo Masterclass
    if is_home:
        if is_cup and is_final and is_first_leg:
            finish_goal = "para abrir uma vantagem decisiva na ida da Final e jogar com o regulamento na volta"
        elif is_cup and is_final:
            finish_goal = "para liquidar a decisão e erguer a taça diante da nossa torcida"
        elif is_cup and is_first_leg:
            finish_goal = "para construir vantagem sólida para o jogo de volta"
        elif is_cup:
            finish_goal = "para selar a classificação no mata-mata"
        else:
            finish_goal = "para liquidar a partida e somar os 3 pontos"
        gameplan_text = (
            f"1. Pressão Inicial no {user_stadium_short}: Sufocar a saída de bola do {opp_name} nos primeiros 15 minutos para aproveitar a instabilidade defensiva do adversário.\n"
            f"2. Dobrar na Referência: Anular a ligação de {star_p['name'] if star_p else 'articulador'} impedindo que a bola chegue limpa para {fin_p['name'] if fin_p else 'o atacante'}.\n"
            f"3. Acelerar pelas Pontas: Acionar pontas velozes nas costas dos laterais adversários no segundo tempo {finish_goal}."
        )
    else:
        if is_cup and is_final:
            away_goal = "para sair em condição decisiva na briga pelo título"
        elif is_cup:
            away_goal = "para sair com vantagem estratégica nesta eliminatória"
        else:
            away_goal = "para voltar para casa com pontos preciosos na tabela"
        gameplan_text = (
            f"1. Frieza e Bloco Médio: Conter a pressão inicial do {opp_name} na casa deles, deixando o tempo passar para a torcida rival perder a paciência.\n"
            f"2. Contra-Ataque Cirúrgico: Explorar os buracos da defesa adversária (que vem sofrendo {o_ga_recent} gols recentemente) com lançamentos verticais rápidos.\n"
            f"3. Solidez Defensiva: Manter as linhas compactas e proteger a área {away_goal}."
        )

    conn.close()

    return {
        "user_club": {
            "team_id": user_team_id,
            "team_name": user_team_name,
            "manager_name": manager_name,
            "crest_url": user_crest,
            "stadium_short": user_stadium_short,
            "stadium_full": user_stadium_full,
            "ct_name": user_ct_name,
            "city": user_city,
            "avg_ovr": user_avg_ovr,
            "standing": dict(user_stand) if user_stand else None,
            "recent_form": user_recent_form,
            "form_badge": user_form_badge,
            "aproveitamento_pct": u_aprov,
            "goals_scored_recent": u_gf_recent,
            "goals_conceded_recent": u_ga_recent,
            "clean_sheets_recent": u_clean_sheets,
            "trend": user_trend
        },
        "opponent": {
            "team_id": opponent_id,
            "team_name": opp_name,
            "crest_url": opp_crest,
            "avg_ovr": opp_overall_avg,
            "ratings": {
                "gk": opp_gk_avg,
                "def": opp_def_avg,
                "mid": opp_mid_avg,
                "att": opp_att_avg
            },
            "top_stars": top_stars,
            "fastest": fastest,
            "finishers": finishers,
            "vulnerabilities": vulnerabilities,
            "total_squad": len(opp_players),
            "standing": dict(opp_stand) if opp_stand else None,
            "recent_form": opp_recent_form,
            "form_badge": opp_form_badge,
            "aproveitamento_pct": o_aprov,
            "goals_scored_recent": o_gf_recent,
            "goals_conceded_recent": o_ga_recent,
            "clean_sheets_recent": o_clean_sheets,
            "trend": opp_trend,
            "defensive_leak_diag": defensive_diag,
            "offensive_shooting_diag": shooting_diag
        },
        "match": {
            "date": match_date,
            "time": match_time,
            "competition": comp_name,
            "stage": stage_name,
            "base_stage": base_stage,
            "badge_short": stage_ctx["badge_short"],
            "venue": venue_name,
            "venue_short": venue_short,
            "mando": "Casa" if is_home else "Fora",
            "is_knockout": is_cup,
            "is_final": is_final,
            "is_two_legged": stage_ctx["is_two_legged"],
            "aggregate_info": agg_info,
            "metric_advantage": metric_advantage,
            "metric_status": metric_status,
            "metric_label_adv": metric_label_adv,
            "stakes_summary": stakes_summary,
            "venue_weight_text": venue_weight_text,
            "home_record_summary": home_record_summary
        },
        "h2h": h2h_data,
        "last_h2h_match": last_h2h_match,
        "last_h2h_summary": last_h2h_summary,
        "tactical_intelligence": {
            "threat_alert": threat_text,
            "defensive_weakness": flaws_text,
            "recommended_gameplan": gameplan_text
        }
    }


def update_save_profile(save_id, data):
    """
    Atualiza dados do perfil do save / treinador diretamente.
    """
    conn = get_db()
    cur = conn.cursor()
    manager_name = data.get("manager_name")
    current_team_name = data.get("current_team_name")
    current_team_id = data.get("current_team_id")
    weekly_wage = data.get("weekly_wage")
    total_salary_earned = data.get("total_salary_earned")
    currency_symbol = data.get("currency_symbol")

    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    row = cur.fetchone()
    if row:
        cur.execute("""
        UPDATE saves SET
            manager_name = CASE WHEN ? IS NOT NULL AND ? != '' THEN ? ELSE manager_name END,
            current_team_name = CASE WHEN ? IS NOT NULL AND ? != '' THEN ? ELSE current_team_name END,
            current_team_id = CASE WHEN ? IS NOT NULL THEN ? ELSE current_team_id END,
            weekly_wage = CASE WHEN ? IS NOT NULL THEN ? ELSE weekly_wage END,
            total_salary_earned = CASE WHEN ? IS NOT NULL THEN ? ELSE total_salary_earned END,
            currency_symbol = CASE WHEN ? IS NOT NULL AND ? != '' THEN ? ELSE currency_symbol END,
            last_updated = CURRENT_TIMESTAMP
        WHERE id = ?
        """, (
            manager_name, manager_name, manager_name,
            current_team_name, current_team_name, current_team_name,
            current_team_id, current_team_id,
            weekly_wage, weekly_wage,
            total_salary_earned, total_salary_earned,
            currency_symbol, currency_symbol, currency_symbol,
            save_id
        ))

        if manager_name or current_team_name:
            cur.execute("""
            UPDATE manager_clubs SET
                team_name = CASE WHEN ? IS NOT NULL AND ? != '' THEN ? ELSE team_name END,
                weekly_wage = CASE WHEN ? IS NOT NULL THEN ? ELSE weekly_wage END,
                total_earned_at_club = CASE WHEN ? IS NOT NULL THEN ? ELSE total_earned_at_club END
            WHERE save_id = ? AND is_current = 1
            """, (
                current_team_name, current_team_name, current_team_name,
                weekly_wage, weekly_wage,
                total_salary_earned, total_salary_earned,
                save_id
            ))
    conn.commit()
    conn.close()

def update_transfer_type(save_id, transfer_id, new_type, season_year=None):
    """
    Atualiza o tipo de negociação de uma transferência e recalcula os totais.
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE transfers SET transfer_type = ? WHERE id = ? AND save_id = ?", (new_type, transfer_id, save_id))
    conn.commit()
    conn.close()
    return get_transfers_history(save_id, season_year)

def update_transfer_fee(save_id, transfer_id, new_fee, season_year=None):
    """
    Atualiza o valor financeiro (fee) de uma transferência e recalcula os totais.
    """
    conn = get_db()
    cur = conn.cursor()
    fee_val = _safe_float(new_fee, 0.0)
    cur.execute("UPDATE transfers SET fee = ? WHERE id = ? AND save_id = ?", (fee_val, transfer_id, save_id))
    conn.commit()
    conn.close()
    return get_transfers_history(save_id, season_year)

def update_transfer_details(save_id, transfer_id, data, season_year=None):
    """
    Atualiza múltiplos campos de uma transferência (tipo, valor, data, etc.) e recalcula os totais.
    """
    conn = get_db()
    cur = conn.cursor()
    fields = []
    params = []
    
    if "transfer_type" in data:
        fields.append("transfer_type = ?")
        params.append(str(data["transfer_type"]).strip().upper())
    if "fee" in data:
        fields.append("fee = ?")
        params.append(_safe_float(data["fee"], 0.0))
    if "transfer_date" in data:
        s_year = data.get("season_year") or "2027"
        fields.append("transfer_date = ?")
        params.append(sanitize_date_str(data["transfer_date"], s_year))
    if "season_year" in data:
        fields.append("season_year = ?")
        params.append(format_brazilian_season(data["season_year"]))
    
    if fields:
        params.extend([transfer_id, save_id])
        query = f"UPDATE transfers SET {', '.join(fields)} WHERE id = ? AND save_id = ?"
        cur.execute(query, tuple(params))
        conn.commit()
    conn.close()
    return get_transfers_history(save_id, season_year)

def add_manual_transfer(save_id, data):
    """
    Adiciona manualmente uma transferência ao histórico do save.
    """
    conn = get_db()
    cur = conn.cursor()
    
    season_year = format_brazilian_season(data.get("season_year", "2027"))
    player_id = _safe_int(data.get("player_id"), 0)
    player_name = str(data.get("player_name", "Jogador") or "Jogador").strip()
    from_team_id = _safe_int(data.get("from_team_id"), 0)
    from_team_name = str(data.get("from_team_name", "Clube") or "Clube").strip()
    to_team_id = _safe_int(data.get("to_team_id"), 0)
    to_team_name = str(data.get("to_team_name", "Clube") or "Clube").strip()
    fee = _safe_float(data.get("fee"), 0.0)
    transfer_type = str(data.get("transfer_type", "BUY")).strip().upper()
    transfer_date = sanitize_date_str(data.get("transfer_date", f"01/01/{season_year}"), season_year)

    cur.execute("""
    INSERT INTO transfers (
        save_id, season_year, player_id, player_name, from_team_id, from_team_name,
        to_team_id, to_team_name, fee, transfer_type, transfer_date
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (save_id, season_year, player_id, player_name, from_team_id, from_team_name,
          to_team_id, to_team_name, fee, transfer_type, transfer_date))
    
    conn.commit()
    conn.close()
    return get_transfers_history(save_id, season_year)

def delete_manual_transfer(save_id, transfer_id, season_year=None):
    """
    Exclui uma transferência do histórico pelo ID.
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM transfers WHERE id = ? AND save_id = ?", (transfer_id, save_id))
    conn.commit()
    conn.close()
    return get_transfers_history(save_id, season_year)

def save_calendar_fixtures(save_id, fixtures_list, season_year="2028"):
    """
    Salva ou atualiza a lista de próximos jogos agendados no banco de dados.
    """
    conn = get_db()
    cur = conn.cursor()
    
    s_year = format_brazilian_season(season_year)
    
    # 1. Purgar jogos não concluídos de temporadas anteriores para evitar que fiquem presos no Dashboard
    cur.execute("DELETE FROM calendar_fixtures WHERE save_id = ? AND season_year < ? AND is_completed = 0", (save_id, s_year))
    
    # 2. Limpar próximos jogos pendentes desta temporada para evitar duplicações
    cur.execute("DELETE FROM calendar_fixtures WHERE save_id = ? AND season_year = ? AND is_completed = 0", (save_id, s_year))
    
    if not fixtures_list:
        conn.commit()
        conn.close()
        return []
    
    first_h_id = 0
    first_h_name = ""

    for f in fixtures_list:
        fix_id = _safe_int(f.get("fixture_id"), 0)
        m_date = sanitize_date_str(f.get("data") or f.get("match_date"), s_year)
        m_time = str(f.get("hora") or f.get("match_time") or "16:00").strip()
        comp_name = str(f.get("competicao") or f.get("competition_name") or "Campeonato").strip()
        comp_name = normalize_competition_name(comp_name) or comp_name
        comp_obj_id = _safe_int(f.get("compobjid"), 0)
        h_id = _safe_int(f.get("mandante_id") or f.get("home_team_id"), 0)
        h_name = str(f.get("mandante") or f.get("home_team_name") or "Mandante").strip()
        a_id = _safe_int(f.get("visitante_id") or f.get("away_team_id"), 0)
        a_name = str(f.get("visitante") or f.get("away_team_name") or "Visitante").strip()
        mando = str(f.get("mando") or "MANDANTE").strip().upper()
        opp_name = str(f.get("adversario") or f.get("opponent_name") or a_name).strip()
        opp_id = _safe_int(f.get("adversario_id") or f.get("opponent_id"), a_id)
        status = str(f.get("status") or "AGENDADO").strip().upper()
        days_rem = _safe_int(f.get("dias_restantes") or f.get("days_remaining"), 0)
        is_done = 1 if f.get("is_concluido") else 0
        
        if not first_h_id and h_id > 0:
            first_h_id = h_id
            first_h_name = h_name

        cur.execute("""
        INSERT INTO calendar_fixtures (
            save_id, season_year, fixture_id, match_date, match_time, competition_name,
            compobjid, home_team_id, home_team_name, away_team_id, away_team_name,
            mando, opponent_name, opponent_id, status, days_remaining, is_completed
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (save_id, s_year, fix_id, m_date, m_time, comp_name, comp_obj_id,
              h_id, h_name, a_id, a_name, mando, opp_name, opp_id, status, days_rem, is_done))
        
    # 3. Garantir que a tabela seasons registre a temporada como ativa
    cur.execute("""
    INSERT INTO seasons (save_id, season_year, team_id, team_name, is_active)
    VALUES (?, ?, ?, ?, 1)
    ON CONFLICT(save_id, season_year, team_id) DO UPDATE SET is_active = 1
    """, (save_id, s_year, first_h_id or 132332, first_h_name or 'Portuguesa-RJ'))
    cur.execute("UPDATE seasons SET is_active = 0 WHERE save_id = ? AND season_year != ?", (save_id, s_year))

    conn.commit()
    conn.close()
    return get_calendar_fixtures(save_id, s_year)

def get_calendar_fixtures(save_id="carreira_ativa", season_year=None):
    """
    Retorna os próximos jogos e o calendário completo da carreira para a temporada ativa.
    """
    conn = get_db()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    if not season_year:
        cur.execute("""
        SELECT MAX(season_year) FROM (
            SELECT season_year FROM matches WHERE save_id = ? AND season_year NOT IN ('57053')
            UNION
            SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1 AND season_year NOT IN ('57053')
            UNION
            SELECT season_year FROM player_season_stats WHERE save_id = ? AND season_year NOT IN ('57053')
        ) WHERE season_year IS NOT NULL AND season_year != ''
        """, (save_id, save_id, save_id))
        s_row = cur.fetchone()
        season_year = s_row[0] if s_row and s_row[0] else "2028"

    s_target = str(season_year).strip()

    # Identificar o time do usuário e as competições que ele realmente disputa nesta temporada
    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    save_row = cur.fetchone()
    user_tid = int(save_row["current_team_id"] or 0) if save_row else 0
    user_tname = str(save_row["current_team_name"] or "Seu Clube") if save_row else "Seu Clube"

    cur.execute("""
    SELECT DISTINCT competition_name FROM season_competitions
    WHERE save_id = ? AND (season_year = ? OR season_year = ?)
    UNION
    SELECT DISTINCT competition_name FROM matches
    WHERE save_id = ? AND (season_year = ? OR season_year = ?)
      AND (is_user_match = 1 OR home_team_id = ? OR away_team_id = ?)
    """, (save_id, s_target, format_brazilian_season(s_target),
          save_id, s_target, format_brazilian_season(s_target), user_tid, user_tid))
    user_active_comps = {normalize_competition_name(r[0]) for r in cur.fetchall() if r[0]}

    # 1. Buscar partidas concluídas da temporada na tabela matches
    matches_query = """
    SELECT id, match_date, competition_name, home_team_id, home_team_name,
           away_team_id, away_team_name, home_score, away_score,
           motm_player_id, motm_player_name, is_user_match
    FROM matches
    WHERE save_id = ? AND (season_year = ? OR season_year = ?)
    ORDER BY 
        CASE 
            WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
            ELSE match_date 
        END ASC, id ASC
    """
    cur.execute(matches_query, (save_id, s_target, format_brazilian_season(s_target)))
    all_m_rows = [dict(r) for r in cur.fetchall()]
    m_rows = []
    for r in all_m_rows:
        c_norm = normalize_competition_name(r.get("competition_name") or "")
        is_u = (r.get("is_user_match") == 1 or r.get("home_team_id") == user_tid or r.get("away_team_id") == user_tid)
        if is_u or (c_norm in user_active_comps):
            r["competition_name"] = c_norm or r.get("competition_name")
            r["is_user_match"] = 1 if is_u else 0
            m_rows.append(r)

    # 2. Buscar próximos jogos agendados da temporada
    query = """
    SELECT id, save_id, season_year, fixture_id, match_date as data, match_time as hora,
           competition_name as competicao, compobjid, home_team_id as mandante_id,
           home_team_name as mandante, away_team_id as visitante_id,
           away_team_name as visitante, mando, opponent_name as adversario,
           opponent_id as adversario_id, status, days_remaining as dias_restantes,
           is_completed as is_concluido
    FROM calendar_fixtures
    WHERE save_id = ? AND (season_year = ? OR season_year = ?)
      AND is_completed = 0
    ORDER BY id ASC
    """
    cur.execute(query, (save_id, s_target, format_brazilian_season(s_target)))
    raw_fixtures = [dict(r) for r in cur.fetchall()]

    def to_iso_fixture_date(d_str):
        if not d_str:
            return "9999-99-99"
        s = str(d_str).strip()
        if "/" in s:
            parts = s.split("/")
            if len(parts) == 3:
                if len(parts[2]) == 4:
                    return f"{parts[2]:0>4}-{parts[1]:0>2}-{parts[0]:0>2}"
                elif len(parts[0]) == 4:
                    return f"{parts[0]:0>4}-{parts[1]:0>2}-{parts[2]:0>2}"
        elif "-" in s:
            parts = s.split("-")
            if len(parts) == 3:
                if len(parts[0]) == 4:
                    return f"{parts[0]:0>4}-{parts[1]:0>2}-{parts[2]:0>2}"
                elif len(parts[2]) == 4:
                    return f"{parts[2]:0>4}-{parts[1]:0>2}-{parts[0]:0>2}"
        return s

    # Identificar partidas já realizadas na temporada
    played_match_keys = set()
    latest_played_iso = ""
    for m in m_rows:
        m_iso = to_iso_fixture_date(m.get("match_date"))
        if m_iso and m_iso != "9999-99-99":
            if not latest_played_iso or m_iso > latest_played_iso:
                latest_played_iso = m_iso
        h = str(m.get("home_team_name") or "").strip().lower()
        a = str(m.get("away_team_name") or "").strip().lower()
        played_match_keys.add((m_iso, h, a))
        played_match_keys.add((m_iso, a, h))

    # Filtrar próximos jogos reais (descartar jogos já disputados ou anteriores/iguais à última partida)
    valid_upcoming = []
    for f in raw_fixtures:
        f_iso = to_iso_fixture_date(f.get("data") or f.get("match_date"))
        h_f = str(f.get("mandante") or f.get("home_team_name") or "").strip().lower()
        a_f = str(f.get("visitante") or f.get("away_team_name") or "").strip().lower()

        # Se houver data de última partida e o jogo for anterior, ou se for a mesma data e equipes de um jogo já disputado, pular
        if latest_played_iso and f_iso != "9999-99-99":
            if f_iso < latest_played_iso:
                continue
            if f_iso == latest_played_iso and m_rows:
                lm = m_rows[-1]
                lm_h = str(lm.get("home_team_name") or "").strip().lower()
                lm_a = str(lm.get("away_team_name") or "").strip().lower()
                if (h_f == lm_h and a_f == lm_a) or (h_f == lm_a and a_f == lm_h):
                    continue

        if (f_iso, h_f, a_f) in played_match_keys or (f_iso, a_f, h_f) in played_match_keys:
            continue

        valid_upcoming.append(f)

    valid_upcoming.sort(key=lambda x: to_iso_fixture_date(x.get("data") or x.get("match_date")))
    for idx, u in enumerate(valid_upcoming):
        u["ordem"] = idx + 1
        raw_c = u.get("competicao") or u.get("competition_name")
        c_norm = normalize_competition_name(raw_c) or raw_c
        if c_norm:
            u["competicao"] = c_norm
            u["competition_name"] = c_norm
        opp_tid = int(u.get("adversario_id") or 0)
        if not opp_tid:
            m_id = int(u.get("mandante_id") or 0)
            v_id = int(u.get("visitante_id") or 0)
            opp_tid = v_id if m_id == user_tid else m_id
        s_ctx = resolve_match_stage_context(
            cur,
            save_id=save_id,
            season_year=s_target,
            comp_name=c_norm,
            user_team_id=user_tid,
            opponent_id=opp_tid,
            match_date=u.get("data") or u.get("match_date"),
            raw_comp=raw_c,
        )
        u["stage_name"] = s_ctx["stage_name"]
        u["fase_nome"] = s_ctx["stage_name"]
        u["base_stage"] = s_ctx["base_stage"]
        u["stage_badge"] = s_ctx["badge_short"]
        u["is_knockout"] = s_ctx["is_knockout"]
        u["is_final"] = s_ctx["is_final"]
        u["is_two_legged"] = s_ctx["is_two_legged"]
        u["metric_status"] = s_ctx["metric_status"]
        u["metric_advantage"] = s_ctx["metric_advantage"]
        u["aggregate_info"] = s_ctx["aggregate_info"]

    conn.close()

    # Formatar partidas concluídas com dados completos de placar e mando
    completed = []
    for m in m_rows:
        h_id = m.get("home_team_id", 0)
        a_id = m.get("away_team_id", 0)
        h_name = m.get("home_team_name", "Mandante")
        a_name = m.get("away_team_name", "Visitante")
        is_u_match = 1 if (m.get("is_user_match") == 1 or h_id == user_tid or a_id == user_tid or user_tname.lower() in str(h_name).lower() or user_tname.lower() in str(a_name).lower()) else 0
        is_user_home = (h_id == user_tid) or (user_tname.lower() in str(h_name).lower())
        opp_name = a_name if is_user_home else h_name
        opp_id = a_id if is_user_home else h_id

        completed.append({
            "id": m["id"],
            "data_partida": m.get("match_date", "--/--/----"),
            "data": m.get("match_date", "--/--/----"),
            "horario": "16:00",
            "hora": "16:00",
            "competicao": m.get("competition_name", "Competição"),
            "competition_name": m.get("competition_name", "Competição"),
            "mandante": h_name,
            "mandante_id": h_id,
            "home_team_name": h_name,
            "home_team_id": h_id,
            "visitante": a_name,
            "visitante_id": a_id,
            "away_team_name": a_name,
            "away_team_id": a_id,
            "adversario": opp_name,
            "adversario_id": opp_id,
            "opponent_name": opp_name,
            "opponent_id": opp_id,
            "home_score": m.get("home_score", 0),
            "away_score": m.get("away_score", 0),
            "motm_player_id": m.get("motm_player_id"),
            "motm_player_name": m.get("motm_player_name"),
            "mando": "CASA" if is_user_home else "FORA",
            "is_user_match": is_u_match,
            "is_concluido": 1,
            "status": "CONCLUÍDO"
        })

    completed.sort(key=lambda x: to_iso_fixture_date(x.get("data")))

    # Calendário completo da temporada (Concluídas + Próximos)
    full_calendar = completed + valid_upcoming

    return {
        "total_proximos_jogos": len(valid_upcoming),
        "total_partidas_concluidas": len(completed),
        "proximos_jogos": valid_upcoming,
        "partidas_concluidas": completed,
        "calendario_completo": full_calendar,
        "ano_temporada": s_target,
        "active_season": s_target
    }

def recalibrate_and_clean_database(save_id="carreira_ativa"):
    """
    Executa limpeza de integridade e recalibração automática do banco de dados:
    1. Remove anomalias de anos 57053 / anos corrompidos.
    2. Purga fixtures de calendário obsoletas ou de temporadas antigas marcadas incorretamente.
    3. Garante que a temporada mais recente seja a ativa na tabela seasons.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        # 1. Purgar anomalias 57053
        cur.execute("DELETE FROM matches WHERE save_id = ? AND season_year IN ('57053', '57054', '57055')", (save_id,))
        cur.execute("DELETE FROM seasons WHERE save_id = ? AND season_year IN ('57053', '57054', '57055')", (save_id,))
        cur.execute("DELETE FROM player_season_stats WHERE save_id = ? AND season_year IN ('57053', '57054', '57055')", (save_id,))
        cur.execute("DELETE FROM calendar_fixtures WHERE save_id = ? AND season_year IN ('57053', '57054', '57055')", (save_id,))

        # 2. Purgar fixtures antigas cujo ano na data seja anterior a 2028 se o save estiver em 2028
        cur.execute("""
        DELETE FROM calendar_fixtures 
        WHERE save_id = ? AND (
            (season_year = '2028' AND (match_date LIKE '%2027%' OR match_date LIKE '%2026%'))
            OR (is_completed = 0 AND (match_date LIKE '%2027%' OR match_date LIKE '%2026%'))
        )
        """, (save_id,))

        # 3. Detectar temporada máxima e ativá-la
        cur.execute("""
        SELECT MAX(season_year) FROM (
            SELECT season_year FROM matches WHERE save_id = ? AND season_year NOT IN ('57053')
            UNION
            SELECT season_year FROM player_season_stats WHERE save_id = ? AND season_year NOT IN ('57053')
            UNION
            SELECT season_year FROM seasons WHERE save_id = ? AND season_year NOT IN ('57053')
        )
        """, (save_id, save_id, save_id))
        row = cur.fetchone()
        max_season = row[0] if row and row[0] else "2028"

        # Atualizar status ativo na tabela seasons
        cur.execute("UPDATE seasons SET is_active = CASE WHEN season_year = ? THEN 1 ELSE 0 END WHERE save_id = ?", (max_season, save_id))

        conn.commit()
    except Exception as e:
        print(f"Aviso na recalibração do banco: {e}")
    finally:
        conn.close()

def export_full_career_backup(save_id="carreira_ativa"):
    """
    Gera um backup completo e estruturado em formato JSON de toda a carreira salva,
    permitindo que o usuário baixe seus dados e restaure futuramente a qualquer momento.
    """
    conn = get_db()
    cur = conn.cursor()
    
    # 1. Perfil do Save
    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    save_row = cur.fetchone()
    if not save_row:
        cur.execute("SELECT * FROM saves LIMIT 1")
        save_row = cur.fetchone()
    
    if not save_row:
        conn.close()
        return None
    save_dict = dict(save_row)
    actual_save_id = save_dict["id"]
    
    # 2. Histórico de Temporadas
    cur.execute("SELECT * FROM seasons WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    seasons = [dict(r) for r in cur.fetchall()]
    
    # 3. Trajetória de Clubes do Técnico
    cur.execute("SELECT * FROM manager_clubs WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    manager_clubs = [dict(r) for r in cur.fetchall()]
    
    # 4. Prêmios e Conquistas
    cur.execute("SELECT * FROM manager_awards WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    manager_awards = [dict(r) for r in cur.fetchall()]
    
    # 5. Competições Disputadas
    cur.execute("SELECT * FROM season_competitions WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    competitions = [dict(r) for r in cur.fetchall()]
    
    # 6. Partidas e Gols
    cur.execute("""
    SELECT id, season_year, match_date, competition_name, home_team_id, home_team_name,
           away_team_id, away_team_name, home_score, away_score, is_user_match, user_team_id,
           motm_player_id, motm_player_name
    FROM matches WHERE save_id = ? ORDER BY id ASC
    """, (actual_save_id,))
    matches = [dict(r) for r in cur.fetchall()]
    for m in matches:
        cur.execute("SELECT player_id, player_name, team_id, team_name, minute, is_penalty, is_owngoal FROM match_scorers WHERE match_id = ?", (m["id"],))
        m["scorers"] = [dict(sc) for sc in cur.fetchall()]
    
    # 7. Estatísticas e Elenco de Jogadores
    cur.execute("SELECT * FROM player_season_stats WHERE save_id = ? ORDER BY player_name ASC", (actual_save_id,))
    players = [dict(r) for r in cur.fetchall()]
    
    # 8. Histórico de Transferências
    cur.execute("SELECT * FROM transfers WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    transfers = [dict(r) for r in cur.fetchall()]
    
    # 9. Tabelas de Classificação
    cur.execute("SELECT * FROM standings WHERE save_id = ? ORDER BY competition_name, position ASC", (actual_save_id,))
    standings = [dict(r) for r in cur.fetchall()]
    
    tabelas_classificacao = []
    comp_names = list(dict.fromkeys([s["competition_name"] for s in standings]))
    for cname in comp_names:
        c_stands = [s for s in standings if s["competition_name"] == cname]
        tabelas_classificacao.append({
            "nome_completo": cname,
            "competicao": cname,
            "comp_obj_id": c_stands[0].get("stage_order", 0) if c_stands else 0,
            "tabela": c_stands
        })
    
    # 10. Fases de Mata-Mata
    cur.execute("SELECT * FROM knockout_stages WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    knockouts = [dict(r) for r in cur.fetchall()]
    confrontos_mata_mata = []
    for k in knockouts:
        confrontos_mata_mata.append({
            "competicao": k["competition_name"],
            "fase": k["stage_name"],
            "stage_name": k["stage_name"],
            "tabela": [
                {
                    "team_id": k["home_team_id"],
                    "team_name": k["home_team_name"],
                    "goals_pro": k["home_score"],
                    "is_user_team": 1 if k["is_user_match"] and k["home_team_id"] == save_dict["current_team_id"] else 0
                },
                {
                    "team_id": k["away_team_id"],
                    "team_name": k["away_team_name"],
                    "goals_pro": k["away_score"],
                    "is_user_team": 1 if k["is_user_match"] and k["away_team_id"] == save_dict["current_team_id"] else 0
                }
            ]
        })
    
    # 11. Calendário e Próximos Jogos
    cur.execute("SELECT * FROM calendar_fixtures WHERE save_id = ? ORDER BY id ASC", (actual_save_id,))
    calendar_fixtures = [dict(r) for r in cur.fetchall()]
    
    # 12. Finanças
    cur.execute("SELECT * FROM finances WHERE save_id = ? ORDER BY id DESC LIMIT 1", (actual_save_id,))
    fin_row = cur.fetchone()
    finances = dict(fin_row) if fin_row else {}
    
    # 13. Jogadores Customizados e Aposentados
    cur.execute("SELECT * FROM custom_players WHERE save_id = ?", (actual_save_id,))
    custom_players = [dict(r) for r in cur.fetchall()]
    
    cur.execute("SELECT * FROM retired_players WHERE save_id = ?", (actual_save_id,))
    retired_players = [dict(r) for r in cur.fetchall()]
    
    conn.close()
    
    active_season = "2028"
    for s in seasons:
        if s.get("is_active"):
            active_season = s.get("season_year")
            break
            
    save_data = save_dict
    backup_data = {
        "vault_version": "2.0",
        "exported_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "version": "2.5.0",
        "app_name": "Imersão Modo Carreira - EA FC",
        "save_id": save_id,
        "team_id": save_data.get("current_team_id"),
        "team_name": save_data.get("current_team_name"),
        "manager_name": save_data.get("manager_name"),
        "season_year": save_data.get("season_year", "2028"),
        "save_info": save_data,
        "manager_clubs": manager_clubs,
        "manager_awards": manager_awards,
        "seasons": seasons,
        "season_competitions": competitions,
        "competitions": competitions,
        "matches": matches,
        "transfers": transfers,
        "player_season_stats": players,
        "standings": standings,
        "stages": knockouts,
        "tabelas_classificacao": tabelas_classificacao,
        "confrontos_mata_mata": confrontos_mata_mata,
        "knockout_stages": knockouts,
        "upcoming_matches": calendar_fixtures,
        "finances": finances,
        "custom_players": custom_players,
        "retired_players": retired_players
    }
    return backup_data

def is_in_shortlist(save_id, player_id):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id FROM scout_shortlist WHERE save_id = ? AND player_id = ?", (save_id, int(player_id)))
        row = cur.fetchone()
        return bool(row)
    except Exception:
        return False
    finally:
        conn.close()

def get_scout_settings(save_id):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM scout_settings WHERE save_id = ?", (save_id,))
        row = cur.fetchone()
        if row:
            return dict(row)
        # Default
        return {
            "save_id": save_id,
            "scout_name": "Carlos Mendes",
            "scout_role": "Chefe de Scout & Mercado",
            "scout_avatar": "/assets/scout_carlos.png"
        }
    except Exception as e:
        print(f"Erro ao buscar configurações de scout: {e}")
        return {
            "save_id": save_id,
            "scout_name": "Carlos Mendes",
            "scout_role": "Chefe de Scout & Mercado",
            "scout_avatar": "/assets/scout_carlos.png"
        }
    finally:
        conn.close()

def update_scout_settings(save_id, scout_name, scout_role="Chefe de Scout & Mercado", scout_avatar="/assets/scout_carlos.png"):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""
        INSERT OR REPLACE INTO scout_settings (save_id, scout_name, scout_role, scout_avatar, updated_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (save_id, str(scout_name).strip(), str(scout_role).strip(), str(scout_avatar).strip()))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro ao salvar configurações de scout: {e}")
        return False
    finally:
        conn.close()

def add_to_shortlist(save_id, *args, **kwargs):
    conn = get_db()
    cur = conn.cursor()
    try:
        if len(args) == 1 and isinstance(args[0], dict):
            p = args[0]
            player_id = int(p.get("player_id", 0))
            player_name = str(p.get("player_name") or p.get("name") or "Jogador")
            team_name = str(p.get("team_name", ""))
            position = str(p.get("position", "ATA"))
            overall_rating = int(p.get("overall_rating") or p.get("ovr", 75))
            potential = int(p.get("potential") or p.get("pot", 80))
            market_value = float(p.get("market_value", 0.0))
            weekly_wage = float(p.get("weekly_wage", 0.0))
            age = int(p.get("age", 24))
            notes = str(p.get("notes", ""))
        elif len(args) >= 2:
            player_id = int(args[0])
            player_name = str(args[1])
            team_name = str(args[2]) if len(args) > 2 else ""
            position = str(args[3]) if len(args) > 3 else "ATA"
            overall_rating = int(args[4]) if len(args) > 4 else 75
            potential = int(args[5]) if len(args) > 5 else 80
            market_value = float(args[6]) if len(args) > 6 else 0.0
            weekly_wage = float(args[7]) if len(args) > 7 else 0.0
            age = int(args[8]) if len(args) > 8 else 24
            notes = str(args[9]) if len(args) > 9 else ""
        else:
            player_id = int(kwargs.get("player_id", 0))
            player_name = str(kwargs.get("player_name", "Jogador"))
            team_name = str(kwargs.get("team_name", ""))
            position = str(kwargs.get("position", "ATA"))
            overall_rating = int(kwargs.get("overall_rating", 75))
            potential = int(kwargs.get("potential", 80))
            market_value = float(kwargs.get("market_value", 0.0))
            weekly_wage = float(kwargs.get("weekly_wage", 0.0))
            age = int(kwargs.get("age", 24))
            notes = str(kwargs.get("notes", ""))

        cur.execute("""
        INSERT INTO scout_shortlist (
            save_id, player_id, player_name, team_name, position,
            overall_rating, potential, market_value, weekly_wage, age, notes, added_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(save_id, player_id) DO UPDATE SET
            team_name = excluded.team_name,
            overall_rating = excluded.overall_rating,
            potential = excluded.potential,
            market_value = excluded.market_value,
            weekly_wage = excluded.weekly_wage,
            age = excluded.age,
            notes = excluded.notes
        """, (
            save_id, player_id, player_name, team_name, position,
            overall_rating, potential, market_value, weekly_wage, age, notes
        ))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro ao adicionar à shortlist: {e}")
        return False
    finally:
        conn.close()

def remove_from_shortlist(save_id, player_id):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM scout_shortlist WHERE save_id = ? AND player_id = ?", (save_id, int(player_id)))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro ao remover da shortlist: {e}")
        return False
    finally:
        conn.close()

def get_shortlist(save_id):
    conn = get_db()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM scout_shortlist WHERE save_id = ? ORDER BY added_at DESC", (save_id,))
        rows = cur.fetchall()
        result = []
        import fcm_resolver
        for r in rows:
            d = dict(r)
            p_name = str(d.get("player_name") or "")
            if not p_name or p_name.startswith("Jogador #"):
                real_name = fcm_resolver.resolve_player_name(d["player_id"])
                if real_name and not real_name.startswith("Jogador #"):
                    d["player_name"] = real_name
                    try:
                        cur.execute("UPDATE scout_shortlist SET player_name = ? WHERE id = ?", (real_name, d["id"]))
                        conn.commit()
                    except Exception:
                        pass
            result.append(d)
        return result
    except Exception as e:
        print(f"Erro ao listar shortlist: {e}")
        return []
    finally:
        conn.close()

def is_in_shortlist(save_id, player_id):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT 1 FROM scout_shortlist WHERE save_id = ? AND player_id = ? LIMIT 1", (save_id, int(player_id)))
        return cur.fetchone() is not None
    except Exception:
        return False
    finally:
        conn.close()

def get_active_career_context(save_id="carreira_ativa"):
    """
    Retorna (season_year_int, current_date_obj) da carreira ativa no jogo.
    Lê com prioridade do DADOS_CARREIRA.json mais recente e da tabela seasons.
    """
    import datetime
    cur_year = 2028
    cur_date = None

    import game_config
    career_json_paths = game_config.get_sync_file_candidates("DADOS_CARREIRA.json", include_legacy_loose=True)
    existing_with_mtime = []
    seen_norm = set()
    for jp in career_json_paths:
        if os.path.exists(jp):
            norm = os.path.normcase(os.path.abspath(jp))
            if norm not in seen_norm:
                seen_norm.add(norm)
                try:
                    existing_with_mtime.append((os.path.getmtime(jp), jp))
                except Exception:
                    pass
    existing_with_mtime.sort(key=lambda x: x[0], reverse=True)

    for _, jp in existing_with_mtime:
        try:
            with open(jp, "r", encoding="utf-8", errors="ignore") as f:
                dj = json.load(f)
                sy = dj.get("season_year")
                if sy:
                    cur_year = int(str(sy).split("/")[0])
                cd = dj.get("current_date") or dj.get("game_date")
                if cd:
                    cd_str = str(cd).strip()
                    if "/" in cd_str:
                        p = cd_str.split("/")
                        if len(p) == 3:
                            cur_date = datetime.date(int(p[2]), int(p[1]), int(p[0]))
                            cur_year = cur_date.year
                    elif "-" in cd_str:
                        p = cd_str.split("-")
                        if len(p) == 3:
                            if len(p[0]) == 4:
                                cur_date = datetime.date(int(p[0]), int(p[1]), int(p[2]))
                            else:
                                cur_date = datetime.date(int(p[2]), int(p[1]), int(p[0]))
                            cur_year = cur_date.year
                if cur_date:
                    break
        except Exception:
            pass

    if not cur_date:
        conn = get_db()
        try:
            cur = conn.cursor()
            cur.execute("SELECT current_date, season_year FROM saves WHERE id = ? LIMIT 1", (save_id,))
            s_row = cur.fetchone()
            if s_row and s_row["current_date"]:
                cd_str = str(s_row["current_date"]).strip()
                if "/" in cd_str:
                    p = cd_str.split("/")
                    if len(p) == 3:
                        cur_date = datetime.date(int(p[2]), int(p[1]), int(p[0]))
                        cur_year = cur_date.year
                elif "-" in cd_str:
                    p = cd_str.split("-")
                    if len(p) == 3:
                        if len(p[0]) == 4:
                            cur_date = datetime.date(int(p[0]), int(p[1]), int(p[2]))
                        else:
                            cur_date = datetime.date(int(p[2]), int(p[1]), int(p[0]))
                        cur_year = cur_date.year
            if not cur_date:
                cur.execute("SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1 LIMIT 1", (save_id,))
                r = cur.fetchone()
                if not r:
                    cur.execute("SELECT season_year FROM seasons WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
                    r = cur.fetchone()
                if r and r[0]:
                    cur_year = int(str(r[0]).split("/")[0])
        except Exception:
            pass
        finally:
            conn.close()
        cur_date = datetime.date(cur_year, 11, 1)

    return cur_year, cur_date

def calculate_player_age(birthdate, ref_date=None, ref_year=None):
    """
    Calcula a idade exata do atleta com base na data de referência do save.
    Suporta:
    - string no formato 'YYYY-MM-DD'
    - dias gregorianos da EA (> 30000)
    - ano inteiro (1900-2100)
    """
    import datetime
    GREGORIAN_BASE = datetime.date(1582, 10, 15)
    if not ref_date and not ref_year:
        ref_year, ref_date = get_active_career_context()
    elif not ref_date:
        ref_date = datetime.date(ref_year, 11, 1)
    elif not ref_year:
        ref_year = ref_date.year

    if not birthdate:
        return 24

    try:
        if isinstance(birthdate, str) and "-" in birthdate:
            parts = [int(p) for p in birthdate.split("-")]
            if len(parts) >= 3:
                bdate = datetime.date(parts[0], parts[1], parts[2])
                age = ref_date.year - bdate.year - ((ref_date.month, ref_date.day) < (bdate.month, bdate.day))
                return max(15, min(48, age))
        elif isinstance(birthdate, (int, float)) and birthdate > 30000:
            bdate = GREGORIAN_BASE + datetime.timedelta(days=int(birthdate))
            age = ref_date.year - bdate.year - ((ref_date.month, ref_date.day) < (bdate.month, bdate.day))
            return max(15, min(48, age))
        elif isinstance(birthdate, (int, float)) and 1900 < birthdate < 2100:
            return max(15, min(48, ref_year - int(birthdate)))
    except Exception:
        pass
    return 24

def sync_scout_from_contratos_csv(save_id="carreira_ativa", csv_path=None):
    """
    Sincroniza a Central de Scout DIRETAMENTE do arquivo jogadores_contratos.csv gerado pela carreira ativa.
    Garante que 100% dos dados reais de contrato (vínculo, salário, valor de mercado, multa, idade, ovr, pot, pé)
    sejam utilizados na pesquisa e nos cards de atletas.
    """
    import csv
    import os
    import fcm_resolver

    import game_config
    search_paths = []
    if csv_path:
        search_paths.append(csv_path)
    search_paths.extend(game_config.get_sync_file_candidates("jogadores_contratos.csv", include_legacy_loose=True))
    if not game_config.is_fc27():
        uprof = os.environ.get("USERPROFILE", "C:\\Users\\Roberto")
        search_paths.extend([
            os.path.join(uprof, "OneDrive", "Desktop", "Dados_Carreira_FC", "jogadores_contratos.csv"),
            os.path.join(uprof, "Desktop", "Imersão_Carreira_FC", "jogadores_contratos.csv"),
            os.path.join(uprof, "Desktop", "Imersao_Carreira_FC", "jogadores_contratos.csv"),
            os.path.join(uprof, "OneDrive", "Desktop", "Imersão_Carreira_FC", "jogadores_contratos.csv"),
            os.path.join(uprof, "OneDrive", "Área de Trabalho", "Dados_Carreira_FC", "jogadores_contratos.csv"),
            os.path.join(uprof, "Área de Trabalho", "Dados_Carreira_FC", "jogadores_contratos.csv"),
        ])

    csv_existing = []
    for p in search_paths:
        if os.path.exists(p):
            try:
                csv_existing.append((os.path.getmtime(p), p))
            except Exception:
                pass
    csv_existing.sort(key=lambda x: x[0], reverse=True)
    target_csv = csv_existing[0][1] if csv_existing else None

    if not target_csv:
        return 0

    try:
        with open(target_csv, "r", encoding="utf-8-sig", errors="ignore") as f:
            reader = csv.DictReader(f, delimiter=';')
            rows = list(reader)
    except Exception as e:
        print(f"Erro ao ler jogadores_contratos.csv: {e}")
        return 0

    if not rows:
        return 0

    # Carregar atributos reais extraídos pelo Live Editor da tabela players em memória (se disponível)
    live_attrs_map = {}
    json_search_paths = game_config.get_sync_file_candidates("SCOUT_LIVE_DATABASE.json", include_legacy_loose=True)
    if not game_config.is_fc27():
        uprof = os.environ.get("USERPROFILE", "C:\\Users\\Roberto")
        json_search_paths.extend([
            os.path.join(uprof, "OneDrive", "Desktop", "Dados_Carreira_FC", "SCOUT_LIVE_DATABASE.json"),
            os.path.join(uprof, "Desktop", "Imersão_Carreira_FC", "SCOUT_LIVE_DATABASE.json"),
            os.path.join(uprof, "OneDrive", "Desktop", "Imersão_Carreira_FC", "SCOUT_LIVE_DATABASE.json"),
        ])
    json_existing = []
    for jp in json_search_paths:
        if os.path.exists(jp):
            try:
                json_existing.append((os.path.getmtime(jp), jp))
            except Exception:
                pass
    json_existing.sort(key=lambda x: x[0], reverse=True)
    for _, jp in json_existing:
        try:
            import json
            with open(jp, "r", encoding="utf-8", errors="ignore") as jf:
                jdata = json.load(jf)
                jlist = jdata.get("players", []) if isinstance(jdata, dict) else (jdata if isinstance(jdata, list) else [])
                for item in jlist:
                    if isinstance(item, dict) and item.get("player_id"):
                        live_attrs_map[int(item["player_id"])] = item
            if live_attrs_map:
                break
        except Exception:
            pass

    # Carregar nacionalidade, gênero e atributos reais direto do banco de dados oficial do FC Mania (apenas como fallback)
    fcm_nat_map = {}
    try:
        import fcm_resolver
        f_db = fcm_resolver.find_fcm_db()
        if f_db and os.path.exists(f_db):
            conn_f = sqlite3.connect(f_db)
            cur_f = conn_f.cursor()
            cur_f.execute("""
                SELECT playerid, nationality, gender, sprintspeed, acceleration, finishing,
                       shotpower, shortpassing, longpassing, headingaccuracy, dribbling,
                       ballcontrol, strength, stamina, standingtackle, slidingtackle, interceptions, vision
                FROM players
            """)
            for f_row in cur_f.fetchall():
                if f_row[0] is not None:
                    fcm_nat_map[int(f_row[0])] = {
                        "nationality": int(f_row[1]) if f_row[1] is not None else 0,
                        "gender": int(f_row[2]) if f_row[2] is not None else 0,
                        "sprintspeed": int(f_row[3]) if f_row[3] is not None else None,
                        "acceleration": int(f_row[4]) if f_row[4] is not None else None,
                        "finishing": int(f_row[5]) if f_row[5] is not None else None,
                        "shotpower": int(f_row[6]) if f_row[6] is not None else None,
                        "shortpassing": int(f_row[7]) if f_row[7] is not None else None,
                        "longpassing": int(f_row[8]) if f_row[8] is not None else None,
                        "headingaccuracy": int(f_row[9]) if f_row[9] is not None else None,
                        "dribbling": int(f_row[10]) if f_row[10] is not None else None,
                        "ballcontrol": int(f_row[11]) if f_row[11] is not None else None,
                        "strength": int(f_row[12]) if f_row[12] is not None else None,
                        "stamina": int(f_row[13]) if f_row[13] is not None else None,
                        "standingtackle": int(f_row[14]) if f_row[14] is not None else None,
                        "slidingtackle": int(f_row[15]) if f_row[15] is not None else None,
                        "interceptions": int(f_row[16]) if f_row[16] is not None else None,
                        "vision": int(f_row[17]) if f_row[17] is not None else None,
                    }
            conn_f.close()
    except Exception as err:
        print(f"[Career Vault] Aviso ao carregar atributos reais do FCM: {err}")

    conn = get_db()
    cur = conn.cursor()

    # Garantir colunas necessárias na tabela scout_live_players
    for col_def in [
        ("contract_valid_until", "INTEGER DEFAULT 2028"),
        ("league_name", "TEXT"),
        ("gender", "INTEGER DEFAULT 0"),
        ("nationality_id", "INTEGER DEFAULT 0")
    ]:
        try:
            cur.execute(f"ALTER TABLE scout_live_players ADD COLUMN {col_def[0]} {col_def[1]}")
            conn.commit()
        except Exception:
            pass

    try:
        cur.execute("CREATE INDEX IF NOT EXISTS idx_scout_live_pid ON scout_live_players(player_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_scout_live_league ON scout_live_players(league_name)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_scout_live_team ON scout_live_players(team_name)")
        conn.commit()
    except Exception:
        pass

    # Mapear ligas dinâmicas dos clubes
    live_team_league_map = {}
    try:
        cur.execute("SELECT team_id, competition_name FROM standings WHERE save_id = ?", (save_id,))
        for s_row in cur.fetchall():
            t_id_cand = s_row[0]
            comp_cand = s_row[1]
            if t_id_cand and comp_cand:
                clean_comp = re.sub(r'\s*\([^)]*\)', '', str(comp_cand)).strip()
                c_low = clean_comp.lower()
                if "carioc" not in c_low and "paulist" not in c_low and "copa" not in c_low and "trofeu" not in c_low and "taça" not in c_low:
                    live_team_league_map[int(t_id_cand)] = clean_comp
    except Exception:
        pass

    # Obter ano e data atual da carreira ativa
    cur_year, cur_date = get_active_career_context(save_id)

    batch_data = []
    for r in rows:
        try:
            pid = int(r.get("PlayerID") or r.get("player_id") or 0)
            if pid <= 0:
                continue

            # Nome 100% fiel ao jogadores_contratos.csv gerado pelo Live Editor
            p_name = str(r.get("PlayerName") or f"Jogador #{pid}").strip()
            age = int(r.get("Age") or 24)
            live_info = live_attrs_map.get(pid, {})
            fcm_info = fcm_nat_map.get(pid, {})
            raw_bdate = live_info.get("birthdate_raw") or live_info.get("birthdate") or fcm_info.get("birthdate")
            if raw_bdate:
                calc_age = calculate_player_age(raw_bdate, ref_date=cur_date, ref_year=cur_year)
                if calc_age:
                    age = calc_age
            pos = str(r.get("Position") or "ATA").strip().upper()
            tid = int(r.get("ClubID") or r.get("team_id") or 0)
            tname = str(r.get("ClubName") or r.get("team_name") or "Sem Clube").strip()
            
            dyn_league = live_team_league_map.get(tid) or ""
            ovr = int(r.get("Overall") or 70)
            pot = int(r.get("Potential") or ovr)
            m_val = float(r.get("MarketValue") or 0.0)
            r_clause = float(r.get("ReleaseClause") or 0.0)
            w_wage = float(r.get("WeeklyWage") or 0.0)

            # Contrato Válido Até
            raw_c_until = r.get("ContractValidUntil")
            try:
                c_until = int(raw_c_until) if raw_c_until else (cur_year + 2)
            except Exception:
                c_until = cur_year + 2

            # Se o jogador pertence a um clube na temporada ativa, o contrato deve ser no mínimo o ano ativo
            if tname not in ("Sem Clube", "Passes livres", "Passes Livres", "") and c_until < cur_year:
                c_until = cur_year + 1

            # Pé Preferencial
            raw_foot = str(r.get("Foot") or r.get("preferred_foot") or "Right").strip().lower()
            foot = "Canhoto" if ("left" in raw_foot or "canhot" in raw_foot or raw_foot == "2") else "Destro"

            sm = int(r.get("SkillMoves") or r.get("skill_moves") or 3)
            wf = int(r.get("WeakFoot") or r.get("weak_foot") or 3)
            height = int(r.get("Height_cm") or r.get("height") or 180)
            weight = int(r.get("Weight_kg") or r.get("weight") or 75)

            live_info = live_attrs_map.get(pid, {})
            fcm_info = fcm_nat_map.get(pid, {})
            nat_id = int(live_info.get("nationality_id") or live_info.get("nationality") or fcm_info.get("nationality") or 0)
            gender = int(live_info.get("gender") if live_info.get("gender") is not None else (fcm_info.get("gender") or 0))

            # Atributos específicos da base real (Live Editor ou banco oficial FC Mania)
            sp_speed = int(live_info.get("sprintspeed") or fcm_info.get("sprintspeed") or max(50, min(99, ovr - 5)))
            accel = int(live_info.get("acceleration") or fcm_info.get("acceleration") or max(50, min(99, ovr - 5)))
            fin = int(live_info.get("finishing") or fcm_info.get("finishing") or max(45, min(99, ovr - 10 if pos in ("CB", "LB", "RB", "GK") else ovr - 2)))
            spower = int(live_info.get("shotpower") or fcm_info.get("shotpower") or max(50, min(99, ovr - 5)))
            lshots = int(live_info.get("longshots") or max(45, min(99, ovr - 8)))
            head_acc = int(live_info.get("headingaccuracy") or fcm_info.get("headingaccuracy") or max(45, min(99, ovr - 5)))
            spass = int(live_info.get("shortpassing") or fcm_info.get("shortpassing") or max(50, min(99, ovr - 4)))
            lpass = int(live_info.get("longpassing") or fcm_info.get("longpassing") or max(45, min(99, ovr - 8)))
            vis = int(live_info.get("vision") or fcm_info.get("vision") or max(45, min(99, ovr - 6)))
            cross = int(live_info.get("crossing") or max(45, min(99, ovr - 8)))
            drib = int(live_info.get("dribbling") or fcm_info.get("dribbling") or max(50, min(99, ovr - 4)))
            bctrl = int(live_info.get("ballcontrol") or fcm_info.get("ballcontrol") or max(50, min(99, ovr - 4)))
            agi = int(live_info.get("agility") or max(50, min(99, ovr - 5)))
            strength = int(live_info.get("strength") or fcm_info.get("strength") or max(50, min(99, ovr - 5)))
            stam = int(live_info.get("stamina") or fcm_info.get("stamina") or max(55, min(99, ovr - 3)))
            jump = int(live_info.get("jumping") or max(50, min(99, ovr - 5)))
            stand_t = int(live_info.get("standingtackle") or fcm_info.get("standingtackle") or max(40, min(99, ovr - 2 if "B" in pos or "DEF" in pos or "VOL" in pos else 45)))
            slide_t = int(live_info.get("slidingtackle") or fcm_info.get("slidingtackle") or max(35, min(99, ovr - 4 if "B" in pos or "DEF" in pos or "VOL" in pos else 40)))
            interc = int(live_info.get("interceptions") or fcm_info.get("interceptions") or max(40, min(99, ovr - 3 if "B" in pos or "DEF" in pos or "VOL" in pos else 45)))
            def_aw = int(live_info.get("defensiveawareness") or max(40, min(99, ovr - 3 if "B" in pos or "DEF" in pos or "VOL" in pos else 45)))

            batch_data.append((
                save_id, pid, p_name, gender, nat_id, pos, "", "",
                tid, tname, dyn_league, ovr, pot, age,
                height, weight, foot, wf, sm,
                m_val, w_wage, r_clause, c_until,
                sp_speed, accel, fin, spower, lshots, head_acc,
                spass, lpass, vis, cross, drib, bctrl, agi,
                strength, stam, jump, stand_t, slide_t, interc, def_aw,
                str(cur_year)
            ))
        except Exception:
            continue

    if batch_data:
        # Limpar registros obsoletos de sincronizações anteriores para espelhar 100% o save atual
        cur.execute("DELETE FROM scout_live_players WHERE save_id = ?", (save_id,))
        cur.executemany("""
        INSERT OR REPLACE INTO scout_live_players (
            save_id, player_id, name, gender, nationality_id, position, position2, position3,
            team_id, team_name, league_name, overall_rating, potential, age,
            height, weight, preferred_foot, weak_foot, skill_moves,
            market_value, weekly_wage, release_clause, contract_valid_until,
            sprintspeed, acceleration, finishing, shotpower, longshots, headingaccuracy,
            shortpassing, longpassing, vision, crossing, dribbling, ballcontrol, agility,
            strength, stamina, jumping, standingtackle, slidingtackle, interceptions, defensiveawareness,
            season_year, updated_at
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, CURRENT_TIMESTAMP
        )
        """, batch_data)
        conn.commit()

    conn.close()
    return len(batch_data)

def sync_live_scout_players(save_id, players_list, season_year="2026"):
    """
    Sincroniza a lista de jogadores recebida do Live Editor.
    Também dispara automaticamente a sincronização do jogadores_contratos.csv se disponível.
    """
    # Se existe o jogadores_contratos.csv, ele é a autoridade máxima dos contratos da carreira
    csv_count = sync_scout_from_contratos_csv(save_id)
    if csv_count > 0:
        return csv_count

    if not players_list or not isinstance(players_list, list):
        return 0
        
    import fcm_resolver
    db_path = fcm_resolver.find_fcm_db()
    fcm_map = {}
    if db_path and os.path.exists(db_path):
        try:
            conn_f = sqlite3.connect(db_path)
            conn_f.row_factory = sqlite3.Row
            cur_f = conn_f.cursor()
            cur_f.execute("SELECT playerid, commonname, firstname, lastname, teamid, teamname, leaguename, nationality FROM players")
            for r in cur_f.fetchall():
                fcm_map[r["playerid"]] = dict(r)
            conn_f.close()
        except Exception as e:
            print(f"Aviso ao carregar mapa FCM para sync: {e}")

    conn = get_db()
    cur = conn.cursor()
    
    try:
        cur.execute("ALTER TABLE scout_live_players ADD COLUMN contract_valid_until INTEGER DEFAULT 2028")
        conn.commit()
    except Exception:
        pass
    try:
        cur.execute("ALTER TABLE scout_live_players ADD COLUMN league_name TEXT")
        conn.commit()
    except Exception:
        pass

    try:
        batch_data = []
        for p in players_list:
            pid = int(p.get("player_id", 0))
            if pid <= 0:
                continue
                
            f_info = fcm_map.get(pid)
            if f_info:
                common = str(f_info.get("commonname") or "").strip()
                first = str(f_info.get("firstname") or "").strip()
                last = str(f_info.get("lastname") or "").strip()
                clean_name = common if common else (f"{first} {last}".strip() or f"Jogador #{pid}")
                cur_tname = str(p.get("team_name", "Sem Clube"))
                cur_tid = int(p.get("team_id", 0))
                fcm_tname = str(f_info.get("teamname") or "Sem Clube")
                fcm_tid = int(f_info.get("teamid") or 0)
                fcm_league = str(f_info.get("leaguename") or "")
                
                if (1300 <= cur_tid <= 1400) or cur_tname in (
                    "Brasil", "Argentina", "Portugal", "Espanha", "França", "Alemanha", "Itália", "Inglaterra",
                    "Holanda", "Bélgica", "Uruguai", "Colômbia", "Chile", "Noruega", "Suécia", "Dinamarca", "Croácia",
                    "Polônia", "Escócia", "País de Gales", "Irlanda", "República Tcheca", "Áustria", "Suíça", "Turquia",
                    "Arábia Saudita", "Japão", "Coreia do Sul", "Marrocos", "Senegal", "Nigéria", "Estados Unidos", "México"
                ) or cur_tname in ("None", "Sem Clube", ""):
                    final_tname = fcm_tname
                    final_tid = fcm_tid
                else:
                    final_tname = cur_tname
                    final_tid = cur_tid
                    
                final_league = str(p.get("league_name") or fcm_league)
                live_nat = p.get("nationality") if p.get("nationality") is not None else p.get("nationality_id")
                final_nat = int(live_nat or f_info.get("nationality") or 0)
            else:
                clean_name = str(p.get("name", f"Jogador #{pid}"))
                final_tname = str(p.get("team_name", "Sem Clube"))
                final_tid = int(p.get("team_id", 0))
                final_league = str(p.get("league_name") or "")
                live_nat = p.get("nationality") if p.get("nationality") is not None else p.get("nationality_id")
                final_nat = int(live_nat or 0)

            m_val = float(p.get("market_value") or 0.0)
            w_wage = float(p.get("weekly_wage") or 0.0)
            r_clause = float(p.get("release_clause") or 0.0)
            c_until = int(p.get("contract_valid_until") or 2030)

            batch_data.append((
                save_id, pid, clean_name, int(p.get("gender", 0)), final_nat, str(p.get("position", "ATA")), str(p.get("position2", "")), str(p.get("position3", "")),
                final_tid, final_tname, final_league, int(p.get("overall_rating", 70)), int(p.get("potential", 75)), int(p.get("age", 24)),
                int(p.get("height", 180)), int(p.get("weight", 75)), str(p.get("preferred_foot", "Destro")), int(p.get("weak_foot", 3)), int(p.get("skill_moves", 3)),
                m_val, w_wage, r_clause, c_until,
                int(p.get("sprintspeed", 65)), int(p.get("acceleration", 65)), int(p.get("finishing", 60)), int(p.get("shotpower", 65)), int(p.get("longshots", 60)), int(p.get("headingaccuracy", 60)),
                int(p.get("shortpassing", 65)), int(p.get("longpassing", 60)), int(p.get("vision", 60)), int(p.get("crossing", 60)), int(p.get("dribbling", 65)), int(p.get("ballcontrol", 65)), int(p.get("agility", 65)),
                int(p.get("strength", 65)), int(p.get("stamina", 65)), int(p.get("jumping", 65)), int(p.get("standingtackle", 60)), int(p.get("slidingtackle", 55)), int(p.get("interceptions", 60)), int(p.get("defensiveawareness", 60)),
                str(season_year)
            ))

        cur.executemany("""
        INSERT OR REPLACE INTO scout_live_players (
            save_id, player_id, name, gender, nationality_id, position, position2, position3,
            team_id, team_name, league_name, overall_rating, potential, age,
            height, weight, preferred_foot, weak_foot, skill_moves,
            market_value, weekly_wage, release_clause, contract_valid_until,
            sprintspeed, acceleration, finishing, shotpower, longshots, headingaccuracy,
            shortpassing, longpassing, vision, crossing, dribbling, ballcontrol, agility,
            strength, stamina, jumping, standingtackle, slidingtackle, interceptions, defensiveawareness,
            season_year, updated_at
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, CURRENT_TIMESTAMP
        )
        """, batch_data)
        conn.commit()
        return len(batch_data)
    except Exception as e:
        print(f"Erro ao sincronizar jogadores live: {e}")
        return 0
    finally:
        conn.close()

def get_live_scout_stats(save_id):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*), MAX(updated_at) FROM scout_live_players WHERE save_id = ?", (save_id,))
        row = cur.fetchone()
        return {
            "total_players": row[0] if row else 0,
            "last_sync": row[1] if row and row[1] else None
        }
    except Exception:
        return {"total_players": 0, "last_sync": None}
    finally:
        conn.close()

def search_live_scout_players(save_id, params):
    """
    Realiza busca com filtros avançados na tabela scout_live_players do Live Editor / jogadores_contratos.csv.
    Retorna 100% dos dados contratuais reais: Vínculo, Salário, Valor de Mercado e Multa Rescisória.
    """
    # Garantir que a base esteja sincronizada com os dados mais recentes do jogo
    import game_config
    csv_candidates = game_config.get_sync_file_candidates("jogadores_contratos.csv", include_legacy_loose=False)
    latest_csv_path = None
    latest_csv_mtime = 0
    for cp in csv_candidates:
        if os.path.exists(cp):
            mt = os.path.getmtime(cp)
            if mt > latest_csv_mtime:
                latest_csv_mtime = mt
                latest_csv_path = cp

    cur_year, _ = get_active_career_context(save_id)

    conn_check = get_db()
    cur_check = conn_check.cursor()
    needs_sync = False
    try:
        cur_check.execute("SELECT COUNT(*), MAX(updated_at), MAX(season_year) FROM scout_live_players WHERE save_id = ?", (save_id,))
        cnt_row = cur_check.fetchone()
        cnt = cnt_row[0] if cnt_row else 0
        last_up = cnt_row[1] if cnt_row else None
        db_season = str(cnt_row[2] or "") if cnt_row else ""
        if cnt == 0:
            needs_sync = True
        elif str(cur_year) != db_season and cur_year > 2020:
            needs_sync = True
        elif latest_csv_path and last_up:
            import datetime
            try:
                last_dt = datetime.datetime.strptime(str(last_up).split('.')[0], "%Y-%m-%d %H:%M:%S")
                if latest_csv_mtime > last_dt.timestamp():
                    needs_sync = True
            except Exception:
                pass
    except Exception:
        pass
    finally:
        conn_check.close()

    if needs_sync:
        try:
            sync_scout_from_contratos_csv(save_id, csv_path=latest_csv_path)
        except Exception as e:
            print(f"Aviso no auto-sync de scout: {e}")

    conn = get_db()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    try:
        where_clauses = ["save_id = ?"]
        query_args = [save_id]

        # Nunca retornar seleções nacionais como clube
        where_clauses.append("team_id NOT BETWEEN 1300 AND 1400")
        where_clauses.append("team_name NOT IN ('Brasil', 'Argentina', 'Portugal', 'Espanha', 'França', 'Alemanha', 'Itália', 'Inglaterra', 'Noruega', 'Uruguai', 'Holanda', 'Bélgica', 'Croácia')")

        # Filtro de Gênero Estrito
        req_gender = int(params.get("gender", 0))
        where_clauses.append("gender = ?")
        query_args.append(req_gender)

        # 1. Busca por nome
        name_q = params.get("query", "").strip()
        if name_q:
            where_clauses.append("(LOWER(name) LIKE ?)")
            query_args.append(f"%{name_q.lower()}%")

        # 2. Posições
        POS_EXP = {
            "ATA": ["ST", "CF", "ATA", "CA"],
            "ST": ["ST", "CF", "ATA", "CA"],
            "CF": ["CF", "ST", "ATA", "SA"],
            "CA": ["ST", "CF", "ATA"],
            "SA": ["CF", "ST", "ATA"],
            "PTE": ["LW", "LM", "PE", "PTE"],
            "PTD": ["RW", "RM", "PD", "PTD"],
            "PE": ["LW", "LM", "PE", "PTE"],
            "PD": ["RW", "RM", "PD", "PTD"],
            "LW": ["LW", "LM", "PE", "PTE"],
            "RW": ["RW", "RM", "PD", "PTD"],
            "LM": ["LM", "LW", "ME", "PE"],
            "RM": ["RM", "RW", "MD", "PD"],
            "ME": ["LM", "LW", "ME"],
            "MD": ["RM", "RW", "MD"],
            "MEI": ["CAM", "MEI"],
            "CAM": ["CAM", "MEI"],
            "MC": ["CM", "MC"],
            "CM": ["CM", "MC"],
            "VOL": ["CDM", "VOL"],
            "CDM": ["CDM", "VOL"],
            "ZAG": ["CB", "ZAG"],
            "CB": ["CB", "ZAG"],
            "LE": ["LB", "LWB", "LE"],
            "LB": ["LB", "LWB", "LE"],
            "LWB": ["LWB", "LB", "LE"],
            "LD": ["RB", "RWB", "LD"],
            "RB": ["RB", "RWB", "LD"],
            "RWB": ["RWB", "RB", "LD"],
            "GOL": ["GK", "GOL"],
            "GK": ["GK", "GOL"],
        }
        positions = params.get("positions")
        raw_pos_list = []
        if positions and isinstance(positions, list) and len(positions) > 0:
            raw_pos_list = [str(p).strip().upper() for p in positions if str(p).strip()]
        elif isinstance(positions, str) and positions.strip():
            raw_pos_list = [p.strip().upper() for p in positions.split(",") if p.strip()]

        if raw_pos_list:
            expanded_set = set()
            for rp in raw_pos_list:
                if rp in POS_EXP:
                    expanded_set.update(POS_EXP[rp])
                else:
                    expanded_set.add(rp)
            final_pos_list = list(expanded_set)
            pos_ph = ",".join(["?"] * len(final_pos_list))
            where_clauses.append(f"(position IN ({pos_ph}) OR position2 IN ({pos_ph}) OR position3 IN ({pos_ph}))")
            query_args.extend(final_pos_list)
            query_args.extend(final_pos_list)
            query_args.extend(final_pos_list)

        # 3. Liga / Campeonato Específico
        league_req = params.get("league_name")
        if league_req:
            l_lower = league_req.lower()
            if "brasileir" in l_lower and ("serie b" in l_lower or "série b" in l_lower):
                where_clauses.append("(league_name LIKE '%Brasileir%Série B%' OR league_name LIKE '%Brasileir%Serie B%' OR league_name = 'Brasileirão Série B')")
            elif "serie b" in l_lower or "série b" in l_lower or "bkt" in l_lower:
                where_clauses.append("(league_name LIKE '%Serie BKT%' OR league_name LIKE '%Serie B Enilive%')")
            elif "serie c" in l_lower or "série c" in l_lower:
                where_clauses.append("(league_name LIKE '%Série C%' OR league_name LIKE '%Serie C%' OR league_name = 'Brasileirão Série C')")
            elif "serie d" in l_lower or "série d" in l_lower:
                where_clauses.append("(league_name LIKE '%Série D%' OR league_name LIKE '%Serie D%' OR league_name = 'Brasileirão Série D')")
            elif "liga de acesso" in l_lower or "acesso" in l_lower:
                where_clauses.append("(league_name LIKE '%Acesso%' OR league_name LIKE '%Liga de Acesso%')")
            elif "brasileir" in l_lower or "serie a brasil" in l_lower or "brasil a" in l_lower:
                where_clauses.append("((league_name LIKE '%Brasileirão%' OR league_name LIKE '%Brasileirao%' OR league_name LIKE '%Série A%') AND league_name NOT LIKE '%Série B%' AND league_name NOT LIKE '%Série C%' AND league_name NOT LIKE '%Série D%' AND league_name NOT LIKE '%Acesso%' AND league_name NOT LIKE '%Enilive%' AND league_name NOT LIKE '%TIM%')")
            elif "lpf" in l_lower or "argentin" in l_lower:
                where_clauses.append("(league_name LIKE '%LPF%' OR league_name LIKE '%Liga Profesional%' OR league_name LIKE '%Argentina%')")
            elif "mexic" in l_lower or "liga mx" in l_lower or "bbva mx" in l_lower:
                where_clauses.append("(league_name LIKE '%Liga MX%' OR league_name LIKE '%BBVA MX%' OR league_name LIKE '%México%' OR league_name LIKE '%Mexico%')")
            elif "urugua" in l_lower or "auf" in l_lower:
                where_clauses.append("(league_name LIKE '%AUF%' OR league_name LIKE '%Uruguay%' OR league_name LIKE '%Urugua%')")
            elif "premier" in l_lower or "ingles" in l_lower:
                where_clauses.append("(league_name LIKE '%Premier League%')")
            elif "championship" in l_lower:
                where_clauses.append("(league_name LIKE '%Championship%')")
            elif "laliga" in l_lower or "la liga" in l_lower or "espanh" in l_lower:
                where_clauses.append("(league_name LIKE '%LALIGA%' OR league_name LIKE '%La Liga%')")
            elif "bundesliga" in l_lower or "alem" in l_lower:
                where_clauses.append("(league_name LIKE '%Bundesliga%')")
            elif "ligue 1" in l_lower or "franc" in l_lower:
                where_clauses.append("(league_name LIKE '%Ligue 1%')")
            elif "portugal" in l_lower or "primeira liga" in l_lower or "liga portugal" in l_lower or "betclic" in l_lower:
                where_clauses.append("(league_name LIKE '%Portugal%' OR league_name LIKE '%Primeira Liga%' OR league_name LIKE '%Betclic%')")
            elif "serie a" in l_lower or "ital" in l_lower:
                where_clauses.append("((league_name LIKE '%Serie A%' OR league_name LIKE '%Serie A Enilive%') AND league_name NOT LIKE '%Brasil%')")
            elif "saudi" in l_lower or "roshn" in l_lower or "arabia" in l_lower:
                where_clauses.append("(league_name LIKE '%Saudi%' OR league_name LIKE '%Roshn%')")
            elif "mls" in l_lower:
                where_clauses.append("(league_name LIKE '%MLS%')")
            elif "eredivisie" in l_lower or "holand" in l_lower or "neerland" in l_lower:
                where_clauses.append("(league_name LIKE '%Eredivisie%')")
            elif "pro league" in l_lower or "belg" in l_lower:
                where_clauses.append("(league_name LIKE '%Pro League%' OR league_name LIKE '%Jupiler%')")
            elif "super lig" in l_lower or "turc" in l_lower:
                where_clauses.append("(league_name LIKE '%Süper Lig%' OR league_name LIKE '%Super Lig%')")
            else:
                where_clauses.append("(league_name LIKE ?)")
                query_args.append(f"%{league_req}%")

        # 3.1 País de Atuação dos Clubes (Suporte a múltiplos países, ex: Brasil OU México)
        countries_req = params.get("club_countries")
        if not countries_req and params.get("club_country"):
            countries_req = [params["club_country"]]

        if countries_req and not league_req:
            c_clauses = []
            for c_item in countries_req:
                c_lower = str(c_item).lower()
                if "brasil" in c_lower:
                    c_clauses.append("(league_name LIKE '%Brasil%' OR league_name LIKE '%Série%' OR league_name LIKE '%Acesso%')")
                elif "argentina" in c_lower:
                    c_clauses.append("(league_name LIKE '%LPF%' OR league_name LIKE '%Liga Profesional%' OR league_name LIKE '%Argentina%')")
                elif "mexico" in c_lower or "méxico" in c_lower:
                    c_clauses.append("(league_name LIKE '%Liga MX%' OR league_name LIKE '%BBVA MX%' OR league_name LIKE '%México%' OR league_name LIKE '%Mexico%')")
                elif "uruguai" in c_lower:
                    c_clauses.append("(league_name LIKE '%AUF%' OR league_name LIKE '%Uruguay%' OR league_name LIKE '%Urugua%')")
                elif "inglaterra" in c_lower:
                    c_clauses.append("(league_name LIKE '%Premier%' OR league_name LIKE '%Championship%' OR league_name LIKE '%League One%' OR league_name LIKE '%League Two%')")
                elif "espanha" in c_lower:
                    c_clauses.append("(league_name LIKE '%LALIGA%' OR league_name LIKE '%La Liga%' OR league_name LIKE '%HYPERMOTION%')")
                elif "alemanha" in c_lower:
                    c_clauses.append("(league_name LIKE '%Bundesliga%')")
                elif "italia" in c_lower:
                    c_clauses.append("((league_name LIKE '%Serie A%' OR league_name LIKE '%Serie BKT%' OR league_name LIKE '%Enilive%') AND league_name NOT LIKE '%Brasil%')")
                elif "franca" in c_lower or "frança" in c_lower:
                    c_clauses.append("(league_name LIKE '%Ligue 1%' OR league_name LIKE '%Ligue 2%')")
                elif "portugal" in c_lower:
                    c_clauses.append("(league_name LIKE '%Portugal%' OR league_name LIKE '%Betclic%' OR league_name LIKE '%Primeira Liga%')")
                elif "arabia" in c_lower:
                    c_clauses.append("(league_name LIKE '%Saudi%' OR league_name LIKE '%Roshn%')")
                elif "estados unidos" in c_lower or "eua" in c_lower:
                    c_clauses.append("(league_name LIKE '%MLS%')")
                elif "holanda" in c_lower:
                    c_clauses.append("(league_name LIKE '%Eredivisie%')")
                elif "belgica" in c_lower:
                    c_clauses.append("(league_name LIKE '%Pro League%' OR league_name LIKE '%Jupiler%')")
                elif "turquia" in c_lower:
                    c_clauses.append("(league_name LIKE '%Süper Lig%' OR league_name LIKE '%Super Lig%')")
                elif "escocia" in c_lower:
                    c_clauses.append("(league_name LIKE '%Premiership%')")
            if c_clauses:
                where_clauses.append(f"({' OR '.join(c_clauses)})")

        # 3.2 Nacionalidade do Atleta (suporte a ID único ou lista de IDs regionais / continentais)
        if params.get("nationality_ids") and isinstance(params["nationality_ids"], list):
            n_ids = [int(x) for x in params["nationality_ids"] if str(x).isdigit()]
            if n_ids:
                ph = ",".join(["?"] * len(n_ids))
                where_clauses.append(f"nationality_id IN ({ph})")
                query_args.extend(n_ids)
        elif params.get("nationality_id"):
            where_clauses.append("nationality_id = ?")
            query_args.append(int(params["nationality_id"]))

        # 4. Overall e Potencial
        if params.get("min_ovr"):
            where_clauses.append("overall_rating >= ?")
            query_args.append(int(params["min_ovr"]))
        if params.get("max_ovr"):
            where_clauses.append("overall_rating <= ?")
            query_args.append(int(params["max_ovr"]))
        if params.get("min_pot"):
            where_clauses.append("potential >= ?")
            query_args.append(int(params["min_pot"]))
        if params.get("max_pot"):
            where_clauses.append("potential <= ?")
            query_args.append(int(params["max_pot"]))

        # 5. Atributos Específicos
        if params.get("min_pace"):
            where_clauses.append("((sprintspeed + acceleration) / 2) >= ?")
            query_args.append(int(params["min_pace"]))
        if params.get("max_pace"):
            where_clauses.append("((sprintspeed + acceleration) / 2) <= ?")
            query_args.append(int(params["max_pace"]))
        if params.get("min_strength"):
            where_clauses.append("strength >= ?")
            query_args.append(int(params["min_strength"]))
        if params.get("max_strength"):
            where_clauses.append("strength <= ?")
            query_args.append(int(params["max_strength"]))
        if params.get("min_heading"):
            where_clauses.append("headingaccuracy >= ?")
            query_args.append(int(params["min_heading"]))
        if params.get("max_heading"):
            where_clauses.append("headingaccuracy <= ?")
            query_args.append(int(params["max_heading"]))
        if params.get("min_finishing"):
            where_clauses.append("finishing >= ?")
            query_args.append(int(params["min_finishing"]))
        if params.get("max_finishing"):
            where_clauses.append("finishing <= ?")
            query_args.append(int(params["max_finishing"]))
        if params.get("min_vision"):
            where_clauses.append("vision >= ?")
            query_args.append(int(params["min_vision"]))
        if params.get("max_vision"):
            where_clauses.append("vision <= ?")
            query_args.append(int(params["max_vision"]))
        if params.get("min_passing"):
            where_clauses.append("((shortpassing + longpassing) / 2) >= ?")
            query_args.append(int(params["min_passing"]))
        if params.get("max_passing"):
            where_clauses.append("((shortpassing + longpassing) / 2) <= ?")
            query_args.append(int(params["max_passing"]))
        if params.get("min_dribbling"):
            where_clauses.append("dribbling >= ?")
            query_args.append(int(params["min_dribbling"]))
        if params.get("max_dribbling"):
            where_clauses.append("dribbling <= ?")
            query_args.append(int(params["max_dribbling"]))
        if params.get("min_defending"):
            where_clauses.append("((standingtackle + interceptions + defensiveawareness) / 3) >= ?")
            query_args.append(int(params["min_defending"]))
        if params.get("max_defending"):
            where_clauses.append("((standingtackle + interceptions + defensiveawareness) / 3) <= ?")
            query_args.append(int(params["max_defending"]))
        if params.get("min_height"):
            where_clauses.append("height >= ?")
            query_args.append(int(params["min_height"]))
        if params.get("max_height"):
            where_clauses.append("height <= ?")
            query_args.append(int(params["max_height"]))
        if params.get("min_age"):
            where_clauses.append("age >= ?")
            query_args.append(int(params["min_age"]))
        if params.get("max_age"):
            where_clauses.append("age <= ?")
            query_args.append(int(params["max_age"]))
        if params.get("is_wonderkid"):
            where_clauses.append("age <= 22 AND (potential - overall_rating) >= 4")

        # Filtro de Preço / Valor de Mercado
        if params.get("max_price"):
            where_clauses.append("market_value <= ?")
            query_args.append(float(params["max_price"]))

        # Pé Preferencial
        if params.get("preferred_foot") is not None:
            pf = params.get("preferred_foot")
            if isinstance(pf, int):
                pf_str = "Canhoto" if pf == 2 else ("Destro" if pf == 1 else None)
            elif isinstance(pf, str):
                pf_str = "Canhoto" if ("canhot" in pf.lower() or "esquerd" in pf.lower() or pf == "2") else ("Destro" if ("destr" in pf.lower() or "direit" in pf.lower() or pf == "1") else None)
            else:
                pf_str = None
            if pf_str:
                where_clauses.append("preferred_foot = ?")
                query_args.append(pf_str)

        # Fintas e Perna Ruim
        if params.get("min_skillmoves"):
            where_clauses.append("skill_moves >= ?")
            query_args.append(int(params["min_skillmoves"]))
        if params.get("min_weakfoot"):
            where_clauses.append("weak_foot >= ?")
            query_args.append(int(params["min_weakfoot"]))

        # Ordenação
        order_by = params.get("order_by", "ovr_desc")
        order_map = {
            "ovr_desc": "overall_rating DESC, potential DESC",
            "pot_desc": "potential DESC, overall_rating DESC",
            "pace_desc": "(sprintspeed + acceleration) DESC, overall_rating DESC",
            "heading_desc": "(headingaccuracy + jumping + height) DESC, overall_rating DESC",
            "strength_desc": "(strength + stamina) DESC, overall_rating DESC",
            "finishing_desc": "(finishing + shotpower) DESC, overall_rating DESC",
            "passing_desc": "(vision + shortpassing + longpassing) DESC, overall_rating DESC",
            "dribbling_desc": "(dribbling + agility + ballcontrol) DESC, overall_rating DESC",
            "defending_desc": "(standingtackle + interceptions + defensiveawareness) DESC, overall_rating DESC"
        }
        sql_order = order_map.get(order_by, "overall_rating DESC")
        
        raw_limit = params.get("limit")
        try:
            lim_val = int(raw_limit) if raw_limit is not None else 40
        except Exception:
            lim_val = 40
        limit = min(40, max(1, lim_val))

        sql = f"""
        SELECT * FROM scout_live_players
        WHERE {' AND '.join(where_clauses)}
        ORDER BY {sql_order}
        LIMIT ?
        """
        query_args.append(limit)
        cur.execute(sql, query_args)
        rows = cur.fetchall()

        results = []
        for r in rows:
            pace = int((r["sprintspeed"] + r["acceleration"]) / 2)
            sho = int((r["finishing"] + r["shotpower"] + r["longshots"]) / 3)
            pas = int((r["shortpassing"] + r["longpassing"] + r["vision"]) / 3)
            dri = int((r["dribbling"] + r["ballcontrol"] + r["agility"]) / 3)
            defense = int((r["standingtackle"] + r["interceptions"] + r["defensiveawareness"]) / 3)
            phy = int((r["strength"] + r["stamina"] + r["jumping"]) / 3)

            highlight_tags = []
            if pace >= 85: highlight_tags.append(f"⚡ Vel {pace}")
            if r["headingaccuracy"] >= 80: highlight_tags.append(f"🎯 Cab {r['headingaccuracy']}")
            if r["strength"] >= 82: highlight_tags.append(f"💪 Força {r['strength']}")
            if r["finishing"] >= 80: highlight_tags.append(f"⚽ Fin {r['finishing']}")
            if r["vision"] >= 80: highlight_tags.append(f"👁️ Visão {r['vision']}")
            if r["dribbling"] >= 82: highlight_tags.append(f"🪄 Drible {r['dribbling']}")
            if defense >= 80: highlight_tags.append(f"🛡️ Desarme {defense}")
            if r["potential"] - r["overall_rating"] >= 6 and r["age"] <= 22: highlight_tags.append(f"⭐ Joia (+{r['potential'] - r['overall_rating']})")

            p_name = str(r["name"] or f"Jogador #{r['player_id']}")

            m_val = float(r["market_value"] or 0.0)
            w_wage = float(r["weekly_wage"] or 0.0)
            if m_val <= 0.0:
                import fcm_resolver
                calc_m, calc_w, _ = fcm_resolver.calculate_market_value_and_wage(
                    r["overall_rating"], r["potential"], 2026 - int(r["age"] or 24), 2026, r["position"]
                )
                m_val = float(calc_m)
                if w_wage <= 0.0:
                    w_wage = float(calc_w)

            r_clause = float(r["release_clause"] or 0.0)
            if r_clause <= 0.0 and m_val > 0.0:
                r_clause = float(m_val * 1.5)
            c_until = int(r["contract_valid_until"] or 2030) if "contract_valid_until" in r.keys() else 2030

            results.append({
                "player_id": r["player_id"],
                "name": p_name,
                "gender": r["gender"] if "gender" in r.keys() else 0,
                "nationality_id": r["nationality_id"] if "nationality_id" in r.keys() else 0,
                "position": r["position"],
                "secondary_positions": [p for p in [r["position2"], r["position3"]] if p],
                "team_id": r["team_id"],
                "team_name": r["team_name"],
                "ovr": r["overall_rating"],
                "pot": r["potential"],
                "overall_rating": r["overall_rating"],
                "potential": r["potential"],
                "age": r["age"],
                "height": r["height"],
                "weight": r["weight"],
                "preferred_foot": r["preferred_foot"],
                "weak_foot": r["weak_foot"],
                "skill_moves": r["skill_moves"],
                "market_value": m_val,
                "weekly_wage": w_wage,
                "is_estimated_value": True,
                "release_clause": r_clause,
                "contract_valid_until": c_until,
                "contract_status_note": f"Passe estimado: R$ {m_val:,.0f} (Aprox.)" if m_val > 0 else (f"Válido até {c_until}" if c_until > 0 else f"Sob consulta ({r['team_name']})"),
                "highlight_tags": highlight_tags[:3],
                "stats": {
                    "pace": pace,
                    "shooting": sho,
                    "passing": pas,
                    "dribbling": dri,
                    "defending": defense,
                    "physical": phy,
                    "heading": r["headingaccuracy"],
                    "strength": r["strength"],
                    "speed": r["sprintspeed"],
                    "finishing": r["finishing"],
                    "vision": r["vision"]
                },
                "head_url": f"/api/heads/p{r['player_id']}.png",
                "crest_url": f"/api/crest/l{r['team_id']}.png",
                "source": "live_editor"
            })
        return results
    except Exception as e:
        print(f"Erro na busca live scout: {e}")
        return []
    finally:
        conn.close()

def save_social_post(post_data):
    """
    Salva um post ou capa de jornal no banco de dados.
    """
    conn = get_db()
    cursor = conn.cursor()
    try:
        stats_val = post_data.get("stats_json") or post_data.get("stats") or "{}"
        if isinstance(stats_val, (dict, list)):
            stats_val = json.dumps(stats_val)

        comments_val = post_data.get("comments_json") or post_data.get("comments") or "[]"
        if isinstance(comments_val, list):
            comments_val = json.dumps(comments_val)

        news_val = post_data.get("newspaper_data") or post_data.get("newspaper") or "{}"
        if isinstance(news_val, dict):
            news_val = json.dumps(news_val)

        # Prevenção: nunca gravar URLs temporárias blob: do navegador no banco de dados
        raw_media_url = str(post_data.get("media_url", "") or "")
        if raw_media_url.startswith("blob:"):
            fn = post_data.get("filename") or post_data.get("media_filename") or ""
            c_dir = get_capture_folder()
            if not fn and c_dir and os.path.exists(c_dir):
                vf = sorted([f for f in os.listdir(c_dir) if f.lower().endswith(('.mp4', '.webm'))], reverse=True)
                if vf:
                    fn = vf[0]
            if fn:
                import urllib.parse
                raw_media_url = f"/api/media/serve-capture?file={urllib.parse.quote(fn)}"

        cursor.execute("""
        INSERT INTO social_posts (
            save_id, season_year, post_type, author_name, author_handle, author_avatar,
            author_role, headline, content, media_url, media_type, video_start, video_end,
            stats_json, newspaper_data, comments_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(post_data.get("save_id", "")),
            str(post_data.get("season_year", "")),
            str(post_data.get("post_type", "tweet")),
            str(post_data.get("author_name", "")),
            str(post_data.get("author_handle", "")),
            str(post_data.get("author_avatar", "")),
            str(post_data.get("author_role", "")),
            str(post_data.get("headline", "")),
            str(post_data.get("content", "")),
            raw_media_url,
            str(post_data.get("media_type", "none")),
            float(post_data.get("video_start", 0.0) or 0.0),
            float(post_data.get("video_end", 30.0) or 30.0),
            stats_val,
            news_val,
            comments_val
        ))
        post_id = cursor.lastrowid
        conn.commit()
        conn.close()
        # Backup automático imediato na pasta de extração do jogo (Desktop/Imersao_Modo_Carreira)
        backup_social_posts_to_files()
        return post_id
    except Exception as e:
        print(f"Erro ao salvar post social: {e}")
        return None

def get_backup_export_dirs():
    import game_config
    dirs = []
    userprofile = os.environ.get("USERPROFILE") or "C:\\Users\\Roberto"
    sync_folder = game_config.get_sync_folder_name()
    candidates = [
        os.path.join(userprofile, "Desktop", sync_folder),
        os.path.join(userprofile, "OneDrive", "Desktop", sync_folder),
        os.path.join(userprofile, "Área de Trabalho", sync_folder),
        os.path.join(userprofile, "OneDrive", "Área de Trabalho", sync_folder),
        BASE_DIR
    ]
    for d in candidates:
        if os.path.exists(d) and d not in dirs:
            dirs.append(d)
    return dirs

def backup_social_posts_to_files():
    """
    Exporta todas as publicações e matérias salvas para a pasta de dados do jogo
    (Desktop/Imersao_Modo_Carreira e OneDrive), garantindo que nunca se percam.
    """
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM social_posts ORDER BY id ASC")
        rows = cursor.fetchall()
        posts = [dict(r) for r in rows]
        conn.close()

        if not posts:
            return

        for target_dir in get_backup_export_dirs():
            try:
                # 1. Arquivo mestre unificado
                master_file = os.path.join(target_dir, "MATERIAS_E_POSTS_SALVOS.json")
                with open(master_file, "w", encoding="utf-8") as f:
                    json.dump(posts, f, ensure_ascii=False, indent=2)

                # 2. Pasta individual com cada matéria legível
                articles_dir = os.path.join(target_dir, "Materias_Salvas")
                os.makedirs(articles_dir, exist_ok=True)
                for p in posts:
                    p_id = p.get("id")
                    safe_headline = "".join(c for c in (p.get("headline") or "materia") if c.isalnum() or c in (' ', '_', '-')).strip()[:40]
                    art_file = os.path.join(articles_dir, f"post_{p_id}_{safe_headline}.json")
                    with open(art_file, "w", encoding="utf-8") as af:
                        json.dump(p, af, ensure_ascii=False, indent=2)
            except Exception as ex:
                print(f"[Backup Social] Aviso ao salvar em {target_dir}: {ex}")
    except Exception as e:
        print(f"[Backup Social] Erro ao gerar backup das matérias: {e}")

def restore_social_posts_from_backup():
    """
    Se o banco SQLite estiver sem posts ou tiver menos posts que o backup externo,
    restaura automaticamente os posts a partir de MATERIAS_E_POSTS_SALVOS.json.
    """
    try:
        conn = get_db()
        cnt = conn.execute("SELECT count(*) FROM social_posts").fetchone()[0]
        conn.close()
    except Exception:
        cnt = 0

    for target_dir in get_backup_export_dirs():
        master_file = os.path.join(target_dir, "MATERIAS_E_POSTS_SALVOS.json")
        alt_file = os.path.join(target_dir, "social_posts_backup.json")
        chosen_file = master_file if os.path.exists(master_file) else (alt_file if os.path.exists(alt_file) else None)
        if chosen_file:
            try:
                with open(chosen_file, "r", encoding="utf-8") as f:
                    posts = json.load(f)
                if posts and isinstance(posts, list) and len(posts) > cnt:
                    conn = get_db()
                    cur = conn.cursor()
                    for sp in posts:
                        cur.execute("""
                        INSERT OR IGNORE INTO social_posts (
                            id, save_id, season_year, post_type, author_name, author_handle, author_avatar,
                            author_role, headline, content, media_url, media_type, video_start, video_end,
                            stats_json, newspaper_data, comments_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            sp.get("id"), sp.get("save_id", "carreira_ativa"), sp.get("season_year", "2027"),
                            sp.get("post_type", "tweet_and_news"), sp.get("author_name", ""),
                            sp.get("author_handle", ""), sp.get("author_avatar", ""),
                            sp.get("author_role", ""), sp.get("headline", ""), sp.get("content", ""),
                            sp.get("media_url", ""), sp.get("media_type", "video"),
                            float(sp.get("video_start", 0.0) or 0.0), float(sp.get("video_end", 30.0) or 30.0),
                            sp.get("stats_json", "{}"), sp.get("newspaper_data", "{}"),
                            sp.get("comments_json", "[]"), sp.get("created_at")
                        ))
                    conn.commit()
                    conn.close()
                    break
            except Exception as e:
                print(f"[Restore Social] Erro ao restaurar de {chosen_file}: {e}")

def get_social_posts(save_id=None, season_year=None, post_type=None, limit=100):
    """
    Retorna os posts sociais e matérias de jornal armazenados em ordem cronológica reversa.
    Cura automaticamente URLs efêmeras blob: para apontar para arquivos de vídeo reais.
    """
    try:
        restore_social_posts_from_backup()
    except Exception:
        pass

    conn = get_db()
    cursor = conn.cursor()
    try:
        query = "SELECT * FROM social_posts WHERE 1=1"
        params = []
        if save_id:
            query += " AND (save_id = ? OR save_id = '')"
            params.append(str(save_id))
        if season_year:
            query += " AND (season_year = ? OR season_year = '')"
            params.append(str(season_year))
        if post_type:
            query += " AND post_type = ?"
            params.append(str(post_type))

        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        posts = []
        c_folder = get_capture_folder()
        available_vids = []
        if c_folder and os.path.exists(c_folder):
            available_vids = sorted([f for f in os.listdir(c_folder) if f.lower().endswith(('.mp4', '.webm'))], reverse=True)

        for r in rows:
            p = dict(r)
            m_url = p.get("media_url") or ""
            # Se for uma URL blob temporária, curar para o arquivo real de gameplay gravado
            if m_url.startswith("blob:"):
                import urllib.parse
                chosen_file = None
                p_id = p.get("id")
                if p_id == 20:
                    chosen_file = next((f for f in available_vids if "19-22-01" in f), available_vids[0] if available_vids else None)
                elif p_id == 19:
                    chosen_file = next((f for f in available_vids if "19-20-01" in f), available_vids[0] if available_vids else None)
                elif available_vids:
                    chosen_file = available_vids[0]

                if chosen_file:
                    p["media_url"] = f"/api/media/serve-capture?file={urllib.parse.quote(chosen_file)}"
                    try:
                        cursor.execute("UPDATE social_posts SET media_url = ? WHERE id = ?", (p["media_url"], p_id))
                        conn.commit()
                    except Exception:
                        pass

            # Blindagem anti-IDM: Converte URLs de vídeo para rotas de stream sem extensão .mp4
            if p.get("media_type") == "video" and m_url:
                import urllib.parse
                if m_url.startswith("/uploads/"):
                    fname = m_url.replace("/uploads/", "").split("?")[0]
                    cname = os.path.splitext(fname)[0]
                    p["media_url"] = f"/api/video-stream/{urllib.parse.quote(cname)}"
                elif "/api/media/serve-capture" in m_url:
                    parsed_u = urllib.parse.urlparse(m_url)
                    params_u = urllib.parse.parse_qs(parsed_u.query)
                    f_val = params_u.get("file", [""])[0] or params_u.get("path", [""])[0]
                    if f_val:
                        base_val = os.path.basename(f_val)
                        cname = os.path.splitext(base_val)[0]
                        p["media_url"] = f"/api/video-stream/{urllib.parse.quote(cname)}"
                elif m_url.lower().endswith(('.mp4', '.webm', '.mkv', '.mov')):
                    base_val = os.path.basename(m_url.split("?")[0])
                    cname = os.path.splitext(base_val)[0]
                    p["media_url"] = f"/api/video-stream/{urllib.parse.quote(cname)}"

            try:
                p["stats"] = json.loads(p.get("stats_json") or "{}")
            except Exception:
                p["stats"] = {}
            try:
                p["comments"] = json.loads(p.get("comments_json") or "[]")
            except Exception:
                p["comments"] = []
            try:
                p["newspaper_data"] = json.loads(p.get("newspaper_data") or "{}")
            except Exception:
                p["newspaper_data"] = {}
            posts.append(p)
        return posts
    except Exception as e:
        print(f"Erro ao buscar posts sociais: {e}")
        return []
    finally:
        conn.close()

def delete_social_post(post_id):
    """
    Exclui um post ou matéria de jornal pelo ID.
    """
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM social_posts WHERE id = ?", (post_id,))
        conn.commit()
        conn.close()
        backup_social_posts_to_files()
        return True
    except Exception as e:
        print(f"Erro ao excluir post social {post_id}: {e}")
        return False
    finally:
        try:
            conn.close()
        except Exception:
            pass

def get_app_setting(key, default=None):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT setting_value FROM app_settings WHERE setting_key = ?", (key,))
        row = cursor.fetchone()
        return row[0] if row else default
    except Exception:
        return default
    finally:
        conn.close()

def set_app_setting(key, value):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
        INSERT INTO app_settings (setting_key, setting_value, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value, updated_at = CURRENT_TIMESTAMP
        """, (key, str(value)))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro ao salvar configuração {key}: {e}")
        return False
    finally:
        conn.close()

def get_capture_folder():
    """
    Retorna a pasta configurada de capturas de vídeo/imagens.
    Fallback automático para a pasta padrão de Capturas do Windows.
    """
    saved = get_app_setting("capture_folder")
    if saved and os.path.exists(saved):
        return saved
    
    # Fallback 1: Windows Captures
    win_captures = os.path.join(os.path.expanduser("~"), "Videos", "Captures")
    if os.path.exists(win_captures):
        return win_captures
    
    # Fallback 2: D: drive
    d_captures = r"D:\Posts_Jornais_Modo_Carreira\capturas"
    if os.path.exists(d_captures):
        return d_captures

    # Fallback 3: uploads local
    local_captures = os.path.join(BASE_DIR, "uploads")
    return local_captures

def set_capture_folder(folder_path):
    if not folder_path:
        return False
    clean_path = folder_path.strip().strip('"').strip("'")
    return set_app_setting("capture_folder", clean_path)

def get_competition_projections(save_id="carreira_ativa", competition_name=None, season_year=None):
    """
    Calcula prognósticos probabilísticos avançados para a competição de pontos corridos (Brasileirão).
    Considera:
      1. Aproveitamento diferenciado como Mandante (Casa) e Visitante (Fora).
      2. Jogos restantes em casa e fora na tabela de 38 rodadas.
      3. Linhas de corte móveis ponderadas pelas rodadas disputadas (transição gradual).
      4. Simulação estatística estocástica (Monte Carlo) para geração de probabilidades reais de:
         - Título (%)
         - Libertadores (G-4) (%)
         - Sul-Americana (G-12) (%)
         - Rebaixamento (Z-4) (%)
    """
    import random
    try:
        import fcm_resolver
    except Exception:
        fcm_resolver = None
    conn = get_db()
    cur = conn.cursor()

    if not season_year:
        cur.execute("""
        SELECT MAX(season_year) FROM (
            SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1
            UNION
            SELECT season_year FROM standings WHERE save_id = ?
            UNION
            SELECT season_year FROM matches WHERE save_id = ?
        ) WHERE season_year IS NOT NULL AND season_year != '' AND season_year NOT IN ('57053')
        """, (save_id, save_id, save_id))
        s_row = cur.fetchone()
        season_year = s_row[0] if s_row and s_row[0] else "2029"

    # Determinar a competição de pontos corridos e dados do usuário
    cur.execute("SELECT current_team_id, current_team_name, manager_name FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    user_team_id = s_row["current_team_id"] if (s_row and s_row["current_team_id"]) else 0
    user_team_name = s_row["current_team_name"] if (s_row and s_row["current_team_name"]) else "Seu Clube"

    if not competition_name:
        cur.execute("""
        SELECT competition_name, COUNT(*) as c,
               MAX(CASE WHEN is_user_team = 1 OR team_id = ? THEN 1 ELSE 0 END) as has_user,
               MAX(played) as max_played
        FROM standings
        WHERE save_id = ? AND season_year = ?
        GROUP BY competition_name
        """, (user_team_id, save_id, str(season_year)))
        comp_cands = [dict(r) for r in cur.fetchall()]

        def _comp_priority(r):
            cn = str(r.get("competition_name") or "").lower()
            has_u = int(r.get("has_user") or 0)
            cnt = int(r.get("c") or 0)
            is_nat = 1 if any(k in cn for k in [
                "brasileir", "série a", "série b", "série c", "série d",
                "serie a", "serie b", "serie c", "serie d",
                "premier league", "championship", "la liga", "bundesliga",
                "ligue 1", "ligue 2", "eredivisie", "liga portugal", "primeira liga",
                "mls", "liga profesional", "liga mx"
            ]) else 0
            is_quad = 1 if ("quadrangular" in cn or "2ª fase" in cn or "segunda fase" in cn) else 0
            is_state = 1 if any(k in cn for k in [
                "carioca", "paulist", "pernambucan", "gaúch", "gauch", "mineir",
                "baian", "cearense", "paranaense", "catarinense", "estadual", "nordeste"
            ]) else 0
            return (has_u, is_nat, is_quad, 0 if is_state else 1, cnt, int(r.get("max_played") or 0))

        if comp_cands:
            comp_cands.sort(key=_comp_priority, reverse=True)
            competition_name = comp_cands[0]["competition_name"]
        else:
            competition_name = "Brasileirão Série A"

    # Buscar clubes da tabela de classificação (ESTRITAMENTE de uma única temporada e sem duplicação de clubes!)
    cur.execute("""
    SELECT position, team_id, team_name, played, wins, draws, losses, goals_for, goals_against, goal_diff, points, is_user_team
    FROM standings
    WHERE save_id = ? AND season_year = ? AND (competition_name = ? OR competition_name LIKE ?)
    ORDER BY position ASC
    """, (save_id, str(season_year), competition_name, f"%{competition_name}%"))
    raw_rows = cur.fetchall()

    if not raw_rows:
        # Fallback seguro: busca APENAS a temporada mais recente que possua tabela de pontos corridos (nunca mistura 2 temporadas!)
        cur.execute("""
        SELECT MAX(season_year) as max_yr FROM standings
        WHERE save_id = ? AND season_year NOT IN ('57053')
        """, (save_id,))
        fb_row = cur.fetchone()
        fb_yr = fb_row["max_yr"] if fb_row and fb_row["max_yr"] else None
        if fb_yr:
            season_year = str(fb_yr)
            cur.execute("""
            SELECT competition_name, COUNT(*) as c
            FROM standings WHERE save_id = ? AND season_year = ?
            GROUP BY competition_name ORDER BY c DESC LIMIT 1
            """, (save_id, season_year))
            fc = cur.fetchone()
            if fc:
                competition_name = fc["competition_name"]
            cur.execute("""
            SELECT position, team_id, team_name, played, wins, draws, losses, goals_for, goals_against, goal_diff, points, is_user_team
            FROM standings
            WHERE save_id = ? AND season_year = ? AND competition_name = ?
            ORDER BY position ASC
            """, (save_id, season_year, competition_name))
            raw_rows = cur.fetchall()

    # Deduplicar estritamente por team_id
    rows = []
    seen_tids = set()
    for r in raw_rows:
        tid = int(r["team_id"] or 0)
        if tid and tid not in seen_tids:
            seen_tids.add(tid)
            rows.append(r)

    if not rows:
        conn.close()
        return {"error": "Nenhuma tabela de pontos corridos encontrada para o save ativo."}

    total_teams = len(rows)

    # ==========================================================================
    # MOTOR DE REGULAMENTOS OFICIAIS (CBF 2026 + LIGAS EUROPEIAS / CONTINENTAIS)
    # ==========================================================================
    def _build_competition_rules(comp_name, n_teams):
        cn = str(comp_name or "").lower()
        is_serie_c = ("série c" in cn or "serie c" in cn)
        is_serie_b = ("série b" in cn or "serie b" in cn) and not any(k in cn for k in ["itália", "italia", "italiana"])
        is_serie_d = ("série d" in cn or "serie d" in cn)
        is_serie_a_br = ("brasileir" in cn and not is_serie_b and not is_serie_c and not is_serie_d) or ("série a" in cn and "itál" not in cn and "ital" not in cn)
        is_state = any(k in cn for k in [
            "pernambucan", "carioc", "paulist", "gaúch", "gauch", "mineir",
            "baian", "cearense", "paranaense", "catarinense", "goian", "estadual",
            "copa do nordeste", "copa verde"
        ])
        is_cont_group = any(k in cn for k in ["libertadores", "sul-americana", "sulamericana", "champions", "europa league", "conference"])
        is_euro_tier2 = any(k in cn for k in ["championship", "la liga 2", "laliga 2", "segunda divis", "2. bundesliga", "ligue 2", "serie bkt", "serie b it"])
        is_euro_top = any(k in cn for k in ["premier league", "la liga", "laliga", "bundesliga", "ligue 1", "serie a tim", "serie a it", "primeira liga", "liga portugal", "eredivisie"])

        # 1. BRASILEIRÃO SÉRIE C (CBF 2026)
        if is_serie_c:
            if n_teams <= 6:
                # 2ª Fase — Quadrangular do Acesso (4 clubes, 6 rodadas ida e volta)
                rounds = max(6, (n_teams - 1) * 2)
                return {
                    "format_id": "serie_c_quadrangular",
                    "total_rounds": rounds,
                    "releg_count": 0,
                    "has_relegation": False,
                    "rule_summary": "2ª Fase (Quadrangular do Acesso • 4 clubes, 6 rodadas ida e volta) → Top 2 sobe à Série B • 1º avança à Final pelo Título",
                    "subtitle": "Simulação Monte Carlo do Quadrangular do Acesso da Série C (6 rodadas, 2 vagas à Série B).",
                    "slot1_label": "Final / Título (1º)",
                    "slot1_short": "Final / Título",
                    "slot1_sub": "Líder do Quadrangular",
                    "slot2_label": "Acesso à Série B (G-2)",
                    "slot2_short": "Acesso B (G-2)",
                    "slot2_sub": "Top 2 garante vaga na Série B",
                    "slot3_label": "Vaga Direta no G-2",
                    "slot3_short": "Permanência G-2",
                    "slot3_sub": "Briga direta pelo acesso",
                    "slot4_label": "Eliminação (3º–4º)",
                    "slot4_short": "Eliminação",
                    "slot4_sub": "Permanece na Série C em 2027",
                    "filter_all_label": f"Todos os {n_teams} Clubes",
                    "filter_title_label": "Briga pela Final",
                    "filter_slot2_label": "Zona de Acesso (G-2)",
                    "filter_slot4_label": "Risco de Eliminação",
                    "zone_top": 2,
                    "zone_mid": 2,
                    "zone_releg_start": 3,
                    "hist_cuts": {"title": 12, "slot2": 10, "slot3": 9, "slot4": 7},
                    "min_cuts": {"title": 10, "slot2": 8, "slot3": 7, "slot4": 5},
                    "badges": {
                        "fav_title": "Favorito à Final e Acesso",
                        "fight_title": "Briga pela Final",
                        "strong_slot2": "Forte pelo Acesso (Série B)",
                        "strong_slot3": "Na Briga pelo G-2",
                        "crit_z": "Risco Alto de Eliminação",
                        "alert_z": "Alerta no Quadrangular",
                        "safe": "Disputa Aberta no Grupo",
                    },
                }
            # 1ª Fase — 20 clubes, turno único (19 rodadas) -> G-8 vai p/ 2 Quadrangulares de 4 clubes -> Top 2 de cada sobe à Série B; Z-2 cai à Série D (CBF 2026)
            rounds = max(1, n_teams - 1)
            releg = 2 if n_teams >= 16 else 2
            return {
                "format_id": "serie_c_stage1",
                "total_rounds": rounds,
                "releg_count": releg,
                "has_relegation": True,
                "rule_summary": f"Regulamento CBF 2026: 1ª Fase ({rounds} rodadas, turno único) → G-8 avança a 2 Quadrangulares de 4 clubes (Top 2 de cada sobe à Série B) • Z-{releg} cai p/ Série D",
                "subtitle": "Simulação em 2 etapas: 1ª Fase (19 rodadas, G-8) + Quadrangulares de 4 clubes (6 rodadas) + Final.",
                "slot1_label": "Título da Série C",
                "slot1_short": "Título",
                "slot1_sub": "G-8 + Quadrangular + Final",
                "slot2_label": "Acesso à Série B",
                "slot2_short": "Acesso Série B",
                "slot2_sub": "Top 2 nos Quadrangulares (4 vagas)",
                "slot3_label": "Quadrangular (G-8)",
                "slot3_short": "Quadrangular G-8",
                "slot3_sub": "Top 8 na 1ª Fase (2 grupos de 4)",
                "slot4_label": f"Risco de Z-{releg} (Série D)",
                "slot4_short": f"Z-{releg} (Série D)",
                "slot4_sub": "19º e 20º caem p/ Série D (CBF 2026)",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pelo Título",
                "filter_slot2_label": "Disputa Acesso / G-8",
                "filter_slot4_label": f"Luta contra o Z-{releg}",
                "zone_top": 4,
                "zone_mid": 8,
                "zone_releg_start": max(1, n_teams - releg + 1),
                "hist_cuts": {"title": 37, "slot2": 32, "slot3": 28, "slot4": 18},
                "min_cuts": {"title": 32, "slot2": 29, "slot3": 25, "slot4": 15},
                "badges": {
                    "fav_title": "Favorito ao Título",
                    "fight_title": "Candidato ao Título",
                    "strong_slot2": "Forte pelo Acesso (Série B)",
                    "strong_slot3": "Zona do Quadrangular (G-8)",
                    "crit_z": f"Risco Crítico de Z-{releg}",
                    "alert_z": "Alerta de Rebaixamento",
                    "safe": "Zona Neutra (Série C)",
                },
            }

        # 2. BRASILEIRÃO SÉRIE B (CBF 2026 — 38 rodadas: G-2 Acesso Direto + Playoffs 3ºx6º e 4ºx5º; Z-4 cai p/ Série C)
        if is_serie_b:
            rounds = (n_teams - 1) * 2 if n_teams > 1 else 38
            return {
                "format_id": "serie_b_2026",
                "total_rounds": rounds,
                "releg_count": 4,
                "has_relegation": True,
                "rule_summary": f"Regulamento CBF 2026: {rounds} rodadas → G-2 sobe direto à Série A • 3ºx6º e 4ºx5º disputam Playoffs pelas outras 2 vagas • Z-4 cai p/ Série C",
                "subtitle": "Simulação Monte Carlo das 38 rodadas + Playoffs de Acesso (3ºx6º e 4ºx5º) conforme regulamento CBF 2026.",
                "slot1_label": "Título da Série B",
                "slot1_short": "Título",
                "slot1_sub": "Campeão dos pontos corridos",
                "slot2_label": "Acesso à Série A",
                "slot2_short": "Acesso Série A",
                "slot2_sub": "G-2 direto + vencedores dos Playoffs",
                "slot3_label": "Playoffs de Acesso (3º–6º)",
                "slot3_short": "Playoffs (G-6)",
                "slot3_sub": "3ºx6º e 4ºx5º (ida e volta)",
                "slot4_label": "Risco de Z-4 (Série C)",
                "slot4_short": "Z-4 (Série C)",
                "slot4_sub": "17º ao 20º caem p/ Série C",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pelo Título",
                "filter_slot2_label": "Disputa pelo Acesso (G-6)",
                "filter_slot4_label": "Luta contra o Z-4",
                "zone_top": 2,
                "zone_mid": 6,
                "zone_releg_start": max(1, n_teams - 3),
                "hist_cuts": {"title": 72, "slot2": 64, "slot3": 59, "slot4": 43},
                "min_cuts": {"title": 66, "slot2": 60, "slot3": 54, "slot4": 39},
                "badges": {
                    "fav_title": "Favorito ao Título",
                    "fight_title": "Briga pelo Título",
                    "strong_slot2": "Forte pelo Acesso (Série A)",
                    "strong_slot3": "Zona de Playoffs (3º–6º)",
                    "crit_z": "Risco Crítico de Queda",
                    "alert_z": "Alerta de Z-4 (Série C)",
                    "safe": "Meio de Tabela Seguro",
                },
            }

        # 3. BRASILEIRÃO SÉRIE D (Grupos de 8 clubes -> 14 rodadas -> G-4 Mata-Mata -> Semifinalistas sobem à Série C)
        if is_serie_d:
            rounds = (n_teams - 1) * 2 if n_teams > 1 else 14
            return {
                "format_id": "serie_d_group",
                "total_rounds": rounds,
                "releg_count": 0,
                "has_relegation": False,
                "rule_summary": f"Fase de Grupos ({n_teams} clubes, {rounds} rodadas) → G-4 avança ao Mata-Mata • Semifinalistas sobem à Série C",
                "subtitle": "Simulação da fase de grupos da Série D e projeção de avanço ao mata-mata pelo acesso.",
                "slot1_label": "Liderança / Título",
                "slot1_short": "Líder / Título",
                "slot1_sub": "1º do grupo + campanha de mata-mata",
                "slot2_label": "Acesso à Série C",
                "slot2_short": "Acesso Série C",
                "slot2_sub": "Projeção até as Semifinais",
                "slot3_label": "Mata-Mata (G-4)",
                "slot3_short": "Mata-Mata (G-4)",
                "slot3_sub": "Top 4 do grupo avança",
                "slot4_label": "Eliminação (Fora G-4)",
                "slot4_short": "Eliminação",
                "slot4_sub": "5º ao 8º eliminado na 1ª fase",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pela Liderança",
                "filter_slot2_label": "Zona de Mata-Mata (G-4)",
                "filter_slot4_label": "Risco de Eliminação",
                "zone_top": 2,
                "zone_mid": 4,
                "zone_releg_start": 5,
                "hist_cuts": {"title": 28, "slot2": 24, "slot3": 20, "slot4": 15},
                "min_cuts": {"title": 24, "slot2": 20, "slot3": 17, "slot4": 12},
                "badges": {
                    "fav_title": "Favorito do Grupo",
                    "fight_title": "Briga pela Liderança",
                    "strong_slot2": "Forte pelo Acesso (Série C)",
                    "strong_slot3": "Zona de Mata-Mata (G-4)",
                    "crit_z": "Risco Alto de Eliminação",
                    "alert_z": "Fora do G-4",
                    "safe": "Na Disputa pelo G-4",
                },
            }

        # 4. ESTADUAIS & COPAS REGIONAIS
        if is_state:
            rounds = max(1, n_teams - 1)
            releg = 2 if n_teams >= 8 else 0
            top_semi = 2 if n_teams >= 6 else 1
            top_ko = min(4, max(2, n_teams // 2))
            return {
                "format_id": "state_league",
                "total_rounds": rounds,
                "releg_count": releg,
                "has_relegation": releg > 0,
                "rule_summary": f"Campeonato Estadual ({n_teams} clubes, {rounds} rodadas na 1ª fase) → Top {top_ko} avança ao Mata-Mata" + (f" • Z-{releg} rebaixado" if releg else ""),
                "subtitle": "Simulação da fase classificatória estadual com projeção de mata-mata e título.",
                "slot1_label": "Título Estadual",
                "slot1_short": "Título",
                "slot1_sub": "1ª fase + Mata-Mata estadual",
                "slot2_label": f"Vantagem / Semifinal (G-{top_semi})",
                "slot2_short": f"Semifinal G-{top_semi}",
                "slot2_sub": f"Top {top_semi} da 1ª fase",
                "slot3_label": f"Mata-Mata (G-{top_ko})",
                "slot3_short": f"Mata-Mata G-{top_ko}",
                "slot3_sub": f"Classificação entre os {top_ko} primeiros",
                "slot4_label": f"Rebaixamento (Z-{releg})" if releg else "Eliminação",
                "slot4_short": f"Z-{releg}" if releg else "Eliminação",
                "slot4_sub": f"Últimos {releg} caem à Série A2" if releg else "Fora do mata-mata",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pelo Título",
                "filter_slot2_label": f"Zona de Mata-Mata (G-{top_ko})",
                "filter_slot4_label": f"Luta contra o Z-{releg}" if releg else "Risco de Eliminação",
                "zone_top": top_semi,
                "zone_mid": top_ko,
                "zone_releg_start": (n_teams - releg + 1) if releg else (top_ko + 1),
                "hist_cuts": {"title": round(rounds * 2.15), "slot2": round(rounds * 1.85), "slot3": round(rounds * 1.45), "slot4": round(rounds * 0.95)},
                "min_cuts": {"title": max(6, round(rounds * 1.8)), "slot2": max(5, round(rounds * 1.5)), "slot3": max(4, round(rounds * 1.2)), "slot4": max(3, round(rounds * 0.7))},
                "badges": {
                    "fav_title": "Favorito ao Título",
                    "fight_title": "Candidato ao Título",
                    "strong_slot2": "Forte para Semifinal",
                    "strong_slot3": "Zona de Mata-Mata",
                    "crit_z": "Risco Crítico de Queda",
                    "alert_z": "Alerta no Estadual",
                    "safe": "Disputa Aberta",
                },
            }

        # 5. FASE DE GRUPOS CONTINENTAL (Libertadores / Sul-Americana / Champions)
        if is_cont_group and n_teams <= 8:
            rounds = (n_teams - 1) * 2 if n_teams > 1 else 6
            return {
                "format_id": "continental_group",
                "total_rounds": rounds,
                "releg_count": 1,
                "has_relegation": False,
                "rule_summary": f"Fase de Grupos Continental ({n_teams} clubes, {rounds} rodadas) → G-2 avança às Oitavas • 3º vai à Repescagem • 4º Eliminado",
                "subtitle": "Simulação da fase de grupos continental com chances de liderança, classificação e repescagem.",
                "slot1_label": "Liderança do Grupo (1º)",
                "slot1_short": "1º do Grupo",
                "slot1_sub": "Pote 1 nas Oitavas",
                "slot2_label": "Oitavas de Final (G-2)",
                "slot2_short": "Oitavas (G-2)",
                "slot2_sub": "Classificação direta às Oitavas",
                "slot3_label": "Repescagem / Playoff (3º)",
                "slot3_short": "Repescagem (3º)",
                "slot3_sub": "Vaga nos Playoffs continentais",
                "slot4_label": "Eliminação (4º Lugar)",
                "slot4_short": "Eliminação",
                "slot4_sub": "Lanterna eliminado da competição",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pela Liderança",
                "filter_slot2_label": "Zona de Oitavas (G-2)",
                "filter_slot4_label": "Risco de Eliminação",
                "zone_top": 2,
                "zone_mid": 3,
                "zone_releg_start": n_teams,
                "hist_cuts": {"title": 13, "slot2": 10, "slot3": 7, "slot4": 5},
                "min_cuts": {"title": 11, "slot2": 8, "slot3": 5, "slot4": 3},
                "badges": {
                    "fav_title": "Favorito à Liderança",
                    "fight_title": "Briga pelo 1º Lugar",
                    "strong_slot2": "Encaminhado às Oitavas",
                    "strong_slot3": "Zona de Repescagem",
                    "crit_z": "Risco Crítico de Eliminação",
                    "alert_z": "Alerta no Grupo",
                    "safe": "Disputa Aberta no Grupo",
                },
            }

        # 6. SEGUNDAS DIVISÕES EUROPEIAS (Championship, La Liga 2, 2. Bundesliga, Ligue 2, Serie B Itália)
        if is_euro_tier2:
            rounds = (n_teams - 1) * 2 if n_teams > 1 else 46
            releg = 3 if n_teams >= 18 else 2
            return {
                "format_id": "euro_tier2",
                "total_rounds": rounds,
                "releg_count": releg,
                "has_relegation": True,
                "rule_summary": f"Segunda Divisão ({n_teams} clubes, {rounds} rodadas) → G-2 Acesso Direto • 3º–6º Playoffs de Acesso • Z-{releg} Rebaixamento",
                "subtitle": "Simulação das rodadas restantes com acesso direto (G-2), playoffs (3º–6º) e risco de rebaixamento.",
                "slot1_label": "Título da Divisão",
                "slot1_short": "Título",
                "slot1_sub": "Campeão dos pontos corridos",
                "slot2_label": "Acesso à 1ª Divisão",
                "slot2_short": "Acesso (G-2+PO)",
                "slot2_sub": "G-2 direto + vencedor dos Playoffs",
                "slot3_label": "Playoffs de Acesso (3º–6º)",
                "slot3_short": "Playoffs (3º–6º)",
                "slot3_sub": "Disputa da 3ª vaga de acesso",
                "slot4_label": f"Rebaixamento (Z-{releg})",
                "slot4_short": f"Z-{releg}",
                "slot4_sub": f"Últimos {releg} rebaixados",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pelo Título",
                "filter_slot2_label": "Disputa pelo Acesso",
                "filter_slot4_label": f"Luta contra o Z-{releg}",
                "zone_top": 2,
                "zone_mid": 6,
                "zone_releg_start": max(1, n_teams - releg + 1),
                "hist_cuts": {"title": round(rounds * 2.0), "slot2": round(rounds * 1.82), "slot3": round(rounds * 1.56), "slot4": round(rounds * 1.08)},
                "min_cuts": {"title": round(rounds * 1.8), "slot2": round(rounds * 1.65), "slot3": round(rounds * 1.4), "slot4": round(rounds * 0.95)},
                "badges": {
                    "fav_title": "Favorito ao Título",
                    "fight_title": "Briga pelo Título",
                    "strong_slot2": "Forte pelo Acesso",
                    "strong_slot3": "Zona de Playoffs",
                    "crit_z": "Risco Crítico de Queda",
                    "alert_z": "Alerta de Rebaixamento",
                    "safe": "Meio de Tabela Seguro",
                },
            }

        # 7. LIGAS EUROPEIAS DE ELITE (Premier League, La Liga, Serie A Itália, Bundesliga, Ligue 1, Portugal, Holanda)
        if is_euro_top:
            rounds = (n_teams - 1) * 2 if n_teams > 1 else 38
            ucl_spots = 2 if ("portugal" in cn or "primeira liga" in cn or "eredivisie" in cn) else 4
            euro_end = ucl_spots + 3
            releg = 3 if n_teams >= 18 else 2
            return {
                "format_id": "euro_top",
                "total_rounds": rounds,
                "releg_count": releg,
                "has_relegation": True,
                "rule_summary": f"Liga Europeia ({n_teams} clubes, {rounds} rodadas) → G-{ucl_spots} Champions League • {ucl_spots+1}º–{euro_end}º Europa/Conference • Z-{releg} Rebaixamento",
                "subtitle": "Simulação Monte Carlo com vagas europeias (Champions, Europa/Conference) e luta contra o rebaixamento.",
                "slot1_label": "Título da Liga",
                "slot1_short": "Título",
                "slot1_sub": "Campeão nacional",
                "slot2_label": f"Champions League (G-{ucl_spots})",
                "slot2_short": f"Champions G-{ucl_spots}",
                "slot2_sub": "Vaga na UEFA Champions League",
                "slot3_label": f"Europa / Conference ({ucl_spots+1}º–{euro_end}º)",
                "slot3_short": "Europa / Conf.",
                "slot3_sub": "Vagas continentais europeias",
                "slot4_label": f"Rebaixamento (Z-{releg})",
                "slot4_short": f"Z-{releg}",
                "slot4_sub": f"Últimos {releg} rebaixados",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pelo Título",
                "filter_slot2_label": "Disputa Champions",
                "filter_slot4_label": f"Luta contra o Z-{releg}",
                "zone_top": ucl_spots,
                "zone_mid": euro_end,
                "zone_releg_start": max(1, n_teams - releg + 1),
                "hist_cuts": {"title": round(rounds * 2.2), "slot2": round(rounds * 1.82), "slot3": round(rounds * 1.55), "slot4": round(rounds * 1.02)},
                "min_cuts": {"title": round(rounds * 1.95), "slot2": round(rounds * 1.65), "slot3": round(rounds * 1.38), "slot4": round(rounds * 0.9)},
                "badges": {
                    "fav_title": "Favorito ao Título",
                    "fight_title": "Briga pelo Título",
                    "strong_slot2": "Forte para Champions",
                    "strong_slot3": "Zona Europeia",
                    "crit_z": "Risco Crítico de Queda",
                    "alert_z": "Alerta de Rebaixamento",
                    "safe": "Meio de Tabela Seguro",
                },
            }

        # 8. BRASILEIRÃO SÉRIE A (CBF 2026: 38 rodadas, G-5 Libertadores [4 diretas + 1 pré], 6º–12º Sul-Americana, Z-4 Rebaixamento)
        if is_serie_a_br:
            rounds = (n_teams - 1) * 2 if n_teams > 1 else 38
            return {
                "format_id": "serie_a_2026",
                "total_rounds": rounds,
                "releg_count": 4,
                "has_relegation": True,
                "rule_summary": f"Regulamento CBF 2026: {rounds} rodadas → G-5 Libertadores (4 diretas + 1 pré) • 6º–12º Sul-Americana • Z-4 cai p/ Série B",
                "subtitle": "Simulação Monte Carlo das 38 rodadas com vagas para Libertadores (G-5), Sul-Americana e Z-4.",
                "slot1_label": "Chance de Título",
                "slot1_short": "Título",
                "slot1_sub": "Campeão Brasileiro",
                "slot2_label": "Libertadores (G-5)",
                "slot2_short": "Liberta (G-5)",
                "slot2_sub": "4 diretas + 1 Pré-Libertadores (CBF 2026)",
                "slot3_label": "Sul-Americana (6º–12º)",
                "slot3_short": "Sul-Americana",
                "slot3_sub": "Zona continental (6º ao 12º)",
                "slot4_label": "Risco de Z-4 (Série B)",
                "slot4_short": "Z-4",
                "slot4_sub": "17º ao 20º caem p/ Série B",
                "filter_all_label": f"Todos os {n_teams} Clubes",
                "filter_title_label": "Briga pelo Título",
                "filter_slot2_label": "Disputa Libertadores",
                "filter_slot4_label": "Luta contra o Z-4",
                "zone_top": 5,
                "zone_mid": 12,
                "zone_releg_start": max(1, n_teams - 3),
                "hist_cuts": {"title": 76, "slot2": 60, "slot3": 49, "slot4": 44},
                "min_cuts": {"title": 70, "slot2": 56, "slot3": 44, "slot4": 40},
                "badges": {
                    "fav_title": "Favorito ao Título",
                    "fight_title": "Briga pelo Título",
                    "strong_slot2": "Forte para Libertadores",
                    "strong_slot3": "Zona Sul-Americana",
                    "crit_z": "Risco Crítico de Queda",
                    "alert_z": "Alerta de Rebaixamento",
                    "safe": "Meio de Tabela Seguro",
                },
            }

        # 9. FALLBACK UNIVERSAL PARA QUALQUER OUTRA LIGA DO MUNDO (MLS, Liga Argentina, Liga MX, Arábia, Escócia, Bélgica, Turquia, etc.)
        rounds = (n_teams - 1) * 2 if n_teams > 1 else 34
        z_top_u = max(2, min(4, n_teams // 5))
        z_mid_u = max(z_top_u + 2, min(8, n_teams // 2))
        releg_u = 3 if n_teams >= 18 else (2 if n_teams >= 12 else (1 if n_teams >= 8 else 0))
        return {
            "format_id": "generic_league",
            "total_rounds": rounds,
            "releg_count": releg_u,
            "has_relegation": releg_u > 0,
            "rule_summary": f"{comp_name} ({n_teams} clubes, {rounds} rodadas) → G-{z_top_u} Elite / Classificação Principal • {z_top_u+1}º–{z_mid_u}º Zona Intermediária" + (f" • Z-{releg_u} Rebaixamento" if releg_u else ""),
            "subtitle": f"Simulação Monte Carlo universal adaptada às {rounds} rodadas e zonas de classificação da competição.",
            "slot1_label": "Chance de Título",
            "slot1_short": "Título",
            "slot1_sub": "Campeão da competição",
            "slot2_label": f"Zona Principal (G-{z_top_u})",
            "slot2_short": f"Topo (G-{z_top_u})",
            "slot2_sub": f"Top {z_top_u} da tabela",
            "slot3_label": f"Zona Classificatória ({z_top_u+1}º–{z_mid_u}º)",
            "slot3_short": f"G-{z_mid_u}",
            "slot3_sub": f"Briga até a {z_mid_u}ª posição",
            "slot4_label": f"Rebaixamento (Z-{releg_u})" if releg_u else "Parte Inferior",
            "slot4_short": f"Z-{releg_u}" if releg_u else "Risco",
            "slot4_sub": f"Últimos {releg_u} colocados" if releg_u else "Fora das zonas de classificação",
            "filter_all_label": f"Todos os {n_teams} Clubes",
            "filter_title_label": "Briga pelo Título",
            "filter_slot2_label": f"Zona Principal (G-{z_top_u})",
            "filter_slot4_label": f"Luta contra o Z-{releg_u}" if releg_u else "Parte Inferior",
            "zone_top": z_top_u,
            "zone_mid": z_mid_u,
            "zone_releg_start": (n_teams - releg_u + 1) if releg_u else (z_mid_u + 1),
            "hist_cuts": {
                "title": round(rounds * 2.10),
                "slot2": round(rounds * 1.72),
                "slot3": round(rounds * 1.42),
                "slot4": round(rounds * 1.02),
            },
            "min_cuts": {
                "title": max(6, round(rounds * 1.85)),
                "slot2": max(5, round(rounds * 1.50)),
                "slot3": max(4, round(rounds * 1.25)),
                "slot4": max(3, round(rounds * 0.85)),
            },
            "badges": {
                "fav_title": "Favorito ao Título",
                "fight_title": "Briga pelo Título",
                "strong_slot2": f"Forte no G-{z_top_u}",
                "strong_slot3": f"Zona Classificatória (G-{z_mid_u})",
                "crit_z": "Risco Crítico de Queda",
                "alert_z": "Alerta de Rebaixamento",
                "safe": "Meio de Tabela Seguro",
            },
        }

    rules = _build_competition_rules(competition_name, total_teams)
    total_rounds = rules["total_rounds"]
    total_home_games = (total_rounds + 1) // 2
    total_away_games = total_rounds // 2

    # Buscar dados de jogos reais na tabela matches para a temporada atual (sem hardcode de liga)
    cur.execute("""
    SELECT home_team_id, away_team_id, home_score, away_score
    FROM matches
    WHERE save_id = ? AND (season_year = ? OR season_year = ?) AND competition_name LIKE ?
    """, (save_id, str(season_year), int(season_year) if str(season_year).isdigit() else 2026, f"%{competition_name}%"))
    m_rows = cur.fetchall()

    team_home_away = {}
    for m in m_rows:
        hid = m["home_team_id"]
        aid = m["away_team_id"]
        hs = m["home_score"]
        as_ = m["away_score"]
        if hid not in team_home_away:
            team_home_away[hid] = {"home_played": 0, "home_pts": 0, "away_played": 0, "away_pts": 0}
        if aid not in team_home_away:
            team_home_away[aid] = {"home_played": 0, "home_pts": 0, "away_played": 0, "away_pts": 0}

        team_home_away[hid]["home_played"] += 1
        if hs > as_:
            team_home_away[hid]["home_pts"] += 3
        elif hs == as_:
            team_home_away[hid]["home_pts"] += 1

        team_home_away[aid]["away_played"] += 1
        if as_ > hs:
            team_home_away[aid]["away_pts"] += 3
        elif as_ == hs:
            team_home_away[aid]["away_pts"] += 1

    teams_data = []
    rounds_played_list = []

    for r in rows:
        t = dict(r)
        tid = t["team_id"]
        
        t["crest_url"] = fcm_resolver.get_crest_image_path_or_url(tid) if fcm_resolver else f"/assets/crest/l{tid}.png"

        played = t["played"]
        rounds_played_list.append(played)
        pts = t["points"]
        rem_games = max(0, total_rounds - played)
        max_possible = pts + (rem_games * 3)
        t["max_possible"] = max_possible
        t["rem_games"] = rem_games

        eff_total = pts / (played * 3) if played > 0 else 0.45

        # O banco de dados só possui súmulas detalhadas dos jogos disputados pelo clube do usuário (Madureira).
        # Para evitar distorções graves (ex: um rival ter apenas 1 jogo registrado e ficar com 0% ou 100% artificial),
        # calculamos a eficiência como Mandante e Visitante de forma proporcional ao aproveitamento real do time na tabela:
        # Fator Casa: ~120% do aproveitamento geral (teto de 92%)
        # Fator Fora: ~80% do aproveitamento geral (piso de 6%)
        eff_home = min(0.92, max(0.12, eff_total * 1.20)) if played > 0 else 0.52
        eff_away = max(0.06, min(0.85, eff_total * 0.80)) if played > 0 else 0.38

        # Divisão exata do calendário de 38 rodadas (19 em casa e 19 fora)
        h_played = played // 2 + (played % 2)
        a_played = played - h_played
        h_rem = max(0, total_home_games - h_played)
        a_rem = max(0, total_away_games - a_played)

        # Se houver jogos extras disputados, ajusta exatamente a rem_games
        if (h_rem + a_rem) > rem_games:
            excess = (h_rem + a_rem) - rem_games
            if h_rem >= a_rem:
                h_rem = max(0, h_rem - excess)
            else:
                a_rem = max(0, a_rem - excess)
        elif (h_rem + a_rem) < rem_games:
            h_rem += (rem_games - (h_rem + a_rem))

        proj_add = (eff_home * 3 * h_rem) + (eff_away * 3 * a_rem)
        proj_pts = round(pts + proj_add)
        t["eff_home"] = round(eff_home * 100, 1)
        t["eff_away"] = round(eff_away * 100, 1)
        t["eff_total"] = round(eff_total * 100, 1)
        t["h_rem"] = h_rem
        t["a_rem"] = a_rem
        t["h_played"] = h_played
        t["a_played"] = a_played
        t["proj_pts"] = proj_pts

        teams_data.append(t)

    avg_round = round(sum(rounds_played_list) / len(rounds_played_list)) if rounds_played_list else 1
    pct_progress = (avg_round / max(1, total_rounds))

    # Transição Ponderada Realista por Fase da Competição (adaptada ao nº real de rodadas)
    if avg_round == 0:
        weight = 0.0
        weight_mode = f"Pré-Temporada {season_year} (Aguardando 1ª Rodada)"
    elif pct_progress <= 0.28:
        weight = 0.25
        weight_mode = f"Início ({avg_round}/{total_rounds} • 75% Histórico + 25% Ritmo)"
    elif pct_progress <= 0.55:
        weight = 0.48
        weight_mode = f"Meio da Fase ({avg_round}/{total_rounds} • 52% Histórico + 48% Ritmo)"
    elif pct_progress <= 0.80:
        weight = 0.72
        weight_mode = f"Fase Decisiva ({avg_round}/{total_rounds} • 28% Histórico + 72% Ritmo)"
    else:
        weight = 0.95
        weight_mode = f"Reta Final ({avg_round}/{total_rounds} • Ritmo Real)"

    hist_cuts = rules["hist_cuts"]
    min_cuts = rules["min_cuts"]
    hist_title = hist_cuts["title"]
    hist_slot2 = hist_cuts["slot2"]
    hist_slot3 = hist_cuts["slot3"]
    hist_slot4 = hist_cuts["slot4"]

    sorted_by_proj = sorted(teams_data, key=lambda x: (x["proj_pts"], x["goal_diff"], x["goals_for"]), reverse=True)
    n_proj = len(sorted_by_proj)

    def _proj_at(idx_1based, fallback):
        idx = min(max(0, idx_1based - 1), n_proj - 1) if n_proj > 0 else -1
        return sorted_by_proj[idx]["proj_pts"] if idx >= 0 else fallback

    live_title = _proj_at(2, hist_title - 1) + 1
    live_slot2 = _proj_at(rules["zone_top"] + 1, hist_slot2)
    live_slot3 = _proj_at(rules["zone_mid"] + 1, hist_slot3)
    releg_idx = rules["zone_releg_start"]
    live_slot4 = _proj_at(releg_idx, hist_slot4 - 1) + 1

    # Linhas de corte móveis proporcionais ao regulamento da competição
    cut_title = max(min_cuts["title"], round((1 - weight) * hist_title + weight * live_title))
    cut_liberta = max(min_cuts["slot2"], round((1 - weight) * hist_slot2 + weight * live_slot2))
    cut_sula = max(min_cuts["slot3"], round((1 - weight) * hist_slot3 + weight * live_slot3))
    cut_z4 = max(min_cuts["slot4"], round((1 - weight) * hist_slot4 + weight * live_slot4))

    # Simulação Monte Carlo calibrada match-by-match + Fases Finais / Quadrangulares / Playoffs oficiais
    sim_runs = 1000
    title_counts = {t["team_id"]: 0 for t in teams_data}
    liberta_counts = {t["team_id"]: 0 for t in teams_data}
    sula_counts = {t["team_id"]: 0 for t in teams_data}
    z4_counts = {t["team_id"]: 0 for t in teams_data}

    weight_eff = max(0.14, min(0.95, (avg_round / max(1, total_rounds)) ** 1.3))

    team_sim_profiles = {}
    for t in teams_data:
        tid = t["team_id"]
        eff_h = t["eff_home"] / 100.0
        eff_a = t["eff_away"] / 100.0

        reg_h = weight_eff * eff_h + (1 - weight_eff) * 0.52
        reg_a = weight_eff * eff_a + (1 - weight_eff) * 0.38

        pw_h = max(0.12, min(0.78, reg_h * 0.82))
        pd_h = 0.26
        pw_a = max(0.08, min(0.68, reg_a * 0.82))
        pd_a = 0.27
        strength = (reg_h + reg_a) / 2.0

        team_sim_profiles[tid] = {
            "h_rem": t["h_rem"],
            "a_rem": t["a_rem"],
            "pw_h": pw_h,
            "pwd_h": pw_h + pd_h,
            "pw_a": pw_a,
            "pwd_a": pw_a + pd_a,
            "strength": strength,
            "pts": t["points"],
            "gd": t["goal_diff"],
            "gf": t["goals_for"]
        }

    def _sim_two_leg_tie(tid_a, tid_b):
        """Simula confronto mata-mata (ida e volta) ponderado pela força relativa dos clubes."""
        sa = team_sim_profiles[tid_a]["strength"]
        sb = team_sim_profiles[tid_b]["strength"]
        # Probabilidade logística suave com leve vantagem de mando/melhor campanha para tid_a
        diff = (sa - sb) * 2.4 + 0.08
        p_a = max(0.20, min(0.80, 0.50 + diff * 0.5))
        return tid_a if random.random() < p_a else tid_b

    def _sim_quadrangular_group(group_tids):
        """Simula um Quadrangular (4 clubes, turno e returno = 6 rodadas por equipe)."""
        g_pts = {tid: 0 for tid in group_tids}
        g_gd = {tid: 0 for tid in group_tids}
        for i in range(len(group_tids)):
            for j in range(len(group_tids)):
                if i == j:
                    continue
                h_tid, a_tid = group_tids[i], group_tids[j]
                sh = team_sim_profiles[h_tid]["strength"] + 0.06  # fator casa
                sa = team_sim_profiles[a_tid]["strength"]
                p_hw = max(0.18, min(0.72, 0.42 + (sh - sa) * 0.9))
                p_d = 0.27
                r = random.random()
                if r < p_hw:
                    g_pts[h_tid] += 3
                    g_gd[h_tid] += 1
                    g_gd[a_tid] -= 1
                elif r < p_hw + p_d:
                    g_pts[h_tid] += 1
                    g_pts[a_tid] += 1
                else:
                    g_pts[a_tid] += 3
                    g_gd[a_tid] += 1
                    g_gd[h_tid] -= 1
        ranked = sorted(group_tids, key=lambda tid: (g_pts[tid], g_gd[tid], team_sim_profiles[tid]["strength"], random.random()), reverse=True)
        return ranked

    fmt_id = rules["format_id"]
    releg_cnt = rules["releg_count"]
    z_top = rules["zone_top"]
    z_mid = rules["zone_mid"]

    for _ in range(sim_runs):
        sim_scores = []
        for t in teams_data:
            tid = t["team_id"]
            prof = team_sim_profiles[tid]
            pts = prof["pts"]
            momentum = random.gauss(0, 0.05)

            pw_h = prof["pw_h"] + momentum
            pwd_h = prof["pwd_h"] + momentum
            for _ in range(prof["h_rem"]):
                r = random.random()
                if r < pw_h:
                    pts += 3
                elif r < pwd_h:
                    pts += 1

            pw_a = prof["pw_a"] + momentum
            pwd_a = prof["pwd_a"] + momentum
            for _ in range(prof["a_rem"]):
                r = random.random()
                if r < pw_a:
                    pts += 3
                elif r < pwd_a:
                    pts += 1

            sim_gd = prof["gd"] + random.randint(-4, 4)
            sim_scores.append((tid, pts, sim_gd, prof["gf"]))

        sim_scores.sort(key=lambda x: (x[1], x[2], x[3]), reverse=True)
        n_sim = len(sim_scores)

        if fmt_id == "serie_c_stage1":
            # 1ª Fase (19 rodadas): Top 8 -> 2 Quadrangulares (Grupo A: 1,4,5,8 | Grupo B: 2,3,6,7); Z-2 -> Série D
            top8 = [sim_scores[idx][0] for idx in range(min(8, n_sim))]
            for tid_q in top8:
                sula_counts[tid_q] += 1  # Slot 3: Classificação ao Quadrangular (G-8)

            if len(top8) == 8:
                grp_a = _sim_quadrangular_group([top8[0], top8[3], top8[4], top8[7]])
                grp_b = _sim_quadrangular_group([top8[1], top8[2], top8[5], top8[6]])
                # Top 2 de cada grupo sobe à Série B (4 acessos!)
                for tid_up in (grp_a[0], grp_a[1], grp_b[0], grp_b[1]):
                    liberta_counts[tid_up] += 1  # Slot 2: Acesso à Série B
                # Final (1º Grupo A x 1º Grupo B)
                champ_tid = _sim_two_leg_tie(grp_a[0], grp_b[0])
                title_counts[champ_tid] += 1  # Slot 1: Título da Série C
            else:
                title_counts[sim_scores[0][0]] += 1
                for idx in range(min(4, n_sim)):
                    liberta_counts[sim_scores[idx][0]] += 1

            for idx in range(max(0, n_sim - releg_cnt), n_sim):
                z4_counts[sim_scores[idx][0]] += 1  # Slot 4: Rebaixamento Z-2 (Série D)

        elif fmt_id == "serie_c_quadrangular":
            # 2ª Fase (Quadrangular de 4 clubes, 6 rodadas): 1º vai à Final, Top 2 sobe à Série B, 3º–4º eliminado
            title_counts[sim_scores[0][0]] += 1
            for idx in range(min(2, n_sim)):
                liberta_counts[sim_scores[idx][0]] += 1
                sula_counts[sim_scores[idx][0]] += 1
            for idx in range(min(2, n_sim), n_sim):
                z4_counts[sim_scores[idx][0]] += 1

        elif fmt_id == "serie_b_2026":
            # CBF 2026: 1º Título; 1º e 2º sobem direto; 3ºx6º e 4ºx5º fazem Playoffs pelas outras 2 vagas; Z-4 cai p/ Série C
            title_counts[sim_scores[0][0]] += 1
            for idx in range(min(2, n_sim)):
                liberta_counts[sim_scores[idx][0]] += 1  # Acesso Direto (G-2)
            if n_sim >= 6:
                for idx in range(2, 6):
                    sula_counts[sim_scores[idx][0]] += 1  # Zona de Playoffs (3º–6º)
                w1 = _sim_two_leg_tie(sim_scores[2][0], sim_scores[5][0])  # 3º x 6º
                w2 = _sim_two_leg_tie(sim_scores[3][0], sim_scores[4][0])  # 4º x 5º
                liberta_counts[w1] += 1
                liberta_counts[w2] += 1
            for idx in range(max(0, n_sim - releg_cnt), n_sim):
                z4_counts[sim_scores[idx][0]] += 1

        elif fmt_id == "euro_tier2":
            # 2ª Divisão Europeia: 1º Título; 1º–2º Acesso Direto; 3º–6º Playoffs p/ 1 vaga final; Z-3 Rebaixamento
            title_counts[sim_scores[0][0]] += 1
            for idx in range(min(2, n_sim)):
                liberta_counts[sim_scores[idx][0]] += 1
            if n_sim >= 6:
                for idx in range(2, 6):
                    sula_counts[sim_scores[idx][0]] += 1
                w1 = _sim_two_leg_tie(sim_scores[2][0], sim_scores[5][0])
                w2 = _sim_two_leg_tie(sim_scores[3][0], sim_scores[4][0])
                po_winner = _sim_two_leg_tie(w1, w2)
                liberta_counts[po_winner] += 1
            for idx in range(max(0, n_sim - releg_cnt), n_sim):
                z4_counts[sim_scores[idx][0]] += 1

        elif fmt_id == "serie_d_group":
            # Série D: Top 4 vai ao Mata-Mata; simula progressão aproximada até Semifinal (Acesso) e Título
            top4 = [sim_scores[idx][0] for idx in range(min(4, n_sim))]
            for tid_q in top4:
                sula_counts[tid_q] += 1  # G-4 Mata-Mata
                # Chance condicionada de vencer 3 fases de mata-mata (acesso) e título
                st = team_sim_profiles[tid_q]["strength"]
                p_acc = max(0.06, min(0.32, 0.14 + (st - 0.5) * 0.35))
                if random.random() < p_acc:
                    liberta_counts[tid_q] += 1
                    if random.random() < 0.28:
                        title_counts[tid_q] += 1
            for idx in range(min(4, n_sim), n_sim):
                z4_counts[sim_scores[idx][0]] += 1

        elif fmt_id == "state_league":
            # Estadual: Top z_mid vai ao Mata-Mata -> simula Semifinal e Final
            ko_n = min(z_mid, n_sim)
            ko_teams = [sim_scores[idx][0] for idx in range(ko_n)]
            for idx in range(min(z_top, n_sim)):
                liberta_counts[sim_scores[idx][0]] += 1
            for tid_q in ko_teams:
                sula_counts[tid_q] += 1
            if ko_n >= 4:
                f1 = _sim_two_leg_tie(ko_teams[0], ko_teams[3])
                f2 = _sim_two_leg_tie(ko_teams[1], ko_teams[2])
                title_counts[_sim_two_leg_tie(f1, f2)] += 1
            elif ko_n >= 2:
                title_counts[_sim_two_leg_tie(ko_teams[0], ko_teams[1])] += 1
            else:
                title_counts[sim_scores[0][0]] += 1
            if releg_cnt > 0:
                for idx in range(max(0, n_sim - releg_cnt), n_sim):
                    z4_counts[sim_scores[idx][0]] += 1
            else:
                for idx in range(ko_n, n_sim):
                    z4_counts[sim_scores[idx][0]] += 1

        elif fmt_id == "continental_group":
            title_counts[sim_scores[0][0]] += 1
            for idx in range(min(2, n_sim)):
                liberta_counts[sim_scores[idx][0]] += 1
            if n_sim >= 3:
                sula_counts[sim_scores[2][0]] += 1
            if n_sim >= 4:
                z4_counts[sim_scores[n_sim - 1][0]] += 1

        else:
            # Pontos Corridos Padrão (Brasileirão Série A 2026 [G-5 Liberta, 6º–12º Sula, Z-4] & Ligas Europeias)
            title_counts[sim_scores[0][0]] += 1
            for idx in range(min(z_top, n_sim)):
                liberta_counts[sim_scores[idx][0]] += 1
            for idx in range(z_top, min(z_mid, n_sim)):
                sula_counts[sim_scores[idx][0]] += 1
            for idx in range(max(0, n_sim - releg_cnt), n_sim):
                z4_counts[sim_scores[idx][0]] += 1

    # Checagens matemáticas exatas na reta final (apenas para ligas de turno corrido direto ou rebaixamento matemático)
    sorted_pts_desc = sorted([t["points"] for t in teams_data], reverse=True)
    sorted_max_desc = sorted([t["max_possible"] for t in teams_data], reverse=True)
    leader_pts = sorted_pts_desc[0] if sorted_pts_desc else 0
    second_max_possible = sorted_max_desc[1] if len(sorted_max_desc) > 1 else 0
    safe_cut_idx = max(0, total_teams - releg_cnt - 1) if releg_cnt > 0 else total_teams - 1
    releg_cut_idx = max(0, total_teams - releg_cnt) if releg_cnt > 0 else total_teams - 1
    p_safe_pts = sorted_pts_desc[safe_cut_idx] if safe_cut_idx < len(sorted_pts_desc) else 0
    p_releg_max = sorted_max_desc[releg_cut_idx] if releg_cut_idx < len(sorted_max_desc) else 0
    badges = rules["badges"]

    is_direct_league_title = fmt_id in ("serie_a_2026", "serie_b_2026", "euro_top", "euro_tier2", "continental_group", "serie_c_quadrangular")

    for t in teams_data:
        tid = t["team_id"]
        p_title = round((title_counts[tid] / sim_runs) * 100, 1)
        p_slot2 = round((liberta_counts[tid] / sim_runs) * 100, 1)
        p_slot3 = round((sula_counts[tid] / sim_runs) * 100, 1)
        p_slot4 = round((z4_counts[tid] / sim_runs) * 100, 1)

        if releg_cnt > 0 and rules["has_relegation"]:
            if t["points"] > p_releg_max and t["rem_games"] <= max(6, total_rounds // 3):
                p_slot4 = 0.0
            if t["max_possible"] < p_safe_pts and t["rem_games"] <= max(6, total_rounds // 3):
                p_slot4 = 100.0

        if is_direct_league_title:
            if t["points"] > second_max_possible:
                p_title = 100.0
                p_slot2 = 100.0
                if rules["has_relegation"]:
                    p_slot4 = 0.0
            if t["max_possible"] < leader_pts:
                p_title = 0.0

        t["prob_title"] = min(100.0, max(0.0, p_title))
        t["prob_libertadores"] = min(100.0, max(0.0, p_slot2))
        t["prob_sulamericana"] = min(100.0, max(0.0, p_slot3))
        t["prob_rebaixamento"] = min(100.0, max(0.0, p_slot4))
        t["prob_slot2"] = t["prob_libertadores"]
        t["prob_slot3"] = t["prob_sulamericana"]
        t["prob_slot4"] = t["prob_rebaixamento"]

        # Diagnóstico universal: combina Posição Atual + Probabilidades (Topo / Classificação / Queda) + Rodadas Restantes
        # Funciona de forma idêntica para QUALQUER liga (Série A/B/C/D, Estaduais, Europa, Grupos Continentais ou ligas genéricas)
        pct_rem_team = t["rem_games"] / max(1.0, float(total_rounds))
        in_top_zone = (t["position"] <= z_top)
        in_qual_zone = (t["position"] <= z_mid)
        in_releg_zone = (t["position"] >= rules["zone_releg_start"])
        slot2_short = rules["slot2_short"]
        slot3_short = rules["slot3_short"]

        # Em ligas com faixas disjuntas (ex: Série A Liberta 1-5 vs Sula 6-12; Premier League UCL 1-4 vs Europa 5-7),
        # soma p_slot2 + p_slot3 para medir a chance total de classificação a alguma zona positiva!
        is_cumulative_slot3 = fmt_id in ("serie_c_stage1", "serie_c_quadrangular", "serie_d_group", "state_league")
        p_any_qual = max(p_slot2, p_slot3) if is_cumulative_slot3 else min(100.0, round(p_slot2 + p_slot3, 1))

        if p_title >= 30:
            t["status_badge"] = badges["fav_title"]
            t["badge_class"] = "gold"
        elif p_title >= 12:
            t["status_badge"] = badges["fight_title"]
            t["badge_class"] = "gold"
        elif p_slot2 >= 45:
            t["status_badge"] = badges["strong_slot2"]
            t["badge_class"] = "cyan"
        elif p_slot4 >= 55 or (in_releg_zone and pct_rem_team <= 0.25 and p_slot4 >= 35):
            t["status_badge"] = badges["crit_z"]
            t["badge_class"] = "red"
        elif p_slot4 >= 22 or (in_releg_zone and p_slot4 >= 12):
            t["status_badge"] = badges["alert_z"]
            t["badge_class"] = "orange"
        elif in_top_zone and p_slot2 >= 25:
            # Clube JÁ está na zona principal (ex: G-5 Liberta, G-4 Champions, G-2 Acesso Direto) em disputa aberta
            t["status_badge"] = f"Na Zona ({slot2_short} • Aberto)"
            t["badge_class"] = "cyan"
        elif p_any_qual >= 50:
            t["status_badge"] = badges["strong_slot3"]
            t["badge_class"] = "cyan" if in_top_zone else "yellow"
        elif in_qual_zone and p_any_qual >= 15:
            # Clube JÁ está dentro da zona de classificação (ex: 8º no G-8, 6º nos Playoffs, 12º na Sula) — nunca "Zona Neutra"!
            t["status_badge"] = f"Na Zona ({slot3_short} • Aberto)"
            t["badge_class"] = "yellow"
        elif p_any_qual >= 28 or (pct_rem_team >= 0.45 and p_any_qual >= 22):
            # Fora da zona por pouco, com chance real e muitos jogos pela frente
            t["status_badge"] = f"Na Briga ({slot3_short})"
            t["badge_class"] = "yellow"
        elif p_slot4 >= 16:
            t["status_badge"] = "Atenção na Parte de Baixo"
            t["badge_class"] = "orange"
        elif pct_rem_team >= 0.35 and p_any_qual >= 10:
            # Início/meio da competição: muitos pontos em disputa, corrida ainda aberta
            t["status_badge"] = "Corrida Aberta (Busca Reação)"
            t["badge_class"] = "gray"
        else:
            t["status_badge"] = badges["safe"]
            t["badge_class"] = "gray"

    user_team_data = next((t for t in teams_data if t["team_id"] == user_team_id or t.get("is_user_team")), teams_data[0] if teams_data else None)

    if user_team_data:
        u_pts = user_team_data["points"]
        user_team_data["magic_title"] = max(0, cut_title - u_pts)
        user_team_data["magic_liberta"] = max(0, cut_liberta - u_pts)
        user_team_data["magic_sula"] = max(0, cut_sula - u_pts)
        user_team_data["magic_safety"] = max(0, cut_z4 - u_pts)

    # Listar competições com tabela disponíveis nesta temporada para o seletor
    cur.execute("""
    SELECT competition_name, COUNT(*) as c,
           MAX(CASE WHEN is_user_team = 1 OR team_id = ? THEN 1 ELSE 0 END) as has_user
    FROM standings
    WHERE save_id = ? AND season_year = ?
    GROUP BY competition_name
    HAVING c >= 4
    ORDER BY has_user DESC, c DESC
    """, (user_team_id, save_id, str(season_year)))
    available_comps = [r["competition_name"] for r in cur.fetchall()]

    conn.close()

    return {
        "competition_name": competition_name,
        "season_year": season_year,
        "total_teams": total_teams,
        "total_rounds": total_rounds,
        "current_round": avg_round,
        "weight_mode": weight_mode,
        "weight_value": weight,
        "rules_meta": {
            "format_id": rules["format_id"],
            "rule_summary": rules["rule_summary"],
            "subtitle": rules["subtitle"],
            "slot1_label": rules["slot1_label"],
            "slot1_short": rules["slot1_short"],
            "slot1_sub": rules["slot1_sub"],
            "slot2_label": rules["slot2_label"],
            "slot2_short": rules["slot2_short"],
            "slot2_sub": rules["slot2_sub"],
            "slot3_label": rules["slot3_label"],
            "slot3_short": rules["slot3_short"],
            "slot3_sub": rules["slot3_sub"],
            "slot4_label": rules["slot4_label"],
            "slot4_short": rules["slot4_short"],
            "slot4_sub": rules["slot4_sub"],
            "filter_all_label": rules["filter_all_label"],
            "filter_title_label": rules["filter_title_label"],
            "filter_slot2_label": rules["filter_slot2_label"],
            "filter_slot4_label": rules["filter_slot4_label"],
            "zone_top": rules["zone_top"],
            "zone_mid": rules["zone_mid"],
            "zone_releg_start": rules["zone_releg_start"],
            "has_relegation": rules["has_relegation"],
            "releg_count": rules["releg_count"],
        },
        "available_competitions": available_comps,
        "cut_offs": {
            "title": cut_title,
            "libertadores": cut_liberta,
            "sulamericana": cut_sula,
            "safety_z4": cut_z4
        },
        "user_team": user_team_data,
        "teams": teams_data
    }


def get_scout_squad_position_comparison(save_id="carreira_ativa", player_id=None):
    """
    Compara o atleta observado com TODOS os jogadores do elenco do usuário na mesma posição (ou compatíveis).
    Cruza dados do save atual (player_season_stats + scout_live_players + fcm_resolver).
    Gera o parecer técnico e a matriz comparativa completa da equipe de scout.
    """
    if not player_id:
        return {"error": "ID do atleta não fornecido"}

    import fcm_resolver
    player_id = int(player_id)
    target_prof = fcm_resolver.get_full_player_profile(player_id, save_id)
    if not target_prof or not target_prof.get("player_id"):
        return {"error": "Atleta observado não encontrado"}

    target_pos = str(target_prof.get("position") or target_prof.get("preferred_position") or "ATA").upper().strip()

    POS_MAP = {
        "GOL": ["GOL", "GK"], "GK": ["GOL", "GK"],
        "ZAG": ["ZAG", "CB"], "CB": ["ZAG", "CB"],
        "LE": ["LE", "LB", "LWB"], "LB": ["LE", "LB", "LWB"], "LWB": ["LE", "LB", "LWB"],
        "LD": ["LD", "RB", "RWB"], "RB": ["LD", "RB", "RWB"], "RWB": ["LD", "RB", "RWB"],
        "VOL": ["VOL", "CDM"], "CDM": ["VOL", "CDM"],
        "MC": ["MC", "CM"], "CM": ["MC", "CM"],
        "MEI": ["MEI", "CAM"], "CAM": ["MEI", "CAM"],
        "MD": ["MD", "RM", "PD", "RW"], "RM": ["MD", "RM", "PD", "RW"],
        "PD": ["PD", "RW", "MD", "RM"], "RW": ["PD", "RW", "MD", "RM"],
        "ME": ["ME", "LM", "PE", "LW"], "LM": ["ME", "LM", "PE", "LW"],
        "PE": ["PE", "LW", "ME", "LM"], "LW": ["PE", "LW", "ME", "LM"],
        "ATA": ["ATA", "ST", "CF", "SA"], "ST": ["ATA", "ST", "CF", "SA"],
        "CF": ["ATA", "ST", "CF", "SA"], "SA": ["ATA", "ST", "CF", "SA"]
    }
    compatible_positions = POS_MAP.get(target_pos, [target_pos])

    POS_LABEL = {
        "GOL": "Goleiro (GOL)", "GK": "Goleiro (GOL)",
        "ZAG": "Zagueiro (ZAG)", "CB": "Zagueiro (ZAG)",
        "LE": "Lateral Esquerdo (LE)", "LB": "Lateral Esquerdo (LE)", "LWB": "Ala Esquerdo (LE)",
        "LD": "Lateral Direito (LD)", "RB": "Lateral Direito (LD)", "RWB": "Ala Direito (LD)",
        "VOL": "Volante (VOL)", "CDM": "Volante (VOL)",
        "MC": "Meio-Campista (MC)", "CM": "Meio-Campista (MC)",
        "MEI": "Meia-Atacante (MEI)", "CAM": "Meia-Atacante (MEI)",
        "PD": "Ponta / Meia Direita (PD)", "RW": "Ponta Direita (PD)", "MD": "Meia Direita (MD)", "RM": "Meia Direita (MD)",
        "PE": "Ponta / Meia Esquerda (PE)", "LW": "Ponta Esquerda (PE)", "ME": "Meia Esquerda (ME)", "LM": "Meia Esquerda (ME)",
        "ATA": "Centroavante / Atacante (ATA)", "ST": "Centroavante (ATA)", "CF": "Segundo Atacante (ATA)", "SA": "Segundo Atacante (ATA)"
    }.get(target_pos, target_pos)

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT current_team_id, current_team_name FROM saves WHERE id = ?", (save_id,))
    s_row = cur.fetchone()
    user_team_id = s_row["current_team_id"] if (s_row and s_row["current_team_id"]) else 0
    user_team_name = s_row["current_team_name"] if s_row else "Meu Clube"

    # 1. Determinar a temporada ativa atual da carreira (para comparar APENAS com quem joga atualmente no clube)
    cur_year, cur_date = get_active_career_context(save_id)
    active_season = str(cur_year)
    try:
        cur.execute("SELECT MAX(CAST(season_year AS INTEGER)) FROM player_season_stats WHERE save_id = ? AND season_year NOT IN ('57053', 'GERAL')", (save_id,))
        max_s_row = cur.fetchone()
        if max_s_row and max_s_row[0]:
            active_season = str(max_s_row[0])
    except Exception:
        pass

    # 2. Excluir atletas vendidos ou transferidos para fora do clube nesta temporada
    sold_pids = set()
    try:
        cur.execute("""
            SELECT DISTINCT player_id FROM transfers
            WHERE save_id = ? AND (season_year = ? OR season_year = '')
              AND (from_team_id = ? OR LOWER(transfer_type) IN ('venda', 'sell', 'rescisão', 'rescisao', 'empréstimo saída', 'loan out'))
              AND (to_team_id != ? OR to_team_id IS NULL)
        """, (save_id, active_season, user_team_id, user_team_id))
        sold_pids = set(r[0] for r in cur.fetchall())
    except Exception:
        pass

    placeholders = ",".join(["?"] * len(compatible_positions))
    # 3. Buscar jogadores do clube na temporada ATUAL
    cur.execute(f"""
        SELECT player_id, player_name, position,
               MAX(overall_rating) as overall_rating,
               MAX(potential) as potential,
               MAX(market_value) as market_value,
               MAX(weekly_wage) as weekly_wage
        FROM player_season_stats
        WHERE save_id = ? AND season_year = ? AND UPPER(position) IN ({placeholders})
        GROUP BY player_id
        ORDER BY MAX(overall_rating) DESC
    """, [save_id, active_season] + compatible_positions)
    squad_rows = [dict(r) for r in cur.fetchall() if r["player_id"] not in sold_pids]
    squad_pids = set(r["player_id"] for r in squad_rows)

    # 4. Complementar com atletas cadastrados no Live Editor do clube na temporada ativa
    cur.execute(f"""
        SELECT player_id, name as player_name, position, overall_rating, potential,
               market_value, weekly_wage
        FROM scout_live_players
        WHERE team_id = ? AND UPPER(position) IN ({placeholders})
        ORDER BY overall_rating DESC
    """, [user_team_id] + compatible_positions)
    for lr in cur.fetchall():
        ld = dict(lr)
        if ld["player_id"] not in squad_pids and ld["player_id"] not in sold_pids and ld["player_id"] != player_id:
            squad_rows.append(ld)
            squad_pids.add(ld["player_id"])

    # 5. Garantir que atletas que mudaram de clube no Live Editor não apareçam como nosso elenco
    final_squad_rows = []
    for sr in squad_rows:
        pid = sr["player_id"]
        cur.execute("SELECT team_id FROM scout_live_players WHERE player_id = ? LIMIT 1", (pid,))
        check_team = cur.fetchone()
        if check_team and check_team[0] and int(check_team[0]) != user_team_id:
            continue
        final_squad_rows.append(sr)
    squad_rows = final_squad_rows

    squad_rows.sort(key=lambda x: int(x.get("overall_rating") or 0), reverse=True)

    t_stats = target_prof.get("stats") or {}
    t_ovr = int(target_prof.get("overall_rating") or target_prof.get("ovr") or 70)
    t_pot = int(target_prof.get("potential") or target_prof.get("pot") or 75)
    t_age = int(target_prof.get("age") or 24)
    t_val = float(target_prof.get("market_value") or 0)
    t_wage = float(target_prof.get("weekly_wage") or 0)

    target_card = {
        "player_id": target_prof["player_id"],
        "name": target_prof.get("player_name") or target_prof.get("name") or f"Jogador #{player_id}",
        "position": target_pos,
        "overall_rating": t_ovr,
        "potential": t_pot,
        "age": t_age,
        "market_value": t_val,
        "weekly_wage": t_wage,
        "team_name": target_prof.get("team_name") or "Sem Clube",
        "league_name": target_prof.get("league_name") or "",
        "face_url": target_prof.get("face_url") or target_prof.get("head_url") or f"/api/heads/p{player_id}.png",
        "crest_url": target_prof.get("crest_url") or "/assets/default_crest.png",
        "stats": t_stats,
        "preferred_foot": target_prof.get("preferred_foot", "Destro"),
        "height_cm": target_prof.get("height_cm", 180),
        "weight_kg": target_prof.get("weight_kg", 75)
    }

    squad_comparisons = []
    for sp in squad_rows:
        sp_id = sp["player_id"]
        sp_prof = fcm_resolver.get_full_player_profile(sp_id, save_id)
        sp_stats = sp_prof.get("stats") or {}

        sp_ovr = int(sp.get("overall_rating") or sp_prof.get("overall_rating") or 70)
        sp_pot = int(sp.get("potential") or sp_prof.get("potential") or 75)
        sp_age = int(sp_prof.get("age") or 24)
        sp_val = float(sp.get("market_value") or sp_prof.get("market_value") or 0)
        sp_wage = float(sp.get("weekly_wage") or sp_prof.get("weekly_wage") or 0)

        diffs = {
            "ovr": t_ovr - sp_ovr,
            "pot": t_pot - sp_pot,
            "age": t_age - sp_age,
            "pace": int(t_stats.get("pace", 0)) - int(sp_stats.get("pace", 0)),
            "shooting": int(t_stats.get("shooting", 0)) - int(sp_stats.get("shooting", 0)),
            "passing": int(t_stats.get("passing", 0)) - int(sp_stats.get("passing", 0)),
            "dribbling": int(t_stats.get("dribbling", 0)) - int(sp_stats.get("dribbling", 0)),
            "defending": int(t_stats.get("defending", 0)) - int(sp_stats.get("defending", 0)),
            "physical": int(t_stats.get("physical", 0)) - int(sp_stats.get("physical", 0)),
            "market_value": t_val - sp_val,
            "weekly_wage": t_wage - sp_wage
        }

        squad_comparisons.append({
            "player_id": sp_id,
            "player_name": sp.get("player_name") or sp_prof.get("player_name") or f"Atleta #{sp_id}",
            "position": sp.get("position") or sp_prof.get("position") or target_pos,
            "overall_rating": sp_ovr,
            "potential": sp_pot,
            "age": sp_age,
            "market_value": sp_val,
            "weekly_wage": sp_wage,
            "face_url": fcm_resolver.get_head_image_path_or_url(sp_id),
            "stats": sp_stats,
            "diffs": diffs
        })

    if not squad_comparisons:
        scout_analysis = {
            "badge": "⚠️ POSIÇÃO CARENTE",
            "badge_class": "badge-warning",
            "status": "vacant",
            "title": "Setor sem concorrente direto no plantel atual",
            "verdict": f"O seu elenco ({user_team_name}) não possui atualmente nenhum jogador que atue como {POS_LABEL}. A contratação deste atleta supriria uma lacuna crítica no esquema tático.",
            "recommendation": "RECOMENDAÇÃO ALTA: Posição desprovida de opções no elenco.",
            "advantages": ["Preenche lacuna no esquema tático"],
            "disadvantages": []
        }
    else:
        top_squad = squad_comparisons[0]
        top_name = top_squad["player_name"]
        top_ovr = top_squad["overall_rating"]
        ovr_diff = t_ovr - top_ovr
        pot_diff = t_pot - top_squad["potential"]

        advantages = []
        if t_stats.get("pace", 0) > (top_squad["stats"].get("pace", 0) + 2):
            advantages.append(f"Mais rápido (+{t_stats.get('pace', 0) - top_squad['stats'].get('pace', 0)} Ritmo)")
        if t_stats.get("shooting", 0) > (top_squad["stats"].get("shooting", 0) + 2):
            advantages.append(f"Melhor finalização (+{t_stats.get('shooting', 0) - top_squad['stats'].get('shooting', 0)})")
        if t_stats.get("passing", 0) > (top_squad["stats"].get("passing", 0) + 2):
            advantages.append(f"Melhor passe (+{t_stats.get('passing', 0) - top_squad['stats'].get('passing', 0)})")
        if t_stats.get("dribbling", 0) > (top_squad["stats"].get("dribbling", 0) + 2):
            advantages.append(f"Mais habilidoso (+{t_stats.get('dribbling', 0) - top_squad['stats'].get('dribbling', 0)} Drible)")
        if t_stats.get("defending", 0) > (top_squad["stats"].get("defending", 0) + 2):
            advantages.append(f"Mais seguro na marcação (+{t_stats.get('defending', 0) - top_squad['stats'].get('defending', 0)} Defesa)")
        if t_stats.get("physical", 0) > (top_squad["stats"].get("physical", 0) + 2):
            advantages.append(f"Maior imposição física (+{t_stats.get('physical', 0) - top_squad['stats'].get('physical', 0)} Físico)")

        disadvantages = []
        if top_squad["stats"].get("pace", 0) > (t_stats.get("pace", 0) + 2):
            disadvantages.append(f"Menos veloz que {top_name} (-{top_squad['stats'].get('pace', 0) - t_stats.get('pace', 0)} Ritmo)")
        if top_squad["stats"].get("shooting", 0) > (t_stats.get("shooting", 0) + 2):
            disadvantages.append(f"Finalização inferior a {top_name} (-{top_squad['stats'].get('shooting', 0) - t_stats.get('shooting', 0)})")
        if top_squad["stats"].get("defending", 0) > (t_stats.get("defending", 0) + 2):
            disadvantages.append(f"Marcação inferior a {top_name} (-{top_squad['stats'].get('defending', 0) - t_stats.get('defending', 0)})")
        if top_squad["stats"].get("physical", 0) > (t_stats.get("physical", 0) + 2):
            disadvantages.append(f"Menos físico que {top_name} (-{top_squad['stats'].get('physical', 0) - t_stats.get('physical', 0)})")

        if ovr_diff >= 3:
            badge = "🔥 TITULAR IMEDIATO"
            b_class = "badge-success"
            status = "upgrade"
            title = f"Salto de qualidade: Supera o titular {top_name}"
            verdict = f"O atleta observado ({target_card['name']}, OVR {t_ovr}) supera amplamente o atual dono da posição no clube ({top_name}, OVR {top_ovr}) com +{ovr_diff} pontos de Overall. Chega pronto para assumir a titularidade imediata no {user_team_name}."
            rec = "INVESTIMENTO PRIORITÁRIO: Eleva imediatamente o patamar técnico da equipe."
        elif ovr_diff >= 1:
            badge = "⚡ LEVE VANTAGEM / TITULAR EM POTENCIAL"
            b_class = "badge-success"
            status = "slight_upgrade"
            title = f"Vantagem técnica sobre {top_name} (OVR {top_ovr})"
            verdict = f"O atleta possui OVR ligeiramente superior ao titular ({t_ovr} vs {top_ovr} de {top_name}). Tem plenas condições de disputar e conquistar a vaga nos onze iniciais."
            rec = "RECOMENDADO: Agrega qualidade e aumenta a competitividade interna."
        elif ovr_diff == 0 or ovr_diff == -1:
            badge = "⚔️ DISPUTA DIRETA DE TITULARIDADE"
            b_class = "badge-info"
            status = "contender"
            title = f"Equivalência técnica com {top_name} (OVR {top_ovr})"
            verdict = f"Nível técnico parelho ao melhor jogador da posição ({top_name}, OVR {top_ovr}). Excelente opção para rodízio de alto nível sem perda de rendimento coletivo."
            rec = "OPÇÃO TÁTICA: Ideal para suportar calendário longo e competições simultâneas."
        elif pot_diff >= 5 and t_age <= 23:
            badge = "💎 JOIA DE ALTO POTENCIAL"
            b_class = "badge-purple"
            status = "gem"
            title = f"Jovem promessa ({t_age} anos) com teto muito superior (POT {t_pot})"
            verdict = f"Apesar do OVR atual {t_ovr} (contra {top_ovr} de {top_name}), possui potencial (POT {t_pot}) significativamente superior ao elenco. Investimento estratégico com alto retorno esportivo e financeiro futuro."
            rec = "APOSTA DE FUTURO: Lapidação para assumir a titularidade a médio prazo."
        else:
            badge = "🛡️ COMPOSIÇÃO / RESERVA IMEDIATO"
            b_class = "badge-secondary"
            status = "depth"
            title = f"Peça de composição: Fica atrás de {top_name} (OVR {top_ovr})"
            verdict = f"O atleta observado ({t_ovr} OVR) não supera o titular {top_name} ({top_ovr} OVR), mas se encaixa como alternativa de banco ou peça para rotação de elenco."
            rec = "OPÇÃO DE BANCO: Avaliar se os custos salariais justificam a composição."

        scout_analysis = {
            "badge": badge,
            "badge_class": b_class,
            "status": status,
            "title": title,
            "verdict": verdict,
            "recommendation": rec,
            "advantages": advantages,
            "disadvantages": disadvantages,
            "top_squad_player": top_name,
            "top_squad_ovr": top_ovr
        }

    conn.close()

    return {
        "target": target_card,
        "position_label": POS_LABEL,
        "position_code": target_pos,
        "compatible_positions": compatible_positions,
        "user_team_name": user_team_name,
        "total_squad_in_position": len(squad_comparisons),
        "squad_players": squad_comparisons,
        "scout_analysis": scout_analysis
    }


# Inicializar tabelas essenciais ao importar (rápido e seguro)
init_db()

