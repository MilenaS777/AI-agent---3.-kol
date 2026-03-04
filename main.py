from graph import app
config = {"configurable": {"thread_id": "konverzace-1"}}

print(app.invoke({"question": "Jaký je celkový obrat?"}, config=config)["answer"])
print(app.invoke({"question": "A za posledních 7 dní?"}, config=config)["answer"])

print(app.invoke({"question": "Kolik je zákazníků?"})["answer"])

#print(app.invoke({"question": "Jaká je průměrná cena objednávky?"})["answer"])
#print(app.invoke({"question": "Co je to LangGraph?"})["answer"])

print(app.invoke({"question": "SELECT COUNT(*) FROM customers;"})["answer"])
