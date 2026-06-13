from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import constraints, edges, pipelines, propagation, tasks
from app.database import Base, engine
from app.migrate import upgrade_schema


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(upgrade_schema)
    yield
    await engine.dispose()


app = FastAPI(
    title="Task Pipeline API",
    description="Bidirectional task propagation pipeline with constraints and AI proposals",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(pipelines.router)
app.include_router(tasks.router)
app.include_router(edges.router)
app.include_router(constraints.router)
app.include_router(propagation.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
