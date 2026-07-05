from fastapi import APIRouter

from app.api.v1 import routes_evals, routes_health, routes_scans

api_router = APIRouter()
api_router.include_router(routes_health.router, tags=["health"])

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(routes_scans.router)
v1_router.include_router(routes_evals.router)
