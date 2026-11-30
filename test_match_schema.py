import database

conn = database.get_db()
cur = conn.cursor()
cur.execute("PRAGMA table_info(match_scorers)")
print("match_scorers:", [c[1] for c in cur.fetchall()])

cur.execute("SELECT * FROM match_scorers LIMIT 5")
print("Sample scorers:", [dict(r) for r in cur.fetchall()])

cur.execute("SELECT * FROM matches WHERE is_user_match = 1 ORDER BY id DESC LIMIT 3")
print("Latest user matches:", [dict(r) for r in cur.fetchall()])
