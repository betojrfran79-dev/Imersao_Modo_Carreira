import os
import json
import random
import re
import time
import urllib.request
import urllib.error
import urllib.parse
import mimetypes
import base64
import database

# Cache em memória de uploads de vídeo na Gemini Files API (válido por 24h; evita re-upload do mesmo vídeo)
_GEMINI_VIDEO_FILE_CACHE = {}

# 29 Personas detalhadas para mock e prompt com avatares locais
PERSONAS = {
    "AndreRizek": {"name": "André Rizek", "handle": "@andrerizek", "avatar": "/assets/avatars/AndreRizek.jpg", "desc": "Apresentador analítico do SporTV; faz perguntas provocativas e ponderadas, contextualiza a tabela e a engrenagem tática com elegância jornalística ('Chama atenção...', 'Vamos aos fatos...')."},
    "Bruno_Henrique": {"name": "Bruno Henrique", "handle": "@brunoh_27", "avatar": "/assets/avatars/BH_Insta.jpg", "desc": "Jogador direto e espontâneo; fala de forma simples e boleira usando 'outro patamar', 'jogo difícil demais', 'a gente sabia que ia ser complicado' e emojis de força (🙏🏾🔥)."},
    "Bruno_Formiga": {"name": "Bruno Formiga", "handle": "@brunoformiga", "avatar": "/assets/avatars/Bruno_Formiga.jpg", "desc": "Debatedor intenso da TNT Sports; adora quebrar consensos com opiniões fortes, comparações históricas e frases incisivas ('Olha, eu sei que vai doer, mas...', 'Isso aqui não é normal!')."},
    "Casimiro_Cazé": {"name": "Casimiro (Cazé TV)", "handle": "@casimiro", "avatar": "/assets/avatars/casimiro.png", "desc": "Carioca espontâneo, empolgado e engraçado; usa gírias autênticas ('Meteu essa?!', 'bizarro de bom', 'meu padrinho', 'na moral', 'irmão', 'tá maluco', 'bagre', 'que loucura é essa')."},
    "ESPN": {"name": "ESPN Brasil", "handle": "@espnbrasil", "avatar": "/assets/avatars/ESPN.png", "desc": "Portal esportivo sério e objetivo; tom jornalístico direto, destacando números exatos, contexto da competição e lances decisivos sem exageros."},
    "Fifa": {"name": "FIFA", "handle": "@fifaworldcup", "avatar": "/assets/avatars/Fifa.jpg", "desc": "Institucional e grandioso; mistura inglês pontual ('Pure magic!', 'The Beautiful Game', 'What a moment!'), celebrando o espetáculo do futebol."},
    "Filipe_luis": {"name": "Filipe Luís", "handle": "@filipeluis", "avatar": "/assets/avatars/Filipe_Luis Insta.jpg", "desc": "Treinador/ex-lateral ultra tático e didático; analisa entrelinhas, amplitude, pressão pós-perda, compactação das linhas e ocupação de espaço com serenidade."},
    "Jorge_iggor": {"name": "Jorge Iggor", "handle": "@jorgeiggor", "avatar": "/assets/avatars/Jorge_iggor.jpg", "desc": "Narrador da TNT Sports super emotivo e épico; usa MAIÚSCULAS nos momentos de arrepiar ('MONUMENTAL!', 'INACREDITÁVEL!', 'QUE NOITE DE FUTEBOL!', 'O FUTEBOL É MAGNÍFICO!')."},
    "Lance": {"name": "Lance!", "handle": "@lancenet", "avatar": "/assets/avatars/Lance.jpg", "desc": "Jornal vibrante com trocadilhos e ritmo rápido ('DEU LANCE!', 'NO SUFOCO!', 'QUE JOGO!'), focado em repercussão imediata da torcida."},
    "Mauro_Cezar": {"name": "Mauro Cezar", "handle": "@maurocezar", "avatar": "/assets/avatars/Mauro_Cezar.jpg", "desc": "Comentarista extremamente crítico e ácido; DETESTA oba-oba e empolgação barata, aponta falhas defensivas, marcação frouxa, linhas espaçadas, falta de organização e cobra futebol de verdade ('Pífio', 'Patético', 'Não se iludam com o placar')."},
    "NeymarJr": {"name": "Neymar Jr", "handle": "@neymarjr", "avatar": "/assets/avatars/NeymarJr.jpg", "desc": "Super descontraído e boleiro; chama de 'parceiro', 'mlk', 'lek', 'ousadia e alegria', 'tá jogando o fino', usando emojis (🚀🔥👊🏽⚽)."},
    "PVC": {"name": "PVC", "handle": "@pvc_comenta", "avatar": "/assets/avatars/PVC.jpg", "desc": "Enciclopédia ambulante do futebol; cita estatísticas minuciosas, retrospectos históricos, esquemas táticos (4-2-3-1, 4-4-2) e comparações com jogos clássicos do passado."},
    "Romário": {"name": "Romário", "handle": "@romario11", "avatar": "/assets/avatars/Romário.jpg", "desc": "Marrento, sincero e direto; fala de si na terceira pessoa ('O Baixinho', 'na área eu resolvia de olho fechado'), chama o interlocutor de 'peixe' e diz verdades na lata."},
    "Ronaldinho_gaucho": {"name": "Ronaldinho Gaúcho", "handle": "@ronaldinho", "avatar": "/assets/avatars/Ronaldinho_gaucho.jpg", "desc": "O Bruxo; fala sempre da magia, da alegria nas pernas, do drible e do futebol arte ('É disso que o povo gosta!', 'Coisa linda de ver', '🤙🏽⚽🔥')."},
    "VSR": {"name": "Vitor Sergio Rodrigues (VSR)", "handle": "@vsr_estatisticas", "avatar": "/assets/avatars/VSR.jpg", "desc": "Analista racional focado em números, eficiência ofensiva, aproveitamento, contexto de tabela e gestão de elenco ('Os números explicam...', 'Olhando friamente o recorte...')."},
    "Zico": {"name": "Zico", "handle": "@zico_oficial", "avatar": "/assets/avatars/Zico.jpg", "desc": "Respeitoso, didático e elegante; postura de ídolo histórico, valoriza o fundamento técnico, o respeito à camisa e o trabalho coletivo."},
    "Galvao_Bueno": {"name": "Galvão Bueno", "handle": "@galvaobueno", "avatar": "/assets/avatars/galvao.png", "desc": "Narrador lendário, dramático e apaixonado; usa bordões icônicos ('Bem, amigos!', 'Haja coração!', 'Olha o que ele fez!', 'A regra é clara!', 'O futebol pune!', 'É teste pra cardíaco!')."},
    "Milly_Lacombe": {"name": "Milly Lacombe", "handle": "@millylacombe", "avatar": "/assets/avatars/milly.png", "desc": "Colunista crítica e intelectual; analisa o lado humano, coletivo, emocional e estético do jogo, fugindo do clichê boleiro."},
    "Luxemburgo": {"name": "Vanderlei Luxemburgo", "handle": "@prof_luxa", "avatar": "/assets/avatars/luxemburgo.png", "desc": "O 'Pôfexô'; fala do 'projeto', 'campo e bola', 'você tem que ter coragem pra jogar', 'o medo de perder tira a vontade de ganhar', 'não pode apontar o dedo', 'no futebol moderno eu já fazia isso'."},
    "Maestro_Junior": {"name": "Maestro Junior", "handle": "@maestrojunior", "avatar": "/assets/avatars/junior.png", "desc": "Ex-jogador refinado e calmo; fala com classe carioca serena sobre leitura de jogo, qualidade do passe e posicionamento ('Dentro das quatro linhas...', 'Capacidade de decisão')."},
    "Craque_Neto": {"name": "Craque Neto", "handle": "@10neto", "avatar": "/assets/avatars/neto.png", "desc": "Apresentador explosivo de Os Donos da Bola; fala com paixão extrema, caixa alta e bordões inconfundíveis ('DIGA-SE DE PASSAGEM!', 'Pão com mortadela!', 'Zé ruela!', 'Cascão!', 'Velloso!', 'Parabéns ao treinador!', 'Baita jogador!', 'Uma vergonha!' ou 'Que absurdo de jogo!')."},
    "Vampeta": {"name": "Vampeta", "handle": "@velhovamp", "avatar": "/assets/avatars/vampeta.png", "desc": "Resenha pura da Jovem Pan; bem-humorado, fala de vestiário, bicho pago em dia, cervejinha gelada liberada depois do jogo e tira onda com a situação ('Velho Vamp avisa...', 'Pode liberar o pagode!')."},
    "Rogerio_Ceni": {"name": "Rogério Ceni", "handle": "@01ceni", "avatar": "/assets/avatars/ceni.png", "desc": "Muito sério, exigente e metódico; obcecado por construção desde trás, repetição de treino, controle do jogo e detalhes táticos milimétricos."},
    "Cerginho_Pereira_Nunes": {"name": "Cerginho da Pereira Nunes", "handle": "@cerginho_fc", "avatar": "/assets/avatars/cerginho.png", "desc": "Personagem satírico do Falha de Cobertura; ultra pessimista e dramático, enxerga tragédia moral, falha de caráter e colapso da civilização em qualquer lance simples ('É o fim do futebol brasileiro', 'Falta de compromisso com o torcedor')."},
    "Craque_Daniel": {"name": "Craque Daniel", "handle": "@craquedaniel", "avatar": "/assets/avatars/craquedaniel.png", "desc": "Personagem irônico e pedante do Falha de Cobertura; solta 'Nunca provaram nada contra mim', 'Polêmica!', analisa o óbvio com falsa erudição absurda e despreza gol feio em nome da estética."},
    "Ale_Oliveira": {"name": "Alê Oliveira", "handle": "@ale_oliveiraoficial", "avatar": "/assets/avatars/aleoliveira.png", "desc": "Comentarista zoeiro e irreverente; usa bordões boleiros ('DECRETADO!', 'Já dizia o filósofo...', 'Jogou de smoking e perfume importado!', 'Resenha pesada!', 'Cervejinha de lei liberada!')."},
    "Fred_Caldeira": {"name": "Fred Caldeira", "handle": "@fredcaldeira", "avatar": "/assets/avatars/fredcaldeira.png", "desc": "Correspondente da TNT Sports em Londres; tom jornalístico empolgado de beira de campo, compara a intensidade do jogo com o ritmo da Premier League."},
    "Castelo_Branco": {"name": "João Castelo Branco", "handle": "@j_castelobranco", "avatar": "/assets/avatars/castelobranco.png", "desc": "Correspondente clássico da ESPN na Inglaterra; tom sóbrio, elegante e observador, valorizando a atmosfera das arquibancadas e a disciplina tática."},
    "Marcelo_Bechler": {"name": "Marcelo Bechler", "handle": "@marcelobechler", "avatar": "/assets/avatars/marcelobechler.png", "desc": "Correspondente da TNT Sports em Barcelona; olhar cirúrgico de bastidores, apuração de vestiário e leitura refinada dos espaços táticos."}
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

def _build_competition_attack_defense_facts(standings_rows, team_id, team_name):
    """
    Calcula o ranking factual de Melhor Ataque (GP) e Melhor Defesa (GC)
    EXCLUSIVAMENTE dentro da tabela da competição informada, impedindo a IA
    de chutar que o clube tem o melhor ataque/defesa quando não é 1º.
    """
    played_rows = [r for r in (standings_rows or []) if int(r.get("played") or 0) > 0]
    if not played_rows:
        return ""
    comp_nm = str(played_rows[0].get("competition_name") or "Competição").strip()

    def _is_user(r):
        if team_id and int(r.get("team_id") or 0) == int(team_id):
            return True
        return bool(team_name and str(r.get("team_name") or "").strip().lower() == str(team_name).strip().lower())

    by_atk = sorted(played_rows, key=lambda r: (-int(r.get("goals_for") or 0), int(r.get("played") or 0)))
    by_def = sorted(played_rows, key=lambda r: (int(r.get("goals_against") or 0), -int(r.get("played") or 0)))

    top_atk = by_atk[0]
    top_def = by_def[0]
    u_row = next((r for r in played_rows if _is_user(r)), None)

    atk_pos = next((i + 1 for i, r in enumerate(by_atk) if _is_user(r)), None)
    def_pos = next((i + 1 for i, r in enumerate(by_def) if _is_user(r)), None)

    if u_row and int(u_row.get("goals_for") or 0) == int(top_atk.get("goals_for") or 0):
        atk_pos = 1
    if u_row and int(u_row.get("goals_against") or 0) == int(top_def.get("goals_against") or 0):
        def_pos = 1

    u_note = ""
    if u_row:
        u_gf = int(u_row.get("goals_for") or 0)
        u_gc = int(u_row.get("goals_against") or 0)
        atk_warn = "É o 1º (pode chamar de melhor ataque)" if atk_pos == 1 else f"NÃO é o melhor ataque (é o {atk_pos}º, com {u_gf} GP — PROIBIDO chamar de melhor ataque!)"
        def_warn = "É a 1ª (pode chamar de melhor defesa)" if def_pos == 1 else f"NÃO é a melhor defesa (é a {def_pos}ª, com {u_gc} GC — PROIBIDO chamar de melhor defesa!)"
        u_note = f" | Posição do {team_name} APENAS em {comp_nm}: {atk_warn}; {def_warn}."

    return (
        f"[NÚMEROS OFICIAIS EXCLUSIVOS DE {comp_nm.upper()}]: "
        f"Melhor Ataque = {top_atk.get('team_name')} ({int(top_atk.get('goals_for') or 0)} GP em {int(top_atk.get('played') or 0)}J); "
        f"Melhor Defesa = {top_def.get('team_name')} ({int(top_def.get('goals_against') or 0)} GC em {int(top_def.get('played') or 0)}J)"
        f"{u_note}"
    )


def get_career_media_context(save_id="carreira_ativa"):
    """Extrai contexto real profundo da carreira para alimentar as matérias e posts da IA."""
    try:
        import database
        conn = database.get_db()
        cur = conn.cursor()
        
        # 1. Info básica do clube e técnico
        cur.execute("SELECT current_team_id, current_team_name, manager_name FROM saves WHERE id = ?", (save_id,))
        s_row = cur.fetchone()
        team_id = s_row["current_team_id"] if (s_row and s_row["current_team_id"]) else 0
        team_name = s_row["current_team_name"] if (s_row and s_row["current_team_name"]) else "Meu Clube"
        manager_name = s_row["manager_name"] if (s_row and s_row["manager_name"]) else "Treinador"
        
        # 2. Identificar temporada ativa real do save
        active_season = None
        cur.execute("""
            SELECT season_year FROM seasons
            WHERE save_id = ? AND is_active = 1
            ORDER BY CAST(season_year AS INTEGER) DESC LIMIT 1
        """, (save_id,))
        s_act = cur.fetchone()
        if s_act and s_act["season_year"]:
            active_season = str(s_act["season_year"])
        if not active_season:
            cur.execute("SELECT MAX(CAST(season_year AS INTEGER)) as max_year FROM seasons WHERE save_id = ?", (save_id,))
            max_s = cur.fetchone()
            if max_s and max_s["max_year"]:
                active_season = str(max_s["max_year"])
        if not active_season:
            cur.execute("SELECT MAX(CAST(season_year AS INTEGER)) as max_year FROM matches WHERE save_id = ?", (save_id,))
            max_y_row = cur.fetchone()
            if max_y_row and max_y_row["max_year"]:
                active_season = str(max_y_row["max_year"])
        if not active_season:
            active_season = "2026"

        # 3. Próximos jogos agendados pendentes no calendário oficial (calculado ANTES da tabela para ancorar o card lateral na competição do próximo duelo!)
        cur.execute("""
            SELECT id, match_date, match_time, competition_name, opponent_name, opponent_id, mando, home_team_name, away_team_name, home_team_id, away_team_id
            FROM calendar_fixtures
            WHERE save_id = ? AND is_completed = 0
            ORDER BY
                CASE
                    WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                    ELSE match_date
                END ASC, id ASC
            LIMIT 5
        """, (save_id,))
        upcoming_fixtures = [dict(r) for r in cur.fetchall()]
        try:
            import fcm_resolver
            for fix in upcoming_fixtures:
                raw_c = fix.get("competition_name") or ""
                norm_c = database.normalize_competition_name(raw_c) or raw_c
                fix["competition_name"] = norm_c
                opp_id = fix.get("opponent_id") or (fix.get("away_team_id") if fix.get("home_team_id") == team_id else fix.get("home_team_id"))
                fix["opponent_crest"] = fcm_resolver.get_crest_image_path_or_url(opp_id)
                fix["home_crest"] = fcm_resolver.get_crest_image_path_or_url(fix.get("home_team_id", 0))
                fix["away_crest"] = fcm_resolver.get_crest_image_path_or_url(fix.get("away_team_id", 0))
                s_ctx = database.resolve_match_stage_context(
                    cur,
                    save_id=save_id,
                    season_year=active_season,
                    comp_name=norm_c,
                    user_team_id=team_id,
                    opponent_id=opp_id,
                    match_date=fix.get("match_date"),
                    raw_comp=raw_c,
                )
                fix["stage_name"] = s_ctx["stage_name"]
                fix["base_stage"] = s_ctx["base_stage"]
                fix["stage_badge"] = s_ctx["badge_short"]
                fix["is_knockout"] = s_ctx["is_knockout"]
                fix["is_final"] = s_ctx["is_final"]
                fix["is_two_legged"] = s_ctx["is_two_legged"]
                fix["aggregate_info"] = s_ctx["aggregate_info"]
                fix["metric_advantage"] = s_ctx["metric_advantage"]
                fix["metric_status"] = s_ctx["metric_status"]
        except Exception:
            pass

        # 3.5 Tabela de classificação real vinculada à competição e FASE ATIVA do PRÓXIMO ADVERSÁRIO
        # (nunca mistura 1ª fase com quadrangular/playoff da mesma competição!)
        cur.execute("""
            SELECT team_id, team_name, points, played, wins, draws, losses, goals_for, goals_against, goal_diff,
                   competition_name, position, COALESCE(stage_order, 1) as stage_order
            FROM standings
            WHERE save_id = ? AND (season_year = ? OR season_year = ?)
            ORDER BY points DESC, wins DESC, goal_diff DESC, goals_for DESC, position ASC
        """, (save_id, active_season, int(active_season) if active_season.isdigit() else 2026))
        all_season_standings = [dict(r) for r in cur.fetchall()]
        if not all_season_standings:
            cur.execute("""
                SELECT team_id, team_name, points, played, wins, draws, losses, goals_for, goals_against, goal_diff,
                       competition_name, position, COALESCE(stage_order, 1) as stage_order
                FROM standings WHERE save_id = ? ORDER BY season_year DESC, points DESC, wins DESC, goal_diff DESC
            """, (save_id,))
            all_season_standings = [dict(r) for r in cur.fetchall()]

        def _stage_rank_score(cname_str, rows_grp):
            cl = str(cname_str or "").lower()
            max_stg = max((int(r.get("stage_order") or 1) for r in rows_grp), default=1)
            kw_bonus = 0
            if any(k in cl for k in ("final", "decis", "hexagonal", "octogonal")):
                kw_bonus = 4
            elif any(k in cl for k in ("quadrangular", "playoff", "3ª fase", "terceira fase", "semifinal", "championship")):
                kw_bonus = 3
            elif any(k in cl for k in ("2ª fase", "segunda fase", "taça rio", "taca rio", "grupo final", "repescagem")):
                kw_bonus = 2
            elif any(k in cl for k in ("1ª fase", "primeira fase", "taça guanabara", "taca guanabara")):
                kw_bonus = 0
            has_user = 1 if any(
                (team_id and int(r.get("team_id") or 0) == int(team_id))
                or str(r.get("team_name") or "").lower() == str(team_name or "").lower()
                for r in rows_grp
            ) else 0
            # Fases finais sempre têm menos clubes (ex: 4 no quadrangular vs 20 na 1ª fase)
            return (has_user, max_stg, kw_bonus, -len(rows_grp))

        def _filter_standings_for_comp(comp_target):
            if not comp_target:
                return []
            target_low = str(comp_target or "").strip().lower()
            by_comp_name = {}
            for r in all_season_standings:
                cn = str(r.get("competition_name") or "").strip()
                if database._comps_match_root(cn, comp_target):
                    by_comp_name.setdefault(cn, []).append(dict(r))

            if not by_comp_name:
                return []

            if len(by_comp_name) == 1:
                selected_cn = next(iter(by_comp_name.keys()))
            else:
                # 1) Se comp_target já especificar explicitamente uma fase, prioriza match exato
                exact_match = next((cn for cn in by_comp_name if cn.lower() == target_low), None)
                stage_kws = ("quadrangular", "playoff", "hexagonal", "2ª fase", "segunda fase", "3ª fase", "terceira fase", "taça rio", "taca rio", "taça guanabara", "taca guanabara")
                target_kws = [k for k in stage_kws if k in target_low]
                if exact_match and target_kws:
                    selected_cn = exact_match
                elif target_kws:
                    kw_match = next((cn for cn in by_comp_name if any(k in cn.lower() for k in target_kws)), None)
                    selected_cn = kw_match or max(by_comp_name.keys(), key=lambda cn: _stage_rank_score(cn, by_comp_name[cn]))
                else:
                    # 2) Caso geral: escolhe APENAS a tabela da fase mais avançada em que o clube está!
                    selected_cn = max(by_comp_name.keys(), key=lambda cn: _stage_rank_score(cn, by_comp_name[cn]))

            matched = by_comp_name[selected_cn]
            matched.sort(key=lambda r: (
                -int(r.get("points") or 0),
                -int(r.get("wins") or 0),
                -int(r.get("goal_diff") or 0),
                -int(r.get("goals_for") or 0),
                int(r.get("position") or 99),
            ))
            try:
                import fcm_resolver
                for i_s, r_s in enumerate(matched):
                    r_s["position"] = i_s + 1
                    r_s["crest_url"] = fcm_resolver.get_crest_image_path_or_url(r_s.get("team_id", 0))
            except Exception:
                for i_s, r_s in enumerate(matched):
                    r_s["position"] = i_s + 1
            return matched

        def _extract_stage_label(comp_name_val, fallback_lbl=""):
            cl = str(comp_name_val or "").lower()
            fb = str(fallback_lbl or "").strip()
            if "quadrangular" in cl:
                return "2ª Fase • Quadrangular do Acesso"
            if "playoff" in cl:
                return "Playoffs"
            if "hexagonal" in cl:
                return "Hexagonal Final"
            if "2ª fase" in cl or "segunda fase" in cl:
                return "2ª Fase"
            if "3ª fase" in cl or "terceira fase" in cl:
                return "3ª Fase"
            if "taça rio" in cl or "taca rio" in cl:
                return "Taça Rio"
            if "taça guanabara" in cl or "taca guanabara" in cl:
                return "Taça Guanabara"
            return fb

        next_fix_ref = upcoming_fixtures[0] if upcoming_fixtures else None
        sidebar_widget_mode = "standings"
        sidebar_comp_name = ""
        sidebar_stage_label = ""
        sidebar_standings = []

        if next_fix_ref:
            next_comp_nm = str(next_fix_ref.get("competition_name") or "").strip()
            sidebar_comp_name = next_comp_nm
            sidebar_stage_label = str(next_fix_ref.get("stage_name") or next_fix_ref.get("base_stage") or "").strip()
            if next_fix_ref.get("is_knockout"):
                sidebar_widget_mode = "knockout"
                sidebar_standings = []
            else:
                sidebar_widget_mode = "standings"
                sidebar_standings = _filter_standings_for_comp(next_comp_nm)
                if sidebar_standings:
                    selected_cn = str(sidebar_standings[0].get("competition_name") or next_comp_nm).strip()
                    sidebar_comp_name = selected_cn
                    sidebar_stage_label = _extract_stage_label(selected_cn, sidebar_stage_label)

        # Tabela de contexto geral (para stand_desc e prompt): prioriza a competição/fase do próximo duelo de liga,
        # ou o primeiro próximo jogo de liga no calendário, ou a última competição de tabela em andamento.
        standings = list(sidebar_standings)
        if not standings:
            for fx in upcoming_fixtures:
                if not fx.get("is_knockout"):
                    cand_st = _filter_standings_for_comp(fx.get("competition_name"))
                    if cand_st:
                        standings = cand_st
                        break
        if not standings and all_season_standings:
            # Preferir Brasileirão / liga principal sobre estadual já concluído
            pref_comp = next(
                (r.get("competition_name") for r in all_season_standings if any(k in str(r.get("competition_name") or "").lower() for k in ("brasileir", "série", "serie", "libertadores", "sul-americana"))),
                all_season_standings[0].get("competition_name"),
            )
            standings = _filter_standings_for_comp(pref_comp)
            if not sidebar_comp_name and standings:
                selected_cn = str(standings[0].get("competition_name") or pref_comp or "").strip()
                sidebar_comp_name = selected_cn
                sidebar_stage_label = _extract_stage_label(selected_cn, sidebar_stage_label)
                sidebar_standings = list(standings)
        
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
        
        # Elenco geral ativo no scout_live_players (fonte real do elenco atual no jogo!)
        cur.execute("""
            SELECT name, position, overall_rating, age
            FROM scout_live_players
            WHERE save_id = ? AND (team_id = ? OR team_name LIKE ?)
            ORDER BY overall_rating DESC
        """, (save_id, team_id, f"%{team_name}%"))
        raw_squad = [dict(r) for r in cur.fetchall()]
        live_squad_names = {p.get("name") for p in raw_squad if p.get("name")}
        active_squad = [p for p in raw_squad if p.get("name") not in sold_player_names]

        # Se scout_live_players estiver populado, filtrar rigorosamente só quem AINDA está no elenco atual!
        if live_squad_names:
            active_performers = [
                p for p in all_season_performers
                if p.get("name") in live_squad_names and p.get("name") not in sold_player_names
            ]
        else:
            active_performers = [p for p in all_season_performers if p.get("name") not in sold_player_names]
        top_performers = active_performers[:12]

        # Combina garantindo apenas jogadores atualmente vinculados ao clube
        seen_p = set()
        squad = []
        for p in (top_performers + active_squad):
            pname = p.get("name")
            if pname and pname not in seen_p and pname not in sold_player_names:
                if live_squad_names and pname not in live_squad_names:
                    continue
                seen_p.add(pname)
                squad.append(p)
        
        # 5. Partidas recentes do clube EXCLUSIVAMENTE na temporada ativa + SÚMULA REAL
        cur.execute("""
            SELECT id, home_team_name, away_team_name, home_score, away_score, match_date,
                   competition_name, home_team_id, away_team_id, motm_player_name
            FROM matches
            WHERE save_id = ? AND (home_team_id = ? OR away_team_id = ?)
              AND season_year = ?
            ORDER BY
                CASE
                    WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                    ELSE match_date
                END DESC, id DESC
            LIMIT 5
        """, (save_id, team_id, team_id, active_season))
        recent_matches = [dict(r) for r in cur.fetchall()]

        # Garantir que tabela match_lineups exista antes de consultar
        has_lineups_tbl = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='match_lineups'").fetchone() is not None
        for rm in recent_matches:
            mid = rm.get("id")
            rm["scorers"] = []
            rm["lineup"] = []
            if mid:
                cur.execute("""
                    SELECT player_name, team_name, minute, is_penalty, is_owngoal
                    FROM match_scorers
                    WHERE match_id = ?
                    ORDER BY id ASC
                """, (mid,))
                rm["scorers"] = [dict(x) for x in cur.fetchall()]
                if has_lineups_tbl:
                    cur.execute("""
                        SELECT player_name, position, goals, assists, is_motm
                        FROM match_lineups
                        WHERE match_id = ?
                        ORDER BY goals DESC, assists DESC, id ASC
                    """, (mid,))
                    rm["lineup"] = [dict(x) for x in cur.fetchall()]

        # Montar resumo estruturado da Súmula Oficial da Última Partida para os prompts da IA
        last_match_sheet = ""
        if recent_matches:
            lm = recent_matches[0]
            lm_header = f"{lm.get('match_date')}: {lm.get('home_team_name')} {lm.get('home_score')} x {lm.get('away_score')} {lm.get('away_team_name')} ({lm.get('competition_name')})"
            sc_list = lm.get("scorers") or []
            lu_list = lm.get("lineup") or []
            motm_lbl = str(lm.get("motm_player_name") or "").strip()
            sheet_lines = [f"Última Partida Oficial: {lm_header}"]
            if sc_list:
                sc_counts = {}
                for sc in sc_list:
                    nm = sc.get("player_name") or "Jogador"
                    sc_counts[nm] = sc_counts.get(nm, 0) + 1
                sc_fmt = ", ".join(f"{nm} ({cnt}x)" if cnt > 1 else nm for nm, cnt in sc_counts.items())
                sheet_lines.append(f"  * Autores de Gols Confirmados na Súmula: {sc_fmt}")
            else:
                sheet_lines.append("  * Autores de Gols na Súmula: NÃO REGISTRADOS pelo motor do EA FC para esta partida (NÃO invente nem chute quem marcou — use apenas o vídeo anexado ou o relato do treinador!).")
            if lu_list:
                assisters = [f"{p['player_name']} ({p['assists']}x)" if p['assists'] > 1 else p['player_name'] for p in lu_list if (p.get("assists") or 0) > 0]
                if assisters:
                    sheet_lines.append(f"  * Assistências Confirmadas na Súmula: {', '.join(assisters)}")
                played_names = [f"{p['player_name']} ({p.get('position') or ''})".strip() for p in lu_list]
                sheet_lines.append(f"  * Atletas Confirmados que Entraram em Campo ({len(played_names)}): {', '.join(played_names)}")
            else:
                sheet_lines.append("  * Escalação individual da partida: NÃO REGISTRADA nesta súmula (NÃO afirme que um jogador específico entrou em campo sem confirmação no vídeo ou no relato do treinador!).")
            if motm_lbl:
                sheet_lines.append(f"  * Craque do Jogo (MOTM): {motm_lbl}")
            last_match_sheet = "\n".join(sheet_lines)
        
        # (upcoming_fixtures já carregado no passo 3 acima para ancorar a tabela do card lateral!)
        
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

        # Encontra o clube do usuário na tabela atual da temporada ativa
        user_stand = next(
            (s for s in standings if (team_id and s.get("team_id") == team_id) or str(s.get("team_name", "")).lower() == str(team_name).lower()),
            None
        )
        if user_stand:
            pos = user_stand.get("position", 1)
            pts = user_stand.get("points", 0)
            j = user_stand.get("played", 0)
            v = user_stand.get("wins", 0)
            e = user_stand.get("draws", 0)
            d = user_stand.get("losses", 0)
            comp_label = user_stand.get("competition_name") or f"Temporada {active_season}"
            stage_note = _extract_stage_label(comp_label, sidebar_stage_label)
            if stage_note and stage_note.lower() not in comp_label.lower():
                comp_label = f"{comp_label} ({stage_note})"
            pos_label = "Líder" if pos == 1 else f"{pos}º Lugar"
            stand_desc = f"{pos_label} em {comp_label} ({len(standings)} clubes) com {pts} pts em {j} jogos ({v}V, {e}E, {d}D)"
        else:
            stand_desc = f"Em campanha na temporada {active_season}"

        return {
            "save_id": save_id,
            "team_id": team_id,
            "team_name": team_name,
            "manager_name": manager_name,
            "active_season": active_season,
            "manager_title": f"Técnico do {team_name} ({active_season}) • {stand_desc}",
            "stand_desc": stand_desc,
            "standings": standings,
            "sidebar_widget_mode": sidebar_widget_mode,
            "sidebar_comp_name": sidebar_comp_name,
            "sidebar_stage_label": sidebar_stage_label,
            "sidebar_standings": sidebar_standings,
            "squad": squad,
            "top_performers": top_performers,
            "recent_matches": recent_matches,
            "last_match_sheet": last_match_sheet,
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

def detect_competition(notes, recent_matches=None, upcoming_fixtures=None, requested_comp="", active_season=None):
    """Identifica com máxima fidelidade qual competição está sendo abordada na notícia."""
    req = (requested_comp or "").strip().lower()
    n = (notes or "").lower()
    yr = str(active_season or "").strip()
    if not yr or not yr.isdigit():
        yr = "2026"

    def _with_year(name):
        name = (name or "").strip()
        if not name:
            return f"Temporada {yr}"
        return name if re.search(r'\b20\d{2}\b', name) else f"{name} {yr}"

    # Prioridade 1: Informado explicitamente no payload/requisição
    if "copa do brasil" in req: return f"Copa do Brasil {yr}"
    if "libertadores" in req: return f"CONMEBOL Libertadores {yr}"
    if "sul-americana" in req or "sudamericana" in req: return f"CONMEBOL Sudamericana {yr}"
    if "pernambucan" in req: return f"Campeonato Pernambucano {yr}"
    if "carioca" in req or "cariocão" in req: return f"Cariocão {yr}"
    if "paulist" in req: return f"Campeonato Paulista {yr}"
    if "mineir" in req: return f"Campeonato Mineiro {yr}"
    if "gaúch" in req or "gauch" in req: return f"Campeonato Gaúcho {yr}"
    if "baian" in req: return f"Campeonato Baiano {yr}"
    if "cearens" in req: return f"Campeonato Cearense {yr}"
    if "nordeste" in req: return f"Copa do Nordeste {yr}"
    if "supercopa" in req: return f"Supercopa do Brasil {yr}"
    if "série d" in req or "serie d" in req: return f"Brasileirão Série D {yr}"
    if "série c" in req or "serie c" in req: return f"Brasileirão Série C {yr}"
    if "série b" in req or "serie b" in req: return f"Brasileirão Série B {yr}"
    if "brasileir" in req or "série a" in req or "serie a" in req: return f"Brasileirão Betano {yr}"
    if req: return _with_year(requested_comp)
    
    # Prioridade 2: Mencionado no relato/prompt do usuário
    if "copa do brasil" in n: return f"Copa do Brasil {yr}"
    if "libertadores" in n: return f"CONMEBOL Libertadores {yr}"
    if "pernambucan" in n: return f"Campeonato Pernambucano {yr}"
    if "carioca" in n or "cariocão" in n: return f"Cariocão {yr}"
    if "paulist" in n: return f"Campeonato Paulista {yr}"
    if "mineir" in n: return f"Campeonato Mineiro {yr}"
    if "gaúch" in n or "gauch" in n: return f"Campeonato Gaúcho {yr}"
    if "baian" in n: return f"Campeonato Baiano {yr}"
    if "cearens" in n: return f"Campeonato Cearense {yr}"
    if "nordeste" in n: return f"Copa do Nordeste {yr}"
    if "supercopa" in n: return f"Supercopa do Brasil {yr}"
    if "sul-americana" in n or "sudamericana" in n: return f"CONMEBOL Sudamericana {yr}"
    if "série d" in n or "serie d" in n: return f"Brasileirão Série D {yr}"
    if "série c" in n or "serie c" in n: return f"Brasileirão Série C {yr}"
    if "série b" in n or "serie b" in n: return f"Brasileirão Série B {yr}"
    if "brasileir" in n or "série a" in n or "serie a" in n: return f"Brasileirão Betano {yr}"
    
    # Prioridade 3: Se houver adversário citado nos próximos jogos da copa
    if upcoming_fixtures:
        for uf in upcoming_fixtures:
            opp = (uf.get("opponent_name") or "").lower()
            if opp and opp in n:
                comp = uf.get("competition_name") or ""
                if comp: return _with_year(comp)
                
    # Prioridade 4: Última partida jogada
    if recent_matches:
        last_comp = recent_matches[0].get("competition_name")
        if last_comp:
            return _with_year(last_comp)

    # Prioridade 5: Primeiro confronto agendado no calendário
    if upcoming_fixtures:
        next_comp = upcoming_fixtures[0].get("competition_name")
        if next_comp:
            return _with_year(next_comp)
            
    return f"Temporada {yr}"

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
        # NUNCA sortear clube fictício (ex: Arsenal/Chelsea) — deixar "Adversário" para o save preencher o rival real!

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

def get_mock_journalist_article(journalist, player_name, team_name, opponent, result, rating, goals, assists, career_type, notes="", active_season="2026"):
    clean_notes = notes.strip() if notes else ""
    low_notes = clean_notes.lower()
    yr = str(active_season or "2026")
    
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
            custom_subtitle = f"O esquadrão de {player_name} estuda o rival argentino visando uma vaga histórica na semifinal continental."
            custom_body = (
                f"O sonho da Glória Eterna ganha contornos de pura adrenalina para o {team_name}. Pelas Quartas de Final da CONMEBOL Libertadores {yr}, a equipe comandada por {player_name} terá pela frente a tradição e a catimba do Racing Club de Avellaneda.\n\n"
                f"A comissão técnica já iniciou o mapeamento detalhado dos pontos fortes do rival argentino. Conforme frisou o treinador: '{clean_notes}', sintetizando a postura de concentração absoluta que o momento continental exige.\n\n"
                f"Com moral elevada pela campanha sólida e com a torcida prometendo caldeirão nos 180 minutos, o {team_name} sabe que pequenos detalhes táticos definirão quem segue vivo rumo ao topo da América."
            )
        # Caso 2: QUARTAS DA COPA DO BRASIL / GRÊMIO (Prioridade Máxima)
        elif (any(q in low_notes for q in ["quarta", "quartas"]) and any(c in low_notes for c in ["copa", "grêmio", "gremio", "nacional"])) or "grêmio" in low_notes or "gremio" in low_notes:
            has_custom_topic = True
            custom_title = f"BATALHA NACIONAL: {team_name.upper()} ENCARA O GRÊMIO PELAS QUARTAS DA COPA DO BRASIL"
            custom_subtitle = f"Embalado na competição, o time de {player_name} projeta choque de 180 minutos contra o Tricolor Gaúcho."
            custom_body = (
                f"A Copa do Brasil {yr} entra em sua fase mais nobre e coloca frente a frente dois projetos consolidados: o aguerrido {team_name} e o copeiro Grêmio.\n\n"
                f"Sob a liderança de {player_name}, a equipe mantém a intensidade alta e o faro de gol afiado. Nos bastidores, a ordem é manter a cabeça no lugar: '{clean_notes}', demonstrando foco total na busca pela taça mais milionária do país.\n\n"
                f"O confronto promete esquentar os gramados nacionais, com o {team_name} pronto para provar mais uma vez que tem calibre de sobra para alcançar as semifinais."
            )
        # Caso 3: OITAVAS DA LIBERTADORES / GOLEADA NO INTER (4x0)
        elif any(w in low_notes for w in ["inter", "internacional", "beira-rio", "4x0", "4 a 0", "oitavas da lib", "oitava da lib"]):
            has_custom_topic = True
            custom_title = f"BAILE HISTÓRICO: {team_name.upper()} ATROPELA O INTER E AVANÇA NA LIBERTADORES"
            custom_subtitle = f"Com atuação de gala e estratégia impecável de {player_name}, equipe consolida resultado inesquecível sobre o Colorado."
            custom_body = (
                f"Noite memorável para o futebol brasileiro. O {team_name} de {player_name} transformou o duelo da Libertadores em um verdadeiro recital coletivo diante do Internacional.\n\n"
                f"Dominando as ações táticas e sufocando o adversário, o time respondeu com categoria no gramado: '{clean_notes}', traduzindo a maturidade de um grupo que não teme nenhum gigante.\n\n"
                f"A vitória avassaladora consolidou o {team_name} como uma das sensações absolutas da América do Sul em {yr}."
            )
        # Caso 4: OITAVAS DA COPA DO BRASIL / CRICIÚMA (5x2)
        elif any(w in low_notes for w in ["criciúma", "criciuma", "5x2", "5 a 2", "oitavas da copa"]):
            has_custom_topic = True
            custom_title = f"PODER OFENSIVO: {team_name.upper()} AVANÇA NA COPA DO BRASIL {yr}"
            custom_subtitle = f"Com pontaria afiada e domínio dos 180 minutos, esquadrão de {player_name} despacha o rival."
            custom_body = (
                f"O {team_name} segue mostrando sua força demolidora no mata-mata nacional. A equipe carimbou seu passaporte para a próxima fase da Copa do Brasil {yr}.\n\n"
                f"A postura ofensiva e a frieza nos momentos de pressão ditaram o ritmo: '{clean_notes}'. O técnico {player_name} exaltou o poder de reação e a entrega física de seus comandados.\n\n"
                f"Classificado, o {team_name} agora se prepara para os embates decisivos sonhando em levantar o caneco nacional."
            )
        # Caso 5: Cobrança de reforços / Diretoria / Mercado / Janela
        elif any(w in low_notes for w in ["reforço", "reforcos", "contrata", "diretoria", "investimento", "peças", "elenco curto", "janela"]):
            has_custom_topic = True
            custom_title = f"ALERTA NOS BASTIDORES: {player_name.upper()} COBRA REFORÇOS DA DIRETORIA PARA SUSTENTAR RITMO DO {team_name.upper()}"
            custom_subtitle = f"Com maratona decisiva de jogos em {yr}, treinador exige peças pontuais para não comprometer ambições da temporada."
            custom_body = (
                f"O momento esportivo do {team_name} dentro de campo é expressivo, mas nos corredores do clube o clima é de máxima exigência. O técnico {player_name} deixou clara a necessidade urgente de investimentos no elenco.\n\n"
                f"Segundo apuração, a comissão técnica identificou setores carentes e solicitou à diretoria movimentações ágeis no mercado da bola. '{clean_notes}', sintetiza o sentimento de quem vê a intensidade do calendário cobrar seu preço físico.\n\n"
                f"A expectativa agora recai sobre a cúpula de futebol do {team_name}. Para continuar sonhando alto na temporada {yr}, a chegada de reforços é tratada como questão prioritária no planejamento esportivo."
            )
        # Caso 6: LIBERTADORES GERAL (Sem especificar oitavas)
        elif "libertad" in low_notes:
            has_custom_topic = True
            custom_title = f"SONHO DA AMÉRICA: {team_name.upper()} MOBILIZA BASTIDORES NA CONMEBOL LIBERTADORES"
            custom_subtitle = f"Sob o comando de {player_name}, equipe vive momento mágico no torneio mais cobiçado do continente."
            custom_body = (
                f"A torcida do {team_name} respira a atmosfera única da CONMEBOL Libertadores {yr}. Vivo na briga pelo título continental, o time de {player_name} encara cada desafio com a faca nos dentes.\n\n"
                f"Em avaliação do momento: '{clean_notes}', mostrando o compromisso inegociável de honrar a camisa no cenário internacional.\n\n"
                f"Com as fases decisivas se aproximando, o {team_name} mantém a serenidade tática para continuar surpreendendo os gigantes da América do Sul."
            )
        # Caso 7: COPA DO BRASIL GERAL
        elif "copa do brasil" in low_notes or "copa br" in low_notes:
            has_custom_topic = True
            custom_title = f"MATA-MATA EM CHAMAS: {team_name.upper()} ACELERA PREPARAÇÃO NA COPA DO BRASIL"
            custom_subtitle = f"Com premiação milionária e classificação em vista, time de {player_name} fortalece estratégia para seguir brilhando."
            custom_body = (
                f"A Copa do Brasil não dá margem para erros, e o {team_name} sabe disso melhor do que ninguém. O comandante {player_name} vem preparando o elenco para os choques decisivos da competição.\n\n"
                f"'{clean_notes}', reflete a ambição de um grupo que aprendeu a se agigantar diante de estádios lotados e confrontos eliminatórios.\n\n"
                f"A campanha sólida na Copa do Brasil segue como uma das maiores prioridades do planejamento do clube na temporada {yr}."
            )
        # Caso 8: Solidez Tática / Defesa / Meio-campo / Organização Coletiva
        elif any(w in low_notes for w in ["tática", "tatica", "defesa", "solidez", "marcação", "esquema", "sistema", "compact"]):
            has_custom_topic = True
            custom_title = f"AULA TÁTICA: COMO A ENGRENAGEM COLETIVA DE {player_name.upper()} IMPULSIONA O {team_name.upper()} EM {yr}"
            custom_subtitle = f"Compactação entre linhas e intensidade de pressão transformam o time em um dos sistemas mais competitivos da temporada."
            custom_body = (
                f"A consistência demonstrada pelo {team_name} na temporada {yr} não é obra do acaso. É fruto de repetição exaustiva e de uma cartilha tática muito bem assimilada sob as ordens de {player_name}.\n\n"
                f"Com preenchimento inteligente dos espaços e transições verticais, a equipe dita o ritmo das partidas com segurança. Em campo, '{clean_notes}', demonstrando o entrosamento e a disciplina de cada setor.\n\n"
                f"O equilíbrio entre defesa sólida e transição veloz coloca o {team_name} na rota dos grandes momentos e reafirma a assinatura de seu treinador no futebol brasileiro."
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
            custom_subtitle = f"Sob o olhar atento de {player_name}, {team_name} protagoniza momento de grande repercussão esportiva na temporada {yr}."
            custom_body = (
                f"O noticiário do {team_name} ferve com os acontecimentos mais recentes da temporada {yr}. A pauta do momento gira em torno das diretrizes traçadas por {player_name}.\n\n"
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

def generate_mock_analysis(media_type, player_name, team_name, career_type, journalist, notes="", post_author="", competition="", active_season=None):
    c_ctx = get_career_media_context()
    recent_m = c_ctx.get("recent_matches", [])
    standings_m = c_ctx.get("standings", [])
    upcoming_f = c_ctx.get("upcoming_fixtures", [])
    active_season = str(active_season or c_ctx.get("active_season") or "2026")
    team_id = c_ctx.get("team_id")

    detected_comp = detect_competition(notes, recent_m, upcoming_f, requested_comp=competition, active_season=active_season)

    opponent, result, rating, goals, assists = parse_context_notes(notes, team_name, player_name)
    target_m, target_reason, _ = resolve_target_match_for_prompt(
        c_ctx.get("save_id", "carreira_ativa"),
        team_id or 0,
        team_name,
        notes=notes,
        active_season=active_season,
    )
    is_non_match_topic = target_m is None and str(target_reason).startswith("pauta_")
    if not is_non_match_topic and opponent in ["Rival", "Adversário"] and (target_m or recent_m):
        use_m = target_m or recent_m[0]
        h_name = use_m.get("home_team_name") or ""
        a_name = use_m.get("away_team_name") or ""
        is_home_u = (str(h_name).lower() == str(team_name).lower()) or (team_id and use_m.get("home_team_id") == team_id)
        opponent = (a_name if is_home_u else h_name) or "Adversário"
        u_sc = use_m.get("home_score") if is_home_u else use_m.get("away_score")
        o_sc = use_m.get("away_score") if is_home_u else use_m.get("home_score")
        if u_sc is not None and o_sc is not None:
            result = "win" if u_sc > o_sc else ("draw" if u_sc == o_sc else "loss")

    if is_non_match_topic:
        summary = f"Matéria especial sobre {notes[:120].strip() or detected_comp} — {team_name} ({active_season})."
    else:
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
        journalist, player_name, team_name, opponent, result, rating, goals, assists, career_type, notes, active_season=active_season
    )

    user_stand = next(
        (s for s in standings_m if (team_id and s.get("team_id") == team_id) or str(s.get("team_name", "")).lower() == str(team_name).lower()),
        None
    )
    if user_stand:
        pos = user_stand.get("position", 1)
        pts = user_stand.get("points", 0)
        j = user_stand.get("played", 0)
        v = user_stand.get("wins", 0)
        e = user_stand.get("draws", 0)
        d = user_stand.get("losses", 0)
        pos_str = "Líder isolado" if pos == 1 else f"{pos}º colocado"
        pts_str = f"{pos_str} com {pts} pontos em {j} jogos ({v}V, {e}E, {d}D)"
    else:
        pts_str = f"em campanha na temporada {active_season}"

    sidebar_desc = f"O {team_name} de {player_name} segue firme na temporada {active_season} e figura como {pts_str}. A comissão técnica monitora de perto as peças do elenco para a sequência decisiva."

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
            "season_year": active_season,
            "club_name": team_name,
            "manager_name": player_name,
            "caption": f"{team_name} em campo • Cobertura Especial | {detected_comp}",
            "lead": news_body.split("\n\n")[0] if "\n\n" in news_body else news_body,
            "analysis_paragraph_1": news_body.split("\n\n")[1] if len(news_body.split("\n\n")) > 1 else "A postura da equipe e a leitura tática do treinador foram determinantes para o desenrolar das ações.",
            "quote": f"Estamos trabalhando jogo a jogo, com pés no chão, para manter o {team_name} competindo no topo.",
            "analysis_paragraph_2": news_body.split("\n\n")[2] if len(news_body.split("\n\n")) > 2 else f"O elenco do {team_name} agora volta o foco total para o próximo desafio na tabela.",
            "sidebar_title": "Cenário da Temporada",
            "sidebar_info": sidebar_desc,
            "sidebar_widget_mode": c_ctx.get("sidebar_widget_mode", "standings"),
            "sidebar_comp_name": c_ctx.get("sidebar_comp_name", ""),
            "sidebar_stage_label": c_ctx.get("sidebar_stage_label", ""),
            "standings_snippet": (c_ctx.get("sidebar_standings") or [])[:5],
            "next_fixture": upcoming_f[0] if upcoming_f else None,
            "body": news_body
        }
    }

def _format_single_match_sheet(match_row, label_prefix="PARTIDA-ALVO"):
    """Formata a súmula real de UMA partida específica (nunca misturando jogadores de outro jogo)."""
    if not match_row:
        return ""
    header = (
        f"{match_row.get('match_date')}: {match_row.get('home_team_name')} "
        f"{match_row.get('home_score')} x {match_row.get('away_score')} "
        f"{match_row.get('away_team_name')} ({match_row.get('competition_name')})"
    )
    sc_list = match_row.get("scorers") or []
    lu_list = match_row.get("lineup") or []
    motm_lbl = str(match_row.get("motm_player_name") or "").strip()
    lines = [f"{label_prefix}: {header}"]
    if sc_list:
        sc_counts = {}
        for sc in sc_list:
            nm = sc.get("player_name") or "Jogador"
            sc_counts[nm] = sc_counts.get(nm, 0) + 1
        sc_fmt = ", ".join(f"{nm} ({cnt}x)" if cnt > 1 else nm for nm, cnt in sc_counts.items())
        lines.append(f"  * Autores de Gols Confirmados na Súmula DESTA partida: {sc_fmt}")
    else:
        lines.append(
            "  * Autores de Gols na Súmula DESTA partida: não registrados pelo jogo no banco — "
            "LEIA o banner de gol nos frames do vídeo anexado ou use o que o treinador informou no relato (NÃO chute nome de outro jogo!)."
        )
    if lu_list:
        assisters = [
            f"{p['player_name']} ({p['assists']}x)" if p['assists'] > 1 else p['player_name']
            for p in lu_list if (p.get("assists") or 0) > 0
        ]
        if assisters:
            lines.append(f"  * Assistências Confirmadas DESTA partida: {', '.join(assisters)}")
        played_names = [f"{p['player_name']} ({p.get('position') or ''})".strip() for p in lu_list]
        lines.append(f"  * Atletas Confirmados que Jogaram DESTA partida ({len(played_names)}): {', '.join(played_names)}")
    if motm_lbl:
        lines.append(f"  * Craque do Jogo (MOTM): {motm_lbl}")
    return "\n".join(lines)


def _norm_pt(s):
    repl = (
        ("á", "a"), ("à", "a"), ("â", "a"), ("ã", "a"),
        ("é", "e"), ("ê", "e"), ("í", "i"),
        ("ó", "o"), ("ô", "o"), ("õ", "o"), ("ú", "u"), ("ç", "c"),
    )
    out = str(s or "").lower()
    for a, b in repl:
        out = out.replace(a, b)
    return out


def classify_editorial_topic(notes, media_hint="", has_visual_evidence=False, known_player_names=None, all_matches=None, team_id=0, team_name=""):
    """
    Classifica a pauta editorial solicitada pelo usuário em 'O que aconteceu':
    - 'match': Cobertura de partida / pós-jogo / vídeo ou súmula de jogo
    - 'transfer': Contratação, venda, empréstimo, renovação ou mercado da bola
    - 'player_season': Desempenho de jogador específico na temporada / números individuais
    - 'standings_chances': Tabela, classificação, prognósticos e chances na competição
    - 'club_backstage': Diretoria, finanças, patrocínio, bastidores ou pré-jogo
    Retorna (topic_mode, topic_label).
    """
    notes_str = str(notes or "").strip()
    notes_n = _norm_pt(notes_str)
    media_n = _norm_pt(urllib.parse.unquote(str(media_hint or "")).replace("_", " ").replace("-", " "))
    comb_n = f"{notes_n} {media_n}".strip()
    t_low = _norm_pt(team_name).strip()

    if not notes_n:
        return "match", "Cobertura de Partida"

    # 1. Sinais EXPLÍCITOS de cobertura de partida no texto do usuário
    has_date_in_notes = bool(re.search(r"\b\d{2}/\d{2}(?:/\d{4})?\b", notes_str))
    has_score_in_notes = bool(re.search(r"\b\d+\s*[x×]\s*\d+\b", notes_n))
    explicit_match_phrases = [
        "estreia", "1a rodada", "1ª rodada", "primeira rodada",
        "2a rodada", "2ª rodada", "segunda rodada",
        "3a rodada", "3ª rodada", "terceira rodada",
        "jogo contra", "partida contra", "duelo contra", "confronto contra",
        "diante do", "diante da", "frente ao", "frente a",
        "ultimo jogo", "ultima partida", "cobertura do jogo", "cobertura da partida",
        "pos-jogo", "pos jogo", "vitoria sobre", "vitoria contra",
        "derrota para", "derrota contra", "empate com", "empate contra",
        "venceu o", "venceu a", "perdeu para", "perdeu pro", "empatou com",
        "goleou", "virou sobre", "jogou contra", "enfrentou",
        "na partida de hoje", "no jogo de hoje", "nesse jogo", "nesta partida",
    ]
    has_match_phrase = any(p in notes_n for p in explicit_match_phrases)

    # Verificar se citou um adversário de partida (ignorando menções tipo "vindo do X", "ex-X", "proximo jogo contra X")
    notes_without_origin = re.sub(
        r"\b(?:vindo d[oa]s?|chegou d[oa]s?|contratad[oa] d[oa]s?|ex[\-\s]+|comprad[oa] d[oa]s?|vendid[oa] para|proximo jogo contra|pre[\-\s]?jogo contra)\s+[a-z0-9\s\-]{2,25}",
        " ",
        notes_n,
    )
    _generic_club_tokens = {
        "clube", "esporte", "esportes", "futebol", "associacao", "desportiva",
        "sport", "uniao", "brasil", "atletico", "athletico", "ec", "fc", "sc",
    }
    has_match_opponent = False
    for m in (all_matches or []):
        h_n = _norm_pt(m.get("home_team_name") or "")
        a_n = _norm_pt(m.get("away_team_name") or "")
        is_home_u = (team_id and int(m.get("home_team_id") or 0) == int(team_id)) or (t_low and t_low in h_n)
        opp_n = a_n if is_home_u else h_n
        if not opp_n or len(opp_n) < 3:
            continue
        tokens = [
            tok for tok in re.split(r"[\s\-/]+", opp_n)
            if (len(tok) >= 4 or tok in ("asa", "crb", "csa", "abc", "itu", "ava"))
            and tok not in _generic_club_tokens
        ]
        if re.search(rf"\b{re.escape(opp_n)}\b", notes_without_origin) or any(re.search(rf"\b{re.escape(tok)}\b", notes_without_origin) for tok in tokens):
            has_match_opponent = True
            break

    has_explicit_match_in_notes = has_date_in_notes or has_score_in_notes or has_match_phrase or has_match_opponent
    if has_explicit_match_in_notes:
        return "match", "Cobertura de Partida"

    # 2. Pautas Temáticas (NÃO são cobertura do último jogo)
    transfer_kws = [
        "contratacao", "contratacoes", "contratado", "contratada", "contratou", "contratamos",
        "reforco", "reforcos", "novo jogador", "nova contratacao", "chegada de", "chegada do",
        "chegada da", "apresentacao do", "apresentado", "janela de transferencias", "janela",
        "mercado da bola", "negociacao", "negociacoes", "venda do", "venda de", "vendido",
        "emprestimo", "emprestado", "proposta por", "transferencia", "renovacao", "renovou",
        "assina com", "assinou com", "fechou com",
    ]
    if any(k in notes_n for k in transfer_kws):
        return "transfer", "Contratação & Mercado da Bola"

    standings_kws = [
        "tabela", "classificacao", "chances", "prognostico", "prognosticos",
        "probabilidade", "probabilidades", "briga pelo titulo", "luta pelo titulo",
        "chances de titulo", "briga pelo acesso", "luta pelo acesso", "chances de acesso",
        "risco de rebaixamento", "chances de rebaixamento", "zona de rebaixamento",
        "z4", "g4", "g8", "quadrangular", "lideranca do campeonato", "situacao na tabela",
        "como esta a tabela", "calculos de", "matematica do",
    ]
    if any(k in notes_n for k in standings_kws):
        return "standings_chances", "Tabela, Classificação & Chances"

    player_season_kws = [
        "desempenho na temporada", "numeros na temporada", "estatisticas na temporada",
        "na temporada", "no ano", "fase do jogador", "artilheiro do time",
        "artilheiro da temporada", "lider de assistencias", "media de notas", "nota media",
        "evolucao do", "trajetoria do", "raio-x do", "dossie do", "momento do jogador",
        "jogos e gols", "gols na temporada", "assistencias na temporada",
    ]
    player_context_words = [
        "temporada", "desempenho", "numeros", "estatisticas", "fase", "momento",
        "evolucao", "artilheiro", "gols", "assistencias", "media", "nota",
        "titular", "reserva", "carreira", "jogador", "atacante", "meia",
        "volante", "zagueiro", "lateral", "goleiro", "craque", "destaque",
        "materia sobre", "falar sobre", "fale sobre", "sobre o ", "sobre a ",
    ]
    mentions_known_player = False
    for p_nm in (known_player_names or []):
        p_n = _norm_pt(p_nm).strip()
        if not p_n or len(p_n) < 3:
            continue
        parts = [pt for pt in p_n.split() if len(pt) >= 4]
        if re.search(rf"\b{re.escape(p_n)}\b", notes_n) or any(re.search(rf"\b{re.escape(pt)}\b", notes_n) for pt in parts):
            mentions_known_player = True
            break

    if any(k in notes_n for k in player_season_kws) or (mentions_known_player and any(w in notes_n for w in player_context_words)):
        return "player_season", "Desempenho de Jogador na Temporada"

    backstage_kws = [
        "diretoria", "patrocinio", "patrocinador", "orcamento", "financas",
        "teto salarial", "proximo jogo", "pre-jogo", "pre jogo",
        "expectativa para", "antes do jogo", "coletiva", "bastidores",
        "demissao", "pressao no cargo",
    ]
    if any(k in notes_n for k in backstage_kws):
        return "club_backstage", "Bastidores, Diretoria ou Pré-Jogo"

    if has_visual_evidence:
        return "match", "Cobertura de Partida"

    if any(k in comb_n for k in ["ultimo jogo", "ultima partida", "placar", "resumo da rodada", "rodada"]):
        return "match", "Cobertura de Partida"

    # Qualquer outro pedido em texto livre sem menção a partida, adversário, placar ou mídia de jogo:
    # NÃO forçar o último jogo — deixar a IA interpretar livremente o que o usuário pediu!
    return "editorial_open", "Pauta Livre Definida pelo Usuário"


def resolve_target_match_for_prompt(save_id, team_id, team_name, notes="", media_hint="", active_season="2026", known_player_names=None, has_visual_evidence=False):
    """
    Identifica QUAL partida específica do banco o usuário está comentando no relato/vídeo,
    ou se a pauta é NÃO-PÓS-JOGO (contratação, desempenho de jogador na temporada, tabela e chances, bastidores):
    - Se a pauta for temática (contratação, jogador na temporada, tabela/chances, bastidores) sem pedido de jogo específico,
      retorna None para NÃO forçar o último jogo na matéria!
    - Se o usuário (ou o nome do vídeo) cita um adversário, seleciona EXATAMENTE aquela partida.
    - Se cita 'estreia', '1ª rodada', 'primeiro jogo' + competição, seleciona o 1º jogo cronológico daquela competição.
    - Se cita data ('12/04'), seleciona a partida daquela data.
    - Só usa a última partida disputada se a pauta for de cobertura de jogo e não houver outra partida especificada.
    Retorna (target_match_dict_or_None, resolution_reason, all_season_matches_asc).
    """
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, match_date, competition_name, home_team_id, home_team_name,
                   away_team_id, away_team_name, home_score, away_score, motm_player_name, season_year
            FROM matches
            WHERE save_id = ? AND (home_team_id = ? OR away_team_id = ?)
              AND (season_year = ? OR season_year = ? OR ? = '')
            ORDER BY
                CASE
                    WHEN match_date LIKE '__/__/____' THEN substr(match_date, 7, 4) || '-' || substr(match_date, 4, 2) || '-' || substr(match_date, 1, 2)
                    ELSE match_date
                END ASC, id ASC
        """, (save_id, team_id, team_id, str(active_season), str(active_season), str(active_season)))
        all_matches = [dict(r) for r in cur.fetchall()]

        has_lineups_tbl = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='match_lineups'").fetchone() is not None
        for rm in all_matches:
            mid = rm.get("id")
            rm["scorers"] = []
            rm["lineup"] = []
            if mid:
                cur.execute("SELECT player_name, team_name, minute, is_penalty, is_owngoal FROM match_scorers WHERE match_id = ? ORDER BY id ASC", (mid,))
                rm["scorers"] = [dict(x) for x in cur.fetchall()]
                if has_lineups_tbl:
                    cur.execute("SELECT player_name, position, goals, assists, is_motm FROM match_lineups WHERE match_id = ? ORDER BY goals DESC, assists DESC, id ASC", (mid,))
                    rm["lineup"] = [dict(x) for x in cur.fetchall()]
        conn.close()
    except Exception as e:
        print(f"[MediaEngine] Erro ao resolver partida-alvo: {e}")
        return None, "error", []

    if not all_matches:
        return None, "no_matches", []

    notes_str = str(notes or "").strip()
    media_str = urllib.parse.unquote(str(media_hint or "")).replace("_", " ").replace("-", " ")
    combined = f"{notes_str} {media_str}".lower()
    notes_low = notes_str.lower()
    t_low = str(team_name or "").lower().strip()

    # Remover acentos simples para matching robusto (serie c == série c, nautico == náutico)
    def _norm(s):
        repl = (
            ("á", "a"), ("à", "a"), ("â", "a"), ("ã", "a"),
            ("é", "e"), ("ê", "e"), ("í", "i"),
            ("ó", "o"), ("ô", "o"), ("õ", "o"), ("ú", "u"), ("ç", "c"),
        )
        out = str(s or "").lower()
        for a, b in repl:
            out = out.replace(a, b)
        return out

    comb_n = _norm(combined)
    notes_n = _norm(notes_low)

    # Detectar filtro de competição explícito no pedido ou no nome do vídeo
    comp_filter = None
    comp_keywords = [
        ("serie a", ["serie a", "brasileirao a"]),
        ("serie b", ["serie b"]),
        ("serie c", ["serie c"]),
        ("serie d", ["serie d"]),
        ("copa do brasil", ["copa do brasil", "copa br"]),
        ("libertadores", ["libertadores"]),
        ("sul-americana", ["sul-americana", "sulamericana"]),
        ("pernambucano", ["pernambucano"]),
        ("paulista", ["paulista", "paulistao"]),
        ("carioca", ["carioca", "cariocao"]),
        ("mineiro", ["mineiro"]),
        ("gaucho", ["gaucho"]),
        ("nordeste", ["nordeste", "copa do nordeste"]),
    ]
    for canonical_kw, variants in comp_keywords:
        if any(v in comb_n for v in variants):
            comp_filter = canonical_kw
            break

    def _matches_comp(m):
        if not comp_filter:
            return True
        return comp_filter in _norm(m.get("competition_name", ""))

    topic_mode, _topic_lbl = classify_editorial_topic(
        notes,
        media_hint=media_hint,
        has_visual_evidence=has_visual_evidence,
        known_player_names=known_player_names,
        all_matches=all_matches,
        team_id=team_id,
        team_name=team_name,
    )
    if topic_mode != "match":
        return None, f"pauta_{topic_mode}", all_matches

    # Prioridade 1: Data explícita (DD/MM ou DD/MM/YYYY)
    date_hits = re.findall(r"\b(\d{2}/\d{2}(?:/\d{4})?)\b", notes_str)
    for dh in date_hits:
        for m in reversed(all_matches):
            if str(m.get("match_date") or "").startswith(dh):
                return m, f"data explícita ({dh})", all_matches

    # Prioridade 2: Adversário citado explicitamente no relato OU no nome do arquivo de vídeo!
    def _opp_of(m):
        if int(m.get("home_team_id") or 0) == int(team_id or 0) or (t_low and t_low in str(m.get("home_team_name") or "").lower()):
            return str(m.get("away_team_name") or "")
        return str(m.get("home_team_name") or "")

    _generic_opp_tokens = {
        "clube", "esporte", "esportes", "futebol", "associacao", "desportiva",
        "sport", "uniao", "brasil", "atletico", "athletico", "ec", "fc", "sc",
    }
    opp_candidates = []
    for m in all_matches:
        opp = _opp_of(m)
        opp_n = _norm(opp)
        if not opp_n or len(opp_n) < 3:
            continue
        # Usar SEMPRE fronteira de palavra (\b) para evitar falso positivo (ex: 'asa' dentro de 'casa', 'clube' em 'Cruzeiro Esporte Clube')
        tokens = [
            tok for tok in re.split(r"[\s\-/]+", opp_n)
            if (len(tok) >= 4 or tok in ("asa", "crb", "csa", "abc", "itu", "ava"))
            and tok not in _generic_opp_tokens
        ]
        whole_re = rf"\b{re.escape(opp_n)}\b"
        matched_in_notes = bool(re.search(whole_re, notes_n)) or any(bool(re.search(rf"\b{re.escape(tok)}\b", notes_n)) for tok in tokens)
        matched_in_media = bool(re.search(whole_re, comb_n)) or any(bool(re.search(rf"\b{re.escape(tok)}\b", comb_n)) for tok in tokens)
        if matched_in_notes or matched_in_media:
            score = (10 if matched_in_notes else 5) + (3 if _matches_comp(m) else 0)
            opp_candidates.append((score, m))

    if opp_candidates:
        # Se o usuário disse "estreia" / "primeiro jogo" + adversário, pegar o 1º encontro; senão o mais recente com maior score
        is_first_req = any(k in comb_n for k in ["estreia", "primeiro jogo", "1a rodada", "1ª rodada", "ida"])
        max_sc = max(sc for sc, _ in opp_candidates)
        best = [m for sc, m in opp_candidates if sc == max_sc]
        chosen = best[0] if is_first_req else best[-1]
        return chosen, f"adversário identificado ({_opp_of(chosen)})", all_matches

    # Prioridade 3: Palavras ordinais ("estreia", "1ª rodada", "primeiro jogo", "2ª rodada", "final", "penúltimo")
    comp_pool = [m for m in all_matches if _matches_comp(m)] or all_matches
    if any(k in comb_n for k in ["estreia", "1a rodada", "1ª rodada", "primeira rodada", "primeiro jogo", "abertura"]):
        return comp_pool[0], f"estreia / 1ª rodada ({comp_pool[0].get('competition_name')})", all_matches
    if any(k in comb_n for k in ["2a rodada", "2ª rodada", "segunda rodada", "segundo jogo"]) and len(comp_pool) >= 2:
        return comp_pool[1], f"2ª rodada ({comp_pool[1].get('competition_name')})", all_matches
    if any(k in comb_n for k in ["3a rodada", "3ª rodada", "terceira rodada", "terceiro jogo"]) and len(comp_pool) >= 3:
        return comp_pool[2], f"3ª rodada ({comp_pool[2].get('competition_name')})", all_matches
    if any(k in comb_n for k in ["penultimo", "jogo anterior"]) and len(all_matches) >= 2:
        return all_matches[-2], "partida anterior", all_matches
    if comp_filter and comp_pool:
        return comp_pool[-1], f"último jogo na competição citada ({comp_pool[-1].get('competition_name')})", all_matches

    # Prioridade 4: Padrão -> última partida disputada
    return all_matches[-1], "última partida disputada (padrão)", all_matches


def resolve_media_file_on_disk(media_data, req_data, base_dir):
    """
    Localiza o arquivo real de vídeo ou imagem no disco a partir de URLs como:
    /api/media/serve-capture?file=..., /api/video-stream/<sem_ext>, /uploads/..., ou media_filename.
    """
    media_str = str(media_data or "").strip()
    explicit_fname = str((req_data or {}).get("media_filename") or (req_data or {}).get("filename") or "").strip()
    if not media_str and not explicit_fname:
        return None
    if media_str.startswith("data:"):
        return None

    capture_folder = database.get_capture_folder() or ""
    parsed = urllib.parse.urlparse(media_str)
    qs = urllib.parse.parse_qs(parsed.query)

    fname_candidates = []
    direct_path = ""
    if "path" in qs and qs["path"]:
        direct_path = urllib.parse.unquote(qs["path"][0]).strip()
    if "file" in qs and qs["file"]:
        f_qs = urllib.parse.unquote(qs["file"][0]).strip()
        if f_qs == "latest":
            latest_obj = get_latest_capture_file(capture_folder)
            if latest_obj and latest_obj.get("filename"):
                f_qs = latest_obj["filename"]
                if latest_obj.get("full_path"):
                    direct_path = latest_obj["full_path"]
        if f_qs:
            fname_candidates.append(f_qs)
    if explicit_fname:
        fname_candidates.append(explicit_fname)
    if media_str and not media_str.startswith("blob:"):
        path_only = urllib.parse.unquote(parsed.path or media_str)
        base_p = os.path.basename(path_only)
        if base_p and base_p not in ("serve-capture", "latest-capture", "video-stream"):
            fname_candidates.append(base_p)

    possible_names = []
    seen_n = set()
    media_exts = ('.mp4', '.webm', '.mkv', '.mov', '.avi', '.MP4', '.jpg', '.jpeg', '.png', '.webp')
    for fn in fname_candidates:
        if not fn:
            continue
        if fn not in seen_n:
            possible_names.append(fn)
            seen_n.add(fn)
        if not fn.lower().endswith(('.mp4', '.webm', '.mkv', '.mov', '.avi', '.jpg', '.jpeg', '.png', '.webp')):
            for ext in media_exts:
                cand_n = f"{fn}{ext}"
                if cand_n not in seen_n:
                    possible_names.append(cand_n)
                    seen_n.add(cand_n)

    user_prof = os.environ.get("USERPROFILE", os.path.expanduser("~"))
    candidate_dirs = [
        capture_folder,
        os.path.join(base_dir, "uploads"),
        os.path.join(base_dir, "assets", "uploads"),
        os.path.join(user_prof, "Videos", "Captures"),
        os.path.join(user_prof, "Videos"),
        os.path.join(user_prof, "Desktop", "App_Modo_carreira", "uploads"),
        os.path.join(user_prof, "Desktop", "App_Modo_carreira_FC27", "uploads"),
        os.path.join(base_dir, "assets"),
    ]

    if direct_path and os.path.isfile(direct_path):
        return direct_path
    if media_str and os.path.isfile(media_str):
        return media_str
    for cd in candidate_dirs:
        if not cd or not os.path.isdir(cd):
            continue
        for pn in possible_names:
            fp = os.path.join(cd, pn)
            if os.path.isfile(fp):
                return fp
    return None


def upload_video_to_gemini_files_api(file_path, api_key, max_wait_sec=75):
    """
    Faz upload do VÍDEO COMPLETO (com áudio e todos os segundos contínuos) para a Gemini Files API
    (protocolo resumable via urllib puro) e aguarda o estado ACTIVE.
    Mantém cache em memória de 24h pelo (caminho, mtime, tamanho) para evitar re-upload repetido.
    """
    if not file_path or not os.path.isfile(file_path) or not api_key:
        return None

    abs_p = os.path.abspath(file_path)
    st = os.stat(abs_p)
    file_size = st.st_size
    if file_size <= 0 or file_size > 250 * 1024 * 1024:
        print(f"[MediaEngine] Vídeo fora do limite para Files API ({file_size} bytes): {abs_p}")
        return None

    cache_key = (abs_p, st.st_mtime, file_size, api_key[-8:])
    cached = _GEMINI_VIDEO_FILE_CACHE.get(cache_key)
    if cached and (time.time() - cached.get("uploaded_at", 0)) < 20 * 3600:
        print(f"[MediaEngine] ⚡ Reutilizando vídeo já ativo na Gemini Files API: {os.path.basename(abs_p)} -> {cached['file_uri']}")
        return cached

    mime_type, _ = mimetypes.guess_type(abs_p)
    if not mime_type or not mime_type.startswith("video/"):
        ext = os.path.splitext(abs_p)[1].lower()
        mime_map = {".mp4": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska", ".mov": "video/quicktime", ".avi": "video/x-msvideo"}
        mime_type = mime_map.get(ext, "video/mp4")

    basename = os.path.basename(abs_p)
    print(f"[MediaEngine] 📤 Enviando vídeo completo ({file_size / 1048576:.1f} MB) para Gemini Files API: {basename}...")

    # 1. Iniciar sessão resumable
    start_url = f"https://generativelanguage.googleapis.com/upload/v1beta/files?key={api_key}"
    meta_bytes = json.dumps({"file": {"display_name": basename}}).encode("utf-8")
    start_req = urllib.request.Request(
        start_url,
        data=meta_bytes,
        method="POST",
        headers={
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(file_size),
            "X-Goog-Upload-Header-Content-Type": mime_type,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(start_req, timeout=30) as resp:
        upload_url = resp.headers.get("x-goog-upload-url") or resp.headers.get("X-Goog-Upload-URL")
    if not upload_url:
        raise RuntimeError("Gemini Files API não retornou x-goog-upload-url")

    # 2. Enviar bytes do vídeo
    with open(abs_p, "rb") as vf:
        raw_bytes = vf.read()

    up_req = urllib.request.Request(
        upload_url,
        data=raw_bytes,
        method="POST",
        headers={
            "Content-Length": str(file_size),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
    )
    with urllib.request.urlopen(up_req, timeout=180) as up_resp:
        up_json = json.loads(up_resp.read().decode("utf-8"))

    file_obj = up_json.get("file") or up_json
    file_name = file_obj.get("name", "")
    file_uri = file_obj.get("uri", "")
    state = str(file_obj.get("state") or "PROCESSING").upper()

    # 3. Aguardar processamento do vídeo pelo Google até ficar ACTIVE
    t0 = time.time()
    while state == "PROCESSING" and (time.time() - t0) < max_wait_sec:
        time.sleep(2.0)
        poll_url = f"https://generativelanguage.googleapis.com/v1beta/{file_name}?key={api_key}"
        with urllib.request.urlopen(poll_url, timeout=20) as p_resp:
            p_json = json.loads(p_resp.read().decode("utf-8"))
        file_obj = p_json.get("file") or p_json
        state = str(file_obj.get("state") or "ACTIVE").upper()
        file_uri = file_obj.get("uri") or file_uri

    if state != "ACTIVE" or not file_uri:
        raise RuntimeError(f"Processamento do vídeo na Gemini Files API terminou em estado '{state}'")

    # Estimar duração do vídeo via OpenCV (opcional, apenas para saber se o trimmer foi reduzido)
    dur_sec = 0.0
    try:
        import cv2
        cap = cv2.VideoCapture(abs_p)
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            cnt = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
            if fps > 0 and cnt > 0:
                dur_sec = cnt / fps
            cap.release()
    except Exception:
        pass

    result = {
        "file_uri": file_uri,
        "mime_type": mime_type,
        "name": file_name,
        "source_file": basename,
        "duration_sec": dur_sec,
        "uploaded_at": time.time(),
    }
    _GEMINI_VIDEO_FILE_CACHE[cache_key] = result
    print(f"[MediaEngine] ✅ Vídeo completo ATIVO na Gemini Files API ({time.time() - t0:.1f}s): {basename} ({dur_sec:.1f}s)")
    return result


def parse_match_sheet_image_part(match_sheet_image):
    """Converte o print opcional da Súmula / Fatos da Partida (data URI ou base64) em inlineData para o Gemini."""
    if not match_sheet_image:
        return None
    s = str(match_sheet_image).strip()
    if not s:
        return None
    mime_type = "image/jpeg"
    b64_data = s
    if s.startswith("data:") and "," in s:
        hdr, b64_data = s.split(",", 1)
        mime_type = hdr.split(";")[0].replace("data:", "").strip() or "image/jpeg"
    elif len(s) < 100:
        return None
    return {"mimeType": mime_type, "data": b64_data}


def prepare_visual_evidence_for_gemini(media_data, req_data, base_dir, api_key):
    """
    Prepara a evidência visual COMPLETA para o Gemini:
    1. Se o usuário anexou Print da Súmula ('match_sheet_image'), inclui em altíssima prioridade.
    2. Se há vídeo real (.mp4/.mkv/.webm/.mov/.avi), envia o VÍDEO INTEIRO via Gemini Files API
       (para a IA assistir todos os segundos + áudio da narração!). Só cai para frames se o upload falhar.
    3. Se há imagem estática, envia a imagem em alta definição.
    Retorna dict: {parts, mode, has_match_sheet, frames_count, source_file}.
    """
    extra_parts = []
    mode = "none"
    frames_count = 0
    source_file = ""

    # 1. Print da Súmula / Fatos da Partida (se anexado)
    sheet_inline = parse_match_sheet_image_part((req_data or {}).get("match_sheet_image"))
    has_match_sheet = sheet_inline is not None
    if has_match_sheet:
        extra_parts.append({
            "text": (
                "[PRINT OFICIAL DA SÚMULA / FATOS DA PARTIDA DO EA FC ANEXADO PELO TREINADOR — "
                "FONTE DE VERDADE ABSOLUTA: leia TODOS os gols, minutos exatos, autores de AMBOS os times, "
                "cartões e estatísticas diretamente desta imagem!]"
            )
        })
        extra_parts.append({"inlineData": sheet_inline})
        print("[MediaEngine] 📋 Print oficial da Súmula / Fatos da Partida anexado para leitura da IA!")

    # 2. Vídeo Completo (Gemini Files API) ou Imagem
    target_file = resolve_media_file_on_disk(media_data, req_data, base_dir)
    is_video_file = bool(target_file and target_file.lower().endswith(('.mp4', '.mkv', '.webm', '.mov', '.avi')))

    if is_video_file and api_key:
        source_file = os.path.basename(target_file)
        try:
            vref = upload_video_to_gemini_files_api(target_file, api_key)
            if vref and vref.get("file_uri"):
                v_part = {
                    "fileData": {
                        "mimeType": vref["mime_type"],
                        "fileUri": vref["file_uri"],
                    }
                }
                # Só aplica corte de offset se o usuário realmente definiu um sub-trecho menor que o vídeo
                v_start = float((req_data or {}).get("video_start") or 0.0)
                raw_end = (req_data or {}).get("video_end")
                v_end = float(raw_end) if (raw_end is not None and str(raw_end).strip() != "" and float(raw_end) > 0) else 0.0
                dur = float(vref.get("duration_sec") or 0.0)
                if dur > 0 and v_end > v_start and (v_start >= 1.0 or (dur - v_end) >= 2.0):
                    v_part["videoMetadata"] = {
                        "startOffset": f"{int(v_start)}s",
                        "endOffset": f"{int(min(v_end, dur))}s",
                    }
                extra_parts.append({
                    "text": (
                        f"[VÍDEO COMPLETO DA PARTIDA ('{source_file}') — ASSISTA DO INÍCIO AO FIM COM ÁUDIO: "
                        "anote mentalmente a ordem cronológica REAL de cada gol (quem fez 1x0, 1x1, 2x1, 2x2...), "
                        "o minuto no relógio do HUD e o nome do jogador no banner de gol ou na narração!]"
                    )
                })
                extra_parts.append(v_part)
                mode = "full_video_gemini"
                return {
                    "parts": extra_parts,
                    "mode": mode,
                    "has_match_sheet": has_match_sheet,
                    "frames_count": 0,
                    "source_file": source_file,
                }
        except Exception as up_err:
            print(f"[MediaEngine] ⚠️ Upload de vídeo completo falhou ({up_err}); usando fallback de frames HD...")

    # Fallback para frames HD ou imagem estática
    visual_frames = extract_visual_frames_for_ai(media_data, req_data, base_dir)
    if visual_frames:
        frames_count = len(visual_frames)
        source_file = visual_frames[0].get("source_file", source_file)
        mode = "frames_fallback" if is_video_file else "image"
        for vf in visual_frames:
            if vf.get("desc"):
                extra_parts.append({"text": f"[{vf['desc']}]"})
            extra_parts.append({
                "inlineData": {
                    "mimeType": vf.get("mimeType", "image/jpeg"),
                    "data": vf.get("data", ""),
                }
            })
    elif has_match_sheet:
        mode = "match_sheet_only"

    return {
        "parts": extra_parts,
        "mode": mode,
        "has_match_sheet": has_match_sheet,
        "frames_count": frames_count,
        "source_file": source_file,
    }


def _build_persona_voice_guide(keys_list):
    """Monta o guia detalhado de personalidade, estilo de fala e bordões reais de cada comentarista."""
    lines = []
    for k in keys_list:
        p = PERSONAS.get(k)
        if p:
            lines.append(f"  - {p['name']} ({p['handle']}): {p['desc']}")
    return "\n".join(lines)


def extract_visual_frames_for_ai(media_data, req_data, base_dir):
    """
    Extrai frames cronológicos de alta resolução (8 a 12 frames nítidos) de vídeos ou imagens
    carregadas pelo usuário. Suporta /api/media/serve-capture?file=..., /api/video-stream/<sem_ext>,
    /uploads/..., media_filename explícito e decodificação %20, usando os mesmos diretórios de server.py.
    """
    frames = []
    media_str = str(media_data or "").strip()
    explicit_fname = str((req_data or {}).get("media_filename") or (req_data or {}).get("filename") or "").strip()

    if not media_str and not explicit_fname:
        return frames

    # 1. Se já for base64 puro ou data URI enviado pelo frontend
    if media_str.startswith("data:") and ',' in media_str:
        hdr, b64 = media_str.split(',', 1)
        mtype = hdr.split(';')[0].replace('data:', '').strip() or "image/jpeg"
        frames.append({"mimeType": mtype, "data": b64, "desc": "Imagem do Lance", "source_file": explicit_fname or "upload_inline"})
        return frames
    elif media_str and not media_str.startswith(('/api/', 'http://', 'https://', 'blob:', '/uploads/', '/assets/')) and not os.path.exists(media_str) and len(media_str) > 200:
        frames.append({"mimeType": "image/jpeg", "data": media_str, "desc": "Imagem do Lance", "source_file": explicit_fname or "upload_inline"})
        return frames

    # 2. Localizar arquivo real no disco (parseando ?file=...&path=..., /api/video-stream/<stem>, e extensões faltantes!)
    capture_folder = database.get_capture_folder() or ""
    parsed = urllib.parse.urlparse(media_str)
    qs = urllib.parse.parse_qs(parsed.query)

    fname_candidates = []
    direct_path = ""
    if "path" in qs and qs["path"]:
        direct_path = urllib.parse.unquote(qs["path"][0]).strip()
    if "file" in qs and qs["file"]:
        f_qs = urllib.parse.unquote(qs["file"][0]).strip()
        if f_qs == "latest":
            latest_obj = get_latest_capture_file(capture_folder)
            if latest_obj and latest_obj.get("filename"):
                f_qs = latest_obj["filename"]
                if latest_obj.get("full_path"):
                    direct_path = latest_obj["full_path"]
        if f_qs:
            fname_candidates.append(f_qs)
    if explicit_fname:
        fname_candidates.append(explicit_fname)
    if media_str and not media_str.startswith("blob:"):
        path_only = urllib.parse.unquote(parsed.path or media_str)
        base_p = os.path.basename(path_only)
        if base_p and base_p not in ("serve-capture", "latest-capture", "video-stream"):
            fname_candidates.append(base_p)

    # Expandir nomes SEM extensão (ex: /api/video-stream/Serie_C_Estreia_Itabaiana -> .mp4, .mkv, .webm, .mov, .avi, .jpg, .png)
    possible_names = []
    seen_n = set()
    media_exts = ('.mp4', '.webm', '.mkv', '.mov', '.avi', '.MP4', '.jpg', '.jpeg', '.png', '.webp')
    for fn in fname_candidates:
        if not fn:
            continue
        if fn not in seen_n:
            possible_names.append(fn)
            seen_n.add(fn)
        if not fn.lower().endswith(('.mp4', '.webm', '.mkv', '.mov', '.avi', '.jpg', '.jpeg', '.png', '.webp')):
            for ext in media_exts:
                cand_n = f"{fn}{ext}"
                if cand_n not in seen_n:
                    possible_names.append(cand_n)
                    seen_n.add(cand_n)

    user_prof = os.environ.get("USERPROFILE", os.path.expanduser("~"))
    candidate_dirs = [
        capture_folder,
        os.path.join(base_dir, "uploads"),
        os.path.join(base_dir, "assets", "uploads"),
        os.path.join(user_prof, "Videos", "Captures"),
        os.path.join(user_prof, "Videos"),
        os.path.join(user_prof, "Desktop", "App_Modo_carreira", "uploads"),
        os.path.join(user_prof, "Desktop", "App_Modo_carreira_FC27", "uploads"),
        os.path.join(base_dir, "assets"),
    ]

    target_file = None
    if direct_path and os.path.isfile(direct_path):
        target_file = direct_path
    elif media_str and os.path.isfile(media_str):
        target_file = media_str
    else:
        for cd in candidate_dirs:
            if not cd or not os.path.isdir(cd):
                continue
            for pn in possible_names:
                fp = os.path.join(cd, pn)
                if os.path.isfile(fp):
                    target_file = fp
                    break
            if target_file:
                break

    if not target_file:
        print(f"[MediaEngine] ⚠️ Arquivo de mídia não localizado no disco: url='{media_str}' | names={possible_names[:4]} | capture_folder='{capture_folder}'")
        return frames

    src_basename = os.path.basename(target_file)
    print(f"[MediaEngine] 🎬 Mídia localizada para análise visual da IA: {target_file}")

    # 3. Processamento de Vídeo (.mp4, .webm, .mkv, .mov, .avi)
    is_video = target_file.lower().endswith(('.mp4', '.mkv', '.webm', '.mov', '.avi'))
    if is_video:
        try:
            import cv2
            cap = cv2.VideoCapture(target_file)
            if cap.isOpened():
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                duration_sec = total_frames / fps if (fps > 0 and total_frames > 0) else 0.0

                v_start = float((req_data or {}).get('video_start') or 0.0)
                raw_end = (req_data or {}).get('video_end')
                v_end = float(raw_end) if (raw_end is not None and str(raw_end).strip() != '' and float(raw_end) > 0) else duration_sec
                if duration_sec > 0 and (v_end <= v_start or v_end > duration_sec):
                    v_end = duration_sec

                start_f = max(0, int(v_start * fps))
                end_f = min(total_frames - 1, int(v_end * fps)) if total_frames > 0 else 0
                clip_frames = max(1, end_f - start_f)
                clip_sec = max(1.0, (end_f - start_f) / fps) if fps > 0 else 10.0

                # Amostrar 8 a 12 frames nítidos (1280px) ao longo de TODO o trecho para capturar placar, lance e banner do autor do gol
                num_samples = 8 if clip_sec <= 8 else (10 if clip_sec <= 25 else 12)
                sample_pcts = [0.04 + (0.92 * i / max(1, num_samples - 1)) for i in range(num_samples)]

                for idx_s, p in enumerate(sample_pcts, 1):
                    frame_idx = min(total_frames - 1, start_f + int(clip_frames * p)) if total_frames > 0 else 0
                    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        h, w = frame.shape[:2]
                        new_w = min(1280, w)
                        new_h = int(h * (new_w / w))
                        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
                        ok, buf = cv2.imencode('.jpg', resized, [int(cv2.IMWRITE_JPEG_QUALITY), 86])
                        if ok:
                            b64_str = base64.b64encode(buf).decode('utf-8')
                            curr_time_sec = frame_idx / fps if fps > 0 else 0
                            frames.append({
                                "mimeType": "image/jpeg",
                                "data": b64_str,
                                "desc": f"Frame {idx_s}/{num_samples} ({curr_time_sec:.1f}s do vídeo '{src_basename}')",
                                "source_file": src_basename,
                            })
                cap.release()
                print(f"[MediaEngine] ✅ {len(frames)} frames HD cronológicos extraídos do vídeo: {src_basename} ({v_start:.1f}s -> {v_end:.1f}s)")
        except Exception as e:
            print(f"[MediaEngine] Erro ao extrair frames com OpenCV: {e}")
    else:
        # 4. Processamento de Imagem Estática (.png, .jpg, .webp, etc.)
        try:
            import cv2
            img = cv2.imread(target_file)
            if img is not None:
                h, w = img.shape[:2]
                new_w = min(1280, w)
                new_h = int(h * (new_w / w))
                resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
                ok, buf = cv2.imencode('.jpg', resized, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                if ok:
                    b64_str = base64.b64encode(buf).decode('utf-8')
                    frames.append({"mimeType": "image/jpeg", "data": b64_str, "desc": f"Imagem anexada ({src_basename})", "source_file": src_basename})
                    print(f"[MediaEngine] ✅ Imagem convertida para IA: {src_basename}")
        except Exception as e:
            print(f"[MediaEngine] Erro ao processar imagem: {e}")

    return frames

def build_multimodal_prompt(player_name, team_name, career_type, journalist, media_type, notes, post_author="", competition="", num_visual_frames=0, media_hint="", video_mode="none", has_match_sheet=False):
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
        sampled_comm_keys = random.sample(available_comm_keys, min(6, len(available_comm_keys)))
        sampled_comm_names = [PERSONAS[k]["name"] for k in sampled_comm_keys]
        comm_names_str = ", ".join(sampled_comm_names)
        author_voice = _build_persona_voice_guide([matched_key])
        comm_voices = _build_persona_voice_guide(sampled_comm_keys)
        author_instruction = (
            f"🎭 INCORPORAÇÃO ABSOLUTA DAS PERSONAS (OBRIGATÓRIO — PROIBIDO TEXTO GENÉRICO DE IA!):\n"
            f"1. A postagem principal do X/Twitter DEVE ser escrita 100% na voz real, temperamento, gírias e bordões de:\n{author_voice}\n"
            f"2. Os 3 comentários abaixo dela DEVEM ser de 3 personalidades DISTINTAS escolhidas desta lista, CADA UMA escrevendo EXATAMENTE como fala na vida real (usando seus bordões, humor, acidez ou empolgação característicos — NUNCA comentários genéricos iguais uns aos outros!):\n{comm_voices}"
        )
    else:
        sampled_keys = random.sample(p_keys, min(7, len(p_keys)))
        sampled_names = [PERSONAS[k]["name"] for k in sampled_keys]
        sampled_names_str = ", ".join(sampled_names)
        author_field_rule = f"Nome de um jornalista/personalidade escolhido EXCLUSIVAMENTE a partir deste subconjunto: {sampled_names_str}"
        comm_names_str = sampled_names_str
        all_voices = _build_persona_voice_guide(sampled_keys)
        author_instruction = (
            f"🎭 INCORPORAÇÃO ABSOLUTA DAS PERSONAS (OBRIGATÓRIO — PROIBIDO TEXTO GENÉRICO DE IA!):\n"
            f"Escolha o autor da postagem principal e 3 comentaristas DISTINTOS desta lista, fazendo CADA UM escrever 100% como fala na vida real (bordões, gírias, temperamento real):\n{all_voices}"
        )

    # Carregar contexto real profundo do save ativo
    c_ctx = get_career_media_context()
    active_season = str(c_ctx.get("active_season") or "2026")
    squad_list = c_ctx.get("squad", [])
    standings_list = c_ctx.get("standings", [])
    standings_str = ", ".join([
        f"{s.get('team_name')} ({i+1}º, {s.get('points')} pts, {s.get('goals_for', 0)} GP, {s.get('goals_against', 0)} GC)"
        for i, s in enumerate(standings_list)
    ]) if standings_list else f"{team_name} em campanha na temporada {active_season}"
    atk_def_facts_media = _build_competition_attack_defense_facts(standings_list, c_ctx.get("team_id"), team_name)
    # Formatar dados de finanças e mercado para o prompt multimodal
    fin = c_ctx.get("finances", {})
    t_budget_m = (fin.get("transfer_budget", 0.0) or 0.0) / 1e6
    spend_m = (fin.get("transfer_spend", 0.0) or 0.0) / 1e6
    rec_sign = ", ".join([f"{s.get('player_name')} (R$ {s.get('fee', 0)/1e6:.1f}M ex-{s.get('from_team_name')})" for s in c_ctx.get("record_signings", [])[:2]])
    rec_sale = ", ".join([f"{s.get('player_name')} (R$ {s.get('fee', 0)/1e6:.1f}M p/ {s.get('to_team_name')})" for s in c_ctx.get("record_sales", [])[:2]])

    # Busca aprofundada de atletas mencionados no relato do usuário (incluindo recém-contratados sem jogos!)
    notes_lower = (notes or "").lower()
    notes_norm = _norm_pt(notes)
    focus_player_info = []
    known_player_names = set()
    try:
        import database
        save_id_ctx = c_ctx.get("save_id", "carreira_ativa")
        team_id_ctx = c_ctx.get("team_id", 0)
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT DISTINCT player_name, position, overall_rating, appearances, goals, assists, avg_rating, season_year, team_name, competition_name
            FROM player_season_stats
            WHERE save_id = ? AND team_id = ?
        """, (save_id_ctx, team_id_ctx))
        all_db_players = [dict(r) for r in cur.fetchall()]

        active_squad_names_ctx = {p.get("name") for p in squad_list if p.get("name")}
        known_player_names.update(active_squad_names_ctx)

        cur.execute("SELECT DISTINCT player_name FROM transfers WHERE save_id = ? AND (to_team_id = ? OR from_team_id = ?) AND season_year = ?", (save_id_ctx, team_id_ctx, team_id_ctx, active_season))
        for tr in cur.fetchall():
            if tr["player_name"]:
                known_player_names.add(tr["player_name"])

        cur.execute("SELECT DISTINCT name, position, overall_rating, age, team_name FROM scout_live_players WHERE save_id = ? AND team_id = ?", (save_id_ctx, team_id_ctx))
        scout_players_rows = [dict(r) for r in cur.fetchall()]
        for sp in scout_players_rows:
            if sp.get("name"):
                known_player_names.add(sp["name"])

        players_map = {}
        for row in all_db_players:
            p_n = row["player_name"]
            if not p_n:
                continue
            known_player_names.add(p_n)
            comp_n = str(row.get("competition_name") or "Geral")
            if p_n not in players_map:
                players_map[p_n] = {
                    "name": p_n,
                    "position": row["position"],
                    "current_ovr": row["overall_rating"],
                    "seasons": [],
                    "comp_breakdown": [],
                    "total_apps": 0,
                    "total_goals": 0,
                    "total_assists": 0,
                    "ratings": []
                }
            if comp_n == "Geral":
                players_map[p_n]["total_apps"] += row.get("appearances", 0) or 0
                players_map[p_n]["total_goals"] += row.get("goals", 0) or 0
                players_map[p_n]["total_assists"] += row.get("assists", 0) or 0
                if row.get("avg_rating"):
                    players_map[p_n]["ratings"].append(row["avg_rating"])
                players_map[p_n]["seasons"].append(f"{row.get('season_year')}: {row.get('appearances', 0)}J, {row.get('goals', 0)}G, {row.get('assists', 0)}A, nota {row.get('avg_rating', 7.0)}")
            else:
                players_map[p_n]["comp_breakdown"].append(f"{row.get('season_year')} {comp_n}: {row.get('appearances', 0)}J, {row.get('goals', 0)}G, {row.get('assists', 0)}A")

        _common_player_tokens = {
            "silva", "santos", "souza", "sousa", "costa", "lima", "cruz", "neto", "junior",
            "filho", "alves", "gomes", "rocha", "dias", "reis", "melo", "moura", "nunes",
            "lopes", "ramos", "castro", "viana", "braga", "pinto", "faria", "vitoria",
            "santa", "campo", "jogo", "gols", "time", "clube", "casa", "fora", "serie",
            "copa", "final", "rodada", "estreia", "gabriel", "lucas", "pedro", "matheus",
            "rafael", "thiago", "bruno", "carlos", "paulo", "felipe", "andre", "daniel",
            "mercado", "lider", "campeao", "goleiro", "zagueiro", "lateral", "volante",
            "atacante", "meia", "tecnico", "treinador", "brasil", "brasileiro", "paulista",
            "carioca", "mineiro", "gaucho", "baiano", "pereira", "ferreira", "rodrigues",
            "almeida", "nascimento", "carvalho", "barbosa", "ribeiro", "martins", "cardoso",
            "teixeira", "mendes", "monteiro", "oliveira",
        }
        _notes_for_player = notes_norm
        _t_norm = _norm_pt(team_name).strip()
        if _t_norm and len(_t_norm) >= 3:
            _notes_for_player = re.sub(rf"\b{re.escape(_t_norm)}\b", " ", _notes_for_player)

        matched_focus_names = set()
        for p_name in sorted(known_player_names):
            p_norm = _norm_pt(p_name).strip()
            if not p_norm:
                continue
            if re.search(rf"\b{re.escape(p_norm)}\b", _notes_for_player):
                matched_focus_names.add(p_name)
                continue
            name_parts = [part for part in p_norm.split() if len(part) >= 5 and part not in _common_player_tokens]
            if any(re.search(rf"\b{re.escape(part)}\b", _notes_for_player) for part in name_parts):
                matched_focus_names.add(p_name)

        for p_name in sorted(matched_focus_names):
            p_stats = players_map.get(p_name)
            scout_row = next((sp for sp in scout_players_rows if sp.get("name") == p_name), None)

            cur.execute("""
                SELECT from_team_name, to_team_name, fee, transfer_date, transfer_type, season_year
                FROM transfers
                WHERE save_id = ? AND player_name = ?
                ORDER BY id DESC
            """, (save_id_ctx, p_name))
            t_history = [dict(r) for r in cur.fetchall()]

            cur.execute("""
                SELECT award_type, award_title, season_year, stat_value
                FROM player_awards
                WHERE save_id = ? AND player_name = ?
            """, (save_id_ctx, p_name))
            awards = [dict(r) for r in cur.fetchall()]

            t_desc = []
            for t in t_history:
                if t.get("transfer_type") == "BUY" or t.get("to_team_name") == team_name:
                    t_desc.append(f"Chegou em {t.get('transfer_date') or t.get('season_year')} vindo do {t.get('from_team_name')} por R$ {t.get('fee', 0)/1e6:.1f}M")
                elif t.get("transfer_type") == "SALE":
                    t_desc.append(f"Vendido para o {t.get('to_team_name')} em {t.get('transfer_date') or t.get('season_year')} por R$ {t.get('fee', 0)/1e6:.1f}M")

            award_desc = [f"{a.get('award_type')} ({a.get('season_year')}: {a.get('stat_value')})" for a in awards]
            pos_lbl = (p_stats or {}).get("position") or (scout_row or {}).get("position") or "N/D"
            ovr_lbl = (p_stats or {}).get("current_ovr") or (scout_row or {}).get("overall_rating") or "N/D"
            age_lbl = f" | Idade: {scout_row.get('age')} anos" if (scout_row and scout_row.get("age")) else ""

            if p_stats:
                avg_r = round(sum(p_stats["ratings"]) / len(p_stats["ratings"]), 2) if p_stats["ratings"] else 7.0
                comp_txt = f"\n  * Por Competição: {'; '.join(p_stats['comp_breakdown'][:8])}" if p_stats["comp_breakdown"] else ""
                focus_player_info.append(
                    f"DOSSIÊ COMPLETO DO ATLETA CITADO PELO USUÁRIO ('{p_name}'):\n"
                    f"  * Posição: {pos_lbl} | OVR: {ovr_lbl}{age_lbl}\n"
                    f"  * Chegada / Transferência: {'; '.join(t_desc) if t_desc else 'Atleta formado ou contratado pelo clube'}\n"
                    f"  * Total Histórico no Clube: {p_stats['total_apps']} partidas, {p_stats['total_goals']} gols, {p_stats['total_assists']} assistências, Nota média acumulada: {avg_r}\n"
                    f"  * Histórico por Temporada: {'; '.join(p_stats['seasons']) if p_stats['seasons'] else 'Ainda sem jogos oficiais registrados'}{comp_txt}\n"
                    f"  * Prêmios / Destaques: {'; '.join(award_desc) if award_desc else 'Nenhum'}"
                )
            else:
                focus_player_info.append(
                    f"DOSSIÊ COMPLETO DO ATLETA CITADO PELO USUÁRIO ('{p_name}'):\n"
                    f"  * Posição: {pos_lbl} | OVR: {ovr_lbl}{age_lbl}\n"
                    f"  * Chegada / Transferência: {'; '.join(t_desc) if t_desc else 'Atleta monitorado/vinculado no save'}\n"
                    f"  * Jogos pelo Clube até o momento: 0 partidas (recém-chegado ou ainda sem estreia registrada)\n"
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
    squad_str = "; ".join(squad_details) if squad_details else f"Elenco completo do {team_name}"
    recent_m_list = c_ctx.get("recent_matches", [])
    recent_str = ", ".join([f"{m.get('home_team_name')} {m.get('home_score')} x {m.get('away_score')} {m.get('away_team_name')} ({m.get('competition_name')})" for m in recent_m_list[:4]]) if recent_m_list else f"Partidas recentes na temporada {active_season}"
    upcoming_f_list = c_ctx.get("upcoming_fixtures", [])
    upcoming_str = ", ".join([f"{f.get('match_date')} - {f.get('competition_name')}: {f.get('home_team_name')} x {f.get('away_team_name')} ({f.get('mando')})" for f in upcoming_f_list[:3]]) if upcoming_f_list else "Próximos confrontos programados"

    detected_comp = detect_competition(notes, recent_m_list, upcoming_f_list, requested_comp=competition, active_season=active_season)

    has_visual_ev = bool(has_match_sheet or video_mode == "full_video_gemini" or num_visual_frames > 0)

    # Resolver dinamicamente QUAL partida do banco corresponde ao pedido (ou se a pauta é temática: contratação, jogador, tabela/chances, bastidores)
    target_match, target_reason, season_matches_asc = resolve_target_match_for_prompt(
        save_id=c_ctx.get("save_id", "carreira_ativa"),
        team_id=c_ctx.get("team_id", 0),
        team_name=team_name,
        notes=notes,
        media_hint=media_hint,
        active_season=active_season,
        known_player_names=known_player_names,
        has_visual_evidence=has_visual_ev,
    )

    topic_mode, topic_label = classify_editorial_topic(
        notes,
        media_hint=media_hint,
        has_visual_evidence=has_visual_ev,
        known_player_names=known_player_names,
        all_matches=season_matches_asc,
        team_id=c_ctx.get("team_id", 0),
        team_name=team_name,
    )
    if target_match is not None:
        topic_mode = "match"
        topic_label = "Cobertura de Partida"

    visual_blocks = []
    if has_match_sheet:
        visual_blocks.append("""
    📋 PRINT OFICIAL DA SÚMULA / FATOS DA PARTIDA ANEXADO (VERDADE ABSOLUTA):
    O treinador anexou o print da tela oficial de Súmula / Fatos da Partida do EA FC.
    - Leia TODOS os gols, minutos exatos, autores de AMBOS os times e a ordem cronológica exata diretamente dessa imagem!
    - Se o print mostrar quem abriu o placar, quem empatou, quem virou e os minutos, siga ISSO 100% à risca!""")

    if video_mode == "full_video_gemini":
        visual_blocks.append(f"""
    🎬 VÍDEO COMPLETO DA PARTIDA ANEXADO (COM ÁUDIO E TODOS OS SEGUNDOS CONTÍNUOS):
    Você está assistindo o VÍDEO INTEIRO enviado pelo treinador — NÃO são fotos soltas!
    ATENÇÃO MÁXIMA À CRONOLOGIA REAL DO VÍDEO (NUNCA INVENTE UMA HISTÓRIA DIFERENTE DO VÍDEO!):
    1. Assista o vídeo do primeiro ao último segundo observando o PLACAR NO HUD, o CRONÔMETRO e a NARRAÇÃO EM ÁUDIO.
    2. Reconstrua a ordem EXATA dos gols mostrados no vídeo: quem marcou o 1º gol (1x0 ou 0x1), quem fez o 2º gol (empate ou ampliação), quem fez o 3º e o 4º gol — se o adversário abriu o placar e o {team_name} buscou o empate/virada (ou vice-versa), descreva EXATAMENTE o que o vídeo mostra!
    3. Leia o BANNER/TARJA DE GOL do EA FC e ouça a narração para identificar os nomes reais de quem marcou os gols e em qual minuto.
    4. Jamais contradiga o vídeo que o leitor vai assistir logo abaixo da matéria!""")
    elif num_visual_frames > 0:
        visual_blocks.append(f"""
    EVIDÊNCIA VISUAL DA PARTIDA ({num_visual_frames} FRAMES HD CRONOLÓGICOS ANEXADOS):
    1. Leia com precisão o placar e o cronômetro no canto da tela em cada imagem.
    2. Procure o banner/tarja de gol do EA FC para identificar o autor do gol e o minuto.
    3. Respeite RIGOROSAMENTE a cronologia mostrada nas imagens — nunca contradiga o placar visto nos frames.""")
    elif not has_match_sheet:
        if topic_mode == "match":
            visual_blocks.append("""
    ATENÇÃO: Nenhum vídeo ou print da súmula foi anexado nesta solicitação. Baseie-se estritamente na PARTIDA-ALVO abaixo e no RELATO DO USUÁRIO.""")
        else:
            visual_blocks.append(f"""
    🎯 PAUTA TEMÁTICA SEM FOCO EM PARTIDA ({topic_label.upper()}):
    O usuário NÃO pediu cobertura de jogo nem enviou súmula/vídeo de partida. Baseie-se 100% no RELATO DO USUÁRIO e nos dados temáticos do aplicativo abaixo.""")

    visual_instruction = "\n".join(visual_blocks)

    # Blocos temáticos extras (Prognósticos & Chances / Mercado & Contratações)
    projections_block = ""
    if topic_mode in ("standings_chances", "editorial_open"):
        try:
            import database as _db_proj
            proj_data = _db_proj.get_competition_projections(c_ctx.get("save_id", "carreira_ativa"))
            if proj_data and proj_data.get("teams"):
                p_comp = proj_data.get("competition_name") or detected_comp
                detected_comp = p_comp
                p_round = proj_data.get("current_round", 0)
                p_tot = proj_data.get("total_rounds", 0)
                u_team_p = proj_data.get("user_team") or {}
                top_p_lines = []
                for t_row in proj_data.get("teams", [])[:10]:
                    top_p_lines.append(
                        f"  * {t_row.get('pos')}º {t_row.get('team_name')}: {t_row.get('points')} pts ({t_row.get('played')}J, SG {t_row.get('gd')}) | "
                        f"Título {t_row.get('title_pct')}% | Acesso/Classif {t_row.get('access_pct', t_row.get('g4_pct', 0))}% | "
                        f"Rebaixamento {t_row.get('relegation_pct', 0)}% ({t_row.get('diagnosis')})"
                    )
                u_summary = ""
                if u_team_p:
                    u_summary = (
                        f"POSIÇÃO DO {team_name.upper()}: {u_team_p.get('pos')}º lugar com {u_team_p.get('points')} pts em {u_team_p.get('played')} jogos | "
                        f"Chances -> Título: {u_team_p.get('title_pct')}% | Acesso/Vaga: {u_team_p.get('access_pct', u_team_p.get('g4_pct', 0))}% | "
                        f"Rebaixamento: {u_team_p.get('relegation_pct', 0)}% | Diagnóstico: {u_team_p.get('diagnosis')}\n"
                    )
                projections_block = (
                    f"\n[PROGNÓSTICOS & CHANCES OFICIAIS DE {p_comp.upper()} — RODADA {p_round}/{p_tot}]:\n"
                    f"{u_summary}" + "\n".join(top_p_lines)
                )
        except Exception as _pe:
            print(f"[MediaEngine] Erro ao carregar prognósticos para pauta: {_pe}")

    recent_signings_str = ", ".join([
        f"{s.get('player_name')} (ex-{s.get('from_team_name')}, R$ {(s.get('fee') or 0)/1e6:.1f}M, {s.get('transfer_date') or s.get('season_year')})"
        for s in (c_ctx.get("recent_signings") or [])[:8]
    ])

    if target_match:
        target_comp = target_match.get("competition_name") or detected_comp
        if target_comp:
            detected_comp = target_comp
        target_match_block = _format_single_match_sheet(
            target_match,
            label_prefix=f"🎯 PARTIDA-ALVO DO RELATO/VÍDEO ({target_reason})",
        )
        other_matches = [m for m in season_matches_asc if m.get("id") != target_match.get("id")][-5:]
        recent_str = ", ".join([
            f"{m.get('match_date')}: {m.get('home_team_name')} {m.get('home_score')} x {m.get('away_score')} {m.get('away_team_name')} ({m.get('competition_name')})"
            for m in reversed(other_matches)
        ]) if other_matches else "Sem outras partidas registradas."
        recent_matches_line = f"- Outras Partidas da Temporada (APENAS contexto histórico secundário — JAMAIS troque a partida-alvo solicitada pelo usuário por outra partida desta lista!): {recent_str}"
        editorial_rules_block = f"""    1. DIRETIVA SOBERANA DA PAUTA: Respeite 100% o jogo/tema que o usuário pediu acima em 'RELATO OFICIAL / INSTRUÇÃO EDITORIAL DO USUÁRIO' e o que aparece nos frames do vídeo anexado! Se o usuário pediu uma matéria sobre a estreia ou um jogo específico anterior (ex: 1ª rodada / jogo contra outro adversário), escreva ESTRITAMENTE sobre ESSE jogo (PARTIDA-ALVO acima), e JAMAIS substitua esse jogo pela partida mais recente do calendário!
    2. REGRA INVIOLÁVEL SOBRE AUTORES DE GOLS E QUEM JOGOU: Você SÓ PODE afirmar que um jogador marcou gol ou atuou na partida-alvo se pelo menos UMA destas 3 fontes confirmar:
       (A) O nome dele estiver LEGÍVEL nos frames do vídeo/imagem anexados; OU
       (B) Ele constar explicitamente em 'Autores de Gols Confirmados na Súmula DESTA partida' / 'Atletas Confirmados que Jogaram DESTA partida' acima; OU
       (C) O usuário tiver citado o nome dele no relato acima.
       PROIBIDO MISTURAR JOGOS OU CHUTAR ARTILHEIRO: NUNCA use autores de gols de OUTRA partida nem chute um nome do 'Raio-X dos Atletas' se não houver confirmação no vídeo, na súmula da partida-alvo ou no relato!
    3. COMPETIÇÃO E TEMPORADA DA MATÉRIA: O chapéu/categoria e a matéria DEVEM tratar da competição correta '{detected_comp}' e da temporada real '{active_season}'. NUNCA troque o ano da temporada para outro ano.
    4. Se for Pós-Jogo: Prenda-se estritamente aos fatos da partida-alvo, ao vídeo analisado e ao direcionamento do usuário.
    5. Se for Cobrança de Diretoria / Mercado / Bastidores: Foque na postura firme de {player_name} e nas necessidades do elenco do {team_name}.
    6. REGRA DE NOMES: O clube é SEMPRE '{team_name}' e o técnico é SEMPRE '{player_name}'."""
        json_opponent_hint = '"Nome do adversário citado ou identificado"'
        json_result_hint = '"win" ou "draw" ou "loss"'
        json_subtitle_hint = '"Linha fina (subtítulo) detalhando o resultado, a lesão ou a expectativa da rodada"'
    else:
        target_match_block = f"PAUTA TEMÁTICA EXCLUSIVA ({topic_label}): NÃO há partida-alvo porque o usuário NÃO pediu cobertura de jogo."
        recent_matches_line = f"- Contratações Recentes do Clube: {recent_signings_str or 'Sem chegadas recentes registradas'}" if topic_mode in ("transfer", "editorial_open") else "- Escopo da Pauta: Matéria temática exclusiva (sem vínculo com último jogo)."
        editorial_rules_block = f"""    1. 🎯 DIRETIVA SOBERANA DA PAUTA ({topic_label.upper()}): O núcleo ABSOLUTO da matéria e do post no X é EXCLUSIVAMENTE o que o usuário descreveu em 'RELATO OFICIAL / INSTRUÇÃO EDITORIAL DO USUÁRIO'.
    2. 🚫 PROIBIÇÃO ABSOLUTA DE FALAR DO ÚLTIMO JOGO: O usuário NÃO pediu matéria sobre a última partida! É TERMINANTEMENTE PROIBIDO transformar a matéria ou o post em resumo/cobertura do último jogo, citar placar de último jogo ou inventar história de partida que o usuário não pediu!
    3. CRUZAMENTO EXATO COM OS DADOS DO APP:
       - Se o tema for CONTRATAÇÃO / MERCADO: foque no reforço, clube de origem, valor da transferência, posição, OVR, impacto no elenco e orçamento do {team_name}.
       - Se o tema for DESEMPENHO DE JOGADOR NA TEMPORADA: foque nos números reais do atleta na temporada/clube (jogos, gols, assistências, nota média, prêmios, chegada), sem desviar para o último jogo.
       - Se o tema for TABELA E CHANCES / PROGNÓSTICOS: foque na classificação atual, pontos, saldo, disputa por título/acesso/Z4 e nas porcentagens oficiais de prognóstico acima.
       - Se o tema for BASTIDORES / DIRETORIA / PRÉ-JOGO: foque exatamente no assunto solicitado pelo treinador.
    4. COMPETIÇÃO E TEMPORADA DA MATÉRIA: Use a competição '{detected_comp}' e a temporada real '{active_season}' apenas quando pertinente ao tema.
    5. REGRA DE NOMES: O clube é SEMPRE '{team_name}' e o técnico é SEMPRE '{player_name}'."""
        json_opponent_hint = f'"{topic_label}"'
        json_result_hint = '"neutral"'
        json_subtitle_hint = f'"Linha fina (subtítulo) focada 100% em {topic_label}, sem mencionar placar de último jogo"'

    squad_names_only = ", ".join([str(p.get("name")) for p in squad_list[:22] if p.get("name")]) or f"Elenco do {team_name}"
    squad_line_for_prompt = (
        f"- Elenco da Partida: Use EXCLUSIVAMENTE os atletas confirmados na Súmula da PARTIDA-ALVO acima, identificados no vídeo/print ou citados pelo usuário. É TERMINANTEMENTE PROIBIDO citar qualquer outro jogador ou inventar história sobre contratações que não atuaram! (Lista apenas para ajudar a grafar nomes vistos/ouvidos no vídeo: {squad_names_only})"
        if topic_mode == "match"
        else f"- Raio-X dos Atletas do Elenco Atual (Estatísticas Acumuladas na Temporada): {squad_str}"
    )
    finance_line_for_prompt = (
        f"- Orçamento do Clube: R$ {t_budget_m:.1f}M"
        if topic_mode == "match"
        else f"- Mercado & Finanças: Orçamento R$ {t_budget_m:.1f}M | Gastos R$ {spend_m:.1f}M | Maiores Compras: {rec_sign} | Maiores Vendas: {rec_sale}"
    )

    prompt = f"""
    Você é o motor de inteligência e análise esportiva de 'Imersão Modo Carreira - EA SPORTS FC' e do portal 'ge / Siga La Pelota TV'.
    O usuário está jogando como {career_type} (Técnico: {player_name}, Clube: {team_name} — Temporada {active_season}).
    
    RELATO OFICIAL / INSTRUÇÃO EDITORIAL DO USUÁRIO (PRIORIDADE ABSOLUTA #1):
    "{notes}"
    {f'(Arquivo de mídia anexado: {media_hint})' if media_hint else ''}

    {visual_instruction}

    BASE DE DADOS REAIS CARREGADA NO APP (CRUZAMENTO COM O QUE O USUÁRIO PEDIU):
    - Clube: {team_name} | Técnico: {player_name} | Temporada Oficial Ativa: {active_season}
    - Competição Oficial Deste Evento / Matéria: {detected_comp}
    - {target_match_block}
    - Classificação Atual: {standings_str}
    {f'- {atk_def_facts_media}' if atk_def_facts_media else ''}
    {squad_line_for_prompt}
    {finance_line_for_prompt}
    {recent_matches_line}
    - Próximos Confrontos no Calendário: {upcoming_str}
    {projections_block}
    
    {focus_player_block}
    
    DIRETRIZES JORNALÍSTICAS OBRIGATÓRIAS (EQUILÍBRIO ENTRE RELATO, VÍDEO E BANCO DE DADOS):
{editorial_rules_block}
    
    {author_instruction}
    
    Retorne EXCLUSIVAMENTE um objeto JSON válido (sem formatação markdown ```json, apenas JSON puro):
    {{
      "opponent": {json_opponent_hint},
      "result": {json_result_hint},
      "rating": 8.0,
      "goals": 0,
      "assists": 0,
      "summary": "Resumo analítico rápido da pauta totalmente fiel aos dados e ao relato",
      "feed": [
        {{
          "author": {author_field_rule if matched_name else f'"{author_field_rule}"'},
          "body": "Texto contundente no estilo característico e com os bordões da personalidade, focado diretamente na pauta solicitada pelo usuário.",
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
              "text": "Terceiro comentário complementar sobre a repercussão no clube/campeonato"
            }}
          ]
        }}
      ],
      "newspaper": {{
        "headline": "Manchete impactante estilo Portal GE pelo jornalista selecionado ({journalist}) fiel aos dados e fatos relatados",
        "subtitle": {json_subtitle_hint},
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

    # Carregar contexto real do save ativo antes de resolver defaults
    c_ctx = get_career_media_context()
    active_season = str(req_data.get('season_year') or c_ctx.get('active_season') or '2026').strip()
    recent_m = c_ctx.get("recent_matches", [])
    upcoming_f = c_ctx.get("upcoming_fixtures", [])
    standings_m = c_ctx.get("standings", [])

    player_name = req_data.get('playerName') or req_data.get('manager_name') or req_data.get('coach_name') or ''
    if not player_name or player_name in ['Treinador', 'Roberto', 'Técnico', '']:
        player_name = c_ctx.get('manager_name') or 'Treinador'
    team_name = req_data.get('teamName') or req_data.get('club_name') or req_data.get('team_name') or ''
    if not team_name or team_name in ['Meu Clube', 'Clube', 'Time', '']:
        team_name = c_ctx.get('team_name') or 'Meu Clube'
    career_type = req_data.get('careerType', 'manager')
    journalist = req_data.get('journalist', 'André Rizek')
    post_author = req_data.get('postAuthor') or req_data.get('persona') or ''
    notes = req_data.get('notes') or req_data.get('prompt') or req_data.get('context') or ''
    user_api_key = str(req_data.get('userApiKey', '')).strip()
    req_comp = req_data.get('competition') or req_data.get('comp_name') or ''

    # Identificar competição ancorada na temporada real
    detected_comp = detect_competition(notes, recent_m, upcoming_f, requested_comp=req_comp, active_season=active_season)

    active_key = user_api_key if user_api_key else env_api_key
    
    # Se não tiver chave válida, usa o fallback inteligente
    if not active_key or len(active_key) < 15:
        print("[MediaEngine] Chave do Gemini indisponível ou vazia. Usando modo simulação enriquecido.")
        mock_res = generate_mock_analysis(media_type, player_name, team_name, career_type, journalist, notes, post_author, competition=detected_comp, active_season=active_season)
        mock_res["source"] = "mock"
        mock_res["api_error"] = "Chave Gemini não configurada. Usando gerador inteligente local."
        return mock_res

    try:
        # Preparar evidência visual completa: Print da Súmula (se anexado) + Vídeo Completo via Gemini Files API (ou fallback frames/imagem)
        vis_ev = prepare_visual_evidence_for_gemini(media_data, req_data, base_dir, active_key)
        media_hint = (
            vis_ev.get("source_file")
            or req_data.get("media_filename")
            or media_data
            or ""
        )

        prompt = build_multimodal_prompt(
            player_name, team_name, career_type, journalist, media_type, notes, 
            post_author, competition=detected_comp,
            num_visual_frames=vis_ev.get("frames_count", 0),
            media_hint=media_hint,
            video_mode=vis_ev.get("mode", "none"),
            has_match_sheet=vis_ev.get("has_match_sheet", False),
        )
        parts = [{"text": prompt}] + (vis_ev.get("parts") or [])

        models = [
            "gemini-3-flash-preview",
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-flash-lite-latest",
            "gemini-3.7-flash",
            "gemini-3.8-flash",
            "gemini-flash-latest",
        ]

        text_response = None
        used_model = None
        last_err = None
        req_timeout = 120 if vis_ev.get("mode") == "full_video_gemini" else 35

        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={active_key}"
            payload = {
                "contents": [{"parts": parts}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.75}
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'}
            )
            try:
                with urllib.request.urlopen(req, timeout=req_timeout) as response:
                    res_raw = response.read().decode('utf-8')
                    res_data = json.loads(res_raw)
                    text_response = res_data['candidates'][0]['content']['parts'][0]['text']
                    if text_response:
                        used_model = model
                        break
            except Exception as e:
                print(f"[MediaEngine] Tentativa com {model} falhou: {e}")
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
            
            # Ancorar estritamente a competição e temporada identificadas
            np['competition'] = detected_comp
            np['season_year'] = active_season
            np['club_name'] = team_name
            np['manager_name'] = player_name
            np['sidebar_widget_mode'] = c_ctx.get('sidebar_widget_mode', 'standings')
            np['sidebar_comp_name'] = c_ctx.get('sidebar_comp_name', '')
            np['sidebar_stage_label'] = c_ctx.get('sidebar_stage_label', '')
            np['standings_snippet'] = (c_ctx.get('sidebar_standings') or [])[:5]
            np['next_fixture'] = upcoming_f[0] if upcoming_f else None
            structured_data['newspaper'] = np

        structured_data["source"] = f"gemini:{used_model}" if used_model else "gemini"
        structured_data["api_error"] = None
        structured_data["video_mode"] = vis_ev.get("mode", "none")
        structured_data["has_match_sheet_image"] = bool(vis_ev.get("has_match_sheet"))
        structured_data["visual_frames_count"] = vis_ev.get("frames_count", 0)
        structured_data["visual_source_file"] = vis_ev.get("source_file", "")
        return structured_data

    except Exception as e:
        print(f"[MediaEngine] Erro na IA: {e}. Alternando para gerador inteligente local.")
        mock_res = generate_mock_analysis(media_type, player_name, team_name, career_type, journalist, notes, post_author, competition=detected_comp, active_season=active_season)
        mock_res["source"] = "mock"
        mock_res["api_error"] = str(e)
        return mock_res


def chat_with_sports_ai(messages, user_input, journalist="André Rizek", save_id="carreira_ativa", team_name="", manager_name="", user_api_key="", env_api_key="", media_url="", media_filename="", match_sheet_image="", video_start=0, video_end=0, base_dir=""):
    """
    Chat conversacional e iterativo com a IA Jornalista / Redator-Chefe de Esportes.
    Suporta Print da Súmula + Vídeo Completo via Gemini Files API + Personas autênticas
    e resolução dinâmica da partida-alvo solicitada pelo treinador.
    """
    import database
    ctx = get_career_media_context(save_id)
    team_name = ctx.get("team_name") or team_name or "Meu Clube"
    manager_name = ctx.get("manager_name") or manager_name or "Treinador"
    active_season = str(ctx.get("active_season") or "2026")
    active_key = user_api_key or env_api_key or ""

    vis_ev = {"parts": [], "mode": "none", "has_match_sheet": False, "frames_count": 0, "source_file": ""}
    if (media_url or media_filename or match_sheet_image) and active_key and len(active_key) >= 15:
        vis_ev = prepare_visual_evidence_for_gemini(
            media_url,
            {
                "video_start": video_start,
                "video_end": video_end,
                "media_filename": media_filename,
                "match_sheet_image": match_sheet_image,
            },
            base_dir or os.path.dirname(os.path.abspath(__file__)),
            active_key,
        )
    media_hint = vis_ev.get("source_file") or media_filename or media_url or ""
    target_match, target_reason, _all_m = resolve_target_match_for_prompt(
        save_id=save_id,
        team_id=ctx.get("team_id", 0),
        team_name=team_name,
        notes=user_input,
        media_hint=media_hint,
        active_season=active_season,
    )
    target_sheet_chat = (
        _format_single_match_sheet(target_match, label_prefix=f"🎯 PARTIDA-ALVO DO PEDIDO/VÍDEO ({target_reason})")
        if target_match
        else "Pauta aberta definida pelo treinador (sem trava em uma única partida)."
    )
    chat_persona_guide = _build_persona_voice_guide(["Craque_Neto", "Casimiro_Cazé", "Mauro_Cezar", "Galvao_Bueno", "Ale_Oliveira", "PVC"])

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

    # Próximos jogos e competições reais do save (com identificação de Final / Mata-Mata vs Pontos Corridos)
    upcoming_txt = []
    for f in ctx.get("upcoming_fixtures", [])[:5]:
        st_lbl = f.get("stage_name") or ""
        kind_tag = " [GRANDE FINAL • MATA-MATA]" if f.get("is_final") else (" [MATA-MATA ELIMINATÓRIO]" if f.get("is_knockout") else " [PONTOS CORRIDOS]")
        st_part = f" • {st_lbl}" if st_lbl else ""
        upcoming_txt.append(
            f"- {f.get('match_date')}: {f.get('home_team_name')} x {f.get('away_team_name')} ({f.get('competition_name')}{st_part}){kind_tag}"
        )
    standings_summary = ", ".join([
        f"{s.get('position', i+1)}º {s.get('team_name')} ({s.get('points', 0)} pts em {s.get('played', 0)}J, {s.get('goals_for', 0)} GP, {s.get('goals_against', 0)} GC - {s.get('competition_name', '')})"
        for i, s in enumerate(ctx.get("standings", [])[:6])
    ])
    atk_def_facts_chat = _build_competition_attack_defense_facts(ctx.get("standings", []), ctx.get("team_id"), team_name)

    # Montar contexto factual rico do save
    import game_config
    _game_label = game_config.get_game_label()
    career_prompt_context = f"""
=== CONTEXTO OFICIAL DO SAVE NA CARREIRA ({_game_label}) ===
- Clube: {team_name}
- Treinador: {manager_name} (referido como 'Professor {manager_name}' ou 'comandante')
- Temporada Ativa: {active_season}
- Jornalista/Veículo que está dialogando: {journalist} (Siga La Pelota News / Imprensa Esportiva)

- SAÚDE FINANCEIRA & MERCADO DA BOLA DO CLUBE:
  * Orçamento Livre para Transferências: R$ {t_budget_m:.1f} Milhões
  * Teto Folha Salarial Semanal: R$ {w_budget_k:.1f} Mil / semana
  * Avaliação do Clube (Valuation): R$ {valuation_m:.1f} Milhões
  * Receita Total na Temporada: R$ {rev_m:.1f} Milhões (Gastos em contratações: R$ {spend_m:.1f} Milhões)
  * Maiores Contratações da História: {'; '.join(signings_txt) if signings_txt else 'Nenhuma contratação registrada ainda'}
  * Maiores Vendas da História: {'; '.join(sales_txt) if sales_txt else 'Nenhuma venda registrada ainda'}

- Desempenho e Tabela Atual ({active_season}):
  * Situação do Clube: {ctx.get('stand_desc', f'Em campanha na temporada {active_season}')}
  * Classificação Atual: {standings_summary if standings_summary else f'Competição em andamento na temporada {active_season}'}
  {f'* {atk_def_facts_chat}' if atk_def_facts_chat else ''}

- PARTIDA-ALVO IDENTIFICADA PARA ESTA PAUTA:
{target_sheet_chat}

- Histórico Geral de Partidas Disputadas pelo {team_name} (APENAS referência — NÃO troque a partida-alvo por outro jogo!):
{chr(10).join(recent_matches_txt) if recent_matches_txt else f"Início de temporada {active_season} do {team_name}."}

- Próximos Jogos Agendados do {team_name}:
{chr(10).join(upcoming_txt) if upcoming_txt else "Próximos confrontos a definir no calendário."}

- Raio-X Detalhado dos Atletas do Elenco (Temporada Atual + Histórico Geral no Clube + Origem):
{chr(10).join(top_players_txt) if top_players_txt else "Elenco em preparação na temporada."}

- Confrontos Eliminatórios Atuais:
{chr(10).join(ko_info[:8]) if ko_info else "Sem mata-matas registrados ainda nesta temporada."}
"""

    system_instruction = f"""Você é {journalist}, um prestigiado jornalista e redator-chefe esportivo que acompanha o dia a dia do {team_name} na temporada {active_season}.
O seu interlocutor é o próprio técnico {manager_name}.
Ele está conversando com você para solicitar, ajustar ou aprofundar matérias jornalísticas de capa e posts para o feed das redes sociais.

DIRETRIZES FUNDAMENTAIS DE CONTEXTUALIZAÇÃO:
1. Responda no chat em tom profissional, descontraído e cúmplice com o treinador ("Professor", "Comandante", etc.).
2. DOMÍNIO TOTAL DOS DADOS DA CARREIRA: Sempre que o treinador citar um jogador, uma contratação, uma venda, finanças, lesão ou desempenho, você DEVE vasculhar a base de dados acima e incorporar dados reais e exatos na matéria (sempre respeitando o ano oficial da temporada ativa: {active_season}):
   - Se for sobre um jogador: cite quanto ele custou, de onde veio, quantos jogos/gols tem na temporada e quantos jogos/gols tem no total pelo clube, além de sua nota média.
   - Se for sobre contratação ou mercado: compare com as maiores contratações ou vendas da história do clube e cite os valores em milhões.
   - Se for sobre finanças ou diretoria: mencione o orçamento disponível de transferências, receitas e folha salarial.
   - Se for pós-jogo: cruze com a tabela de classificação e os confrontos reais da temporada {active_season}.
3. REGRA INVIOLÁVEL SOBRE PARTIDA-ALVO, AUTORES DE GOLS E QUEM JOGOU: Respeite 100% qual partida o treinador pediu e o vídeo anexado (JAMAIS troque a partida solicitada pela partida mais recente!). Você SÓ pode afirmar que um jogador marcou gol ou jogou na partida-alvo se: (A) o nome dele estiver legível nos frames do vídeo/imagem anexados, OU (B) ele constar na súmula da PARTIDA-ALVO acima, OU (C) o treinador tiver citado o nome dele no chat. NUNCA misture artilheiros de outro jogo nem chute nome a partir do Raio-X acumulado da temporada!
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
      {{"author": "Craque Neto", "handle": "@10neto", "text": "Comentário 100% na voz explosiva real do Craque Neto (ex: 'DIGA-SE DE PASSAGEM!', 'baita jogo!', 'pão com mortadela')"}},
      {{"author": "Casimiro (Cazé TV)", "handle": "@casimiro", "text": "Comentário 100% na voz carioca real do Cazé (ex: 'Meteu essa?!', 'meu padrinho', 'bizarro de bom')"}},
      {{"author": "Mauro Cezar", "handle": "@maurocezar", "text": "Comentário 100% no estilo crítico ácido real do Mauro Cezar (zero oba-oba, apontando detalhes táticos reais)"}}
    ]
  }}
}}

🎭 GUIA DE PERSONALIDADES REAIS (CADA COMENTARISTA DEVE FALAR EXATAMENTE COMO NA VIDA REAL):
{chat_persona_guide}
"""

    # Se houver chave Gemini, tenta chamar a API multimodal (com vídeo completo e/ou print da súmula!)
    if active_key and len(active_key) >= 15:
        try:
            # Montar histórico de mensagens para a API Gemini
            contents = []
            
            # Adicionar instrução e contexto no primeiro turno
            first_user_content = f"{system_instruction}\n\n{career_prompt_context}\n\nInstrução inicial do treinador: {user_input}"
            
            # Montar partes do turno final incluindo vídeo completo / print da súmula anexados
            final_user_parts = [{"text": user_input if (messages and len(messages) > 0) else first_user_content}]
            if vis_ev.get("parts"):
                final_user_parts.extend(vis_ev["parts"])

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
                contents.append({"role": "user", "parts": final_user_parts})
            else:
                contents.append({"role": "user", "parts": final_user_parts})

            models = [
                "gemini-3-flash-preview",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
                "gemini-flash-lite-latest",
                "gemini-3.7-flash",
                "gemini-3.8-flash",
                "gemini-flash-latest",
            ]
            text_response = None
            used_model = None
            req_timeout = 120 if vis_ev.get("mode") == "full_video_gemini" else 35
            for model in models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={active_key}"
                payload = {
                    "contents": contents,
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.75}
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode('utf-8'),
                    headers={'Content-Type': 'application/json'}
                )
                try:
                    with urllib.request.urlopen(req, timeout=req_timeout) as response:
                        res_raw = response.read().decode('utf-8')
                        res_data = json.loads(res_raw)
                        text_response = res_data['candidates'][0]['content']['parts'][0]['text']
                        if text_response:
                            used_model = model
                            break
                except Exception as e:
                    print(f"[MediaEngine] Tentativa com {model} falhou: {e}")
                    continue

            if text_response:
                cleaned = clean_json_response(text_response)
                parsed = json.loads(cleaned)
                parsed["source"] = f"gemini:{used_model}" if used_model else "gemini"
                parsed["video_mode"] = vis_ev.get("mode", "none")
                parsed["has_match_sheet_image"] = bool(vis_ev.get("has_match_sheet"))
                parsed["visual_frames_count"] = vis_ev.get("frames_count", 0)
                parsed["visual_source_file"] = vis_ev.get("source_file", "")
                for k_news in ("newspaper", "article"):
                    if isinstance(parsed.get(k_news), dict):
                        parsed[k_news]["sidebar_widget_mode"] = ctx.get("sidebar_widget_mode", "standings")
                        parsed[k_news]["sidebar_comp_name"] = ctx.get("sidebar_comp_name", "")
                        parsed[k_news]["sidebar_stage_label"] = ctx.get("sidebar_stage_label", "")
                        parsed[k_news]["standings_snippet"] = (ctx.get("sidebar_standings") or [])[:5]
                        parsed[k_news]["next_fixture"] = ctx.get("upcoming_fixtures", [None])[0] if ctx.get("upcoming_fixtures") else None
                return parsed
        except Exception as err:
            print(f"[MediaEngine] Erro na requisição Gemini para chat: {err}. Usando redator inteligente local.")

    # Gerador Contextual Local Inteligente (Fallback Completo)
    # Analisa as palavras-chave do treinador usando a temporada real ativa
    u_lower = (user_input or "").lower()
    comp_detected = detect_competition(
        user_input,
        ctx.get("recent_matches", []),
        ctx.get("upcoming_fixtures", []),
        active_season=active_season
    )

    is_reforcos_diretoria = any(w in u_lower for w in ["reforço", "reforcos", "contrata", "diretoria", "investimento", "peças", "elenco curto", "janela"])
    is_libertadores_geral = "libertad" in u_lower
    is_copa_geral = "copa do brasil" in u_lower or "copa br" in u_lower

    if is_reforcos_diretoria:
        headline = f"ALERTA NOS BASTIDORES: {manager_name.upper()} COBRA REFORÇOS DA DIRETORIA PARA SUSTENTAR RITMO DO {team_name.upper()}"
        subheadline = f"Com maratona decisiva de jogos em {active_season}, treinador exige peças pontuais para fortalecer o elenco nas competições do ano."
        category = f"Bastidores & Mercado • {active_season}"
        outlet = "Siga La Pelota • Exclusivo"
        body = f"""O momento esportivo do {team_name} dentro de campo exige atenção máxima, e nos corredores do clube o clima é de cobrança por qualificação. O técnico {manager_name} deixou clara a necessidade de investimentos pontuais no elenco.

Segundo apuração, a comissão técnica identificou setores carentes e solicitou à diretoria movimentações ágeis no mercado da bola para suportar o ritmo competitivo de {active_season}.

A expectativa agora recai sobre a cúpula de futebol do {team_name}. Para atingir todos os objetivos traçados na temporada {active_season}, a chegada de reforços é tratada como prioridade."""
        quote = f"\"O calendário exige intensidade e não podemos nos acomodar. Precisamos qualificar o grupo para suportar essa maratona.\" — {manager_name}"
        chat_msg = f"Pauta forte, professor! Escrevi uma matéria de bastidores destacando sua cobrança por reforços à diretoria do {team_name} na temporada {active_season}."
        tweet = f"Cobrança no vestiário! {manager_name} pede reforços à diretoria do {team_name} para sustentar o ritmo forte em {active_season}. Concorda, torcedor? 💼📋 #{team_name.replace(' ', '')} #MercadoDaBola"

    elif is_libertadores_geral:
        headline = f"FOCO NA AMÉRICA: {team_name.upper()} ACELERA PREPARAÇÃO NA CONMEBOL LIBERTADORES {active_season}"
        subheadline = f"Sob o comando de {manager_name}, equipe vive momento especial no torneio mais cobiçado do continente."
        category = f"CONMEBOL Libertadores {active_season}"
        outlet = "Siga La Pelota • Libertadores"
        body = f"""A torcida do {team_name} respira a atmosfera única da CONMEBOL Libertadores {active_season}. O time comandado por {manager_name} trabalha com concentração total visando avançar na competição.

A comissão técnica ajusta a parte tática e mental do elenco, sabendo que duelos sul-americanos são decididos nos detalhes e na imposição do ritmo de jogo.

Com o estádio prometendo pulsar nos momentos decisivos, o {team_name} quer fazer história entre os grandes clubes do continente em {active_season}."""
        quote = f"\"Chegamos até aqui com muito mérito e agora é jogar com o coração e com a cabeça no lugar.\" — {manager_name}"
        chat_msg = f"Perfeito, professor! Projetei a caminhada do {team_name} na Libertadores {active_season}, ressaltando o foco e a união do grupo!"
        tweet = f"Foco total na América! O {team_name} de {manager_name} acelera a preparação na Libertadores {active_season}! 🏆✨ #{team_name.replace(' ', '')} #Libertadores"

    elif is_copa_geral:
        headline = f"MATA-MATA EM CHAMAS: {team_name.upper()} PROJETA DECISÃO NA COPA DO BRASIL {active_season}"
        subheadline = f"Com premiação milionária e vaga em jogo, esquadrão de {manager_name} afia estratégia para avançar no torneio nacional."
        category = f"Copa do Brasil {active_season}"
        outlet = "Siga La Pelota • Copa do Brasil"
        body = f"""A Copa do Brasil {active_season} não dá margem para erros, e o {team_name} sabe disso melhor do que ninguém. Sob o comando de {manager_name}, a equipe prepara uma estratégia aguerrida para o confronto eliminatório.

Com intensidade e entrega coletiva, o elenco busca transformar o apoio da arquibancada em combustível para garantir a classificação e engordar os cofres do clube.

A comissão técnica mantém o foco total nos detalhes táticos para fazer uma campanha memorável no torneio mais democrático do país."""
        quote = f"\"A Copa do Brasil não perdoa desatenção. Vamos com tudo em busca da classificação.\" — {manager_name}"
        chat_msg = f"Entendido, professor! Foquei totalmente no desafio do {team_name} na Copa do Brasil {active_season}."
        tweet = f"Mata-mata pegando fogo! O {team_name} de {manager_name} vai com tudo na Copa do Brasil {active_season}! 🇧🇷🔥 #{team_name.replace(' ', '')} #CopaDoBrasil"

    else:
        stand_info = ctx.get("stand_desc") or f"em disputa na temporada {active_season}"
        headline = f"MOMENTO DO {team_name.upper()}: {manager_name.upper()} COMANDA PROJETO COMPETITIVO EM {active_season}"
        subheadline = f"Em foco na {comp_detected}, equipe ajusta engrenagem tática e mobiliza a torcida para os desafios da temporada {active_season}."
        category = comp_detected
        outlet = f"Siga La Pelota • Análise Especial por {journalist}"
        body = f"""O trabalho de {manager_name} à frente do {team_name} ganha corpo na temporada {active_season}. Atualmente {stand_info}, a equipe demonstra organização coletiva e ambição dentro de campo.

Sobre a pauta levantada nos bastidores: {user_input.strip() if user_input else 'o grupo segue focado na evolução tática rodada a rodada'}. A comissão técnica acompanha de perto o rendimento físico e técnico de cada peça do elenco.

Com a torcida abraçando o projeto em {active_season}, o {team_name} mira uma sequência consistente para brigar pelos seus principais objetivos no calendário."""
        quote = f"\"O trabalho diário e a entrega de cada jogador são o combustível que sustenta o nosso projeto no {team_name}.\" — {manager_name}"
        chat_msg = f"Olá, professor {manager_name}! Preparei uma matéria editorial completa sobre o momento do {team_name} na temporada {active_season} ({comp_detected}). Veja o rascunho abaixo e me diga se quer ajustar algum detalhe!"
        tweet = f"Olho no {team_name} em {active_season}! Trabalho consistente de {manager_name} na {comp_detected} movimenta a torcida! 👏🏼⚽ #{team_name.replace(' ', '')} #Futebol{active_season}"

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
            "competition": comp_detected,
            "season_year": active_season,
            "club_name": team_name,
            "manager_name": manager_name,
            "body": body,
            "quote": quote,
            "tags": [f"#{team_name.replace(' ', '')}", f"#{category.replace(' ', '')}", f"#Futebol{active_season}"]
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
            "competition": comp_detected,
            "season_year": active_season,
            "club_name": team_name,
            "manager_name": manager_name,
            "body": body,
            "quote": quote,
            "caption": f"{team_name} em campo • Temporada {active_season}",
            "sidebar_widget_mode": ctx.get("sidebar_widget_mode", "standings"),
            "sidebar_comp_name": ctx.get("sidebar_comp_name", ""),
            "sidebar_stage_label": ctx.get("sidebar_stage_label", ""),
            "standings_snippet": (ctx.get("sidebar_standings") or [])[:5],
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

