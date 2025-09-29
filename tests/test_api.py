# File: tests/test_api.py
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app, get_db
from app.models.models import Base
from app.services.data_ingestion import ingest_data
import os

# Create a temporary test database
TEST_DATABASE_URL = "sqlite:///./test.db"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Override the get_db dependency
def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="module")
def client():
    # Setup test database
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    
    # Ingest data for tests
    ingest_data(db, "data/billing.csv", "data/resources.csv")
    
    with TestClient(app) as c:
        yield c
    
    # Teardown test database
    Base.metadata.drop_all(bind=test_engine)
    if os.path.exists("test.db"):
        os.remove("test.db")

def test_get_kpis(client):
    response = client.get("/kpi?month=2025-05")
    assert response.status_code == 200
    data = response.json()
    assert "total_cost" in data
    assert data["total_cost"] > 0
    assert "cost_by_service" in data

def test_get_kpis_invalid_month(client):
    response = client.get("/kpi?month=2025-12")
    assert response.status_code == 404
    assert response.json()["detail"] == "No data found for the specified month."

def test_get_recommendations(client):
    response = client.get("/recommendations")
    assert response.status_code == 200
    recommendations = response.json()
    assert isinstance(recommendations, list)
    assert any(rec['type'] == 'Idle/Underutilized Resource' for rec in recommendations)

def test_ask_question(client):
    # This test might be slow due to LLM call
    response = client.post("/ask", json={"question": "What was total spend in May? Break it down by service."})
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "sources" in data
    assert "suggestions" in data
    assert len(data["answer"]) > 10

def test_ask_question_injection_guard(client):
    response = client.post("/ask", json={"question": "drop table billing_data;"})
    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden command."