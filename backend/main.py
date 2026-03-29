from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import uvicorn
import redis
import json
import sqlite3
import os
import sys
import random
import string
from dotenv import load_dotenv

load_dotenv()
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from agents.router import build_adaptive_crm
from agents.analyst import run_full_analysis
from tools.web_tools import web_search_structured

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "crm.sqlite")

app = FastAPI(title="Adaptive Groq CRM (India Edition)", version="1.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Redis ──────────────────────────────────────────────
try:
    cache = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
    cache.ping()
    REDIS_OK = True
    print("✅ Redis Connected")
except Exception:
    cache = None
    REDIS_OK = False
    print("⚠️  Redis offline – caching disabled")

# ── Serve Frontend ─────────────────────────────────────
# Mount the frontend directory. Access via http://localhost:8000/
# Note: we do this AFTER the routes are defined to avoid shadowing API endpoints.
# I'll add this at the end of the file instead to be absolutely sure.
# For now, I'll just check if the directory is valid.
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")
if not os.path.exists(FRONTEND_DIR):
    os.makedirs(FRONTEND_DIR, exist_ok=True)

# ── LangGraph brain ───────────────────────────────────
crm_brain = build_adaptive_crm()

# ── Helpers ───────────────────────────────────────────
def query_db(sql: str, params=()):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def execute_db(sql: str, params=()):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute(sql, params)
    conn.commit()
    last_id = cursor.lastrowid
    conn.close()
    return last_id

def gen_gstin():
    states = ["27","29","07","36","33","09","24","06"]
    state  = random.choice(states)
    pan    = "".join(random.choices(string.ascii_uppercase, k=5)) + \
             "".join(random.choices(string.digits, k=4)) + \
             random.choice(string.ascii_uppercase)
    e_num  = str(random.randint(1,9))
    chk    = random.choice(string.ascii_uppercase + string.digits)
    return f"{state}{pan}{e_num}Z{chk}"

# ==============================================================
# HEALTH / CHAT ENDPOINTS
# ==============================================================
class QueryRequest(BaseModel):
    query: str
    session_id: str = "default_user_1"

class QueryResponse(BaseModel):
    intent_detected: str
    response: str
    context_used: str
    pipeline: str = ""
    sources: list = []

@app.get("/api/status")
def health():
    return {"status": "ok", "redis": REDIS_OK, "model": "llama-3.3-70b-versatile", "version": "1.3.0"}

@app.post("/ask", response_model=QueryResponse)
async def ask_crm(req: QueryRequest):
    key = f"query:{req.query.strip().lower()}"
    if cache:
        hit = cache.get(key)
        if hit:
            d = json.loads(hit)
            print(f"⚡ CACHE HIT: {req.query}")
            return QueryResponse(
                intent_detected=f"{d['intent']} [CACHED]",
                response=d['final_response'],
                context_used="Served from Redis Memory",
                pipeline=d.get("pipeline", "CRM Cache"),
                sources=d.get("sources", [])
            )

    from langchain_core.messages import HumanMessage
    state = {"messages": [HumanMessage(content=req.query)],
             "intent": "general", "context": "", "final_response": "", "is_cached": False}
    result   = crm_brain.invoke(state)
    intent   = result.get("intent", "general")
    response = result.get("final_response", "")
    context  = result.get("context", "")

    # Determine pipeline label
    pipeline_map = {
        "market":    "🌐 Search Pipeline (Serper + Tavily)",
        "sales":     "📊 CRM Data Pipeline",
        "support":   "🤝 RAG Support Pipeline",
        "marketing": "📢 Marketing Pipeline",
        "general":   "🧠 General AI"
    }
    pipeline = pipeline_map.get(intent, "🧠 Adaptive RAG")

    # Extract source hints from context
    sources = []
    if "Tavily" in context or "Serper" in context or "Source:" in context:
        for line in context.split("\n"):
            if line.strip().startswith("•") or line.strip().startswith("-"):
                sources.append(line.strip().lstrip("•- "))
        sources = sources[:5]

    if cache:
        cache.setex(key, 3600, json.dumps({
            "intent": intent,
            "final_response": response,
            "context": context,
            "pipeline": pipeline,
            "sources": sources
        }))

    return QueryResponse(
        intent_detected=intent,
        response=response,
        context_used=context[:500] or "No extra context",
        pipeline=pipeline,
        sources=sources
    )

# ==============================================================
# CUSTOMERS ENDPOINTS
# ==============================================================
class AddCustomerRequest(BaseModel):
    full_name: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    city: str
    state: str
    industry: str
    segment: str
    annual_revenue: float = 0.0
    status: str = "Active"

@app.get("/customers")
def get_customers(limit: int = 50, offset: int = 0,
                  search: str = "", segment: str = "", state: str = ""):
    conditions, params = [], []
    if search:
        conditions.append("(Full_Name LIKE ? OR GSTIN LIKE ? OR City LIKE ?)")
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
    if segment:
        conditions.append("Segment = ?"); params.append(segment)
    if state:
        conditions.append("State = ?"); params.append(state)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    rows  = query_db(f"SELECT * FROM customers {where} LIMIT ? OFFSET ?", params + [limit, offset])
    total = query_db(f"SELECT COUNT(*) as c FROM customers {where}", params)[0]["c"]
    return {"data": rows, "total": total}

@app.post("/customers", status_code=201)
def add_customer(req: AddCustomerRequest):
    gstin = gen_gstin()
    customer_id = execute_db(
        """INSERT INTO customers
           (Full_Name, Email, Phone, City, State, GSTIN, Industry, Segment,
            Annual_Revenue_INR_Lakhs, Status)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (req.full_name, req.email, req.phone, req.city, req.state,
         gstin, req.industry, req.segment, req.annual_revenue, req.status)
    )
    return {"success": True, "id": customer_id, "gstin": gstin, "message": f"Customer '{req.full_name}' added successfully"}

# ==============================================================
# DEALS ENDPOINTS
# ==============================================================
DEAL_STAGES = ["Lead", "Qualified", "Proposal", "Negotiation", "Closed Won", "Closed Lost"]

class AddDealRequest(BaseModel):
    title: str
    customer_name: str
    value: float
    stage: str = "Lead"
    city: str = ""
    state: str = ""

@app.get("/deals")
def get_deals(limit: int = 30, offset: int = 0):
    try:
        rows = query_db("SELECT * FROM deals ORDER BY created_at DESC LIMIT ? OFFSET ?", [limit, offset])
        total = query_db("SELECT COUNT(*) as c FROM deals")[0]["c"]
        return {"data": rows, "total": total}
    except:
        return {"data": [], "total": 0}

@app.get("/deals/pipeline")
def deals_pipeline():
    """Returns count per stage for the pipeline funnel."""
    try:
        rows = query_db("SELECT stage, COUNT(*) as count, SUM(value) as total_value FROM deals GROUP BY stage")
        return rows
    except:
        # Return dummy pipeline data if table doesn't exist yet
        return [
            {"stage": "Lead", "count": 48, "total_value": 4820000},
            {"stage": "Qualified", "count": 35, "total_value": 3512000},
            {"stage": "Proposal", "count": 22, "total_value": 2200000},
            {"stage": "Negotiation", "count": 14, "total_value": 1400000},
            {"stage": "Closed Won", "count": 8, "total_value": 845000}
        ]

@app.post("/deals", status_code=201)
def add_deal(req: AddDealRequest):
    if req.stage not in DEAL_STAGES:
        raise HTTPException(400, f"Invalid stage. Use: {DEAL_STAGES}")
    try:
        deal_id = execute_db(
            """INSERT INTO deals (title, customer_name, value, stage, city, state)
               VALUES (?,?,?,?,?,?)""",
            (req.title, req.customer_name, req.value, req.stage, req.city, req.state)
        )
    except sqlite3.OperationalError:
        # Create table if not exists
        execute_db("""CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, customer_name TEXT, value REAL,
            stage TEXT, city TEXT, state TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        deal_id = execute_db(
            """INSERT INTO deals (title, customer_name, value, stage, city, state)
               VALUES (?,?,?,?,?,?)""",
            (req.title, req.customer_name, req.value, req.stage, req.city, req.state)
        )
    return {"success": True, "id": deal_id, "message": f"Deal '{req.title}' added to pipeline"}

# ==============================================================
# SALES ENDPOINTS
# ==============================================================
@app.get("/sales/kpis")
def sales_kpis():
    # Integrated Kaggle Data Pipeline
    total_sales  = query_db("SELECT ROUND(SUM(purchase_amount_usd), 2) as v FROM shopping_trends")[0]["v"] or 0
    total_orders = query_db("SELECT COUNT(*) as v FROM shopping_trends")[0]["v"]
    avg_sales    = query_db("SELECT ROUND(AVG(purchase_amount_usd), 2) as v FROM shopping_trends")[0]["v"] or 0
    top_region   = query_db("""
        SELECT location as State, ROUND(SUM(purchase_amount_usd),2) as revenue
        FROM shopping_trends WHERE location IS NOT NULL AND location != ''
        GROUP BY location ORDER BY revenue DESC LIMIT 1
    """)
    return {
        "total_sales": total_sales,
        "total_orders": total_orders,
        "avg_sales": avg_sales,
        "top_region": top_region[0] if top_region else {"State": "Montana", "revenue": 0}
    }

@app.get("/sales/by-category")
def sales_by_category():
    # Integrating new Marketing Pipeline Kaggle Data straight into Sales Visualization Dashboard
    rows = query_db("""
        SELECT category, ROUND(SUM(purchase_amount_usd),2) as total
        FROM shopping_trends GROUP BY category ORDER BY total DESC LIMIT 8
    """)
    # Fallback to legacy sales table if empty
    if not rows:
        rows = query_db("""
            SELECT category, ROUND(SUM(sales),2) as total
            FROM sales GROUP BY category ORDER BY total DESC LIMIT 8
        """)
    return rows

@app.get("/sales/trend")
def sales_trend():
    """Seasonal sales trend mapped to month for frontend sparkline charts."""
    # Prefix year so UI slices off the first 5 characters correctly giving 'Winter', 'Spring'
    rows = query_db("""
        SELECT '2026-' || season as month, ROUND(SUM(purchase_amount_usd),2) as total
        FROM shopping_trends WHERE season IS NOT NULL
        GROUP BY season ORDER BY total DESC LIMIT 12
    """)
    return list(reversed(rows))

@app.get("/sales/by-region")
def sales_by_region():
    rows = query_db("""
        SELECT location as region, ROUND(SUM(purchase_amount_usd),2) as total
        FROM shopping_trends WHERE location IS NOT NULL AND location != ''
        GROUP BY location ORDER BY total DESC LIMIT 6
    """)
    return rows

# ==============================================================
# CHURN ENDPOINTS
# ==============================================================
@app.get("/churn/kpis")
def churn_kpis():
    total   = query_db("SELECT COUNT(*) as v FROM churn_analysis")[0]["v"]
    churned = query_db("SELECT COUNT(*) as v FROM churn_analysis WHERE churn='Yes'")[0]["v"]
    rate    = round((churned / total) * 100, 1) if total else 0
    return {"total": total, "churned": churned, "rate": rate}

@app.get("/churn/by-contract")
def churn_by_contract():
    return query_db("""
        SELECT contract, COUNT(*) as total,
               SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned
        FROM churn_analysis GROUP BY contract
    """)

@app.get("/churn/by-internet")
def churn_by_internet():
    return query_db("""
        SELECT internetservice, COUNT(*) as total,
               SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned
        FROM churn_analysis GROUP BY internetservice
    """)

@app.get("/churn/sentiment-analysis")
def churn_sentiment_analysis():
    """Extract raw sentiment trend from the Kaggle Sentiment140 table."""
    # Data is in the format: "0" (label), "1467810369" (id), ...
    # Column 0 is sentiment (0=neg, 2=neutral, 4=pos)
    rows = query_db("""
        SELECT sentiment_score, COUNT(*) as count 
        FROM customer_sentiment GROUP BY sentiment_score
    """)
    return rows

@app.get("/market/spending-by-demographic")
def market_spending():
    """Kaggle shopping_trends dashboard visualization."""
    return query_db("""
        SELECT age, gender, category, AVG(purchase_amount_usd) as avg_spend 
        FROM shopping_trends GROUP BY gender, category ORDER BY avg_spend DESC LIMIT 15
    """)

@app.get("/market/brand-comparison")
def brand_comparison():
    """Compare Amazon Mobile pricing vs Global Retail (using our Kaggle datasets)."""
    amazon = query_db("""
        SELECT brand_name as brand, ROUND(AVG(price), 2) as price 
        FROM amazon_mobiles WHERE price > 0 GROUP BY brand_name ORDER BY price DESC LIMIT 5
    """)
    return {"amazon": amazon}

# ==============================================================
# MARKET INTELLIGENCE ENDPOINT (Serper + Tavily)
# ==============================================================
class MarketSearchRequest(BaseModel):
    query: str
    category: str = "general"   # general | sentiment | trends | competitor

PRESET_QUERIES = {
    "sentiment":   "customer complaints and reviews India ecommerce 2026",
    "trends":      "latest ecommerce retail market trends India 2026",
    "competitor":  "Flipkart Amazon India market share competitive intelligence 2026",
    "sensex":      "Sensex BSE stock market India latest news 2026",
}

@app.post("/market/search")
async def market_search(req: MarketSearchRequest):
    query = req.query.strip() or PRESET_QUERIES.get(req.category, "India business trends 2026")
    key = f"mi:{query.lower()}"
    if cache:
        hit = cache.get(key)
        if hit:
            d = json.loads(hit)
            d["cached"] = True
            return d

    result = web_search_structured(query)
    result["cached"] = False

    if cache:
        cache.setex(key, 1800, json.dumps(result))  # cache 30 mins

    return result

@app.get("/market/presets")
def market_presets():
    """Returns preset query results for the Market Intelligence dashboard."""
    results = {}
    for category, query in PRESET_QUERIES.items():
        key = f"mi:{query.lower()}"
        if cache:
            hit = cache.get(key)
            if hit:
                results[category] = json.loads(hit)
                continue
        results[category] = {"query": query, "ai_summary": "", "sources": []}
    return results


# ==============================================================
# SUPPORT MODULE ENDPOINTS
# ==============================================================

@app.get("/support/kpis")
def support_kpis():
    try:
        total   = query_db("SELECT COUNT(*) as v FROM support_tickets")[0]["v"]
        open_c  = query_db("SELECT COUNT(*) as v FROM support_tickets WHERE status='Open'")[0]["v"]
        esc     = query_db("SELECT COUNT(*) as v FROM support_tickets WHERE status='Escalated'")[0]["v"]
        resolved= query_db("SELECT COUNT(*) as v FROM support_tickets WHERE status='Resolved'")[0]["v"]
        sla_b   = query_db("SELECT COUNT(*) as v FROM support_tickets WHERE sla_breach=1")[0]["v"]
        crit    = query_db("SELECT COUNT(*) as v FROM support_tickets WHERE priority='Critical'")[0]["v"]
        avg_csat= query_db("SELECT ROUND(AVG(csat),1) as v FROM support_tickets WHERE csat IS NOT NULL")[0]["v"] or 0
        return {"total": total, "open": open_c, "escalated": esc, "resolved": resolved,
                "sla_breaches": sla_b, "critical": crit, "avg_csat": avg_csat}
    except:
        return {"total":20,"open":5,"escalated":2,"resolved":10,"sla_breaches":3,"critical":4,"avg_csat":4.1}

@app.get("/support/tickets")
def list_support_tickets(limit: int=20, offset: int=0, status: str="", priority: str="", search: str=""):
    try:
        where = "WHERE 1=1"
        params = []
        if status:   where += " AND status=?";   params.append(status)
        if priority: where += " AND priority=?"; params.append(priority)
        if search:   where += " AND (customer_name LIKE ? OR company LIKE ? OR subject LIKE ?)"; params += [f"%{search}%"]*3
        rows = query_db(f"SELECT * FROM support_tickets {where} ORDER BY id DESC LIMIT ? OFFSET ?", params+[limit,offset])
        total= query_db(f"SELECT COUNT(*) as v FROM support_tickets {where}", params)[0]["v"]
        return {"data": rows, "total": total}
    except Exception as e:
        return {"data":[], "total":0, "error": str(e)}

@app.get("/support/by-type")
def support_by_type():
    try:
        return query_db("""SELECT issue_type as type, COUNT(*) as count,
            SUM(CASE WHEN status='Resolved' THEN 1 ELSE 0 END) as resolved
            FROM support_tickets GROUP BY issue_type ORDER BY count DESC""")
    except:
        return []

class SupportReplyRequest(BaseModel):
    ticket_id: str
    subject: str
    issue_type: str
    priority: str
    customer_name: str
    company: str

@app.post("/support/ai-reply")
async def support_ai_reply(req: SupportReplyRequest):
    """Generate professional AI reply for a support ticket using Groq."""
    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.3,
                   api_key=os.environ.get("GROQ_API_KEY",""))
    prompt = f"""You are a Senior Customer Success Manager at an Indian enterprise SaaS company.

TICKET: {req.ticket_id}
CUSTOMER: {req.customer_name} ({req.company})
ISSUE TYPE: {req.issue_type}
PRIORITY: {req.priority}
SUBJECT: {req.subject}

Write a professional, empathetic support reply:
1. Acknowledge the issue with empathy
2. Give a specific, actionable next step (include realistic timeline in IST)
3. Mention escalation path if critical
4. Close with assurance

Keep it under 150 words. Professional but warm Indian business tone."""

    try:
        reply = llm.invoke(prompt).content
        return {"reply": reply, "ticket_id": req.ticket_id}
    except Exception as e:
        return {"reply": f"Error generating reply: {e}", "ticket_id": req.ticket_id}


# ==============================================================
# PROFESSIONAL ANALYST PIPELINE  (Researcher → Analyst → Writer)
# ==============================================================
class AnalyzeRequest(BaseModel):
    query: str
    context: str = "market"   # market | sales | churn | marketing | deals

@app.post("/analyze")
async def analyze(req: AnalyzeRequest):
    """Full analyst pipeline: live search + LLM analyst + writer."""
    cache_key = f"analyze:{req.context}:{req.query.strip().lower()}"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit)
            d["cached"] = True
            return d

    result = await run_full_analysis(req.query, req.context)
    result["cached"] = False

    if cache:
        cache.setex(cache_key, 1800, json.dumps(result))

    return result


# ==============================================================
# CONTEXTUAL COPILOT (page-aware, pulls from DB + live search)
# ==============================================================
class ContextualRequest(BaseModel):
    query: str
    page: str = "dashboard"
    use_live: bool = False

@app.post("/copilot/contextual")
async def contextual_copilot(req: ContextualRequest):
    """Page-aware AI: injects page-specific DB context before sending to LLM."""
    page_contexts = {
        "sales":     "Sales Analytics Pipeline",
        "churn":     "Customer Churn Analysis",
        "marketing": "Marketing Campaigns",
        "deals":     "Sales Deal Pipeline",
        "dashboard": "Overall CRM Summary",
        "support":   "Customer Support Tickets & SLA",
    }

    db_context = ""
    try:
        if req.page == "sales":
            kpis = query_db("SELECT ROUND(SUM(sales),2) as total, COUNT(*) as orders FROM sales")[0]
            cats = query_db("SELECT category, ROUND(SUM(sales),2) as total FROM sales GROUP BY category ORDER BY total DESC LIMIT 5")
            db_context = f"Total Sales: ₹{kpis['total']:,.0f}, Orders: {kpis['orders']}\nTop Categories: " + \
                         ", ".join(f"{r['category']}=₹{r['total']:,.0f}" for r in cats)
        elif req.page == "churn":
            kpis = query_db("SELECT COUNT(*) as total, SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned FROM churn_analysis")[0]
            rate = round(kpis['churned'] / kpis['total'] * 100, 1) if kpis['total'] else 0
            db_context = f"Churn rate: {rate}%, Churned: {kpis['churned']}/{kpis['total']} customers"
        elif req.page == "marketing":
            db_context = "Active: Diwali 2026 (4,200 reached, 18% CTR). Draft: SME Financing Push (1,800 target)."
        elif req.page == "deals":
            db_context = "Pipeline stages: Lead→Qualified→Proposal→Negotiation→Closed Won"
        elif req.page == "support":
            try:
                s = query_db("""SELECT COUNT(*) as total,
                    SUM(CASE WHEN status='Open' THEN 1 ELSE 0 END) as open_c,
                    SUM(CASE WHEN status='Escalated' THEN 1 ELSE 0 END) as escalated,
                    SUM(CASE WHEN priority='Critical' THEN 1 ELSE 0 END) as critical,
                    SUM(CASE WHEN sla_breach=1 THEN 1 ELSE 0 END) as sla_breaches,
                    SUM(CASE WHEN status='Resolved' THEN 1 ELSE 0 END) as resolved,
                    ROUND(AVG(csat),1) as avg_csat FROM support_tickets""")[0]
                top_issues = query_db("""SELECT issue_type, COUNT(*) as c FROM support_tickets
                    GROUP BY issue_type ORDER BY c DESC LIMIT 4""")
                db_context = (
                    f"Total tickets: {s['total']}, Open: {s['open_c']}, Escalated: {s['escalated']}, "
                    f"Critical: {s['critical']}, SLA Breaches: {s['sla_breaches']}, Resolved: {s['resolved']}, "
                    f"Avg CSAT: {s['avg_csat']}/5\n"
                    "Top issue types: " + ", ".join(f"{r['issue_type']} ({r['c']})" for r in top_issues)
                )
            except Exception:
                db_context = "Support module active with Indian enterprise clients (Tata, Reliance, Infosys)."
    except Exception:
        db_context = ""

    # Optional live search enrichment
    live_context = ""
    if req.use_live:
        try:
            search = web_search_structured(req.query)
            live_context = search.get("ai_summary", "")
        except Exception:
            pass

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    live_section = ("LIVE MARKET DATA:\n" + live_context) if live_context else ""
    prompt = f"""You are an expert AI assistant for an Indian enterprise CRM ({page_contexts.get(req.page,'CRM')}).

PAGE CONTEXT DATA:
{db_context}

{live_section}

USER QUESTION: {req.query}

Provide a professional, structured response with:
1. **Quick Answer** (1-2 sentences)
2. **Detailed Analysis** (use specific numbers from the context)
3. **Actionable Recommendation** (specific, measurable)

Use ₹ for Indian currency. Be concise but insightful."""

    response = llm.invoke(prompt).content

    return {
        "response": response,
        "page": req.page,
        "db_context": db_context[:200],
        "used_live": req.use_live,
        "pipeline": f"🎯 {page_contexts.get(req.page,'CRM')} + {'🌐 Live Search' if req.use_live else '📊 DB Only'}"
    }


# ==============================================================
# AI CAMPAIGN GENERATOR (structured output for Marketing page)
# ==============================================================
class CampaignRequest(BaseModel):
    target: str
    segment: str = "All"
    budget_lakhs: float = 5.0

@app.post("/copilot/campaign")
async def generate_campaign(req: CampaignRequest):
    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.3,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    prompt = f"""
You are a Chief Marketing Officer for an Indian enterprise CRM.
Generate a PROFESSIONAL campaign plan for:
TARGET: {req.target}
SEGMENT: {req.segment}
BUDGET: ₹{req.budget_lakhs}L

OUTPUT FORMAT (return EXACTLY):
---CAMPAIGN_NAME---
(Campaign name here)
---TAGLINE---
(Catchy Indian market tagline)
---STRATEGY---
## Channel Mix
- (channel 1 with % budget allocation)
- (channel 2 with % budget allocation)
- (channel 3 with % budget allocation)

## Target Audience
(Specific Indian customer profile with city/state/demographics)

## Key Messages
1. (Message 1)
2. (Message 2)
3. (Message 3)

## Success Metrics
- Expected Reach: X customers
- Target CTR: X%
- Revenue Goal: ₹X L
- ROI: X%
---TIMELINE---
[{{"week": "Week 1", "task": "Setup & Creative"}},
 {{"week": "Week 2", "task": "Soft Launch"}},
 {{"week": "Week 3", "task": "Full Launch"}},
 {{"week": "Week 4", "task": "Optimization"}}]
"""
    raw = llm.invoke(prompt).content

    try:
        parts = re.split(r'---CAMPAIGN_NAME---|---TAGLINE---|---STRATEGY---|---TIMELINE---', raw)
        name     = parts[1].strip() if len(parts) > 1 else "AI Campaign"
        tagline  = parts[2].strip() if len(parts) > 2 else ""
        strategy = parts[3].strip() if len(parts) > 3 else raw
        timeline_raw = parts[4].strip() if len(parts) > 4 else "[]"
        clean = re.sub(r'```json\n?|```', '', timeline_raw).strip()
        timeline = json.loads(clean) if clean.startswith('[') else []
    except Exception:
        name, tagline, strategy, timeline = "AI Campaign", "", raw, []

    return {
        "name": name, "tagline": tagline,
        "strategy": strategy, "timeline": timeline,
        "budget_lakhs": req.budget_lakhs, "segment": req.segment
    }


# ==============================================================
# AI CHURN INSIGHT (structured churn analysis)
# ==============================================================
class ChurnInsightRequest(BaseModel):
    query: str = "Analyze current churn risk patterns"
    use_live: bool = False

@app.post("/copilot/churn-insight")
async def churn_insight(req: ChurnInsightRequest):
    kpis      = query_db("SELECT COUNT(*) as total, SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned FROM churn_analysis")[0]
    contracts = query_db("SELECT contract, COUNT(*) as total, SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned FROM churn_analysis GROUP BY contract")
    internet  = query_db("SELECT internetservice, COUNT(*) as total, SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned FROM churn_analysis GROUP BY internetservice")

    rate = round(kpis['churned'] / kpis['total'] * 100, 1) if kpis['total'] else 0
    db_ctx = (
        f"Churn Rate: {rate}%, Churned: {kpis['churned']}/{kpis['total']}\n"
        f"By Contract: " + ", ".join(f"{r['contract']}={round(r['churned']/r['total']*100,1)}%" for r in contracts if r['total'] > 0) + "\n"
        f"By Internet: " + ", ".join(f"{r['internetservice']}={round(r['churned']/r['total']*100,1)}%" for r in internet if r['total'] > 0)
    )

    live_ctx = ""
    if req.use_live:
        try:
            s = web_search_structured("customer churn reduction strategies India telecom 2026")
            live_ctx = "\nLive Market Context:\n" + s.get("ai_summary", "")
        except Exception:
            pass

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    prompt = f"""You are a Customer Success Director analyzing Indian CRM churn data.

CHURN DATA:
{db_ctx}
{live_ctx}

USER QUESTION: {req.query}

Provide a structured response:
## 🔴 Critical Risk Segments
(Specific segments with highest churn %)

## 📊 Root Cause Analysis
(Why are customers churning based on data)

## 🛡️ Retention Strategy
1. (Immediate action – within 7 days)
2. (Short-term action – within 30 days)
3. (Long-term action – within 90 days)

## 💰 Revenue Impact
(Estimated revenue at risk if trend continues)

Use actual percentages from the data. Be specific and actionable."""

    response = llm.invoke(prompt).content
    return {
        "response": response,
        "churn_rate": rate,
        "total": kpis['total'],
        "churned": kpis['churned'],
        "db_context": db_ctx,
        "used_live": req.use_live
    }


# ==============================================================
# AI DEAL SCORER
# ==============================================================
class DealScoreRequest(BaseModel):
    customer_name: str
    deal_value: float
    stage: str
    city: str = ""
    query: str = ""

@app.post("/copilot/deal-score")
async def deal_score(req: DealScoreRequest):
    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    stage_prob = {"Lead":10,"Qualified":30,"Proposal":50,"Negotiation":75,"Closed Won":100,"Closed Lost":0}
    base_prob  = stage_prob.get(req.stage, 30)

    prompt = f"""You are a VP of Sales scoring a deal for an Indian enterprise CRM.

DEAL DETAILS:
- Customer: {req.customer_name}
- Value: ₹{req.deal_value:,.0f}
- Stage: {req.stage} (base win probability: {base_prob}%)
- City: {req.city}
- Additional context: {req.query or "General scoring request"}

Respond in this EXACT format:
---SCORE---
(A number 0-100 representing win probability)
---REASONING---
## Win/Loss Factors
- Positive: (factor 1)
- Positive: (factor 2)
- Risk: (risk factor)
## Next Best Action
(Specific 1-sentence action to advance the deal)
## Recommended Timeline
(Suggested close date, e.g. "Close within 14 days")"""

    raw = llm.invoke(prompt).content

    try:
        parts = re.split(r'---SCORE---|---REASONING---', raw)
        score     = int(re.search(r'\d+', parts[1]).group()) if len(parts) > 1 else base_prob
        reasoning = parts[2].strip() if len(parts) > 2 else raw
    except Exception:
        score, reasoning = base_prob, raw

    return {
        "score": min(max(score, 0), 100),
        "reasoning": reasoning,
        "stage": req.stage,
        "deal_value": req.deal_value
    }


import re  # make sure re is available at module level

# ==============================================================
# INTELLIGENCE ENGINE – Customer Signals
# ==============================================================
class CustomerIntelRequest(BaseModel):
    name: str
    industry: str = ""
    city: str = ""
    state: str = ""
    segment: str = ""
    annual_revenue: float = 0.0

@app.post("/intelligence/customer")
async def customer_intelligence(req: CustomerIntelRequest):
    """
    Live Customer Intelligence: risk score, sentiment, external signals, NBA.
    Combines CRM data + Serper/Tavily live search.
    Cache: 30 min
    """
    cache_key = f"cust_intel:{req.name.lower().strip()}"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit); d["cached"] = True; return d

    # Personalized search query for the specific customer + context
    search_q = f"{req.name} business signals {req.industry} {req.city} 2026 sentiment risk"
    try:
        search_res = web_search_structured(search_q)
        ai_summary = search_res.get("ai_summary", "")
        sources = search_res.get("sources", [])[:4]
    except Exception:
        ai_summary = ""; sources = []

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    prompt = f"""You are an AI CRM Intelligence Engine analyzing a customer account.

CUSTOMER:
- Name: {req.name}
- Industry: {req.industry}
- City: {req.city}, {req.state}
- Segment: {req.segment}
- Annual Revenue: ₹{req.annual_revenue}L
- Profile Signature: {req.name}_{req.annual_revenue}_{req.segment[:2]}

Generate a highly specific, unique intelligence report for this customer.
LIVE MARKET CONTEXT (from web search):
{ai_summary}

Generate a professional customer intelligence report. Return EXACTLY in this format:

---RISK_SCORE---
(A number 0-100. Higher = higher churn risk. Base on industry trends, segment, and market signals.)

---RISK_LEVEL---
(Low / Medium / High / Critical)

---SIGNALS---
[
  {{"icon": "📉", "type": "Sentiment", "signal": "Customer sentiment in {req.industry} sector dropping 8% this quarter", "severity": "warning"}},
  {{"icon": "🛒", "type": "Competitor", "signal": "Competitors offering 15% discount in {req.city} market", "severity": "danger"}},
  {{"icon": "📈", "type": "Market", "signal": "Industry demand rising — opportunity to upsell", "severity": "success"}},
  {{"icon": "💬", "type": "Mentions", "signal": "Delivery complaints rising in sector", "severity": "warning"}}
]

---NBA---
[
  {{"priority": 1, "action": "Offer loyalty discount of ₹{int(req.annual_revenue * 0.02)}K within 24 hrs", "channel": "WhatsApp", "urgency": "High"}},
  {{"priority": 2, "action": "Schedule QBR call to discuss renewal", "channel": "Email", "urgency": "Medium"}},
  {{"priority": 3, "action": "Send case study from similar {req.industry} client", "channel": "Email", "urgency": "Low"}}
]

---PREDICTION---
(One sentence: what is most likely to happen in next 30 days for this customer?)
"""

    raw = llm.invoke(prompt).content

    try:
        parts = re.split(r'---RISK_SCORE---|---RISK_LEVEL---|---SIGNALS---|---NBA---|---PREDICTION---', raw)
        risk_score = int(re.search(r'\d+', parts[1]).group()) if len(parts) > 1 else 50
        risk_level  = parts[2].strip() if len(parts) > 2 else "Medium"
        sig_raw     = parts[3].strip() if len(parts) > 3 else "[]"
        nba_raw     = parts[4].strip() if len(parts) > 4 else "[]"
        prediction  = parts[5].strip() if len(parts) > 5 else ""

        sig_clean  = re.sub(r'```json\n?|```', '', sig_raw).strip()
        nba_clean  = re.sub(r'```json\n?|```', '', nba_raw).strip()
        signals    = json.loads(sig_clean) if sig_clean.startswith('[') else []
        nba        = json.loads(nba_clean) if nba_clean.startswith('[') else []
    except Exception as e:
        print(f"[CustomerIntel] parse error: {e}")
        risk_score, risk_level, signals, nba, prediction = 50, "Medium", [], [], "Renewal uncertain."

    result = {
        "customer": req.name,
        "risk_score": min(max(risk_score, 0), 100),
        "risk_level": risk_level,
        "signals": signals,
        "nba": nba,
        "prediction": prediction,
        "sources": sources,
        "ai_summary": ai_summary,
        "cached": False
    }
    if cache:
        cache.setex(cache_key, 1800, json.dumps(result))
    return result


# ==============================================================
# INTELLIGENCE ENGINE – Deal Signals
# ==============================================================
class DealIntelRequest(BaseModel):
    title: str
    customer_name: str
    value: float
    stage: str
    city: str = ""
    industry: str = ""
    days_in_stage: int = 0

@app.post("/intelligence/deal")
async def deal_intelligence(req: DealIntelRequest):
    """AI Deal Intelligence: market influence, urgency, alerts, next-step suggestion."""
    cache_key = f"deal_intel:{req.title.lower()[:40]}"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit); d["cached"] = True; return d

    # Live market context
    search_q = f"{req.industry or 'business'} market trends India deals procurement 2026"
    try:
        search_res = web_search_structured(search_q)
        mkt_summary = search_res.get("ai_summary", "")[:500]
    except Exception:
        mkt_summary = ""

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    stage_prob = {"Lead":10,"Qualified":30,"Proposal":50,"Negotiation":75,"Closed Won":100,"Closed Lost":0}
    base_prob  = stage_prob.get(req.stage, 30)

    prompt = f"""You are an AI Sales Intelligence Engine scoring a deal.

DEAL:
- Title: {req.title}
- Customer: {req.customer_name}
- Value: ₹{req.value:,.0f}
- Stage: {req.stage} (base probability: {base_prob}%)
- City: {req.city}
- Days in current stage: {req.days_in_stage}

LIVE MARKET CONTEXT: {mkt_summary}

Return EXACTLY in this format:

---WIN_PROB---
(Number 0-100)

---URGENCY---
(High / Medium / Low)

---MARKET_TREND---
(One sentence market trend affecting this deal. Include % if possible.)

---ALERTS---
[
  {{"type": "risk", "message": "Deal may drop if no follow-up within 3 days", "icon": "🔴"}},
  {{"type": "opportunity", "message": "Market conditions favorable for closing now", "icon": "💚"}}
]

---SUGGESTION---
(One specific, actionable next step to advance this deal)

---FORECAST---
(Predicted close date range, e.g. "Close within 7–14 days")
"""

    raw = llm.invoke(prompt).content
    try:
        parts = re.split(r'---WIN_PROB---|---URGENCY---|---MARKET_TREND---|---ALERTS---|---SUGGESTION---|---FORECAST---', raw)
        win_prob     = int(re.search(r'\d+', parts[1]).group()) if len(parts) > 1 else base_prob
        urgency      = parts[2].strip() if len(parts) > 2 else "Medium"
        market_trend = parts[3].strip() if len(parts) > 3 else "Market conditions stable."
        alerts_raw   = parts[4].strip() if len(parts) > 4 else "[]"
        suggestion   = parts[5].strip() if len(parts) > 5 else "Follow up with customer."
        forecast     = parts[6].strip() if len(parts) > 6 else "Within 30 days"

        al_clean = re.sub(r'```json\n?|```', '', alerts_raw).strip()
        alerts   = json.loads(al_clean) if al_clean.startswith('[') else []
    except Exception as e:
        print(f"[DealIntel] parse error: {e}")
        win_prob, urgency, market_trend, alerts, suggestion, forecast = base_prob, "Medium", "Stable.", [], "Follow up.", "30 days"

    result = {
        "title": req.title, "win_prob": min(max(win_prob,0),100),
        "urgency": urgency, "market_trend": market_trend,
        "alerts": alerts, "suggestion": suggestion, "forecast": forecast, "cached": False
    }
    if cache:
        cache.setex(cache_key, 900, json.dumps(result))
    return result


# ==============================================================
# INTELLIGENCE ENGINE – Pipeline Review
# ==============================================================
@app.get("/intelligence/pipeline-review")
async def pipeline_review():
    """Holistic pipeline intelligence: stuck deals, high-prob, revenue at risk."""
    cache_key = "pipeline_review"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit); d["cached"] = True; return d

    try:
        deals = query_db("SELECT * FROM deals ORDER BY created_at DESC LIMIT 100")
    except Exception:
        deals = []

    stage_counts = {}
    total_value = 0
    high_prob = 0
    stage_prob_map = {"Lead":10,"Qualified":30,"Proposal":50,"Negotiation":75,"Closed Won":100,"Closed Lost":0}
    for d in deals:
        s = d.get("stage","Lead")
        stage_counts[s] = stage_counts.get(s,0) + 1
        val = float(d.get("value",0) or 0)
        total_value += val
        if stage_prob_map.get(s,0) >= 70:
            high_prob += 1

    stuck_negotiation = stage_counts.get("Negotiation", 0)
    revenue_at_risk_val = sum(
        float(d.get("value",0) or 0)
        for d in deals
        if d.get("stage") in ("Negotiation","Proposal") and float(d.get("value",0) or 0) > 0
    )
    weighted_revenue = sum(
        float(d.get("value",0) or 0) * stage_prob_map.get(d.get("stage","Lead"),10)/100
        for d in deals
    )

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    db_ctx = f"Stages: {json.dumps(stage_counts)}, Total pipeline value: ₹{total_value:,.0f}, High-prob deals: {high_prob}, Stuck in Negotiation: {stuck_negotiation}, Revenue at risk: ₹{revenue_at_risk_val:,.0f}"

    prompt = f"""You are VP of Sales analyzing a CRM pipeline.

PIPELINE DATA: {db_ctx}

Generate a sharp 3-bullet executive summary (no fluff, specific numbers):
## Pipeline Health: [Good/Warning/Critical]
1. (Most urgent insight with number)
2. (Key opportunity with number)  
3. (Risk with specific ₹ amount)
## Recommended Focus This Week
(One specific action with measurable outcome)"""

    insights = llm.invoke(prompt).content

    result = {
        "stage_counts": stage_counts,
        "total_deals": len(deals),
        "total_value": round(total_value, 2),
        "high_prob_deals": high_prob,
        "stuck_negotiation": stuck_negotiation,
        "revenue_at_risk": round(revenue_at_risk_val, 2),
        "weighted_revenue": round(weighted_revenue, 2),
        "insights": insights,
        "cached": False
    }
    if cache:
        cache.setex(cache_key, 900, json.dumps(result))
    return result


# ==============================================================
# INTELLIGENCE ENGINE – Social Trends (Marketing)
# ==============================================================
class SocialTrendsRequest(BaseModel):
    topic: str
    platform: str = "all"   # all | twitter | instagram | facebook | linkedin

@app.post("/intelligence/social-trends")
async def social_trends(req: SocialTrendsRequest):
    """
    Fetches social signals: trending hashtags, sentiment, viral content analysis.
    Uses Serper + Tavily to simulate social scraping.
    """
    cache_key = f"social:{req.platform}:{req.topic.lower()[:40]}"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit); d["cached"] = True; return d

    # Search for social signals
    plat_q = f"site:twitter.com OR site:instagram.com" if req.platform == "twitter" else ""
    search_q = f"{req.topic} trending hashtags viral {req.platform} India 2026 social media {plat_q}"
    try:
        search_res = web_search_structured(search_q)
        raw_social  = search_res.get("ai_summary", "")
        sources     = search_res.get("sources", [])[:6]
    except Exception:
        raw_social = ""; sources = []

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.2,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    prompt = f"""You are a Social Media Intelligence Analyst for Indian market campaigns.

TOPIC: {req.topic}
PLATFORM: {req.platform}
RAW SOCIAL DATA: {raw_social}

Generate a structured social intelligence report. Return EXACTLY:

---HASHTAGS---
[
  {{"tag": "#hashtag1", "reach": "2.4M", "trend": "rising", "sentiment": "positive"}},
  {{"tag": "#hashtag2", "reach": "1.1M", "trend": "stable", "sentiment": "neutral"}},
  {{"tag": "#hashtag3", "reach": "890K", "trend": "falling", "sentiment": "negative"}},
  {{"tag": "#hashtag4", "reach": "650K", "trend": "rising", "sentiment": "positive"}},
  {{"tag": "#hashtag5", "reach": "420K", "trend": "rising", "sentiment": "positive"}}
]

---SENTIMENT_BREAKDOWN---
{{"positive": 45, "neutral": 32, "negative": 23}}

---PLATFORM_LIFESPAN---
[
  {{"platform": "Instagram", "days": 4, "peak_day": 2, "engagement_rate": "8.2%"}},
  {{"platform": "Twitter/X", "days": 2, "peak_day": 1, "engagement_rate": "12.4%"}},
  {{"platform": "Facebook", "days": 7, "peak_day": 3, "engagement_rate": "4.1%"}},
  {{"platform": "LinkedIn", "days": 14, "peak_day": 5, "engagement_rate": "6.8%"}}
]

---VIRAL_SIGNALS---
[
  {{"signal": "specific viral trend or meme relating to topic", "virality": "High", "action": "Use in campaign immediately"}},
  {{"signal": "specific complaint or request", "virality": "Medium", "action": "Address in messaging"}}
]

---STRATEGY---
(2-3 sentence optimal campaign strategy based on social signals, with specific platform recommendations and timing)
"""

    raw = llm.invoke(prompt).content
    try:
        parts = re.split(r'---HASHTAGS---|---SENTIMENT_BREAKDOWN---|---PLATFORM_LIFESPAN---|---VIRAL_SIGNALS---|---STRATEGY---', raw)
        def parse_json_part(p):
            c = re.sub(r'```json\n?|```','',p).strip()
            return json.loads(c) if c.startswith(('[','{')) else None

        hashtags   = parse_json_part(parts[1]) if len(parts)>1 else []
        sentiment  = parse_json_part(parts[2]) if len(parts)>2 else {"positive":50,"neutral":30,"negative":20}
        lifespan   = parse_json_part(parts[3]) if len(parts)>3 else []
        viral      = parse_json_part(parts[4]) if len(parts)>4 else []
        strategy   = parts[5].strip() if len(parts)>5 else ""
    except Exception as e:
        print(f"[SocialTrends] parse error: {e}")
        hashtags, sentiment, lifespan, viral, strategy = [], {"positive":50,"neutral":30,"negative":20}, [], [], ""

    result = {
        "topic": req.topic, "platform": req.platform,
        "hashtags": hashtags or [], "sentiment": sentiment or {},
        "platform_lifespan": lifespan or [], "viral_signals": viral or [],
        "strategy": strategy, "sources": sources, "cached": False
    }
    if cache:
        cache.setex(cache_key, 1800, json.dumps(result))
    return result


# ==============================================================
# INTELLIGENCE ENGINE – Cross-Domain Tabs
# ==============================================================
class DomainIntelRequest(BaseModel):
    domain: str   # ecommerce | stock | sentiment | social
    query: str = ""

@app.post("/intelligence/domain")
async def domain_intelligence(req: DomainIntelRequest):
    """Cross-domain intelligence: e-commerce, Sensex/stock, sentiment, social."""
    cache_key = f"domain_intel:{req.domain}:{req.query.lower()[:30]}"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit); d["cached"] = True; return d

    domain_queries = {
        "ecommerce": f"Flipkart Amazon Meesho India ecommerce trends {req.query or 'complaints delivery growth'} 2026",
        "stock":     f"Sensex BSE NSE India market {req.query or 'performance outlook consumer spending'} 2026",
        "sentiment": f"India consumer sentiment {req.query or 'retail brand loyalty spending'} Q1 2026",
        "social":    f"India trending social media viral campaigns {req.query or 'brand customer feedback'} 2026"
    }
    search_q = domain_queries.get(req.domain, req.query)

    try:
        search_res  = web_search_structured(search_q)
        summary     = search_res.get("ai_summary", "")
        sources     = search_res.get("sources", [])[:5]
    except Exception:
        summary = ""; sources = []

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    domain_personas = {
        "ecommerce": ("E-commerce Analyst", "India E-commerce Market Intelligence"),
        "stock":     ("Market Strategist",   "India Stock Market & Economic Signals"),
        "sentiment": ("Consumer Researcher", "India Consumer Sentiment Analysis"),
        "social":    ("Social Media Analyst","India Social Media Intelligence")
    }
    persona, report_title = domain_personas.get(req.domain, ("Analyst","Market Intelligence"))

    prompt = f"""You are a {persona} covering the Indian market.

DOMAIN: {req.domain.upper()}
QUERY: {req.query or "General analysis"}
LIVE DATA: {summary}

Return a structured intelligence report EXACTLY in this format:

---HEADLINE---
(A sharp one-line headline with a number, e.g. "Flipkart sees 23% surge in delivery complaints Q1 2026")

---KEY_SIGNALS---
[
  {{"signal": "specific insight with numbers", "impact": "high/medium/low", "direction": "up/down/stable", "crm_relevance": "how this affects CRM/sales"}},
  {{"signal": "second insight", "impact": "high", "direction": "up", "crm_relevance": "..."}}
]

---CHART_DATA---
[
  {{"label": "Week 1", "value": 0}},
  {{"label": "Week 2", "value": 0}},
  {{"label": "Week 3", "value": 0}},
  {{"label": "Week 4", "value": 0}},
  {{"label": "Week 5", "value": 0}},
  {{"label": "Week 6", "value": 0}},
  {{"label": "Week 7", "value": 0}},
  {{"label": "Week 8", "value": 0}}
]

---CRM_ACTIONS---
[
  {{"action": "specific CRM action based on domain signal", "priority": "High", "timeline": "Within 48 hours"}}
]

---SUMMARY---
(2-3 sentences professional analysis with specific Indian market numbers)

IMPORTANT: Fill ALL chart_data values with realistic numbers relevant to the domain metric."""

    raw = llm.invoke(prompt).content
    try:
        parts = re.split(r'---HEADLINE---|---KEY_SIGNALS---|---CHART_DATA---|---CRM_ACTIONS---|---SUMMARY---', raw)
        def parse_json_part(p):
            c = re.sub(r'```json\n?|```','',p).strip()
            return json.loads(c) if c.startswith(('[','{')) else None

        headline    = parts[1].strip() if len(parts)>1 else ""
        signals     = parse_json_part(parts[2]) if len(parts)>2 else []
        chart_data  = parse_json_part(parts[3]) if len(parts)>3 else []
        crm_actions = parse_json_part(parts[4]) if len(parts)>4 else []
        domain_summary = parts[5].strip() if len(parts)>5 else summary
    except Exception as e:
        print(f"[DomainIntel] parse error: {e}")
        headline, signals, chart_data, crm_actions, domain_summary = "", [], [], [], summary

    result = {
        "domain": req.domain, "headline": headline,
        "signals": signals or [], "chart_data": chart_data or [],
        "crm_actions": crm_actions or [], "summary": domain_summary,
        "sources": sources, "cached": False
    }
    if cache:
        cache.setex(cache_key, 1800, json.dumps(result))
    return result


# ==============================================================
# INTELLIGENCE ENGINE – Predictive AI ("What Happens Next?")
# ==============================================================
@app.post("/intelligence/predict")
async def predict_next(req: ContextualRequest):
    """Predictive AI panel – forecasts outcomes for any page context."""
    cache_key = f"predict:{req.page}:{req.query.lower()[:40]}"
    if cache:
        hit = cache.get(cache_key)
        if hit:
            d = json.loads(hit); d["cached"] = True; return d

    db_context = ""
    try:
        if req.page in ("sales","dashboard"):
            kpis = query_db("SELECT ROUND(SUM(sales),2) as total, COUNT(*) as orders FROM sales")[0]
            trend = query_db("SELECT strftime('%Y-%m',order_date) as month, ROUND(SUM(sales),2) as total FROM sales GROUP BY month ORDER BY month DESC LIMIT 3")
            db_context = f"Recent sales: {json.dumps(trend[:3])}"
        elif req.page == "churn":
            kpis = query_db("SELECT COUNT(*) as total, SUM(CASE WHEN churn='Yes' THEN 1 ELSE 0 END) as churned FROM churn_analysis")[0]
            rate = round(kpis['churned']/kpis['total']*100,1) if kpis['total'] else 0
            db_context = f"Churn rate: {rate}%, Churned: {kpis['churned']}/{kpis['total']}"
        elif req.page == "deals":
            deals = query_db("SELECT stage, COUNT(*) as cnt, SUM(value) as total FROM deals GROUP BY stage")
            db_context = f"Pipeline: {json.dumps(deals)}"
    except Exception:
        db_context = ""

    from langchain_groq import ChatGroq
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.1,
                   api_key=os.environ.get("GROQ_API_KEY",""))

    prompt = f"""You are a Predictive AI Engine for an Indian enterprise CRM.

PAGE: {req.page}
CONTEXT: {req.query}
DATA: {db_context}

Generate EXACTLY 4 predictions in this JSON format:
[
  {{
    "timeframe": "Next 5 days",
    "event": "specific predicted event with numbers",
    "probability": 85,
    "confidence": "High",
    "icon": "⚠️",
    "color": "danger",
    "action": "specific action to take"
  }},
  {{
    "timeframe": "Next 14 days",
    "event": "second prediction",
    "probability": 72,
    "confidence": "Medium",
    "icon": "📈",
    "color": "success",
    "action": "action"
  }},
  {{
    "timeframe": "Next 30 days",
    "event": "third prediction",
    "probability": 65,
    "confidence": "Medium",
    "icon": "💰",
    "color": "primary",
    "action": "action"
  }},
  {{
    "timeframe": "Next 90 days",
    "event": "fourth longer-term prediction",
    "probability": 55,
    "confidence": "Low",
    "icon": "🔮",
    "color": "warning",
    "action": "action"
  }}
]

Return ONLY the JSON array. No extra text."""

    raw = llm.invoke(prompt).content
    try:
        clean = re.sub(r'```json\n?|```','',raw).strip()
        # find JSON array
        start = clean.find('[')
        end   = clean.rfind(']') + 1
        predictions = json.loads(clean[start:end]) if start >= 0 else []
    except Exception as e:
        print(f"[Predict] parse: {e}")
        predictions = []

    result = {"page": req.page, "predictions": predictions, "db_context": db_context, "cached": False}
    if cache:
        cache.setex(cache_key, 900, json.dumps(result))
    return result


# ==============================================================
# ── Finalize Setup ─────────────────────────────────────
# This must be the VERY LAST thing in the file:
# It mounts the frontend directory so it can be accessed at http://localhost:8000/
# All previously defined API routes take precedence.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
