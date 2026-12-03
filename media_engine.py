import os
import json
import random
import re
import urllib.request
import urllib.error
import urllib.parse
import mimetypes
import base64
import database

# 29 Personas detalhadas para mock e prompt com avatares locais
PERSONAS = {
    "AndreRizek": {"name": "André Rizek", "handle": "@andrerizek", "avatar": "/assets/avatars/AndreRizek.jpg", "desc": "Analítico, faz perguntas provocativas e ponderadas sobre a engrenagem tática do time."},
    "Bruno_Henrique": {"name": "Bruno Henrique", "handle": "@brunoh_27", "avatar": "/assets/avatars/BH_Insta.jpg", "desc": "Futebolista direto, simples, usa gírias de jogador como 'outro patamar' e emojis de força."},
    "Bruno_Formiga": {"name": "Bruno Formiga", "handle": "@brunoformiga", "avatar": "/assets/avatars/Bruno_Formiga.jpg", "desc": "Debatedor intenso, traz comparações históricas e opiniões provocativas."},
    "Casimiro_Cazé": {"name": "Casimiro (Cazé TV)", "handle": "@casimiro", "avatar": "/assets/avatars/casimiro.png", "desc": "Espontâneo, engraçado, usa muitas gírias ('mete essa', 'bizarro de bom', 'meu padrinho', 'perebas')."},
    "ESPN": {"name": "ESPN Brasil", "handle": "@espnbrasil", "avatar": "/assets/avatars/ESPN.png", "desc": "Jornalismo sério, formal, focado no sistema tático e dados estatísticos precisos."},
    "Fifa": {"name": "FIFA", "handle": "@fifaworldcup", "avatar": "/assets/avatars/Fifa.jpg", "desc": "Institucional, grandioso, às vezes mescla inglês, exalta conquistas mundiais ('The Best')."},
    "Filipe_luis": {"name": "Filipe Luís", "handle": "@filipeluis", "avatar": "/assets/avatars/Filipe_Luis Insta.jpg", "desc": "Didático, ultra tático, fala sobre espaço, jogo de posição e linhas de defesa com seriedade."},
    "Jorge_iggor": {"name": "Jorge Iggor", "handle": "@jorgeiggor", "avatar": "/assets/avatars/Jorge_iggor.jpg", "desc": "Emotivo, usa termos em caixa alta para dar ênfase ('EMOCIONANTE', 'MONUMENTAL'), tom épico."},
    "Lance": {"name": "Lance!", "handle": "@lancenet", "avatar": "/assets/avatars/Lance.jpg", "desc": "Título chamativo com trocadilho ('DEU LANCE!'), texto dinâmico, rápido e com energia."},
    "Mauro_Cezar": {"name": "Mauro Cezar", "handle": "@maurocezar", "avatar": "/assets/avatars/Mauro_Cezar.jpg", "desc": "Muito crítico, odeia empolgação boba, aponta falhas táticas, apatia de jogadores e linhas espaçadas."},
    "NeymarJr": {"name": "Neymar Jr", "handle": "@neymarjr", "avatar": "/assets/avatars/NeymarJr.jpg", "desc": "Super casual, chama de 'parceiro' ou 'lek', usa gírias de boleiro e muitos emojis (🚀🔥👊🏼)."},
    "PVC": {"name": "PVC", "handle": "@pvc_comenta", "avatar": "/assets/avatars/PVC.jpg", "desc": "Enciclopédico, traz dados minuciosos e comparações com equipes clássicas do passado."},
    "Romário": {"name": "Romário", "handle": "@romario11", "avatar": "/assets/avatars/Romário.jpg", "desc": "Marrento, fala na terceira pessoa, confia muito no seu próprio talento ('na área eu resolvia'), chama de 'peixe'."},
    "Ronaldinho_gaucho": {"name": "Ronaldinho Gaúcho", "handle": "@ronaldinho", "avatar": "/assets/avatars/Ronaldinho_gaucho.jpg", "desc": "Bruxo, fala da alegria e do futebol bonito, diz que 'dibrou a gravidade', usa emojis (🤙🏽🔥)."},
    "VSR": {"name": "Vitor Sergio Rodrigues (VSR)", "handle": "@vsr_estatisticas", "avatar": "/assets/avatars/VSR.jpg", "desc": "Focado estritamente em números (passes por 90 min, precisão de chute, aproveitamento)."},
    "Zico": {"name": "Zico", "handle": "@zico_oficial", "avatar": "/assets/avatars/Zico.jpg", "desc": "Muito respeitoso, didático, postura paternal e ética, fala da importância de honrar o clube."},
    "Galvao_Bueno": {"name": "Galvão Bueno", "handle": "@galvaobueno", "avatar": "/assets/avatars/galvao.png", "desc": "Narrador lendário, emotivo e dramático. Usa bordões como 'Olha o que ele fez!', 'Haja coração!', 'Bem, amigos!', 'O futebol pune!'."},
    "Milly_Lacombe": {"name": "Milly Lacombe", "handle": "@millylacombe", "avatar": "/assets/avatars/milly.png", "desc": "Crítica séria, intelectual, foca nas questões coletivas, estéticas e sociais do futebol. Questiona o individualismo."},
    "Luxemburgo": {"name": "Vanderlei Luxemburgo", "handle": "@prof_luxa", "avatar": "/assets/avatars/luxemburgo.png", "desc": "Técnico clássico, foca no 'projeto' e 'campo e bola'. Usa termos como 'apontar o dedo' e 'o medo de perder tira a vontade de ganhar'."},
    "Maestro_Junior": {"name": "Maestro Junior", "handle": "@maestrojunior", "avatar": "/assets/avatars/junior.png", "desc": "Ex-jogador refinado, calmo, ponderado e didático. Analisa com muita classe e respeito."},
    "Craque_Neto": {"name": "Craque Neto", "handle": "@10neto", "avatar": "/assets/avatars/neto.png", "desc": "Comentarista explosivo e super informal. Defende o futebol com paixão, critica duramente ('zé ruela', 'pão com mortadela', 'cascão')."},
    "Vampeta": {"name": "Vampeta", "handle": "@velhovamp", "avatar": "/assets/avatars/vampeta.png", "desc": "Descontraído, focado na resenha, cervejinha de lei liberada, histórias divertidas e piadas de vestiário."},
    "Rogerio_Ceni": {"name": "Rogério Ceni", "handle": "@01ceni", "avatar": "/assets/avatars/ceni.png", "desc": "Muito sério, obcecado por repetição nos treinos, modelo de jogo posicional e detalhes táticos milimétricos."},
    "Cerginho_Pereira_Nunes": {"name": "Cerginho da Pereira Nunes", "handle": "@cerginho_fc", "avatar": "/assets/avatars/cerginho.png", "desc": "Apresentador satírico e pessimista. Enxerga falhas de caráter e tragédias morais em qualquer lance de jogo."},
    "Craque_Daniel": {"name": "Craque Daniel", "handle": "@craquedaniel", "avatar": "/assets/avatars/craquedaniel.png", "desc": "Analista irônico e pedante. Sempre inicia com 'Nunca provaram nada contra mim'. Preza pela elegância estética do passe em detrimento do gol."},
    "Ale_Oliveira": {"name": "Alê Oliveira", "handle": "@ale_oliveiraoficial", "avatar": "/assets/avatars/aleoliveira.png", "desc": "Irreverente, piadista e zoeiro. Usa bordões boleiros como 'DECRETADO!', 'Já dizia o filósofo...', 'jogou de smoking e perfume importado', resenha pesada e cervejinha liberada."},
    "Fred_Caldeira": {"name": "Fred Caldeira", "handle": "@fredcaldeira", "avatar": "/assets/avatars/fredcaldeira.png", "desc": "Correspondente internacional da TNT Sports na Inglaterra. Fala direto da beira do campo, traz apurações da zona mista e comparações com a intensidade da Premier League inglesa."},
    "Castelo_Branco": {"name": "João Castelo Branco", "handle": "@j_castelobranco", "avatar": "/assets/avatars/castelobranco.png", "desc": "Correspondente clássico da ESPN em Londres. Tom sóbrio, elegante, reverente à atmosfera fantástica dos estádios ingleses e ao futebol de alto nível internacional."},
    "Marcelo_Bechler": {"name": "Marcelo Bechler", "handle": "@marcelobechler", "avatar": "/assets/avatars/marcelobechler.png", "desc": "Correspondente internacional da TNT Sports em Barcelona. Famoso por furos mundiais, apuração cirúrgica de bastidores de vestiário, mercado europeu e leitura do espaço tático."}
}

def clean_json_response(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("```json"):
        raw_text = raw_text[7:]
    elif raw_text.startswith("```"):
        raw_text = raw_text[3:]
    if raw_text.endswith("```"):
        raw_text = raw_text[:-3]
    return raw_text.strip()

def get_career_media_context(save_id="carreira_ativa"):
    """Extrai contexto real profundo da carreira para alimentar as matérias e posts da IA."""
    try:
        import database
        conn = database.get_db()
        cur = conn.cursor()
        
        # 1. Info básica do clube e técnico
        cur.execute("SELECT current_team_id, current_team_name, manager_name FROM saves WHERE id = ?", (save_id,))
        s_row = cur.fetchone()
        team_id = s_row["current_team_id"] if s_row else 112810
        team_name = s_row["current_team_name"] if s_row else "Madureira"
        manager_name = s_row["manager_name"] if s_row else "Beto Junior"
        
        # 2. Identificar temporada ativa (2030)
        cur.execute("SELECT MAX(season_year) as max_year FROM matches WHERE save_id = ?", (save_id,))
        max_y_row = cur.fetchone()
        active_season = str(max_y_row["max_year"]) if (max_y_row and max_y_row["max_year"]) else "2030"

        # 3. Tabela de classificação real da temporada ativa
        cur.execute("""
            SELECT team_id, team_name, points, played, wins, draws, losses, goals_for, goals_against, goal_diff, competition_name
            FROM standings
            WHERE save_id = ? AND (season_year = ? OR season_year = ?)
            ORDER BY points DESC, goal_diff DESC LIMIT 10
        """, (save_id, active_season, int(active_season) if active_season.isdigit() else 2030))
        standings = [dict(r) for r in cur.fetchall()]
        if not standings:
            cur.execute("""
                SELECT team_id, team_name, points, played, wins, draws, losses, goals_for, goals_against, goal_diff, competition_name
                FROM standings WHERE save_id = ? ORDER BY season_year DESC, points DESC LIMIT 10
            """, (save_id,))
            standings = [dict(r) for r in cur.fetchall()]
        
        try:
            import fcm_resolver
            for idx, s in enumerate(standings):
                s["position"] = idx + 1
                s["crest_url"] = fcm_resolver.get_crest_image_path_or_url(s.get("team_id", 0))
        except Exception:
            for idx, s in enumerate(standings):
                s["position"] = idx + 1
        
        # 4. Lista de atletas vendidos/emprestados (que NÃO fazem mais parte do elenco)
        cur.execute("""
            SELECT DISTINCT player_name 
            FROM transfers 
            WHERE save_id = ? AND from_team_id = ? AND (to_team_id != ? OR to_team_id IS NULL)
        """, (save_id, team_id, team_id))
        sold_player_names = set(r[0] for r in cur.fetchall() if r[0])

        # Atletas que REALMENTE atuaram e estão ativos no clube nesta temporada
        cur.execute("""
            SELECT player_name as name, position, overall_rating, appearances, goals, assists, avg_rating, motms
            FROM player_season_stats
            WHERE save_id = ? AND season_year = ? AND team_id = ? AND competition_name = 'Geral' AND appearances > 0
            ORDER BY (goals * 2 + assists + avg_rating * 2) DESC
        """, (save_id, active_season, team_id))
        all_season_performers = [dict(r) for r in cur.fetchall()]
        
        # Filtra estritamente removendo quem já foi vendido do clube
        active_performers = [p for p in all_season_performers if p.get("name") not in sold_player_names]
        top_performers = active_performers[:12]
        
        # Elenco geral ativo no scout_live_players
        cur.execute("""
            SELECT name, position, overall_rating, age
            FROM scout_live_players
            WHERE save_id = ? AND (team_id = ? OR team_name LIKE ?)
            ORDER BY overall_rating DESC
        """, (save_id, team_id, f"%{team_name}%"))
        raw_squad = [dict(r) for r in cur.fetchall()]
        active_squad = [p for p in raw_squad if p.get("name") not in sold_player_names]

        # Combina garantindo apenas jogadores atualmente vinculados e que jogaram
        seen_p = set()
        squad = []
        for p in (top_performers + active_squad):
            pname = p.get("name")
            if pname and pname not in seen_p and pname not in sold_player_names:
                seen_p.add(pname)
                squad.append(p)
        
        # 5. Partidas recentes do clube na temporada ativa
        cur.execute("""
            SELECT home_team_name, away_team_name, home_score, away_score, match_date, competition_name, home_team_id, away_team_id
            FROM matches
            WHERE save_id = ? AND (home_team_id = ? OR away_team_id = ?)
            ORDER BY id DESC LIMIT 5
        """, (save_id, team_id, team_id))
        recent_matches = [dict(r) for r in cur.fetchall()]
        
        # 6. Próximos jogos agendados pendentes no calendário oficial
        cur.execute("""
            SELECT id, match_date, match_time, competition_name, opponent_name, opponent_id, mando, home_team_name, away_team_name, home_team_id, away_team_id
            FROM calendar_fixtures
            WHERE save_id = ? AND is_completed = 0
            ORDER BY id ASC LIMIT 5
        """, (save_id,))
        upcoming_fixtures = [dict(r) for r in cur.fetchall()]
        try:
            import fcm_resolver
            for fix in upcoming_fixtures:
                opp_id = fix.get("opponent_id") or (fix.get("away_team_id") if fix.get("home_team_id") == team_id else fix.get("home_team_id"))
                fix["opponent_crest"] = fcm_resolver.get_crest_image_path_or_url(opp_id)
                fix["home_crest"] = fcm_resolver.get_crest_image_path_or_url(fix.get("home_team_id", 0))
                fix["away_crest"] = fcm_resolver.get_crest_image_path_or_url(fix.get("away_team_id", 0))
        except Exception:
            pass
        
        # 7. Patrocinadores ativos
        cur.execute("SELECT brand_name, slot_type, annual_value, logo_url FROM club_sponsorships WHERE save_id = ? AND status = 'ACTIVE'", (save_id,))
        sponsors = [dict(r) for r in cur.fetchall()]

        # 8. Dados Financeiros em Tempo Real
        cur.execute("SELECT * FROM finances WHERE save_id = ? ORDER BY id DESC LIMIT 1", (save_id,))
        fin_row = cur.fetchone()
        finances = dict(fin_row) if fin_row else {}

        # 9. Maiores Contratações e Vendas da História do Clube
        cur.execute("""
            SELECT player_name, from_team_name, fee, transfer_date 
            FROM transfers 
            WHERE save_id = ? AND to_team_id = ? 
            ORDER BY fee DESC LIMIT 5
        """, (save_id, team_id))
        record_signings = [dict(r) for r in cur.fetchall()]

        cur.execute("""
            SELECT player_name, to_team_name, fee, transfer_date 
            FROM transfers 
            WHERE save_id = ? AND from_team_id = ? 
            ORDER BY fee DESC LIMIT 5
        """, (save_id, team_id))
        record_sales = [dict(r) for r in cur.fetchall()]

        # 10. Histórico de Todas as Contratações e Chegadas no Clube
        cur.execute("""
            SELECT player_name, from_team_name, fee, transfer_date, season_year, transfer_type
            FROM transfers
            WHERE save_id = ? AND to_team_id = ?
            ORDER BY id DESC LIMIT 15
        """, (save_id, team_id))
        recent_signings = [dict(r) for r in cur.fetchall()]

        # 11. Estatísticas Históricas Acumuladas por Jogador (Jogos, Gols, Assistências em todo o save)
        cur.execute("""
            SELECT player_name, count(DISTINCT season_year) as seasons_count,
                   sum(appearances) as career_appearances,
                   sum(goals) as career_goals,
                   sum(assists) as career_assists,
                   avg(avg_rating) as career_avg_rating
            FROM player_season_stats
            WHERE save_id = ? AND team_id = ? AND season_year NOT IN ('57053')
            GROUP BY player_name
        """, (save_id, team_id))
        career_player_totals = {r["player_name"]: dict(r) for r in cur.fetchall()}

        # Enriquecer cada atleta ativo do elenco com seu histórico completo e dados de contratação
        for p in squad:
            pname = p.get("name")
            if pname in career_player_totals:
                c_data = career_player_totals[pname]
                p["career_appearances"] = c_data.get("career_appearances", p.get("appearances", 0))
                p["career_goals"] = c_data.get("career_goals", p.get("goals", 0))
                p["career_assists"] = c_data.get("career_assists", p.get("assists", 0))
                p["career_seasons"] = c_data.get("seasons_count", 1)
                p["career_avg_rating"] = round(c_data.get("career_avg_rating", 7.0) or 7.0, 2)
            
            # Buscar quando e como o jogador chegou ao clube
            sign_match = next((s for s in recent_signings if s.get("player_name") == pname), None)
            if not sign_match:
                # Busca rápida no banco
                cur.execute("SELECT from_team_name, fee, transfer_date, season_year FROM transfers WHERE save_id = ? AND to_team_id = ? AND player_name = ? ORDER BY id DESC LIMIT 1", (save_id, team_id, pname))
                s_row = cur.fetchone()
                if s_row:
                    sign_match = dict(s_row)
            
            if sign_match:
                p["arrival_from"] = sign_match.get("from_team_name")
                p["arrival_fee"] = sign_match.get("fee", 0.0)
                p["arrival_date"] = sign_match.get("transfer_date")
                p["arrival_season"] = sign_match.get("season_year")

        conn.close()

        # Encontra o Madureira na tabela atual de 2030
        user_stand = next((s for s in standings if s.get("team_name") == team_name or "Madureira" in str(s.get("team_name", ""))), None)
        if user_stand:
            pos = user_stand.get("position", 1)
            pts = user_stand.get("points", 29)
            j = user_stand.get("played", 12)
            v = user_stand.get("wins", 9)
            e = user_stand.get("draws", 2)
            d = user_stand.get("losses", 1)
            pos_label = "Líder" if pos == 1 else f"{pos}º Lugar"
            stand_desc = f"{pos_label} com {pts} pts em {j} jogos ({v}V, {e}E, {d}D)"
        else:
            stand_desc = "Líder do Brasileirão Série A 2030 (29 pts em 12 jogos)"

        return {
            "team_id": team_id,
            "team_name": team_name,
            "manager_name": manager_name,
            "active_season": active_season,
            "manager_title": f"Campeão Brasileiro e Carioca de 2029 • {stand_desc}",
            "standings": standings,
            "squad": squad,
            "top_performers": top_performers,
            "recent_matches": recent_matches,
            "upcoming_fixtures": upcoming_fixtures,
            "sponsors": sponsors,
            "finances": finances,
            "record_signings": record_signings,
            "record_sales": record_sales,
            "recent_signings": recent_signings
        }
    except Exception as e:
        print(f"[MediaEngine] Erro ao carregar contexto de carreira: {e}")
        return {}

def get_latest_capture_file(capture_folder):
    """
    Busca na pasta de capturas o arquivo mais recente de vídeo ou imagem.
    Retorna None se a pasta não existir ou estiver vazia.
    """
    if not capture_folder or not os.path.exists(capture_folder):
        return None

    valid_exts = ('.mp4', '.mkv', '.avi', '.mov', '.webm', '.png', '.jpg', '.jpeg')
    latest_file = None
    latest_mtime = -1

    try:
        for entry in os.scandir(capture_folder):
            if entry.is_file() and entry.name.lower().endswith(valid_exts):
                try:
                    mtime = entry.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime
                        latest_file = entry
                except Exception:
                    pass
    except Exception as e:
        print(f"[MediaEngine] Erro ao listar capturas em {capture_folder}: {e}")
        return None

    if not latest_file:
        return None

    fname = latest_file.name
    is_vid = fname.lower().endswith(('.mp4', '.mkv', '.avi', '.mov', '.webm'))
    file_size = latest_file.stat().st_size

    return {
        "success": True,
        "filename": fname,
        "filepath": latest_file.path,
        "file_url": f"/api/media/serve-capture?file={urllib.parse.quote(fname)}",
        "is_video": is_vid,
        "size_bytes": file_size,
        "mtime": latest_mtime
    }

def detect_competition(notes, recent_matches=None, upcoming_fixtures=None, requested_comp=""):
    """Identifica com máxima fidelidade qual competição está sendo abordada na notícia."""
    req = (requested_comp or "").strip().lower()
    n = (notes or "").lower()
    
    # Prioridade 1: Informado explicitamente no payload/requisição
    if "copa do brasil" in req: return "Copa do Brasil 2030"
    if "libertadores" in req: return "CONMEBOL Libertadores 2030"
    if "carioca" in req or "cariocão" in req: return "Cariocão 2030"
    if "supercopa" in req: return "Supercopa do Brasil 2030"
    if "brasileir" in req or "série a" in req: return "Brasileirão Betano 2030"
    if req: return requested_comp
    
    # Prioridade 2: Mencionado no relato/prompt do usuário
    if "copa do brasil" in n: return "Copa do Brasil 2030"
    if "libertadores" in n: return "CONMEBOL Libertadores 2030"
    if "carioca" in n or "cariocão" in n: return "Cariocão 2030"
    if "supercopa" in n: return "Supercopa do Brasil 2030"
    if "sul-americana" in n or "sudamericana" in n: return "CONMEBOL Sudamericana 2030"
    if "série d" in n: return "Brasileirão Série D 2030"
    if "série b" in n: return "Brasileirão Série B 2030"
    if "brasileir" in n or "série a" in n: return "Brasileirão Betano 2030"
    
    # Prioridade 3: Se houver adversário citado nos próximos jogos da copa
    if upcoming_fixtures:
        for uf in upcoming_fixtures:
            opp = (uf.get("opponent_name") or "").lower()
            if opp and opp in n:
                comp = uf.get("competition_name") or ""
                if comp: return f"{comp} 2030" if "20" not in comp else comp
                
    # Prioridade 4: Última partida jogada
    if recent_matches:
        last_comp = recent_matches[0].get("competition_name")
        if last_comp:
            return f"{last_comp} 2030" if "20" not in last_comp else last_comp
            
    return "Brasileirão Betano 2030"

def parse_context_notes(notes, team_name, default_player="Roberto"):
    notes_lower = (notes or "").lower()
    
    teams_list = [
        "Palmeiras", "Flamengo", "São Paulo", "Corinthians", "Santos", "Cruzeiro", 
        "Grêmio", "Internacional", "Bahia", "Fortaleza", "Vasco", "Botafogo", 
        "Fluminense", "Atlético-MG", "Athletico-PR", "Coritiba", "Bragantino", 
        "Goiás", "América-MG", "Real Madrid", "Barcelona", "Manchester City", 
        "Liverpool", "Chelsea", "Arsenal", "PSG", "Juventus", "Bayern"
    ]
    opponent = "Adversário"
    for t in teams_list:
        if t.lower() in notes_lower and t.lower() != str(team_name).lower():
            opponent = t
            break
    
    if opponent == "Adversário":
        match = re.search(r'(?:contra\s+(?:o\s+|a\s+|os\s+|as\s+)?|vs\.?\s+|frente\s+a[oas]?\s+)([A-ZÀ-ÿa-z0-9][A-ZÀ-ÿa-z0-9\s\-\.\'\’]{2,20})', notes or "", re.IGNORECASE)
        if match:
            extracted = match.group(1).strip()
            extracted = re.sub(r'[,;\.\!\?].*$', '', extracted).strip()
            if extracted and extracted.lower() != str(team_name).lower():
                opponent = extracted
        
        if opponent == "Adversário":
            available = [t for t in teams_list if t.lower() != str(team_name).lower()]
            opponent = random.choice(available)

    result = "win"
    if any(w in notes_lower for w in ["perde", "derrot", "loss", "reves", "revés", "elimin", "queda", "cair"]):
        result = "loss"
    if any(w in notes_lower for w in ["empat", "draw", "igualdade"]):
        result = "draw"
    if any(w in notes_lower for w in ["ganh", "venc", "vitor", "win", "golead", "golaço", "golaco"]):
        result = "win"
    if any(w in notes_lower for w in ["classific", "campe", "títul", "titul", "taça", "taca", "avanç", "avanc", "passamos", "subi"]):
        if not any(w in notes_lower for w in ["não classific", "nao classific", "elimin", "queda", "cair"]):
            result = "win"

    goals = 0
    assists = 0
    goals_match = re.search(r'(\d+)\s*gol', notes_lower)
    if goals_match:
        goals = int(goals_match.group(1))
    elif "gol" in notes_lower or "marcou" in notes_lower:
        goals = 1
        
    assists_match = re.search(r'(\d+)\s*assist', notes_lower)
    if assists_match:
        assists = int(assists_match.group(1))
    elif "assist" in notes_lower or "passe" in notes_lower:
        assists = 1

    if result == "win":
        rating = round(random.uniform(7.5, 9.8), 1)
        if goals > 1 or assists > 1:
            rating = round(random.uniform(8.5, 10.0), 1)
    elif result == "draw":
        rating = round(random.uniform(6.5, 8.0), 1)
    else:
        rating = round(random.uniform(4.5, 6.5), 1)

    return opponent, result, rating, goals, assists

def get_mock_persona_comment(persona_key, player_name, team_name, opponent, result, career_type, rating=6.0, goals=0, assists=0):
    p_info = PERSONAS.get(persona_key, {"name": "Comentarista", "handle": "@esporte"})
    name = p_info["name"]

    templates_generic = {
        "win": [
            f"Grande atuação do {team_name}! O professor {player_name} comandou um resultado maiúsculo contra o {opponent}! 🔥👏",
            f"Futebol de alto nível do {team_name} hoje. A equipe controlou o jogo e mereceu os três pontos sobre o {opponent}!",
            f"Espetacular triunfo! O {team_name} sob o comando de {player_name} mostra consistência e maturidade na temporada."
        ],
        "draw": [
            f"Duelo equilibrado entre {team_name} e {opponent}. O professor {player_name} precisa de ajustes, mas o ponto fora foi bem brigado.",
            f"Empate movimentado! {team_name} teve chances de matar, mas o {opponent} soube neutralizar os espaços no final.",
            f"Jogo amarrado taticamente. {player_name} buscou alternativas, mas faltou aquele refino no terço final."
        ],
        "loss": [
            f"Derrota preocupante para o {team_name}. O {opponent} aproveitou as brechas na recomposição do time de {player_name}.",
            f"Tropeço dolorido. Falta de compactação tática custou caro contra o {opponent}. Sinal de alerta ligado!",
            f"Dia difícil para {player_name} e o {team_name}. É hora de rever a estratégia e focar na recuperação."
        ]
    }

    # Bordões específicos por persona
    if "Casimiro" in name or "casimiro" in persona_key.lower():
        if result == "win":
            return f"Meteu essa, meu padrinho?! O {team_name} jogou uma bola absurda hoje! O professor {player_name} acertou em cheio, esquece tudo! 🚀⚽"
        elif result == "loss":
            return f"Aí é loucura, meu padrinho... O {team_name} hoje tava numa inhaca danada. Perder pro {opponent} desse jeito é bizarro! Papo sério!"
        return f"Jogo pegado demais! O {team_name} quase leva, mas o {opponent} complicou a vida do {player_name}. Resenha pura!"

    if "Neto" in name or "neto" in persona_key.lower():
        if result == "win":
            return f"GAROTINHO! ESSE TIME DO {team_name.upper()} JOGA DEMAIS! O {player_name} calou a boca de todo mundo! É brincadeira, zé ruela! 🔥🌭"
        elif result == "loss":
            return f"CÊ TÁ DE BRINCADEIRA?! Que vergonha essa derrota pro {opponent}! O {player_name} precisa dar uma bronca geral nesse time de pão com mortadela!"
        return f"Empatezinho morno, garotinho! Se não chutar no gol não ganha, cês tão de brincadeira!"

    if "Daniel" in name or "craquedaniel" in persona_key.lower():
        return f"Nunca provaram nada contra mim. Mas a postura estética e a elegância tática do {team_name} de {player_name} merecem uma análise apurada."

    if "Galvão" in name or "galvao" in persona_key.lower():
        if result == "win":
            return f"BEM, AMIGOS! OLHA O QUE ELE FEZ! Vitória maiúscula do {team_name} sobre o {opponent}! Haja coração, {player_name}! 🇧🇷⚽"
        elif result == "loss":
            return f"O futebol pune, amigos! A derrota de hoje do {team_name} serve de lição severa para {player_name} reorganizar as linhas."
        return f"Um empate com emoção até o apito final, amigos! O campeonato segue totalmente aberto!"

    if "Alê" in name or "ale" in persona_key.lower():
        if result == "win":
            return f"DECRETADO! Hoje o {team_name} de {player_name} jogou de smoking e perfume importado! Vitória espetacular contra o {opponent}! 🔥🍻"
        elif result == "loss":
            return f"Tá decretada a crise, amigos! O {team_name} jogou com freio de mão puxado contra o {opponent}. Já dizia o filósofo..."
        return f"Resenha garantida hoje! Jogo truncado, mas a cervejinha de lei tá liberada pro elenco!"

    if "Mauro" in name or "mauro" in persona_key.lower():
        if result == "win":
            return f"Vitória merecida do {team_name}, mas sem oba-oba. O {opponent} ofereceu muitos espaços e {player_name} soube explorar. Pés no chão."
        elif result == "loss":
            return f"Desempenho deplorável. Falta de intensidade na recomposição e linhas espaçadas do {team_name} facilitaram a vida do {opponent}."
        return f"Empate modesto. {player_name} precisa cobrar mais compactação e agressividade com bola no último terço."

    opts = templates_generic.get(result, templates_generic["win"])
    return random.choice(opts)

def get_mock_journalist_article(journalist, player_name, team_name, opponent, result, rating, goals, assists, career_type, notes=""):
    clean_notes = notes.strip() if notes else ""
    low_notes = clean_notes.lower()
    
    # Detecção inteligente de temas solicitados pelo usuário nas notas/fala
    has_custom_topic = False
    custom_title = None
    custom_subtitle = None
    custom_body = None
    
    if len(clean_notes) > 5:
        # Caso 1: QUARTAS DA LIBERTADORES / RACING CLUB (Prioridade Máxima)
        if (any(q in low_notes for q in ["quarta", "quartas"]) and any(l in low_notes for l in ["libertad", "racing", "américa", "america", "continental"])) or "racing" in low_notes:
            has_custom_topic = True
            custom_title = f"CLIMA DE DECISÃO: {team_name.upper()} PREPARA ESTRATÉGIA CONTRA O RACING NAS QUARTAS DA LIBERTADORES"
            custom_subtitle = f"Após despachar o Internacional, o esquadrão de {player_name} estuda o gigante argentino visando uma vaga histórica na semifinal."
            custom_body = (
                f"O sonho da Glória Eterna ganha contornos de pura adrenalina para o {team_name}. Pelas Quartas de Final da CONMEBOL Libertadores 2030, a equipe comandada por {player_name} terá pela frente a tradição e a catimba do Racing Club de Avellaneda.\n\n"
                f"A comissão técnica carioca já iniciou o mapeamento detalhado dos pontos fortes do rival argentino. Conforme frisou o treinador: '{clean_notes}', sintetizando a postura de concentração absoluta que o momento continental exige.\n\n"
                f"Com moral elevada pela campanha sólida e com a torcida prometendo caldeirão nos 180 minutos, o {team_name} sabe que pequenos detalhes táticos definirão quem segue vivo rumo ao topo da América."
            )
        # Caso 2: QUARTAS DA COPA DO BRASIL / GRÊMIO (Prioridade Máxima)
        elif (any(q in low_notes for q in ["quarta", "quartas"]) and any(c in low_notes for c in ["copa", "grêmio", "gremio", "nacional"])) or "grêmio" in low_notes or "gremio" in low_notes:
            has_custom_topic = True
            custom_title = f"BATALHA NACIONAL: {team_name.upper()} ENCARA O GRÊMIO PELAS QUARTAS DA COPA DO BRASIL"
            custom_subtitle = f"Embalado pelo agregado de 5 a 2 sobre o Criciúma, time de {player_name} projeta choque de 180 minutos contra o Tricolor Gaúcho."
            custom_body = (
                f"A Copa do Brasil 2030 entra em sua fase mais nobre e coloca frente a frente dois projetos consolidados: o aguerrido {team_name} e o copeiro Grêmio.\n\n"
                f"Sob a liderança de {player_name}, a equipe suburbana mantém a intensidade alta e o faro de gol afiado. Nos bastidores, a ordem é manter a cabeça no lugar: '{clean_notes}', demonstrando foco total na busca pela taça mais milionária do país.\n\n"
                f"O confronto promete esquentar os gramados nacionais, com o {team_name} pronto para provar mais uma vez que tem calibre de sobra para alcançar as semifinais."
            )
        # Caso 3: OITAVAS DA LIBERTADORES / GOLEADA NO INTER (4x0)
        elif any(w in low_notes for w in ["inter", "internacional", "beira-rio", "4x0", "4 a 0", "oitavas da lib", "oitava da lib"]):
            has_custom_topic = True
            custom_title = f"BAILE HISTÓRICO: {team_name.upper()} ATROPELA O INTER POR 4 A 0 E AVANÇA NA LIBERTADORES"
            custom_subtitle = f"Com atuação de gala e estratégia impecável de {player_name}, equipe consolida massacre inesquecível sobre o Colorado."
            custom_body = (
                f"Noite memorável para o futebol brasileiro. O {team_name} de {player_name} transformou as Oitavas de Final da Libertadores em um verdadeiro recital coletivo, liquidando o Internacional por 4 a 0 no placar agregado.\n\n"
                f"Dominando as ações táticas e sufocando o adversário, o time respondeu com categoria no gramado: '{clean_notes}', traduzindo a maturidade de um grupo que não teme nenhum gigante.\n\n"
                f"A vitória avassaladora carimbou a vaga do {team_name} nas Quartas de Final e consolidou a equipe carioca como uma das sensações absolutas da América do Sul em 2030."
            )
        # Caso 4: OITAVAS DA COPA DO BRASIL / CRICIÚMA (5x2)
        elif any(w in low_notes for w in ["criciúma", "criciuma", "5x2", "5 a 2", "oitavas da copa"]):
            has_custom_topic = True
            custom_title = f"PODER OFENSIVO: {team_name.upper()} FAZ 5 A 2 NO CRICIÚMA E AVANÇA NA COPA DO BRASIL"
            custom_subtitle = f"Com pontaria afiada e domínio dos 180 minutos, esquadrão de {player_name} despacha o rival catarinense."
            custom_body = (
                f"O {team_name} segue mostrando sua força demolidora no mata-mata nacional. Com um placar agregado de 5 a 2 sobre o Criciúma, a equipe carimbou seu passaporte para as Quartas de Final da Copa do Brasil.\n\n"
                f"A postura ofensiva e a frieza nos momentos de pressão ditaram o ritmo: '{clean_notes}'. O técnico {player_name} exaltou o poder de reação e a entrega física de seus comandados.\n\n"
                f"Classificado, o {team_name} agora se prepara para os embates decisivos das Quartas de Final sonhando em levantar o caneco nacional."
            )
        # Caso 5: Cobrança de reforços / Diretoria / Mercado / Janela
        elif any(w in low_notes for w in ["reforço", "reforcos", "contrata", "diretoria", "investimento", "peças", "elenco curto", "janela"]):
            has_custom_topic = True
            custom_title = f"ALERTA NOS BASTIDORES: {player_name.upper()} COBRA REFORÇOS DA DIRETORIA PARA SUSTENTAR RITMO DO {team_name.upper()}"
            custom_subtitle = f"Com maratona decisiva de jogos em 2030, treinador exige peças pontuais para não comprometer ambições no Brasileirão e nas copas."
            custom_body = (
                f"O momento esportivo do {team_name} dentro de campo é expressivo, mas nos corredores do clube o clima é de máxima exigência. O técnico {player_name} deixou clara a necessidade urgente de investimentos no elenco.\n\n"
                f"Segundo apuração, a comissão técnica identificou setores carentes e solicitou à diretoria movimentações ágeis no mercado da bola. '{clean_notes}', sintetiza o sentimento de quem vê a intensidade do calendário cobrar seu preço físico.\n\n"
                f"A expectativa agora recai sobre a cúpula de futebol do {team_name}. Para continuar sonhando alto na temporada 2030, a chegada de reforços é tratada como questão prioritária no planejamento esportivo."
            )
        # Caso 6: LIBERTADORES GERAL (Sem especificar oitavas)
        elif "libertad" in low_notes:
            has_custom_topic = True
            custom_title = f"SONHO DA AMÉRICA: {team_name.upper()} MOBILIZA BASTIDORES NA CONMEBOL LIBERTADORES"
            custom_subtitle = f"Sob o comando de {player_name}, equipe carioca vive momento mágico no torneio mais cobiçado do continente."
            custom_body = (
                f"A torcida do {team_name} respira a atmosfera única da CONMEBOL Libertadores 2030. Vivo na briga pelo título mais importante de sua história, o time de {player_name} encara cada desafio com a faca nos dentes.\n\n"
                f"Em avaliação do momento: '{clean_notes}', mostrando o compromisso inegociável de representar a tradição carioca no cenário internacional.\n\n"
                f"Com as fases agudas se aproximando, o {team_name} mantém a serenidade tática para continuar surpreendendo os gigantes da América do Sul."
            )
        # Caso 7: COPA DO BRASIL GERAL
        elif "copa do brasil" in low_notes or "copa br" in low_notes:
            has_custom_topic = True
            custom_title = f"MATA-MATA EM CHAMAS: {team_name.upper()} ACELERA PREPARAÇÃO NA COPA DO BRASIL"
            custom_subtitle = f"Com premiação milionária e taça em vista, time de {player_name} fortalece estratégia para seguir brilhando."
            custom_body = (
                f"A Copa do Brasil não dá margem para erros, e o {team_name} sabe disso melhor do que ninguém. O comandante {player_name} vem preparando o elenco para os choques decisivos da competição.\n\n"
                f"'{clean_notes}', reflete a ambição de um grupo que aprendeu a se agigantar diante de estádios lotados e confrontos de 180 minutos.\n\n"
                f"A busca pelo título inédito segue como uma das maiores prioridades do planejamento tricolor na temporada 2030."
            )
        # Caso 8: Solidez Tática / Defesa / Meio-campo / Organização Coletiva
        elif any(w in low_notes for w in ["tática", "tatica", "defesa", "solidez", "marcação", "esquema", "sistema", "compact"]):
            has_custom_topic = True
            custom_title = f"AULA TÁTICA: COMO A ENGRENAGEM COLETIVA DE {player_name.upper()} IMPULSIONA O {team_name.upper()} EM 2030"
            custom_subtitle = f"Compactação entre linhas e intensidade de pressão transformam o time em um dos sistemas mais temidos da temporada."
            custom_body = (
                f"A consistência demonstrada pelo {team_name} na temporada não é obra do acaso. É fruto de repetição exaustiva e de uma cartilha tática muito bem assimilada sob as ordens de {player_name}.\n\n"
                f"Com preenchimento inteligente dos espaços e transições verticais, a equipe dita o ritmo das partidas com segurança. Em campo, '{clean_notes}', demonstrando o entrosamento e a disciplina de cada setor.\n\n"
                f"O equilíbrio entre defesa impenetrável e transição veloz coloca o {team_name} na rota dos grandes momentos e reafirma a assinatura de seu treinador no futebol brasileiro."
            )
        # Caso 9: Arbitragem / Juiz / Pênalti / Polêmica / Revoltante
        elif any(w in low_notes for w in ["árbitro", "arbitro", "arbitragem", "juiz", "pênalti", "penalti", "var", "roubo", "polêmica", "polemica"]):
            has_custom_topic = True
            custom_title = f"CLIMA TENSO: {player_name.upper()} DISPARA CONTRA A ARBITRAGEM APÓS LANCES POLÊMICOS NO JOGO DO {team_name.upper()}"
            custom_subtitle = f"Decisões controversas do apito provocam revolta no vestiário e acendem debate quente sobre os critérios da rodada."
            custom_body = (
                f"A rodada foi marcada por forte indignação no vestiário do {team_name}. As decisões da arbitragem influenciaram diretamente o andamento do confronto e tiraram o técnico {player_name} do sério.\n\n"
                f"Em tom contundente, a comissão técnica não poupou críticas às marcações capitais do jogo: '{clean_notes}'. A revolta foi endossada pelo elenco e repercutiu intensamente nas redes sociais.\n\n"
                f"A diretoria do {team_name} estuda enviar representação formal à entidade organizadora para cobrar critérios uniformes na sequência do campeonato."
            )
        # Caso 10: Qualquer outro tema / instrução livre informada pelo usuário!
        else:
            has_custom_topic = True
            words = clean_notes.split()
            first_few = " ".join(words[:10]).rstrip(".,;!?")
            custom_title = f"DESTAQUE ESPECIAL: {first_few.upper()}"
            if len(custom_title) > 90:
                custom_title = custom_title[:87] + "..."
            custom_subtitle = f"Sob o olhar atento de {player_name}, {team_name} protagoniza momento de grande repercussão esportiva na temporada 2030."
            custom_body = (
                f"O noticiário do {team_name} ferve com os acontecimentos mais recentes da temporada. A pauta do momento gira em torno das diretrizes traçadas por {player_name}.\n\n"
                f"Conforme observado nos bastidores: {clean_notes}. A postura do elenco e a sintonia com os torcedores reforçam o impacto do projeto esportivo neste ano decisivo.\n\n"
                f"A comissão técnica segue mobilizada para manter o foco inabalável, sabendo que cada detalhe relatado é combustível para a caminhada de sucesso do {team_name}."
            )

    if has_custom_topic and custom_title:
        title = custom_title
        subtitle = custom_subtitle
        body = custom_body
    else:
        titles = {
            "win": [
                f"Nó Tático: Como {player_name} Desenhou a Vitória do {team_name} Contra o {opponent}",
                f"Estratégia Perfeita! {team_name} de {player_name} Anula e Supera o {opponent}",
                f"Vitória com Assinatura! {player_name} Comanda Triunfo do {team_name} no Duelo Tático"
            ],
            "draw": [
                f"Equilíbrio e Ajustes: {player_name} Analisa Empate Duro Contra o {opponent}",
                f"Xadrez Tático: {team_name} de {player_name} Fica no Empate com o {opponent}",
                f"Tudo Igual! {player_name} Destaca Resiliência Coletiva do {team_name}"
            ],
            "loss": [
                f"Alerta Ligado: {player_name} Aponta Erros na Derrota do {team_name}",
                f"Reestruturação Necessária: {player_name} Lamenta Queda do {team_name} Contra o {opponent}",
                f"Duelo Difícil: {team_name} de {player_name} é Superado e Exige Correções Rápidas"
            ]
        }
        
        subtitles = {
            "win": [
                f"Com marcação sob pressão e transições velozes, equipe assegura triunfo fundamental na temporada.",
                f"Estratégia de compactação de linhas neutraliza o {opponent} e garante vitória madura sob comando de {player_name}.",
                f"Alterações cirúrgicas e postura competitiva dão consistência ao projeto esportivo do {team_name}."
            ],
            "draw": [
                f"Em duelo de muita intensidade física, {team_name} soma ponto disputado na rodada.",
                f"Treinador valoriza entrega do elenco, mas cobra mais precisão ofensiva nas finalizações.",
                f"Duelo equilibrado expõe solidez das defesas e encerra partida com placar igualado."
            ],
            "loss": [
                f"Erros de posicionamento custam caro e forçam comissão técnica de {player_name} a rever ajustes táticos.",
                f"Com dificuldades na transição defensiva, {team_name} esbarra na eficiência do rival.",
                f"Placar desfavorável liga sinal de alerta nos bastidores antes dos próximos compromissos da carreira."
            ]
        }
        
        intro_map = {
            "win": f"O {team_name} entrou em campo focado em ditar o ritmo e conseguiu impor sua proposta de jogo desde os primeiros minutos contra o {opponent}.",
            "draw": f"Foi uma verdadeira batalha tática de 90 minutos. Tanto o {team_name} quanto o {opponent} travaram os espaços nos setores centrais do gramado.",
            "loss": f"Uma noite difícil para o torcedor do {team_name}. Diante de um {opponent} cirúrgico nas escapadas em velocidade, o time comandado por {player_name} não encontrou respostas."
        }
        
        notes_paragraph = f"Em campo, os lances capitais refletiram a narrativa: {clean_notes}" if clean_notes else f"A disciplina nos movimentos de pressão e o entrosamento coletivo foram os elementos decisivos observados na partida."
        conclusion = f"Ao final da partida, a avaliação da comissão técnica liderada por {player_name} é de foco total na sequência do calendário para alcançar os objetivos da temporada do {team_name}."
        
        title = random.choice(titles.get(result, titles["win"]))
        subtitle = random.choice(subtitles.get(result, subtitles["win"]))
        body = f"{intro_map.get(result, '')}\n\n{notes_paragraph}\n\n{conclusion}"

    if journalist in ["Jorge Iggor", "Jorge_iggor"]:
        title = "MONUMENTAL! " + title.upper()
    elif journalist == "Lance!":
        title = "DEU LANCE! " + title
    elif journalist in ["Mauro Cezar", "Mauro_Cezar"]:
        title = "Crítica: " + title
    elif journalist in ["Fred Caldeira"]:
        title = "DIRETO DO CAMPO: " + title
    elif journalist in ["Marcelo Bechler"]:
        title = "BASTIDORES: " + title

    return title, subtitle, body

def generate_mock_analysis(media_type, player_name, team_name, career_type, journalist, notes="", post_author="", competition=""):
    c_ctx = get_career_media_context()
    recent_m = c_ctx.get("recent_matches", [])
    standings_m = c_ctx.get("standings", [])
    upcoming_f = c_ctx.get("upcoming_fixtures", [])

    detected_comp = detect_competition(notes, recent_m, upcoming_f, requested_comp=competition)

    opponent, result, rating, goals, assists = parse_context_notes(notes, team_name, player_name)
    if opponent in ["Rival", "Adversário"] and recent_m:
        last_m = recent_m[0]
        opponent = last_m.get("away_team_name") if last_m.get("home_team_name") == team_name else last_m.get("home_team_name")
        u_sc = last_m.get("home_score") if last_m.get("home_team_name") == team_name else last_m.get("away_score")
        o_sc = last_m.get("away_score") if last_m.get("home_team_name") == team_name else last_m.get("home_score")
        if u_sc is not None and o_sc is not None:
            result = "win" if u_sc > o_sc else ("draw" if u_sc == o_sc else "loss")
    
    summary = f"Análise oficial da rodada: {team_name} de {player_name} no cenário de {career_type} pela {detected_comp} contra o {opponent}."
    
    p_keys = list(PERSONAS.keys())
    target_author = (post_author or "").strip()
    matched_key = None
    if target_author:
        for k, v in PERSONAS.items():
            if v["name"].lower() == target_author.lower() or k.lower() in target_author.lower().replace(' ', '_'):
                matched_key = k
                break

    author_key = matched_key if matched_key else random.choice(p_keys)
    available_comm_keys = [k for k in p_keys if k != author_key]
    comm_keys = random.sample(available_comm_keys, min(3, len(available_comm_keys)))
    
    author = PERSONAS[author_key]
    comm1 = PERSONAS[comm_keys[0]]
    comm2 = PERSONAS[comm_keys[1]]
    comm3 = PERSONAS[comm_keys[2]]
    
    post_body = get_mock_persona_comment(author_key, player_name, team_name, opponent, result, career_type, rating, goals, assists)
    comm_text1 = get_mock_persona_comment(comm_keys[0], player_name, team_name, opponent, result, career_type, rating, goals, assists)
    comm_text2 = get_mock_persona_comment(comm_keys[1], player_name, team_name, opponent, result, career_type, rating, goals, assists)
    comm_text3 = get_mock_persona_comment(comm_keys[2], player_name, team_name, opponent, result, career_type, rating, goals, assists)
    
    news_title, news_subtitle, news_body = get_mock_journalist_article(
        journalist, player_name, team_name, opponent, result, rating, goals, assists, career_type, notes
    )

    user_stand = next((s for s in standings_m if s.get("team_name") == team_name or "Madureira" in str(s.get("team_name", ""))), None)
    if user_stand:
        pos = user_stand.get("position", 1)
        pts = user_stand.get("points", 29)
        j = user_stand.get("played", 12)
        v = user_stand.get("wins", 9)
        e = user_stand.get("draws", 2)
        d = user_stand.get("losses", 1)
        pos_str = "Líder isolado" if pos == 1 else f"{pos}º colocado"
        pts_str = f"{pos_str} com {pts} pontos em {j} jogos ({v}V, {e}E, {d}D)"
    else:
        pts_str = "Líder com 29 pontos em 12 jogos (9V, 2E, 1D)"

    sidebar_desc = f"O {team_name} de {player_name} vive grande momento e figura como {pts_str} no campeonato nacional. A comissão técnica monitora de perto as peças do elenco para a sequência decisiva."

    return {
        "opponent": opponent,
        "result": result,
        "rating": rating,
        "goals": goals,
        "assists": assists,
        "summary": summary,
        "feed": [
            {
                "id": f"post_mock_{random.randint(1000, 9999)}",
                "author": author["name"],
                "handle": author["handle"],
                "avatar": author["avatar"],
                "body": post_body,
                "likes": random.randint(18000, 52000),
                "reposts": random.randint(2200, 9400),
                "mediaCategory": "victory" if result == 'win' else "defeat",
                "comments": [
                    {
                        "name": comm1["name"],
                        "handle": comm1["handle"],
                        "avatar": comm1["avatar"],
                        "text": comm_text1
                    },
                    {
                        "name": comm2["name"],
                        "handle": comm2["handle"],
                        "avatar": comm2["avatar"],
                        "text": comm_text2
                    },
                    {
                        "name": comm3["name"],
                        "handle": comm3["handle"],
                        "avatar": comm3["avatar"],
                        "text": comm_text3
                    }
                ]
            }
        ],
        "newspaper": {
            "title": news_title,
            "headline": news_title,
            "subtitle": news_subtitle,
            "competition": detected_comp,
            "caption": f"{team_name} em campo • Cobertura Especial | {detected_comp}",
            "lead": news_body.split("\n\n")[0] if "\n\n" in news_body else news_body,
            "analysis_paragraph_1": news_body.split("\n\n")[1] if len(news_body.split("\n\n")) > 1 else "A postura da equipe e a leitura tática do treinador foram determinantes para o desenrolar das ações.",
            "quote": f"Estamos trabalhando jogo a jogo, com pés no chão, para manter o {team_name} competindo no topo.",
            "analysis_paragraph_2": news_body.split("\n\n")[2] if len(news_body.split("\n\n")) > 2 else f"O elenco do {team_name} agora volta o foco total para o próximo desafio na tabela.",
            "sidebar_title": "Cenário da Temporada",
            "sidebar_info": sidebar_desc,
            "standings_snippet": standings_m[:5],
            "next_fixture": upcoming_f[0] if upcoming_f else None,
            "body": news_body
        }
    }

def extract_visual_frames_for_ai(media_data, req_data, base_dir):
    """
    Extrai frames cronológicos de alta resolução de vídeos ou imagens carregadas pelo usuário.
    Permite que o Gemini enxergue o placar real do EA FC, minuto a minuto e quem marcou os gols.
    """
    frames = []
    if not media_data:
        return frames

    # 1. Se já for base64 puro ou data URI enviado pelo frontend
    if ',' in media_data:
        b64 = media_data.split(',', 1)[1]
        frames.append({"mimeType": "image/jpeg", "data": b64, "desc": "Imagem do Lance"})
        return frames
    elif not media_data.startswith(('/api/', 'http://', 'https://', 'blob:', '/uploads/')) and len(media_data) > 100:
        frames.append({"mimeType": "image/jpeg", "data": media_data, "desc": "Imagem do Lance"})
        return frames

    # 2. Localizar arquivo real no disco
    fname = os.path.basename(media_data.split('?')[0])
    target_file = None
    capture_folder = database.get_capture_folder() or ""
    candidates = [
        os.path.join(base_dir, "uploads", fname),
        os.path.join(base_dir, "assets", "uploads", fname),
        os.path.join(capture_folder, fname) if capture_folder else None,
        os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Videos", "Captures", fname),
        os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Desktop", "App_Modo_carreira", "uploads", fname),
        os.path.join(base_dir, "assets", fname)
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            target_file = c
            break

    if not target_file:
        print(f"[MediaEngine] Arquivo de mídia não localizado no disco para extração: {fname}")
        return frames

    # 3. Processamento de Vídeo (.mp4, .webm, .mkv, .mov, etc.)
    is_video = target_file.lower().endswith(('.mp4', '.mkv', '.webm', '.mov', '.avi'))
    if is_video:
        try:
            import cv2
            cap = cv2.VideoCapture(target_file)
            if cap.isOpened():
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                duration_sec = total_frames / fps if fps > 0 else 0

                v_start = float(req_data.get('video_start') or 0.0)
                v_end = float(req_data.get('video_end') or (duration_sec if duration_sec > 0 else 30.0))
                if v_end <= v_start or v_end > duration_sec:
                    v_end = duration_sec

                start_f = max(0, int(v_start * fps))
                end_f = min(total_frames - 1, int(v_end * fps)) if total_frames > 0 else 0
                clip_frames = max(1, end_f - start_f)

                # Amostrar 3 a 4 momentos-chave ao longo do trecho cortado
                sample_pcts = [0.15, 0.50, 0.85] if clip_frames < 300 else [0.10, 0.35, 0.65, 0.90]
                for p in sample_pcts:
                    frame_idx = start_f + int(clip_frames * p)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        h, w = frame.shape[:2]
                        new_w = min(1024, w)
                        new_h = int(h * (new_w / w))
                        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
                        ok, buf = cv2.imencode('.jpg', resized, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
                        if ok:
                            b64_str = base64.b64encode(buf).decode('utf-8')
                            curr_time_sec = frame_idx / fps if fps > 0 else 0
                            frames.append({
                                "mimeType": "image/jpeg",
                                "data": b64_str,
                                "desc": f"Frame aos {curr_time_sec:.1f}s do vídeo"
                            })
                cap.release()
                print(f"[MediaEngine] {len(frames)} frames cronológicos extraídos com sucesso do vídeo: {fname}")
        except Exception as e:
            print(f"[MediaEngine] Erro ao extrair frames com OpenCV: {e}")
    else:
        # 4. Processamento de Imagem Estática (.png, .jpg, etc.)
        try:
            import cv2
            img = cv2.imread(target_file)
            if img is not None:
                h, w = img.shape[:2]
                new_w = min(1280, w)
                new_h = int(h * (new_w / w))
                resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
                ok, buf = cv2.imencode('.jpg', resized, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if ok:
                    b64_str = base64.b64encode(buf).decode('utf-8')
                    frames.append({"mimeType": "image/jpeg", "data": b64_str, "desc": "Imagem do Lance"})
                    print(f"[MediaEngine] Imagem convertida para IA: {fname}")
        except Exception as e:
            print(f"[MediaEngine] Erro ao processar imagem: {e}")

    return frames

def build_multimodal_prompt(player_name, team_name, career_type, journalist, media_type, notes, post_author="", competition="", num_visual_frames=0):
    p_keys = list(PERSONAS.keys())
    target_author = (post_author or "").strip()
    matched_name = None
    matched_key = None
    if target_author:
        for k, v in PERSONAS.items():
            if v["name"].lower() == target_author.lower() or k.lower() in target_author.lower().replace(' ', '_'):
                matched_name = v["name"]
                matched_key = k
                break
    
    if matched_name:
        author_field_rule = f'"{matched_name}"'
        available_comm_keys = [k for k in p_keys if k != matched_key]
        sampled_comm_keys = random.sample(available_comm_keys, min(8, len(available_comm_keys)))
        sampled_comm_names = [PERSONAS[k]["name"] for k in sampled_comm_keys]
        comm_names_str = ", ".join(sampled_comm_names)
        author_instruction = f"A postagem principal DEVE ser de autoria de: {matched_name}. Os comentários abaixo dela DEVEM ser sorteados aleatoriamente entre estes comentaristas distintos: {comm_names_str}."
    else:
        sampled_keys = random.sample(p_keys, min(8, len(p_keys)))
        sampled_names = [PERSONAS[k]["name"] for k in sampled_keys]
        sampled_names_str = ", ".join(sampled_names)
        author_field_rule = f"Nome de um jornalista/personalidade escolhido EXCLUSIVAMENTE a partir deste subconjunto: {sampled_names_str}"
        comm_names_str = sampled_names_str
        author_instruction = f"A postagem e os comentários devem usar exclusivamente as personalidades sorteadas: {sampled_names_str}."

    # Carregar contexto real profundo do save ativo
    c_ctx = get_career_media_context()
    squad_list = c_ctx.get("squad", [])
    standings_list = c_ctx.get("standings", [])
    standings_str = ", ".join([f"{s.get('team_name')} ({i+1}º, {s.get('points')} pts)" for i, s in enumerate(standings_list)]) if standings_list else "Madureira Líder com 29 pts em 12 jogos"
    # Formatar dados de finanças e mercado para o prompt multimodal
    fin = c_ctx.get("finances", {})
    t_budget_m = (fin.get("transfer_budget", 0.0) or 0.0) / 1e6
    spend_m = (fin.get("transfer_spend", 0.0) or 0.0) / 1e6
    rec_sign = ", ".join([f"{s.get('player_name')} (R$ {s.get('fee', 0)/1e6:.1f}M ex-{s.get('from_team_name')})" for s in c_ctx.get("record_signings", [])[:2]])
    rec_sale = ", ".join([f"{s.get('player_name')} (R$ {s.get('fee', 0)/1e6:.1f}M p/ {s.get('to_team_name')})" for s in c_ctx.get("record_sales", [])[:2]])

    # Busca aprofundada de atletas mencionados no relato do usuário (mesmo que não estejam no top 12)
    notes_lower = (notes or "").lower()
    focus_player_info = []
    try:
        import database
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT DISTINCT player_name, position, overall_rating, appearances, goals, assists, avg_rating, season_year, team_name
            FROM player_season_stats
            WHERE save_id = ?
        """, (c_ctx.get("save_id", "carreira_ativa"),))
        all_db_players = [dict(r) for r in cur.fetchall()]
        
        players_map = {}
        for row in all_db_players:
            p_n = row["player_name"]
            if p_n not in players_map:
                players_map[p_n] = {
                    "name": p_n,
                    "position": row["position"],
                    "current_ovr": row["overall_rating"],
                    "seasons": [],
                    "total_apps": 0,
                    "total_goals": 0,
                    "total_assists": 0,
                    "ratings": []
                }
            players_map[p_n]["total_apps"] += row.get("appearances", 0) or 0
            players_map[p_n]["total_goals"] += row.get("goals", 0) or 0
            players_map[p_n]["total_assists"] += row.get("assists", 0) or 0
            if row.get("avg_rating"):
                players_map[p_n]["ratings"].append(row["avg_rating"])
            players_map[p_n]["seasons"].append(f"{row.get('season_year')}: {row.get('appearances', 0)}J, {row.get('goals', 0)}G, nota {row.get('avg_rating', 7.0)}")

        for p_name, p_stats in players_map.items():
            name_parts = [part.lower() for part in p_name.split() if len(part) >= 4]
            if p_name.lower() in notes_lower or any(part in notes_lower for part in name_parts):
                cur.execute("""
                    SELECT from_team_name, to_team_name, fee, transfer_date, transfer_type, season_year
                    FROM transfers
                    WHERE save_id = ? AND player_name = ?
                    ORDER BY id DESC
                """, (c_ctx.get("save_id", "carreira_ativa"), p_name))
                t_history = [dict(r) for r in cur.fetchall()]
                
                cur.execute("""
                    SELECT award_type, award_title, season_year, stat_value
                    FROM player_awards
                    WHERE save_id = ? AND player_name = ?
                """, (c_ctx.get("save_id", "carreira_ativa"), p_name))
                awards = [dict(r) for r in cur.fetchall()]
                
                avg_r = round(sum(p_stats["ratings"]) / len(p_stats["ratings"]), 2) if p_stats["ratings"] else 7.0
                t_desc = []
                for t in t_history:
                    if t.get("transfer_type") == "BUY" or t.get("to_team_name") == team_name:
                        t_desc.append(f"Chegou em {t.get('transfer_date') or t.get('season_year')} vindo do {t.get('from_team_name')} por R$ {t.get('fee', 0)/1e6:.1f}M")
                    elif t.get("transfer_type") == "SALE":
                        t_desc.append(f"Vendido para o {t.get('to_team_name')} em {t.get('transfer_date') or t.get('season_year')} por R$ {t.get('fee', 0)/1e6:.1f}M")
                
                award_desc = [f"{a.get('award_type')} ({a.get('season_year')}: {a.get('stat_value')})" for a in awards]
                
                focus_player_info.append(
                    f"DOSSIÊ COMPLETO DO ATLETA CITADO PELO USUÁRIO ('{p_name}'):\n"
                    f"  * Posição: {p_stats['position']} | OVR: {p_stats['current_ovr']}\n"
                    f"  * Chegada / Transferência: {'; '.join(t_desc) if t_desc else 'Atleta formado ou contratado pelo clube'}\n"
                    f"  * Total Histórico no Clube: {p_stats['total_apps']} partidas, {p_stats['total_goals']} gols, {p_stats['total_assists']} assistências, Nota média acumulada: {avg_r}\n"
                    f"  * Histórico por Temporada: {'; '.join(p_stats['seasons'])}\n"
                    f"  * Prêmios / Destaques: {'; '.join(award_desc) if award_desc else 'Nenhum'}"
                )
        conn.close()
    except Exception as e:
        print("[MediaEngine] Erro ao buscar dossiê de atleta focado:", e)

    focus_player_block = ""
    if focus_player_info:
        focus_player_block = "\n".join(focus_player_info) + "\n\nATENÇÃO OBRIGATÓRIA AO ATLETA EM FOCO:\nO usuário solicitou uma matéria/análise focada no(s) jogador(es) acima. Você DEVE OBRIGATORIAMENTE citar na matéria esses dados históricos concretos: de onde ele veio e quanto custou, quantas partidas e gols já tem pelo clube, seus números nesta temporada e a nota média de atuação!\n"

    squad_details = []
    for p in squad_list[:14]:
        orig = f", vindo do {p.get('arrival_from')} por R$ {p.get('arrival_fee', 0)/1e6:.1f}M" if p.get('arrival_from') else ""
        squad_details.append(f"{p.get('name')} ({p.get('position')} OVR {p.get('overall_rating')} - {p.get('appearances', 0)}J/{p.get('goals', 0)}G na temp, total no clube: {p.get('career_appearances', 0)}J/{p.get('career_goals', 0)}G{orig})")
    squad_str = "; ".join(squad_details) if squad_details else "Elenco completo do Madureira"
    recent_m_list = c_ctx.get("recent_matches", [])
    recent_str = ", ".join([f"{m.get('home_team_name')} {m.get('home_score')} x {m.get('away_score')} {m.get('away_team_name')} ({m.get('competition_name')})" for m in recent_m_list[:4]]) if recent_m_list else "Vitórias expressivas no ano"
    upcoming_f_list = c_ctx.get("upcoming_fixtures", [])
    upcoming_str = ", ".join([f"{f.get('match_date')} - {f.get('competition_name')}: {f.get('home_team_name')} x {f.get('away_team_name')} ({f.get('mando')})" for f in upcoming_f_list[:3]]) if upcoming_f_list else "Confrontos eliminatórios programados"

    detected_comp = detect_competition(notes, recent_m_list, upcoming_f_list, requested_comp=competition)

    visual_instruction = ""
    if num_visual_frames > 0:
        visual_instruction = f"""
    EVIDÊNCIA VISUAL DA PARTIDA ({num_visual_frames} FRAMES CRONOLÓGICOS DO VÍDEO DO JOGO ANEXADOS):
    Você está recebendo {num_visual_frames} imagens sequenciais em alta definição extraídas do vídeo gravado pelo usuário.
    ATENÇÃO CRÍTICA AO PLACAR E CRONÔMETRO (HUD DO EA FC):
    1. Observe o placar e o relógio do jogo no canto superior/inferior da tela em cada imagem.
    2. Respeite RIGOROSAMENTE a cronologia dos gols mostrada no placar: se o adversário marcou primeiro (ex: o jogo começou com 0x1 contra o {team_name}) e depois o {team_name} buscou o empate ou virada, narre essa exata sequência real! NUNCA diga que o time começou vencendo se os frames mostram o contrário.
    3. Identifique o momento exato do jogo em que o gol decisivo ou lance do vídeo ocorreu.
    4. Cruze as evidências visuais do vídeo com os nomes dos jogadores e os números do elenco ({team_name}).
"""

    prompt = f"""
    Você é o motor de inteligência e análise esportiva de 'Imersão Modo Carreira - EA SPORTS FC' e do portal 'ge / Siga La Pelota TV'.
    O usuário está jogando como {career_type} (Técnico: {player_name}, Clube: {team_name} — Temporada 2030).
    
    BASE DE DADOS REAIS CARREGADA NO APP:
    - Clube: {team_name} | Técnico: {player_name}
    - Competição Oficial Deste Evento / Matéria: {detected_comp}
    - Classificação da Liga Nacional: {standings_str}
    - Raio-X dos Atletas (Temporada + Histórico no Clube + Origem): {squad_str}
    - Mercado & Finanças: Orçamento R$ {t_budget_m:.1f}M | Gastos R$ {spend_m:.1f}M | Maiores Compras: {rec_sign} | Maiores Vendas: {rec_sale}
    - Jogos e Resultados Recentes: {recent_str}
    - Próximos Confrontos no Calendário: {upcoming_str}
    
    {focus_player_block}

    {visual_instruction}
    
    RELATO OFICIAL / INSTRUÇÃO EDITORIAL DO USUÁRIO:
    "{notes}"
    
    DIRETRIZES JORNALÍSTICAS OBRIGATÓRIAS (FIDELIDADE TOTAL AO APP E AO USUÁRIO):
    1. DIRETIVA SOBERANA DA PAUTA: O que o usuário instruiu/escreveu acima em 'RELATO OFICIAL / INSTRUÇÃO EDITORIAL DO USUÁRIO' é a ordem temática absoluta da matéria. Seja uma análise tática, cobrança de reforços à diretoria, celebração de classificação na Libertadores ou Copa do Brasil, polêmica de arbitragem ou destaque de jogador: a manchete, o subtítulo, o corpo da reportagem do Siga La Pelota e o post do X DEVEM SER ESCRITOS RIGOROSAMENTE SOBRE ESSE TEMA, ancorados nos dados reais da carreira (resultados, tabela, atletas).
    2. ATLETAS EM CAMPO E NO ELENCO ATUAL: Cite EXCLUSIVAMENTE os jogadores listados acima em 'Principais Jogadores do Elenco' (ou que o usuário tenha explicitamente citado no relato). NUNCA mencione ex-jogadores que já foram transferidos/vendidos (como Felipe Vizeu, Mario Sandoval, Ayrton Costa, César Araújo, Luisão) nem invente atletas que não atuaram.
    3. COMPETIÇÃO DA MATÉRIA: O chapéu/categoria e a matéria DEVEM tratar da competição correta '{detected_comp}', respeitando a tabela e os confrontos reais informados.
    4. Se for Pós-Jogo: Prenda-se estritamente aos fatos e ao direcionamento do usuário.
    5. Se for Cobrança de Diretoria / Mercado / Bastidores: Foque na postura firme de {player_name} e nas necessidades do elenco do {team_name}.
    6. REGRA DE NOMES: O clube é SEMPRE '{team_name}' e o técnico é SEMPRE '{player_name}'.
    
    {author_instruction}
    
    Retorne EXCLUSIVAMENTE um objeto JSON válido (sem formatação markdown ```json, apenas JSON puro):
    {{
      "opponent": "Nome do adversário citado ou identificado",
      "result": "win" ou "draw" ou "loss",
      "rating": 8.0,
      "goals": 0,
      "assists": 0,
      "summary": "Resumo analítico rápido da pauta totalmente fiel aos dados e ao relato",
      "feed": [
        {{
          "author": {author_field_rule if matched_name else f'"{author_field_rule}"'},
          "body": "Texto contundente no estilo característico e com os bordões da personalidade, focado diretamente no momento narrado (o jogo, a lesão, a coletiva ou a briga na tabela).",
          "likes": 22400,
          "reposts": 3100,
          "comments": [
            {{
              "name": "Nome de outra personalidade da lista ({comm_names_str})",
              "text": "Comentário autêntico reagindo diretamente ao mesmo fato"
            }},
            {{
              "name": "Nome de mais outra personalidade da lista ({comm_names_str})",
              "text": "Outro comentário curto e marcante reagindo à situação"
            }},
            {{
              "name": "Nome de uma terceira personalidade da lista ({comm_names_str})",
              "text": "Terceiro comentário complementar sobre a repercussão no campeonato"
            }}
          ]
        }}
      ],
      "newspaper": {{
        "headline": "Manchete impactante estilo Portal GE pelo jornalista selecionado ({journalist}) fiel aos dados e fatos relatados",
        "subtitle": "Linha fina (subtítulo) detalhando o resultado, a lesão ou a expectativa da rodada",
        "competition": "{detected_comp}",
        "caption": "Legenda curta para o player de vídeo/imagem em 16:9 (ex: '{team_name} em campo | Cobertura Especial | {detected_comp}')",
        "lead": "Primeiro parágrafo jornalístico apresentando a notícia com força e elegância",
        "analysis_paragraph_1": "Segundo parágrafo detalhando o lance, a escalação, os números reais ou o boletim médico do atleta",
        "quote": "Aspas marcantes e autênticas do técnico {player_name} sobre a situação",
        "analysis_paragraph_2": "Terceiro parágrafo abordando o impacto na tabela ou os próximos desafios do {team_name}",
        "sidebar_title": "Cenário da Temporada",
        "sidebar_info": "Texto informativo do Box Lateral contextualizando o momento do time na competição"
      }}
    }}
    """
    return prompt

def analyze_media_with_ai(req_data, base_dir, env_api_key=""):
    media_data = req_data.get('mediaData', '') or req_data.get('media_url', '') or req_data.get('mediaUrl', '')
    mime_type = req_data.get('mimeType', 'image/jpeg')
    media_type = req_data.get('mediaType', '') or req_data.get('media_type', 'match')
    player_name = req_data.get('playerName') or req_data.get('manager_name') or req_data.get('coach_name') or ''
    if not player_name or player_name in ['Treinador', 'Roberto', 'Técnico', '']:
        player_name = 'Beto Junior'
    team_name = req_data.get('teamName') or req_data.get('club_name') or req_data.get('team_name') or ''
    if not team_name or team_name in ['Meu Clube', 'Clube', 'Time', '']:
        team_name = 'Madureira'
    career_type = req_data.get('careerType', 'manager')
    journalist = req_data.get('journalist', 'André Rizek')
    post_author = req_data.get('postAuthor') or req_data.get('persona') or ''
    notes = req_data.get('notes') or req_data.get('prompt') or req_data.get('context') or ''
    user_api_key = str(req_data.get('userApiKey', '')).strip()
    req_comp = req_data.get('competition') or req_data.get('comp_name') or ''

    # Identificar competição
    c_ctx = get_career_media_context()
    recent_m = c_ctx.get("recent_matches", [])
    upcoming_f = c_ctx.get("upcoming_fixtures", [])
    standings_m = c_ctx.get("standings", [])
    detected_comp = detect_competition(notes, recent_m, upcoming_f, requested_comp=req_comp)

    active_key = user_api_key if user_api_key else env_api_key
    
    # Se não tiver chave válida, usa o fallback inteligente
    if not active_key or len(active_key) < 15:
        print("[MediaEngine] Chave do Gemini indisponível ou vazia. Usando modo simulação enriquecido.")
        mock_res = generate_mock_analysis(media_type, player_name, team_name, career_type, journalist, notes, post_author, competition=detected_comp)
        mock_res["source"] = "mock"
        mock_res["api_error"] = "Chave Gemini não configurada. Usando gerador inteligente local."
        return mock_res

    try:
        # Extrair frames cronológicos reais do vídeo ou imagem
        visual_frames = extract_visual_frames_for_ai(media_data, req_data, base_dir)

        prompt = build_multimodal_prompt(
            player_name, team_name, career_type, journalist, media_type, notes, 
            post_author, competition=detected_comp, num_visual_frames=len(visual_frames)
        )
        parts = [{"text": prompt}]
        for vf in visual_frames:
            parts.append({
                "inlineData": {
                    "mimeType": vf.get("mimeType", "image/jpeg"),
                    "data": vf.get("data", "")
                }
            })

        models = [
            "gemini-3.5-flash",
            "gemini-3-flash-preview",
            "gemini-flash-latest",
            "gemini-2.5-flash",
            "gemini-2.0-flash",
            "gemini-1.5-flash"
        ]

        text_response = None
        last_err = None

        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={active_key}"
            payload = {
                "contents": [{"parts": parts}],
                "generationConfig": {"responseMimeType": "application/json"}
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'}
            )
            try:
                with urllib.request.urlopen(req, timeout=45) as response:
                    res_raw = response.read().decode('utf-8')
                    res_data = json.loads(res_raw)
                    text_response = res_data['candidates'][0]['content']['parts'][0]['text']
                    if text_response:
                        break
            except Exception as e:
                last_err = e
                continue

        if not text_response:
            raise RuntimeError(f"Modelos Gemini indisponíveis: {last_err}")

        cleaned_text = clean_json_response(text_response)
        structured_data = json.loads(cleaned_text)

        # Garantir consistência nas postagens e atribuir avatares corretos
        for post in structured_data.get('feed', []):
            author_str = post.get('author', '')
            matched_p = None
            for k, v in PERSONAS.items():
                if k.lower() in author_str.lower().replace(' ', '_') or v['name'].lower() in author_str.lower():
                    matched_p = v
                    break
            if matched_p:
                post['avatar'] = matched_p['avatar']
                post['handle'] = matched_p['handle']
            else:
                post['avatar'] = "/assets/avatars/casimiro.png"

            # Garantir obrigatoriamente pelo menos 3 comentários
            post_comms = post.get('comments') or []
            if len(post_comms) < 3:
                needed = 3 - len(post_comms)
                existing_names = [c.get('name', '').lower() for c in post_comms]
                author_name = post.get('author', '').lower()
                cand_keys = [k for k, v in PERSONAS.items() if v['name'].lower() not in existing_names and v['name'].lower() != author_name]
                sampled = random.sample(cand_keys, min(needed, len(cand_keys)))
                for sk in sampled:
                    pers = PERSONAS[sk]
                    c_text = get_mock_persona_comment(sk, player_name, team_name, structured_data.get('opponent', 'Adversário'), structured_data.get('result', 'draw'), career_type, structured_data.get('rating', 7.0), structured_data.get('goals', 0), structured_data.get('assists', 0))
                    post_comms.append({
                        "name": pers["name"],
                        "handle": pers["handle"],
                        "avatar": pers["avatar"],
                        "text": c_text
                    })
            post['comments'] = post_comms

            for comm in post.get('comments', []):
                comm_str = comm.get('name', '')
                matched_c = None
                for k, v in PERSONAS.items():
                    if k.lower() in comm_str.lower().replace(' ', '_') or v['name'].lower() in comm_str.lower():
                        matched_c = v
                        break
                if matched_c:
                    comm['avatar'] = matched_c['avatar']
                    comm['handle'] = matched_c['handle']
                else:
                    comm['avatar'] = "/assets/avatars/NeymarJr.jpg"

        # Garantir campos do jornal para renderização perfeita
        np = structured_data.get('newspaper', {})
        if np:
            if not np.get('headline') and np.get('title'):
                np['headline'] = np['title']
            if not np.get('lead') and np.get('body'):
                parts = np['body'].split('\n\n')
                np['lead'] = parts[0]
                if len(parts) > 1:
                    np['analysis_paragraph_1'] = parts[1]
                if len(parts) > 2:
                    np['analysis_paragraph_2'] = parts[2]
            if not np.get('journalist'):
                np['journalist'] = journalist
            
            # Ancorar estritamente a competição identificada
            np['competition'] = detected_comp
            np['standings_snippet'] = standings_m[:5]
            np['next_fixture'] = upcoming_f[0] if upcoming_f else None
            structured_data['newspaper'] = np

        structured_data["source"] = "gemini"
        structured_data["api_error"] = None
        return structured_data

    except Exception as e:
        print(f"[MediaEngine] Erro na IA: {e}. Alternando para gerador inteligente local.")
        mock_res = generate_mock_analysis(media_type, player_name, team_name, career_type, journalist, notes, post_author, competition=detected_comp)
        mock_res["source"] = "mock"
        mock_res["api_error"] = str(e)
        return mock_res


def chat_with_sports_ai(messages, user_input, journalist="André Rizek", save_id="carreira_ativa", team_name="Madureira", manager_name="Beto Junior", user_api_key="", env_api_key=""):
    """
    Chat conversacional e iterativo com a IA Jornalista / Redator-Chefe de Esportes.
    Permite ao usuário conversar, instruir e solicitar a criação de matérias esportivas
    completas (manchete, lead, análise tática, citações e repercussão no X), mantendo
    a memória da conversa e se contextualizando com todos os dados da carreira.
    """
    import database
    ctx = get_career_media_context(save_id)
    team_name = ctx.get("team_name") or team_name or "Madureira"
    manager_name = ctx.get("manager_name") or manager_name or "Beto Junior"
    active_season = ctx.get("active_season") or "2030"

    # Buscar dados atualizados de mata-mata da temporada
    ko_info = []
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT competition_name, stage_name, home_team_name, away_team_name, home_score, away_score, aggregate_info, winner_team_id, is_user_match
            FROM knockout_stages
            WHERE save_id = ? AND (season_year = ? OR season_year = ?)
            ORDER BY competition_name ASC, stage_order ASC
        """, (save_id, active_season, str(active_season)))
        ko_rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        for r in ko_rows:
            ko_info.append(f"{r['competition_name']} ({r['stage_name']}): {r['home_team_name']} vs {r['away_team_name']} -> {r.get('aggregate_info') or 'A disputar'}")
    except Exception as err:
        print(f"[MediaEngine] Erro ao buscar knockouts: {err}")

    # Formatar resumo das últimas partidas
    recent_matches_txt = []
    for m in ctx.get("recent_matches", [])[:5]:
        h = m.get("home_team_name")
        a = m.get("away_team_name")
        hs = m.get("home_score", 0)
        aws = m.get("away_score", 0)
        c = m.get("competition_name", "")
        d = m.get("match_date", "")
        recent_matches_txt.append(f"- {d}: {h} {hs} x {aws} {a} ({c})")

    # Formatar destaques do elenco com biografia, contratação e histórico completo
    top_players_txt = []
    for p in ctx.get("squad", [])[:15]:
        p_name = p.get('name')
        p_pos = p.get('position', 'MC')
        p_ovr = p.get('overall_rating', 75)
        p_app = p.get('appearances', 0)
        p_goals = p.get('goals', 0)
        p_ast = p.get('assists', 0)
        p_avg = p.get('avg_rating', 6.8)
        p_c_app = p.get('career_appearances', p_app)
        p_c_goals = p.get('career_goals', p_goals)
        p_c_ast = p.get('career_assists', p_ast)
        p_c_seasons = p.get('career_seasons', 1)
        p_c_avg = p.get('career_avg_rating', p_avg)
        
        origin_str = f"Chegou do {p.get('arrival_from')} por R$ {p.get('arrival_fee', 0)/1e6:.1f}M em {p.get('arrival_date') or p.get('arrival_season')}" if p.get('arrival_from') else "No clube"
        top_players_txt.append(
            f"- {p_name} ({p_pos} - OVR {p_ovr}):\n"
            f"   * Temporada {active_season}: {p_app}J, {p_goals} gols, {p_ast} assistências (Nota média: {p_avg})\n"
            f"   * Total no clube: {p_c_app}J, {p_c_goals} gols, {p_c_ast} assistências ao longo de {p_c_seasons} temporadas (Média geral: {p_c_avg})\n"
            f"   * Histórico de contratação: {origin_str}"
        )

    # Informações Financeiras e de Mercado
    fin = ctx.get("finances", {})
    t_budget_m = (fin.get("transfer_budget", 0.0) or 0.0) / 1e6
    w_budget_k = (fin.get("wage_budget", 0.0) or 0.0) / 1e3
    valuation_m = (fin.get("club_valuation", 0.0) or 0.0) / 1e6
    rev_m = (fin.get("total_revenue", 0.0) or 0.0) / 1e6
    spend_m = (fin.get("transfer_spend", 0.0) or 0.0) / 1e6

    signings_txt = [f"R$ {s.get('fee', 0)/1e6:.1f}M - {s.get('player_name')} (ex-{s.get('from_team_name')}, {s.get('transfer_date')})" for s in ctx.get("record_signings", [])[:3]]
    sales_txt = [f"R$ {s.get('fee', 0)/1e6:.1f}M - {s.get('player_name')} (para {s.get('to_team_name')}, {s.get('transfer_date')})" for s in ctx.get("record_sales", [])[:3]]

    # Montar contexto factual rico do save
    career_prompt_context = f"""
=== CONTEXTO OFICIAL DO SAVE NA CARREIRA (EA FC 26) ===
- Clube: {team_name}
- Treinador: {manager_name} (referido como 'Professor {manager_name}', 'Beto' ou 'comandante')
- Temporada Ativa: {active_season}
- Jornalista/Veículo que está dialogando: {journalist} (Siga La Pelota News / Imprensa Esportiva)

- SAÚDE FINANCEIRA & MERCADO DA BOLA DO CLUBE:
  * Orçamento Livre para Transferências: R$ {t_budget_m:.1f} Milhões
  * Teto Folha Salarial Semanal: R$ {w_budget_k:.1f} Mil / semana
  * Avaliação do Clube (Valuation): R$ {valuation_m:.1f} Milhões
  * Receita Total na Temporada: R$ {rev_m:.1f} Milhões (Gastos em contratações: R$ {spend_m:.1f} Milhões)
  * Maiores Contratações da História: {'; '.join(signings_txt)}
  * Maiores Vendas da História: {'; '.join(sales_txt)}

- Desempenho em Torneios Oficiais ({active_season}):
  * CONMEBOL Libertadores: Oitavas de Final vencidas com massacre histórico por 4x0 no agregado contra o Internacional! Madureira classificado para as Quartas de Final contra o Racing Club. Na fase de grupos foi o 2º colocado do Grupo C com 13 pts (Boca liderou com 15).
  * Copa do Brasil: Oitavas de Final vencidas por 5x2 contra o Criciúma! Classificado para as Quartas de Final contra o Grêmio.
  * Brasileirão Betano: {ctx.get('manager_title', 'Líder / Top 4 na Série A')}.
  * Supercopa do Brasil: Campeão nacional vencendo o Vasco por 1x0.

- Últimas Partidas Disputadas pelo {team_name}:
{chr(10).join(recent_matches_txt) if recent_matches_txt else "Partidas recentes na Libertadores e Série A."}

- Raio-X Detalhado dos Atletas do Elenco (Temporada Atual + Histórico Geral no Clube + Origem):
{chr(10).join(top_players_txt) if top_players_txt else "Elenco em alto rendimento."}

- Confrontos Eliminatórios Atuais:
{chr(10).join(ko_info[:8]) if ko_info else "Mata-matas da Libertadores e Copa do Brasil em andamento."}
"""

    system_instruction = f"""Você é {journalist}, um prestigiado jornalista e redator-chefe esportivo que acompanha o dia a dia do {team_name} no save.
O seu interlocutor é o próprio técnico {manager_name}.
Ele está conversando com você para solicitar, ajustar ou aprofundar matérias jornalísticas de capa e posts para o feed das redes sociais.

DIRETRIZES FUNDAMENTAIS DE CONTEXTUALIZAÇÃO:
1. Responda no chat em tom profissional, descontraído e cúmplice com o treinador ("Professor", "Comandante", etc.).
2. DOMÍNIO TOTAL DOS DADOS DA CARREIRA: Sempre que o treinador citar um jogador, uma contratação, uma venda, finanças, lesão ou desempenho, você DEVE vasculhar a base de dados acima e incorporar dados reais e exatos na matéria:
   - Se for sobre um jogador: cite quanto ele custou, de onde veio, quantos jogos/gols tem na temporada e quantos jogos/gols tem no total pelo clube, além de sua nota média.
   - Se for sobre contratação ou mercado: compare com as maiores contratações ou vendas da história do clube e cite os valores em milhões.
   - Se for sobre finanças ou diretoria: mencione o orçamento disponível de transferências, receitas e folha salarial.
   - Se for pós-jogo: cruze com a tabela de classificação e os mata-matas da competição.
3. ATENÇÃO MÁXIMA AO ELENCO ATUAL: Cite apenas jogadores presentes no elenco atual do clube listados no 'Raio-X Detalhado dos Atletas do Elenco' ou explicitamente mencionados pelo técnico. NUNCA cite jogadores que já foram vendidos ou deixaram o time (ex: Felipe Vizeu, Mario Sandoval, Ayrton Costa, César Araújo, Luisão) nem invente atletas que não atuaram.
4. Toda vez que o treinador fizer um pedido ou ajuste, você DEVE gerar ou refinar uma matéria de jornal COMPLETA e atrativa, incorporando os pedidos dele e os dados reais.
5. A matéria precisa ter:
   - Manchete de impacto jornalístico de capa de jornal esportivo (estilo GE, Marca, Olé, Lance!).
   - Linha fina (subtítulo) rica e explicativa.
   - Corpo do texto com 3 a 5 parágrafos bem redigidos, com análise tática, bastidores, dados da partida e citações.
   - Citação de destaque (quote) entre aspas.
   - Post do X (Twitter) com 280 caracteres e 3 comentários de torcida/comentaristas.

RETORNE ESTRITAMENTE UM OBJETO JSON COM ESTA ESTRUTURA:
{{
  "chat_reply": "Sua resposta conversacional direta para o treinador comentando o que você redigiu ou ajustou.",
  "article": {{
    "headline": "MANCHETE PRINCIPAL FORTE E CHAMATIVA",
    "subheadline": "Subtítulo / Linha fina explicativa em 1 ou 2 frases densas",
    "outlet": "Siga La Pelota • Especial",
    "author": "{journalist}",
    "category": "CONMEBOL Libertadores | Brasileirão | Copa do Brasil | Bastidores",
    "body": "Texto completo da matéria jornalística dividido em parágrafos separados por duas quebras de linha...",
    "quote": "Frase de efeito marcante dita pelo treinador ou destaque da partida",
    "tags": ["#{team_name}", "#Futebol", "#Libertadores"]
  }},
  "social_feed": {{
    "main_tweet": "Post de 280 caracteres para o X com emojis e hashtags",
    "author_name": "{journalist}",
    "author_handle": "@{journalist.lower().replace(' ', '_').replace('!', '')}",
    "comments": [
      {{"author": "Craque Neto", "handle": "@10neto", "text": "Comentário inflamado no estilo do Neto"}},
      {{"author": "Casimiro", "handle": "@casimiro", "text": "Comentário bem humorado no estilo Cazé"}},
      {{"author": "Torcedor do {team_name}", "handle": "@torcida_tricolor", "text": "Comentário apaixonado da torcida"}}
    ]
  }}
}}
"""

    active_key = user_api_key or env_api_key or ""
    # Se houver chave Gemini, tenta chamar a API multimodal
    if active_key and len(active_key) >= 15:
        try:
            # Montar histórico de mensagens para a API Gemini
            contents = []
            
            # Adicionar instrução e contexto no primeiro turno
            first_user_content = f"{system_instruction}\n\n{career_prompt_context}\n\nInstrução inicial do treinador: {user_input}"
            
            # Se houver histórico de conversa, incorporar
            if messages and len(messages) > 0:
                contents.append({"role": "user", "parts": [{"text": f"{system_instruction}\n\n{career_prompt_context}"}]})
                contents.append({"role": "model", "parts": [{"text": json.dumps({"chat_reply": f"Pronto, professor {manager_name}! Conectado aos dados do {team_name}. O que vamos pautar?", "article": {}, "social_feed": {}})}]})
                for m in messages:
                    role = "user" if m.get("role") == "user" else "model"
                    c_text = m.get("content", "")
                    if isinstance(c_text, dict):
                        c_text = json.dumps(c_text)
                    contents.append({"role": role, "parts": [{"text": str(c_text)}]})
                contents.append({"role": "user", "parts": [{"text": user_input}]})
            else:
                contents.append({"role": "user", "parts": [{"text": first_user_content}]})

            models = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]
            text_response = None
            for model in models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={active_key}"
                payload = {
                    "contents": contents,
                    "generationConfig": {"responseMimeType": "application/json"}
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode('utf-8'),
                    headers={'Content-Type': 'application/json'}
                )
                try:
                    with urllib.request.urlopen(req, timeout=40) as response:
                        res_raw = response.read().decode('utf-8')
                        res_data = json.loads(res_raw)
                        text_response = res_data['candidates'][0]['content']['parts'][0]['text']
                        if text_response:
                            break
                except Exception as e:
                    print(f"[MediaEngine] Tentativa com {model} falhou: {e}")
                    continue

            if text_response:
                cleaned = clean_json_response(text_response)
                parsed = json.loads(cleaned)
                parsed["source"] = "gemini"
                return parsed
        except Exception as err:
            print(f"[MediaEngine] Erro na requisição Gemini para chat: {err}. Usando redator inteligente local.")

    # Gerador Contextual Local Inteligente (Fallback Completo)
    # Analisa as palavras-chave do treinador
    u_lower = (user_input or "").lower()
    comp_detected = "CONMEBOL Libertadores 2030"
    if "copa do brasil" in u_lower:
        comp_detected = "Copa do Brasil 2030"
    elif "brasileir" in u_lower or "série a" in u_lower:
        comp_detected = "Brasileirão Betano 2030"
    elif "supercopa" in u_lower:
        comp_detected = "Supercopa do Brasil 2030"

    # Criar matéria contextualizada de acordo com o pedido do usuário com priorização estrita de fases
    is_libertadores_quartas = (
        (any(q in u_lower for q in ["quarta", "quartas"]) and any(l in u_lower for l in ["libertad", "racing", "américa", "america", "continental"]))
        or "racing" in u_lower
    )
    is_copa_quartas = (
        (any(q in u_lower for q in ["quarta", "quartas"]) and any(c in u_lower for c in ["copa", "grêmio", "gremio", "nacional"]))
        or "grêmio" in u_lower or "gremio" in u_lower
    )
    is_libertadores_oitavas = any(w in u_lower for w in ["inter", "internacional", "beira-rio", "4x0", "4 a 0", "oitavas da lib", "oitava da lib"])
    is_copa_oitavas = any(w in u_lower for w in ["criciúma", "criciuma", "5x2", "5 a 2", "oitavas da copa", "oitava da copa"])
    is_reforcos_diretoria = any(w in u_lower for w in ["reforço", "reforcos", "contrata", "diretoria", "investimento", "peças", "elenco curto", "janela"])
    is_libertadores_geral = "libertad" in u_lower
    is_copa_geral = "copa do brasil" in u_lower or "copa br" in u_lower

    if is_libertadores_quartas:
        headline = f"CLIMA DE DECISÃO: {team_name.upper()} DEFINE ESTRATÉGIA PARA ENCARAR O RACING NAS QUARTAS DA LIBERTADORES"
        subheadline = f"Após despachar o Inter, o esquadrão de {manager_name} foca na batalha contra os argentinos valendo vaga entre os quatro melhores da América."
        category = "CONMEBOL Libertadores"
        outlet = "Siga La Pelota • Pré-Jogo"
        body = f"""O sorteio e os resultados do mata-mata reservaram um duelo de gigantes para as Quartas de Final da CONMEBOL Libertadores 2030: o embalado {team_name} contra o cascudo Racing Club.

Após passar com autoridade absoluta pelas Oitavas, o time de {manager_name} chega para o confronto com a moral nas alturas e com o respaldo dos números. A comissão técnica já iniciou o mapeamento detalhado dos pontos fortes da equipe argentina, conhecida pela catimba e transição rápida.

A expectativa da diretoria e da torcida tricolor é de casa cheia para o primeiro confronto. {manager_name} tem insistido no vestiário sobre a importância de manter o equilíbrio emocional e transformar a força da arquibancada em gols."""
        quote = f"\"Mata-mata contra argentino se decide nos detalhes e na concentração máxima nos 180 minutos.\" — {manager_name}"
        chat_msg = f"Perfeito, professor {manager_name}! Estruturei a matéria de capa analisando minuciosamente o confronto das Quartas de Final da Libertadores diante do Racing Club. Destaquei o moral elevado do grupo, os perigos do rival argentino e a importância de fazer valer o mando de campo!"
        tweet = f"Duelo de gigantes à vista! O {team_name} de {manager_name} já projeta a batalha contra o Racing nas Quartas da Libertadores. Quem passa? Deixe seu palpite! ⚔️⚽ #{team_name} #Racing"

    elif is_copa_quartas:
        headline = f"BATALHA NACIONAL: {team_name.upper()} ENCARA O GRÊMIO PELAS QUARTAS DA COPA DO BRASIL"
        subheadline = f"Embalado pelo agregado de 5 a 2 sobre o Criciúma, time de {manager_name} projeta choque de 180 minutos contra o Tricolor Gaúcho."
        category = "Copa do Brasil"
        outlet = "Siga La Pelota • Copa do Brasil"
        body = f"""A Copa do Brasil 2030 entra em sua fase mais nobre e coloca frente a frente dois projetos consolidados: o aguerrido {team_name} e o copeiro Grêmio.

Sob a liderança de {manager_name}, a equipe suburbana mantém a intensidade alta e o faro de gol afiado. Nos bastidores, a ordem é manter a cabeça no lugar para fazer história e alcançar as semifinais do torneio mais milionário do país.

O confronto promete esquentar os gramados nacionais, com o {team_name} pronto para provar mais uma vez que tem calibre de sobra para superar os maiores gigantes do Brasil."""
        quote = f"\"A Copa do Brasil não perdoa desatenção. Vamos com tudo para buscar essa classificação inédita.\" — {manager_name}"
        chat_msg = f"Entendido, professor! Foquei totalmente no choque decisivo das Quartas de Final da Copa do Brasil contra o Grêmio, valorizando o momento do elenco e a caminhada rumo à semifinal."
        tweet = f"Mata-mata pegando fogo! O {team_name} de {manager_name} mede forças com o Grêmio nas Quartas da Copa do Brasil! Quem leva? 🇧🇷🔥 #{team_name} #CopaDoBrasil"

    elif is_libertadores_oitavas:
        headline = f"BAILE HISTÓRICO: {team_name.upper()} ATROPELA O INTER POR 4 A 0 E AVANÇA ÀS QUARTAS DA LIBERTADORES!"
        subheadline = f"Sob a batuta de {manager_name}, equipe carioca impõe ritmo avassalador, anula o adversário no Beira-Rio e agora desafia o Racing Club por vaga na semifinal continental."
        category = "CONMEBOL Libertadores"
        outlet = "Siga La Pelota • Especial Libertadores"
        body = f"""Em uma noite que entrará para as páginas douradas do futebol sul-americano, o {team_name} deu uma verdadeira aula de maturidade tática e intensidade competitiva ao despachar o Internacional com um agregado sonoro de 4 a 0 nas Oitavas de Final da CONMEBOL Libertadores 2030.

Mesmo diante da pressão tradicional de um mata-mata continental, o time comandado por {manager_name} manteve as linhas compactas, sufocou a saída de bola colorada e transformou cada transição rápida em veneno puro. A vitória por 2 a 0 na ida já dava uma vantagem confortável, mas a postura no jogo de volta confirmou que este time não joga pelo regulamento: joga para ser protagonista.

Com o estádio em festa e a torcida eufórica, o {team_name} agora se prepara para encarar o tradicional Racing Club nas Quartas de Final. Para os analistas, o desempenho do clube carioca consolida o trabalho de longo prazo de {manager_name}, transformando o time em um dos mais respeitados e temidos da América do Sul na temporada."""
        quote = f"\"Nós não viemos apenas para participar da Libertadores; viemos para competir de igual para igual contra qualquer gigante do continente.\" — {manager_name}"
        chat_msg = f"Fala, professor {manager_name}! Excelente pauta. Escrevi uma matéria de capa completa com tom épico destacando a goleada agregada de 4 a 0 sobre o Internacional e o impacto disso para o confronto das Quartas contra o Racing. Dá uma olhada no rascunho abaixo. Se quiser que eu dê mais destaque para algum jogador específico ou mude o tom, é só me falar!"
        tweet = f"HISTÓRICO! O {team_name} atropela o Internacional por 4x0 no agregado e carimba vaga nas Quartas da Libertadores! Que trabalho absurdo do professor {manager_name}! 🏆🔥 #{team_name} #Libertadores"

    elif is_copa_oitavas:
        headline = f"{team_name.upper()} BRILHA NA COPA DO BRASIL: 5 A 2 NO CRICIÚMA E VAGA GARANTIDA NAS QUARTAS CONTRA O GRÊMIO!"
        subheadline = f"Com futebol envolvente e pontaria afiada, equipe de {manager_name} avança no torneio nacional mais milionário do país."
        category = "Copa do Brasil"
        outlet = "Siga La Pelota • Copa do Brasil"
        body = f"""O {team_name} segue mostrando sua força em todas as frentes de 2030. Pela Copa do Brasil, o time de {manager_name} garantiu a classificação para as Quartas de Final com um placar agregado contundente de 5 a 2 sobre o Criciúma.

Após um empate duro por 2 a 2 fora de casa na partida de ida, o Tricolor sobrou na partida de volta, aplicando um categórico 3 a 0 com futebol rápido e envolvente. Agora, o próximo obstáculo no caminho do título é o tradicional Grêmio de Porto Alegre.

Com premiações milionárias em jogo e a ambição de erguer a taça nacional, {manager_name} consolida um elenco cascudo e decisivo nas Copas."""
        quote = f"\"A Copa do Brasil não perdoa oscilações. Fomos letais quando tivemos as oportunidades e merecemos a vaga.\" — {manager_name}"
        chat_msg = f"Entendido, professor! Destaquei a classificação contundente por 5 a 2 sobre o Criciúma na Copa do Brasil e projetei o duelo das Quartas de Final diante do Grêmio."
        tweet = f"Classificação carimbada! O {team_name} fez 5x2 no agregado sobre o Criciúma e agora pega o Grêmio nas Quartas da Copa do Brasil! Vamo que vamo! 🇧🇷🔥 #{team_name} #CopaDoBrasil"

    elif is_reforcos_diretoria:
        headline = f"ALERTA NOS BASTIDORES: {manager_name.upper()} COBRA REFORÇOS DA DIRETORIA PARA SUSTENTAR RITMO DO {team_name.upper()}"
        subheadline = f"Com maratona decisiva de jogos em 2030, treinador exige peças pontuais para não comprometer ambições no Brasileirão e nas copas."
        category = "Bastidores & Mercado"
        outlet = "Siga La Pelota • Exclusivo"
        body = f"""O momento esportivo do {team_name} dentro de campo é expressivo, mas nos corredores do clube o clima é de máxima exigência. O técnico {manager_name} deixou clara a necessidade urgente de investimentos no elenco.

Segundo apuração, a comissão técnica identificou setores carentes e solicitou à diretoria movimentações ágeis no mercado da bola para não estourar fisicamente os titulares.

A expectativa agora recai sobre a cúpula de futebol do {team_name}. Para continuar sonhando alto na temporada 2030, a chegada de reforços é tratada como questão prioritária."""
        quote = f"\"O calendário exige intensidade e não podemos nos acomodar. Precisamos qualificar o grupo para suportar essa maratona.\" — {manager_name}"
        chat_msg = f"Pauta forte, professor! Escrevi uma matéria de bastidores destacando sua cobrança por reforços à diretoria, contextualizando com a maratona física e os grandes objetivos da temporada."
        tweet = f"Cobrança no vestiário! {manager_name} pede reforços à diretoria do {team_name} para sustentar o ritmo forte no ano. Concorda, torcedor? 💼📋 #{team_name} #MercadoDaBola"

    elif is_libertadores_geral:
        headline = f"FOCO NA AMÉRICA: {team_name.upper()} ACELERA PREPARAÇÃO PARA AS QUARTAS DE FINAL DA LIBERTADORES"
        subheadline = f"Sob o comando de {manager_name}, equipe carioca vive momento mágico no torneio mais cobiçado do continente e mira a semifinal."
        category = "CONMEBOL Libertadores"
        outlet = "Siga La Pelota • Libertadores"
        body = f"""A torcida do {team_name} respira a atmosfera única da CONMEBOL Libertadores 2030. Vivo na briga pelo título mais importante de sua história, o time de {manager_name} encara as Quartas de Final contra o Racing com foco total.

A comissão técnica carioca trabalha a parte tática e mental do elenco, sabendo que duelos eliminatórios sul-americanos são decididos na concentração e na imposição do ritmo de jogo.

Com o estádio prometendo pulsar nos 90 minutos decisivos, o {team_name} quer continuar fazendo história entre os grandes gigantes do continente."""
        quote = f"\"Chegamos até aqui com muito mérito e agora é jogar com o coração e com a cabeça no lugar.\" — {manager_name}"
        chat_msg = f"Perfeito, professor! Projetei a caminhada e a preparação do {team_name} rumo às Quartas de Final da Libertadores, ressaltando o foco e a união do grupo!"
        tweet = f"Rumo à semifinal! O {team_name} de {manager_name} acelera a preparação para as Quartas da Libertadores! A Glória Eterna é logo ali! 🏆✨ #{team_name} #Libertadores"

    else:
        headline = f"MOMENTO HISTÓRICO: {team_name.upper()} ENCANTA O BRASIL COM FUTEBOL DE ALTO NÍVEL EM 2030"
        subheadline = f"Vivo em três frentes decisivas — Libertadores, Copa do Brasil e Brasileirão —, time de {manager_name} vira referência tática e enche a torcida de orgulho."
        category = "Temporada 2030"
        outlet = f"Siga La Pelota • Análise Especial por {journalist}"
        body = f"""Poucos projetos no futebol brasileiro recente são tão consistentes e impressionantes quanto o do {team_name} sob o comando de {manager_name}.

Em plena temporada de 2030, a equipe carioca desmente qualquer prognóstico pessimista e se consolida no topo: classificada para as Quartas de Final da CONMEBOL Libertadores (após um 4x0 no Inter), nas Quartas da Copa do Brasil e mantendo regularidade impecável nos pontos corridos da Série A.

O segredo está na solidez coletiva, na intensidade de marcação e na liberdade criativa dada aos homens de frente. A torcida vive uma lua de mel inesquecível e sonha acordada com novas taças no armário."""
        quote = f"\"O trabalho diário e a entrega de cada jogador são o combustível que sustenta este momento iluminado.\" — {manager_name}"
        chat_msg = f"Olá, professor {manager_name}! Preparei uma matéria editorial completa analisando o momento mágico do {team_name} em 2030, ressaltando a presença nas Quartas da Libertadores, na Copa do Brasil e a grande fase no Brasileirão. Veja a matéria abaixo! Pode me pedir para focar em algum ponto específico ou ajustar o que quiser."
        tweet = f"Temporada mágica do {team_name}! Vivo nas Quartas da Libertadores, nas Quartas da Copa do Brasil e no topo do Brasileirão. O trabalho de {manager_name} é impecável! 👏🏼🏆 #{team_name} #Futebol"

    return {
        "status": "success",
        "source": "local_ai",
        "text": chat_msg,
        "chat_reply": chat_msg,
        "article": {
            "headline": headline,
            "subheadline": subheadline,
            "lead": subheadline,
            "kicker": category,
            "outlet": outlet,
            "author": journalist,
            "journalist": journalist,
            "category": category,
            "body": body,
            "quote": quote,
            "tags": [f"#{team_name}", f"#{category.replace(' ', '')}", "#Futebol2030"]
        },
        "newspaper": {
            "headline": headline,
            "subheadline": subheadline,
            "lead": subheadline,
            "kicker": category,
            "outlet": outlet,
            "journalist": journalist,
            "author": journalist,
            "category": category,
            "body": body,
            "quote": quote,
            "caption": f"{team_name} em grande momento • Temporada {active_season}",
            "standings_snippet": ctx.get("standings", [])[:5],
            "next_fixture": ctx.get("upcoming_fixtures", [None])[0] if ctx.get("upcoming_fixtures") else None
        },
        "post": {
            "author": journalist,
            "content": tweet,
            "headline": headline,
            "newspaper": {
                "headline": headline,
                "subheadline": subheadline,
                "journalist": journalist,
                "body": body,
                "quote": quote
            }
        },
        "tweets": [
            {"author": "Craque Neto", "handle": "@10neto", "text": f"Dá gosto de ver esse time do {team_name}! Tem que aplaudir de pé o que o treinador tá fazendo, garotinho!"},
            {"author": "Casimiro", "handle": "@casimiro", "text": "Meteu essa?! Que coisa bizarra de boa, meu padrinho! O homem tá amassando tudo na temporada!"},
            {"author": f"Torcida Fiel do {team_name}", "handle": "@torcida_tricolor", "text": "ORGULHO DEMAIS! Que momento histórico estamos vivendo! Rumo à Glória Eterna! 🇭🇺🏆"}
        ],
        "social_feed": {
            "main_tweet": tweet,
            "author_name": journalist,
            "author_handle": f"@{journalist.lower().replace(' ', '_').replace('!', '').replace('(', '').replace(')', '')}",
            "comments": [
                {"author": "Craque Neto", "handle": "@10neto", "text": f"Dá gosto de ver esse time do {team_name}! Tem que aplaudir de pé o que o treinador tá fazendo, garotinho!"},
                {"author": "Casimiro", "handle": "@casimiro", "text": "Meteu essa?! Que coisa bizarra de boa, meu padrinho! O homem tá amassando tudo na temporada!"},
                {"author": f"Torcida Fiel do {team_name}", "handle": "@torcida_tricolor", "text": "ORGULHO DEMAIS! Que momento histórico estamos vivendo! Rumo à Glória Eterna! 🇭🇺🏆"}
            ]
        }
    }

