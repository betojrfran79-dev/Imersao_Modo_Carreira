# -*- coding: utf-8 -*-
"""
Motor Oficial de Regras e Regulamentos das Competições (Brasil + CONMEBOL + Estaduais).
Fornece dinamicamente para qualquer competição:
  - Descrição oficial do formato (1ª fase, 2ª fase/quadrangular, mata-mata, final)
  - Zonas de classificação por posição (acesso, mata-mata, Libertadores, Sul-Americana, rebaixamento)
  - Legenda completa para renderização na aba Tabelas & Classificação
  - Identificação de formato (pontos corridos, grupos+mata-mata, mata-mata puro)
"""

import unicodedata


def _norm(text):
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in s if not unicodedata.combining(c)).strip().lower()


def get_competition_rules(comp_name, total_teams=0, has_knockout=False):
    """
    Retorna dicionário estruturado com regras, descrição, subtítulo da tabela,
    zonas por posição e itens de legenda para a competição informada.
    Adapta-se dinamicamente ao número real de clubes da tabela no save (total_teams).
    """
    n = _norm(comp_name)
    tc = int(total_teams or 0)

    # 1. BRASILEIRÃO SÉRIE A
    if "brasileir" in n and ("serie a" in n or ("serie b" not in n and "serie c" not in n and "serie d" not in n)):
        return {
            "category": "brasileirao_a",
            "format_type": "league",
            "hide_table": False,
            "hero_desc": (
                "Brasileirão Série A • 20 clubes em turno e returno (38 rodadas). "
                "G-4 vai direto à fase de grupos da Libertadores; 5º–6º à Pré-Libertadores (G-ampliado se campeões de Copas estiverem no topo); "
                "7º–12º à Copa Sul-Americana; Z-4 (17º–20º) rebaixados à Série B."
            ),
            "table_title": f"Tabela de Pontos Corridos • {tc or 20} Clubes • 38 Rodadas",
            "zones": [
                {"min": 1, "max": 4, "class": "zone-g4", "pill": "g4", "label": "G-4 • Fase de Grupos Libertadores"},
                {"min": 5, "max": 6, "class": "zone-g6", "pill": "g6", "label": "5º–6º • Pré-Libertadores"},
                {"min": 7, "max": 12, "class": "zone-sula", "pill": "sula", "label": "7º–12º • Copa Sul-Americana"},
                {"min": max(17, tc - 3) if tc >= 17 else 17, "max": max(20, tc), "class": "zone-z4", "pill": "z4", "label": "Z-4 • Rebaixamento (Série B)"},
            ],
        }

    # 2. BRASILEIRÃO SÉRIE B
    if "brasileir" in n and "serie b" in n:
        return {
            "category": "brasileirao_b",
            "format_type": "league",
            "hide_table": False,
            "hero_desc": (
                "Brasileirão Série B • 20 clubes em turno e returno (38 rodadas). "
                "G-4 conquista acesso à Série A (no novo regulamento CBF 2026: 1º e 2º sobem direto e 3º×6º / 4º×5º disputam playoffs pelas outras 2 vagas); "
                "Z-4 (17º–20º) rebaixados à Série C."
            ),
            "table_title": f"Brasileirão Série B • {tc or 20} Clubes • 38 Rodadas",
            "zones": [
                {"min": 1, "max": 2, "class": "zone-g4", "pill": "g4", "label": "1º–2º • Acesso Direto à Série A"},
                {"min": 3, "max": 4, "class": "zone-g6", "pill": "g6", "label": "3º–4º • G-4 Acesso / Playoffs Série A"},
                {"min": 5, "max": 6, "class": "zone-sula", "pill": "sula", "label": "5º–6º • Zona de Playoffs (Regulamento CBF 2026)"},
                {"min": max(17, tc - 3) if tc >= 17 else 17, "max": max(20, tc), "class": "zone-z4", "pill": "z4", "label": "Z-4 • Rebaixamento (Série C)"},
            ],
        }

    # 3. BRASILEIRÃO SÉRIE C
    if "brasileir" in n and "serie c" in n:
        if 1 <= tc <= 4:
            # 2ª Fase — Quadrangular do Acesso (4 clubes)
            return {
                "category": "brasileirao_c_quad",
                "format_type": "groups_knockout",
                "hide_table": False,
                "hero_desc": (
                    "Brasileirão Série C — 2ª Fase (Quadrangular do Acesso) • 4 clubes em turno e returno (6 rodadas). "
                    "Os 2 primeiros sobem para a Série B e o 1º colocado avança à Grande Final."
                ),
                "table_title": f"Quadrangular do Acesso (2ª Fase) • {tc} Clubes • 6 Rodadas",
                "zones": [
                    {"min": 1, "max": 1, "class": "zone-g4", "pill": "g4", "label": "1º • Acesso à Série B + Final"},
                    {"min": 2, "max": 2, "class": "zone-g6", "pill": "g6", "label": "2º • Acesso à Série B"},
                    {"min": 3, "max": 4, "class": "zone-z4", "pill": "z4", "label": "3º–4º • Eliminados (Permanecem na Série C)"},
                ],
            }
        return {
            "category": "brasileirao_c",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                "Brasileirão Série C • 1ª Fase com 20 clubes em turno único (19 rodadas). "
                "G-8 (1º ao 8º) avança aos Quadrangulares de Acesso à Série B (2 grupos de 4; top 2 de cada grupo sobem e líderes fazem a Final). "
                "Últimos colocados são rebaixados à Série D."
            ),
            "table_title": f"1ª Fase (Turno Único) • {tc or 20} Clubes • 19 Rodadas",
            "zones": [
                {"min": 1, "max": 8, "class": "zone-g4", "pill": "g4", "label": "G-8 • 2ª Fase (Quadrangular do Acesso à Série B)"},
                {"min": max(17, tc - 3) if tc >= 17 else 17, "max": max(20, tc), "class": "zone-z4", "pill": "z4", "label": "Z-4 • Zona de Rebaixamento (Série D)"},
            ],
        }

    # 4. BRASILEIRÃO SÉRIE D
    if "brasileir" in n and "serie d" in n:
        qual_max = 4 if tc >= 6 else 2
        return {
            "category": "brasileirao_d",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                "Brasileirão Série D • Fase de grupos regionalizada seguida de mata-matas (ida e volta). "
                "Os 4 semifinalistas garantem acesso direto à Série C (no formato 2026, há ainda repescagem entre eliminados das quartas por +2 vagas)."
            ),
            "table_title": f"Fase de Grupos Regional • {tc or 8} Clubes",
            "zones": [
                {"min": 1, "max": qual_max, "class": "zone-g4", "pill": "g4", "label": f"1º ao {qual_max}º • Classificados ao Mata-Mata (Acesso à Série C)"},
                {"min": qual_max + 1, "max": max(qual_max + 1, tc), "class": "zone-z4", "pill": "z4", "label": "Eliminados na Fase de Grupos"},
            ],
        }

    # 5. CONMEBOL LIBERTADORES
    if "libertadores" in n:
        return {
            "category": "libertadores",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                "CONMEBOL Libertadores • Fase de Grupos (4 clubes, 6 rodadas): 1º e 2º vão às Oitavas; 3º vai ao Playoff da Sul-Americana. "
                "Oitavas, Quartas e Semifinais em ida e volta; Grande Final em jogo único."
            ),
            "table_title": f"Fase de Grupos • {tc or 4} Clubes • 6 Rodadas",
            "zones": [
                {"min": 1, "max": 2, "class": "zone-g4", "pill": "g4", "label": "1º e 2º • Classificados às Oitavas de Final"},
                {"min": 3, "max": 3, "class": "zone-sula", "pill": "sula", "label": "3º • Playoff da Copa Sul-Americana"},
                {"min": 4, "max": max(4, tc), "class": "zone-z4", "pill": "z4", "label": "4º • Eliminado"},
            ],
        }

    # 6. CONMEBOL SUL-AMERICANA
    if "sul-americana" in n or "sulamericana" in n or "sudamericana" in n:
        return {
            "category": "sulamericana",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                "CONMEBOL Sul-Americana • Fase de Grupos (4 clubes, 6 rodadas): 1º avança direto às Oitavas; "
                "2º disputa Playoff (ida e volta) contra 3º da Libertadores. Mata-mata em ida e volta; Final em jogo único."
            ),
            "table_title": f"Fase de Grupos • {tc or 4} Clubes • 6 Rodadas",
            "zones": [
                {"min": 1, "max": 1, "class": "zone-g4", "pill": "g4", "label": "1º • Classificado Direto às Oitavas"},
                {"min": 2, "max": 2, "class": "zone-g6", "pill": "g6", "label": "2º • Playoff (vs 3º da Libertadores)"},
                {"min": 3, "max": max(4, tc), "class": "zone-z4", "pill": "z4", "label": "3º e 4º • Eliminados"},
            ],
        }

    # 7. COPA DO BRASIL
    if "copa do brasil" in n:
        return {
            "category": "copa_do_brasil",
            "format_type": "knockout",
            "hide_table": True,
            "hero_desc": (
                "Copa do Brasil • Torneio nacional eliminatório: fases iniciais (1ª a 4ª) em jogo único (pênaltis em caso de empate); "
                "fases avançadas (Oitavas, Quartas e Semifinais) em ida e volta; Grande Final em jogo único. Campeão vai direto à Libertadores."
            ),
            "table_title": "Chaveamento Eliminatório • Copa do Brasil",
            "zones": [],
        }

    # 8. SUPERCOPA / RECOPA / INTERCONTINENTAL / MUNDIAL
    if any(k in n for k in ("supercopa", "recopa", "intercontinental", "mundial")):
        return {
            "category": "super_cup",
            "format_type": "knockout",
            "hide_table": True,
            "hero_desc": f"{comp_name} • Decisão oficial de campeões em formato eliminatório / jogo único.",
            "table_title": f"{comp_name} • Fase Decisiva",
            "zones": [],
        }

    # 8B. COPAS REGIONAIS (COPA DO NORDESTE / COPA VERDE / COPA SUL-SUDESTE)
    if any(k in n for k in ("copa do nordeste", "copa verde", "sul-sudeste")):
        q_max = 4 if tc >= 7 else 2
        return {
            "category": "regional_cup",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                f"{comp_name} • Fase de Grupos seguida de Mata-Mata eliminatório. "
                f"Os {q_max} primeiros colocados do grupo avançam às fases decisivas."
            ),
            "table_title": f"{comp_name} • Fase de Grupos ({tc or 5} Clubes)",
            "zones": [
                {"min": 1, "max": q_max, "class": "zone-g4", "pill": "g4", "label": f"1º–{q_max}º • Classificados ao Mata-Mata"},
                {"min": q_max + 1, "max": max(q_max + 1, tc), "class": "zone-z4", "pill": "z4", "label": "Eliminados na Fase de Grupos"},
            ],
        }

    # 9. CAMPEONATO PERNAMBUCANO
    if "pernambuc" in n:
        if tc >= 8:
            z_reb_min = tc - 2 if tc >= 10 else tc
            return {
                "category": "estadual_pe",
                "format_type": "groups_knockout",
                "hide_table": False,
                "hero_desc": (
                    f"Campeonato Pernambucano • 1ª Fase em turno único ({tc} clubes, {tc - 1} rodadas). "
                    "1º e 2º avançam direto às Semifinais; 3º ao 6º disputam a 2ª Fase/Quartas (3º×6º e 4º×5º); "
                    "Semifinais e Final em jogos de ida e volta."
                ),
                "table_title": f"1ª Fase (Classificatória) • {tc} Clubes • {tc - 1} Rodadas",
                "zones": [
                    {"min": 1, "max": 2, "class": "zone-g4", "pill": "g4", "label": "1º e 2º • Semifinais (Direto)"},
                    {"min": 3, "max": 6, "class": "zone-g6", "pill": "g6", "label": "3º ao 6º • 2ª Fase / Quartas de Final"},
                    {"min": z_reb_min, "max": tc, "class": "zone-z4", "pill": "z4", "label": "Rebaixamento (Série A2)"},
                ],
            }
        # Formato 7 clubes (FCM 26) — 6 rodadas turno único -> Top 4 às Semifinais (Ida e Volta) -> Final (Ida e Volta)
        return {
            "category": "estadual_pe",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                f"Campeonato Pernambucano • 1ª Fase em turno único ({tc or 7} clubes, {(tc or 7) - 1} rodadas). "
                "Os 4 melhores (G-4) avançam às Semifinais (ida e volta: 1º×4º e 2º×3º), com os vencedores decidindo o título na Grande Final (ida e volta)."
            ),
            "table_title": f"1ª Fase (Turno Único) • {tc or 7} Clubes • {(tc or 7) - 1} Rodadas",
            "zones": [
                {"min": 1, "max": 4, "class": "zone-g4", "pill": "g4", "label": "G-4 • Classificados às Semifinais (Mata-Mata)"},
                {"min": max(7, tc), "max": max(7, tc), "class": "zone-z4", "pill": "z4", "label": "Último • Rebaixamento (Série A2)"},
            ],
        }

    # 10. CAMPEONATO CARIOCA / CARIOCÃO
    if "carioc" in n or "guanabara" in n or "taca rio" in n:
        if tc <= 6:
            return {
                "category": "estadual_rj",
                "format_type": "groups_knockout",
                "hide_table": False,
                "hero_desc": (
                    "Campeonato Carioca (Taça Guanabara) • Fase de grupos classificatória seguida de mata-mata (Semifinais e Final em ida e volta)."
                ),
                "table_title": f"Taça Guanabara • {tc} Clubes",
                "zones": [
                    {"min": 1, "max": 2, "class": "zone-g4", "pill": "g4", "label": "1º e 2º • Classificados às Semifinais"},
                    {"min": 3, "max": 4, "class": "zone-sula", "pill": "sula", "label": "3º e 4º • Taça Rio / Repescagem"},
                    {"min": tc, "max": tc, "class": "zone-z4", "pill": "z4", "label": "Último • Zona de Rebaixamento"},
                ],
            }
        return {
            "category": "estadual_rj",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": (
                "Campeonato Carioca • Taça Guanabara em turno único: 1º ao 4º avançam às Semifinais do Carioca; "
                "5º ao 8º disputam a Taça Rio; último colocado rebaixado à Série A2."
            ),
            "table_title": f"Taça Guanabara • {tc} Clubes",
            "zones": [
                {"min": 1, "max": 4, "class": "zone-g4", "pill": "g4", "label": "1º ao 4º • Semifinais do Carioca"},
                {"min": 5, "max": 8, "class": "zone-sula", "pill": "sula", "label": "5º ao 8º • Taça Rio"},
                {"min": tc, "max": tc, "class": "zone-z4", "pill": "z4", "label": f"{tc}º • Rebaixamento"},
            ],
        }

    # 11. PAULISTÃO / MINEIRO / GAÚCHO / BAIANO / CEARENSE / PARANAENSE / CATARINENSE / GOIANO / PARAENSE / COPA DO NORDESTE
    if "paulist" in n:
        q_max = 2 if tc <= 5 else (8 if tc >= 12 else 4)
        return {
            "category": "estadual_sp",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": "Campeonato Paulista (Paulistão) • 1ª Fase classificatória seguida de Quartas e Semifinais (jogo único) e Final em ida e volta.",
            "table_title": f"Paulistão — 1ª Fase • {tc} Clubes",
            "zones": [
                {"min": 1, "max": q_max, "class": "zone-g4", "pill": "g4", "label": f"1º ao {q_max}º • Quartas de Final"},
                {"min": max(q_max + 1, tc - 1), "max": tc, "class": "zone-z4", "pill": "z4", "label": "Zona de Rebaixamento (Série A2)"},
            ],
        }

    if "mineir" in n:
        q_max = 1 if tc <= 4 else 4
        return {
            "category": "estadual_mg",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": "Campeonato Mineiro • 1ª Fase classificatória; melhores avançam às Semifinais e Final em ida e volta (5º ao 8º disputam Troféu Inconfidência).",
            "table_title": f"Campeonato Mineiro — 1ª Fase • {tc} Clubes",
            "zones": [
                {"min": 1, "max": q_max, "class": "zone-g4", "pill": "g4", "label": "Classificação às Semifinais"},
                {"min": q_max + 1, "max": min(tc - 1, q_max + 4), "class": "zone-sula", "pill": "sula", "label": "Troféu Inconfidência / Melhor 2º"},
                {"min": max(tc - 1, q_max + 1), "max": tc, "class": "zone-z4", "pill": "z4", "label": "Triangular / Zona de Rebaixamento"},
            ],
        }

    if any(k in n for k in ("gauch", "paranaen", "catarinen", "goian", "paraen", "baian", "cearen", "nordeste")):
        if "nordeste" in n:
            q_max = 2 if tc <= 5 else 4
            stage_lbl = "Quartas de Final"
            desc = "Copa do Nordeste • Fase de grupos seguida de Quartas (jogo único), Semifinais e Final (ida e volta)."
            reb_zone = []
        elif any(k in n for k in ("baian", "cearen")):
            q_max = 4 if tc >= 7 else 2
            stage_lbl = "Semifinais (Mata-Mata)"
            desc = f"{comp_name} • 1ª Fase em turno único; os {q_max} melhores avançam ao mata-mata (ida e volta) até a Final."
            reb_zone = [{"min": max(q_max + 1, tc - 1), "max": tc, "class": "zone-z4", "pill": "z4", "label": "Zona de Rebaixamento"}] if tc >= 6 else []
        else:
            q_max = 8 if tc >= 11 else (4 if tc >= 6 else 2)
            stage_lbl = "Quartas de Final (Mata-Mata)" if q_max >= 8 else "Semifinais (Mata-Mata)"
            desc = f"{comp_name} • 1ª Fase classificatória seguida de mata-mata ({stage_lbl} até a Grande Final)."
            reb_zone = [{"min": max(q_max + 1, tc - 1), "max": tc, "class": "zone-z4", "pill": "z4", "label": "Zona de Rebaixamento"}] if tc >= 6 else []

        return {
            "category": "estadual_regional",
            "format_type": "groups_knockout",
            "hide_table": False,
            "hero_desc": desc,
            "table_title": f"1ª Fase (Classificatória) • {tc} Clubes",
            "zones": [{"min": 1, "max": q_max, "class": "zone-g4", "pill": "g4", "label": f"1º ao {q_max}º • {stage_lbl}"}] + reb_zone,
        }

    # 12. FALLBACK GENÉRICO PARA QUALQUER LIGA/ESTADUAL DO MUNDO
    zones = []
    if tc >= 4:
        top_n = 4 if tc >= 12 else (2 if tc <= 6 else 4)
        zones.append({"min": 1, "max": top_n, "class": "zone-g4", "pill": "g4", "label": f"1º ao {top_n}º • Zona de Classificação / Título"})
        if tc >= 8:
            reb_n = 4 if tc >= 18 else (2 if tc >= 10 else 1)
            zones.append({"min": tc - reb_n + 1, "max": tc, "class": "zone-z4", "pill": "z4", "label": "Zona de Rebaixamento"})

    return {
        "category": "generic",
        "format_type": "groups_knockout" if has_knockout else "league",
        "hide_table": False,
        "hero_desc": f"{comp_name} • Competição oficial da temporada ({tc} clubes).",
        "table_title": f"{comp_name} • {tc} Clubes" if tc else comp_name,
        "zones": zones,
    }
