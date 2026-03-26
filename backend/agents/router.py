from typing import TypedDict, Annotated, Sequence
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate
import json
import os
from dotenv import load_dotenv

load_dotenv()

from tools.rag_tools import rag_search_tool
from tools.db_tools import get_db_toolkit
from tools.web_tools import web_search_tool

# Determine if Groq is available
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], "The conversation history"]
    intent: str  # sales, support, marketing, general
    context: str # context injected by tools (like SQL results or RAG text)
    final_response: str
    is_cached: bool # Flag to know if Redis served this

def _get_llm():
    """Returns Groq Llama 3 model if key exists, otherwise None"""
    if not GROQ_API_KEY:
        return None
    return ChatGroq(model="llama-3.3-70b-versatile", temperature=0, api_key=GROQ_API_KEY)

# 1. Intent Classifier Node (Adaptive AI)
def classify_intent(state: AgentState):
    """Classify the user's query intent to route to the correct specialized pipeline."""
    query = state["messages"][-1].content
    llm = _get_llm()
    
    if llm:
        print(f"🧠 [Groq Llama-3] Classifying Intent for: '{query}'")
        prompt = f"""Analyze the user's input and classify its intent exactly into ONE of the following keywords: 'sales', 'support', 'marketing', 'market', or 'general'.
        - 'sales': revenue, deals, gstin, leads
        - 'support': issues, tickets, feedback, refunds
        - 'marketing': campaigns, segments, targeting
        - 'market': general internet trends, latest news, live web info, competitors
        
        Users query: "{query}"
        
        ONLY output the single word (e.g., 'sales'). No other text."""
        result = llm.invoke(prompt).content.strip().lower()
        
        # Fallback sanitize
        if result not in ["sales", "support", "marketing", "market", "general"]:
            result = "general"
        intent = result
    else:
        # Fallback rules if no key
        query_lower = query.lower()
        intent = "general"
        if any(k in query_lower for k in ["sales", "revenue", "lead", "deal", "convert", "forecast", "gstin"]):
            intent = "sales"
        elif any(k in query_lower for k in ["support", "ticket", "issue", "help", "broken", "review", "sentiment"]):
            intent = "support"
        elif any(k in query_lower for k in ["trend", "news", "competitor", "market"]):
            intent = "market"
        elif any(k in query_lower for k in ["campaign", "segment", "promotion"]):
            intent = "marketing"
            
    return {"intent": intent}

# 2. Support Agent Node (Adaptive RAG Pipeline)
def support_agent(state: AgentState):
    """Handles support queries by looking up the FAISS knowledge base."""
    query = state["messages"][-1].content
    print(f"🤖 Support Copilot (RAG) searching for: '{query}'")
    context = rag_search_tool(query)
    return {"context": context}

# 3. Sales / CRM Data Agent (SQL Pipeline)
def sales_agent(state: AgentState):
    """Handles Sales and DB lookups."""
    query = state["messages"][-1].content
    print(f"💼 Sales Agent (DB) searching for: '{query}'")
    
    try:
        db, query_tool, schema = get_db_toolkit()
        context = "SQL Table Connection Active. Base Schema Context:\n" + schema
    except Exception as e:
        context = f"Database error: {str(e)}"
        
    return {"context": context}

# 4. Market Intelligence Search Agent (Tavily Pipeline)
def search_agent(state: AgentState):
    """Handles Real-Time Internet Web Crawl operations for the CRM"""
    query = state["messages"][-1].content
    print(f"🌐 Market Intelligence Agent (Tavily) crawling for: '{query}'")
    context = web_search_tool(query)
    return {"context": context}

# 5. Synthesizer Node (Groq Response Generation)
def synthesize_response(state: AgentState):
    """Takes the retrieved tool context and original query to formulate a final reply."""
    query = state["messages"][-1].content
    intent = state["intent"]
    context = state.get("context", "No extra context generated.")
    
    llm = _get_llm()
    if llm:
        print(f"🗣️ [Groq Llama-3] Generating response based on '{intent}' context...")
        prompt = f"""You are an expert Indian Enterprise CRM AI Assistant.
        User Query: {query}
        Detected Intent Layer: {intent}
        Retrieved Database/RAG Context:
        {context[:1500]}
        
        Provide a helpful, professional, and confident response. Use a polite CRM tone (incorporate Indian flavor if relevant, like mentioning INR or regions). Limit to 3 sentences max for speed."""
        response = llm.invoke(prompt).content
    else:
        # Mock Response
        response = f"**{intent.capitalize()} Intelligence**\n[Groq API Key Required for synthesis]. \n\nI routed your query to the **{intent}** agent to retrieve the following data structure: {context[:200]}..."
        
    return {"final_response": response}

# 5. Build the LangGraph
def build_adaptive_crm():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("classifier", classify_intent)
    workflow.add_node("support_agent", support_agent)
    workflow.add_node("sales_agent", sales_agent)
    workflow.add_node("search_agent", search_agent)
    workflow.add_node("synthesizer", synthesize_response)
    
    # Define Entry Point
    workflow.set_entry_point("classifier")
    
    # Conditional Routing Logic (Adaptive RAG Selection)
    def router(state: AgentState):
        if state["intent"] == "support":
            return "support_agent"
        elif state["intent"] == "market":
            return "search_agent"
        elif state["intent"] in ["sales", "marketing"]:
            return "sales_agent"
        else:
            return "synthesizer" # General knowledge goes straight to Groq
            
    workflow.add_conditional_edges("classifier", router)
    
    # Define edges to Synthesizer and END
    workflow.add_edge("support_agent", "synthesizer")
    workflow.add_edge("sales_agent", "synthesizer")
    workflow.add_edge("search_agent", "synthesizer")
    workflow.add_edge("synthesizer", END)
    
    return workflow.compile()
