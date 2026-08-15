import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DATABASE_URL"] = "sqlite:///data/test_crm.db"
os.environ["CRM_API_TOKEN"] = "test-token"
from fastapi.testclient import TestClient
from app.crm_api import app
from app.seed import seed_database
import pytest
@pytest.fixture(autouse=True)
def clean_db():
    try: os.remove("data/test_crm.db")
    except FileNotFoundError: pass
    seed_database(); yield
    try: os.remove("data/test_crm.db")
    except FileNotFoundError: pass
@pytest.fixture
def client():
    with TestClient(app) as c: yield c
