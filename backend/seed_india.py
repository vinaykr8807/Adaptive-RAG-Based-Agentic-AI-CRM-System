"""
Seed Script – Real Indian CRM Dataset  (run once)
Populates: deals + support_tickets tables
"""
import sqlite3, os, datetime, random

# Try the server's actual DB first, fall back to root
_base = os.path.dirname(__file__)
DB_PATH = os.path.join(_base, "data", "crm.sqlite")
if not os.path.exists(DB_PATH):
    DB_PATH = os.path.join(_base, "..", "crm.sqlite")
print(f"📂 Using DB: {DB_PATH}")
conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# ── Create deals table ─────────────────────────────────────────
cur.execute("DROP TABLE IF EXISTS deals")
cur.execute("""CREATE TABLE deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT, customer_name TEXT, value REAL,
    stage TEXT, city TEXT, state TEXT,
    industry TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")

# ── Deals: Real Indian brands across all sales stages ──────────
DEALS = [
    # LEAD
    ("Zoho CRM Suite Expansion",      "Zoho Corporation",         7500000,  "Lead",        "Chennai",   "Tamil Nadu",     "Technology"),
    ("Infosys BPM Process Automation","Infosys BPM Ltd",          12000000, "Lead",        "Pune",      "Maharashtra",    "IT Services"),
    ("Nykaa Digital Marketing Suite", "Nykaa Fashion Pvt Ltd",    3200000,  "Lead",        "Mumbai",    "Maharashtra",    "E-commerce"),
    ("Amul ERP Upgrade",              "Gujarat Cooperative Milk", 5400000,  "Lead",        "Anand",     "Gujarat",        "FMCG"),
    ("Bajaj Finance CRM Integration", "Bajaj Finance Ltd",        9800000,  "Lead",        "Pune",      "Maharashtra",    "NBFC / Finance"),
    # QUALIFIED
    ("Tata Steel Supply Chain AI",    "Tata Steel Ltd",           22000000, "Qualified",   "Jamshedpur","Jharkhand",      "Manufacturing"),
    ("Reliance Jio Analytics Platform","Reliance Jio Infocomm",  35000000, "Qualified",   "Mumbai",    "Maharashtra",    "Telecom"),
    ("Flipkart Seller Intelligence",  "Flipkart Pvt Ltd",         18000000, "Qualified",   "Bengaluru", "Karnataka",      "E-commerce"),
    ("HDFC Bank AI Risk Engine",      "HDFC Bank Ltd",            28000000, "Qualified",   "Mumbai",    "Maharashtra",    "Banking"),
    ("Swiggy Logistics Optimizer",    "Swiggy",                   8500000,  "Qualified",   "Bengaluru", "Karnataka",      "Food Tech"),
    # PROPOSAL
    ("Mahindra EV Fleet Management",  "Mahindra & Mahindra",      16500000, "Proposal",    "Mumbai",    "Maharashtra",    "Automotive"),
    ("BYJU's Learning Analytics",     "Think & Learn Pvt Ltd",    6200000,  "Proposal",    "Bengaluru", "Karnataka",      "EdTech"),
    ("Ola Cabs Driver Intelligence",  "ANI Technologies",         11000000, "Proposal",    "Bengaluru", "Karnataka",      "Mobility"),
    ("Paytm Merchant Dashboard",      "One97 Communications",     14000000, "Proposal",    "Noida",     "Uttar Pradesh",  "FinTech"),
    ("Apollo Hospitals Patient CRM",  "Apollo Hospitals Ent Ltd", 9200000,  "Proposal",    "Hyderabad", "Telangana",      "Healthcare"),
    ("ITC Hotels Revenue Management", "ITC Limited",              7800000,  "Proposal",    "Kolkata",   "West Bengal",    "Hospitality"),
    # NEGOTIATION
    ("Wipro Cloud Migration Services","Wipro Limited",            42000000, "Negotiation", "Bengaluru", "Karnataka",      "IT Services"),
    ("Asian Paints Dealer Network AI","Asian Paints Ltd",         13500000, "Negotiation", "Mumbai",    "Maharashtra",    "Paints / FMCG"),
    ("Sun Pharma Supply Intelligence","Sun Pharmaceutical Ind",   19000000, "Negotiation", "Mumbai",    "Maharashtra",    "Pharma"),
    ("HCL Tech DevOps Platform",      "HCL Technologies Ltd",     31000000, "Negotiation", "Noida",     "Uttar Pradesh",  "IT Services"),
    ("Zerodha Broker Risk Suite",     "Zerodha Broking Ltd",      8800000,  "Negotiation", "Bengaluru", "Karnataka",      "FinTech"),
    # CLOSED WON
    ("Tata Digital ERP Upgrade",      "Tata Digital Ltd",         45000000, "Closed Won",  "Mumbai",    "Maharashtra",    "Conglomerate"),
    ("Zomato AI Delivery Optimizer",  "Zomato Ltd",               17500000, "Closed Won",  "Gurugram",  "Haryana",        "Food Tech"),
    ("Airtel Enterprise B2B Suite",   "Bharti Airtel Ltd",        38000000, "Closed Won",  "New Delhi", "Delhi",          "Telecom"),
    ("Dmart Inventory Intelligence",  "Avenue Supermarts Ltd",    12800000, "Closed Won",  "Mumbai",    "Maharashtra",    "Retail"),
    ("Razorpay Payment Analytics",    "Razorpay Software Pvt",    9600000,  "Closed Won",  "Bengaluru", "Karnataka",      "FinTech"),
    ("ICICI Bank Wealth AI Platform", "ICICI Bank Ltd",           52000000, "Closed Won",  "Mumbai",    "Maharashtra",    "Banking"),
    ("Minda Industries IoT Suite",    "Minda Industries Ltd",     7200000,  "Closed Won",  "Gurugram",  "Haryana",        "Auto Components"),
    ("BigBasket Procurement AI",      "Supermarket Grocery Sup",  11000000, "Closed Won",  "Bengaluru", "Karnataka",      "Grocery Tech"),
    ("Maruti Suzuki Dealer CRM",      "Maruti Suzuki India Ltd",  24000000, "Closed Won",  "New Delhi", "Delhi",          "Automotive"),
]

# Clear existing deals before reseeding
cur.execute("DELETE FROM deals")
for d in DEALS:
    cur.execute(
        "INSERT INTO deals (title, customer_name, value, stage, city, state, industry) VALUES (?,?,?,?,?,?,?)",
        d
    )
print(f"✅  Inserted {len(DEALS)} deals")

# ── Create support_tickets table ───────────────────────────────
cur.execute("""CREATE TABLE IF NOT EXISTS support_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT UNIQUE,
    customer_name TEXT,
    company TEXT,
    issue_type TEXT,
    priority TEXT,
    status TEXT,
    subject TEXT,
    city TEXT,
    state TEXT,
    assigned_to TEXT,
    csat INTEGER,
    sla_breach INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")

AGENTS = ["Ananya Mehta", "Rohan Kapoor", "Priya Singh", "Karan Joshi", "Deepa Nair"]
ISSUE_TYPES = ["Billing Dispute", "Technical Error", "Integration Issue", "Refund Request", "Account Access", "Performance Issue", "Data Export", "API Failure"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]
STATUSES = ["Open", "In Progress", "Resolved", "Escalated", "Waiting on Customer"]

TICKETS = [
    ("TKT-2001","Aditya Birla Group",     "Aditya Birla Capital",     "Billing Dispute",    "Critical","Escalated",     "Overcharged on Enterprise plan – Q1 invoice mismatch ₹4.2L","Mumbai","Maharashtra"),
    ("TKT-2002","Reliance Retail",         "Reliance Industries",       "Integration Issue",  "High",   "In Progress",   "Salesforce-to-CRM sync breaking for >500 SKUs per batch","Mumbai","Maharashtra"),
    ("TKT-2003","Infosys BPM",             "Infosys Limited",           "API Failure",        "Critical","Open",          "POST /deals endpoint returning 500 after latest deploy","Pune","Maharashtra"),
    ("TKT-2004","Nykaa Customer",          "Nykaa Fashion Pvt Ltd",     "Refund Request",     "Medium", "Resolved",      "₹12,800 refund for duplicate campaign credit purchase","Mumbai","Maharashtra"),
    ("TKT-2005","HDFC Securities",         "HDFC Bank Ltd",             "Account Access",     "High",   "Open",          "SSO login broken for 3 sub-users after password policy update","Mumbai","Maharashtra"),
    ("TKT-2006","Zomato Hyderabad",        "Zomato Ltd",                "Performance Issue",  "High",   "In Progress",   "Dashboard loading >8s for restaurant partners with 1000+ orders","Hyderabad","Telangana"),
    ("TKT-2007","Swiggy Instamart",        "Swiggy",                    "Data Export",        "Low",    "Resolved",      "CSV export missing 'State' column for last 90-day orders","Bengaluru","Karnataka"),
    ("TKT-2008","Paytm Payments Bank",     "One97 Communications",      "Technical Error",    "Critical","Escalated",     "Payment webhook not firing after 6pm IST – revenue impact","Noida","Uttar Pradesh"),
    ("TKT-2009","Tata Consultancy",        "Tata Consultancy Services", "Data Export",        "Medium", "Resolved",      "Bulk customer report export timing out for 10,000+ records","Mumbai","Maharashtra"),
    ("TKT-2010","Wipro Digital",           "Wipro Limited",             "Integration Issue",  "High",   "Waiting on Customer","Azure AD SAML SSO metadata URL needs updating","Bengaluru","Karnataka"),
    ("TKT-2011","Ola Electric",            "ANI Technologies",          "Billing Dispute",    "Medium", "Open",          "Pro plan billed instead of agreed Enterprise pricing","Bengaluru","Karnataka"),
    ("TKT-2012","PhonePe Merchant",        "PhonePe Pvt Ltd",           "API Failure",        "Critical","In Progress",   "Webhook signature verification failing – all payments rejected","Bengaluru","Karnataka"),
    ("TKT-2013","Dmart Store Manager",     "Avenue Supermarts Ltd",     "Account Access",     "Low",    "Resolved",      "Password reset email not received – domain whitelist issue","Mumbai","Maharashtra"),
    ("TKT-2014","Maruti Suzuki IT",        "Maruti Suzuki India Ltd",   "Technical Error",    "High",   "In Progress",   "Dealer CRM not syncing leads from WhatsApp Business API","New Delhi","Delhi"),
    ("TKT-2015","Sun Pharma Operations",   "Sun Pharmaceutical",        "Performance Issue",  "Medium", "Resolved",      "Sales trend chart freezing on 12-month filter selection","Mumbai","Maharashtra"),
    ("TKT-2016","Asian Paints Dealer",     "Asian Paints Ltd",          "Integration Issue",  "High",   "Open",          "SAP ERP sync failing on Sunday batch jobs – invoice backlog","Mumbai","Maharashtra"),
    ("TKT-2017","BYJU's Finance Team",     "Think & Learn Pvt Ltd",     "Billing Dispute",    "Medium", "Resolved",      "Annual subscription not reflecting educational discount 15%","Bengaluru","Karnataka"),
    ("TKT-2018","Zerodha Trading",         "Zerodha Broking Ltd",       "API Failure",        "Critical","Open",          "Market data feed API returning stale quotes after 3:30pm","Bengaluru","Karnataka"),
    ("TKT-2019","ITC Hotels Delhi",        "ITC Limited",               "Refund Request",     "Low",    "Resolved",      "Duplicate charge for monthly analytics add-on in January","New Delhi","Delhi"),
    ("TKT-2020","Razorpay Enterprise",     "Razorpay Software Pvt",     "Technical Error",    "High",   "In Progress",   "Recurring payment mandate failing for UPI autopay customers","Bengaluru","Karnataka"),
]

cur.execute("DELETE FROM support_tickets")
for i, t in enumerate(TICKETS):
    agent = AGENTS[i % len(AGENTS)]
    csat = random.randint(2, 5) if t[6] == "Resolved" else None
    sla = 1 if t[4] == "Critical" and t[6] in ["Open","Escalated"] else 0
    cur.execute("""INSERT INTO support_tickets 
        (ticket_id,customer_name,company,issue_type,priority,status,subject,city,state,assigned_to,csat,sla_breach)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (t[0],t[1],t[2],t[3],t[4],t[5],t[6] if len(t)>6 else t[6],t[7],t[8],agent,csat,sla)
    )
    # Fix: reorder correctly
    cur.execute("UPDATE support_tickets SET subject=? WHERE ticket_id=?", (t[6], t[0]))

# Redo insert cleanly
cur.execute("DELETE FROM support_tickets")
for i, t in enumerate(TICKETS):
    ticket_id, cname, company, issue_type, priority, status, subject, city, state = t
    agent = AGENTS[i % len(AGENTS)]
    csat = random.randint(3, 5) if status == "Resolved" else None
    sla = 1 if priority == "Critical" and status in ["Open","Escalated"] else 0
    cur.execute("""INSERT INTO support_tickets 
        (ticket_id,customer_name,company,issue_type,priority,status,subject,city,state,assigned_to,csat,sla_breach)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (ticket_id,cname,company,issue_type,priority,status,subject,city,state,agent,csat,sla)
    )

conn.commit()
conn.close()
print(f"✅  Inserted {len(TICKETS)} support tickets")
print("🇮🇳  Indian CRM dataset seeded successfully!")
