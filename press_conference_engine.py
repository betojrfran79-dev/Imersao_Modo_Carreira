import os
import json
import urllib.request
import urllib.error
import media_engine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def get_gemini_api_key():
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return os.environ.get("GEMINI_API_KEY", "")


def get_full_press_context(save_id="carreira_ativa"):
    """
    Retorna o contexto 100% real e dinâmico da carreira ativa conectado ao banco de dados:
    Clube atual, Técnico atual, Temporada ativa, Tabela real, Últimos Jogos e Elenco real.
    """
    media_ctx = media_engine.get_career_media_context(save_id)

    team_name = media_ctx.get("team_name") or "Seu Clube"
    team_id = int(media_ctx.get("team_id") or 0)
    manager_name = media_ctx.get("manager_name") or "Treinador"
    active_season = str(media_ctx.get("active_season") or "2026")
    sponsors = media_ctx.get("sponsors", []) or []

    recent_matches = media_ctx.get("recent_matches", []) or []
    standings = media_ctx.get("standings", []) or []
    top_performers = media_ctx.get("top_performers", []) or []
    if not top_performers:
        top_performers = (media_ctx.get("squad", []) or [])[:10]

    last_match = recent_matches[0] if recent_matches else {
        "home_team_name": team_name,
        "away_team_name": "Adversário",
        "home_score": 0,
        "away_score": 0,
        "match_date": "",
        "competition_name": f"Temporada {active_season}",
    }

    t_low = team_name.lower()
    user_stand = next(
        (s for s in standings if (team_id and int(s.get("team_id") or 0) == team_id) or (t_low and t_low in str(s.get("team_name", "")).lower())),
        None,
    )
    if user_stand:
        comp_lbl = user_stand.get("competition_name") or f"Campeonato {active_season}"
        pos_lbl = user_stand.get("position") or "-"
        stand_summary = (
            f"{pos_lbl}º colocado no {comp_lbl} ({active_season}) com {user_stand.get('points', 0)} pontos em "
            f"{user_stand.get('played', 0)} rodadas ({user_stand.get('wins', 0)}V, {user_stand.get('draws', 0)}E, {user_stand.get('losses', 0)}D)"
        )
    else:
        stand_summary = media_ctx.get("stand_desc") or f"Em campanha na temporada {active_season}"

    upcoming_fixtures = media_ctx.get("upcoming_fixtures", []) or []
    next_match = upcoming_fixtures[0] if upcoming_fixtures else None

    return {
        "save_id": save_id,
        "team_name": team_name,
        "team_id": team_id,
        "manager_name": manager_name,
        "manager_titles": media_ctx.get("trophies_summary") or f"Comandante do {team_name}",
        "active_season": active_season,
        "standings_summary": stand_summary,
        "sponsors": sponsors,
        "last_match": last_match,
        "next_match": next_match,
        "standings": standings[:6],
        "top_performers": top_performers,
        "press_scene_image": "/assets/coletiva/coletiva_press_scene.jpg",
        "reporter_image": "/assets/coletiva/reporter_sigalapelota.jpg",
    }


def _format_top_performers_text(top_p):
    items = []
    for p in (top_p or [])[:5]:
        nm = p.get("name") or p.get("player_name") or ""
        if not nm:
            continue
        g = int(p.get("goals") or 0)
        a = int(p.get("assists") or 0)
        rt = float(p.get("avg_rating") or p.get("rating") or 0)
        parts = []
        if g > 0:
            parts.append(f"{g} gols")
        if a > 0:
            parts.append(f"{a} assistências")
        if rt > 0:
            parts.append(f"nota {rt:.1f}")
        items.append(f"{nm} ({', '.join(parts)})" if parts else nm)
    return ", ".join(items) if items else "elenco titular em evolução na temporada"


def _format_sponsors_text(sponsors):
    if not sponsors:
        return "Patrocinadores oficiais do clube"
    return ", ".join(f"{s.get('brand_name', 'Parceiro')} ({s.get('slot_type', '')})" for s in sponsors[:4])


def call_gemini_json(prompt, system_instruction="", api_key=""):
    key = api_key or get_gemini_api_key()
    if not key:
        raise ValueError("Chave de API do Gemini não configurada.")

    models = [
        "gemini-3-flash-preview",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.7-flash",
        "gemini-flash-latest",
    ]
    full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": full_prompt}],
            }
        ],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.4,
        },
    }

    data = json.dumps(payload).encode("utf-8")
    last_err = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                txt = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                return json.loads(txt)
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"Modelos Gemini indisponíveis na Coletiva: {last_err}")


def generate_press_questions_with_gemini(save_id="carreira_ativa"):
    """
    Gera 3 perguntas jornalísticas afiadas da SigaLaPelota TV baseadas
    rigorosamente nos dados reais do clube, técnico e temporada ativos no save.
    """
    ctx = get_full_press_context(save_id)
    team = ctx["team_name"]
    mgr = ctx["manager_name"]
    season = ctx["active_season"]
    last_m = ctx["last_match"]
    top_p = ctx.get("top_performers", [])
    perf_txt = _format_top_performers_text(top_p)
    spons_txt = _format_sponsors_text(ctx.get("sponsors", []))

    sys_inst = f"""Você é a equipe de jornalismo esportivo da SigaLaPelota TV cobrindo a coletiva oficial do {team}, comandado pelo técnico {mgr}.
Você formula 3 perguntas jornalísticas altamente inteligentes, contundentes e profissionais, conectadas DIRETAMENTE aos números reais da temporada {season}:
1. Pergunta 1: Sobre o momento na tabela ({ctx['standings_summary']}) e o desempenho na última partida.
2. Pergunta 2: Sobre os atletas mais decisivos do elenco atual do {team} ({perf_txt}).
3. Pergunta 3: Sobre o equilíbrio tático, gestão do elenco e objetivos da temporada {season}.

Responda EXCLUSIVAMENTE em formato JSON com o seguinte schema:
{{
  "questions": [
    {{
      "id": 1,
      "reporter_name": "Lucas Silveira (SigaLaPelota TV)",
      "topic": "Campanha & Tática",
      "question": "texto completo da pergunta 1"
    }},
    {{
      "id": 2,
      "reporter_name": "Camila Duarte (SigaLaPelota TV)",
      "topic": "Destaques do Elenco",
      "question": "texto completo da pergunta 2"
    }},
    {{
      "id": 3,
      "reporter_name": "Renato Peixoto (SigaLaPelota TV)",
      "topic": "Gestão & Sequência",
      "question": "texto completo da pergunta 3"
    }}
  ]
}}"""

    nm = ctx.get("next_match")
    if nm:
        nm_stage = nm.get("stage_name") or ""
        nm_kind = "GRANDE FINAL (MATA-MATA)" if nm.get("is_final") else ("MATA-MATA ELIMINATÓRIO" if nm.get("is_knockout") else "PONTOS CORRIDOS")
        next_match_line = f"{nm.get('home_team_name')} x {nm.get('away_team_name')} ({nm.get('competition_name')} • {nm_stage} [{nm_kind}] - Data: {nm.get('match_date')})"
    else:
        next_match_line = "Próximo confronto a definir no calendário"

    prompt = f"""DADOS REAIS DO SAVE ATIVO ({season}):
Clube: {team}
Técnico: {mgr} ({ctx['manager_titles']})
Campanha Real {season}: {ctx['standings_summary']}
Última Partida: {last_m.get('home_team_name')} {last_m.get('home_score')} x {last_m.get('away_score')} {last_m.get('away_team_name')} ({last_m.get('competition_name')} - Data: {last_m.get('match_date')})
Próxima Partida Agendada: {next_match_line}
Destaques Reais do Elenco: {perf_txt}
Patrocinadores do Clube: {spons_txt}

Elabore as 3 perguntas de alto nível jornalístico para o técnico {mgr}. Se a próxima partida for uma FINAL ou MATA-MATA, aborde diretamente o peso decisivo desse duelo eliminatório (jamais trate mata-mata como jogo de 3 pontos)."""

    try:
        res = call_gemini_json(prompt, sys_inst)
        questions = res.get("questions", [])
        if len(questions) >= 3:
            return questions
    except Exception as e:
        print(f"[PressEngine] Fallback perguntas devido a: {e}")

    opp_last = last_m.get("away_team_name") if last_m.get("home_team_name") == team else last_m.get("home_team_name")
    if nm and nm.get("is_final"):
        q3_text = f"Professor {mgr}, o {team} agora tem pela frente a {nm.get('stage_name') or 'Final'} do {nm.get('competition_name')} contra o {nm.get('opponent_name') or 'adversário'}. Como a comissão técnica prepara o elenco mental e taticamente para essa decisão de título?"
    elif nm and nm.get("is_knockout"):
        q3_text = f"Professor {mgr}, vem aí um duelo eliminatório pela {nm.get('competition_name')} ({nm.get('stage_name') or 'Mata-Mata'}) diante do {nm.get('opponent_name') or 'adversário'}. O que muda no plano de jogo do {team} para uma partida de mata-mata?"
    else:
        q3_text = f"Com a sequência exigente de jogos na temporada {season}, qual é a estratégia da comissão técnica do {team} para equilibrar intensidade física e consistência defensiva?"
    return [
        {
            "id": 1,
            "reporter_name": "Lucas Silveira (SigaLaPelota TV)",
            "topic": "Campanha & Tática",
            "question": f"Professor {mgr}, o {team} segue sua caminhada na temporada {season} ({ctx['standings_summary']}) após o duelo de {last_m.get('home_score')} x {last_m.get('away_score')} diante do {opp_last}. Como você avalia o amadurecimento tático da equipe para os próximos compromissos?",
        },
        {
            "id": 2,
            "reporter_name": "Camila Duarte (SigaLaPelota TV)",
            "topic": "Destaques do Elenco",
            "question": f"Professor {mgr}, olhando para o rendimento individual do elenco atual ({perf_txt}), qual tem sido a chave no dia a dia de treinos para extrair o melhor desempenho desses atletas no {team}?",
        },
        {
            "id": 3,
            "reporter_name": "Renato Peixoto (SigaLaPelota TV)",
            "topic": "Decisão & Sequência" if (nm and nm.get("is_knockout")) else "Gestão & Sequência",
            "question": q3_text,
        },
    ]


def react_and_generate_news_with_gemini(coach_answer, question_text, save_id="carreira_ativa"):
    """
    Envia a resposta livre (áudio transcrito ou texto) do técnico ativo para o Gemini,
    gerando reação do repórter, matéria completa e repercussão no X/Twitter.
    """
    ctx = get_full_press_context(save_id)
    team = ctx["team_name"]
    mgr = ctx["manager_name"]
    season = ctx["active_season"]
    last_m = ctx["last_match"]
    perf_txt = _format_top_performers_text(ctx.get("top_performers", []))
    spons_txt = _format_sponsors_text(ctx.get("sponsors", []))

    sys_inst = f"""Você é o motor de jornalismo esportivo e inteligência artificial da SigaLaPelota TV.
Você recebeu a declaração LITERAL do treinador {mgr} (técnico do {team}) na coletiva.
Sua missão é:
1. Reagir em nome do repórter da SigaLaPelota TV às palavras exatas do técnico.
2. Escrever a reportagem jornalística completa no estilo oficial do portal Siga La Pelota News, citando exclusivamente o clube {team}, o técnico {mgr} e atletas reais do elenco ({perf_txt}).
3. Gerar EXATAMENTE 4 comentários das personalidades esportivas reais:
   - Galvão Bueno (Avatar: /assets/avatars/galvao.png)
   - Pedrinho (Avatar: /assets/avatars/pedrinho.png)
   - Craque Neto (Avatar: /assets/avatars/neto.png)
   - Mauro Cezar (Avatar: /assets/avatars/Mauro_Cezar.jpg)

Responda EXCLUSIVAMENTE em formato JSON com o seguinte schema:
{{
  "reporter_reaction": "Comentário direto do repórter da SigaLaPelota TV analisando a declaração de {mgr}.",
  "headline": "Manchete impactante com frase entre aspas dita pelo treinador",
  "subtitle": "Subtítulo editorial detalhando a campanha e o momento do {team}",
  "lead_paragraph": "Primeiro parágrafo jornalístico integrando a resposta e a campanha do {team} na temporada {season}",
  "quote_box": "Frase textual mais forte dita por {mgr}",
  "tactical_paragraph": "Segundo parágrafo detalhando o posicionamento tático e citando atletas reais do {team}",
  "sidebar_info": "Resumo real da campanha do {team} em {season}",
  "social_post_text": "Texto oficial da SigaLaPelota TV para o X/Twitter",
  "celebrity_reactions": [
    {{ "name": "Galvão Bueno", "role": "Narrador Histórico", "avatar": "/assets/avatars/galvao.png", "comment": "..." }},
    {{ "name": "Pedrinho", "role": "Comentarista Tático", "avatar": "/assets/avatars/pedrinho.png", "comment": "..." }},
    {{ "name": "Craque Neto", "role": "Os Donos da Bola", "avatar": "/assets/avatars/neto.png", "comment": "..." }},
    {{ "name": "Mauro Cezar", "role": "Jornalista Crítico", "avatar": "/assets/avatars/Mauro_Cezar.jpg", "comment": "..." }}
  ]
}}"""

    prompt = f"""DADOS REAIS DA COLETIVA:
Clube: {team}
Técnico: {mgr}
Temporada: {season}
Momento Real: {ctx['standings_summary']}
Último Jogo: {last_m.get('home_team_name')} {last_m.get('home_score')} x {last_m.get('away_score')} {last_m.get('away_team_name')} ({last_m.get('competition_name')})
Destaques Reais do Elenco: {perf_txt}
Patrocinadores Atuais: {spons_txt}

PERGUNTA FEITA PELO REPÓRTER DA SIGALAPELOTA TV:
"{question_text}"

RESPOSTA DO TÉCNICO {mgr.upper()}:
"{coach_answer}" """

    try:
        return call_gemini_json(prompt, sys_inst)
    except Exception as e:
        print(f"[PressEngine] Fallback notícia devido a: {e}")
        clean_ans = coach_answer.strip()
        short_quote = clean_ans[:90] + "..." if len(clean_ans) > 90 else clean_ans
        return {
            "reporter_reaction": f"Excelente colocação, Professor {mgr}. O vestiário do {team} transmite exatamente essa convicção na temporada {season}.",
            "headline": f"{mgr} analisa momento do {team}: \"{short_quote}\"",
            "subtitle": f"Em coletiva transmitida pela SigaLaPelota TV, treinador detalha plano de jogo do {team} em {season}.",
            "lead_paragraph": f"O {team} de {mgr} segue focado nos objetivos da temporada {season}. Em entrevista coletiva oficial, o comandante destacou a postura da equipe ({ctx['standings_summary']}).",
            "quote_box": f"\"{clean_ans}\"",
            "tactical_paragraph": f"Apoiado nos principais nomes do elenco ({perf_txt}), o {team} busca consolidar seu padrão tático e manter regularidade na sequência da temporada.",
            "sidebar_info": f"{team} ({season}): {ctx['standings_summary']}.",
            "social_post_text": f"COLETIVA! 🎙️ {mgr} abre o jogo na SigaLaPelota TV sobre o momento do {team}: \"{short_quote}\".",
            "celebrity_reactions": [
                {"name": "Galvão Bueno", "role": "Narrador Histórico", "avatar": "/assets/avatars/galvao.png", "comment": f"\"Haja coração, amigos! {mgr} falando com firmeza e clareza sobre o projeto do {team}!\""},
                {"name": "Pedrinho", "role": "Comentarista Tático", "avatar": "/assets/avatars/pedrinho.png", "comment": f"\"Muito lúcido o {mgr} ao ressaltar: '{short_quote}'. A organização sem bola do {team} reflete exatamente esse discurso.\""},
                {"name": "Craque Neto", "role": "Os Donos da Bola", "avatar": "/assets/avatars/neto.png", "comment": f"\"Garotinho, o {mgr} falou com autoridade na coletiva do {team}! É assim que se posiciona um treinador!\""},
                {"name": "Mauro Cezar", "role": "Jornalista Crítico", "avatar": "/assets/avatars/Mauro_Cezar.jpg", "comment": f"\"Pés no chão e foco no trabalho. {mgr} foi objetivo ao avaliar o estágio atual do {team}.\""},
            ],
        }
