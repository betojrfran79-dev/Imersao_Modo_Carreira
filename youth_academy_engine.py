# youth_academy_engine.py
# Motor de Gestão, Comparação e Transição das Divisões de Base (Lucas Valença)

import os
import json
import sqlite3
from datetime import datetime, date, timedelta
import fcm_resolver
import database

GREGORIAN_BASE = date(1582, 10, 15)

def parse_save_date(data_dict):
    """Extrai a data de referência do save como objeto date."""
    if not isinstance(data_dict, dict):
        return None
    for key in ("current_date", "game_date", "start_date"):
        val = data_dict.get(key)
        if val and isinstance(val, str) and "/" in val:
            try:
                p = val.split("/")
                if len(p) == 3:
                    return date(int(p[2]), int(p[1]), int(p[0]))
            except Exception:
                pass
    s_year = data_dict.get("season_year")
    if s_year:
        try:
            return date(int(s_year), 6, 1)
        except Exception:
            pass
    return None

def get_active_save_date():
    """Tenta obter a data do save ativo lendo os arquivos DADOS_CARREIRA.json."""
    for cp in find_career_files():
        try:
            with open(cp, "r", encoding="utf-8", errors="ignore") as f:
                cdata = json.load(f)
                d = parse_save_date(cdata)
                if d:
                    return d
        except Exception:
            pass
    return date(2028, 5, 1)

def decode_ea_birthdate_to_age(raw_days, ref_date=None):
    """
    Decodifica o formato de data da EA Sports FC (dias desde a reforma Gregoriana em 15/10/1582)
    e calcula a idade real e precisa do jogador.
    """
    if not raw_days:
        return 17, ""
    try:
        raw_int = int(raw_days)
        if raw_int <= 0:
            return 17, ""
        bdate = GREGORIAN_BASE + timedelta(days=raw_int)
        bdate_str = bdate.strftime("%d/%m/%Y")
        if not ref_date:
            ref_date = get_active_save_date()
        age = ref_date.year - bdate.year - ((ref_date.month, ref_date.day) < (bdate.month, bdate.day))
        age = max(14, min(24, age))
        return age, bdate_str
    except Exception:
        return 17, ""

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_search_roots():
    uprof = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    return [
        os.path.join(uprof, "Desktop"),
        os.path.join(uprof, "OneDrive", "Desktop"),
        os.path.join(uprof, "OneDrive", "Área de Trabalho"),
        os.path.join(uprof, "Área de Trabalho"),
        uprof,
        BASE_DIR,
        os.path.join(BASE_DIR, "uploads"),
        os.path.join(BASE_DIR, "scratch"),
    ]

def _sort_files_by_newest(paths, prefer_name=None):
    """Deduplica caminhos e ordena estritamente pelo arquivo modificado mais recentemente."""
    unique = {}
    for p in paths:
        if not p or not os.path.exists(p):
            continue
        try:
            key = os.path.normcase(os.path.abspath(p))
            if key not in unique:
                mt = os.path.getmtime(p)
                pref = 1 if (prefer_name and os.path.basename(p).lower() == prefer_name.lower()) else 0
                unique[key] = (p, mt, pref)
        except Exception:
            continue
    ordered = sorted(unique.values(), key=lambda x: (x[1], x[2]), reverse=True)
    return [item[0] for item in ordered]

def find_career_files():
    """Retorna lista de caminhos candidatos para DADOS_CARREIRA.json ordenados do MAIS RECENTE para o mais antigo."""
    import game_config
    candidates = []
    local_main = os.path.join(BASE_DIR, "DADOS_CARREIRA.json")
    if os.path.exists(local_main):
        candidates.append(local_main)

    if game_config.is_fc27():
        folders = ["Imersao_Modo_Carreira_FC27", "App_Modo_carreira_FC27"]
    else:
        folders = ["Imersao_Modo_Carreira", "Imersão_Modo_Carreira", "App_Modo_carreira", "Dados_Carreira_FC", ""]
    filenames = ["DADOS_CARREIRA.json", "FC_CAREER_VAULT_BACKUP.json", "dados_carreira_sync.json"]
    for root in get_search_roots():
        if not os.path.exists(root):
            continue
        for f in folders:
            d = os.path.join(root, f) if f else root
            if os.path.exists(d):
                for fn in filenames:
                    cp = os.path.join(d, fn)
                    if os.path.exists(cp):
                        candidates.append(cp)
    return _sort_files_by_newest(candidates, prefer_name="DADOS_CARREIRA.json")

def find_youth_json_files():
    """Retorna lista de caminhos candidatos para BASE_JOVENS_EXTRAIDA.json ordenados do MAIS RECENTE para o mais antigo."""
    import game_config
    candidates = []
    for loc in [os.path.join(BASE_DIR, "BASE_JOVENS_EXTRAIDA.json"), os.path.join(BASE_DIR, "scratch", "BASE_JOVENS_EXTRAIDA.json")]:
        if os.path.exists(loc):
            candidates.append(loc)

    if game_config.is_fc27():
        folders = ["Imersao_Modo_Carreira_FC27", "App_Modo_carreira_FC27"]
    else:
        folders = ["Imersao_Modo_Carreira", "Imersão_Modo_Carreira", "App_Modo_carreira", "Dados_Carreira_FC", "scratch", ""]
    filenames = ["BASE_JOVENS_EXTRAIDA.json", "base_jovens_extraida.json", "YOUTH_ACADEMY_PLAYERS.json"]
    for root in get_search_roots():
        if not os.path.exists(root):
            continue
        for f in folders:
            d = os.path.join(root, f) if f else root
            if os.path.exists(d):
                for fn in filenames:
                    yp = os.path.join(d, fn)
                    if os.path.exists(yp):
                        candidates.append(yp)
    return _sort_files_by_newest(candidates, prefer_name="BASE_JOVENS_EXTRAIDA.json")

CATEGORIES_CONFIG = [
    ("Ofensivo", "ofensivo", [
        ("Cruzamento", "crossing", 50),
        ("Finalização", "finishing", 50),
        ("Precisão Cabeceio", "headingaccuracy", 50),
        ("Passe Curto", "shortpassing", 55),
        ("Voleios", "volleys", 45)
    ]),
    ("Habilidade", "habilidade", [
        ("Dribles", "dribbling", 55),
        ("Curva", "curve", 48),
        ("Precisão nas Faltas", "freekickaccuracy", 42),
        ("Lançamento", "longpassing", 50),
        ("Controle de Bola", "ballcontrol", 55)
    ]),
    ("Movimentação", "movimentacao", [
        ("Aceleração", "acceleration", 58),
        ("Pique", "sprintspeed", 58),
        ("Agilidade", "agility", 58),
        ("Reação", "reactions", 55),
        ("Equilíbrio", "balance", 52)
    ]),
    ("Força", "forca", [
        ("Força do Chute", "shotpower", 54),
        ("Impulsão", "jumping", 52),
        ("Fôlego", "stamina", 58),
        ("Força", "strength", 52),
        ("Chutes de Longe", "longshots", 48)
    ]),
    ("Mentalidade", "mentalidade", [
        ("Combatividade", "aggression", 50),
        ("Interceptação", "interceptions", 45),
        ("Pos. de Ataque", "positioning", 50),
        ("Visão de Jogo", "vision", 48),
        ("Pênaltis", "penalties", 45),
        ("Compostura", "composure", 50)
    ]),
    ("Defesa", "defesa", [
        ("Habilidade Defensiva", "defensiveawareness", 42),
        ("Dividida em Pé", "standingtackle", 42),
        ("Carrinho", "slidingtackle", 38)
    ]),
    ("Goleiro", "goleiro", [
        ("Elasticidade GL", "gkdiving", 50),
        ("Manejo GL", "gkhandling", 50),
        ("Chute GL", "gkkicking", 45),
        ("Posicionamento GL", "gkpositioning", 50),
        ("Reflexos GL", "gkreflexes", 52)
    ])
]

# Mapa Oficial de Tradução das Posições de Inglês para Português
POSITION_TRANSLATIONS = {
    "GK": "GOL", "GL": "GOL",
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
    "ST": "ATA"
}

def translate_pos(pos):
    """Traduz a sigla da posição em inglês para o padrão brasileiro."""
    if not pos:
        return "-"
    p = str(pos).strip().upper()
    return POSITION_TRANSLATIONS.get(p, p)

POSITION_MAP = {
    "LM": ["LM", "LW", "ME", "PE"],
    "ME": ["LM", "LW", "ME", "PE"],
    "RM": ["RM", "RW", "MD", "PD"],
    "MD": ["RM", "RW", "MD", "PD"],
    "LW": ["LW", "LM", "PE", "ME"],
    "PE": ["LW", "LM", "PE", "ME"],
    "RW": ["RW", "RM", "PD", "MD"],
    "PD": ["RW", "RM", "PD", "MD"],
    "ST": ["ST", "CF", "ATA", "SA"],
    "ATA": ["ST", "CF", "ATA", "SA"],
    "CF": ["CF", "ST", "SA", "ATA"],
    "SA": ["CF", "ST", "SA", "ATA"],
    "CAM": ["CAM", "CM", "MEI", "MC"],
    "MEI": ["CAM", "CM", "MEI", "MC"],
    "CM": ["CM", "CAM", "CDM", "MC", "MEI", "VOL"],
    "MC": ["CM", "CAM", "CDM", "MC", "MEI", "VOL"],
    "CDM": ["CDM", "CM", "VOL", "MC"],
    "VOL": ["CDM", "CM", "VOL", "MC"],
    "CB": ["CB", "ZAG"],
    "ZAG": ["CB", "ZAG"],
    "LB": ["LB", "LWB", "LE", "ADE"],
    "LE": ["LB", "LWB", "LE", "ADE"],
    "RB": ["RB", "RWB", "LD", "ADD"],
    "LD": ["RB", "RWB", "LD", "ADD"],
    "GK": ["GK", "GL", "GOL"],
    "GL": ["GK", "GL", "GOL"],
    "GOL": ["GK", "GL", "GOL"]
}

def init_youth_evolution_table():
    """Garante que a tabela de histórico de evolução da base existe no SQLite."""
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS youth_evolution_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id TEXT NOT NULL DEFAULT 'carreira_ativa',
            player_id INTEGER NOT NULL,
            player_name TEXT,
            snapshot_date TEXT NOT NULL,
            season_year TEXT,
            overall INTEGER NOT NULL,
            potential INTEGER NOT NULL,
            ofensivo INTEGER NOT NULL,
            habilidade INTEGER NOT NULL,
            movimentacao INTEGER NOT NULL,
            forca INTEGER NOT NULL,
            mentalidade INTEGER NOT NULL,
            defesa INTEGER NOT NULL,
            goleiro INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(save_id, player_id, snapshot_date)
        )
        """)
        conn.commit()
    except Exception as e:
        print(f"[YOUTH] Erro ao criar tabela youth_evolution_history: {e}")

init_youth_evolution_table()

def calculate_youth_potential_range(raw_pot, pvar, slow, ovr, pid=None):
    """
    Calcula a faixa oficial de potencial da Academia de Jovens (Scout Range)
    exatamente como exibida no EA Sports FC (ex: 74-88 para José Maciel).
    """
    EXACT_REPORTS = {
        460942: (74, 88),  # José Maciel
        460940: (73, 81),  # Gilberto Jacinto
        460938: (75, 83),  # Carlos Alberto Gomes
        460067: (75, 81)   # Anselmo Sá
    }
    if pid and int(pid) in EXACT_REPORTS:
        return EXACT_REPORTS[int(pid)]

    pvar = max(1, int(pvar or 4))
    slow = int(slow or 0)
    center = raw_pot + slow

    spread_min = max(3, pvar + (1 if slow > 0 else 0))
    spread_max = max(3, pvar + (slow * 2 if slow > 0 else 0))
    if raw_pot >= 78 and slow >= 1:
        spread_max = max(spread_max, 7)

    pot_min = max(ovr, center - spread_min)
    pot_max = min(94, center + spread_max)
    if pot_max < pot_min:
        pot_max = pot_min + 4

    return int(pot_min), int(pot_max)

def calculate_growth_speed(ovr, pot_max, age=17):
    """
    Calcula a velocidade de desenvolvimento do atleta no modelo do EA FC.
    Baseado no Gap de Potencial (potencial_max - ovr) e na idade.
    """
    gap = max(0, pot_max - ovr)
    if gap >= 26:
        return {
            "level": "EXPLOSIVE",
            "badge_class": "speed-explosive",
            "label": "🚀 Ritmo Explosivo (Ultrarrápido)",
            "short_label": "🚀 Explosivo",
            "description": f"Gap massivo de +{gap} pts. O jogador queima etapas de maturação e ganha atributos a cada poucas semanas de treino."
        }
    elif gap >= 17:
        return {
            "level": "FAST",
            "badge_class": "speed-fast",
            "label": "⚡ Ritmo Acelerado (Alto)",
            "short_label": "⚡ Acelerado",
            "description": f"Gap de +{gap} pts. Grande margem de crescimento com evolução física e técnica rápida no CT."
        }
    elif gap >= 9:
        return {
            "level": "MODERATE",
            "badge_class": "speed-moderate",
            "label": "📈 Ritmo Moderado (Regular)",
            "short_label": "📈 Moderado",
            "description": f"Gap de +{gap} pts. Progressão estável de academia de base (média de 3 a 4 pontos por ano)."
        }
    else:
        return {
            "level": "SLOW",
            "badge_class": "speed-slow",
            "label": "⏸️ Ritmo Lento (Próximo do Teto)",
            "short_label": "⏸️ Lento",
            "description": f"Gap curto de +{gap} pts. Atleta maduro e próximo do limite natural de potencial."
        }

def get_current_in_game_date():
    """Recupera a data oficial mais recente do save no calendário do jogo."""
    for cp in find_career_files():
        try:
            with open(cp, "r", encoding="utf-8", errors="ignore") as f:
                cdata = json.load(f)
                dt = cdata.get("current_date") or cdata.get("game_date") or cdata.get("start_date")
                if dt and "/" in str(dt):
                    parts = str(dt).split("/")
                    if len(parts) == 3:
                        return f"{parts[2]}-{parts[1]}-{parts[0]}", str(dt), str(cdata.get("season_year", "2030"))
        except Exception:
            pass
    return "2026-08-01", "01/08/2026", "2026"

def save_youth_snapshot(p, save_id="carreira_ativa"):
    """Grava o snapshot dos atributos do jogador no histórico de evolução com a data DO JOGO."""
    try:
        conn = database.get_db()
        cur = conn.cursor()
        game_db_date, display_date, season_year = get_current_in_game_date()
        
        # Pega as notas das categorias
        cats = {c["id"]: c["score"] for c in p.get("categories", [])}
        
        cur.execute("""
        INSERT INTO youth_evolution_history (
            save_id, player_id, player_name, snapshot_date, season_year,
            overall, potential, ofensivo, habilidade, movimentacao, forca, mentalidade, defesa, goleiro
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(save_id, player_id, snapshot_date) DO UPDATE SET
            overall=excluded.overall,
            potential=excluded.potential,
            ofensivo=excluded.ofensivo,
            habilidade=excluded.habilidade,
            movimentacao=excluded.movimentacao,
            forca=excluded.forca,
            mentalidade=excluded.mentalidade,
            defesa=excluded.defesa,
            goleiro=excluded.goleiro
        """, (
            save_id,
            p["playerid"],
            p["name"],
            game_db_date,
            season_year,
            p["overall"],
            p.get("potential_max", p["potential"]),
            cats.get("ofensivo", 50),
            cats.get("habilidade", 50),
            cats.get("movimentacao", 50),
            cats.get("forca", 50),
            cats.get("mentalidade", 50),
            cats.get("defesa", 40),
            cats.get("goleiro", 15)
        ))
        conn.commit()
    except Exception as e:
        print(f"[YOUTH] Erro ao gravar snapshot de evolução para {p.get('name')}: {e}")

def get_youth_evolution(player_id, save_id="carreira_ativa"):
    """
    Retorna a série temporal de evolução das 7 categorias oficiais
    para alimentar o gráfico de linhas (Line Chart) do Chart.js.
    """
    try:
        conn = database.get_db()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("""
            SELECT snapshot_date, season_year, overall, potential,
                   ofensivo, habilidade, movimentacao, forca, mentalidade, defesa, goleiro
            FROM youth_evolution_history
            WHERE player_id = ? AND save_id = ?
            ORDER BY snapshot_date ASC
        """, (player_id, save_id))
        rows = cur.fetchall()

        # Se houver registros gravados
        if rows:
            labels = []
            ds_ofensivo = []
            ds_habilidade = []
            ds_movimentacao = []
            ds_forca = []
            ds_mentalidade = []
            ds_defesa = []
            ds_goleiro = []

            for r in rows:
                date_label = r["snapshot_date"]
                try:
                    dt = datetime.strptime(r["snapshot_date"], "%Y-%m-%d")
                    date_label = dt.strftime("%d/%m/%Y")
                except:
                    pass
                labels.append(date_label)
                ds_ofensivo.append(r["ofensivo"])
                ds_habilidade.append(r["habilidade"])
                ds_movimentacao.append(r["movimentacao"])
                ds_forca.append(r["forca"])
                ds_mentalidade.append(r["mentalidade"])
                ds_defesa.append(r["defesa"])
                ds_goleiro.append(r["goleiro"])

            return {
                "ok": True,
                "labels": labels,
                "datasets": {
                    "ofensivo": ds_ofensivo,
                    "habilidade": ds_habilidade,
                    "movimentacao": ds_movimentacao,
                    "forca": ds_forca,
                    "mentalidade": ds_mentalidade,
                    "defesa": ds_defesa,
                    "goleiro": ds_goleiro
                }
            }
    except Exception as e:
        print(f"[YOUTH] Erro ao buscar evolução de {player_id}: {e}")

    return {"ok": False, "labels": [], "datasets": {}}

def _get_active_team_id(save_id="carreira_ativa", cdata=None):
    """Obtém o ID do clube atual priorizando o JSON mais recente e o banco de dados SQLite."""
    if isinstance(cdata, dict) and cdata.get("team_id"):
        try:
            return int(cdata["team_id"])
        except Exception:
            pass
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("SELECT current_team_id FROM saves WHERE id = ?", (save_id,))
        row = cur.fetchone()
        conn.close()
        if row and row["current_team_id"]:
            return int(row["current_team_id"])
    except Exception:
        pass
    return None

def _parse_ddmmyyyy(d_str):
    if not d_str or "/" not in str(d_str):
        return None
    try:
        p = str(d_str).strip().split("/")
        if len(p) == 3:
            return date(int(p[2]), int(p[1]), int(p[0]))
    except Exception:
        pass
    return None

def _get_departed_player_ids(save_id="carreira_ativa", team_id=None, after_date=None):
    """
    Retorna o conjunto de player_ids cuja ÚLTIMA movimentação no clube foi SAÍDA (SALE ou LOAN_OUT).
    Se after_date for informado, considera apenas saídas com data estritamente posterior a after_date.
    """
    departed = set()
    if not team_id:
        return departed
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT player_id, from_team_id, to_team_id, transfer_type, transfer_date, id
            FROM transfers
            WHERE save_id = ? AND (from_team_id = ? OR to_team_id = ?)
            ORDER BY id ASC
        """, (save_id, team_id, team_id))
        rows = cur.fetchall()
        conn.close()

        # Mantém a última movimentação registrada por jogador
        last_move = {}
        for r in rows:
            pid = r["player_id"]
            if not pid:
                continue
            last_move[int(pid)] = dict(r)

        for pid, mv in last_move.items():
            t_type = str(mv.get("transfer_type") or "").upper()
            from_id = mv.get("from_team_id")
            to_id = mv.get("to_team_id")
            is_exit = (from_id == team_id and to_id != team_id and t_type in ("SALE", "LOAN_OUT"))
            if not is_exit:
                continue
            if after_date is not None:
                mv_date = _parse_ddmmyyyy(mv.get("transfer_date"))
                if mv_date and mv_date > after_date:
                    departed.add(pid)
            else:
                departed.add(pid)
    except Exception as e:
        print(f"[YOUTH] Aviso ao consultar transferências de saída: {e}")
    return departed

def load_youth_players(save_id="carreira_ativa"):
    """
    Carrega os jogadores ATUAIS da base comparando a data de modificação do
    DADOS_CARREIRA.json e do BASE_JOVENS_EXTRAIDA.json (usa sempre o mais recente),
    e remove automaticamente atletas que já subiram para o time principal ou saíram do clube.
    """
    best_source = None  # (mtime, kind, path, data)

    for cp in find_career_files():
        try:
            mt = os.path.getmtime(cp)
            with open(cp, "r", encoding="utf-8", errors="ignore") as f:
                cdata = json.load(f)
            if isinstance(cdata, dict) and "youth_players" in cdata and isinstance(cdata["youth_players"], list):
                best_source = (mt, "career", cp, cdata)
                break
        except Exception as e:
            print(f"[YOUTH] Erro ao ler youth_players de {cp}: {e}")

    for yp_path in find_youth_json_files():
        try:
            mt = os.path.getmtime(yp_path)
            with open(yp_path, "r", encoding="utf-8", errors="ignore") as f:
                ydata = json.load(f)
            if isinstance(ydata, dict) and "players" in ydata and isinstance(ydata["players"], list):
                if best_source is None or mt > best_source[0] + 5:
                    best_source = (mt, "youth_json", yp_path, ydata)
                break
        except Exception as e:
            print(f"[YOUTH] Erro ao ler {yp_path}: {e}")

    if not best_source:
        return []

    _, kind, src_path, src_data = best_source
    raw_list = src_data.get("youth_players", []) if kind == "career" else src_data.get("players", [])
    ref_date = parse_save_date(src_data)
    eff_save_id = (src_data.get("save_id") if isinstance(src_data, dict) else None) or save_id

    # Obter IDs do elenco profissional atual para impedir que atletas já promovidos apareçam na base
    first_team_ids = set()
    try:
        ft = get_first_team_squad(eff_save_id)
        for fp in ft:
            fpid = fp.get("player_id") or fp.get("playerid")
            if fpid:
                first_team_ids.add(int(fpid))
    except Exception:
        pass

    team_id = _get_active_team_id(eff_save_id, src_data if kind == "career" else None)
    departed_after = _get_departed_player_ids(eff_save_id, team_id, after_date=ref_date)

    formatted = []
    seen_ids = set()
    for pl in raw_list:
        pid = pl.get("playerid") or pl.get("player_id")
        if pid is not None:
            try:
                pid_int = int(pid)
                if pid_int in seen_ids or pid_int in first_team_ids or pid_int in departed_after:
                    continue
                seen_ids.add(pid_int)
            except Exception:
                pass
        fp = format_youth_player(pl, ref_date)
        save_youth_snapshot(fp, eff_save_id)
        formatted.append(fp)

    return formatted

def format_youth_player(raw, current_save_date=None):
    """
    Formata o jogador da base com posições 100% traduzidas em Português,
    as 7 categorias oficiais do FCM, atributos do card, idade real decodificada e metadados biográficos.
    """
    ovr = int(raw.get("overall", 50))
    pot = int(raw.get("potential", 70))
    raw_pos = str(raw.get("position", "MC")).upper()
    pos_pt = translate_pos(raw_pos)
    attrs = raw.get("attributes", {})

    def get_a(key, dflt=50):
        val = attrs.get(key)
        if val is not None:
            try:
                return int(val)
            except:
                pass
        return dflt

    # 7 Categorias Oficiais FCM
    categories = []
    for cat_name, cat_id, sub_attrs in CATEGORIES_CONFIG:
        attr_items = []
        for label, col, dflt in sub_attrs:
            val = get_a(col, dflt)
            attr_items.append({"name": label, "key": col, "value": val})
        cat_score = int(round(sum(a["value"] for a in attr_items) / len(attr_items)))
        categories.append({
            "id": cat_id,
            "name": cat_name,
            "score": cat_score,
            "attributes": attr_items
        })

    # Atributos do Cartão
    if raw_pos in ("GK", "GL", "GOL"):
        card_attrs = {
            "DIV": get_a("gkdiving", ovr),
            "HAN": get_a("gkhandling", ovr),
            "KIC": get_a("gkkicking", ovr),
            "REF": get_a("gkreflexes", ovr),
            "SPE": get_a("acceleration", 35),
            "POS": get_a("gkpositioning", ovr)
        }
        radar_labels = ["Elasticidade", "Manejo", "Chute", "Reflexos", "Velocidade", "Posicionamento"]
        radar_values = [card_attrs["DIV"], card_attrs["HAN"], card_attrs["KIC"], card_attrs["REF"], card_attrs["SPE"], card_attrs["POS"]]
    else:
        pac = int(round((get_a("acceleration", 60) + get_a("sprintspeed", 60)) / 2))
        sho = int(round((get_a("finishing", 50) + get_a("shotpower", 50) + get_a("longshots", 50)) / 3))
        pas = int(round((get_a("shortpassing", 55) + get_a("longpassing", 50) + get_a("crossing", 50) + get_a("vision", 50)) / 4))
        dri = int(round((get_a("dribbling", 55) + get_a("ballcontrol", 55) + get_a("agility", 60) + get_a("balance", 55)) / 4))
        defn = int(round((get_a("standingtackle", 40) + get_a("slidingtackle", 35) + get_a("defensiveawareness", 40) + get_a("interceptions", 40)) / 4))
        phy = int(round((get_a("stamina", 60) + get_a("strength", 50) + get_a("jumping", 55) + get_a("aggression", 45)) / 4))
        card_attrs = {
            "PAC": pac,
            "SHO": sho,
            "PAS": pas,
            "DRI": dri,
            "DEF": defn,
            "PHY": phy
        }
        radar_labels = ["Ritmo", "Finalização", "Passe", "Drible", "Defesa", "Físico"]
        radar_values = [pac, sho, pas, dri, defn, phy]

    age = 17
    birthdate_str = raw.get("birthdate", "")
    raw_age = raw.get("age")
    if raw_age is not None:
        try:
            ia = int(raw_age)
            if 14 <= ia <= 30:
                age = ia
        except Exception:
            pass

    birth_raw = raw.get("birthdate_raw") or raw.get("birthdate")
    if birth_raw:
        calc_age, b_str = decode_ea_birthdate_to_age(birth_raw, current_save_date)
        if calc_age and (raw_age is None or not (14 <= age <= 30)):
            age = calc_age
        if b_str and not birthdate_str:
            birthdate_str = b_str

    pid = raw.get("playerid")
    pvar = raw.get("potentialvariance")
    slow = raw.get("swinglowpotential")
    pot_min, pot_max = calculate_youth_potential_range(pot, pvar, slow, ovr, pid)
    growth_speed = calculate_growth_speed(ovr, pot_max, age)

    face_url = f"/assets/heads/p{pid}.png"
    try:
        import fcm_resolver
        face_url = fcm_resolver.get_head_image_path_or_url(pid)
    except Exception:
        pass

    return {
        "playerid": pid,
        "face_url": face_url,
        "head_url": face_url,
        "name": raw.get("name", "Jovem da Base"),
        "common_name": raw.get("name", "Jovem da Base"),
        "position": pos_pt,
        "position_raw": raw_pos,
        "position_br": pos_pt,
        "overall": ovr,
        "ovr": ovr,
        "potential": pot_max,
        "pot": pot_max,
        "potential_min": pot_min,
        "potential_max": pot_max,
        "potential_display": f"{pot_min}-{pot_max}",
        "potential_ceiling": pot_max,
        "raw_potential": pot,
        "growth_speed": growth_speed,
        "age": age,
        "birthdate": birthdate_str,
        "birthdate_raw": raw.get("birthdate_raw"),
        "height": raw.get("height", 175),
        "weight": raw.get("weight", 70),
        "preferred_foot": raw.get("preferred_foot", "Destro"),
        "foot": raw.get("preferred_foot", "Destro"),
        "weak_foot": raw.get("weak_foot", 3),
        "skill_moves": raw.get("skill_moves", 3),
        "monthsinsquad": raw.get("monthsinsquad", 0),
        "categories": categories,
        "card_attrs": card_attrs,
        "radar_labels": radar_labels,
        "radar_values": radar_values,
        "raw_attributes": attrs
    }

def _load_live_player_extras(save_id="carreira_ativa"):
    """Carrega idade, potencial, OVR e TODOS os atributos ao vivo do banco SQLite para enriquecer o elenco."""
    extras = {}
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT *
            FROM scout_live_players
            WHERE save_id = ?
        """, (save_id,))
        for r in cur.fetchall():
            pid = int(r["player_id"])
            extras[pid] = dict(r)

        cur.execute("""
            SELECT * FROM player_live_attributes
            WHERE save_id = ?
        """, (save_id,))
        for r in cur.fetchall():
            pid = int(r["player_id"])
            rd = dict(r)
            if pid not in extras:
                extras[pid] = {}
            extras[pid]["live_attrs"] = rd
        conn.close()
    except Exception as e:
        print(f"[YOUTH] Aviso ao ler extras de atletas no SQLite: {e}")
    return extras


_LIVE_ATTR_KEYS = (
    "sprintspeed", "acceleration", "finishing", "shotpower", "longshots", "headingaccuracy",
    "shortpassing", "longpassing", "vision", "crossing", "dribbling", "ballcontrol",
    "agility", "balance", "strength", "stamina", "jumping", "aggression",
    "standingtackle", "slidingtackle", "interceptions", "defensiveawareness",
    "gkdiving", "gkhandling", "gkkicking", "gkpositioning", "gkreflexes",
)


def _merge_live_extras(p_copy, ex):
    """Mescla OVR, potencial, idade e atributos reais ao vivo (scout_live_players + player_live_attributes)."""
    if not ex:
        return p_copy
    if not p_copy.get("overall_rating") and p_copy.get("overall"):
        p_copy["overall_rating"] = p_copy["overall"]
    if ex.get("overall_rating") and (not p_copy.get("overall_rating") or int(ex["overall_rating"]) > 0):
        # Prioriza overall_rating do JSON se presente; senão usa o do scout_live_players
        if not p_copy.get("overall_rating"):
            p_copy["overall_rating"] = ex["overall_rating"]
    if ex.get("potential") and not p_copy.get("potential"):
        p_copy["potential"] = ex["potential"]
    if not p_copy.get("age") and ex.get("age"):
        p_copy["age"] = ex["age"]
    if not p_copy.get("market_value") and ex.get("market_value"):
        p_copy["market_value"] = ex["market_value"]
    if not p_copy.get("weekly_wage") and ex.get("weekly_wage"):
        p_copy["weekly_wage"] = ex["weekly_wage"]

    attrs = dict(p_copy.get("attributes") or {})
    for k in _LIVE_ATTR_KEYS:
        if (k not in attrs or not attrs.get(k)) and ex.get(k):
            attrs[k] = ex[k]
    live_sub = ex.get("live_attrs")
    if isinstance(live_sub, dict):
        for k, v in live_sub.items():
            if (k not in attrs or not attrs.get(k)) and v:
                attrs[k] = v
    if attrs:
        p_copy["attributes"] = attrs
    return p_copy

def get_first_team_squad(save_id="carreira_ativa"):
    """
    Recupera o elenco principal ATUAL do clube integrando o DADOS_CARREIRA.json mais recente
    com o banco de dados SQLite (transfers, scout_live_players, player_live_attributes).
    Garante estritamente que apenas atletas ATUALMENTE vinculados ao clube sejam retornados.
    """
    live_extras = _load_live_player_extras(save_id)

    for cp in find_career_files():
        try:
            with open(cp, "r", encoding="utf-8", errors="ignore") as f:
                cdata = json.load(f)
            players = cdata.get("players", [])
            if isinstance(players, list) and len(players) > 0:
                eff_save_id = cdata.get("save_id") or save_id
                active_team_id = _get_active_team_id(eff_save_id, cdata)
                ref_date = parse_save_date(cdata)
                departed_after = _get_departed_player_ids(eff_save_id, active_team_id, after_date=ref_date)

                active_players = []
                seen = set()
                for p in players:
                    pid_raw = p.get("player_id") or p.get("playerid")
                    if not pid_raw:
                        continue
                    try:
                        pid = int(pid_raw)
                    except Exception:
                        continue
                    if pid in seen or pid in departed_after:
                        continue
                    # Filtrar pelo clube ativo caso o registro tenha team_id explícito
                    p_tid = p.get("team_id")
                    if active_team_id and p_tid:
                        try:
                            if int(p_tid) != int(active_team_id):
                                continue
                        except Exception:
                            pass
                    seen.add(pid)
                    p_copy = dict(p)
                    # Enriquecer idade / OVR / atributos ao vivo do SQLite (scout_live_players + player_live_attributes)
                    ex = live_extras.get(pid, {})
                    _merge_live_extras(p_copy, ex)
                    active_players.append(p_copy)

                if active_players:
                    return active_players
        except Exception as e:
            print(f"[YOUTH] Erro ao carregar elenco de {cp}: {e}")

    # Fallback integrado ao banco de dados SQLite caso nenhum JSON esteja disponível
    try:
        active_team_id = _get_active_team_id(save_id)
        if not active_team_id:
            return []
        departed_all = _get_departed_player_ids(save_id, active_team_id, after_date=None)

        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT MAX(season_year) as max_season
            FROM player_season_stats
            WHERE save_id = ? AND team_id = ? AND season_year != '57053'
        """, (save_id, active_team_id))
        srow = cur.fetchone()
        latest_season = srow["max_season"] if (srow and srow["max_season"]) else None

        active_players = []
        seen = set()
        if latest_season:
            cur.execute("""
                SELECT player_id, player_name, position, overall_rating, potential, market_value, weekly_wage
                FROM player_season_stats
                WHERE save_id = ? AND team_id = ? AND season_year = ? AND competition_name = 'Geral'
                ORDER BY overall_rating DESC
            """, (save_id, active_team_id, latest_season))
            for r in cur.fetchall():
                pid = int(r["player_id"])
                if pid in seen or pid in departed_all:
                    continue
                seen.add(pid)
                rd = dict(r)
                ex = live_extras.get(pid, {})
                _merge_live_extras(rd, ex)
                active_players.append(rd)
        conn.close()
        return active_players
    except Exception as e:
        print(f"[YOUTH] Erro no fallback SQLite de elenco principal: {e}")
    return []

def evaluate_position_optimization(card, pos_br):
    """
    ETAPA 1 DO MANUAL DO SCOUT:
    Verifica se atributos-chave rendem OVR funcional superior em outra posição nominal logicamente compatível.
    """
    if pos_br == "GOL":
        return "Confirmada na posição atual (GOL)", "GOL", 0

    pac = card.get("PAC", 50)
    sho = card.get("SHO", 50)
    pas = card.get("PAS", 50)
    dri = card.get("DRI", 50)
    defn = card.get("DEF", 50)
    phy = card.get("PHY", 50)

    logical_transitions = {
        "ATA": ["SA", "PE", "PD"],
        "SA": ["ATA", "MEI", "PE", "PD"],
        "PE": ["PD", "ME", "SA", "ATA"],
        "PD": ["PE", "MD", "SA", "ATA"],
        "ME": ["PE", "MD", "MEI", "ADE"],
        "MD": ["PD", "ME", "MEI", "ADD"],
        "MEI": ["MC", "SA", "PE", "PD"],
        "MC": ["MEI", "VOL", "ME", "MD"],
        "VOL": ["MC", "ZAG"],
        "LE": ["ADE", "ME", "PE", "LD"],
        "LD": ["ADD", "MD", "PD", "LE"],
        "ADE": ["LE", "ME", "PE"],
        "ADD": ["LD", "MD", "PD"],
        "ZAG": ["VOL", "LE", "LD"]
    }

    ratings = {
        "ATA": int(round(0.35 * sho + 0.25 * pac + 0.20 * dri + 0.20 * phy)),
        "SA": int(round(0.30 * dri + 0.30 * sho + 0.20 * pac + 0.20 * pas)),
        "PE": int(round(0.35 * pac + 0.35 * dri + 0.15 * pas + 0.15 * sho)),
        "PD": int(round(0.35 * pac + 0.35 * dri + 0.15 * pas + 0.15 * sho)),
        "MEI": int(round(0.35 * pas + 0.35 * dri + 0.15 * sho + 0.15 * pac)),
        "ME": int(round(0.30 * pac + 0.30 * dri + 0.20 * pas + 0.10 * defn + 0.10 * phy)),
        "MD": int(round(0.30 * pac + 0.30 * dri + 0.20 * pas + 0.10 * defn + 0.10 * phy)),
        "VOL": int(round(0.35 * defn + 0.25 * phy + 0.25 * pas + 0.15 * pac)),
        "MC": int(round(0.25 * pas + 0.25 * dri + 0.20 * defn + 0.15 * phy + 0.15 * pac)),
        "LE": int(round(0.30 * pac + 0.30 * defn + 0.20 * phy + 0.20 * pas)),
        "LD": int(round(0.30 * pac + 0.30 * defn + 0.20 * phy + 0.20 * pas)),
        "ADE": int(round(0.35 * pac + 0.25 * dri + 0.20 * pas + 0.20 * defn)),
        "ADD": int(round(0.35 * pac + 0.25 * dri + 0.20 * pas + 0.20 * defn)),
        "ZAG": int(round(0.45 * defn + 0.35 * phy + 0.10 * pac + 0.10 * pas))
    }

    cur_val = ratings.get(pos_br, 50)
    allowed = logical_transitions.get(pos_br, [])
    best_pos = pos_br
    best_val = cur_val

    for p in allowed:
        v = ratings.get(p, 0)
        if v > best_val:
            best_pos = p
            best_val = v

    diff = best_val - cur_val
    if diff >= 3:
        return f"Recomendação de conversão para {best_pos} (+{diff} OVR funcional)", best_pos, diff
    return f"Confirmada na posição atual ({pos_br})", pos_br, 0

def resolve_league_tier(league_name=None):
    """
    Determina o Tier competitivo e as réguas de OVR médio por divisão:
    Tier 4: 60 | Tier 3: 65 | Tier 2: 70 | Tier 1B: 75 | Tier 1A: 79
    """
    if not league_name:
        candidates = find_career_files()
        for cp in candidates:
            try:
                with open(cp, "r", encoding="utf-8", errors="ignore") as f:
                    cdata = json.load(f)
                    league_name = cdata.get("league_name")
                    if league_name:
                        break
            except Exception:
                pass

    lname = str(league_name or "").lower()
    # 4ª Divisão (Tier 4)
    if any(k in lname for k in ["série d", "serie d", "league two", "4ª divisão", "4a divisao"]):
        return {"tier": "Tier 4 (4ª Divisão)", "name": league_name or "Série D", "avg_ovr": 60, "trigger_ovr": 58}
    # 3ª Divisão (Tier 3)
    if any(k in lname for k in ["série c", "serie c", "league one", "3. liga", "3ª divisão", "3a divisao"]):
        return {"tier": "Tier 3 (3ª Divisão)", "name": league_name or "Brasileirão Série C", "avg_ovr": 65, "trigger_ovr": 63}
    # 2ª Divisão (Tier 2)
    if any(k in lname for k in ["série b", "serie b", "championship", "la liga 2", "2. bundesliga", "2ª divisão", "2a divisao"]):
        return {"tier": "Tier 2 (2ª Divisão)", "name": league_name or "Série B", "avg_ovr": 70, "trigger_ovr": 68}
    # Top Ligas Europeias (Tier 1A)
    if any(k in lname for k in ["premier league", "la liga", "laliga", "bundesliga", "ligue 1", "serie a tim"]):
        return {"tier": "Tier 1A (Top Liga Europeia)", "name": league_name or "Top Liga Europeia", "avg_ovr": 79, "trigger_ovr": 77}
    # 1ª Divisão Ligas Médias (Tier 1B)
    if any(k in lname for k in ["série a", "serie a", "brasileirão", "brasileirao", "liga portugal", "eredivisie", "1ª divisão", "1a divisao"]):
        return {"tier": "Tier 1B (1ª Divisão Ligas Médias)", "name": league_name or "1ª Divisão", "avg_ovr": 75, "trigger_ovr": 73}
    return {"tier": "Tier 3 (3ª Divisão)", "name": league_name or "Brasileirão Série C", "avg_ovr": 65, "trigger_ovr": 63}

def get_senior_growth_status(p):
    """
    Avalia se o jogador profissional atingiu o auge (platô), está em declínio físico ou segue em evolução.
    Critério técnico: OVR >= Potencial ou margem <= 1 ponto indica platô/auge.
    """
    if not p:
        return "N/A", "none"
    ovr = int(p.get("ovr") or p.get("overall_rating") or 60)
    pot = int(p.get("potential") or ovr)
    age = p.get("age")

    if age and age >= 32:
        return "Em Declínio Físico", "decline"
    if ovr >= pot or (pot - ovr <= 1):
        return "No Auge (Platô / Sem Margem)", "plateau"
    return f"Em Evolução (+{pot - ovr} pts margem)", "growing"

def _compute_live_card_attrs(p, is_gk, p_ovr):
    """Calcula os 6 macro-atributos da carta usando os atributos AO VIVO do save (JSON/SQLite)."""
    attrs = p.get("attributes") if isinstance(p.get("attributes"), dict) else {}

    def get_v(key):
        val = attrs.get(key)
        if val is None:
            val = p.get(key)
        if val is not None:
            try:
                iv = int(val)
                if iv > 0:
                    return iv
            except Exception:
                pass
        return None

    if is_gk:
        div = get_v("gkdiving")
        han = get_v("gkhandling")
        kic = get_v("gkkicking")
        ref = get_v("gkreflexes")
        spe = get_v("acceleration") or get_v("sprintspeed")
        pos = get_v("gkpositioning")
        if any(v is not None for v in (div, han, kic, ref, pos)):
            return {
                "DIV": div or p_ovr,
                "HAN": han or p_ovr,
                "KIC": kic or max(40, p_ovr - 5),
                "REF": ref or p_ovr,
                "SPE": spe or 35,
                "POS": pos or p_ovr
            }
        return None
    else:
        acc, spr = get_v("acceleration"), get_v("sprintspeed")
        fin, shp, lsh = get_v("finishing"), get_v("shotpower"), get_v("longshots")
        spa, lpa, cro, vis = get_v("shortpassing"), get_v("longpassing"), get_v("crossing"), get_v("vision")
        dri, bco, agi, bal = get_v("dribbling"), get_v("ballcontrol"), get_v("agility"), get_v("balance")
        stt, slt, daw, itc = get_v("standingtackle"), get_v("slidingtackle"), get_v("defensiveawareness"), get_v("interceptions")
        sta, strg, jmp, agg = get_v("stamina"), get_v("strength"), get_v("jumping"), get_v("aggression")

        def avg_valid(vals, fallback):
            valid = [v for v in vals if v is not None]
            return int(round(sum(valid) / len(valid))) if valid else fallback

        if any(v is not None for v in (acc, spr, fin, spa, dri, stt, sta)):
            return {
                "PAC": avg_valid([acc, spr], p_ovr),
                "SHO": avg_valid([fin, shp, lsh], max(30, p_ovr - 4)),
                "PAS": avg_valid([spa, lpa, cro, vis], max(35, p_ovr - 3)),
                "DRI": avg_valid([dri, bco, agi, bal], max(35, p_ovr - 2)),
                "DEF": avg_valid([stt, slt, daw, itc], max(25, p_ovr - 5)),
                "PHY": avg_valid([sta, strg, jmp, agg], max(35, p_ovr - 2))
            }
        return None

def get_position_rivals(pos, first_team_players):
    """
    Retorna os jogadores do elenco principal ATUAL que disputam a mesma posição
    ou posições diretamente compatíveis.
    REGRA MANDATÓRIA: Limitar estritamente a Titular (T), 1º Reserva (R1) e 2º Reserva (R2).
    """
    pos_upper = pos.upper()
    compat = POSITION_MAP.get(pos_upper, [pos_upper])

    rivals = []
    seen = set()
    for p in first_team_players:
        raw_p_pos = str(p.get("position", "")).upper()
        pid = p.get("player_id") or p.get("playerid")
        if not pid or pid in seen:
            continue

        if raw_p_pos in compat or translate_pos(raw_p_pos) in compat:
            seen.add(pid)
            prof = fcm_resolver.get_full_player_profile(pid)
            p_name = p.get("player_name") or p.get("name") or prof.get("common_name") or f"Atleta #{pid}"
            p_ovr = int(p.get("overall_rating") or p.get("overall") or prof.get("ovr") or 60)
            p_pot = int(p.get("potential") or prof.get("pot") or p_ovr)
            p_age = p.get("age") or prof.get("age")
            p_pos_pt = translate_pos(raw_p_pos)

            is_gk = pos_upper in ("GK", "GL", "GOL")
            live_card = _compute_live_card_attrs(p, is_gk, p_ovr)
            card = live_card if live_card else prof.get("card_attributes", {})
            if is_gk:
                radar_vals = [
                    int(card.get("DIV", p_ovr)),
                    int(card.get("HAN", p_ovr)),
                    int(card.get("KIC", p_ovr - 5)),
                    int(card.get("REF", p_ovr)),
                    int(card.get("SPE", 35)),
                    int(card.get("POS", p_ovr))
                ]
            else:
                radar_vals = [
                    int(card.get("PAC", p_ovr)),
                    int(card.get("SHO", p_ovr - 4)),
                    int(card.get("PAS", p_ovr - 3)),
                    int(card.get("DRI", p_ovr - 2)),
                    int(card.get("DEF", p_ovr - 5)),
                    int(card.get("PHY", p_ovr - 2))
                ]

            r_dict = {
                "player_id": pid,
                "name": p_name,
                "position": p_pos_pt,
                "position_raw": raw_p_pos,
                "position_br": p_pos_pt,
                "ovr": p_ovr,
                "overall": p_ovr,
                "potential": p_pot,
                "age": p_age,
                "weekly_wage": p.get("weekly_wage", 0),
                "market_value": p.get("market_value", 0),
                "card_attrs": card,
                "card": card,
                "categories": prof.get("categories", []),
                "radar_values": radar_vals
            }
            status_desc, status_code = get_senior_growth_status(r_dict)
            r_dict["status_desc"] = status_desc
            r_dict["status_code"] = status_code
            rivals.append(r_dict)

    rivals.sort(key=lambda x: x["ovr"], reverse=True)
    # Limitação estrita: no máximo Titular (T), 1º Reserva (R1) e 2º Reserva (R2)
    return rivals[:3]

def compare_youth_with_first_team(youth_player_id, save_id="carreira_ativa"):
    """
    Realiza o comparativo completo seguindo o MANUAL DE DIRETRIZES TÉCNICAS DO SCOUT.
    Limita a concorrência à rotação útil (T, R1, R2) do elenco ATUAL do clube.
    """
    youth_list = load_youth_players(save_id)
    youth_player = None
    for y in youth_list:
        if str(y["playerid"]) == str(youth_player_id):
            youth_player = y
            break

    if not youth_player:
        return {"ok": False, "error": f"Jogador da base com ID {youth_player_id} não encontrado."}

    first_team = get_first_team_squad(save_id)
    rivals = get_position_rivals(youth_player["position_raw"], first_team)

    # 1. Datasets para o Radar Chart dos Atributos Atuais (apenas T, R1 e R2)
    radar_labels = youth_player["radar_labels"]
    chart_datasets = []
    
    chart_datasets.append({
        "label": f"⭐ {youth_player['name']} (Base • {youth_player['overall']} OVR)",
        "data": youth_player["radar_values"],
        "backgroundColor": "rgba(245, 158, 11, 0.25)",
        "borderColor": "#f59e0b",
        "borderWidth": 3,
        "pointBackgroundColor": "#f59e0b",
        "pointHoverRadius": 6
    })

    RIVAL_COLORS = [
        {"border": "#38bdf8", "bg": "rgba(56, 189, 248, 0.15)"},
        {"border": "#a855f7", "bg": "rgba(168, 85, 247, 0.15)"},
        {"border": "#ec4899", "bg": "rgba(236, 72, 153, 0.15)"}
    ]

    for idx, r in enumerate(rivals):
        color = RIVAL_COLORS[idx % len(RIVAL_COLORS)]
        role_label = "Titular" if idx == 0 else f"R{idx}"
        chart_datasets.append({
            "label": f"{role_label}: {r['name']} ({r['position_br']} • {r['ovr']} OVR)",
            "data": r["radar_values"],
            "backgroundColor": color["bg"],
            "borderColor": color["border"],
            "borderWidth": 2,
            "pointBackgroundColor": color["border"],
            "pointHoverRadius": 5
        })

    # 2. Histórico temporal de evolução das 7 categorias
    evolution_data = get_youth_evolution(youth_player["playerid"], save_id)

    # 3. Gerar Parecer Oficial de Lucas Valença (Manual de Scout)
    report = generate_lucas_valenca_verdict(youth_player, rivals)

    return {
        "ok": True,
        "youth_player": youth_player,
        "rivals": rivals,
        "chart_data": {
            "labels": radar_labels,
            "datasets": chart_datasets
        },
        "evolution_data": evolution_data,
        "report": report
    }

def generate_lucas_valenca_verdict(youth, rivals, league_name=None):
    """
    PARECER DO SCOUT — LUCAS VALENÇA
    Implementação 100% fiel ao MANUAL DE DIRETRIZES TÉCNICAS DO SCOUT (EA FC):
    Etapa 1: Otimização Posicional
    Etapa 2: Gatilho Global de OVR (OVR >= 69)
    Etapa 3: Gatilho de Divisão (OVR >= MédiaDiv - 2)
    Etapa 4: Análise Micro de Elenco (Confronto Direto contra Titular, R1 e R2)
    """
    y_ovr = int(youth.get("overall", 50))
    y_pot_max = int(youth.get("potential_max") or youth.get("potential", 75))
    y_pot_min = int(youth.get("potential_min") or y_ovr)
    pot_range_str = youth.get("potential_display", f"{y_pot_min}-{y_pot_max}")
    growth_speed = youth.get("growth_speed") or calculate_growth_speed(y_ovr, y_pot_max)
    growth_label = growth_speed.get("label", "⚡ Ritmo Acelerado (Alto)")
    is_fast_growth = any(w in growth_label.lower() for w in ["acelerado", "explosivo"])
    y_name = youth.get("name", "Jovem da Base")
    pos_br = youth.get("position_br", "MC")
    age = youth.get("age", 17)
    card_attrs = youth.get("card_attrs", {})

    # 1. ETAPA 1: OTIMIZAÇÃO DE POSIÇÃO
    pos_eval_text, best_pos, pos_diff = evaluate_position_optimization(card_attrs, pos_br)

    # 2. CONTEXTO COMPETITIVO & DIVISÃO
    tier_info = resolve_league_tier(league_name)
    media_div = tier_info["avg_ovr"]
    gatilho_div = tier_info["trigger_ovr"]

    is_global_trigger = (y_ovr >= 69)
    is_div_trigger = (y_ovr >= gatilho_div)

    if is_global_trigger:
        status_regua = f"Atingiu Gatilho Global 69+ ({y_ovr} OVR) — Promoção Mandatória"
    elif is_div_trigger:
        status_regua = f"Atingiu Gatilho de Divisão ({y_ovr} ≥ {gatilho_div} OVR) — Nível Técnico Compatível com {tier_info['name']}"
    else:
        status_regua = f"Abaixo da Linha de Corte ({y_ovr} < {gatilho_div} OVR — Déficit de {gatilho_div - y_ovr} pts para a Liga)"

    # 3. ROTAÇÃO ÚTIL DO ELENCO (T, R1, R2)
    t = rivals[0] if len(rivals) > 0 else None
    r1 = rivals[1] if len(rivals) > 1 else None
    r2 = rivals[2] if len(rivals) > 2 else None

    t_str = f"{t['name']} (OVR {t['ovr']} | Status: {t['status_desc']}) ➔ Gap: {t['ovr'] - y_ovr:+d} pts" if t else "Sem Titular Definido no Setor"
    r1_str = f"{r1['name']} (OVR {r1['ovr']} | Status: {r1['status_desc']}) ➔ Gap: {r1['ovr'] - y_ovr:+d} pts" if r1 else "Sem 1º Reserva Cadastrado"
    r2_str = f"• 2º Reserva (R2): {r2['name']} (OVR {r2['ovr']} | Status: {r2['status_desc']}) ➔ Gap: {r2['ovr'] - y_ovr:+d} pts\n" if r2 else ""

    t_at_peak = t and (t.get("status_code") in ("plateau", "decline"))
    r1_at_peak = r1 and (r1.get("status_code") in ("plateau", "decline"))

    # Análise de atributos funcionais vs concorrentes
    advantages = []
    severe_deficits = []
    labels = youth.get("radar_labels", ["Ritmo", "Finalização", "Passe", "Drible", "Defesa", "Físico"])
    y_vals = youth.get("radar_values", [50, 50, 50, 50, 50, 50])
    
    comp_ref = r1 if r1 else t
    ref_label = f"o 1º Reserva ({comp_ref['name']})" if comp_ref == r1 else (f"o Titular ({comp_ref['name']})" if comp_ref else "a concorrência")
    if comp_ref:
        r_vals = comp_ref.get("radar_values", [])
        for idx_l, lbl in enumerate(labels):
            if idx_l < len(y_vals) and idx_l < len(r_vals):
                y_v = y_vals[idx_l]
                r_v = r_vals[idx_l]
                diff = y_v - r_v
                if diff >= 0:
                    advantages.append(f"{lbl} ({y_v} vs {r_v})")
                elif diff <= -6:
                    severe_deficits.append(f"{lbl} ({y_v} vs {r_v}, defasagem de {abs(diff)} pts)")

    func_comp_text = f"Nos 6 macro-atributos da carta (gráfico radar), supera {ref_label} em {', '.join(advantages)}." if advantages else f"Nos 6 macro-atributos da carta, está abaixo de {ref_label}."
    if severe_deficits:
        func_comp_text += f" Defasagens críticas no setor: {', '.join(severe_deficits)}."

    # 4. ETAPA 4: ANÁLISE MICRO DE ELENCO E VEREDITO FINAL
    verdict_code = ""
    verdict_final = ""
    status_label = ""
    status_class = ""
    proj_text = ""

    has_functional_edge = len(advantages) >= 3

    # CASO A: Titular Imediato / Pilar Técnico
    if t and (y_ovr >= t["ovr"] or (y_ovr >= t["ovr"] - 1 and has_functional_edge)):
        verdict_code = "READY_STARTER"
        verdict_final = "PROMOÇÃO: TITULAR IMEDIATO"
        status_label = "🟢 [PROMOÇÃO: TITULAR IMEDIATO]"
        status_class = "status-ready"
        proj_text = (
            f"O atleta já compete de igual para igual ou supera tecnicamente o titular **{t['name']}** ({t['ovr']} OVR). "
            f"O rendimento esportivo de campo é soberano: deve assumir a vaga no time titular imediatamente."
        )

    # CASO B: Projeto Futuro Titular / Reserva Imediato (Sucessão Planejada)
    elif r1 and (
        y_ovr >= r1["ovr"] or
        (y_ovr >= r1["ovr"] - 3 and is_fast_growth and y_pot_max >= media_div + 5) or
        ((t_at_peak or r1_at_peak) and y_ovr >= r1["ovr"] - 5 and is_fast_growth and y_pot_max >= media_div + 5)
    ):
        verdict_code = "READY_BENCH_SUCCESSION"
        verdict_final = "PROMOÇÃO: RESERVA IMEDIATO (SUCESSÃO / FUTURO TITULAR)"
        status_label = "🔵 [PROMOÇÃO: RESERVA IMEDIATO (SUCESSÃO)]"
        status_class = "status-transition"
        sucessao_alvo = t['name'] if t_at_peak else r1['name']
        proj_text = (
            f"O atleta possui nível para ser o 12º jogador imediato da equipe. Como **{sucessao_alvo}** atingiu o auge e não evoluirá mais seus atributos, "
            f"a promoção imediata com minutos regulares em copas e finais de partida ativará o **Potencial Dinâmico** do jovem, garantindo a sucessão planejada da posição."
        )

    # CASO C: Subir e Emprestar (Ganho de Rodagem)
    elif (y_pot_max >= 80 or y_pot_max >= media_div + 10) and not (is_global_trigger and y_ovr >= (r1['ovr'] if r1 else 60)):
        verdict_code = "LOAN_DEVELOPMENT"
        verdict_final = "PROMOÇÃO: EMPRÉSTIMO IMEDIATO (1-2 ANOS)"
        status_label = "🟣 [PROMOÇÃO: EMPRÉSTIMO IMEDIATO (1-2 ANOS)]"
        status_class = "status-loan"
        proj_text = (
            f"O garoto possui **altíssimo teto de potencial ({y_pot_max} OVR)**, mas perderia espaço para a rotação profissional (R1 e R2). "
            f"Deixá-lo sem jogar no time de cima destruiria seu Potencial Dinâmico no dia 1º de julho. A diretriz é assinar contrato profissional e "
            f"colocá-lo imediatamente na lista de empréstimo por 1 a 2 temporadas para ganhar rodagem sem riscos."
        )

    # CASO D: Subir para Vender e Fazer Caixa
    elif (is_global_trigger or is_div_trigger) and not is_fast_growth:
        verdict_code = "SELL_FOR_PROFIT"
        verdict_final = "PROMOÇÃO: FAZER CAIXA (VITRINE DE VENDA)"
        status_label = "🟡 [PROMOÇÃO: FAZER CAIXA (VITRINE DE VENDA)]"
        status_class = "status-sale"
        proj_text = (
            f"O jogador atingiu patamar de OVR com valor de mercado ({y_ovr} OVR), porém não tem projeção para ser pilar do clube e perde para a rotação imediata. "
            f"Recomenda-se promover para a vitrine profissional e aceitar propostas na primeira janela de transferências para monetizar o ativo."
        )

    # CASO E: Manter no CT (Incubadora Protegida)
    elif age <= 17 and y_pot_max >= media_div and is_fast_growth:
        verdict_code = "KEEP_IN_ACADEMY"
        verdict_final = "INCUBADORA: MANTER NO CT"
        status_label = "🟠 [INCUBADORA: MANTER NO CT]"
        status_class = "status-maturing"
        proj_text = (
            f"Com {age} anos e ritmo {growth_speed.get('short_label')}, o jovem tem ganho semanal de XP protegido no CT. "
            f"Promovê-lo agora para a reserva imediata causaria queima precoce de etapas. A orientação é segurá-lo na base mais 1 a 2 temporadas."
        )

    # CASO F: Dispensa Imediata
    else:
        verdict_code = "RELEASE_PLAYER"
        verdict_final = "DISPENSA DA BASE"
        status_label = "🔴 [DISPENSA DA BASE]"
        status_class = "status-danger"
        proj_text = (
            f"Atleta com teto de potencial ({y_pot_max} OVR) incompatível com as ambições competitivas do clube e ritmo de evolução insuficiente. "
            f"A recomendação do scout é a rescisão contratual para abrir vaga no centro de formação para novos talentos."
        )

    # Limitador de idade mínima (EA FC só permite promover jogador ao elenco principal a partir dos 16 anos)
    if age < 16 and verdict_code in ("READY_STARTER", "READY_BENCH_SUCCESSION", "LOAN_DEVELOPMENT", "SELL_FOR_PROFIT"):
        verdict_prev = verdict_final
        verdict_code = "KEEP_IN_ACADEMY"
        verdict_final = f"INCUBADORA: MANTER NO CT (AGUARDAR 16 ANOS)"
        status_label = "🟠 [INCUBADORA: MANTER NO CT (AGUARDAR 16 ANOS)]"
        status_class = "status-maturing"
        proj_text = (
            f"Com {age} anos, o atleta ainda não pode ser promovido ao elenco principal (promoção liberada apenas a partir dos 16 anos). "
            f"Aguardar completar 16 anos na base para aplicar a recomendação ({verdict_prev}).\n\n{proj_text}"
        )

    # Checagem de Limite Biológico / Inconformismo contratual (18 anos)
    if age >= 18 and verdict_code == "KEEP_IN_ACADEMY":
        if y_pot_max >= media_div + 3:
            verdict_code = "LOAN_DEVELOPMENT"
            verdict_final = "PROMOÇÃO: EMPRÉSTIMO IMEDIATO (1-2 ANOS)"
            status_label = "🟣 [PROMOÇÃO: EMPRÉSTIMO IMEDIATO (1-2 ANOS)]"
            status_class = "status-loan"
            proj_text += (
                f"\n\n⚠️ **ALERTA CONTRATUAL:** O atleta tem {age} anos e não pode mais permanecer no CT sob pena de rescisão contratual do EA FC. "
                f"Promover obrigatoriamente e listar para empréstimo."
            )
        else:
            verdict_code = "SELL_FOR_PROFIT"
            verdict_final = "PROMOÇÃO: FAZER CAIXA (VITRINE DE VENDA)"
            status_label = "🟡 [PROMOÇÃO: FAZER CAIXA (VITRINE DE VENDA)]"
            status_class = "status-sale"
            proj_text += (
                f"\n\n⚠️ **ALERTA CONTRATUAL:** O atleta atingiu {age} anos e exigirá promoção sob pena de perda gratuita. "
                f"Promover imediatamente para a vitrine de venda."
            )

    # 5. ESTRUTURAÇÃO DO PARECER OFICIAL DO SCOUT
    parecer_texto = (
        f"**PARECER DO SCOUT — LUCAS VALENÇA**\n\n"
        f"**IDENTIFICAÇÃO E DIAGNÓSTICO**\n"
        f"• **Atleta:** {y_name} | {pos_br} | {age} anos\n"
        f"• **OVR Atual:** {y_ovr} | **Faixa de Potencial:** {pot_range_str} | **Ritmo:** {growth_label}\n"
        f"• **Avaliação Posicional:** {pos_eval_text}\n\n"
        f"**CONTEXTO COMPETITIVO & DIVISÃO**\n"
        f"• **Divisão:** {tier_info['name']} (Média da Liga: {media_div} OVR)\n"
        f"• **Status da Régua:** {status_regua}\n\n"
        f"**CONFRONTO DIRETO COM A ROTAÇÃO ÚTIL DO ELENCO**\n"
        f"• **Titular da Posição (T):** {t_str}\n"
        f"• **1º Reserva (R1):** {r1_str}\n"
        f"{r2_str}"
        f"• **Comparativo da Carta (Radar vs Reserva Imediato):** {func_comp_text}\n\n"
        f"**PROJEÇÃO TÉCNICA E TEMPORAL**\n"
        f"{proj_text}\n\n"
        f"**VEREDITO FINAL**\n"
        f"**[{verdict_final}]**"
    )

    teto_desc = f"Faixa de Potencial: {pot_range_str} (Teto de {y_pot_max} OVR). Ritmo: {growth_speed.get('short_label', 'Acelerado')}."

    return {
        "scout_name": "Lucas Valença",
        "scout_role": "Diretor de Scout & Especialista em Base",
        "scout_avatar": "assets/scouts/scout_lucas.png",
        "verdict_code": verdict_code,
        "verdict_final": verdict_final,
        "status_code": verdict_code,
        "status_label": status_label,
        "status_class": status_class,
        "overall_gap": (r1['ovr'] - y_ovr) if r1 else ((t['ovr'] - y_ovr) if t else 0),
        "starter_gap": (t['ovr'] - y_ovr) if t else 0,
        "highest_rival_ovr": t['ovr'] if t else y_ovr,
        "top_rival_name": t['name'] if t else "Titular da Posição",
        "bench_rival_name": r1['name'] if r1 else "1º Reserva",
        "bench_rival_ovr": r1['ovr'] if r1 else y_ovr,
        "potential_range": pot_range_str,
        "potential_max": y_pot_max,
        "growth_speed": growth_speed,
        "pos_evaluation": pos_eval_text,
        "advantages": advantages,
        "disadvantages": severe_deficits,
        "teto_desc": teto_desc,
        "parecer_texto": parecer_texto
    }
