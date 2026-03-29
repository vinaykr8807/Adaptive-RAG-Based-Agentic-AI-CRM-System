from langchain_community.utilities import SQLDatabase
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
import os

# DB Path configuration
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "crm.sqlite")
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
    1. 'customers': Fields: Customer_ID, Full_Name, Phone, Email, City, State, GSTIN, Industry.
    2. 'sales' & 'deals': Deal tracking, revenue calculations, state-wise sales heatmaps in India.
    3. 'churn_analysis': High-value churn risk prediction and retention intelligence.
    
    [ADVANCED INTELLIGENCE DATA PIPELINES]:
    5. 'shopping_trends': Fields: customer_id, age, gender, item_purchased, category, purchase_amount_usd, season, review_rating. Use Case: Marketing Data Pipeline, trend visualization, finding out what seasons or demographics to target.
    6. 'amazon_mobiles': Fields: product_name, brand_name, price, rating, reviews. Use Case: Sales Intelligence, analyzing competitor pricing and phone features.
    7. 'flipkart_products': Fields: product_name, category, retail_price, brand. Use Case: E-Commerce competitive pricing intelligence.
    8. 'customer_sentiment': Fields: text, issue, sentiment, product_category. Use Case: Deeper Churn Analysis, mapping what product categories receive negative sentiment or issues in support tickets.
    """
    return db, query_tool, core_schema
