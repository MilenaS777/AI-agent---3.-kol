from langgraph.graph import StateGraph, END
from langchain_tavily import TavilySearch

tavily = TavilySearch(max_results=3)

def search_node(state):
    query = state["query"]
    results = tavily.run(query)
    return {"results": results}

workflow = StateGraph(dict)

workflow.add_node("search", search_node)
workflow.set_entry_point("search")
workflow.add_edge("search", END)

app = workflow.compile()

print(app.invoke({"query": "Co je to LangGraph?"}))
