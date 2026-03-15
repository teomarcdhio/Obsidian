# Specification: Obsidian Assistant Tool (OAT)

## 1. Executive Summary
A local Python-based utility designed to clean and enhance Obsidian vaults. The tool focuses on deduplicating content and transforming "naked" or obfuscated hyperlinks into descriptive, verified entries using an agentic workflow.

## 2. Tech Stack
* **Language:** Python 3.12+
* **Dependency Management:** [UV](https://github.com/astral-sh/uv)
* **Orchestration:** [LangGraph](https://www.langchain.com/langgraph) (Stateful multi-agent workflows)
* **Web Framework:** FastAPI (Asynchronous execution)
* **Environment:** `.env` file for `LLM_API_KEY`, `LLM_BASE_URL`, and `USER_AGENT`.

## 3. API & Execution Logic
### 3.1 Endpoint Definition
**POST** `/process`

| Parameter | Type | Description |
| :--- | :--- | :--- |
| `path` | `string` | Absolute path to file (`.md`) or directory (`/`). |
| `mode` | `enum` | `duplicate` or `links`. |
| `recursive` | `boolean` | If directory, search sub-folders (Default: `false`). |
| `dry_run` | `boolean` | Log changes without writing to disk (Default: `false`). |

### 3.2 File Safety Protocol
1.  **Backup:** Before modification, create `filename.md.bak` in the source directory.
2.  **Exclusion:** Do **not** process content within YAML frontmatter (between `---` at top of file).
3.  **Atomic Save:** Write output to a `.tmp` file; rename to original `.md` only after the process returns a 200 OK.

---

## 4. Operational Modes

### 4.1 Mode: Remove Duplicate
* **Granularity:** Paragraph-level (text separated by `\n\n`).
* **Detection:** Use LLM to identify verbatim duplicates or semantic duplicates (identical meaning, minor phrasing differences).
* **Action:** * Keep the first occurrence.
    * Wrap all subsequent occurrences in GFM strikethrough syntax: `~~Text~~`.

### 4.2 Mode: Name and Describe Orphan Links
* **Target:** Lines containing a bare URL (no description) or a URL with a non-descriptive alias (e.g., "Link", "Click here", or redirected Google Share links).
* **Agentic Workflow (LangGraph):**
    1.  **Researcher Agent:** * Follows URL to destination (resolves redirects).
        * Scrapes HTML metadata (Title/Meta-Description).
        * Normalizes the URL (e.g., converts `share.google/123` to the actual `github.com/user/repo`).
    2.  **Verifier Agent:** * Cross-references the gathered title against the page content.
        * Ensures the generated description is $\le 10$ words.
        * Confirms the final URL is the canonical version.
* **Output Format:** `[Title]. [Brief Description]. [Original URL]`
    * *Example:* `Vane. A privacy-focused AI answering engine. https://github.com/ItzCrazyKns/Vane`

---

## 5. Data Schema (LangGraph State)
```python
class AgentState(TypedDict):
    original_line: str
    source_url: str
    resolved_url: str
    page_title: str
    description: str  # Limit: 10 words
    is_verified: bool
    error_log: str






