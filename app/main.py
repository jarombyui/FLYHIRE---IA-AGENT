"""FastAPI entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.utils.logger import logger


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("FlyHire Connect API starting")
    yield
    logger.info("FlyHire Connect API stopping")


app = FastAPI(
    title="FlyHire Connect AI Business Operations Agent",
    version="0.1.0",
    description=(
        "Human-centric operations agent: the model diagnoses and recommends; "
        "a person approves every sensitive action."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(router)
