from fastapi import FastAPI, HTTPException

from app.processor import Processor
from app.schemas import ProcessLinksRequest, ProcessPathRequest, ProcessResponse

app = FastAPI(title="Obsidian Assistant Tool", version="0.1.0")


@app.post("/process/duplicate", response_model=ProcessResponse)
async def process_duplicate(request: ProcessPathRequest) -> ProcessResponse:
    try:
        processor = Processor(
            path=request.path,
            mode="duplicate",
            recursive=request.recursive,
            dry_run=request.dry_run,
        )
        return processor.run()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"processing_error: {exc}") from exc


@app.post("/process/links", response_model=ProcessResponse)
async def process_links(request: ProcessLinksRequest) -> ProcessResponse:
    try:
        processor = Processor(
            path=request.path,
            mode="links",
            recursive=request.recursive,
            dry_run=request.dry_run,
            verbose=request.verbose,
        )
        return processor.run()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"processing_error: {exc}") from exc
