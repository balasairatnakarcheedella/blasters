import json
import re
from pathlib import Path
from urllib.parse import urlparse


KNOWLEDGE_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "alumnx.json"
STOP_WORDS = {
    "a", "about", "an", "and", "are", "can", "do", "does", "for", "from",
    "how", "i", "in", "is", "it", "me", "of", "on", "or", "please", "tell",
    "the", "their", "they", "to", "us", "was", "what", "when", "where", "which",
    "who", "why", "with", "you", "your",
}


def load_knowledge() -> list[dict]:
    if not KNOWLEDGE_PATH.exists():
        return []
    with KNOWLEDGE_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle).get("documents", [])


def retrieve_context(query: str, limit: int = 3) -> list[dict]:
    terms = {
        term.lower()
        for term in re.sub(r"[^a-zA-Z0-9]", " ", query).split()
        if len(term) > 2 and term.lower() not in STOP_WORDS
    }
    if not terms:
        return []
    ranked = []
    for document in load_knowledge():
        searchable_text = " ".join(
            [
                document["title"],
                document["content"],
                " ".join(document.get("keywords", [])),
            ]
        )
        document_terms = set(
            re.sub(r"[^a-zA-Z0-9]", " ", searchable_text).lower().split()
        )
        score = sum(term in document_terms for term in terms)
        minimum_score = 1 if len(terms) == 1 else 2
        if score >= minimum_score:
            ranked.append((score, document))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [document for _, document in ranked[:limit]]


def format_grounded_answer(context_documents: list[dict]) -> str:
    if not context_documents:
        return "That information is not available in the Alumnx Knowledge Base."
    return "\n\n".join(
        f"**{document['title']}**\n{document['content']}"
        for document in context_documents
    )


def append_source_citations(answer: str, context_documents: list[dict]) -> str:
    sources = []
    seen_urls = set()
    for document in context_documents:
        url = document.get("source_url")
        parsed_url = urlparse(url) if isinstance(url, str) else None
        if (
            parsed_url
            and parsed_url.scheme == "https"
            and parsed_url.netloc == "alumnx.com"
            and url not in seen_urls
        ):
            seen_urls.add(url)
            sources.append(f"- {document['title']}: {url}")
    if not sources:
        return answer
    return f"{answer}\n\nSources:\n" + "\n".join(sources)
