from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routers import auth, calc, export, history, ingest


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    if os.getenv("USE_MOCKS", "").lower() not in ("1", "true", "yes"):
        init_db()
    yield


app = FastAPI(title="LetterNumbers API", version="1.0.0", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(calc.router)
app.include_router(history.router)
app.include_router(ingest.router)
app.include_router(export.router)
