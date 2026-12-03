# -*- coding: utf-8 -*-
"""
Gerador de Snapshot 100% Autônomo e Idêntico ao App para Compartilhamento Web com Amigos
- Inline completo de CSS, JS, Locales e Dados da Carreira (Zero dependência de servidor ou arquivos locais)
- Remove telas de setup/onboarding, configurações administrativas, estúdio de minifaces, mídias sociais e equipe de scout
- Oculta reuniões/negociações da diretoria em finanças, mantendo a visualização completa de patrocínios, saldo financeiro, elenco, etc.
- Fallback universal para escudos e fotos em SVG inline para evitar qualquer ícone ou imagem quebrada (ERR_FILE_NOT_FOUND)
"""
import os
import re
import json
import base64
import urllib.request
import traceback
import database
import fcm_resolver

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_URL = "http://127.0.0.1:8000"
DESKTOP_DIR = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Desktop")

# SVG Fallbacks inline (Data URIs que nunca falham na rede nem em file:///)
DEFAULT_CREST_SVG = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 24 24' fill='%230f172a' stroke='%2338bdf8' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/></svg>"
DEFAULT_FACE_SVG = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 24 24' fill='%230f172a' stroke='%2394a3b8' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2'/><circle cx='12' cy='7' r='4'/></svg>"

def fetch_json(endpoint, timeout=25):
    url = f"{SERVER_URL}{endpoint}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get_base64_image(file_path):
    if os.path.exists(file_path):
        try:
            with open(file_path, "rb") as f:
                data = base64.b64encode(f.read()).decode("utf-8")
                ext = os.path.splitext(file_path)[1].lower().replace(".", "")
                mime = "image/png" if ext == "png" else ("image/jpeg" if ext in ["jpg", "jpeg"] else "image/svg+xml")
                return f"data:{mime};base64,{data}"
        except Exception:
            pass
    return None

def generate_shared_app_snapshot(save_id="carreira_ativa", output_filename="compartilhar_carreira_madureira.html"):
    print("==================================================")
    print("  GERADOR DE COMPARTILHAMENTO DE CARREIRA (STANDALONE)")
    print("==================================================")
    
    # 1. Coleta de dados das APIs
    print("\n[1/5] Coletando payloads de dados de todas as abas...")
    api_cache = {}
    
    # Buscar lista de temporadas disponíveis
    seasons_list = ["2026", "2027", "2028", "2029", "2030"]
    try:
        seasons_resp = fetch_json(f"/api/seasons?save_id={save_id}", timeout=10)
        api_cache[f"/api/seasons?save_id={save_id}"] = seasons_resp
        api_cache["/api/seasons"] = seasons_resp
        if isinstance(seasons_resp, dict) and "seasons" in seasons_resp:
            seasons_list = [str(s.get("season_year")) for s in seasons_resp["seasons"] if s.get("season_year")]
    except Exception as e:
        print(f"  - Aviso ao buscar seasons: {e}")

    primary_endpoints = [
        f"/api/dashboard?save_id={save_id}",
        "/api/dashboard",
        f"/api/manager?save_id={save_id}",
        "/api/manager",
        f"/api/calendar?save_id={save_id}",
        "/api/calendar",
        f"/api/standings/current?save_id={save_id}",
        "/api/standings/current",
        f"/api/projections",
        f"/api/prognosticos?save_id={save_id}",
        "/api/prognosticos",
        f"/api/squad/detailed?save_id={save_id}",
        "/api/squad/detailed",
        f"/api/squad/detailed?save_id={save_id}&comp_name=TODAS&season_year=GERAL",
        f"/api/squad/detailed?comp_name=TODAS&season_year=GERAL",
        f"/api/transfers?save_id={save_id}",
        "/api/transfers",
        f"/api/transfers?save_id={save_id}&season_year=GERAL",
        "/api/transfers?season_year=GERAL",
        f"/api/finances?save_id={save_id}",
        "/api/finances",
        f"/api/hall-of-fame?save_id={save_id}",
        "/api/hall-of-fame",
        f"/api/opponents?save_id={save_id}",
        "/api/opponents",
        f"/api/sponsorships/dashboard?save_id={save_id}",
        f"/api/sponsorships/dashboard?save_id={save_id}&allow_negotiation=false",
        "/api/sponsorships/dashboard",
        f"/api/youth/players?save_id={save_id}",
        "/api/youth/players",
        f"/api/squad-audit?save_id={save_id}",
        "/api/squad-audit",
        "/api/settings",
        "/api/setup/status",
        "/api/sync/import_desktop",
    ]

    for ep in primary_endpoints:
        try:
            timeout = 30 if "hall-of-fame" in ep else 12
            data = fetch_json(ep, timeout=timeout)
            api_cache[ep] = data
            print(f"  + Cached: {ep}")
        except Exception as e:
            print(f"  - Fallback / Erro em {ep}: {e}")
            if "import_desktop" in ep:
                api_cache[ep] = {"status": "noop"}
            elif "setup/status" in ep:
                api_cache[ep] = {"target_dir_exists": True}

    # Cachear dados históricos por temporada
    print("\n[2/5] Coletando histórico de temporadas adicionais...")
    for yr in seasons_list:
        sub_endpoints = [
            f"/api/seasons/{yr}?save_id={save_id}",
            f"/api/seasons/{yr}",
            f"/api/standings/current?save_id={save_id}&season_year={yr}",
            f"/api/standings/current?season_year={yr}",
            f"/api/squad/detailed?save_id={save_id}&comp_name=TODAS&season_year={yr}",
            f"/api/squad/detailed?comp_name=TODAS&season_year={yr}",
            f"/api/squad/detailed?save_id={save_id}&comp_name=Geral&season_year={yr}",
            f"/api/squad/detailed?comp_name=Geral&season_year={yr}",
            f"/api/calendar?save_id={save_id}&season_year={yr}",
            f"/api/calendar?season_year={yr}",
            f"/api/finances?save_id={save_id}&season_year={yr}",
            f"/api/finances?season_year={yr}",
            f"/api/transfers?save_id={save_id}&season_year={yr}",
            f"/api/transfers?season_year={yr}",
        ]
        for sep in sub_endpoints:
            try:
                data = fetch_json(sep, timeout=10)
                api_cache[sep] = data
            except Exception:
                pass
        print(f"  + Temporada {yr} consolidada")

    # Cachear dados das Categorias de Base (jogadores e evolução individual)
    print("\n[3/5] Coletando evolução dos atletas das categorias de base...")
    youth_resp = api_cache.get("/api/youth/players") or api_cache.get(f"/api/youth/players?save_id={save_id}")
    if youth_resp and isinstance(youth_resp, dict) and "players" in youth_resp:
        for yp in youth_resp["players"]:
            pid = yp.get("playerid")
            if pid:
                evo_ep = f"/api/youth/evolution?player_id={pid}"
                try:
                    evo_data = fetch_json(evo_ep, timeout=8)
                    api_cache[evo_ep] = evo_data
                    api_cache[f"{evo_ep}&save_id={save_id}"] = evo_data
                except Exception:
                    pass
        print(f"  + {len(youth_resp['players'])} atletas da base cacheados com evolução completa!")

    # Cachear todos os adversários e confrontos diretos (H2H)
    print("\n[4/5] Coletando histórico de confrontos diretos (Raio-X H2H)...")
    try:
        conn = database.get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT DISTINCT 
                CASE WHEN home_team_id != user_team_id THEN home_team_id ELSE away_team_id END as team_id,
                CASE WHEN home_team_id != user_team_id THEN home_team_name ELSE away_team_name END as team_name
            FROM matches
            WHERE save_id = ? AND is_user_match = 1
        """, (save_id,))
        opps = [dict(r) for r in cur.fetchall()]
        conn.close()
        
        for o in opps:
            opp_id = int(o["team_id"])
            try:
                h2h = database.get_head_to_head(save_id, opp_id)
                h2h["opponent_crest"] = fcm_resolver.get_crest_image_path_or_url(opp_id)
                api_cache[f"/api/h2h/{opp_id}?save_id={save_id}"] = h2h
                api_cache[f"/api/h2h/{opp_id}"] = h2h
            except Exception:
                pass
        print(f"  + {len(opps)} adversários e confrontos históricos (H2H) consolidados no cache!")
    except Exception as e:
        print(f"  - Erro ao processar H2H: {e}")

    # Converter avatar do manager em base64 se disponível
    mgr_avatar_path = os.path.join(BASE_DIR, "uploads", "manager_carreira_ativa.png")
    mgr_avatar_b64 = get_base64_image(mgr_avatar_path)
    if mgr_avatar_b64:
        print("  + Foto do treinador convertida em base64 com sucesso!")
        for k in [f"/api/dashboard?save_id={save_id}", "/api/dashboard"]:
            d = api_cache.get(k)
            if d and isinstance(d, dict) and "save" in d and isinstance(d["save"], dict):
                d["save"]["avatar_url"] = mgr_avatar_b64
        for k in [f"/api/manager?save_id={save_id}", "/api/manager"]:
            m = api_cache.get(k)
            if m and isinstance(m, dict):
                m["avatar_url"] = mgr_avatar_b64
                if "manager" in m and isinstance(m["manager"], dict):
                    m["manager"]["avatar_url"] = mgr_avatar_b64

    # Buscar e converter escudo do Madureira em base64
    madureira_crest_b64 = None
    try:
        u_mad = "https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/crest/l112810.png"
        req_mad = urllib.request.Request(u_mad, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req_mad, timeout=6) as r_mad:
            madureira_crest_b64 = "data:image/png;base64," + base64.b64encode(r_mad.read()).decode("utf-8")
            print("  + Escudo do Madureira obtido do GitHub e embutido em base64!")
    except Exception as e:
        print(f"  - Aviso ao obter escudo do Madureira: {e}")

    if madureira_crest_b64:
        for k in [f"/api/dashboard?save_id={save_id}", "/api/dashboard"]:
            d = api_cache.get(k)
            if d and isinstance(d, dict):
                d["team_crest"] = madureira_crest_b64
                if "save" in d and isinstance(d["save"], dict):
                    d["save"]["crest_url"] = madureira_crest_b64

    # 2. Leitura do CSS original
    print("\n[5/5] Lendo e embutindo arquivos de estilo (CSS) e Scripts JS...")
    css_path = os.path.join(BASE_DIR, "style.css")
    with open(css_path, "r", encoding="utf-8") as f:
        full_css = f.read()

    # CSS Adicional de Refinamento para a Versão de Compartilhamento
    shared_override_css = """
/* ===== MODO COMPARTILHADO (VIEWER FRIENDS) OVERRIDES ===== */
body {
  background: #0b0f19 !important;
  color: #f8fafc !important;
  font-family: 'Plus Jakarta Sans', sans-serif !important;
}

/* Badge no Header */
.shared-mode-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: rgba(14, 165, 233, 0.12);
  border: 1px solid rgba(14, 165, 233, 0.35);
  color: #38bdf8;
  padding: 6px 14px;
  border-radius: 9999px;
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.5px;
  text-transform: uppercase;
  box-shadow: 0 0 15px rgba(14, 165, 233, 0.15);
}
.shared-mode-pill .pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #00f2fe;
  box-shadow: 0 0 8px #00f2fe;
}

/* Ocultar abas e elementos desnecessários para os amigos */
.nav-item-setup,
[data-tab="setup"],
[data-tab="settings"],
[data-tab="scout"],
[data-tab="midias-sociais"],
[data-tab="minifaces"],
#pane-setup,
#pane-settings,
#pane-scout,
#pane-midias-sociais,
#pane-minifaces,
#btnOpenSetupGuide,
#btnDownloadSetupZip,
#btnUploadJsonDirect,
#btnManualSync,
#btnExportCareerBackup,
#btnOpenSyncModal,
#liveStatusPill,
#btnSubtabBoard,
#mgrSubtabBoard,
#modalExtraFundsRequest,
#modalSponsorshipNegotiation,
#btnOpenAddTrophyModal,
#btnOpenEditManagerModal,
#btnEditCompetitions,
#btnOpenImportPrints {
  display: none !important;
}

/* Deixar Patrocínios 100% legíveis sem botão de rescisão ou reunião */
.btn-terminate-sponsor,
.btn-open-sponsorship-modal,
.boardroom-call-btn {
  display: none !important;
}
"""

    def read_file_content(rel_path):
        p = os.path.join(BASE_DIR, rel_path)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    pt_js = read_file_content("locales/pt.js")
    en_js = read_file_content("locales/en.js")
    es_js = read_file_content("locales/es.js")
    i18n_js = read_file_content("locales/../i18n.js") if os.path.exists(os.path.join(BASE_DIR, "i18n.js")) else read_file_content("i18n.js")
    social_media_js = read_file_content("social_media.js")
    youth_academy_js = read_file_content("youth_academy.js")
    app_js = read_file_content("app.js")

    # Substituir caminhos de imagens locais por SVG inline nos JS
    for js_src in [app_js, youth_academy_js]:
        pass

    # Reescrever caminhos de escudos e rostos no app.js para buscar do GitHub online
    app_js = re.sub(r'/(?:assets|api)/crest/l', 'https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/crest/l', app_js)
    app_js = re.sub(r'/(?:assets|api)/heads/p', 'https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/Heads/p', app_js)
    youth_academy_js = re.sub(r'/(?:assets|api)/heads/p', 'https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/Heads/p', youth_academy_js)

    # Substituir fallbacks locais em app.js e youth_academy.js por SVG Data URI
    app_js = app_js.replace("'/assets/default_crest.png'", f"'{DEFAULT_CREST_SVG}'")
    app_js = app_js.replace('"/assets/default_crest.png"', f"'{DEFAULT_CREST_SVG}'")
    app_js = app_js.replace("'/assets/heads/notfound.png'", f"'{DEFAULT_FACE_SVG}'")
    app_js = app_js.replace('"/assets/heads/notfound.png"', f"'{DEFAULT_FACE_SVG}'")
    app_js = app_js.replace("'/assets/default_face.png'", f"'{DEFAULT_FACE_SVG}'")
    app_js = app_js.replace('"/assets/default_face.png"', f"'{DEFAULT_FACE_SVG}'")
    app_js = app_js.replace("'/assets/default_avatar.png'", f"'{DEFAULT_FACE_SVG}'")
    app_js = app_js.replace('"/assets/default_avatar.png"', f"'{DEFAULT_FACE_SVG}'")
    app_js = re.sub(r"this\.src='/api/avatar/youth/[^']+'", f"this.src='{DEFAULT_FACE_SVG}'", app_js)

    youth_academy_js = youth_academy_js.replace("'/assets/heads/notfound.png'", f"'{DEFAULT_FACE_SVG}'")
    youth_academy_js = youth_academy_js.replace('"/assets/heads/notfound.png"', f"'{DEFAULT_FACE_SVG}'")

    # Injetor de Cache e Fetch Interceptor
    cache_json_str = json.dumps(api_cache, ensure_ascii=False)
    
    # Reescrever URLs de escudos e minifaces no cache JSON para o repositório público do GitHub
    GITHUB_CREST_REPL = r'https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/crest/l\1.png'
    GITHUB_HEADS_REPL = r'https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/Heads/p\1.png'
    cache_json_str = re.sub(r'/(?:assets|api)/crest/l?(\d+)\.png', GITHUB_CREST_REPL, cache_json_str)
    cache_json_str = re.sub(r'/(?:assets|api)/heads/p?(\d+)\.png', GITHUB_HEADS_REPL, cache_json_str)

    interceptor_and_runtime = f"""
  <!-- INJEÇÃO DE DADOS ESTÁTICOS PARA COMPARTILHAMENTO -->
  <script>
    window.IS_SHARED_VIEW_MODE = true;
    window.__DEFAULT_CREST_SVG__ = "{DEFAULT_CREST_SVG}";
    window.__DEFAULT_FACE_SVG__ = "{DEFAULT_FACE_SVG}";
    window.__MADUREIRA_CREST_B64__ = "{madureira_crest_b64 or ''}";
    window.__PRELOADED_API_CACHE__ = {cache_json_str};
    
    // Força configuração inicial no localStorage
    try {{
      localStorage.setItem("setup_completed", "true");
      localStorage.setItem("selected_save_id", "{save_id}");
      localStorage.setItem("app_language", "pt");
    }} catch(e) {{}}

    const GITHUB_CREST_BASE = "https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/crest/";
    const GITHUB_HEADS_BASE = "https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/Heads/";

    // Redirecionamento dinâmico para GitHub e Fallback universal (SVG)
    window.addEventListener('error', function(e) {{
      if (e.target && e.target.tagName === 'IMG') {{
        const src = e.target.src || '';
        const cls = e.target.className || '';

        // Se for escudo do Madureira, aplicar base64 na hora
        if (src.includes('112810') && window.__MADUREIRA_CREST_B64__) {{
          e.target.src = window.__MADUREIRA_CREST_B64__;
          return;
        }}

        // Se for escudo de outros clubes
        if (cls.includes('crest') || src.includes('crest') || src.includes('default_crest')) {{
          const m = src.match(/(?:l|p)?(\d+)\.png/i);
          if (m && !src.startsWith(GITHUB_CREST_BASE)) {{
            e.target.src = GITHUB_CREST_BASE + 'l' + m[1] + '.png';
            return;
          }}
          e.target.src = window.__DEFAULT_CREST_SVG__;
        }} else if (cls.includes('face') || cls.includes('avatar') || cls.includes('thumb') || src.includes('head') || src.includes('avatar') || src.includes('notfound') || src.includes('83502')) {{
          const m = src.match(/(?:l|p)?(\d+)\.png/i);
          if (m && !src.startsWith(GITHUB_HEADS_BASE)) {{
            e.target.src = GITHUB_HEADS_BASE + 'p' + m[1] + '.png';
            return;
          }}
          e.target.src = window.__DEFAULT_FACE_SVG__;
        }} else {{
          e.target.src = window.__DEFAULT_FACE_SVG__;
        }}
      }}
    }}, true);

    // Sobrescrita do Fetch nativo com matching inteligente
    const _origFetch = window.fetch;
    window.fetch = async function(input, init) {{
      const rawUrl = typeof input === 'string' ? input : (input.url || '');
      let cleanPath = rawUrl.replace(/^https?:\\/\\/[^\\/]+/, '');
      if (!cleanPath.startsWith('/')) cleanPath = '/' + cleanPath;

      // 1. Match Exato
      if (window.__PRELOADED_API_CACHE__[cleanPath]) {{
        return new Response(JSON.stringify(window.__PRELOADED_API_CACHE__[cleanPath]), {{
          status: 200,
          headers: {{ 'Content-Type': 'application/json' }}
        }});
      }}

      // 2. Normalização de parâmetros
      const parseUrl = (u) => {{
        const parts = u.split('?');
        const p = parts[0];
        const sp = new URLSearchParams(parts[1] || '');
        sp.delete('save_id');
        sp.delete('_');
        sp.delete('t');
        return {{ basePath: p, params: sp.toString(), searchParams: sp }};
      }};

      const reqParsed = parseUrl(cleanPath);

      // Tentar encontrar por base + parâmetros normalizados
      for (const [pattern, data] of Object.entries(window.__PRELOADED_API_CACHE__)) {{
        const patParsed = parseUrl(pattern);
        if (patParsed.basePath === reqParsed.basePath) {{
          if (patParsed.params === reqParsed.params) {{
            return new Response(JSON.stringify(data), {{
              status: 200,
              headers: {{ 'Content-Type': 'application/json' }}
            }});
          }}
        }}
      }}

      // Tentar match por season_year específico
      const reqSeason = reqParsed.searchParams.get('season_year');
      if (reqSeason) {{
        for (const [pattern, data] of Object.entries(window.__PRELOADED_API_CACHE__)) {{
          const patParsed = parseUrl(pattern);
          if (patParsed.basePath === reqParsed.basePath && patParsed.searchParams.get('season_year') === reqSeason) {{
            return new Response(JSON.stringify(data), {{
              status: 200,
              headers: {{ 'Content-Type': 'application/json' }}
            }});
          }}
        }}
      }}

      // Tentar match apenas pelo basePath
      for (const [pattern, data] of Object.entries(window.__PRELOADED_API_CACHE__)) {{
        const patParsed = parseUrl(pattern);
        if (patParsed.basePath === reqParsed.basePath) {{
          return new Response(JSON.stringify(data), {{
            status: 200,
            headers: {{ 'Content-Type': 'application/json' }}
          }});
        }}
      }}

      // Fallback Seguro
      if (init && init.method === 'POST') {{
        return new Response(JSON.stringify({{ status: 'success', message: 'Modo leitura' }}), {{
          status: 200,
          headers: {{ 'Content-Type': 'application/json' }}
        }});
      }}

      return new Response(JSON.stringify({{ status: 'ok', items: [], posts: [], players: [], squad: [], transfers: [] }}), {{
        status: 200,
        headers: {{ 'Content-Type': 'application/json' }}
      }});
    }};
  </script>
"""

    # 4. Montagem do HTML Final
    print("\nMontando arquivo HTML único consolidado...")
    index_path = os.path.join(BASE_DIR, "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()

    # Injetar interceptor no topo do <head>
    html = html.replace("<head>", f"<head>\n{interceptor_and_runtime}")

    # Substituir link do style.css pelo CSS embutido completo + overrides
    css_replacement = f"""
  <style>
{full_css}

{shared_override_css}
  </style>
"""
    html = re.sub(r'<link\s+rel=["\']stylesheet["\']\s+href=["\']style\.css[^"\']*["\']\s*>', lambda m: css_replacement, html, count=1)

    # Substituir scripts locais por tags de script com código embutido
    html = re.sub(r'<script\s+src=["\']locales/pt\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{pt_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']locales/en\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{en_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']locales/es\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{es_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']i18n\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{i18n_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']youth_academy\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{youth_academy_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']social_media\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{social_media_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']app\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{app_js}\n</script>', html, count=1)

    # Substituir caminhos de fallbacks que estavam inline no HTML
    html = html.replace('/assets/default_crest.png', DEFAULT_CREST_SVG)
    html = html.replace('/assets/heads/notfound.png', DEFAULT_FACE_SVG)
    html = html.replace('/assets/default_face.png', DEFAULT_FACE_SVG)
    html = html.replace('/assets/avatars/lucas_valenca.png', DEFAULT_FACE_SVG)
    html = html.replace('/assets/avatars/AndreRizek.jpg', DEFAULT_FACE_SVG)
    html = html.replace('/assets/scout_carlos.png', DEFAULT_FACE_SVG)

    # Neutralizar elementos de vídeo para evitar erros de streaming em modo standalone
    html = re.sub(r'<video[^>]*>.*?</video>', '<!-- Video player desativado em modo de compartilhamento estático -->', html, flags=re.DOTALL)

    # Ajustar classes ativas no HTML inicial para abrir direto no Dashboard
    html = html.replace('class="nav-item nav-item-setup active" data-tab="setup"', 'class="nav-item nav-item-setup" data-tab="setup" style="display:none !important;"')
    html = html.replace('class="nav-item" data-tab="dashboard"', 'class="nav-item active" data-tab="dashboard"')
    html = html.replace('<section class="tab-pane active" id="pane-setup">', '<section class="tab-pane" id="pane-setup" style="display:none !important;">')
    html = html.replace('<section class="tab-pane" id="pane-dashboard">', '<section class="tab-pane active" id="pane-dashboard">')

    # Adicionar o Badge de Visualização no Topo do Header
    top_badge_html = """
      <div class="shared-mode-pill">
        <span class="pulse-dot"></span>
        <span>VISÃO PÚBLICA DA CARREIRA • MADUREIRA (BETO JUNIOR)</span>
      </div>
    """
    html = html.replace('<div class="brand-title">', f'<div class="brand-title">\n{top_badge_html}')

    # Injetar script de ativação final no final do <body>
    post_boot_script = """
  <script>
    document.addEventListener("DOMContentLoaded", () => {
      setTimeout(() => {
        if (typeof switchTab === 'function') {
          switchTab("dashboard");
        }
        if (window.lucide) {
          lucide.createIcons();
        }
        const btnOverview = document.getElementById("btnSubtabOverview");
        if (btnOverview) btnOverview.click();
      }, 100);
    });
  </script>
"""
    html = html.replace("</body>", f"{post_boot_script}\n</body>")

    # Salvar snapshot no diretório do projeto
    output_proj_path = os.path.join(BASE_DIR, output_filename)
    with open(output_proj_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\n[OK] Arquivo gerado no repositório: {output_proj_path}")

    # Copiar snapshot diretamente para o Desktop do usuário
    desktop_output_path = os.path.join(DESKTOP_DIR, output_filename)
    try:
        with open(desktop_output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[OK] Cópia atualizada na Área de Trabalho: {desktop_output_path}")
    except Exception as e:
        print(f"  - Aviso ao copiar para o Desktop: {e}")

    file_size_mb = os.path.getsize(output_proj_path) / (1024 * 1024)
    print(f"[STATUS] Tamanho final do arquivo único: {file_size_mb:.2f} MB")
    print("==================================================")
    return desktop_output_path

if __name__ == "__main__":
    generate_shared_app_snapshot()
