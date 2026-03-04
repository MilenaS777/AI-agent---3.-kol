# 3 úkol ROBOT DREAMS -  AI Agent – LangGraph / LangChain

Inteligentní AI agent v češtině, který automaticky rozhoduje zda odpoví z interní SQLite databáze, nebo provede webové vyhledávání přes Tavily API. Výsledky jsou vždy interpretovány jazykovým modelem Gemini.

---

## Funkce

- **Automatický routing** – agent sám rozhoduje jaký zdroj dat použít
- **SQL generování** – přirozený jazyk → SQLite SQL přes LLM
- **Přímý SQL vstup** – lze zadat SQL dotaz přímo jako otázku
- **Web search fallback** – Tavily API pro dotazy mimo databázi
- **LLM interpretace** – výsledky přeloženy do srozumitelné češtiny
- **Paměť konverzace** – InMemorySaver pro kontext v rámci session
- **LangGraph Studio** – vizuální UI pro testování a debugování

---

## Architektura grafu

```
[Vstup: question]
       |
   [router]
  /    |    \
sql  sql_raw  web
 |      |      |
[gen] [exec_r] [tavily]
 |      |      |
[exec]  |      |
  \     |     /
  [interpret]
       |
      END
```

### Uzly

| Uzel | Popis |
|------|-------|
| `router` | Analyzuje dotaz → nastaví trasu `sql / sql_raw / web` |
| `generate_sql` | LLM převede přirozený jazyk na SQLite SQL |
| `execute_sql` | Spustí vygenerovaný SQL, uloží výsledek |
| `execute_sql_raw` | Spustí SQL zadaný přímo uživatelem |
| `web_search` | Tavily Search API, výsledky do state |
| `interpret` | LLM vytvoří přirozenou českou odpověď |

---

## Struktura projektu

```
projekt/
├── graph.py          # Hlavní soubor – uzly, graf, kompilace
├── tools.py          # SQL vrstva – run_sql_impl()
├── main.py           # Vstupní bod – ukázky volání
├── tavily_tool.py    # Testovací skript pro Tavily
├── database.db       # SQLite databáze
├── langgraph.json    # Konfigurace LangGraph Studio
├── .env              # API klíče (není v gitu)
└── README.md
```

---

## Datový model (dtb)

```sql
customers(id, name, email)
orders(id, customer_id, amount, order_date)
```

---

## Instalace

```bash
# 1. Vytvoř a aktivuj virtuální prostředí
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux

# 2. Nainstaluj knihovny
pip install langgraph langchain langchain-google-genai langchain-tavily python-dotenv
pip install -U "langgraph-cli[inmem]"
```

---

## Konfigurace `.env`

```env
GOOGLE_API_KEY=tvuj_google_api_klic
TAVILY_API_KEY=tvuj_tavily_api_klic
LANGSMITH_API_KEY=tvuj_langsmith_api_klic
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=muj-agent
```

API klíče získáš na:
- Google AI Studio → https://aistudio.google.com
- Tavily → https://tavily.com
- LangSmith → https://smith.langchain.com

---

## Spuštění

### Python skript
```bash
python main.py
```

### LangGraph Studio (vizuální UI)
```bash
langgraph dev
```
Otevři v prohlížeči:
```
https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024
```

---

## Použití v kódu

```python
from graph import app

# Základní dotaz
config = {"configurable": {"thread_id": "konverzace-1"}}
result = app.invoke({"question": "Jaký je celkový obrat?"}, config=config)
print(result["answer"])

# Navazující dotaz (agent si pamatuje kontext)
result = app.invoke({"question": "A za posledních 7 dní?"}, config=config)
print(result["answer"])

# Přímý SQL
result = app.invoke({"question": "SELECT COUNT(*) FROM customers;"}, config=config)
print(result["answer"])
```

---

## Routing logika

| Typ dotazu | Příklad | Trasa |
|------------|---------|-------|
| Obchodní KPI | "Jaký je celkový obrat?" | `sql` |
| Časový filtr | "Prodeje za posledních 7 dní" | `sql` |
| Přímý SQL | "SELECT COUNT(*) FROM orders;" | `sql_raw` |
| Obecné info | "Co je to LangGraph?" | `web` |

---

## Paměť konverzace

Agent používá `InMemorySaver` – paměť je aktivní po dobu běhu serveru. Každá konverzace je identifikována pomocí `thread_id`:

```python
# Stejný thread_id = agent si pamatuje kontext
config = {"configurable": {"thread_id": "konverzace-1"}}

# Nový thread_id = nová konverzace
config = {"configurable": {"thread_id": "konverzace-2"}}
```

---

## Závislosti

| Balíček | Účel |
|---------|------|
| `langgraph` | Graf agenta, řízení toku |
| `langchain` | Abstrakce nástrojů |
| `langchain-google-genai` | Gemini 2.5 Flash model |
| `langchain-tavily` | Tavily Search API |
| `python-dotenv` | Načítání API klíčů |
| `langgraph-cli` | LangGraph Studio |
