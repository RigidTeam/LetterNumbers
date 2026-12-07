from __future__ import annotations

from fastapi import FastAPI

from app.routers import calc, history

app = FastAPI(title="LetterNumbers API", version="1.0.0")
app.include_router(calc.router)
app.include_router(history.router)
