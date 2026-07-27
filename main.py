

from pathlib import Path
import os
from dotenv import load_dotenv
load_dotenv(Path("/workspaces/homeworkdlt/.env"))
import logfire
from ingest import load_faq_data,build_index

from agent import SearchDeps

LOGFIRE_TOKEN=os.getenv("LOGFIRE_TOKEN"),
OPENAI_API_KEY=os.getenv("OPENAI_API_KEY"),
logfire.configure()
logfire.instrument_pydantic_ai()

# Importer ton agent depuis le fichier agent.py
from agent import faq_agent # (ou le nom exact de ton agent dans agent.py)

def main():
    # 3. Charger les documents et construire l'index
    documents = load_faq_data()
    index = build_index(documents)
    
    # 4. Créer les dépendances avec cet index
    deps = SearchDeps(index=index)
    
    # 5. Poser la question et lancer l'agent
    question = "can i join the course ?"
    result = faq_agent.run_sync(question, deps=deps)
    print(result)
if __name__ == "__main__":
    main()

    