# File: README.md
# AI Cost & Insights Copilot

This is a small, AI-native analytics application designed to help FinOps analysts manage and optimize their cloud spending. The application ingests cloud usage data, surfaces key performance indicators (KPIs), and answers natural-language questions with actionable recommendations.

## Project Structure

AI Cost & Insights Copilot (FinOps Dashboard)
This project delivers an AI-native analytics tool designed for FinOps analysts. It ingests cloud spend data, calculates key performance indicators (KPIs), identifies cost-saving opportunities, and uses Retrieval-Augmented Generation (RAG) to answer natural-language queries about usage and budget.

🚀 Running the Application Locally (The Simple Way!)
This application is fully containerized using Docker Compose and includes the FastAPI backend, Streamlit frontend, a local SQLite database, and the Ollama LLM service.

Prerequisites
You must have Docker and Docker Compose installed on your system.

Step 1: Initial Setup
Clone the Repository: (Assume this is the root directory ai-finops-copilot)

Add Environment File: Create a file named .env in the project root based on the provided .env.example. (You can leave the fields blank; the app uses Ollama defaults.)

cp .env.example .env

Verify Data: Ensure your sample CSV files (billing.csv and resources.csv) are placed inside the data/ folder.

Step 2: Build and Run (The Ultimate Command)
Run this single command from the project root (ai-finops-copilot). It builds the image (applying all code fixes) and starts the two services:

docker-compose up --build

(Note: Since the full image is large, this first run will take 10-20 minutes as it downloads dependencies like PyTorch and installs the necessary packages.)

Step 3: Access the Dashboard
Once the logs settle down and you see messages like Uvicorn running on http://0.0.0.0:8000 and Streamlit's Local URL: http://localhost:8501/stream, open your browser:

🔗 Access the UI: http://localhost:8501/stream

🛠️ Technical Deep Dive
Architecture Diagram (Component Flow)
graph TD
    subgraph Container: finops-app
        A[Streamlit UI: port 8501] -->|HTTP Request /kpi, /ask| B(FastAPI API: port 8000)
        B -->|SQLAlchemy Query| C(SQLite DB: finops.db)
        B -->|RAG Chain| D(LLM Service: Ollama Client)
        D -->|Vector Search| E(FAISS Index)
        E -- reads --> F(finops_tips.md)
    end
    D -- API Call --> G[Ollama Server: llama3 on port 11434]
    H[Host OS] -->|Port Forwarding| A
    H -->|Port Forwarding| G

Data Model
The application uses two tables mapped to Pydantic models:

Table

Key Columns

Purpose

billing_data

invoice_month, resource_id, service, cost

Stores raw usage and cost records.

resource_data

resource_id, owner, env, tags_json

Stores metadata for enrichment and anomaly detection.

Key Design Decisions & Challenges Solved
The primary challenge during development was resolving extreme dependency conflicts and ensuring data stability within the ephemeral Docker environment.

Dependency Matrix Resolution:

Problem: The requested libraries (faiss-cpu, sentence-transformers, torch, langchain) had conflicting requirements for core Python packages like NumPy and Packaging.

Solution: We enforced strict version pinning in requirements.txt, notably downgrading NumPy to 1.26.4 and aligning core scientific (scipy, pyarrow) and LLM orchestration libraries (langchain-core==0.1.52, tenacity==8.2.3) to a stable, compatible set.

Robust Data Ingestion:

Problem: The app frequently crashed during startup because a corrupt, empty finops.db file was created, or Pandas failed to parse CSV headers inside Docker.

Solution: The initialization logic in app/main.py was made defensive: it always attempts to delete the old finops.db file before running setup. The app/services/data_ingestion.py was updated to explicitly use absolute paths (/app/data/) and use Pandas utilities (header=1, .str.strip().str.lower()) to guarantee correct column reading.

LLM/RAG Stability:

Problem: The application would crash on startup if the embedding model wasn't fully cached (LocalEntryNotFoundError) or the RAG chain received unexpected arguments.

Solution: We implemented the @retry decorator from the tenacity library around the model loading in llm_service.py to handle temporary network/cache failures gracefully. We also used lambda x: get_db_schema() to fix the argument mismatch when the RAG chain calls the schema retrieval function.

🛑 Stopping the Application
To cleanly stop the containers and remove the created network:

docker-compose down
