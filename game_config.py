# -*- coding: utf-8 -*-
"""
Configuração centralizada de Ambiente de Jogo (EA FC 26 vs EA FC 27).
Permite manter dois ambientes 100% isolados (pastas de extração, porta HTTP,
banco de dados FCM, cache de imagens e caminhos do Live Editor) usando o mesmo
código-fonte versionado.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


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


def get_game_edition():
    """Retorna 'fc27' ou 'fc26'."""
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
    return 8027 if is_fc27() else 8000


def get_sync_folder_name():
    """Pasta na Área de Trabalho onde o Live Editor grava os JSONs/CSVs da carreira."""
    return "Imersao_Modo_Carreira_FC27" if is_fc27() else "Imersao_Modo_Carreira"


def get_app_folder_name():
    return "App_Modo_carreira_FC27" if is_fc27() else "App_Modo_carreira"


def get_master_lua_filename():
    return "EXTRAIR_DADOS_CARREIRA_FC27.lua" if is_fc27() else "EXTRAIR_DADOS_CARREIRA.lua"


def get_custom_live_editor_heads_dir():
    """Retorna pasta explícita de minifaces (.dds) configurada em .env ou app_settings."""
    env_val = (os.environ.get("LIVE_EDITOR_HEADS_DIR") or _read_env_file().get("LIVE_EDITOR_HEADS_DIR") or "").strip()
    if env_val:
        return env_val
    try:
        import database
        custom = database.get_app_setting("heads_dir")
        if custom and str(custom).strip():
            return str(custom).strip()
    except Exception:
        pass
    return ""


def get_custom_live_editor_root():
    """Retorna pasta raiz do Live Editor configurada pelo usuário (.env ou app_settings)."""
    env_val = (os.environ.get("LIVE_EDITOR_DIR") or _read_env_file().get("LIVE_EDITOR_DIR") or "").strip()
    if env_val:
        return env_val
    try:
        import database
        custom = database.get_app_setting("live_editor_dir")
        if custom and str(custom).strip():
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
        ])
    paths.append(os.path.join(BASE_DIR, filename))
    return paths


def get_fcm_db_patterns():
    if is_fc27():
        return ["*FCM*27*.db", "*fcm*27*.db"]
    return ["*FCM*26*.db", "*FCM*.db"]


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
        "live_editor_heads_dir": get_default_live_editor_heads_dir(),
        "live_editor_autorun_dir": get_default_autorun_dir(),
        "live_editor_lua_dirs": [d for d in get_live_editor_lua_dirs() if os.path.exists(d)],
        "custom_live_editor_dir": get_custom_live_editor_root(),
        "patchfcm_source": f"https://patchfcm.fcmania.com.br/imagens/{'fcm27' if is_fc27() else 'fcm26'}/",
    }
