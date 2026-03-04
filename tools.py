# tools.py
from langchain.tools import tool
import sqlite3

DB_PATH = "database.db"

def run_sql_impl(query: str) -> str:
    """Spustí SQL dotaz nad lokální SQLite DB a vrátí výsledek jako text."""
    query = query.strip()
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(query)
        if query.lower().startswith("select"):
            rows = cur.fetchall()
            if not rows:
                return "Žádné výsledky."
            # Pokud je jen jedna hodnota, vrátíme čistý skalár
            if len(rows) == 1 and len(rows[0]) == 1:
                return str(rows[0][0])
            return str(rows)
        conn.commit()
        return "OK"
    except Exception as e:
        return f"SQL error: {e}"
    finally:
        conn.close()

# LangChain tool wrapper
run_sql_tool = tool(
    run_sql_impl,
    description="Spustí SQL dotaz nad lokální SQLite DB a vrátí výsledek jako text."
)
