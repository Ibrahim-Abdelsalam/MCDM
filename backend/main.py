"""FastAPI entry point for the Multi-Criteria Decision Support System (MCDM DSS)."""

from __future__ import annotations

from pathlib import Path
import sys

# Ensure repository root is on sys.path so app.core can be imported cleanly
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.routers import companies, compare, criteria, dematel, demo, generator, gurobi_matching, matching, solve, weights
from backend.schemas import HealthResponse

app = FastAPI(
    title="MCDM Decision Support System API",
    description="REST API for multi-criteria evaluation using AHP, Fuzzy AHP, TOPSIS, Fuzzy TOPSIS, VIKOR, and DEMATEL.",
    version="1.0.0",
)

# Enable CORS for Vite dev server and local origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routers
app.include_router(weights.router)
app.include_router(solve.router)
app.include_router(dematel.router)
app.include_router(compare.router)
app.include_router(demo.router)
app.include_router(criteria.router)
app.include_router(companies.router)
app.include_router(generator.router)
app.include_router(matching.router)
app.include_router(gurobi_matching.router)


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    """Return backend health status and registered MCDM solvers."""
    return HealthResponse()


# Serve static built frontend in production if dist directory exists
_FRONTEND_DIST = _REPO_ROOT / "frontend" / "dist"
if _FRONTEND_DIST.exists():
    @app.exception_handler(404)
    async def spa_404_handler(request: Request, exc: Exception):
        """Serve SPA index.html for client-side routes (non-API 404s)."""
        if not request.url.path.startswith("/api"):
            index_path = _FRONTEND_DIST / "index.html"
            if index_path.exists():
                return FileResponse(index_path)
        return JSONResponse(status_code=404, content={"detail": "Not Found"})

    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIST), html=True), name="frontend")
