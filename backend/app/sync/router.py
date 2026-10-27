"""/sync routes: start a sync and follow its status."""

from fastapi import APIRouter, Request

router = APIRouter(tags=["sync"])


@router.post("/sync", status_code=202)
def start_sync(request: Request):
    service = request.app.state.sync_service
    service.start_in_background()
    return {**service.status, "running": True}


@router.get("/sync/status")
def sync_status(request: Request):
    return request.app.state.sync_service.status
