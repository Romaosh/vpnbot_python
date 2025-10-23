import sqlite3
from pathlib import Path


def main(db_path: str = "bot.db") -> None:
    path = Path(db_path)
    if not path.exists():
        print(f"DB not found: {path}")
        return
    con = sqlite3.connect(str(path))
    cur = con.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    print("TABLES:", ", ".join(tables))
    for t in tables:
        print(f"\n-- {t}")
        cur.execute(f"PRAGMA table_info({t})")
        cols = cur.fetchall()
        for c in cols:
            print(f"{c[1]} {c[2]}")
    con.close()


if __name__ == "__main__":
    main()

