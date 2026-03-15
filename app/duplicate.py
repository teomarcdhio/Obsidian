import json
import re
from dataclasses import dataclass

from langchain_core.messages import HumanMessage

from app.llm import build_llm


@dataclass(slots=True)
class DuplicateResult:
    content: str
    changed: bool
    details: str


def _is_struck(text: str) -> bool:
    trimmed = text.strip()
    return trimmed.startswith("~~") and trimmed.endswith("~~")


def _normalize_paragraph(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip().lower()
    normalized = re.sub(r"[^a-z0-9 ]", "", normalized)
    return normalized


def _find_duplicates_llm(paragraphs: list[str]) -> set[int]:
    llm = build_llm()
    if llm is None:
        return set()

    numbered = "\n".join(f"{idx}: {p}" for idx, p in enumerate(paragraphs))
    prompt = (
        "Identify duplicate paragraphs by meaning, keeping the first occurrence. "
        "Return JSON only with this schema: {\"duplicate_indexes\": [int, ...]}. "
        "Do not include first occurrences.\n\n"
        f"Paragraphs:\n{numbered}"
    )

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        payload = json.loads(response.content)
        raw_indexes = payload.get("duplicate_indexes", [])
        return {int(i) for i in raw_indexes if isinstance(i, int) or str(i).isdigit()}
    except Exception:
        return set()


def process_duplicates(body: str) -> DuplicateResult:
    paragraphs = [p for p in body.split("\n\n")]
    if not paragraphs:
        return DuplicateResult(content=body, changed=False, details="No content")

    exact_seen: dict[str, int] = {}
    heuristic_duplicates: set[int] = set()

    for idx, paragraph in enumerate(paragraphs):
        key = _normalize_paragraph(paragraph)
        if not key:
            continue
        if key in exact_seen:
            heuristic_duplicates.add(idx)
        else:
            exact_seen[key] = idx

    semantic_duplicates = _find_duplicates_llm(paragraphs)
    duplicates = heuristic_duplicates.union(semantic_duplicates)

    # Keep only actionable targets to avoid inflated counts in the result message.
    filtered_duplicates: set[int] = set()
    for idx in duplicates:
        if idx < 0 or idx >= len(paragraphs):
            continue
        paragraph = paragraphs[idx]
        if not _normalize_paragraph(paragraph):
            continue
        if _is_struck(paragraph):
            continue
        filtered_duplicates.add(idx)

    marked_count = 0
    for idx in sorted(filtered_duplicates):
        paragraphs[idx] = f"~~{paragraphs[idx]}~~"
        marked_count += 1

    transformed = "\n\n".join(paragraphs)
    detail = f"Marked {marked_count} duplicate paragraphs"
    return DuplicateResult(content=transformed, changed=marked_count > 0, details=detail)
