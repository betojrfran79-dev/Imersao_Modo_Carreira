# -*- coding: utf-8 -*-
"""
Gerador de Snapshot 100% Autônomo e Idêntico ao App para Compartilhamento Web com Amigos
- Inline completo de CSS, JS, Locales e Dados da Carreira (Zero dependência de servidor ou arquivos locais)
- Remove telas de setup/onboarding e configurações administrativas
- Oculta reuniões/negociações da diretoria, mas mantém a visualização completa de patrocínios, finanças, elenco, etc.
- Fallback universal para escudos e fotos em SVG inline para evitar qualquer ícone quebrado
"""
import os
import re
import json
import base64
import urllib.request
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_URL = "http://127.0.0.1:8000"
DESKTOP_DIR = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\Roberto"), "Desktop")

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
        f"/api/prognosticos?save_id={save_id}",
        "/api/prognosticos",
        f"/api/squad/detailed?save_id={save_id}",
        "/api/squad/detailed",
        f"/api/transfers?save_id={save_id}",
        "/api/transfers",
        f"/api/finances?save_id={save_id}",
        "/api/finances",
        f"/api/hall-of-fame?save_id={save_id}",
        "/api/hall-of-fame",
        f"/api/opponents?save_id={save_id}",
        "/api/opponents",
        f"/api/sponsorships/dashboard?save_id={save_id}",
        f"/api/sponsorships/dashboard?save_id={save_id}&allow_negotiation=false",
        "/api/sponsorships/dashboard",
        f"/api/social-posts?save_id={save_id}",
        "/api/social-posts",
        f"/api/youth/players?save_id={save_id}",
        "/api/youth/players",
        f"/api/scout/settings?save_id={save_id}",
        "/api/scout/settings",
        f"/api/scout/shortlist?save_id={save_id}",
        "/api/scout/shortlist",
        f"/api/squad-audit?save_id={save_id}",
        "/api/squad-audit",
        "/api/settings",
        "/api/setup/status",
        "/api/sync/import_desktop",
        "/api/media/capture-folder",
        "/api/media/latest-capture",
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
            f"/api/standings/current?save_id={save_id}&season_year={yr}",
            f"/api/squad/detailed?save_id={save_id}&comp_name=Geral&season_year={yr}",
            f"/api/calendar?save_id={save_id}&season_year={yr}",
            f"/api/finances?save_id={save_id}&season_year={yr}",
            f"/api/transfers?save_id={save_id}&season_year={yr}",
        ]
        for sep in sub_endpoints:
            try:
                data = fetch_json(sep, timeout=10)
                api_cache[sep] = data
            except Exception:
                pass
        print(f"  + Temporada {yr} consolidada")

    # Converter avatar do manager em base64 se disponível
    mgr_avatar_path = os.path.join(BASE_DIR, "uploads", "manager_carreira_ativa.png")
    mgr_avatar_b64 = get_base64_image(mgr_avatar_path)
    if mgr_avatar_b64:
        print("  + Foto do treinador convertida em base64 com sucesso!")
        # Atualizar cache do dashboard e manager com o base64
        dash_data = api_cache.get(f"/api/dashboard?save_id={save_id}")
        if dash_data and isinstance(dash_data, dict):
            if "save" in dash_data and isinstance(dash_data["save"], dict):
                dash_data["save"]["avatar_url"] = mgr_avatar_b64
        mgr_data = api_cache.get(f"/api/manager?save_id={save_id}")
        if mgr_data and isinstance(mgr_data, dict):
            if "manager" in mgr_data and isinstance(mgr_data["manager"], dict):
                mgr_data["manager"]["avatar_url"] = mgr_avatar_b64

    # 2. Leitura do CSS original
    print("\n[3/5] Lendo e embutindo arquivos de estilo (CSS)...")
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

/* Ocultar elementos desnecessários para os amigos */
.nav-item-setup,
[data-tab="setup"],
[data-tab="settings"],
#pane-setup,
#pane-settings,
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

/* Deixar Patrocínios 100% legíveis sem botão de rescisão */
.btn-terminate-sponsor,
.btn-open-sponsorship-modal {
  display: none !important;
}
"""

    # 3. Leitura e empacotamento dos scripts JS
    print("\n[4/5] Lendo e embutindo scripts JS (Locales, i18n, App, Social Media, Youth Academy)...")
    
    def read_file_content(rel_path):
        p = os.path.join(BASE_DIR, rel_path)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    pt_js = read_file_content("locales/pt.js")
    en_js = read_file_content("locales/en.js")
    es_js = read_file_content("locales/es.js")
    i18n_js = read_file_content("i18n.js")
    social_media_js = read_file_content("social_media.js")
    youth_academy_js = read_file_content("youth_academy.js")
    app_js = read_file_content("app.js")

    # Injetor de Cache e Fetch Interceptor
    cache_json_str = json.dumps(api_cache, ensure_ascii=False)
    
    interceptor_and_runtime = f"""
  <!-- INJEÇÃO DE DADOS ESTÁTICOS PARA COMPARTILHAMENTO -->
  <script>
    window.IS_SHARED_VIEW_MODE = true;
    window.__PRELOADED_API_CACHE__ = {cache_json_str};
    
    // Força configuração inicial no localStorage
    try {{
      localStorage.setItem("setup_completed", "true");
      localStorage.setItem("selected_save_id", "{save_id}");
      localStorage.setItem("app_language", "pt");
    }} catch(e) {{}}

    // Fallback universal para imagens quebradas (Escudos e Fotos em SVG inline elegante)
    window.addEventListener('error', function(e) {{
      if (e.target && e.target.tagName === 'IMG') {{
        const src = e.target.src || '';
        const cls = e.target.className || '';
        if (cls.includes('crest') || src.includes('crest') || src.includes('default_crest')) {{
          e.target.src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="%230f172a" stroke="%2338bdf8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>';
        }} else if (cls.includes('face') || cls.includes('avatar') || src.includes('head') || src.includes('avatar') || src.includes('notfound')) {{
          e.target.src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="%230f172a" stroke="%2394a3b8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>';
        }}
      }}
    }}, true);

    // Sobrescrita do Fetch nativo para retornar os dados do cache instantaneamente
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

      // 2. Match Flexível (Sem save_id ou com parâmetros equivalentes)
      for (const [pattern, data] of Object.entries(window.__PRELOADED_API_CACHE__)) {{
        if (pattern === cleanPath) {{
          return new Response(JSON.stringify(data), {{
            status: 200,
            headers: {{ 'Content-Type': 'application/json' }}
          }});
        }}
        const pBase = pattern.split('?')[0];
        const cBase = cleanPath.split('?')[0];
        if (pBase === cBase) {{
          // Se tiver parâmetros de temporada, tentar match
          if (cleanPath.includes('season_year=')) {{
            const yrMatch = cleanPath.match(/season_year=(\\d+)/);
            if (yrMatch && pattern.includes(`season_year=${{yrMatch[1]}}`)) {{
              return new Response(JSON.stringify(data), {{
                status: 200,
                headers: {{ 'Content-Type': 'application/json' }}
              }});
            }}
          }} else {{
            return new Response(JSON.stringify(data), {{
              status: 200,
              headers: {{ 'Content-Type': 'application/json' }}
            }});
          }}
        }}
      }}

      // 3. Fallback Seguro para rotas POST ou desconhecidas
      if (init && init.method === 'POST') {{
        return new Response(JSON.stringify({{ status: 'success', message: 'Modo de visualização compartilhado (Apenas Leitura)' }}), {{
          status: 200,
          headers: {{ 'Content-Type': 'application/json' }}
        }});
      }}

      return new Response(JSON.stringify({{ status: 'ok', items: [], posts: [], players: [] }}), {{
        status: 200,
        headers: {{ 'Content-Type': 'application/json' }}
      }});
    }};
  </script>
"""

    # 4. Montagem do HTML Final
    print("\n[5/5] Montando arquivo HTML único consolidado...")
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

    # Substituir scripts locais por tags de script com código embutido usando funções lambda para evitar erros de escape regex
    html = re.sub(r'<script\s+src=["\']locales/pt\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{pt_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']locales/en\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{en_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']locales/es\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{es_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']i18n\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{i18n_js}\n</script>', html, count=1)

    html = re.sub(r'<script\s+src=["\']social_media\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{social_media_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']youth_academy\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{youth_academy_js}\n</script>', html, count=1)
    html = re.sub(r'<script\s+src=["\']app\.js[^"\']*["\']><\/script>', lambda m: f'<script>\n{app_js}\n</script>', html, count=1)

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
    // Inicialização forçada no Dashboard e re-render dos ícones
    document.addEventListener("DOMContentLoaded", () => {
      setTimeout(() => {
        if (typeof switchTab === 'function') {
          switchTab("dashboard");
        }
        if (window.lucide) {
          lucide.createIcons();
        }
        // Subaba de visão geral do técnico ativa por padrão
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
