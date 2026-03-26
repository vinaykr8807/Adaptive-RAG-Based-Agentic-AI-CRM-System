import os
import requests
from tavily import TavilyClient

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
SERPER_API_KEY = os.environ.get("SERPER_API_KEY", "")


def serper_search(query: str, num_results: int = 5) -> list[dict]:
    """Use Serper API (Google Search) to get live results."""
    if not SERPER_API_KEY:
        return []
    try:
        resp = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            json={"q": query, "num": num_results, "gl": "in", "hl": "en"},
            timeout=10
        )
        data = resp.json()
        results = []
        for item in data.get("organic", [])[:num_results]:
            results.append({
                "title": item.get("title", ""),
                "snippet": item.get("snippet", ""),
                "url": item.get("link", ""),
                "source": "Serper/Google"
            })
        # Also grab knowledge graph snippet if present
        kg = data.get("knowledgeGraph", {})
        if kg.get("description"):
            results.insert(0, {
                "title": kg.get("title", "Knowledge Graph"),
                "snippet": kg.get("description", ""),
                "url": kg.get("descriptionUrl", ""),
                "source": "Google KG"
            })
        return results
    except Exception as e:
        print(f"[Serper] Error: {e}")
        return []


def tavily_search(query: str, max_results: int = 3) -> dict:
    """Use Tavily API for AI-optimised summarised search."""
    if not TAVILY_API_KEY:
        return {"answer": "", "results": []}
    try:
        client = TavilyClient(api_key=TAVILY_API_KEY)
        response = client.search(
            query=query,
            search_depth="advanced",
            include_answer=True,
            max_results=max_results
        )
        results = []
        for r in response.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "snippet": r.get("content", "")[:300],
                "url": r.get("url", ""),
                "source": "Tavily"
            })
        return {
            "answer": response.get("answer", ""),
            "results": results
        }
    except Exception as e:
        print(f"[Tavily] Error: {e}")
        return {"answer": "", "results": []}


def web_search_tool(query: str) -> str:
    """Unified search tool: runs Serper + Tavily in parallel and merges results."""
    print(f"🌐 [Dual-Search] Serper + Tavily → '{query}'")

    tavily_data = tavily_search(query, max_results=3)
    serper_results = serper_search(query, num_results=4)

    parts = []

    # Tavily AI-generated answer (highest quality)
    if tavily_data.get("answer"):
        parts.append(f"🤖 AI Summary (Tavily):\n{tavily_data['answer']}")

    # Merge source results
    all_results = tavily_data.get("results", []) + serper_results
    if all_results:
        parts.append("\n📰 Source Results:")
        for r in all_results[:6]:
            parts.append(f"  • [{r['source']}] {r['title']}: {r['snippet']}")

    if not parts:
        return "No external search results found. Please ensure API keys are configured."

    return "\n".join(parts)


def web_search_structured(query: str) -> dict:
    """Returns structured search results for the /market/search API endpoint."""
    print(f"🔍 [Market Intel] Structured search for: '{query}'")

    tavily_data = tavily_search(query, max_results=4)
    serper_results = serper_search(query, num_results=5)

    all_sources = []
    for r in tavily_data.get("results", []):
        all_sources.append(r)
    for r in serper_results:
        all_sources.append(r)

    return {
        "query": query,
        "ai_summary": tavily_data.get("answer", ""),
        "sources": all_sources[:8]
    }
