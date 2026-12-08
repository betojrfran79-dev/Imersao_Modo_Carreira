import os
import glob
import sqlite3
import urllib.request
import json
import re
import game_config

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Caminhos preferenciais do repositório local do usuário (suporta qualquer computador / usuário)
LOCAL_REPO_PATHS = [
    BASE_DIR,
    os.path.expanduser("~/Documents/GitHub/sigalapelota-fcmania"),
    os.path.expanduser("~/Desktop/sigalapelota-fcmania"),
    "C:/Users/Roberto/Documents/GitHub/sigalapelota-fcmania",
    "C:/Users/Roberto/Desktop/sigalapelota-fcmania",
    os.path.join(BASE_DIR, "sigalapelota-fcmania"),
]

DEFAULT_LIVE_EDITOR_HEADS_DIR = game_config.get_default_live_editor_heads_dir()

def get_heads_dir():
    """Retorna o diretório configurado de heads (Live Editor DDS) ou o caminho padrão da edição ativa."""
    try:
        import database
        custom = database.get_app_setting("heads_dir")
        if custom and str(custom).strip():
            cl = str(custom).strip().lower()
            if (game_config.is_fc27() and "26" not in cl) or (not game_config.is_fc27() and "27" not in cl):
                return str(custom).strip()
    except Exception:
        pass
    return game_config.get_default_live_editor_heads_dir()

LIVE_EDITOR_HEADS_DIR = get_heads_dir()

def reset_edition_caches():
    """Limpa caches em RAM e atualiza caminhos ao alternar entre EA FC 26 e EA FC 27."""
    global _PLAYER_CACHE, _TEAM_CACHE, _FCM_DB_PATH, _NAMES_DB, DEFAULT_LIVE_EDITOR_HEADS_DIR, LIVE_EDITOR_HEADS_DIR
    _PLAYER_CACHE.clear()
    _TEAM_CACHE.clear()
    _FCM_DB_PATH = None
    _NAMES_DB = None
    DEFAULT_LIVE_EDITOR_HEADS_DIR = game_config.get_default_live_editor_heads_dir()
    LIVE_EDITOR_HEADS_DIR = get_heads_dir()

def get_repo_dir():
    for p in LOCAL_REPO_PATHS:
        if os.path.exists(p) and os.path.exists(os.path.join(p, "heads")):
            return p
    return BASE_DIR

REPO_DIR = get_repo_dir()
HEADS_DIR = os.path.join(REPO_DIR, "heads") if os.path.exists(os.path.join(REPO_DIR, "heads")) else os.path.join(BASE_DIR, "assets", "heads")
CREST_DIR = os.path.join(REPO_DIR, "crest") if os.path.exists(os.path.join(REPO_DIR, "crest")) else os.path.join(BASE_DIR, "assets", "crest")

def find_dds_head(player_id):
    """
    Verifica se existe miniface gerada em formato DDS ou em cache de PNGs convertidos.
    """
    cache_png = os.path.join(game_config.get_uploads_dir(), "dds_cache", f"p{player_id}.png")
    if os.path.exists(cache_png):
        return cache_png

    active_heads_dir = get_heads_dir()
    if not os.path.exists(active_heads_dir):
        return None
    candidates = [
        os.path.join(active_heads_dir, f"p{player_id}.DDS"),
        os.path.join(active_heads_dir, f"p{player_id}.dds"),
        os.path.join(active_heads_dir, f"p{player_id}.png"),
        os.path.join(active_heads_dir, f"p{player_id}.PNG")
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None

def check_player_has_miniface(player_id):
    """
    Verifica com precisão se o atleta possui uma miniface real (DDS do jogo ou PNG do FC Mania),
    ou se está usando a silhueta padrão notfound.png.
    """
    try:
        pid = int(player_id)
        if pid <= 0:
            return False
        # 1. Checa se tem arquivo DDS no Live Editor heads
        active_heads = get_heads_dir()
        if os.path.exists(active_heads):
            for ext in [".dds", ".DDS", ".png", ".PNG"]:
                if os.path.exists(os.path.join(active_heads, f"p{pid}{ext}")):
                    return True
        # 2. Checa se já tem PNG convertido no cache DDS da edição ativa
        cache_png = os.path.join(game_config.get_uploads_dir(), "dds_cache", f"p{pid}.png")
        if os.path.exists(cache_png):
            return True
        # 3. Checa se existe no repositório local do FC Mania ou pasta assets
        for h_dir in [HEADS_DIR, os.path.join(BASE_DIR, "assets", "heads")]:
            if os.path.exists(os.path.join(h_dir, f"p{pid}.png")):
                return True
        return False
    except Exception:
        return False

# Cache em memória
_PLAYER_CACHE = {}
_TEAM_CACHE = {}
_FCM_DB_PATH = None

def find_fcm_db():
    global _FCM_DB_PATH
    if _FCM_DB_PATH and os.path.exists(_FCM_DB_PATH):
        return _FCM_DB_PATH

    patterns = game_config.get_fcm_db_patterns()
    is_27 = game_config.is_fc27()

    def _matches_edition(db_path):
        bn = os.path.basename(db_path).lower()
        if is_27:
            return ("fcm 27" in bn or "fcm27" in bn) and ("fcm 26" not in bn and "fcm26" not in bn)
        return ("fcm 27" not in bn and "fcm27" not in bn)

    # 1. Prioriza o banco da edição ativa dentro do próprio diretório do app (BASE_DIR)
    for pat in patterns:
        dbs = [d for d in glob.glob(os.path.join(BASE_DIR, pat)) if _matches_edition(d)]
        if dbs:
            dbs.sort(key=lambda x: (os.path.getmtime(x), x), reverse=True)
            _FCM_DB_PATH = dbs[0]
            return _FCM_DB_PATH

    # 2. Procura nos repositórios locais do usuário respeitando o padrão da edição ativa (FC 26 vs FC 27)
    for repo_path in LOCAL_REPO_PATHS:
        if os.path.exists(repo_path):
            for pat in patterns:
                dbs = [d for d in glob.glob(os.path.join(repo_path, pat)) if _matches_edition(d)]
                if dbs:
                    dbs.sort(key=lambda x: (os.path.getmtime(x), x), reverse=True)
                    _FCM_DB_PATH = dbs[0]
                    return _FCM_DB_PATH

    return None

_NAMES_DB = None
def get_fcm_name_dict():
    global _NAMES_DB
    if _NAMES_DB is None:
        json_path = os.path.join(BASE_DIR, game_config.get_fcm_names_filename())
        if not os.path.exists(json_path) and not game_config.is_fc27():
            json_path = os.path.join(BASE_DIR, "FCM_NAMES_DATABASE.json")
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    _NAMES_DB = json.load(f)
            except Exception:
                _NAMES_DB = {}
        else:
            _NAMES_DB = {}
    return _NAMES_DB

def resolve_player_name(player_id, default=""):
    pid_str = str(player_id)
    ndb = get_fcm_name_dict()
    if pid_str in ndb:
        entry = ndb[pid_str]
        if isinstance(entry, dict) and entry.get("name"):
            return entry["name"]
        elif isinstance(entry, str):
            return entry
    return default or f"Jogador #{player_id}"

def resolve_player_info(player_id):
    """
    Busca nome, posição, overall e clube do atleta com base nos dados reais do save / Live Editor.
    (Lembrando: a tabela 'players' em memória do jogo NÃO contém colunas de nome como commonname, firstname ou playername).
    """
    player_id = int(player_id)
    if player_id in _PLAYER_CACHE:
        return _PLAYER_CACHE[player_id]

    vault_db = game_config.get_db_path()
    if os.path.exists(vault_db):
        try:
            conn = sqlite3.connect(vault_db)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
            SELECT player_id, name, position, overall_rating, potential, team_id, team_name
            FROM scout_live_players WHERE player_id = ? LIMIT 1
            """, (player_id,))
            row = cur.fetchone()
            conn.close()
            if row:
                name = str(row["name"] or "").strip()
                if not name or name.startswith("Jogador #"):
                    name = resolve_player_name(player_id, name)
                data = {
                    "player_id": player_id,
                    "player_name": name,
                    "position": row["position"] or "ATA",
                    "ovr": row["overall_rating"] or 75,
                    "pot": row["potential"] or 80,
                    "team_id": row["team_id"] or 0,
                    "team_name": row["team_name"] or "Sem Clube"
                }
                _PLAYER_CACHE[player_id] = data
                return data
        except Exception:
            pass

    # Fallback
    name = resolve_player_name(player_id)
    return {
        "player_id": player_id,
        "player_name": name,
        "position": "ATA",
        "ovr": 75,
        "pot": 80,
        "team_id": 0,
        "team_name": ""
    }

# ==============================================================================
# PLAYSTYLES & TRAITS CONSTANTS (OFICIAL EA SPORTS FC / FC MANIA)
# ==============================================================================
PLAYSTYLE_TRAIT1 = (
    ("Chute colocado", 1),
    ("Cavadinha", 2),
    ("Pombo sem asas", 4),
    ("Bola parada", 8),
    ("Cabeceio Preciso", 16),
    ("Acrobata", 32),
    ("Chute Direto Rasteiro", 64),
    ("Vanguarda", 128),
    ("Passe direto", 256),
    ("Passe guiado", 512),
    ("Passe longo", 1024),
    ("Tiki-taka", 2048),
    ("Passe de GPS", 4096),
    ("Criativo", 8192),
    ("Cercar", 16384),
    ("Barreira", 32768),
    ("Interceptação", 65536),
    ("Antecipação", 131072),
    ("Carrinho limpo", 262144),
    ("Força Aérea", 524288),
    ("Técnica", 1048576),
    ("Veloz", 2097152),
    ("Domínio", 4194304),
    ("Malvadeza", 8388608),
    ("Cabeça fria", 16777216),
    ("Pé de vento", 33554432),
    ("Incansável", 67108864),
    ("Lateral longo", 134217728),
    ("Xerife", 268435456),
    ("Dominância", 536870912),
)

PLAYSTYLE_TRAIT2 = (
    ("Arremesso longo", 1),
    ("Usa os pés", 2),
    ("Saída aérea", 4),
    ("Sai que é sua", 8),
    ("Braço elástico", 16),
    ("Deflector", 32),
)

def decode_playstyles(p):
    """Decodifica PlayStyles normais e PlayStyles+ (icontraits)."""
    def to_int(v):
        try:
            return int(v or 0)
        except (TypeError, ValueError):
            return 0

    t1, t2 = to_int(p.get("trait1")), to_int(p.get("trait2"))
    it1, it2 = to_int(p.get("icontrait1")), to_int(p.get("icontrait2"))

    def decode_mask(m1, m2):
        res = [name for name, bit in PLAYSTYLE_TRAIT1 if m1 & bit]
        res.extend(name for name, bit in PLAYSTYLE_TRAIT2 if m2 & bit)
        return res

    base_styles = decode_mask(t1, t2)
    plus_styles = decode_mask(it1, it2)

    result = []
    for name in plus_styles:
        result.append({"name": name, "is_plus": True})
    for name in base_styles:
        if name not in plus_styles:
            result.append({"name": name, "is_plus": False})
    return result

MESES_PT = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez"
}

def format_date_pt(val):
    """Formata datas do FC (YYYY-MM-DD ou dias gregorianos) para 'Dez 19, 1997'."""
    if not val:
        return ""
    val_str = str(val).strip()
    if "-" in val_str:
        parts = val_str.split("-")
        if len(parts) == 3:
            try:
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                mes_nome = MESES_PT.get(m, f"{m:02d}")
                return f"{mes_nome} {d}, {y}"
            except Exception:
                return val_str
    try:
        # Se for número de dias gregorianos
        days = int(val_str)
        if days > 100000:
            import datetime
            base = datetime.date(1582, 10, 14)
            d = base + datetime.timedelta(days=days)
            mes_nome = MESES_PT.get(d.month, f"{d.month:02d}")
            return f"{mes_nome} {d.day}, {d.year}"
    except Exception:
        pass
    return val_str

_NATIONAL_TEAM_IDS = None
_NATIONAL_TEAM_NAMES = None

def get_national_teams_info():
    global _NATIONAL_TEAM_IDS, _NATIONAL_TEAM_NAMES
    if _NATIONAL_TEAM_IDS is not None and _NATIONAL_TEAM_NAMES is not None:
        return _NATIONAL_TEAM_IDS, _NATIONAL_TEAM_NAMES

    _NATIONAL_TEAM_IDS = set()
    _NATIONAL_TEAM_NAMES = set()
    f_db = find_fcm_db()
    if f_db and os.path.exists(f_db):
        try:
            conn = sqlite3.connect(f_db)
            cur = conn.cursor()
            cur.execute("SELECT DISTINCT teamid FROM leagueteamlinks WHERE leagueid IN (78, 2136) UNION SELECT DISTINCT nationteamid FROM players WHERE nationteamid > 0")
            _NATIONAL_TEAM_IDS = set(int(r[0]) for r in cur.fetchall() if r[0])
            cur.execute("SELECT DISTINCT nationteamname FROM players WHERE nationteamname IS NOT NULL AND nationteamname != ''")
            _NATIONAL_TEAM_NAMES = set(str(r[0]).strip() for r in cur.fetchall() if r[0])
            if _NATIONAL_TEAM_IDS:
                cur.execute("SELECT DISTINCT teamname FROM teams WHERE teamid IN (" + ",".join(str(i) for i in _NATIONAL_TEAM_IDS) + ")")
                for r in cur.fetchall():
                    if r[0]:
                        _NATIONAL_TEAM_NAMES.add(str(r[0]).strip())
            conn.close()
        except Exception:
            pass

    if not _NATIONAL_TEAM_NAMES:
        _NATIONAL_TEAM_NAMES = {
            "Brasil", "Argentina", "Portugal", "Espanha", "França", "França", "Alemanha", "Itália", "Itália", "Inglaterra",
            "Holanda", "Bélgica", "Bélgica", "Uruguai", "Colômbia", "Colômbia", "Chile", "Noruega", "Suécia", "Suécia",
            "Dinamarca", "Croácia", "Croácia", "Polônia", "Polônia", "Escócia", "Escócia", "País de Gales", "Irlanda",
            "República Tcheca", "Áustria", "Áustria", "Suíça", "Suíça", "Turquia", "Arábia Saudita", "Arábia Saudita",
            "Japão", "Japão", "Coreia do Sul", "Marrocos", "Senegal", "Nigéria", "Nigéria", "Estados Unidos", "México", "México"
        }
    return _NATIONAL_TEAM_IDS, _NATIONAL_TEAM_NAMES

def get_full_player_profile(player_id, save_id="carreira_ativa"):
    """
    Retorna a ficha técnica completa do atleta puxando DIRETAMENTE do save ativo via Live Editor
    (tabela scout_live_players no career_vault.db, gerada a partir de jogadores_contratos.csv e
    da extração da tabela players em memória do jogo) e complementada pela base oficial do FC Mania.
    """
    player_id = int(player_id)

    # 1. Carregar dados reais do save ativo no career_vault.db (scout_live_players)
    live_p = None
    vault_db = game_config.get_db_path()
    if os.path.exists(vault_db):
        try:
            conn = sqlite3.connect(vault_db)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT * FROM scout_live_players WHERE player_id = ? LIMIT 1", (player_id,))
            r = cur.fetchone()
            if r:
                live_p = dict(r)
            conn.close()
        except Exception:
            pass

    raw = dict(live_p) if live_p else {}

    # Se o atleta pertence ao elenco do técnico no save ativo, prioriza os dados contratuais e do time atual
    user_team_match = None
    user_transfer_match = None
    if os.path.exists(vault_db):
        try:
            conn = sqlite3.connect(vault_db)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
            SELECT s.current_team_id, s.current_team_name, pss.weekly_wage, pss.overall_rating, pss.potential, pss.position
            FROM saves s
            JOIN player_season_stats pss ON pss.save_id = s.id AND pss.player_id = ?
            WHERE s.id = ?
            ORDER BY pss.id DESC LIMIT 1
            """, (player_id, save_id))
            user_team_match = cur.fetchone()
            
            cur.execute("""
            SELECT transfer_date, fee, from_team_name, transfer_type, season_year
            FROM transfers
            WHERE save_id = ? AND player_id = ?
            ORDER BY id DESC LIMIT 1
            """, (save_id, player_id))
            user_transfer_match = cur.fetchone()
            conn.close()
        except Exception:
            pass

    if user_team_match:
        raw["team_id"] = user_team_match["current_team_id"]
        raw["team_name"] = user_team_match["current_team_name"]
        if user_team_match["weekly_wage"] and float(user_team_match["weekly_wage"]) > 0:
            raw["weekly_wage"] = float(user_team_match["weekly_wage"])
        if user_team_match["overall_rating"]:
            raw["overall_rating"] = user_team_match["overall_rating"]
        if user_team_match["potential"]:
            raw["potential"] = user_team_match["potential"]
        if user_team_match["position"]:
            raw["position"] = user_team_match["position"]

    if user_transfer_match and user_transfer_match["transfer_date"]:
        raw["join_date_formatted"] = user_transfer_match["transfer_date"]
        raw["transfer_origin"] = user_transfer_match["from_team_name"]
        raw["transfer_type"] = user_transfer_match["transfer_type"]
        raw["transfer_fee"] = user_transfer_match["fee"]
        t_yr = int(user_transfer_match["season_year"] or 2030)
        raw["contract_valid_until"] = t_yr + 2

    # Consulta complementar ao banco oficial do FC Mania com TODAS as colunas
    fcm_p = None
    f_db = find_fcm_db()
    if f_db and os.path.exists(f_db):
        try:
            conn_f = sqlite3.connect(f_db)
            conn_f.row_factory = sqlite3.Row
            cur_f = conn_f.cursor()
            cur_f.execute("SELECT * FROM players WHERE playerid = ? LIMIT 1", (player_id,))
            fr = cur_f.fetchone()
            if fr:
                fcm_p = dict(fr)
            conn_f.close()
        except Exception:
            pass

    # 2. Resolução do Nome Oficial do Atleta
    clean_pname = ""
    if live_p and live_p.get("name") and not str(live_p["name"]).strip().startswith("Jogador #"):
        clean_pname = str(live_p["name"]).strip()

    if not clean_pname:
        clean_pname = resolve_player_name(player_id)

    clean_fullname = clean_pname

    # 3. Posições
    pos1 = str(raw.get("position") or (fcm_p.get("Position") if fcm_p else "") or "ATA").upper()
    pos2 = str(raw.get("position2") or (fcm_p.get("Position2") if fcm_p else "") or "").upper()
    pos3 = str(raw.get("position3") or (fcm_p.get("Position3") if fcm_p else "") or "").upper()
    sec_pos = [p for p in [pos2, pos3] if p and p != "NONE" and p != pos1]

    # 4. Clube, Liga e Seleção Nacional (Separação estrita: NUNCA mostrar Seleção como Clube)
    nat_ids, nat_names = get_national_teams_info()
    raw_tname = str(raw.get("team_name") or "").strip()
    raw_tid = int(raw.get("team_id") or 0)

    is_national = (raw_tid in nat_ids) or (raw_tname in nat_names) or (1300 <= raw_tid <= 1400)

    nation_team_name = ""
    if fcm_p and fcm_p.get("nationteamname"):
        nation_team_name = str(fcm_p["nationteamname"]).strip()
    elif is_national and raw_tname and raw_tname in nat_names:
        nation_team_name = raw_tname

    if is_national:
        if fcm_p and fcm_p.get("teamid") and int(fcm_p["teamid"]) not in nat_ids and not (1300 <= int(fcm_p["teamid"]) <= 1400):
            team_id = int(fcm_p["teamid"])
            team_name = str(fcm_p["teamname"] or "Sem Clube")
            league_name = str(fcm_p.get("leaguename") or "")
        else:
            team_id = 0
            team_name = "Sem Clube"
            league_name = "Livre no Mercado"
    else:
        team_id = raw_tid
        team_name = raw_tname if raw_tname else (str(fcm_p.get("teamname") or "Sem Clube") if fcm_p else "Sem Clube")
        league_name = str(raw.get("league_name") or (fcm_p.get("leaguename") if fcm_p else "") or "")

    # 5. Overall e Potencial no Save Ativo
    ovr = int(raw.get("overall_rating") or raw.get("ovr") or (fcm_p.get("overallrating") if fcm_p else 75) or 75)
    pot = int(raw.get("potential") or raw.get("pot") or (fcm_p.get("potential") if fcm_p else ovr) or ovr)

    # 6. Idade e Datas Formatadas
    cur_year, cur_date = get_active_career_context(save_id)
    raw_birth = fcm_p.get("birthdate") if fcm_p and fcm_p.get("birthdate") else raw.get("birthdate")
    birthdate_formatted = format_date_pt(raw_birth) if raw_birth else ""
    if raw_birth:
        calc_age = calculate_player_age(raw_birth, ref_date=cur_date, ref_year=cur_year)
    else:
        calc_age = int(raw.get("age") or 24)

    if raw.get("join_date_formatted"):
        join_date_formatted = raw["join_date_formatted"]
    else:
        raw_join = fcm_p.get("playerjointeamdate") if fcm_p and fcm_p.get("playerjointeamdate") else raw.get("playerjointeamdate")
        join_date_formatted = format_date_pt(raw_join) if raw_join else ""

    # 7. Contrato, Salário e Valores de Mercado (career_playercontract e calibração oficial)
    contract_until = int(raw.get("contract_valid_until") or (fcm_p.get("contractvaliduntil") if fcm_p else 2028) or 2028)
    m_val = float(raw.get("market_value") or 0.0)
    w_wage = float(raw.get("weekly_wage") or 0.0)
    r_clause = float(raw.get("release_clause") or 0.0)

    # 1. Se salário não veio no raw (scout_live_players), buscar no histórico de contratos do save ativo (player_season_stats)
    if w_wage <= 0 and os.path.exists(vault_db):
        try:
            conn_v = sqlite3.connect(vault_db)
            cur_v = conn_v.cursor()
            cur_v.execute("SELECT weekly_wage, market_value FROM player_season_stats WHERE player_id = ? AND weekly_wage > 0 ORDER BY id DESC LIMIT 1", (player_id,))
            pss_r = cur_v.fetchone()
            if pss_r:
                w_wage = float(pss_r[0] or 0.0)
                if m_val <= 0 and pss_r[1]:
                    m_val = float(pss_r[1] or 0.0)
            conn_v.close()
        except Exception:
            pass

    # 2. Se ainda não achou, buscar diretamente no DADOS_CARREIRA.json (tabela career_playercontract extraída)
    if w_wage <= 0:
        for json_cand in game_config.get_sync_file_candidates("DADOS_CARREIRA.json", include_legacy_loose=False):
            if os.path.exists(json_cand):
                try:
                    with open(json_cand, "r", encoding="utf-8", errors="ignore") as jf:
                        dj = json.load(jf)
                        p_contracts = dj.get("player_contracts", {})
                        if str(player_id) in p_contracts:
                            w_wage = float(p_contracts[str(player_id)].get("wage") or 0.0)
                        elif player_id in p_contracts:
                            w_wage = float(p_contracts[player_id].get("wage") or 0.0)
                        if w_wage <= 0:
                            for jp in dj.get("players", []):
                                if int(jp.get("player_id") or 0) == player_id:
                                    w_wage = float(jp.get("weekly_wage") or 0.0)
                                    if m_val <= 0:
                                        m_val = float(jp.get("market_value") or 0.0)
                                    break
                        if w_wage > 0:
                            break
                except Exception:
                    pass

    # 3. Se valor de mercado ou salário estiverem zerados, calcula estimativa oficial proporcional ao OVR/POT/Idade da EA
    if m_val <= 0:
        calc_m, calc_w, _ = calculate_market_value_and_wage(ovr, pot, raw_birth or str(cur_year - calc_age), cur_year, pos1, ref_date=cur_date)
        m_val = float(calc_m)
        if w_wage <= 0:
            w_wage = float(calc_w)
    elif w_wage <= 0 and team_name not in ("Sem Clube", "Livre no Mercado", "Passes livres", "Passes Livres", ""):
        _, calc_w, _ = calculate_market_value_and_wage(ovr, pot, raw_birth or str(cur_year - calc_age), cur_year, pos1, ref_date=cur_date)
        w_wage = float(calc_w)

    if r_clause <= 0 and m_val > 0:
        r_clause = float(m_val * 1.5)

    # 8. Dados Físicos
    height_cm = int(raw.get("height") or raw.get("height_cm") or (fcm_p.get("height") if fcm_p else 180) or 180)
    weight_kg = int(raw.get("weight") or raw.get("weight_kg") or (fcm_p.get("weight") if fcm_p else 75) or 75)

    if fcm_p and fcm_p.get("preferredfoot") is not None:
        pref_foot = "Canhoto" if int(fcm_p["preferredfoot"]) == 2 else "Destro"
    else:
        p_foot_raw = str(raw.get("preferred_foot") or raw.get("preferredfoot") or "Destro").strip().lower()
        pref_foot = "Canhoto" if p_foot_raw in ("2", "left", "canhoto", "c") else "Destro"

    if fcm_p and fcm_p.get("skillmoves") is not None:
        skill_moves = max(1, min(5, int(fcm_p["skillmoves"]) + 1))
    else:
        skill_moves = int(raw.get("skill_moves") or raw.get("skillmoves") or 3)

    if fcm_p and fcm_p.get("weakfootabilitytypecode") is not None:
        weak_foot = max(1, min(5, int(fcm_p["weakfootabilitytypecode"])))
    else:
        weak_foot = int(raw.get("weak_foot") or raw.get("weakfootabilitytypecode") or 3)

    # 9. Nacionalidade Real
    nat_id = None
    if fcm_p and fcm_p.get("nationality") and int(fcm_p["nationality"]) > 0:
        nat_id = int(fcm_p["nationality"])
    elif raw.get("nationality_id") and int(raw.get("nationality_id")) > 0:
        nat_id = int(raw.get("nationality_id"))
    elif raw.get("nationality") and int(raw.get("nationality")) > 0:
        nat_id = int(raw.get("nationality"))
    elif fcm_p and fcm_p.get("nationality"):
        nat_id = int(fcm_p.get("nationality"))

    if nat_id and nat_id > 0:
        nat_display = NATIONALITY_DISPLAY_MAP.get(nat_id, f"País #{nat_id}")
    else:
        nat_display = "Desconhecida"

    # 10. Extrator de Atributos com prioridade FCM DB (tabela players autêntica) > Live Editor > Calibração por OVR
    def get_attr(col_name, default_calc=None):
        if fcm_p and col_name in fcm_p and fcm_p[col_name] is not None:
            try:
                v = int(fcm_p[col_name])
                if v > 0:
                    return v
            except (ValueError, TypeError):
                pass
        if live_p and col_name in live_p and live_p[col_name] is not None:
            try:
                v = int(live_p[col_name])
                if v > 0:
                    return v
            except (ValueError, TypeError):
                pass
        if default_calc is not None:
            return default_calc
        return max(40, min(99, ovr - 5))

    # 11. Estrutura Oficial de 7 Categorias FCM (Ofensivo, Habilidade, Movimentação, Força, Mentalidade, Defesa, Goleiro)
    CATEGORIES_CONFIG = [
        ("Ofensivo", "ofensivo", [
            ("Cruzamento", "crossing", max(45, min(99, ovr - 8))),
            ("Finalização", "finishing", max(45, min(99, ovr - 10 if pos1 in ("CB", "LB", "RB", "GK", "ZAG", "LE", "LD", "GL") else ovr - 2))),
            ("Precisão Cabeceio", "headingaccuracy", max(45, min(99, ovr - 5))),
            ("Passe Curto", "shortpassing", max(50, min(99, ovr - 4))),
            ("Voleios", "volleys", max(40, min(99, ovr - 10)))
        ]),
        ("Habilidade", "habilidade", [
            ("Dribles", "dribbling", max(50, min(99, ovr - 4))),
            ("Curva", "curve", max(45, min(99, ovr - 8))),
            ("Precisão nas Faltas", "freekickaccuracy", max(40, min(99, ovr - 10))),
            ("Lançamento", "longpassing", max(45, min(99, ovr - 8))),
            ("Controle de Bola", "ballcontrol", max(50, min(99, ovr - 4)))
        ]),
        ("Movimentação", "movimentacao", [
            ("Aceleração", "acceleration", max(50, min(99, ovr - 5))),
            ("Pique", "sprintspeed", max(50, min(99, ovr - 5))),
            ("Agilidade", "agility", max(50, min(99, ovr - 5))),
            ("Reação", "reactions", max(50, min(99, ovr - 4))),
            ("Equilíbrio", "balance", max(45, min(99, ovr - 6)))
        ]),
        ("Força", "forca", [
            ("Força do Chute", "shotpower", max(50, min(99, ovr - 5))),
            ("Impulsão", "jumping", max(50, min(99, ovr - 5))),
            ("Fôlego", "stamina", max(55, min(99, ovr - 3))),
            ("Força", "strength", max(50, min(99, ovr - 5))),
            ("Chutes de Longe", "longshots", max(45, min(99, ovr - 8)))
        ]),
        ("Mentalidade", "mentalidade", [
            ("Combatividade", "aggression", max(45, min(99, ovr - 5))),
            ("Interceptação", "interceptions", max(40, min(99, ovr - 3 if pos1 in ("CB", "LB", "RB", "ZAG", "LE", "LD", "VOL") else 45))),
            ("Pos. de Ataque", "positioning", max(45, min(99, ovr - 5))),
            ("Visão de Jogo", "vision", max(45, min(99, ovr - 6))),
            ("Pênaltis", "penalties", max(40, min(99, ovr - 8))),
            ("Compostura", "composure", max(50, min(99, ovr - 4)))
        ]),
        ("Defesa", "defesa", [
            ("Habilidade Defensiva", "defensiveawareness", max(40, min(99, ovr - 3 if pos1 in ("CB", "LB", "RB", "ZAG", "LE", "LD", "VOL") else 45))),
            ("Dividida em Pé", "standingtackle", max(40, min(99, ovr - 2 if pos1 in ("CB", "LB", "RB", "ZAG", "LE", "LD", "VOL") else 45))),
            ("Carrinho", "slidingtackle", max(35, min(99, ovr - 4 if pos1 in ("CB", "LB", "RB", "ZAG", "LE", "LD", "VOL") else 40)))
        ]),
        ("Goleiro", "goleiro", [
            ("Elasticidade GL", "gkdiving", max(10, min(99, ovr if pos1 in ("GK", "GL") else 12))),
            ("Manejo GL", "gkhandling", max(10, min(99, ovr - 2 if pos1 in ("GK", "GL") else 10))),
            ("Chute GL", "gkkicking", max(10, min(99, ovr - 5 if pos1 in ("GK", "GL") else 13))),
            ("Posicionamento GL", "gkpositioning", max(10, min(99, ovr - 1 if pos1 in ("GK", "GL") else 10))),
            ("Reflexos GL", "gkreflexes", max(10, min(99, ovr if pos1 in ("GK", "GL") else 10)))
        ])
    ]

    categories = []
    for cat_name, cat_id, sub_attrs in CATEGORIES_CONFIG:
        attr_items = []
        for label, col, dflt in sub_attrs:
            val = get_attr(col, dflt)
            attr_items.append({"name": label, "key": col, "value": val})
        cat_score = int(round(sum(a["value"] for a in attr_items) / len(attr_items)))
        categories.append({
            "id": cat_id,
            "name": cat_name,
            "score": cat_score,
            "attributes": attr_items
        })

    # Atributos clássicos de cartão (PAC, SHO, PAS, DRI, DEF, PHY) para compatibilidade retroativa
    sp_speed = get_attr("sprintspeed", max(50, min(99, ovr - 5)))
    accel = get_attr("acceleration", max(50, min(99, ovr - 5)))
    finish = get_attr("finishing", max(45, min(99, ovr - 2)))
    spower = get_attr("shotpower", max(50, min(99, ovr - 5)))
    lshots = get_attr("longshots", max(45, min(99, ovr - 8)))
    head_acc = get_attr("headingaccuracy", max(45, min(99, ovr - 5)))
    spass = get_attr("shortpassing", max(50, min(99, ovr - 4)))
    lpass = get_attr("longpassing", max(45, min(99, ovr - 8)))
    vision = get_attr("vision", max(45, min(99, ovr - 6)))
    drib = get_attr("dribbling", max(50, min(99, ovr - 4)))
    bcontrol = get_attr("ballcontrol", max(50, min(99, ovr - 4)))
    agil = get_attr("agility", max(50, min(99, ovr - 5)))
    strength = get_attr("strength", max(50, min(99, ovr - 5)))
    stam = get_attr("stamina", max(55, min(99, ovr - 3)))
    jump = get_attr("jumping", max(50, min(99, ovr - 5)))
    stand_tkl = get_attr("standingtackle", 45)
    slide_tkl = get_attr("slidingtackle", 40)
    interc = get_attr("interceptions", 45)
    def_aware = get_attr("defensiveawareness", 45)

    pace = int((sp_speed + accel) / 2)
    shooting = int((finish + spower + lshots) / 3)
    passing = int((spass + lpass + vision) / 3)
    dribbling = int((drib + bcontrol + agil) / 3)
    defending = int((stand_tkl + slide_tkl + def_aware + interc) / 4)
    physical = int((strength + stam + jump) / 3)

    # 12. PlayStyles Oficiais (Base e PlayStyles+)
    ps_dict = dict(fcm_p) if fcm_p else {}
    if live_p:
        for k in ("trait1", "trait2", "icontrait1", "icontrait2"):
            if live_p.get(k) is not None:
                ps_dict[k] = live_p[k]
    playstyles = decode_playstyles(ps_dict)

    return {
        "player_id": player_id,
        "player_name": clean_pname,
        "full_name": clean_fullname,
        "age": calc_age,
        "birthdate_formatted": birthdate_formatted,
        "position": pos1,
        "secondary_positions": sec_pos,
        "team_id": team_id,
        "team_name": team_name,
        "league_name": league_name,
        "overall_rating": ovr,
        "potential": pot,
        "contract_valid_until": contract_until,
        "join_date_formatted": join_date_formatted,
        "nation_team_name": nation_team_name,
        "nationality": nat_display,
        "nationality_id": nat_id,
        "preferred_foot": pref_foot,
        "skill_moves": max(1, min(5, skill_moves)),
        "weak_foot": max(1, min(5, weak_foot)),
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "market_value": m_val,
        "weekly_wage": w_wage,
        "release_clause": r_clause,
        "face_url": f"/api/heads/p{player_id}.png",
        "crest_url": f"/api/crest/l{team_id}.png",
        "categories": categories,
        "stats": {
            "pace": pace,
            "shooting": shooting,
            "passing": passing,
            "dribbling": dribbling,
            "defending": defending,
            "physical": physical,
            "heading": head_acc,
            "strength": strength,
            "speed": sp_speed,
            "finishing": finish,
            "vision": vision
        },
        "playstyles": playstyles
    }

def resolve_team_info(team_id):
    """
    Busca o nome e overall do clube no banco do FC Mania.
    """
    team_id = int(team_id)
    if team_id in _TEAM_CACHE:
        return _TEAM_CACHE[team_id]

    db_path = find_fcm_db()
    if db_path:
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT teamid, teamname, overallrating FROM teams WHERE teamid = ?", (team_id,))
            row = cur.fetchone()
            conn.close()
            if row:
                data = {
                    "team_id": team_id,
                    "team_name": row["teamname"],
                    "ovr": row["overallrating"]
                }
                _TEAM_CACHE[team_id] = data
                return data
        except Exception:
            pass

    data = {"team_id": team_id, "team_name": f"Time #{team_id}", "ovr": 75}
    _TEAM_CACHE[team_id] = data
    return data

import unicodedata

def normalize_text(text):
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).strip().lower()

TEAM_ALIASES = {
    "ceara": 111059,
    "ceara sc": 111059,
    "ceara sporting club": 111059,
    "juventude": 111041,
    "ec juventude": 111041,
    "esporte clube juventude": 111041,
    "novorizontino": 113372,
    "gremio novorizontino": 113372,
    "operario": 114507,
    "operario ferroviario": 114507,
    "operario-pr": 114507,
    "ituano": 112103,
    "ituano fc": 112103,
    "ponte preta": 111043,
    "aa ponte preta": 111043,
    "america mineiro": 112001,
    "america-mg": 112001,
    "atletico goianiense": 112119,
    "atletico-go": 112119,
    "athletic club": 132633,
    "athletic-mg": 132633,
    "vila nova": 112263,
    "vila nova-go": 112263,
    "cuiaba": 115530,
    "cuiaba ec": 115530,
    "mirassol": 111975,
    "mirassol fc": 111975,
    "botafogo-sp": 112717,
    "londrina": 112805,
    "remo": 115458,
    "figueirense": 111045,
    "brusque": 131674,
    "fortaleza": 111052,
    "nautico": 111050,
    "portuguesa-rj": 132332,
    "portuguesa rj": 132332,
    "portuguesa": 132332,
    "sampaio correa-rj": 132489,
    "sampaio correa": 132489,
    "nova iguacu": 112796,
    "madureira": 112810,
    "marica": 114954,
    "boavista": 112111,
    "bangu": 112447,
    "volta redonda": 113803,
    "flamengo": 1043,
    "fluminense": 567,
    "botafogo": 517,
    "vasco da gama": 569,
    "vasco": 569
}

def search_teams_by_name(query, limit=12):
    """
    Busca clubes pelo nome no banco de dados do FC Mania / FC 26 ou base local.
    """
    if not query or len(str(query).strip()) < 2:
        return []

    raw_query = str(query).strip()
    norm_q = normalize_text(raw_query)
    results = []
    seen_ids = set()

    # 1. Checar alias direto
    if norm_q in TEAM_ALIASES:
        alias_id = TEAM_ALIASES[norm_q]
        t_info = resolve_team_info(alias_id)
        if t_info and t_info["team_id"] > 0:
            seen_ids.add(alias_id)
            results.append({
                "team_id": alias_id,
                "team_name": t_info["team_name"],
                "crest_url": get_crest_image_path_or_url(alias_id),
                "ovr": t_info.get("ovr", 70)
            })

    # 2. Buscar no banco do FC Mania
    db_path = find_fcm_db()
    if db_path:
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            
            # Buscar exato / LIKE padrão
            cur.execute("""
            SELECT teamid, teamname, overallrating 
            FROM teams 
            WHERE teamname LIKE ? OR teamname LIKE ?
            ORDER BY CASE WHEN teamname LIKE ? THEN 1 ELSE 2 END, overallrating DESC 
            LIMIT 50
            """, (f"%{raw_query}%", f"%{norm_q}%", f"{raw_query}%"))
            
            for r in cur.fetchall():
                tid = int(r["teamid"])
                if tid not in seen_ids:
                    seen_ids.add(tid)
                    results.append({
                        "team_id": tid,
                        "team_name": r["teamname"],
                        "crest_url": get_crest_image_path_or_url(tid),
                        "ovr": r["overallrating"]
                    })
            
            # Se ainda não encontrou e temos poucos resultados, varrer com normalização
            if len(results) < limit:
                cur.execute("SELECT teamid, teamname, overallrating FROM teams")
                for r in cur.fetchall():
                    tid = int(r["teamid"])
                    if tid not in seen_ids:
                        t_norm = normalize_text(r["teamname"])
                        if norm_q in t_norm or t_norm in norm_q:
                            seen_ids.add(tid)
                            results.append({
                                "team_id": tid,
                                "team_name": r["teamname"],
                                "crest_url": get_crest_image_path_or_url(tid),
                                "ovr": r["overallrating"]
                            })
                            if len(results) >= limit * 2:
                                break

            conn.close()
        except Exception:
            pass

    # 3. Também checar no career_vault.db
    vault_db = game_config.get_db_path()
    if os.path.exists(vault_db):
        try:
            conn = sqlite3.connect(vault_db)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
            SELECT DISTINCT team_id, team_name 
            FROM standings 
            WHERE team_name LIKE ? OR team_name LIKE ?
            LIMIT ?
            """, (f"%{raw_query}%", f"%{norm_q}%", limit))
            for r in cur.fetchall():
                tid = int(r["team_id"])
                if tid not in seen_ids and tid > 0:
                    seen_ids.add(tid)
                    results.append({
                        "team_id": tid,
                        "team_name": r["team_name"],
                        "crest_url": get_crest_image_path_or_url(tid),
                        "ovr": 70
                    })
            conn.close()
        except Exception:
            pass

    return results[:limit]

def find_team_by_name(name):
    """
    Encontra o time mais próximo pelo nome para resolução automática.
    """
    if not name or not str(name).strip():
        return None
    res = search_teams_by_name(str(name).strip(), limit=1)
    if res:
        return res[0]
    return None

def get_head_image_path_or_url(player_id):
    """
    Retorna a miniface real do jogador (DDS do Live Editor, PNG do FC Mania ou silhueta cinza oficial).
    """
    player_id = int(player_id)
    if player_id <= 0:
        return "/assets/heads/notfound.png"
    
    # 1. Se existir DDS no Live Editor ou PNG local no FC Mania, serve /assets/heads/p{player_id}.png
    if find_dds_head(player_id):
        return f"/assets/heads/p{player_id}.png"
    
    local_png = os.path.join(HEADS_DIR, f"p{player_id}.png")
    if os.path.exists(local_png):
        return f"/assets/heads/p{player_id}.png"

    # 2. Rota de miniface (servidor entrega notfound.png com silhueta cinza caso não exista arquivo)
    return f"/assets/heads/p{player_id}.png"

def get_crest_image_path_or_url(team_id):
    """
    Retorna o endpoint que serve o escudo l{team_id}.png do repositório FC Mania ou upload customizado.
    """
    team_id = int(team_id)
    if team_id <= 0:
        return "/assets/crest/notfound.png"
    
    # Checar se há escudo customizado enviado
    custom_crest = os.path.join(BASE_DIR, "uploads", "crests", f"team_{team_id}.png")
    if os.path.exists(custom_crest):
        return f"/uploads/crests/team_{team_id}.png"
        
    return f"/assets/crest/l{team_id}.png"

# ==============================================================================
# 🎯 MOTOR DE SCOUT & INTELIGÊNCIA DE MERCADO (FCM / SIGALAPELOTA INTEGRATION)
# ==============================================================================

SCOUT_PERSONAS = [
    {
        "id": "carlos",
        "name": "Carlos 'Olho de Águia' Mendes",
        "title": "Chefe de Scout & Mercado Sul-Americano",
        "avatar": "/assets/scout_carlos.png",
        "specialty": "Mercado Nacional, Custo-Benefício & Contratos Acessíveis",
        "bio": "Especialista em encontrar reforços assertivos no futebol brasileiro e continental, priorizando oportunidades inteligentes de mercado.",
        "badge_color": "emerald",
        "greeting": "Olá, Professor! Sou o Carlos Mendes, chefe de scout. Qual posição ou perfil de atleta estamos buscando no mercado hoje? Posso garimpar desde joias das divisões nacionais até veteranos decisivos com custo acessível."
    },
    {
        "id": "hugo",
        "name": "Hugo Van Der Berg",
        "title": "Analista Físico & Tático Europeu",
        "avatar": "/assets/scout_hugo.png",
        "specialty": "Velocidade Pura, Força de Choque & Domínio Aéreo",
        "bio": "Focado em métricas atléticas de elite: intensidade, arrancada veloz, capacidade de duelo físico e imposição no jogo aéreo.",
        "badge_color": "blue",
        "greeting": "Saudações, Treinador. Aqui é o Van Der Berg. Foco em intensidade física e atributos de alta performance. Precisa de velocistas para transição rápida, zagueiros implacáveis no alto ou volantes de choque?"
    },
    {
        "id": "lucas",
        "name": "Lucas Valença",
        "title": "Caçador de Joias & Sub-21 (Wonderkids)",
        "avatar": "/assets/scout_lucas.png",
        "specialty": "Jovens Talentos, Alto Potencial & Margem de Revenda",
        "bio": "Monitoramento contínuo de promessas com teto de evolução astronômico (POT 80+), ideais para lapidação e valorização no clube.",
        "badge_color": "gold",
        "greeting": "Fala, Professor! Valença na área. Estou com meu radar 100% ligado nas maiores promessas sub-21 da nossa base de dados. Quem vamos lapidar para ser o futuro craque e render milhões ao clube?"
    }
]

def get_active_career_context(save_id="carreira_ativa"):
    """
    Retorna (season_year_int, current_date_obj) da carreira ativa no jogo.
    Lê com prioridade do DADOS_CARREIRA.json mais recente e da tabela seasons.
    """
    import datetime
    cur_year = 2028
    cur_date = None

    career_json_paths = game_config.get_sync_file_candidates("DADOS_CARREIRA.json", include_legacy_loose=True)
    existing_sorted = []
    seen_norm = set()
    for jp in career_json_paths:
        if os.path.exists(jp):
            norm = os.path.normcase(os.path.abspath(jp))
            if norm not in seen_norm:
                seen_norm.add(norm)
                try:
                    existing_sorted.append((os.path.getmtime(jp), jp))
                except Exception:
                    pass
    existing_sorted.sort(key=lambda x: x[0], reverse=True)

    for _, jp in existing_sorted:
        try:
            with open(jp, "r", encoding="utf-8", errors="ignore") as f:
                dj = json.load(f)
                sy = dj.get("season_year")
                if sy:
                    cur_year = int(str(sy).split("/")[0])
                cd = dj.get("current_date") or dj.get("game_date")
                if cd and "/" in cd:
                    p = cd.split("/")
                    if len(p) == 3:
                        cur_date = datetime.date(int(p[2]), int(p[1]), int(p[0]))
                        cur_year = cur_date.year
                if cur_date:
                    break
        except Exception:
            pass

    if not cur_date:
        vault_db = game_config.get_db_path()
        if os.path.exists(vault_db):
            try:
                conn_v = sqlite3.connect(vault_db)
                cur_v = conn_v.cursor()
                cur_v.execute("SELECT season_year FROM seasons WHERE save_id = ? AND is_active = 1 LIMIT 1", (save_id,))
                r = cur_v.fetchone()
                if not r:
                    cur_v.execute("SELECT season_year FROM seasons WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
                    r = cur_v.fetchone()
                if r and r[0]:
                    cur_year = int(str(r[0]).split("/")[0])
                conn_v.close()
            except Exception:
                pass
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

def calculate_market_value_and_wage(ovr, pot, birthdate_or_year, current_year=None, pos="ATA", ref_date=None):
    if not current_year or not ref_date:
        dyn_year, dyn_date = get_active_career_context()
        if not current_year: current_year = dyn_year
        if not ref_date: ref_date = dyn_date

    age = calculate_player_age(birthdate_or_year, ref_date=ref_date, ref_year=current_year)
        
    ovr = max(40, min(99, int(ovr or 70)))
    pot = max(ovr, min(99, int(pot or ovr)))

    # Algoritmo calibrado com o Live Editor / EA FC (Calibração precisa 1.70x pelos dados reais do jogo)
    base = 205000.0 * (1.26 ** max(0, ovr - 60))
    pot_bonus = 1.0 + (max(0, pot - ovr) * 0.085)
    
    if age <= 20:
        age_factor = 1.45
    elif age <= 23:
        age_factor = 1.25
    elif age <= 26:
        age_factor = 1.10
    elif age <= 29:
        age_factor = 1.00
    elif age <= 32:
        age_factor = 0.70
    elif age <= 35:
        age_factor = 0.40
    else:
        age_factor = 0.20

    market_val = int(base * pot_bonus * age_factor)
    
    # Salário semanal calibrado com a tabela real de contratos do EA FC (career_playercontract)
    if ovr >= 85:
        wage_base = max(75000, int(market_val * 0.0022))
    elif ovr >= 80:
        wage_base = max(35000, int(market_val * 0.0020))
    elif ovr >= 75:
        wage_base = max(20000, int(market_val * 0.0020))
    elif ovr >= 70:
        wage_base = max(8500, int(market_val * 0.0018))
    elif ovr >= 65:
        wage_base = max(3500, int(market_val * 0.0018))
    else:
        wage_base = max(1500, int(market_val * 0.0018))

    return market_val, wage_base, age

def search_scout_players(params, current_year=None, save_id="carreira_ativa"):
    """
    Busca profunda no banco de 25.049+ atletas do FC Mania (o mesmo do sigalapelota-fcmania).
    Garante idade 100% atualizada de acordo com a temporada ativa do usuário.
    """
    if not current_year:
        current_year, cur_date = get_active_career_context(save_id)
    else:
        import datetime
        cur_date = datetime.date(current_year, 11, 1)
    db_path = find_fcm_db()
    if not db_path:
        return []

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    where_clauses = ["overallrating >= 50"]
    query_args = []

    # 0. Filtro de Gênero Estrito (0 = Masculino para carreira masculina, 1 = Feminino)
    req_gender = int(params.get("gender", 0))
    where_clauses.append("gender = ?")
    query_args.append(req_gender)

    # Ignorar seleções clássicas/ícones a menos que explicitamente solicitado
    if not params.get("include_icons", False):
        where_clauses.append("(leagueid != 2255 AND leaguename NOT LIKE '%Clássica%' AND leaguename NOT LIKE '%Classic%')")

    # 1. Busca por nome/termo
    name_q = params.get("query", "").strip()
    if name_q:
        norm = f"%{normalize_text(name_q)}%"
        where_clauses.append("(LOWER(commonname) LIKE ? OR LOWER(firstname || ' ' || lastname) LIKE ? OR LOWER(lastname) LIKE ?)")
        query_args.extend([norm, norm, norm])

    # 2. Posições
    positions = params.get("positions")
    if positions and isinstance(positions, list) and len(positions) > 0:
        pos_placeholders = ",".join(["?"] * len(positions))
        where_clauses.append(f"(Position IN ({pos_placeholders}) OR Position2 IN ({pos_placeholders}) OR Position3 IN ({pos_placeholders}))")
        query_args.extend(positions)
        query_args.extend(positions)
        query_args.extend(positions)
    elif isinstance(positions, str) and positions.strip():
        pos_list = [p.strip().upper() for p in positions.split(",") if p.strip()]
        if pos_list:
            pos_placeholders = ",".join(["?"] * len(pos_list))
            where_clauses.append(f"(Position IN ({pos_placeholders}) OR Position2 IN ({pos_placeholders}) OR Position3 IN ({pos_placeholders}))")
            query_args.extend(pos_list)
            query_args.extend(pos_list)
            query_args.extend(pos_list)

    # 2.5 Nacionalidade (suporte a ID único ou lista de IDs de região/continente)
    if params.get("nationality_ids") and isinstance(params["nationality_ids"], list):
        n_ids = [int(x) for x in params["nationality_ids"] if str(x).isdigit()]
        if n_ids:
            ph = ",".join(["?"] * len(n_ids))
            where_clauses.append(f"nationality IN ({ph})")
            query_args.extend(n_ids)
    elif params.get("nationality_id"):
        where_clauses.append("nationality = ?")
        query_args.append(int(params["nationality_id"]))

    # 2.6 Liga / Campeonato específico
    if params.get("league_name"):
        l_req = normalize_text(params["league_name"])
        if "brasileir" in l_req and ("serie b" in l_req or "série b" in l_req):
            where_clauses.append("(leaguename LIKE '%Brasileir%Série B%' OR leaguename LIKE '%Brasileir%Serie B%' OR leaguename = 'Brasileirão Série B')")
        elif "brasileir" in l_req and ("serie c" in l_req or "série c" in l_req):
            where_clauses.append("(leaguename LIKE '%Série C%' OR leaguename LIKE '%Serie C%' OR leaguename = 'Brasileirão Série C')")
        elif "brasileir" in l_req and ("serie d" in l_req or "série d" in l_req):
            where_clauses.append("(leaguename LIKE '%Série D%' OR leaguename LIKE '%Serie D%' OR leaguename = 'Brasileirão Série D')")
        elif "acesso" in l_req:
            where_clauses.append("(leaguename LIKE '%Acesso%')")
        elif "brasileir" in l_req:
            where_clauses.append("((leaguename LIKE '%Brasileirão%' OR leaguename LIKE '%Brasileirao%') AND leaguename NOT LIKE '%Série B%' AND leaguename NOT LIKE '%Série C%' AND leaguename NOT LIKE '%Série D%')")
        elif "lpf" in l_req or "argentin" in l_req:
            where_clauses.append("(leaguename = 'LPF' OR leaguename LIKE '%LPF%')")
        elif "mexic" in l_req or "liga mx" in l_req:
            where_clauses.append("(leaguename = 'Liga MX' OR leaguename LIKE '%Liga MX%')")
        elif "urugua" in l_req or "auf" in l_req:
            where_clauses.append("(leaguename LIKE '%AUF%' OR leaguename LIKE '%Uruguay%' OR leaguename LIKE '%Urugua%')")
        elif "premier" in l_req:
            where_clauses.append("(leaguename LIKE '%Premier League%')")
        elif "championship" in l_req:
            where_clauses.append("(leaguename LIKE '%Championship%')")
        elif "league one" in l_req:
            where_clauses.append("(leaguename LIKE '%League One%')")
        elif "league two" in l_req:
            where_clauses.append("(leaguename LIKE '%League Two%')")
        elif "hypermotion" in l_req or "segunda divisao espanhola" in l_req:
            where_clauses.append("(leaguename LIKE '%HYPERMOTION%')")
        elif "laliga" in l_req or "la liga" in l_req:
            where_clauses.append("(leaguename LIKE '%LALIGA EA SPORTS%' OR (leaguename LIKE '%LALIGA%' AND leaguename NOT LIKE '%HYPERMOTION%'))")
        elif "serie bkt" in l_req or "serie b italiana" in l_req:
            where_clauses.append("(leaguename LIKE '%Serie BKT%' OR leaguename LIKE '%Serie B Enilive%')")
        elif "serie a" in l_req and "brasil" not in l_req:
            where_clauses.append("((leaguename LIKE '%Serie A%' OR leaguename LIKE '%Enilive%') AND leaguename NOT LIKE '%Brasil%')")
        elif "bundesliga 2" in l_req:
            where_clauses.append("(leaguename LIKE '%Bundesliga 2%')")
        elif "3. liga" in l_req or "3 liga" in l_req:
            where_clauses.append("(leaguename LIKE '%3. Liga%')")
        elif "bundesliga" in l_req:
            where_clauses.append("(leaguename = 'Bundesliga' OR leaguename LIKE '%Bundesliga%')")
        elif "ligue 2" in l_req:
            where_clauses.append("(leaguename LIKE '%Ligue 2%')")
        elif "ligue 1" in l_req:
            where_clauses.append("(leaguename LIKE '%Ligue 1%')")
        elif "portugal" in l_req:
            where_clauses.append("(leaguename LIKE '%Liga Portugal%' OR leaguename LIKE '%Primeira Liga%')")
        elif "eredivisie" in l_req or "holand" in l_req:
            where_clauses.append("(leaguename LIKE '%Eredivisie%')")
        elif "pro league" in l_req or "belg" in l_req or "jupiler" in l_req:
            where_clauses.append("(leaguename LIKE '%1A Pro League%' OR leaguename LIKE '%Pro League%')")
        elif "super lig" in l_req or "turc" in l_req or "turqu" in l_req:
            where_clauses.append("(leaguename LIKE '%Süper Lig%' OR leaguename LIKE '%Super Lig%')")
        elif "saudi" in l_req or "roshn" in l_req or "arabia" in l_req:
            where_clauses.append("(leaguename LIKE '%Saudi%' OR leaguename LIKE '%ROSHN%')")
        elif "mls" in l_req or "american" in l_req:
            where_clauses.append("(leaguename LIKE '%MLS%')")
        elif "scottish" in l_req or "escoc" in l_req:
            where_clauses.append("(leaguename LIKE '%Scottish%')")
        elif "brack" in l_req or "suic" in l_req:
            where_clauses.append("(leaguename LIKE '%Brack%' OR leaguename LIKE '%Super League%')")
        elif "allsvenskan" in l_req or "suec" in l_req:
            where_clauses.append("(leaguename LIKE '%Allsvenskan%')")
        elif "eliteserien" in l_req or "norueg" in l_req:
            where_clauses.append("(leaguename LIKE '%Eliteserien%')")
        elif "superliga" in l_req or "dinamarc" in l_req:
            where_clauses.append("(leaguename LIKE '%3F Superliga%' OR leaguename LIKE '%Superliga%')")
        elif "ekstraklasa" in l_req or "polon" in l_req:
            where_clauses.append("(leaguename LIKE '%Ekstraklasa%')")
        elif "airtricity" in l_req or "irland" in l_req:
            where_clauses.append("(leaguename LIKE '%Airtricity%')")
        elif "libertadores" in l_req:
            where_clauses.append("(leaguename LIKE '%Libertadores%')")
        elif "sudamericana" in l_req or "sul-americana" in l_req:
            where_clauses.append("(leaguename LIKE '%Sudamericana%')")
        else:
            where_clauses.append("leaguename LIKE ?")
            query_args.append(f"%{params['league_name']}%")
    elif params.get("league_query"):
        where_clauses.append("leaguename LIKE ?")
        query_args.append(f"%{params['league_query']}%")

    # 2.7 País onde atua o clube (Club Country - suporte a único ou múltiplos países, ex: Brasil OU México)
    countries_req = params.get("club_countries")
    if not countries_req and params.get("club_country"):
        countries_req = [params["club_country"]]

    if countries_req and not params.get("league_name"):
        c_clauses = []
        for c_item in countries_req:
            cc_norm = normalize_text(str(c_item))
            if "brasil" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Brasileir%' OR leaguename LIKE '%Carioc%' OR leaguename LIKE '%Paulist%' OR leaguename LIKE '%Acesso%')")
            elif "argentina" in cc_norm or "argentin" in cc_norm:
                c_clauses.append("(leaguename = 'LPF' OR leaguename LIKE '%LPF%')")
            elif "mexico" in cc_norm or "mexic" in cc_norm:
                c_clauses.append("(leaguename = 'Liga MX' OR leaguename LIKE '%Liga MX%')")
            elif "uruguai" in cc_norm or "urugua" in cc_norm:
                c_clauses.append("(leaguename LIKE '%AUF%' OR leaguename LIKE '%Uruguay%' OR leaguename LIKE '%Urugua%')")
            elif "inglaterra" in cc_norm or "ingles" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Premier%' OR leaguename LIKE '%EFL%' OR leaguename LIKE '%Championship%' OR leaguename LIKE '%League One%' OR leaguename LIKE '%League Two%')")
            elif "espanha" in cc_norm or "espanhol" in cc_norm:
                c_clauses.append("(leaguename LIKE '%LALIGA%' OR leaguename LIKE '%Hypermotion%')")
            elif "italia" in cc_norm or "italiano" in cc_norm:
                c_clauses.append("((leaguename LIKE '%Serie A%' OR leaguename LIKE '%Enilive%' OR leaguename LIKE '%Serie B%') AND leaguename NOT LIKE '%Brasil%')")
            elif "alemanha" in cc_norm or "alemao" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Bundesliga%' OR leaguename LIKE '%3. Liga%')")
            elif "franca" in cc_norm or "frances" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Ligue 1%' OR leaguename LIKE '%Ligue 2%')")
            elif "portugal" in cc_norm or "portugues" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Liga Portugal%' OR leaguename LIKE '%Primeira Liga%')")
            elif "holanda" in cc_norm or "paises baixos" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Eredivisie%')")
            elif "belgica" in cc_norm or "belga" in cc_norm:
                c_clauses.append("(leaguename LIKE '%1A Pro League%' OR leaguename LIKE '%Pro League%')")
            elif "turquia" in cc_norm or "turco" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Süper Lig%' OR leaguename LIKE '%Super Lig%')")
            elif "arabia" in cc_norm or "saudita" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Saudi%' OR leaguename LIKE '%ROSHN%')")
            elif "estados unidos" in cc_norm or "eua" in cc_norm or "usa" in cc_norm:
                c_clauses.append("(leaguename LIKE '%MLS%')")
            elif "escocia" in cc_norm or "escoces" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Scottish%')")
            elif "suica" in cc_norm or "suico" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Brack%' OR leaguename LIKE '%Super League%')")
            elif "suecia" in cc_norm or "sueco" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Allsvenskan%')")
            elif "noruega" in cc_norm or "noruegues" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Eliteserien%')")
            elif "dinamarca" in cc_norm or "dinamarques" in cc_norm:
                c_clauses.append("(leaguename LIKE '%3F Superliga%' OR leaguename LIKE '%Superliga%')")
            elif "polonia" in cc_norm or "polones" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Ekstraklasa%')")
            elif "irlanda" in cc_norm or "irlandes" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Airtricity%')")
            elif "sul-americana" in cc_norm or "conmebol" in cc_norm:
                c_clauses.append("(leaguename LIKE '%Libertadores%' OR leaguename LIKE '%Sudamericana%')")
        if c_clauses:
            where_clauses.append(f"({' OR '.join(c_clauses)})")

    # 3. Overall e Potencial
    if params.get("min_ovr"):
        where_clauses.append("overallrating >= ?")
        query_args.append(int(params["min_ovr"]))
    if params.get("max_ovr"):
        where_clauses.append("overallrating <= ?")
        query_args.append(int(params["max_ovr"]))
    if params.get("min_pot"):
        where_clauses.append("potential >= ?")
        query_args.append(int(params["min_pot"]))

    # 4. Atributos Específicos (Mínimos e Máximos)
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

    if params.get("min_skillmoves"):
        where_clauses.append("skillmoves >= ?")
        query_args.append(int(params["min_skillmoves"]))
    if params.get("min_weakfoot"):
        where_clauses.append("weakfootabilitytypecode >= ?")
        query_args.append(int(params["min_weakfoot"]))

    if params.get("preferred_foot") is not None:
        p_val = params.get("preferred_foot")
        if isinstance(p_val, str):
            p_norm = normalize_text(p_val)
            p_val = 2 if ("canhot" in p_norm or "esquerd" in p_norm) else (1 if ("destr" in p_norm or "direit" in p_norm) else None)
        try:
            if p_val is not None:
                p_int = int(p_val)
                if p_int in [1, 2]:
                    where_clauses.append("preferredfoot = ?")
                    query_args.append(p_int)
        except Exception:
            pass

    # Ordenação
    order_by = params.get("order_by", "ovr_desc")
    order_map = {
        "ovr_desc": "overallrating DESC, potential DESC",
        "pot_desc": "potential DESC, overallrating DESC",
        "pace_desc": "(sprintspeed + acceleration) DESC, overallrating DESC",
        "heading_desc": "(headingaccuracy + jumping + height) DESC, overallrating DESC",
        "strength_desc": "(strength + stamina) DESC, overallrating DESC",
        "finishing_desc": "(finishing + shotpower) DESC, overallrating DESC",
        "passing_desc": "(vision + shortpassing + longpassing) DESC, overallrating DESC",
        "dribbling_desc": "(dribbling + agility + ballcontrol) DESC, overallrating DESC",
        "defending_desc": "(standingtackle + interceptions + defensiveawareness) DESC, overallrating DESC"
    }
    sql_order = order_map.get(order_by, "overallrating DESC")

    limit = min(50, int(params.get("limit", 20)))
    fetch_limit = limit * 10

    where_sql = " AND ".join(where_clauses)
    query = f"""
        SELECT 
            playerid, firstname, lastname, commonname, Position, Position2, Position3,
            overallrating, potential, sprintspeed, acceleration, finishing, shotpower, longshots,
            shortpassing, longpassing, vision, crossing, dribbling, ballcontrol, agility,
            strength, stamina, jumping, headingaccuracy, standingtackle, slidingtackle,
            interceptions, defensiveawareness, birthdate, height, weight, preferredfoot,
            weakfootabilitytypecode, skillmoves, teamname, teamid, leaguename, leagueid, gender
        FROM players
        WHERE {where_sql}
        ORDER BY {sql_order}
        LIMIT {fetch_limit}
    """

    try:
        cur.execute(query, query_args)
        rows = cur.fetchall()
    except Exception as e:
        print(f"Erro na busca FCM: {e}")
        rows = []
    finally:
        conn.close()

    results = []
    
    def _safe_int(val):
        if val is None: return None
        try:
            s = str(val).strip()
            return int(s) if s else None
        except Exception:
            return None

    def _safe_float(val):
        if val is None: return None
        try:
            s = str(val).strip()
            return float(s) if s else None
        except Exception:
            return None

    max_price = _safe_float(params.get("max_price"))
    min_age = _safe_int(params.get("min_age"))
    max_age = _safe_int(params.get("max_age"))
    min_ovr = _safe_int(params.get("min_ovr"))
    max_ovr = _safe_int(params.get("max_ovr"))
    min_pot = _safe_int(params.get("min_pot"))
    min_pace = _safe_int(params.get("min_pace"))
    max_pace = _safe_int(params.get("max_pace"))
    min_strength = _safe_int(params.get("min_strength"))
    max_strength = _safe_int(params.get("max_strength"))
    min_heading = _safe_int(params.get("min_heading"))
    max_heading = _safe_int(params.get("max_heading"))
    min_finishing = _safe_int(params.get("min_finishing"))
    max_finishing = _safe_int(params.get("max_finishing"))
    min_vision = _safe_int(params.get("min_vision"))
    max_vision = _safe_int(params.get("max_vision"))
    min_passing = _safe_int(params.get("min_passing"))
    max_passing = _safe_int(params.get("max_passing"))
    min_dribbling = _safe_int(params.get("min_dribbling"))
    max_dribbling = _safe_int(params.get("max_dribbling"))
    min_defending = _safe_int(params.get("min_defending"))
    max_defending = _safe_int(params.get("max_defending"))
    min_height = _safe_int(params.get("min_height"))
    max_height = _safe_int(params.get("max_height"))
    is_wonderkid = params.get("is_wonderkid", False)
    limit = min(40, int(params.get("limit", 40)))

    for r in rows:
        name = r["commonname"] if r["commonname"] else f"{r['firstname']} {r['lastname']}".strip()
        calc_market_val, calc_wage, age = calculate_market_value_and_wage(r["overallrating"], r["potential"], r["birthdate"], current_year, r["Position"], ref_date=cur_date)

        if min_ovr and r["overallrating"] < min_ovr:
            continue
        if max_ovr and r["overallrating"] > max_ovr:
            continue
        if min_pot and r["potential"] < min_pot:
            continue
        if min_age and age < min_age:
            continue
        if max_age and age > max_age:
            continue
        if is_wonderkid and (age > 22 or (r["potential"] - r["overallrating"] < 4)):
            continue

        pace = int((r["sprintspeed"] + r["acceleration"]) / 2)
        sho = int((r["finishing"] + r["shotpower"] + r["longshots"]) / 3)
        pas = int((r["shortpassing"] + r["longpassing"] + r["vision"]) / 3)
        dri = int((r["dribbling"] + r["ballcontrol"] + r["agility"]) / 3)
        defense = int((r["standingtackle"] + r["interceptions"] + r["defensiveawareness"]) / 3)
        phy = int((r["strength"] + r["stamina"] + r["jumping"]) / 3)

        if min_pace and pace < min_pace:
            continue
        if max_pace and pace > max_pace:
            continue
        if min_strength and r["strength"] < min_strength:
            continue
        if max_strength and r["strength"] > max_strength:
            continue
        if min_heading and r["headingaccuracy"] < min_heading:
            continue
        if max_heading and r["headingaccuracy"] > max_heading:
            continue
        if min_finishing and r["finishing"] < min_finishing:
            continue
        if max_finishing and r["finishing"] > max_finishing:
            continue
        if min_vision and r["vision"] < min_vision:
            continue
        if max_vision and r["vision"] > max_vision:
            continue
        if min_passing and pas < min_passing:
            continue
        if max_passing and pas > max_passing:
            continue
        if min_dribbling and dri < min_dribbling:
            continue
        if max_dribbling and dri > max_dribbling:
            continue
        if min_defending and defense < min_defending:
            continue
        if max_defending and defense > max_defending:
            continue
        if min_height and r["height"] < min_height:
            continue
        if max_height and r["height"] > max_height:
            continue

        # Destaque de atributos principais
        highlight_tags = []
        if pace >= 85: highlight_tags.append(f"⚡ Vel {pace}")
        if r["headingaccuracy"] >= 80: highlight_tags.append(f"🎯 Cab {r['headingaccuracy']}")
        if r["strength"] >= 82: highlight_tags.append(f"💪 Força {r['strength']}")
        if r["finishing"] >= 80: highlight_tags.append(f"⚽ Fin {r['finishing']}")
        if r["vision"] >= 80: highlight_tags.append(f"👁️ Visão {r['vision']}")
        if r["dribbling"] >= 82: highlight_tags.append(f"🪄 Drible {r['dribbling']}")
        if defense >= 80: highlight_tags.append(f"🛡️ Desarme {defense}")
        if r["potential"] - r["overallrating"] >= 6 and age <= 22: highlight_tags.append(f"⭐ Joia (+{r['potential'] - r['overallrating']})")

        results.append({
            "player_id": r["playerid"],
            "name": name,
            "gender": r.get("gender", 0) if isinstance(r, dict) or hasattr(r, 'get') else 0,
            "position": r["Position"],
            "secondary_positions": [p for p in [r["Position2"], r["Position3"]] if p],
            "team_id": r["teamid"],
            "team_name": r["teamname"],
            "league_name": r["leaguename"],
            "ovr": r["overallrating"],
            "pot": r["potential"],
            "age": age,
            "height": r["height"],
            "weight": r["weight"],
            "preferred_foot": "Canhoto" if r["preferredfoot"] == 2 else "Destro",
            "weak_foot": r["weakfootabilitytypecode"],
            "market_value": float(calc_market_val),
            "weekly_wage": float(calc_wage),
            "is_estimated_value": True,
            "release_clause": float(calc_market_val * 1.5),
            "contract_status_note": f"Passe estimado: R$ {calc_market_val:,.0f} (Aprox.)",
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
            "head_url": get_head_image_path_or_url(r['playerid']),
            "crest_url": get_crest_image_path_or_url(r['teamid'])
        })
        if len(results) >= limit:
            break

    return results

def has_keyword(text, words):
    """Verifica se palavras estão presentes no texto como palavras completas (word boundaries)."""
    for w in words:
        w_clean = re.escape(w.strip())
        if re.search(r'\b' + w_clean + r'\b', text):
            return True
    return False

def extract_attribute_bounds(norm, keywords_num, keywords_min=None, keywords_max=None):
    """
    Extrai faixas (min/max), teto (max) e piso (min) para qualquer atributo FIFA.
    Ex: 'velocidade entre 80 e 90', 'força até 75', 'chute acima de 82'
    Garante que idades ('19 a 23 anos') ou valores ('15 milhões') não sejam capturados indevidamente.
    """
    min_val, max_val = None, None
    kw_pattern = r'\b(?:' + "|".join([re.escape(k) for k in keywords_num]) + r')\b'
    
    # 1. Faixa entre X e Y: "velocidade entre 80 e 90", "overall de 65 a 75"
    m_range = re.search(r'(?:' + kw_pattern + r')\s*(?:entre|de)?\s*(\d{2})\s*(?:e|a|-|ate)\s*(\d{2})(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros|dolar))', norm)
    if not m_range:
        m_range = re.search(r'(?:entre|de)\s*(\d{2})\s*(?:e|a|-|ate)\s*(\d{2})\s*(?:de\s*)?(?:' + kw_pattern + r')(?![\w\s]*(?:anos?))', norm)
    if not m_range:
        m_range = re.search(r'(\d{2})\s*(?:-|a)\s*(\d{2})\s*(?:de\s*)?(?:' + kw_pattern + r')(?![\w\s]*(?:anos?))', norm)
    
    if m_range:
        v1, v2 = int(m_range.group(1)), int(m_range.group(2))
        # Atributos no FIFA/EA FC são avaliados de 40 a 99
        if 40 <= v1 <= 99 and 40 <= v2 <= 99:
            min_val = min(v1, v2)
            max_val = max(v1, v2)

    # 2. Teto / Máximo: "velocidade até 80", "overall até 75", "chute menor que 70"
    if max_val is None:
        m_max = re.search(r'(?:' + kw_pattern + r')\s*(?:de\s*)?(?:ate|maximo|max|no\s*maximo|menor\s*que|menor\s*ou\s*igual\s*a?|teto|abaixo\s*de|menos\s*de)\s*(?:de\s*)?(\d{2})(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros|dolar))', norm)
        if not m_max:
            m_max = re.search(r'(?:ate|no\s*maximo|maximo|teto\s*de|menor\s*que|abaixo\s*de)\s*(?:de\s*)?(\d{2})(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros|dolar))\s*(?:de\s*)?(?:' + kw_pattern + r')', norm)
        if m_max:
            candidate = int(m_max.group(1))
            if 40 <= candidate <= 99:
                max_val = candidate

    # 3. Piso / Mínimo: "velocidade acima de 85", "overall mínimo de 80", "chute maior que 78"
    if min_val is None:
        m_min = re.search(r'(?:' + kw_pattern + r')\s*(?:de\s*)?(?:acima\s*de|maior\s*que|minimo|min|no\s*minimo|a\s*partir\s*de|piso|superior\s*a|pelo\s*menos)\s*(?:de\s*)?(\d{2})(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros|dolar))', norm)
        if not m_min:
            m_min = re.search(r'(?:acima\s*de|no\s*minimo|minimo|maior\s*que|a\s*partir\s*de|superior\s*a|pelo\s*menos)\s*(?:de\s*)?(\d{2})(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros|dolar))\s*(?:de\s*)?(?:' + kw_pattern + r')', norm)
        if m_min:
            candidate = int(m_min.group(1))
            if 40 <= candidate <= 99:
                min_val = candidate

    return min_val, max_val

GLOBAL_LEAGUES_CONFIG = [
    # Brasil (5 divisões do FCM)
    {"id": "brasileirao_b", "name": "Brasileirão Série B", "keywords": ["brasileirao serie b", "serie b do campeonato brasileiro", "serie b brasil", "serie b"], "country": "brasil", "country_name": "Brasil 🇧🇷"},
    {"id": "brasileirao_c", "name": "Brasileirão Série C", "keywords": ["brasileirao serie c", "serie c do campeonato brasileiro", "serie c brasil", "serie c"], "country": "brasil", "country_name": "Brasil 🇧🇷"},
    {"id": "brasileirao_d", "name": "Brasileirão Série D", "keywords": ["brasileirao serie d", "serie d do campeonato brasileiro", "serie d brasil", "serie d"], "country": "brasil", "country_name": "Brasil 🇧🇷"},
    {"id": "liga_acesso", "name": "Liga de Acesso", "keywords": ["liga de acesso", "acesso brasil", "serie e"], "country": "brasil", "country_name": "Brasil 🇧🇷"},
    {"id": "brasileirao", "name": "Brasileirão", "keywords": ["brasileirao", "campeonato brasileiro", "serie a brasil", "primeira divisao do brasil", "futebol brasileiro", "serie a brasileira", "serie a"], "country": "brasil", "country_name": "Brasil 🇧🇷"},

    # Argentina (LPF)
    {"id": "lpf", "name": "LPF", "keywords": ["lpf", "campeonato argentino", "liga argentina", "primeira divisao argentina", "futebol argentino", "liga profissional argentina", "primera division argentina", "liga profesional de futbol"], "country": "argentina", "country_name": "Argentina 🇦🇷"},

    # México (Liga MX - novidade FCM v5.0)
    {"id": "liga_mx", "name": "Liga MX", "keywords": ["liga mx", "campeonato mexicano", "liga mexicana", "primeira divisao mexicana", "futebol mexicano"], "country": "mexico", "country_name": "México 🇲🇽"},

    # Uruguai (Liga AUF Uruguaya - novidade FCM v5.0)
    {"id": "liga_auf", "name": "Liga AUF Uruguaya", "keywords": ["liga auf uruguaya", "liga auf", "campeonato uruguaio", "liga uruguaia", "primeira divisao uruguaia", "futebol uruguaio", "auf uruguaya"], "country": "uruguai", "country_name": "Uruguai 🇺🇾"},

    # Inglaterra
    {"id": "premier_league", "name": "Premier League", "keywords": ["premier league", "campeonato ingles", "primeira divisao inglesa", "premier"], "country": "inglaterra", "country_name": "Inglaterra 🏴󠁧󠁢󠁥󠁮󠁧󠁿"},
    {"id": "efl_championship", "name": "EFL Championship", "keywords": ["championship", "efl championship", "segunda divisao inglesa", "2 divisao inglesa"], "country": "inglaterra", "country_name": "Inglaterra 🏴󠁧󠁢󠁥󠁮󠁧󠁿"},
    {"id": "efl_league_one", "name": "EFL League One", "keywords": ["league one", "efl league one", "terceira divisao inglesa"], "country": "inglaterra", "country_name": "Inglaterra 🏴󠁧󠁢󠁥󠁮󠁧󠁿"},
    {"id": "efl_league_two", "name": "EFL League Two", "keywords": ["league two", "efl league two", "quarta divisao inglesa"], "country": "inglaterra", "country_name": "Inglaterra 🏴󠁧󠁢󠁥󠁮󠁧󠁿"},

    # Espanha
    {"id": "laliga_hypermotion", "name": "LALIGA HYPERMOTION", "keywords": ["laliga hypermotion", "hypermotion", "segunda divisao espanhola", "la liga 2", "laliga 2"], "country": "espanha", "country_name": "Espanha 🇪🇸"},
    {"id": "laliga", "name": "LALIGA EA SPORTS", "keywords": ["la liga", "laliga", "campeonato espanhol", "laliga ea sports", "primeira divisao espanhola"], "country": "espanha", "country_name": "Espanha 🇪🇸"},

    # Itália
    {"id": "serie_bkt", "name": "Serie BKT", "keywords": ["serie bkt", "serie b italiana", "segunda divisao italiana"], "country": "italia", "country_name": "Itália 🇮🇹"},
    {"id": "serie_a_ita", "name": "Serie A Enilive", "keywords": ["serie a enilive", "serie a italiana", "campeonato italiano", "calcio", "primeira divisao italiana"], "country": "italia", "country_name": "Itália 🇮🇹"},

    # Alemanha
    {"id": "bundesliga_2", "name": "Bundesliga 2", "keywords": ["bundesliga 2", "segunda divisao alema", "2 bundesliga"], "country": "alemanha", "country_name": "Alemanha 🇩🇪"},
    {"id": "3_liga", "name": "3. Liga", "keywords": ["3 liga", "3. liga", "terceira divisao alema"], "country": "alemanha", "country_name": "Alemanha 🇩🇪"},
    {"id": "bundesliga", "name": "Bundesliga", "keywords": ["bundesliga", "campeonato alemao", "primeira divisao alema"], "country": "alemanha", "country_name": "Alemanha 🇩🇪"},

    # França
    {"id": "ligue_2", "name": "Ligue 2 BKT", "keywords": ["ligue 2", "segunda divisao francesa", "ligue 2 bkt"], "country": "franca", "country_name": "França 🇫🇷"},
    {"id": "ligue_1", "name": "Ligue 1 McDonald's", "keywords": ["ligue 1", "campeonato frances", "primeira divisao francesa"], "country": "franca", "country_name": "França 🇫🇷"},

    # Portugal
    {"id": "liga_portugal", "name": "Liga Portugal", "keywords": ["liga portugal", "campeonato portugues", "primeira liga", "liga betclic"], "country": "portugal", "country_name": "Portugal 🇵🇹"},

    # Holanda
    {"id": "eredivisie", "name": "Eredivisie", "keywords": ["eredivisie", "campeonato holandes", "liga holandesa", "futebol holandes"], "country": "holanda", "country_name": "Holanda 🇳🇱"},

    # Bélgica
    {"id": "1a_pro_league", "name": "1A Pro League", "keywords": ["1a pro league", "pro league", "jupiler pro league", "campeonato belga", "liga belga", "futebol belga", "jupiler"], "country": "belgica", "country_name": "Bélgica 🇧🇪"},

    # Turquia
    {"id": "super_lig", "name": "Trendyol Süper Lig", "keywords": ["trendyol super lig", "super lig", "campeonato turco", "liga turca", "futebol turco", "trendyol"], "country": "turquia", "country_name": "Turquia 🇹🇷"},

    # Arábia Saudita
    {"id": "saudi_league", "name": "ROSHN Saudi League", "keywords": ["roshn saudi league", "saudi league", "liga saudita", "campeonato saudita", "futebol saudita", "roshn"], "country": "arabia", "country_name": "Arábia Saudita 🇸🇦"},

    # Estados Unidos
    {"id": "mls", "name": "MLS", "keywords": ["mls", "major league soccer", "futebol americano", "liga americana"], "country": "estados unidos", "country_name": "Estados Unidos 🇺🇸"},

    # Escócia
    {"id": "scottish_prem", "name": "Scottish Prem", "keywords": ["scottish prem", "premiership escocesa", "campeonato escoces", "liga escocesa", "scottish premiership"], "country": "escocia", "country_name": "Escócia 🏴󠁧󠁢󠁳󠁣󠁴󠁿"},

    # Suíça
    {"id": "brack_super_league", "name": "Brack Super League", "keywords": ["brack super league", "super league suica", "campeonato suico", "liga suica"], "country": "suica", "country_name": "Suíça 🇨🇭"},

    # Suécia
    {"id": "allsvenskan", "name": "Allsvenskan", "keywords": ["allsvenskan", "campeonato sueco", "liga sueca"], "country": "suecia", "country_name": "Suécia 🇸🇪"},

    # Noruega
    {"id": "eliteserien", "name": "Eliteserien", "keywords": ["eliteserien", "campeonato noruegues", "liga norueguesa"], "country": "noruega", "country_name": "Noruega 🇳🇴"},

    # Dinamarca
    {"id": "3f_superliga", "name": "3F Superliga", "keywords": ["3f superliga", "superliga dinamarquesa", "campeonato dinamarques"], "country": "dinamarca", "country_name": "Dinamarca 🇩🇰"},

    # Polônia
    {"id": "ekstraklasa", "name": "PKO BP Ekstraklasa", "keywords": ["ekstraklasa", "pko bp ekstraklasa", "campeonato polones", "liga polonesa"], "country": "polonia", "country_name": "Polônia 🇵🇱"},

    # Irlanda
    {"id": "sse_airtricity", "name": "SSE Airtricity PD", "keywords": ["sse airtricity", "campeonato irlandes", "liga irlandesa"], "country": "irlanda", "country_name": "Irlanda 🇮🇪"},

    # Competições Continentais
    {"id": "libertadores", "name": "Libertadores", "keywords": ["libertadores", "copa libertadores", "conmebol libertadores", "na libertadores"], "country": "sul-americana", "country_name": "América do Sul 🌎"},
    {"id": "sudamericana", "name": "Sudamericana", "keywords": ["sudamericana", "sul-americana", "copa sul-americana", "conmebol sudamericana", "na sul-americana", "na sudamericana"], "country": "sul-americana", "country_name": "América do Sul 🌎"}
]

COUNTRY_ACTING_MAP = {
    "brasil": {"name": "Brasil 🇧🇷", "keywords": ["no brasil", "do brasil", "jogando no brasil", "que joga no brasil", "que joguem no brasil", "que atuam no brasil", "no futebol brasileiro", "futebol brasileiro", "atuando no brasil", "clubes brasileiros", "times brasileiros", "time brasileiro"]},
    "argentina": {"name": "Argentina 🇦🇷", "keywords": ["na argentina", "da argentina", "jogando na argentina", "que joga na argentina", "que joguem na argentina", "que atuam na argentina", "no futebol argentino", "futebol argentino", "atuando na argentina", "campeonato argentino", "liga argentina", "lpf", "clubes argentinos", "times argentinos"]},
    "mexico": {"name": "México 🇲🇽", "keywords": ["no mexico", "do mexico", "jogando no mexico", "que joga no mexico", "que joguem no mexico", "que atuam no mexico", "no futebol mexicano", "futebol mexicano", "atuando no mexico", "liga mx", "clubes mexicanos", "times mexicanos"]},
    "uruguai": {"name": "Uruguai 🇺🇾", "keywords": ["no uruguai", "do uruguai", "jogando no uruguai", "que joga no uruguai", "que joguem no uruguai", "que atuam no uruguai", "no futebol uruguaio", "futebol uruguaio", "atuando no uruguai", "liga auf", "clubes uruguaios", "times uruguaios"]},
    "inglaterra": {"name": "Inglaterra 🏴󠁧󠁢󠁥󠁮󠁧󠁿", "keywords": ["na inglaterra", "da inglaterra", "que atuam na inglaterra", "que joga na inglaterra", "jogando na inglaterra", "no futebol ingles", "futebol ingles", "atuando na inglaterra", "clubes ingleses", "times ingleses"]},
    "espanha": {"name": "Espanha 🇪🇸", "keywords": ["na espanha", "da espanha", "jogando na espanha", "que joga na espanha", "que atuam na espanha", "no futebol espanhol", "futebol espanhol", "atuando na espanha", "clubes espanhois", "times espanhois"]},
    "italia": {"name": "Itália 🇮🇹", "keywords": ["na italia", "da italia", "jogando na italia", "que joga na italia", "que atuam na italia", "no futebol italiano", "futebol italiano", "atuando na italia", "clubes italianos", "times italianos"]},
    "alemanha": {"name": "Alemanha 🇩🇪", "keywords": ["na alemanha", "da alemanha", "jogando na alemanha", "que joga na alemanha", "no futebol alemao", "futebol alemao", "atuando na alemanha", "clubes alemaes", "times alemaes"]},
    "franca": {"name": "França 🇫🇷", "keywords": ["na franca", "da franca", "jogando na franca", "que joga na franca", "no futebol frances", "futebol frances", "atuando na franca", "clubes franceses", "times franceses"]},
    "portugal": {"name": "Portugal 🇵🇹", "keywords": ["em portugal", "de portugal", "jogando em portugal", "que joga em portugal", "no futebol portugues", "futebol portugues", "atuando em portugal", "clubes portugueses", "times portugueses"]},
    "holanda": {"name": "Holanda 🇳🇱", "keywords": ["na holanda", "da holanda", "nos paises baixos", "jogando na holanda", "no futebol holandes", "futebol holandes", "eredivisie", "clubes holandeses", "times holandeses"]},
    "belgica": {"name": "Bélgica 🇧🇪", "keywords": ["na belgica", "da belgica", "jogando na belgica", "no futebol belga", "futebol belga", "pro league", "jupiler", "clubes belgas", "times belgas"]},
    "turquia": {"name": "Turquia 🇹🇷", "keywords": ["na turquia", "da turquia", "jogando na turquia", "no futebol turco", "futebol turco", "super lig", "clubes turcos", "times turcos"]},
    "arabia": {"name": "Arábia Saudita 🇸🇦", "keywords": ["na arabia", "da arabia", "na arabia saudita", "jogando na arabia", "no futebol saudita", "futebol saudita", "liga saudita", "roshn", "clubes sauditas", "times sauditas"]},
    "estados unidos": {"name": "Estados Unidos 🇺🇸", "keywords": ["nos eua", "nos estados unidos", "na mls", "futebol americano", "liga americana", "major league soccer", "clubes americanos", "times americanos"]},
    "escocia": {"name": "Escócia 🏴󠁧󠁢󠁳󠁣󠁴󠁿", "keywords": ["na escocia", "da escocia", "jogando na escocia", "no futebol escoces", "futebol escoces", "clubes escoceses", "times escoceses"]},
    "suica": {"name": "Suíça 🇨🇭", "keywords": ["na suica", "da suica", "jogando na suica", "no futebol suico", "futebol suico", "clubes suicos", "times suicos"]},
    "suecia": {"name": "Suécia 🇸🇪", "keywords": ["na suecia", "da suecia", "jogando na suecia", "no futebol sueco", "allsvenskan", "clubes suecos", "times suecos"]},
    "noruega": {"name": "Noruega 🇳🇴", "keywords": ["na noruega", "da noruega", "jogando na noruega", "no futebol noruegues", "eliteserien", "clubes noruegueses", "times noruegueses"]},
    "dinamarca": {"name": "Dinamarca 🇩🇰", "keywords": ["na dinamarca", "da dinamarca", "jogando na dinamarca", "no futebol dinamarques", "superliga dinamarquesa", "clubes dinamarqueses", "times dinamarqueses"]},
    "polonia": {"name": "Polônia 🇵🇱", "keywords": ["na polonia", "da polonia", "jogando na polonia", "no futebol polones", "ekstraklasa", "clubes poloneses", "times poloneses"]},
    "irlanda": {"name": "Irlanda 🇮🇪", "keywords": ["na irlanda", "da irlanda", "jogando na irlanda", "no futebol irlandes", "clubes irlandeses", "times irlandeses"]},
    "sul-americana": {"name": "América do Sul 🌎", "keywords": ["na libertadores", "da libertadores", "na sul-americana", "da sul-americana", "no futebol sul-americano", "clubes sul-americanos", "times sul-americanos"]}
}

NATIONALITY_DEMONYMS_MAP = {
    54: ["brasileiro", "brasileiros", "brasileira", "brasileiras", "nascido no brasil", "nascidos no brasil", "de nacionalidade brasileira", "bra"],
    52: ["argentino", "argentinos", "argentina", "argentinas", "nascido na argentina", "nascidos na argentina", "de nacionalidade argentina", "arg"],
    38: ["portugues", "portugueses", "portuguesa", "portuguesas", "nascido em portugal", "de nacionalidade portuguesa", "por"],
    45: ["espanhol", "espanhois", "espanhola", "espanholas", "nascido na espanha", "de nacionalidade espanhola", "esp"],
    18: ["frances", "franceses", "francesa", "francesas", "nascido na franca", "de nacionalidade francesa", "fra"],
    21: ["alemao", "alemaes", "alema", "alemas", "nascido na alemanha", "de nacionalidade alema", "ger"],
    27: ["italiano", "italianos", "italiana", "italianas", "nascido na italia", "de nacionalidade italiana", "ita"],
    14: ["ingles", "ingleses", "inglesa", "inglesas", "nascido na inglaterra", "de nacionalidade inglesa", "eng"],
    60: ["uruguaio", "uruguaios", "uruguaia", "uruguaias", "nascido no uruguai", "de nacionalidade uruguaia", "uru"],
    56: ["colombiano", "colombianos", "colombiana", "colombianas", "nascido na colombia", "col"],
    55: ["chileno", "chilenos", "chilena", "chilenas", "nascido no chile", "chi"],
    34: ["holandes", "holandeses", "holandesa", "holandesas", "nascido na holanda", "ned"],
    7: ["belga", "belgas", "nascido na belgica", "bel"],
    10: ["croata", "croatas", "nascido na croacia", "cro"],
    58: ["paraguaio", "paraguaios", "paraguaia", "paraguaias", "nascido no paraguai", "par"],
    57: ["equatoriano", "equatorianos", "equatoriana", "equatorianas", "nascido no equador", "ecu"],
    59: ["peruano", "peruanos", "peruana", "peruanas", "nascido no peru", "per"],
    61: ["venezuelano", "venezuelanos", "venezuelana", "venezuelanas", "nascido na venezuela", "ven"],
    83: ["mexicano", "mexicanos", "mexicana", "mexicanas", "nascido no mexico", "de nacionalidade mexicana", "mex"],
    95: ["americano", "americanos", "americana", "americanas", "estadunidense", "estadunidenses", "nascido nos estados unidos", "nascido nos eua", "usa"],
    133: ["nigeriano", "nigerianos", "nigeriana", "nigerianas", "nascido na nigeria", "nga"],
    136: ["senegales", "senegaleses", "senegalesa", "senegalesas", "nascido no senegal", "sen"],
    129: ["marroquino", "marroquinos", "marroquina", "marroquinas", "nascido no marrocos", "mar"],
    163: ["japones", "japoneses", "japonesa", "japonesas", "nascido no japao", "jpn"],
    167: ["sul-coreano", "sul-coreanos", "coreano", "coreanos", "nascido na coreia", "kor"],
    36: ["noruegues", "noruegueses", "norueguesa", "norueguesas", "nascido na noruega", "nor"],
    46: ["sueco", "suecos", "sueca", "suecas", "nascido na suecia", "swe"],
    13: ["dinamarques", "dinamarqueses", "dinamarquesa", "dinamarquesas", "nascido na dinamarca", "den"],
    37: ["polones", "poloneses", "polonesa", "polonesas", "nascido na polonia", "pol"],
    48: ["turco", "turcos", "turca", "turcas", "nascido na turquia", "tur"],
    47: ["suico", "suicos", "suica", "suicas", "nascido na suica", "sui"],
    4: ["austriaco", "austriacos", "austriaca", "austriacas", "nascido na austria", "aut"],
    39: ["servio", "servios", "servia", "servias", "nascido na servia", "srb"],
    49: ["ucraniano", "ucranianos", "ucraniana", "ucranianas", "nascido na ucrania", "ukr"],
    50: ["gales", "galeses", "galesa", "galesas", "nascido no pais de gales", "wal"]
}

CONTINENT_REGIONS_MAP = {
    "america_do_sul": {
        "name": "América do Sul",
        "keywords": [
            "america do sul", "américa do sul", "sul-americano", "sulamericano", 
            "sul-americana", "sulamericana", "sul-americanos", "sulamericanos", 
            "sul-americanas", "sulamericanas", "conmebol", "paises da america do sul",
            "paises da américa do sul", "pais da america do sul", "pais da américa do sul",
            "aqui da america do sul", "aqui da américa do sul", "sul americano", "sul americana",
            "nascido na america do sul", "nascidos na américa do sul", "futebol sul americano", "futebol sul-americano"
        ],
        "nationality_ids": [52, 53, 54, 55, 56, 57, 58, 59, 60, 61],
        "countries": ["Argentina", "Bolívia", "Brasil", "Chile", "Colômbia", "Equador", "Paraguai", "Peru", "Uruguai", "Venezuela"]
    },
    "europa": {
        "name": "Europa",
        "keywords": ["europa", "europeu", "europeus", "europeia", "europeias", "uefa", "continente europeu", "paises europeus", "pais europeu"],
        "nationality_ids": [14, 18, 21, 27, 34, 38, 45, 7, 10, 13, 36, 37, 46, 47, 48],
        "countries": ["Inglaterra", "França", "Alemanha", "Itália", "Holanda", "Portugal", "Espanha", "Bélgica", "Croácia", "Dinamarca", "Noruega", "Polônia", "Suécia", "Suíça", "Turquia"]
    },
    "africa": {
        "name": "África",
        "keywords": ["africa", "áfrica", "africano", "africanos", "africana", "africanas", "continente africano", "caf", "paises africanos", "pais africano"],
        "nationality_ids": [133, 136, 129, 114, 117],
        "countries": ["Nigéria", "Senegal", "Marrocos", "Costa do Marfim", "Gana"]
    }
}

EA_FC_SEARCH_DICTIONARY = {
    # 1. Posições (mapeia fala em português para a sigla/ID do FC Mania)
    "posicoes": {
        "goleiro": {
            "siglas": ["GK"],
            "termos": ["gk", "goleiro", "goleiros", "arqueiro", "arqueiros", "guarda-redes", "gol", "no gol"]
        },
        "zagueiro": {
            "siglas": ["CB"],
            "termos": ["cb", "zagueiro", "zagueiros", "beque", "beques", "zaga", "quarto zagueiro", "defensor central", "miolo de zaga", "zag"]
        },
        "lateral_direito": {
            "siglas": ["RB", "RWB"],
            "termos": ["rb", "rwb", "lateral direito", "laterais direitos", "ala direito", "alas direitos", "ala direita", "alas direitas", "ld", "add"]
        },
        "lateral_esquerdo": {
            "siglas": ["LB", "LWB"],
            "termos": ["lb", "lwb", "lateral esquerdo", "laterais esquerdos", "ala esquerdo", "alas esquerdos", "ala esquerda", "alas esquerdas", "le", "ade"]
        },
        "volante": {
            "siglas": ["CDM"],
            "termos": ["cdm", "volante", "volantes", "primeiro volante", "trinco", "cabeça de área", "cabeca de area", "meio-campo defensivo", "vol", "marcação no meio", "cão de guarda", "cao de guarda", "pitbull"]
        },
        "segundo_volante": {
            "siglas": ["CDM", "CM"],
            "termos": ["segundo volante", "segundos volantes", "volante que sai", "volante misto", "volante construtor"]
        },
        "meia_central": {
            "siglas": ["CM"],
            "termos": ["cm", "meia central", "meias centrais", "ritmista", "meio-campo central", "meio campo central", "mc"]
        },
        "meia_atacante": {
            "siglas": ["CAM"],
            "termos": ["cam", "meia atacante", "armador", "armadores", "camisa 10", "meia de ligação", "meia de ligacao", "meia ofensivo", "meia de criação", "meia de criacao", "mei", "meia armador"]
        },
        "ponta_direita": {
            "siglas": ["RW", "RM"],
            "termos": ["rw", "rm", "ponta direita", "pontas direitas", "extremo direito", "extremos direitos", "ala direita", "pd", "md", "lado direito ofensivo"]
        },
        "ponta_esquerda": {
            "siglas": ["LW", "LM"],
            "termos": ["lw", "lm", "ponta esquerda", "pontas esquerdas", "extremo esquerdo", "extremos esquerdos", "ala esquerda", "pe", "me", "lado esquerdo ofensivo"]
        },
        "atacante": {
            "siglas": ["ST", "CF"],
            "termos": ["st", "cf", "atacante", "atacantes", "centroavante", "centroavantes", "pivô", "pivo", "homem de área", "homem de area", "camisa 9", "segundo atacante", "ata", "sa"]
        }
    },

    # 1.1 Setores Amplos (quando o usuário pede o setor inteiro)
    "setores": {
        "ataque": {
            "siglas": ["ST", "CF", "LW", "RW", "LM", "RM"],
            "termos": ["no ataque", "para o ataque", "jogar no ataque", "do ataque", "setor ofensivo", "linha de frente", "na frente", "setor de ataque", "homens de frente", "ofensivos"]
        },
        "meio_campo": {
            "siglas": ["CAM", "CM", "CDM", "LM", "RM"],
            "termos": ["no meio de campo", "no meio", "para o meio", "do meio", "setor de meio", "meio campo", "meio-campo", "meio campistas", "setor central"]
        },
        "defesa": {
            "siglas": ["CB", "LB", "RB", "LWB", "RWB"],
            "termos": ["na defesa", "para a defesa", "setor defensivo", "sistema defensivo", "linha defensiva", "linha de tras", "linha de trás", "defensores"]
        },
        "laterais": {
            "siglas": ["LB", "RB", "LWB", "RWB"],
            "termos": ["lateral", "laterais", "ala", "alas", "lat"]
        },
        "pontas": {
            "siglas": ["LW", "RW", "LM", "RM"],
            "termos": ["ponta", "pontas", "extremo", "extremos", "beirada", "corredor", "jogadores de lado"]
        }
    },

    # 2. Termos Relativos de Altura (coluna `height` em cm na DB)
    "altura": {
        "muito_alto": {"min": 190, "max": 210, "termos": ["muito alto", "muito altos", "gigante", "gigantes", "torre", "torres", "pivô alto", "pivo alto"]},
        "alto": {"min": 184, "max": 210, "termos": ["alto", "altos", "estatura boa", "bom de cabeça", "bom de cabeca", "porte físico alto", "porte fisico alto", "estatura elevada"]},
        "medio": {"min": 175, "max": 183, "termos": ["estatura média", "estatura media", "altura normal", "porte médio", "porte medio", "altura mediana"]},
        "baixo": {"min": 155, "max": 174, "termos": ["baixo", "baixos", "baixinho", "baixinhos", "pequeno", "pequenos", "baixo centro de gravidade", "baixa estatura"]}
    },

    # 3. Termos Relativos de Idade (coluna `birthdate` / cálculo de idade)
    "idade": {
        "jovem": {
            "min": 16, 
            "max": 22, 
            "termos": ["jovem", "jovens", "promessa", "promessas", "garoto", "garotos", "novo", "novos", "cria da base", "sub-20", "sub-21", "sub-22", "sub-23", "sub 20", "sub 21", "sub 23", "novinho", "novinhos", "joia", "joias", "revelação", "revelacao", "moleque", "moleques", "menino da vila", "cria"]
        },
        "em_evolucao": {
            "min": 23, 
            "max": 23, 
            "termos": ["em evolução", "em evolucao", "quase pronto", "transição", "transicao", "desenvolvimento"]
        },
        "no_auge": {
            "min": 24, 
            "max": 31, 
            "termos": ["no auge", "maduro", "maduros", "pronto", "prontos", "experiente mas novo", "fase boa", "titular absoluto", "pico físico", "pico fisico", "no auge da carreira", "ápice", "apice"]
        },
        "veterano": {
            "min": 32, 
            "max": 45, 
            "termos": ["veterano", "veteranos", "velho", "velhos", "rodado", "rodados", "experiente", "experientes", "casca grossa", "fim de carreira", "tiozão", "tiozao", "medalhão", "medalhao", "aposentando"]
        }
    },

    # 4. Pé Preferencial (coluna `preferredfoot`: 1 = Destro, 2 = Canhoto)
    "pe_preferencial": {
        "canhoto": {
            "id": 2,
            "termos": ["canhoto", "canhotos", "pé esquerdo", "pe esquerdo", "perna esquerda", "perna boa esquerda", "canhota", "canhotinha"]
        },
        "destro": {
            "id": 1,
            "termos": ["destro", "destros", "pé direito", "pe direito", "perna direita", "perna boa direita", "destra"]
        },
        "ambidestro": {
            "id": 0,
            "termos": ["ambidestro", "ambidestros", "duas pernas", "chuta com as duas", "bate com as duas", "duas pernas boas"]
        }
    },

    # 5. Atributos Chave e Slangs de Gameplay (mapeia adjetivo para atributo real)
    "atributos": {
        "pace": {
            "coluna": "sprintspeed",
            "termos": ["rapido", "rapidos", "veloz", "velozes", "velocista", "velocistas", "flecha", "correria", "com velocidade", "muita velocidade", "arrancada", "turbo", "foguete"],
            "keywords_num": ["velocidade", "pace", "ritmo", "sprint", "aceleracao", "arrancada"],
            "padrao_min": 82,
            "order_by": "pace_desc"
        },
        "shooting": {
            "coluna": "finishing",
            "termos": ["finalizador", "finalizadores", "matador", "matadores", "artilheiro", "artilheiros", "chuta bem", "goleador", "goleadores", "bom chute", "chute forte", "chutaço", "faro de gol"],
            "keywords_num": ["finalizacao", "finalizacoes", "chute", "conclusao", "remate", "finalizador"],
            "padrao_min": 80,
            "order_by": "finishing_desc"
        },
        "passing": {
            "coluna": "shortpassing",
            "termos": ["passador", "passadores", "garçom", "garcom", "boa visão", "boa visao", "bom passe", "lançador", "lancador", "passe refinado", "cérebro", "cerebro", "visão apurada", "criativo", "organizador"],
            "keywords_num": ["passe", "passes", "visao", "armacao", "cruzamento", "lancamento"],
            "padrao_min": 78,
            "order_by": "passing_desc"
        },
        "dribbling": {
            "coluna": "dribbling",
            "termos": ["habilidoso", "habilidosos", "driblador", "dribladores", "liso", "lisos", "bom de drible", "técnico", "tecnico", "mágico", "magico", "elástico", "elastico", "ginga"],
            "keywords_num": ["drible", "dribles", "habilidade", "agilidade", "controle", "conducao"],
            "padrao_min": 80,
            "order_by": "dribbling_desc"
        },
        "defending": {
            "coluna": "standingtackle",
            "termos": ["bom marcador", "bons marcadores", "xerife", "xerifes", "paredão", "paredao", "forte na marcação", "forte na marcacao", "desarmador", "pitbull", "cão de guarda", "cao de guarda", "muralha", "carrasco"],
            "keywords_num": ["defesa", "desarme", "marcacao", "combate", "bancada", "interceptacao"],
            "padrao_min": 78,
            "order_by": "defending_desc"
        },
        "physical": {
            "coluna": "strength",
            "termos": ["forte", "fortes", "físico", "fisico", "tanque", "tanques", "robusto", "pesado", "aguenta tranco", "imposição física", "imposicao fisica", "troncudo", "vigoroso"],
            "keywords_num": ["forca", "fisico", "porte", "vigor", "stamina", "resistencia"],
            "padrao_min": 82,
            "order_by": "strength_desc"
        },
        "heading": {
            "coluna": "headingaccuracy",
            "termos": ["bom de cabeça", "bom de cabeca", "cabeceador", "cabeceadores", "forte no ar", "jogo aéreo", "jogo aereo", "forte no alto", "bom no ar", "cabeçada"],
            "keywords_num": ["cabeceio", "jogo aereo", "aereo", "cabecada", "impulsao"],
            "padrao_min": 78,
            "order_by": "heading_desc"
        },
        "stamina": {
            "coluna": "stamina",
            "termos": ["incansável", "incansavel", "motorzinho", "pulmão", "pulmao", "fôlego", "folego", "corre o jogo todo", "fôlego infinito", "stamina alta", "resistente"],
            "keywords_num": ["stamina", "resistencia", "folego"],
            "padrao_min": 82,
            "order_by": "strength_desc"
        }
    },

    # 6. Operadores de Escala (para Overall, Potencial, Valor e Idade)
    "operadores": {
        "maximo": ["até", "no máximo", "abaixo de", "menos de", "teto de", "teto", "menor que", "menor ou igual a", "no maximo", "ate", "ou menos", "para baixo"],
        "minimo": ["no mínimo", "acima de", "a partir de", "pelo menos", "mais de", "maior que", "superior a", "piso de", "piso", "no minimo", "ou mais", "para cima"],
        "exato": ["exatamente", "cravado em", "igual a", "cravado"]
    },

    # 7. Habilidades Especiais: Fintas (Skill Moves) & Perna Ruim (Weak Foot)
    "skills_e_pernas": {
        "skill_5": {"min": 5, "termos": ["5 estrelas de drible", "5 estrelas de finta", "5* drible", "5* de drible", "5* finta", "cinco estrelas de drible", "driblador 5 estrelas"]},
        "skill_4": {"min": 4, "termos": ["4 estrelas de drible", "4 estrelas de finta", "4* drible", "4* de drible", "4* finta", "quatro estrelas de drible"]},
        "weakfoot_5": {"min": 5, "termos": ["5 estrelas de perna ruim", "5 estrelas de perna fraca", "5* perna ruim", "5* perna fraca", "ambidestro 5 estrelas", "cinco estrelas de perna ruim"]},
        "weakfoot_4": {"min": 4, "termos": ["4 estrelas de perna ruim", "4 estrelas de perna fraca", "4* perna ruim", "4* perna fraca", "quatro estrelas de perna ruim"]}
    },

    # 8. Potencial & Wonderkids
    "potencial_wonderkids": {
        "wonderkid": {
            "min_pot": 82, "max_age": 22, "is_wonderkid": True,
            "termos": ["wonderkid", "wonderkids", "promessa mundial", "futuro craque", "diamante bruto", "joia mundial", "menino de ouro", "super promessa", "joia da base", "garoto de ouro"]
        },
        "alto_potencial": {
            "min_pot": 80,
            "termos": ["com grande potencial", "alto potencial", "muito potencial", "potencial alto", "bom potencial", "para evoluir", "com margem de evolução"]
        }
    },

    # 9. Gênero (0 = Masculino, 1 = Feminino)
    "genero": {
        "feminino": {
            "id": 1,
            "termos": ["feminino", "feminina", "femininas", "mulher", "mulheres", "jogadora", "jogadoras", "futebol feminino", "time feminino", "elenco feminino", "atletas femininas"]
        },
        "masculino": {
            "id": 0,
            "termos": ["masculino", "masculina", "homens", "jogador", "jogadores", "futebol masculino", "time masculino"]
        }
    },

    # 10. Nível / Faixa Qualitativa de Overall
    "qualidade_tier": {
        "estrela": {"min_ovr": 85, "termos": ["estrela", "craque", "craques", "top mundial", "classe mundial", "nível mundial", "balon d'or", "nível champions", "melhores do mundo"]},
        "elite": {"min_ovr": 80, "max_ovr": 84, "termos": ["titular de elite", "alto nível", "jogador de elite", "primeira prateleira"]},
        "medio_bom": {"min_ovr": 74, "max_ovr": 79, "termos": ["bom jogador", "bom reserva", "bom titular", "nível série a", "composição de elenco"]},
        "modesto": {"min_ovr": 62, "max_ovr": 73, "termos": ["modesto", "humilde", "custo-benefício", "custo beneficio", "barato para série b", "nível série b", "nível série c"]}
    }
}

def parse_natural_language_scout_query(user_msg):
    """
    Decodifica termos do usuário em parâmetros de busca profundos, utilizando
    o EA_FC_SEARCH_DICTIONARY e distinguindo setores, ligas de atuação e nacionalidade.
    """
    norm = normalize_text(user_msg)
    # Limite padrão de 40 jogadores (com suporte a menção explícita na frase, máx 40)
    scout_limit = 40
    m_lim = re.search(r'(?:top|mostrar?|listar?|trazer?|traga|mostre|liste|ate)\s*(\d{1,3})\b', norm)
    if not m_lim:
        m_lim = re.search(r'\b(\d{1,3})\s*(?:jogadores|atletas|nomes|opcoes|opções|alvos)\b', norm)
    if m_lim:
        try:
            cand_lim = int(m_lim.group(1))
            if 1 <= cand_lim <= 40:
                scout_limit = cand_lim
            elif cand_lim > 40:
                scout_limit = 40
        except Exception:
            pass

    params = {
        "limit": scout_limit,
        "order_by": "ovr_desc",
        "recognized": False
    }

    # =========================================================================
    # 0. GÊNERO (0 = Masculino, 1 = Feminino)
    # =========================================================================
    if has_keyword(norm, EA_FC_SEARCH_DICTIONARY["genero"]["feminino"]["termos"]):
        params["gender"] = 1
        params["gender_name"] = "Feminino"
    else:
        params["gender"] = 0
        params["gender_name"] = "Masculino"

    # =========================================================================
    # 0.1 IDENTIFICAÇÃO DE CAMPEONATO / LIGA ESPECÍFICA (GLOBAL LEAGUES MAP)
    # =========================================================================
    detected_league = None
    all_league_candidates = []
    for l_cfg in GLOBAL_LEAGUES_CONFIG:
        for kw in l_cfg["keywords"]:
            if has_keyword(norm, [kw]):
                all_league_candidates.append((len(kw), l_cfg, kw))
    if all_league_candidates:
        all_league_candidates.sort(key=lambda x: x[0], reverse=True)
        best_len, best_l_cfg, best_kw = all_league_candidates[0]
        params["league_name"] = best_l_cfg["name"]
        if "country" in best_l_cfg:
            params["club_country"] = best_l_cfg["country"]
            params["club_country_name"] = best_l_cfg["country_name"]
        detected_league = best_l_cfg

    # =========================================================================
    # 0.2 IDENTIFICAÇÃO DE PAÍS ONDE O JOGADOR ATUA (SE NÃO DETECTOU LIGA ESPECÍFICA)
    # =========================================================================
    if not detected_league:
        matched_countries = []
        for c_id, c_data in COUNTRY_ACTING_MAP.items():
            for kw in c_data["keywords"]:
                if has_keyword(norm, [kw]):
                    if c_id not in matched_countries:
                        matched_countries.append(c_id)
                    break
        if matched_countries:
            params["club_countries"] = matched_countries
            params["club_country"] = matched_countries[0]
            params["club_country_name"] = " / ".join([COUNTRY_ACTING_MAP[cid]["name"] for cid in matched_countries])

    # =========================================================================
    # 0.3 NACIONALIDADE DE NASCIMENTO (CONTINENTES, REGIÕES E GENTÍLICOS)
    # =========================================================================
    norm_for_nat = norm
    if params.get("club_country"):
        c_info = COUNTRY_ACTING_MAP.get(params["club_country"])
        if c_info:
            for kw in c_info["keywords"]:
                norm_for_nat = norm_for_nat.replace(kw, " ")
    if detected_league:
        for kw in detected_league["keywords"]:
            norm_for_nat = norm_for_nat.replace(kw, " ")

    # 0.3.1 Continentes e Regiões Amplas (ex: América do Sul, Europa, África)
    matched_region = None
    for r_key, r_data in CONTINENT_REGIONS_MAP.items():
        for kw in r_data["keywords"]:
            if has_keyword(norm_for_nat, [kw]) or (len(kw.split()) > 1 and kw in norm_for_nat):
                matched_region = r_data
                break
        if matched_region:
            break

    if matched_region:
        params["region"] = matched_region["name"]
        params["nationality_ids"] = list(matched_region["nationality_ids"])
        params["nationality_name"] = matched_region["name"]
    else:
        all_nat_candidates = []
        for nat_id, demonyms in NATIONALITY_DEMONYMS_MAP.items():
            for d in demonyms:
                if has_keyword(norm_for_nat, [d]):
                    all_nat_candidates.append((len(d), nat_id, demonyms[0]))
        if all_nat_candidates:
            all_nat_candidates.sort(key=lambda x: x[0], reverse=True)
            _, best_nat_id, best_nat_name = all_nat_candidates[0]
            params["nationality_id"] = best_nat_id
            params["nationality_name"] = best_nat_name.capitalize()

    # =========================================================================
    # 1. SETORES E POSIÇÕES ESPECÍFICAS (VIA EA_FC_SEARCH_DICTIONARY)
    # =========================================================================
    has_pos = False

    # A. Posições pontuais e específicas
    pos_candidates = []
    for pos_key, pos_val in EA_FC_SEARCH_DICTIONARY["posicoes"].items():
        for term in pos_val["termos"]:
            if has_keyword(norm, [term]):
                pos_candidates.append((len(term), pos_val["siglas"]))
    if pos_candidates:
        pos_candidates.sort(key=lambda x: x[0], reverse=True)
        params["positions"] = pos_candidates[0][1]
        has_pos = True

    # B. Setores Amplos (se nenhuma posição específica foi encontrada)
    if not has_pos:
        for setor_key, setor_val in EA_FC_SEARCH_DICTIONARY["setores"].items():
            for term in setor_val["termos"]:
                if has_keyword(norm, [term]) or (len(term.split()) > 1 and term in norm):
                    params["positions"] = setor_val["siglas"]
                    has_pos = True
                    break
            if has_pos:
                break

    # =========================================================================
    # 2. OVERALL (OVR / RATING / NOTA / GERAL / OVER)
    # =========================================================================
    # Faixa: "overall entre 70 e 75", "de 70 a 75 de over", "70-75 de overall"
    m_range_ovr = re.search(r'(?:overall|ovr|rating|over|geral|nota)?\s*(?:entre|de)\s*(\d{2})\s*(?:e|a|-|ate)\s*(\d{2})\s*(?:de\s*)?(?:overall|ovr|rating|over|geral|nota)?(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros))', norm)
    if m_range_ovr:
        v1, v2 = int(m_range_ovr.group(1)), int(m_range_ovr.group(2))
        if 40 <= v1 <= 99 and 40 <= v2 <= 99:
            params["min_ovr"] = min(v1, v2)
            params["max_ovr"] = max(v1, v2)

    # Teto explícito: "até 75", "máximo 75", "no máximo 75 de over", "over até 70", "menos de 75 de overall"
    if "max_ovr" not in params:
        m_max_ovr = re.search(r'(?:ate|no\s*maximo|maximo|teto\s*de|teto|menor\s*que|abaixo\s*de|menos\s*de|com\s*over\s*ate|over\s*ate)\s*(?:de\s*)?(\d{2})\s*(?:de\s*)?(?:overall|ovr|rating|over|geral|nota)?(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros))', norm)
        if not m_max_ovr:
            m_max_ovr = re.search(r'(?:overall|ovr|rating|over|geral|nota)\s*(?:ate|no\s*maximo|maximo|teto|menor\s*que|abaixo\s*de|menos\s*de)\s*(?:de\s*)?(\d{2})', norm)
        if not m_max_ovr:
            m_max_ovr = re.search(r'(\d{2})\s*(?:de\s*)?(?:overall|ovr|rating|over|geral|nota)\s*(?:para\s*baixo|no\s*maximo|maximo|teto|ou\s*menos)', norm)
        if m_max_ovr:
            cand = int(m_max_ovr.group(1))
            if 40 <= cand <= 99:
                params["max_ovr"] = cand

    # Piso explícito: "acima de 75", "mínimo 75", "a partir de 75", "over maior que 75", "mais de 75 de over"
    if "min_ovr" not in params:
        # 1. Padrões explícitos com over / overall / rating / nota
        m_min_ovr = re.search(r'(?:overall|ovr|rating|over|geral|nota)\s*(?:acima\s*de|no\s*minimo|minimo|piso|maior\s*que|a\s*partir\s*de|mais\s*de|superior\s*a|com\s*over\s*acima\s*de)\s*(?:de\s*)?(\d{2})', norm)
        if not m_min_ovr:
            m_min_ovr = re.search(r'(?:acima\s*de|no\s*minimo|minimo|piso\s*de|piso|maior\s*que|a\s*partir\s*de|mais\s*de|superior\s*a)\s*(?:de\s*)?(\d{2})\s*(?:de\s*)?(?:overall|ovr|rating|over|geral|nota)', norm)
        if not m_min_ovr:
            m_min_ovr = re.search(r'(\d{2})\s*(?:de\s*)?(?:overall|ovr|rating|over|geral|nota)\s*(?:para\s*cima|no\s*minimo|minimo|piso|ou\s*mais)', norm)
        
        # 2. Padrão genérico "acima de 75", DESDE QUE NÃO seja preceded/followed por atributos específicos (ritmo, passe, etc.)
        if not m_min_ovr:
            m_cand_generic = re.search(r'(?:acima\s*de|no\s*minimo|minimo|piso\s*de|piso|maior\s*que|a\s*partir\s*de|mais\s*de|superior\s*a)\s*(?:de\s*)?(\d{2})', norm)
            if m_cand_generic:
                s_idx, e_idx = m_cand_generic.start(), m_cand_generic.end()
                before_ctx = norm[max(0, s_idx - 30):s_idx].strip()
                after_ctx = norm[e_idx:min(len(norm), e_idx + 30)].strip()
                attr_terms = ["ritmo", "pace", "velocidade", "rapidez", "chute", "finalizacao", "passe", "drible", "defesa", "desarme", "fisico", "forca", "altura", "estatura", "idade", "anos", "potencial", "pot", "milh", "mi", "mil"]
                is_attr_related = any(has_keyword(before_ctx, [t]) or has_keyword(after_ctx, [t]) for t in attr_terms)
                if not is_attr_related:
                    m_min_ovr = m_cand_generic

        if m_min_ovr:
            cand = int(m_min_ovr.group(1))
            if 40 <= cand <= 99:
                params["min_ovr"] = cand

    # Caso singular "overall 72" / "volante de 70 de over" / "com 75 de over" / "over 75"
    if "min_ovr" not in params and "max_ovr" not in params:
        m_single_ovr = re.search(r'(?:overall|ovr|rating|over|geral|nota)\s*(?:de\s*)?(\d{2})(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros))', norm)
        if not m_single_ovr:
            m_single_ovr = re.search(r'(?:com|de)?\s*(\d{2})\s*(?:de\s*)?(?:overall|ovr|rating|over|geral|nota)(?!\s*(?:anos?|milh|mi\b|m\b|mil\b|k\b|reais|euros))', norm)
        if m_single_ovr:
            v = int(m_single_ovr.group(1))
            if 40 <= v <= 99:
                params["max_ovr"] = v

    # Qualidade Geral / Tier Qualitativo de Overall
    if "min_ovr" not in params and "max_ovr" not in params:
        for tier_key, tier_val in EA_FC_SEARCH_DICTIONARY.get("qualidade_tier", {}).items():
            if has_keyword(norm, tier_val["termos"]):
                if "min_ovr" in tier_val: params["min_ovr"] = tier_val["min_ovr"]
                if "max_ovr" in tier_val: params["max_ovr"] = tier_val["max_ovr"]
                break

    # Potencial
    m_pot = re.search(r'(?:potencial|pot)\s*(?:acima\s*de|minimo|maior\s*que|de|a\s*partir\s*de|no\s*minimo|ate)?\s*(\d{2})', norm)
    if m_pot:
        p_val = int(m_pot.group(1))
        if 50 <= p_val <= 99:
            params["min_pot"] = p_val

    # =========================================================================
    # 3. ATRIBUTOS CHAVE E SLANGS DE GAMEPLAY (VIA EA_FC_SEARCH_DICTIONARY)
    # =========================================================================
    for attr_key, attr_cfg in EA_FC_SEARCH_DICTIONARY["atributos"].items():
        min_v, max_v = extract_attribute_bounds(norm, attr_cfg.get("keywords_num", [attr_key]))
        param_min_key = f"min_{attr_key}"
        param_max_key = f"max_{attr_key}"

        if min_v: params[param_min_key] = min_v
        if max_v: params[param_max_key] = max_v

        # Se não informou valor numérico, mas usou adjetivo / gíria de gameplay
        if not min_v and not max_v and has_keyword(norm, attr_cfg["termos"]):
            if attr_cfg.get("padrao_min"):
                params[param_min_key] = attr_cfg["padrao_min"]
            if params.get("order_by") == "ovr_desc" and attr_cfg.get("order_by"):
                params["order_by"] = attr_cfg["order_by"]

    # =========================================================================
    # 4. TERMOS RELATIVOS DE ALTURA (VIA EA_FC_SEARCH_DICTIONARY)
    # =========================================================================
    m_alt = re.search(r'(?:altura|alto|medindo|estatura)\s*(?:acima\s*de|minimo|de|com)?\s*(\d{3})\s*(?:cm)?', norm)
    if not m_alt:
        m_alt2 = re.search(r'(\d)\s*(?:,|\.)\s*(\d{2})\s*(?:m|metros?)', norm)
        if m_alt2:
            alt_cm = int(m_alt2.group(1)) * 100 + int(m_alt2.group(2))
            params["min_height"] = alt_cm
    elif m_alt:
        params["min_height"] = int(m_alt.group(1))

    if "min_height" not in params:
        for alt_key, alt_cfg in EA_FC_SEARCH_DICTIONARY["altura"].items():
            if has_keyword(norm, alt_cfg["termos"]):
                params["min_height"] = alt_cfg["min"]
                if "max" in alt_cfg and alt_cfg["max"] < 210:
                    params["max_height"] = alt_cfg["max"]
                break

    # =========================================================================
    # 5. TERMOS RELATIVOS DE IDADE (VIA EA_FC_SEARCH_DICTIONARY)
    # =========================================================================
    m_age_range = re.search(r'(?:entre|de)\s*(\d{2})\s*(?:e|a|-|ate)\s*(\d{2})\s*anos?', norm)
    if m_age_range:
        a1, a2 = int(m_age_range.group(1)), int(m_age_range.group(2))
        params["min_age"] = min(a1, a2)
        params["max_age"] = max(a1, a2)
    else:
        m_age_max = re.search(r'(?:ate|no\s*maximo|sub|com\s*menos\s*de|menos\s*de)\s*(\d{2})\s*(?:anos?)?', norm)
        if m_age_max:
            val_a = int(m_age_max.group(1))
            if 15 <= val_a <= 40:
                params["max_age"] = val_a
        
        m_age_min = re.search(r'(?:acima\s*de|a\s*partir\s*de|com\s*mais\s*de|mais\s*de|veterano\s*de)\s*(\d{2})\s*(?:anos?)?', norm)
        if m_age_min:
            val_a2 = int(m_age_min.group(1))
            if 15 <= val_a2 <= 40:
                params["min_age"] = val_a2

    if "min_age" not in params and "max_age" not in params:
        for idade_key, idade_cfg in EA_FC_SEARCH_DICTIONARY["idade"].items():
            if has_keyword(norm, idade_cfg["termos"]):
                params["min_age"] = idade_cfg["min"]
                params["max_age"] = idade_cfg["max"]
                break

    # Wonderkids / Promessas de Elite
    for wk_key, wk_cfg in EA_FC_SEARCH_DICTIONARY["potencial_wonderkids"].items():
        if has_keyword(norm, wk_cfg["termos"]):
            if wk_cfg.get("is_wonderkid"):
                params["is_wonderkid"] = True
                params["max_age"] = min(params.get("max_age", 45), wk_cfg.get("max_age", 22))
            if wk_cfg.get("min_pot"):
                params["min_pot"] = max(params.get("min_pot", 0), wk_cfg["min_pot"])
            params["order_by"] = "pot_desc"
            break

    # =========================================================================
    # 6. PÉ PREFERENCIAL (VIA EA_FC_SEARCH_DICTIONARY: 1 = Destro, 2 = Canhoto)
    # =========================================================================
    for foot_key, foot_cfg in EA_FC_SEARCH_DICTIONARY["pe_preferencial"].items():
        if has_keyword(norm, foot_cfg["termos"]):
            if foot_cfg["id"] in [1, 2]:
                params["preferred_foot"] = foot_cfg["id"]
                params["preferred_foot_name"] = "Canhoto" if foot_cfg["id"] == 2 else "Destro"
            elif foot_cfg["id"] == 0:
                params["min_weakfoot"] = 5
            break

    # =========================================================================
    # 7. FINTAS E PERNA RUIM (VIA EA_FC_SEARCH_DICTIONARY)
    # =========================================================================
    for sk_key, sk_cfg in EA_FC_SEARCH_DICTIONARY["skills_e_pernas"].items():
        if has_keyword(norm, sk_cfg["termos"]):
            if "skill" in sk_key:
                params["min_skillmoves"] = sk_cfg["min"]
            elif "weakfoot" in sk_key:
                params["min_weakfoot"] = sk_cfg["min"]

    # =========================================================================
    # 8. BUSCA NOMINAL DIRETA (Ex: "Gonzalo Plata", "quero ver o Vini Jr", "pesquise o Haaland")
    # =========================================================================
    has_criteria = bool(has_pos or params.get("is_wonderkid") or params.get("min_age") or params.get("max_age") or params.get("min_height") or params.get("max_height") or params.get("preferred_foot") or params.get("min_skillmoves") or params.get("min_weakfoot") or params.get("max_price") or params.get("league_name") or params.get("club_country") or params.get("nationality_id"))

    clean_cand = re.sub(r'^(?:quero\s+ver\s+(?:o|a)?|buscar\s+(?:o|a)?|pesquisar\s+(?:o|a)?|pesquise\s+(?:o|a)?|ver\s+(?:o|a)?|ficha\s+do\s+|sobre\s+o\s+|cadê\s+o\s+|mostre\s+o\s+|o\s+|a\s+)?', '', user_msg.strip(), flags=re.IGNORECASE).strip()
    
    if clean_cand and not has_criteria and len(clean_cand) >= 3 and len(clean_cand.split()) <= 4:
        cand_norm = normalize_text(clean_cand)
        ignore_words = ["atacante", "zagueiro", "goleiro", "lateral", "meia", "volante", "ponta", "rapido", "forte", "overall", "over", "idade", "anos", "canhoto", "destro", "promessa", "promessas", "joia", "sub 21", "sub 20", "sub 23", "experiente", "veterano"]
        if not any(w in cand_norm for w in ignore_words):
            params["query"] = clean_cand

    params["recognized"] = True
    return params


NATIONALITY_DISPLAY_MAP = {
    54: "Brasil 🇧🇷",
    52: "Argentina 🇦🇷",
    38: "Portugal 🇵🇹",
    45: "Espanha 🇪🇸",
    18: "França 🇫🇷",
    21: "Alemanha 🇩🇪",
    27: "Itália 🇮🇹",
    14: "Inglaterra 🏴󠁧󠁢󠁥󠁮󠁧󠁿",
    60: "Uruguai 🇺🇾",
    56: "Colômbia 🇨🇴",
    55: "Chile 🇨🇱",
    34: "Holanda 🇳🇱",
    7: "Bélgica 🇧🇪",
    10: "Croácia 🇭🇷",
    58: "Paraguai 🇵🇾",
    57: "Equador 🇪🇨",
    59: "Peru 🇵🇪",
    61: "Venezuela 🇻🇪",
    83: "México 🇲🇽",
    95: "Estados Unidos 🇺🇸",
    133: "Nigéria 🇳🇬",
    136: "Senegal 🇸🇳",
    129: "Marrocos 🇲🇦",
    163: "Japão 🇯🇵",
    167: "Coreia do Sul 🇰🇷",
    36: "Noruega 🇳🇴",
    46: "Suécia 🇸🇪",
    13: "Dinamarca 🇩🇰",
    37: "Polônia 🇵🇱",
    48: "Turquia 🇹🇷",
    47: "Suíça 🇨🇭",
    4: "Áustria 🇦🇹",
    39: "Sérvia 🇷🇸",
    49: "Ucrânia 🇺🇦",
    50: "País de Gales 🏴󠁧󠁢󠁷󠁬󠁳󠁿"
}

def build_criteria_summary(params, language="pt"):
    """
    Gera uma lista estruturada de critérios reconhecidos para exibição em chips visuais
    com suporte multilíngue em Português (PT), Inglês (EN) e Espanhol (ES).
    """
    lang = (language or "pt").lower()
    criteria = []
    
    labels = {
        "pt": {
            "gender_m": "Futebol Masculino 👨", "gender_f": "Futebol Feminino 👩", "gender_lbl": "Categoria",
            "pos_lbl": "Posição", "sector_lbl": "Setor",
            "league_lbl": "Campeonato", "country_lbl": "País de Atuação", "nat_lbl": "Nacionalidade",
            "ovr_lbl": "Overall", "pot_lbl": "Potencial", "age_lbl": "Idade", "price_lbl": "Teto de Preço",
            "foot_lbl": "Pé Preferencial", "pace_lbl": "Velocidade", "finish_lbl": "Finalização",
            "pass_lbl": "Passe & Visão", "drib_lbl": "Drible", "def_lbl": "Defesa", "phy_lbl": "Físico",
            "head_lbl": "Cabeceio", "skill_lbl": "Fintas", "weak_lbl": "Perna Ruim", "height_lbl": "Estatura",
            "name_lbl": "Nome", "wonderkid_val": "Promessa / Wonderkid ⭐", "wonderkid_lbl": "Especial",
            "exact": "Exato", "between": "Entre", "min": "Mínimo", "max": "Até", "years": "anos", "from": "A partir de"
        },
        "en": {
            "gender_m": "Men's Football 👨", "gender_f": "Women's Football 👩", "gender_lbl": "Category",
            "pos_lbl": "Position", "sector_lbl": "Sector",
            "league_lbl": "League", "country_lbl": "Playing Country", "nat_lbl": "Nationality",
            "ovr_lbl": "Overall", "pot_lbl": "Potential", "age_lbl": "Age", "price_lbl": "Max Budget",
            "foot_lbl": "Preferred Foot", "pace_lbl": "Pace", "finish_lbl": "Finishing",
            "pass_lbl": "Passing & Vision", "drib_lbl": "Dribbling", "def_lbl": "Defending", "phy_lbl": "Physical",
            "head_lbl": "Heading", "skill_lbl": "Skill Moves", "weak_lbl": "Weak Foot", "height_lbl": "Height",
            "name_lbl": "Player Name", "wonderkid_val": "Wonderkid / Future Star ⭐", "wonderkid_lbl": "Special",
            "exact": "Exact", "between": "Between", "min": "Min", "max": "Up to", "years": "yrs", "from": "From"
        },
        "es": {
            "gender_m": "Fútbol Masculino 👨", "gender_f": "Fútbol Femenino 👩", "gender_lbl": "Categoría",
            "pos_lbl": "Posición", "sector_lbl": "Sector",
            "league_lbl": "Liga / Torneo", "country_lbl": "País de Actuación", "nat_lbl": "Nacionalidad",
            "ovr_lbl": "Overall", "pot_lbl": "Potencial", "age_lbl": "Edad", "price_lbl": "Presupuesto Máx.",
            "foot_lbl": "Pie Preferido", "pace_lbl": "Ritmo / Velocidad", "finish_lbl": "Definición",
            "pass_lbl": "Pase y Visión", "drib_lbl": "Regate", "def_lbl": "Defensa", "phy_lbl": "Físico",
            "head_lbl": "Cabezazo", "skill_lbl": "Filigranas", "weak_lbl": "Pierna Mala", "height_lbl": "Estatura",
            "name_lbl": "Nombre", "wonderkid_val": "Joya / Promesa Mundial ⭐", "wonderkid_lbl": "Especial",
            "exact": "Exacto", "between": "Entre", "min": "Mínimo", "max": "Hasta", "years": "años", "from": "Desde"
        }
    }
    L = labels.get(lang, labels["pt"])

    # 0. Gênero
    gender_req = params.get("gender", 0)
    criteria.append({
        "key": "gender",
        "label": L["gender_lbl"],
        "value": L["gender_f"] if gender_req == 1 else L["gender_m"],
        "icon": "users"
    })

    # 1. Posições
    positions = params.get("positions")
    if positions:
        pos_str = ", ".join(positions) if isinstance(positions, list) else str(positions)
        criteria.append({"key": "position", "label": L["pos_lbl"], "value": pos_str, "icon": "crosshair"})

    # 2. Liga / País
    if params.get("league_name"):
        criteria.append({"key": "league", "label": L["league_lbl"], "value": params["league_name"], "icon": "trophy"})
    elif params.get("club_country_name"):
        criteria.append({"key": "club_country", "label": L["country_lbl"], "value": params["club_country_name"], "icon": "map-pin"})

    # 3. Nacionalidade
    nat_id = params.get("nationality_id")
    if nat_id:
        nat_display = NATIONALITY_DISPLAY_MAP.get(nat_id, params.get("nationality_name", f"Nac. #{nat_id}"))
        criteria.append({"key": "nationality", "label": L["nat_lbl"], "value": nat_display, "icon": "globe"})
    elif params.get("nationality_name"):
        criteria.append({"key": "nationality", "label": L["nat_lbl"], "value": params["nationality_name"], "icon": "globe"})

    # 4. Overall
    min_o = params.get("min_ovr")
    max_o = params.get("max_ovr")
    if min_o and max_o:
        criteria.append({"key": "ovr", "label": L["ovr_lbl"], "value": f"{L['between']} {min_o} - {max_o}", "icon": "award"})
    elif min_o:
        criteria.append({"key": "ovr", "label": L["ovr_lbl"], "value": f"{L['min']} {min_o}", "icon": "award"})
    elif max_o:
        criteria.append({"key": "ovr", "label": L["ovr_lbl"], "value": f"{L['max']} {max_o}", "icon": "award"})

    # 5. Potencial / Wonderkid
    if params.get("is_wonderkid"):
        criteria.append({"key": "wonderkid", "label": L["wonderkid_lbl"], "value": L["wonderkid_val"], "icon": "star"})
    elif params.get("min_pot"):
        criteria.append({"key": "pot", "label": L["pot_lbl"], "value": f"{L['min']} {params['min_pot']}", "icon": "trending-up"})

    # 6. Idade
    min_a = params.get("min_age")
    max_a = params.get("max_age")
    if min_a and max_a:
        criteria.append({"key": "age", "label": L["age_lbl"], "value": f"{L['between']} {min_a} - {max_a} {L['years']}", "icon": "calendar"})
    elif max_a:
        criteria.append({"key": "age", "label": L["age_lbl"], "value": f"{L['max']} {max_a} {L['years']}", "icon": "calendar"})
    elif min_a:
        criteria.append({"key": "age", "label": L["age_lbl"], "value": f"{L['from']} {min_a} {L['years']}", "icon": "calendar"})

    # 7. Preço
    if params.get("max_price"):
        p_val = params["max_price"]
        val_fmt = f"€{p_val/1000000:.1f}M" if p_val >= 1000000 else f"€{p_val:,.0f}"
        criteria.append({"key": "price", "label": L["price_lbl"], "value": f"{L['max']} {val_fmt}", "icon": "coins"})

    # 8. Pé Preferencial
    if params.get("preferred_foot"):
        foot_label = "Canhoto" if params["preferred_foot"] == 2 else "Destro"
        if lang == "en":
            foot_label = "Left-footed" if params["preferred_foot"] == 2 else "Right-footed"
        elif lang == "es":
            foot_label = "Zurdo" if params["preferred_foot"] == 2 else "Diestro"
        criteria.append({"key": "foot", "label": L["foot_lbl"], "value": foot_label, "icon": "footprints"})

    # 9. Atributos Específicos
    if params.get("min_pace"):
        criteria.append({"key": "pace", "label": L["pace_lbl"], "value": f"⚡ {L['min']} {params['min_pace']}", "icon": "zap"})
    if params.get("min_finishing"):
        criteria.append({"key": "finishing", "label": L["finish_lbl"], "value": f"⚽ {L['min']} {params['min_finishing']}", "icon": "crosshair"})
    if params.get("min_passing"):
        criteria.append({"key": "passing", "label": L["pass_lbl"], "value": f"🎯 {L['min']} {params['min_passing']}", "icon": "send"})
    if params.get("min_dribbling"):
        criteria.append({"key": "dribbling", "label": L["drib_lbl"], "value": f"🪄 {L['min']} {params['min_dribbling']}", "icon": "sparkles"})
    if params.get("min_defending"):
        criteria.append({"key": "defending", "label": L["def_lbl"], "value": f"🛡️ {L['min']} {params['min_defending']}", "icon": "shield"})
    if params.get("min_strength"):
        criteria.append({"key": "strength", "label": L["phy_lbl"], "value": f"💪 {L['min']} {params['min_strength']}", "icon": "activity"})
    if params.get("min_heading"):
        criteria.append({"key": "heading", "label": L["head_lbl"], "value": f"🪂 {L['min']} {params['min_heading']}", "icon": "arrow-up-circle"})

    # 10. Fintas e Perna Ruim
    if params.get("min_skillmoves"):
        criteria.append({"key": "skills", "label": L["skill_lbl"], "value": f"{params['min_skillmoves']}★+", "icon": "sparkles"})
    if params.get("min_weakfoot"):
        criteria.append({"key": "weakfoot", "label": L["weak_lbl"], "value": f"{params['min_weakfoot']}★+", "icon": "footprints"})

    # 11. Altura
    if params.get("min_height"):
        criteria.append({"key": "height", "label": L["height_lbl"], "value": f"{L['min']} {params['min_height']} cm", "icon": "ruler"})

    # 12. Nome
    if params.get("query"):
        criteria.append({"key": "name", "label": L["name_lbl"], "value": params["query"], "icon": "user"})

    return criteria

def get_gemini_api_key():
    """
    Recupera a chave do Gemini configurada no .env ou variável de ambiente.
    """
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_file):
        try:
            with open(env_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.strip().startswith("GEMINI_API_KEY="):
                        return line.strip().split("=", 1)[1].strip()
        except Exception:
            pass
    return os.environ.get("GEMINI_API_KEY", "")

def normalize_spoken_numbers(text):
    """
    Converte números e expressões comuns faladas por extenso para dígitos numéricos
    em Português, Inglês e Espanhol, facilitando a extração tanto pelo Gemini quanto pelo fallback regex.
    """
    if not text:
        return ""
    t = str(text)
    
    number_words = {
        # Português
        r'\bnoventa e nove\b': '99', r'\bnoventa e oito\b': '98', r'\bnoventa e sete\b': '97',
        r'\bnoventa e seis\b': '96', r'\bnoventa e cinco\b': '95', r'\bnoventa e quatro\b': '94',
        r'\bnoventa e tres\b': '93', r'\bnoventa e dois\b': '92', r'\bnoventa e um\b': '91',
        r'\bnoventa\b': '90',
        r'\boitenta e nove\b': '89', r'\boitenta e oito\b': '88', r'\boitenta e sete\b': '87',
        r'\boitenta e seis\b': '86', r'\boitenta e cinco\b': '85', r'\boitenta e quatro\b': '84',
        r'\boitenta e tres\b': '83', r'\boitenta e dois\b': '82', r'\boitenta e um\b': '81',
        r'\boitenta\b': '80',
        r'\bsetenta e nove\b': '79', r'\bsetenta e oito\b': '78', r'\bsetenta e sete\b': '77',
        r'\bsetenta e seis\b': '76', r'\bsetenta e cinco\b': '75', r'\bsetenta e quatro\b': '74',
        r'\bsetenta e tres\b': '73', r'\bsetenta e dois\b': '72', r'\bsetenta e um\b': '71',
        r'\bsetenta\b': '70',
        r'\bsessenta e cinco\b': '65', r'\bsessenta\b': '60',
        r'\bcinquenta e cinco\b': '55', r'\bcinquenta\b': '50',
        r'\bquarenta\b': '40',
        r'\btrinta e cinco\b': '35', r'\btrinta e quatro\b': '34', r'\btrinta e tres\b': '33',
        r'\btrinta e dois\b': '32', r'\btrinta e um\b': '31', r'\btrinta\b': '30',
        r'\bvinte e nove\b': '29', r'\bvinte e oito\b': '28', r'\bvinte e sete\b': '27',
        r'\bvinte e seis\b': '26', r'\bvinte e cinco\b': '25', r'\bvinte e quatro\b': '24',
        r'\bvinte e tres\b': '23', r'\bvinte e dois\b': '22', r'\bvinte e um\b': '21',
        r'\bvinte\b': '20',
        r'\bdezenove\b': '19', r'\bdezoito\b': '18', r'\bdezessete\b': '17', r'\bdezesseis\b': '16',
        r'\bquinze\b': '15',
        r'\bcinco estrelas\b': '5 estrelas', r'\bquatro estrelas\b': '4 estrelas',
        r'\btres estrelas\b': '3 estrelas',
        r'\bduas estrelas\b': '2 estrelas',
        # English
        r'\beighty\b': '80', r'\bseventy\b': '70', r'\bninety\b': '90',
        r'\btwenty one\b': '21', r'\btwenty two\b': '22', r'\btwenty three\b': '23',
        r'\btwenty four\b': '24', r'\btwenty five\b': '25', r'\btwenty\b': '20',
        r'\bunder twenty\b': 'under 20', r'\bunder twenty one\b': 'under 21',
        # Spanish
        r'\bochenta\b': '80', r'\bsetenta\b': '70', r'\bnoventa\b': '90',
        r'\bveintiuno\b': '21', r'\bveintidos\b': '22', r'\bveintitres\b': '23',
        r'\bveinticuatro\b': '24', r'\bveinticinco\b': '25', r'\bveinte\b': '20',
        r'\bmenor de veinte\b': 'menor de 20', r'\bmenor de veintiuno\b': 'menor de 21'
    }
    
    t_norm = normalize_text(t)
    for pat, rep in number_words.items():
        t_norm = re.sub(pat, rep, t_norm, flags=re.IGNORECASE)
        
    return t_norm

def call_gemini_scout_parser(user_msg, language="pt", api_key=""):
    """
    Utiliza o modelo de ponta Google Gemini via REST API para transformar qualquer pedido livre
    (em Português, Inglês ou Espanhol) em parâmetros JSON cirúrgicos de Scout para a base do jogo.
    """
    key = api_key or get_gemini_api_key()
    if not key:
        raise ValueError("Chave de API do Gemini não configurada.")

    clean_msg = normalize_spoken_numbers(user_msg)

    prompt_system = """Você é o motor de inteligência artificial de Scout do EA Sports FC Career Mode.
Sua missão é interpretar a solicitação de voz/texto do treinador (que pode estar em Português, Inglês ou Espanhol) e convertê-la EXCLUSIVAMENTE em um objeto JSON com os filtros técnicos de pesquisa.

Campos aceitos no JSON (inclua apenas os parâmetros solicitados ou fortemente implícitos):
- positions: lista de siglas canônicas da posição (ex: ["ST"], ["CF"], ["CB"], ["LB", "LWB"], ["RB", "RWB"], ["CDM"], ["CM"], ["CAM"], ["LW", "LM"], ["RW", "RM"], ["GK"]). IMPORTANTE: Se o treinador pedir 'volante' ou 'volantes', retorne estritamente ["CDM"]. JAMAIS inclua 'CAM' ou 'MEI' em buscas de volantes.
- min_ovr: inteiro (40 a 99)
- max_ovr: inteiro (40 a 99)
- min_pot: inteiro (50 a 99)
- min_age: inteiro (15 a 45)
- max_age: inteiro (15 a 45)
- max_price: número (ex: 15 milhões / 15M / 15 millones = 15000000)
- min_pace: inteiro (40 a 99) para velocidade/ritmo/rapidez/pace
- min_finishing: inteiro (40 a 99) para chute/finalização/matador/goleador
- min_passing: inteiro (40 a 99) para passe/visão/armador
- min_dribbling: inteiro (40 a 99) para drible/habilidade/agilidade
- min_defending: inteiro (40 a 99) para desarme/marcação/defesa
- min_strength: inteiro (40 a 99) para força física/tanque/vigor
- min_heading: inteiro (40 a 99) para cabeceio/jogo aéreo
- min_height: altura mínima em cm (ex: 1.85m / alto = 185, muito alto = 190)
- max_height: altura máxima em cm (ex: baixinho / baixo = 175)
- preferred_foot: 1 para Destro, 2 para Canhoto/Perna Esquerda
- min_skillmoves: inteiro de 1 a 5 (estrelas de finta/drible)
- min_weakfoot: inteiro de 1 a 5 (estrelas de perna ruim / ambidestro = 5)
- is_wonderkid: boolean (true se pediu joia, promessa mundial, wonderkid, futuro craque)
- region: continente ou região caso mencionada (ex: 'América do Sul', 'Europa', 'África'). Quando o treinador falar 'América do Sul' ou 'sul-americano', preencha region: 'América do Sul'.
- nationality_name: string com o país de nascimento individual (ex: 'Brasil', 'Argentina', 'França', 'Inglaterra', 'Espanha', etc.)
- league_name: string com a liga onde joga (ex: 'Premier League', 'LALIGA', 'Brasileirão', 'Serie A', 'Bundesliga', etc.)
- club_country: string com o país onde joga caso mencione apenas um país (ex: 'Brasil', 'Espanha', 'Inglaterra')
- club_countries: lista de strings com os países onde joga caso mencione um ou mais países (ex: ['Brasil', 'México'])
- query: string caso o usuário queira buscar um jogador específico pelo nome (ex: 'Endrick', 'Haaland', 'Vini Jr')
- order_by: ordenação mais lógica para o pedido ('ovr_desc', 'pace_desc', 'finishing_desc', 'passing_desc', 'dribbling_desc', 'defending_desc', 'strength_desc', 'heading_desc', 'pot_desc', 'value_asc')
- limit: inteiro de jogadores a retornar (padrão: 40, máximo: 40)
- gender: 0 para masculino, 1 para feminino

REGRAS OBRIGATÓRIAS:
1. Seja tolerante a números falados por extenso ("oitenta e um" = 81, "sub vinte e dois" = max_age: 22, "trinta e dois anos" = 32).
2. Se o usuário disser "zagueiro rápido", atribua min_pace de pelo menos 78 ou 80 e order_by "pace_desc".
3. Se pedir "atacante matador", atribua min_finishing de pelo menos 80.
4. Se o treinador disser "Brasil ou México" ou citar múltiplos países/ligas de atuação, retorne todos na lista 'club_countries' (ex: ["Brasil", "México"]) para busca combinada (OR).
5. Responda ESTRITAMENTE o JSON sem markdown, sem explicações extras."""

    models = [
        "gemini-3-flash-preview",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.7-flash",
        "gemini-flash-latest",
    ]
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"{prompt_system}\n\nFrase do Treinador: \"{clean_msg}\""}]
            }
        ],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.1
        }
    }

    req_data = json.dumps(payload).encode("utf-8")
    last_err = None

    for m in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}"
        req = urllib.request.Request(url, data=req_data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        raw_json = parts[0].get("text", "{}").strip()
                        if raw_json.startswith("```json"):
                            raw_json = raw_json[7:]
                        if raw_json.startswith("```"):
                            raw_json = raw_json[3:]
                        if raw_json.endswith("```"):
                            raw_json = raw_json[:-3]
                        parsed_params = json.loads(raw_json.strip())
                        
                        # Pós-processamento e enriquecimento de dados
                        parsed_params["recognized"] = True
                        if "limit" not in parsed_params:
                            parsed_params["limit"] = 40
                        else:
                            try:
                                parsed_params["limit"] = min(40, max(1, int(parsed_params["limit"])))
                            except Exception:
                                parsed_params["limit"] = 40

                        # Resolver Região / Continente para IDs numéricos (ex: América do Sul)
                        region_cand = parsed_params.get("region") or parsed_params.get("nationality_name") or ""
                        if region_cand:
                            reg_norm = normalize_text(region_cand)
                            for r_key, r_data in CONTINENT_REGIONS_MAP.items():
                                if any(kw in reg_norm or reg_norm in kw for kw in r_data["keywords"]):
                                    parsed_params["region"] = r_data["name"]
                                    parsed_params["nationality_ids"] = list(r_data["nationality_ids"])
                                    parsed_params["nationality_name"] = r_data["name"]
                                    break

                        # Resolver Nacionalidade individual para ID numérico (se não for continente)
                        if not parsed_params.get("nationality_ids"):
                            nat_name = parsed_params.get("nationality_name")
                            if nat_name:
                                nat_norm = normalize_text(nat_name)
                                found_nat_id = None
                                for nid, terms in NATIONALITY_DEMONYMS_MAP.items():
                                    for t in terms:
                                        t_norm = normalize_text(t)
                                        if t_norm == nat_norm or t_norm in nat_norm or nat_norm in t_norm:
                                            found_nat_id = nid
                                            break
                                    if found_nat_id:
                                        break
                                if found_nat_id:
                                    parsed_params["nationality_id"] = found_nat_id

                        # Garantir que busca de 'volante' não traga posições de armador ofensivo ('CAM' / 'MEI')
                        if parsed_params.get("positions") and isinstance(parsed_params["positions"], list):
                            pos_up = [p.upper() for p in parsed_params["positions"]]
                            if "CDM" in pos_up and "CAM" in pos_up and not any(k in clean_msg.lower() for k in ["cam", "mei", "armador", "ofensivo", "camisa 10"]):
                                pos_up.remove("CAM")
                            parsed_params["positions"] = pos_up

                        # Resolver Pé Preferencial
                        if parsed_params.get("preferred_foot") == 2:
                            parsed_params["preferred_foot_name"] = "Canhoto"
                        elif parsed_params.get("preferred_foot") == 1:
                            parsed_params["preferred_foot_name"] = "Destro"

                        return parsed_params
        except Exception as e:
            last_err = e
            continue

    if last_err:
        raise last_err
    return None

def preview_scout_query(user_msg, persona_id="carlos", save_context=None, language="pt"):
    """
    Retorna diretamente a busca instantânea de scout.
    """
    return process_scout_chat(user_msg, persona_id, save_context, language=language)

def format_scout_results_verdict(players, custom_name="Carlos Mendes", source="live_editor", query_params=None, language="pt"):
    """
    Gera o parecer técnico final do olheiro com os atletas encontrados com suporte
    a Português (PT), Inglês (EN) e Espanhol (ES).
    """
    lang = (language or "pt").lower()
    count = len(players)
    top_names = ", ".join([p["name"] for p in players[:3]])
    
    if lang == "en":
        src_label = "from your Active Live Editor Save" if source in ["live_editor", "live_editor_autorun"] else "from the official database"
        if count == 0:
            return f"Boss, this is **{custom_name}**. I've thoroughly searched {src_label} based on your requested filters, but found no player matching 100% of these combined conditions. I recommend relaxing the overall range or attributes to open up more options!"
        elif count == 1:
            return f"Boss, this is **{custom_name}**! I scouted {src_label} and found the top target: **{top_names}**. Detailed contractual and technical report is ready below!"
        else:
            return f"Boss, this is **{custom_name}**! I scouted {src_label} and compiled the **{count} best players** matching your exact profile. Highlighting **{top_names}** as priority targets. Review their dossiers below!"
            
    elif lang == "es":
        src_label = "de tu Partida Activa en Live Editor" if source in ["live_editor", "live_editor_autorun"] else "de la base de datos oficial"
        if count == 0:
            return f"Míster, soy **{custom_name}**. He rastreado el mercado {src_label} según los filtros pedidos, pero no encontré futbolistas que cumplan el 100% de los criterios. ¡Recomiendo flexibilizar un poco el overall o los atributos!"
        elif count == 1:
            return f"¡Míster, aquí **{custom_name}**! He analizado {src_label} y localizado al mejor futbolista correspondiente: **{top_names}**. ¡El informe técnico y contractual completo está abajo!"
        else:
            return f"¡Míster, aquí **{custom_name}**! He analizado {src_label} y seleccionado a los **{count} mejores jugadores** según lo que pediste. Destacan especialmente **{top_names}** como objetivos prioritarios. ¡Fichas completas abajo para tu análisis!"
            
    else: # Português
        src_label = "do seu Save Ativo no Live Editor" if source in ["live_editor", "live_editor_autorun"] else "da base oficial"
        if count == 0:
            return f"Professor, sou o **{custom_name}**. Varri o mercado {src_label} com base nos filtros solicitados, mas não localizei nenhum atleta que preenchesse 100% de todos esses critérios combinados. Recomendo flexibilizarmos um pouco a faixa de overall ou os atributos para abrirmos mais opções!"
        elif count == 1:
            return f"Professor, aqui é o **{custom_name}**! Analisei a base {src_label} e localizei o melhor atleta correspondente: **{top_names}**. O relatório detalhado com contratos e ficha técnica está logo abaixo!"
        else:
            return f"Professor, aqui é o **{custom_name}**! Analisei a base {src_label} e listei os **{count} melhores jogadores** para o que você pediu. Destaque para **{top_names}**, alvos prioritários para reforçar o time. O relatório completo de cada um está logo abaixo para sua avaliação!"

def process_scout_chat(user_msg, persona_id="carlos", save_context=None, gemini_key="", language="pt", manual_filters=None):
    """
    Processa chat de scout completo, combinando Inteligência Artificial Generativa (Gemini)
    com busca local em tempo real no banco do jogo e fallback offline robusto,
    e combinando os parâmetros de voz com os filtros manuais ativos da tela.
    """
    lang = (language or "pt").lower()
    save_id = "carreira_ativa"
    custom_name = "Carlos Mendes"
    custom_role = "Chefe de Scout & Mercado"
    custom_avatar = "/assets/scout_carlos.png"
    if save_context and isinstance(save_context, dict):
        save_id = save_context.get("save_id", "carreira_ativa")
        custom_name = save_context.get("scout_name") or custom_name
        custom_role = save_context.get("scout_role") or custom_role
        custom_avatar = save_context.get("scout_avatar") or custom_avatar

    persona = {
        "id": persona_id or "custom",
        "name": custom_name,
        "title": custom_role,
        "avatar": custom_avatar,
        "specialty": "Pesquisa Ativa no Mercado & Base de Dados",
        "badge_color": "emerald"
    }

    # 1. Tentar interpretação primária via Gemini AI (alta precisão para voz e linguagem natural)
    params = None
    ai_engine_used = False
    resolved_gemini_key = gemini_key or get_gemini_api_key()

    if resolved_gemini_key:
        try:
            params = call_gemini_scout_parser(user_msg, language=lang, api_key=resolved_gemini_key)
            if params:
                ai_engine_used = True
        except Exception as e:
            print(f"[Scout Gemini AI Notice] Tentativa com IA falhou ({e}). Acionando motor offline...")
            params = None

    # 2. Se a IA falhar ou não houver chave de API, acionar Fallback Offline com normalização
    if not params:
        normalized_query = normalize_spoken_numbers(user_msg)
        params = parse_natural_language_scout_query(normalized_query)
        params["offline_fallback"] = True

    # 2.1 Combinação com Filtros Manuais preenchidos na interface
    if manual_filters and isinstance(manual_filters, dict):
        for mk, mv in manual_filters.items():
            if mv is not None and mv != "":
                # Se o filtro manual foi preenchido e não foi sobreposto com valor diferente na voz
                if mk not in params or params[mk] is None or params[mk] == "" or (isinstance(params[mk], list) and len(params[mk]) == 0):
                    params[mk] = mv
                elif mk == "positions" and isinstance(mv, list) and len(mv) > 0 and not params.get("positions"):
                    params["positions"] = mv

    params["ai_powered"] = ai_engine_used
    criteria_list = build_criteria_summary(params, language=lang)

    # 3. Tentar busca na base viva extraída pelo Live Editor (Save Ativo)
    players = []
    source = "live_editor"
    try:
        import database
        live_results = database.search_live_scout_players(save_id, params)
        if live_results and len(live_results) > 0:
            players = live_results
            source = "live_editor"
        else:
            # 4. Se a base do Live Editor ainda não tem registros, busca na base FC Mania
            players = search_scout_players(params, save_id=save_id)
            source = "fcm_database"
    except Exception as e:
        print(f"Aviso na busca scout: {e}")
        players = search_scout_players(params, save_id=save_id)
        source = "fcm_database"

    verdict = format_scout_results_verdict(players, custom_name, source, params, language=lang)

    return {
        "status": "success",
        "persona": persona,
        "reply": verdict,
        "criteria": criteria_list,
        "players": players,
        "source": source,
        "query_params": params,
        "ai_powered": ai_engine_used,
        "language": lang
    }





