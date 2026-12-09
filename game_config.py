# -*- coding: utf-8 -*-
"""
Configuração centralizada de Ambiente de Jogo (EA FC 26 vs EA FC 27).
Permite manter dois ambientes 100% isolados (pastas de extração, porta HTTP,
banco de dados FCM, cache de imagens e caminhos do Live Editor) usando o mesmo
código-fonte versionado.
"""

import os
import json
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ACTIVE_EDITION_FILE = os.path.join(BASE_DIR, "active_edition.json")
_ACTIVE_EDITION = None


def _read_env_file():
    env_vars = {}
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_vars[k.strip()] = v.strip().strip('"').strip("'")
        except Exception:
            pass
    return env_vars


def _read_persisted_edition():
    if os.path.exists(ACTIVE_EDITION_FILE):
        try:
            with open(ACTIVE_EDITION_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                ed = str(d.get("edition") or "").strip().lower()
                if ed in ("fc26", "fc27"):
                    return ed
        except Exception:
            pass
    return None


def set_active_edition(edition):
    """Alterna a edição ativa em tempo de execução ('fc26' ou 'fc27') e persiste em active_edition.json."""
    global _ACTIVE_EDITION
    ed = str(edition or "").strip().lower()
    if ed in ("fc27", "eafc27", "ea_fc_27", "27", "fcm27"):
        ed = "fc27"
    else:
        ed = "fc26"
    _ACTIVE_EDITION = ed
    try:
        with open(ACTIVE_EDITION_FILE, "w", encoding="utf-8") as f:
            json.dump({"edition": ed}, f, indent=2)
    except Exception:
        pass
    return ed


def get_game_edition():
    """Retorna 'fc27' ou 'fc26' respeitando a seleção ativa do Hub Unificado."""
    global _ACTIVE_EDITION
    if _ACTIVE_EDITION in ("fc26", "fc27"):
        return _ACTIVE_EDITION

    # 1. Seleção persistida pelo Hub Unificado (active_edition.json)
    persisted = _read_persisted_edition()
    if persisted in ("fc26", "fc27"):
        _ACTIVE_EDITION = persisted
        return persisted

    # 2. Variável de ambiente / .env / nome da pasta (compatibilidade com instalações isoladas)
    val = (os.environ.get("GAME_VERSION") or "").strip().lower()
    if not val:
        val = (_read_env_file().get("GAME_VERSION") or "").strip().lower()
    if val in ("fc27", "eafc27", "ea_fc_27", "27", "fcm27"):
        return "fc27"
    if val in ("fc26", "eafc26", "ea_fc_26", "26", "fcm26"):
        return "fc26"
    folder_name = os.path.basename(BASE_DIR).lower()
    if "fc27" in folder_name or "eafc27" in folder_name or folder_name.endswith("_27"):
        return "fc27"
    return "fc26"


def get_data_dir(edition=None):
    """
    Retorna a pasta física exclusiva de dados da edição ('data/fc26' ou 'data/fc27'),
    garantindo isolamento total entre EA FC 26 e EA FC 27 no aplicativo unificado.
    Se detectar uma instalação v1 (career_vault.db na raiz sem data/fc26), migra por cópia
    automaticamente para data/fc26 preservando o arquivo original intacto como backup.
    """
    import shutil
    ed = edition or get_game_edition()
    ed = "fc27" if str(ed).lower() == "fc27" else "fc26"
    vault_dir = os.path.join(BASE_DIR, "data", ed)
    os.makedirs(vault_dir, exist_ok=True)

    if ed == "fc26":
        legacy_db = os.path.join(BASE_DIR, "career_vault.db")
        vault_db = os.path.join(vault_dir, "career_vault.db")
        if os.path.exists(legacy_db) and not os.path.exists(vault_db):
            try:
                shutil.copy2(legacy_db, vault_db)
                legacy_up = os.path.join(BASE_DIR, "uploads")
                vault_up = os.path.join(vault_dir, "uploads")
                if os.path.exists(legacy_up) and not os.path.exists(vault_up):
                    shutil.copytree(legacy_up, vault_up, dirs_exist_ok=True)
            except Exception:
                pass
    return vault_dir


def get_db_path(edition=None):
    return os.path.join(get_data_dir(edition), "career_vault.db")


def get_uploads_dir(edition=None):
    up = os.path.join(get_data_dir(edition), "uploads")
    os.makedirs(up, exist_ok=True)
    return up


def get_edition_save_preview(edition):
    """Lê clube, técnico e última atualização do banco da edição sem afetar a edição ativa."""
    dbp = get_db_path(edition)
    info = {
        "edition": edition,
        "game_label": "EA FC 27" if edition == "fc27" else "EA FC 26",
        "patch_label": "FCM 27" if edition == "fc27" else "FCM 26",
        "sync_folder": "Imersao_Modo_Carreira_FC27" if edition == "fc27" else "Imersao_Modo_Carreira",
        "has_save": False,
        "club_name": "",
        "manager_name": "",
        "db_exists": os.path.exists(dbp),
    }
    if os.path.exists(dbp):
        try:
            conn = sqlite3.connect(f"file:{dbp}?mode=ro", uri=True, timeout=5.0)
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT current_team_name, manager_name FROM saves ORDER BY last_updated DESC LIMIT 1").fetchone()
            if row and row["current_team_name"]:
                info["has_save"] = True
                info["club_name"] = row["current_team_name"]
                info["manager_name"] = row["manager_name"] or ""
            conn.close()
        except Exception:
            pass
    return info


def is_fc27():
    return get_game_edition() == "fc27"


def get_game_label():
    return "EA FC 27" if is_fc27() else "EA FC 26"


def get_patch_label():
    return "FCM 27" if is_fc27() else "FCM 26"


def get_default_port():
    env_port = os.environ.get("PORT") or _read_env_file().get("PORT")
    if env_port and str(env_port).isdigit():
        return int(env_port)
    folder_name = os.path.basename(BASE_DIR).lower()
    if "fc27" in folder_name or "eafc27" in folder_name or folder_name.endswith("_27"):
        return 8027
    return 8000


def get_sync_folder_name():
    """Pasta na Área de Trabalho onde o Live Editor grava os JSONs/CSVs da carreira."""
    return "Imersao_Modo_Carreira_FC27" if is_fc27() else "Imersao_Modo_Carreira"


def get_app_folder_name():
    return "App_Modo_carreira_FC27" if is_fc27() else "App_Modo_carreira"


def get_master_lua_filename():
    return "EXTRAIR_DADOS_CARREIRA_FC27.lua" if is_fc27() else "EXTRAIR_DADOS_CARREIRA.lua"


def get_custom_live_editor_heads_dir():
    """Retorna pasta explícita de minifaces (.dds) da edição ativa (.env específico ou app_settings)."""
    ed_suffix = "FC27" if is_fc27() else "FC26"
    env_map = _read_env_file()
    env_val = (
        os.environ.get(f"LIVE_EDITOR_HEADS_DIR_{ed_suffix}")
        or env_map.get(f"LIVE_EDITOR_HEADS_DIR_{ed_suffix}")
        or ""
    ).strip()
    if not env_val:
        generic = (os.environ.get("LIVE_EDITOR_HEADS_DIR") or env_map.get("LIVE_EDITOR_HEADS_DIR") or "").strip()
        if generic:
            gl = generic.lower()
            if (is_fc27() and "26" not in gl) or (not is_fc27() and "27" not in gl):
                env_val = generic
    if env_val:
        return env_val
    try:
        import database
        custom = database.get_app_setting("heads_dir")
        if custom and str(custom).strip():
            cl = str(custom).strip().lower()
            if (is_fc27() and "26" not in cl) or (not is_fc27() and "27" not in cl):
                return str(custom).strip()
    except Exception:
        pass
    return ""


def get_custom_live_editor_root():
    """Retorna pasta raiz do Live Editor da edição ativa (.env específico ou app_settings)."""
    ed_suffix = "FC27" if is_fc27() else "FC26"
    env_map = _read_env_file()
    env_val = (
        os.environ.get(f"LIVE_EDITOR_DIR_{ed_suffix}")
        or env_map.get(f"LIVE_EDITOR_DIR_{ed_suffix}")
        or ""
    ).strip()
    if not env_val:
        generic = (os.environ.get("LIVE_EDITOR_DIR") or env_map.get("LIVE_EDITOR_DIR") or "").strip()
        if generic:
            gl = generic.lower()
            if (is_fc27() and "26" not in gl) or (not is_fc27() and "27" not in gl):
                env_val = generic
    if env_val:
        return env_val
    try:
        import database
        custom = database.get_app_setting("live_editor_dir")
        if custom and str(custom).strip():
            cl = str(custom).strip().lower()
            if (is_fc27() and "26" not in cl) or (not is_fc27() and "27" not in cl):
                return str(custom).strip()
    except Exception:
        pass
    return ""


def get_live_editor_root_candidates():
    custom = get_custom_live_editor_root()
    cands = [custom] if custom else []
    if is_fc27():
        cands.extend([
            r"C:\Program Files\EA Games\EA SPORTS FC 27\FCM 27\Live Editor",
            r"C:\FC 27 Live Editor",
            r"C:\Program Files\EA Games\EA SPORTS FC 27\Live Editor",
            r"C:\Program Files (x86)\EA Games\EA SPORTS FC 27\Live Editor",
            r"D:\Program Files\EA Games\EA SPORTS FC 27\FCM 27\Live Editor",
            r"D:\Program Files\EA Games\EA SPORTS FC 27\Live Editor",
            r"D:\EA Games\EA SPORTS FC 27\Live Editor",
            r"D:\FC 27 Live Editor",
        ])
    else:
        cands.extend([
            r"C:\Program Files\EA Games\EA SPORTS FC 26\FCM 26\Live Editor",
            r"C:\FC 26 Live Editor",
            r"C:\Program Files\EA Games\EA SPORTS FC 26\Live Editor",
            r"C:\Program Files\EA Games\EA SPORTS FC 25\FCM 25\Live Editor",
            r"C:\Program Files\EA Games\EA SPORTS FC\Live Editor",
            r"C:\FC 25 Live Editor",
            r"D:\Program Files\EA Games\EA SPORTS FC\Live Editor",
            r"D:\EA Games\EA SPORTS FC\Live Editor",
        ])
    dedup = []
    seen = set()
    for c in cands:
        if c:
            key = os.path.normcase(os.path.normpath(c))
            if key not in seen:
                seen.add(key)
                dedup.append(c)
    return dedup


def get_live_editor_lua_dirs():
    """Retorna pastas lua\\scripts (priorizando as que existem) sem misturar FC 26 e FC 27."""
    existing_scripts = []
    other_dirs = []
    seen = set()
    for root in get_live_editor_root_candidates():
        if not root:
            continue
        p_scripts = os.path.join(root, "lua", "scripts")
        p_lua = os.path.join(root, "lua")
        for p, is_scripts in ((p_scripts, True), (p_lua, False)):
            key = os.path.normcase(os.path.normpath(p))
            if key in seen:
                continue
            seen.add(key)
            if is_scripts and os.path.exists(p):
                existing_scripts.append(p)
            else:
                other_dirs.append(p)
    return existing_scripts + other_dirs


def get_default_live_editor_heads_dir():
    custom_heads = get_custom_live_editor_heads_dir()
    if custom_heads:
        return custom_heads
    # 1. Prioriza um diretório onde mods\legacy\data\ui\imgAssets\heads ou mods\legacy já existe
    for root in get_live_editor_root_candidates():
        if not root:
            continue
        heads_p = os.path.join(root, "mods", "legacy", "data", "ui", "imgAssets", "heads")
        if os.path.exists(heads_p) or os.path.exists(os.path.join(root, "mods", "legacy")):
            return heads_p
    if is_fc27():
        return r"C:\FC 27 Live Editor\mods\legacy\data\ui\imgAssets\heads"
    return r"C:\FC 26 Live Editor\mods\legacy\data\ui\imgAssets\heads"


def get_default_autorun_dir():
    for root in get_live_editor_root_candidates():
        if not root:
            continue
        ar_p = os.path.join(root, "lua", "autorun")
        if os.path.exists(ar_p):
            return ar_p
    if is_fc27():
        return r"C:\FC 27 Live Editor\lua\autorun"
    return r"C:\FC 26 Live Editor\lua\autorun"


def get_sync_file_candidates(filename, include_legacy_loose=True):
    """
    Retorna caminhos candidatos para um arquivo de sincronização (ex: DADOS_CARREIRA.json).
    No modo FC 27, isola estritamente na pasta Imersao_Modo_Carreira_FC27 e na pasta do app,
    jamais lendo arquivos do FC 26 (Imersao_Modo_Carreira).
    """
    uprof = os.environ.get("USERPROFILE", os.path.expanduser("~"))
    sync_folder = get_sync_folder_name()
    paths = [
        os.path.join(uprof, "Desktop", sync_folder, filename),
        os.path.join(uprof, "OneDrive", "Desktop", sync_folder, filename),
        os.path.join(uprof, "OneDrive", "Área de Trabalho", sync_folder, filename),
        os.path.join(uprof, "Área de Trabalho", sync_folder, filename),
    ]
    if not is_fc27() and include_legacy_loose:
        paths.extend([
            os.path.join(uprof, "Desktop", filename),
            os.path.join(uprof, "OneDrive", "Desktop", filename),
            os.path.join(uprof, "Desktop", "App_Modo_carreira", filename),
            os.path.join(uprof, "Desktop", "Dados_Carreira_FC", filename),
            os.path.join(BASE_DIR, filename),
        ])
    else:
        paths.append(os.path.join(get_data_dir(), filename))
    return paths


def get_fcm_db_patterns():
    if is_fc27():
        return ["*FCM 27*.db", "*FCM27*.db", "*fcm 27*.db", "*fcm27*.db"]
    return ["*FCM 26*.db", "*FCM26*.db", "*fcm 26*.db", "*fcm26*.db", "*FCM*.db"]


def get_fcm_names_filename():
    return "FCM_NAMES_DATABASE_27.json" if is_fc27() else "FCM_NAMES_DATABASE.json"


def get_asset_cache_dir(uploads_dir, asset_type):
    prefix = "cache_fcm27_" if is_fc27() else "cache_"
    return os.path.join(uploads_dir, f"{prefix}{asset_type}")


def get_patchfcm_asset_urls(asset_type, fname):
    """
    Retorna lista priorizada de URLs remotas para baixar escudos/minifaces/técnicos.
    No FC 27 prioriza patchfcm.fcmania.com.br/imagens/fcm27/ (.webp).
    No FC 26 prioriza patchfcm.fcmania.com.br/imagens/fcm26/ (.webp) com fallback GitHub.
    """
    stem, _ = os.path.splitext(fname)
    if asset_type == "heads":
        sub = "jogadores"
        gh_folders = ["Heads", "heads"]
    elif asset_type == "managers":
        sub = "tecnicos"
        gh_folders = ["Heads", "heads"]
    else:
        sub = "escudos"
        gh_folders = ["crest", "Crest"]

    urls = []
    if is_fc27():
        urls.append((f"https://patchfcm.fcmania.com.br/imagens/fcm27/{sub}/{stem}.webp", f"{stem}.webp"))
        urls.append((f"https://patchfcm.fcmania.com.br/imagens/fcm26/{sub}/{stem}.webp", f"{stem}.webp"))
    else:
        urls.append((f"https://patchfcm.fcmania.com.br/imagens/fcm26/{sub}/{stem}.webp", f"{stem}.webp"))
        urls.append((f"https://patchfcm.fcmania.com.br/imagens/fcm27/{sub}/{stem}.webp", f"{stem}.webp"))

    for folder in gh_folders:
        urls.append((f"https://raw.githubusercontent.com/betojrfran79-dev/sigalapelota-fcmania/main/{folder}/{fname}", fname))
    return urls


def get_environment_summary():
    return {
        "edition": get_game_edition(),
        "game_label": get_game_label(),
        "patch_label": get_patch_label(),
        "port": get_default_port(),
        "sync_folder": get_sync_folder_name(),
        "app_folder": get_app_folder_name(),
        "master_lua_filename": get_master_lua_filename(),
        "base_dir": BASE_DIR,
        "data_dir": get_data_dir(),
        "db_path": get_db_path(),
        "uploads_dir": get_uploads_dir(),
        "unified_mode": True,
        "editions": {
            "fc26": get_edition_save_preview("fc26"),
            "fc27": get_edition_save_preview("fc27"),
        },
        "live_editor_heads_dir": get_default_live_editor_heads_dir(),
        "live_editor_autorun_dir": get_default_autorun_dir(),
        "live_editor_lua_dirs": [d for d in get_live_editor_lua_dirs() if os.path.exists(d)],
        "custom_live_editor_dir": get_custom_live_editor_root(),
        "patchfcm_source": f"https://patchfcm.fcmania.com.br/imagens/{'fcm27' if is_fc27() else 'fcm26'}/",
    }
