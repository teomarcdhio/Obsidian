from pathlib import Path


def discover_markdown_files(path_str: str, recursive: bool) -> list[Path]:
    path = Path(path_str)
    if not path.is_absolute():
        raise ValueError("path must be absolute")
    if not path.exists():
        raise FileNotFoundError(f"Path not found: {path}")

    if path.is_file():
        if path.suffix.lower() != ".md":
            raise ValueError("file must have .md extension")
        return [path]

    pattern = "**/*.md" if recursive else "*.md"
    return sorted([p for p in path.glob(pattern) if p.is_file()])


def split_frontmatter(content: str) -> tuple[str, str]:
    if not content.startswith("---\n"):
        return "", content

    end = content.find("\n---\n", 4)
    if end == -1:
        return "", content

    frontmatter = content[: end + 5]
    body = content[end + 5 :]
    return frontmatter, body


def compose_content(frontmatter: str, body: str) -> str:
    return frontmatter + body
