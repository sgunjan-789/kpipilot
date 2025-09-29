# File: app/models/models.py
# NOTE: Removed 'create_engine' import as it is defined in database.py
from sqlalchemy import Column, Integer, String, Float, JSON
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class BillingData(Base):
    __tablename__ = "billing_data"

    id = Column(Integer, primary_key=True, index=True)
    invoice_month = Column(String)
    account_id = Column(String)
    subscription = Column(String)
    service = Column(String)
    resource_group = Column(String)
    resource_id = Column(String, index=True)
    region = Column(String)
    usage_qty = Column(Float)
    unit_cost = Column(Float)
    cost = Column(Float)

class ResourceData(Base):
    __tablename__ = "resource_data"

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(String, unique=True, index=True)
    owner = Column(String)
    env = Column(String)
    tags_json = Column(JSON)
# Removed: def create_db_and_tables(). This function has been moved to app/core/database.py