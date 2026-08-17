from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, engine
from app.api.v1.payments import router as payments_router
from app.api.v1.routes import router as routes_router
from app.api.v1.admin import router as admin_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    yield
    # Shutdown: Clean up database connections
    await engine.dispose()

app = FastAPI(
    title="Cross-Border Payment Routing Engine API",
    version="1.0.0",
    lifespan=lifespan
)

# Register endpoints under /api/v1
app.include_router(payments_router, prefix="/api/v1")
app.include_router(routes_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")

@app.get("/health", tags=["monitoring"])
def health_check():
    """Liveness probe."""
    return {"status": "ok"}

@app.get("/ready", tags=["monitoring"])
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """Readiness probe. Checks database connection health."""
    try:
        # Run simple check query
        await db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection unhealthy: {str(e)}"
        )
