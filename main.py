from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.Auth.Auth_router import router as auth_router
from app.Database.Database import engine
from app.Database.Models import Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    # runs on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # runs on shutdown
    await engine.dispose()


app = FastAPI(
    title="MTPMT",
    description="Multi Tenant Project Management Tool",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],    # lock this down in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# routers
app.include_router(auth_router)


@app.get("/health")
async def health():
    return {"status": "ok"}