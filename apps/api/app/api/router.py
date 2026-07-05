from fastapi import APIRouter

from app.api.v1 import routes_health

api_router = APIRouter()
api_router.include_router(routes_health.router, tags=["health"])

v1_router = APIRouter(prefix="/api/v1")
