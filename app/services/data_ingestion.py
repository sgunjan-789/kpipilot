# File: app/services/data_ingestion.py
import pandas as pd
from sqlalchemy.orm import Session
from app.models.models import BillingData, ResourceData
from loguru import logger
import os

# Define expected column names (lowercase and striped of whitespace)
BILLING_COLUMNS = ['invoice_month', 'account_id', 'subscription', 'service', 'resource_group', 'resource_id', 'region', 'usage_qty', 'unit_cost', 'cost']
RESOURCE_COLUMNS = ['resource_id', 'owner', 'env', 'tags_json']

def quality_checks(df, table_name):
    """Perform quality checks on the dataframe."""
    logger.info(f"Running quality checks for {table_name} data...")
    if df.isnull().any().any():
        logger.warning(f"Warning: Found null values in {table_name} data.")
    
    # Check for negative cost (cost column is guaranteed to exist after cleaning step)
    if table_name == 'billing':
        if (df['cost'] < 0).any():
            logger.warning("Warning: Found negative costs in billing data.")
        duplicates = df[df.duplicated(subset=['invoice_month', 'resource_id', 'service'], keep=False)]
        if not duplicates.empty:
            logger.warning(f"Warning: Found {len(duplicates)} duplicate billing entries.")
    
    if table_name == 'resources':
        if df['resource_id'].duplicated().any():
            logger.error("Error: Found duplicate resource_id in resources data.")
            raise ValueError("Duplicate resource_id found.")

def ingest_data(db: Session, billing_file_path: str, resources_file_path: str):
    """
    Ingests data from CSV files into the database.
    Performs data quality checks before ingestion.
    """
    try:
        logger.info("Starting data ingestion process...")
        
        # --- CRITICAL FIX: Use OS path join and Clean/Force Columns ---
        
        # 1. Read and clean billing data
        billing_full_path = os.path.join("/app", billing_file_path)
        # FIX: Explicit encoding/separator. ADDED header=1 to skip the problematic first row.
        billing_df = pd.read_csv(billing_full_path, sep=',', encoding='utf-8', header=1)
        
        # Clean columns: remove leading/trailing whitespace, convert to lowercase
        billing_df.columns = billing_df.columns.str.strip().str.lower() 
        
        # FIX: Directly set column names if the count matches, fixing the KeyError
        if len(billing_df.columns) == len(BILLING_COLUMNS):
            billing_df.columns = BILLING_COLUMNS
        else:
             logger.error(f"Billing CSV column mismatch: Found {len(billing_df.columns)} columns, expected {len(BILLING_COLUMNS)}.")
             raise ValueError("Billing CSV column mismatch.")
            
        quality_checks(billing_df, 'billing')
        
        # 2. Read and clean resources data
        resources_full_path = os.path.join("/app", resources_file_path)
        # FIX: Explicit encoding/separator. ADDED header=1 to skip the problematic first row.
        resources_df = pd.read_csv(resources_full_path, sep=',', encoding='utf-8', header=1)
        
        # Clean columns: remove leading/trailing whitespace, convert to lowercase
        resources_df.columns = resources_df.columns.str.strip().str.lower()
        
        # FIX: Directly set column names if the count matches, fixing the KeyError
        if len(resources_df.columns) == len(RESOURCE_COLUMNS):
            resources_df.columns = RESOURCE_COLUMNS
        else:
             logger.error(f"Resource CSV column mismatch: Found {len(resources_df.columns)} columns, expected {len(RESOURCE_COLUMNS)}.")
             raise ValueError("Resource CSV column mismatch.")

        quality_checks(resources_df, 'resources')
        
        # --- End Cleaning ---

        # Load data into the database (The rest of the logic is fine)
        db.query(BillingData).delete()
        db.query(ResourceData).delete()
        db.commit()

        billing_records = billing_df.to_dict('records')
        resources_records = resources_df.to_dict('records')

        db.bulk_insert_mappings(BillingData, billing_records)
        db.bulk_insert_mappings(ResourceData, resources_records)
        db.commit()
        
        logger.success("Data ingestion successful!")
        return True

    except Exception as e:
        db.rollback()
        logger.error(f"Data ingestion failed: {e}")
        return False
