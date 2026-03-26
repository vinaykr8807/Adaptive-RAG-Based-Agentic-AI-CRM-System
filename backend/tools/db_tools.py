from langchain_community.utilities import SQLDatabase
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
import os

# DB Path configuration
DB_PATH = "/home/vinay/Downloads/archive/backend/data/crm.sqlite"
db_uri = f"sqlite:///{DB_PATH}"

# Connect SQL Toolkit
def get_db_toolkit():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Database not found at {DB_PATH}. Run initialization script first.")
    
    db = SQLDatabase.from_uri(db_uri)
    query_tool = QuerySQLDataBaseTool(db=db)
    
    # We provide meta-information to the agent about what each table contains, adapting to Indian context
    core_schema = """
    CRM Database Schema Context:
    1. 'customers': 
        - Fields: Customer_ID, Full_Name, Phone (Indian prefix), Email, City, State (Indian States), GSTIN (15-digit code), Industry, Segment, Annual_Revenue_INR_Lakhs, Credit_Score.
        - Use Case: Lookup Indian customer profiles, contact info, Segment, or GST status.
    2. 'sales': 
        - Fields: order_id, order_date, customer_id, product_id, category, sales, quantity, profit, city, state.
        - Use Case: Deal tracking, revenue calculations, state-wise sales heatmaps in India.
    3. 'churn_analysis':
        - Fields: customerid, gender, tenure, internetservice, contract, paymentmethod, monthlycharges, churn (Yes/No).
        - Use Case: High-value churn risk prediction and retention intelligence.
    4. 'marketing':
        - Fields: id, year_birth, education, income, kidhome, mntwines, response, complain.
        - Use Case: Demographics, campaign generation, segmentation based on INR income.
    """
    return db, query_tool, core_schema
