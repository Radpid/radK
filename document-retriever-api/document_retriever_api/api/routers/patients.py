from fastapi import APIRouter, Query
from typing import List, Optional
from pathlib import Path

from document_retriever_api.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


def _mock_data_root() -> Path:
    # Use absolute path in Docker container
    return Path("/app/document_retriever_api/services/retrieval/mock/data")


@router.get("/search")
async def search_patients(q: Optional[str] = Query(None), limit: int = Query(50, ge=1, le=200)):
    """Search mock patients by folder name/ID. Returns up to `limit` results.
    Response shape: [{ patient_id, label, count }]
    """
    data_dir = _mock_data_root()
    if not data_dir.exists():
        logger.warning(f"Mock data directory not found at {data_dir}")
        return {"patients": [], "total": 0}

    needle = (q or "").strip().lower()
    results: List[dict] = []
    total = 0

    for entry in sorted(data_dir.iterdir()):
        if not entry.is_dir():
            continue
        pid = entry.name
        label = pid

        if needle and needle not in pid.lower():
            continue

        # Count PDFs quickly (non-recursive)
        try:
            count = len([p for p in entry.glob("*.pdf")])
        except Exception:
            count = 0

        results.append({
            "patient_id": pid,
            "label": label,
            "count": count,
        })
        total += 1
        if len(results) >= limit:
            break

    return {"patients": results, "total": total}
