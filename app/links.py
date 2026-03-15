import re
from typing import TypedDict
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph

from app.config import get_settings
from app.llm import build_llm


class AgentState(TypedDict):
    original_line: str
    source_url: str
    resolved_url: str
    page_title: str
    description: str
    is_verified: bool
    error_log: str
    page_text: str


NON_DESCRIPTIVE_ALIASES = {
    "link",
    "click here",
    "here",
    "source",
    "website",
    "url",
    "read more",
}

URL_RE = re.compile(r"https?://[^\s)]+", re.IGNORECASE)
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", re.IGNORECASE)


def _is_struck_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("~~") and stripped.endswith("~~")


def _sanitize_url(url: str) -> str:
    # Remove common wrappers/trailing markdown or punctuation artifacts.
    cleaned = url.strip().strip("<>()[]{}\"'")
    while cleaned.endswith("~~"):
        cleaned = cleaned[:-2]
    cleaned = cleaned.rstrip(".,;:!?")
    return cleaned


def _format_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        reason = exc.response.reason_phrase or "HTTP error"
        return f"researcher_error: HTTP {status} {reason}"
    if isinstance(exc, httpx.TimeoutException):
        return "researcher_error: request timeout"
    if isinstance(exc, httpx.ConnectError):
        return "researcher_error: connection failed"
    return f"researcher_error: {type(exc).__name__}"


def _extract_title_and_description(soup: BeautifulSoup) -> tuple[str, str]:
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc and meta_desc.get("content"):
        desc = meta_desc["content"].strip()
        return title, desc

    og_desc = soup.find("meta", attrs={"property": "og:description"})
    if og_desc and og_desc.get("content"):
        desc = og_desc["content"].strip()
        return title, desc

    return title, ""


def _find_canonical_url(soup: BeautifulSoup, fallback: str) -> str:
    canonical = soup.find("link", attrs={"rel": lambda v: v and "canonical" in v})
    if canonical and canonical.get("href"):
        return canonical["href"].strip()

    og_url = soup.find("meta", attrs={"property": "og:url"})
    if og_url and og_url.get("content"):
        return og_url["content"].strip()

    return fallback


def _truncate_to_10_words(text: str) -> str:
    words = text.split()
    if len(words) <= 10:
        return " ".join(words)
    return " ".join(words[:10])


def _generate_short_description(title: str, text_snippet: str) -> str:
    llm = build_llm()
    if llm is None:
        return _truncate_to_10_words(text_snippet or title or "Useful web resource")

    prompt = (
        "Write a factual description in 10 words or less. "
        "Avoid hype and keep it specific. Return plain text only.\n\n"
        f"Title: {title}\n"
        f"Snippet: {text_snippet[:600]}"
    )
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        return _truncate_to_10_words(response.content.strip())
    except Exception:
        return _truncate_to_10_words(text_snippet or title or "Useful web resource")


def _researcher(state: AgentState) -> AgentState:
    settings = get_settings()

    headers = {"User-Agent": settings.user_agent}
    try:
        with httpx.Client(follow_redirects=True, headers=headers, timeout=12.0) as client:
            response = client.get(state["source_url"])
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        title, meta_description = _extract_title_and_description(soup)
        resolved_url = _find_canonical_url(soup, str(response.url))
        page_text = soup.get_text(separator=" ", strip=True)

        description = meta_description or _generate_short_description(title, page_text[:900])

        state["resolved_url"] = resolved_url
        state["page_title"] = title or urlparse(resolved_url).netloc
        state["description"] = _truncate_to_10_words(description)
        state["page_text"] = page_text
        state["error_log"] = ""
    except Exception as exc:
        state["error_log"] = _format_error(exc)
        state["resolved_url"] = state["source_url"]
        state["page_title"] = urlparse(state["source_url"]).netloc
        state["description"] = "Unable to fetch metadata"
        state["page_text"] = ""

    return state


def _verifier(state: AgentState) -> AgentState:
    if state["error_log"]:
        state["is_verified"] = False
        state["description"] = _truncate_to_10_words(state["description"])
        return state

    title = state["page_title"].strip()
    page_text = state["page_text"].lower()

    title_verified = bool(title) and title.lower() in page_text
    state["description"] = _truncate_to_10_words(state["description"])
    state["resolved_url"] = state["resolved_url"].strip()
    state["is_verified"] = title_verified and bool(state["resolved_url"])

    if not state["is_verified"] and not state["error_log"]:
        state["error_log"] = "verifier_warning: title/content mismatch or missing canonical URL"

    return state


def _build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("researcher", _researcher)
    graph.add_node("verifier", _verifier)
    graph.add_edge(START, "researcher")
    graph.add_edge("researcher", "verifier")
    graph.add_edge("verifier", END)
    return graph.compile()


GRAPH = _build_graph()


def _is_non_descriptive_alias(alias: str) -> bool:
    normalized = alias.strip().lower()
    if normalized in NON_DESCRIPTIVE_ALIASES:
        return True
    return len(normalized) < 4


def _extract_target_url(line: str) -> str | None:
    if _is_struck_line(line):
        return None

    md_match = MARKDOWN_LINK_RE.search(line)
    if md_match:
        alias, url = md_match.group(1), md_match.group(2)
        if _is_non_descriptive_alias(alias):
            return _sanitize_url(url)
        return None

    url_match = URL_RE.search(line)
    if url_match:
        return _sanitize_url(url_match.group(0))

    return None


def transform_line_if_needed(line: str) -> tuple[str, bool, str, str | None]:
    source_url = _extract_target_url(line)
    if not source_url:
        return line, False, "No target link", None

    state: AgentState = {
        "original_line": line,
        "source_url": source_url,
        "resolved_url": source_url,
        "page_title": "",
        "description": "",
        "is_verified": False,
        "error_log": "",
        "page_text": "",
    }

    result = GRAPH.invoke(state)

    final_url = result["resolved_url"] or result["source_url"]
    new_line = f"{result['page_title']}. {result['description']}. {final_url}"
    changed = new_line != line
    details = "Verified" if result["is_verified"] else (result["error_log"] or "Unverified")
    return new_line, changed, details, final_url


def process_links(body: str, verbose: bool = False) -> tuple[str, bool, list[str]]:
    lines = body.splitlines()
    notes: list[str] = []
    changed = False
    processed_count = 0
    verified_count = 0
    error_notes: list[str] = []
    verified_notes: list[str] = []

    for idx, line in enumerate(lines):
        updated, line_changed, detail, final_url = transform_line_if_needed(line)
        if line_changed:
            lines[idx] = updated
            changed = True
            processed_count += 1
            if detail == "Verified":
                verified_count += 1
                if verbose:
                    verified_notes.append(
                        f"line {idx + 1}: Verified ({final_url or 'unknown_url'})"
                    )
            else:
                error_notes.append(
                    f"line {idx + 1}: {detail} ({final_url or 'unknown_url'})"
                )

    if changed:
        notes.append(
            f"Processed {processed_count} links; verified {verified_count}; errors {len(error_notes)}"
        )
        notes.extend(verified_notes)
        notes.extend(error_notes)

    return "\n".join(lines), changed, notes
