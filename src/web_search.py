import os
from dotenv import load_dotenv

load_dotenv()

try:
    from tavily import TavilyClient
except ImportError:
    TavilyClient = None


def search_topic(query: str, max_results: int = 5) -> list[dict]:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key or TavilyClient is None:
        return []

    client = TavilyClient(api_key=api_key)
    try:
        result = client.search(
            query=query,
            search_depth="basic",
            max_results=max_results,
            include_answer=True,
        )
        items = []
        if result.get("answer"):
            items.append({"type": "answer", "content": result["answer"]})
        for r in result.get("results", []):
            items.append({
                "type": "result",
                "title": r.get("title", ""),
                "content": r.get("content", "")[:400],
                "url": r.get("url", ""),
            })
        return items
    except Exception:
        return []


def format_search_context(results: list[dict]) -> str:
    if not results:
        return ""
    parts = []
    for r in results:
        if r["type"] == "answer":
            parts.append(f"핵심 요약: {r['content']}")
        elif r["type"] == "result":
            parts.append(f"- {r['title']}: {r['content']}")
    return "\n".join(parts)
