import pandas as pd
import sqlite3
import os

# Define the paths (assuming the datasets are in the root archive/ folder)
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

file_paths = {
    "amazon_mobiles": os.path.join(base_dir, "Amazon_Unlocked_Mobile.csv"),
    "shopping_trends": os.path.join(base_dir, "shopping_trends.csv"),
    "customer_sentiment": os.path.join(base_dir, "Customer Support or Sentiment Dataset.csv"),
    "flipkart_products": os.path.join(base_dir, "Flipkart Products.csv")
}

# Connect to the SQLite Database (crm.sqlite)
db_path = os.path.join(base_dir, 'backend', 'data', 'crm.sqlite')
if not os.path.exists(os.path.dirname(db_path)):
    db_path = os.path.join(base_dir, 'crm.sqlite')

print(f"🔗 Connecting to database: {db_path}")
conn = sqlite3.connect(db_path)

def import_csv_to_sql(table_name, file_path, row_limit=None):
    if not os.path.exists(file_path):
        print(f"⚠️ Skipping {table_name}: CSV not found at {file_path}")
        return

    print(f"⏳ Processing {table_name}...")
    try:
        # For the Sentiment Support dataset, it usually doesn't have headers
        if table_name == "customer_sentiment":
            df = pd.read_csv(file_path, encoding='latin1', header=None, nrows=row_limit)
            df.columns = ["sentiment_score", "id", "date", "query", "user", "text"]
        else:
            df = pd.read_csv(file_path, encoding='latin1', nrows=row_limit)
            # Clean up column names for easier SQL querying
            df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_').str.replace('(', '').str.replace(')', '')
        
        # Drop completely empty rows
        df = df.dropna(how='all')
        
        # Write directly to SQLite (using replace to drop old table and recreate)
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        print(f"✅ Successfully loaded {len(df)} rows into table '{table_name}'.")
    except Exception as e:
        print(f"❌ Error loading {table_name}: {e}")

# 1. Shopping Trends (Good for Marketing Dashboards)
# Load all rows (it is relatively small)
import_csv_to_sql("shopping_trends", file_paths["shopping_trends"])

# 2. Flipkart Products (Good for E-commerce Dashboards / Pricing charts)
# Load all rows 
import_csv_to_sql("flipkart_products", file_paths["flipkart_products"])

# 3. Amazon Unlocked Mobiles (Good for Sales Analysis)
# Limiting to 50k to prevent database bloat, but you can remove row_limit
import_csv_to_sql("amazon_mobiles", file_paths["amazon_mobiles"], row_limit=50000)

# 4. Customer Support Sentiment (Good for Churn and Support Analytics)
import_csv_to_sql("customer_sentiment", file_paths["customer_sentiment"], row_limit=50000)

# Create some extremely useful Views for the Dashboards
print("⚙️ Creating structured SQL views for frontend aggregations...")
cursor = conn.cursor()

try:
    cursor.execute("DROP VIEW IF EXISTS view_shopping_trends_summary")
    cursor.execute("""
        CREATE VIEW view_shopping_trends_summary AS 
        SELECT category, season, COUNT(*) as total_purchases, AVG(review_rating) as avg_rating 
        FROM shopping_trends 
        GROUP BY category, season
    """)
    print("✅ Created view: view_shopping_trends_summary")
except Exception as e:
    print(f"Could not create view: {e}")

conn.commit()
conn.close()

print("\n🎉 Bulk SQL Import Complete! Your Kaggle datasets are now fully queryable in SQLite for frontend charts!")
