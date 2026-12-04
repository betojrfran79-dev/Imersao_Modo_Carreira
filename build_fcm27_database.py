# -*- coding: utf-8 -*-
"""
Construtor da Base Oficial FCM 27 (EA FC 27)
Combina:
  1) JSONs oficiais do site https://patchfcm.fcmania.com.br/ (core.json, players.json, attrs.json)
  2) Planilha Squad Info_EAFC_27.xlsx (firstname, lastname, commonname, join date, roles, Playstyles/Playstyles+)
Gera:
  - FCM 27 v1.0 - 17-11-2026.db (compatível 100% com fcm_resolver.py e database.py)
  - FCM_NAMES_DATABASE_27.json
"""

import json
import os
import sqlite3
import sys

try:
    import openpyxl
except ImportError:
    openpyxl = None

POS_ID_TO_CODE = {
    0: "GK", 2: "RWB", 3: "RB", 5: "CB", 7: "LB", 8: "LWB",
    10: "CDM", 12: "RM", 14: "CM", 16: "LM", 18: "CAM",
    21: "CF", 23: "RW", 25: "ST", 27: "LW",
}

TRAIT1_EN_MAP = {
    "finesse shot": 1,
    "chip shot": 2,
    "power shot": 4,
    "dead ball": 8,
    "precision header": 16,
    "acrobatic": 32,
    "low driven shot": 64,
    "gamechanger": 128,
    "incisive pass": 256,
    "pinged pass": 512,
    "long ball pass": 1024,
    "tiki taka": 2048,
    "whipped pass": 4096,
    "inventive": 8192,
    "jockey": 16384,
    "block": 32768,
    "intercept": 65536,
    "anticipate": 131072,
    "slide tackle": 262144,
    "aerial fortress": 524288,
    "technical": 1048576,
    "rapid": 2097152,
    "first touch": 4194304,
    "trickster": 8388608,
    "press proven": 16777216,
    "quick step": 33554432,
    "relentless": 67108864,
    "long throw": 134217728,
    "bruiser": 268435456,
    "enforcer": 536870912,
}

TRAIT2_EN_MAP = {
    "far throw": 1,
    "footwork": 2,
    "cross claimer": 4,
    "rush out": 8,
    "far reach": 16,
    "deflector": 32,
}

ATTR_COLS = [
    "acceleration", "sprintspeed", "positioning", "finishing", "shotpower",
    "longshots", "volleys", "penalties", "vision", "crossing",
    "freekickaccuracy", "shortpassing", "longpassing", "curve", "agility",
    "balance", "reactions", "ballcontrol", "dribbling", "composure",
    "interceptions", "headingaccuracy", "defensiveawareness", "standingtackle",
    "slidingtackle", "jumping", "stamina", "strength", "aggression",
    "gkdiving", "gkhandling", "gkkicking", "gkpositioning", "gkreflexes",
]


def encode_playstyles_text(text):
    m1 = 0
    m2 = 0
    if not text:
        return 0, 0
    for item in str(text).split(","):
        k = item.strip().lower()
        if not k or k == "none":
            continue
        if k in TRAIT1_EN_MAP:
            m1 |= TRAIT1_EN_MAP[k]
        elif k in TRAIT2_EN_MAP:
            m2 |= TRAIT2_EN_MAP[k]
    return m1, m2


def convert_ddmmyyyy_to_iso(val):
    if not val:
        return ""
    s = str(val).strip()
    parts = s.split("-")
    if len(parts) == 3:
        if len(parts[0]) == 4:
            return s
        if len(parts[2]) == 4:
            return f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
    return s


def build_database(raw_dir, xlsx_path, out_db_path, out_names_json_path):
    core = json.load(open(os.path.join(raw_dir, "core.json"), encoding="utf-8"))
    players_json = json.load(open(os.path.join(raw_dir, "players.json"), encoding="utf-8"))
    attrs_json = json.load(open(os.path.join(raw_dir, "attrs.json"), encoding="utf-8"))

    leagues_by_id = {int(l["id"]): l for l in core.get("leagues", [])}
    teams_by_id = {int(t["id"]): t for t in core.get("teams", [])}
    nations = core.get("nations", {})

    # Read Excel enrichment if available
    xlsx_by_pid = {}
    if xlsx_path and os.path.exists(xlsx_path) and openpyxl:
        print(f"Lendo planilha de enriquecimento: {xlsx_path}")
        wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
        ws = wb["Squad Info"]
        headers = None
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i == 0:
                headers = {str(h).strip(): idx for idx, h in enumerate(row) if h is not None}
                continue
            pid_raw = row[headers["playerid"]]
            if pid_raw is None:
                continue
            try:
                pid = int(pid_raw)
            except Exception:
                continue

            def _g(col, default=""):
                idx = headers.get(col)
                if idx is None or idx >= len(row):
                    return default
                v = row[idx]
                return default if v is None else v

            xlsx_by_pid[pid] = {
                "firstname": str(_g("firstname", "")).strip(),
                "lastname": str(_g("lastname", "")).strip(),
                "commonname": str(_g("commonname", "")).strip(),
                "Position": str(_g("Position", "")).strip(),
                "Position2": str(_g("Position2", "")).strip(),
                "Position3": str(_g("Position3", "")).strip(),
                "Position4": str(_g("Position4", "")).strip(),
                "playerjointeamdate": convert_ddmmyyyy_to_iso(_g("playerjointeamdate", "")),
                "contractvaliduntil": _g("contractvaliduntil", 0),
                "birthdate": convert_ddmmyyyy_to_iso(_g("birthdate", "")),
                "preferredfoot": str(_g("preferredfoot", "")).strip(),
                "weakfootabilitytypecode": _g("weakfootabilitytypecode", 3),
                "skillmoves": _g("skillmoves", 2),
                "height": _g("height", 180),
                "weight": _g("weight", 75),
                "internationalrep": _g("internationalrep", 1),
                "number": _g("number", 0),
                "teamid": _g("teamid", 0),
                "leagueid": _g("leagueid", 0),
                "leaguename": str(_g("leaguename", "")).strip(),
                "overallrating": _g("overallrating", 65),
                "potential": _g("potential", 70),
                "Playstyles": str(_g("Playstyles", "")).strip(),
                "PlaystylesPlus": str(_g("Playstyles+", "")).strip(),
                "attrs": {c: int(_g(c, 50) or 50) for c in ATTR_COLS if c in headers},
            }
        wb.close()
        print(f"Planilha carregada: {len(xlsx_by_pid)} atletas.")

    if os.path.exists(out_db_path):
        os.remove(out_db_path)

    conn = sqlite3.connect(out_db_path)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE teams (
            teamid INTEGER PRIMARY KEY,
            teamname TEXT,
            overallrating INTEGER,
            attackrating INTEGER,
            midfieldrating INTEGER,
            defenserating INTEGER,
            leagueid INTEGER,
            color1 TEXT,
            color2 TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE leagueteamlinks (
            leagueid INTEGER,
            teamid INTEGER,
            PRIMARY KEY (leagueid, teamid)
        )
    """)
    cur.execute("""
        CREATE TABLE leagues (
            leagueid INTEGER PRIMARY KEY,
            leaguename TEXT,
            countryid INTEGER,
            level INTEGER,
            women INTEGER,
            intl INTEGER
        )
    """)
    cur.execute("""
        CREATE TABLE nations (
            nationid INTEGER PRIMARY KEY,
            nationname TEXT,
            iso TEXT
        )
    """)

    attr_cols_sql = ",\n            ".join(f"{c} INTEGER DEFAULT 50" for c in ATTR_COLS)
    cur.execute(f"""
        CREATE TABLE players (
            playerid INTEGER PRIMARY KEY,
            firstname TEXT,
            lastname TEXT,
            commonname TEXT,
            Position TEXT,
            Position2 TEXT,
            Position3 TEXT,
            Position4 TEXT,
            nationality INTEGER DEFAULT 0,
            number INTEGER DEFAULT 0,
            teamid INTEGER DEFAULT 0,
            teamname TEXT DEFAULT '',
            leagueid INTEGER DEFAULT 0,
            leaguename TEXT DEFAULT '',
            nationteamid INTEGER DEFAULT 0,
            nationteamname TEXT DEFAULT '',
            playerjointeamdate TEXT DEFAULT '',
            contractvaliduntil INTEGER DEFAULT 2028,
            overallrating INTEGER DEFAULT 65,
            potential INTEGER DEFAULT 70,
            birthdate TEXT DEFAULT '',
            preferredfoot INTEGER DEFAULT 1,
            weakfootabilitytypecode INTEGER DEFAULT 3,
            skillmoves INTEGER DEFAULT 1,
            height INTEGER DEFAULT 180,
            weight INTEGER DEFAULT 75,
            internationalrep INTEGER DEFAULT 1,
            gender INTEGER DEFAULT 0,
            trait1 INTEGER DEFAULT 0,
            trait2 INTEGER DEFAULT 0,
            icontrait1 INTEGER DEFAULT 0,
            icontrait2 INTEGER DEFAULT 0,
            playstyles_text TEXT DEFAULT '',
            playstyles_plus_text TEXT DEFAULT '',
            {attr_cols_sql}
        )
    """)

    # Insert nations
    for nid_str, nd in nations.items():
        try:
            cur.execute(
                "INSERT OR REPLACE INTO nations VALUES (?, ?, ?)",
                (int(nid_str), nd.get("n", ""), nd.get("iso", "")),
            )
        except Exception:
            pass

    # Insert leagues & leagueteamlinks
    for lid, lg in leagues_by_id.items():
        cur.execute(
            "INSERT OR REPLACE INTO leagues VALUES (?, ?, ?, ?, ?, ?)",
            (lid, lg.get("name", ""), int(lg.get("country") or 0), int(lg.get("level") or 1), int(lg.get("women") or 0), int(lg.get("intl") or 0)),
        )
        for tid in lg.get("teams", []) or []:
            cur.execute("INSERT OR IGNORE INTO leagueteamlinks VALUES (?, ?)", (lid, int(tid)))

    # Insert teams
    for tid, tm in teams_by_id.items():
        lid = int(tm.get("league") or 0)
        cur.execute(
            "INSERT OR REPLACE INTO teams VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                tid,
                tm.get("name", ""),
                int(tm.get("ovr") or 65),
                int(tm.get("att") or 65),
                int(tm.get("mid") or 65),
                int(tm.get("def") or 65),
                lid,
                tm.get("c1", ""),
                tm.get("c2", ""),
            ),
        )
        if lid > 0:
            cur.execute("INSERT OR IGNORE INTO leagueteamlinks VALUES (?, ?)", (lid, tid))

    # Build players from players.json + attrs.json + xlsx enrichment
    p_cols = players_json["cols"]
    p_idx = {c: i for i, c in enumerate(p_cols)}
    a_cols = attrs_json["cols"]
    a_rows = attrs_json["rows"]

    names_db = {}
    seen_pids = set()
    insert_cols = [
        "playerid", "firstname", "lastname", "commonname",
        "Position", "Position2", "Position3", "Position4",
        "nationality", "number", "teamid", "teamname", "leagueid", "leaguename",
        "nationteamid", "nationteamname", "playerjointeamdate", "contractvaliduntil",
        "overallrating", "potential", "birthdate", "preferredfoot",
        "weakfootabilitytypecode", "skillmoves", "height", "weight",
        "internationalrep", "gender", "trait1", "trait2", "icontrait1", "icontrait2",
        "playstyles_text", "playstyles_plus_text",
    ] + ATTR_COLS
    placeholders = ", ".join(["?"] * len(insert_cols))
    insert_sql = f"INSERT OR REPLACE INTO players ({', '.join(insert_cols)}) VALUES ({placeholders})"

    rows_to_insert = []
    for r in players_json["rows"]:
        pid = int(r[p_idx["id"]])
        seen_pids.add(pid)
        xp = xlsx_by_pid.get(pid)

        disp_name = str(r[p_idx["name"]] or "").strip()
        full_name = str(r[p_idx["full"]] or "").strip()

        if xp:
            fn = xp["firstname"]
            ln = xp["lastname"]
            cn = xp["commonname"]
            if not fn and not ln and disp_name:
                parts = disp_name.split(" ", 1)
                fn = parts[0]
                ln = parts[1] if len(parts) > 1 else ""
        else:
            src_name = full_name or disp_name
            parts = src_name.split(" ", 1)
            fn = parts[0] if parts else ""
            ln = parts[1] if len(parts) > 1 else ""
            cn = disp_name if (full_name and disp_name and disp_name != full_name) else ""

        pos_ids = r[p_idx["pos"]] or []
        pos_codes = [POS_ID_TO_CODE.get(int(pc), "CM") for pc in pos_ids if pc is not None]
        if xp and xp["Position"] and xp["Position"] != "None":
            pos1 = xp["Position"]
            pos2 = xp["Position2"] if xp["Position2"] not in ("", "None") else (pos_codes[1] if len(pos_codes) > 1 else "None")
            pos3 = xp["Position3"] if xp["Position3"] not in ("", "None") else (pos_codes[2] if len(pos_codes) > 2 else "None")
            pos4 = xp["Position4"] if xp["Position4"] not in ("", "None") else (pos_codes[3] if len(pos_codes) > 3 else "None")
        else:
            pos1 = pos_codes[0] if len(pos_codes) > 0 else "CM"
            pos2 = pos_codes[1] if len(pos_codes) > 1 else "None"
            pos3 = pos_codes[2] if len(pos_codes) > 2 else "None"
            pos4 = pos_codes[3] if len(pos_codes) > 3 else "None"

        club_id = int(r[p_idx["club"]] or 0)
        tm = teams_by_id.get(club_id)
        team_name = tm["name"] if tm else ""
        league_id = int(tm.get("league") or 0) if tm else (int(xp["leagueid"] or 0) if xp else 0)
        lg = leagues_by_id.get(league_id)
        league_name = lg["name"] if lg else (xp["leaguename"] if xp else "")

        nt_id = int(r[p_idx["nt"]] or 0)
        nt_tm = teams_by_id.get(nt_id)
        nt_name = nt_tm["name"] if nt_tm else ""

        nat_id = int(r[p_idx["nat"]] or 0)
        num = int(r[p_idx["num"]] or 0)
        ovr = int(r[p_idx["ovr"]] or 65)
        pot = int(r[p_idx["pot"]] or ovr)
        birth = str(r[p_idx["birth"]] or (xp["birthdate"] if xp else "")).strip()
        foot = int(r[p_idx["foot"]] or 1)
        # fcm_resolver.py adds +1 to skillmoves (expects 0..4 stored in DB)
        sm_raw = int(r[p_idx["sm"]] or 2)
        sm_db = max(0, min(4, sm_raw - 1))
        wf = max(1, min(5, int(r[p_idx["wf"]] or 3)))
        ir = max(1, min(5, int(r[p_idx["ir"]] or 1)))
        height = int(r[p_idx["h"]] or 180)
        weight = int(r[p_idx["w"]] or 75)
        gender = int(r[p_idx["g"]] or 0)
        contract_until = int(r[p_idx["contract"]] or (xp["contractvaliduntil"] if xp else 2028) or 2028)
        join_date = xp["playerjointeamdate"] if xp else ""

        ps_txt = xp["Playstyles"] if xp else ""
        psp_txt = xp["PlaystylesPlus"] if xp else ""
        t1, t2 = encode_playstyles_text(ps_txt)
        it1, it2 = encode_playstyles_text(psp_txt)

        # Attributes
        attr_arr = a_rows.get(str(pid))
        if attr_arr and len(attr_arr) == len(a_cols):
            attr_map = {a_cols[i]: int(attr_arr[i] or 50) for i in range(len(a_cols))}
        elif xp and xp.get("attrs"):
            attr_map = xp["attrs"]
        else:
            attr_map = {}
        attr_vals = [int(attr_map.get(c, 50)) for c in ATTR_COLS]

        rows_to_insert.append(
            [
                pid, fn, ln, cn, pos1, pos2, pos3, pos4,
                nat_id, num, club_id, team_name, league_id, league_name,
                nt_id, nt_name, join_date, contract_until,
                ovr, pot, birth, foot, wf, sm_db, height, weight,
                ir, gender, t1, t2, it1, it2, ps_txt, psp_txt,
            ] + attr_vals
        )

        best_display = disp_name or cn or f"{fn} {ln}".strip()
        names_db[str(pid)] = {
            "fn": fn,
            "ln": ln,
            "cn": cn,
            "name": best_display,
            "pos": pos1,
            "team": team_name,
            "ovr": ovr,
        }

    # Include any extra player present only in Squad Info_EAFC_27.xlsx
    extra_from_xlsx = 0
    for pid, xp in xlsx_by_pid.items():
        if pid in seen_pids:
            continue
        extra_from_xlsx += 1
        fn = xp["firstname"]
        ln = xp["lastname"]
        cn = xp["commonname"]
        pos1 = xp["Position"] or "CM"
        pos2 = xp["Position2"] or "None"
        pos3 = xp["Position3"] or "None"
        pos4 = xp["Position4"] or "None"
        club_id = int(xp["teamid"] or 0)
        tm = teams_by_id.get(club_id)
        team_name = tm["name"] if tm else ""
        league_id = int(xp["leagueid"] or (tm.get("league") if tm else 0) or 0)
        lg = leagues_by_id.get(league_id)
        league_name = lg["name"] if lg else xp["leaguename"]
        foot = 2 if xp["preferredfoot"].lower().startswith("l") else 1
        sm_db = max(0, min(4, int(xp["skillmoves"] or 2) - 1))
        wf = max(1, min(5, int(xp["weakfootabilitytypecode"] or 3)))
        t1, t2 = encode_playstyles_text(xp["Playstyles"])
        it1, it2 = encode_playstyles_text(xp["PlaystylesPlus"])
        attr_vals = [int(xp["attrs"].get(c, 50)) for c in ATTR_COLS]

        rows_to_insert.append(
            [
                pid, fn, ln, cn, pos1, pos2, pos3, pos4,
                0, int(xp["number"] or 0), club_id, team_name, league_id, league_name,
                0, "", xp["playerjointeamdate"], int(xp["contractvaliduntil"] or 2028),
                int(xp["overallrating"] or 65), int(xp["potential"] or 70),
                xp["birthdate"], foot, wf, sm_db, int(xp["height"] or 180), int(xp["weight"] or 75),
                int(xp["internationalrep"] or 1), 0, t1, t2, it1, it2,
                xp["Playstyles"], xp["PlaystylesPlus"],
            ] + attr_vals
        )
        best_display = cn or f"{fn} {ln}".strip()
        names_db[str(pid)] = {
            "fn": fn,
            "ln": ln,
            "cn": cn,
            "name": best_display,
            "pos": pos1,
            "team": team_name,
            "ovr": int(xp["overallrating"] or 65),
        }

    cur.executemany(insert_sql, rows_to_insert)
    cur.execute("CREATE INDEX idx_players_teamid ON players(teamid)")
    cur.execute("CREATE INDEX idx_players_ovr ON players(overallrating DESC)")
    cur.execute("CREATE INDEX idx_players_nat ON players(nationality)")
    cur.execute("CREATE INDEX idx_players_pos ON players(Position)")
    conn.commit()
    conn.close()

    with open(out_names_json_path, "w", encoding="utf-8") as nf:
        json.dump(names_db, nf, ensure_ascii=False, indent=2)

    print(f"OK! DB gerado: {out_db_path} ({os.path.getsize(out_db_path)} bytes)")
    print(f"    Jogadores totais: {len(rows_to_insert)} (extras só do Excel: {extra_from_xlsx})")
    print(f"    Clubes: {len(teams_by_id)} | Ligas: {len(leagues_by_id)} | Nações: {len(nations)}")
    print(f"OK! Names JSON: {out_names_json_path} ({os.path.getsize(out_names_json_path)} bytes)")


if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    raw_dir = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Roberto\.gemini\antigravity\brain\cfa5a327-7e0c-4d83-9729-f784d9ae75d7\scratch\fcm27_raw"
    xlsx_p = sys.argv[2] if len(sys.argv) > 2 else os.path.join(raw_dir, "Squad Info_EAFC_27.xlsx")
    out_db = sys.argv[3] if len(sys.argv) > 3 else os.path.join(base, "FCM 27 v1.0 - 17-11-2026.db")
    out_json = sys.argv[4] if len(sys.argv) > 4 else os.path.join(base, "FCM_NAMES_DATABASE_27.json")
    build_database(raw_dir, xlsx_p, out_db, out_json)
