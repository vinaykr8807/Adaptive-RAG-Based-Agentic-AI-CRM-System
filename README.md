# AI Insight Architect CRM (India Edition)

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)
![AI Framework](https://img.shields.io/badge/AI-LangGraph%20%7C%20Adaptive%20RAG-8950fc)

## 📖 Overview
**AI Insight Architect** is an enterprise-grade, next-generation CRM customized specifically for the Indian market. It transcends conventional data-entry tracking systems by embedding a highly sophisticated artificial intelligence core—powered by **Groq**, **Llama-3**, and an **Adaptive RAG (Retrieval-Augmented Generation)** architecture orchestrated by **LangGraph**.

Instead of manually digging through reports or opening ten different tabs, sales professionals, support agents, and marketing directors can interact with the **Intelligence Hub**. The AI automatically senses the user's intent and delegates the query to specialized AI Agents capable of querying your internal SQL database, exploring local semantic vectors (FAISS), or natively crawling the live internet for competitive web intelligence entirely behind the scenes.

**Key Capabilities:**
- 📊 **Dynamic Sales & Deal Pipeline Kanban Board**
- 🔥 **Predictive Churn Risk Analytics & Risk Scoring**
- 🤖 **Contextual AI Summarization on every page**
- 🌐 **Intelligence Hub (Agentic Multi-Tool Chat)**

---

## 🏗️ Architectural Diagram

The platform utilizes a state-of-the-art **Adaptive RAG Architecture**. Here is a detailed diagram representing the flow of intelligence from the moment a user asks a question to the generation of the final AI response:

```mermaid
graph TD
    %% Define Styles
    classDef frontend fill:#3699ff,stroke:#000,stroke-width:2px,color:#fff
    classDef backend fill:#1bc5bd,stroke:#000,stroke-width:2px,color:#fff
    classDef router fill:#ffa800,stroke:#000,stroke-width:2px,color:#fff
    classDef agent fill:#8950fc,stroke:#000,stroke-width:2px,color:#fff
    classDef db fill:#f4f6f9,stroke:#555,stroke-width:1px,color:#333

    Client[Frontend Dashboard & Hub]:::frontend -->|REST API Query| API(FastAPI Backend):::backend
    
    API --> Cache{Redis Cache}
    Cache -- Cache Hit --> Client
    Cache -- Cache Miss --> Router[LLM Intent Classifier]:::router
    
    Router -->|Intent: Support| SupportAgent(Support Agent):::agent
    Router -->|Intent: Sales / Marketing| SalesAgent(Sales SQL Agent):::agent
    Router -->|Intent: Market| MarketAgent(Live Web/Market Agent):::agent
    Router -->|Intent: General| Synthesizer
    
    SupportAgent -->|Similarity Search| FAISS[(FAISS Vector DB)]:::db
    SalesAgent -->|Text-to-SQL| SQLite[(SQLite Database)]:::db
    MarketAgent -->|API Scraping| TavilySerper((Tavily / Serper\nInternet Crawl)):::db
    
    FAISS --> Synthesizer[Response Synthesizer Node]:::router
    SQLite --> Synthesizer
    TavilySerper --> Synthesizer
    
    Synthesizer -->|Formatted Response| Cache
```

---

## 🚀 Setup Instructions

Follow these instructions to safely set up and run the environment locally. 

### 1. Prerequisites
Ensure you have the following installed on your target machine:
- **Python 3.10+**
- **Redis Server** (Optional but highly recommended to enable query caching)
- **Git**

### 2. Clone the Repository
```bash
git clone https://github.com/vinaykr8807/AI-Insight-Architect.git
cd AI-Insight-Architect/backend
```

### 3. Create a Virtual Environment & Install Dependencies
It's highly advised to run the backend isolated from your system Python.
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Ensure Redis is Running
To fully utilize query caching for significantly improved performance and reduced LLM API costs:
```bash
# On Ubuntu/Debian
sudo systemctl start redis
sudo systemctl enable redis
```
*(If Redis is offline, the backend will safely fallback to standard non-cached operations.)*

### 5. Initialize the Database
Seed the application with the starter CRM data (Indian enterprise mock data).
```bash
python seed_india.py
```

### 6. Run the Application
Finally, boot up the FastAPI Server! By default, the frontend files rely on the backend API port 8000.
```bash
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
Open the frontend by double-clicking `/frontend/index.html` in your browser (or use Live Server / simple python HTTP server targeting the `frontend` directory).

---

## 🔐 Environment Variables (`.env`)

For the Agentic framework to function, you need to configure your respective cloud API keys. 
In the `backend` directory, create a `.env` file (you can duplicate the provided `.env.template` if it exists).

**`backend/.env` Structure:**
```env
# Groq API Key (powers the core Llama-3 synthesis and LangGraph routing)
GROQ_API_KEY="your_groq_api_key_here"

# Tavily API Key (powers the Market Intelligence Internet Crawling Agent)
TAVILY_API_KEY="your_tavily_api_key_here"

# Serper API Key (alternate search engine for diverse market data retrieval)
SERPER_API_KEY="your_serper_api_key_here"
```

*Note: Never commit your real `.env` keys into public version control.*

---

## 🧠 Technologies Built With
* **Frontend:** Vanilla JS, CSS3, Google Fonts, FontAwesome
* **Backend:** Python, FastAPI, SQLite
* **Memory / Caching:** Redis
* **AI Orchestration:** LangGraph, LangChain
* **LLM Engine:** Groq (Llama-3 70B Versatile)
* **Retrieval Tools:** FAISS, SQL Toolkits, Tavily Live Web
