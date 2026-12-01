"""Instance metadata.

The point of this endpoint is auditability. A user compares ``version`` and
``engines`` across two machines to check the determinism claim, and reads
``image_digest`` to know exactly which build produced a document.
"""

from __future__ import annotations

from fastapi import APIRouter

from catalog.core.runtime import current_settings

router = APIRouter(prefix="/v1", tags=["meta"])


@router.get("/meta")
async def meta() -> dict[str, object]:
    settings = current_settings()
    return {
        "version": settings.version,
        "engines": [settings.engine],
        "image_digest": settings.image_digest,
        "storage": settings.storage,
        "queue": settings.queue,
        "limits": {
            "max_pages": settings.max_pages,
            "max_artifact_bytes": settings.max_artifact_bytes,
            "max_batch_items": settings.max_batch_items,
            "max_batch_bytes": settings.max_batch_bytes,
            "default_wait": settings.default_wait,
            "max_wait": settings.max_wait,
        },
    }
