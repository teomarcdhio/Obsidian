from dataclasses import dataclass
from pathlib import Path

from app.duplicate import process_duplicates
from app.file_utils import compose_content, discover_markdown_files, split_frontmatter
from app.links import process_links
from app.schemas import FileResult, ProcessResponse
from app.types import Mode


@dataclass(slots=True)
class PendingWrite:
    original: Path
    backup: Path
    temp: Path
    content: str


class Processor:
    def __init__(
        self,
        path: str,
        mode: Mode,
        recursive: bool,
        dry_run: bool,
        verbose: bool = False,
    ):
        self.path = path
        self.mode = mode
        self.recursive = recursive
        self.dry_run = dry_run
        self.verbose = verbose

    def run(self) -> ProcessResponse:
        files = discover_markdown_files(self.path, self.recursive)

        results: list[FileResult] = []
        pending: list[PendingWrite] = []

        for file_path in files:
            content = file_path.read_text(encoding="utf-8")
            frontmatter, body = split_frontmatter(content)

            if self.mode == "duplicate":
                dup_result = process_duplicates(body)
                transformed_body = dup_result.content
                changed = dup_result.changed
                detail = dup_result.details
            else:
                transformed_body, changed, notes = process_links(body, verbose=self.verbose)
                detail = "; ".join(notes) if notes else "No link rewrites"

            transformed_content = compose_content(frontmatter, transformed_body)

            if changed and not self.dry_run:
                backup_path = Path(str(file_path) + ".bak")
                temp_path = Path(str(file_path) + ".tmp")

                # Backup is created before any write to satisfy file safety requirements.
                backup_path.write_text(content, encoding="utf-8")
                temp_path.write_text(transformed_content, encoding="utf-8")

                pending.append(
                    PendingWrite(
                        original=file_path,
                        backup=backup_path,
                        temp=temp_path,
                        content=transformed_content,
                    )
                )

            results.append(
                FileResult(
                    path=str(file_path),
                    changed=changed,
                    details=detail,
                )
            )

        if not self.dry_run:
            try:
                for item in pending:
                    item.temp.replace(item.original)
            except Exception:
                for item in pending:
                    if item.temp.exists():
                        item.temp.unlink(missing_ok=True)
                raise

        changed_count = sum(1 for r in results if r.changed)
        return ProcessResponse(
            mode=self.mode,
            dry_run=self.dry_run,
            files_scanned=len(files),
            files_changed=changed_count,
            results=results,
        )
