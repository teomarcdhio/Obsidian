from pydantic import BaseModel, Field

from app.types import Mode


class ProcessPathRequest(BaseModel):
    path: str = Field(..., description="Absolute path to markdown file or directory")
    recursive: bool = False
    dry_run: bool = False


class ProcessLinksRequest(ProcessPathRequest):
    verbose: bool = False


class FileResult(BaseModel):
    path: str
    changed: bool
    details: str


class ProcessResponse(BaseModel):
    mode: Mode
    dry_run: bool
    files_scanned: int
    files_changed: int
    results: list[FileResult]
