import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_tavily import TavilySearch
from tools import run_sql_impl
from typing import TypedDict, Optional
from typing_extensions import Annotated
from langgraph.checkpoint.memory import MemorySaver
from typing import TypedDict, Optional, List
import operator

load_dotenv()

class AgentState(TypedDict, total=False):
    question: str
    route: Optional[str]
    sql: Optional[str]
    result: Optional[str]
    web_results: Optional[str]
    answer: Optional[str]
    history: Optional[List[dict]] 

# LLM
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    api_key=os.getenv("GOOGLE_API_KEY"),
    temperature=0
)

# Tavily
tavily = TavilySearch(
    max_results=3,
    include_answer=True,
    include_raw_content=True,
    include_images=False,
)

# ---------------------------------------------------------
# Router – rozhoduje SQL vs Web vs SQL_RAW
# ---------------------------------------------------------
def router_node(state: dict) -> dict:
    q = state["question"].lower().strip()

    # 1) Přímý SQL dotaz → spusť rovnou bez generování
    if q.startswith(("select", "update", "insert", "delete")):
        return {**state, "route": "sql_raw"}

    # 2) Dotazy na interní data → generuj SQL
    sql_keywords = [
        "obrat", "prodeje", "kpi", "objednávky", "zákazníci",
        "tržby", "výnosy", "průměrná objednávka", "aov",
        "počet objednávek", "sum objednávek", "zákazník",
        "prodej", "kolik je", "kolik má", "celkový",
        "za posledních", "za poslední", "za týden", "za měsíc", 
        "7 dní", "30 dní", "tento měsíc", "tento rok",
    ]
    if any(k in q for k in sql_keywords):
        return {**state, "route": "sql"}

    # 3) Ostatní → web search
    return {**state, "route": "web"}


# ---------------------------------------------------------
# 1) NL → SQL
# ---------------------------------------------------------
def generate_sql_node(state: dict) -> dict:
    question = state["question"]
    history = state.get("history", [])

    history_text = ""
    if history:
        history_text = "Předchozí dotazy v této konverzaci:\n"
        for h in history[-3:]:  # posledních 3 výměn
            history_text += f"- Otázka: {h.get('question', '')}\n"
            history_text += f"  Odpověď: {h.get('answer', '')}\n"

    prompt = f"""
Jsi datový analytik. Převádíš dotazy v češtině na SQL pro SQLite.
Databáze obsahuje tabulky:

  customers(id, name, email)
  orders(id, customer_id, amount, order_date)

Pravidla:
- Používej SQLite syntaxi.
- Pokud dotaz nespecifikuje co přesně chce zobrazit, vždy vrať SUM(amount).
- NIKDY nevracej SELECT * - vždy agreguj data (SUM, COUNT, AVG).
- Pro časové dotazy používej: datetime('now', '-30 days'), '-7 days', '-1 year'.

Dotaz: {question}
"""
    sql = llm.invoke(prompt).content.strip()

    # Odstraň případné markdown backticky
    if sql.startswith("```"):
        sql = sql.split("```")[1]
        if sql.lower().startswith("sql"):
            sql = sql[3:]
    sql = sql.strip()

    # Fallback pokud LLM nevráti validní příkaz
    if not sql.lower().startswith(("select", "update", "insert", "delete")):
        sql = "SELECT SUM(amount) AS total_revenue FROM orders;"

    print(f"[generate_sql] Vygenerovaný SQL: {sql}")
    return {**state, "sql": sql}


# ---------------------------------------------------------
# 2a) Spuštění vygenerovaného SQL
# ---------------------------------------------------------
def execute_sql_node(state: dict) -> dict:
    """Spustí SQL uložený v state['sql'] (po generate_sql)."""
    sql = state.get("sql", "")
    print(f"[execute_sql] Spouštím SQL: {sql}")
    result = run_sql_impl(sql)
    print(f"[execute_sql] Výsledek: {result}")
    return {**state, "result": result}


# ---------------------------------------------------------
# 2b) Spuštění přímého SQL z otázky (sql_raw cesta)
# ---------------------------------------------------------
def execute_sql_raw_node(state: dict) -> dict:
    """Spustí SQL přímo z state['question'] (přímý SQL vstup)."""
    sql = state["question"].strip()
    print(f"[execute_sql_raw] Spouštím SQL: {sql}")
    result = run_sql_impl(sql)
    print(f"[execute_sql_raw] Výsledek: {result}")
    # Uložíme i do sql pro interpret_node
    return {**state, "sql": sql, "result": result}


# ---------------------------------------------------------
# 3) Tavily → Web výsledky
# ---------------------------------------------------------
def tavily_node(state: dict) -> dict:
    query = state["question"]
    print(f"[tavily] Hledám: {query}")
    results = tavily.invoke({"query": query})
    return {**state, "web_results": results}


# ---------------------------------------------------------
# 4) Interpretace výsledků
# ---------------------------------------------------------
def interpret_node(state: dict) -> dict:
    question = state.get("question", "Původní otázka není k dispozici.")
    sql = state.get("sql")
    raw_db = state.get("result")
    web = state.get("web_results")

    # Normalizace DB výsledku
    if raw_db is None:
        db_text = "Žádná data vrácena."
    elif isinstance(raw_db, str) and raw_db.startswith("SQL error:"):
        db_text = f"Chyba při dotazu: {raw_db}"
    else:
        db_text = str(raw_db)

    print(f"[interpret] sql={sql}, db_text={db_text}")

    prompt = f"""
Jsi obchodní analytik. Odpovídej vždy v češtině.

Původní otázka uživatele:
{question}

SQL dotaz (pokud byl použit):
{sql if sql else "Nebyl použit SQL dotaz."}

Výsledek z databáze:
{db_text}

Webové výsledky (pokud byly použity):
{web if web else "Nebyly použity."}

Úkol:
- Vytvoř přirozenou, stručnou a srozumitelnou odpověď.
- Pokud je dotaz o prodejích/KPI, vycházej primárně z databázového výsledku.
- Pokud data chybí nebo nastala chyba, jasně to uveď a buď maximálně nápomocný.
- Neuváděj technické detaily (SQL, názvy tabulek) – jen výsledek pro uživatele.
"""
    llm_response = llm.invoke(prompt)
    answer = getattr(llm_response, "content", str(llm_response)).strip()
    return {**state, "answer": answer}


# ---------------------------------------------------------
# Sestavení grafu
# ---------------------------------------------------------
workflow = StateGraph(AgentState)

workflow.add_node("router", router_node)
workflow.add_node("generate_sql", generate_sql_node)
workflow.add_node("execute_sql", execute_sql_node)
workflow.add_node("execute_sql_raw", execute_sql_raw_node)
workflow.add_node("web_search", tavily_node)
workflow.add_node("interpret", interpret_node)

workflow.set_entry_point("router")

# Router větvení
workflow.add_conditional_edges(
    "router",
    lambda s: s["route"],
    {
        "sql":     "generate_sql",
        "sql_raw": "execute_sql_raw",
        "web":     "web_search",
    },
)

# *** OPRAVA: chybějící hrana generate_sql → execute_sql ***
workflow.add_edge("generate_sql",    "execute_sql")
workflow.add_edge("execute_sql",     "interpret")
workflow.add_edge("execute_sql_raw", "interpret")
workflow.add_edge("web_search",      "interpret")
workflow.add_edge("interpret",       END)

app = workflow.compile()