"""Builds the FastAPI application: routes and background sync task."""

import asyncio
import contextlib
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.accounts.router import router as accounts_router
from app.connectors.imap.client import create_imap_client
from app.database.database import create_db_engine
from app.labels.router import router as labels_router
from app.mails.router import router as mails_router
from app.sorting.router import router as sorting_router
from app.sync.router import router as sync_router
from app.sync.service import SyncService, sync_loop


def create_app(db_path: Path = config.DB_PATH, imap_client_factory: Callable = create_imap_client,
               background_sync: bool = True, interval_s: Optional[float] = None) -> FastAPI:
    engine = create_db_engine(db_path)
    service = SyncService(engine, imap_client_factory)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = None
        if background_sync:
            task = asyncio.create_task(sync_loop(service, interval_s or config.SYNC_INTERVAL_S))
        yield
        if task:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="Tri des mails", lifespan=lifespan)
    app.state.engine = engine
    app.state.sync_service = service
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
    for router in (accounts_router, mails_router, sync_router, labels_router, sorting_router):
        app.include_router(router)
    return app
