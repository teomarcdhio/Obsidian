# Obsidian Assistant Tool (OAT)

Local Python utility to process Obsidian markdown notes with two modes:
- `duplicate`: Detect and strike out duplicate paragraphs.
- `links`: Resolve and rewrite bare or non-descriptive links.

## Requirements
- Python 3.12+
- [uv](https://github.com/astral-sh/uv)

## Environment
Start from the sample file:

```bash
cp .env.example .env
```

Then update `.env` with your values:

```env
LLM_API_KEY=your_api_key
LLM_BASE_URL=https://your-llm-endpoint/v1
LLM_MODEL=gpt-4o-mini
USER_AGENT=ObsidianAssistantTool/1.0 (+local)
```

`LLM_BASE_URL`, `LLM_MODEL`, and `USER_AGENT` are optional.

## Install
```bash
uv sync
```

## Run API
```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API
### `POST /process/duplicate`
Request body:

```json
{
  "path": "/absolute/path/to/file-or-dir",
  "recursive": false,
  "dry_run": false
}
```

### `POST /process/links`
Request body:

```json
{
  "path": "/absolute/path/to/file-or-dir",
  "recursive": false,
  "dry_run": false,
  "verbose": false
}
```

Set `verbose: true` to include per-line `Verified` notes in the response details.

## Notes
- YAML frontmatter is excluded from processing.
- Backups are created as `*.md.bak` before modification.
- Writes are atomic with a `*.tmp` file and final rename once processing succeeds.
