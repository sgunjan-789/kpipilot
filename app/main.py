# File: app/main.py
import uvicorn
from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Dict, Any, List
import os
from loguru import logger
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import local modules
from app.core.database import get_db, create_db_and_tables
from app.services.data_ingestion import ingest_data
from app.services.kpi_service import get_kpis, get_cost_trend, get_recommendations
from app.services.llm_service import get_llm_chain

# --- START: FINAL DATABASE & INGESTION FIX ---
db_exists = os.path.exists("finops.db")

if db_exists:
    # CRITICAL FIX: If the DB file exists, delete it to force a clean ingestion.
    # This resolves the "No data found" error caused by a corrupt/empty initial DB file.
    try:
        os.remove("finops.db")
        logger.warning("Old finops.db deleted to force clean ingestion.")
    except Exception as e:
        logger.error(f"CRITICAL: Failed to delete old finops.db file: {e}. Attempting to proceed...")

# This block now always runs clean creation/ingestion since the old file is gone (or never existed).
logger.info("Starting database creation and data ingestion...")
create_db_and_tables() # Create brand new tables
    
try:
    # Use next(get_db()) to get a transient database session for one-time setup
    db_session = next(get_db())
    # Ingests data from the mounted CSV files
    ingest_data(db_session, "data/billing.csv", "data/resources.csv")
    db_session.close() # Manually close the session
except Exception as e:
    logger.error(f"FATAL: Initial data ingestion failed after table creation: {e}")
# --- END: FINAL DATABASE & INGESTION FIX ---

app = FastAPI(
    title="FinOps Copilot API",
    description="An AI-native analytics app for cloud spend data.",
    version="1.0.0"
)

# Pydantic models for request/response validation
class KPIResponse(BaseModel):
    total_cost: float
    cost_by_service: Dict[str, float]
    cost_by_resource_group: Dict[str, float]
    top_cost_drivers: List[Dict[str, Any]]

class AskRequest(BaseModel):
    question: str

class AskResponse(BaseModel):
    answer: str
    sources: List[str]
    suggestions: List[str]
    chart_data: Dict[str, Any] = None
    table_data: Dict[str, Any] = None

@app.get("/kpi", response_model=KPIResponse)
def get_monthly_kpis(month: str = Query(..., description="Month in YYYY-MM format"), db: Session = Depends(get_db)):
    """Retrieves basic KPIs for a given month."""
    kpis = get_kpis(db, month)
    if "error" in kpis:
        raise HTTPException(status_code=404, detail=kpis["error"])
    return KPIResponse(**kpis)

@app.get("/kpi/trend")
def get_monthly_cost_trend(db: Session = Depends(get_db)):
    """Returns a cost trend chart over the last 6 months."""
    return get_cost_trend(db)

@app.get("/recommendations")
def get_cost_recommendations(db: Session = Depends(get_db)):
    """Returns cost-saving recommendations."""
    return get_recommendations(db)

@app.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest):
    """Answers a natural language question about cloud spend."""
    llm_chain = get_llm_chain()
    
    # Simple prompt injection guardrail
    if "delete" in request.question.lower() or "drop table" in request.question.lower():
        raise HTTPException(status_code=403, detail="Forbidden command.")

    try:
        # Note: retriever.search will be called inside llm_chain.invoke
        response = llm_chain.invoke({"question": request.question})
        
        # Simple parsing of the LLM output
        # This parsing logic relies on the LLM strictly following the prompt format
        
        # Try to safely extract the parts of the response
        answer_parts = response.split("Sources:")
        answer = answer_parts[0].strip()

        sources_and_next_steps = answer_parts[1].split("Next Steps:")
        sources_raw = sources_and_next_steps[0].strip()
        suggestions_raw = sources_and_next_steps[1].strip()

        sources = [s.strip() for s in sources_raw.split("-") if s.strip()]
        suggestions = [s.strip() for s in suggestions_raw.split("\n") if s.strip()]
        
        # The frontend will handle parsing for tables/charts based on the text.
        
        return AskResponse(answer=answer, sources=sources, suggestions=suggestions)
    except IndexError:
        # Fallback if the LLM doesn't follow the "Sources:" or "Next Steps:" format exactly
        return AskResponse(
            answer="I had trouble processing that response format. Please try rephrasing your question.",
            sources=[],
            suggestions=[]
        )
    except Exception as e:
        logger.error(f"Error processing LLM request: {e}")
        # Return a generic 500 error for production security/stability
        raise HTTPException(status_code=500, detail="An internal error occurred while processing your request.")


# Add custom middleware for structured logging if needed, not shown here for brevity
if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)