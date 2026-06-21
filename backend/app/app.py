from fastapi import FastAPI

from app.routers import containers, plants

app = FastAPI()

app.include_router(plants.router, prefix="/api")
app.include_router(containers.router, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
