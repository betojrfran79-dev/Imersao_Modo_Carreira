# -*- coding: utf-8 -*-
"""
Motor Oficial de Patrocínios, Direitos de TV, Premiações & Governança Orçamentária Contínua
Imersão Modo Carreira - EA SPORTS FC 26
"""

import os
import json
import sqlite3
import datetime
import shutil
import random

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "career_vault.db")

# ==============================================================================
# 1. CATÁLOGO OFICIAL DOS 56 PATROCINADORES REAIS (assets/sponsors/)
# ==============================================================================
SPONSORS_CATALOG = [
    # --- BANCOS & FINTECHS ---
    {"id": "caixa", "name": "Caixa Econômica Federal", "segment": "BANCO", "logo": "/assets/sponsors/caixa-economica-federal-logo-png_seeklogo-24768.png", "slots": ["MASTER", "SLEEVE"], "min_div": "B", "style": "CONSERVATIVE", "slogan": "O banco de todos os brasileiros no peito do campeão"},
    {"id": "santander", "name": "Santander", "segment": "BANCO", "logo": "/assets/sponsors/santander-icon-4096.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BOLD_GOALS", "slogan": "Parceiro oficial das grandes conquistas continentais"},
    {"id": "nubank", "name": "Nubank", "segment": "BANCO", "logo": "/assets/sponsors/logotipo-nubank.jpg", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BALANCED", "slogan": "O futuro financeiro apoia a inovação em campo"},
    {"id": "banco_inter", "name": "Banco Inter", "segment": "BANCO", "logo": "/assets/sponsors/Banco INter.jpg", "slots": ["MASTER", "SLEEVE"], "min_div": "B", "style": "BALANCED", "slogan": "Super App financeiro ao lado da paixão da torcida"},
    {"id": "bmg", "name": "Banco BMG", "segment": "BANCO", "logo": "/assets/sponsors/banco-bmg.webp", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Tradição histórica apoiando os clubes brasileiros"},
    {"id": "brb", "name": "Banco BRB", "segment": "BANCO", "logo": "/assets/sponsors/BRB.png", "slots": ["MASTER", "SLEEVE"], "min_div": "C", "style": "BOLD_GOALS", "slogan": "Investimento sólido para projetos vencedores"},
    {"id": "banrisul", "name": "Banrisul", "segment": "BANCO", "logo": "/assets/sponsors/Banrisul.jfif", "slots": ["MASTER", "SLEEVE"], "min_div": "C", "style": "CONSERVATIVE", "slogan": "A força regional estampada no manto sagrado"},
    {"id": "mercado_pago", "name": "Mercado Pago", "segment": "BANCO", "logo": "/assets/sponsors/mercado-pago.webp", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "B", "style": "BOLD_GOALS", "slogan": "O banco digital oficial das grandes decisões"},
    {"id": "picpay", "name": "PicPay", "segment": "BANCO", "logo": "/assets/sponsors/picpay.webp", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "C", "style": "BALANCED", "slogan": "Pagamentos instantâneos e bônus de alta performance"},

    # --- MONTADORAS & AUTOMOTIVO ---
    {"id": "byd", "name": "BYD Auto", "segment": "AUTOMOTIVO", "logo": "/assets/sponsors/BYD.jpg", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BOLD_GOALS", "slogan": "Construa seus sonhos com energia limpa e títulos"},
    {"id": "chevrolet", "name": "Chevrolet", "segment": "AUTOMOTIVO", "logo": "/assets/sponsors/chevrolet.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BALANCED", "slogan": "Tradição automotiva nos maiores palcos do futebol"},
    {"id": "fiat", "name": "Fiat", "segment": "AUTOMOTIVO", "logo": "/assets/sponsors/fiat.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "B", "style": "BALANCED", "slogan": "Paixão que move o futebol brasileiro"},
    {"id": "ford", "name": "Ford Motor", "segment": "AUTOMOTIVO", "logo": "/assets/sponsors/ford-2048.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "CONSERVATIVE", "slogan": "Raça e potência para encarar qualquer campeonato"},

    # --- VAREJO & E-COMMERCE ---
    {"id": "magalu", "name": "Magalu", "segment": "VAREJO", "logo": "/assets/sponsors/Magalu.png", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "B", "style": "BALANCED", "slogan": "Vem ser feliz na vitrine nacional do futebol"},
    {"id": "casas_bahia", "name": "Casas Bahia", "segment": "VAREJO", "logo": "/assets/sponsors/Casas Bahia.png", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "C", "style": "CONSERVATIVE", "slogan": "Dedicação total ao torcedor brasileiro"},
    {"id": "alibaba", "name": "Alibaba.com", "segment": "VAREJO", "logo": "/assets/sponsors/alibaba.png", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BOLD_GOALS", "slogan": "Comércio global para clubes de ambição mundial"},

    # --- ENERGIA & COMBUSTÍVEIS ---
    {"id": "petrobras", "name": "Petrobras", "segment": "ENERGIA_COMBUSTIVEL", "logo": "/assets/sponsors/Petrobras.png", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "CONSERVATIVE", "slogan": "A energia que impulsiona os gigantes do Brasil"},
    {"id": "shell", "name": "Shell", "segment": "ENERGIA_COMBUSTIVEL", "logo": "/assets/sponsors/logo-shell-512.webp", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "B", "style": "BALANCED", "slogan": "Performance máxima do primeiro ao último minuto"},
    {"id": "ipiranga", "name": "Postos Ipiranga", "segment": "ENERGIA_COMBUSTIVEL", "logo": "/assets/sponsors/Ipiranga.png", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "C", "style": "CONSERVATIVE", "slogan": "Pergunta lá no posto quem apoia o seu clube"},
    {"id": "lubrax", "name": "Lubrax", "segment": "ENERGIA_COMBUSTIVEL", "logo": "/assets/sponsors/lubrax-logo-png_seeklogo-234700.png", "slots": ["SHORTS", "SLEEVE", "MASTER"], "min_div": "C", "style": "BALANCED", "slogan": "História lendária estampada nos uniformes do Rio e do Brasil"},
    {"id": "lubrax_pro", "name": "Lubrax Alta Performance", "segment": "ENERGIA_COMBUSTIVEL", "logo": "/assets/sponsors/lubrax-logo-png_seeklogo-234700 (1).png", "slots": ["SHORTS", "SLEEVE"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Proteção e força para toda a temporada"},

    # --- FARMACÊUTICAS & HIGIENE ---
    {"id": "cimed", "name": "Cimed", "segment": "FARMACEUTICA", "logo": "/assets/sponsors/cimed.webp", "slots": ["SLEEVE", "MASTER", "SHORTS"], "min_div": "D", "style": "BOLD_GOALS", "slogan": "Sangue amarelo e paixão pelo esporte nacional"},
    {"id": "eurofarma", "name": "Eurofarma", "segment": "FARMACEUTICA", "logo": "/assets/sponsors/Eurofarma_logo.png", "slots": ["SLEEVE", "MASTER"], "min_div": "B", "style": "BALANCED", "slogan": "Saúde, ciência e alto rendimento esportivo"},
    {"id": "rexona", "name": "Rexona", "segment": "FARMACEUTICA", "logo": "/assets/sponsors/Rexona_logo_2015.svg", "slots": ["SHORTS", "SLEEVE"], "min_div": "C", "style": "BOLD_GOALS", "slogan": "Não te abandona nos clássicos mais quentes"},

    # --- TECNOLOGIA & TELECOM ---
    {"id": "samsung", "name": "Samsung", "segment": "TECNOLOGIA", "logo": "/assets/sponsors/samsung-logo-samsung-icon-transparent-free-png.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BOLD_GOALS", "slogan": "Tecnologia de elite para esquadrões campeões"},
    {"id": "lg", "name": "LG Electronics", "segment": "TECNOLOGIA", "logo": "/assets/sponsors/lg-84.png", "slots": ["MASTER", "SLEEVE"], "min_div": "B", "style": "CONSERVATIVE", "slogan": "Life's Good quando o time levanta a taça"},
    {"id": "motorola", "name": "Motorola", "segment": "TECNOLOGIA", "logo": "/assets/sponsors/motorola-logo-glossy-circle-icon-with-transparent-background-free-png.webp", "slots": ["SLEEVE", "MASTER", "SHORTS"], "min_div": "B", "style": "BALANCED", "slogan": "Conectando o clube às grandes vitórias"},
    {"id": "tcl", "name": "TCL Electronics", "segment": "TECNOLOGIA", "logo": "/assets/sponsors/TCL.jfif", "slots": ["SLEEVE", "SHORTS"], "min_div": "C", "style": "BALANCED", "slogan": "Presença oficial nos grandes torneios sul-americanos"},
    {"id": "tim", "name": "TIM Brasil", "segment": "TELECOM", "logo": "/assets/sponsors/tim.webp", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "C", "style": "CONSERVATIVE", "slogan": "Imagine as possibilidades no uniforme do seu clube"},

    # --- BEBIDAS & CERVEJARIAS ---
    {"id": "brahma", "name": "Brahma", "segment": "BEBIDAS_CERVEJA", "logo": "/assets/sponsors/Brahma.jpg", "slots": ["SHORTS", "SLEEVE", "MASTER"], "min_div": "D", "style": "BALANCED", "slogan": "A número 1 do futebol brasileiro"},
    {"id": "heineken", "name": "Heineken", "segment": "BEBIDAS_CERVEJA", "logo": "/assets/sponsors/kisspng-heineken-international-beer-heineken-premium-light-heineken-beer-5b47493c4c9431.1070998215313984603137.jpg", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BOLD_GOALS", "slogan": "Noites mágicas de torneios internacionais"},
    {"id": "ze_delivery", "name": "Zé Delivery", "segment": "BEBIDAS_CERVEJA", "logo": "/assets/sponsors/ze-delivery-logo.svg", "slots": ["SHORTS", "SLEEVE"], "min_div": "C", "style": "BOLD_GOALS", "slogan": "Entrega rápida de bônus por vitória em clássicos"},
    {"id": "baden_baden", "name": "Baden Baden", "segment": "BEBIDAS_CERVEJA", "logo": "/assets/sponsors/Baden Baden.png", "slots": ["SHORTS", "SLEEVE"], "min_div": "B", "style": "CONSERVATIVE", "slogan": "Sabor premium para comemorações especiais"},

    # --- REFRIGERANTES ---
    {"id": "coca_cola", "name": "Coca-Cola", "segment": "REFRIGERANTES", "logo": "/assets/sponsors/coca-cola.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BALANCED", "slogan": "Abra a felicidade nos estádios lotados"},
    {"id": "pepsi", "name": "Pepsi", "segment": "REFRIGERANTES", "logo": "/assets/sponsors/pepsi-173.png", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "B", "style": "BOLD_GOALS", "slogan": "Ousadia e espetáculo dentro das quatro linhas"},
    {"id": "guarana_antarctica", "name": "Guaraná Antarctica", "segment": "REFRIGERANTES", "logo": "/assets/sponsors/Guarana_Antartica.png", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "C", "style": "BALANCED", "slogan": "O original do Brasil apoiando as raízes do futebol"},
    {"id": "antarctica", "name": "Antarctica", "segment": "REFRIGERANTES", "logo": "/assets/sponsors/antarctica.webp", "slots": ["SHORTS", "SLEEVE"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Tradição das arquibancadas cariocas e brasileiras"},
    {"id": "poty", "name": "Poty Refrigerantes", "segment": "REFRIGERANTES", "logo": "/assets/sponsors/poty-refrigerante-logo-png_seeklogo-111153.png", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Parceiro fiel da ascensão dos clubes tradicionais"},

    # --- ALIMENTOS & LATICÍNIOS ---
    {"id": "sadia", "name": "Sadia", "segment": "ALIMENTOS", "logo": "/assets/sponsors/Sadia.png", "slots": ["SHORTS", "SLEEVE", "MASTER"], "min_div": "B", "style": "BALANCED", "slogan": "Presente na mesa e no manto dos grandes clubes"},
    {"id": "perdigao", "name": "Perdigão", "segment": "ALIMENTOS", "logo": "/assets/sponsors/Perdigao-Atualizado-2017.png", "slots": ["SHORTS", "SLEEVE"], "min_div": "C", "style": "CONSERVATIVE", "slogan": "A força da família brasileira no futebol"},
    {"id": "brf", "name": "BRF Brasil Foods", "segment": "ALIMENTOS", "logo": "/assets/sponsors/brf-brasil-foods.webp", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "CONSERVATIVE", "slogan": "Potência exportadora investindo no esporte nacional"},
    {"id": "bbf_foods", "name": "BBF Foods", "segment": "ALIMENTOS", "logo": "/assets/sponsors/BBF foodswebp.webp", "slots": ["SHORTS", "SLEEVE"], "min_div": "D", "style": "BALANCED", "slogan": "Nutrindo a campanha rumo ao acesso"},
    {"id": "friboi", "name": "Friboi", "segment": "ALIMENTOS", "logo": "/assets/sponsors/friboi-1024.webp", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "B", "style": "BOLD_GOALS", "slogan": "Carne forte para elencos de confiança"},
    {"id": "aurora", "name": "Aurora Alimentos", "segment": "ALIMENTOS", "logo": "/assets/sponsors/aurora-alimentos-2048.webp", "slots": ["SHORTS", "SLEEVE", "MASTER"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Cooperativismo e apoio à formação de talentos"},
    {"id": "pif_paf", "name": "Pif Paf Alimentos", "segment": "ALIMENTOS", "logo": "/assets/sponsors/pif paf.png", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "D", "style": "BALANCED", "slogan": "Tradição regional apoiando o futebol do Sudeste"},
    {"id": "piracanjuba", "name": "Piracanjuba", "segment": "ALIMENTOS", "logo": "/assets/sponsors/piracanjuba.webp", "slots": ["SHORTS", "SLEEVE"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Gostoso é vencer e bater metas na temporada"},
    {"id": "italac", "name": "Italac", "segment": "ALIMENTOS", "logo": "/assets/sponsors/ITALAC_LOGO_RGB.png", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "D", "style": "BALANCED", "slogan": "Líder nacional presente nas camisas históricas"},

    # --- MOBILIDADE ---
    {"id": "uber", "name": "Uber", "segment": "MOBILIDADE", "logo": "/assets/sponsors/Uber.png", "slots": ["SHORTS", "SLEEVE"], "min_div": "B", "style": "BALANCED", "slogan": "Levando o clube e sua torcida ao topo"},
    {"id": "99app", "name": "99 Mobilidade", "segment": "MOBILIDADE", "logo": "/assets/sponsors/99logo.png", "slots": ["SHORTS", "SLEEVE"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Agilidade dentro e fora do gramado"},

    # --- SEGUROS & SAÚDE ---
    {"id": "allianz", "name": "Allianz Seguros", "segment": "SEGUROS_SAUDE", "logo": "/assets/sponsors/allianz-thumb.png", "slots": ["MASTER", "SLEEVE"], "min_div": "A", "style": "BOLD_GOALS", "slogan": "Segurança global nas arenas mais prestigiadas"},
    {"id": "unimed", "name": "Unimed", "segment": "SEGUROS_SAUDE", "logo": "/assets/sponsors/unimed.webp", "slots": ["MASTER", "SLEEVE", "SHORTS"], "min_div": "D", "style": "BALANCED", "slogan": "Cuidando da saúde e das conquistas do futebol brasileiro"},
    {"id": "azul_seguros", "name": "Azul Seguros", "segment": "SEGUROS_SAUDE", "logo": "/assets/sponsors/azul-seguros-logo@3x.png", "slots": ["SHORTS", "SLEEVE"], "min_div": "D", "style": "CONSERVATIVE", "slogan": "Proteção sob medida para toda a campanha"},

    # --- CONSTRUÇÃO, SIDERURGIA & INDÚSTRIA ---
    {"id": "mrv", "name": "MRV Engenharia", "segment": "CONSTRUCAO_INDUSTRIA", "logo": "/assets/sponsors/mrv-engenharia.webp", "slots": ["SLEEVE", "SHORTS", "MASTER"], "min_div": "D", "style": "BOLD_GOALS", "slogan": "Construindo o caminho dos títulos e acessos"},
    {"id": "csn", "name": "CSN Siderúrgica", "segment": "CONSTRUCAO_INDUSTRIA", "logo": "/assets/sponsors/CSN.png", "slots": ["MASTER", "SLEEVE"], "min_div": "B", "style": "CONSERVATIVE", "slogan": "Aço forte para sustentar grandes projetos esportivos"},
    {"id": "votorantim", "name": "Votorantim", "segment": "CONSTRUCAO_INDUSTRIA", "logo": "/assets/sponsors/Votorantim.jfif", "slots": ["MASTER", "SLEEVE"], "min_div": "B", "style": "CONSERVATIVE", "slogan": "Solidez industrial apoiando a gestão profissional"},
    {"id": "sil", "name": "Sil Fios e Cabos", "segment": "CONSTRUCAO_INDUSTRIA", "logo": "/assets/sponsors/Sil_fios_cabos.png", "slots": ["SLEEVE", "SHORTS"], "min_div": "D", "style": "BALANCED", "slogan": "Energia garantida nas mangas dos clubes brasileiros"}
]

# ==============================================================================
# 2. MATRIZ DE ESCALÕES (TIERS) POR DIVISÃO E VALORES RECALIBRADOS (USD $)
# ==============================================================================
# Valores totais do pacote dos 3 slots combinados (MASTER = 58%, SLEEVE = 25%, SHORTS = 17%)
TIER_FINANCIAL_MATRIX = {
    "A": {
        0: {"label": "Tier 0 • Super-Elite Nacional", "upfront_min": 28000000, "upfront_max": 32000000, "bonus_min": 25000000, "bonus_max": 35000000, "tv_base": 14500000, "extra_ceiling": 12000000},
        1: {"label": "Tier 1 • Gigantes Tradicionais (G-12)", "upfront_min": 12000000, "upfront_max": 16000000, "bonus_min": 10000000, "bonus_max": 14000000, "tv_base": 8500000, "extra_ceiling": 6000000},
        2: {"label": "Tier 2 • Consolidados da Série A", "upfront_min": 6000000, "upfront_max": 8500000, "bonus_min": 5000000, "bonus_max": 7500000, "tv_base": 5200000, "extra_ceiling": 3200000},
        3: {"label": "Tier 3 • Emergentes da Série A", "upfront_min": 3000000, "upfront_max": 4500000, "bonus_min": 2500000, "bonus_max": 4000000, "tv_base": 3500000, "extra_ceiling": 1800000},
    },
    "B": {
        1: {"label": "Tier 1 • Favoritos de Massa (Série B)", "upfront_min": 2500000, "upfront_max": 3500000, "bonus_min": 2000000, "bonus_max": 3000000, "tv_base": 1800000, "extra_ceiling": 1200000},
        2: {"label": "Tier 2 • Tradicionais da Série B", "upfront_min": 1500000, "upfront_max": 2200000, "bonus_min": 1200000, "bonus_max": 1800000, "tv_base": 1350000, "extra_ceiling": 800000},
        3: {"label": "Tier 3 • Emergentes da Série B", "upfront_min": 900000, "upfront_max": 1300000, "bonus_min": 800000, "bonus_max": 1200000, "tv_base": 1000000, "extra_ceiling": 500000},
    },
    "C": {
        1: {"label": "Tier 1 • Massa Regional (Série C)", "upfront_min": 800000, "upfront_max": 1200000, "bonus_min": 700000, "bonus_max": 1000000, "tv_base": 400000, "extra_ceiling": 400000},
        2: {"label": "Tier 2 • Médios do Interior (Série C)", "upfront_min": 500000, "upfront_max": 750000, "bonus_min": 450000, "bonus_max": 700000, "tv_base": 300000, "extra_ceiling": 280000},
        3: {"label": "Tier 3 • Promovidos à Série C", "upfront_min": 350000, "upfront_max": 500000, "bonus_min": 300000, "bonus_max": 450000, "tv_base": 220000, "extra_ceiling": 200000},
    },
    "D": {
        1: {"label": "Tier 1 • Capital & Vitrine Estadual (Série D)", "upfront_min": 300000, "upfront_max": 450000, "bonus_min": 300000, "bonus_max": 450000, "tv_base": 200000, "extra_ceiling": 180000},
        2: {"label": "Tier 2 • Interior Tradicional (Série D)", "upfront_min": 200000, "upfront_max": 280000, "bonus_min": 180000, "bonus_max": 250000, "tv_base": 150000, "extra_ceiling": 120000},
        3: {"label": "Tier 3 • Emergentes Locais (Série D)", "upfront_min": 120000, "upfront_max": 180000, "bonus_min": 100000, "bonus_max": 150000, "tv_base": 100000, "extra_ceiling": 80000},
    }
}

SLOT_SHARES = {
    "MASTER": {"share": 0.58, "name": "Patrocínio Máster (Peito Central)", "default_months": 24},
    "SLEEVE": {"share": 0.25, "name": "Mangas & Ombros", "default_months": 12},
    "SHORTS": {"share": 0.17, "name": "Calção & Barra Traseira", "default_months": 12},
}

# ==============================================================================
# 3. INICIALIZAÇÃO DAS TABELAS DE PERSISTÊNCIA CONTÍNUA NO BANCO
# ==============================================================================
def get_db():
    import database as _db_mod
    return _db_mod.get_db()

def ensure_sponsorship_tables():
    conn = get_db()
    cur = conn.cursor()

    # 1. Contratos de Patrocínio Ativos e Históricos (Persistem entre temporadas!)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS club_sponsorships (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        slot_type TEXT NOT NULL,
        brand_id TEXT NOT NULL,
        brand_name TEXT NOT NULL,
        brand_segment TEXT NOT NULL,
        logo_url TEXT NOT NULL,
        slogan TEXT DEFAULT '',
        start_season TEXT NOT NULL,
        end_season TEXT NOT NULL,
        duration_months INTEGER DEFAULT 12,
        annual_value REAL DEFAULT 0.0,
        upfront_pct REAL DEFAULT 0.55,
        upfront_amount REAL DEFAULT 0.0,
        midseason_bonus_amount REAL DEFAULT 0.0,
        upfront_paid INTEGER DEFAULT 1,
        midseason_paid INTEGER DEFAULT 0,
        goal_description TEXT DEFAULT '',
        goal_type TEXT DEFAULT 'LEAGUE_TOP',
        status TEXT DEFAULT 'ACTIVE',
        last_recall_season TEXT DEFAULT '',
        recall_pct_applied REAL DEFAULT 0.0,
        buyout_absorbed REAL DEFAULT 0.0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 2. Cotas de Transmissão de TV & Streaming por Temporada
    cur.execute("""
    CREATE TABLE IF NOT EXISTS club_tv_rights (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        broadcaster_id TEXT NOT NULL,
        broadcaster_name TEXT NOT NULL,
        broadcaster_channel TEXT DEFAULT '',
        division_name TEXT DEFAULT 'Série A',
        tier_label TEXT DEFAULT '',
        base_quota REAL DEFAULT 0.0,
        fan_appeal_bonus REAL DEFAULT 0.0,
        prev_season_bonus REAL DEFAULT 0.0,
        total_quota REAL DEFAULT 0.0,
        paid_in_game INTEGER DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(save_id, season_year)
    )
    """)

    # 3. Livro-Razão Financeiro Contínuo da Diretoria (Histórico Imutável entre Anos)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS board_financial_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        save_id TEXT NOT NULL,
        season_year TEXT NOT NULL,
        in_game_date TEXT DEFAULT '',
        event_type TEXT NOT NULL,
        reference_key TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT DEFAULT '',
        amount REAL NOT NULL,
        status TEXT DEFAULT 'SCRIPT_READY',
        script_path TEXT DEFAULT '',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(save_id, reference_key)
    )
    """)

    # Garantir coluna sponsorship_revenue na tabela finances
    try:
        cur.execute("ALTER TABLE finances ADD COLUMN sponsorship_revenue REAL DEFAULT 0.0")
    except Exception:
        pass

    conn.commit()
    conn.close()

# ==============================================================================
# 4. MOTOR DE ANÁLISE HISTÓRICA CONTÍNUA (NUNCA ZERA DADOS DO PASSADO)
# ==============================================================================
def evaluate_club_historical_context(save_id="carreira_ativa"):
    """
    Analisa toda a trajetória histórica do clube desde a primeira temporada no save (ex: 2026 -> 2030),
    garantindo que os títulos, acessos, receitas e contratos dos anos anteriores determinem
    continuamente o Escalão (Tier), o prestígio de mercado e o orçamento da temporada atual.
    """
    ensure_sponsorship_tables()
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    sr = cur.fetchone()
    save_row = dict(sr) if sr else {}
    team_name = save_row.get("current_team_name") or "Seu Clube"
    team_id = int(save_row.get("current_team_id") or 0)
    cur_date = save_row.get("current_date") or "06/02/2030"

    # Descobrir todas as temporadas registradas no banco (ordem cronológica contínua)
    cur.execute("""
        SELECT DISTINCT season_year FROM (
            SELECT season_year FROM season_competitions WHERE save_id = ?
            UNION
            SELECT season_year FROM finances WHERE save_id = ?
            UNION
            SELECT season_year FROM matches WHERE save_id = ?
        ) WHERE season_year IS NOT NULL AND season_year != ''
        ORDER BY CAST(season_year AS INTEGER) ASC
    """, (save_id, save_id, save_id))
    all_seasons = [str(r[0]) for r in cur.fetchall() if str(r[0]).isdigit()]
    if not all_seasons:
        all_seasons = ["2026"]

    active_season = all_seasons[-1]
    prev_season = all_seasons[-2] if len(all_seasons) >= 2 else active_season

    # 1. Buscar a data real mais atualizada do jogo (DADOS_CARREIRA.json mais recente, saves ou última partida)
    career_date_obj = None
    try:
        import database
        c_yr, c_dt = database.get_active_career_context(save_id)
        if c_dt:
            career_date_obj = c_dt
            cur_date = f"{c_dt.day:02d}/{c_dt.month:02d}/{c_dt.year}"
            if str(c_dt.year) not in all_seasons and c_dt.year >= int(active_season):
                all_seasons.append(str(c_dt.year))
                prev_season = active_season
                active_season = str(c_dt.year)
            elif c_dt.year >= 2025:
                active_season = str(c_dt.year)
    except Exception:
        pass

    is_first_season = (len(all_seasons) <= 1)

    # Se não temos a data extraída do calendário do jogo pelo Live Editor, busca a última partida.
    # Mas se já temos a data do calendário do jogo (ex: Julho/Agosto sem jogos), NÃO sobrescreve por uma partida antiga!
    try:
        cur.execute("SELECT match_date FROM matches WHERE save_id = ? AND season_year = ? ORDER BY id DESC LIMIT 1", (save_id, active_season))
        last_m = cur.fetchone()
        if last_m and last_m["match_date"]:
            m_date_str = str(last_m["match_date"]).strip()
            if not career_date_obj:
                cur_date = m_date_str
            else:
                # Se a partida for posterior à data do calendário, aí sim atualiza
                try:
                    p = m_date_str.split("/") if "/" in m_date_str else m_date_str.split("-")
                    if len(p) == 3:
                        m_dt = datetime.date(int(p[2]), int(p[1]), int(p[0])) if "/" in m_date_str else (
                            datetime.date(int(p[0]), int(p[1]), int(p[2])) if len(p[0]) == 4 else datetime.date(int(p[2]), int(p[1]), int(p[0]))
                        )
                        if m_dt > career_date_obj:
                            cur_date = m_date_str
                except Exception:
                    pass
    except Exception:
        pass

    # Extrair o número do mês de forma universal (suporta DD/MM/YYYY, YYYY-MM-DD e datetime)
    month_num = 1
    try:
        s_date = str(cur_date).strip()
        if "/" in s_date:
            p = s_date.split("/")
            if len(p) == 3:
                month_num = int(p[1])
        elif "-" in s_date:
            p = s_date.split("-")
            if len(p) == 3:
                month_num = int(p[1]) if len(p[0]) == 4 else int(p[1])
    except Exception:
        month_num = 1

    # Verificar se há pendências de planejamento da virada de ano (TV não assinada ou contrato elegível a Recall/vago)
    has_new_year_pending = False
    if month_num == 1 and not is_first_season:
        try:
            cur.execute("SELECT 1 FROM club_tv_rights WHERE save_id = ? AND season_year = ? LIMIT 1", (save_id, active_season))
            tv_done = bool(cur.fetchone())
            cur.execute("SELECT COUNT(*) FROM club_sponsorships WHERE save_id = ? AND status = 'ACTIVE'", (save_id,))
            active_sp_cnt = cur.fetchone()[0] or 0
            cur.execute("""
                SELECT 1 FROM club_sponsorships
                WHERE save_id = ? AND status = 'ACTIVE'
                  AND CAST(COALESCE(start_season, '2026') AS INTEGER) < CAST(? AS INTEGER)
                  AND COALESCE(last_recall_season, '') != ?
                LIMIT 1
            """, (save_id, active_season, active_season))
            has_recall_pending = bool(cur.fetchone())
            has_new_year_pending = (not tv_done) or (active_sp_cnt < 3) or has_recall_pending
        except Exception:
            has_new_year_pending = True

    # Janelas Oficiais de Patrocínios (PARCELA ÚNICA ANUAL 100% À VISTA):
    # - Janeiro (mês 1): Abertura de Temporada — Novas Propostas (1 a 3 anos), Renovações com comparativo
    #   e Quebra de Contrato se o clube estiver acima das expectativas.
    # - Dezembro (mês 12): Fim de Temporada — Avaliação anual e Mesa de Rescisão para propostas melhores.
    # - Demais meses: Contratos vigentes em andamento.
    if month_num == 1:
        window_state = "INICIO_TEMPORADA"
        if is_first_season:
            window_label = f"Planejamento & Patrocínios — Início da Carreira (Janeiro/{active_season} • Parcela Única 100%)"
        else:
            window_label = f"Abertura de Temporada — Novos Patrocínios & Cota de TV (Janeiro/{active_season} • Parcela ÚNICA 100%)"
        window_open = True
    elif month_num == 12:
        window_state = "FIM_TEMPORADA"
        window_label = f"Fechamento de Temporada — Avaliação Anual & Propostas de Quebra (Dezembro/{active_season})"
        window_open = True
    else:
        window_state = "FORA_DE_EPOCA"
        next_yr_lbl = int(active_season) + 1 if str(active_season).isdigit() else active_season
        window_label = f"Temporada em Andamento ({cur_date} • Patrocínios pagos em Parcela Única 100% em Janeiro/{next_yr_lbl})"
        window_open = False

    # Construir linha do tempo contínua de todas as temporadas (Memória Histórica)
    cur.execute("SELECT * FROM season_competitions WHERE save_id = ? ORDER BY season_year ASC, id ASC", (save_id,))
    all_comps = [dict(r) for r in cur.fetchall()]

    # Também consultar standings e calendar_fixtures (essencial na 1ª temporada ou início de ano antes do 1º jogo!)
    standings_comps_by_season = {}
    try:
        cur.execute("""
            SELECT DISTINCT season_year, competition_name
            FROM standings
            WHERE save_id = ? AND competition_name IS NOT NULL AND competition_name != ''
        """, (save_id,))
        for r in cur.fetchall():
            sy = str(r["season_year"])
            standings_comps_by_season.setdefault(sy, []).append(str(r["competition_name"]))
    except Exception:
        pass

    try:
        cur.execute("""
            SELECT DISTINCT season_year, competition_name
            FROM calendar_fixtures
            WHERE save_id = ? AND competition_name IS NOT NULL AND competition_name != ''
        """, (save_id,))
        for r in cur.fetchall():
            sy = str(r["season_year"])
            standings_comps_by_season.setdefault(sy, []).append(str(r["competition_name"]))
    except Exception:
        pass

    cur.execute("SELECT * FROM manager_awards WHERE save_id = ? ORDER BY season_year ASC, id ASC", (save_id,))
    all_awards = [dict(r) for r in cur.fetchall()]

    cur.execute("SELECT * FROM finances WHERE save_id = ? ORDER BY season_year ASC", (save_id,))
    fin_by_season = {str(r["season_year"]): dict(r) for r in cur.fetchall()}

    cur.execute("""
        SELECT season_year,
               COALESCE(SUM(CASE WHEN transfer_type = 'SELL' THEN fee ELSE 0 END), 0.0) as sales,
               COALESCE(SUM(CASE WHEN transfer_type = 'BUY' THEN fee ELSE 0 END), 0.0) as spend
        FROM transfers
        WHERE save_id = ?
        GROUP BY season_year
    """, (save_id,))
    transfers_by_season = {str(r["season_year"]): {"sales": float(r["sales"]), "spend": float(r["spend"])} for r in cur.fetchall()}

    historical_timeline = []
    seasons_in_a = 0
    prev_season_titles = []
    all_career_titles = [a["title"] for a in all_awards if a.get("award_type") == "TROPHY"]
    current_division = "A"
    playing_libertadores = False
    playing_sulamericana = False
    is_defending_serie_a_champ = False
    is_defending_cup_champ = False
    prev_season_league_pos = "Campeão (1º)"

    last_known_div = "D"
    won_libertadores_career = any("libertadores" in t.lower() for t in all_career_titles)
    won_intercontinental_career = any("intercontinental" in t.lower() or "mundial" in t.lower() for t in all_career_titles)
    serie_a_titles_count = sum(1 for t in all_career_titles if "série a" in t.lower() or "brasileirão série a" in t.lower())

    for s_yr in all_seasons:
        s_comps = [c for c in all_comps if str(c["season_year"]) == s_yr]
        s_trophies = [a["title"] for a in all_awards if str(a["season_year"]) == s_yr and a.get("award_type") == "TROPHY"]
        div_detected = None
        comp_names_for_yr = [c["competition_name"] for c in s_comps] + standings_comps_by_season.get(s_yr, [])
        for raw_cn in comp_names_for_yr:
            cn = str(raw_cn or "").lower()
            if "série a" in cn or "serie a" in cn or cn == "brasileirão":
                div_detected = "A"
            elif ("série b" in cn or "serie b" in cn) and div_detected not in ("A",):
                div_detected = "B"
            elif ("série c" in cn or "serie c" in cn) and div_detected not in ("A", "B"):
                div_detected = "C"
            elif ("série d" in cn or "serie d" in cn) and div_detected not in ("A", "B", "C"):
                div_detected = "D"
            if s_yr in (active_season, prev_season):
                if "libertadores" in cn:
                    playing_libertadores = True
                elif "sul-americana" in cn or "sulamericana" in cn:
                    playing_sulamericana = True

        # Se o novo ano (ex: Janeiro/2031) ainda não tem partidas/competições gravadas, herda a divisão da temporada anterior!
        if div_detected is None:
            div_detected = last_known_div
        else:
            last_known_div = div_detected

        if div_detected == "A":
            seasons_in_a += 1
        if s_yr == active_season:
            current_division = div_detected
        if s_yr == prev_season:
            prev_season_titles = s_trophies
            for c in s_comps:
                cn = c["competition_name"].lower()
                if "série a" in cn:
                    prev_season_league_pos = c["final_position"]
                    if c["status"] == "CAMPEÃO" or ("campeão" in str(c.get("final_position") or "").lower() and "vice" not in str(c.get("final_position") or "").lower()):
                        is_defending_serie_a_champ = True
                if "copa do brasil" in cn and (c["status"] == "CAMPEÃO" or "campeão" in str(c.get("final_position") or "").lower()):
                    is_defending_cup_champ = True
            if any("série a" in t.lower() for t in prev_season_titles):
                is_defending_serie_a_champ = True
            if any("copa do brasil" in t.lower() for t in prev_season_titles):
                is_defending_cup_champ = True
            if any("libertadores" in t.lower() for t in prev_season_titles):
                playing_libertadores = True

        f_row = fin_by_season.get(s_yr, {})
        tr_row = transfers_by_season.get(s_yr, {"sales": 0.0, "spend": 0.0})

        historical_timeline.append({
            "season_year": s_yr,
            "is_current": (s_yr == active_season),
            "division": f"Série {div_detected}",
            "trophies": s_trophies,
            "trophies_count": len(s_trophies),
            "competitions": [{"name": c["competition_name"], "position": c["final_position"], "status": c["status"]} for c in s_comps],
            "club_valuation": float(f_row.get("club_valuation") or 18500000.0),
            "transfer_sales": max(float(f_row.get("transfers_revenue") or f_row.get("player_sales") or 0.0), tr_row["sales"]),
            "transfer_spend": max(float(f_row.get("transfer_spend") or 0.0), tr_row["spend"]),
            "total_revenue": float(f_row.get("total_revenue") or 0.0),
            "total_expenses": float(f_row.get("total_expenses") or 0.0),
            "net_profit": float(f_row.get("net_profit") or 0.0)
        })

    # Determinar Escalão (Tier) com base no clube + Regra do Pedágio + Mérito Contínuo
    t_lower = team_name.lower()
    tier_num = 3
    if current_division == "A":
        if any(k in t_lower for k in ["flamengo", "palmeiras"]):
            tier_num = 0
        elif any(k in t_lower for k in ["são paulo", "sao paulo", "corinthians", "atlético mineiro", "atletico-mg", "internacional", "grêmio", "gremio", "fluminense", "botafogo", "cruzeiro", "bahia"]):
            tier_num = 1
        elif any(k in t_lower for k in ["athletico", "fortaleza", "bragantino", "vasco", "vitória", "vitoria"]):
            tier_num = 2
        else:
            # Progressão Contínua por Mérito Histórico Acumulado (nunca zera a cada temporada!):
            # - Tier 0 (Super-Elite): Campeão Mundial/Intercontinental + Libertadores, ou Bicampeão Série A + Libertadores
            # - Tier 1 (Gigantes): Campeão da Libertadores, ou Bicampeão da Série A, ou Série A + Copa do Brasil
            # - Tier 2 (Consolidados): Campeão da Série A ou >= 2 anos na Série A com >= 4 títulos
            # - Tier 3 (Emergentes): Recém-chegado à Série A
            if (won_intercontinental_career and won_libertadores_career) or (serie_a_titles_count >= 2 and won_libertadores_career):
                tier_num = 0
            elif won_libertadores_career or serie_a_titles_count >= 2 or (is_defending_serie_a_champ and is_defending_cup_champ):
                tier_num = 1
            elif is_defending_serie_a_champ or (seasons_in_a >= 2 and len(all_career_titles) >= 4):
                tier_num = 2
            else:
                tier_num = 3
    elif current_division == "B":
        if any(k in t_lower for k in ["santos", "coritiba", "sport", "ceará", "ceara", "goiás", "goias", "américa", "america-mg"]):
            tier_num = 1
        elif any(k in t_lower for k in ["chapecoense", "ponte preta", "vila nova", "novorizontino", "avaí", "avai", "guarani"]):
            tier_num = 2
        elif any(k in t_lower for k in ["crb", "operário", "amazonas", "brusque", "mirassol"]):
            tier_num = 3
        else:
            tier_num = 2 if len(prev_season_titles) > 0 else 3
    elif current_division == "C":
        if any(k in t_lower for k in ["remo", "paysandu", "náutico", "nautico", "santa cruz", "figueirense"]):
            tier_num = 1
        elif any(k in t_lower for k in ["volta redonda", "botafogo-pb", "são bernardo", "csa", "ypiranga"]):
            tier_num = 2
        else:
            tier_num = 2 if len(prev_season_titles) > 0 else 3
    else:
        if any(k in t_lower for k in ["portuguesa", "bangu", "madureira", "américa-rn", "treze", "paraná", "joinville"]):
            tier_num = 1
        elif any(k in t_lower for k in ["água santa", "cascavel", "maricá", "hercílio"]):
            tier_num = 2
        else:
            tier_num = 3

    tier_cfg = TIER_FINANCIAL_MATRIX.get(current_division, TIER_FINANCIAL_MATRIX["A"]).get(tier_num, TIER_FINANCIAL_MATRIX["A"][3])

    # Multiplicador de Exposição de Marca pelos feitos acumulados e da temporada anterior (Continuidade Histórica!)
    exposure_mult = 1.0
    exposure_reasons = [f"Base {tier_cfg['label']}"]
    if won_intercontinental_career or any("intercontinental" in t.lower() or "mundial" in t.lower() for t in prev_season_titles):
        exposure_mult += 0.40
        exposure_reasons.append(f"+40% Campeão da Copa Intercontinental / Mundial")
    if won_libertadores_career or any("libertadores" in t.lower() for t in prev_season_titles):
        exposure_mult += 0.35
        exposure_reasons.append(f"+35% Campeão da CONMEBOL Libertadores")
    if is_defending_serie_a_champ:
        exposure_mult += 0.35
        exposure_reasons.append(f"+35% Atual Campeão do Brasileirão Série A ({prev_season})")
    if is_defending_cup_champ or any("copa do brasil" in t.lower() for t in all_career_titles):
        exposure_mult += 0.15
        exposure_reasons.append("+15% Campeão Recente da Copa do Brasil")
    if playing_libertadores:
        exposure_mult += 0.25
        exposure_reasons.append("+25% Vitrine Continental CONMEBOL Libertadores")
    elif playing_sulamericana:
        exposure_mult += 0.12
        exposure_reasons.append("+12% Vitrine CONMEBOL Sul-Americana")
    if any(k in t.lower() for t in all_career_titles[-3:] for k in ("supercopa", "carioc", "pernambucan", "paulist", "mineir", "gaúch", "gauch", "baian", "cearens", "paranaens", "catarinens", "goian", "nordeste", "estadual")):
        exposure_mult += 0.10
        exposure_reasons.append("+10% Campeão Estadual / Regional / Supercopa Recente")

    # Calcular Aproveitamento Geral do Técnico para Reuniões com a Diretoria
    cur.execute("""
        SELECT COUNT(*) as g,
               COALESCE(SUM(CASE WHEN (home_team_id = user_team_id AND home_score > away_score) OR (away_team_id = user_team_id AND away_score > home_score) THEN 1 ELSE 0 END), 0) as w,
               COALESCE(SUM(CASE WHEN home_score = away_score THEN 1 ELSE 0 END), 0) as d
        FROM matches
        WHERE save_id = ? AND is_user_match = 1
    """, (save_id,))
    m_stats = cur.fetchone()
    tot_g = int(m_stats["g"] or 0) if m_stats else 0
    tot_w = int(m_stats["w"] or 0) if m_stats else 0
    tot_d = int(m_stats["d"] or 0) if m_stats else 0
    win_rate = round(((tot_w * 3 + tot_d) / (tot_g * 3)) * 100, 1) if tot_g > 0 else 72.5
    manager_grade = "A+" if (win_rate >= 68 or is_defending_serie_a_champ) else ("A" if win_rate >= 58 else ("B" if win_rate >= 48 else "C"))

    # Orçamento atual no banco
    latest_fin = fin_by_season.get(active_season) or fin_by_season.get(prev_season) or {}
    cur_t_budget = float(latest_fin.get("transfer_budget") or 3214999.0)
    if cur_t_budget == 1500000.0:
        cur_t_budget = 3214999.0
    cur_w_budget = float(latest_fin.get("wage_budget") or 224800.0)
    if cur_w_budget == 120000.0:
        cur_w_budget = 224800.0
    cur_valuation = float(latest_fin.get("club_valuation") or 51637000.0)
    if cur_valuation == 18500000.0:
        cur_valuation = 51637000.0

    conn.close()

    is_above_expectations = bool(
        len(prev_season_titles) > 0
        or exposure_mult >= 1.10
        or win_rate >= 55.0
        or is_defending_serie_a_champ
        or is_defending_cup_champ
        or playing_libertadores
        or playing_sulamericana
    )

    return {
        "save_id": save_id,
        "team_id": team_id,
        "team_name": team_name,
        "active_season": active_season,
        "prev_season": prev_season,
        "in_game_date": cur_date,
        "month_num": month_num,
        "is_first_season": is_first_season,
        "window_state": window_state,
        "window_label": window_label,
        "window_open": window_open,
        "division": current_division,
        "tier_num": tier_num,
        "tier_label": tier_cfg["label"],
        "tier_config": tier_cfg,
        "exposure_multiplier": round(exposure_mult, 2),
        "exposure_reasons": exposure_reasons,
        "playing_libertadores": playing_libertadores,
        "is_defending_serie_a_champ": is_defending_serie_a_champ,
        "is_above_expectations": is_above_expectations,
        "prev_season_league_pos": prev_season_league_pos,
        "prev_season_titles": prev_season_titles,
        "all_career_titles": all_career_titles,
        "manager_grade": manager_grade,
        "career_aproveitamento_pct": win_rate,
        "current_transfer_budget": cur_t_budget,
        "current_wage_budget": cur_w_budget,
        "current_club_valuation": cur_valuation,
        "historical_timeline": historical_timeline
    }


# ==============================================================================
# 5. GERADOR DE PROPOSTAS DE PATROCÍNIO POR SLOT (COM EXCLUSIVIDADE DE SEGMENTO)
# ==============================================================================
def expire_finished_sponsorships(save_id="carreira_ativa", active_season=None):
    """Encerra automaticamente contratos cujo end_season já foi ultrapassado pela temporada ativa."""
    ensure_sponsorship_tables()
    if active_season is None:
        ctx = evaluate_club_historical_context(save_id)
        active_season = ctx.get("active_season")
    if not str(active_season or "").isdigit():
        return 0
    act_yr = int(active_season)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, end_season FROM club_sponsorships WHERE save_id = ? AND status = 'ACTIVE'", (save_id,))
    expired_ids = [r["id"] for r in cur.fetchall() if str(r["end_season"] or "").isdigit() and int(r["end_season"]) < act_yr]
    if expired_ids:
        cur.executemany("UPDATE club_sponsorships SET status = 'EXPIRED' WHERE id = ?", [(eid,) for eid in expired_ids])
        conn.commit()
    conn.close()
    return len(expired_ids)


def get_active_sponsorships(save_id="carreira_ativa"):
    ensure_sponsorship_tables()
    expire_finished_sponsorships(save_id)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM club_sponsorships
        WHERE save_id = ? AND status = 'ACTIVE'
        ORDER BY CASE slot_type WHEN 'MASTER' THEN 1 WHEN 'SLEEVE' THEN 2 ELSE 3 END
    """, (save_id,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def generate_renewal_proposal(save_id, slot_type, expired_deal):
    """Gera proposta de renovação com o mesmo patrocinador após o término do contrato, mostrando o aumento exato."""
    if not expired_deal:
        return None
    ctx = evaluate_club_historical_context(save_id)
    slot_cfg = SLOT_SHARES.get(slot_type, SLOT_SHARES["MASTER"])
    share = slot_cfg["share"]
    t_cfg = ctx["tier_config"]
    base_upfront = ((t_cfg["upfront_min"] + t_cfg["upfront_max"]) / 2.0) * share
    base_bonus = ((t_cfg["bonus_min"] + t_cfg["bonus_max"]) / 2.0) * share
    mult = min(ctx["exposure_multiplier"], 1.50)
    market_ref = round(((base_upfront + base_bonus) * mult) / 10000.0) * 10000.0

    prev_annual = float(expired_deal.get("annual_value") or 0.0)
    prev_months = int(expired_deal.get("duration_months") or 12)
    prev_years = max(1, round(prev_months / 12))

    # Renovação de 2 anos com prêmio de fidelidade (+14%) e garantia de valorização mínima (+10%)
    new_years = 2
    new_months = 24
    min_loyalty = prev_annual * (1.14 if ctx.get("is_above_expectations") else 1.08)
    new_annual = round(max(market_ref * 1.14, min_loyalty) / 10000.0) * 10000.0
    inc_amt = new_annual - prev_annual
    inc_pct = int(round((inc_amt / prev_annual) * 100.0)) if prev_annual > 0 else 0

    return {
        "brand_id": expired_deal.get("brand_id"),
        "brand_name": expired_deal.get("brand_name"),
        "brand_segment": expired_deal.get("brand_segment"),
        "logo_url": expired_deal.get("logo_url"),
        "slogan": expired_deal.get("slogan") or "Parceria renovada com o clube",
        "slot_type": slot_type,
        "slot_label": slot_cfg["name"],
        "is_renewal": True,
        "duration_months": new_months,
        "duration_years": new_years,
        "annual_value": new_annual,
        "upfront_amount": new_annual,
        "midseason_bonus_amount": 0.0,
        "upfront_pct": 100,
        "previous_duration_years": prev_years,
        "previous_start_season": expired_deal.get("start_season"),
        "previous_end_season": expired_deal.get("end_season"),
        "previous_annual_value": prev_annual,
        "increase_amount": inc_amt,
        "increase_pct": inc_pct,
        "goal_description": "Manter o clube competitivo no topo da divisão e cumprir metas anuais" if ctx["division"] == "A" else "Consolidar o acesso e brigar por títulos na temporada",
        "goal_strict_buyout": "Manter aproveitamento acima de 60% e vaga nas finais",
        "termination_fee": 0.0,
    }

def generate_slot_proposals(save_id="carreira_ativa", slot_type="MASTER"):
    """
    Gera 3 propostas concorrentes reais para o slot solicitado (MASTER, SLEEVE, SHORTS),
    respeitando a Regra de Exclusividade de Segmento com os patrocinadores já ativos nos outros slots,
    e calculando os valores conforme o histórico contínuo do clube.
    """
    ctx = evaluate_club_historical_context(save_id)
    active_deals = get_active_sponsorships(save_id)

    # Segmentos bloqueados pelos OUTROS slots ativos (Regra de Exclusividade de Marca)
    blocked_segments = set()
    current_slot_deal = None
    for d in active_deals:
        if d["slot_type"] == slot_type:
            current_slot_deal = d
        else:
            blocked_segments.add(d["brand_segment"])

    div_order = {"D": 1, "C": 2, "B": 3, "A": 4}
    club_div_rank = div_order.get(ctx["division"], 4)

    # Filtrar marcas compatíveis com o slot e sem conflito de segmento
    eligible_brands = []
    for b in SPONSORS_CATALOG:
        if slot_type not in b["slots"]:
            continue
        if b["segment"] in blocked_segments:
            continue
        if current_slot_deal and b["id"] == current_slot_deal["brand_id"]:
            continue
        brand_min_rank = div_order.get(b.get("min_div", "D"), 1)
        if brand_min_rank <= club_div_rank + 1:
            eligible_brands.append(b)

    if len(eligible_brands) < 3:
        eligible_brands = [b for b in SPONSORS_CATALOG if slot_type in b["slots"] and (not current_slot_deal or b["id"] != current_slot_deal["brand_id"])]

    # Selecionar 3 perfis distintos: 1 Conservador (Caixa Imediato), 1 Equilibrado, 1 Arrojado (Metas Altas / Compra de Multa)
    random.seed(f"{save_id}_{ctx['active_season']}_{slot_type}_{len(active_deals)}")
    shuffled = list(eligible_brands)
    random.shuffle(shuffled)
    selected = shuffled[:3]

    slot_cfg = SLOT_SHARES.get(slot_type, SLOT_SHARES["MASTER"])
    share = slot_cfg["share"]
    t_cfg = ctx["tier_config"]

    # Base anual do pacote para este slot
    base_upfront = ((t_cfg["upfront_min"] + t_cfg["upfront_max"]) / 2.0) * share
    base_bonus = ((t_cfg["bonus_min"] + t_cfg["bonus_max"]) / 2.0) * share

    # Aplicar multiplicador moderado pelos títulos da carreira (limitado ao teto realista da divisão)
    mult = min(ctx["exposure_multiplier"], 1.45)
    slot_upfront_ref = round((base_upfront * mult) / 10000.0) * 10000.0
    slot_bonus_ref = round((base_bonus * mult) / 10000.0) * 10000.0

    # Se já existe contrato ativo neste slot, calcular Multa Rescisória (40% do saldo restante)
    termination_fee = 0.0
    cur_deal_annual = 0.0
    is_buyout_scenario = bool(current_slot_deal and current_slot_deal.get("status") == "ACTIVE")
    if is_buyout_scenario:
        cur_deal_annual = float(current_slot_deal.get("annual_value") or 0.0)
        rem_balance = float(current_slot_deal.get("midseason_bonus_amount") or 0.0)
        if int(current_slot_deal.get("end_season") or ctx["active_season"]) > int(ctx["active_season"]):
            rem_balance += cur_deal_annual
        if rem_balance <= 0:
            rem_balance = cur_deal_annual * 0.5
        termination_fee = round((rem_balance * 0.40) / 5000.0) * 5000.0

    champ_boost = 0.06 if ctx.get("is_defending_serie_a_champ") else (0.03 if ctx.get("division") == "A" else 0.0)

    proposals = []
    # 3 perfis com durações de 1, 2 e 3 anos — contratos mais longos pagam mais por ano!
    profiles = [
        {
            "profile_tag": "CURTO PRAZO (1 ANO • 100% À VISTA)",
            "buyout_pct_boost": 0.22 + champ_boost,
            "duration_factor": 1.00,
            "upfront_factor": 1.00,
            "bonus_factor": 0.85,
            "upfront_pct": 1.0,
            "duration_months": 12,
            "duration_years": 1,
            "goal_desc": "Garantir Vaga no G-6 do Brasileirão Série A e avançar às Quartas de Copa" if ctx["division"] == "A" else "Brigar no G-4 pelo Acesso de Divisão",
            "goal_strict": "Terminar no G-4 do Brasileirão Série A e chegar às Semifinais de Copa Nacional",
            "covers_buyout_pct": 1.0
        },
        {
            "profile_tag": "MÉDIO PRAZO (2 ANOS • +14%/ANO POR VÍNCULO)",
            "buyout_pct_boost": 0.34 + champ_boost,
            "duration_factor": 1.14,
            "upfront_factor": 1.02,
            "bonus_factor": 1.05,
            "upfront_pct": 1.0,
            "duration_months": 24,
            "duration_years": 2,
            "goal_desc": "Classificação Direta no G-4 da Libertadores e Final de Copa Nacional" if ctx["division"] == "A" else "Conquistar o Acesso Direto com Vice-Liderança",
            "goal_strict": "Disputar o Título do Brasileirão Série A (Top 2) e Semifinal da Libertadores",
            "covers_buyout_pct": 1.0
        },
        {
            "profile_tag": "LONGO PRAZO (3 ANOS • +28%/ANO POR VÍNCULO)",
            "buyout_pct_boost": 0.48 + champ_boost,
            "duration_factor": 1.28,
            "upfront_factor": 1.04,
            "bonus_factor": 1.22,
            "upfront_pct": 1.0,
            "duration_months": 36,
            "duration_years": 3,
            "goal_desc": "Obrigação de Título Oficial na Temporada (Série A, Copa do Brasil ou Libertadores)" if ctx["division"] == "A" else "Ser Campeão com Título da Divisão",
            "goal_strict": "Obrigatoriedade de Conquistar a Taça da Série A ou Libertadores",
            "covers_buyout_pct": 1.0
        }
    ]

    for idx, b in enumerate(selected):
        prof = profiles[idx % len(profiles)]
        dur_factor = float(prof.get("duration_factor") or 1.0)
        if is_buyout_scenario and cur_deal_annual > 0:
            target_annual = max((slot_upfront_ref + slot_bonus_ref) * dur_factor, cur_deal_annual * (1.0 + prof["buyout_pct_boost"]))
            total_annual = round(target_annual / 10000.0) * 10000.0
        else:
            raw_upfront = round((slot_upfront_ref * prof["upfront_factor"] * dur_factor) / 5000.0) * 5000.0
            raw_bonus = round((slot_bonus_ref * prof["bonus_factor"] * dur_factor) / 5000.0) * 5000.0
            total_annual = raw_upfront + raw_bonus
        upfront_val = total_annual
        bonus_val = 0.0

        diff_amt = max(0.0, total_annual - cur_deal_annual) if is_buyout_scenario else 0.0
        diff_pct = int(round((diff_amt / cur_deal_annual) * 100.0)) if (is_buyout_scenario and cur_deal_annual > 0) else 0

        proposals.append({
            "brand_id": b["id"],
            "brand_name": b["name"],
            "brand_segment": b["segment"],
            "logo_url": b["logo"],
            "slogan": b["slogan"],
            "slot_type": slot_type,
            "slot_label": slot_cfg["name"],
            "profile_tag": prof["profile_tag"],
            "duration_months": prof["duration_months"],
            "duration_years": prof["duration_years"],
            "annual_value": total_annual,
            "upfront_amount": upfront_val,
            "midseason_bonus_amount": 0.0,
            "upfront_pct": 100,
            "goal_description": prof["goal_desc"],
            "goal_strict_buyout": prof["goal_strict"],
            "existing_contract": current_slot_deal,
            "is_buyout_scenario": is_buyout_scenario,
            "current_annual_ref": cur_deal_annual,
            "increase_amount": diff_amt,
            "increase_pct": diff_pct,
            "buyout_badge": f"+{diff_pct}% Valorização (+${diff_amt:,.0f}/ano)" if is_buyout_scenario and diff_amt > 0 else "",
            "termination_fee": termination_fee,
            "sponsor_can_pay_buyout": (termination_fee > 0),
            "buyout_coverage_pct": 100
        })

    return proposals


# ==============================================================================
# 6. COTAS OFICIAIS DE TRANSMISSÃO DE TV & STREAMING
# ==============================================================================
def get_tv_rights_status(save_id="carreira_ativa"):
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM club_tv_rights WHERE save_id = ? AND season_year = ?", (save_id, s_year))
    existing = cur.fetchone()
    conn.close()

    if existing:
        return {"signed": True, "contract": dict(existing), "offers": []}

    base_tv = float(ctx["tier_config"]["tv_base"])
    div = str(ctx.get("division") or "C").upper()

    # 45% Fixo, 25% Apelo/Torcida, 30% Desempenho do Ano Anterior
    fixed_part = round((base_tv * 0.45) / 10000.0) * 10000.0
    fan_part = round((base_tv * 0.25 * min(ctx["exposure_multiplier"], 1.35)) / 10000.0) * 10000.0
    perf_mult = 1.40 if ctx["is_defending_serie_a_champ"] else (1.20 if len(ctx["prev_season_titles"]) > 0 else 1.0)
    perf_part = round((base_tv * 0.30 * perf_mult) / 10000.0) * 10000.0
    total_ref = fixed_part + fan_part + perf_part

    def _round10k(val):
        return max(50000.0, round(float(val) / 10000.0) * 10000.0)

    # ==========================================================================
    # ECOSSISTEMA DE REDES DE TV EXCLUSIVO DO EA FC 27 (FCM 27)
    # - Série D: FFU / Rede Record (exclusiva da Série D)
    # - Série C: CazéTV e GETV (valores da Série C)
    # - Série B: CazéTV e GETV (valores da Série B)
    # - Série A: Rede Globo (exclusiva da Série A) e CazéTV (valores da Série A)
    # ==========================================================================
    import game_config
    if game_config.is_fc27():
        if div == "D":
            ffu_record_offer = {
                "broadcaster_id": "ffu_record_fc27",
                "broadcaster_name": "FFU • Rede Record (Série D)",
                "broadcaster_channel": "TV Aberta & Transmissão Oficial FFU",
                "badge": "EXCLUSIVA SÉRIE D • FCM 27",
                "base_quota": _round10k(fixed_part * 0.90),
                "fan_appeal_bonus": _round10k(fan_part * 0.90),
                "prev_season_bonus": _round10k(perf_part * 0.85),
                "total_quota": _round10k(total_ref * 0.90),
                "description": "Transmissão oficial da Rede Record / FFU exclusiva para clubes da Série D no EA FC 27, com cota integral à vista."
            }
            return {"signed": False, "contract": None, "offers": [ffu_record_offer]}

        caze_mult_27 = 1.00 if div == "A" else (0.98 if div == "B" else 0.88)
        caze_offer_27 = {
            "broadcaster_id": "cazetv_fc27",
            "broadcaster_name": f"CazéTV (YouTube • Série {div})",
            "broadcaster_channel": "Streaming Digital & Engajamento Nacional",
            "badge": "ALCANCE DIGITAL" if div == "C" else ("VITRINE ACESSO SÉRIE B" if div == "B" else "SUPER EXPOSIÇÃO SÉRIE A"),
            "base_quota": _round10k(fixed_part * caze_mult_27 * 0.95),
            "fan_appeal_bonus": _round10k(fan_part * caze_mult_27 * 1.12),
            "prev_season_bonus": _round10k(perf_part * caze_mult_27),
            "total_quota": _round10k(total_ref * caze_mult_27),
            "description": (
                f"Cobertura nacional multiplataforma da CazéTV para a Série {div} (EA FC 27), com bônus de audiência digital e cota creditada à vista."
            )
        }

        if div in ("B", "C"):
            getv_mult_27 = 0.94 if div == "B" else 0.82
            getv_offer_27 = {
                "broadcaster_id": "getv_fc27",
                "broadcaster_name": f"GETV • Canal Esportivo (Série {div})",
                "broadcaster_channel": "TV por Assinatura & Streaming Esportivo",
                "badge": f"EXCLUSIVA SÉRIE {div} • FCM 27",
                "base_quota": _round10k(fixed_part * getv_mult_27),
                "fan_appeal_bonus": _round10k(fan_part * getv_mult_27 * 0.92),
                "prev_season_bonus": _round10k(perf_part * getv_mult_27),
                "total_quota": _round10k(total_ref * getv_mult_27),
                "description": (
                    f"Pacote oficial da GETV voltado exclusivamente às Séries B e C no EA FC 27, garantindo estabilidade de caixa na Série {div}."
                )
            }
            return {"signed": False, "contract": None, "offers": [caze_offer_27, getv_offer_27]}

        # Série A (div == "A"): Rede Globo exclusiva da Série A + CazéTV
        globo_offer_27 = {
            "broadcaster_id": "globo_fc27",
            "broadcaster_name": "Rede Globo (TV Aberta + SporTV + Premiere)",
            "broadcaster_channel": "TV Aberta, Fechada & Pay-Per-View Nacional",
            "badge": "EXCLUSIVA SÉRIE A • MAIOR COTA",
            "base_quota": _round10k(fixed_part * 1.06),
            "fan_appeal_bonus": _round10k(fan_part * 1.05),
            "prev_season_bonus": _round10k(perf_part * 1.05),
            "total_quota": _round10k(total_ref * 1.06),
            "description": "Contrato exclusivo da Rede Globo para a elite da Série A no EA FC 27, com a maior cota fixa garantida à vista."
        }
        return {"signed": False, "contract": None, "offers": [globo_offer_27, caze_offer_27]}

    # ==========================================================================
    # ECOSSISTEMA PADRÃO DO EA FC 26 (FCM 26) — MANTIDO 100% INTACTO
    # ==========================================================================

    xsport_offer = {
        "broadcaster_id": "xsport_tv",
        "broadcaster_name": "XSport (Transmissão Regional / Básica)",
        "broadcaster_channel": "Canal Esportivo Básico & Streaming Regional",
        "badge": "PACOTE BÁSICO / ENTRADA",
        "base_quota": _round10k(fixed_part * 0.72),
        "fan_appeal_bonus": _round10k(fan_part * 0.70),
        "prev_season_bonus": _round10k(perf_part * 0.70),
        "total_quota": _round10k(total_ref * (0.85 if div == "D" else 0.72)),
        "description": f"Contrato de entrada da XSport para a Série {div}: cota básica garantida à vista no início da temporada."
    }

    prime_offer = {
        "broadcaster_id": "prime_video",
        "broadcaster_name": "Amazon Prime Video" + (" & Pacote Internacional" if div == "A" else f" (Streaming Série {div})"),
        "broadcaster_channel": "Streaming Global & Copas" if div == "A" else "Streaming Nacional sob Demanda",
        "badge": "VITRINE SUL-AMERICANA" if div == "A" else "STREAMING NACIONAL",
        "base_quota": _round10k(fixed_part * (1.02 if div == "A" else 0.96)),
        "fan_appeal_bonus": fan_part,
        "prev_season_bonus": _round10k(perf_part * (1.08 if div == "A" else 1.0)),
        "total_quota": _round10k(total_ref * (1.04 if div == "A" else (0.94 if div == "B" else 0.98))),
        "description": (
            "Acordo premium valorizando clubes classificados para torneios continentais e fases agudas da Copa do Brasil."
            if div == "A"
            else f"Transmissão nacional via streaming para a Série {div}, com pagamento integral à vista."
        )
    }

    caze_mult = 1.02 if div == "A" else (0.98 if div == "B" else 0.88)
    caze_offer = {
        "broadcaster_id": "cazetv_livemode",
        "broadcaster_name": "CazéTV & LiveMode (YouTube)" if div in ("A", "B") else "CazéTV (YouTube • Série C)",
        "broadcaster_channel": "Streaming Digital & Engajamento Jovem",
        "badge": "BÔNUS DE ENGAJAMENTO & VITRINE" if div in ("A", "B") else "ALCANCE DIGITAL (SÉRIE C)",
        "base_quota": _round10k(fixed_part * caze_mult * 0.92),
        "fan_appeal_bonus": _round10k(fan_part * caze_mult * 1.15),
        "prev_season_bonus": _round10k(perf_part * caze_mult),
        "total_quota": _round10k(total_ref * caze_mult),
        "description": (
            "Transmissão multiplataforma com alta exposição para patrocinadores de camisa e bônus de audiência digital."
            if div in ("A", "B")
            else "Pacote especial da CazéTV para clubes de massa da Série C com valor enxuto e forte exposição digital."
        )
    }

    globo_offer = {
        "broadcaster_id": "globo_premiere",
        "broadcaster_name": "Grupo Globo (TV Aberta + SporTV + Premiere)" if div == "A" else "Grupo Globo (SporTV + Premiere • Série B)",
        "broadcaster_channel": "TV Aberta & Pay-Per-View Nacional" if div == "A" else "TV Fechada & Pay-Per-View Nacional",
        "badge": "MAIOR COTA FIXA GARANTIDA",
        "base_quota": fixed_part,
        "fan_appeal_bonus": fan_part,
        "prev_season_bonus": perf_part,
        "total_quota": _round10k(total_ref),
        "description": f"Cota integral de transmissão da Série {div} creditada 100% à vista no início da temporada."
    }

    # Filtrar emissoras realisticamente conforme a divisão atual do clube:
    # - Série D: apenas XSport (mais básica/barata)
    # - Série C: XSport (básica), CazéTV (valor mais baixo Série C) e Amazon Prime Video (sem Globo)
    # - Série B: Grupo Globo (valores Série B), CazéTV e Amazon Prime Video
    # - Série A: Grupo Globo (valores Série A), CazéTV e Amazon Prime Video
    if div == "D":
        offers = [xsport_offer]
    elif div == "C":
        offers = [xsport_offer, caze_offer, prime_offer]
    elif div == "B":
        offers = [globo_offer, caze_offer, prime_offer]
    else:
        offers = [globo_offer, caze_offer, prime_offer]

    return {"signed": False, "contract": None, "offers": offers}


# ==============================================================================
# 7. MATRIZ OFICIAL DE PREMIAÇÕES POR COMPETIÇÃO (SEÇÃO 8 DO MANUAL)
# ==============================================================================
SERIE_A_PRIZE_TABLE = {
    1: 9500000, 2: 8800000, 3: 8200000, 4: 7700000,
    5: 7200000, 6: 6800000, 7: 6400000, 8: 6000000,
    9: 5600000, 10: 5200000, 11: 4700000, 12: 4200000,
    13: 3700000, 14: 3200000, 15: 2800000, 16: 2400000
}

def calculate_claimable_prizes(save_id="carreira_ativa"):
    """
    Calcula as premiações esportivas conquistadas pelo clube na temporada atual (2030).
    Conforme a governança do clube solicitada pelo usuário:
      - As premiações da temporada anterior (2029) foram desconsideradas pois já entraram no orçamento inicial gerado pelo game no início de 2030.
      - As premiações da temporada atual (2030) são mantidas em tracking/somadas internamente para compor o orçamento inicial da temporada 2031 (sem opção de injeção imediata no jogo).
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    conn = get_db()
    cur = conn.cursor()

    # Avaliar EXCLUSIVAMENTE competições da temporada ativa (2030)
    cur.execute("""
        SELECT * FROM season_competitions
        WHERE save_id = ? AND season_year = ?
        ORDER BY id ASC
    """, (save_id, ctx["active_season"]))
    comps = [dict(r) for r in cur.fetchall()]
    conn.close()

    prizes = []
    for c in comps:
        s_yr = str(c["season_year"])
        c_name = c["competition_name"]
        cn_low = c_name.lower()
        status = c["status"]
        f_pos = c["final_position"]
        fp_low = f_pos.lower()
        wins = int(c.get("wins") or 0)

        # Só gera premiação final para torneios já concluídos/campeões/eliminados
        is_champ = (status == "CAMPEÃO" or ("campeão" in fp_low and "vice" not in fp_low and status != "EM_DISPUTA"))
        is_vice = ("vice" in fp_low and status != "EM_DISPUTA")

        prize_val = 0.0
        reason_label = ""

        if "supercopa" in cn_low and status != "EM_DISPUTA":
            if is_champ:
                prize_val = 2000000.0
                reason_label = f"Campeão da Supercopa do Brasil {s_yr}"
            elif is_vice:
                prize_val = 1000000.0
                reason_label = f"Vice-Campeão da Supercopa do Brasil {s_yr}"

        elif "carioc" in cn_low and status != "EM_DISPUTA":
            if is_champ:
                prize_val = 1100000.0
                reason_label = f"Campeão do Cariocão {s_yr}"
            elif is_vice:
                prize_val = 450000.0
                reason_label = f"Vice-Campeão do Cariocão {s_yr}"
            elif "semi" in fp_low:
                prize_val = 250000.0
                reason_label = f"Semifinalista do Cariocão {s_yr}"

        elif "série a" in cn_low and status != "EM_DISPUTA":
            pos_n = int(c.get("position_numeric") or (1 if is_champ else (2 if is_vice else 0)))
            if pos_n in SERIE_A_PRIZE_TABLE:
                prize_val = float(SERIE_A_PRIZE_TABLE[pos_n])
                reason_label = f"Premiação Oficial CBF ({pos_n}º Lugar • Brasileirão Série A {s_yr})"

        elif "série b" in cn_low and status != "EM_DISPUTA":
            if is_champ:
                prize_val = 1200000.0
                reason_label = f"Campeão do Brasileirão Série B {s_yr}"
            elif is_vice:
                prize_val = 850000.0
                reason_label = f"Vice-Campeão da Série B {s_yr}"

        elif "copa do brasil" in cn_low and status != "EM_DISPUTA":
            if is_champ:
                prize_val = 18200000.0
                reason_label = f"Campeão da Copa do Brasil {s_yr} (Cotas Cumulativas CBF)"
            elif is_vice:
                prize_val = 9620000.0
                reason_label = f"Vice-Campeão da Copa do Brasil {s_yr} (Cotas Cumulativas CBF)"
            elif "semi" in fp_low:
                prize_val = 3620000.0
                reason_label = f"Semifinalista da Copa do Brasil {s_yr}"
            elif "quarta" in fp_low:
                prize_val = 1920000.0
                reason_label = f"Quartas de Final da Copa do Brasil {s_yr}"
            elif "oitava" in fp_low:
                prize_val = 1070000.0
                reason_label = f"Oitavas de Final da Copa do Brasil {s_yr}"

        elif "libertadores" in cn_low and status != "EM_DISPUTA":
            win_bonus = min(wins, 6) * 330000.0
            if is_champ:
                prize_val = 29250000.0 + win_bonus
                reason_label = f"Campeão da CONMEBOL Libertadores {s_yr}"
            elif is_vice:
                prize_val = 15250000.0 + win_bonus
                reason_label = f"Vice-Campeão da CONMEBOL Libertadores {s_yr}"
            elif "semi" in fp_low:
                prize_val = 8250000.0 + win_bonus
                reason_label = f"Semifinalista da CONMEBOL Libertadores {s_yr}"
            elif "quarta" in fp_low:
                prize_val = 5950000.0 + win_bonus
                reason_label = f"Quartas de Final da CONMEBOL Libertadores {s_yr}"
            elif "oitava" in fp_low:
                prize_val = 4250000.0 + win_bonus
                reason_label = f"Oitavas de Final da CONMEBOL Libertadores {s_yr} (Grupos + {min(wins,6)}V + Oitavas)"

        if prize_val > 0:
            ref_key = f"PRIZE_{s_yr}_{c_name.upper().replace(' ', '_')}"
            next_season = int(s_yr) + 1
            prizes.append({
                "reference_key": ref_key,
                "season_year": s_yr,
                "competition_name": c_name,
                "title": reason_label,
                "amount": prize_val,
                "is_current_active_season": True,
                "already_claimed": False,
                "status": f"ACUMULADO_PARA_{next_season}",
                "rollover_season": next_season
            })

    return prizes


# ==============================================================================
# 8. PONTE 1 CLIQUE COM O LIVE EDITOR (GERAÇÃO DE APLICAR_VERBA_DIRETORIA.lua)
# ==============================================================================
def deploy_lua_budget_script(save_id, amount_to_add, event_title, ref_key):
    """
    Gera o script Lua oficial APLICAR_VERBA_DIRETORIA.lua que soma o aporte aprovado
    ao orçamento real do clube no FC 26 usando GetUserTransferBudget() + SetUserTransferBudget(),
    com trava anti-duplicidade na memória do Live Editor.
    """
    ctx = evaluate_club_historical_context(save_id)
    team_id = ctx["team_id"]
    team_name = ctx["team_name"]
    int_amount = int(round(float(amount_to_add)))

    import game_config
    game_lbl = game_config.get_game_label()
    lua_code = f"""-- ============================================================================
-- IMERSAO MODO CARREIRA - {game_lbl} (LIVE EDITOR F9)
-- SCRIPT DE INJECAO ORCAMENTARIA OFICIAL DA DIRETORIA & PATROCINADORES
-- Evento: {event_title}
-- Clube:  {team_name} (ID: {team_id})
-- Valor:  {'+' if int_amount >= 0 else ''}$ {int_amount}
-- Chave:  {ref_key}
-- ============================================================================

local EVENT_KEY = "{ref_key}"
local TARGET_TEAM_ID = {team_id}
local AMOUNT_DELTA = {int_amount}

if not _G.CAREER_VAULT_APPLIED_EVENTS then
    _G.CAREER_VAULT_APPLIED_EVENTS = {{}}
end

if _G.CAREER_VAULT_APPLIED_EVENTS[EVENT_KEY] then
    local msg_dup = "[Diretoria] Este aporte (" .. EVENT_KEY .. ") ja foi aplicado nesta sessao do jogo!"
    if LOGGER and LOGGER.LogWarning then LOGGER:LogWarning(msg_dup) else print(msg_dup) end
    return
end

local get_budget_fn = GetUserTransferBudget or GetTransferBudget
local set_budget_fn = SetUserTransferBudget or SetTransferBudget

if type(get_budget_fn) ~= "function" or type(set_budget_fn) ~= "function" then
    local msg_err = "[Diretoria] ERRO: Abra o seu save do Modo Carreira antes de rodar este script!"
    if LOGGER and LOGGER.LogError then LOGGER:LogError(msg_err) else print(msg_err) end
    return
end

local ok_cur, saldo_atual = pcall(get_budget_fn)
if not ok_cur or not saldo_atual then
    local msg_err2 = "[Diretoria] Nao foi possivel ler o orcamento atual. Certifique-se de estar dentro do menu da carreira."
    if LOGGER and LOGGER.LogError then LOGGER:LogError(msg_err2) else print(msg_err2) end
    return
end

local novo_saldo = math.max(0, math.floor(tonumber(saldo_atual) + AMOUNT_DELTA))
local ok_set = pcall(set_budget_fn, novo_saldo)

if ok_set then
    _G.CAREER_VAULT_APPLIED_EVENTS[EVENT_KEY] = true
    local msg_ok = string.format("[Diretoria %s] Aporte '%s' APLICADO! Orcamento: $%d -> $%d", "{team_name}", "{event_title}", math.floor(saldo_atual), novo_saldo)
    if LOGGER and LOGGER.LogInfo then LOGGER:LogInfo(msg_ok) else print(msg_ok) end
else
    local msg_fail = "[Diretoria] Falha ao gravar o novo orcamento via SetUserTransferBudget."
    if LOGGER and LOGGER.LogError then LOGGER:LogError(msg_fail) else print(msg_fail) end
end
"""

    deployed_paths = []
    uprof = os.environ.get("USERPROFILE", os.path.expanduser("~"))
    sync_folder = game_config.get_sync_folder_name()
    app_folder = game_config.get_app_folder_name()
    candidate_dirs = [
        BASE_DIR,
        os.path.join(uprof, "Desktop", app_folder),
        os.path.join(uprof, "Desktop", sync_folder),
    ]
    if not game_config.is_fc27():
        candidate_dirs.append(os.path.join(uprof, "Desktop"))
    candidate_dirs.extend(game_config.get_live_editor_lua_dirs())

    for d in candidate_dirs:
        if os.path.exists(d):
            try:
                target_file = os.path.join(d, "APLICAR_VERBA_DIRETORIA.lua")
                with open(target_file, "w", encoding="utf-8") as f:
                    f.write(lua_code)
                deployed_paths.append(target_file)
            except Exception:
                pass

    return deployed_paths[0] if deployed_paths else "APLICAR_VERBA_DIRETORIA.lua", deployed_paths, lua_code


def deploy_accumulated_season_budget_script(save_id="carreira_ativa"):
    """
    Acumula TODOS os contratos imediatos assinados na temporada ativa
    (1ª parcela dos patrocínios de uniforme + Cota de TV) em UM ÚNICO script
    APLICAR_VERBA_DIRETORIA.lua para que o usuário execute o F9 apenas 1 vez!
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = str(ctx["active_season"])
    active_deals = get_active_sponsorships(save_id)
    tv_state = get_tv_rights_status(save_id)

    parts_desc = []
    total_immediate = 0.0
    for d in active_deals:
        if d.get("status") == "ACTIVE":
            amt = float(d.get("annual_value") or d.get("upfront_amount") or 0.0)
            total_immediate += amt
            parts_desc.append(f"{d['brand_name']} (${amt:,.0f})")

    if tv_state.get("signed") and tv_state.get("contract"):
        tv_c = tv_state["contract"]
        tv_amt = float(tv_c.get("total_quota") or 0.0)
        total_immediate += tv_amt
        parts_desc.append(f"TV {tv_c['broadcaster_name']} (${tv_amt:,.0f})")

    ev_title = f"Pacote Acumulado {s_year}: " + (" + ".join(parts_desc) if parts_desc else "Contratos")
    ref_key = f"PACOTE_INICIAL_{s_year}_{int(round(total_immediate))}"
    script_file, all_deployed, lua_code = deploy_lua_budget_script(save_id, total_immediate, ev_title, ref_key)
    return total_immediate, script_file, all_deployed, lua_code


def _credit_budget_in_db(save_id, season_year, amount_delta, category="SPONSOR"):
    """
    Atualiza de forma contínua o orçamento de transferências e a receita correspondente
    na temporada ativa em career_vault.db, sem jamás zerar anos anteriores.
    """
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM finances WHERE save_id = ? AND season_year = ? LIMIT 1", (save_id, str(season_year)))
    row = cur.fetchone()

    if row:
        ef = dict(row)
        cur_tbud = float(ef.get("transfer_budget") or 3214999.0)
        if cur_tbud == 1500000.0:
            cur_tbud = 3214999.0
        new_tbud = max(0.0, cur_tbud + float(amount_delta))

        spons_rev = float(ef.get("sponsorship_revenue") or 0.0)
        tv_rev = float(ef.get("tv_revenue") or 0.0)
        prize_rev = float(ef.get("prize_money") or 0.0)
        prod_rev = float(ef.get("products_revenue") or ef.get("shirt_sales") or 0.0)

        if category == "SPONSOR" and amount_delta > 0:
            spons_rev += float(amount_delta)
            prod_rev += float(amount_delta)
        elif category == "TV" and amount_delta > 0:
            tv_rev += float(amount_delta)
        elif category == "PRIZE" and amount_delta > 0:
            prize_rev += float(amount_delta)

        tot_rev = float(ef.get("total_revenue") or 0.0) + (float(amount_delta) if amount_delta > 0 else 0.0)
        tot_exp = float(ef.get("total_expenses") or 0.0) + (abs(float(amount_delta)) if amount_delta < 0 else 0.0)
        net_p = tot_rev - tot_exp

        cur.execute("""
            UPDATE finances SET
                transfer_budget = ?,
                sponsorship_revenue = ?,
                products_revenue = ?,
                shirt_sales = ?,
                tv_revenue = ?,
                prize_money = ?,
                total_revenue = ?,
                total_expenses = ?,
                net_profit = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (new_tbud, spons_rev, prod_rev, prod_rev, tv_rev, prize_rev, tot_rev, tot_exp, net_p, ef["id"]))
    else:
        new_tbud = max(0.0, 3214999.0 + float(amount_delta))
        spons_rev = float(amount_delta) if (category == "SPONSOR" and amount_delta > 0) else 0.0
        tv_rev = float(amount_delta) if (category == "TV" and amount_delta > 0) else 0.0
        prize_rev = float(amount_delta) if (category == "PRIZE" and amount_delta > 0) else 0.0
        tot_rev = max(0.0, float(amount_delta))
        tot_exp = 224800.0 * 48.0
        ctx_fin = evaluate_club_historical_context(save_id)
        f_tid = int(ctx_fin.get("team_id") or 0)
        f_tname = ctx_fin.get("team_name") or "Seu Clube"
        cur.execute("""
            INSERT INTO finances (
                save_id, season_year, team_id, team_name,
                club_valuation, transfer_budget, wage_budget,
                sponsorship_revenue, products_revenue, shirt_sales, tv_revenue, prize_money,
                total_revenue, total_expenses, net_profit
            ) VALUES (?, ?, ?, ?, 0.0, ?, 0.0, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (save_id, str(season_year), f_tid, f_tname, new_tbud, spons_rev, spons_rev, spons_rev, tv_rev, prize_rev, tot_rev, tot_exp, tot_rev - tot_exp))

    conn.commit()
    conn.close()


# ==============================================================================
# 9. AÇÕES DE NEGOCIAÇÃO: ASSINAR PATROCÍNIO, RESCISÃO, RECALL, TV E VERBA EXTRA
# ==============================================================================
def sign_sponsorship_contract(save_id, payload):
    """
    Assina um novo contrato de patrocínio em um dos 3 slots (MASTER, SLEEVE, SHORTS).
    Se houver contrato anterior ativo no slot, processa a Mesa de Rescisão:
      - buyout_mode == 'SPONSOR_PAYS': Novo patrocinador paga 100% da multa; contrato passa a 2 anos com meta rígida.
      - buyout_mode == 'CLUB_PAYS': Multa de 40% é descontada do adiantamento à vista.
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]
    in_game_date = ctx["in_game_date"]

    slot_type = str(payload.get("slot_type", "MASTER")).upper()
    brand_id = str(payload.get("brand_id", "")).strip()
    buyout_mode = str(payload.get("buyout_mode", "SPONSOR_PAYS")).upper()

    # Trava Rígida de Governança: Período de Reunião Oficial (Apenas Janelas de Meio de Ano e Fim/Início de Temporada)
    if not ctx.get("window_open", False):
        return {
            "status": "error",
            "message": f"Negociação bloqueada! O clube está fora do período oficial de deliberações comerciais ({ctx['window_label']}). Novos patrocínios e quebras de contrato só podem ser deliberados nas Janelas Oficiais (Julho/Agosto no meio do ano ou Dezembro/Janeiro na virada de temporada)."
        }

    # Localizar proposta oficial (incluindo proposta de renovação do patrocinador expirado)
    proposals = generate_slot_proposals(save_id, slot_type)
    prop = next((p for p in proposals if p["brand_id"] == brand_id), None)
    if not prop:
        conn_exp = get_db()
        cur_exp = conn_exp.cursor()
        cur_exp.execute(
            "SELECT * FROM club_sponsorships WHERE save_id = ? AND slot_type = ? AND status = 'EXPIRED' ORDER BY id DESC LIMIT 1",
            (save_id, slot_type),
        )
        exp_row = cur_exp.fetchone()
        conn_exp.close()
        if exp_row:
            ren_prop = generate_renewal_proposal(save_id, slot_type, dict(exp_row))
            if ren_prop and ren_prop.get("brand_id") == brand_id:
                prop = ren_prop
    if not prop:
        brand_obj = next((b for b in SPONSORS_CATALOG if b["id"] == brand_id), SPONSORS_CATALOG[0])
        prop = proposals[0] if proposals else {
            "brand_id": brand_obj["id"],
            "brand_name": brand_obj["name"],
            "brand_segment": brand_obj["segment"],
            "logo_url": brand_obj["logo"],
            "slogan": brand_obj["slogan"],
            "slot_type": slot_type,
            "duration_months": 12,
            "duration_years": 1,
            "annual_value": 1500000.0,
            "upfront_amount": 850000.0,
            "midseason_bonus_amount": 650000.0,
            "upfront_pct": 55,
            "goal_description": "Manter campanha sólida na divisão",
            "goal_strict_buyout": "Classificar ao G-4 e avançar às Semifinais",
            "termination_fee": 0.0
        }

    conn = get_db()
    cur = conn.cursor()

    # Verificar se existe contrato ativo no mesmo slot
    cur.execute("SELECT * FROM club_sponsorships WHERE save_id = ? AND slot_type = ? AND status = 'ACTIVE'", (save_id, slot_type))
    old_deal = cur.fetchone()

    if old_deal and not payload.get("confirm_break_contract"):
        conn.close()
        return {
            "status": "error",
            "message": f"O espaço {slot_type} já possui contrato ATIVO com {old_deal['brand_name']}. Não é permitido assinar outro patrocinador sem acionar formalmente a Mesa de Rescisão e quitação de multa."
        }

    termination_fee = float(prop.get("termination_fee") or 0.0)
    annual_val = float(prop["annual_value"])
    upfront_gross = annual_val
    bonus_amount = 0.0
    dur_years = int(prop["duration_years"])
    dur_months = int(prop["duration_months"])
    goal_text = prop["goal_description"]
    buyout_absorbed = 0.0
    net_cash_injected = upfront_gross
    buyout_note = ""

    if old_deal:
        old_d = dict(old_deal)
        cur.execute("UPDATE club_sponsorships SET status = 'TERMINATED' WHERE id = ?", (old_d["id"],))
        if termination_fee > 0:
            if buyout_mode == "SPONSOR_PAYS":
                buyout_absorbed = termination_fee
                dur_years = max(2, dur_years)
                dur_months = dur_years * 12
                goal_text = f"[CLÁUSULA DE QUITAÇÃO DE MULTA] {prop['goal_strict_buyout']}"
                net_cash_injected = upfront_gross
                buyout_note = f"Multa rescisória de $ {termination_fee:,.0f} com {old_d['brand_name']} 100% paga pela {prop['brand_name']} (Contrato estendido para 2 anos com meta rígida)."
            else:
                net_cash_injected = max(0.0, upfront_gross - termination_fee)
                buyout_note = f"Multa rescisória de $ {termination_fee:,.0f} com {old_d['brand_name']} paga pelo clube (descontada das luvas de assinatura)."

    end_season = str(int(s_year) + dur_years - 1)

    cur.execute("""
        INSERT INTO club_sponsorships (
            save_id, slot_type, brand_id, brand_name, brand_segment, logo_url, slogan,
            start_season, end_season, duration_months, annual_value, upfront_pct,
            upfront_amount, midseason_bonus_amount, upfront_paid, midseason_paid,
            goal_description, status, last_recall_season, buyout_absorbed
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?, 'ACTIVE', ?, ?)
    """, (
        save_id, slot_type, prop["brand_id"], prop["brand_name"], prop["brand_segment"],
        prop["logo_url"], prop["slogan"], s_year, end_season, dur_months,
        annual_val, 1.0, upfront_gross, 0.0,
        goal_text, s_year, buyout_absorbed
    ))

    ref_key = f"SPONS_SIGN_{s_year}_{slot_type}_{prop['brand_id'].upper()}_{int(datetime.datetime.now().timestamp())}"
    ev_title = f"Assinatura {SLOT_SHARES[slot_type]['name']}: {prop['brand_name']} (Parcela Única 100%)"
    ev_desc = f"Contrato {s_year}-{end_season} firmado com {prop['brand_name']}. {buyout_note}".strip()

    cur.execute("""
        INSERT INTO board_financial_events (
            save_id, season_year, in_game_date, event_type, reference_key,
            title, description, amount, status, script_path
        ) VALUES (?, ?, ?, 'SPONSOR_UPFRONT', ?, ?, ?, ?, 'SCRIPT_READY', 'APLICAR_VERBA_DIRETORIA.lua')
    """, (save_id, s_year, in_game_date, ref_key, ev_title, ev_desc, net_cash_injected))

    conn.commit()
    conn.close()

    _credit_budget_in_db(save_id, s_year, net_cash_injected, category="SPONSOR")

    # Gera UM ÚNICO script Lua acumulado somando todos os patrocínios imediatos + Cota de TV já assinados!
    total_acc, script_file, all_deployed, lua_code = deploy_accumulated_season_budget_script(save_id)

    return {
        "status": "success",
        "message": f"Contrato assinado com {prop['brand_name']} (+$ {net_cash_injected:,.0f})! Script único F9 atualizado com o TOTAL ACUMULADO de +$ {total_acc:,.0f} — termine de assinar os demais e rode o F9 uma única vez.",
        "amount_injected": net_cash_injected,
        "accumulated_total": total_acc,
        "buyout_note": buyout_note,
        "script_path": script_file,
        "lua_code": lua_code
    }


def trigger_midseason_or_recall(save_id, sponsorship_id, action_type="MIDSEASON"):
    """
    Executa:
      - MIDSEASON (Julho/Agosto): Liberação dos 40%-45% restantes mediante cumprimento do encaminhamento das metas.
      - RECALL_JAN (Janeiro do 2º Ano): Reajuste de +35% a +50% na cota anual pelo patrocinador vigente após grande temporada, liberando a nova 1ª parcela.
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM club_sponsorships WHERE id = ? AND save_id = ?", (int(sponsorship_id), save_id))
    row = cur.fetchone()
    if not row:
        conn.close()
        return {"status": "error", "message": "Contrato de patrocínio não encontrado."}

    deal = dict(row)
    if action_type == "MIDSEASON":
        conn.close()
        return {
            "status": "error",
            "message": "Os patrocínios agora são pagos em Parcela Única (100% à vista) no início do ano em Janeiro. Novas propostas abrem na virada da temporada."
        }
    else:
        # Recall / Renovação Anual em Janeiro (Parcela Única 100%!)
        if str(deal.get("last_recall_season")) == str(s_year):
            conn.close()
            return {"status": "error", "message": f"A renovação anual de {s_year} já foi aplicada para {deal['brand_name']}!"}

        is_planning_window = ctx.get("window_state") in ("INICIO_TEMPORADA", "FIM_TEMPORADA")
        if not is_planning_window:
            conn.close()
            return {
                "status": "error",
                "message": f"Renovação anual bloqueada! A data atual do save é {ctx['in_game_date']}. As negociações e pagamento em parcela única abrem em Janeiro."
            }

        boost_pct = 0.45 if ctx["is_defending_serie_a_champ"] else (0.30 if len(ctx["prev_season_titles"]) > 0 else 0.20)
        new_annual = round((float(deal["annual_value"]) * (1.0 + boost_pct)) / 10000.0) * 10000.0
        new_upfront = new_annual
        new_bonus = 0.0
        amount = new_annual

        cur.execute("""
            UPDATE club_sponsorships SET
                annual_value = ?,
                upfront_amount = ?,
                midseason_bonus_amount = 0.0,
                upfront_paid = 1,
                midseason_paid = 1,
                last_recall_season = ?,
                recall_pct_applied = ?
            WHERE id = ?
        """, (new_annual, new_upfront, s_year, boost_pct * 100.0, deal["id"]))

        ref_key = f"SPONS_RECALL_{s_year}_{deal['slot_type']}_{deal['brand_id']}"
        ev_title = f"Renovação Anual (+{int(boost_pct*100)}% Valorização) {s_year}: {deal['brand_name']} (Parcela Única 100%)"
        ev_desc = f"Após o desempenho em {ctx['prev_season']}, a {deal['brand_name']} reajustou o contrato para $ {new_annual:,.0f}/ano em parcela única."

    script_file, _, lua_code = deploy_lua_budget_script(save_id, amount, ev_title, ref_key)
    cur.execute("""
        INSERT OR REPLACE INTO board_financial_events (
            save_id, season_year, in_game_date, event_type, reference_key,
            title, description, amount, status, script_path
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'SCRIPT_READY', ?)
    """, (save_id, s_year, ctx["in_game_date"], f"SPONSOR_{action_type}", ref_key, ev_title, ev_desc, amount, script_file))

    conn.commit()
    conn.close()
    _credit_budget_in_db(save_id, s_year, amount, category="SPONSOR")

    return {
        "status": "success",
        "message": f"{ev_title} liberada! +$ {amount:,.0f} creditados no orçamento e script APLICAR_VERBA_DIRETORIA.lua pronto para o F9.",
        "amount_injected": amount,
        "script_path": script_file,
        "lua_code": lua_code
    }


def trigger_all_midseason_installments(save_id="carreira_ativa"):
    """
    Libera em lote a 2ª parcela semestral de TODOS os patrocínios ativos pendentes em uma ÚNICA operação,
    gerando um ÚNICO script Lua oficial com a soma total aprovada (ex: Samsung + Unimed + Uber = $ 10.715.000),
    evitando que chamadas sequenciais sobrescrevam o arquivo no Live Editor e garantindo o repasse integral no F9.
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]

    if ctx.get("month_num", 1) not in (7, 8):
        return {
            "status": "error",
            "message": f"Liberação bloqueada pela governança! A data atual do save é {ctx['in_game_date']} (Mês {ctx['month_num']:02d}). A 2ª parcela semestral só pode ser liberada na Janela de Meio de Temporada (Julho e Agosto)."
        }

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM club_sponsorships 
        WHERE save_id = ? AND status = 'ACTIVE' AND (midseason_paid IS NULL OR midseason_paid = 0)
    """, (save_id,))
    pending_deals = [dict(r) for r in cur.fetchall()]

    if not pending_deals:
        conn.close()
        return {
            "status": "warning",
            "message": "Todas as 2ª parcelas semestrais dos patrocínios ativos já foram liberadas nesta temporada!",
            "total_amount": 0.0
        }

    total_amount = sum(float(d.get("midseason_bonus_amount") or 0.0) for d in pending_deals)
    brand_parts = [f"{d['brand_name']} (+${float(d.get('midseason_bonus_amount') or 0):,.0f})" for d in pending_deals]
    brands_summary = " • ".join(brand_parts)

    cur.execute("""
        UPDATE club_sponsorships 
        SET midseason_paid = 1 
        WHERE save_id = ? AND status = 'ACTIVE' AND (midseason_paid IS NULL OR midseason_paid = 0)
    """, (save_id,))

    ref_key = f"SPONS_MID_ALL_{s_year}"
    ev_title = f"2ª Parcela Semestral Total: {', '.join(d['brand_name'] for d in pending_deals)}"
    ev_desc = f"Diretoria e patrocinadores aprovaram a 2ª parcela semestral completa de todos os slots: {brands_summary}."

    script_file, _, lua_code = deploy_lua_budget_script(save_id, total_amount, ev_title, ref_key)
    cur.execute("""
        INSERT OR REPLACE INTO board_financial_events (
            save_id, season_year, in_game_date, event_type, reference_key,
            title, description, amount, status, script_path
        ) VALUES (?, ?, ?, 'SPONSOR_MIDSEASON_BATCH', ?, ?, ?, ?, 'SCRIPT_READY', ?)
    """, (save_id, s_year, ctx["in_game_date"], ref_key, ev_title, ev_desc, total_amount, script_file))

    conn.commit()
    conn.close()
    _credit_budget_in_db(save_id, s_year, total_amount, category="SPONSOR")

    return {
        "status": "success",
        "message": f"2ª Parcela Semestral Total (+${total_amount:,.0f}) liberada com sucesso! Script APLICAR_VERBA_DIRETORIA.lua gerado com a verba integral de todos os slots para o F9.",
        "amount_injected": total_amount,
        "script_path": script_file,
        "lua_code": lua_code
    }


def deploy_compensation_budget_script(save_id="carreira_ativa", amount=9485000):
    """
    Gera o script Lua de compensação direta para repassar ao jogo os $ 9.485.000 restantes
    (Samsung $ 7.100.000 + Unimed $ 2.385.000) que foram sobrescritos pelo script da Uber ($ 1.230.000).
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]

    ref_key = f"SPONS_MID_COMPLEMENTAR_{s_year}_SAMSUNG_UNIMED"
    ev_title = "Aporte Complementar 2ª Parcela: Samsung ($7.1M) + Unimed ($2.385M)"
    ev_desc = "Crédito complementar para repassar o valor restante integral das metas semestrais ao orçamento do FC 26."

    script_file, _, lua_code = deploy_lua_budget_script(save_id, amount, ev_title, ref_key)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO board_financial_events (
            save_id, season_year, in_game_date, event_type, reference_key,
            title, description, amount, status, script_path
        ) VALUES (?, ?, ?, 'SPONSOR_COMPENSATION', ?, ?, ?, ?, 'SCRIPT_READY', ?)
    """, (save_id, s_year, ctx["in_game_date"], ref_key, ev_title, ev_desc, amount, script_file))
    conn.commit()
    conn.close()

    return {
        "status": "success",
        "message": f"Script complementar (+${amount:,.0f}) gerado com sucesso! Pressione F9 no Live Editor para injetar os R$ {amount:,.0f} restantes.",
        "amount_injected": amount,
        "script_path": script_file,
        "lua_code": lua_code
    }


def sign_tv_rights_contract(save_id, broadcaster_id):
    """
    Assina a Cota Anual de Transmissão de TV & Streaming (Globo, CazéTV ou Prime Video) para a temporada ativa.
    """
    tv_state = get_tv_rights_status(save_id)
    if tv_state["signed"]:
        return {"status": "error", "message": "A Cota de Transmissão de TV desta temporada já foi assinada e creditada!"}

    offer = next((o for o in tv_state["offers"] if o["broadcaster_id"] == broadcaster_id), tv_state["offers"][0])
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO club_tv_rights (
            save_id, season_year, broadcaster_id, broadcaster_name, broadcaster_channel,
            division_name, tier_label, base_quota, fan_appeal_bonus, prev_season_bonus, total_quota, paid_in_game
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
    """, (
        save_id, s_year, offer["broadcaster_id"], offer["broadcaster_name"], offer["broadcaster_channel"],
        f"Série {ctx['division']}", ctx["tier_label"], offer["base_quota"], offer["fan_appeal_bonus"],
        offer["prev_season_bonus"], offer["total_quota"]
    ))

    ref_key = f"TV_QUOTA_{s_year}_{offer['broadcaster_id'].upper()}"
    ev_title = f"Direitos de Transmissão {s_year}: {offer['broadcaster_name']}"
    ev_desc = offer["description"]
    amount = float(offer["total_quota"])

    cur.execute("""
        INSERT OR REPLACE INTO board_financial_events (
            save_id, season_year, in_game_date, event_type, reference_key,
            title, description, amount, status, script_path
        ) VALUES (?, ?, ?, 'TV_QUOTA', ?, ?, ?, ?, 'SCRIPT_READY', 'APLICAR_VERBA_DIRETORIA.lua')
    """, (save_id, s_year, ctx["in_game_date"], ref_key, ev_title, ev_desc, amount))

    conn.commit()
    conn.close()
    _credit_budget_in_db(save_id, s_year, amount, category="TV")

    # Gera UM ÚNICO script Lua acumulado somando Patrocínios (1ª parcela) + Cota de TV!
    total_acc, script_file, _, lua_code = deploy_accumulated_season_budget_script(save_id)

    return {
        "status": "success",
        "message": f"Acordo de TV fechado com {offer['broadcaster_name']} (+$ {amount:,.0f})! Script único F9 atualizado com o TOTAL ACUMULADO de +$ {total_acc:,.0f} — rode o F9 uma única vez!",
        "amount_injected": amount,
        "accumulated_total": total_acc,
        "script_path": script_file,
        "lua_code": lua_code
    }


def claim_tournament_prize(save_id, reference_key):
    """
    Bloqueio de injeção imediata de premiações de campeonato:
    Conforme a governança do clube solicitada pelo usuário, as premiações esportivas de 2030
    são retidas e somadas internamente para compor o orçamento inicial da temporada 2031 (sem injeção avulsa durante o ano).
    """
    return {
        "status": "error",
        "message": "Premiação retida pela governança! Conforme as diretrizes da Diretoria, todas as premiações conquistadas em 2030 são somadas internamente para compor o orçamento inicial da temporada 2031 (sem injeção avulsa durante o ano)."
    }


def request_extraordinary_board_funds(save_id, requested_amount, reason, target_objective_accepted):
    """
    Botão Permanente: 'Solicitação Extraordinária de Verba'.
    A Diretoria avalia de forma crítica e rígida o histórico contínuo (nota do manager, aproveitamento,
    títulos do ano anterior e teto institucional). Se aprovar, reajusta compulsoriamente as metas!
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    s_year = ctx["active_season"]
    ceiling = float(ctx["tier_config"]["extra_ceiling"])
    if ctx["is_defending_serie_a_champ"]:
        ceiling *= 1.35

    req_val = float(requested_amount or 0.0)
    if req_val <= 0:
        return {"status": "error", "message": "Informe um valor válido para a solicitação à Diretoria."}

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT COALESCE(SUM(amount), 0.0) as total_extra
        FROM board_financial_events
        WHERE save_id = ? AND season_year = ? AND event_type = 'BOARD_EXTRA_FUNDS'
    """, (save_id, s_year))
    already_taken = float(cur.fetchone()["total_extra"] or 0.0)
    remaining_ceiling = max(0.0, ceiling - already_taken)

    # Avaliação Rígida do Conselho Deliberativo & CFO
    grade = ctx["manager_grade"]
    win_rate = ctx["career_aproveitamento_pct"]

    if win_rate < 46.0 and not ctx["is_defending_serie_a_champ"]:
        conn.close()
        return {
            "status": "rejected",
            "board_verdict": "PEDIDO REJEITADO COM ADVERTÊNCIA FORMAL",
            "message": f"O Conselho Deliberativo e o CFO negaram o aporte de $ {req_val:,.0f}. Com aproveitamento de {win_rate}%, a Diretoria exige reação imediata dentro de campo antes de liberar qualquer centavo extra."
        }

    if remaining_ceiling <= 0:
        conn.close()
        return {
            "status": "rejected",
            "board_verdict": "TETO ORÇAMENTÁRIO ANUAL ESGOTADO",
            "message": f"O CFO informa que o limite prudencial de aportes extraordinários para a temporada {s_year} ($ {ceiling:,.0f}) já foi integralmente utilizado."
        }

    approved_val = min(req_val, remaining_ceiling)
    partial_note = ""
    if approved_val < req_val:
        partial_note = f" (O Conselho limitou o pedido original de $ {req_val:,.0f} ao teto fiscal restante de $ {approved_val:,.0f})."

    new_mandatory_goal = target_objective_accepted or (
        "Conquistar o Título do Brasileirão Série A ou Copa do Brasil e chegar à Semifinal da Libertadores"
        if ctx["division"] == "A" else "Conquistar o Acesso Direto com Título da Divisão"
    )

    # Atualizar as metas dos contratos ativos para refletir a cobrança mais rígida
    cur.execute("""
        UPDATE club_sponsorships
        SET goal_description = ?
        WHERE save_id = ? AND status = 'ACTIVE' AND slot_type = 'MASTER'
    """, (f"[META REAJUSTADA PELA DIRETORIA] {new_mandatory_goal}", save_id))

    ref_key = f"EXTRA_BOARD_{s_year}_{int(datetime.datetime.now().timestamp())}"
    ev_title = f"Aporte Extraordinário do Conselho ({reason})"
    ev_desc = f"Aprovado com Nota {grade} ({win_rate}% aprov.). Meta reajustada para: {new_mandatory_goal}.{partial_note}"

    script_file, _, lua_code = deploy_lua_budget_script(save_id, approved_val, ev_title, ref_key)

    cur.execute("""
        INSERT INTO board_financial_events (
            save_id, season_year, in_game_date, event_type, reference_key,
            title, description, amount, status, script_path
        ) VALUES (?, ?, ?, 'BOARD_EXTRA_FUNDS', ?, ?, ?, ?, 'SCRIPT_READY', ?)
    """, (save_id, s_year, ctx["in_game_date"], ref_key, ev_title, ev_desc, approved_val, script_file))

    conn.commit()
    conn.close()
    _credit_budget_in_db(save_id, s_year, approved_val, category="SPONSOR")

    return {
        "status": "approved",
        "board_verdict": "APORTE APROVADO COM ELEVAÇÃO COMPULSÓRIA DE METAS",
        "amount_approved": approved_val,
        "new_mandatory_goal": new_mandatory_goal,
        "message": f"O Presidente e o CFO aprovaram a liberação de +$ {approved_val:,.0f}{partial_note}! Em contrapartida, sua obrigação contratual agora é: {new_mandatory_goal}. Script pronto para o F9!",
        "script_path": script_file,
        "lua_code": lua_code
    }


def get_board_governance_goals(save_id="carreira_ativa"):
    """
    Retorna o raio-x completo das metas contratuais ativas estabelecidas com o Conselho
    e a matriz explícita de compromissos exigidos caso o treinador peça verbas extraordinárias.
    """
    ctx = evaluate_club_historical_context(save_id)
    active_deals = get_active_sponsorships(save_id)
    s_year = ctx["active_season"]

    active_goals = []
    for d in active_deals:
        if d.get("status") == "ACTIVE":
            active_goals.append({
                "source": f"Patrocínio {d['slot_type']} ({d['brand_name']})",
                "slot_type": d["slot_type"],
                "brand_name": d["brand_name"],
                "goal": d.get("goal_description") or "Manter desempenho competitivo",
                "reward": f"2ª Parcela Semestral de $ {float(d.get('midseason_bonus_amount') or 0):,.0f}",
                "status": "Creditada ✅" if d.get("midseason_paid") else "Aguardando Avaliação ⏳"
            })

    # Buscar eventos de verba extra aprovados que reajustaram metas
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM board_financial_events
        WHERE save_id = ? AND season_year = ? AND event_type = 'BOARD_EXTRA_FUNDS'
        ORDER BY id DESC LIMIT 5
    """, (save_id, s_year))
    extra_events = [dict(r) for r in cur.fetchall()]
    conn.close()

    for ev in extra_events:
        active_goals.append({
            "source": f"Aporte Extraordinário ({ev['title']})",
            "slot_type": "EXTRA",
            "brand_name": "Diretoria & Conselho",
            "goal": ev.get("description") or "Compromisso de Glória com o Conselho",
            "reward": f"Injeção de +$ {float(ev.get('amount') or 0):,.0f} no Orçamento",
            "status": "Compromisso em Vigor 🎯"
        })

    is_serie_a = (ctx.get("division") == "A")
    tiers = [
        {
            "tier_level": 1,
            "label": "Faixa 1 • Suplementação Moderada",
            "amount_range": "Até $ 1.000.000",
            "min_val": 50000,
            "max_val": 1000000,
            "required_goal": "Classificação para a Copa Sul-Americana (Top 12) e Quartas da Copa do Brasil" if is_serie_a else "Terminar na 1ª metade da tabela",
            "consequence_failure": "Perda de 1.0 ponto na Nota do Treinador na avaliação de final de ano (Dezembro)."
        },
        {
            "tier_level": 2,
            "label": "Faixa 2 • Suplementação Estratégica de Titularidade",
            "amount_range": "De $ 1.000.001 a $ 2.500.000",
            "min_val": 1000001,
            "max_val": 2500000,
            "required_goal": "Garantir Vaga Direta na Copa Libertadores (G-4 do Brasileirão Série A) e Semifinal de Copa" if is_serie_a else "Acesso Obrigatório à Divisão Superior (G-4)",
            "consequence_failure": "Perda de 2.0 pontos na Nota do Treinador, advertência pública da Presidência e bloqueio de verbas extras no ano seguinte."
        },
        {
            "tier_level": 3,
            "label": "Faixa 3 • Super Aporte de Glória & Título Obrigatório",
            "amount_range": "Acima de $ 2.500.000 (Teto Máximo)",
            "min_val": 2500001,
            "max_val": 15000000,
            "required_goal": "Obrigação Inegociável de Título de Grande Expressão (Campeão do Brasileirão Série A ou Campeão da Libertadores)" if is_serie_a else "Ser Campeão com Título da Divisão",
            "consequence_failure": "Voto de desconfiança imediato do Conselho Deliberativo e risco iminente de demissão sumária em Dezembro caso o clube não levante a taça."
        }
    ]

    return {
        "active_season": s_year,
        "team_name": ctx["team_name"],
        "manager_name": ctx.get("manager_name", "Professor"),
        "manager_grade": ctx.get("manager_grade", "A"),
        "win_rate": ctx.get("career_aproveitamento_pct", 65.0),
        "active_goals": active_goals,
        "commitment_tiers": tiers
    }


def get_full_sponsorship_dashboard(save_id="carreira_ativa", allow_negotiation=False):
    """
    Retorna o pacote completo para o frontend:
      - Contexto histórico contínuo (2026..2030 sem zerar anos anteriores)
      - Status da Janela Comercial no Calendário + Diálogo da Diretoria
      - Os 3 Slots de Uniforme (Contratos ativos + 3 Propostas por slot com logos reais)
      - Cota de Transmissão de TV & Streaming
      - Premiações Esportivas Resgatáveis
      - Teto de Solicitação Extraordinária + Livro-Razão Completo
    """
    ensure_sponsorship_tables()
    ctx = evaluate_club_historical_context(save_id)
    expire_finished_sponsorships(save_id, ctx.get("active_season"))
    active_deals = get_active_sponsorships(save_id)
    tv_status = get_tv_rights_status(save_id)
    prizes = calculate_claimable_prizes(save_id)

    conn_exp_q = get_db()
    cur_exp_q = conn_exp_q.cursor()
    cur_exp_q.execute("""
        SELECT * FROM club_sponsorships
        WHERE save_id = ? AND status = 'EXPIRED'
        ORDER BY id DESC
    """, (save_id,))
    expired_by_slot = {}
    for er in cur_exp_q.fetchall():
        ed = dict(er)
        if ed["slot_type"] not in expired_by_slot:
            expired_by_slot[ed["slot_type"]] = ed
    conn_exp_q.close()

    slots_data = {}
    for slot_key in ("MASTER", "SLEEVE", "SHORTS"):
        active_slot = next((d for d in active_deals if d["slot_type"] == slot_key), None)
        expired_slot = None if active_slot else expired_by_slot.get(slot_key)
        renewal_offer = generate_renewal_proposal(save_id, slot_key, expired_slot) if expired_slot else None

        can_recall = False
        if active_slot and str(active_slot.get("start_season")) < str(ctx["active_season"]) and str(active_slot.get("last_recall_season")) != str(ctx["active_season"]):
            if ctx.get("window_state") in ("FIM_TEMPORADA", "INICIO_TEMPORADA"):
                can_recall = True

        # Regra oficial:
        # - Espaço VAGO (ou contrato vencido -> EXPIRED): gera 3 propostas concorrentes (1 a 3 anos) + renewal_offer se veio de contrato vencido.
        # - Contrato ATIVO de temporada anterior + desempenho acima das expectativas na janela de Fim/Início de Temporada:
        #   libera automaticamente a Mesa de Rescisão com 3 propostas de quebra de outros patrocinadores!
        is_active = bool(active_slot and active_slot.get("status") == "ACTIVE")
        can_year_end_rescission = bool(
            is_active
            and ctx.get("window_state") in ("FIM_TEMPORADA", "INICIO_TEMPORADA")
            and ctx.get("is_above_expectations", False)
            and (ctx.get("month_num", 1) == 12 or str(active_slot.get("start_season")) < str(ctx["active_season"]))
        )
        if is_active:
            if can_year_end_rescission and allow_negotiation:
                slot_proposals = generate_slot_proposals(save_id, slot_key)
                is_locked = False
            else:
                slot_proposals = []
                is_locked = True
        else:
            # Espaço vago ou recém-expirado: gera as 3 propostas normais (1 a 3 anos)
            slot_proposals = generate_slot_proposals(save_id, slot_key)
            is_locked = False

        slots_data[slot_key] = {
            "slot_type": slot_key,
            "slot_name": SLOT_SHARES[slot_key]["name"],
            "active_contract": active_slot,
            "expired_contract": expired_slot,
            "renewal_offer": renewal_offer,
            "is_contract_locked": is_locked,
            "can_open_year_end_rescission": can_year_end_rescission,
            "is_above_expectations": ctx.get("is_above_expectations", False),
            "can_recall_january": can_recall,
            "can_claim_midseason": False,
            "midseason_target_date": f"01/01/{int(ctx['active_season']) + 1 if str(ctx['active_season']).isdigit() else ctx['active_season']}",
            "midseason_blocked": False,
            "proposals": slot_proposals
        }

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM board_financial_events
        WHERE save_id = ?
        ORDER BY id DESC LIMIT 40
    """, (save_id,))
    ledger = [dict(r) for r in cur.fetchall()]

    cur.execute("""
        SELECT COALESCE(SUM(amount), 0.0) as total_extra
        FROM board_financial_events
        WHERE save_id = ? AND season_year = ? AND event_type = 'BOARD_EXTRA_FUNDS'
    """, (save_id, ctx["active_season"]))
    extra_used = float(cur.fetchone()["total_extra"] or 0.0)
    conn.close()

    ceiling = float(ctx["tier_config"]["extra_ceiling"]) * (1.35 if ctx["is_defending_serie_a_champ"] else 1.0)
    remaining_ceiling = max(0.0, ceiling - extra_used)

    midseason_slots_pending = []
    total_midseason_pending = 0.0

    # Premiações esportivas são calculadas e creditadas diretamente pelo próprio EA FC
    # na virada de temporada (o Live Editor não fornece todas as premiações pagas),
    # portanto a aba Patrocínios contabiliza SOMENTE Patrocínios + Cota de TV.
    prizes = []
    total_prizes_accumulated_2031 = 0.0

    # Fala contextual da Diretoria baseada no calendário e no histórico contínuo
    prev_titles_str = ", ".join(ctx["prev_season_titles"]) if ctx["prev_season_titles"] else f"a campanha de {ctx['prev_season']} ({ctx['prev_season_league_pos']})"
    if ctx["window_state"] == "INICIO_TEMPORADA":
        board_greeting = (
            f"\"Professor, bem-vindo à Reunião de Início de Temporada ({ctx['in_game_date']})! "
            f"O {ctx['team_name']} está no {ctx['tier_label']} (multiplicador comercial {ctx['exposure_multiplier']}x, baseado no desempenho de {ctx['prev_season']}). "
            f"Negocie os 3 espaços do uniforme (Máster, Manga e Calção) e a Cota de TV — todo o valor é pago em PARCELA ÚNICA (100% à vista) em um único script F9!\""
        )
    else:
        next_yr_lbl = int(ctx["active_season"]) + 1 if str(ctx["active_season"]).isdigit() else ctx["active_season"]
        board_greeting = (
            f"\"O Conselho Deliberativo informa que os contratos da temporada {ctx['active_season']} foram liquidados em parcela única (100% à vista). "
            f"As novas propostas de patrocínio e Cota de TV para {next_yr_lbl} abrirão em Janeiro/{next_yr_lbl}, calibradas pelo desempenho do clube neste ano.\""
        )

    # Resumo Financeiro Explícito dos Contratos Assinados (100% Parcela Única Anual)
    sponsors_upfront_total = sum(float(d.get("annual_value") or d.get("upfront_amount") or 0.0) for d in active_deals if d.get("status") == "ACTIVE")
    sponsors_midseason_total = 0.0
    sponsors_midseason_paid = 0.0
    tv_immediate_total = float(tv_status["contract"].get("total_quota") or 0.0) if (tv_status.get("signed") and tv_status.get("contract")) else 0.0
    total_immediate_now = sponsors_upfront_total + tv_immediate_total
    total_annual_contracted = total_immediate_now

    return {
        "context": ctx,
        "allow_negotiation": False,
        "board_greeting": board_greeting,
        "governance_goals": get_board_governance_goals(save_id),
        "financial_summary": {
            "sponsors_upfront": round(sponsors_upfront_total, 2),
            "tv_immediate": round(tv_immediate_total, 2),
            "total_immediate_now": round(total_immediate_now, 2),
            "midseason_total": round(sponsors_midseason_total, 2),
            "midseason_pending": round(total_midseason_pending, 2),
            "midseason_paid": round(sponsors_midseason_paid, 2),
            "total_annual": round(total_annual_contracted, 2),
            "active_sponsors_count": len(active_deals),
            "tv_signed": bool(tv_status.get("signed")),
        },
        "slots": slots_data,
        "tv_rights": tv_status,
        "claimable_prizes": prizes,
        "midseason_summary": {
            "total_pending": total_midseason_pending,
            "target_date": f"01/07/{ctx['active_season']}",
            "is_unlocked": bool(ctx.get("month_num", 1) in (7, 8)),
            "slots": midseason_slots_pending
        },
        "prizes_rollover_summary": {
            "target_season": int(ctx["active_season"]) + 1,
            "total_accumulated": total_prizes_accumulated_2031,
            "items_count": len(prizes)
        },
        "extra_funds": {
            "annual_ceiling": round(ceiling),
            "already_used": round(extra_used),
            "remaining_ceiling": round(remaining_ceiling),
            "manager_grade": ctx["manager_grade"],
            "win_rate": ctx["career_aproveitamento_pct"]
        },
        "ledger": ledger
    }
